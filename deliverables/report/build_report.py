"""Build the updated ECHO project report (NLP Lab 2.0) from the November report, in a natural, human voice.

    <python with python-docx + Pillow> deliverables/report/build_report.py <render_hi_dir> <out.docx>

* Input: deliverables/report/ECHO_Project_Report_original_2025-11-10.docx (an exact copy of
  E:/ECHO/report_and_presentation/ECHO_Project_Report.docx; the original is never opened for writing).
* Kept unchanged: cover, certificate, declaration, page setup, styles, headers/footers, section breaks, the
  CONTENTS / LIST OF FIGURES / LIST OF TABLES fields (Word refreshes them), and every v1 result table and chart
  that is still valid (copied with their original formatting).
* Rewritten: abstract, acknowledgement, acronyms and all chapters (Companion removed; NLP Lab 2.0, LID v2.0,
  Sentiment v2, native-script refiner, transliteration, text mining, audit and deployment added).
* <render_hi_dir>: slides of deliverables/build/ECHO_Project_Presentation_upgraded.pptx rendered at 2400 px
  (deliverables/build/render.ps1 -Width 2400); slides 8, 12, 13 and 16 are cropped into figures.
Every number below comes from the results files named in deliverables/report/README_report.md.
"""
from __future__ import annotations

import copy, re, sys
from pathlib import Path

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SRC = HERE / "ECHO_Project_Report_original_2025-11-10.docx"
RENDER = Path(sys.argv[1])
OUT = Path(sys.argv[2])
FIGDIR = HERE / "figures"
FIGDIR.mkdir(exist_ok=True)
SHOTS = ROOT / "deploy" / "screenshots"

d = docx.Document(str(SRC))
orig_tables = list(d.tables)          # captured before anything is removed
body = d.element.body
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


# ------------------------------------------------------------------ media from the original file
def orig_image(n: int) -> Path:
    import zipfile
    p = FIGDIR / f"orig_image{n}.png"
    with zipfile.ZipFile(SRC) as z:
        p.write_bytes(z.read(f"word/media/image{n}.png"))
    return p


def crop_slide(slide: int, box, name: str) -> Path:
    im = Image.open(RENDER / f"slide-{slide:02d}.png").convert("RGB").crop(box)
    p = FIGDIR / name
    im.save(p)
    return p


# ------------------------------------------------------------------ text helpers
def set_runs(p, text: str, base_rpr=None):
    """Replace the paragraph's runs with text; **bold** markup supported."""
    for r in list(p._p.findall(f"{W}r")):
        p._p.remove(r)
    bold = False
    for chunk in text.split("**"):
        if chunk:
            r = p.add_run(chunk)
            if base_rpr is not None:
                r._r.insert(0, copy.deepcopy(base_rpr))
            if bold:
                r.bold = True
        bold = not bold


def _ppr(p, jc="both", num=None, after=None, keep_next=False):
    pPr = p._p.get_or_add_pPr()
    if num is not None:
        numPr = OxmlElement("w:numPr")
        il = OxmlElement("w:ilvl"); il.set(qn("w:val"), "0"); numPr.append(il)
        ni = OxmlElement("w:numId"); ni.set(qn("w:val"), str(num)); numPr.append(ni)
        pPr.insert(0, numPr)
    if after is not None:
        sp = OxmlElement("w:spacing"); sp.set(qn("w:after"), str(after)); pPr.append(sp)
    if keep_next:
        pPr.append(OxmlElement("w:keepNext"))
    if jc:
        j = OxmlElement("w:jc"); j.set(qn("w:val"), jc); pPr.append(j)


# ------------------------------------------------------------------ content builders (append to the body)
counters = {"chapter": 0, "fig": 0, "tab": 0}
CH_LETTER = {}


def page_break():
    p = d.add_paragraph()
    p.add_run().add_break(docx.enum.text.WD_BREAK.PAGE)


def H1(text, appendix=False):
    if counters["chapter"] or appendix:
        page_break()
    if not appendix and text.startswith("Chapter"):
        counters["chapter"] = int(re.match(r"Chapter (\d+)", text).group(1))
        counters["fig"] = counters["tab"] = 0
    d.add_paragraph(text, style="Heading 1")


def H2(text):
    d.add_paragraph(text, style="Heading 2")


def H3(text):
    d.add_paragraph(text, style="Heading 3")


def P(text, jc="both"):
    p = d.add_paragraph()
    _ppr(p, jc=jc)
    set_runs(p, text)
    return p


def B(text):
    p = d.add_paragraph()
    _ppr(p, num=9, after=40)
    set_runs(p, text)
    return p


def EQ(text):
    p = d.add_paragraph()
    _ppr(p, jc="center", after=80)
    r = p.add_run(text)
    r.font.name = "Cambria Math"
    return p


def _num(kind):
    counters[kind] += 1
    ch = counters["chapter"]
    prefix = CH_LETTER.get("appendix") or str(ch)
    return f"{prefix}.{counters[kind]}"


def caption(kind, text):
    n = _num("tab" if kind == "Table" else "fig")
    p = d.add_paragraph(f"{kind} {n}: {text}", style="Table Caption" if kind == "Table" else "Figure Caption")
    if kind == "Table":
        p.paragraph_format.keep_with_next = True
    return n


def FIG(path: Path, text: str, width=5.71):
    p = d.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(path), width=Inches(width))
    return caption("Figure", text)


def _place(el):
    body.insert(len(body) - 1, el)        # before the final sectPr


def OLD_TABLE(idx: int, text: str | None):
    if text:
        caption("Table", text)
    t = copy.deepcopy(orig_tables[idx]._tbl)
    _place(t)
    return t


def _cell_para(tc, text, bold=False, header=False):
    for p in tc.findall(f"{W}p"):
        tc.remove(p)
    p = OxmlElement("w:p")
    pPr = OxmlElement("w:pPr")
    sp = OxmlElement("w:spacing"); sp.set(qn("w:before"), "20"); sp.set(qn("w:after"), "20"); sp.set(qn("w:line"), "240"); sp.set(qn("w:lineRule"), "auto")
    pPr.append(sp)
    jc = OxmlElement("w:jc"); jc.set(qn("w:val"), "left"); pPr.append(jc)
    p.append(pPr)
    b = header or bold
    for i, chunk in enumerate(text.split("**")):
        if not chunk:
            continue
        r = OxmlElement("w:r"); rPr = OxmlElement("w:rPr")
        if b or i % 2 == 1:
            rPr.append(OxmlElement("w:b"))
        sz = OxmlElement("w:sz"); sz.set(qn("w:val"), "19"); rPr.append(sz)
        r.append(rPr)
        t = OxmlElement("w:t"); t.set(qn("xml:space"), "preserve"); t.text = chunk; r.append(t)
        p.append(r)
    tc.append(p)


def TABLE(text: str, header: list[str], rows: list[list[str]], widths: list[float]):
    """A new table in the original report's table look (grey borders, pale-blue bold header, 9.5 pt)."""
    caption("Table", text)
    t = copy.deepcopy(orig_tables[5]._tbl)            # Table 2.2: tblPr with borders/fixed layout
    for el in list(t):
        if el.tag in (f"{W}tblGrid", f"{W}tr"):
            t.remove(el)
    dx = [int(w * 1440) for w in widths]
    grid = OxmlElement("w:tblGrid")
    for w in dx:
        g = OxmlElement("w:gridCol"); g.set(qn("w:w"), str(w)); grid.append(g)
    t.append(grid)
    for ri, row in enumerate([header] + rows):
        tr = OxmlElement("w:tr")
        if ri == 0:
            trPr = OxmlElement("w:trPr"); th = OxmlElement("w:tblHeader"); trPr.append(th); tr.append(trPr)
        for ci, val in enumerate(row):
            tc = OxmlElement("w:tc"); tcPr = OxmlElement("w:tcPr")
            tcW = OxmlElement("w:tcW"); tcW.set(qn("w:w"), str(dx[ci])); tcW.set(qn("w:type"), "dxa"); tcPr.append(tcW)
            if ri == 0:
                shd = OxmlElement("w:shd"); shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), "D9E2F3"); tcPr.append(shd)
            tc.append(tcPr)
            _cell_para(tc, val, header=(ri == 0))
            tr.append(tc)
        t.append(tr)
    _place(t)
    after = d.add_paragraph()       # small gap after a table, like the original
    after.paragraph_format.space_after = Pt(2)
    return t


def CODE(lines: list[str]):
    """A code box in the original listing style (Table 4.x listings: shaded single cell, Consolas)."""
    t = copy.deepcopy(orig_tables[14]._tbl)
    tc = t.find(f".//{W}tc")
    ps = tc.findall(f"{W}p")
    tmpl = ps[0]
    for p in ps:
        tc.remove(p)
    for line in lines:
        p = copy.deepcopy(tmpl)
        rs = p.findall(f"{W}r")
        for r in rs[1:]:
            p.remove(r)
        tnode = rs[0].find(f"{W}t")
        tnode.text = line
        tnode.set(qn("xml:space"), "preserve")
        tc.append(p)
    _place(t)
    d.add_paragraph()


def append_rows(tbl, rows):
    trs = tbl.findall(f"{W}tr")
    tmpl = trs[-1]
    for row in rows:
        tr = copy.deepcopy(tmpl)
        for tc, val in zip(tr.findall(f"{W}tc"), row):
            ts = tc.findall(f".//{W}t")
            ts[0].text = val
            for extra in ts[1:]:
                extra.text = ""
        tbl.append(tr)


# ================================================================== FRONT MATTER
paras = d.paragraphs
idx = {p.text.strip(): i for i, p in enumerate(paras)}

ABSTRACT = (
    "People in India rarely type their languages the way textbooks print them. A Kannada speaker is just as likely to write "
    "“nan office ge hogbeku today” in English letters, slipping English words in along the way. Standard language "
    "identifiers read this as English, and most sentiment tools assume a single language per sentence. ECHO is my attempt "
    "to handle this kind of text properly, using classical machine learning that can be explained and that runs on an "
    "ordinary laptop. The platform, now ECHO NLP Lab 2.0, first finds the script of every character from its Unicode "
    "range. For text in Latin letters it uses character n-gram TF-IDF features with Logistic Regression (v1.1, English "
    "and twelve Romanized languages) or with Complement Naive Bayes (v2.0, six labels, calibrated confidence and an "
    "“uncertain” answer). Each word is then tagged with the help of the languages in its sentence, and those tags give "
    "the Code-Mixing Index, M-index, I-index and switch points. Sentiment for Kannada, Tamil and Malayalam is predicted "
    "with Logistic Regression and Linear SVM, and every prediction is split exactly into word contributions. The lab also "
    "offers romanized-to-native transliteration, keyword, topic, similarity and summary tools, and two opt-in research "
    "modules: a four-class Sentiment v2 with calibration and abstention, and a refiner that separates Hindi from Marathi "
    "and Urdu from Sindhi in native script. On 67,021 held-out sentences, v1.1 identifies the language correctly 93.76% "
    "of the time, while langid.py gets none of the 64,021 Romanized Indic sentences right; on a larger 129,548-sentence "
    "test, v2.0 reaches 98.16%. The best sentiment macro-F1 scores on DravidianCodeMix are 0.702 for Kannada, 0.624 for "
    "Tamil and 0.774 for Malayalam. Sentiment v2 keeps this quality in all three languages while adding a mixed class and "
    "calibrated confidence (calibration error at most 0.05), but plain factual Kannada sentences are still mostly read as "
    "positive or negative. Very short inputs, and word-level accuracy that has so far been measured only on synthetic "
    "text, are the main open problems.")
set_runs(paras[idx["ABSTRACT"] + 1], ABSTRACT)

