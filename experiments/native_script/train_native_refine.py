"""Native-script language refinement: Hindi vs Marathi (Devanagari) and Urdu vs Sindhi (Arabic script).

    E:\\ECHO\\.venv\\Scripts\\python experiments\\native_script\\train_native_refine.py

Why: ECHO's native-script decision is a Unicode-block rule (backend/nlp_lab/script.py). It cannot separate two
languages that share a script, so native Marathi is reported as Hindi and native Sindhi as Urdu (measured: 0/200
correct, experiments/results/audit_platform_2026-12-02/language_matrix.json).

Data (Dakshina v1.0, CC BY-SA 4.0 -> research use; see docs/sentiment_v2/stage3/DAKSHINA_LICENCE_NOTE.md):
  train  native sentences of the rejoined DEV split (90% by a stable hash) + native words of the lexicon TRAIN split
  val    the other 10% of the DEV sentences       -> C, temperature T, abstention threshold tau
  test   native sentences of the rejoined TEST split (used once) + 1-3-word windows of them + lexicon TEST words
Model: character 1-5-gram TF-IDF (word-bounded) + Logistic Regression, one binary model per shared script.
Leakage guard: normalised-key overlap between train and val/test is removed from val/test and reported.
Writes models/native_script/v1/{deva,arab}.joblib and experiments/results/native_script/v1.json.
"""
from __future__ import annotations

import hashlib, json, random, sys, time, unicodedata
from pathlib import Path

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parents[2]
DAK = ROOT / "datasets" / "raw" / "dakshina_v1.0_full" / "dakshina_dataset_v1.0"
MODEL_DIR = ROOT / "models" / "native_script" / "v1"
OUT = ROOT / "experiments" / "results" / "native_script" / "v1.json"
PAIRS = {"deva": ("hi", "mr"), "arab": ("ur", "sd")}
SEED, TARGET_ERR = 42, 0.05


def norm(t: str) -> str:
    return " ".join(unicodedata.normalize("NFC", t).split())


def bucket(t: str) -> int:
    return int(hashlib.sha256(t.encode("utf-8")).hexdigest()[:8], 16) % 100


def lines(p: Path) -> list[str]:
    return [norm(l) for l in open(p, encoding="utf-8") if l.strip()]


def lex(lang: str, split: str) -> list[str]:
    out = []
    for l in open(DAK / lang / "lexicons" / f"{lang}.translit.sampled.{split}.tsv", encoding="utf-8"):
        w = l.split("\t")[0].strip()
        if w:
            out.append(norm(w))
    return sorted(set(out))


def windows(sents: list[str], rng: random.Random, n: int) -> list[str]:
    out = []
    for s in rng.sample(sents, min(n, len(sents))):
        w = s.split()
        k = rng.randint(1, min(3, len(w)))
        i = rng.randint(0, len(w) - k)
        out.append(" ".join(w[i:i + k]))
    return out


def softmax_bin(z, T):
    p = 1 / (1 + np.exp(-z / T))
    return np.stack([1 - p, p], 1)


def fit_T(z, y):
    grid = np.exp(np.linspace(np.log(0.05), np.log(20), 200))
    nll = [-np.mean(np.log(np.clip(softmax_bin(z, T)[np.arange(len(y)), y], 1e-12, 1))) for T in grid]
    return float(grid[int(np.argmin(nll))])


def tau_for(conf, correct, target):
    order = np.argsort(-conf)
    c, ok = conf[order], correct[order].astype(float)
    risk = 1 - np.cumsum(ok) / np.arange(1, len(c) + 1)
    feas = np.where(risk <= target)[0]
    return float(c[feas.max()]) if len(feas) else 1.0


