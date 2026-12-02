"""Build deliverables/ECHO_Project_Presentation.pptx from the project's own earlier deck (template reuse).

    <python with python-pptx, lxml, Pillow> deliverables/build_presentation.py <base.pptx>

<base.pptx> is a structurally prepared copy of E:\\ECHO\\report_and_presentation\\ECHO_Presentation.pptx (the original is
never opened for writing): title slide duplicated for the closing slide, slides reordered, the demo slide removed
(see deliverables/README_presentation.md). This script only replaces text, chart data and pictures inside the
template's own shapes, so layout, colours, fonts, banner, logo and footer stay exactly the template's.
Every number is read from result files at build time:
  experiments/sentiment_v2_research/stage4/results/summary.json + <lang>.json + kn_wiki_ablation.json
  experiments/results/lid_results.json, experiments/results/lid_v2/comparison_report.json
  deliverables/presentation_facts.json (test counts and the v1 example, written by the verification run)
Screenshots: deliverables/screenshots/*.png (captured from the running research build).
"""
from __future__ import annotations

import copy, json, sys
from pathlib import Path

from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.util import Emu, Inches

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
GOLD, SLATE, TEAL, GREY = "D7AC54", "233039", "2A9D8F", "E9ECEF"

S4 = ROOT / "experiments" / "sentiment_v2_research" / "stage4" / "results"
summary = json.loads((S4 / "summary.json").read_text(encoding="utf-8"))
abl = json.loads((S4 / "kn_wiki_ablation.json").read_text(encoding="utf-8"))["models"]["logreg"]
lid1 = json.loads((ROOT / "experiments" / "results" / "lid_results.json").read_text(encoding="utf-8"))["sentence_model"]["test_overall"]
lid2 = json.loads((ROOT / "experiments" / "results" / "lid_v2" / "comparison_report.json").read_text(encoding="utf-8"))["sentence_slices"]
facts = json.loads((HERE / "presentation_facts.json").read_text(encoding="utf-8"))
nref = json.loads((ROOT / "experiments" / "results" / "native_script" / "v1.json").read_text(encoding="utf-8"))["models"]
SHOTS = HERE / "screenshots"


def pct(x, d=1):
    return f"{100 * x:.{d}f}%"


# ------------------------------------------------------------------ text filling that keeps the template's styles
def _split(line: str) -> list[tuple[str, bool]]:
    """'plain **bold** plain' -> [(plain, False), (bold, True), ...]"""
    parts, bold = [], False
    for i, chunk in enumerate(line.split("**")):
        if chunk:
            parts.append((chunk, bold))
        bold = not bold
    return parts


def fill(shape, lines: list[str]) -> None:
    """Replace the paragraphs of a text shape. Paragraph i copies the template's paragraph i (or its last one):
    its paragraph properties, its plain-run style and its bold-run style (colour included)."""
    txBody = shape.text_frame._txBody
    paras = txBody.findall(f"{A}p")
    templates = []
    for p in paras:
        runs = p.findall(f"{A}r")
        rprs = [r.find(f"{A}rPr") for r in runs]
        plain = next((r for r in rprs if r is not None and r.get("b") != "1"), rprs[0] if rprs else None)
        bold = next((r for r in rprs if r is not None and r.get("b") == "1"), None)
        templates.append((p.find(f"{A}pPr"), plain, bold))
    for p in paras:
        txBody.remove(p)
    for i, line in enumerate(lines):
        pPr, plain, bold = templates[min(i, len(templates) - 1)]
        p = etree.SubElement(txBody, f"{A}p")
        if pPr is not None:
            p.append(copy.deepcopy(pPr))
        for text, is_bold in _split(line):
            r = etree.SubElement(p, f"{A}r")
            src = bold if (is_bold and bold is not None) else plain
            rPr = copy.deepcopy(src) if src is not None else etree.Element(f"{A}rPr")
            if is_bold and bold is None:
                rPr.set("b", "1")
            if not is_bold and rPr.get("b") == "1" and plain is not None and plain.get("b") == "1":
                pass  # heading paragraphs are bold by design
            r.insert(0, rPr) if False else r.append(rPr)
            t = etree.SubElement(r, f"{A}t")
            t.text = text