ACK = [
    "I am deeply grateful to Priyanka S Shivaramaiah, Assistant Professor, School of Computer Science and Engineering, "
    "RV University, who guided this project from the first idea to this report. Her patience, her questions and her steady "
    "encouragement shaped the way I approached every problem in it.",
    "I thank Prof Dr Ram Kumar Kakani, Vice Chancellor, RV University, and Prof Dr Shobha G, Dean, SoCSE, RV University, "
    "for the environment and support that made this work possible.",
    "My sincere thanks go to Dr. Rashmi S, Program Director, B.Tech(H), SoCSE, RV University, and to all the teaching and "
    "non-teaching staff of the school for their encouragement and help throughout the course. I am also thankful to my "
    "parents for their constant support.",
    "I would like to thank my mentor, Priyanka S Shivaramaiah, once more, for the time she gave me and for the confidence "
    "she showed in my work. Her mentorship made the difficult parts of this project feel manageable.",
    "Finally, thank you to my friends, who encouraged me to take this project on and to see it through, and to everyone who "
    "helped me directly or indirectly along the way.",
]
k = idx["ACKNOWLEDGEMENT"] + 1
for i, text in enumerate(ACK):
    set_runs(paras[k + i], text)

# acronyms (table 2 of the original): rebuild the rows in the same format
acr = orig_tables[2]._tbl
ACRONYMS = [("API", "Application Programming Interface"), ("CER", "Character Error Rate"), ("CI", "Confidence Interval"),
            ("CMI", "Code-Mixing Index"), ("CNB", "Complement Naive Bayes"), ("ECE", "Expected Calibration Error"),
            ("I-index", "Integration index (switching frequency)"), ("LDA", "Latent Dirichlet Allocation"),
            ("LID", "Language Identification"), ("LM", "Language Model"), ("LR", "Logistic Regression"),
            ("M-index", "Multilingual index (language balance)"), ("NFC", "Unicode Normalization Form C"),
            ("NLP", "Natural Language Processing"), ("NMF", "Non-negative Matrix Factorisation"),
            ("REST", "Representational State Transfer"), ("RQ", "Research Question"), ("SVM", "Support Vector Machine"),
            ("TF-IDF", "Term Frequency - Inverse Document Frequency"), ("UI", "User Interface")]
trs = acr.findall(f"{W}tr")
tmpl = trs[0]
for tr in trs:
    acr.remove(tr)
for a, b in ACRONYMS:
    tr = copy.deepcopy(tmpl)
    tcs = tr.findall(f"{W}tc")
    for tc, val in zip(tcs, (a, b)):
        ts = tc.findall(f".//{W}t")
        ts[0].text = val
        for extra in ts[1:]:
            extra.text = ""
    acr.append(tr)

# ================================================================== remove the old chapters
children = list(body)
sect_breaks = [i for i, el in enumerate(children) if el.tag == f"{W}p" and el.find(f"{W}pPr/{W}sectPr") is not None]
start = sect_breaks[1] + 1                       # first element after the front-matter (roman-numbered) section
for el in children[start:]:
    if el.tag != f"{W}sectPr":
        body.remove(el)

# ================================================================== figures prepared once
F = {
    "workflow": orig_image(2), "pipeline": orig_image(4), "lid_vs_langid": orig_image(10), "lid_length": orig_image(11),
    "sent_configs": orig_image(13), "sent_script": orig_image(14), "sent_routing": orig_image(15),
    "flow": crop_slide(8, (60, 285, 2340, 1125), "workflow_2_0.png"),
    "cm_metrics": crop_slide(12, (60, 285, 2340, 1172), "codemix_metrics.png"),
    "cm_worked": crop_slide(13, (60, 280, 2340, 1175), "codemix_worked.png"),
    "v1v2_chart": crop_slide(16, (100, 300, 1385, 1110), "sentiment_v1_v2.png"),
}

# ================================================================== CHAPTER 1
H1("Chapter 1: Introduction")
H2("1.1 Introduction")
P("Most of us who grew up in India switch languages without thinking about it. A message to a friend might start in "
  "Kannada, borrow an English word for “office” or “meeting”, and end in Kannada again. And because phone keyboards make "
  "English letters the easiest to type, many people write their own language in the Latin alphabet instead of its "
  "native script. This is known as Romanized text, and mixing languages inside one sentence is called code-mixing.")
P("A Kannada speaker might type “nan office ge hogbeku today”, a Malayalam speaker “padam kollam, pakshe climax mosham "
  "aayi”, and a Telugu speaker “meeru ela unnaru”. There is no agreed spelling for any of this. The Kannada word for “I” "
  "turns up as naan, nan and nanu, sometimes from the same person in the same conversation.")
P("Most language technology was not built for text like this. Traditional language identifiers assume that the "
  "writing system tells you something reliable about the language, so anything in Latin letters gets labelled as "
  "English or as some European language. They also assume one language per text. Neither assumption holds here. In my "
  "experiments the widely used langid.py did not label a single Romanized Indic sentence correctly. And once the first "
  "step gets the language wrong, every later step suffers, because sentiment models, spelling normalisers and search "
  "tools all depend on knowing what language they are reading.")
P("Romanization also creates a problem that native scripts do not have: different languages can produce exactly the "
  "same Latin spelling. “nan” means “I” in both Kannada and Tamil, and short words such as “ge”, “da” or “ki” appear in "
  "several languages with different meanings. A word on its own often cannot be assigned to one language. The answer "
  "depends on the sentence around it.")
P("ECHO is the platform I built to deal with these problems. Its current version, ECHO NLP Lab 2.0, is a research lab "
  "in the browser. It identifies the script and language of every sentence and word, measures how mixed a text is, "
  "converts romanized words into native script, finds sentiment for Kannada, Tamil and Malayalam, and includes a set "
  "of text-mining tools. Every engine is a classical model trained in this project, every prediction can be traced "
  "back to the features that caused it, and every number shown in the lab is read from a results file.")
P("The first version of ECHO also had a voice-based Companion that used a local large language model. I removed it in "
  "version 2.0 so the project could focus fully on the research lab. The Companion never contributed to any reported "
  "result, and it is not described further in this report.")
P("I deliberately used only classical machine learning, not pretrained transformers or generative AI. That keeps the "
  "experiments cheap and reproducible on a laptop, lets each prediction be explained exactly, and makes it possible to "
  "measure what each component really contributes. The models are trained and evaluated on public datasets "
  "(DravidianCodeMix, Dakshina, Aksharantar, Tatoeba and IndicSentiment), and results are reported with macro-F1 and "
  "bootstrap confidence intervals, including the negative results and the failure cases.")
P("The rest of the report is organised as follows. Chapter 2 reviews related work and tools. Chapter 3 describes the "
  "methodology, Chapter 4 the data and implementation, and Chapter 5 the results. Chapters 6 and 7 discuss what I "
  "learned, and Chapter 8 closes with limitations and future work.")

H2("1.2 Problem Statement")
P("Given a short piece of user-generated text that may be written in a native South Asian script, in Latin letters or "
  "in both, and that may mix one or more South Asian languages with English, the task is to:")
B("identify the script and language of the whole text and of each word, separating English from twelve Romanized "
  "South Asian languages, and using the sentence to settle words that several languages share;")
B("measure how much the text is code-mixed;")
B("classify its sentiment, with a faithful explanation of the prediction and, where the model is unsure, an honest "
  "“uncertain” instead of a confident guess.")
P("Existing tools do not solve the first step: langid.py (Lui & Baldwin, 2012) has no class for Romanized South Asian "
  "text. Work on code-mixed Dravidian sentiment (Chakravarthi et al., 2022; Chakravarthi et al., 2020b; Chakravarthi et "
  "al., 2020a; Hande et al., 2020; Chakravarthi et al., 2020c) mostly compares classifiers and rarely tests, with "
  "controlled ablations and significance tests, whether explicit language identification or spelling normalisation "
  "actually helps. Very little of it reports whether the model's confidence can be trusted.")

H2("1.3 Objectives")
B("**O1.** Build script-independent language identification (LID) that separates English from twelve Romanized South "
  "Asian languages at sentence and word level, settles shared words from their sentence, and compare it with an "
  "off-the-shelf identifier.")
B("**O2.** Measure code-mixing with standard indices computed from word-level tags.")
B("**O3.** Evaluate word, character and combined TF-IDF features, language-aware normalisation and LID-derived "
  "features for three-class sentiment with Logistic Regression and Linear SVM.")
B("**O4.** Explain each prediction exactly, in terms of the words and features that produced it.")
B("**O5.** Make confidence trustworthy: calibrate probabilities, let the models say “uncertain”, and add a fourth "
  "sentiment class (mixed) without losing three-class quality.")
B("**O6.** Deliver everything in a usable web lab with a model registry, benchmarks and dataset tools, test it "
  "thoroughly, and work out whether it can be published for free.")
P("The objectives are made precise by seven research questions:")
B("**RQ1.** How accurately can classical character n-gram models identify Romanized South Asian languages, compared "
  "with an off-the-shelf identifier, and how does accuracy depend on input length?")
B("**RQ2.** Do character-level features improve sentiment classification over word-level features?")
B("**RQ3.** Do language-aware preprocessing and LID-derived code-mixing features improve sentiment classification?")
B("**RQ4.** Does routing a text to a language-specific sentiment model by predicted language beat a single pooled model?")
B("**RQ5.** How does performance differ across native-script, Romanized and mixed-script text?")
B("**RQ6.** Can a calibrated, abstaining language identifier (v2.0) match the accuracy of v1.1?")
B("**RQ7.** Can four-class sentiment with calibrated confidence and abstention (v2) keep the three-class quality of v1?")

H2("1.4 Scope of the Project")
B("**Languages:** language identification and code-mixing analysis cover English and twelve South Asian languages "
  "(Kannada, Tamil, Malayalam, Telugu, Hindi, Marathi, Gujarati, Punjabi, Bengali, Urdu, Sindhi and Sinhala). Sentiment "
  "covers Kannada, Tamil and Malayalam, the languages with public labelled sentiment data. Transliteration covers "
  "Kannada, Tamil, Malayalam and Telugu.")
B("**Scripts:** ten native scripts (Kannada, Tamil, Malayalam, Telugu, Devanagari, Bengali, Gurmukhi, Gujarati, "
  "Sinhala and Arabic), Latin script (Romanized) and mixed-script text.")
B("**Methods:** classical machine learning only, so every result can be reproduced on a laptop and every prediction "
  "explained. No external AI service is ever called.")
B("**Data:** only public datasets with checked licences. No data was invented and no example was hard-coded.")
B("**Out of scope:** translation, transformer models, word-level gold annotation (a protocol is proposed in Appendix 1) "
  "and paid hosting.")
OLD_TABLE(3, "Languages supported by ECHO (sentence-level F1 of LID v1.1 on held-out test data)")

# ================================================================== CHAPTER 2
H1("Chapter 2: Background")
H2("2.1 Literature Survey")
P("**Code-mixed Dravidian sentiment resources.** Chakravarthi et al. built sentiment corpora of YouTube comments for "
  "Tamil–English (Chakravarthi et al., 2020b) and Malayalam–English (Chakravarthi et al., 2020a), and Hande et al. "
  "released KanCMD for Kannada–English (Hande et al., 2020). These were brought together in DravidianCodeMix "
  "(Chakravarthi et al., 2022), and used in shared tasks at FIRE 2020 (Chakravarthi et al., 2020c) and DravidianLangTech "
  "2021 (Chakravarthi et al., 2021). Code-mixed sentiment has also been studied for Hindi–English and Spanish–English, "
  "for example in SemEval-2020 Task 9 (Patwa et al., 2020) and with sub-word models by Joshi et al. (2016). For "
  "out-of-domain checks I use IndicSentiment, a native-script product-review benchmark from IndicXTREME (Doddapaneni et "
  "al., 2023).")
