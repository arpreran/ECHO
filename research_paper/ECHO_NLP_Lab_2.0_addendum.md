# Addendum: ECHO NLP Lab 2.0 — calibrated, abstaining language identification for romanized Dravidian text

_This addendum extends `ECHO_NLP_Lab_paper.md` (which describes v1.0). The methods text is fixed; every number below is generated from experiment output files by `experiments/make_results_doc.py`._

## A1. Problem and objectives
The deployed v1.1 system classified Latin-script text into 13 fine classes, reported uncalibrated probabilities, forced a language on every input, and was weakest exactly where chat text lives: 1–3-word messages. Its evaluation code also averaged per-subset macro-F1 over classes absent from the subset. Objectives of 2.0: (O1) a five-language label space (en, kn, ta, ml, te) plus other Indic, with script reported separately; (O2) leakage-free, provenance-tracked splits; (O3) a model selected on validation data from a benchmark of feature sets and classifiers; (O4) calibrated probabilities and validation-chosen abstention; (O5) a dedicated short-input strategy; (O6) token-level tagging with offsets and documented code-mixing indices; (O7) transliteration to native script; (O8) a like-for-like comparison with v1.0, v1.1 and langid.py.

## A2. Data
Dakshina v1.0 (CC BY-SA 4.0), Aksharantar (CC BY / CC0), DravidianCodeMix-2020 (CC BY 4.0) and Tatoeba (CC BY 2.0 FR). Upstream splits are kept; normalised-key de-duplication removes train/validation/test overlap; keys labelled with two languages are dropped; rows whose label describes the comment thread rather than the text are flagged. Augmented (short windows, spelling variants) and synthetic (code-mixed) sets are stored separately with parent ids. No human-annotated gold set has been completed; the annotation protocol and tooling are released.

## A3. Method
Native script is decided by a Unicode rule. Latin text is represented by word-bounded character n-gram TF-IDF, word n-gram TF-IDF, or their concatenation; Logistic Regression, Linear SVM and Complement Naive Bayes are compared. Training data combine clean sentences, augmented 1–3-word windows and human-attested lexicon words. Scores are temperature-scaled on validation data; the system abstains below a validation-chosen threshold (at most 5% error among accepted validation inputs), separately for short inputs. Tokens combine a calibrated word model with a sentence prior and an English-lexicon factor (weights chosen on synthetic validation data). Transliteration uses a constrained EM-learned character channel and a character 5-gram LM in a beam search.

## A4. Results

## 1. Language identification: old versus new

Test split: 129,548 sentences (cleaned, de-duplicated, no train/val/test overlap by normalised text). Label space: en, kn, ta, ml, te, other_indic. Systems: **v1.0** — historical 5-class (en, kn, ta, ml, hi) system, commit 5869594; **v1.1** — deployed 13-class system up to NLP Lab 2.0 (commit fde4874); **langid** — off-the-shelf langid.py 1.1.6 (reference); **v2.0** — NLP Lab 2.0: 6-class sentence model + abstention + word model with sentence context.

Accuracy / macro-F1 (macro-F1 averaged over the gold classes present in the slice). 95% bootstrap CIs for accuracy are in the JSON report.

