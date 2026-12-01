# ECHO NLP Lab 2.0 — Architecture, Methodology and Status

**Product scope (December 2026):** ECHO is exclusively a multilingual NLP research platform — *ECHO, Multilingual
Intelligence Research Lab*. The former conversational ECHO Companion (chat, voice, conversation history, memories,
external chat providers and its SQLite store) was removed from the application; see §10.

ECHO NLP Lab 2.0 extends the existing ECHO NLP Lab (v1.1, commit `fde4874`) into a multilingual NLP research
platform for **Kannada (kn), Tamil (ta), Malayalam (ml), Telugu (te) and English (en)**, plus **Other Indic** and
**Uncertain / Unknown** decisions, in native script, romanized (Latin) script and mixed scripts.

All numbers are in [`RESULTS_2.0.md`](RESULTS_2.0.md), which is generated from the experiment output files by
`experiments/make_results_doc.py`. This document intentionally contains no metric values.

## 1. What changed, and what did not

| Kept unchanged | Added |
|---|---|
| v1.1 LID models (`models/lid/`), sentiment models (`models/sentiment/`), DravidianCodeMix raw data | LID v2.0 (`models/lid_v2/v2.0/`), v1.0 baseline snapshot (`models/lid_v2/baselines/`) |
| Response contracts of every existing endpoint (v1 is the default) | `version`/`lid_version` request fields, 13 new endpoints |
| — | Transliteration (`models/transliteration/v1/`), text-mining resources (`models/textmine/v1/`) |
| Historical results in `experiments/results/*.json`, `first_run/`, `final_run/` | `experiments/results/lid_v2/`, `transliteration/`, `sentiment_v2/`, `models/registry.json` |

Rollback: the `lid-v2` branch holds the pre-release checkpoint (`92626d9`); the v1 API path never loads v2 code paths.

## 2. Architecture

```
React + TypeScript (frontend/src/lab/*)                  FastAPI (backend/app/main.py)
  Overview · Language Detector · Romanized Lab   ──►    nlp_lab/routes.py      (validation, timing, error mapping)
  Code-Mixing · Transliteration · Sentiment               nlp_lab/service.py     (NLPService: loads every model once)
  Keywords · Topics · Similarity · Summarization            ├─ lid.py            v1.1 LID (retained)
  Model Registry · Benchmarking · Datasets · Methodology    ├─ lid_v2.py         v2.0 LID: script rule, calibrated
                                                            │                    sentence model, abstention, tokens
                                                            ├─ textfeatures.py   TF-IDF fusion featurizer (pickled)
                                                            ├─ codemix.py        CMI / M-index / I-index (v1 + v2)
                                                            ├─ transliterate.py  noisy-channel transliterator
                                                            ├─ sentiment.py      v1 sentiment + exact explanations
                                                            ├─ textmine.py       keywords, topics, similarity, summaries
                                                            └─ registry.py       module status + model registry reader
```

Models are loaded once at application start-up (`NLPService.__init__`); transliterators are loaded on first use
and cached. Request latencies (endpoint, milliseconds, success; never the input text) are kept in an in-memory
ring buffer at `GET /api/nlp/inference-log`.

## 3. Datasets and licences

| Dataset | Use in ECHO | Licence | Provenance |
|---|---|---|---|
| Dakshina v1.0 (Roark et al., 2020) | Romanized + native sentences (12 languages), romanization lexicons; LID, transliteration | CC BY-SA 4.0 | `datasets/processed/lid_v2/manifest.json` (tar SHA-256) |
| Aksharantar (AI4Bharat) | Word-level LID pool; secondary transliteration test | CC BY (manually collected), CC0 (mined) | revision recorded in `datasets/downloads/aksharantar/REVISION.txt` |
| DravidianCodeMix-2020 (Chakravarthi et al., 2022) | Sentiment (kn, ta, ml); informal romanized LID sentences | CC BY 4.0 | `datasets/raw/dravidiancodemix/` (tracked) |
| Tatoeba English sentences | English LID class; English lexicon | CC BY 2.0 FR | manifest SHA-256 |

No Telugu–English code-mixed corpus with a compatible licence was available locally, so **informal romanized
Telugu is absent** from training and test data. No dataset was downloaded or altered for this release beyond
those already present; `datasets/raw/**` is read-only for every script.

