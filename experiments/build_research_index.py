"""Generate the research indexes served to the Dataset Explorer and Experiment History pages.

    python experiments/build_research_index.py

Writes (from real files only; nothing is typed in except descriptive text):
  experiments/results/dataset_inventory.json   datasets, licences, sizes, splits, class distributions, quality, annotation
  experiments/results/experiment_index.json    every experiment output file, its date, script, models, headline metrics
"""
from __future__ import annotations

import gzip
import json
import os
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "experiments" / "results"
PROC = ROOT / "datasets" / "processed" / "lid_v2"
DAK = ROOT / "datasets" / "raw" / "dakshina_v1.0_full" / "dakshina_dataset_v1.0"


def rd(p: Path):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def jsonl(p: Path):
    with gzip.open(p, "rt", encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)


def mtime(p: Path) -> str:
    return time.strftime("%Y-%m-%dT%H:%M", time.localtime(p.stat().st_mtime))


def rel(p: Path) -> str:
    return str(p.relative_to(ROOT)).replace("\\", "/")


# ================================================================= datasets
def nested(c: Counter) -> dict:
    out: dict = defaultdict(dict)
    for (a, b), n in sorted(c.items()):
        out[a][b] = n
    return dict(out)


def datasets() -> dict:
    man = rd(PROC / "manifest.json") or {}
    sent = Counter(); form = Counter(); flags = Counter(); src_split = Counter(); length = Counter(); clean = Counter()
    if (PROC / "sentences.jsonl.gz").exists():
        for r in jsonl(PROC / "sentences.jsonl.gz"):
            sent[(r["split"], r["label"])] += 1
            form[(r["source"], r["form"])] += 1
            src_split[(r["source"], r["split"])] += 1
            length[(r["split"], r["length_bucket"])] += 1
            clean[(r["split"], "clean" if r["clean"] else "flagged")] += 1
            for f in r["quality_flags"]:
                flags[f] += 1
    words = Counter(); wsrc = Counter(); attested = Counter(); ambiguous = 0
    if (PROC / "words.jsonl.gz").exists():
        for w in jsonl(PROC / "words.jsonl.gz"):
            words[(w["split"], w["labels"][0] if len(w["labels"]) == 1 else "multi-label")] += 1
            for s in w["sources"]:
                wsrc[s] += 1
            attested["human-attested" if w["human_attested"] else "machine-mined only"] += 1
            ambiguous += bool(w["ambiguous"])
    spell = Counter(r["label"] for r in jsonl(PROC / "spelling_variants_test.jsonl.gz")) if (PROC / "spelling_variants_test.jsonl.gz").exists() else Counter()
    cm = list(jsonl(PROC / "codemix_synthetic_test.jsonl.gz")) if (PROC / "codemix_synthetic_test.jsonl.gz").exists() else []
    cm_tok = Counter(t["gold"] for e in cm for t in e["tokens"])
    audit = rd(RES / "dataset_audit.json") or {}
    lex = {}
    for lang in ("kn", "ta", "ml", "te"):
        lex[lang] = {}
        for split in ("train", "dev", "test"):
            p = DAK / lang / "lexicons" / f"{lang}.translit.sampled.{split}.tsv"
            if p.exists():
                with open(p, encoding="utf-8") as f:
                    lex[lang][split] = sum(1 for _ in f)
    gold_dir = ROOT / "datasets" / "gold" / "lid_v2"
    gold_items = (gold_dir / "gold_v1.jsonl").exists()
    src = [
        {"id": "dakshina", "name": "Dakshina v1.0", "kind": "source", "licence": "CC BY-SA 4.0",
         "url": "https://github.com/google-research-datasets/dakshina", "citation": "Roark et al. (2020), LREC",
         "languages": ["kn", "ta", "ml", "te", "bn", "gu", "hi", "mr", "pa", "sd", "si", "ur"],
         "used_for": "LID sentences (native + romanized), word lexicons, transliteration",
         "annotation": "Human romanizations (crowd-sourced) of native Wikipedia text", "checksum": (man.get("input_sha256") or {}).get("dakshina_tar")},
        {"id": "aksharantar", "name": "Aksharantar", "kind": "source", "licence": "CC BY (manually collected), CC0 (mined)",
         "url": "https://huggingface.co/datasets/ai4bharat/Aksharantar", "citation": "Madhani et al. (2023), Findings of EMNLP",
         "languages": ["kn", "ta", "ml", "te"], "used_for": "Word-level LID pool; secondary transliteration test",
         "annotation": "Mixed: manually collected and machine-mined pairs (flagged per row)", "checksum": (man.get("input_sha256") or {}).get("aksharantar_revision")},
        {"id": "dravidiancodemix", "name": "DravidianCodeMix-2020", "kind": "source", "licence": "CC BY 4.0",
         "url": "https://zenodo.org/record/4750858", "citation": "Chakravarthi et al. (2022), Language Resources and Evaluation",
         "languages": ["kn", "ta", "ml"], "used_for": "Sentiment (3 classes); informal romanized LID sentences",
         "annotation": "Human sentiment labels; language label = source thread, not the text",
         "sentiment_cleaning": audit.get("cleaning"), "sentiment_label_distribution": audit.get("clean_label_distribution")},
        {"id": "tatoeba", "name": "Tatoeba English sentences", "kind": "source", "licence": "CC BY 2.0 FR",
         "url": "https://tatoeba.org/en/downloads", "citation": "Tatoeba Project", "languages": ["en"],
         "used_for": "English LID class; English reference lexicon", "annotation": "Community-contributed sentences",
         "checksum": (man.get("input_sha256") or {}).get("tatoeba")},
    ]
    derived = [
        {"id": "lid_v2_sentences", "name": "LID v2 sentences", "kind": "processed", "file": rel(PROC / "sentences.jsonl.gz"),
         "rows": sum(sent.values()), "labels": ["en", "kn", "ta", "ml", "te", "other_indic"],
         "split_by_label": nested(sent), "source_by_form": nested(form), "source_by_split": nested(src_split),
         "length_buckets": nested(length), "clean_vs_flagged": nested(clean), "quality_flags": dict(flags),
         "dedup": (man.get("sentences") or {}).get("dedup"), "annotation": "Upstream labels; quality flags computed by rule",
         "quality_status": "Cleaned and leakage-checked (no normalised-key overlap between splits)"},
        {"id": "lid_v2_words", "name": "LID v2 words", "kind": "processed", "file": rel(PROC / "words.jsonl.gz"),
         "rows": sum(words.values()), "split_by_label": nested(words), "sources": dict(wsrc), "attestation": dict(attested),
         "ambiguous_strings": ambiguous, "annotation": "Upstream lexicon labels",
         "quality_status": "One split per string (test > val > train); multi-language strings marked ambiguous"},
        {"id": "spelling_variants", "name": "Spelling variants (test)", "kind": "augmented",
         "file": rel(PROC / "spelling_variants_test.jsonl.gz"), "rows": sum(spell.values()), "labels_count": dict(spell),
         "annotation": "AUGMENTED: rule-generated perturbations of test sentences, each traceable to its parent",
         "quality_status": "Synthetic; not natural spelling variation"},
        {"id": "codemix_synthetic", "name": "Synthetic code-mixed tokens (test)", "kind": "synthetic",
         "file": rel(PROC / "codemix_synthetic_test.jsonl.gz"), "rows": len(cm), "tokens": sum(cm_tok.values()),
         "token_labels": dict(cm_tok), "annotation": "SYNTHETIC: gold token labels by construction (English words inserted)",
         "quality_status": "Synthetic; not human-annotated"},
        {"id": "translit_lexicons", "name": "Transliteration lexicons (Dakshina)", "kind": "processed",
         "rows": sum(sum(v.values()) for v in lex.values()), "by_language_split": lex,
         "annotation": "Human-attested romanizations of native words", "quality_status": "Upstream splits, disjoint by native word"},
        {"id": "gold_lid_v2", "name": "LID gold set (human annotation)", "kind": "gold", "rows": 0 if not gold_items else None,
         "annotation": "Two independent annotators + adjudication (guidelines in datasets/gold/lid_v2)",
         "quality_status": "PENDING: annotation not carried out; no gold results exist" if not gold_items else "available",
         "files": sorted(p.name for p in gold_dir.glob("*")) if gold_dir.exists() else []},
    ]
    return {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "generator": "experiments/build_research_index.py",
            "manifest": rel(PROC / "manifest.json"), "sources": src, "derived": derived}


