"""Upgrade the 12-slide ECHO deck for the jury: models, algorithms, code-mixing metrics, workflow, results and Q&A.

    <python with python-pptx, lxml, Pillow> deliverables/upgrade_presentation.py <upgrade_base.pptx> <out.pptx>

<upgrade_base.pptx> = the current deck (as last saved in PowerPoint) with 9 extra copies of the plain flow-slide frame,
reordered by build/reorder_upgrade.py (see README_presentation.md). Existing slides keep their content; new slides
reuse the frame (banner, logo, footer, background) and the deck's palette and fonts.

Every fact is read at build time:
  build/codemix_examples.json         live output of POST /api/nlp/code-mixing (build/capture_codemix.py)
  backend/nlp_lab/codemix.py          the metric formulas (the example values are recomputed and asserted)
  experiments/results/lid_results.json, experiments/results/lid_v2/comparison_report.json
  experiments/sentiment_v2_research/stage4/results/summary.json, experiments/results/native_script/v1.json
  models/lid_v2/v2.0/*.meta.json      (classifier names), deliverables/presentation_facts.json (test counts)
"""
from __future__ import annotations

import copy, json, sys
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "backend"))
from nlp_lab import codemix  # noqa: E402  (pure Python: the exact formulas the API uses)

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
SLATE, GOLD, TEAL, CARD, MUTED, CORAL, LIGHT, WHITE = "233039", "D7AC54", "2A9D8F", "EEF1F4", "5B6872", "E76F51", "E9ECEF", "FFFFFF"
INK = "33414B"

# ------------------------------------------------------------------ facts
J = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))  # noqa: E731
cm = J(HERE / "build" / "codemix_examples.json")
lid1 = J(ROOT / "experiments/results/lid_results.json")
lid2 = J(ROOT / "experiments/results/lid_v2/comparison_report.json")
s4 = J(ROOT / "experiments/sentiment_v2_research/stage4/results/summary.json")
nref = J(ROOT / "experiments/results/native_script/v1.json")["models"]
facts = J(HERE / "presentation_facts.json")
meta_s = J(ROOT / "models/lid_v2/v2.0/sentence_lid_v2.meta.json")
meta_w = J(ROOT / "models/lid_v2/v2.0/word_lid_v2.meta.json")
assert meta_s["classifier"] == "complement_nb" and meta_w["classifier"] == "linear_svm", (meta_s["classifier"], meta_w["classifier"])

SAMPLE = cm["metrics_sample"]["v1.1"]       # page default sample, default tagger
WORKED = cm["worked_example"]["v1.1"]
for ex in (SAMPLE, WORKED):                  # recompute every index from the token labels with the code's own function
    re_m = codemix.metrics_v2([t["label"] for t in ex["tokens"]], [t["uncertain"] for t in ex["tokens"]])
    for k in ("cmi", "m_index", "i_index", "switch_points", "language_tokens", "language_independent_tokens",
              "uncertain_language_tokens", "dominant_language", "k"):
        assert re_m[k] == ex["metrics"][k], (k, re_m[k], ex["metrics"][k])
ms, mw = SAMPLE["metrics"], WORKED["metrics"]
assert (ms["cmi"], round(ms["m_index"], 3), ms["i_index"], ms["switch_points"], ms["language_tokens"]) == (44.44, 0.976, 0.5, 4, 9), ms

sl_all, sl_rom = lid2["sentence_slices"]["all"], lid2["sentence_slices"]["romanized_all"]
short, single = lid2["sentence_slices"]["romanized_short_1to3_clean"], lid2["sentence_slices"]["romanized_single_word_clean"]
tok11 = lid2["other_tests"]["v1.1"]["tokens_synthetic_codemix"]
tok20 = lid2["other_tests"]["v2.0"]["tokens_synthetic_codemix"]
native = lid2["sentence_slices"]["native_script"]["v2.0"]
grid = lid2["model_selection"]["benchmark_grid_validation"]
best_grid = max(grid, key=lambda k: grid[k]["selection_score"])
assert grid[best_grid]["classifier"] == "complement_nb", best_grid
v1f = {k: s4[k]["v1_rows"]["v1"]["macro_f1"] for k in s4}
v2f = {k: s4[k]["test_4class"] for k in s4}
eces = [s4[k]["ece"] for k in s4]
c_lr = s4["kn_logreg"]["kn_candidate"]


def pct(x, d=1):
    return f"{100 * x:.{d}f}%"


def rng(vals, d=0):
    lo, hi = min(vals), max(vals)
    return f"{100 * lo:.{d}f}–{100 * hi:.{d}f}%" if round(lo, 2 + d) != round(hi, 2 + d) else pct(lo, d)


# ------------------------------------------------------------------ drawing helpers
def rgb(h):
    return RGBColor.from_string(h)


def keep_frame(slide, title: str) -> None:
    """Remove everything except the title banner (shape 95), then set the banner text in its own style."""
    for sh in list(slide.shapes):
        if sh.shape_id != 95:
            sh._element.getparent().remove(sh._element)
    banner = next(s for s in slide.shapes if s.shape_id == 95)
    set_text_keep_style(banner, [title])


def set_text_keep_style(shape, lines):
    """Replace text, keeping the first paragraph/run formatting of the shape (template style)."""
    txBody = shape.text_frame._txBody
    paras = txBody.findall(f"{A}p")
    pPr = paras[0].find(f"{A}pPr")
    r0 = paras[0].find(f"{A}r")
    rPr = r0.find(f"{A}rPr") if r0 is not None else None
    for p in paras:
        txBody.remove(p)
    for line in lines:
        p = etree.SubElement(txBody, f"{A}p")
        if pPr is not None:
            p.append(copy.deepcopy(pPr))
        r = etree.SubElement(p, f"{A}r")
        if rPr is not None:
            r.append(copy.deepcopy(rPr))
        etree.SubElement(r, f"{A}t").text = line


