"""Decision D1: build the blind package for an independent second annotator (read-only on the candidate).

    E:\\ECHO\\.venv\\Scripts\\python experiments\\sentiment_v2_research\\stage3\\build_second_annotation.py

Items: the 70 contested-category rows of the candidate (factual_event_polarity 16, negation 30, contrastive 24),
the 4 other rows whose draft/owner labels were disputed (they sit in the mixed, short and romanized categories), and
26 control rows (2 per other category + 2 random; seed 42), shuffled, under new blind ids kn2a-001..100.
Controls hide which rows are under study and give a baseline agreement on uncontested rows.

Writes datasets/gold/kn_sentiment_second_annotation/
  kn_second_annotation_v0.1_BLIND.csv      id, text            <- the ONLY file the annotator's tool reads
  key/kn_second_annotation_v0.1_KEY.csv    blind id -> candidate id, role   (never shown to the annotator)
  build_report.json                        hashes and checks
and tools/kn_eval_review/tasks/kn_second_annotation_v0.1.json (blind review task).
No label, gloss, category or tag of the candidate is written to the blind file.
"""
from __future__ import annotations

import csv, hashlib, io, json, random, re, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "experiments" / "sentiment_v2_research" / "stage2"))
from leakage_audit import grams, jacc, key  # noqa: E402

SEED = 42
CAND = ROOT / "datasets" / "gold" / "kn_sentiment_gold_candidate_v1.0.csv"
CAND_SHA = "1ac2434d1a074398c4155601e717772bc6af6b67dbe633c885c10e8625b23643"
CONTESTED = ("factual_event_polarity", "negation", "contrastive")
OUT = ROOT / "datasets" / "gold" / "kn_sentiment_second_annotation"
GUIDE = OUT / "ANNOTATOR_GUIDELINES_kn_v0.1.md"
DEV = ROOT / "datasets" / "gold" / "kn_sentiment_dev" / "kn_sentiment_dev_v0.1_UNVERIFIED.csv"
TASK = ROOT / "tools" / "kn_eval_review" / "tasks" / "kn_second_annotation_v0.1.json"
VERSION = "v0.1"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p: Path) -> list[dict]:
    return list(csv.DictReader(io.StringIO(p.read_bytes().decode("utf-8-sig"), newline="")))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if sha(CAND) != CAND_SHA:
        raise SystemExit("candidate hash changed")
    cand = read(CAND)
    rng = random.Random(SEED)
    contested = [r for r in cand if r["category"] in CONTESTED]
    assert len(contested) == 70, len(contested)
    disputed_other = [r for r in cand if r["category"] not in CONTESTED and r["adjudication_status"] == "adjudicated_candidate"]
    rest = [r for r in cand if r["category"] not in CONTESTED and r not in disputed_other]
    controls = []
    for c in sorted({r["category"] for r in rest}):
        controls += rng.sample([r for r in rest if r["category"] == c], 2)
    left = [r for r in rest if r not in controls]
    controls += rng.sample(left, 30 - len(disputed_other) - len(controls))
    items = ([(r, "contested") for r in contested] + [(r, "disputed_outside_contested") for r in disputed_other]
             + [(r, "control") for r in controls])
    assert len(items) == 100, len(items)
    rng.shuffle(items)

    # guideline examples must not reveal any item (or dev sentence) to the annotator
    guide = GUIDE.read_text(encoding="utf-8")
    examples = [e.strip(" ,.?\"“”") for e in re.findall(r"[\u0C80-\u0CFF][\u0C80-\u0CFF\u200c\u200d ,.?!]+", guide)]
    examples = [e for e in examples if len(e.split()) >= 2]
    pool = [r["text"] for r, _ in items] + [r["text"] for r in read(DEV)] + [r["text"] for r in cand]
    clash = sorted({(e, round(jacc(grams(key(e)), grams(key(t))), 2)) for e in examples for t in pool
                    if jacc(grams(key(e)), grams(key(t))) >= 0.5})
    if clash:
        raise SystemExit(f"guideline examples too close to candidate/dev sentences: {clash}")

    OUT.mkdir(parents=True, exist_ok=True); (OUT / "key").mkdir(exist_ok=True); TASK.parent.mkdir(parents=True, exist_ok=True)
    blind = OUT / f"kn_second_annotation_{VERSION}_BLIND.csv"
    keyf = OUT / "key" / f"kn_second_annotation_{VERSION}_KEY.csv"
    with open(blind, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(["id", "text"])
        for i, (r, _) in enumerate(items, 1):
            w.writerow([f"kn2a-{i:03d}", r["text"]])
    with open(keyf, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(["blind_id", "candidate_id", "role", "category"])
        for i, (r, role) in enumerate(items, 1):
            w.writerow([f"kn2a-{i:03d}", r["id"], role, r["category"]])
    task = {"name": "kn_second_annotation", "version": VERSION,
            "source": str(blind.relative_to(ROOT)).replace("\\", "/"), "expected_sha256": sha(blind),
            "review_dir": str((OUT / "reviews").relative_to(ROOT)).replace("\\", "/"),
            "blind": True, "visible_columns": ["id", "text"],
            "instructions": "Blind review: label each sentence by ANNOTATOR_GUIDELINES_kn_v0.1.md. No earlier labels are shown. "
                            "Write 'alt: <label>' in the notes if a second label is also defensible."}
    TASK.write_text(json.dumps(task, ensure_ascii=False, indent=1), encoding="utf-8")
    rep = {"decision": "D1 (2026-12-02)", "status": "PACKAGE READY - no second annotation exists yet",
           "candidate_sha256": CAND_SHA, "seed": SEED, "n_items": len(items),
           "roles": dict(Counter(role for _, role in items)),
           "contested_by_category": dict(Counter(r["category"] for r, role in items if role == "contested")),
           "control_by_category": dict(Counter(r["category"] for r, role in items if role == "control")),
           "control_by_candidate_label": dict(Counter(r["adjudicated_label"] for r, role in items if role == "control")),
           "blind_file_columns": ["id", "text"], "guideline_examples_checked": len(examples), "guideline_example_clashes": 0,
           "sha256": {p.name: sha(p) for p in (blind, keyf, GUIDE, TASK)}}
    (OUT / "build_report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(rep, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