def evaluate(pipe, T, tau, X, y, classes, tau_short=None):
    z = pipe.decision_function(X)
    p = softmax_bin(z, T)
    pred = p.argmax(1)
    conf = p.max(1)
    th = np.array([tau_short if (tau_short is not None and len(x.split()) <= 3) else tau for x in X])
    keep = conf >= th
    return {"n": len(y), "accuracy": round(float(accuracy_score(y, pred)), 4), "macro_f1": round(float(f1_score(y, pred, average="macro")), 4),
            "confusion_matrix": {"labels": list(classes), "rows_true_cols_pred": confusion_matrix(y, pred).tolist()},
            "coverage_at_tau": round(float(keep.mean()), 4),
            "selective_accuracy": round(float((pred[keep] == y[keep]).mean()), 4) if keep.any() else None}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    MODEL_DIR.mkdir(parents=True, exist_ok=True); OUT.parent.mkdir(parents=True, exist_ok=True)
    res = {"version": "native-script-refine-v1", "seed": SEED, "target_val_error": TARGET_ERR, "models": {},
           "protocol_note": "The short-input threshold (tau_short, fitted on validation windows) was added after a first test readout "
                            "that used only the sentence threshold; that readout had the same accuracies (thresholds do not change "
                            "labels) with ~100% coverage on short inputs. Model, C and temperature were not changed."}
    for script, (a, b) in PAIRS.items():
        data = {}
        for k, lang in enumerate((a, b)):
            dev = lines(DAK / lang / "romanized" / f"{lang}.romanized.rejoined.dev.native.txt")
            test = lines(DAK / lang / "romanized" / f"{lang}.romanized.rejoined.test.native.txt")
            tr = [s for s in dev if bucket(s) >= 10] + lex(lang, "train")
            va = [s for s in dev if bucket(s) < 10]
            data[lang] = {"train": tr, "val": va, "test": test, "test_words": lex(lang, "test")}
        train_keys = {t for lang in (a, b) for t in data[lang]["train"]}
        leak = {}
        for lang in (a, b):
            for sp in ("val", "test", "test_words"):
                before = len(data[lang][sp])
                data[lang][sp] = [t for t in data[lang][sp] if t not in train_keys]
                leak[f"{lang}/{sp}"] = before - len(data[lang][sp])
        Xtr = data[a]["train"] + data[b]["train"]; ytr = np.array([0] * len(data[a]["train"]) + [1] * len(data[b]["train"]))
        Xva = data[a]["val"] + data[b]["val"]; yva = np.array([0] * len(data[a]["val"]) + [1] * len(data[b]["val"]))
        best = None
        for C in (0.3, 1.0, 3.0, 10.0):
            pipe = make_pipeline(TfidfVectorizer(analyzer="char_wb", ngram_range=(1, 5), min_df=2, sublinear_tf=True, max_features=300_000),
                                 LogisticRegression(C=C, max_iter=2000, class_weight="balanced", random_state=SEED))
            pipe.fit(Xtr, ytr)
            f = f1_score(yva, pipe.predict(Xva), average="macro")
            print(script, "C", C, "val macro-F1", round(f, 4), flush=True)
            if best is None or f > best[0]:
                best = (f, C, pipe)
        f, C, pipe = best
        zva = pipe.decision_function(Xva)
        T = fit_T(zva, yva)
        pva = softmax_bin(zva, T)
        tau = tau_for(pva.max(1), pva.argmax(1) == yva, TARGET_ERR)
        # separate threshold for inputs of <= 3 words, fitted on 1-3-word windows of the VALIDATION sentences
        # (the ECHO LID v2 design; added after the first test readout showed short-input errors -- disclosed in v1.json)
        vrng = random.Random(SEED + 1)
        Xvw = windows(data[a]["val"], vrng, 2000) + windows(data[b]["val"], vrng, 2000)
        yvw = np.array([0] * min(2000, len(data[a]["val"])) + [1] * min(2000, len(data[b]["val"])))
        pvw = softmax_bin(pipe.decision_function(Xvw), T)
        tau_short = tau_for(pvw.max(1), pvw.argmax(1) == yvw, TARGET_ERR)
        rng = random.Random(SEED)
        sets = {"test_sentences": (data[a]["test"] + data[b]["test"], [0] * len(data[a]["test"]) + [1] * len(data[b]["test"])),
                "test_windows_1to3_words": (windows(data[a]["test"], rng, 2000) + windows(data[b]["test"], rng, 2000), [0] * 2000 + [1] * 2000),
                "test_lexicon_words": (data[a]["test_words"] + data[b]["test_words"], [0] * len(data[a]["test_words"]) + [1] * len(data[b]["test_words"]))}
        ev = {k: evaluate(pipe, T, tau, X, np.array(y), (a, b), tau_short) for k, (X, y) in sets.items()}
        bundle = {"pipeline": pipe, "classes": [a, b], "temperature": T, "tau": tau, "tau_short": tau_short, "script": script,
                  "version": "native-script-refine-v1", "trained": time.strftime("%Y-%m-%d"),
                  "training_data": "Dakshina v1.0 native sentences (rejoined dev, 90%) + lexicon train words",
                  "licence_note": "research-only: trained on Dakshina (CC BY-SA 4.0)", "test": ev}
        p = MODEL_DIR / f"{script}.joblib"
        joblib.dump(bundle, p, compress=3)
        res["models"][script] = {"classes": [a, b], "C": C, "val_macro_f1": round(f, 4), "temperature": round(T, 4), "tau": round(tau, 4), "tau_short_le3_words": round(tau_short, 4),
                                 "n_train": len(Xtr), "n_val": len(Xva), "leakage_removed": leak, "test": ev,
                                 "artifact": {"path": str(p.relative_to(ROOT)).replace("\\", "/"), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}}
        print(script, json.dumps({k: (v["accuracy"], v["macro_f1"], v["coverage_at_tau"], v["selective_accuracy"]) for k, v in ev.items()}), flush=True)
    res["seconds"] = round(time.time() - t0, 1)
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("->", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
