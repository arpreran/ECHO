"""Decision D1: compare an independent second annotation with the candidate (run only after a human has exported).

    E:\\ECHO\\.venv\\Scripts\\python experiments\\sentiment_v2_research\\stage3\\analyze_second_annotation.py [export.csv]

Default input: the newest kn_second_annotation_v0.1_REVIEWED_*_100of100.csv in
datasets/gold/kn_sentiment_second_annotation/reviews/. Refuses to run on an incomplete export.
Joins blind ids to candidate ids through the key file and reports, for the 70 contested rows, the 4 other disputed rows and the 26 controls:
  * agreement and Cohen's kappa: annotator 2 vs candidate (adjudicated), vs project owner (verified), vs Claude draft;
  * lenient agreement (annotator's own "alt: <label>" note, or the candidate's acceptable_alternative);
  * per category; every disagreement; drops.
Writes .../second_annotation_analysis.json. Never modifies the candidate: deciding the frozen label is the owner's call.
"""
from __future__ import annotations

import csv, hashlib, io, json, re, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DIR = ROOT / "datasets" / "gold" / "kn_sentiment_second_annotation"
CAND = ROOT / "datasets" / "gold" / "kn_sentiment_gold_candidate_v1.0.csv"
CAND_SHA = "1ac2434d1a074398c4155601e717772bc6af6b67dbe633c885c10e8625b23643"
LABELS = ["positive", "negative", "neutral", "mixed"]


def read(p: Path) -> list[dict]:
    return list(csv.DictReader(io.StringIO(p.read_bytes().decode("utf-8-sig"), newline="")))


def kappa(a, b) -> float | None:
    n = len(a)
    if not n:
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return round((po - pe) / (1 - pe), 4) if pe < 1 else 1.0


def compare(rows: list[dict], other: str) -> dict:
    a, b = [r["a2"] for r in rows], [r[other] for r in rows]
    return {"n": len(rows), "agree": sum(x == y for x, y in zip(a, b)),
            "percent": round(100 * sum(x == y for x, y in zip(a, b)) / len(rows), 1) if rows else None, "cohen_kappa": kappa(a, b)}


def analyse(export: Path, key_path: Path, cand_path: Path) -> dict:
    exp = read(export)
    missing = [r["id"] for r in exp if not r["verified_label"]]
    if missing:
        raise SystemExit(f"export is incomplete ({len(missing)} rows unlabelled); finish the annotation first")
    key = {r["blind_id"]: r for r in read(key_path)}
    cand = {r["id"]: r for r in read(cand_path)}
    rows, drops = [], []
    for r in exp:
        k = key[r["id"]]; c = cand[k["candidate_id"]]
        alt = re.search(r"alt\s*:\s*(positive|negative|neutral|mixed)", r["verifier_notes"] or "", re.I)
        row = {"blind_id": r["id"], "candidate_id": c["id"], "role": k["role"], "category": c["category"],
               "a2": r["verified_label"], "a2_alt": alt.group(1).lower() if alt else "", "a2_notes": r["verifier_notes"],
               "candidate": c["adjudicated_label"], "candidate_alt": c["acceptable_alternative"],
               "owner": c["verified_label"], "draft": c["proposed_label"], "was_disputed": c["adjudication_status"] == "adjudicated_candidate"}
        (drops if row["a2"] == "drop" else rows).append(row)
    out = {"export": str(export.relative_to(ROOT)) if export.is_relative_to(ROOT) else str(export),
           "export_sha256": hashlib.sha256(export.read_bytes()).hexdigest(), "n": len(exp), "drops": drops,
           "note": "Agreement between two humans is measured only on rows both labelled (drops excluded)."}
    for role in ("contested", "disputed_outside_contested", "control"):
        rs = [r for r in rows if r["role"] == role]
        out[role] = {"vs_candidate": compare(rs, "candidate"), "vs_owner": compare(rs, "owner"), "vs_draft": compare(rs, "draft"),
                     "lenient_vs_candidate": round(100 * sum(r["a2"] == r["candidate"] or r["a2"] == r["candidate_alt"]
                                                             or (r["a2_alt"] and r["a2_alt"] == r["candidate"]) for r in rs) / len(rs), 1) if rs else None,
                     "per_category": {c: compare([r for r in rs if r["category"] == c], "candidate") for c in sorted({r["category"] for r in rs})}}
    disputed = [r for r in rows if r["was_disputed"]]
    out["previously_disputed_22"] = {"n": len(disputed), "a2_sides_with_candidate": sum(r["a2"] == r["candidate"] for r in disputed),
                                     "a2_sides_with_owner": sum(r["a2"] == r["owner"] for r in disputed),
                                     "a2_other": sum(r["a2"] not in (r["candidate"], r["owner"]) for r in disputed)}
    out["disagreements_with_candidate"] = [r for r in rows if r["a2"] != r["candidate"]]
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if hashlib.sha256(CAND.read_bytes()).hexdigest() != CAND_SHA:
        raise SystemExit("candidate hash changed")
    if len(sys.argv) > 1:
        export = Path(sys.argv[1])
    else:
        found = sorted((DIR / "reviews").glob("kn_second_annotation_v0.1_REVIEWED_*_100of100.csv"))
        if not found:
            raise SystemExit("no complete second-annotation export yet (expected reviews/kn_second_annotation_v0.1_REVIEWED_*_100of100.csv)")
        export = found[-1]
    res = analyse(export, DIR / "key" / "kn_second_annotation_v0.1_KEY.csv", CAND)
    (DIR / "second_annotation_analysis.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for role in ("contested", "disputed_outside_contested", "control"):
        print(role, res[role]["vs_candidate"], "owner", res[role]["vs_owner"], "draft", res[role]["vs_draft"], "lenient", res[role]["lenient_vs_candidate"])
    print("previously disputed:", res["previously_disputed_22"], "drops:", len(res["drops"]))


if __name__ == "__main__":
    main()