def shape(slide, x, y, w, h, fill=CARD, kind=MSO_SHAPE.ROUNDED_RECTANGLE, line=None, line_w=1.25, radius=0.07, dash=False, name=None):
    s = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill:
        s.fill.solid(); s.fill.fore_color.rgb = rgb(fill)
    else:
        s.fill.background()
    if line:
        s.line.color.rgb = rgb(line); s.line.width = Pt(line_w)
        if dash:
            ln = s.line._get_or_add_ln()
            etree.SubElement(ln, qn("a:prstDash"), val="dash")
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    if kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    if name:
        s.name = name
    return s


def _runs(p, text, size, color, bold, italic=False):
    parts, b = [], False
    for chunk in text.split("**"):
        if chunk:
            parts.append((chunk, b))
        b = not b
    for chunk, is_b in parts:
        r = p.add_run(); r.text = chunk
        f = r.font; f.name = "Arial"; f.size = Pt(size); f.bold = bold or is_b; f.italic = italic
        f.color.rgb = rgb(color)


def write(target, paras, size=10.5, color=INK, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, margins=(0.06, 0.03, 0.06, 0.03),
          space_after=2, line_spacing=None):
    """paras: list of str or (str, dict(size, color, bold, italic, bullet, align, space_after))."""
    tf = target.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left, tf.margin_top, tf.margin_right, tf.margin_bottom = (Inches(m) for m in margins)
    tf.vertical_anchor = anchor
    first = True
    for item in paras:
        text, o = (item, {}) if isinstance(item, str) else item
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.alignment = o.get("align", align)
        p.space_after = Pt(o.get("space_after", space_after))
        if line_spacing:
            p.line_spacing = line_spacing
        if o.get("bullet"):
            pPr = p._p.get_or_add_pPr()
            pPr.set("marL", str(Inches(0.16))); pPr.set("indent", str(-Inches(0.14)))
            buClr = etree.SubElement(pPr, qn("a:buClr")); etree.SubElement(buClr, qn("a:srgbClr"), val=o.get("bullet_color", GOLD))
            etree.SubElement(pPr, qn("a:buFont"), typeface="Arial")
            etree.SubElement(pPr, qn("a:buChar"), char="▪")
        _runs(p, text, o.get("size", size), o.get("color", color), o.get("bold", False), o.get("italic", False))
    return target


def textbox(slide, x, y, w, h, paras, **kw):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    return write(tb, paras, **kw)


def subtitle(slide, text, size=10):
    textbox(slide, 1.2, 0.93, 6.75, 0.3, [(text, {"italic": True})], size=size, color=MUTED, align=PP_ALIGN.CENTER)


def circle(slide, x, y, d, label, fill=GOLD, color=SLATE, size=11):
    c = shape(slide, x, y, d, d, fill=fill, kind=MSO_SHAPE.OVAL)
    write(c, [(label, {"bold": True})], size=size, color=color, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, margins=(0, 0, 0, 0))
    return c


def chip(slide, x, y, w, h, label, fill, color=WHITE, size=8, bold=True):
    c = shape(slide, x, y, w, h, fill=fill, radius=0.3)
    write(c, [(label, {"bold": bold})], size=size, color=color, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, margins=(0.02, 0, 0.02, 0))
    return c


def arrow(slide, x, y, w, h, kind=MSO_SHAPE.RIGHT_ARROW):
    return shape(slide, x, y, w, h, fill=GOLD, kind=kind)


def table(slide, x, y, colw, rows, row_h, head_h=0.3, size=9.5, head_size=10.5, zebra=True, first_col=None):
    """rows[0] = header strings. Body cells: str or list of paragraph items for write()."""
    n, m = len(rows), len(colw)
    gs = slide.shapes.add_table(n, m, Inches(x), Inches(y), Inches(sum(colw)), Inches(head_h + row_h * (n - 1)))
    tbl = gs.table
    tbl.first_row, tbl.horz_banding = True, False
    for j, cw in enumerate(colw):
        tbl.columns[j].width = Inches(cw)
    tbl.rows[0].height = Inches(head_h)
    for i in range(1, n):
        tbl.rows[i].height = Inches(row_h)
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = tbl.cell(i, j)
            cell.fill.solid()
            if i == 0:
                cell.fill.fore_color.rgb = rgb(SLATE)
                paras = [(val, {"bold": True})]
                write(cell, paras, size=head_size, color=GOLD, anchor=MSO_ANCHOR.MIDDLE, margins=(0.07, 0.02, 0.05, 0.02))
            else:
                cell.fill.fore_color.rgb = rgb(CARD if (zebra and i % 2 == 1) else WHITE)
                paras = val if isinstance(val, list) else [val]
                write(cell, paras, size=size, color=INK, anchor=MSO_ANCHOR.MIDDLE, margins=(0.07, 0.02, 0.05, 0.02), space_after=0)
    return gs


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def name_cell(name, kind, kind_color):
    return [(name, {"bold": True, "size": 10.5, "color": SLATE}), (kind, {"bold": True, "size": 7.5, "color": kind_color})]


LANG_FILL = {"kn": TEAL, "en": SLATE}
LANG_NAME = {"kn": "Kannada", "en": "English", "ta": "Tamil", "ml": "Malayalam", "te": "Telugu", "other_indic": "Other Indic", "univ": "Independent"}


def word_chips(slide, tokens, x, y, h=0.44, gap=0.06, size=10, char_w=0.085, pad=0.22):
    """One chip per token, coloured by language label; uncertain tokens get a dashed coral outline. Returns chip boxes."""
    boxes = []
    for t in tokens:
        w = max(0.32, pad + char_w * len(t["token"]))
        lab = t["label"]
        fill = LANG_FILL.get(lab, LIGHT)
        txt_col = WHITE if lab in LANG_FILL else MUTED
        c = shape(slide, x, y, w, h, fill=fill, radius=0.18, line=CORAL if t["uncertain"] else None, line_w=2.25, dash=t["uncertain"])
        short = {"kn": "kn", "en": "en", "univ": "–"}.get(lab, lab)
        write(c, [(t["token"], {"bold": True}), (short, {"size": 7, "bold": False})], size=size, color=txt_col,
              align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, margins=(0.02, 0, 0.02, 0), space_after=0)
        boxes.append((x, w))
        x += w + gap
    return boxes


