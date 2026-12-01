"""Stage 2: dataset inventory and quality report for the processed LID v2 data.

Run after build_datasets.py:
    .venv\\Scripts\\python experiments\\lid_v2\\dataset_report.py
Writes experiments/results/lid_v2/dataset_report.json (aggregate statistics only).
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
from nlp_lab.data import parse_line  # noqa: E402


def counts(df: pd.DataFrame, cols: list[str]) -> dict:
    return {"/".join(map(str, k)) if isinstance(k, tuple) else str(k): int(v) for k, v in df.groupby(cols).size().items()}


def dcm_offensive_overlap() -> dict:
    """The DravidianCodeMix release also has offensive-language files built from the same comments.
    v1 and v2 use only the sentiment files; this measures how much the offensive files would leak."""
    pairs = {"kn": ("kannada_sentiment", "kannada_offensive"), "ml": ("mal_full_sentiment", "mal_full_offensive"),
             "ta": ("tamil_sentiment_full", "tamil_offensive_full")}
    out = {}
    for lang, (sent, off) in pairs.items():
        keys = {}
        for name in (sent, off):
            for split in ("train", "dev", "test"):
                with open(C.DCM_DIR / f"{name}_{split}.csv", encoding="utf-8-sig") as f:
                    keys[(name, split)] = {C.norm_key(p[0]) for line in f if (p := parse_line(line))}
        out[lang] = {
            "offensive_test_keys": len(keys[(off, "test")]),
            "offensive_test_in_sentiment_train": len(keys[(off, "test")] & keys[(sent, "train")]),
            "offensive_train_in_sentiment_test": len(keys[(off, "train")] & keys[(sent, "test")]),
        }
    return out


def main() -> None:
    C.RESULTS.mkdir(parents=True, exist_ok=True)
    s = pd.DataFrame(C.read_jsonl_gz(C.PROCESSED / "sentences.jsonl.gz"))
    w = pd.DataFrame(C.read_jsonl_gz(C.PROCESSED / "words.jsonl.gz"))
    cm = C.read_jsonl_gz(C.PROCESSED / "codemix_synthetic_test.jsonl.gz")
    sv = pd.DataFrame(C.read_jsonl_gz(C.PROCESSED / "spelling_variants_test.jsonl.gz"))
    manifest = json.loads((C.PROCESSED / "manifest.json").read_text(encoding="utf-8"))

    s["flag_list"] = s.quality_flags.map(lambda f: f or ["none"])
    flags = s.explode("flag_list")
    rom = s[s.form == "romanized"]
    report = {
        "manifest_dedup": manifest["sentences"]["dedup"],
        "sentences": {
            "total": int(len(s)),
            "by_split_label": counts(s, ["split", "label"]),
            "by_split_source_label": counts(s, ["split", "source", "label"]),
            "by_split_form_label": counts(s, ["split", "form", "label"]),
            "romanized_informal_by_split_label": counts(rom[rom.source == "dravidiancodemix"], ["split", "label"]),
            "romanized_by_split_length_label": counts(rom, ["split", "length_bucket", "label"]),
            "clean_share_by_source_label": {f"{a}/{b}": round(float(g.clean.mean()), 4)
                                            for (a, b), g in s[s.form == "romanized"].groupby(["source", "label"])},
            "quality_flags_by_source_label": counts(flags[flags.form == "romanized"], ["source", "label", "flag_list"]),
            "flag_rate_short_test_romanized": {
                lab: round(float((~g.clean).mean()), 4) for lab, g in
                rom[(rom.split == "test") & (rom.n_words <= 3)].groupby("label")},
            "median_words_by_source_label": {f"{a}/{b}": float(g.n_words.median()) for (a, b), g in rom.groupby(["source", "label"])},
            "test_v1_seen": int(s[(s.split == "test")].v1_seen.sum()),
            "other_indic_fine_labels_train": counts(s[(s.label == "other_indic") & (s.split == "train")], ["fine_label"]),
        },
        "words": {
            "total_unique_strings": int(len(w)),
            "by_split_label": counts(w.explode("labels"), ["split", "labels"]),
            "ambiguous_rate_by_split": {k: round(float(g.ambiguous.mean()), 4) for k, g in w.groupby("split")},
            "machine_mined_only_share_by_split_label": {f"{a}/{b}": round(float(g.machine_mined_only.mean()), 4)
                                                        for (a, b), g in w.explode("labels").groupby(["split", "labels"])},
            "named_entity_share_by_split": {k: round(float(g.named_entity.mean()), 4) for k, g in w.groupby("split")},
            "test_seen_by_v1_share_by_label": {k: round(float(g.seen_by_v1.mean()), 4)
                                               for k, g in w[w.split == "test"].explode("labels").groupby("labels")},
            "median_length_by_split_label": {f"{a}/{b}": float(g.length.median())
                                             for (a, b), g in w.explode("labels").groupby(["split", "labels"])},
            "sources_by_split": counts(w.explode("sources"), ["split", "sources"]),
            "split_moves": manifest["words"]["rows_moved_to_higher_priority_split"],
        },
        "codemix_synthetic_test": {
            "sentences": len(cm),
            "token_gold_counts": dict(Counter(t["gold"] for e in cm for t in e["tokens"])),
            "by_matrix_language": dict(Counter(e["matrix_language"] for e in cm)),
        },
        "spelling_variants_test": {"items": int(len(sv)), "by_label": sv.label.value_counts().to_dict(),
                                   "changes_per_item": sv.changes.map(len).value_counts().to_dict()},
        "dcm_offensive_vs_sentiment_overlap": dcm_offensive_overlap(),
        "dcm_not_language_pool": manifest["dcm_not_language_pool"],
    }
    (C.RESULTS / "dataset_report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
