# ECHO NLP Lab 2.0 — Technical Audit Report

**Date:** 2026-12-01 · **Build:** `release/nlp-lab-2.0` · **Scope:** live application at http://localhost:8000/lab, repository, models, data, results.
**Evidence:** `experiments/results/audit/` (`lid_stress_test.json`, `verification.json`, `api_audit.json`), `scripts/e2e/ui_audit.mjs`
(74 interactive browser checks via the Chrome DevTools Protocol), `docs/AUDIT_2.0_DEFECTS.md` (defect list written before any fix).

## 1. Executive summary

ECHO is a working, honest, classical NLP research application. Every page is backed by a real model or algorithm;
no prediction, confidence or chart is hardcoded; published metrics were re-derived from the deployed models and match.
The engineering is in good shape after this audit's fixes (one crash path, misleading confidence wording, stale
figures, two vulnerable dependency sets, a 3x latency waste).

The weakness is the science at the edges, not the plumbing. On held-out data LID v2.0 **ties** v1.1 on accuracy
(98.2% vs 98.3% overall) — its gains are calibration (ECE halved) and abstention on short inputs. On a 72-item
diagnostic probe of realistic chat-like inputs it is correct outright on 62 (v1.1: 64), abstains on 9, and makes
3 confidently wrong calls, including an English label for an English-heavy Tamil code-mixed sentence. Telugu has no
conversational data at all; code-mixing accuracy on real text is unknown because no human gold set exists.

**Verdict:** ready for an academic demonstration and a portfolio, *if presented as what it is*: a carefully evaluated
classical baseline with documented limits, not a solved problem.

## 2. Overall completion status

| Module | Status | Basis |
|---|---|---|
| Language identification (v2.0) | **COMPLETE** | Implemented, integrated, unit + API + regression tests, evaluated on 129,548 held-out sentences; reproduces stored predictions 3,000/3,000 |
| Romanized Dravidian processing | **EXPERIMENTAL** | Works; robustness measured only on augmented variants; fold misses th/t, dh/d |
| Code-mixing analysis | **EXPERIMENTAL** | Real token tagging, exact metrics; accuracy known only on synthetic data; tagger default unsettled (§7) |
| Transliteration (kn, ta, ml, te) | **COMPLETE** | Held-out test words, top-1 38–53%, top-5 61–78% |
| Sentiment (kn, ta, ml) | **COMPLETE** | Held-out test macro-F1 0.615–0.772; explanations verified exact by test |
| Keywords / Topics / Similarity / Summarization | **EXPERIMENTAL** | Real algorithms, tested for correctness of mechanics; no labelled quality evaluation possible |
| Emotion, NER, POS | **PLANNED** | Not implemented, not shown in the UI (no labelled data, no transformer runtime) |
| Evaluation center (registry, benchmarks, datasets, experiments) | **COMPLETE** | Every number traceable to a file; 20/20 artifacts checksum-verified |
| Settings page | — | Does not exist (Companion settings were removed); not needed |

No module is FAILED.

## 3. Frontend quality assessment

* **Interactive audit:** 74/74 checks pass — all 18 routes render with content; redirects for retired routes; command
  palette (Ctrl+K, search, Enter, Escape, no-match message); sidebar collapse persists; status popover; every tool
  run with real input; tabs, filters, pagination, candidate selection, clipboard copy; error state with Retry when an
  API call is blocked; empty states; loading skeletons. **0 uncaught exceptions**; the only console error is the
  deliberate 422 in the validation check.
* **Responsive:** true 390 px (emulated phone) and 820 px (tablet) on 11 pages each — **0 px horizontal overflow**;
  mobile drawer opens and navigates.
* **Design:** cohesive graphite design system, consistent language colours, dense but legible tables, charts only where
  data exists, no decorative animation (chart animations disabled). Weaknesses: the dashboard is long; the Methodology
  page is text-heavy; 20 dev-only `react-refresh` lint warnings.