P("**Language identification of code-mixed and Romanized text.** The first shared task on language identification in "
  "code-switched data (Solorio et al., 2014) set word-level benchmarks. King and Abney (2013) labelled word languages "
  "in mixed documents with weak supervision. Das and Gambäck (2014) identified word-level languages in code-mixed "
  "Indian social-media text and proposed the Code-Mixing Index (CMI), and Bali et al. (2014) analysed English–Hindi "
  "mixing on Facebook. For Romanized South Asian text, Dakshina (Roark et al., 2020) provides native-script Wikipedia "
  "text, attested romanization lexicons and human-romanized sentences for twelve languages, and Aksharantar (Madhani "
  "et al., 2023) adds large transliteration word lists. langid.py (Lui & Baldwin, 2012) is the standard off-the-shelf "
  "identifier, a Naive Bayes model over byte n-grams.")
P("**Measuring code-mixing.** Besides the CMI (Das & Gambäck, 2014), the M-index from the LIDES coding conventions "
  "(Barnett et al., 2000) measures how balanced the languages are, and the I-index of Guzmán et al. (2017) measures how "
  "often the language switches.")
P("**Classical text classification, calibration and evaluation.** Linear models over word and character n-grams remain "
  "strong baselines for sentiment (Wang & Manning, 2012). Complement Naive Bayes (Rennie et al., 2003) fixes several "
  "weaknesses of standard Naive Bayes on text and works well with uneven class sizes. Temperature scaling (Guo et al., "
  "2017) is a one-parameter way to make a classifier's confidence match how often it is right, and selective "
  "classification (Geifman & El-Yaniv, 2017) studies models that may refuse to answer. I use scikit-learn (Pedregosa et "
  "al., 2011) and LIBLINEAR (Fan et al., 2008), and follow the paired bootstrap of Koehn (2004) and the analysis of "
  "Berg-Kirkpatrick et al. (2012) for significance testing.")
P("**Transliteration and text mining.** The transliterator is a noisy-channel model with a Witten–Bell smoothed "
  "character language model (Witten & Bell, 1991). The text-mining tools use YAKE (Campos et al., 2020) and TextRank "
  "(Mihalcea & Tarau, 2004) for keywords and summaries, and NMF (Lee & Seung, 1999) and LDA (Blei et al., 2003) for "
  "topics.")
H3("2.1.1 Previous methodologies year-wise")
t = OLD_TABLE(4, "Summary of related work (year-wise)")
append_rows(t, [
    ["2003", "Rennie et al. (2003)", "Complement Naive Bayes for text", "– (used for LID v2.0)"],
    ["2017", "Guo et al. (2017)", "Temperature scaling for calibration", "– (used for LID v2.0, Sentiment v2)"],
    ["2017", "Geifman & El-Yaniv (2017)", "Selective classification (abstention)", "– (used for “uncertain” answers)"],
    ["2023", "Doddapaneni et al. (2023)", "IndicXTREME incl. IndicSentiment", "Native script, product reviews only"],
    ["2023", "Madhani et al. (2023)", "Aksharantar transliteration data", "Word lists, no sentences in context"],
])
P("**Research gap.** (i) Off-the-shelf LID has no Romanized Dravidian classes; (ii) sentiment work rarely isolates "
  "language-aware components with controlled ablations and significance tests; (iii) script and language are often "
  "treated as the same thing, and corpora are called “code-mixed” without measuring how mixed they are; (iv) almost no "
  "system for this data reports whether its confidence can be trusted, or lets the model say it is unsure. ECHO "
  "addresses all four.")
H3("2.1.2 Detailed review of key works")
P("**DravidianCodeMix (Chakravarthi et al., 2022).** YouTube comment corpora for Tamil–English, Malayalam–English and "
  "Kannada–English with five sentiment labels (positive, negative, mixed feelings, unknown state, not-in-language) and "
  "baselines. It is my main sentiment source. I keep the official splits but re-clean them (duplicates and cross-split "
  "leaks). v1 uses three classes; v2 brings “mixed feelings” back as a fourth class.")
P("**KanCMD (Hande et al., 2020).** The first Kannada–English code-mixed corpus. It is much smaller than the Tamil one, "
  "which is why the Kannada test set has only 561 comments after cleaning and why Kannada confidence intervals are wide.")
P("**langid.py (Lui & Baldwin, 2012).** Fast and accurate on standard orthographies, but with no class for Romanized "
  "Indic text, so it is the natural off-the-shelf baseline.")
P("**Das and Gambäck (2014).** Word-level LID for Indian social media and the Code-Mixing Index. I use the CMI as "
  "defined there, with the M-index (Barnett et al., 2000) and I-index (Guzmán et al., 2017).")
P("**Dakshina (Roark et al., 2020).** For twelve South Asian languages: native Wikipedia sentences, romanization "
  "lexicons and sentences romanized by native speakers. Because the lexicons are split by native word, they allow a "
  "clean held-out test for word-level LID and transliteration.")
P("**Guo et al. (2017).** Showed that a single temperature fitted on validation data is often enough to calibrate a "
  "classifier. I use exactly this for LID v2.0, Sentiment v2 and the native-script refiner.")
P("**Koehn (2004); Berg-Kirkpatrick et al. (2012).** The paired bootstrap resamples the test set with replacement and "
  "counts how often one system beats the other. Small differences on small test sets are often not significant, which "
  "is why I report a confidence interval for every comparison.")

H2("2.2 Tools and Techniques")
TABLE("Tools and technologies used", ["Area", "Tools", "Purpose"], [
    ["Language / ML", "Python 3.11, scikit-learn 1.9.1, NumPy, SciPy, pandas, joblib", "Training and evaluating classical models"],
    ["Baseline", "langid.py 1.1.6", "Off-the-shelf LID comparison"],
    ["Backend", "FastAPI, Uvicorn, Pydantic", "REST API under /api/nlp"],
    ["Frontend", "React 19, TypeScript, Vite, Tailwind CSS, Recharts", "The research lab and the landing page"],
    ["Testing", "pytest, FastAPI TestClient, Vitest, headless Chrome (DevTools protocol)", "Backend, frontend and browser tests"],
    ["Deployment", "Docker, Cloudflare quick tunnel (optional)", "Hardened container and a free public demo link"],
], [1.25, 2.6, 2.15])
P("**Techniques.** Unicode script-block analysis; character and word n-gram TF-IDF; multinomial Logistic Regression; "
  "Linear SVM; Complement Naive Bayes; temperature scaling and abstention thresholds; sentence-context word decoding; "
  "code-mixing indices; noisy-channel transliteration with a character language model; YAKE, TextRank, NMF and LDA; "
  "exact linear attribution for explanations; paired bootstrap confidence intervals.")

# ================================================================== CHAPTER 3
H1("Chapter 3: Methodology")
H2("3.1 Proposed Methodology")
P("The work has five parts: (A) script-independent language identification, (B) code-mixing analysis, (C) "
  "transliteration and text mining, (D) sentiment classification with explanations, and (E) calibrated confidence and "
  "abstention, which were added in NLP Lab 2.0. The rule I followed throughout is simple: anything that is tuned is "
  "tuned on development data, and each test set is used once. Figure 3.1 shows the experimental workflow.")
FIG(F["workflow"], "Experimental workflow of the ECHO NLP Lab")
H3("3.1.1 System architecture")
P("The React frontend talks to a FastAPI backend over HTTP and JSON. The backend loads every trained model once at "
  "start-up and serves them under /api/nlp. Nothing leaves the machine: there is no database of user text and no "
  "external AI call. Figure 3.2 follows one sentence through the whole system. Steps 1 to 7 are implemented and switched "
  "on by default; the dashed box shows the research modules that the user has to switch on.")
FIG(F["flow"], "Complete ECHO workflow in NLP Lab 2.0 (default path and opt-in research modules)")
H3("3.1.2 NLP pipeline")
P("Native scripts are identified by rule from their Unicode blocks. The Latin part of the text goes to a sentence-level "
  "LID model; each Latin word is then tagged by the word-level model, using the languages found in its sentence. Word "
  "tags feed the code-mixing indices and language-aware normalisation, and the text is routed to the Kannada, Tamil or "
  "Malayalam sentiment model, whose linear score is decomposed into an exact explanation (Figure 3.3).")
FIG(F["pipeline"], "ECHO NLP Lab processing pipeline (LID v1.1 and Sentiment v1)")
H3("3.1.3 Preprocessing")
B("**Tokenisation:** a regular expression extracts URLs, @-mentions and hashtags; word tokens, keeping Indic combining "
  "marks and zero-width joiners so Indic words stay whole; and single punctuation, emoji or symbol characters.")
B("**Basic normalisation (all configurations):** Unicode NFC, lower-casing, URLs, mentions and digits replaced by "
  "<url>, <user> and <num>, and runs of three or more identical characters cut to two (superrrr → superr).")
B("**Language-aware normalisation:** words tagged as one of the twelve Romanized languages are replaced by a "
  "spelling-variant key (repeated letters collapsed, then ph→f, w→v, q→k, ck→k, z→j). English words are left alone. "
  "This merges variants such as hengidiyaa, hengidiyaaa and hengidiya.")
H3("3.1.4 Feature engineering")
OLD_TABLE(6, "Sentiment feature configurations")
P("Sentiment v2 uses the same blocks and can add a small set of negation and contrast cue features for Kannada; "
  "whether a model uses them was decided on development data.")
H3("3.1.5 Algorithms")
B("**Script identification:** each character's Unicode block decides its script; ten native scripts are mapped to "
  "languages by rule. No model is involved, so no probability is reported. Devanagari cannot separate Hindi from "
  "Marathi, nor Arabic script Urdu from Sindhi, so those pairs are reported together unless the research refiner is "
  "switched on.")
B("**Sentence LID v1.1:** character 1–4-gram TF-IDF (char_wb, min_df = 3) and multinomial Logistic Regression over 13 "
  "classes (English and twelve Romanized languages), C chosen from {3, 10, 30}.")
B("**Word LID v1.1:** character 1–5-gram TF-IDF (up to 400,000 features) and Logistic Regression over the same 13 "
  "classes, followed by the sentence-context decoder described below. This is the default word tagger.")
B("**Sentence LID v2.0:** six labels (English, Kannada, Tamil, Malayalam, Telugu, other Indic; script is reported "
  "separately). Features: character 2–6-gram plus word 1–2-gram TF-IDF. Classifier: Complement Naive Bayes, chosen "
  "because it had the best validation score of 15 feature and classifier combinations (5 feature sets × Logistic "
  "Regression, Linear SVM and Complement Naive Bayes); it was strongest on short text and trains in about a second. "
  "Scores are calibrated with temperature scaling, and the model answers “uncertain” below a threshold chosen on "
  "validation data (0.26 for longer inputs, 0.51 for inputs of up to three words).")
B("**Sentence-context decoding (word level):** many short Romanized words are shared between languages, so a word's "
  "language is decided with help from its sentence. The sentence's languages are the most probable non-English class "
  "of the sentence model (or the native scripts present), plus any second language that another word is sure of "
  "(probability at least 0.8) and that the sentence model finds plausible (at least 0.05). Each word then picks, among "
  "the sentence's languages, the one its own letters favour, and is English only if English beats that language and "
  "reaches a floor of 0.005. Tags below 0.6 confidence, and single words typed alone, are flagged as uncertain.")
B("**Sentiment v1:** one Logistic Regression and one Linear SVM per language (Kannada, Tamil, Malayalam), three "
  "classes, feature configuration and C chosen on development data. Logistic Regression is the default; the SVM gives "
  "decision scores, not probabilities.")
B("**Sentiment v2 (research, opt-in):** four classes (positive, negative, neutral, mixed), the same model families, "
  "temperature-calibrated probabilities and an abstention threshold chosen on development data (target selective risk "
  "0.25, at least 50% coverage). Some models were trained with extra native-script examples produced by ECHO's own "
  "transliterator; because that transliterator learned from Dakshina (CC BY-SA 4.0), those models are marked research-only.")
