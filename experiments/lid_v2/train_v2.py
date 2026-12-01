"""Stage 4: train and select the LID v2 models (6 classes: en, kn, ta, ml, te, other_indic).

Everything is selected on VALIDATION data; the test split is only touched by `predict-test`.

    python experiments/lid_v2/train_v2.py bench --feature char25        # one feature set x 3 classifiers
    python experiments/lid_v2/train_v2.py bench --feature char26 | word12 | char25+word12 | char26+word12
    python experiments/lid_v2/train_v2.py ablate                        # short-text strategy ablation (selected model)
    python experiments/lid_v2/train_v2.py final                         # selected config: C sweep, calibration, threshold
    python experiments/lid_v2/train_v2.py word                          # word-level model (token LID)
    python experiments/lid_v2/train_v2.py predict-test                  # test predictions -> predictions_v2.0.jsonl.gz

Training data (sentence model)
------------------------------
* `real`:    romanized training sentences flagged clean by build_datasets.py (Latin tokens only, the same
             text the runtime model sees). Rows flagged english_lexicon_only / capitalised_fragment /
             no_latin_words are excluded: their language label describes the comment thread, not the text.
* `windows`: AUGMENTED short inputs. For every clean training sentence, one contiguous window of 1-3
             alphabetic Latin words (length drawn uniformly). Each window keeps its parent id. A window of an
             Indic sentence whose words are all in the English reference lexicon is dropped (it is English
             text, whatever the parent's label). Windows whose key equals a val/test sentence key are dropped.
             Windows whose key gets two different labels are dropped.
* `lex`:     human-attested single-label romanized words from the word training split (Dakshina lexicons,
             Aksharantar Existing / AK-Freq / Wikidata, Tatoeba vocabulary), at most LEX_CAP per class.
Validation uses the same recipe on the validation split (`val_real`, `val_windows`); the selection score
is the mean of the two macro-F1s, so the selected model must handle both full sentences and short inputs.

Outputs: experiments/results/lid_v2/train/*.json, models/lid_v2/v2.0/*
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import joblib
import numpy as np
from scipy.optimize import minimize_scalar
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import ComplementNB
from sklearn.svm import LinearSVC

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
from nlp_lab.textfeatures import Featurizer  # noqa: E402  (pickled with the model; must live in the backend)

OUT = C.RESULTS / "train"
MODEL_DIR = C.MODELS_V2 / "v2.0"
LABELS = C.V2_LABELS
LEX_CAP = 25_000
EN_LEX_MIN = 10
TARGET_ERROR = 0.05          # abstention threshold: max error rate among accepted validation inputs


# ====================================================================== data
def latin_words(text: str) -> list[str]:
    return [t["token"] for t in C.tokens_with_offsets(text) if t["script"] == "Latin"]


def model_text(text: str) -> str:
    """Exactly what the runtime sentence model sees: the Latin tokens, space-joined."""
    return " ".join(latin_words(text))


def english_lexicon(train_en: list[str]) -> set[str]:
    c = Counter(w.lower() for s in train_en for w in latin_words(s) if w.isalpha())
    return {w for w, n in c.items() if n >= EN_LEX_MIN}


def make_windows(rows: list[dict], en_lex: set[str], seed: int, block: set[str]) -> list[dict]:
    rng = np.random.default_rng(seed)
    out = []
    for r in rows:
        words = [w for w in latin_words(r["text"]) if w.replace("'", "").isalpha()]
        if not words:
            continue
        k = int(rng.integers(1, 4))
        k = min(k, len(words))
        s = int(rng.integers(0, len(words) - k + 1))
        win = words[s:s + k]
        if r["label"] != "en" and all(w.lower() in en_lex for w in win):
            continue
        text = " ".join(win)
        if C.norm_key(text) in block:
            continue
        out.append({"text": text, "label": r["label"], "parent_id": r["id"], "n_words": k, "augmented": True})
    # drop keys that received two labels
    labs = defaultdict(set)
    for w in out:
        labs[C.norm_key(w["text"])].add(w["label"])
    return [w for w in out if len(labs[C.norm_key(w["text"])]) == 1]


CACHE = OUT / "train_data_cache.joblib"


def load_data() -> dict:
    """Assembled training/validation data (cached on disk, keyed by the dataset manifest checksum)."""
    sha = C.sha256_file(C.PROCESSED / "manifest.json")
    if CACHE.exists():
        c = joblib.load(CACHE)
        if c.get("manifest_sha256") == sha:
            return c["data"]
    d = _assemble()
    OUT.mkdir(parents=True, exist_ok=True)
    joblib.dump({"manifest_sha256": sha, "data": d}, CACHE, compress=3)
    return d


def _assemble() -> dict:
    sents = C.read_jsonl_gz(C.PROCESSED / "sentences.jsonl.gz")
    rom = [r for r in sents if r["form"] == "romanized"]
    split = {s: [r for r in rom if r["split"] == s] for s in ("train", "val", "test")}
    keys_val = {C.norm_key(r["text"]) for r in sents if r["split"] == "val"}
    keys_test = {C.norm_key(r["text"]) for r in sents if r["split"] == "test"}
    train_clean = [r for r in split["train"] if r["clean"]]
    en_lex = english_lexicon([r["text"] for r in train_clean if r["label"] == "en"])
    d = {
        "real": [{"text": model_text(r["text"]), "label": r["label"]} for r in train_clean],
        "windows": make_windows(train_clean, en_lex, C.SEED, keys_val | keys_test),
        "val_real": [{"text": model_text(r["text"]), "label": r["label"], "id": r["id"], "n_words": r["n_words"],
                      "source": r["source"]} for r in split["val"] if r["clean"]],
        "val_windows": make_windows([r for r in split["val"] if r["clean"]], en_lex, C.SEED + 1, keys_test),
        "test_windows": make_windows([r for r in split["test"] if r["clean"]], en_lex, C.SEED + 2, set()),
        "en_lex": en_lex,
    }
    # human-attested lexicon words
    words = C.read_jsonl_gz(C.PROCESSED / "words.jsonl.gz")
    rng = np.random.default_rng(C.SEED)
    by = defaultdict(list)
    held_out = keys_val | keys_test
    for w in words:
        if w["split"] == "train" and w["human_attested"] and len(w["labels"]) == 1 and not w["named_entity"] \
                and C.norm_key(w["word"]) not in held_out:
            by[w["labels"][0]].append(w["word"])
    lex = []
    for lab, ws in sorted(by.items()):
        idx = rng.permutation(len(ws))[:LEX_CAP]
        lex += [{"text": ws[i], "label": lab, "augmented": False, "lexicon": True} for i in idx]
    d["lex"] = lex
    return d


def counts(rows) -> dict:
    return dict(Counter(r["label"] for r in rows))


# ================================================================== features
def make_clf(kind: str, C_: float | None = None):
    if kind == "logreg":
        return LogisticRegression(C=C_ or 10.0, max_iter=1000, class_weight="balanced", random_state=C.SEED)
    if kind == "linear_svm":
        return LinearSVC(C=C_ or 0.5, class_weight="balanced", random_state=C.SEED, max_iter=5000)
    if kind == "complement_nb":
        return ComplementNB(alpha=C_ or 0.1)
    raise ValueError(kind)


def scores(clf, X) -> np.ndarray:
    """Raw per-class scores used for calibration: LR/SVM decision function, CNB joint log-likelihood."""
    if isinstance(clf, ComplementNB):
        return clf.predict_joint_log_proba(X) if hasattr(clf, "predict_joint_log_proba") else clf._joint_log_likelihood(X)
    return clf.decision_function(X)


def softmax(z: np.ndarray, T: float = 1.0) -> np.ndarray:
    z = z / T
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def fit_temperature(S: np.ndarray, y_idx: np.ndarray) -> float:
    def nll(logT):
        P = softmax(S, float(np.exp(logT)))
        return -np.log(np.clip(P[np.arange(len(y_idx)), y_idx], 1e-12, 1)).mean()
    r = minimize_scalar(nll, bounds=(-6, 6), method="bounded")
    return float(np.exp(r.x))


def evaluate_split(clf, X, y) -> dict:
    pred = clf.predict(X)
    m = C.classification_metrics(list(y), list(pred), LABELS)
    return {k: m[k] for k in ("n", "accuracy", "macro_f1", "weighted_f1", "per_class", "confusion_matrix")}


def build_train(d: dict, parts=("real", "windows", "lex")):
    rows = [r for p in parts for r in d[p]]
    return [r["text"] for r in rows], np.array([r["label"] for r in rows], dtype=object)


# ================================================================= commands
def cmd_bench(args) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    d = load_data()
    Xtxt, y = build_train(d)
    feat = Featurizer(args.feature)
    X = feat.fit_transform(Xtxt)
    Xv = feat.transform([r["text"] for r in d["val_real"]]); yv = [r["label"] for r in d["val_real"]]
    Xw = feat.transform([r["text"] for r in d["val_windows"]]); yw = [r["label"] for r in d["val_windows"]]
    res = {"feature": args.feature, "n_features": X.shape[1], "train_rows": X.shape[0],
           "train_counts": {p: counts(d[p]) for p in ("real", "windows", "lex")},
           "vectorize_seconds": round(time.time() - t0, 1), "classifiers": {}}
    print(args.feature, X.shape, f"{time.time() - t0:.0f}s", flush=True)
    kinds = args.kinds.split(",")
    for kind in kinds:
        t1 = time.time()
        clf = make_clf(kind).fit(X, y)
        fit_s = time.time() - t1
        t2 = time.time()
        r_real = evaluate_split(clf, Xv, yv)
        r_win = evaluate_split(clf, Xw, yw)
        res["classifiers"][kind] = {
            "fit_seconds": round(fit_s, 1),
            "predict_ms_per_1k": round(1000 * (time.time() - t2) / (len(yv) + len(yw)) * 1000, 2),
            "val_real": r_real, "val_windows": r_win,
            "selection_score": round((r_real["macro_f1"] + r_win["macro_f1"]) / 2, 4),
            "hyperparameters": make_clf(kind).get_params(),
        }
        print(args.feature, kind, res["classifiers"][kind]["selection_score"], f"{fit_s:.0f}s", flush=True)
        (OUT / f"bench_{args.feature}.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")


def selected() -> tuple[str, str]:
    best = None
    for f in OUT.glob("bench_*.json"):
        r = json.loads(f.read_text(encoding="utf-8"))
        for kind, v in r["classifiers"].items():
            if best is None or v["selection_score"] > best[0]:
                best = (v["selection_score"], r["feature"], kind)
    if best is None:
        raise SystemExit("run bench first")
    return best[1], best[2]


def cmd_ablate(args) -> None:
    """Short-text strategy ablation for the selected (feature, classifier): which augmentation helps."""
    feature, kind = (args.feature, args.kind) if args.feature else selected()
    d = load_data()
    res = {"feature": feature, "classifier": kind, "variants": {}}
    for name, parts in (("real_only", ("real",)), ("real+windows", ("real", "windows")),
                        ("real+lex", ("real", "lex")), ("real+windows+lex", ("real", "windows", "lex"))):
        Xtxt, y = build_train(d, parts)
        feat = Featurizer(feature)
        X = feat.fit_transform(Xtxt)
        clf = make_clf(kind).fit(X, y)
        rr = evaluate_split(clf, feat.transform([r["text"] for r in d["val_real"]]), [r["label"] for r in d["val_real"]])
        rw = evaluate_split(clf, feat.transform([r["text"] for r in d["val_windows"]]), [r["label"] for r in d["val_windows"]])
        short_real = [r for r in d["val_real"] if r["n_words"] <= 3]
        rs = evaluate_split(clf, feat.transform([r["text"] for r in short_real]), [r["label"] for r in short_real])
        res["variants"][name] = {"train_rows": len(y),
                                 "val_real": {k: rr[k] for k in ("n", "accuracy", "macro_f1")},
                                 "val_real_short_1to3": {k: rs[k] for k in ("n", "accuracy", "macro_f1")},
                                 "val_windows": {k: rw[k] for k in ("n", "accuracy", "macro_f1")}}
        print(name, res["variants"][name], flush=True)
        (OUT / "ablation_short_text.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


def selective_threshold(P: np.ndarray, y_idx: np.ndarray, target_error: float = TARGET_ERROR) -> dict:
    """Smallest probability threshold tau such that the error rate among inputs with max-prob >= tau
    is <= target_error on validation. Returns the threshold and its risk-coverage curve."""
    conf = P.max(axis=1); ok = P.argmax(axis=1) == y_idx
    order = np.argsort(-conf)
    cum_err = np.cumsum(~ok[order]) / np.arange(1, len(ok) + 1)
    feasible = np.where(cum_err <= target_error)[0]
    tau = float(conf[order][feasible.max()]) if len(feasible) else 1.0
    curve = []
    for t in (0.0, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95):
        m = conf >= t
        curve.append({"threshold": t, "coverage": round(float(m.mean()), 4),
                      "accuracy_accepted": round(float(ok[m].mean()), 4) if m.any() else None})
    return {"tau": round(tau, 4), "target_error": target_error, "coverage_at_tau": round(float((conf >= tau).mean()), 4),
            "risk_coverage": curve}


def cmd_final(args) -> None:
    feature, kind = (args.feature, args.kind) if args.feature else selected()
    d = load_data()
    Xtxt, y = build_train(d)
    feat = Featurizer(feature)
    X = feat.fit_transform(Xtxt)
    vr, vw = d["val_real"], d["val_windows"]
    Xv = feat.transform([r["text"] for r in vr]); Xw = feat.transform([r["text"] for r in vw])
    yv = [r["label"] for r in vr]; yw = [r["label"] for r in vw]
    grid = {"logreg": [3.0, 10.0, 30.0], "linear_svm": [0.1, 0.5, 1.0], "complement_nb": [0.03, 0.1, 0.3]}[kind]
    sweep, best = {}, None
    for c in grid:
        t = time.time()
        clf = make_clf(kind, c).fit(X, y)
        a, b = evaluate_split(clf, Xv, yv), evaluate_split(clf, Xw, yw)
        s = round((a["macro_f1"] + b["macro_f1"]) / 2, 4)
        sweep[str(c)] = {"selection_score": s, "val_real_macro_f1": a["macro_f1"], "val_windows_macro_f1": b["macro_f1"],
                         "fit_seconds": round(time.time() - t, 1)}
        print(kind, c, sweep[str(c)], flush=True)
        if best is None or s > best[0]:
            best = (s, c, clf)
    _, c_best, clf = best
    classes = list(clf.classes_)
    # temperature scaling on validation (real + windows)
    Sv = np.vstack([scores(clf, Xv), scores(clf, Xw)])
    yi = np.array([classes.index(l) for l in yv + yw])
    T = fit_temperature(Sv, yi)
    P_raw = softmax(Sv, 1.0); P_cal = softmax(Sv, T)
    cal_val = {"uncalibrated_softmax": C.calibration(P_raw.max(1), P_raw.argmax(1) == yi),
               "temperature_scaled": C.calibration(P_cal.max(1), P_cal.argmax(1) == yi)}
    for c_ in cal_val.values():
        c_.pop("reliability", None)
    thr = selective_threshold(P_cal, yi)
    # Dedicated short-input threshold: inputs of <= 3 words (validation windows + short real sentences)
    nw = np.array([r["n_words"] for r in vr] + [r["n_words"] for r in vw])
    short = nw <= 3
    thr_short = selective_threshold(P_cal[short], yi[short])
    thr_long = selective_threshold(P_cal[~short], yi[~short])
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump({"featurizer": feat, "clf": clf, "classes": classes}, MODEL_DIR / "sentence_lid_v2.joblib", compress=3)
    meta = {
        "model_id": "lid-sentence-v2.0", "feature": feature, "classifier": kind, "hyperparameter": c_best,
        "classes": classes, "temperature": round(T, 5), "abstain_threshold": thr["tau"],
        "thresholds": {"short": thr_short["tau"], "long": thr_long["tau"]},
        "abstain_rule": f"uncertain if calibrated max probability < tau (tau: smallest value with validation error "
                        f"<= {TARGET_ERROR:.0%} among accepted inputs; separate tau for inputs of <= 3 words)",
        "C_sweep": sweep, "validation_calibration": cal_val,
        "threshold_selection": {"pooled": thr, "short_le3_words": thr_short, "long_gt3_words": thr_long},
        "train_counts": {p: counts(d[p]) for p in ("real", "windows", "lex")}, "n_features": X.shape[1],
        "trained_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "seed": C.SEED,
        "dataset_manifest_sha256": C.sha256_file(C.PROCESSED / "manifest.json"),
    }
    (MODEL_DIR / "sentence_lid_v2.meta.json").write_text(json.dumps(meta, indent=1, default=str), encoding="utf-8")
    (OUT / "final_sentence.json").write_text(json.dumps(meta, indent=1, default=str), encoding="utf-8")
    print("saved", feature, kind, c_best, "T", T, "tau", thr["tau"])


# ------------------------------------------------------------------ word model
WORD_CAP = 100_000


EN_WORD_AUG_MIN = 3


def english_word_augmentation(words: list[dict]) -> list[dict]:
    """English words from the clean Tatoeba TRAINING sentences (count >= EN_WORD_AUG_MIN), excluding every string
    in the word-level val/test splits. Needed because the word data's English strings are hash-split, so very common
    words ('the', 'today') can be absent from the word training split while romanized Indic lexicons contain them."""
    held = {w["word"] for w in words if w["split"] in ("val", "test")}
    sents = [r for r in C.read_jsonl_gz(C.PROCESSED / "sentences.jsonl.gz")
             if r["split"] == "train" and r["label"] == "en" and r["clean"]]
    c = Counter(w.lower() for r in sents for w in latin_words(r["text"]) if w.isalpha())
    return [{"word": w, "labels": ["en"], "human_attested": True, "named_entity": False, "split": "train",
             "augmented_from": "tatoeba-train-sentences"} for w, n in c.items() if n >= EN_WORD_AUG_MIN and w not in held]


def word_data():
    words = C.read_jsonl_gz(C.PROCESSED / "words.jsonl.gz")
    rng = np.random.default_rng(C.SEED)
    words = words + [w for w in english_word_augmentation(words)
                     if w["word"] not in {x["word"] for x in words if x["split"] == "train" and x["labels"] == ["en"]}]
    out = {}
    for split in ("train", "val", "test"):
        rows = [w for w in words if w["split"] == split and len(w["labels"]) == 1 and not w["named_entity"]]
        if split == "train":   # cap per class; human-attested first
            by = defaultdict(list)
            for w in rows:
                by[w["labels"][0]].append(w)
            rows = []
            for lab, ws in by.items():
                ws.sort(key=lambda w: (not w["human_attested"], rng.random()))
                rows += ws[:WORD_CAP]
        out[split] = rows
    return out


def cmd_word(args) -> None:
    wd = word_data()
    tr, va = wd["train"], [w for w in wd["val"] if w["human_attested"]]
    res = {"train_counts": dict(Counter(w["labels"][0] for w in tr)), "val_n": len(va), "classifiers": {}}
    feat = Featurizer("char15")
    X = feat.fit_transform([w["word"] for w in tr]); y = np.array([w["labels"][0] for w in tr], dtype=object)
    Xv = feat.transform([w["word"] for w in va]); yv = [w["labels"][0] for w in va]
    best = None
    for kind, c in (("logreg", 3.0), ("linear_svm", 0.3), ("complement_nb", 0.1)):
        t = time.time()
        clf = make_clf(kind, c).fit(X, y)
        r = evaluate_split(clf, Xv, yv)
        res["classifiers"][kind] = {"C_or_alpha": c, "fit_seconds": round(time.time() - t, 1),
                                    **{k: r[k] for k in ("n", "accuracy", "macro_f1", "per_class")}}
        print("word", kind, r["macro_f1"], flush=True)
        if best is None or r["macro_f1"] > best[0]:
            best = (r["macro_f1"], kind, c, clf)
    _, kind, c, clf = best
    classes = list(clf.classes_)
    S = scores(clf, Xv); yi = np.array([classes.index(l) for l in yv])
    T = fit_temperature(S, yi)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump({"featurizer": feat, "clf": clf, "classes": classes}, MODEL_DIR / "word_lid_v2.joblib", compress=3)
    meta = {"model_id": "lid-word-v2.0", "feature": "char15", "classifier": kind, "hyperparameter": c,
            "classes": classes, "temperature": round(T, 5), "benchmark": res, "trained_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "seed": C.SEED, "train_cap_per_class": WORD_CAP,
            "english_augmentation": f"Tatoeba training-sentence words with count >= {EN_WORD_AUG_MIN}, minus word val/test strings"}
    (MODEL_DIR / "word_lid_v2.meta.json").write_text(json.dumps(meta, indent=1, default=str), encoding="utf-8")
    (OUT / "final_word.json").write_text(json.dumps(meta, indent=1, default=str), encoding="utf-8")
    print("saved word model", kind, c, "T", T)


# ------------------------------------------------------------- context lambda
def val_codemix(per_lang: int = 400) -> list[dict]:
    """SYNTHETIC validation code-mixed sentences, same recipe as build_datasets.codemix_synthetic but from
    the VALIDATION split (Dakshina val sentences, English validation words). Used only to pick lambda."""
    rng = np.random.default_rng(C.SEED + 7)
    sents = C.read_jsonl_gz(C.PROCESSED / "sentences.jsonl.gz")
    words = C.read_jsonl_gz(C.PROCESSED / "words.jsonl.gz")
    en_val = sorted(w["word"] for w in words if w["split"] == "val" and w["labels"] == ["en"] and len(w["word"]) >= 3)
    en_lex = english_lexicon([r["text"] for r in sents if r["split"] == "train" and r["label"] == "en"])
    out = []
    for lang in ("kn", "ta", "ml", "te"):
        cands = [r for r in sents if r["split"] == "val" and r["source"] == "dakshina" and r["form"] == "romanized"
                 and r["fine_label"] == lang]
        for j in rng.permutation(len(cands)):
            ws = [w for w in latin_words(cands[j]["text"]) if w.isalpha()][:12]
            if len(ws) < 3:
                continue
            toks, gold = [], []
            for w in ws:
                if rng.random() < 0.3:
                    toks.append(en_val[int(rng.integers(len(en_val)))]); gold.append("en")
                else:
                    toks.append(w); gold.append(None if w.lower() in en_lex else lang)
            out.append({"text": " ".join(toks), "gold": gold})
            if sum(1 for o in out if o["gold"] and lang in o["gold"]) >= per_lang:
                break
    return out


def cmd_tune_context(args) -> None:
    sys.path.insert(0, str(C.ROOT / "backend"))
    from nlp_lab.lid_v2 import LIDv2
    en_lex = sorted(load_data()["en_lex"])
    (MODEL_DIR / "english_lexicon.json").write_text(json.dumps({
        "source": "Tatoeba English TRAINING sentences (clean), lowercase alphabetic words with count >= 10",
        "min_count": EN_LEX_MIN, "words": en_lex}, indent=0), encoding="utf-8")
    lid = LIDv2.load(MODEL_DIR)
    data = val_codemix()
    res = {"n_sentences": len(data), "synthetic": True, "grid": {}}
    best = None
    grid = [(lam, beta) for lam in (0.0, 0.1, 0.2, 0.3, 0.5, 0.7) for beta in (1.0, 3.0, 10.0, 30.0, 100.0, 300.0, 1000.0)]
    for lam, beta in grid:
        lid.lam, lid.beta = lam, beta
        g, p = [], []
        for e, tags in zip(data, lid.tag_batch([e["text"] for e in data])):
            for gl, t in zip(e["gold"], tags):
                if gl:
                    g.append(gl); p.append(t["label"])
        m = C.classification_metrics(g, p, LABELS)
        key = f"lambda={lam},beta={beta}"
        res["grid"][key] = {"token_accuracy": m["accuracy"], "token_macro_f1": m["macro_f1"]}
        print(key, res["grid"][key], flush=True)
        if best is None or m["macro_f1"] > best[0]:
            best = (m["macro_f1"], lam, beta)
    res["selected_lambda"], res["selected_beta"] = best[1], best[2]
    meta_p = MODEL_DIR / "sentence_lid_v2.meta.json"
    meta = json.loads(meta_p.read_text(encoding="utf-8"))
    meta["context_lambda"] = best[1]
    meta["english_lexicon_beta"] = best[2]
    meta["context_lambda_selection"] = res
    meta_p.write_text(json.dumps(meta, indent=1, default=str), encoding="utf-8")
    (OUT / "context_lambda.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("selected lambda", best[1], "beta", best[2])


# ---------------------------------------------------------------- test predictions
def cmd_predict_test(args) -> None:
    sys.path.insert(0, str(C.ROOT / "backend"))
    from nlp_lab.lid_v2 import LIDv2
    lid = LIDv2.load(MODEL_DIR)
    sents = [r for r in C.read_jsonl_gz(C.PROCESSED / "sentences.jsonl.gz") if r["split"] == "test"]
    variants = C.read_jsonl_gz(C.PROCESSED / "spelling_variants_test.jsonl.gz")
    cm = C.read_jsonl_gz(C.PROCESSED / "codemix_synthetic_test.jsonl.gz")
    t0 = time.time()
    out = []
    for kind, rows in (("sentence", sents), ("spelling_variant", variants)):
        for r, p in zip(rows, lid.identify_batch([r["text"] for r in rows])):
            out.append({"kind": kind, "id": r["id"], "pred_raw": p["label"], "pred": p["forced_label"] or "unknown",
                        "conf": p["probability"], "uncertain": p["status"] != "predicted",
                        "decision_source": p["decision_source"]})
    lat = lid.latency_benchmark([r["text"] for r in sents[:2000]])
    for e, tags in zip(cm, lid.tag_batch([e["text"] for e in cm])):
        assert [t["token"] for t in tags] == [t["token"] for t in e["tokens"]]
        out.append({"kind": "token_tags", "id": e["id"], "pred_raw": [t["label"] for t in tags],
                    "conf": [t["probability"] for t in tags], "uncertain": [t["uncertain"] for t in tags]})
    words = [w for w in C.read_jsonl_gz(C.PROCESSED / "words.jsonl.gz") if w["split"] == "test"]
    for w, p in zip(words, lid.word_probs_batch([w["word"] for w in words])):
        pred = max(p, key=p.get)
        out.append({"kind": "word", "id": w["word"], "pred_raw": pred, "pred": pred, "conf": round(p[pred], 5)})
    tw = load_data()["test_windows"]
    for i, (r, p) in enumerate(zip(tw, lid.identify_batch([r["text"] for r in tw]))):
        out.append({"kind": "test_window", "id": f"win:{i}", "gold": r["label"], "pred_raw": p["label"],
                    "pred": p["forced_label"] or "unknown", "conf": p["probability"], "uncertain": p["status"] != "predicted",
                    "n_words": r["n_words"], "parent_id": r["parent_id"]})
    n = C.write_jsonl_gz(C.RESULTS / "predictions_v2.0.jsonl.gz", out)
    (OUT / "latency_v2.0.json").write_text(json.dumps(lat, indent=1), encoding="utf-8")
    print(f"v2.0: wrote {n} predictions in {time.time() - t0:.0f}s; latency {lat}")


def main() -> None:
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("bench"); p.add_argument("--feature", required=True)
    p.add_argument("--kinds", default="complement_nb,linear_svm,logreg")
    for name in ("ablate", "final"):
        p = sp.add_parser(name); p.add_argument("--feature"); p.add_argument("--kind")
    sp.add_parser("word"); sp.add_parser("predict-test"); sp.add_parser("tune-context")
    a = ap.parse_args()
    {"bench": cmd_bench, "ablate": cmd_ablate, "final": cmd_final, "word": cmd_word,
     "predict-test": cmd_predict_test, "tune-context": cmd_tune_context}[a.cmd](a)


if __name__ == "__main__":
    main()