# ============================================================== experiments
def fmt(v):
    return round(v, 4) if isinstance(v, float) else v


def experiments() -> list[dict]:
    E = []

    def add(path: Path, title: str, category: str, script: str, status: str, models: list[str], dataset: str, metrics: dict, note: str = ""):
        if path.exists():
            E.append({"id": rel(path), "title": title, "category": category, "date": mtime(path), "script": script,
                      "status": status, "models": models, "dataset": dataset,
                      "metrics": {k: fmt(v) for k, v in metrics.items() if v is not None}, "note": note,
                      "source": rel(path), "bytes": path.stat().st_size})

    # ---- v1 (historical)
    for run, status in (("first_run", "historical"), ("final_run", "historical"), ("", "historical (v1.1, deployed until 2.0)")):
        base = RES / run if run else RES
        lid = rd(base / "lid_results.json")
        if lid:
            t = lid["sentence_model"]["test_overall"]
            add(base / "lid_results.json", f"LID v1 training + evaluation{' (' + run + ')' if run else ''}", "LID v1",
                "experiments/train_lid.py", status, [f"lid-v1 ({len(lid['classes'])} classes)"], "Dakshina + DCM + Tatoeba (v1 split)",
                {"test_n": t["n"], "test_accuracy": t["accuracy"], "test_macro_f1_legacy": t["macro_f1"],
                 "word_test_accuracy": lid["word_model"]["test"]["accuracy"]},
                "Per-source macro-F1 in this file uses the legacy all-classes average (see v1_metrics_corrected.json).")
        sr = rd(base / "sentiment_results.json")
        if sr:
            m = {f"{l}_best_test_macro_f1": max(r["test"]["macro_f1"] for r in v["runs"].values()) for l, v in sr["per_language"].items()}
            add(base / "sentiment_results.json", f"Sentiment: 12 configurations x 3 languages{' (' + run + ')' if run else ''}",
                "Sentiment", "experiments/run_sentiment.py", status, ["sentiment {kn,ta,ml} x {logreg, linear_svm}"],
                "DravidianCodeMix-2020 (cleaned)", m, "'best' = max over configurations on test, for orientation; deployed models chosen on dev.")
        st = rd(base / "short_text_lid.json")
        if st:
            add(base / "short_text_lid.json", "Short-input fusion (v1)", "LID v1", "experiments/short_text_lid.py", status,
                ["lid-v1"], "v1 short inputs (<= 3 words)", {"selected_alpha": st["selected_alpha"], "test_short_n": st["test_short_n"]})
    cx = rd(RES / "context_lid.json")
    if cx:
        add(RES / "context_lid.json", "Sentence-context word decoding thresholds (v1.1)", "LID v1", "experiments/context_lid.py",
            "historical", ["lid-v1.1"], "Synthetic code-mixed sentences", {k: v for k, v in cx["selected"].items()})
    rp = rd(RES / "reproducibility.json")
    if rp:
        add(RES / "reproducibility.json", "Reproducibility: first run vs final run", "Reproducibility", "experiments/compare_runs.py",
            "historical", ["lid-v1", "sentiment v1"], "-", {"lid_differences": rp["lid_results"]["n_differences"],
                                                            "sentiment_runs_changed": rp.get("sentiment_runs_with_any_change")})
    # ---- 2.0
    L = RES / "lid_v2"
    c = rd(L / "v1_metrics_corrected.json")
    if c:
        k = next(iter(c))
        add(L / "v1_metrics_corrected.json", "v1.1 metrics with corrected macro-F1", "LID evaluation", "experiments/lid_v2/recompute_v1_metrics.py",
            "current", ["lid-v1.1"], "v1 historical test", {"accuracy": c[k]["sentence_test_overall"]["accuracy"],
                                                            "macro_f1_corrected": c[k]["sentence_test_overall"]["macro_f1_corrected"]})
    for f in sorted((L / "train").glob("bench_*.json")):
        r = rd(f)
        best = max(r["classifiers"].items(), key=lambda kv: kv[1]["selection_score"])
        add(f, f"LID v2 benchmark: {r['feature']} x {len(r['classifiers'])} classifiers", "LID v2 model selection",
            "experiments/lid_v2/train_v2.py bench", "current", [f"{r['feature']} / {k}" for k in r["classifiers"]],
            "LID v2 validation (sentences + short windows)",
            {"best_classifier": best[0], "best_selection_score": best[1]["selection_score"], "n_features": r["n_features"]})
    for name, title, script in (("ablation_short_text.json", "Short-text strategy ablation", "train_v2.py ablate"),
                                ("final_sentence.json", "Final sentence model: sweep, calibration, thresholds", "train_v2.py final"),
                                ("final_word.json", "Word model benchmark (with English augmentation)", "train_v2.py word"),
                                ("final_word_no_en_aug.json", "Word model benchmark (first version)", "train_v2.py word"),
                                ("context_lambda.json", "Token context weight lambda / English factor beta", "train_v2.py tune-context"),
                                ("latency_v2.0.json", "LID v2 latency", "train_v2.py predict-test")):
        p = L / "train" / name
        r = rd(p)
        if not r:
            continue
        m = {}
        if name == "ablation_short_text.json":
            m = {k: v["val_real_short_1to3"]["macro_f1"] for k, v in r["variants"].items()}
        elif name == "final_sentence.json":
            m = {"classifier": r["classifier"], "hyperparameter": r["hyperparameter"], "temperature": r["temperature"],
                 "tau_short": r["thresholds"]["short"], "tau_long": r["thresholds"]["long"],
                 "val_ece_before": r["validation_calibration"]["uncalibrated_softmax"]["ece"],
                 "val_ece_after": r["validation_calibration"]["temperature_scaled"]["ece"]}
        elif name.startswith("final_word"):
            m = {f"{k}_val_macro_f1": v["macro_f1"] for k, v in r["benchmark"]["classifiers"].items()}
        elif name == "context_lambda.json":
            m = {"selected_lambda": r["selected_lambda"], "selected_beta": r.get("selected_beta"), "grid_points": len(r["grid"])}
        else:
            m = {k: v for k, v in r.items() if isinstance(v, (int, float))}
        add(p, title, "LID v2 model selection" if name != "latency_v2.0.json" else "LID evaluation", f"experiments/lid_v2/{script}",
            "superseded" if name == "final_word_no_en_aug.json" else "current", ["lid-v2.0"], "LID v2 validation", m)
    cr = rd(L / "comparison_report.json")
    if cr:
        s = cr["sentence_slices"]
        add(L / "comparison_report.json", "Old vs new LID: v1.0 / v1.1 / langid / v2.0 on the cleaned test split", "LID evaluation",
            "experiments/lid_v2/compare_report.py", "current", list(cr["systems"]), f"LID v2 test ({cr['test_set_sizes']['sentences']:,} sentences)",
            {f"{sysname}_accuracy_all": s["all"][sysname]["accuracy"] for sysname in s["all"]}
            | {f"{sysname}_macro_f1_romanized_clean": s["romanized_clean"][sysname]["macro_f1"] for sysname in s["romanized_clean"]})
    for p in sorted((RES / "transliteration").glob("*.json")):
        r = rd(p)
        add(p, f"Transliteration {r['language']}: training + evaluation", "Transliteration",
            "experiments/transliteration/train_translit.py", "current", [f"translit-{r['language']}-v1"],
            "Dakshina test lexicon", {"top1": r["dakshina_test"]["top1_accuracy"], "top5": r["dakshina_test"]["top5_accuracy"],
                                      "cer": r["dakshina_test"]["cer_top1"], "lm_weight": r["selected_lm_weight"]})
    r = rd(RES / "sentiment_v2" / "routing_comparison.json")
    if r:
        add(RES / "sentiment_v2" / "routing_comparison.json", "Sentiment with LID v1.1 vs v2.0 routing", "Sentiment",
            "experiments/sentiment_v2/routing_comparison.py", "current", ["sentiment v1 models", "lid-v1.1", "lid-v2.0"],
            "DravidianCodeMix test (cleaned)", {"routing_acc_v1": r["routing_accuracy_v1"], "routing_acc_v2": r["routing_accuracy_v2"],
                                                **{f"{k}_macro_f1_{n}": v[n]["pooled"]["macro_f1"] for k, v in r["models"].items() for n in v}})
    A = RES / "audit"
    st = rd(A / "lid_stress_test.json")
    if st:
        add(A / "lid_stress_test.json", "Audit: LID diagnostic stress test (72 auditor-written inputs)", "Audit",
            "experiments/audit/lid_stress_test.py", "current", ["lid-v2.0", "lid-v1.1"], "Diagnostic inputs (not a gold set)",
            {"n": st["n"], "v2_correct": st["v2_correct"], "v2_abstained": st["v2_abstained"], "v1_1_correct": st["v1_correct"],
             "token_agreement_v1_1_tagger": st["token_agreement_mean_over_7_codemixed"]["v1.1"],
             "token_agreement_v2_0_tagger": st["token_agreement_mean_over_7_codemixed"]["v2.0"]},
            "Expected labels written by the auditor; a probe of failure modes, not an accuracy estimate.")
    vf = rd(A / "verification.json")
    if vf:
        add(A / "verification.json", "Audit: deployed models vs registry, prediction reproduction, metric recomputation, leakage", "Audit",
            "experiments/audit/verify_models_and_results.py", "current", ["all registered models"], "LID v2 test split",
            {"artifacts_sha_match": str(vf["artifacts"]["all_sha_match"]), "reproduced_predictions": f"{vf['reproduce_stored_predictions']['same_label']}/{vf['reproduce_stored_predictions']['n']}",
             "metrics_match": str(all(v["match"] for v in vf["metric_recomputation"].values())), "train_test_overlap": vf["integrity"]["train_test_overlap"]})
    aa = rd(A / "api_audit.json")
    if aa:
        add(A / "api_audit.json", "Audit: API endpoints, validation, latency, concurrency, static-file safety", "Audit",
            "experiments/audit/api_audit.py", "current", ["service"], "-",
            {"endpoints_ok": aa["summary"]["endpoints_ok"], "validation_ok": aa["summary"]["validation_ok"],
             "lid_v2_p50_ms": aa["latency_ms"]["lid v2"]["p50"], "cold_start_s": aa["process"].get("cold_start_to_healthy_seconds")}
            | {k.split("_")[0] + "_clients_rps": v["throughput_rps"] for k, v in aa["concurrency"].items()})
    E.sort(key=lambda e: e["date"], reverse=True)
    return E


def main() -> None:
    (RES / "dataset_inventory.json").write_text(json.dumps(datasets(), indent=1, ensure_ascii=False), encoding="utf-8")
    ex = experiments()
    (RES / "experiment_index.json").write_text(json.dumps({"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                                            "generator": "experiments/build_research_index.py",
                                                            "experiments": ex}, indent=1, ensure_ascii=False), encoding="utf-8")
    print("datasets + experiments:", len(ex))


if __name__ == "__main__":
    main()