# ------------------------------------------------------------------ slides
def workflow(s):
    keep_frame(s, "Complete ECHO Workflow")
    subtitle(s, "One sentence, step by step · every step shown is implemented in the web app")
    X = [0.45, 2.78, 5.11, 7.44]
    W, H, Y1, Y2 = 2.05, 1.3, 1.28, 2.92
    steps = [
        ("User enters text", ["Typed or pasted in the React web app", "Native script, English letters or mixed"]),
        ("Script identification", ["Unicode range of every character", "**Rule-based: no training**", "Kannada letters → Kannada"]),
        ("Sentence-level LID", ["Language of the whole text", "TF-IDF features, then:", "v1.1 Logistic Regression", "v2.0 Complement NB"]),
        ("Word-level LID", ["Language of every word", "TF-IDF + LR word model", "+ sentence-context decoder"]),
        ("Code-mixing analysis", ["CMI, M-index, I-index, switch points", "**Formulas** on the word labels"]),
        ("Sentiment analysis", ["Model picked by detected language (kn · ta · ml)", "LR or Linear SVM, 3 classes (v1)"]),
        ("Explainable results", ["Probabilities, uncertain flags", "Each word's contribution", "shown in the web app"]),
    ]
    pos = [(X[0], Y1), (X[1], Y1), (X[2], Y1), (X[3], Y1), (X[3], Y2), (X[2], Y2), (X[1], Y2)]
    for i, ((title, body), (x, y)) in enumerate(zip(steps, pos)):
        last = i == 6
        shape(s, x, y, W, H, fill=SLATE if last else CARD)
        circle(s, x + 0.08, y + 0.09, 0.3, str(i + 1))
        textbox(s, x + 0.42, y + 0.07, W - 0.47, 0.34, [(title, {"bold": True})], size=11, color=GOLD if last else SLATE, anchor=MSO_ANCHOR.MIDDLE)
        textbox(s, x + 0.08, y + 0.44, W - 0.14, H - 0.48, [(b, {}) for b in body], size=9.5, color=WHITE if last else INK, space_after=1)
        if i == 4:
            chip(s, x + W - 0.52, y - 0.1, 0.46, 0.2, "EXP", TEAL, size=7.5)
    for x in (2.52, 4.85, 7.18):
        arrow(s, x, Y1 + 0.5, 0.24, 0.26)
    arrow(s, X[3] + 0.89, Y1 + H + 0.05, 0.26, 0.26, MSO_SHAPE.DOWN_ARROW)
    for x in (7.18, 4.85):
        arrow(s, x, Y2 + 0.5, 0.24, 0.26, MSO_SHAPE.LEFT_ARROW)
    shape(s, X[0], Y2, W, H, fill=None, line=TEAL, line_w=1.5, dash=True)
    textbox(s, X[0] + 0.06, Y2 + 0.05, W - 0.1, H - 0.08,
            [("Experimental, opt-in", {"bold": True, "color": TEAL, "size": 10.5}),
             ("Sentiment v2: 4 classes, calibrated, can abstain", {"bullet": True, "bullet_color": TEAL}),
             ("Native-script refiner: Hindi/Marathi, Urdu/Sindhi", {"bullet": True, "bullet_color": TEAL}),
             ("v2.0 word tagger (v1.1 is default)", {"bullet": True, "bullet_color": TEAL})], size=9, space_after=1)
    textbox(s, 0.45, 4.27, 9.1, 0.34,
            ["**Architecture:** React + TypeScript web app → FastAPI /api/nlp → scikit-learn models on CPU · no external AI API is called"],
            size=10.5, color=SLATE, align=PP_ALIGN.CENTER)
    notes(s, "This is the full path of one sentence. One: the user types text in the web app. Two: script identification looks at "
             "the Unicode range of every character; this is a rule, not a trained model. Three: sentence-level language "
             "identification decides the language of the whole text; version 1.1 uses TF-IDF with Logistic Regression and version "
             "2.0 uses TF-IDF with Complement Naive Bayes and can answer 'uncertain'. Four: word-level identification labels every "
             "word, using a Logistic Regression word model plus the languages of the sentence. Five: the code-mixing indices are "
             "computed from those word labels; this page is marked EXP in the app because word accuracy is so far measured only on "
             "synthetic text. Six: the detected language picks the Kannada, Tamil or Malayalam sentiment model, Logistic Regression "
             "or Linear SVM. Seven: the app shows probabilities, uncertain flags and each word's contribution. The dashed box is "
             "research work that is switched off by default.")