* **Accessibility:** no unnamed buttons, no unlabeled inputs, one `h1` per page (checked on 4 key pages); keyboard
  palette navigation; focus rings. Not audited: screen-reader flow, colour-contrast ratios of the smallest mono labels.
* **Fixed in this audit:** “Confident” badge → “Accepted · high/moderate/low probability” (D4); stale v1.0 figures
  removed from Methodology (D5).

## 4. NLP module functionality assessment

| Module | Real algorithm | Trained model | Loaded once | Used at inference | Dynamic output | Confidence meaning | Tests |
|---|---|---|---|---|---|---|---|
| LID v2.0 sentence | TF-IDF char 2–6 + word 1–2, Complement NB | yes (`models/lid_v2/v2.0`) | yes | yes | yes | calibrated probability (temperature scaling) | yes |
| LID tokens (default v1.1 decoder) | char n-gram LR + sentence-context decoding | yes (`models/lid`) | yes | yes | yes | heuristic, labelled as such | yes |
| Script rule | Unicode blocks | — (rule) | — | yes | yes | none shown (correct) | yes |
| Code-mixing metrics | CMI / M / I from token labels | — | — | yes | yes | n/a | hand-computed tests |
| Transliteration | EM channel + 5-gram LM + beam | yes | lazy, cached | yes | yes | relative beam score, labelled not-a-probability | yes |
| Sentiment | TF-IDF + LR / SVM | yes | yes | yes | yes | LR softmax / SVM margin, labelled | exact-explanation test |
| Keywords / topics / similarity / summaries | YAKE, TextRank, TF-IDF, LDA, NMF, cosine | resources only | yes | yes | yes | algorithm scores | yes |

Searched for and **not found**: hardcoded predictions, mock responses, placeholder pages, fake confidences, static
research charts. Unused artifacts: `models/lid_v2/baselines/v1_0_5class` (used only by the comparison experiment;
registry marks it “historical baseline, not served”) and a superseded word model kept locally (git-ignored).

## 5. Language identification stress test (diagnostic)