| Slice | n | v1.0 | v1.1 | langid | v2.0 | v2.0 abstains | v2.0 acc. on accepted |
|---|---:|---|---|---|---|---:|---:|
| All test sentences | 129,548 | 67.0% / 0.681 | 98.3% / 0.972 | 49.1% / 0.612 | 98.2% / 0.966 | 8.7% | 98.7% |
| Native script | 59,333 | 56.8% / 0.727 | 100.0% / 1.000 | 97.1% / 0.996 | 100.0% / 1.000 | 16.1% | 100.0% |
| Mixed script | 1,886 | 72.4% / 0.644 | 99.7% / 0.996 | 96.5% / 0.985 | 99.7% / 0.996 | 10.3% | 99.7% |
| Romanized, clean labels | 66,264 | 76.6% / 0.649 | 97.7% / 0.965 | 6.2% / 0.080 | 97.7% / 0.964 | 1.3% | 98.4% |
| Romanized formal (Dakshina) | 59,261 | 72.5% / 0.556 | 96.8% / 0.950 | 0.0% / 0.000 | 96.6% / 0.954 | 2.5% | 97.9% |
| Romanized informal (DravidianCodeMix) | 4,571 | 95.0% / 0.934 | 94.2% / 0.930 | 0.0% / 0.000 | 92.2% / 0.909 | 0.7% | 92.6% |
| English (Tatoeba) | 4,497 | 98.1% / 0.990 | 98.4% / 0.992 | 91.5% / 0.956 | 99.9% / 1.000 | 0.2% | 100.0% |
| 1–3 words, clean | 6,245 | 65.8% / 0.543 | 85.9% / 0.806 | 21.3% / 0.106 | 86.7% / 0.815 | 14.0% | 92.9% |
| Single word, clean | 908 | 43.6% / 0.340 | 69.0% / 0.512 | 1.1% / 0.008 | 65.4% / 0.493 | 39.8% | 79.2% |
| 8+ words | 44,973 | 78.5% / 0.648 | 99.6% / 0.992 | 2.5% / 0.054 | 99.5% / 0.984 | 0.0% | 99.5% |
| Primary five languages, clean | 28,067 | 80.9% / 0.713 | 95.9% / 0.968 | 14.7% / 0.133 | 95.8% / 0.966 | 1.9% | 96.9% |

Native- and mixed-script abstentions are Arabic-script sentences (Urdu, Sindhi): Arabic script is labelled other_indic but flagged uncertain by design, because Arabic and Persian are not distinguished.


Calibration (expected calibration error, romanized clean slice, 10 equal-width bins): v1.0 0.0595; v1.1 0.0116; v2.0 0.0054.

### Short inputs (augmented windows)

AUGMENTED: contiguous 1-3 word windows cut from clean test sentences (one per sentence, seed 44); label = parent sentence label; windows of Indic sentences made only of English-lexicon words were dropped. These are not natural short messages.

| System | accuracy | macro-F1 | ECE |
|---|---:|---:|---:|
| v1.1 | 87.7% | 0.824 | 0.0060 |
| v2.0 | 91.6% | 0.878 | 0.0357 |

| Window length | n | v1.1 acc. | v2.0 acc. | v2.0 coverage | v2.0 acc. on accepted |
|---|---:|---:|---:|---:|---:|
| 1 | 19,563 | 80.4% | 87.3% | 81.4% | 95.2% |
| 2 | 22,190 | 88.5% | 92.3% | 91.7% | 95.7% |
| 3 | 21,014 | 93.6% | 95.0% | 96.1% | 96.8% |

### Token level, spelling variants and words

| System | synthetic code-mix token acc. | token macro-F1 | CMI mean abs. error | spelling-variant acc. | word-level acc. (human-attested, single label) |
|---|---:|---:|---:|---:|---:|
| v1.0 | 78.5% | 0.682 | 4.2 | 73.6% | 59.0% |
| v1.1 | 93.8% | 0.943 | 3.63 | 88.8% | 81.5% |
| langid | — | — | — | 15.1% | — |
| v2.0 | 85.4% | 0.879 | 8.08 | 89.0% | 78.3% |

Synthetic code-mix: Dakshina test sentences with ~30% of words replaced by held-out English words (gold labels by construction). v1.1's decoder thresholds were tuned on sentences built the same way from the same test sentences, which favours v1.1.

**Consequence for deployment:** the v2.0 row above is the v2.0 token tagger. Because it is below v1.1 on both token-level benchmarks, the application's default token tagger is the v1.1 decoder mapped to the v2 labels (sentence-level decisions remain v2.0). This choice was made after seeing these test results; no uncontaminated validation comparison exists (v1.1 was trained on the sentences that form v2's validation split). The v2.0 tagger stays selectable (`token_tagger: "v2.0"`).

## 2. LID v2 model selection (validation data only)

