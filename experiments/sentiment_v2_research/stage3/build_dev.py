"""Build the Kannada sentiment DEVELOPMENT set (decision D3) from its plain-text source.

    E:\\ECHO\\.venv\\Scripts\\python experiments\\sentiment_v2_research\\stage3\\build_dev.py

Reads   datasets/gold/kn_sentiment_dev/source/kn_dev_v0.1.src
Writes  datasets/gold/kn_sentiment_dev/kn_sentiment_dev_v0.1_UNVERIFIED.csv / .jsonl / build_report.json

Same parser, columns and derived fields as the evaluation set (experiments/sentiment_kn_v2/build_eval.py).
Separation from the 357-row evaluation candidate is enforced, not assumed:
  * exact match (strong normalisation) with any candidate text           -> build aborts
  * character 5-gram Jaccard >= 0.8 with any candidate text               -> build aborts
  * English-gloss word Jaccard >= 0.8 with any candidate gloss            -> build aborts (paraphrase guard)
  * Jaccard 0.5-0.8 (text) or gloss Jaccard >= 0.5                        -> listed in the report for human review
and against every corpus a model could train on (DCM kn sentiment + offensive, Dakshina kn, IndicSentiment kn).
"""
from __future__ import annotations

import csv, hashlib, io, json, re, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "experiments" / "sentiment_kn_v2"))
sys.path.insert(0, str(ROOT / "experiments" / "sentiment_v2_research" / "stage2"))
import build_eval  # noqa: E402  (parser and column definitions of the evaluation set)
from leakage_audit import DAK, ISENT, Index, grams, jacc, key, read_task_file  # noqa: E402
from nlp_lab.data import DCM_DIR, load_all  # noqa: E402

VERSION = "v0.1"
DIR = ROOT / "datasets" / "gold" / "kn_sentiment_dev"
SRC = DIR / "source" / f"kn_dev_{VERSION}.src"
STEM = f"kn_sentiment_dev_{VERSION}_UNVERIFIED"
CAND = ROOT / "datasets" / "gold" / "kn_sentiment_gold_candidate_v1.0.csv"
CAND_SHA = "1ac2434d1a074398c4155601e717772bc6af6b67dbe633c885c10e8625b23643"


