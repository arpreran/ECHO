# ECHO full-platform audit (research worktree)

- **Date:** 2026-12-02
- **Audited:** `research/kn-sentiment-v2`, starting at `023f49c` (the Sentiment v2 commit after amending; reported
  earlier as `20e3478`).
- **Baseline:** the production code `2ad406b`, exported from git into a scratch folder and run side by side.
- **Not touched:** `E:\ECHO` and its server on :8000. Nothing was pushed, merged or deployed.

**Evidence folder:** `experiments/results/audit_platform_2026-12-02/`
- `golden_regression_report.json`
- `visual_text_report.json`
- `api_audit.json`, `lid_stress_test.json`, `verification.json`
- `language_matrix.json`

**The rule used throughout:** a feature counts as working only if an API test, a browser test and an evaluation
result back it. Code existing is not enough.

## 1. Module inventory

| # | Module | Engine (backend) | API | Frontend page | Models / data | Status (evidence) |
|---|---|---|---|---|---|---|
| 1 | Script identification | `script.py` (Unicode blocks, 10 native scripts + Latin) | inside every LID response | Language Detector (script profile) | rule | Working (unit tests; 200/200 per script in the live readout) |
| 2 | Language ID v1.1 | `lid.py` (13-class romanized sentence model + word model + context decoder) | `POST /language-identification` (v1) | Language Detector ("Compare v1.1"), Workbench | `models/lid/` | Working. 93.76% on 67,021 test sentences |
| 3 | Language ID v2.0 | `lid_v2.py` (calibrated, abstaining; en/kn/ta/ml/te/other_indic) | `/language-identification` (v2), `/lid/v2/info`, `/benchmarks/lid` | Language Detector, Benchmarks | `models/lid_v2/` | Working. 98.16% on 129,548 test sentences; predictions reproduce 3,000/3,000 |
| 3a | **Native-script refinement (new, research)** | `native_refine.py` (hi vs mr, ur vs sd) | `native_refine: true` on `/language-identification` | Language Detector toggle | `models/native_script/v1/` | Working, opt-in. Test sentences: hi/mr 96.7%, ur/sd 99.5% |
| 4 | Romanized processing | `normalize.py` (basic normalisation + documented spelling fold) | `POST /romanized/normalize` | Romanized Language Lab | rules | Experimental (variant robustness measured on augmented data only) |
| 5 | Code-mixing | `codemix.py` (CMI, M-index, I-index, switch points) | `POST /code-mixing` (v1, v2) | Code-Mixing Analyzer, Workbench | uses LID tags | Experimental (metric definitions unit-tested; token accuracy on synthetic data only) |
| 6 | Transliteration | `transliterate.py` (EM channel + 5-gram LM, beam search) | `POST /transliterate` (kn, ta, ml, te) | Transliteration Studio | `models/transliteration/` | Working. Top-1: kn 52.8%, ta 49.6%, ml 38.2%, te 52.8%. Context-free |
| 7 | Sentiment v1 | `sentiment.py` | `/sentiment`, `/compare`, `/analyze`, `/models`, `/models/{id}/features` | Sentiment (v1 default), Benchmarks | `models/sentiment/` (6) | Working and **unchanged** (byte-identical to baseline) |
| 7a | Sentiment v2 (research) | `sentiment_v2.py` | `sentiment_version: "v2"` on the above, `/sentiment/batch`, `/sentiment/v2/info` | Sentiment → "v2 · research" | `models/sentiment_v2/` (6) | Working, opt-in; results in `experiments/sentiment_v2_research/stage4/results/SUMMARY.md` |
| 8 | Keywords | `textmine.py` (TF-IDF, YAKE, TextRank) | `POST /keywords` | Keyword Extraction | `models/textmine/` | Experimental (no labelled keyphrases) |
| 9 | Topics | `textmine.py` (LDA, NMF + coherence) | `POST /topics` | Topic Modeling | — | Experimental (intrinsic coherence only) |
| 10 | Similarity | `textmine.py` (char/word TF-IDF cosine, Jaccard, folded) | `POST /similarity` | Text Similarity | — | Experimental (untuned thresholds) |
| 11 | Summarisation | `textmine.py` (TextRank + redundancy filter) | `POST /summarize` | Text Summarization | — | Experimental (no references) |
| 12 | Datasets | `data.py`, inventory files | `/datasets`, `/datasets/samples`, `/datasets/inventory` | Dataset Explorer | DCM (tracked), Dakshina (junction), Tatoeba, Aksharantar | Working |
| 13 | Evaluation centre | `registry.py`, result files | `/registry`, `/modules`, `/results`, `/research/v2`, `/experiments`, `/inference-log`, `/status`, `/health` | Overview, Model Registry, Benchmarks, Experiment History, Methodology | `models/registry.json` | Working. 20 artifacts with matching checksums. **The research models are not registered** (D-A6) |
| 14 | Emotion / NER / POS | — | — | none (by design) | — | PLANNED; no labelled data |