Rule: mean of validation macro-F1 on real sentences and on augmented short windows; test data never used.

| Features | Classifier | # features | val macro-F1 (sentences) | val macro-F1 (short windows) | selection score |
|---|---|---:|---:|---:|---:|
| char26+word12 | complement_nb | 802,763 | 0.9600 | 0.8741 | 0.9170 |
| char26 | linear_svm | 507,184 | 0.9686 | 0.8622 | 0.9154 |
| char25+word12 | complement_nb | 545,038 | 0.9570 | 0.8703 | 0.9136 |
| char26+word12 | linear_svm | 802,763 | 0.9685 | 0.8567 | 0.9126 |
| char25 | linear_svm | 249,459 | 0.9685 | 0.8551 | 0.9118 |
| char26+word12 | logreg | 802,763 | 0.9680 | 0.8517 | 0.9099 |
| char25+word12 | linear_svm | 545,038 | 0.9674 | 0.8521 | 0.9098 |
| char26 | logreg | 507,184 | 0.9682 | 0.8514 | 0.9098 |
| char25+word12 | logreg | 545,038 | 0.9662 | 0.8464 | 0.9063 |
| char25 | logreg | 249,459 | 0.9659 | 0.8456 | 0.9058 |
| char26 | complement_nb | 507,184 | 0.9476 | 0.8453 | 0.8964 |
| char25 | complement_nb | 249,459 | 0.9353 | 0.8207 | 0.8780 |
| word12 | complement_nb | 295,579 | 0.9353 | 0.7696 | 0.8524 |
| word12 | linear_svm | 295,579 | 0.9147 | 0.7088 | 0.8117 |
| word12 | logreg | 295,579 | 0.9129 | 0.7010 | 0.8070 |

Selected: **char26+word12 + complement_nb**, hyperparameter 0.03 (sweep: {"0.03": 0.918, "0.1": 0.917, "0.3": 0.915}); temperature T = 1.5102; abstention thresholds {'short': 0.509, 'long': 0.2599} (uncertain if calibrated max probability < tau (tau: smallest value with validation error <= 5% among accepted inputs; separate tau for inputs of <= 3 words)).

Short-text strategy ablation (selected configuration, validation macro-F1):

| Training data | rows | sentences | real 1–3-word sentences | short windows |
|---|---:|---:|---:|---:|
| real_only | 142,426 | 0.9578 | 0.7904 | 0.8695 |
| real+windows | 272,328 | 0.9573 | 0.7891 | 0.8709 |
| real+lex | 284,526 | 0.9599 | 0.8172 | 0.8705 |
| real+windows+lex | 414,428 | 0.9600 | 0.8218 | 0.8741 |

Word model: char15 + linear_svm (validation macro-F1 per classifier: logreg 0.6749, linear_svm 0.6806, complement_nb 0.6222).

Token context weight λ (validation synthetic code-mix, token macro-F1): lambda=0.0,beta=1.0: 0.793, lambda=0.0,beta=3.0: 0.794, lambda=0.0,beta=10.0: 0.795, lambda=0.0,beta=30.0: 0.796, lambda=0.0,beta=100.0: 0.797, lambda=0.0,beta=300.0: 0.798, lambda=0.0,beta=1000.0: 0.798, lambda=0.1,beta=1.0: 0.851, lambda=0.1,beta=3.0: 0.853, lambda=0.1,beta=10.0: 0.854, lambda=0.1,beta=30.0: 0.855, lambda=0.1,beta=100.0: 0.855, lambda=0.1,beta=300.0: 0.855, lambda=0.1,beta=1000.0: 0.855, lambda=0.2,beta=1.0: 0.864, lambda=0.2,beta=3.0: 0.865, lambda=0.2,beta=10.0: 0.866, lambda=0.2,beta=30.0: 0.866, lambda=0.2,beta=100.0: 0.867, lambda=0.2,beta=300.0: 0.867, lambda=0.2,beta=1000.0: 0.867, lambda=0.3,beta=1.0: 0.867, lambda=0.3,beta=3.0: 0.868, lambda=0.3,beta=10.0: 0.869, lambda=0.3,beta=30.0: 0.869, lambda=0.3,beta=100.0: 0.869, lambda=0.3,beta=300.0: 0.869, lambda=0.3,beta=1000.0: 0.869, lambda=0.5,beta=1.0: 0.859, lambda=0.5,beta=3.0: 0.859, lambda=0.5,beta=10.0: 0.860, lambda=0.5,beta=30.0: 0.860, lambda=0.5,beta=100.0: 0.860, lambda=0.5,beta=300.0: 0.860, lambda=0.5,beta=1000.0: 0.860, lambda=0.7,beta=1.0: 0.842, lambda=0.7,beta=3.0: 0.843, lambda=0.7,beta=10.0: 0.843, lambda=0.7,beta=30.0: 0.843, lambda=0.7,beta=100.0: 0.843, lambda=0.7,beta=300.0: 0.843, lambda=0.7,beta=1000.0: 0.843; selected λ = 0.3.