def models_lang(s):
    keep_frame(s, "Models and Algorithms Used")
    subtitle(s, "Part 1 of 2 · Language identification and code-mixing · verified in the source code")
    rows = [["Model / Algorithm", "Purpose in ECHO", "Simple explanation"],
            [name_cell("Unicode script identification", "RULE · NO TRAINING", TEAL),
             "Finds the script of each character; a native script directly decides the language",
             "Each script has a fixed Unicode range (Kannada: U+0C80–U+0CFF). Look it up; no model needed."],
            [name_cell("Character n-gram TF-IDF", "FEATURE METHOD · NOT A CLASSIFIER", MUTED),
             "Turns words and sentences into numbers for the LID and sentiment models",
             "Cut text into 1–5-letter pieces (hog, beku). A piece scores high if it is frequent here but rare in other texts."],
            [name_cell("Logistic Regression", "ML MODEL · LID v1.1", "B8862B"),
             "LID v1.1 sentence model and word model: English + 12 romanized Indic languages",
             "Adds up weighted features for each language and turns the totals into probabilities."],
            [name_cell("Complement Naive Bayes", "ML MODEL · LID v2.0", "B8862B"),
             "LID v2.0 sentence model (6 labels); says “uncertain” below a validation-chosen threshold",
             "Learns from the text of all other languages; very fast. Best on validation data, especially short text."],
            [name_cell("Sentence-context decoder", "RULE ON MODEL SCORES", TEAL),
             "Word-level LID (v1.1, default): each word picks among its sentence's languages",
             "“nan” can be Kannada or Tamil; inside a Kannada-English sentence it becomes Kannada."],
            [name_cell("Code-mixing indices", "MATH MEASURES · NOT ML", CORAL),
             "CMI, M-index, I-index and switch points from the word labels",
             "Count words per language and language changes; apply fixed formulas (next slides)."]]
    table(s, 0.45, 1.28, [2.2, 3.3, 3.6], rows, row_h=0.46, size=9)
    textbox(s, 0.45, 4.38, 9.1, 0.26,
            ["Also in ECHO: Linear SVM word model (v2.0 tagger, experimental) · noisy-channel + character n-gram language model "
             "(transliteration) · keywords, NMF/LDA topics, cosine similarity, extractive summaries (text mining, EXP)"],
            size=8.5, color=MUTED, align=PP_ALIGN.CENTER)
    notes(s, "The jury often asks which models we use. Note the four kinds. Unicode script identification is a rule: a Kannada "
             "letter always lies in the Kannada Unicode block, so no training is needed. TF-IDF is not a classifier; it only turns "
             "text into numbers, here using character pieces of one to five letters. Logistic Regression is the machine-learning "
             "model of language identification version 1.1, for both sentences and words. Version 2.0's sentence model is "
             "Complement Naive Bayes: among the nine feature and classifier combinations tried on validation data it scored best, "
             "mainly on short text, and it trains in about a second. The sentence-context decoder is a rule on top of the word "
             "model's scores. Finally, the code-mixing indices are formulas, not machine learning.")


def models_sent(s):
    keep_frame(s, "Models and Algorithms Used")
    subtitle(s, "Part 2 of 2 · Sentiment, explanation, confidence and evaluation")
    rows = [["Model / Algorithm", "Purpose in ECHO", "Simple explanation"],
            [name_cell("Logistic Regression", "ML MODEL · SENTIMENT v1 (DEFAULT)", "B8862B"),
             "One sentiment model per language (Kannada, Tamil, Malayalam): positive, neutral, negative",
             "Gives a probability for each class; the highest one is the answer."],
            [name_cell("Linear SVM", "ML MODEL · SENTIMENT v1", "B8862B"),
             "Second sentiment model per language; the Compare page shows it next to LR",
             "Draws the boundary with the widest gap between classes. Gives scores, not probabilities."],
            [name_cell("Word + character TF-IDF", "FEATURE METHOD", MUTED),
             "Sentiment input: word 1–2-grams + character 2–5-grams; 4 of 6 models add CMI / switch features",
             "The model sees whole words, spelling pieces and how mixed the text is."],
            [name_cell("Linear feature contribution", "EXPLANATION METHOD", TEAL),
             "“Why this label?”: each word's contribution, shown for every prediction",
             "Contribution = TF-IDF value × model weight. All contributions + bias = the score, exactly."],
            [name_cell("Temperature scaling", "CALIBRATION + ABSTENTION · RESEARCH", TEAL),
             "LID v2.0, Sentiment v2, native refiner: honest confidence; “uncertain” below a threshold",
             "Divide scores by T, fitted on validation data, so confidence matches how often it is right."],
            [name_cell("Paired bootstrap test", "STATISTICAL TEST (EVALUATION)", CORAL),
             "Tests whether one model really beats another on the same test rows",
             "Resample the test rows 1,000–2,000 times; if the 95% interval of the gain excludes 0, it is real."]]
    table(s, 0.45, 1.28, [2.2, 3.35, 3.55], rows, row_h=0.46, size=9)
    textbox(s, 0.45, 4.38, 9.1, 0.26,
            ["Sentiment v2 (research, opt-in) uses the same LR / Linear SVM + TF-IDF design with 4 classes (adds mixed), calibration and abstention"],
            size=8.5, color=MUTED, align=PP_ALIGN.CENTER)
    notes(s, "For sentiment, each language has two trained models: Logistic Regression, which is the default and gives "
             "probabilities, and a Linear SVM, which gives scores and is shown next to it on the Compare page. Their input is "
             "word and character TF-IDF, and four of the six models also receive code-mixing features such as CMI. Because the "
             "models are linear, the score is exactly the sum of TF-IDF value times weight, plus a bias, so we can show each word's "
             "share. Temperature scaling is used in the research models to make confidence honest, and lets the model say "
             "'uncertain'. The paired bootstrap is not a model: it is the statistical test we use to decide whether a difference "
             "between two models on the same test rows is real.")


