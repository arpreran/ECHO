"""13-language support matrix with evidence (read only; no training).

    E:\\ECHO\\.venv\\Scripts\\python scripts\\audit\\language_matrix.py

For each of the 12 Indic languages in Dakshina v1.0 (+ English) it combines:
  * stored held-out results: LID v1.1 sentence (13 classes) and word per-class F1 (experiments/results/lid_results.json),
    LID v2.0 per-class results (experiments/results/lid_v2/comparison_report.json), transliteration top-1, sentiment F1;
  * a live API readout through the real app (FastAPI TestClient, in process): 200 held-out Dakshina TEST sentences per
    language in native script and 200 in romanized form (seed 42, >= 3 words), sent to
    POST /api/nlp/language-identification (v1 and v2), and the share of tokens the default tagger gives the right language;
  * module coverage read from the running service (transliteration languages, sentiment languages, stopword lists).
Dakshina test sentences were already used for the stored LID results, so the readout verifies that the API serves what
was measured; it is not a new independent benchmark. Writes experiments/results/audit_platform_2026-12-02/language_matrix.json
and LANGUAGE_MATRIX.md.
"""
from __future__ import annotations

import json, random, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
OUT = ROOT / "experiments" / "results" / "audit_platform_2026-12-02"
DAK = ROOT / "datasets" / "raw" / "dakshina_v1.0_full" / "dakshina_dataset_v1.0"
LANGS = {"kn": "Kannada", "ta": "Tamil", "ml": "Malayalam", "te": "Telugu", "hi": "Hindi", "mr": "Marathi", "bn": "Bengali",
         "gu": "Gujarati", "pa": "Punjabi", "ur": "Urdu", "sd": "Sindhi", "si": "Sinhala"}
V2_LANGS = {"kn", "ta", "ml", "te"}
N = 200