B("**Native-script refiner (research, opt-in):** character 1–5-gram TF-IDF and Logistic Regression for Hindi vs "
  "Marathi (Devanagari) and Urdu vs Sindhi (Arabic script), calibrated, with a stricter threshold for inputs of up to "
  "three words.")
B("**Transliteration:** a noisy-channel model. The channel P(r | u) gives the chance that a native character u is "
  "written as the Latin chunk r (0–3 letters), learned by Viterbi-EM alignment on Dakshina lexicons; a Witten–Bell "
  "character n-gram language model scores native words; beam search combines the two. Attested spellings from the "
  "training lexicon are listed first. Scores are beam scores, not calibrated probabilities.")
B("**Text mining (experimental):** keywords by YAKE, TF-IDF or TextRank; topics by NMF or LDA; similarity by cosine "
  "similarity over word and character TF-IDF; extractive summaries by TextRank over a sentence graph. None of these has "
  "a labelled test set in ECHO, so none reports an accuracy.")
P("**Code-mixing indices.** Let N be the number of language words in the text (punctuation, numbers, emoji, URLs and "
  "unsupported tokens are left out), w_max the number of words in the most frequent language, k the number of "
  "languages found and p_j the share of language j among the N words. Script is not part of the language: Kannada in "
  "Kannada script and in Latin letters both count as Kannada. Uncertain words are counted with their best label and "
  "reported separately, and no index is computed when N < 2.")
EQ("CMI = 100 × (1 − w_max / N)          (Das & Gambäck, 2014)")
EQ("M-index = (1 − Σ p_j²) / ((k − 1) × Σ p_j²),  and 0 when k = 1          (Barnett et al., 2000)")
EQ("I-index = switch points / (N − 1)          (Guzmán et al., 2017)")
P("A switch point is a place where the next language word is in a different language than the previous one. CMI is 0 "
  "for one language and at most 100 × (1 − 1/k), which is 50 for two languages. The M-index is 0 for one language and 1 "
  "for a perfectly even mix. The I-index is 0 when the language never changes and 1 when it changes at every word.")
P("**Explanation.** For a linear model the score of class k is exactly s_k(x) = Σ_j x_j w_kj + b_k. ECHO reports the "
  "contribution x_j w_kj of every active feature; word n-gram contributions are shared among the words they cover and "
  "character n-gram contributions among the words that contain them. Word contributions, the remaining feature "
  "contributions and the bias add up exactly to the model score, and an automated test checks this for both classifiers.")
H3("3.1.6 Mathematical formulation")
P("**TF-IDF weighting.** For an n-gram t in text d, with N training texts and document frequency df(t), the weight "
  "(with smoothing and sublinear term frequency) is:")
EQ("w(t, d) = (1 + log tf(t, d)) · [ log((1 + N) / (1 + df(t))) + 1 ]")
P("Each vector is then L2-normalised, so long and short comments are comparable.")
P("**Multinomial Logistic Regression.** The probability of class c is the softmax of linear scores, and the weights "
  "minimise the regularised cross-entropy:")
EQ("p(c | x) = exp(w_c · x + b_c) / Σ_k exp(w_k · x + b_k)")
EQ("min_W  ½ ||W||² + C · Σ_i −log p(y_i | x_i)")
P("**Linear SVM.** For each class (one-vs-rest) the weight vector minimises the squared hinge loss:")
EQ("min_w  ½ ||w||² + C · Σ_i max(0, 1 − y_i (w · x_i + b))²")
P("**Temperature scaling.** The scores s_c are divided by one number T, fitted on development data by minimising the "
  "negative log-likelihood, before the softmax. T does not change which class wins; it only makes the confidence "
  "honest. Calibration is reported as the expected calibration error (ECE) over 15 confidence bins.")
EQ("p_T(c | x) = exp(s_c / T) / Σ_k exp(s_k / T)")
P("**Abstention.** If the highest calibrated probability is below a threshold τ chosen on development data, the model "
  "answers “uncertain” and still shows its best guess. Coverage is the share of inputs it answers; selective accuracy "
  "is the accuracy on those.")
P("**Macro-F1.** For each class k, precision P_k = TP_k / (TP_k + FP_k), recall R_k = TP_k / (TP_k + FN_k) and "
  "F1_k = 2 P_k R_k / (P_k + R_k). Macro-F1 is the unweighted mean over classes, so the small neutral, negative and "
  "mixed classes count as much as the large positive class.")
P("**Paired bootstrap.** Given predictions of systems A and B on the same n test items, draw 1,000 (v1 experiments) or "
  "2,000 (v2 comparisons) resamples of n items with replacement, compute Δ = F1(B) − F1(A) on each, and report the "
  "2.5th and 97.5th percentiles as the 95% confidence interval. A difference counts as significant only when the "
  "interval excludes zero.")
H3("3.1.7 Algorithms in pseudo-code")
OLD_TABLE(7, None)
d.add_paragraph()
OLD_TABLE(8, None)
d.add_paragraph()

H2("3.2 Design Decisions")
TABLE("Main design decisions", ["Decision", "Alternative considered", "Why I chose it"], [
    ["Classical ML (TF-IDF + linear models and Naive Bayes)", "Transformers (IndicBERT, MuRIL, XLM-R)",
     "Exact explanations, full reproducibility, runs on a laptop CPU, and lets each component's effect be measured"],
    ["Character n-grams for LID", "Dictionary lookup", "Handles unseen spellings; no dictionary can cover Romanized variation"],
    ["Sentence-context word decoding", "Tagging each word on its own", "Many short Romanized words are shared between languages; the sentence decides"],
    ["Complement Naive Bayes for LID v2.0", "Logistic Regression or Linear SVM", "Best validation score of 15 combinations, especially on short text; trains in about 1 s"],
    ["Answer “uncertain” below a threshold", "Always force a label", "A wrong confident answer is worse than an honest “not sure”"],
    ["Sentiment v2 opt-in; v1 stays default", "Replace v1", "v1 behaviour and API stay exactly the same; v2 can be judged side by side"],
    ["Macro-F1 + bootstrap CIs", "Accuracy only", "Classes are imbalanced, and small differences need significance tests"],
    ["Self-hosted demo + free tunnel", "Paid cloud hosting", "The full lab needs about 1.3–2 GB RAM; free hosts offer 512 MB or need a card"],
], [1.8, 1.6, 2.6])

# ================================================================== CHAPTER 4
H1("Chapter 4: Implementation")
H2("4.1 Datasets")
P("I downloaded every dataset, checked its licence and inspected its files; all counts below are computed from the files.")
B("**DravidianCodeMix-2020** (Chakravarthi et al., 2022; CC BY 4.0): YouTube comments on movie trailers with official "
  "train, dev and test splits. For v1: Positive → positive, Negative → negative, unknownstate → neutral; Mixedfeelings "
  "and not-<language> rows are left out. For v2, Mixedfeelings becomes the fourth class, mixed.")
B("**Dakshina v1.0** (Roark et al., 2020; CC BY-SA 4.0): romanization lexicons and 10,000 human-romanized Wikipedia "
  "sentences for each of twelve South Asian languages. Used for LID, the native-script refiner and transliteration.")
B("**Aksharantar** (Madhani et al., 2023; CC BY for manually collected data, CC0 for mined data): word lists used as "
  "extra word-level training data for LID v2.0 and as a second transliteration test.")
B("**Tatoeba** (CC BY 2.0 FR): English sentences for the English class.")
B("**IndicSentiment** (Doddapaneni et al., 2023; CC0): native-script product reviews, used only to evaluate sentiment "
  "out of domain, never for training.")
B("**Kannada evaluation candidate:** 357 Kannada sentences with draft four-class labels, built for this project to test "
  "factual and formal Kannada. It is provisional: a second annotator has not yet labelled it, so it is not frozen and "
  "its results are reported as provisional.")
P("Exact duplicates within a split were removed (all copies if their labels disagreed), and dev or test items whose "
  "text occurs in train were removed to prevent leakage (Table 4.1).")
OLD_TABLE(10, "DravidianCodeMix sentiment data before and after cleaning (three-class task)")

H2("4.2 Implementation")
H3("4.2.1 Backend")
TABLE("Main backend modules (backend/nlp_lab)", ["Module", "Responsibility"], [
    ["script.py, normalize.py", "Unicode script profiling, tokenisation, basic and language-aware normalisation"],
    ["lid.py", "LID v1.1: 13-class sentence and word models, sentence-context decoder"],
    ["lid_v2.py", "LID v2.0: 6-label calibrated sentence model with abstention, token tagging"],
    ["native_refine.py", "Research refiner for Hindi/Marathi and Urdu/Sindhi in native script"],
    ["codemix.py", "CMI, M-index, I-index, switch points, language spans and transitions"],
    ["transliterate.py", "Noisy-channel transliteration for Kannada, Tamil, Malayalam and Telugu"],
    ["sentiment.py, sentiment_v2.py", "Sentiment v1 and v2 models, calibration, abstention, exact explanations, cue evidence"],
    ["textmine.py", "Keywords, topics, similarity and extractive summaries"],
    ["registry.py, service.py, routes.py", "Model registry, model loading and the REST endpoints under /api/nlp"],
], [2.1, 3.9])
H3("4.2.2 Frontend")
P("The React and TypeScript frontend opens on a landing page (Figure 4.1) that explains what ECHO does and leads into "
  "the lab. The lab has a sidebar with sixteen pages in four groups: Overview (Research Dashboard, Pipeline "
  "Workbench), Language Intelligence (Language Detector, Romanized Language Lab, Code-Mixing Analyzer, Transliteration "
  "Studio), Text Analysis (Sentiment Analysis, Keyword Extraction, Topic Modeling, Text Similarity, Text Summarization) "
  "and Research (Model Registry, Model Benchmarking, Dataset Explorer, Experiment History, Methodology). Pages whose "
  "accuracy has not been measured on real labelled data carry an EXP (experimental) badge.")
FIG(SHOTS / "01_landing.png", "ECHO landing page")
FIG(SHOTS / "02_overview.png", "Research Dashboard: every number is read from the backend's results files")
H3("4.2.3 REST API")
TABLE("Main API endpoints", ["Method and path", "Purpose"], [
    ["GET /api/health", "Service health and which models are loaded"],
    ["POST /api/nlp/language-identification", "Script profile, sentence decision and word tags (version v1 or v2; optional native_refine)"],
    ["POST /api/nlp/code-mixing", "CMI, M-index, I-index, switch points, spans and uncertain words"],
    ["POST /api/nlp/romanized/normalize, /transliterate", "Spelling normalisation and romanized-to-native candidates"],
    ["POST /api/nlp/sentiment, /compare, /analyze", "Sentiment (v1 default, v2 opt-in), LR vs SVM, the full pipeline"],
    ["POST /api/nlp/sentiment/batch", "Up to 100 texts at once, with per-item errors"],
    ["POST /api/nlp/keywords, /topics, /similarity, /summarize", "Text-mining tools"],
    ["GET /api/nlp/models, /models/{id}/features, /registry", "Model list, global feature weights, model registry"],
    ["GET /api/nlp/benchmarks/lid, /datasets, /experiments", "Stored results, dataset samples, experiment history"],
], [2.6, 3.4])
H3("4.2.4 Key code")
P("Listing 1 shows how the code-mixing indices are computed from word tags (backend/nlp_lab/codemix.py), and Listing 2 "
  "the core of the sentence-context word decoding (backend/nlp_lab/lid.py).")
OLD_TABLE(14, None)
d.add_paragraph()
OLD_TABLE(15, None)
d.add_paragraph()

H2("4.3 Experimental Setup")
B("**Sentence LID v1.1:** trained on Dakshina romanized sentences (dev half), DravidianCodeMix Romanized train comments "
  "and Tatoeba English, each (source, language) group capped at 8,000 sentences. Tested on Dakshina romanized test "
  "sentences, DravidianCodeMix Romanized test comments and 3,000 held-out Tatoeba sentences, after removing any test "
  "sentence identical to a training sentence.")