def by_id(slide, sid):
    return next(s for s in slide.shapes if s.shape_id == sid)


def set_fill(shape, hex_color: str) -> None:
    spPr = shape._element.spPr
    sf = spPr.find(f"{A}solidFill")
    if sf is None:
        return
    for c in list(sf):
        sf.remove(c)
    etree.SubElement(sf, f"{A}srgbClr", val=hex_color)


def set_run_color(shape, hex_color: str) -> None:
    for rPr in shape._element.iter(f"{A}rPr"):
        sf = rPr.find(f"{A}solidFill")
        if sf is not None:
            for c in list(sf):
                sf.remove(c)
            etree.SubElement(sf, f"{A}srgbClr", val=hex_color)


def remove(shape) -> None:
    el = shape._element
    el.getparent().remove(el)


def picture_into(slide, path: Path, left, top, width, height, x0: int = 0, x1: int | None = None, y0: int = 0):
    """Crop the screenshot to the box's aspect ratio: columns x0..x1 (pixels), starting at row y0, then place it."""
    im = Image.open(path).convert("RGB")
    W, H = im.size
    x1 = x1 or W
    target = width / height
    h = min(H - y0, int((x1 - x0) / target))
    w = int(h * target)
    im = im.crop((x0, y0, x0 + w, y0 + h))
    out = HERE / "build" / (path.stem + f"_{int(width)}x{int(height)}.png")
    out.parent.mkdir(exist_ok=True)
    im.save(out)
    return slide.shapes.add_picture(str(out), left, top, width=width, height=height)


