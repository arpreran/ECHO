"""Build the Kannada sentiment evaluation set from its plain-text source.

    E:\\ECHO\\.venv\\Scripts\\python experiments\\sentiment_kn_v2\\build_eval.py

Reads   datasets/gold/kn_sentiment_eval/source/kn_eval_v0.1.src
Writes  datasets/gold/kn_sentiment_eval/kn_sentiment_eval_v0.1_UNVERIFIED.csv   (UTF-8 with BOM, opens in Excel)
        datasets/gold/kn_sentiment_eval/kn_sentiment_eval_v0.1_UNVERIFIED.jsonl
        datasets/gold/kn_sentiment_eval/build_report.json                       (counts, overlap check, checksums)

Checks: field count, label vocabulary, duplicate texts inside the set, and exact / near-duplicate overlap with every
DravidianCodeMix Kannada row (all splits, all labels). An exact overlap aborts the build.
Script type and word count are derived from the text, never typed by hand.
"""
from __future__ import annotations

import csv, hashlib, json, sys, unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from nlp_lab.data import dedup_key, load_all  # noqa: E402
from nlp_lab.script import script_profile, tokenize  # noqa: E402

VERSION = "v0.1"
DIR = ROOT / "datasets" / "gold" / "kn_sentiment_eval"
SRC = DIR / "source" / f"kn_eval_{VERSION}.src"
STEM = f"kn_sentiment_eval_{VERSION}_UNVERIFIED"
LABELS = {"pos": "positive", "neg": "negative", "neu": "neutral", "mix": "mixed"}
COLUMNS = ["id", "source", "category", "proposed_label", "acceptable_alternative", "tags", "script", "n_words",
           "length_bucket", "text", "gloss_en", "verified_label", "verifier_notes"]


def parse() -> list[dict]:
    rows, cat = [], None
    for n, line in enumerate(SRC.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        if line.startswith("@category"):
            cat = line.split(None, 1)[1].strip()
            continue
        parts = [p.strip() for p in line.split(" | ")]
        if len(parts) != 5:
            raise SystemExit(f"{SRC.name}:{n}: expected 5 fields, got {len(parts)}")
        lab, alt, tags, text, gloss = parts
        if lab not in LABELS or (alt != "-" and alt not in LABELS) or alt == lab:
            raise SystemExit(f"{SRC.name}:{n}: bad label/alt {lab!r}/{alt!r}")
        text = unicodedata.normalize("NFC", text.replace("{ZWNJ}", "\u200c"))
        tag_list = [t for t in tags.split(",") if t]
        words = [t for t in tokenize(text) if any(c.isalnum() for c in t)]
        nw = len(words)
        rows.append({
            "source": "project_owner_manual_test" if "user" in tag_list else "drafted_by_claude",
            "category": cat, "proposed_label": LABELS[lab], "acceptable_alternative": LABELS.get(alt, ""),
            "tags": ",".join(t for t in tag_list if t != "user"), "script": script_profile(text)["text_type"],
            "n_words": nw, "length_bucket": "short(<=3)" if nw <= 3 else "long(>=20)" if nw >= 20 else "medium",
            "text": text, "gloss_en": gloss, "verified_label": "", "verifier_notes": ""})
    for i, r in enumerate(rows, 1):
        r["id"] = f"kn-eval-{i:04d}"
    return rows


def overlap(rows: list[dict]) -> dict:
    from sklearn.feature_extraction.text import TfidfVectorizer
    dcm = load_all()
    dcm = dcm[dcm.lang == "kn"]
    keys = set(dcm.text.map(dedup_key))
    exact = [r["id"] for r in rows if dedup_key(r["text"]) in keys]
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
    A = vec.fit_transform(dcm.text.str.lower())
    B = vec.transform([r["text"].lower() for r in rows])
    S = (B @ A.T).max(axis=1).toarray().ravel()
    near = sorted(((rows[i]["id"], round(float(s), 3), rows[i]["text"]) for i, s in enumerate(S) if s >= 0.8),
                  key=lambda x: -x[1])
    return {"dcm_kannada_rows_checked": int(len(dcm)), "exact_matches": exact,
            "near_duplicates_cosine_ge_0.8": near, "max_similarity": round(float(S.max()), 3)}


def main():
    rows = parse()
    dup = [k for k, c in Counter(dedup_key(r["text"]) for r in rows).items() if c > 1]
    if dup:
        raise SystemExit(f"duplicate texts inside the set: {dup}")
    ov = overlap(rows)
    if ov["exact_matches"]:
        raise SystemExit(f"exact overlap with DravidianCodeMix: {ov['exact_matches']}")
    with open(DIR / f"{STEM}.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows({k: r[k] for k in COLUMNS} for r in rows)
    with open(DIR / f"{STEM}.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps({k: r[k] for k in COLUMNS}, ensure_ascii=False) + "\n")
    tag_counts = Counter(t for r in rows for t in r["tags"].split(",") if t)
    report = {
        "version": VERSION, "status": "UNVERIFIED DRAFT - labels proposed by Claude, not gold", "n": len(rows),
        "by_label": dict(Counter(r["proposed_label"] for r in rows)),
        "by_category": {c: dict(Counter(r["proposed_label"] for r in rows if r["category"] == c))
                        for c in dict.fromkeys(r["category"] for r in rows)},
        "by_script": {s: dict(Counter(r["proposed_label"] for r in rows if r["script"] == s))
                      for s in sorted({r["script"] for r in rows})},
        "by_length": dict(Counter(r["length_bucket"] for r in rows)),
        "by_source": dict(Counter(r["source"] for r in rows)),
        "with_acceptable_alternative": sum(bool(r["acceptable_alternative"]) for r in rows),
        "tag_counts": dict(tag_counts.most_common()),
        "overlap_with_training_data": ov,
        "sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in (SRC, DIR / f"{STEM}.csv", DIR / f"{STEM}.jsonl")},
    }
    (DIR / "build_report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("n", "by_label", "by_script", "by_length", "by_source",
                                             "with_acceptable_alternative")}, ensure_ascii=False))
    for c, d in report["by_category"].items():
        print(f"  {c:26s} {sum(d.values()):4d}  {d}")
    print("overlap: exact", len(ov["exact_matches"]), "| near>=0.8", len(ov["near_duplicates_cosine_ge_0.8"]),
          "| max sim", ov["max_similarity"])
    for x in ov["near_duplicates_cosine_ge_0.8"]:
        print("   near", x)


if __name__ == "__main__":
    main()