B("**Baseline:** langid.py 1.1.6 used as released; outputs in any of the twelve languages are mapped to the Romanized classes.")
B("**LID v2.0:** trained on clean romanized training sentences, short 1–3-word windows cut from them (so the model "
  "learns short inputs), and attested single words from Dakshina, Aksharantar and Tatoeba. Selection score = the mean "
  "of validation macro-F1 on full sentences and on short windows. Tested once, together with v1.1 and langid.py, on "
  "129,548 held-out sentences (native, mixed-script and romanized), with v1.1's 13 classes mapped to the 6 labels.")
B("**Word tagging:** no public resource has gold word tags for code-mixed Romanized text, so I built synthetic "
  "sentences from held-out Dakshina test sentences, replacing 30% of the words with held-out English words. Half were "
  "used to tune the decoder thresholds and the other half was evaluated once.")
B("**Sentiment v1:** one model per language and per (configuration, classifier) pair, 6 × 2 × 3 = 36 test runs, C "
  "chosen by dev macro-F1, plus a majority-class baseline; routing (RQ4) compared a pooled model with oracle and LID routing.")
B("**Sentiment v2:** for each language and classifier, feature set, cue features and augmentation chosen by dev "
  "four-class macro-F1; temperature and abstention threshold fitted on dev; then tested once on the DravidianCodeMix "
  "test set (four classes, and v1's exact three-class rows for a fair comparison), on IndicSentiment, and for Kannada "
  "on the provisional candidate set. The Kannada DravidianCodeMix test set had been looked at during earlier error "
  "analysis, so its v2 numbers should be read as slightly optimistic.")
B("**Transliteration:** language-model weight chosen on 800 dev words; tested on Dakshina test words whose native forms "
  "never appear in training, and on a 2,000-word Aksharantar sample.")
B("**Metrics:** accuracy and macro-F1, ECE for calibration, coverage and selective accuracy for abstention, top-1, "
  "top-5 and character error rate for transliteration; paired bootstrap 95% intervals; random seed 42 throughout.")
TABLE("System requirements", ["Component", "Requirement used in this project"], [
    ["Operating system", "Windows 11 (any OS with Python 3.11 and Node.js works; the Docker image is Linux)"],
    ["Hardware", "Any CPU; about 1.3 GB RAM with every model loaded and used, up to 2.1 GB at peak. No GPU needed"],
    ["Software", "Python 3.11, Node.js 20, a modern browser; Docker for the deployment image"],
    ["Network", "Not needed: every model runs locally and no external AI service is called"],
], [1.6, 4.4])

H2("4.4 Testing")
P("Testing grew a lot in version 2.0. Table 4.5 lists the automated checks behind the final verification run; all "
  "351 pass. Passing tests show that the software behaves as designed. They are not a measure of model accuracy, which "
  "is reported separately in Chapter 5.")
TABLE("Automated checks in the final verification run", ["Suite", "What it checks", "Result"], [
    ["Backend (pytest)", "Every endpoint, model loading, v1 contract unchanged, exact explanations, calibration, abstention, batch", "104 / 104"],
    ["Annotation review tool", "The tool used to review the Kannada candidate labels (export, validation, edge cases)", "115 / 115"],
    ["Synthetic data checks", "Separation between development drafts and evaluation data", "7 / 7"],
    ["Frontend unit tests (Vitest)", "Transliteration helpers and UI utilities", "7 / 7"],
    ["Browser: Sentiment v2 + v1 default", "Real clicks in headless Chrome on the Sentiment page", "26 / 26"],
    ["Browser: native-script refiner", "Toggle, Hindi/Marathi and Urdu/Sindhi panels, no console errors", "10 / 10"],
    ["Browser: full UI audit", "Every page and tool of the lab", "82 / 82"],
    ["Total", "", "351 / 351"],
], [1.75, 3.35, 0.9])
P("Before releasing 2.0 I also ran a regression audit against the previous release. Replaying 471 recorded API "
  "requests gave identical answers for 469; the other 2 differ only because the status response gained two new fields. "
  "A separate API audit passed 36 of 36 and 27 of 27 checks. A hand-written stress test of 72 tricky inputs is "
  "diagnostic rather than pass/fail: v2.0 gets 62 right (with 9 abstentions) and v1.1 gets 64.")

H2("4.5 Deployment")
P("I wanted my teacher and friends to be able to open ECHO from a link, at zero cost and without any card. So I measured "
  "what the full lab actually needs instead of guessing. The deployment image (deploy/Dockerfile) is 1.55 GB. Running in "
  "Docker, it uses 1,007 MB of memory right after start-up, 1,258 MB once every feature has been used, and 2,064 MB at "
  "peak when several pages load at once. It starts in 13 seconds on one CPU.")
P("Render's free web service offers 512 MB of RAM and 0.1 CPU. Under exactly those limits the container was killed for "
  "running out of memory during start-up, before it could serve a single request; even with enough memory, 0.1 CPU took "
  "152 seconds to start. Hugging Face now requires a paid plan for Docker Spaces, and the hosts with enough memory ask "
  "for a card. Vercel can host the frontend for free, but it still needs a backend with a stable address.")
P("The option that works is to run the same hardened container on my own PC and publish it through a Cloudflare quick "
  "tunnel, which needs no account. The image turns off the interactive API documentation, contains no private or "
  "unverified data, runs as a non-root user and binds only to the local machine. On this container a smoke test passes "
  "35 of 35 checks and all three browser suites pass. The trade-off is that the link changes each time and works only "
  "while my PC is running the script. No paid service is used.")

# ================================================================== CHAPTER 5
H1("Chapter 5: Results")
H2("5.1 Language Identification Results (RQ1)")
OLD_TABLE(18, "Sentence-level LID v1.1 on held-out test data (accuracy)")
FIG(F["lid_vs_langid"], "ECHO LID v1.1 compared with langid.py")
P("Per-class F1 of the v1.1 sentence model is 0.968 (English), 0.937 (Kannada), 0.954 (Tamil), 0.936 (Malayalam), "
  "0.910 (Telugu), 0.906 (Hindi), 0.902 (Marathi), 0.949 (Gujarati), 0.946 (Punjabi), 0.942 (Bengali), 0.906 (Urdu), "
  "0.965 (Sindhi) and 0.970 (Sinhala). Most mistakes are between closely related languages: Tamil→Malayalam (141 "
  "sentences), Hindi→Urdu (134), Hindi→Marathi (133), Sindhi→Urdu (112) and Urdu→Hindi (107). langid.py labelled 9,518 "
  "of the 64,021 Romanized Indic test sentences as English and almost all the rest as unrelated languages. It output an "
  "Indic language only once, and that was wrong. This is not bad luck: the tool simply has no Romanized Indic classes.")
OLD_TABLE(19, "LID v1.1 accuracy by input length")
FIG(F["lid_length"], "LID v1.1 accuracy by input length")
P("Isolated words are the hardest case. On 41,870 held-out words the word model reaches 60.11% accuracy (macro-F1 "
  "0.566), because 13 languages share many short strings: 27,037 training strings are attested in more than one "
  "language. That is exactly why the word tagger asks the sentence for help.")
OLD_TABLE(20, "Word-level LID v1.1 per-class F1 (held-out words, n = 41,870)")
P("For inputs of up to three words, a small fusion of the word and sentence models (α = 0.5, chosen on validation data "
  "only) raised accuracy from 58.26% to 61.71%, a gain of 3.44 points with 95% CI [2.87, 4.04].")
OLD_TABLE(21, "Short-input accuracy by source before and after fusion")
OLD_TABLE(22, "Qualitative probes (unlabelled; reported as produced, not scored)")

H2("5.2 LID v2.0 and Native-Script Refinement (RQ6)")
P("Version 2.0 was tested once, side by side with v1.1 and langid.py, on a larger set of 129,548 held-out sentences "
  "that also includes native-script and mixed-script text. All three are scored on the same six labels. Table 5.6 shows "
  "the slices that matter most.")
TABLE("Sentence LID on the 129,548-sentence test (accuracy on six labels)", ["Test slice", "n", "v1.1", "v2.0", "langid.py"], [
    ["All test sentences", "129,548", "98.27%", "98.16%", "49.07%"],
    ["Native script", "59,333", "100.00%", "100.00%", "97.12%"],
    ["Mixed script", "1,886", "99.68%", "99.68%", "96.45%"],
    ["Romanized, all", "68,329", "96.73%", "96.53%", "6.03%"],
    ["Romanized, formal (Dakshina)", "59,261", "96.80%", "96.61%", "0.00%"],
    ["Romanized, informal comments (DravidianCodeMix)", "4,571", "94.20%", "92.17%", "0.00%"],
    ["English (Tatoeba)", "4,497", "98.42%", "99.91%", "91.55%"],
    ["Romanized, 1–3 words", "6,245", "85.86%", "86.68%", "21.27%"],
    ["Romanized, single word", "908", "69.05%", "65.42%", "1.10%"],
    ["Romanized, 8 words or more", "44,973", "99.63%", "99.48%", "2.55%"],
], [2.55, 0.85, 0.85, 0.85, 0.9])
P("So v2.0 matches v1.1 overall (98.16% against 98.27%), is better on English and on 1–3-word inputs, and is about two "
  "points worse on informal comments. What it adds is honesty about its own confidence. Its probabilities are "
  "calibrated (ECE 0.0087 on romanized text), and it answers “uncertain” for 8.7% of the test sentences; on the "
  "sentences it does answer, accuracy is 98.68%. A single request takes about 11 ms (median) on a CPU.")
P("At word level, on 33,330 synthetic code-mixed words, the v1.1 tagger is right 93.82% of the time and the v2.0 "
  "tagger 85.41%; the CMI computed from v1.1 tags is off by 3.63 points on average, against 8.08 for v2.0. This is why "
  "v1.1 remains the default word tagger even inside the 2.0 pages. These numbers are synthetic and slightly favour v1.1, "
  "whose thresholds were tuned on similar sentences.")
P("**Native-script refinement.** Script alone cannot separate Hindi from Marathi or Urdu from Sindhi. The opt-in "
  "refiner does this with character n-grams: on held-out Dakshina test sentences, used once, it is right 96.7% of the "
  "time for Hindi vs Marathi (n = 9,777) and 99.5% for Urdu vs Sindhi (n = 9,683). Very short inputs are harder (87.1% "
  "and 94.0%); with abstention it answers 72% and 98% of them at 95.6% and 94.7% accuracy. The stricter threshold for "
  "short inputs was added after the first test readout, which I disclose in the results file. Because it is trained on "
  "Dakshina (CC BY-SA 4.0) it is research-only.")
FIG(SHOTS / "03_language_detector_native_refine.png", "Language Detector with the opt-in native-script refinement (Marathi sentence)")

H2("5.3 Code-Mixing Analysis")
P("Figure 5.4 shows the real output of the Code-Mixing Analyzer for its default sample, “nan office ge hogbeku today, "
  "traffic thumba jaasti ide”. Nine words carry a language (Kannada 5, English 4) and the comma is "
  "language-independent. That gives CMI = 100 × (1 − 5/9) = 44.44, M-index = 0.976 (an almost even mix) and "
  "I-index = 4/8 = 0.500 (the language changes at half of the word boundaries).")
FIG(F["cm_metrics"], "Code-Mixing Analyzer metrics with the formulas used by ECHO (real output)", width=6.0)
P("This example also shows why the uncertain flag matters. “thumba” is a Kannada word meaning “very”, but the tagger "
  "chose English with low confidence (0.598), so it is flagged as uncertain. If it had been tagged Kannada, CMI would be "
  "33.33 and the M-index 0.800; the I-index would stay 0.500. The indices describe the text as the tagger labelled it; "
  "they are not proof of accuracy.")
