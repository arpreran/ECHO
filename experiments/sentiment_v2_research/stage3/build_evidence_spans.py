"""Decision D4: draft negation-cue and contrast-marker spans (AI-drafted, UNVERIFIED) for the Kannada sets.

    E:\\ECHO\\.venv\\Scripts\\python experiments\\sentiment_v2_research\\stage3\\build_evidence_spans.py

Writes datasets/gold/kn_sentiment_evidence/
  kn_evidence_spans_candidate_v0.1_DRAFT.csv   spans in the 357-row evaluation candidate (HELD OUT: never used to
                                               build or tune a cue lexicon; only to measure one)
  kn_evidence_spans_dev_v0.1_DRAFT.csv         spans in the 184-row development set (may be used to build/tune)
  kn_evidence_rows_v0.1_DRAFT.csv              one row per sentence for the human verifier (marked cues, a column
                                               for missed cues)
  build_report.json                            counts, hashes, and every scanned form that was REJECTED
The candidate and dev files are read only; their sha256 is checked.

How spans were drafted: every token matching a broad scan pattern was listed, and Claude decided per surface form
(tables below). Decisions are therefore consistent across sentences but they are Claude's, not a human's.
Spans mark the cue token only (Kannada negation is mostly a verbal suffix, so the span is the inflected word);
negation scope and NPIs (ಯಾರೂ, ಯಾವುದೇ, ಏನೂ, ಒಂದೂ ...) are not marked. Lexical antonym prefixes (ಅ-ತೃಪ್ತಿ) are not
negation cues here.
"""
from __future__ import annotations

import csv, hashlib, io, json, re, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
from nlp_lab.script import TOKEN_RE  # noqa: E402

CAND = ROOT / "datasets" / "gold" / "kn_sentiment_gold_candidate_v1.0.csv"
CAND_SHA = "1ac2434d1a074398c4155601e717772bc6af6b67dbe633c885c10e8625b23643"
DEV = ROOT / "datasets" / "gold" / "kn_sentiment_dev" / "kn_sentiment_dev_v0.1_UNVERIFIED.csv"
DEV_SHA = "3f80fc31522b894ce5c2b04b9641b62068a15327748384c5c94b5db045efbd8f"
OUT = ROOT / "datasets" / "gold" / "kn_sentiment_evidence"