**Totals:**
- 28 API routes.
- 17 lab pages plus the landing page; 3 retired routes redirect; `/companion/*` redirects to `/lab`. The
  Companion was removed by the owner's earlier decision (docs/ECHO_NLP_LAB_2.0.md §10); that is not a regression.

## 2. Verification: what still works, compared with the baseline

| Check | Result |
|---|---|
| Golden API regression: 471 requests over every baseline endpoint, option, language and error case, baseline vs research | **469 byte-identical.** The 2 others differ only by the additive `/status` fields (`sentiment_v2_models`, `native_refine_ready`), which `/health` embeds. Now a permanent test (`backend/tests/test_platform.py`) |
| Sentiment v1 unchanged | Yes. Every v1 sentiment/compare/analyze request in the 471 is identical; `tests/test_sentiment_v2.py::test_v1_default_contract_unchanged` |
| Sentiment v2 opt-in | Yes. Only `sentiment_version: "v2"` reaches it; the UI defaults to v1 (browser test) |
| Frontend: no design or feature removed | 23 routes compared in a browser, baseline vs research. **No text present in the baseline is missing anywhere.** 18 pages pixel-identical. Differences are additive only: the Sentiment "Model generation" row, the Language Detector research toggle, live latency and inference-log entries on the Overview, and the animated landing background |
| Project API audit (`experiments/audit/api_audit.py`) | 36/36 endpoints, 27/27 validation cases, no file leaks, foreign CORS rejected; ~210 req/s single worker |
| Model/result integrity (`verify_models_and_results.py`) | 20/20 artifacts present with matching SHA-256; service loads exactly the registered files; LID v2 reproduces 3,000/3,000 stored predictions; reported metrics recompute exactly; 0 train/val/test overlap |
| LID stress test (diagnostic, 72 author-written items) | v2.0 62/72 correct (9 abstentions), v1.1 64/72. Same as at release; the known failures are listed in §5 |

## 3. 13-language support matrix

See `LANGUAGE_MATRIX.md`.
- **Romanized (English letters):** all 13 languages are implemented, with held-out evidence. LID v1.1, F1 0.90–0.97.
- **Native script:** 11 of 13 are identified by the default rule. Marathi (labelled Hindi) and Sindhi (labelled
  Urdu) were **0/200** before this audit. They now work through the opt-in research refiner.
- **Isolated words:** weak for every language (F1 0.33–0.75).
- **Everything beyond identification** (transliteration, sentiment, stopwords) covers at most 4 languages.

## 4. Implementation done in this audit (all inside the research worktree)

| Item | Why | Evidence |
|---|---|---|
| Native-script refiner: Hindi vs Marathi and Urdu vs Sindhi (char 1–5-gram TF-IDF + LR, temperature calibration, abstention with a stricter ≤3-word threshold), opt-in `native_refine` on `/language-identification` (v1 and v2), Language Detector toggle and result panel | The only way the "13 languages" target fails in native script | Held-out Dakshina test (used once): **hi/mr 96.7%** (n 9,777), **ur/sd 99.5%** (n 9,683). Short inputs: 87.1% / 94.0% raw; with abstention 72% / 98% answered at 95.6% / 94.7% accuracy. The ≤3-word threshold was added after the first test readout and is disclosed in `experiments/results/native_script/v1.json`. Research-only licence (Dakshina CC BY-SA) |
| Permanent golden regression test (471 baseline fingerprints) | Prove nothing existing changes, on every future change | `backend/tests/test_platform.py` |
| Tests for the 3 untested endpoints (`/datasets`, `/benchmarks/lid`, `/research/v2`) | No test existed | same file |
| Browser test for the refiner | Frontend evidence | `scripts/e2e/platform_ui.mjs` 10/10 |
| Full-app UI audit: 2 timing-sensitive Language Detector checks now wait for the result | Cold-server flake (80/82 once) | 82/82; a wrong result still fails |
| Presentation corrected | It claimed "13 languages, native or English letters" | Slides 2, 5, 8 now state romanized 13/13 and native 11/13 (+2 research); test count updated |