def why(s):
    keep_frame(s, "Why These Models?")
    subtitle(s, "Each reason checked against the implementation")
    cards = [
        ("Character n-grams", "Learn small spelling pieces, so naan, nan and nanu still share “na” and “an”. Works for spellings never seen in training."),
        ("TF-IDF", "Converts text into numbers a model can use. Pieces that appear in almost every text get a low weight."),
        ("Logistic Regression", "Gives a probability for every language or sentiment class, handles hundreds of thousands of features and trains on a normal CPU."),
        ("Linear SVM", "A strong classifier for sparse text features. ECHO shows LR and SVM side by side so their answers can be compared."),
        ("Explainable linear models", "Score = Σ(feature value × weight) + bias, so the push of every word towards a label can be shown exactly."),
        ("Unicode rules", f"Native script identifies the language without training: correct on all {native['n']:,} native-script test sentences (6-label scheme)."),
    ]
    W, H = 2.95, 1.42
    for i, (t, body) in enumerate(cards):
        x = 0.45 + (i % 3) * (W + 0.125)
        y = 1.3 + (i // 3) * (H + 0.12)
        shape(s, x, y, W, H, fill=CARD)
        circle(s, x + 0.1, y + 0.1, 0.32, str(i + 1))
        textbox(s, x + 0.48, y + 0.08, W - 0.55, 0.36, [(t, {"bold": True})], size=12, color=SLATE, anchor=MSO_ANCHOR.MIDDLE)
        textbox(s, x + 0.1, y + 0.5, W - 0.18, H - 0.54, [body], size=10, color=INK)
    n_grid = len(grid)
    shape(s, 0.45, 4.27, 9.1, 0.36, fill=SLATE)
    textbox(s, 0.5, 4.27, 9.0, 0.36,
            [f"**LID v2.0 uses Complement Naive Bayes:** best validation score of {n_grid} feature/classifier pairs, strongest on short text, "
             f"trains in ~{grid[best_grid]['fit_seconds']:.0f} s · **Transformers** (IndicBERT, MuRIL) not used: need a GPU, harder to explain"],
            size=9.5, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    notes(s, "Why these methods? Romanized words have many spellings, and character pieces stay shared across spellings, so "
             "character n-grams generalise to words the model never saw. TF-IDF is simply how the pieces become numbers, with "
             "common pieces weighted down. Logistic Regression gives probabilities and is fast on a CPU with very many features. "
             "Linear SVM is a strong second opinion for text, and the app compares both. Linear models are explainable because the "
             "score is a sum we can split by word. And native scripts need no model at all: the Unicode block decides, and on "
             f"{native['n']:,} native-script test sentences the rule was always right in our six-label scheme. Note that script "
             "alone cannot separate Hindi from Marathi or Urdu from Sindhi; that is what the research refiner is for. For version "
             f"2.0 we tried {n_grid} combinations and Complement Naive Bayes scored best on validation data, especially on short text. "
             "We did not use transformers because the goal was CPU-only, explainable models; comparing them is future work.")


def codemix_slide(s):
    keep_frame(s, "Code-Mixing Analysis")
    subtitle(s, "Formulas from ECHO's codemix.py · example: the analyzer's default sample, real output")
    toks = SAMPLE["tokens"]
    word_chips(s, toks, 0.45, 1.27, h=0.44, size=10, char_w=0.08, pad=0.2)
    # legend (two rows, right of the chips)
    unc_tok = next(t for t in toks if t["uncertain"])
    for i, (lab, fill, txt) in enumerate((("Kannada", TEAL, WHITE), ("English", SLATE, WHITE), ("Independent", LIGHT, MUTED))):
        chip(s, 7.62 + (i % 2) * 0.98, 1.28 + (i // 2) * 0.23, 0.92, 0.19, lab, fill, color=txt, size=7.5)
    unc = shape(s, 7.62 + 0.98, 1.28 + 0.23, 0.92, 0.19, fill=None, line=CORAL, line_w=1.75, dash=True, radius=0.3)
    write(unc, [("Uncertain", {"bold": True})], size=7.5, color=CORAL, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, margins=(0, 0, 0, 0))
    # result tiles
    dom = LANG_NAME[ms["dominant_language"]]
    tiles = [(f"{ms['cmi']:.2f}", "CMI"), (f"{ms['m_index']:.3f}", "M-index"), (f"{ms['i_index']:.3f}", "I-index"),
             (str(ms["switch_points"]), "Switch points"), (str(ms["language_tokens"]), "Language tokens"),
             (str(ms["language_independent_tokens"]), "Independent"), (str(ms["uncertain_language_tokens"]), "Uncertain"),
             (dom, "Dominant"), (str(ms["k"]), "Languages")]
    tw, gap = 0.955, 0.063
    for i, (v, lab) in enumerate(tiles):
        x = 0.45 + i * (tw + gap)
        b = shape(s, x, 1.8, tw, 0.56, fill=SLATE if i < 3 else CARD)
        write(b, [(v, {"bold": True, "size": 13 if len(v) < 6 else 11.5, "color": GOLD if i < 3 else SLATE}),
                  (lab, {"size": 7.5, "color": WHITE if i < 3 else MUTED})], align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE,
              margins=(0.02, 0.01, 0.02, 0.01), space_after=0)
    kn, en = ms["language_counts"]["kn"], ms["language_counts"]["en"]
    N = ms["language_tokens"]
    s2 = (kn / N) ** 2 + (en / N) ** 2
    rows = [["Metric", "What it measures", "Formula used by ECHO", "Low → high", "This example"],
            [[("CMI", {"bold": True}), ("Code-Mixing Index", {"size": 8, "color": MUTED})], "How much of the text is NOT in the main language",
             "CMI = 100 × (1 − w_max / N)", "0 = one language; max 50 for 2 languages", f"100 × (1 − {kn}/{N}) = {ms['cmi']:.2f}"],
            [[("M-index", {"bold": True}), ("Multilingual index", {"size": 8, "color": MUTED})], "How evenly the languages are balanced",
             "M = (1 − Σp²) / ((k − 1) × Σp²)", "0 = one language; 1 = perfectly even", f"Σp² = ({kn}/{N})² + ({en}/{N})² = {s2:.3f} → {ms['m_index']:.3f}"],
            [[("I-index", {"bold": True}), ("Integration index", {"size": 8, "color": MUTED})], "How often the language changes from word to word",
             "I = switch points / (N − 1)", "0 = never switches; 1 = switches at every word", f"{ms['switch_points']} / {N - 1} = {ms['i_index']:.3f}"],
            [[("Switch points", {"bold": True})], "Places where the next language word is in another language",
             "count neighbours with different labels (punctuation skipped)", "0 = no switching", "kn→en→kn→en→kn: 4"]]
    table(s, 0.45, 2.46, [1.3, 2.0, 2.4, 1.7, 1.7], rows, row_h=0.42, head_h=0.27, size=9, head_size=9.5)
    textbox(s, 0.45, 4.47, 9.1, 0.36,
            ["N = language words (punctuation, numbers, emoji excluded) · w_max = words of the most frequent language · p = each language's share · "
             f"k = languages found · “{unc_tok['token']}” (Kannada, ‘very’) was tagged English with low confidence ({unc_tok['probability']:.3f}), so it is "
             "flagged uncertain; uncertain words still count with their best label"], size=8, color=MUTED, align=PP_ALIGN.CENTER)
    corr_kn, corr_en = kn + 1, en - 1
    s2c = (corr_kn / N) ** 2 + (corr_en / N) ** 2
    notes(s, "ECHO describes code-mixing with three standard indices. These are formulas, not machine learning. The Code-Mixing "
             f"Index is 100 times one minus the share of the main language: here Kannada has {kn} of {N} language words, so CMI is "
             f"{ms['cmi']:.2f}. With two languages the maximum is 50. The M-index measures balance: 0 means one language and 1 a "
             f"perfect 50-50 mix; {kn} against {en} is nearly even, so {ms['m_index']:.3f}. The I-index counts how often the language "
             f"changes between neighbouring words: {ms['switch_points']} switches over {N - 1} gaps gives {ms['i_index']:.3f}. The comma is "
             "language-independent and is skipped. These numbers describe the text as the tagger labelled it; they do not prove "
             f"accuracy. In fact '{unc_tok['token']}' is a Kannada word meaning 'very', but the tagger chose English with low confidence "
             f"({unc_tok['probability']:.3f}), so it is flagged uncertain. If it were tagged Kannada, CMI would be "
             f"{100 * (1 - corr_kn / N):.2f} and the M-index {(1 - s2c) / s2c:.3f}; the I-index stays {ms['i_index']:.3f}. That is why "
             "ECHO shows uncertain words instead of hiding them. The page shows the M-index to three decimals; the API returns "
             f"{ms['m_index']}.")


def worked(s):
    keep_frame(s, "Worked Example: Code-Mixing")
    subtitle(s, f"“{cm['worked_example']['text']}” = “I have to go to the office, but there is a meeting.”", size=9.5)
    toks = WORKED["tokens"]
    n = len(toks)
    W, gap, y0, H = 1.04, 0.07, 1.36, 1.12
    x0 = 0.45 + (9.1 - (n * W + (n - 1) * gap)) / 2
    lang_seq = [t["label"] for t in toks if t["label"] in codemix.V2_LANGS]
    sw_no = 0
    prev_lang = None
    for i, t in enumerate(toks):
        x = x0 + i * (W + gap)
        lab = t["label"]
        is_lang = lab in codemix.V2_LANGS
        shape(s, x, y0, W, H, fill=CARD)
        textbox(s, x, y0 + 0.05, W, 0.32, [(t["token"], {"bold": True})], size=11.5, color=SLATE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        chip(s, x + 0.1, y0 + 0.42, W - 0.2, 0.24, LANG_NAME.get(lab, lab), LANG_FILL.get(lab, LIGHT), color=WHITE if lab in LANG_FILL else MUTED, size=8.5)
        conf = f"conf {t['probability']:.2f}" if t["probability"] is not None else "punctuation"
        src = "letters + sentence" if is_lang else "not counted"
        textbox(s, x, y0 + 0.7, W, 0.4, [conf, (src, {"size": 7, "color": MUTED})], size=8.5, color=INK, align=PP_ALIGN.CENTER, space_after=0)
        if is_lang:
            if prev_lang is not None and lab != prev_lang:
                sw_no += 1
                circle(s, x - gap / 2 - 0.14, y0 - 0.15, 0.28, str(sw_no), fill=GOLD, color=SLATE, size=9)
            prev_lang = lab
    assert sw_no == mw["switch_points"], (sw_no, mw)
    kn, en, N = mw["language_counts"]["kn"], mw["language_counts"].get("en", 0), mw["language_tokens"]
    s2 = (kn / N) ** 2 + (en / N) ** 2
    # step 1
    shape(s, 0.45, 2.62, 4.35, 1.62, fill=CARD)
    textbox(s, 0.55, 2.66, 4.2, 1.56,
            [("Step 1 · Count from the word labels", {"bold": True, "color": SLATE, "size": 11}),
             (f"Language words **N = {N}**: Kannada {kn}, English {en}", {"bullet": True}),
             (f"Independent: {mw['language_independent_tokens']} (the full stop) → not counted", {"bullet": True}),
             (f"Uncertain: {mw['uncertain_language_tokens']} (every word ≥ 0.6 confidence)", {"bullet": True}),
             (f"Languages **k = {mw['k']}** · dominant = {LANG_NAME[mw['dominant_language']]} ({kn} of {N})", {"bullet": True}),
             (f"Switch points = **{mw['switch_points']}** (gold numbers above)", {"bullet": True})], size=10, space_after=1)
    # step 2
    shape(s, 5.0, 2.62, 4.55, 1.62, fill=SLATE)
    textbox(s, 5.1, 2.66, 4.4, 1.56,
            [("Step 2 · Apply the formulas", {"bold": True, "color": GOLD, "size": 11}),
             (f"CMI = 100 × (1 − {kn}/{N}) = **{mw['cmi']:.2f}**", {"bullet": True}),
             (f"M: Σp² = ({kn}/{N})² + ({en}/{N})² = {s2:.3f} → (1 − {s2:.3f}) / (1 × {s2:.3f}) = **{mw['m_index']:.3f}**", {"bullet": True}),
             (f"I = {mw['switch_points']} / ({N} − 1) = **{mw['i_index']:.3f}**", {"bullet": True}),
             ("Meaning: strongly mixed, nearly balanced, and the language changes at 2 of every 3 word gaps", {"bullet": True, "italic": True})],
            size=10, color=WHITE, space_after=1)
    sent = WORKED["sentence"] if "sentence" in WORKED else None
    textbox(s, 0.45, 4.3, 9.1, 0.34,
            [f"Real output of the Code-Mixing Analyzer (default v1.1 word tagger). How labels are chosen: the sentence model says Kannada (calibrated p = {cm['worked_example']['v1.1']['sentence']['probability']:.3f}); "
             "each word chooses between the sentence's languages using its own letters. Word confidence is a heuristic, not a calibrated probability."],
            size=8.5, color=MUTED, align=PP_ALIGN.CENTER)
    nv = toks[0]
    wm = nv["word_model_probabilities"]
    top_wm = max(wm, key=wm.get)
    v20 = cm["worked_example"]["v2.0"]["tokens"][0]["label"]
    notes(s, "Here is the sentence 'Naanu office ge hogbeku but meeting ide', which means 'I have to go to the office, but there is "
             f"a meeting'. These are ECHO's real labels. First the sentence model decides the text is Kannada with probability "
             f"{cm['worked_example']['v1.1']['sentence']['probability']:.2f}. Then each word picks between the languages of the sentence "
             f"using its own letters. Interesting case: the word model alone thinks 'Naanu' looks most like {LANG_NAME.get(top_wm, top_wm)} "
             f"({wm[top_wm]:.2f}), but since the sentence is Kannada and English, it becomes Kannada. Its confidence shows 1.00 only "
             "because Kannada was the only Indic choice, which is why we call word confidence a heuristic score. "
             f"Counting: seven language words, four Kannada and three English; the full stop is not counted; four switches. CMI is "
             f"100 times one minus four sevenths, {mw['cmi']:.2f}. The M-index is {mw['m_index']:.2f}, nearly balanced. The I-index is "
             f"four switches over six gaps, {mw['i_index']:.3f}. For comparison, the experimental v2.0 tagger labels 'Naanu' as "
             f"{LANG_NAME.get(v20, v20)}, one reason v1.1 stays the default tagger.")


def results_limits(s):
    keep_frame(s, "Results and Limitations")
    subtitle(s, "Model accuracy, research results, software tests and limitations, kept separate")
    W, H = 4.49, 1.58
    pos = [(0.45, 1.28), (5.06, 1.28), (0.45, 2.98), (5.06, 2.98)]
    v1 = lid1["sentence_model"]["test_overall"]
    boxes = [
        ("Model evaluation · held-out test data, used once", SLATE, GOLD, WHITE, [
            f"LID v1.1, 13 romanized classes: **{pct(v1['accuracy'])}** of {v1['n']:,} test sentences",
            f"LID v2.0, 6 labels: **{pct(sl_all['v2.0']['accuracy'])}** of {sl_all['v2.0']['n']:,} (langid.py {pct(sl_all['langid']['accuracy'])})",
            f"Sentiment v1 macro-F1 (LR / SVM): Kannada {v1f['kn_logreg']:.2f} / {v1f['kn_linear_svm']:.2f} · "
            f"Tamil {v1f['ta_logreg']:.2f} / {v1f['ta_linear_svm']:.2f} · Malayalam {v1f['ml_logreg']:.2f} / {v1f['ml_linear_svm']:.2f}"]),
        ("Experimental / research results", CARD, TEAL, INK, [
            f"Word tags (v1.1): **{pct(tok11['accuracy'])}** of {tok11['n']:,} **synthetic** code-mixed words",
            f"Sentiment v2, 4 classes: macro-F1 {min(v2f.values()):.2f}–{max(v2f.values()):.2f}; calibration error (ECE) ≤ {max(eces):.2f}",
            f"Native refiner: Hindi/Marathi {pct(nref['deva']['test']['test_sentences']['accuracy'])}, Urdu/Sindhi {pct(nref['arab']['test']['test_sentences']['accuracy'])}",
            f"Reviewed Kannada set (357, provisional): 3-class macro-F1 only {c_lr['strict_3class']['macro_f1']:.2f}"]),
        ("Software tests · NOT model accuracy", CARD, SLATE, INK, [
            f"**{facts['tests_passed']}/{facts['tests_total']}** automated checks pass: backend API, browser pages, data tools",
            "**35/35** deployment smoke checks on the local container",
            "Tests show the software works as designed; they do not show that predictions are correct"]),
        ("Known limitations", CARD, CORAL, INK, [
            f"Short text: 1–3 romanized words {rng([short['v1.1']['accuracy'], short['v2.0']['accuracy']])} correct; single words {rng([single['v1.1']['accuracy'], single['v2.0']['accuracy']])}",
            "Word accuracy measured on synthetic text only; word confidence is a heuristic",
            "Uncertain words still count in CMI with their best label",
            "Short informal Telugu / Tamil / Malayalam can be confidently wrong",
            f"Factual Kannada read as positive/negative ({pct(c_lr['factual_neutral_false_polarity']['v2'], 0)}) · no Telugu sentiment"]),
    ]
    for (title, fill, tcol, bcol, items), (x, y) in zip(boxes, pos):
        shape(s, x, y, W, H, fill=fill, line=CORAL if tcol == CORAL else None, line_w=1.5)
        textbox(s, x + 0.08, y + 0.05, W - 0.14, H - 0.08,
                [(title, {"bold": True, "color": tcol, "size": 10.5, "space_after": 3})] + [(it, {"bullet": True}) for it in items],
                size=9 if len(items) > 4 else 9.5, color=bcol, space_after=1.5)
    notes(s, "I keep four kinds of evidence apart. Top left is real model accuracy on held-out test data that was used only once: "
             f"{pct(v1['accuracy'])} for thirteen-class romanized language identification, {pct(sl_all['v2.0']['accuracy'])} for version 2.0 "
             f"on {sl_all['v2.0']['n']:,} sentences, where the common tool langid.py gets {pct(sl_all['langid']['accuracy'])}, and sentiment "
             "macro-F1 between about 0.6 and 0.77. Top right are research results: word-level accuracy is measured only on synthetic "
             "code-mixed sentences, and the reviewed Kannada set is still provisional and shows the task is hard. Bottom left are "
             "software tests: they prove the program works, not that it is accurate. Bottom right are the honest limitations: very "
             f"short inputs are harder, single words are right only {rng([single['v1.1']['accuracy'], single['v2.0']['accuracy']])} of the time, "
             "uncertain words still affect the indices, and factual Kannada is usually read as positive or negative.")


QA = [
    ("What is ECHO?", "A web research lab that identifies languages, measures code-mixing, transliterates and finds sentiment in Indian text, with classical ML models we trained."),
    ("Why did you choose this project?", f"Many people type Kannada or Tamil in English letters and mix in English. langid.py got only {pct(sl_rom['langid']['accuracy'])} of {sl_rom['langid']['n']:,} such test sentences right."),
    ("What is Romanized text?", "An Indian language written in English letters, e.g. Kannada typed as “nanu office ge hogbeku” instead of Kannada script."),
    ("What is code-mixing?", "Using two or more languages in one sentence: “nan office ge hogbeku today” mixes Kannada and English."),
    ("What is script identification?", "Finding the writing system of each character from its Unicode range (Kannada: U+0C80–U+0CFF). A rule, not a trained model."),
    ("What is language identification?", "Deciding which language a sentence or word is in. English letters alone do not tell, so ECHO uses trained models."),
    ("Which models are used in ECHO?", "Unicode rules; character n-gram TF-IDF features; Logistic Regression; Complement Naive Bayes (LID v2.0); Linear SVM (sentiment); n-gram LM (transliteration)."),
    ("Why did you use Logistic Regression?", "It gives a probability for each class, trains on a normal CPU, handles many TF-IDF features, and its weights explain each prediction."),
    ("What is TF-IDF?", "Term Frequency × Inverse Document Frequency: a piece scores high if frequent in this text but rare in others. It makes numbers; it does not classify."),
    ("What are character n-grams?", "Runs of n letters: “hogbeku” contains hog, ogb, gbe, bek, eku. They capture spelling patterns, even in words never seen before."),
    ("What is Linear SVM?", "A classifier that finds the boundary with the widest gap between classes. It gives scores, not probabilities; ECHO compares it with LR."),
    ("What is CMI?", "Code-Mixing Index = 100 × (1 − words of the main language ÷ language words). 0 = one language; 50 is the maximum for two languages."),
    ("What is M-index?", "Multilingual index: how evenly the languages are used, from squared language shares. 0 = one language, 1 = perfectly balanced."),
    ("What is I-index?", "Integration index = switch points ÷ (language words − 1). 0 = no switching; 1 = the language changes at every word."),
    ("What are switch points?", "Places where the next language word is in a different language. Punctuation, numbers and emoji are skipped."),
    ("What is sentiment analysis?", "Finding the feeling of a text: positive, negative or neutral (v1). The v2 research model adds “mixed” and can say it is unsure."),
    ("How does ECHO explain its predictions?", "Score = Σ(TF-IDF value × weight) + bias. ECHO shows each word's share; the shares add up exactly to the score."),
    ("Which datasets are used?", "DravidianCodeMix (Kannada/Tamil/Malayalam comments), Dakshina (romanized words and sentences), Tatoeba (English), IndicSentiment (evaluation only)."),
    ("What are the limitations?", "Very short inputs are harder; word accuracy is measured only on synthetic text; factual Kannada is often read as polar; no Telugu sentiment."),
    ("What is the future scope?", "Human-checked gold sets, Telugu sentiment, more short informal data, emotion/NER/POS once labelled data exists, an IndicBERT/MuRIL comparison."),
    ("Why not deep learning or transformers?", "The goal was CPU-only, explainable models trained on our data. Transformers need a GPU and are hard to explain; comparing them is future work."),
    ("What does “uncertain” mean?", "The confidence is below a threshold (0.6 for words; chosen on validation data for LID v2.0). ECHO still shows its best guess, but flags it."),
    ("Are passing tests the same as accuracy?", f"No. {facts['tests_passed']}/{facts['tests_total']} tests show the software works. Accuracy is measured separately on held-out test data."),
    ("How did you avoid testing on training data?", "Models were chosen on development data only, each test set was used once, and leakage audits check for overlapping sentences."),
]


def qa(s, part, items, start):
    keep_frame(s, "Jury Questions and Answers")
    subtitle(s, f"Backup slides · part {part} of 3 · short answers to remember")
    W, H = 4.49, 0.76
    for i, (q, a) in enumerate(items):
        x = 0.45 + (i % 2) * (W + 0.12)
        y = 1.28 + (i // 2) * (H + 0.07)
        shape(s, x, y, W, H, fill=CARD if (i // 2) % 2 == 0 else WHITE, line=None if (i // 2) % 2 == 0 else LIGHT)
        circle(s, x + 0.07, y + 0.07, 0.3, str(start + i), size=9)
        textbox(s, x + 0.42, y + 0.03, W - 0.46, H - 0.05, [(q, {"bold": True, "color": SLATE, "size": 10}), (a, {})],
                size=8.5, color=INK, space_after=1)
    notes(s, "Backup slide for questions. " + " ".join(f"Q{start + i}: {q} {a}" for i, (q, a) in enumerate(items)))


# ------------------------------------------------------------------ edits to existing slides
def edit_existing(sl):
    from build_presentation import by_id, fill  # template-style text filling (same helper that built the deck)
    tech = sl[5]
    fill(by_id(tech, 110), ["Models", "ML", "Char + word TF-IDF", "Logistic Regression, Linear SVM, Complement NB, n-gram LM"])
    notes(tech, "The stack is Python with FastAPI and scikit-learn on the backend, and React with TypeScript on the frontend. "
                "The models use character and word TF-IDF features with Logistic Regression, Linear SVM and, for language identification v2.0, Complement Naive Bayes; transliteration uses a character n-gram language model. Quality is checked "
                "with pytest, Vitest and headless-Chrome tests, plus checksums and leakage audits for every dataset.")
    impl = sl[13]
    fill(by_id(impl, 95), ["Implementation: Live Web Lab"])


def build(base: Path, out: Path) -> None:
    prs = Presentation(str(base))
    sl = list(prs.slides)
    assert len(sl) == 21, len(sl)
    titles = [next((sh.text_frame.text for sh in x.shapes if sh.shape_id == 95), "") for x in sl]
    assert titles[6] == "Modules and Solution" and titles[7] == "Methodology and Architecture" and titles[13] == "Implementation and Results", titles
    edit_existing(sl)
    workflow(sl[7])
    models_lang(sl[8])
    models_sent(sl[9])
    why(sl[10])
    codemix_slide(sl[11])
    worked(sl[12])
    results_limits(sl[14])
    qa(sl[18], 1, QA[0:8], 1)
    qa(sl[19], 2, QA[8:16], 9)
    qa(sl[20], 3, QA[16:24], 17)
    prs.save(str(out))
    print("saved", out)


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    build(Path(sys.argv[1]), Path(sys.argv[2]))
