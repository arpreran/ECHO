"""Stage 2: validate the Kannada sentiment candidate dataset (read only).

    E:\\ECHO\\.venv\\Scripts\\python experiments\\sentiment_v2_research\\stage2\\validate_candidate.py

Reads the unverified source, the reviewed export, the adjudication record and the candidate. Writes
experiments/sentiment_v2_research/stage2/results/candidate_validation.json. Never writes a dataset file.
Exit code 1 if any hard check fails.
"""
from __future__ import annotations

import csv, hashlib, io, json, sys, unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
from nlp_lab.script import script_profile, tokenize  # noqa: E402

GOLD = ROOT / "datasets" / "gold"
FILES = {
    "unverified_source": GOLD / "kn_sentiment_eval" / "kn_sentiment_eval_v0.1_UNVERIFIED.csv",
    "reviewed_export": GOLD / "kn_sentiment_eval" / "reviews" / "kn_sentiment_eval_v0.1_REVIEWED_20261202-203553_357of357.csv",
    "progress": GOLD / "kn_sentiment_eval" / "reviews" / "progress_v0.1.json",
    "adjudication": GOLD / "kn_sentiment_adjudication_v0.1.csv",
    "candidate": GOLD / "kn_sentiment_gold_candidate_v1.0.csv",
}
EXPECTED_SHA = {  # supplied by the user (adjudication, candidate, export) and by build_report.json (source)
    "adjudication": "5f6862615f51e61d17fb2d970b4a031a0c6c4b424dba08b3e0bf58d8906fa7d0",
    "candidate": "1ac2434d1a074398c4155601e717772bc6af6b67dbe633c885c10e8625b23643",
    "reviewed_export": "ae13e35c73e3479d0628639ade5686c1363fd17e0c7cf1140a4aab1e4b637496",
    "unverified_source": "16290828476c7d2a160879d00efcdc67321e568403d32c287f797416e46040eb",
}
CLASSES = ["positive", "negative", "neutral", "mixed"]
SOURCE_COLS = ["id", "source", "category", "proposed_label", "acceptable_alternative", "tags", "script", "n_words",
               "length_bucket", "text", "gloss_en"]
OUT = Path(__file__).resolve().parent / "results" / "candidate_validation.json"

checks: list[dict] = []


def check(name: str, ok: bool, detail=None, hard: bool = True) -> bool:
    checks.append({"check": name, "pass": bool(ok), "hard": hard, "detail": detail})
    print(f"{'PASS' if ok else ('FAIL' if hard else 'WARN')}  {name}" + (f"  {detail}" if detail not in (None, '', [], {}) else ""))
    return ok


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read_csv(p: Path) -> tuple[list[str], list[dict]]:
    r = csv.DictReader(io.StringIO(p.read_bytes().decode("utf-8-sig"), newline=""))
    return list(r.fieldnames), list(r)