def sample(lang: str) -> tuple[list[str], list[str]]:
    d = DAK / lang / "romanized"
    nat = [l.strip() for l in open(d / f"{lang}.romanized.rejoined.test.native.txt", encoding="utf-8")]
    rom = [l.strip() for l in open(d / f"{lang}.romanized.rejoined.test.roman.txt", encoding="utf-8")]
    idx = [i for i in range(min(len(nat), len(rom))) if len(rom[i].split()) >= 3 and len(nat[i].split()) >= 3]
    pick = random.Random(42).sample(idx, min(N, len(idx)))
    return [nat[i] for i in pick], [rom[i] for i in pick]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    from fastapi.testclient import TestClient
    from app.main import create_app
    lid1 = json.loads((ROOT / "experiments" / "results" / "lid_results.json").read_text(encoding="utf-8"))
    sent_pc = lid1["sentence_model"]["test_overall"]["per_class"]
    word_pc = lid1["word_model"]["test"]["per_class"]
    rep2 = json.loads((ROOT / "experiments" / "results" / "lid_v2" / "comparison_report.json").read_text(encoding="utf-8"))
    v2_pc = rep2.get("per_class", {}).get("v2.0", rep2.get("per_class", {}))
    stop = json.loads((ROOT / "models" / "textmine" / "v1" / "stopwords.json").read_text(encoding="utf-8"))
    stop_langs = sorted(stop.get("languages", {}).keys()) + ["en"]   # English stopwords come from sklearn (textmine.py)
    tl = {p.stem: json.loads(p.read_text(encoding="utf-8"))["dakshina_test"]["top1_accuracy"] for p in (ROOT / "experiments" / "results" / "transliteration").glob("*.json")}
    base = json.loads((ROOT / "experiments" / "sentiment_v2_research" / "stage3" / "results" / "baseline_v1.json").read_text(encoding="utf-8"))["dravidiancodemix"]
    rows = {}
    with TestClient(create_app()) as c:
        status = c.get("/api/nlp/status").json()
        for lang, name in LANGS.items():
            nat, rom = sample(lang)
            r = {"name": name, "n_native": len(nat), "n_romanized": len(rom)}
            for form, texts in (("native", nat), ("romanized", rom)):
                exp1 = lang if form == "native" else f"{lang}_rom"
                v1 = [c.post("/api/nlp/language-identification", json={"text": t}).json()["primary_language"] for t in texts]
                v2 = [c.post("/api/nlp/language-identification", json={"text": t, "version": "v2"}).json() for t in texts]
                exp2 = lang if lang in V2_LANGS else "other_indic"
                r[f"{form}_v1_accuracy"] = round(sum(p == exp1 for p in v1) / len(v1), 3)
                r[f"{form}_v1_top_predictions"] = {k: v1.count(k) for k in sorted(set(v1), key=v1.count, reverse=True)[:3]}
                r[f"{form}_v2_accuracy_forced"] = round(sum(x["forced_label"] == exp2 for x in v2) / len(v2), 3)
                r[f"{form}_v2_abstained"] = round(sum(x["status"] != "predicted" for x in v2) / len(v2), 3)
            toks = [t for s in rom[:40] for t in c.post("/api/nlp/code-mixing", json={"text": s}).json()["tokens"]]
            lang_toks = [t for t in toks if t["lang"] not in ("univ", "other")]
            r["romanized_token_tag_accuracy_v1"] = round(sum(t["lang"] == f"{lang}_rom" for t in lang_toks) / max(len(lang_toks), 1), 3)
            r["heldout_sentence_f1_v1"] = round(sent_pc.get(f"{lang}_rom", {}).get("f1-score", 0), 3)
            r["heldout_word_f1_v1"] = round(word_pc.get(f"{lang}_rom", {}).get("f1-score", 0), 3)
            r["transliteration_top1"] = tl.get(lang)
            r["sentiment"] = lang in {"kn", "ta", "ml"}
            r["sentiment_test_macro_f1_lr_svm"] = [base[lang][k]["test"]["macro_f1"] for k in ("logreg", "linear_svm")] if lang in base else None
            r["stopwords"] = lang in stop_langs
            rows[lang] = r
            print(lang, {k: v for k, v in r.items() if "top_predictions" not in k}, flush=True)
    rows["en"] = {"name": "English", "heldout_sentence_f1_v1": round(sent_pc["en"]["f1-score"], 3), "heldout_word_f1_v1": round(word_pc["en"]["f1-score"], 3),
                  "note": "Latin script; Tatoeba test split (3,000) in the stored report; no live readout here", "stopwords": "en" in stop_langs,
                  "sentiment": False, "transliteration_top1": None}
    out = {"status_endpoint": {k: status[k] for k in ("sentiment_models", "transliteration_languages")}, "stopword_languages": stop_langs,
           "lid_v2_label_space": rep2.get("label_space"), "native_script_rule": "backend/nlp_lab/script.py NATIVE_SCRIPT_LANG (Devanagari->hi, Arabic->ur)",
           "rows": rows}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "language_matrix.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("->", OUT / "language_matrix.json")


if __name__ == "__main__" and "--md" not in sys.argv:
    main()
    write_md()


