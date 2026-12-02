"""Stage 2: dataset and artifact integrity manifest (read only).

    E:\\ECHO\\.venv\\Scripts\\python experiments\\sentiment_v2_research\\stage2\\build_manifest.py

sha256, size and row count of every file the sentiment v2 work depends on, plus the production model artifacts
(read from E:\\ECHO, never written). Writes docs/sentiment_v2/stage2/DATASET_INTEGRITY_MANIFEST.json.
Re-run later and diff to prove nothing changed.
"""
from __future__ import annotations

import hashlib, json, os, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PROD = Path(os.environ.get("ECHO_PROD", r"E:\ECHO"))
OUT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "docs" / "sentiment_v2" / "stage2" / "DATASET_INTEGRITY_MANIFEST.json"
GOLD = ROOT / "datasets" / "gold"
DCM = ROOT / "datasets" / "raw" / "dravidiancodemix" / "DravidianCodeMix"
DAK = ROOT / "datasets" / "raw" / "dakshina_v1.0_full" / "dakshina_dataset_v1.0" / "kn" / "romanized"

GROUPS = {
    "kn_gold_candidate (UNFROZEN)": [GOLD / "kn_sentiment_gold_candidate_v1.0.csv", GOLD / "kn_sentiment_adjudication_v0.1.csv"],
    "kn_eval_v0.1 source and review record": sorted((GOLD / "kn_sentiment_eval").glob("*.*")) + sorted((GOLD / "kn_sentiment_eval" / "source").glob("*"))
                                              + sorted((GOLD / "kn_sentiment_eval" / "reviews").glob("*")),
    "dravidiancodemix sentiment (CC BY 4.0)": sorted(DCM.glob("*sentiment*")),
    "dravidiancodemix offensive (same comments; NOT for sentiment training)": sorted(DCM.glob("*offensive*")),
    "dakshina kn sentences (CC BY-SA 4.0)": sorted(DAK.glob("kn.romanized.rejoined.*.txt")),
    "indicsentiment kn/ta/ml (CC0; supplementary OOD eval only, binary, 13-way parallel)": sorted((ROOT / "datasets" / "downloads").glob("indicsentiment_*/*.jsonl")),
    "kn dev set v0.1 (D3; UNVERIFIED draft)": sorted((GOLD / "kn_sentiment_dev").rglob("*.*")),
    "kn second annotation package v0.1 (D1; blind; no annotation yet)": sorted((GOLD / "kn_sentiment_second_annotation").rglob("*.*")),
    "kn negation/contrast spans v0.1 (D4; UNVERIFIED draft)": sorted((GOLD / "kn_sentiment_evidence").rglob("*.*")),
    "production sentiment models (E:\\ECHO, read only)": sorted((PROD / "models" / "sentiment").glob("*.joblib")),
    "production sentiment results (E:\\ECHO, read only)": [PROD / "experiments" / "results" / "sentiment_results.json",
                                                           PROD / "experiments" / "results" / "sentiment_v2" / "routing_comparison.json",
                                                           PROD / "experiments" / "results" / "dataset_audit.json",
                                                           PROD / "models" / "registry.json"],
}


def info(p: Path) -> dict:
    b = p.read_bytes()
    rows = None
    if p.suffix in (".csv", ".tsv", ".txt", ".jsonl", ".src"):
        rows = b.count(b"\n") + (0 if b.endswith(b"\n") or not b else 1)
    base = ROOT if p.is_relative_to(ROOT) else PROD
    return {"path": str(p.relative_to(base)).replace("\\", "/"), "root": "research" if base == ROOT else "production",
            "bytes": len(b), "lines": rows, "sha256": hashlib.sha256(b).hexdigest(),
            "mtime": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(p.stat().st_mtime))}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    groups = {g: [info(p) for p in ps if p.is_file()] for g, ps in GROUPS.items()}
    reg = json.loads((PROD / "models" / "registry.json").read_text(encoding="utf-8"))
    reg_check = []
    for m in reg["models"]:
        for a in m.get("artifacts", []):
            if a["path"].startswith("models/sentiment/"):
                actual = hashlib.sha256((PROD / a["path"]).read_bytes()).hexdigest()
                reg_check.append({"model": m["id"], "registry_sha256_16": a["sha256_16"], "actual_prefix": actual[:16],
                                  "match": actual.startswith(a["sha256_16"])})
    doc = {"generated": time.strftime("%Y-%m-%dT%H:%M:%S"), "purpose": "Integrity baseline for ECHO Sentiment v2 Stage 2",
           "groups": groups, "registry_vs_artifact": reg_check}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    for g, fs in groups.items():
        print(f"{g}: {len(fs)} files")
    print("registry sha prefixes match artifacts:", all(r["match"] for r in reg_check), len(reg_check))
    print("->", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