Data engineering (Stage 2, `experiments/lid_v2/build_datasets.py`): row-level provenance (source, source split,
source id, licence); normalised-key de-duplication; cross-split leakage removal (train wins over validation and
test, validation wins over test); removal of keys labelled with two languages; quality flags for rows whose label
describes the comment thread rather than the text; word-level split priority test > val > train.
Augmented and synthetic sets are stored separately and marked (`augmented`, `synthetic`, parent ids).

Human gold set: `datasets/gold/lid_v2/` contains annotation guidelines, the sampling and inter-annotator agreement
plan, a JSON schema and tooling (`experiments/lid_v2/gold_tools.py`). **Annotation has not been carried out; no
gold results exist.** The tooling refuses to promote items without two independent human annotations.

## 4. Methods

### 4.1 Language identification v2.0
* **Label space** `en, kn, ta, ml, te, other_indic`; script is reported separately.
* **Native script**: Unicode-block rule (Kannada/Tamil/Malayalam/Telugu → language; Devanagari, Bengali, Gurmukhi,
  Gujarati, Sinhala → other_indic; Arabic → other_indic flagged uncertain). No probability is attached to a rule.
* **Latin text**: TF-IDF features over the Latin tokens. Benchmark grid on validation data: word-bounded character
  2–5 and 2–6-grams, word 1–2-grams, and character + word fusion × Logistic Regression, Linear SVM, Complement
  Naive Bayes. Selection score = mean of validation macro-F1 on full sentences and on 1–3-word windows.
* **Short-text strategy**: training on (a) clean sentences, (b) augmented 1–3-word windows traceable to parent
  sentences, (c) human-attested lexicon words; a separate abstention threshold for inputs of ≤ 3 words.
  An ablation quantifies (b) and (c).
* **Calibration**: temperature scaling of the classifier scores fitted on validation data.
* **Abstention**: return `uncertain` (best guess in `forced_label`) when the calibrated probability is below
  τ, the smallest threshold giving ≤ 5% validation error among accepted inputs (separately for short and long).
  `insufficient_evidence` for text without letters; `unsupported_script` for letters of unmodelled scripts.
* **Token tagging (v2.0 tagger)**: calibrated word-model distribution × sentence prior `(1 − λ)·p_sentence + λ/6`
  × English-lexicon factor β; λ and β chosen on a synthetic validation code-mix set. Token confidences are labelled
  *heuristic*.
* **Deployed default token tagger = v1.1 decoder, mapped to the v2 labels.** On the test benchmarks the v2.0 tagger
  is worse than v1.1's word model + sentence-context decoder (synthetic code-mixed tokens and isolated words;
  RESULTS_2.0.md §1). v1.1's synthetic benchmark is biased in its favour, but not enough to explain the gap. This
  choice was made **after seeing test results**: no clean validation comparison is possible, because v1.1 was
  trained on the Dakshina dev sentences that form v2's validation split. Sentence-level decisions always come from
  v2.0; the API field `token_tagger` (`v1.1` default, `v2.0`) selects the tagger, and every response names it.
* **Explanations**: exact linear decomposition of the class score into n-gram contributions (for Complement NB,
  relative to the class-average log-weight).

### 4.2 Romanized Dravidian processing
Basic normalisation (NFC, lowercase, placeholders, elongation reduction) and a documented spelling-variant fold
(collapse repeated letters; ph→f, w→v, q→k, ck→k, z→j) applied **only** to Latin words that LID tags as Indic, so
English words are never folded. Generalisation to unseen spellings is measured on rule-perturbed test variants
(augmented, traceable to parents).

### 4.3 Code-mixing metrics (exact definitions, as implemented in `codemix.metrics_v2`)
* n = all tokens; u = language-independent tokens (numbers, punctuation, emoji, URLs, mentions) and
  mixed/unsupported tokens; N = n − u language tokens. Script variants of a language are one language;
  other_indic is one language; uncertain tokens count with their best label and are reported separately.
* **CMI** (Das & Gambäck, 2014) = 100 × (1 − max_i w_i / N).
* **M-index** (Barnett et al., 2000) = (1 − Σ p_j²) / ((k − 1) Σ p_j²), k = number of languages observed; 0 if k = 1.
* **I-index** (Guzmán et al., 2017) = switch points / (N − 1), switches counted between consecutive language
  tokens (language-independent tokens skipped).