P("Figure 5.5 walks through a second sentence, “Naanu office ge hogbeku but meeting ide” (I have to go to the office, "
  "but there is a meeting). The sentence model says Kannada with calibrated probability 0.988. On its own, the word model "
  "thinks “Naanu” looks most like Malayalam, but because the sentence is Kannada and English, the decoder labels it "
  "Kannada. Seven language words (Kannada 4, English 3) and four switches give CMI 42.86, M-index 0.960 and I-index 0.667.")
FIG(F["cm_worked"], "Worked example: from word labels to the three indices (real output, default v1.1 tagger)", width=6.0)
P("On the cleaned DravidianCodeMix data, using LID-estimated tags, 65.4% of Kannada, 77.9% of Tamil and 65.4% of "
  "Malayalam comments are code-mixed, with mean CMI of 21.21, 25.33 and 18.23 (Table 4.1).")

H2("5.4 Transliteration Results")
TABLE("Transliteration on held-out Dakshina test words (native forms never seen in training)",
      ["Language", "Test words", "Top-1", "Top-5", "Character error rate"], [
    ["Kannada", "5,013", "52.8%", "75.4%", "0.140"],
    ["Tamil", "6,833", "49.6%", "69.2%", "0.178"],
    ["Malayalam", "5,561", "38.2%", "61.1%", "0.216"],
    ["Telugu", "5,726", "52.8%", "77.6%", "0.138"],
], [1.4, 1.1, 1.0, 1.0, 1.5])
P("Because the test words never occur in training, the attested lexicon cannot help, so these numbers measure the "
  "channel and language model alone. A word counts as correct if the candidate matches any attested native spelling. On "
  "a 2,000-word Aksharantar sample the top-1 scores are similar (52.0% Kannada, 45.3% Tamil, 36.8% Malayalam). In "
  "practice the right word is usually among the top five suggestions, which is why the Transliteration Studio shows "
  "several candidates per word.")
FIG(SHOTS / "05_transliteration.png", "Transliteration Studio with its held-out evaluation")

H2("5.5 Sentiment Results v1 (RQ2 and RQ3)")
OLD_TABLE(23, "Test macro-F1 for each configuration (best per language in bold)")
FIG(F["sent_configs"], "Sentiment macro-F1 by feature configuration and classifier")
OLD_TABLE(24, "Per-class F1 (word+char, Logistic Regression)")
OLD_TABLE(25, "Deployed v1 sentiment models (selected by dev macro-F1) and their test macro-F1")
P("Selection on development data does not always pick the configuration that is best on test (compare Table 5.8), "
  "which is expected when the differences are this small.")
OLD_TABLE(26, "Paired bootstrap differences in test macro-F1 with 95% CIs († = interval excludes 0)")
P("Both Malayalam intervals marked † under +lang and +norm+lang with Linear SVM are negative: adding those features "
  "slightly lowered the score.")

H2("5.6 Sentiment v2: Four Classes, Calibration and Abstention (RQ7)")
P("Sentiment v2 adds the mixed class, calibrated confidence and abstention. Table 5.12 shows the six selected models "
  "on the four-class DravidianCodeMix test set.")
TABLE("Sentiment v2 models on the four-class test set", ["Model", "Features (dev-selected)", "Macro-F1 [95% CI]", "ECE", "Answered", "Accuracy when answered"], [
    ["Kannada LR", "word+char+norm+lang, cues, augmented", "0.584 [0.539, 0.625]", "0.047", "75.4%", "75.4%"],
    ["Kannada SVM", "word+char+lang, augmented", "0.565 [0.520, 0.615]", "0.040", "84.4%", "74.6%"],
    ["Tamil LR", "word+char+norm+lang", "0.490 [0.473, 0.507]", "0.023", "53.0%", "74.2%"],
    ["Tamil SVM", "word+char+norm, augmented", "0.503 [0.484, 0.520]", "0.018", "64.3%", "76.0%"],
    ["Malayalam LR", "word+char+norm+lang, augmented", "0.685 [0.658, 0.711]", "0.023", "99.9%", "74.3%"],
    ["Malayalam SVM", "word+char+norm+lang", "0.686 [0.657, 0.716]", "0.036", "100%", "75.0%"],
], [1.05, 1.75, 1.2, 0.5, 0.7, 0.8])
P("Four-class scores are naturally lower than three-class ones, because mixed is the hardest class. The fair question "
  "is whether v2 loses anything on the three classes v1 knows. Table 5.13 compares v1 and v2 on exactly the same test "
  "rows, scoring v2 only on positive, neutral and negative.")
TABLE("v1 vs v2 on the same three-class test rows (macro-F1; † = interval excludes 0)", ["Model", "v1", "v2", "Difference [95% CI]"], [
    ["Kannada LR", "0.680", "0.710", "+0.030 [−0.001, 0.060]"],
    ["Kannada SVM", "0.693", "0.692", "−0.000 [−0.021, 0.021]"],
    ["Tamil LR", "0.615", "0.615", "+0.000 [−0.007, 0.008]"],
    ["Tamil SVM", "0.615", "0.630", "+0.015 [0.003, 0.026] †"],
    ["Malayalam LR", "0.772", "0.764", "−0.008 [−0.019, 0.004]"],
    ["Malayalam SVM", "0.758", "0.769", "+0.012 [0.003, 0.020] †"],
], [1.4, 0.9, 0.9, 2.2])
FIG(F["v1v2_chart"], "Macro-F1 of v1 and v2 (LR, three-class readout) on the same test rows; Kannada gold* = the provisional 357-sentence candidate set", width=4.6)
P("No language gets significantly worse, and two models get significantly better. Out of domain, on 998 "
  "IndicSentiment reviews per language (polarity only), v2 improves Kannada LR (0.517 → 0.572, CI [0.026, 0.087]), "
  "Kannada SVM (0.356 → 0.415) and Tamil SVM (0.397 → 0.539); the other three changes are not significant.")
P("On the provisional Kannada candidate set the picture is sobering. Strict three-class macro-F1 is only 0.356 for v2 "
  "LR and 0.295 for v2 SVM (up from 0.231 for v1 SVM, CI [0.023, 0.108]). The main reason is factual and formal "
  "Kannada: of 73 plain factual sentences that should be neutral, v2 LR reads 94.5% and v2 SVM 98.6% as positive or "
  "negative. The models learned sentiment from YouTube comments, where almost nothing is neutral and factual.")
P("I tried one fix that looked obvious: adding Kannada Wikipedia sentences as extra neutral examples. It did make "
  "factual sentences neutral, but it also taught the model that “formal means neutral”, so formal opinions lost their "
  "sentiment. I rejected that model and kept the result as a documented negative finding.")
FIG(SHOTS / "06_sentiment_v2.png", "Sentiment v2: four classes, calibrated confidence and the evidence for a contrast sentence")
FIG(SHOTS / "07_sentiment_v2_evaluation.png", "Sentiment v2 evaluation tab: v1 and v2 on the same rows")

H2("5.7 Analysis of Results")
P("**RQ1 (LID).** For sentences, yes: about 94% over 13 languages with v1.1, against 4.33% for langid.py. Accuracy "
  "depends strongly on length: 58.26% for one to three words on the original test (61.71% with fusion), against "
  "98.75% for 8–15 words.")
P("**RQ2 (character features).** For Malayalam, character n-grams help significantly with both classifiers. For Kannada "
  "the estimates favour them (+1.1 to +3.2 points) but the 561-comment test set is too small to be sure. Tamil shows "
  "no effect.")
P("**RQ3 (language-aware components).** Normalisation alone, LID features alone and both together never give a "
  "significant gain, and two small Malayalam changes with Linear SVM are significantly negative. The answer is no.")
P("**Classifiers.** Linear SVM beats Logistic Regression significantly only for Tamil (+1.3 points).")
OLD_TABLE(27, "Test macro-F1 by script type (word+char, LR; n in parentheses)")
FIG(F["sent_script"], "Sentiment macro-F1 by script type (RQ5)")
OLD_TABLE(28, "Test macro-F1 by LID-estimated code-mixing status (word+char, LR)")
P("**RQ5 (script).** Native-script Kannada comments are much harder (0.458), because they are only 17.5% of the "
  "Kannada data. Malayalam, which has plenty of native and mixed-script data, does as well or better on them. There is "
  "no consistent penalty for code-mixed comments (Kannada 0.677 vs 0.686 monolingual; Tamil 0.611 vs 0.596; Malayalam "
  "0.772 vs 0.743).")
OLD_TABLE(29, "Pooled vs routed models, macro-F1 on the combined test set (n = 5,735)")
FIG(F["sent_routing"], "Pooled model vs language routing (RQ4)")
P("**RQ4 (routing).** LID picked the source language for 95.85% of comments, yet LID routing is not significantly "
  "different from a single pooled model (LR −0.005 [−0.014, 0.004]; SVM −0.002 [−0.010, 0.008]). Oracle routing shows "
  "a small but significant cost of LID errors (+0.003 for both classifiers).")
P("**RQ6 (calibrated LID).** Yes. v2.0 matches v1.1 overall within 0.11 points, is better on short inputs and English, "
  "and in exchange for answering “uncertain” on 8.7% of sentences it is right 98.68% of the time when it does answer.")
P("**RQ7 (four-class sentiment).** In domain, yes: no language loses three-class quality, and the calibration error "
  "stays at or below 0.05 for every model. But four classes do not fix the factual-Kannada problem, which needs "
  "verified native-script neutral data rather than a new model.")
H3("5.7.1 Failure case: “Yeno hengidiyaa”")
P("This informal Kannada greeting is misclassified by v1.1 as Romanized Gujarati (0.654), with Kannada at 0.134. "
  "Neither hengidiyaa nor the standard spelling hegiddiya occurs in any training source, and Kannada has fewer informal "
  "training comments than Tamil (3,575 vs 8,000). The longer “Yeno maga hegiddiya” is correctly identified as Kannada "
  "(0.934). I did not hard-code the example; it is a documented data limitation.")
H3("5.7.2 Words shared between languages")
P("The earlier decoder let each word choose only between English and one Indic language, so a shared word the model "
  "barely knew in the sentence's language, such as “nan” in a Kannada sentence, ended up as English. The "
  "sentence-context decoder keeps such words in the sentence's language and can also notice a second Indic language. "
  "In “nan hogbeku aadre neenga enna panringa”, which mixes Kannada and Tamil, “hogbeku” and “aadre” are tagged Kannada "
  "and “nan” and “panringa” Tamil. On held-out synthetic sentences mixing two Indic languages, word accuracy rose from "
  "58.17% to 66.20%.")
OLD_TABLE(30, "Word tagging on synthetic code-mixed sentences (held-out half)")

H2("5.8 Comparison with Existing Methods")
P("**Language identification:** ECHO v1.1 93.76% vs langid.py 4.33% overall, and 93.44% / 94.33% vs 0.00% on the "
  "Romanized Indic sources. On the larger 2.0 test, v2.0 98.16% vs langid.py 49.07% (6.03% on romanized text). Both "
  "tools are used as released, and the comparison shows that a conventional identifier cannot be the first stage of a "
  "pipeline for this data.")
P("**Sentiment:** every model is far above the majority-class baseline (0.209–0.270 macro-F1). The numbers are not "
  "directly comparable with published five-class results on DravidianCodeMix (Chakravarthi et al., 2022; Chakravarthi "
  "et al., 2020c), because v1 uses three classes and v2 four, after de-duplication and leakage removal.")
P("**Explainability and confidence:** unlike black-box models, every ECHO prediction is decomposed exactly into "
  "per-word contributions that add up to the model score, and the 2.0 models also say how sure they are and when they "
  "would rather not answer.")

H2("5.9 Application Screens")
FIG(SHOTS / "09_registry.png", "Model Registry: every model with its version, algorithm, data and headline result")
FIG(SHOTS / "08_benchmarks.png", "Model Benchmarking: v1.1, v2.0 and langid.py on the same test slices")
FIG(ROOT / "deliverables" / "screenshots" / "v2_compare.png", "Logistic Regression and Linear SVM side by side (Sentiment v2)", width=4.6)

