"""Audit: do the published results describe the deployed models? (December 2026)

    python experiments/audit/verify_models_and_results.py

1. Every registry artifact exists and its SHA-256 matches the file on disk.
2. The files the running service loads are the files the registry lists.
3. Re-running the deployed LID v2.0 on a seeded sample of the test split reproduces predictions_v2.0.jsonl.gz.
4. Macro-F1 / accuracy in comparison_report.json are recomputed independently with scikit-learn.
5. Train/val/test integrity: no normalised-key overlap; v2 training windows and lexicon words do not equal any
   val/test sentence key; test sentences are not in v1.1's training data.
6. Label mapping: every class of every model maps into the documented label space.
Output: experiments/results/audit/verification.json
"""
from __future__ import annotations

import hashlib
import json
import random
import sys
from pathlib import Path

import joblib
from sklearn.metrics import accuracy_score, f1_score

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend")); sys.path.insert(0, str(ROOT / "experiments" / "lid_v2"))
import common as C  # noqa: E402
import train_v2 as TV  # noqa: E402
from nlp_lab import transliterate  # noqa: E402
from nlp_lab.lid_v2 import DEFAULT_DIR, LABELS  # noqa: E402
from nlp_lab.service import NLPService  # noqa: E402

OUT = ROOT / "experiments" / "results" / "audit"


def sha16(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()[:16]


def main() -> None:
    res: dict = {}
    reg = json.loads((ROOT / "models" / "registry.json").read_text(encoding="utf-8"))
    # 1 ------------------------------------------------------------ artifacts
    arts = []
    for m in reg["models"]:
        for a in m["artifacts"]:
            p = ROOT / a["path"]
            arts.append({"model": m["id"], "path": a["path"], "exists": p.exists(),
                         "sha_matches": p.exists() and sha16(p) == a["sha256_16"]})
    res["artifacts"] = {"n": len(arts), "all_exist": all(a["exists"] for a in arts), "all_sha_match": all(a["sha_matches"] for a in arts),
                        "problems": [a for a in arts if not (a["exists"] and a["sha_matches"])]}
    # 2 ------------------------------------------------------ loaded vs registry
    svc = NLPService()
    loaded = {
        "lid-v1.1": ["models/lid/word_lid.joblib", "models/lid/sentence_lid.joblib"],
        "lid-v2.0": [str((DEFAULT_DIR / f).relative_to(ROOT)).replace("\\", "/") for f in ("sentence_lid_v2.joblib", "word_lid_v2.joblib")],
        **{f"sentiment-{l}_{k}": [f"models/sentiment/{l}_{k}.joblib"] for (l, k) in svc.models},
        **{f"translit-{l}-v1": [str((transliterate.MODEL_DIR / f"{l}.joblib").relative_to(ROOT)).replace("\\", "/")] for l in transliterate.available()},
    }
    reg_paths = {m["id"]: {a["path"] for a in m["artifacts"]} for m in reg["models"]}
    res["service_uses_registry_artifacts"] = {k: all(p in reg_paths.get(k, set()) for p in v) for k, v in loaded.items()}
    res["registry_models_not_served"] = [m["id"] for m in reg["models"] if m["id"] not in loaded and not m["id"].startswith("textmine")]
    # 6 ------------------------------------------------------------ label maps
    lid2 = svc.lid_v2
    res["label_space"] = {"lid_v2_sentence_classes": sorted(lid2.s_classes) == sorted(LABELS), "lid_v2_word_classes": sorted(lid2.w_classes) == sorted(LABELS),
                          "sentiment_classes": sorted({c for m in svc.models.values() for c in m.classes})}
    # 3 ---------------------------------------------- reproduce stored predictions
    sents = [r for r in C.read_jsonl_gz(C.PROCESSED / "sentences.jsonl.gz") if r["split"] == "test"]
    random.seed(42)
    sample = random.sample(sents, 3000)
    stored = {p["id"]: p for p in C.read_jsonl_gz(C.RESULTS / "predictions_v2.0.jsonl.gz") if p["kind"] == "sentence"}
    fresh = lid2.identify_batch([r["text"] for r in sample])
    same_label = sum((f["forced_label"] or "unknown") == stored[r["id"]]["pred"] for r, f in zip(sample, fresh))
    same_unc = sum((f["status"] != "predicted") == stored[r["id"]]["uncertain"] for r, f in zip(sample, fresh))
    res["reproduce_stored_predictions"] = {"n": len(sample), "same_label": same_label, "same_abstention": same_unc}
    # 4 ------------------------------------------------- recompute report metrics
    rep = json.loads((C.RESULTS / "comparison_report.json").read_text(encoding="utf-8"))
    rec = {}
    for slice_name, filt in (("all", lambda s: True), ("romanized_clean", lambda s: s["form"] == "romanized" and s["clean"]),
                             ("romanized_short_1to3_clean", lambda s: s["form"] == "romanized" and s["clean"] and s["n_words"] <= 3)):
        ids = [s for s in sents if filt(s)]
        y = [s["label"] for s in ids]; p = [stored[s["id"]]["pred"] for s in ids]
        present = sorted(set(y))
        mine = {"n": len(y), "accuracy": round(accuracy_score(y, p), 4), "macro_f1": round(f1_score(y, p, labels=present, average="macro", zero_division=0), 4),
                "weighted_f1": round(f1_score(y, p, labels=present, average="weighted", zero_division=0), 4)}
        theirs = {k: rep["sentence_slices"][slice_name]["v2.0"][k] for k in ("n", "accuracy", "macro_f1", "weighted_f1")}
        rec[slice_name] = {"recomputed": mine, "report": theirs, "match": all(abs(mine[k] - theirs[k]) < 6e-4 for k in mine)}
    res["metric_recomputation"] = rec
    # 5 ------------------------------------------------------------- integrity
    keys = {s: set() for s in ("train", "val", "test")}
    for r in C.read_jsonl_gz(C.PROCESSED / "sentences.jsonl.gz"):
        keys[r["split"]].add(C.norm_key(r["text"]))
    d = TV.load_data()
    win_keys = {C.norm_key(w["text"]) for w in d["windows"]}
    lex_keys = {C.norm_key(w["text"]) for w in d["lex"]}
    real_train_keys = {C.norm_key(w["text"]) for w in d["real"]}
    res["integrity"] = {
        "train_test_overlap": len(keys["train"] & keys["test"]), "train_val_overlap": len(keys["train"] & keys["val"]),
        "val_test_overlap": len(keys["val"] & keys["test"]),
        "train_windows_equal_to_test_sentence": len(win_keys & keys["test"]), "train_windows_equal_to_val_sentence": len(win_keys & keys["val"]),
        "lexicon_words_equal_to_test_sentence": len(lex_keys & keys["test"]),
        "training_texts_equal_to_test_sentence": len(real_train_keys & keys["test"]),
        "test_sentences_seen_by_v1": sum(1 for s in sents if s.get("v1_seen")),
        "within_test_duplicate_keys": len([s for s in sents]) - len({C.norm_key(s["text"]) for s in sents}),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "verification.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