def kappa(a: list[str], b: list[str]) -> float:
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return round((po - pe) / (1 - pe), 4) if pe < 1 else 1.0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    # ---------------------------------------------------------------- files and hashes
    for k, p in FILES.items():
        if not check(f"file exists: {k}", p.exists(), str(p.relative_to(ROOT))):
            return finish()
    hashes = {k: sha(p) for k, p in FILES.items()}
    for k, exp in EXPECTED_SHA.items():
        check(f"sha256 {k}", hashes[k] == exp, hashes[k])
    if not all(c["pass"] for c in checks):
        return finish(hashes)

    src_f, src = read_csv(FILES["unverified_source"])
    exp_f, exp = read_csv(FILES["reviewed_export"])
    adj_f, adj = read_csv(FILES["adjudication"])
    cand_f, cand = read_csv(FILES["candidate"])
    progress = json.loads(FILES["progress"].read_text(encoding="utf-8"))

    # ---------------------------------------------------------------- structure
    check("candidate has 357 rows", len(cand) == 357, len(cand))
    check("adjudication has 22 rows", len(adj) == 22, len(adj))
    check("candidate columns = export columns + adjudicated_label, adjudication_rationale, adjudication_status",
          cand_f == exp_f + ["adjudicated_label", "adjudication_rationale", "adjudication_status"], cand_f)
    ids = [r["id"] for r in cand]
    check("candidate ids unique", len(set(ids)) == len(ids), [i for i, n in Counter(ids).items() if n > 1])
    check("candidate ids = source ids, same order", ids == [r["id"] for r in src])
    check("candidate ids = export ids, same order", ids == [r["id"] for r in exp])
    adj_ids = [r["id"] for r in adj]
    check("adjudication ids unique", len(set(adj_ids)) == len(adj_ids))

    # ---------------------------------------------------------------- preservation
    by_src = {r["id"]: r for r in src}
    by_exp = {r["id"]: r for r in exp}
    diffs = [(r["id"], c) for r in cand for c in SOURCE_COLS if r[c] != by_src[r["id"]][c]]
    check("all 11 source columns identical to the unverified source (incl. text, gloss, proposed_label)", not diffs, diffs[:10])
    diffs = [(r["id"], c) for r in cand for c in exp_f if r[c] != by_exp[r["id"]][c]]
    check("all 13 export columns identical to the reviewed export (incl. verified_label, verifier_notes)", not diffs, diffs[:10])
    prog = {k: v.get("label", "") for k, v in progress.get("reviews", {}).items()}
    mism = [i for i in ids if prog.get(i, "") != by_exp[i]["verified_label"]]
    check("reviewed export verified_label = review-tool progress file", not mism, mism[:10])
    check("progress file is tied to the unverified source hash", progress.get("source_sha256") == EXPECTED_SHA["unverified_source"])

    # ---------------------------------------------------------------- labels
    for col in ("proposed_label", "verified_label", "adjudicated_label"):
        bad = [(r["id"], r[col]) for r in cand if r[col] not in CLASSES]
        check(f"{col}: present and one of {CLASSES} for all rows", not bad, bad[:10])
    bad = [(r["id"], r["acceptable_alternative"]) for r in cand if r["acceptable_alternative"] not in [""] + CLASSES]
    check("acceptable_alternative empty or a valid class", not bad, bad[:10])
    check("no 'drop' rows in the reviewed export", all(r["verified_label"] != "drop" for r in exp))
    status = Counter(r["adjudication_status"] for r in cand)
    check("adjudication_status values", set(status) <= {"no_disagreement_retained", "adjudicated_candidate"}, dict(status))

    # ---------------------------------------------------------------- check 4: adjudication record vs candidate
    by_cand = {r["id"]: r for r in cand}
    missing = [i for i in adj_ids if i not in by_cand]
    check("all 22 adjudication ids exist in the candidate", not missing, missing)
    lab = [(r["id"], r["adjudicated_label"], by_cand[r["id"]]["adjudicated_label"]) for r in adj
           if r["id"] in by_cand and r["adjudicated_label"] != by_cand[r["id"]]["adjudicated_label"]]
    check("adjudicated_label: record = candidate for all 22", not lab, lab)
    fields = {"category": "category", "text": "text", "gloss_en": "gloss_en", "proposed_label": "proposed_label",
              "user_verified_label": "verified_label", "adjudication_rationale": "adjudication_rationale"}
    fd = [(r["id"], a) for r in adj if r["id"] in by_cand for a, c in fields.items() if r[a] != by_cand[r["id"]][c]]
    check("adjudication record text/gloss/category/proposed/user label/rationale = candidate", not fd, fd)
    flagged = {r["id"] for r in cand if r["adjudication_status"] == "adjudicated_candidate"}
    check("rows marked adjudicated_candidate in the candidate = the 22 record ids", flagged == set(adj_ids),
          {"only_in_candidate": sorted(flagged - set(adj_ids)), "only_in_record": sorted(set(adj_ids) - flagged)})
    disagree = {r["id"] for r in cand if r["proposed_label"] != r["verified_label"]}
    check("the 22 adjudicated rows = exactly the rows where user label != draft label", disagree == set(adj_ids),
          {"disagreements_not_adjudicated": sorted(disagree - set(adj_ids)), "adjudicated_without_disagreement": sorted(set(adj_ids) - disagree)})
    nd = [r["id"] for r in cand if r["adjudication_status"] == "no_disagreement_retained"
          and not (r["adjudicated_label"] == r["verified_label"] == r["proposed_label"])]
    check("non-adjudicated rows: adjudicated = verified = proposed", not nd, nd[:10])
    adj_in = [r for r in adj if r["id"] in by_cand]
    outcome = Counter("draft" if r["adjudicated_label"] == r["proposed_label"] else
                      "user" if r["adjudicated_label"] == r["user_verified_label"] else "other" for r in adj_in)
    check("each adjudicated label equals either the draft or the user label", outcome.get("other", 0) == 0, dict(outcome))

    # ---------------------------------------------------------------- text integrity
    t_issues = []
    for r in cand:
        t, i = r["text"], r["id"]
        if t != unicodedata.normalize("NFC", t): t_issues.append((i, "not NFC"))
        if t != t.strip() or "  " in t: t_issues.append((i, "leading/trailing/double space"))
        if "\ufffd" in t: t_issues.append((i, "U+FFFD replacement char"))
        if any(unicodedata.category(ch) == "Cc" for ch in t): t_issues.append((i, "control char"))
        if any(m in t for m in ("à²", "à³", "Ã", "â€")): t_issues.append((i, "mojibake marker"))
        other_indic = [ch for ch in t if 0x0900 <= ord(ch) <= 0x0DFF and not 0x0C80 <= ord(ch) <= 0x0CFF]
        if other_indic: t_issues.append((i, f"non-Kannada Indic chars {other_indic[:3]}"))
        if script_profile(t)["text_type"] != r["script"]: t_issues.append((i, f"script column {r['script']} != recomputed {script_profile(t)['text_type']}"))
        nw = sum(1 for w in tokenize(t) if any(c.isalnum() for c in w))   # same definition as build_eval.py:53
        if str(nw) != r["n_words"]: t_issues.append((i, f"n_words {r['n_words']} != {nw}"))
        if not r["gloss_en"].strip(): t_issues.append((i, "empty gloss"))
    check("Kannada text integrity (NFC, no U+FFFD/control/mojibake, Kannada block only, script and n_words recompute)",
          not t_issues, t_issues[:15])
    dup_text = [t for t, n in Counter(r["text"] for r in cand).items() if n > 1]
    check("no duplicate sentence text", not dup_text, dup_text)
    zw = sum(r["text"].count("\u200c") + r["text"].count("\u200d") for r in cand)
    zw_src = sum(r["text"].count("\u200c") + r["text"].count("\u200d") for r in src)
    check("ZWNJ/ZWJ count unchanged from source", zw == zw_src, {"candidate": zw, "source": zw_src})
    check("source sentence count by origin", Counter(r["source"] for r in cand) == Counter({"drafted_by_claude": 350, "project_owner_manual_test": 7}),
          dict(Counter(r["source"] for r in cand)), hard=False)
    notes = sum(1 for r in cand if r["verifier_notes"].strip())
    check("verifier notes present for disagreements", notes > 0, f"{notes} of 357 rows have notes; 0 of 22 disagreements explained by the reviewer", hard=False)

    # ---------------------------------------------------------------- statistics
    P = [r["proposed_label"] for r in cand]; V = [r["verified_label"] for r in cand]; A = [r["adjudicated_label"] for r in cand]
    cats = sorted({r["category"] for r in cand})
    per_cat = {}
    for c in cats:
        rs = [r for r in cand if r["category"] == c]
        per_cat[c] = {"n": len(rs), "user_vs_draft_agree": sum(r["proposed_label"] == r["verified_label"] for r in rs),
                      "adjudicated": sum(r["adjudication_status"] == "adjudicated_candidate" for r in rs),
                      "labels": dict(Counter(r["adjudicated_label"] for r in rs))}
    confusion = {p: {v: sum(1 for x, y in zip(P, V) if x == p and y == v) for v in CLASSES} for p in CLASSES}
    stats = {
        "label_distribution": {"proposed": dict(Counter(P)), "verified": dict(Counter(V)), "adjudicated": dict(Counter(A))},
        "user_vs_draft": {"agree": sum(p == v for p, v in zip(P, V)), "n": len(P),
                          "percent": round(100 * sum(p == v for p, v in zip(P, V)) / len(P), 2), "cohen_kappa": kappa(P, V),
                          "confusion_rows_draft_cols_user": confusion,
                          "note": "Agreement between the user and Claude's draft labels; NOT inter-annotator agreement "
                                  "between two independent humans."},
        "adjudicated_vs_draft": {"agree": sum(p == a for p, a in zip(P, A)), "cohen_kappa": kappa(P, A)},
        "adjudicated_vs_user": {"agree": sum(v == a for v, a in zip(V, A)), "cohen_kappa": kappa(V, A)},
        "adjudication_outcome": dict(outcome),
        "by_script": {s: dict(Counter(r["adjudicated_label"] for r in cand if r["script"] == s)) for s in ("native", "romanized", "mixed_script")},
        "by_length": dict(Counter(r["length_bucket"] for r in cand)),
        "per_category": per_cat,
        "adjudicated_rows": [{k: r[k] for k in ("id", "category", "proposed_label", "user_verified_label", "adjudicated_label")} for r in adj],
    }
    return finish(hashes, stats)


def finish(hashes=None, stats=None) -> int:
    hard_fail = [c["check"] for c in checks if c["hard"] and not c["pass"]]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"files": {k: str(p.relative_to(ROOT)) for k, p in FILES.items()}, "sha256": hashes,
                               "checks": checks, "hard_failures": hard_fail, "statistics": stats},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n{sum(c['pass'] for c in checks)}/{len(checks)} checks passed; hard failures: {len(hard_fail)}  -> {OUT.relative_to(ROOT)}")
    return 1 if hard_fail else 0


if __name__ == "__main__":
    sys.exit(main())