* If N < 2, no index is computed (`status: insufficient_tokens`).

### 4.4 Transliteration
Per language, a channel P(Latin chunk | native code point) (chunks of 0–3 letters) is learned by forward–backward
EM over Dakshina training pairs with phonological constraints; a Witten–Bell character 5-gram LM is trained on the
training native words only (Wikipedia text is excluded because Dakshina test words come from it). Beam search
combines both; attested training-lexicon forms are listed first. Up to 10 candidates are returned with relative
beam scores (not probabilities). The original text is always returned unchanged next to the output.

### 4.5 Sentiment
The six v1 models (TF-IDF + LR / Linear SVM per language, DravidianCodeMix) are unchanged and still featurise
with LID v1.1 tags, which is what they were trained with; retraining them on v2 tags was not done. What LID v2
changes is the **routing** (which language model receives the text); `experiments/sentiment_v2/routing_comparison.py`
measures sentiment macro-F1 end to end with v1 routing, v2 routing and oracle routing.

Outcome (numbers in RESULTS_2.0.md §4): v2 routing does **not** improve sentiment, and is worse for Kannada.
Two causes were found by inspecting the routes. (a) The gold "language" of a DravidianCodeMix comment is the file
(thread) it came from, and some Kannada-thread comments are entirely English; v2 labels them English, which has no
sentiment model, while v1.1 was trained on such rows with the thread label. (b) A real v2 weakness: some informal
Kannada comments are routed to Tamil or, when English-dominant code-mixed, to English. **v1.1 therefore remains the
default sentiment router**; v2 routing is available as an option (`lid_version: "v2"`) for comparison.

### 4.6 Text-mining modules (experimental)
TF-IDF (background IDF from training data), YAKE (implemented from Campos et al., 2020) and TextRank (Mihalcea &
Tarau, 2004) keyphrases; LDA and NMF topics with UMass/NPMI coherence on the input; character/word TF-IDF cosine,
Jaccard and folded-spelling cosine for similarity; extractive TextRank summarisation with a redundancy filter.
Stopwords for kn/ta/ml/te are frequency-derived from Dakshina training sentences (documented as such).

## 5. Evaluation protocol
* Test data is used once, after every choice (features, classifier, hyperparameter, temperature, thresholds,
  λ, LM weight) has been fixed on validation or dev data.
* Macro-F1 is averaged over the classes present in the gold labels of the slice (the v1 code averaged over all 13
  classes; corrected values for v1 are in `experiments/results/lid_v2/v1_metrics_corrected.json`).
* Slices: native, mixed, romanized; formal (Dakshina) vs informal (DravidianCodeMix) vs English; length buckets;
  clean-label subsets; primary-language-only; unseen spelling variants; synthetic code-mixed tokens; words.
* Reported: accuracy with 95% bootstrap CI, per-class P/R/F1, macro- and weighted-F1, confusion matrices, ECE with
  reliability tables, abstention coverage and selective accuracy, latency.

## 6. Module status

| Module | Status | Why |
|---|---|---|
| 1 Language identification | COMPLETE | Implemented, integrated, tested, evaluated on held-out labelled data (no human gold set yet) |
| 2 Romanized Dravidian NLP | EXPERIMENTAL | Variant robustness measured on augmented data only |
| 3 Code-mixing analysis | EXPERIMENTAL | Token accuracy known only on synthetic data |
| 4 Transliteration | COMPLETE | Evaluated on held-out test lexicons for all four languages |
| 5 Sentiment | COMPLETE | v1 models evaluated on cleaned test split; routing comparison done; not retrained |
| 6 Emotion detection | PLANNED | No labelled multilingual emotion data in the project |
| 7 NER | PLANNED | Needs a transformer runtime + Indic NER model and labelled test data; none installed |
| 8 POS tagging | PLANNED | No POS-annotated romanized Dravidian data or validated tagger |
| 9 Keywords | EXPERIMENTAL | No labelled keyphrases |
| 10 Topic modeling | EXPERIMENTAL | Intrinsic coherence only |
| 11 Text similarity | EXPERIMENTAL | Untuned duplicate thresholds; lexical only |
| 12 Summarization | EXPERIMENTAL | No reference summaries |
| 13 Evaluation center | COMPLETE | Registry and reports generated from output files |