def gloss_words(g: str) -> set[str]:
    stop = {"the", "a", "an", "is", "was", "and", "of", "to", "in", "it", "i", "my", "this", "that", "very", "for", "on", "at", "be", "are", "has", "have"}
    return {w for w in re.findall(r"[a-z']+", g.lower()) if w not in stop}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    build_eval.SRC = SRC
    rows = build_eval.parse()
    for i, r in enumerate(rows, 1):
        r["id"] = f"kn-dev-{i:04d}"
    dup = [k for k, c in Counter(key(r["text"]) for r in rows).items() if c > 1]
    if dup:
        raise SystemExit(f"duplicate texts inside the dev set: {dup}")

    # ---------------------------------------------------------------- separation from the evaluation candidate
    if hashlib.sha256(CAND.read_bytes()).hexdigest() != CAND_SHA:
        raise SystemExit("candidate hash changed")
    cand = list(csv.DictReader(io.StringIO(CAND.read_bytes().decode("utf-8-sig"), newline="")))
    ckeys = {key(c["text"]): c["id"] for c in cand}
    cg = [(c["id"], grams(key(c["text"])), gloss_words(c["gloss_en"])) for c in cand]
    sep = {"exact": [], "text_jaccard_ge_0.8": [], "gloss_jaccard_ge_0.8": [], "review_text_0.5_0.8": [], "review_gloss_ge_0.5": []}
    for r in rows:
        if key(r["text"]) in ckeys:
            sep["exact"].append([r["id"], ckeys[key(r["text"])]])
        g, gw = grams(key(r["text"])), gloss_words(r["gloss_en"])
        bt = max(((jacc(g, x), cid) for cid, x, _ in cg))
        bg = max(((jacc(gw, y), cid) for cid, _, y in cg))
        if bt[0] >= 0.8: sep["text_jaccard_ge_0.8"].append([r["id"], bt[1], round(bt[0], 3)])
        elif bt[0] >= 0.5: sep["review_text_0.5_0.8"].append([r["id"], bt[1], round(bt[0], 3)])
        if bg[0] >= 0.8: sep["gloss_jaccard_ge_0.8"].append([r["id"], bg[1], round(bg[0], 3)])
        elif bg[0] >= 0.5: sep["review_gloss_ge_0.5"].append([r["id"], bg[1], round(bg[0], 3)])
    print("separation from candidate:", {k: len(v) for k, v in sep.items()})
    for k in ("review_text_0.5_0.8", "review_gloss_ge_0.5", "text_jaccard_ge_0.8", "gloss_jaccard_ge_0.8"):
        for x in sep[k]:
            d = next(r for r in rows if r["id"] == x[0]); c = next(c for c in cand if c["id"] == x[1])
            print(f"  {k}: {x}  dev: {d['text']} | {d['gloss_en']}\n      cand: {c['text']} | {c['gloss_en']}")
    if sep["exact"] or sep["text_jaccard_ge_0.8"] or sep["gloss_jaccard_ge_0.8"]:
        raise SystemExit("dev set is too close to the evaluation candidate; revise the source")

    # ---------------------------------------------------------------- overlap with training corpora
    raw = load_all()
    corpora = {"dcm_sentiment_kn_all": raw[raw.lang == "kn"].text.tolist(),
               "dcm_offensive_kn_all": sum((read_task_file(DCM_DIR / f"kannada_offensive_{s}.csv") for s in ("train", "dev", "test")), []),
               "dakshina_kn_dev_test": [l.strip() for s in ("dev", "test") for f in ("native", "roman")
                                        for l in open(DAK / f"kn.romanized.rejoined.{s}.{f}.txt", encoding="utf-8") if l.strip()],
               "indicsentiment_kn": [json.loads(l)["INDIC REVIEW"] or "" for s in ("validation", "test")
                                     for l in open(ISENT / f"kn_{s}.jsonl", encoding="utf-8") if l.strip()]}
    ov = {}
    for name, texts in corpora.items():
        keys = {key(t) for t in texts}
        idx = Index(texts)
        exact = [r["id"] for r in rows if key(r["text"]) in keys]
        scored = [(r["id"], *idx.best(r["text"])) for r in rows]
        ov[name] = {"rows": len(texts), "exact": exact, "near_ge_0.8": [[i, s, texts[j][:120]] for i, s, j in scored if s >= 0.8 and i not in exact],
                    "similar_0.5_0.8": [[i, s, texts[j][:120]] for i, s, j in scored if 0.5 <= s < 0.8]}
        print(f"overlap {name}: exact {len(exact)} near {len(ov[name]['near_ge_0.8'])} similar {len(ov[name]['similar_0.5_0.8'])}")
        for x in ov[name]["near_ge_0.8"] + ov[name]["similar_0.5_0.8"]:
            print("   ", x)
    if any(v["exact"] or v["near_ge_0.8"] for v in ov.values()):
        raise SystemExit("dev set overlaps a training corpus; revise the source")

    # ---------------------------------------------------------------- write
    cols = build_eval.COLUMNS
    for r in rows:
        r["source"] = "drafted_by_claude"
    with open(DIR / f"{STEM}.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows({k: r[k] for k in cols} for r in rows)
    with open(DIR / f"{STEM}.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps({k: r[k] for k in cols}, ensure_ascii=False) + "\n")
    report = {"version": VERSION, "decision": "D3 (2026-12-02)",
              "status": "UNVERIFIED DRAFT - labels proposed by Claude; not usable for model selection until a human has verified every row",
              "use": "development only: model selection, calibration, abstention thresholds. Never training. Never mixed with the evaluation candidate.",
              "n": len(rows), "by_label": dict(Counter(r["proposed_label"] for r in rows)),
              "by_category": {c: dict(Counter(r["proposed_label"] for r in rows if r["category"] == c)) for c in dict.fromkeys(r["category"] for r in rows)},
              "by_script": {s: dict(Counter(r["proposed_label"] for r in rows if r["script"] == s)) for s in sorted({r["script"] for r in rows})},
              "by_length": dict(Counter(r["length_bucket"] for r in rows)),
              "with_acceptable_alternative": sum(bool(r["acceptable_alternative"]) for r in rows),
              "separation_from_evaluation_candidate": {"candidate_sha256": CAND_SHA, **sep},
              "overlap_with_training_corpora": ov,
              "sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (SRC, DIR / f"{STEM}.csv", DIR / f"{STEM}.jsonl")}}
    (DIR / "build_report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("n", "by_label", "by_script", "by_length", "with_acceptable_alternative")}, ensure_ascii=False))
    for c, d in report["by_category"].items():
        print(f"  {c:26s} {sum(d.values()):4d}  {d}")
    print("sha256", report["sha256"])


if __name__ == "__main__":
    main()