def notes(slide, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text


# ------------------------------------------------------------------ numbers
kn_lr, kn_svm = summary["kn_logreg"], summary["kn_linear_svm"]
ta_lr, ml_lr = summary["ta_logreg"], summary["ml_logreg"]
c_lr, c_svm = kn_lr["kn_candidate"], kn_svm["kn_candidate"]
lid2_all, lid2_rom = lid2["all"]["v2.0"], lid2["romanized_all"]
eces = [summary[k]["ece"] for k in summary]


def build(base: Path, out: Path) -> None:
    prs = Presentation(str(base))
    sl = list(prs.slides)
    assert len(sl) == 12, len(sl)

    # 1 Title ---------------------------------------------------------------
    s = sl[0]
    fill(by_id(s, 59), ["ECHO", "Complete Multilingual NLP Research Platform",
                        "Language identification · Code-mixing · Transliteration · Sentiment analysis"])
    notes(s, "Good morning. ECHO is a multilingual NLP research platform for the way people in India actually type: "
             "their own languages, often in English letters, mixed with English. Today I cover the whole platform and "
             "the new Sentiment v2 research build.")

    # 2 Introduction --------------------------------------------------------
    s = sl[1]
    fill(by_id(s, 95), ["Introduction"])
    fill(by_id(s, 98), ["Identify", "Language and script of every sentence and word: 13 languages in English letters, 11 by native script"])
    fill(by_id(s, 101), ["Analyse", "Code-mixing scores, transliteration, sentiment, keywords, topics and summaries"])
    fill(by_id(s, 104), ["Explain and evaluate", "Exact explanations, model registry, benchmarks and dataset tools"])
    fill(by_id(s, 106), ["**Purpose:** a research lab for mixed, romanized Indian text. Classical models trained in this project; no external AI API."])
    notes(s, "ECHO does three things. It identifies the language and script of every sentence and word. It analyses the "
             "text: how mixed it is, what it says in native script, and the sentiment. And it explains and evaluates every "
             "model, so the results can be checked.")

    # 3 Problem statement ---------------------------------------------------
    s = sl[2]
    fill(by_id(s, 95), ["Problem Statement"])
    fill(by_id(s, 96), ["People type Indian languages in **English letters**",
                        "They **mix** languages inside one sentence",
                        "One word, many spellings: **naan, nan, nanu**",
                        "Sentiment models trained on comments **misread formal or factual text**"])
    fill(by_id(s, 98), ["Kannada + English", "“nan office ge hogbeku today”"])
    fill(by_id(s, 100), [f"Factual Kannada → v1 says {facts['v1_factual_example']['v1_label']}",
                         f"“{facts['v1_factual_example']['text']}”"])
    fill(by_id(s, 102), [pct(lid2_rom['langid']['accuracy']),
                         f"of {lid2_rom['langid']['n']:,} romanized test sentences identified correctly by langid.py"])
    notes(s, f"Standard tools assume native script. On {lid2_rom['langid']['n']:,} romanized test sentences the popular "
             f"langid.py identified only {pct(lid2_rom['langid']['accuracy'])}. A second problem appears in sentiment: models "
             f"trained on YouTube comments call a plain factual Kannada sentence {facts['v1_factual_example']['v1_label']}.")

    # 4 Background / existing system ----------------------------------------
    s = sl[3]
    fill(by_id(s, 95), ["Background and Existing System"])
    fill(by_id(s, 96), ["**General LID tools** (e.g. langid.py) assume native script",
                        "**Shared-task baselines** on DravidianCodeMix: 3 classes, YouTube comments only",
                        "**Transformers** (IndicBERT, MuRIL): heavy to train and serve, hard to explain",
                        "**ECHO v1**: 3 classes, uncalibrated confidence, no abstention, no batch"])
    pic = by_id(s, 97)
    l, t, w, h = pic.left, pic.top, pic.width, pic.height
    remove(pic)
    picture_into(s, SHOTS / "v1_sentiment.png", l, t, w, h, x0=276, x1=1068, y0=902)
    fill(by_id(s, 99), ["Motivation", "Explainable, CPU-only models for romanized and code-mixed text",
                        "**that also say when they are unsure**",
                        "Above: ECHO v1 explains every token's contribution (v1 stays the production default)."])
    notes(s, "Existing tools either assume native script, or are trained on one domain, or are large models that are hard "
             "to explain and run. ECHO v1 already explained every prediction, but it had three classes, no calibrated "
             "confidence and no way to say it was unsure. That motivated Sentiment v2.")

    # 5 Objectives ------------------------------------------------------------
    s = sl[4]
    fill(by_id(s, 95), ["Objectives"])
    rows = [(97, 99, 100, "Identify 13 languages in English letters and native script", "Partial", "romanized 13/13; native 11/13 (+2 in research)", GOLD),
            (102, 104, 105, "Measure code-mixing and normalise spellings", "Done", "CMI, M-index, I-index, switch points", TEAL),
            (107, 109, 110, "4-class sentiment with calibrated confidence", "Research", "v2: abstention, batch, evidence", GOLD),
            (112, 114, 115, "Honest evaluation on independent data", "Ongoing", "gold sets, leakage audits, human review", "8A949C")]
    chips = [98, 103, 108, 113]
    for (a, b, c, t1, t2, t3, col), chip in zip(rows, chips):
        fill(by_id(s, a), [t1]); fill(by_id(s, b), [t2]); fill(by_id(s, c), [t3]); set_fill(by_id(s, chip), col)
    fill(by_id(s, 117), ["**Constraint:** classical, CPU-only models trained in this project; every number traceable to a results file."])
    notes(s, "The objectives: identify thirteen languages, measure code-mixing, build an explainable four-class sentiment "
             "model that reports calibrated confidence and abstains when unsure, and evaluate honestly on independent data.")

    # 6 Technologies ----------------------------------------------------------
    s = sl[5]
    fill(by_id(s, 95), ["Technologies Used"])
    for sid, t in zip((97, 99, 101, 103, 105), ("Python", "FastAPI", "scikit-learn", "React + TS", "Tailwind")):
        fill(by_id(s, sid), [t])
    for sid in (96, 100, 104):
        set_fill(by_id(s, sid), GOLD)
    fill(by_id(s, 106), ["All models run on CPU; no external AI API is ever called"])
    fill(by_id(s, 108), ["Backend", "API", "FastAPI + Uvicorn", "Pydantic-validated REST endpoints"])
    fill(by_id(s, 110), ["Models", "ML", "Char + word TF-IDF", "Logistic Regression, Linear SVM, n-gram LM transliterator"])
    fill(by_id(s, 112), ["Frontend", "UI", "React 19, Recharts", "Research-lab pages for every module"])
    fill(by_id(s, 114), ["Quality", "QA", "pytest, Vitest, headless Chrome", "SHA-256 manifests, leakage audits"])
    notes(s, "The stack is Python with FastAPI and scikit-learn on the backend, and React with TypeScript on the frontend. "
             "The models are TF-IDF character and word n-grams with Logistic Regression and Linear SVM. Quality is checked "
             "with pytest, Vitest and headless-Chrome tests, plus checksums and leakage audits for every dataset.")

    # 7 Methodology / architecture -------------------------------------------
    s = sl[6]
    fill(by_id(s, 95), ["Methodology and Architecture"])
    fill(by_id(s, 97), ["Input", "Native, romanized or mixed text", "single text or batch"])
    fill(by_id(s, 100), ["Script + LID", "Unicode script profile", "LID per sentence and word"])
    fill(by_id(s, 103), ["Analysis", "Code-mixing scores", "spelling folding, transliteration"])
    fill(by_id(s, 106), ["Sentiment", "v1: 3 classes", "v2: 4 classes, calibrated"])
    fill(by_id(s, 107), ["**React lab** → **FastAPI** /api/nlp → classical engines → versioned models and registry",
                         "Selection on dev data only; each test set used **once**; results and models SHA-256 tracked",
                         "Every sentiment answer decomposes **exactly** into word and feature contributions"])
    notes(s, "Text flows from the React lab to the FastAPI backend. First the script profile and language identification, "
             "then code-mixing analysis and normalisation, then sentiment. Models are chosen on development data only, and "
             "each test set is used once.")

    # 8 Modules ----------------------------------------------------------------
    s = sl[7]
    fill(by_id(s, 95), ["Modules and Solution"])
    mods = [("Language ID", "c"), ("Word tagging", "c"), ("Code-mixing", "e"), ("Romanized text", "e"), ("Transliteration", "c"),
            ("Sentiment v1", "c"), ("Sentiment v2", "e"), ("Keywords", "e"), ("Topics", "e"), ("Similarity", "e"),
            ("Summaries", "e"), ("NER / POS", "p"), ("Emotion", "p")]
    boxes = [(96, 97), (98, 99), (100, 101), (102, 103), (104, 105), (106, 107), (108, 109), (110, 111), (112, 113), (114, 115),
             (116, 117), (118, 119), (120, 121)]
    for (name, st), (bg, tx) in zip(mods, boxes):
        fill(by_id(s, tx), [name + (" (planned)" if st == "p" else "")])
        set_fill(by_id(s, bg), GOLD if st == "c" else (TEAL if st == "e" else GREY))
        set_run_color(by_id(s, tx), "FFFFFF" if st != "p" else "6C757D")
    fill(by_id(s, 122), ["**Gold** = complete and evaluated on held-out data · **teal** = experimental or research · grey = planned (no labelled data)",
                         f"13-language romanized LID: **{pct(lid1['accuracy'])}** on {lid1['n']:,} test sentences; native Marathi/Sindhi only via the research refiner ({pct(nref['deva']['test']['test_sentences']['accuracy'])} / {pct(nref['arab']['test']['test_sentences']['accuracy'])})",
                         "Built-in dataset explorer, model registry, benchmarks and experiment history"])
    notes(s, "These are the modules. Gold ones are complete and evaluated on held-out data. Teal ones work but are "
             "experimental or research, including Sentiment v2. NER, POS and emotion are planned only, because no labelled "
             "data exists in the project.")

    # 9 Implementation and results --------------------------------------------
    s = sl[8]
    fill(by_id(s, 95), ["Implementation and Results"])
    fill(by_id(s, 97), [pct(lid2_all["accuracy"]), f"LID v2.0 on {lid2_all['n']:,} test sentences (langid.py: {pct(lid2['all']['langid']['accuracy'])})"])
    fill(by_id(s, 99), [f"{facts['tests_passed']}/{facts['tests_total']}", "automated checks pass: backend, browser and data tools"])
    chart = by_id(s, 100)
    l, t, w, h = chart.left, chart.top, chart.width, chart.height
    remove(chart)
    picture_into(s, SHOTS / "v2_analyse_contrast_ml.png", l, t, w, h, x0=276, x1=1068, y0=548)
    fill(by_id(s, 101), ["Live: Sentiment v2, 4 classes with calibrated confidence"])
    notes(s, f"Language identification v2 reaches {pct(lid2_all['accuracy'])} on {lid2_all['n']:,} held-out sentences. "
             f"{facts['tests_passed']} of {facts['tests_total']} automated checks pass. On the right is the working Sentiment v2 page: "
             "it predicts one of four classes, shows calibrated confidence, highlights the negation word, and explains the score.")

    # 10 Conclusion (chart) -----------------------------------------------------
    s = sl[9]
    fill(by_id(s, 95), ["Conclusion"])
    cd = CategoryChartData()
    cd.categories = ["Kannada", "Tamil", "Malayalam", "Kannada gold*"]
    cd.add_series("v1 (production)", [round(x, 2) for x in (kn_lr["restricted"]["v1_macro_f1"], ta_lr["restricted"]["v1_macro_f1"],
                                                            ml_lr["restricted"]["v1_macro_f1"], c_lr["v1_strict_3class_macro_f1"])])
    cd.add_series("v2 (3-class readout)", [round(x, 2) for x in (kn_lr["restricted"]["restricted_3class_macro_f1"], ta_lr["restricted"]["restricted_3class_macro_f1"],
                                                                 ml_lr["restricted"]["restricted_3class_macro_f1"], c_lr["strict_3class"]["macro_f1"])])
    by_id(s, 96).chart.replace_data(cd)
    fill(by_id(s, 98), ["Macro-F1, same test rows for v1 and v2", "LR · v2 scored on its 3 v1 classes · *357 reviewed Kannada sentences (provisional)"])
    fill(by_id(s, 99), [f"v2 adds **mixed**, calibration (test ECE ≤ {max(eces):.2f}), abstention, batch and evidence",
                        f"Polarity quality **held** in all 3 languages; Kannada SVM on the gold set **+{c_svm['v2_minus_v1_strict_3class']['delta_macro_f1']:.2f}**",
                        f"**Not solved:** factual Kannada still read as polar ({pct(c_lr['factual_neutral_false_polarity']['v2'], 0)})"])
    notes(s, "To conclude: v2 keeps in-domain quality and adds the mixed class, calibrated confidence, abstention, batch "
             "analysis and evidence. On the reviewed Kannada set the SVM improves significantly, but factual Kannada sentences "
             "are still read as positive or negative. That needs verified native-script data, which is the next step. "
             "The chart scores v2 on the three classes v1 knows. Counted as full 4-class output, v2's 'mixed' predictions on rows "
             "without a mixed label cost between 0 and 0.03 macro-F1, most for Tamil, whose data has the largest mixed class.")

    # 11 Future scope -----------------------------------------------------------
    s = sl[10]
    fill(by_id(s, 95), ["Future Scope"])
    fill(by_id(s, 97), ["Data and evaluation", "Second annotator, then freeze the Kannada gold set",
                        "Verify the 184-sentence Kannada dev set", "Human-reviewed Tamil and Malayalam sets",
                        "Native-script neutral training data"])
    fill(by_id(s, 99), ["Platform", "Sentiment for Telugu and more languages", "Emotion, NER, POS once labelled data exists",
                        "Compare IndicBERT / MuRIL within a CPU budget", "Deploy v2 (runs locally; not deployed yet)"])
    fill(by_id(s, 101), ["Tried and rejected: Wikipedia text as neutral, it taught \"formal = neutral\""])
    notes(s, "Next steps are mainly data: a second annotator to freeze the Kannada gold set, a verified development set, and "
             "reviewed Tamil and Malayalam sets. Adding Wikipedia text as neutral made factual sentences neutral but also turned "
             "formal opinions neutral, so it was rejected. The v2 research build runs locally; it has not been deployed.")

    # 12 Thank you --------------------------------------------------------------
    s = sl[11]
    fill(by_id(s, 59), ["Thank You", "Questions are welcome", "ECHO · Multilingual NLP Research Platform"])
    notes(s, "Thank you. I am happy to take questions or show the live lab.")

    prs.save(str(out))
    print("saved", out)


if __name__ == "__main__":
    build(Path(sys.argv[1]), HERE / "ECHO_Project_Presentation.pptx")