Latency (CPU): batch 0.243 ms/text; single request p50 11.12 ms, p95 28.95 ms.

### Notes

- v1.0 cannot output Telugu (te) and has no Telugu-script rule: its te recall is 0 by design.
- Single-class subsets (e.g. Tatoeba) have macro-F1 = F1 of that class.
- conf = model probability of the predicted v2 class (13 v1 classes summed into 6); 1.0 for script-rule decisions.
- codemix_synthetic is SYNTHETIC; v1.1's decoder thresholds were tuned (experiments/context_lid.py) on code-mixed sentences built from the same Dakshina test sentences, which favours v1.1 slightly.
- Word-level English test strings were in v1's English vocabulary source (Tatoeba counts) only through the train hash split; test strings are unseen by v1 for English.
- v2.0 'pred' is the best guess (forced_label); its abstention is reported as flagged_share / accuracy_unflagged.
- v1 'uncertain' is v1's own flag (probability < 0.6 or single word); it is not an abstention threshold tuned on validation data.
- Telugu test data is formal Dakshina text only; no informal Telugu test data exists in ECHO.
- No human-annotated gold set exists yet; see datasets/gold/lid_v2/.

## 3. Transliteration

| Language | test words | top-1 | top-5 | CER | Aksharantar sample top-1 |
|---|---:|---:|---:|---:|---:|
| kn | 5,013 | 52.8% | 75.4% | 0.140 | 52.0% |
| ta | 6,833 | 49.6% | 69.2% | 0.178 | 45.3% |
| ml | 5,561 | 38.2% | 61.1% | 0.215 | 36.8% |
| te | 5,726 | 52.8% | 77.6% | 0.138 | 47.9% |

Dakshina test lexicon words are native words unseen in training; an input is correct if a candidate matches any attested native form.

## 4. Sentiment with LID v1 vs v2 routing

Cleaned DravidianCodeMix test split, 5,735 comments. Routing accuracy: v1.1 95.8%, v2.0 94.2%.

| Model | oracle language macro-F1 | LID v1.1 routing | LID v2.0 routing |
|---|---:|---:|---:|
| logreg | 0.6776 | 0.6672 | 0.6659 |
| linear_svm | 0.6792 | 0.6714 | 0.6677 |

Routing accuracy by language — v1.1: {"kn": 0.9412, "ta": 0.9522, "ml": 0.9775}; v2.0: {"kn": 0.8075, "ta": 0.9569, "ml": 0.9563}.