# ---- negation cues (surface form -> subtype)
NEG_SUFFIX = """ಇರಲಿಲ್ಲ ಚೆನ್ನಾಗಿಲ್ಲ ಇಷ್ಟವಾಗಲಿಲ್ಲ ಬರುವುದಿಲ್ಲ ಸಾಧ್ಯವಿಲ್ಲ ಹೋಗುವುದಿಲ್ಲ ಆಗಲಿಲ್ಲ ಆಗಿಲ್ಲ ಉತ್ತರಿಸಲಿಲ್ಲ ನೋಡಿಲ್ಲ ಮಾಡಿಲ್ಲ
ಹೊಸತನವಿಲ್ಲ ಹುರುಳಿಲ್ಲ ಸರಿಯಾಗಿಲ್ಲ ಮುಟ್ಟಲಿಲ್ಲ ಚೆನ್ನಾಗಿರಲಿಲ್ಲ ನಿರ್ಧಾರವಲ್ಲ ತೃಪ್ತಿಕರವಾಗಿಲ್ಲ ಉಳಿಯುವಂತಿಲ್ಲ ಮಾಡುವುದಿಲ್ಲ ಕಾಣಲಿಲ್ಲ
ಸಹಕರಿಸಲಿಲ್ಲ ಅನುಭವವಾಗಿರಲಿಲ್ಲ ವಿಷಾದವಿಲ್ಲ ದುಬಾರಿಯಲ್ಲ ಕಷ್ಟವಾಗಲಿಲ್ಲ ಕೆಟ್ಟದಲ್ಲ ಇರುವುದಿಲ್ಲ ಹೋಗಲಿಲ್ಲ ಸ್ವೀಕರಿಸುವುದಿಲ್ಲ ಗೊತ್ತಿರಲಿಲ್ಲ
ಮೌಲ್ಯವಿಲ್ಲ ಬಗೆಹರಿಯಲಿಲ್ಲ ಆರಂಭವಾಗಿರಲಿಲ್ಲ ಇಷ್ಟಪಡುವುದಿಲ್ಲ ಆಗುತ್ತಿಲ್ಲ ಕೈಗೊಂಡಿಲ್ಲ ಅಗತ್ಯವಿಲ್ಲ ಆಗ್ಲಿಲ್ಲ ಸರಿಯಿರಲಿಲ್ಲ ಕಾಣಿಸುತ್ತಿಲ್ಲ
ಉತ್ತರಿಸುತ್ತಿಲ್ಲ ಚನಾಗಿಲ್ಲ ಅರ್ಥವಾಗಲಿಲ್ಲ ಉತ್ತರಿಸಲ್ಲ ಖರೀದಿಸುವುದಿಲ್ಲ ನೀಡುವುದಿಲ್ಲ ನೋಡುವಂಥದ್ದಲ್ಲ ಪ್ರಯೋಜನವಾಗಲಿಲ್ಲ ಬಂದಿಲ್ಲ ಬದಲಾಗಿಲ್ಲ ಬರಲಿಲ್ಲ
ಬೇಸರವಾಗಲಿಲ್ಲ ಮೆಚ್ಚುವಂತಿರಲಿಲ್ಲ ರುಚಿಯಾಗಿರಲಿಲ್ಲ ಸಿಗಲಿಲ್ಲ ಸ್ಪಂದಿಸಲಿಲ್ಲ ತಕ್ಕಂಗಿಲ್ಲ
ettalla baralla maadalla chennagirlilla aaglilla chennagilla kelorilla""".split()
NEG = {**{t: "suffix" for t in NEG_SUFFIX},
       **{t: "free" for t in ("ಇಲ್ಲ", "ಅಲ್ಲ", "alla", "illa")},
       **{t: "prohibitive" for t in ("ಖರೀದಿಸಬೇಡಿ", "ತಗೋಬೇಡಿ", "hogbedi")},
       **{t: "negative_participle" for t in ("ಬದಲಾಯಿಸದೆ",)},
       **{t: "lexicalised" for t in ("ಪರವಾಗಿಲ್ಲ", "paravagilla")},
       **{t: "english" for t in ("no", "not", "Not")}}
# ---- contrast markers
CONTRAST = {**{t: "conjunction" for t in ("ಆದರೆ", "ಆದ್ರೆ", "aadre", "adre")},
            **{t: "concessive_conjunction" for t in ("ಆದರೂ", "ಆದ್ರೂ", "aadru")},
            **{t: "concessive_suffix" for t in ("ಮಾಡಿದರೂ", "ತೊಂದರೆಗಳಿದ್ದರೂ", "ಸಭ್ಯರಾಗಿದ್ದರೂ", "ಉದ್ದವಾಗಿದ್ದರೂ", "ರುಚಿಯಾಗಿದ್ದರೂ",
                                                "ಬರುತ್ತಿದ್ದರೂ", "ನೀಡಿದರೂ", "ಕೊಟ್ಟರೂ", "ವಯಸ್ಸಾಗಿದ್ದರೂ", "ಚಿತ್ರವಾದರೂ")},
            **{t: "contrastive_focus" for t in ("ಮಾತ್ರ",)},
            **{t: "english" for t in ("but", "But", "however", "though")}}
SCAN = re.compile(r"(ಲ್ಲ|ಬೇಡ|ದೆ$|ಲಾರ|ಆದರೆ|ಆದ್ರೆ|ರೂ$|ದ್ರೂ|ಮಾತ್ರ|ಬದಲು|ಆದಾಗ್ಯೂ|ಅಲ್ವ|^not$|^no$|^never$|^but$|^however$|^though$|"
                  r"illa|alla|bed[ai]$|lla$|aadre|^adre$|aadru)", re.I)


