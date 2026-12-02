"""Summarise Sentiment v2 results (no training, no selection).

    E:\\ECHO\\.venv\\Scripts\\python experiments\\sentiment_v2_research\\stage4\\summarize.py

Adds one post-hoc READOUT of the saved v2 models on v1's exact 3-class DCM test rows: "v2 restricted to 3 classes"
(argmax over the negative/neutral/positive scores only). It separates a real loss of polarity quality from the cost of
the new mixed class (a v2 'mixed' prediction on a row that has no mixed label always counts as an error). Nothing is
re-selected or re-tuned from it. Writes results/summary.json and results/SUMMARY.md.
"""
from __future__ import annotations

import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.argv = [sys.argv[0], "kn"]
sys.path.insert(0, str(HERE))
import train_v2 as T  # noqa: E402

import joblib  # noqa: E402
import numpy as np  # noqa: E402


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    lid = T.LIDSystem.load()
    raw = T.load_all()
    v1c, _ = T.clean_for_sentiment(raw)
    out, md = {}, ["# Sentiment v2: results summary", "",
                   "Each test set was evaluated once after selection on DravidianCodeMix dev. Kannada DCM test is "
                   "development-contaminated (D2); Kannada candidate is unfrozen (provisional).", "",
                   "| Model | Selected on dev | Dev 4-cl F1 | Test 4-cl F1 [CI] | ECE test | v1 F1 (v1 rows) | v2 F1, mixed counted wrong | v2 restricted to 3 classes | Δ restricted − v1 [CI] | IndicSentiment polar v1 → v2 |",
                   "|---|---|---|---|---|---|---|---|---|---|"]
    for lang in ("kn", "ta", "ml"):
        res = json.loads((HERE / "results" / f"{lang}.json").read_text(encoding="utf-8"))
        te = v1c[(v1c.lang == lang) & (v1c.split == "test")].reset_index(drop=True)
        V = T.prepare_v2(te.text.tolist(), lid, lang)
        V1 = T.prepare(te.text.tolist(), lid)
        y = te.label.values
        for kind, ev in res["models"].items():
            m = joblib.load(T.MODELS_DIR / "sentiment_v2" / f"{lang}_{kind}.joblib")
            s = m.scores(m.features.transform(V))
            three_idx = [m.classes.index(c) for c in T.CLASSES]
            p3 = np.array(T.CLASSES)[s[:, three_idx].argmax(1)]
            v1m = joblib.load(T.MODELS_DIR / "sentiment" / f"{lang}_{kind}.joblib")
            pv1 = v1m.clf.predict(v1m.features.transform(V1))
            d = T.paired(y, pv1, p3, T.CLASSES)
            r = {"restricted_3class_macro_f1": T.r4(T.mf1(y, p3, T.CLASSES)), "v1_macro_f1": T.r4(T.mf1(y, pv1, T.CLASSES)), "restricted_minus_v1": d}
            out[f"{lang}_{kind}"] = {"selected": ev["selected"], "dev_4": ev["selected"]["dev_macro_f1_4"], "test_4class": ev["test_4class"]["macro_f1"],
                                     "test_4class_ci": ev["test_4class"]["macro_f1_ci95"], "ece": ev["test_4class"]["calibration"]["ece_15bin"],
                                     "v1_rows": ev["v1_test_rows"], "restricted": r, "indicsentiment_test": ev["indicsentiment"]["test"],
                                     "abstention": ev["abstention"], "test_selective": ev["test_4class"]["selective"],
                                     "kn_candidate": {k: v for k, v in ev.get("kn_candidate", {}).items() if k != "predictions"} or None}
            sel = ev["selected"]
            isent = ev["indicsentiment"]["test"]
            md.append(f"| {lang} {kind} | {sel['config']}{'+cues' if sel['cues'] else ''}{'+translit' if sel['aug'] else ''}, C={sel['C']} | "
                      f"{sel['dev_macro_f1_4']:.3f} | {ev['test_4class']['macro_f1']:.3f} {ev['test_4class']['macro_f1_ci95']} | "
                      f"{ev['test_4class']['calibration']['ece_15bin']:.3f} | {r['v1_macro_f1']:.3f} | {ev['v1_test_rows']['v2']['macro_f1']:.3f} | "
                      f"{r['restricted_3class_macro_f1']:.3f} | {d['delta_macro_f1']:+.3f} {d['ci95']} | {isent['v1_polar_macro_f1']:.3f} → {isent['v2_polar_macro_f1']:.3f} |")
            print(lang, kind, r, flush=True)
    kn = {k: out[f"kn_{k}"]["kn_candidate"] for k in ("logreg", "linear_svm")}
    md += ["", "## Kannada candidate (357 rows, provisional)", "",
           "| Model | Strict 3-cl F1 v1 → v2 | Δ [CI] | Lenient v2 | 4-cl F1 v2 | Mixed recall | Factual neutral called polar v1 → v2 |", "|---|---|---|---|---|---|---|"]
    for k, c in kn.items():
        md.append(f"| {k} | {c['v1_strict_3class_macro_f1']:.3f} → {c['strict_3class']['macro_f1']:.3f} | {c['v2_minus_v1_strict_3class']['delta_macro_f1']:+.3f} "
                  f"{c['v2_minus_v1_strict_3class']['ci95']} | {c['lenient_3class_macro_f1']:.3f} | {c['four_class']['macro_f1']:.3f} | {c['mixed_rows']['recall']:.2f} | "
                  f"{c['factual_neutral_false_polarity']['v1']:.2f} → {c['factual_neutral_false_polarity']['v2']:.2f} |")
    abl = HERE / "results" / "kn_wiki_ablation.json"
    if abl.exists():
        a = json.loads(abl.read_text(encoding="utf-8"))["models"]["logreg"]
        md += ["", "## Ablation (not deployed): + Dakshina Wikipedia as weak neutral, kn LR", "",
               f"factual neutral called polar {a['base_factual_neutral_false_polarity']:.2f} → {a['factual_neutral_false_polarity']:.2f}; "
               f"formal opinion accuracy → {a['per_category_strict_acc']['formal_opinion']:.2f}; strong negative → {a['per_category_strict_acc']['strong_negative']:.2f}; "
               f"DCM dev 4-cl F1 {a['base_dev_macro_f1_4']:.3f} → {a['dev_macro_f1_4']:.3f}. Register shortcut: rejected."]
    (HERE / "results" / "summary.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    (HERE / "results" / "SUMMARY.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