### Pretrained encoders (MuRIL, IndicBERT, XLM-R)
Not used in this release. The environment has no PyTorch/Transformers installation, and fine-tuning and
evaluating an encoder for LID (plus licence review and a CPU-feasible serving path) could not be done properly
before the deadline. The hardware (RTX 4060 8 GB, 16 GB RAM) is sufficient for fine-tuning a base-size encoder;
this is the first item of future work, to be compared against the v2.0 classical baseline on the same splits.

## 7. Known limitations
* No human-annotated gold set: real-world code-mixed token accuracy is unknown.
* Validation and test sets come from the same corpora as training (in-domain); chat text may differ.
* Telugu: formal Dakshina data only.
* Short inputs remain the hardest case; the detector abstains more often there by design.
* The isolated-word model is the weakest component. English words in the word data are hash-split, so very
  common words ("the", "today") can be absent from its training split, while the romanized Indic lexicons contain
  English loanwords labelled as Indic. Adding Tatoeba training-sentence words could not recover these (they belong
  to the word val/test splits and were excluded to keep that benchmark clean). In sentences, an English-lexicon
  factor (beta) compensates; shared short strings such as "nan" can still be tagged with the wrong Indic language.
  The superseded model's validation record is `experiments/results/lid_v2/train/final_word_no_en_aug.json`.
* Transliteration is context-free and word by word.
* Sentiment covers kn/ta/ml only and uses v1.1 features.

## 8. Remaining work
1. Carry out the gold annotation (two annotators, adjudication) and report gold results.
2. Collect licensed informal romanized Telugu (and more informal Kannada) data.
3. Fine-tune MuRIL/IndicBERT for LID and token tagging; compare on identical splits.
4. Retrain sentiment with LID v2 features and compare with the paired bootstrap.
5. NER / POS / emotion once labelled data and a validated model are available.

## 9. Startup and demonstration
```powershell
cd E:\ECHO
.venv\Scripts\python -m uvicorn app.main:app --app-dir backend --port 8000
npm --prefix frontend run dev          # second terminal; open http://localhost:5173/lab
```
Demonstration path: Overview (module status) → Language Detector (try `Yeno hengidiyaa`, `nan`, `ನಾನು office ಗೆ
ಹೋಗಬೇಕು`, `123 !!`) → Code-Mixing Analyzer → Transliteration Studio → Model Benchmarking → Model Registry.

## 10. Companion removal and frontend redesign (product direction change)

**Removed** (after a dependency check: no NLP module referenced any of it): `backend/companion/` (chat/voice providers,
conversation service, routes), `backend/database/` (SQLite conversations, messages, preferences, memories; used only by
the Companion), `backend/tests/test_companion.py`, provider settings in `backend/app/config.py`, the `/api/companion/*`
endpoints, `frontend/src/companion/*`, `components/Orb.tsx`, `lib/audio.ts`, Companion types and calls in `lib/api.ts`,
and the `framer-motion` and `python-multipart` dependencies. Old `/companion` URLs redirect to `/lab`.

**Kept:** every NLP engine, model, dataset and result. The language-identification engine had been shared one way
(the Companion called it); nothing in the NLP Lab depended on the Companion. The local files `database/echo.sqlite3`
(past chat history) and `backend/.env` (provider keys) are no longer read; they were left on disk for the owner to
delete.

**Frontend:** a new design system (graphite surfaces, fine borders, Inter + JetBrains Mono, violet accent), an
application shell with a collapsible grouped sidebar, breadcrumbs, a Ctrl/⌘ K command palette and a live system-status
popover, route-level code splitting (initial bundle about 300 kB; charts load only on research pages), cached metadata
requests, deep links (`?text=`), and redesigned pages: Research Dashboard, Language Detector (annotated text + token
inspector), Romanized Language Lab (analysis + spelling comparison), Code-Mixing Analyzer (token timeline), Transliteration
Studio (split panel), Model Registry with detail pages, Benchmarking Center, Dataset Explorer, Experiment History.
Emotion, NER and POS have no pages because they are not implemented.