- macro-F1 over negative/neutral/positive (all present); 'no_prediction' counts as an error.
- Gold language = the DravidianCodeMix file the comment came from (the thread's language), not the language of the text: some 'Kannada' comments are entirely English, which LID v2 labels en.
- Deployed sentiment models are unchanged; only the routing LID differs.


## A5. Comparative analysis (v2.0 versus v1.1)

| Slice | Δ accuracy (v2.0 − v1.1) | Δ macro-F1 | v1.1 accuracy 95% CI | v2.0 accuracy 95% CI |
|---|---:|---:|---|---|
| All test sentences | -0.11 pp | -0.0064 | 98.2%–98.3% | 98.1%–98.2% |
| Native script | +0.00 pp | +0.0000 | 100.0%–100.0% | 100.0%–100.0% |
| Mixed script | +0.00 pp | +0.0000 | — | — |
| Romanized, clean labels | +0.02 pp | -0.0011 | 97.5%–97.8% | 97.6%–97.8% |
| Romanized formal (Dakshina) | -0.19 pp | +0.0038 | — | — |
| Romanized informal (DravidianCodeMix) | -2.03 pp | -0.0212 | 93.5%–94.8% | 91.4%–92.9% |
| English (Tatoeba) | +1.49 pp | +0.0076 | — | — |
| 1–3 words, clean | +0.82 pp | +0.0088 | 85.1%–86.6% | 85.8%–87.4% |
| Single word, clean | -3.63 pp | -0.0195 | — | — |
| 8+ words | -0.15 pp | -0.0072 | 99.6%–99.7% | 99.4%–99.6% |
| Primary five languages, clean | -0.08 pp | -0.0021 | 95.7%–96.1% | 95.6%–96.1% |

v2.0 accuracy counts its best guess even when it abstains; selective accuracy is in Section A4.

## A6. Error analysis

Most frequent v2.0 confusions (romanized clean): te → other_indic: 201 (4.3% of gold te); other_indic → en: 184 (0.5% of gold other_indic); ml → ta: 116 (2.0% of gold ml); ta → en: 111 (1.4% of gold ta); ml → other_indic: 110 (1.9% of gold ml); other_indic → ta: 77 (0.2% of gold other_indic).

Most frequent v2.0 confusions (1–3-word clean): te → other_indic: 116 (18.6% of gold te); other_indic → en: 77 (3.2% of gold other_indic); other_indic → ta: 68 (2.8% of gold other_indic); ml → other_indic: 60 (11.5% of gold ml); ta → other_indic: 51 (7.8% of gold ta); ml → ta: 50 (9.6% of gold ml).

Per-class F1, v2.0, romanized clean: en 0.950 (n=4,497), kn 0.968 (n=5,256), ta 0.965 (n=7,985), ml 0.962 (n=5,672), te 0.949 (n=4,657), other_indic 0.989 (n=38,197).

## A7. Limitations
- No human-annotated gold data; code-mixed token accuracy is measured on synthetic sentences only.
- Validation and test data are in-domain (same corpora as training); informal chat may differ.
- No informal romanized Telugu exists in the data.
- Transliteration is context-free; top-1 accuracy leaves many words to the alternatives.
- Pretrained encoders (MuRIL, IndicBERT, XLM-R) were not evaluated in this release; this is proposed, not completed.

## A8. Future work (proposed, not performed)
Complete the two-annotator gold set and report gold results; collect licensed informal Telugu and Kannada; fine-tune a multilingual encoder on identical splits; retrain sentiment with v2 language features; add NER, POS and emotion only once labelled data exist.

## A9. Additional references
- Barnett, R. et al. (2000). The LIDES Coding Manual. International Journal of Bilingualism 4(2).
- Campos, R. et al. (2020). YAKE! Keyword extraction from single documents using multiple local features. Information Sciences 509.
- Das, A. and Gambäck, B. (2014). Identifying languages at the word level in code-mixed Indian social media text. ICON.
- Guo, C. et al. (2017). On calibration of modern neural networks. ICML.
- Guzmán, G. et al. (2017). Metrics for modeling code-switching across corpora. Interspeech.
- Madhani, Y. et al. (2023). Aksharantar: Open Indic-language transliteration datasets and models for the next billion users. Findings of EMNLP.
- Mihalcea, R. and Tarau, P. (2004). TextRank: Bringing order into texts. EMNLP.
- Rennie, J. et al. (2003). Tackling the poor assumptions of naive Bayes text classifiers. ICML.