# ================================================================== CHAPTER 6
H1("Chapter 6: Inferences")
H2("6.1 Key Findings")
B("**Script-independent LID is necessary, and easy once the sentence is long enough.** Character n-gram models reach "
  "at least 93.9% for inputs of four or more words across 13 languages, where langid.py fails completely.")
B("**Short inputs remain hard.** One to three words are right 58–62% of the time on the original test and about 86% on "
  "the cleaner 2.0 test; single words only 65–69%. The sentence helps with shared words: on synthetic sentences mixing "
  "two Indic languages, word accuracy rises from 58.17% to 66.20%.")
B("**Confidence can be made honest cheaply.** With one temperature per model, the calibration error stays at 0.05 or below, "
  "and letting the model say “uncertain” costs little coverage for a clear gain in reliability.")
B("**Character features help where spelling varies most.** Malayalam gains significantly; a plausible (untested) "
  "reason is its long agglutinative words and many Romanized spellings.")
B("**Explicit language awareness adds little on top of character n-grams** for these classical models.")
B("**Routing to language-specific models is not better than one pooled model** on these corpora, but it costs "
  "little and enables per-language explanations.")
B("**Training data, not the model, limits factual Kannada.** A four-class model with calibration still reads plain "
  "facts as opinions, because the training comments contain almost no factual neutral text.")
H2("6.2 Fulfillment of Objectives")
TABLE("Fulfillment of objectives", ["Objective", "Status", "Evidence"], [
    ["O1 Script-independent LID", "Achieved", "93.76% over 13 languages vs 4.33% for langid.py (Table 5.1); v2.0 98.16% on 129,548 sentences (Table 5.6)"],
    ["O2 Measure code-mixing", "Achieved, with limits", "CMI, M-index, I-index and switch points (Section 5.3); word accuracy measured on synthetic text only"],
    ["O3 Evaluate sentiment features", "Achieved", "36 test runs with bootstrap CIs (Tables 5.8–5.11)"],
    ["O4 Exact explanations", "Achieved", "Contributions add up to the model score; checked by automated tests"],
    ["O5 Trustworthy confidence, four classes", "Achieved as research", "ECE ≤ 0.05, abstention, mixed class (Tables 5.12, 5.13); factual Kannada unsolved; v2 is opt-in"],
    ["O6 Usable, tested lab", "Achieved", "16-page lab, 351/351 automated checks, regression audit; free public demo prepared (Section 4.5)"],
], [1.6, 1.2, 3.2])
H2("6.3 Answers to the Research Questions")
TABLE("Answers to the research questions", ["RQ", "Answer", "Evidence"], [
    ["RQ1", "Yes for sentences (≈ 94% over 13 languages vs 4.33%); 1–3 words remain hard (58–62%)", "Tables 5.1, 5.2"],
    ["RQ2", "Only for Malayalam (+3.1 to +4.8, significant); not significant for Kannada or Tamil", "Tables 5.8, 5.11"],
    ["RQ3", "No significant gain for any language or classifier", "Table 5.11"],
    ["RQ4", "No: LID routing ≈ pooled model; LID picks the right language 95.85% of the time", "Table 5.16"],
    ["RQ5", "Native-script Kannada is hardest (0.458); no consistent penalty for code-mixed comments", "Tables 5.14, 5.15"],
    ["RQ6", "Yes: v2.0 within 0.11 points of v1.1 overall, better on short inputs, 98.68% when it answers", "Table 5.6"],
    ["RQ7", "Yes in domain: no language loses, two gain significantly; factual Kannada still fails", "Tables 5.12, 5.13"],
], [0.6, 4.1, 1.3])
H2("6.4 Lessons Learned")
B("Clean the data before trusting any number: duplicates and train–test leaks would have inflated the scores.")
B("Report confidence intervals: several differences that looked meaningful were not significant.")
B("Make runs deterministic: an unsorted Python set changed results between runs until I fixed it.")
B("Write failures down instead of hiding them, from “Yeno hengidiyaa” to the factual-Kannada problem and the rejected "
  "Wikipedia fix.")
B("Measure before you deploy: the free hosting plan looked fine on paper, and the measurement showed it could not even start.")

# ================================================================== CHAPTER 7
H1("Chapter 7: Impression Report")
H2("7.1 Personal Learning Experience")
P("The biggest lesson of this project is that careful data handling matters as much as the choice of model. "
  "De-duplication and leakage removal changed the size of the test sets, and I had to hunt down a subtle source of "
  "non-determinism (the iteration order of Python sets) before the results could be reproduced exactly.")
P("Version 2.0 taught me a second lesson: a model that knows when it is unsure is more useful than a slightly more "
  "accurate one that is always confident. Calibrating the models, adding abstention and then checking them on data "
  "they had never seen, such as factual Kannada, changed how I read every accuracy number. Reporting the negative "
  "results honestly turned out to be as informative as reporting the positive ones.")
H2("7.2 Skill Enhancement")
B("Text classification with TF-IDF, Logistic Regression, Linear SVM and Complement Naive Bayes in scikit-learn.")
B("Calibration and selective prediction: temperature scaling, ECE, abstention thresholds, coverage.")
B("Experimental design: train/dev/test discipline, ablations, paired bootstrap confidence intervals, reproducibility checks.")
B("Working with multilingual Unicode text, scripts, Romanized spelling variation and transliteration.")
B("Full-stack development with FastAPI, React and TypeScript, browser automation for testing, and Docker for deployment.")
H2("7.3 Industry / Academic Relevance")
P("Code-mixed Romanized text is the everyday norm on Indian social media, messaging and customer-support channels, so "
  "language identification and sentiment analysis that work on it are directly useful for moderation, analytics and "
  "multilingual assistants. Calibrated confidence matters in those settings, because a system that flags its own "
  "uncertainty can hand hard cases to a person. Academically, the project contributes controlled ablations with "
  "significance tests, an honest account of what classical models can and cannot do here, and a clear need for "
  "verified native-script and word-level gold data.")

# ================================================================== CHAPTER 8
H1("Chapter 8: Conclusion & Future Work")
P("I built and evaluated a fully classical, reproducible pipeline for Romanized and code-mixed text and delivered it as "
  "a working research lab. Script-independent LID with character n-grams separates English from twelve Romanized South "
  "Asian languages with about 94% sentence accuracy, where an off-the-shelf identifier fails completely, and the "
  "calibrated v2.0 model keeps that accuracy while saying when it is unsure. Words shared between languages are settled "
  "by the sentence around them, so a word such as “nan” follows the language of its sentence. Character features "
  "significantly improve Malayalam sentiment, while explicit language-aware normalisation and code-mixing features do "
  "not. Sentiment v2 adds a mixed class, calibrated confidence and abstention without losing quality, but it also made "
  "the biggest remaining gap very clear: factual Kannada needs better data, not a cleverer model.")
H2("8.1 Limitations")
B("All sentiment training data are YouTube movie-trailer comments; results may not transfer to other domains, and "
  "factual or formal Kannada is still read as positive or negative.")
B("The Kannada test set is small (561 comments; 116 in native script), so confidence intervals are wide, and the "
  "Kannada candidate set is provisional until a second annotator has labelled it.")
B("Word-level LID is evaluated on isolated held-out words and on synthetic sentences. No gold word-level annotation of "
  "code-mixed Romanized text exists, so the code-mixing indices inherit word-tagging errors, and word confidence is a "
  "heuristic score rather than a calibrated probability.")
B("Very short inputs remain hard (single words 65–69%), and short informal Telugu, Tamil or Malayalam can be "
  "confidently wrong.")
B("Native script alone cannot separate Hindi from Marathi or Urdu from Sindhi; the refiner that does is research-only "
  "because of its training data's licence.")
B("Sentiment covers only Kannada, Tamil and Malayalam; the other languages have LID only.")
B("The free public demo depends on my PC being on; the full lab does not fit any free, no-card cloud host I checked.")
H2("8.2 Future Work")
B("Finish the second annotation of the Kannada candidate set, freeze it, and collect verified native-script neutral sentences.")
B("Annotate word-level Romanized Kannada–English data following the protocol in Appendix 1.")
B("Add licensed informal data for all twelve languages, especially Telugu and short informal text, and add sentiment "
  "for Telugu and other languages.")
B("Compare against transformer models (IndicBERT, MuRIL) within a CPU budget, as a separate and clearly labelled study.")
B("Add emotion, named-entity and part-of-speech modules once labelled data exists.")
B("Find a permanent free or institutional host with about 2 GB of memory.")