72 inputs (the brief's examples + 50 auditor-written), expected labels by the auditor — **a probe, not a gold set**.
File: `experiments/results/audit/lid_stress_test.json`.

| Category | n | v2.0 correct | v2.0 abstained | v1.1 correct |
|---|---:|---:|---:|---:|
| Romanized short sentence | 19 | 17 | 1 | 19 |
| Romanized short / informal | 12 | 10 | 2 | 9 |
| Spelling variants | 8 | 5 | 3 | 6 |
| Romanized long | 4 | 4 | 0 | 4 |
| Code-mixed | 10 | 8 | 0 | 8 |
| Native script / mixed script | 8 | 8 | 0 | 8 |
| English (incl. short) | 7 | 6 | 1 | 6 |
| Ambiguous single words | 4 | 4 (2 abstain) | 2 | 4 |
| **Total** | **72** | **62** | **9** | **64** |

By language: Kannada 17/17 (both systems); Tamil 12/16 (both); Malayalam 12/14 (v1.1 13/14); Telugu 11/14 (v1.1 12/14).

Failures: **confidently wrong** — “Naan college ku poren but today holiday.” → English (p 0.84; 4 of 7 words are
English); “Naa peru Ravi.” → Tamil (p 0.84; Telugu); “Exam ku padikkanum but mood illa.” → Malayalam (p 0.49; Tamil).
**Abstained** — “Saptiya?”, “Sughamano?”, “saapteeya”, “sugamano” (best guess wrong: three of four guessed Other
Indic), “Repu kaluddam.”, “ela unnavu ra”, “thanks” (best guess right). Abstentions are working as designed; the three
confident errors are real model errors.

## 6. Romanized language identification

Held-out (`comparison_report.json`, romanized clean, 66,264 sentences): v2.0 macro-F1 0.964 (v1.1 0.965), per-class
F1 en 0.950 · kn 0.968 · ta 0.965 · ml 0.962 · te 0.949 · other Indic 0.989.
**Most frequent confusions** (v2.0): te → other Indic (4.3% of Telugu; **18.6%** on 1–3-word inputs), ml → ta (2.0%;
9.6% short), ta → en (1.4%), ml → other Indic (1.9%; 11.5% short). Kannada vs Tamil confusion is small; **Telugu vs
the pooled Other-Indic class and Malayalam vs Tamil** are the main problems, worst on short inputs.
**Short vs long:** 1–3 words 86.7% forced / 92.9% when accepted (abstains on 14%); 8+ words 99.5%.
**Normalisation:** the spelling fold is *not* applied inside LID (character n-grams see raw text), so it cannot destroy
LID distinctions; it is used for sentiment features and variant keys. It does not merge th/t or dh/d (D12).
Unseen spelling variants (augmented): v2.0 89.0%, v1.1 88.8%.

## 7. Code-mixing evaluation

Token outputs are model-generated (word model + sentence-context decoding); only native-script tokens (Unicode rule)
and punctuation/digits/URLs (token type) are rule-labelled — by design. Offsets are verified by test to index the
original text. CMI, M-index and I-index were checked against hand computation (tests `test_metrics_v2_*`); edge cases
(fewer than 2 language tokens → no index; monolingual → 0; `other_indic` counted as one language) are explicit.
**Token P/R/F1 is reported only on synthetic data** (v1.1 tagger 93.8%, v2.0 85.4% accuracy) because no human gold set
exists. On 7 auditor-labelled real code-mixed sentences the agreement is the reverse (v2.0 82.9%, v1.1 74.5%) — too few
to act on, but enough to say the default-tagger choice is **unsettled** until the gold set exists.

## 8. Sentiment evaluation

Held-out macro-F1 (cleaned DravidianCodeMix test): Kannada LR 0.680 / SVM 0.693 (n=561); Tamil 0.615 / 0.615 (n=3,619);
Malayalam 0.772 / 0.758 (n=1,555). Explanations decompose scores exactly (test). Routing with LID v2.0 is not better
than v1.1 (routing accuracy 94.2% vs 95.8%; Kannada 80.8% vs 94.1%), partly because DravidianCodeMix's language label is
the thread, not the text; v1.1 stays the default router. Out-of-scope languages (Telugu, English) are refused with an
explanation rather than forced through a wrong model. Domain is YouTube movie comments only.

## 9. Additional modules

Keywords (TF-IDF with background IDF, YAKE, TextRank): candidates respect sentence boundaries and stopwords (tested);
ranking quality not measurable without labels. Topics (LDA/NMF): distributions sum to 1, coherence reported; **a crash
on stopword-only input was fixed (D1)**. Similarity: lexical only — the UI says so; duplicate thresholds are untuned.
Summarization: extractive, verbatim, ordered, redundancy-filtered (tested); no ROUGE (no references). Emotion, NER, POS:
not implemented and not claimed.

## 10. Model registry audit

14 registered models, all **trained in this project** (no downloaded pretrained weights; no IndicBERT/MuRIL/XLM-R or any
transformer library is installed). 20/20 artifacts exist with matching SHA-256; the running service loads exactly the
registered files for every served model; all LID v2 classes map into the documented 6-label space; sentiment classes are
negative/neutral/positive. `lid-v1.0` is registered and intentionally not served. Note: the registry's synthetic token
metric for `lid-v2.0` describes the v2.0 tagger, while the default tagger is v1.1 (stated in the registry text).

## 11. Old versus new comparison (same test data)

| Slice (n) | v1.0 | v1.1 | v2.0 |
|---|---|---|---|
| All (129,548) | 67.0% | 98.3% | 98.2% |
| Romanized clean, macro-F1 (66,264) | 0.649 | 0.965 | 0.964 |
| 1–3 words, clean (6,245) | 65.8% | 85.9% | 86.7% (92.9% accepted) |
| Informal DravidianCodeMix (4,571) | 95.0% | 94.2% | 92.2% |
| ECE, romanized clean | 0.0595 | 0.0116 | **0.0054** |

Verified: accuracy, macro-F1 and weighted-F1 recomputed with scikit-learn from the stored predictions match the report;
re-running the deployed model reproduces 3,000/3,000 sampled stored predictions (labels and abstentions); 0
train/val/test key overlap; 0 test sentences in v1.1's training data; macro-F1 averaged over gold-present classes (the
v1 bug is fixed and its corrected values preserved separately). Historical results are untouched.