def write_md() -> None:
    """LANGUAGE_MATRIX.md from language_matrix.json and the native-script refiner results (no recomputation)."""
    d = json.loads((OUT / "language_matrix.json").read_text(encoding="utf-8"))
    nr = json.loads((ROOT / "experiments" / "results" / "native_script" / "v1.json").read_text(encoding="utf-8"))["models"]
    ref = {"mr": nr["deva"]["test"]["test_sentences"]["accuracy"], "sd": nr["arab"]["test"]["test_sentences"]["accuracy"],
           "hi": nr["deva"]["test"]["test_sentences"]["accuracy"], "ur": nr["arab"]["test"]["test_sentences"]["accuracy"]}
    pc = lambda x: "—" if x is None else f"{100 * x:.1f}%"
    L = ["# ECHO 13-language support matrix (evidence)", "",
         "Generated by `scripts/audit/language_matrix.py --md` from `language_matrix.json` and `experiments/results/native_script/v1.json`.", "",
         "- **Held-out F1:** stored test results of LID v1.1 (Dakshina romanized test split + DravidianCodeMix + Tatoeba).",
         "- **Live readout:** 200 held-out Dakshina test sentences per language and script sent through the API (verifies the "
         "served models; not a new benchmark). v2 accuracy uses the best guess (`forced_label`) and reports abstentions "
         "separately. v2 maps the 8 languages it does not model to `other_indic`, so \"correct\" there means `other_indic`.",
         "- **Status:** 'yes' means implemented **and** evaluated on held-out data. No language has a human gold set yet.", "",
         "| Language | Romanized LID held-out F1 (v1.1) | Romanized live v1 / v2 (v2 abstained) | Native live v1 (default rule) | Native with research refiner (test) | Isolated-word F1 | Token tag share (romanized) | Transliteration top-1 | Sentiment (test macro-F1 LR / SVM) | Stopwords |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for lang, r in d["rows"].items():
        if lang == "en":
            L.append(f"| English | {pc(r['heldout_sentence_f1_v1'])} | (Tatoeba test, 3,000) | Latin script | — | {pc(r['heldout_word_f1_v1'])} | — | — | no | yes (sklearn) |")
            continue
        native = pc(r["native_v1_accuracy"]) + (f" (all labelled {next(iter(r['native_v1_top_predictions']))})" if r["native_v1_accuracy"] == 0 else "")
        s = r.get("sentiment_test_macro_f1_lr_svm")
        L.append(f"| {r['name']} | {pc(r['heldout_sentence_f1_v1'])} | {pc(r['romanized_v1_accuracy'])} / {pc(r['romanized_v2_accuracy_forced'])} ({pc(r['romanized_v2_abstained'])}) | "
                 f"{native} | {pc(ref.get(lang)) + ' (pair accuracy)' if lang in ref else 'not needed'} | {pc(r['heldout_word_f1_v1'])} | {pc(r['romanized_token_tag_accuracy_v1'])} | "
                 f"{pc(r['transliteration_top1'])} | {(f'{s[0]:.3f} / {s[1]:.3f}') if s else 'no'} | {'yes' if r['stopwords'] else 'no'} |")
    L += ["", "Hindi and Urdu score 100% natively only because the default rule labels **every** Devanagari text Hindi and every "
          "Arabic-script text Urdu; that is also why Marathi and Sindhi score 0%. The refiner column is the accuracy of the binary "
          "decision on the pair's held-out test sentences (hi+mr, ur+sd).",
          "", "## Verdict per language", "",
          "| Group | Languages | What is genuinely supported |",
          "|---|---|---|",
          "| Full research stack | Kannada, Tamil, Malayalam | LID (romanized + native, v1.1 and v2), code-mixing tags, transliteration, sentiment v1 + v2, stopwords |",
          "| Identification + transliteration | Telugu | LID (romanized + native; formal Dakshina data only, no informal Telugu), transliteration, stopwords; **no sentiment** |",
          "| Identification only | Hindi, Bengali, Gujarati, Punjabi, Urdu, Sinhala | Romanized LID (v1.1, 13 classes) and native-script rule; v2 reports them as `other_indic`; Arabic script abstains in v2 |",
          "| Identification, native script via research refiner | Marathi, Sindhi | Romanized LID (v1.1); native script correct **only** with `native_refine: true` (default rule says Hindi / Urdu) |",
          "| English | English | LID; stopwords for text mining |", "",
          "**Claim that can be made:** ECHO identifies 13 languages in English letters (held-out F1 0.90–0.97) and 11 of 13 by "
          "native script by default, 13 of 13 with the research refiner. **Claims that cannot be made:** 13-language support for "
          "transliteration, sentiment, code-mixing quality or any human-verified accuracy."]
    (OUT / "LANGUAGE_MATRIX.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("->", OUT / "LANGUAGE_MATRIX.md")


if __name__ == "__main__" and "--md" in sys.argv:
    write_md()
