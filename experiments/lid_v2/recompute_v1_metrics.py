"""Recompute the corrected macro-F1 for the recorded v1 results from their stored confusion matrices.

No model is run or retrained: experiments/results/{,final_run/}lid_results.json already contain the
confusion matrix of every evaluated subset. The old code averaged F1 over all classes, including
classes absent from the subset; this recomputes the average over the classes present in the gold labels.

    .venv\\Scripts\\python experiments\\lid_v2\\recompute_v1_metrics.py
Writes experiments/results/lid_v2/v1_metrics_corrected.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402


def corrected(cm_block: dict) -> dict:
    labels, M = cm_block["labels"], np.array(cm_block["matrix"])
    support = M.sum(axis=1)
    pred = M.sum(axis=0)
    tp = np.diag(M)
    with np.errstate(divide="ignore", invalid="ignore"):
        p = np.where(pred > 0, tp / pred, 0.0)
        r = np.where(support > 0, tp / support, 0.0)
        f = np.where(p + r > 0, 2 * p * r / (p + r), 0.0)
    present = support > 0
    return {"n": int(M.sum()), "accuracy": round(float(tp.sum() / M.sum()), 4),
            "macro_f1_corrected": round(float(f[present].mean()), 4),
            "macro_f1_legacy_all_labels": round(float(f.mean()), 4),
            "classes_present": [l for l, k in zip(labels, present) if k]}


def main() -> None:
    out = {}
    for name, path in (("v1.1_13class (fde4874, deployed)", C.ROOT / "experiments/results/lid_results.json"),
                       ("v1.0_5class (5869594)", C.ROOT / "experiments/results/final_run/lid_results.json")):
        r = json.loads(path.read_text(encoding="utf-8"))
        sm = r["sentence_model"]
        out[name] = {"sentence_test_overall": corrected(sm["test_overall"]["confusion_matrix"]),
                     "sentence_test_by_source": {s: corrected(v["confusion_matrix"]) for s, v in sm["test_by_source"].items()},
                     "word_test": corrected(r["word_model"]["test"]["confusion_matrix"])}
    C.RESULTS.mkdir(parents=True, exist_ok=True)
    (C.RESULTS / "v1_metrics_corrected.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
