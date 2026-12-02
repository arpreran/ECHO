"""Stage 3 (E0): reproduce and extend the v1 sentiment baseline. No model artifacts are written.

    E:\\ECHO\\.venv\\Scripts\\python experiments\\sentiment_v2_research\\stage3\\baseline_eval.py

1. Loads the six v1 models (worktree copies, byte-identical to production; hashes checked against the Stage 2
   manifest) and re-scores DravidianCodeMix dev/test exactly as experiments/run_sentiment.py did; the stored
   metadata metrics must match to 4 decimals.
2. Reproduction refit: re-fits each deployed (config, C) on train in memory and compares predictions with the
   pickled model (pipeline reproducibility check for Stage 4 controls). Nothing is saved.
3. Adds metrics production never computed: balanced accuracy, weighted F1, bootstrap CI, ECE/Brier/NLL (LR),
   coverage-risk (LR probability, SVM margin), per-script slices, and the stricter Stage 2 test cleaning.
4. Kannada candidate (UNFROZEN; results PROVISIONAL): strict and lenient, 3-class + mixed separately, per category,
   per script, per length, 350-row subset, factual-neutral false-polarity rate, LID routing outcome.
5. IndicSentiment kn/ta/ml (supplementary, binary, out-of-domain): polar accuracy/macro-F1 and neutral share.
Writes experiments/sentiment_v2_research/stage3/results/baseline_v1.json and per-row candidate predictions.
"""
from __future__ import annotations

import csv, hashlib, io, json, sys, time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "experiments" / "sentiment_v2_research" / "stage2"))
import joblib  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import (accuracy_score, balanced_accuracy_score, confusion_matrix, f1_score,  # noqa: E402
                             precision_recall_fscore_support)

from nlp_lab.data import clean_for_sentiment, load_all  # noqa: E402
from nlp_lab.lid import LIDSystem  # noqa: E402
from nlp_lab.paths import MODELS_DIR, RESULTS_DIR, SEED  # noqa: E402
from nlp_lab.sentiment import CLASSES, make_classifier, make_features, prepare  # noqa: E402
from leakage_audit import NEAR, Index, key  # noqa: E402

OUT = Path(__file__).resolve().parent / "results"
MANIFEST = ROOT / "docs" / "sentiment_v2" / "stage2" / "DATASET_INTEGRITY_MANIFEST.json"
CAND = ROOT / "datasets" / "gold" / "kn_sentiment_gold_candidate_v1.0.csv"
CAND_SHA = "1ac2434d1a074398c4155601e717772bc6af6b67dbe633c885c10e8625b23643"
LANGS, KINDS = ["kn", "ta", "ml"], ["logreg", "linear_svm"]
FACTUAL_NEUTRAL_CATS = {"neutral_factual_everyday", "neutral_formal", "factual_event_polarity"}
N_BOOT = 1000
rng = np.random.default_rng(SEED)


def r4(x) -> float:
    return round(float(x), 4)


def metrics(y, p, labels=CLASSES) -> dict:
    y, p = np.asarray(y), np.asarray(p)
    pr, rc, f1, sup = precision_recall_fscore_support(y, p, labels=labels, zero_division=0)
    return {"n": int(len(y)), "accuracy": r4(accuracy_score(y, p)) if len(y) else None,
            "macro_precision": r4(pr.mean()), "macro_recall": r4(rc.mean()), "macro_f1": r4(f1.mean()),
            "weighted_f1": r4(f1_score(y, p, labels=labels, average="weighted", zero_division=0)),
            "balanced_accuracy": r4(balanced_accuracy_score(y, p)) if len(set(y)) > 1 else None,
            "per_class": {c: {"precision": r4(a), "recall": r4(b), "f1": r4(d), "support": int(s)}
                          for c, a, b, d, s in zip(labels, pr, rc, f1, sup)},
            "confusion_matrix": {"labels": list(labels), "rows_true_cols_pred": confusion_matrix(y, p, labels=labels).tolist()}}