## 12. Dataset quality report

| Language | Romanized sentences (all splits) | Conversational (DravidianCodeMix) | Real 1–3-word training sentences |
|---|---:|---:|---:|
| Kannada | 14,215 | 4,243 | 901 |
| Tamil | 43,065 | 33,154 | 692 |
| Malayalam | 19,409 | 9,462 | 651 |
| **Telugu** | **9,901** | **0** | 565 |
| English | 61,489 (Tatoeba) | — | 2,621 |

Licences: Dakshina CC BY-SA 4.0, Aksharantar CC BY / CC0, DravidianCodeMix CC BY 4.0, Tatoeba CC BY 2.0 FR. Duplicates
removed: 1,608 train / 240 test / 21 val within-split, 1,096 test and 348 val leaked keys, 91 cross-language conflicts.
Quality flags: 4,653 English-lexicon-only rows labelled Indic (excluded from training). **Underrepresented:** Telugu
(formal only), conversational Kannada, short real inputs. A few degenerate 1–2-letter test items (“O”, “M.”). No human
gold annotations exist; none were fabricated.

## 13. Backend and API audit

36/36 endpoints return 200 on valid input; 27/27 validation cases behave correctly (empty, whitespace, 2,000/2,001
chars, missing field, wrong type, invalid enums, non-JSON, size limits for keywords/topics/similarity, emoji, control
characters). Fixed: topics 500 → 422 (D1); unknown `/api` POST 405 → 404 (D8). Companion removal is complete: no
companion modules, routes, settings, tests or dependencies remain; `/api/companion/*` returns 404 for every method.

## 14. Performance report

| Operation | p50 before | p50 after |
|---|---:|---:|
| Language ID v2 | 15.0 ms | **4.9 ms** |
| Code-mixing v2 | 14.2 ms | **3.8 ms** |
| Language ID v1 | 3.5 ms | 3.4 ms |
| Transliteration (5 words) | 9.4 ms | 9.6 ms |
| Sentiment | 6.8 ms | 7.0 ms |
| Language ID v2, 2,000 chars | 47.2 ms | 37.1 ms |

Cause of the fix: sklearn multiplied the sparse input by a transposed, non-contiguous 800k × 6 weight view (9 ms);
a contiguous copy gives bit-identical scores in about 0.1 ms. Throughput: about **200 req/s** on one worker with
keep-alive clients; 133 req/s with 32 concurrent clients; 0 errors. (An earlier figure of ~21 req/s came from the load
generator opening a new TCP connection per request, ~135 ms each on Windows — a client artefact.) Cold start 9.8 s.
Memory: ~0.9 GB working set, ~1.9 GB private per worker. GPU: not used (linear models); the RTX 4060 is relevant only
for future encoder fine-tuning.

## 15. Security findings

* Dependencies: **fixed** — react-router 7.18.4 → 7.18.7 (high advisories), vitest 3 → 5 (critical tinypool, dev-only),
  FastAPI 0.115.12 / Starlette 0.46.2 → 0.165.0 / 1.10.0 (multiple PYSEC advisories). Now `npm audit`: 0;
  `pip-audit`: no known vulnerabilities.
* Static-file traversal probes (`..%2f`, `%2e%2e`, `/backend/.env`, `/.git/config`) return the SPA shell or 404, never file
  content. Foreign-origin CORS is refused. No file uploads exist. Inputs are size-limited. No debug mode.
