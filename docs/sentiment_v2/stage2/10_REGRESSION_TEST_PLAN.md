# 10. Production regression-test plan

**Goal:** prove that integrating v2 (later, after approval) changes nothing for v1 users, and that every other NLP
module is untouched.

## 10.1 Existing tests that must keep passing unchanged

| Suite | Count | Sentiment-related |
|---|---|---|
| `backend/tests/test_nlp_api.py` | 10 | exact explanation (:69), unsupported language (:85), compare + models + features (:90), samples + results (:99), validation 422s (:106) |
| `backend/tests/test_nlp_units.py` | 10 | unit tests used by the sentiment features (normalisation, script, codemix) |
| `backend/tests/test_nlp_v2.py` | 36 | module registry incl. emotion PLANNED (:256) |
| `scripts/e2e/ui_audit.mjs` | 37 checks | sentiment classify / explain / features tab (:233); unsupported message (:242); registry shows 6 sentiment cards (:275–278); benchmarks tabs (:285) |
| `frontend/src/lib/nav.test.ts`, `lab/translit.test.ts` | – | nav bans an "emotion" entry |

## 10.2 New tests (written in Stage 5 / 6; listed now)

| ID | Test | Pass condition |
|---|---|---|
| G1 | **v1 golden responses.** About 120 fixed inputs covering kn / ta / ml native, romanized, code-mixed, English, Telugu, emoji, digits, 1-word and 2000-char texts, through `/sentiment` (LR, SVM, auto, each manual language, lid v1 / v2), `/compare` and `/analyze`. Snapshot taken from **current production** before any change | Responses identical: keys, types, labels; floats within 1e-6. Only approved additive keys (report 11) differ |
| G2 | **Other modules golden.** Fixed inputs through LID v1 / v2, code-mixing v1 / v2, romanized, transliterate, keywords, topics, similarity, summarize | Identical to the snapshot |
| G3 | **Artifact integrity.** Manifest diff: v1 sentiment, LID and transliteration artifacts and `registry.json` v1 entries | Hashes unchanged |
| G4 | **Contract and malformed input.** The 15 cases in `datasets/gold/kn_sentiment_eval/contract_cases_v0.1.json`, plus `sentiment_version` / `abstain` invalid values, batch limits (0, 101 items, one blank item, one 2001-char item) | Exact status codes; batch item errors inline |
| G5 | **v2 schema.** Every v2 response has all v1 keys with v1 types, plus the new keys; `label` ∈ 4 classes only under v2 | Schema check on G1 inputs |
| G6 | **Batch = single.** For every G1 input, the batch result equals the single-call result | Identical |
| G7 | **Explanation exactness under v2** | tokens + non-token + bias = the class decision score, within 1e-3 |
| G8 | **Calibration sanity** | Probabilities sum to 1; `confidence` = max probability; `abstained` ⇔ confidence < threshold |
| G9 | **Warnings** | Each warning code is triggered by its designed input and absent on a clean in-domain input |
| G10 | **Evaluation reproducibility** | Re-running the evaluation scripts reproduces the stored metrics to 4 decimals |
| G11 | **Performance** | p95 latency of `/sentiment` v1 unchanged (±20%); v2 single ≤ 2× v1; batch of 100 ≤ 1 s; backend RSS increase ≤ 100 MB with v2 models loaded |
| U1 | **UI, v1 default** | The Sentiment page loads in v1 mode; all ui_audit checks pass; no console errors |
| U2 | **UI, v2 opt-in** | Toggle, mixed colour, abstention banner, evidence panel, batch tab; 390 px phone layout; light and dark |
| U3 | **Registry / Overview** | Overview still counts 6 v1 sentiment models. v2 models appear only in the v2 filter. The ui_audit "6 sentiment cards" check is updated **only** if v2 registry entries are approved |

## 10.3 Procedure

1. **Before any integration commit:** generate the G1 / G2 snapshots and the manifest against
   `release/nlp-lab-2.0` @ `2ad406b`, and commit them to the research branch.
2. **Every integration commit:** run 10.1 and 10.2; any diff outside approved additive keys blocks the change.
3. **Final report:** the full test output, the manifest diff and the golden-diff summary.