def boot_ci(y, p, labels=CLASSES, n=N_BOOT) -> list[float]:
    y, p = np.asarray(y), np.asarray(p)
    vals = [f1_score(y[s], p[s], labels=labels, average="macro", zero_division=0)
            for s in (rng.integers(0, len(y), len(y)) for _ in range(n))]
    return [r4(np.percentile(vals, 2.5)), r4(np.percentile(vals, 97.5))]


def calibration(y, proba: np.ndarray, classes: list[str], bins: int = 15) -> dict:
    y = np.asarray(y)
    idx = np.array([classes.index(t) for t in y])
    conf, pred = proba.max(1), proba.argmax(1)
    correct = (pred == idx).astype(float)
    edges = np.linspace(0, 1, bins + 1)
    ece, table = 0.0, []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            ece += m.mean() * abs(correct[m].mean() - conf[m].mean())
            table.append({"bin": [r4(lo), r4(hi)], "n": int(m.sum()), "accuracy": r4(correct[m].mean()), "confidence": r4(conf[m].mean())})
    onehot = np.eye(len(classes))[idx]
    return {"ece_15bin_top_label": r4(ece), "brier_multiclass": r4(((proba - onehot) ** 2).sum(1).mean()),
            "nll": r4(-np.log(np.clip(proba[np.arange(len(idx)), idx], 1e-12, 1)).mean()),
            "mean_confidence": r4(conf.mean()), "accuracy": r4(correct.mean()), "reliability": table}


def coverage_risk(y, pred, score) -> dict:
    order = np.argsort(-np.asarray(score), kind="stable")
    err = (np.asarray(pred)[order] != np.asarray(y)[order]).astype(float)
    n = len(err)
    risk = np.cumsum(err) / np.arange(1, n + 1)
    cov = np.arange(1, n + 1) / n
    out = {"aurc": r4(risk.mean()), "full_coverage_risk": r4(risk[-1])}
    for c in (0.5, 0.8):
        out[f"risk_at_coverage_{c}"] = r4(risk[int(np.ceil(c * n)) - 1])
    for target in (0.10, 0.20):
        ok = np.where(risk <= target)[0]
        out[f"max_coverage_at_risk_{target}"] = r4(cov[ok.max()]) if len(ok) else 0.0
    return out


def scores(model, X):
    s = model.clf.decision_function(X)
    pred = np.array(model.classes)[s.argmax(1)]
    if hasattr(model.clf, "predict_proba"):
        proba = model.clf.predict_proba(X)
        return pred, proba, proba.max(1), "LR max probability"
    srt = np.sort(s, 1)
    return pred, None, srt[:, -1] - srt[:, -2], "SVM top-2 decision margin"