# ================================================================== REFERENCES
H1("REFERENCES", appendix=True)
REFS = [
    "Bali, K., Sharma, J., Choudhury, M., & Vyas, Y. (2014). “I am borrowing ya mixing?” An analysis of English-Hindi code mixing in Facebook. In Proceedings of the First Workshop on Computational Approaches to Code Switching (pp. 116–126). Association for Computational Linguistics. https://doi.org/10.3115/v1/W14-3914",
    "Barnett, R., Codó, E., Eppler, E., Forcadell, M., Gardner-Chloros, P., van Hout, R., Moyer, M., Torras, M. C., Turell, M. T., Sebba, M., Starren, M., & Wensing, S. (2000). The LIDES coding manual. International Journal of Bilingualism, 4(2), 131–132. https://doi.org/10.1177/13670069000040020101",
    "Berg-Kirkpatrick, T., Burkett, D., & Klein, D. (2012). An empirical investigation of statistical significance in NLP. In Proceedings of the 2012 Joint Conference on Empirical Methods in Natural Language Processing and Computational Natural Language Learning (pp. 995–1005). Association for Computational Linguistics.",
    "Blei, D. M., Ng, A. Y., & Jordan, M. I. (2003). Latent Dirichlet allocation. Journal of Machine Learning Research, 3, 993–1022.",
    "Campos, R., Mangaravite, V., Pasquali, A., Jorge, A., Nunes, C., & Jatowt, A. (2020). YAKE! Keyword extraction from single documents using multiple local features. Information Sciences, 509, 257–289.",
    "Chakravarthi, B. R., Jose, N., Suryawanshi, S., Sherly, E., & McCrae, J. P. (2020a). A sentiment analysis dataset for code-mixed Malayalam-English. In Proceedings of the 1st Joint Workshop on Spoken Language Technologies for Under-resourced Languages (SLTU) and Collaboration and Computing for Under-Resourced Languages (CCURL) (pp. 177–184). European Language Resources Association.",
    "Chakravarthi, B. R., Muralidaran, V., Priyadharshini, R., & McCrae, J. P. (2020b). Corpus creation for sentiment analysis in code-mixed Tamil-English text. In Proceedings of the 1st Joint Workshop on Spoken Language Technologies for Under-resourced Languages (SLTU) and Collaboration and Computing for Under-Resourced Languages (CCURL) (pp. 202–210). European Language Resources Association.",
    "Chakravarthi, B. R., Priyadharshini, R., Muralidaran, V., Suryawanshi, S., Jose, N., Sherly, E., & McCrae, J. P. (2020c). Overview of the track on sentiment analysis for Dravidian languages in code-mixed text. In Forum for Information Retrieval Evaluation (FIRE 2020) (pp. 21–24). ACM. https://doi.org/10.1145/3441501.3441515",
    "Chakravarthi, B. R., Priyadharshini, R., Jose, N., Kumar M, A., Mandl, T., Kumaresan, P. K., Ponnusamy, R., R L, H., McCrae, J. P., & Sherly, E. (2021). Findings of the shared task on offensive language identification in Tamil, Malayalam, and Kannada. In Proceedings of the First Workshop on Speech and Language Technologies for Dravidian Languages (pp. 133–145). Association for Computational Linguistics.",
    "Chakravarthi, B. R., Priyadharshini, R., Muralidaran, V., Jose, N., Suryawanshi, S., Sherly, E., & McCrae, J. P. (2022). DravidianCodeMix: Sentiment analysis and offensive language identification dataset for Dravidian languages in code-mixed text. Language Resources and Evaluation, 56(3), 765–806. https://doi.org/10.1007/s10579-022-09583-7",
    "Das, A., & Gambäck, B. (2014). Identifying languages at the word level in code-mixed Indian social media text. In Proceedings of the 11th International Conference on Natural Language Processing (pp. 378–387). NLP Association of India.",
    "Doddapaneni, S., Aralikatte, R., Ramesh, G., Goyal, S., Khapra, M. M., Kunchukuttan, A., & Kumar, P. (2023). Towards leaving no Indic language behind: Building monolingual corpora, benchmark and models for Indic languages. In Proceedings of the 61st Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers) (pp. 12402–12426). Association for Computational Linguistics.",
    "Fan, R.-E., Chang, K.-W., Hsieh, C.-J., Wang, X.-R., & Lin, C.-J. (2008). LIBLINEAR: A library for large linear classification. Journal of Machine Learning Research, 9, 1871–1874.",
    "Geifman, Y., & El-Yaniv, R. (2017). Selective classification for deep neural networks. In Advances in Neural Information Processing Systems 30 (pp. 4878–4887).",
    "Guo, C., Pleiss, G., Sun, Y., & Weinberger, K. Q. (2017). On calibration of modern neural networks. In Proceedings of the 34th International Conference on Machine Learning (pp. 1321–1330). PMLR.",
    "Guzmán, G., Ricard, J., Serigos, J., Bullock, B. E., & Toribio, A. J. (2017). Metrics for modeling code-switching across corpora. In Proceedings of Interspeech 2017 (pp. 67–71). https://doi.org/10.21437/Interspeech.2017-1429",
    "Hande, A., Priyadharshini, R., & Chakravarthi, B. R. (2020). KanCMD: Kannada CodeMixed dataset for sentiment analysis and offensive language detection. In Proceedings of the Third Workshop on Computational Modeling of People’s Opinions, Personality, and Emotion’s in Social Media (pp. 54–63). Association for Computational Linguistics.",
    "Joshi, A., Prabhu, A., Shrivastava, M., & Varma, V. (2016). Towards sub-word level compositions for sentiment analysis of Hindi-English code mixed text. In Proceedings of COLING 2016, the 26th International Conference on Computational Linguistics: Technical Papers (pp. 2482–2491).",
    "King, B., & Abney, S. (2013). Labeling the languages of words in mixed-language documents using weakly supervised methods. In Proceedings of the 2013 Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies (pp. 1110–1119). Association for Computational Linguistics.",
    "Koehn, P. (2004). Statistical significance tests for machine translation evaluation. In Proceedings of the 2004 Conference on Empirical Methods in Natural Language Processing (pp. 388–395). Association for Computational Linguistics.",
    "Lee, D. D., & Seung, H. S. (1999). Learning the parts of objects by non-negative matrix factorization. Nature, 401, 788–791.",
    "Lui, M., & Baldwin, T. (2012). langid.py: An off-the-shelf language identification tool. In Proceedings of the ACL 2012 System Demonstrations (pp. 25–30). Association for Computational Linguistics.",
    "Madhani, Y., Parthan, S., Bedekar, P., NC, G., Khapra, R., Kunchukuttan, A., Kumar, P., & Khapra, M. M. (2023). Aksharantar: Open Indic-language transliteration datasets and models for the next billion users. In Findings of the Association for Computational Linguistics: EMNLP 2023. Association for Computational Linguistics.",
    "Mihalcea, R., & Tarau, P. (2004). TextRank: Bringing order into text. In Proceedings of the 2004 Conference on Empirical Methods in Natural Language Processing (pp. 404–411). Association for Computational Linguistics.",
    "Patwa, P., Aguilar, G., Kar, S., Pandey, S., PYKL, S., Gambäck, B., Chakraborty, T., Solorio, T., & Das, A. (2020). SemEval-2020 Task 9: Overview of sentiment analysis of code-mixed tweets. In Proceedings of the Fourteenth Workshop on Semantic Evaluation (pp. 774–790). International Committee for Computational Linguistics. https://doi.org/10.18653/v1/2020.semeval-1.100",
    "Pedregosa, F., Varoquaux, G., Gramfort, A., Michel, V., Thirion, B., Grisel, O., Blondel, M., Prettenhofer, P., Weiss, R., Dubourg, V., Vanderplas, J., Passos, A., Cournapeau, D., Brucher, M., Perrot, M., & Duchesnay, É. (2011). Scikit-learn: Machine learning in Python. Journal of Machine Learning Research, 12, 2825–2830.",
    "Rennie, J. D. M., Shih, L., Teevan, J., & Karger, D. R. (2003). Tackling the poor assumptions of naive Bayes text classifiers. In Proceedings of the 20th International Conference on Machine Learning (pp. 616–623).",
    "Roark, B., Wolf-Sonkin, L., Kirov, C., Mielke, S. J., Johny, C., Demirsahin, I., & Hall, K. (2020). Processing South Asian languages written in the Latin script: The Dakshina dataset. In Proceedings of the 12th Language Resources and Evaluation Conference (pp. 2413–2423). European Language Resources Association.",
    "Solorio, T., Blair, E., Maharjan, S., Bethard, S., Diab, M., Ghoneim, M., Hawwari, A., AlGhamdi, F., Hirschberg, J., Chang, A., & Fung, P. (2014). Overview for the first shared task on language identification in code-switched data. In Proceedings of the First Workshop on Computational Approaches to Code Switching (pp. 62–72). Association for Computational Linguistics. https://doi.org/10.3115/v1/W14-3907",
    "Tatoeba. (n.d.). Tatoeba: Collection of sentences and translations [Data set]. Retrieved November 1, 2026, from https://tatoeba.org",
    "Wang, S., & Manning, C. (2012). Baselines and bigrams: Simple, good sentiment and topic classification. In Proceedings of the 50th Annual Meeting of the Association for Computational Linguistics (Volume 2: Short Papers) (pp. 90–94). Association for Computational Linguistics.",
    "Witten, I. H., & Bell, T. C. (1991). The zero-frequency problem: Estimating the probabilities of novel events in adaptive text compression. IEEE Transactions on Information Theory, 37(4), 1085–1094.",
]
for ref in REFS:
    p = P(ref, jc="left")
    p.paragraph_format.left_indent = Inches(0.4)
    p.paragraph_format.first_line_indent = Inches(-0.4)
    p.paragraph_format.space_after = Pt(6)

# ================================================================== APPENDIX
H1("Appendix", appendix=True)
CH_LETTER["appendix"] = "A"
H2("Appendix 1: Proposed Word-Level Annotation Protocol")
P("This protocol is proposed; it has not been carried out yet.")
B("**Sample:** 1,000 Romanized or mixed-script comments, stratified by sentiment label, from the DravidianCodeMix "
  "Kannada test split, so annotated data never overlaps training data.")
B("**Tag set:** en, kn, ta, ml, hi, ne (named entity), univ (numbers, emoji, punctuation, laughter), mixed (a switch "
  "inside a word, e.g. office-ge), other.")
B("**Guidelines:** tag by the language of origin as used in the sentence; bare loanwords (college) are en, loanwords "
  "with Kannada endings (college-ge) are mixed; tag each token on its own merits, not by the sentence's main language.")
B("**Annotators:** two native Kannada speakers fluent in English annotate independently; Cohen's κ is reported per tag "
  "and a third person adjudicates.")
B("**Use:** evaluate word-level LID in context and the code-mixing indices against the gold tags, and calibrate word confidence.")
H2("Appendix 2: Reproducibility and How to Run")
P("All experiments use scikit-learn 1.9.1 and seed 42. The original v1 pipeline was run twice; after fixing a "
  "set-ordering bug, two consecutive runs produced identical results apart from run time. Every model file and results "
  "file is recorded with its SHA-256 checksum in the model registry.")
CODE([
    "# v1 experiments (from the project root)",
    r".venv\Scripts\python experiments\train_lid.py",
    r".venv\Scripts\python experiments\context_lid.py",
    r".venv\Scripts\python experiments\run_sentiment.py",
    "# NLP Lab 2.0 and research modules",
    r".venv\Scripts\python experiments\lid_v2\train_v2.py final",
    r".venv\Scripts\python experiments\sentiment_v2_research\stage4\train_v2.py kn   (also ta, ml)",
    r".venv\Scripts\python experiments\native_script\train_native_refine.py",
    "# run the lab (builds the frontend, serves app + API on http://127.0.0.1:8010)",
    r"powershell -ExecutionPolicy Bypass -File scripts\run_research_app.ps1",
    "# verify everything (backend, browser and data checks)",
    r".venv\Scripts\python scripts\verify_all.py http://127.0.0.1:8010",
    "# free public demo (Docker + Cloudflare quick tunnel)",
    r"powershell -ExecutionPolicy Bypass -File deploy\start_public_demo.ps1",
])
H2("Appendix 3: Testing and Verification Status")
TABLE("Verification status", ["Item", "Status"], [
    ["Automated checks (backend, review tool, data, Vitest, three browser suites)", "351 / 351 passed"],
    ["Regression audit against the previous release (471 recorded requests)", "469 identical; 2 differ only by added status fields"],
    ["API audit", "36 / 36 and 27 / 27 passed"],
    ["Deployment container smoke test", "35 / 35 passed (local container; same image as the public demo)"],
    ["Run at Render free limits (512 MB, 0.1 CPU)", "Fails: out of memory during start-up (measured)"],
    ["Public link through the tunnel", "Prepared; to be started on the demo day"],
], [3.6, 2.4])
H2("Appendix 4: User Guide")
B("Run scripts\\run_research_app.ps1 and open http://127.0.0.1:8010 (or open the public demo link), then click "
  "“Enter ECHO NLP Lab”.")
B("**Language Detector:** type or paste text and click Detect language to see the script, the sentence decision, its "
  "confidence and a tag for every word. Switch on “Hindi/Marathi · Urdu/Sindhi (research)” for the native-script refiner.")
B("**Code-Mixing Analyzer:** see CMI, M-index, I-index, switch points, language spans and uncertain words.")
B("**Transliteration Studio:** type romanized Kannada, Tamil, Malayalam or Telugu and get native-script candidates.")
B("**Sentiment Analysis:** choose Logistic Regression or Linear SVM and a language (Auto uses the detector). “Model "
  "generation: v2” switches on the research model with four classes, calibrated confidence, LR-vs-SVM comparison, "
  "batch analysis and its evaluation.")
B("**Keywords, Topics, Similarity, Summarization:** experimental text-mining tools.")
B("**Model Registry, Benchmarking, Dataset Explorer, Experiment History, Methodology:** browse models, results, data and method.")
H2("Appendix 5: Project Structure")
CODE([
    "ECHO-research/kn-sentiment-v2/",
    "  backend/            FastAPI application",
    "    app/              entry point, settings, static frontend serving",
    "    nlp_lab/          script, lid, lid_v2, native_refine, codemix, transliterate,",
    "                      sentiment, sentiment_v2, textmine, registry, service, routes",
    "    tests/            pytest suites and golden regression fingerprints",
    "  frontend/           React + TypeScript lab and landing page (src/lab, src/lib)",
    "  models/             trained models: lid, lid_v2, sentiment, sentiment_v2,",
    "                      native_script, transliteration, textmine",
    "  experiments/        training and evaluation scripts; results/ holds every results file",
    "  datasets/           raw public datasets (not redistributed)",
    "  scripts/            e2e browser tests, audit tools, verify_all.py, run_research_app.ps1",
    "  deploy/             Dockerfile, demo script, smoke test, measured memory report",
    "  docs/               methodology, decisions, audit and results notes",
    "  deliverables/       presentation, report and their build scripts",
])

d.save(str(OUT))
print("saved", OUT)
