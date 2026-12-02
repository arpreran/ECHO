"""Pipeline test for analyze_second_annotation.py on SYNTHETIC exports (no human labels are created or stored).

    E:\\ECHO\\.venv\\Scripts\\python experiments\\sentiment_v2_research\\stage3\\test_analyze_second_annotation.py

Synthetic export A copies the candidate labels (expect 100% agreement, kappa 1); export B copies the project
owner's labels (expect the 22 disputed rows to side with the owner); export C is incomplete (expect refusal).
All files live in a temporary folder that is deleted afterwards.
"""
from __future__ import annotations

import csv, io, shutil, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import analyze_second_annotation as A  # noqa: E402

ok = []


def check(name, cond, extra=""):
    ok.append(bool(cond)); print(f"{'PASS' if cond else 'FAIL'} {name} {extra}")


def write(path: Path, rows: list[dict]) -> None:
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "text", "verified_label", "verifier_notes"]); w.writeheader(); w.writerows(rows)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    blind = A.read(A.DIR / "kn_second_annotation_v0.1_BLIND.csv")
    key = {r["blind_id"]: r for r in A.read(A.DIR / "key" / "kn_second_annotation_v0.1_KEY.csv")}
    cand = {r["id"]: r for r in A.read(A.CAND)}
    tmp = Path(tempfile.mkdtemp(prefix="kn2a_synthetic_"))
    try:
        a = tmp / "A.csv"
        write(a, [{"id": r["id"], "text": r["text"], "verified_label": cand[key[r["id"]]["candidate_id"]]["adjudicated_label"], "verifier_notes": ""} for r in blind])
        ra = A.analyse(a, A.DIR / "key" / "kn_second_annotation_v0.1_KEY.csv", A.CAND)
        check("A: contested agreement 100%, kappa 1", ra["contested"]["vs_candidate"]["percent"] == 100.0 and ra["contested"]["vs_candidate"]["cohen_kappa"] == 1.0)
        check("A: 70 contested + 4 other disputed + 26 controls", ra["contested"]["vs_candidate"]["n"] == 70 and ra["disputed_outside_contested"]["vs_candidate"]["n"] == 4 and ra["control"]["vs_candidate"]["n"] == 26)
        # kn-eval-0208 was adjudicated to the owner's label, so candidate == owner on 1 of the 22 rows
        check("A: 22 previously disputed rows found, all side with candidate", ra["previously_disputed_22"] == {"n": 22, "a2_sides_with_candidate": 22, "a2_sides_with_owner": 1, "a2_other": 0})
        b = tmp / "B.csv"
        write(b, [{"id": r["id"], "text": r["text"], "verified_label": cand[key[r["id"]]["candidate_id"]]["verified_label"], "verifier_notes": "alt: neutral"} for r in blind])
        rb = A.analyse(b, A.DIR / "key" / "kn_second_annotation_v0.1_KEY.csv", A.CAND)
        check("B: disputed rows side with the owner", rb["previously_disputed_22"]["a2_sides_with_owner"] == 22)
        check("B: 21 disagreements with candidate listed (0208 candidate == owner)", len(rb["disagreements_with_candidate"]) == 21)
        check("B: alt note parsed", all(r["a2_alt"] == "neutral" for r in rb["disagreements_with_candidate"]))
        c = tmp / "C.csv"
        rows = [{"id": r["id"], "text": r["text"], "verified_label": "", "verifier_notes": ""} for r in blind]
        write(c, rows)
        try:
            A.analyse(c, A.DIR / "key" / "kn_second_annotation_v0.1_KEY.csv", A.CAND); refused = False
        except SystemExit:
            refused = True
        check("C: incomplete export refused", refused)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"{sum(ok)}/{len(ok)} passed (synthetic data only)")
    sys.exit(0 if all(ok) else 1)


if __name__ == "__main__":
    main()