def read(p: Path) -> list[dict]:
    return list(csv.DictReader(io.StringIO(p.read_bytes().decode("utf-8-sig"), newline="")))


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def spans_for(dataset: str, rows: list[dict]) -> tuple[list[dict], Counter, list[dict]]:
    spans, rejected, per_row = [], Counter(), []
    for r in rows:
        mine = []
        for m in TOKEN_RE.finditer(r["text"]):
            t = m.group(0)
            if t in NEG:
                mine.append(("negation", NEG[t], t, m.start(), m.end()))
            elif t in CONTRAST:
                mine.append(("contrast", CONTRAST[t], t, m.start(), m.end()))
            elif SCAN.search(t):
                rejected[t] += 1
        for c in mine:
            assert r["text"][c[3]:c[4]] == c[2]
            spans.append({"dataset": dataset, "row_id": r["id"], "cue_type": c[0], "subtype": c[1], "cue_text": c[2],
                          "start": c[3], "end": c[4], "annotator": "claude_draft", "verified": "", "verifier_notes": ""})
        per_row.append({"dataset": dataset, "row_id": r["id"], "text": r["text"],
                        "negation_cues": " | ".join(c[2] for c in mine if c[0] == "negation"),
                        "contrast_markers": " | ".join(c[2] for c in mine if c[0] == "contrast"),
                        "missed_cues": "", "verifier_notes": ""})
    return spans, rejected, per_row


def write(path: Path, rows: list[dict]) -> None:
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if sha(CAND) != CAND_SHA or sha(DEV) != DEV_SHA:
        raise SystemExit("input hash changed")
    cand, dev = read(CAND), read(DEV)
    OUT.mkdir(parents=True, exist_ok=True)
    rep = {"decision": "D4 (2026-12-02)", "status": "AI-DRAFTED, UNVERIFIED: a Kannada speaker must verify every span and add missed cues",
           "inputs": {"candidate_sha256": CAND_SHA, "dev_sha256": DEV_SHA},
           "use_rule": "Candidate spans are held out: they measure a cue detector; they are never used to build or tune one.",
           "known_limitation": "The same author drafted the sentences, these spans and (later) any cue lexicon; a lexicon copied from "
                               "these tables would score ~100% by construction. Human verification (missed cues) is what makes the "
                               "candidate spans an independent check.", "files": {}}
    for name, rows in (("candidate", cand), ("dev", dev)):
        spans, rejected, per_row = spans_for(name, rows)
        f = OUT / f"kn_evidence_spans_{name}_v0.1_DRAFT.csv"
        write(f, spans)
        cats = {}
        for c in sorted({r["category"] for r in rows}):
            ids = {r["id"] for r in rows if r["category"] == c}
            cats[c] = {"rows": len(ids), "rows_with_negation": len({s["row_id"] for s in spans if s["row_id"] in ids and s["cue_type"] == "negation"}),
                       "rows_with_contrast": len({s["row_id"] for s in spans if s["row_id"] in ids and s["cue_type"] == "contrast"})}
        rep["files"][f.name] = {"sha256": sha(f), "spans": len(spans), "by_type": dict(Counter(s["cue_type"] for s in spans)),
                                "by_subtype": dict(Counter(f"{s['cue_type']}:{s['subtype']}" for s in spans)),
                                "rows_with_any_cue": len({s["row_id"] for s in spans}), "per_category": cats,
                                "scanned_but_rejected_forms": dict(rejected.most_common())}
        rep.setdefault("_rows", []).extend(per_row)
        print(name, rep["files"][f.name]["spans"], rep["files"][f.name]["by_subtype"])
    rows_file = OUT / "kn_evidence_rows_v0.1_DRAFT.csv"
    write(rows_file, rep.pop("_rows"))
    rep["files"][rows_file.name] = {"sha256": sha(rows_file)}
    rep["tables"] = {"negation": NEG, "contrast": CONTRAST, "scan_pattern": SCAN.pattern}
    (OUT / "build_report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    for n, v in rep["files"].items():
        if "per_category" in v:
            print(n, {c: (x["rows"], x["rows_with_negation"], x["rows_with_contrast"]) for c, x in v["per_category"].items() if c in ("negation", "contrastive", "mixed")})
            print("   rejected forms:", " ".join(list(v["scanned_but_rejected_forms"])[:80]))


if __name__ == "__main__":
    main()
