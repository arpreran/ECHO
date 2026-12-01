"""Stage 5: old-versus-new LID comparison report (v1.0, v1.1, langid, v2.0) on the same test data.

    python experiments/lid_v2/compare_report.py

Requires predictions_{v1.1,v1.0,langid}.jsonl.gz (baseline.py predict) and predictions_v2.0.jsonl.gz
(train_v2.py predict-test). Re-runs baseline.py report (which now scores v2.0 with the identical slices and
metric code) and adds:
  * v1.1 on the AUGMENTED short test windows (v2.0's windows are scored inside predict-test output),
  * model-selection records (benchmark grid, short-text ablation, C sweep, calibration, thresholds, lambda),
  * v2.0 selective (abstention) results and latency.
Writes experiments/results/lid_v2/comparison_report.json. Every number is computed from prediction files.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import baseline as B  # noqa: E402
import common as C  # noqa: E402
import train_v2 as TV  # noqa: E402

KEY_SLICES = ["all", "native_script", "mixed_script", "romanized_all", "romanized_clean", "romanized_formal_dakshina",
              "romanized_informal_dcm", "romanized_english_tatoeba", "romanized_short_1to3_clean",
              "romanized_single_word_clean", "romanized_long_8plus", "romanized_primary_only_clean"]


def windows_scores(d_windows) -> dict:
    out = {}
    f = C.RESULTS / "predictions_v2.0.jsonl.gz"
    v2 = [p for p in C.read_jsonl_gz(f) if p["kind"] == "test_window"]
    out["v2.0"] = B.score([{**p, "gold": p["gold"]} for p in v2], with_cal=True)
    lid, _ = B.load_system("v1.1")
    rows = []
    for w in d_windows:
        rec = B.sentence_record(lid, w["text"])
        rows.append({**rec, "gold": w["label"]})
    out["v1.1"] = B.score(rows, with_cal=True)
    for k in out:
        out[k].pop("confusion_matrix", None)
    by_len = {}
    for n in (1, 2, 3):
        idx = [i for i, w in enumerate(d_windows) if w["n_words"] == n]
        by_len[str(n)] = {
            "n": len(idx),
            "v2.0_accuracy": round(float(np.mean([v2[i]["pred"] == v2[i]["gold"] for i in idx])), 4),
            "v1.1_accuracy": round(float(np.mean([rows[i]["pred"] == rows[i]["gold"] for i in idx])), 4),
            "v2.0_coverage": round(float(np.mean([not v2[i]["uncertain"] for i in idx])), 4),
            "v2.0_accuracy_accepted": round(float(np.mean([v2[i]["pred"] == v2[i]["gold"] for i in idx
                                                           if not v2[i]["uncertain"]] or [np.nan])), 4)}
    out["by_window_length"] = by_len
    out["note"] = ("AUGMENTED: contiguous 1-3 word windows cut from clean test sentences (one per sentence, seed 44); "
                   "label = parent sentence label; windows of Indic sentences made only of English-lexicon words "
                   "were dropped. These are not natural short messages.")
    return out


def main() -> None:
    B.cmd_report(None)
    base = json.loads((C.RESULTS / "baseline_report.json").read_text(encoding="utf-8"))
    systems = [s for s in ("v1.0", "v1.1", "langid", "v2.0") if s in base]
    table = {}
    for sl in KEY_SLICES:
        table[sl] = {}
        for s in systems:
            m = base[s]["sentence"].get(sl, {})
            if not m.get("n"):
                continue
            table[sl][s] = {k: m.get(k) for k in ("n", "accuracy", "accuracy_ci95", "macro_f1", "macro_f1_ci95",
                                                  "weighted_f1")}
            if "calibration" in m:
                table[sl][s]["ece"] = m["calibration"]["ece"]
            if "uncertain_flag" in m:
                table[sl][s]["flagged_share"] = m["uncertain_flag"]["flagged_share"]
                table[sl][s]["accuracy_unflagged"] = m["uncertain_flag"]["accuracy_unflagged"]
    other = {}
    for s in systems:
        o = {}
        if "spelling_variants" in base[s]:
            v = base[s]["spelling_variants"]
            o["spelling_variants"] = {k: v.get(k) for k in ("n", "accuracy", "macro_f1", "accuracy_when_parent_correct",
                                                            "parent_accuracy")}
        if "tokens_synthetic_codemix" in base[s]:
            v = base[s]["tokens_synthetic_codemix"]
            o["tokens_synthetic_codemix"] = {k: v.get(k) for k in ("n", "accuracy", "macro_f1", "weighted_f1",
                                                                   "cmi_mean_abs_error", "code_mixed_indicator_agreement")}
            o["tokens_synthetic_codemix"]["per_class"] = v.get("per_class")
        if "words" in base[s]:
            o["words"] = {k: ({x: v.get(x) for x in ("n", "accuracy", "macro_f1")} if isinstance(v, dict) else v)
                          for k, v in base[s]["words"].items()}
        other[s] = o
    d = TV.load_data()
    sel = {}
    for f in sorted(TV.OUT.glob("bench_*.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        for kind, v in r["classifiers"].items():
            sel[f"{r['feature']} / {kind}"] = {
                "feature": r["feature"], "classifier": kind, "n_features": r["n_features"],
                "val_real_macro_f1": v["val_real"]["macro_f1"], "val_real_accuracy": v["val_real"]["accuracy"],
                "val_windows_macro_f1": v["val_windows"]["macro_f1"], "val_windows_accuracy": v["val_windows"]["accuracy"],
                "selection_score": v["selection_score"], "fit_seconds": v["fit_seconds"],
                "predict_ms_per_1k": v["predict_ms_per_1k"]}
    rd = lambda p: json.loads(p.read_text(encoding="utf-8")) if p.exists() else None  # noqa: E731
    report = {
        "generated_from": ["experiments/results/lid_v2/baseline_report.json", "predictions_*.jsonl.gz",
                           "experiments/results/lid_v2/train/*.json"],
        "systems": {"v1.0": "historical 5-class (en, kn, ta, ml, hi) system, commit 5869594",
                    "v1.1": "deployed 13-class system up to NLP Lab 2.0 (commit fde4874)",
                    "langid": "off-the-shelf langid.py 1.1.6 (reference)",
                    "v2.0": "NLP Lab 2.0: 6-class sentence model + abstention + word model with sentence context"},
        "label_space": C.V2_LABELS,
        "test_set_sizes": base["test_set_sizes"],
        "sentence_slices": table,
        "other_tests": other,
        "short_windows_augmented": windows_scores(d["test_windows"]),
        "confusion_matrices": {s: {sl: base[s]["sentence"][sl]["confusion_matrix"]
                                   for sl in ("romanized_clean", "romanized_short_1to3_clean", "native_script")
                                   if base[s]["sentence"].get(sl, {}).get("n")} for s in systems},
        "per_class": {s: {sl: base[s]["sentence"][sl]["per_class"] for sl in ("all", "romanized_clean",
                                                                              "romanized_short_1to3_clean")}
                      for s in systems},
        "calibration_reliability": {s: base[s]["sentence"]["romanized_clean"].get("calibration") for s in systems},
        "model_selection": {"benchmark_grid_validation": sel, "selection_rule": "mean of validation macro-F1 on real "
                            "sentences and on augmented short windows; test data never used",
                            "short_text_ablation": rd(TV.OUT / "ablation_short_text.json"),
                            "final_sentence_model": rd(TV.OUT / "final_sentence.json"),
                            "word_model": rd(TV.OUT / "final_word.json"),
                            "context_lambda": rd(TV.OUT / "context_lambda.json")},
        "latency_v2.0": rd(TV.OUT / "latency_v2.0.json"),
        "notes": base["notes"] + [
            "v2.0 'pred' is the best guess (forced_label); its abstention is reported as flagged_share / accuracy_unflagged.",
            "v1 'uncertain' is v1's own flag (probability < 0.6 or single word); it is not an abstention threshold "
            "tuned on validation data.",
            "Telugu test data is formal Dakshina text only; no informal Telugu test data exists in ECHO.",
            "No human-annotated gold set exists yet; see datasets/gold/lid_v2/."],
    }
    (C.RESULTS / "comparison_report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print("wrote", C.RESULTS / "comparison_report.json")


if __name__ == "__main__":
    main()
