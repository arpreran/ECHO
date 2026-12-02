"""Decision D6: integrity and leakage audit of the IndicSentiment ta/ml downloads (read only).

    E:\\ECHO\\.venv\\Scripts\\python experiments\\sentiment_v2_research\\stage3\\indicsentiment_ta_ml_audit.py

Checks: row counts and labels; parallelism with kn (same English source review and label, row by row);
validation vs test overlap; exact and near-duplicate overlap with every DravidianCodeMix ta/ml file
(sentiment and offensive, all splits), i.e. everything a ta/ml model could be trained on.
Writes experiments/sentiment_v2_research/stage3/results/indicsentiment_ta_ml_audit.json.
"""
from __future__ import annotations

import hashlib, json, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "experiments" / "sentiment_v2_research" / "stage2"))
from leakage_audit import NEAR, Index, key, read_task_file  # noqa: E402
from nlp_lab.data import DCM_DIR, load_all  # noqa: E402

DL = ROOT / "datasets" / "downloads"
OUT = Path(__file__).resolve().parent / "results" / "indicsentiment_ta_ml_audit.json"


def load(lang: str, split: str) -> list[dict]:
    return [json.loads(l) for l in open(DL / f"indicsentiment_{lang}" / f"{lang}_{split}.jsonl", encoding="utf-8") if l.strip()]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    raw = load_all()
    res = {"source": "https://huggingface.co/datasets/ai4bharat/IndicSentiment (data/{validation,test}/{lang}.json)",
           "licence": "CC0 (IndicXTREME paper, appendix G)", "use": "supplementary out-of-domain evaluation only (D6)"}
    for lang, off in (("ta", "tamil_offensive_full"), ("ml", "mal_full_offensive")):
        dcm = raw[raw.lang == lang].text.tolist() + sum((read_task_file(DCM_DIR / f"{off}_{s}.csv") for s in ("train", "dev", "test")), [])
        dkeys = {key(t) for t in dcm}
        idx = Index(dcm)
        r = {"dcm_rows_checked": len(dcm)}
        for split in ("validation", "test"):
            rows = load(lang, split); kn = load("kn", split)
            p = DL / f"indicsentiment_{lang}" / f"{lang}_{split}.jsonl"
            texts = [x["INDIC REVIEW"] or "" for x in rows]
            near = [round(idx.best(t)[0], 3) for t in texts]
            r[split] = {"file_sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "rows": len(rows),
                        "labels": dict(Counter(str(x["LABEL"]) for x in rows)), "empty_text": sum(not t.strip() for t in texts),
                        "duplicate_texts": len(texts) - len({key(t) for t in texts}),
                        "parallel_with_kn_same_english_and_label": all(a["ENGLISH REVIEW"] == b["ENGLISH REVIEW"] and a["LABEL"] == b["LABEL"] for a, b in zip(rows, kn)) and len(rows) == len(kn),
                        "exact_overlap_with_dcm": sum(key(t) in dkeys for t in texts),
                        "near_duplicates_of_dcm_ge_0.8": sum(s >= NEAR for s in near), "max_jaccard_vs_dcm": max(near)}
        v = {key(x["INDIC REVIEW"] or "") for x in load(lang, "validation")}
        r["test_in_validation_exact"] = sum(key(x["INDIC REVIEW"] or "") in v for x in load(lang, "test"))
        res[lang] = r
        print(lang, json.dumps(r, ensure_ascii=False))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
