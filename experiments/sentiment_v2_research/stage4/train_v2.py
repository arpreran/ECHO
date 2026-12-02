"""Sentiment v2 (research): train, select on DravidianCodeMix dev, calibrate, choose abstention, evaluate once.

    E:\\ECHO\\.venv\\Scripts\\python experiments\\sentiment_v2_research\\stage4\\train_v2.py <kn|ta|ml>

Protocol (each language independently; nothing is shared across languages):
  data      DravidianCodeMix-2020 <lang>, 4 classes (Mixed_feelings -> mixed; not-<lang> excluded), cleaned like v1
            (conflicting and within-split duplicates, cross-split leakage) plus the stricter Stage 2 key
  grid      feature config {v1 deployed config, word+char+norm+lang} x cue features {off, on}
            x romanized->native augmentation {off, on} x C (3 values) x {logreg, linear_svm}
  select    per classifier: highest DEV 4-class macro-F1 (ties -> fewer additions). Test sets are not looked at.
  calibrate temperature T on DEV;  abstention tau on DEV (target selective risk 0.25, min coverage 0.5)
  evaluate  once: DCM test (4-class; and v1's exact 3-class test rows vs the v1 model, paired bootstrap),
            IndicSentiment <lang> (binary, out-of-domain), and for kn the 357-row candidate (UNFROZEN: provisional)
Augmentation uses ECHO's transliteration model (trained on Dakshina, CC BY-SA 4.0): a model selected with
augmentation is marked research-only under decision D8.
Writes models/sentiment_v2/<lang>_<kind>.joblib and experiments/sentiment_v2_research/stage4/results/<lang>.json.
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
from sklearn.metrics import balanced_accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support  # noqa: E402

from leakage_audit import key as strong_key  # noqa: E402
from nlp_lab import transliterate as T  # noqa: E402
from nlp_lab.data import canonical_raw_label, clean_for_sentiment, dedup_key, load_all  # noqa: E402
from nlp_lab.lid import LIDSystem  # noqa: E402
from nlp_lab.paths import MODELS_DIR, SEED  # noqa: E402
from nlp_lab.script import tokenize  # noqa: E402
from nlp_lab.sentiment import CLASSES, make_classifier, prepare  # noqa: E402
from nlp_lab.sentiment_v2 import CLASSES4, SentimentModelV2, choose_tau, fit_temperature, make_features_v2, prepare_v2, softmax  # noqa: E402

LANG = sys.argv[1]
C_GRID = {"logreg": [1.0, 3.0, 10.0], "linear_svm": [0.03, 0.1, 0.3]}
TARGET_RISK, MIN_COVERAGE = 0.25, 0.5
OUT_DIR = Path(__file__).resolve().parent / "results"
MODEL_DIR = MODELS_DIR / "sentiment_v2"
CAND = ROOT / "datasets" / "gold" / "kn_sentiment_gold_candidate_v1.0.csv"
CAND_SHA = "1ac2434d1a074398c4155601e717772bc6af6b67dbe633c885c10e8625b23643"
MAP4 = {"positive": "positive", "negative": "negative", "unknown_state": "neutral", "unknown state": "neutral",
        "mixed_feelings": "mixed", "mixed feelings": "mixed"}
rng = np.random.default_rng(SEED)


def r4(x):
    return round(float(x), 4)


def metrics(y, p, labels) -> dict:
    y, p = np.asarray(y), np.asarray(p)
    pr, rc, f1, sup = precision_recall_fscore_support(y, p, labels=labels, zero_division=0)
    return {"n": int(len(y)), "accuracy": r4((y == p).mean()), "macro_f1": r4(f1.mean()),
            "weighted_f1": r4(f1_score(y, p, labels=labels, average="weighted", zero_division=0)),
            "balanced_accuracy": r4(balanced_accuracy_score(y, p)) if len(set(y)) > 1 else None,
            "per_class": {c: {"precision": r4(a), "recall": r4(b), "f1": r4(d), "support": int(s)} for c, a, b, d, s in zip(labels, pr, rc, f1, sup)},
            "confusion_matrix": {"labels": list(labels), "rows_true_cols_pred": confusion_matrix(y, p, labels=labels).tolist()}}


def mf1(y, p, labels):
    return f1_score(y, p, labels=labels, average="macro", zero_division=0)


def boot_ci(y, p, labels, n=1000):
    y, p = np.asarray(y), np.asarray(p)
    v = [mf1(y[s], p[s], labels) for s in (rng.integers(0, len(y), len(y)) for _ in range(n))]
    return [r4(np.percentile(v, 2.5)), r4(np.percentile(v, 97.5))]


def paired(y, pa, pb, labels, n=2000):
    """Delta macro-F1 (b - a) with a 95% percentile CI."""
    y, pa, pb = map(np.asarray, (y, pa, pb))
    d = [mf1(y[s], pb[s], labels) - mf1(y[s], pa[s], labels) for s in (rng.integers(0, len(y), len(y)) for _ in range(n))]
    return {"delta_macro_f1": r4(mf1(y, pb, labels) - mf1(y, pa, labels)), "ci95": [r4(np.percentile(d, 2.5)), r4(np.percentile(d, 97.5))],
            "p_delta_le_0": r4((np.array(d) <= 0).mean())}


def calibration(y, proba, classes, bins=15):
    idx = np.array([classes.index(t) for t in y])
    conf, pred = proba.max(1), proba.argmax(1)
    ok = (pred == idx).astype(float)
    ece = sum(((conf > lo) & (conf <= hi)).mean() * abs(ok[(conf > lo) & (conf <= hi)].mean() - conf[(conf > lo) & (conf <= hi)].mean())
              for lo, hi in zip(np.linspace(0, 1, bins + 1)[:-1], np.linspace(0, 1, bins + 1)[1:]) if ((conf > lo) & (conf <= hi)).any())
    return {"ece_15bin": r4(ece), "brier": r4(((proba - np.eye(len(classes))[idx]) ** 2).sum(1).mean()),
            "nll": r4(-np.log(np.clip(proba[np.arange(len(idx)), idx], 1e-12, 1)).mean()), "mean_confidence": r4(conf.mean()), "accuracy": r4(ok.mean())}


def selective(y, pred, conf, tau):
    keep = conf >= tau
    return {"tau": tau, "coverage": r4(keep.mean()), "selective_accuracy": r4((np.asarray(y)[keep] == np.asarray(pred)[keep]).mean()) if keep.any() else None,
            "full_accuracy": r4((np.asarray(y) == np.asarray(pred)).mean())}


def clean_v2(raw: pd.DataFrame, lang: str) -> pd.DataFrame:
    g = raw[raw.lang == lang].copy()
    g["label"] = g.raw_label.map(lambda r: MAP4.get(canonical_raw_label(r)))
    g = g[g.label.notna()].copy()
    g["key"] = g.text.map(dedup_key)
    conf = g.groupby(["split", "key"]).label.nunique()
    bad = set(conf[conf > 1].index)
    g = g[[(s, k) not in bad for s, k in zip(g.split, g.key)]].drop_duplicates(["split", "key"])
    g["skey"] = g.text.map(strong_key)
    tr = set(g[g.split == "train"].skey); dv = set(g[g.split == "dev"].skey)
    leak = ((g.split != "train") & g.skey.isin(tr)) | ((g.split == "test") & g.skey.isin(dv))
    return g[~leak].reset_index(drop=True)


def augment(texts: list[str], lid, lang: str) -> list[str]:
    tl, cache, out = T.get(lang), {}, []
    for t in texts:
        toks, tags = tokenize(t), lid.tag(t)
        new = []
        for tok, tg in zip(toks, tags):
            if tg.lang == f"{lang}_rom" and tok.isascii() and tok.isalpha():
                w = tok.lower()
                if w not in cache:
                    cache[w] = tl.decode(w, k=1)[0][0]
                new.append(cache[w])
            else:
                new.append(tok)
        out.append(" ".join(new))
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    OUT_DIR.mkdir(parents=True, exist_ok=True); MODEL_DIR.mkdir(parents=True, exist_ok=True)
    lid = LIDSystem.load()
    raw = load_all()
    df = clean_v2(raw, LANG)
    sp = {s: df[df.split == s].reset_index(drop=True) for s in ("train", "dev", "test")}
    log = {"lang": LANG, "data": {s: dict(Counter(d.label)) for s, d in sp.items()}, "grid": []}
    print(LANG, log["data"], flush=True)
    V = {s: prepare_v2(d.text.tolist(), lid, LANG) for s, d in sp.items()}
    rom = sp["train"][sp["train"].text_type == "romanized"]
    aug_txt = augment(rom.text.tolist(), lid, LANG)
    aug_df = pd.DataFrame({"text": aug_txt, "label": rom.label.values})
    aug_df = aug_df[aug_df.text.map(strong_key) != rom.text.map(strong_key).values].reset_index(drop=True)
    V_aug = prepare_v2(aug_df.text.tolist(), lid, LANG)
    log["augmentation"] = {"romanized_train_rows": len(rom), "augmented_rows": len(aug_df), "transliterator": "ECHO transliteration (Dakshina-trained)"}
    print("views ready; augmented", len(aug_df), round(time.time() - t0), "s", flush=True)

    v1 = {k: joblib.load(MODELS_DIR / "sentiment" / f"{LANG}_{k}.joblib") for k in ("logreg", "linear_svm")}
    configs = sorted({v1["logreg"].config, v1["linear_svm"].config, "word+char+norm+lang"})
    best = {}
    ydv = sp["dev"].label.values
    for config in configs:
        for cues in (False, True):
            for aug in (False, True):
                Xin = pd.concat([V["train"], V_aug], ignore_index=True) if aug else V["train"]
                yin = np.concatenate([sp["train"].label.values, aug_df.label.values]) if aug else sp["train"].label.values
                ft = make_features_v2(config, cues)
                Xtr = ft.fit_transform(Xin)
                Xdv = ft.transform(V["dev"])
                for kind in ("logreg", "linear_svm"):
                    for C in C_GRID[kind]:
                        t1 = time.time()
                        clf = make_classifier(kind, C).fit(Xtr, yin)
                        f = mf1(ydv, clf.predict(Xdv), CLASSES4)
                        f3 = mf1(ydv[ydv != "mixed"], clf.predict(Xdv)[ydv != "mixed"], CLASSES)
                        row = {"config": config, "cues": cues, "aug": aug, "kind": kind, "C": C, "dev_macro_f1_4": r4(f), "dev_macro_f1_3_nonmixed": r4(f3),
                               "seconds": round(time.time() - t1, 1)}
                        log["grid"].append(row)
                        print(row, flush=True)
                        simpler = (cues, aug, config != v1[kind].config)
                        if kind not in best or f > best[kind][0] + 1e-9 or (abs(f - best[kind][0]) <= 1e-9 and simpler < best[kind][1]):
                            best[kind] = (f, simpler, row, ft, clf)

    res = {**log, "selection_rule": "per classifier, highest DEV 4-class macro-F1 (ties: fewer additions)", "models": {}}
    dev_views = V["dev"]
    v1_clean, _ = clean_for_sentiment(raw)
    v1_test = v1_clean[(v1_clean.lang == LANG) & (v1_clean.split == "test")].reset_index(drop=True)
    V1T = prepare_v2(v1_test.text.tolist(), lid, LANG)
    V1T_v1 = prepare(v1_test.text.tolist(), lid)
    isent = {}
    for split in ("validation", "test"):
        rows = [json.loads(l) for l in open(ROOT / "datasets" / "downloads" / f"indicsentiment_{LANG}" / f"{LANG}_{split}.jsonl", encoding="utf-8") if l.strip()]
        rows = [r for r in rows if r["LABEL"] in ("Positive", "Negative") and (r["INDIC REVIEW"] or "").strip()]
        isent[split] = (np.array([r["LABEL"].lower() for r in rows]), prepare_v2([r["INDIC REVIEW"] for r in rows], lid, LANG),
                        prepare([r["INDIC REVIEW"] for r in rows], lid))
    cand = None
    if LANG == "kn":
        if hashlib.sha256(CAND.read_bytes()).hexdigest() != CAND_SHA:
            raise SystemExit("candidate hash changed")
        cand = list(csv.DictReader(io.StringIO(CAND.read_bytes().decode("utf-8-sig"), newline="")))
        VC = prepare_v2([r["text"] for r in cand], lid, LANG)
        VC1 = prepare([r["text"] for r in cand], lid)

    for kind, (f, _, row, ft, clf) in best.items():
        m = SentimentModelV2(ft, clf, row["config"], row["cues"], kind, LANG, meta={})
        s_dev = m.scores(ft.transform(dev_views))
        cls = m.classes
        m.temperature = fit_temperature(s_dev, np.array([cls.index(y) for y in ydv]))
        p_dev = m.proba(s_dev)
        pred_dev = np.array(cls)[p_dev.argmax(1)]
        tau = choose_tau(p_dev.max(1), pred_dev == ydv, TARGET_RISK, MIN_COVERAGE)
        m.tau = tau["tau"]
        ev = {"selected": row, "temperature": r4(m.temperature), "abstention": tau,
              "dev": {"metrics_4class": metrics(ydv, pred_dev, CLASSES4), "calibration": calibration(ydv, p_dev, cls),
                      "calibration_uncalibrated": calibration(ydv, softmax(s_dev), cls) if kind == "logreg" else None}}
        # ---- DCM test (v2 cleaning, 4-class) -- evaluated once
        yte = sp["test"].label.values
        pr_te, p_te, _ = m.predict_views(V["test"])
        ev["test_4class"] = {**metrics(yte, pr_te, CLASSES4), "macro_f1_ci95": boot_ci(yte, pr_te, CLASSES4), "calibration": calibration(yte, p_te, cls),
                             "selective": selective(yte, pr_te, p_te.max(1), m.tau)}
        nm = yte != "mixed"
        ev["test_3class_nonmixed_rows"] = metrics(yte[nm], pr_te[nm], CLASSES)
        # ---- like-for-like with v1: v1's exact cleaned 3-class test rows; v2 'mixed' predictions count as errors
        y1 = v1_test.label.values
        pv2, _, _ = m.predict_views(V1T)
        pv1 = v1[kind].clf.predict(v1[kind].features.transform(V1T_v1))
        ev["v1_test_rows"] = {"n": len(y1), "v1": {"macro_f1": r4(mf1(y1, pv1, CLASSES))}, "v2": {"macro_f1": r4(mf1(y1, pv2, CLASSES)), "share_predicted_mixed": r4((pv2 == "mixed").mean())},
                              "v2_minus_v1": paired(y1, pv1, pv2, CLASSES),
                              "native_script": {"n": int((v1_test.text_type == "native").sum()),
                                                "v1": r4(mf1(y1[v1_test.text_type == "native"], pv1[(v1_test.text_type == "native").values], CLASSES)),
                                                "v2": r4(mf1(y1[v1_test.text_type == "native"], pv2[(v1_test.text_type == "native").values], CLASSES))}}
        if LANG == "kn":
            ev["v1_test_rows"]["note"] = "kn DCM test is development-contaminated (decision D2)"
        # ---- IndicSentiment: binary, out-of-domain
        ev["indicsentiment"] = {}
        for split, (yi, vi, vi1) in isent.items():
            s2 = m.scores(ft.transform(vi))
            pol2 = np.where(s2[:, cls.index("positive")] >= s2[:, cls.index("negative")], "positive", "negative")
            s1 = v1[kind].clf.decision_function(v1[kind].features.transform(vi1)); c1 = list(v1[kind].classes)
            pol1 = np.where(s1[:, c1.index("positive")] >= s1[:, c1.index("negative")], "positive", "negative")
            full = np.array(cls)[s2.argmax(1)]
            ev["indicsentiment"][split] = {"n": len(yi), "v1_polar_macro_f1": r4(mf1(yi, pol1, ["negative", "positive"])),
                                           "v2_polar_macro_f1": r4(mf1(yi, pol2, ["negative", "positive"])),
                                           "v2_minus_v1": paired(yi, pol1, pol2, ["negative", "positive"]),
                                           "v2_prediction_share": {c: r4((full == c).mean()) for c in cls}}
        # ---- Kannada candidate (UNFROZEN; provisional)
        if cand is not None:
            g = np.array([r["adjudicated_label"] for r in cand]); alt = np.array([r["acceptable_alternative"] for r in cand])
            cats = np.array([r["category"] for r in cand]); scr = np.array([r["script"] for r in cand])
            pc, ppc, _ = m.predict_views(VC)
            pc1 = v1[kind].clf.predict(v1[kind].features.transform(VC1))
            three = g != "mixed"
            fn_mask = (g == "neutral") & np.isin(cats, ["neutral_factual_everyday", "neutral_formal", "factual_event_polarity"])
            len_gold = np.where((pc == alt), pc, g)
            ev["kn_candidate"] = {
                "status": "PROVISIONAL: candidate unfrozen (second annotation pending, D1)",
                "strict_3class": {**metrics(g[three], pc[three], CLASSES), "macro_f1_ci95": boot_ci(g[three], pc[three], CLASSES)},
                "lenient_3class_macro_f1": r4(mf1(len_gold[three], pc[three], CLASSES)),
                "v1_strict_3class_macro_f1": r4(mf1(g[three], pc1[three], CLASSES)),
                "v2_minus_v1_strict_3class": paired(g[three], pc1[three], pc[three], CLASSES),
                "four_class": {**metrics(g, pc, CLASSES4), "macro_f1_ci95": boot_ci(g, pc, CLASSES4)},
                "mixed_rows": {"n": int((~three).sum()), "recall": r4((pc[~three] == "mixed").mean()), "predicted_as": dict(Counter(pc[~three]))},
                "factual_neutral_false_polarity": {"n": int(fn_mask.sum()), "v2": r4(np.isin(pc[fn_mask], ["positive", "negative"]).mean()),
                                                   "v1": r4(np.isin(pc1[fn_mask], ["positive", "negative"]).mean())},
                "per_category_strict_acc": {c: {"n": int((cats == c).sum()), "v2": r4((pc[cats == c] == g[cats == c]).mean()),
                                                "v1": r4((pc1[cats == c] == g[cats == c]).mean())} for c in sorted(set(cats))},
                "per_script_3class_macro_f1": {s: {"n": int((three & (scr == s)).sum()), "v2": r4(mf1(g[three & (scr == s)], pc[three & (scr == s)], CLASSES)),
                                                   "v1": r4(mf1(g[three & (scr == s)], pc1[three & (scr == s)], CLASSES))} for s in ("native", "romanized", "mixed_script")},
                "calibration_4class": calibration(g, ppc, cls),
                "selective_4class": selective(g, pc, ppc.max(1), m.tau),
                "predictions": [{"id": r["id"], "gold": r["adjudicated_label"], "v2": a, "v1": b, "confidence": r4(c)} for r, a, b, c in zip(cand, pc, pc1, ppc.max(1))]}
        m.meta = {"model_version": f"sentiment-{LANG}-{kind}-2.0.0-research", "sentiment_version": "v2", "trained": time.strftime("%Y-%m-%d"),
                  "training_data": "DravidianCodeMix-2020 train (4-class, v2 cleaning)" + (" + transliterated romanized rows" if row["aug"] else ""),
                  "n_train": int(len(sp["train"]) + (len(aug_df) if row["aug"] else 0)), "C": row["C"],
                  "licence_note": ("research-only (decision D8): augmentation used a Dakshina-trained (CC BY-SA 4.0) transliterator"
                                   if row["aug"] else "DravidianCodeMix CC BY 4.0"),
                  "dev_macro_f1_4": row["dev_macro_f1_4"], "test_4class_macro_f1": ev["test_4class"]["macro_f1"],
                  "test_3class_v1_rows_macro_f1": ev["v1_test_rows"]["v2"]["macro_f1"], "temperature": r4(m.temperature), "tau": m.tau,
                  "candidate_strict_3class_macro_f1": ev.get("kn_candidate", {}).get("strict_3class", {}).get("macro_f1")}
        p = MODEL_DIR / f"{LANG}_{kind}.joblib"
        joblib.dump(m, p, compress=3)
        ev["artifact"] = {"path": str(p.relative_to(ROOT)).replace("\\", "/"), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
        ev["meta"] = m.meta
        res["models"][kind] = ev
        print(kind, "selected", row, "T", r4(m.temperature), "tau", tau, "test4", ev["test_4class"]["macro_f1"],
              "v1rows v1/v2", ev["v1_test_rows"]["v1"], ev["v1_test_rows"]["v2"], flush=True)
    res["seconds"] = round(time.time() - t0, 1)
    (OUT_DIR / f"{LANG}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("done", res["seconds"], "s")


if __name__ == "__main__":
    main()