def full_eval(model, X, y, text_type) -> dict:
    pred, proba, conf, conf_name = scores(model, X)
    m = metrics(y, pred)
    m["macro_f1_ci95"] = boot_ci(y, pred)
    m["by_text_type"] = {tt: metrics(np.asarray(y)[msk], pred[msk]) for tt in ("romanized", "native", "mixed_script")
                         if (msk := (np.asarray(text_type) == tt)).sum() >= 20}
    m["coverage_risk"] = {"score": conf_name, **coverage_risk(y, pred, conf)}
    if proba is not None:
        m["calibration"] = calibration(y, proba, model.classes)
    return m, pred


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    res: dict = {"stage": "3 / E0 baseline", "seed": SEED, "notes": [
        "v1 models are the worktree copies of the production artifacts; hashes checked against the Stage 2 manifest.",
        "kn DravidianCodeMix test is DEVELOPMENT-CONTAMINATED (decision D2): reported, not a primary benchmark.",
        "Kannada candidate is UNFROZEN (decision D1 pending second annotator): candidate results are PROVISIONAL.",
        "IndicSentiment is binary, translated and 13-way parallel: supplementary out-of-domain evidence only."]}

    # ---------------------------------------------------------------- artifacts
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    prod = {Path(f["path"]).name: f["sha256"] for g, fs in man["groups"].items() if g.startswith("production sentiment models") for f in fs}
    models, art = {}, {}
    for lang in LANGS:
        for kind in KINDS:
            p = MODELS_DIR / "sentiment" / f"{lang}_{kind}.joblib"
            h = sha(p)
            art[f"{lang}_{kind}"] = {"sha256": h, "matches_production_manifest": h == prod.get(p.name)}
            if h != prod.get(p.name):
                raise SystemExit(f"{p} differs from the production manifest")
            models[(lang, kind)] = joblib.load(p)
    res["artifacts"] = art
    print("artifacts ok", flush=True)

    # ---------------------------------------------------------------- DCM
    lid = LIDSystem.load()                      # same as run_sentiment.py (features were built this way)
    raw = load_all()
    df, _ = clean_for_sentiment(raw)
    print("preparing views ...", flush=True)
    df = pd.concat([df.reset_index(drop=True), prepare(df.text.tolist(), lid)], axis=1)
    dcm = {}
    for lang in LANGS:
        d = df[df.lang == lang]
        tr, dv, te = (d[d.split == s] for s in ("train", "dev", "test"))
        # stricter Stage 2 cleaning of test: drop rows whose strong key is in train/dev or that near-duplicate train
        trk = set(tr.text.map(key)) | set(dv.text.map(key))
        idx = Index(tr.text.tolist())
        strict = np.array([(key(t) not in trk) and idx.best(t)[0] < NEAR for t in te.text])
        out = {"n_train": len(tr), "n_dev": len(dv), "n_test": len(te), "n_test_strict": int(strict.sum()),
               "majority_baseline_test": metrics(te.label, [tr.label.value_counts().idxmax()] * len(te))}
        for kind in KINDS:
            m = models[(lang, kind)]
            Xdv, Xte = m.features.transform(dv), m.features.transform(te)
            dev_f1 = r4(f1_score(dv.label, m.clf.predict(Xdv), average="macro"))
            test_m, pred = full_eval(m, Xte, te.label.values, te.text_type.values)
            stored = m.meta["test_metrics"]
            repro = {k: {"stored": stored[k], "recomputed": test_m[k], "match": stored[k] == test_m[k]}
                     for k in ("accuracy", "macro_precision", "macro_recall", "macro_f1")}
            repro["dev_macro_f1"] = {"stored": m.meta["dev_macro_f1"], "recomputed": dev_f1, "match": m.meta["dev_macro_f1"] == dev_f1}
            repro["confusion_matrix_match"] = stored["confusion_matrix"] == test_m["confusion_matrix"]["rows_true_cols_pred"]
            # in-memory refit of the deployed (config, C): pipeline reproducibility; not saved
            ft = make_features(m.config)
            clf = make_classifier(kind, m.meta["C"]).fit(ft.fit_transform(tr), tr.label)
            pred_refit = clf.predict(ft.transform(te))
            repro["refit_identical_test_predictions"] = r4((pred_refit == pred).mean())
            repro["refit_test_macro_f1"] = r4(f1_score(te.label, pred_refit, average="macro"))
            strict_m = metrics(te.label.values[strict], pred[strict])
            strict_m["macro_f1_ci95"] = boot_ci(te.label.values[strict], pred[strict])
            out[kind] = {"config": m.config, "C": m.meta["C"], "reproduction": repro, "dev_macro_f1": dev_f1,
                         "test": test_m, "test_strict_cleaning": strict_m}
            print(f"{lang} {kind:10s} test mF1 {test_m['macro_f1']} (stored {stored['macro_f1']}) strict {strict_m['macro_f1']} "
                  f"refit-identical {repro['refit_identical_test_predictions']}", flush=True)
        out["test_status"] = "DEVELOPMENT-CONTAMINATED (D2)" if lang == "kn" else "clean (used once per final model)"
        dcm[lang] = out
    res["dravidiancodemix"] = dcm

    # ---------------------------------------------------------------- Kannada candidate (PROVISIONAL)
    if sha(CAND) != CAND_SHA:
        raise SystemExit("candidate hash changed")
    cand = list(csv.DictReader(io.StringIO(CAND.read_bytes().decode("utf-8-sig"), newline="")))
    alpha = json.loads((RESULTS_DIR / "short_text_lid.json").read_text(encoding="utf-8"))["selected_alpha"]
    lid_srv = LIDSystem.load(short_text_alpha=alpha)    # the service's LID, for the production inference path
    gold = np.array([r["adjudicated_label"] for r in cand]); alt = np.array([r["acceptable_alternative"] for r in cand])
    cats = np.array([r["category"] for r in cand]); script = np.array([r["script"] for r in cand])
    lengths = np.array([r["length_bucket"] for r in cand]); owner = np.array([r["source"] == "project_owner_manual_test" for r in cand])
    route = []
    for r in cand:
        ident = lid_srv.identify(r["text"])
        base = ident["primary_language"].replace("_rom", "")
        route.append(base if base in LANGS else f"unsupported:{ident['primary_language']}")
    route = np.array(route)
    kc, rows_out = {}, [{"id": r["id"], "category": r["category"], "script": r["script"], "gold": r["adjudicated_label"],
                         "alternative": r["acceptable_alternative"], "lid_v1_route": rt} for r, rt in zip(cand, route)]
    three = gold != "mixed"
    for kind in KINDS:
        m = models[("kn", kind)]
        preds = [m.predict(r["text"], lid_srv) for r in cand]       # exact production path, language forced to kn
        pred = np.array([p["label"] for p in preds])
        conf = np.array([p["confidence"] if p["confidence"] is not None else p["margin"] for p in preds])
        X = m.features.transform(prepare([r["text"] for r in cand], lid))
        same_batch = r4((np.array(m.classes)[m.clf.decision_function(X).argmax(1)] == pred).mean())
        lenient_gold = np.where(pred == alt, pred, gold)
        ent = {"inference_path": "SentimentModel.predict (production), language forced to kn",
               "batch_vs_production_path_agreement": same_batch,
               "strict_3class_excl_mixed": {**metrics(gold[three], pred[three]), "macro_f1_ci95": boot_ci(gold[three], pred[three])},
               "lenient_3class_excl_mixed": {**metrics(lenient_gold[three], pred[three]),
                                             "rule": "prediction == acceptable_alternative counts as correct"},
               "strict_3class_350_without_owner_rows": metrics(gold[three & ~owner], pred[three & ~owner]),
               "four_class_view": {**metrics(gold, pred, labels=CLASSES + ["mixed"]), "note": "v1 cannot output mixed; mixed recall is 0 by construction"},
               "mixed_rows_predicted_as": dict(Counter(pred[~three])),
               "factual_neutral_false_polarity": {
                   "rows": int(((gold == "neutral") & np.isin(cats, list(FACTUAL_NEUTRAL_CATS))).sum()),
                   "rate": r4(np.isin(pred[(gold == "neutral") & np.isin(cats, list(FACTUAL_NEUTRAL_CATS))], ["positive", "negative"]).mean()),
                   "by_category": {c: r4(np.isin(pred[(gold == "neutral") & (cats == c)], ["positive", "negative"]).mean()) for c in sorted(FACTUAL_NEUTRAL_CATS)}},
               "all_neutral_recall": r4((pred[gold == "neutral"] == "neutral").mean()),
               "per_category": {c: {"n": int((cats == c).sum()), "strict_acc": r4((pred[cats == c] == gold[cats == c]).mean()),
                                    "lenient_acc": r4(((pred[cats == c] == gold[cats == c]) | (pred[cats == c] == alt[cats == c])).mean()),
                                    "pred": dict(Counter(pred[cats == c])), "gold": dict(Counter(gold[cats == c]))} for c in sorted(set(cats))},
               "per_script_3class": {s: metrics(gold[three & (script == s)], pred[three & (script == s)]) for s in ("native", "romanized", "mixed_script")},
               "per_length_3class": {b: metrics(gold[three & (lengths == b)], pred[three & (lengths == b)]) for b in sorted(set(lengths))},
               "coverage_risk_3class": coverage_risk(gold[three], pred[three], conf[three])}
        if kind == "logreg":
            proba = np.array([[p["probabilities"][c] for c in m.classes] for p in preds])
            ent["calibration_3class"] = calibration(gold[three], proba[three], m.classes)
        kc[kind] = ent
        for row, p, c in zip(rows_out, pred, conf):
            row[f"pred_{kind}"] = p; row[f"conf_{kind}"] = r4(c)
        print(f"candidate {kind}: strict mF1 {ent['strict_3class_excl_mixed']['macro_f1']} lenient {ent['lenient_3class_excl_mixed']['macro_f1']} "
              f"factual-neutral false polarity {ent['factual_neutral_false_polarity']['rate']}", flush=True)
    kc["lid_v1_routing"] = {"counts": dict(Counter(route)), "routed_to_kn": r4((route == "kn").mean()),
                            "by_script": {s: dict(Counter(route[script == s])) for s in ("native", "romanized", "mixed_script")}}
    kc["status"] = "PROVISIONAL: candidate UNFROZEN; second annotation of 70 contested rows pending (D1)"
    kc["candidate_sha256"] = CAND_SHA
    res["kn_candidate"] = kc
    with open(OUT / "baseline_v1_candidate_predictions.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows_out[0])); w.writeheader(); w.writerows(rows_out)

    # ---------------------------------------------------------------- IndicSentiment (binary, OOD)
    isent = {}
    for lang in LANGS:
        for split in ("validation", "test"):
            p = ROOT / "datasets" / "downloads" / f"indicsentiment_{lang}" / f"{lang}_{split}.jsonl"
            rows = [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
            rows = [r for r in rows if r["LABEL"] in ("Positive", "Negative") and (r["INDIC REVIEW"] or "").strip()]
            y = np.array([r["LABEL"].lower() for r in rows])
            V = prepare([r["INDIC REVIEW"] for r in rows], lid)
            for kind in KINDS:
                m = models[(lang, kind)]
                s = m.clf.decision_function(m.features.transform(V))
                cl = list(m.classes)
                three_pred = np.array(cl)[s.argmax(1)]
                polar = np.where(s[:, cl.index("positive")] >= s[:, cl.index("negative")], "positive", "negative")
                isent[f"{lang}_{split}_{kind}"] = {
                    "file_sha256": sha(p), "n": len(y),
                    "polar_2class": {**metrics(y, polar, labels=["negative", "positive"]), "macro_f1_ci95": boot_ci(y, polar, labels=["negative", "positive"])},
                    "three_class_prediction_share": {c: r4((three_pred == c).mean()) for c in cl},
                    "three_class_accuracy_neutral_counted_wrong": r4((three_pred == y).mean())}
            print(f"IndicSentiment {lang} {split}: LR polar mF1 {isent[f'{lang}_{split}_logreg']['polar_2class']['macro_f1']} "
                  f"neutral share {isent[f'{lang}_{split}_logreg']['three_class_prediction_share']['neutral']}", flush=True)
    res["indicsentiment"] = isent
    res["seconds"] = round(time.time() - t0, 1)
    (OUT / "baseline_v1.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("->", (OUT / "baseline_v1.json").relative_to(ROOT), res["seconds"], "s")


if __name__ == "__main__":
    main()