## 5. Missing features and defects (open, prioritised)

| ID | Pri | Module | Finding | Evidence | Blocker |
|---|---|---|---|---|---|
| A1 | P1 | LID default | Native Marathi and Sindhi are labelled Hindi and Urdu by default. Fixed **only** when `native_refine: true` | language_matrix.json (0/200 → refiner 96.7% / 99.5% on test) | Owner decision: make it the default (changes default responses for Devanagari/Arabic text) |
| A2 | P1 | LID v2 | Confident errors on short informal code-mixed Telugu/Tamil/Malayalam (e.g. "Naa peru Ravi." → ta, p = 0.84) | lid_stress_test.json | Data: no informal Telugu; few short informal sentences |
| A3 | P1 | Sentiment v2 | Factual Kannada read as polar 95–99% | stage4 SUMMARY.md | Human-verified native neutral data (D1, D3) |
| A4 | P2 | Word-level LID / code-mixing | Isolated-word F1 0.33–0.75 (hi 0.33, ur 0.35, pa 0.36), so token tags for those languages are unreliable; tag share on romanized sentences 0.80–0.97 | lid_results.json; language_matrix.json | More word-level data; human token gold |
| A5 | P2 | LID, code-mixing | No human-annotated gold set (tooling ready, annotation not done) | datasets/gold/lid_v2/ | Human annotators |
| A6 | P2 | Registry | Sentiment v2 and the native refiner are not in `models/registry.json`, so the Model Registry page does not show them | registry.json | Owner decision (changes the registry response and the UI's 6-card checks) |
| A7 | P2 | Sentiment v1 | `/compare` and `/analyze` ignore `lid_version` (F1, F2 of Stage 2) | Stage 1 inventory | Left unchanged because v1 must stay byte-identical; fixed in v2 |
| A8 | P2 | Coverage | Transliteration only kn/ta/ml/te; sentiment only kn/ta/ml; stopwords only kn/ta/ml/te/en | language_matrix.json | Data for the other 8 languages |
| A9 | P3 | Text mining | Keywords, topics, similarity, summaries have no labelled evaluation | registry | Labelled references |
| A10 | P3 | Romanized | Spelling fold does not merge th/t, dh/d (earlier D12) | AUDIT_2.0_DEFECTS.md | Changing it changes v1 sentiment features |
| A11 | P3 | LID v2 | Arabic script always abstains in v2 (by design: other_indic + uncertain) | language_matrix.json | Design; the refiner gives a label when requested |
| A12 | P3 | Docs/UI | Methodology page does not yet describe Sentiment v2 or the refiner | Methodology.tsx | Content update (low risk) |
| — | — | NER / POS / emotion | Not implemented | registry PLANNED | Labelled data (emotion requirements: docs/sentiment_v2/stage2/09) |

**Closed in this audit:** the presentation overclaim, the three untested endpoints, the UI-audit flake, and the
native Marathi/Sindhi gap (opt-in).

## 6. Prioritised completion roadmap

| Step | Priority | Depends on | Realistic steps | Done when |
|---|---|---|---|---|
| R1 Decide on the native refiner as default | P1 | Owner decision; licence decision (Dakshina CC BY-SA) | (a) Owner approves. (b) Set the refined label as the native decision for Devanagari/Arabic in v2 only (`other_indic` → hi/mr/ur/sd stays additive in v1). (c) Update golden fingerprints with an explicit diff list | Golden diff shows only the approved Devanagari/Arabic responses; browser tests pass |
| R2 Human evaluation data | P1 | Reviewers (T1–T5 in docs/sentiment_v2/stage3/REVIEWER_REQUIREMENTS_AND_WORKFLOW.md) | Kannada second annotation (100 items, ~2 h); verify the 184-row Kannada dev set; LID/code-mixing token gold with the existing gold tooling | Agreement reported; gold results published |
| R3 Informal Telugu + short informal text for LID | P1 | Licensed data source | Find licensed informal Telugu (and more short informal kn/ta/ml); add with the existing leakage audit; retrain v2 sentence model on train only; select on validation | Stress items for te/ta/ml improve without regressing the 129,548-sentence test |
| R4 Word-level LID for code-mixing | P2 | R2 (token gold) for honest measurement | Add word-level training pairs (Dakshina/Aksharantar lexicons are word-level); re-tune the tagger on synthetic validation; evaluate on human token gold | Isolated-word F1 and gold token accuracy reported |
| R5 Register research models | P2 | Owner decision | Add `sentiment-v2-*` and `native-refine-*` entries via `experiments/build_registry.py`, marked research; update UI-audit card counts | Registry page shows them; golden test updated with an explicit diff |
| R6 Sentiment for Telugu / more languages | P2 | Licensed labelled data | Same v2 pipeline per language; dev selection; independent test | Held-out per-language metrics |
| R7 Transliteration for hi/mr/bn/gu/pa/ur/sd/si | P3 | Dakshina lexicons exist for all 12 | Train with the existing `experiments/transliteration` pipeline; evaluate on the Dakshina test lexicons | Top-1/top-5/CER per language |
| R8 Text-mining evaluation | P3 | Labelled keyphrases or summaries | Small human-labelled sets; report P@k / ROUGE | Metrics replace "experimental" |
| R9 Methodology page update | P3 | — | Add a short section that points to the v2 and refiner results files | Page shows them; UI audit passes |
| R10 Emotion / NER / POS | P3 | Labelled data (see emotion requirements doc) | Data first; then classical baselines | PLANNED until data exists |

## 7. Test results (final run, research build on :8010; `scripts/verify_all.py`)

| Suite | Result |
|---|---|
| Backend pytest (v1, v2, platform golden, new endpoint tests, refiner) | **104/104** |
| Review tool (5 suites) | 115/115 |
| Second-annotation analysis (synthetic data) | 7/7 |
| Frontend unit tests (Vitest) | 7/7 |
| Browser: Sentiment v2 + v1 default | 26/26 |
| Browser: platform additions (refiner) | 10/10 |
| Browser: full-app audit (every page) | 82/82 |
| **Total** | **351/351** |

**Also run:**
- golden API regression 471/471 (with the documented additive fields);
- API audit 36/36 + 27/27;
- model/result verification: all pass;
- LID stress test 62/72 (diagnostic, unchanged from release);
- 23-route visual comparison: additive differences only.

## 8. Files changed in this audit (one commit on `research/kn-sentiment-v2`, local only)

| Kind | Files |
|---|---|
| Backend (new) | `backend/nlp_lab/native_refine.py` |
| Backend (changed, additive) | `backend/nlp_lab/service.py` (opt-in `native_refine`, status flag), `backend/nlp_lab/routes.py` (`LIDIn` with `native_refine: bool = False`) |
| Models (new) | `models/native_script/v1/deva.joblib`, `models/native_script/v1/arab.joblib` |
| Training / results (new) | `experiments/native_script/train_native_refine.py`, `experiments/results/native_script/v1.json` |
| Tests (new) | `backend/tests/test_platform.py`, `backend/tests/golden/baseline_2ad406b_fingerprints.json`, `scripts/e2e/platform_ui.mjs` |
| Tests (changed) | `scripts/e2e/ui_audit.mjs` (2 waits), `scripts/verify_all.py` (platform suite) |
| Frontend (changed, additive) | `frontend/src/lab/LanguageDetector.tsx` (toggle + result panel), `frontend/src/lib/api.ts` (`NativeRefinement`, optional `native_refine`) |
| Audit tooling (new) | `scripts/audit/golden_compare.py`, `scripts/audit/visual_compare.mjs`, `scripts/audit/language_matrix.py` |
| Evidence (new) | `experiments/results/audit_platform_2026-12-02/*` |
| Reports (new) | `docs/platform_audit/PLATFORM_AUDIT_2026-12-02.md`, `docs/platform_audit/LANGUAGE_MATRIX.md` |
| Presentation (updated) | `deliverables/ECHO_Project_Presentation.pptx`, `deliverables/build_presentation.py`, `deliverables/presentation_facts.json`, `deliverables/verification_log.txt`, `deliverables/screenshots/*` |

Not changed: `E:\ECHO`, the production models (v1 LID, v1 sentiment, transliteration, text mining), the datasets and
reviewed exports, the candidate, and the existing audit evidence in `experiments/results/audit/` (fresh runs were
saved separately, then the originals restored).