* `backend/.env` (old provider keys) and `database/echo.sqlite3` (old chat history) remain on disk, unused, git-ignored
  and Docker-ignored — **delete them** before sharing the machine or the folder.
* `/docs` (OpenAPI UI) is exposed — fine for a local research tool; disable for a public deployment if desired.

## 16. Test execution report

| Suite | Total | Passed | Failed | Skipped |
|---|---:|---:|---:|---:|
| Backend pytest (unit, API, model loading, regression, data integrity) | 69 | 69 | 0 | 0 |
| Frontend vitest | 7 | 7 | 0 | 0 |
| End-to-end browser (`scripts/e2e/ui_audit.mjs`) | 74 | 74 | 0 | 0 |
| Type-check / lint | — | pass / 0 errors (20 dev-only warnings) | — | — |

The first e2e run reported 5 failures; all five were harness errors (assertions on CSS-uppercased text, a wrong token
index), each confirmed by a direct probe before the harness was corrected. No product test was weakened. New tests:
16 backend regressions (D1, D7, D8, LID long/native regressions, registry checksums).

## 17. Issues fixed

D1 topics crash · D3 dependency vulnerabilities · D4 misleading “Confident” badge · D5 stale figures · D7/latency
(3.1x faster LID v2, bit-identical) · D8 405 → 404 · D14 e2e suite in repo · audit runs indexed in Experiment History.
Not changed on purpose: model behaviour (D2), tagger default (D6), fold rules (D12), datasets (D11).

## 18. Remaining limitations

No human gold set; Telugu formal-only; confidently wrong calls on English-heavy code-mixed and some Telugu inputs;
Other-Indic absorbs uncertain short words; Malayalam/Tamil confusion on short inputs; sentiment limited to three
languages and one domain; text-mining quality unmeasured; Emotion/NER/POS absent; one worker by default.

## 19. Academic demonstration readiness — **Ready, with framing**

Strengths to show: leakage-free evaluation, corrected macro-F1, calibration and abstention, old-vs-new on identical data,
exact explanations, every number traceable. Say plainly: v2.0 ties v1.1 on accuracy; its contribution is calibration,
abstention and evaluation rigour; real code-mixed accuracy awaits the gold set. Demo inputs that show the system
honestly: one confident success, one abstention (`nan`), one known failure (`Naa peru Ravi.`).

## 20. Portfolio readiness — **Ready**

Clean architecture, typed frontend, documented API, reproducible experiment scripts, 150 automated checks, clean
dependency audit, honest README. Before publishing: delete the local `.env`/SQLite files, redeploy the hosted demo
(it still serves an older build), and add 2–3 screenshots to the README.

## 21. Recommended future research

1. Complete the two-annotator gold set (tooling ready) and settle the token-tagger default on it.
2. Collect licensed conversational Telugu and Kannada; add real short messages.
3. Split “Other Indic” handling for short inputs (or raise its abstention threshold) — evaluate on validation.
4. Fine-tune MuRIL / IndicBERT on identical splits (RTX 4060 is sufficient for base models) and compare with the
   calibrated classical baseline, including latency.
5. Matrix-language identification for code-mixed sentences (the English-majority failure mode).
6. Retrain sentiment on v2 features; add labelled NER/emotion only with real annotations.

## 22. Commands

```powershell
cd E:\ECHO
.venv\Scripts\pip install -r backend\requirements.txt
npm --prefix frontend install
npm --prefix frontend run build
.venv\Scripts\python -m uvicorn app.main:app --app-dir backend --port 8000      # open http://localhost:8000/lab
# development frontend instead: npm --prefix frontend run dev  -> http://localhost:5173/lab
# tests
.venv\Scripts\python -m pytest -c backend\pytest.ini --rootdir backend backend\tests
npm --prefix frontend test
node scripts\e2e\ui_audit.mjs
```
