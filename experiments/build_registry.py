"""Generate models/registry.json: one entry per model artifact, with metrics read from result files.

    python experiments/build_registry.py

Nothing is typed in by hand except descriptive text (architecture, data, limitations). Every metric has a
`source` naming the file it was read from. Artifact checksums make versions verifiable.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import joblib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
MODELS = ROOT / "models"
RES = ROOT / "experiments" / "results"


def rd(p: Path):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def sha(p: Path) -> str | None:
    if not p.exists():
        return None
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()[:16]


def rel(p: Path) -> str:
    return str(p.relative_to(ROOT)).replace("\\", "/")


def metric(source: Path, **values) -> dict:
    return {"source": rel(source), **values}


def mtime(p: Path) -> str | None:
    return time.strftime("%Y-%m-%d", time.localtime(p.stat().st_mtime)) if p.exists() else None


def main() -> None:
    cmp_p = RES / "lid_v2" / "comparison_report.json"
    cmp = rd(cmp_p) or {}
    sl = cmp.get("sentence_slices", {})

    def lid_eval(system: str) -> list[dict]:
        out = []
        for s in ("all", "romanized_clean", "romanized_short_1to3_clean", "romanized_informal_dcm", "native_script"):
            m = sl.get(s, {}).get(system)
            if m:
                out.append(metric(cmp_p, test_set=f"LID v2 cleaned test split / {s}", n=m["n"], accuracy=m["accuracy"],
                                  macro_f1=m["macro_f1"], weighted_f1=m.get("weighted_f1"), ece=m.get("ece"),
                                  accuracy_ci95=m.get("accuracy_ci95")))
        tok = cmp.get("other_tests", {}).get(system, {}).get("tokens_synthetic_codemix")
        if tok:
            out.append(metric(cmp_p, test_set="SYNTHETIC code-mixed tokens", n=tok["n"], accuracy=tok["accuracy"],
                              macro_f1=tok["macro_f1"]))
        return out

    models = []
    # ------------------------------------------------------------- LID v1.1
    v11 = rd(RES / "lid_results.json") or {}
    corr = rd(RES / "lid_v2" / "v1_metrics_corrected.json") or {}
    models.append({
        "id": "lid-v1.1", "task": "Language identification (sentence + word)", "version": "1.1",
        "status": "served (default for the v1 API, the default token tagger and sentiment features)",
        "architecture": "Sentence: char_wb 1-4-gram TF-IDF + multinomial Logistic Regression; word: char_wb 1-5-gram "
                        "TF-IDF + LR; sentence-context word decoding; short-input fusion",
        "classes": v11.get("classes"), "languages": "en + 12 romanized South Asian languages; native scripts by rule",
        "training_data": "Dakshina dev romanized sentences + lexicons, DravidianCodeMix train (Latin), Tatoeba English",
        "n_train_sentences": sum(v for k, v in (v11.get("sentence_data") or {}).items() if k.startswith("train/")),
        "hyperparameters": {"sentence_C": v11.get("sentence_model", {}).get("selected_C"),
                            "word_C": v11.get("word_model", {}).get("selected_C")},
        "artifacts": [{"path": rel(MODELS / "lid" / f), "sha256_16": sha(MODELS / "lid" / f)} for f in
                      ("word_lid.joblib", "sentence_lid.joblib")],
        "trained": mtime(MODELS / "lid" / "sentence_lid.joblib"),
        "evaluation": [metric(RES / "lid_v2" / "v1_metrics_corrected.json", test_set="v1 historical test (13 classes)",
                              **{k: v for k, v in (list(corr.values())[0]["sentence_test_overall"] if corr else {}).items()
                                 if k in ("n", "accuracy", "macro_f1_corrected")})] + lid_eval("v1.1"),
        "limitations": ["13 fine classes; merged to the v2 label space for comparison.",
                        "No abstention threshold tuned on validation data; single words are always flagged uncertain."]})
    # ------------------------------------------------------------- LID v1.0
    b10 = MODELS / "lid_v2" / "baselines" / "v1_0_5class"
    r10 = rd(b10 / "lid_results.json") or {}
    models.append({
        "id": "lid-v1.0", "task": "Language identification", "version": "1.0", "status": "historical baseline (not served)",
        "architecture": "char n-gram TF-IDF + Logistic Regression, 5 classes (en, kn, ta, ml, hi)",
        "classes": r10.get("classes"), "training_data": "as v1.1 but 5 languages",
        "artifacts": [{"path": rel(b10 / f), "sha256_16": sha(b10 / f)} for f in ("word_lid.joblib", "sentence_lid.joblib")],
        "evaluation": [metric(b10 / "lid_results.json", test_set="v1.0 historical test (5 classes; legacy macro-F1)",
                              n=r10.get("sentence_model", {}).get("test_overall", {}).get("n"),
                              accuracy=r10.get("sentence_model", {}).get("test_overall", {}).get("accuracy"))] + lid_eval("v1.0"),
        "limitations": ["Cannot output Telugu; Devanagari-script native text is mapped to hi."]})
    # ------------------------------------------------------------- LID v2.0
    d2 = MODELS / "lid_v2" / "v2.0"
    sm, wm = rd(d2 / "sentence_lid_v2.meta.json") or {}, rd(d2 / "word_lid_v2.meta.json") or {}
    if sm:
        models.append({
            "id": "lid-v2.0", "task": "Language identification (sentence, abstaining) + token tagging", "version": "2.0",
            "status": "served by /language-identification with version=v2 and all NLP Lab 2.0 pages",
            "architecture": f"Sentence: {sm.get('feature')} TF-IDF fusion + {sm.get('classifier')} "
                            f"(hyperparameter {sm.get('hyperparameter')}), temperature scaling T={sm.get('temperature')}, "
                            f"abstention thresholds {sm.get('thresholds')}; word: {wm.get('feature')} + "
                            f"{wm.get('classifier')}; v2 token posterior = word x sentence context (lambda "
                            f"{sm.get('context_lambda')}) x English-lexicon factor (beta {sm.get('english_lexicon_beta')}). "
                            f"Deployed default token tagger: the v1.1 decoder mapped to v2 labels (v2 tagger selectable).",
            "classes": sm.get("classes"), "languages": "en, kn, ta, ml, te, other_indic (+ uncertain / unknown decisions)",
            "training_data": "Clean romanized training sentences (Dakshina, DravidianCodeMix, Tatoeba) + AUGMENTED "
                             "1-3-word windows (parent-traceable) + human-attested lexicon words",
            "n_train": sm.get("train_counts"), "n_features": sm.get("n_features"),
            "hyperparameters": {"selection": "validation macro-F1 (real + short windows)", "sweep": sm.get("C_sweep"),
                                "temperature": sm.get("temperature"), "thresholds": sm.get("thresholds"),
                                "context_lambda": sm.get("context_lambda")},
            "artifacts": [{"path": rel(d2 / f), "sha256_16": sha(d2 / f)} for f in
                          ("sentence_lid_v2.joblib", "word_lid_v2.joblib", "sentence_lid_v2.meta.json", "word_lid_v2.meta.json")],
            "trained": sm.get("trained_at"), "dataset_manifest_sha256": sm.get("dataset_manifest_sha256"),
            "evaluation": lid_eval("v2.0"),
            "latency": cmp.get("latency_v2.0"),
            "limitations": ["Selected on validation data built from the same corpora as the test split (in-domain).",
                            "Token probabilities are heuristic; token accuracy is measured on synthetic data only.",
                            "Telugu training data is formal (Dakshina) only.",
                            "Isolated-word model is weak on common English words (hash-split word data); an "
                            "English-lexicon factor compensates in sentences."]})
    # ------------------------------------------------------------ sentiment
    sr_p = RES / "sentiment_results.json"
    sr = rd(sr_p) or {}
    for f in sorted((MODELS / "sentiment").glob("*.joblib")):
        m = joblib.load(f)
        tm = m.meta["test_metrics"]
        models.append({
            "id": f"sentiment-{f.stem}", "task": "Sentiment (positive / neutral / negative)", "version": "1.0",
            "status": "served by /sentiment", "architecture": f"{m.config} TF-IDF features + {m.kind}",
            "languages": m.lang, "training_data": "DravidianCodeMix-2020 train split (cleaned)",
            "n_train": m.meta["train_size"], "hyperparameters": {"C": m.meta["C"], "feature_config": m.config},
            "artifacts": [{"path": rel(f), "sha256_16": sha(f)}], "trained": mtime(f),
            "evaluation": [metric(sr_p, test_set=f"DravidianCodeMix test ({m.lang}, cleaned)", n=tm["n"],
                                  accuracy=round(tm["accuracy"], 4), macro_f1=round(tm["macro_f1"], 4),
                                  weighted_f1=round(tm.get("weighted_f1", float("nan")), 4) if tm.get("weighted_f1") else None,
                                  dev_macro_f1=m.meta["dev_macro_f1"])],
            "limitations": ["Uses LID v1.1 tags for its language features; not retrained for LID v2."]})
    # -------------------------------------------------------- transliteration
    for f in sorted((MODELS / "transliteration" / "v1").glob("*.joblib")):
        r_p = RES / "transliteration" / f"{f.stem}.json"
        r = rd(r_p) or {}
        t = r.get("dakshina_test", {})
        ev = [metric(r_p, test_set="Dakshina test lexicon (unseen native words)", n=t.get("n_inputs"),
                     top1_accuracy=t.get("top1_accuracy"), top5_accuracy=t.get("top5_accuracy"), cer=t.get("cer_top1"))]
        a = r.get("aksharantar_test_sample")
        if a:
            ev.append(metric(r_p, test_set="Aksharantar test sample (native words unseen in training)", n=a["n_inputs"],
                             top1_accuracy=a["top1_accuracy"], top5_accuracy=a["top5_accuracy"], cer=a["cer_top1"]))
        models.append({
            "id": f"translit-{f.stem}-v1", "task": "Transliteration (romanized -> native script)", "version": "1.0",
            "status": "served by /transliterate", "languages": f.stem,
            "architecture": "Noisy channel: Viterbi/forward-backward EM character alignment (constrained) + 5-gram "
                            "Witten-Bell native-character LM; beam search; attested-lexicon lookup first",
            "training_data": "Dakshina v1.0 romanization lexicon, train split",
            "hyperparameters": {"lm_weight": r.get("selected_lm_weight"), "lm_order": 5, "max_chunk": 3},
            "artifacts": [{"path": rel(f), "sha256_16": sha(f)}], "trained": mtime(f), "evaluation": ev,
            "limitations": ["Context-free, word by word.", "Scores are beam scores, not probabilities."]})
    # ------------------------------------------------------- text-mining
    tm_dir = MODELS / "textmine" / "v1"
    if tm_dir.exists():
        models.append({
            "id": "textmine-resources-v1", "task": "Keywords / topics / similarity / summarization resources",
            "version": "1.0", "status": "served", "architecture": "Data-derived stopword lists + background IDF (no trained classifier)",
            "training_data": "LID v2 training split sentences", "artifacts": [{"path": rel(p), "sha256_16": sha(p)}
                                                                              for p in sorted(tm_dir.glob("*.json"))],
            "evaluation": [], "limitations": ["Unsupervised modules: no labelled evaluation data."]})
    for m in models:
        m["training_status"] = "trained in this project (no downloaded pretrained weights)"
        m["evaluation_status"] = (f"evaluated on held-out data ({len(m['evaluation'])} result sets)" if m["evaluation"]
                                  else "not evaluated (no labelled data)")
        m["deployment"] = ("deployed" if m["status"].startswith("served") else
                           "historical baseline, not served" if m["status"].startswith("historical") else m["status"])
    reg = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "generator": "experiments/build_registry.py",
           "models": models}
    (MODELS / "registry.json").write_text(json.dumps(reg, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    print("wrote", len(models), "models to", MODELS / "registry.json")


if __name__ == "__main__":
    main()
