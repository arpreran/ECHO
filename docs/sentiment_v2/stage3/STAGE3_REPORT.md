# ECHO Sentiment v2: Stage 3 report (baseline reproduction and evaluation-data preparation)

- **Date:** 2026-12-02
- **Branch:** `research/kn-sentiment-v2` (local only)
- **Production:** `E:\ECHO` @ `2ad406b`, untouched
- **Authority:** decisions D1–D8 (`../DECISIONS.md`), experiment plan §8.1 (E0)
- **Not done:** no model was trained or saved. The only fitting was the in-memory refit that E0 prescribes, to
  prove the training pipeline is reproducible; nothing was written to `models/`.

## 1. Baseline reproduction (E0)

Script: `experiments/sentiment_v2_research/stage3/baseline_eval.py`. Output: `stage3/results/baseline_v1.json`
plus per-row candidate predictions.

**Reproduction: exact.** For all six v1 models:
- the artifact hashes equal the production manifest;
- recomputed test accuracy, macro-P / R / F1, dev macro-F1 and confusion matrices equal the stored metadata to 4
  decimals;
- an in-memory refit of the deployed (config, C) gives **identical test predictions (100%)**;
- the batch scoring path agrees with the production `SentimentModel.predict` path on 100% of candidate rows.

### 1.1 DravidianCodeMix test (in-domain, 3-class)

| Model | n | Acc | Macro-F1 [95% CI] | Weighted-F1 | Bal. acc | ECE (LR) | Brier (LR) | Max coverage at ≤10% risk | Macro-F1, stricter cleaning |
|---|---|---|---|---|---|---|---|---|---|
| kn LR | 561 | 0.729 | 0.680 [0.634, 0.721] | 0.734 | 0.698 | 0.040 | 0.363 | 0.44 | 0.677 (n 551) |
| kn SVM | 561 | 0.752 | 0.693 [0.644, 0.736] | 0.751 | 0.689 | – | – | 0.52 | 0.687 |
| ta LR | 3,619 | 0.696 | 0.615 [0.596, 0.632] | 0.712 | 0.651 | 0.018 | 0.408 | 0.36 | 0.614 (n 3,580) |
| ta SVM | 3,619 | 0.720 | 0.615 [0.595, 0.633] | 0.726 | 0.625 | – | – | 0.52 | 0.614 |
| ml LR | 1,555 | 0.791 | 0.772 [0.748, 0.796] | 0.792 | 0.777 | 0.062 | 0.309 | 0.61 | 0.771 (n 1,545) |
| ml SVM | 1,555 | 0.783 | 0.758 [0.733, 0.780] | 0.782 | 0.753 | – | – | 0.63 | 0.757 |

- **kn test:** development-contaminated (D2), so it is reported but not a primary benchmark.
- **SVM:** has no probabilities, so calibration does not apply; coverage–risk uses the decision margin.
- **Native-script slice:** kn macro-F1 is 0.449 (LR) / 0.396 (SVM) on the 116 native test comments, against
  0.67–0.70 on romanized. For ta and ml the script gap is small.

### 1.2 Kannada candidate (PROVISIONAL: unfrozen, D1 pending)

Language forced to kn; production inference path. 3-class metrics on the 315 non-mixed rows; the 42 mixed rows are
reported separately.

| | LR | SVM |
|---|---|---|
| Strict 3-class macro-F1 [95% CI] | **0.355** [0.308, 0.406] | **0.231** [0.189, 0.273] |
| Lenient 3-class macro-F1 | 0.375 | 0.247 |
| Without the 7 owner sentences (n 350) | 0.360 | 0.233 |
| Accuracy / balanced accuracy | 0.394 / 0.434 | 0.321 / 0.359 |
| F1 negative / neutral / positive | 0.36 / 0.21 / 0.49 | 0.11 / 0.13 / 0.46 |
| **Factual-neutral rows predicted positive or negative** (73 rows) | **97.3%** | **100%** |
| Neutral recall (all 131 neutral rows) | 12.2% | 6.9% |
| Mixed rows (42) predicted as | 32 pos, 9 neg, 1 neu | 38 pos, 3 neg, 1 neu |
| ECE on the candidate (LR) | 0.226 (mean confidence 0.62, accuracy 0.39) | – |

**Per category, strict accuracy (LR / SVM):**

| Category | LR | SVM | Note |
|---|---|---|---|
| strong_positive | 0.97 | 1.00 | |
| strong_negative | 0.19 | 0.00 | LR calls 25 of 31 positive |
| neutral_factual_everyday | 0.00 | 0.00 | |
| neutral_formal | 0.00 | 0.00 | all 24 positive |
| formal_opinion | 0.50 | 0.50 | all 24 positive |
| factual_event_polarity | 0.13 | 0.00 | |
| negation | 0.33 | 0.27 | |
| contrastive | 0.50 | 0.33 | |
| mixed | 0 by construction | 0 by construction | |
| question | 0.44 | 0.28 | |
| romanized | 0.47 | 0.47 | |
| short | 0.44 | 0.28 | |
| spelling_variation | 0.56 | 0.50 | |
| code_mixed | 0.50 | 0.33 | |
| long | 0.25 | 0.17 | |

**By script (3-class macro-F1, LR):** native 0.33 (n 274), romanized 0.52 (n 31), mixed script 0.59 (n 10).

**Routing:** LID v1.1 routes 355/357 candidate rows to kn (1 romanized row to ta, 1 to `gu_rom`).

**Reading:** on native-script Kannada outside YouTube comments, v1 predicts **positive by default**. The model is
also overconfident there (ECE 0.23 against 0.04 in-domain). This confirms the Stage 1 root cause on a 357-row set:
native-script neutral and negative are too scarce in the training data.

### 1.3 IndicSentiment (supplementary, out-of-domain, **binary**, parallel across languages)

Polar macro-F1 compares only the positive and negative scores. The neutral share is a description, not accuracy.

| Language | Split (n) | LR polar macro-F1 [CI] | SVM polar macro-F1 [CI] | LR: share predicted neutral / positive |
|---|---|---|---|---|
| kn | test (998) | 0.517 [0.486, 0.547] | 0.356 [0.337, 0.375] | 0% / 88% |
| ta | test (998) | 0.510 [0.479, 0.539] | 0.397 [0.374, 0.421] | 53% / 40% |
| ml | test (998) | 0.608 [0.575, 0.637] | 0.627 [0.597, 0.657] | 16% / 30% |

Validation splits (156) give the same picture. On formal, native-script product reviews the v1 models are **near
chance for kn and ta** (balanced labels, so chance ≈ 0.5) and weak for ml. Two caveats:
- the items are translations of the same reviews, so the three rows are not independent evidence;
- this measures domain and register transfer, not in-domain quality.

## 2. Evaluation-data preparation (D1–D8)

| Decision | Done in Stage 3 | Status |
|---|---|---|
| D1 second annotator | Blind package: 70 contested rows + the 4 other disputed rows (kn-eval-0166, 0279, 0341, 0342; see open decision 3) + 26 stratified controls, shuffled under ids `kn2a-001..100`. Annotator-edition guidelines with **new** examples, checked to be far from every candidate and dev sentence. Blind mode in the review tool: the server sends only id and text. Analysis script ready, tested on synthetic exports only | **Awaiting a human annotator.** No second annotation exists |
| D2 compromised kn test | Labelled "development-contaminated" in all outputs | Done |
| D3 dev set | 184 sentences in the same 15 categories (45 pos / 47 neg / 71 neu / 21 mix; 158 native, 18 romanized, 8 mixed script). The separation check **rejected my first draft**: 13 rows duplicated or closely paraphrased candidate rows, and more were borderline. I replaced 39 rows over two passes until 0 exact, 0 text-Jaccard ≥ 0.5 and 0 gloss-Jaccard ≥ 0.8 matches remained. 5 generic gloss overlaps (0.5–0.67, e.g. "the food is not good") are listed in its build report. Overlap with every training corpus is 0 | **UNVERIFIED draft.** Not usable for model selection until a human verifies it (T2) |
| D4 span file | 218 drafted cue spans: candidate 144 (negation 83, contrast 61), dev 74. Decisions are explicit per-form tables; all scanned-but-rejected forms are listed for the verifier. Candidate spans are declared held out | **AI-drafted, UNVERIFIED** (T3) |
| D5 ta / ml workflow | Reviewer requirements, independence rules, calibration round, task-by-task workflow, acceptance criteria (`REVIEWER_REQUIREMENTS_AND_WORKFLOW.md`) | Reviewers to be recruited; no ta / ml sentences drafted |
| D6 IndicSentiment ta / ml | Downloaded (CC0) to the gitignored `datasets/downloads/`. Hashed. Audit: row-by-row parallel with kn (same English source and labels); 0 exact / near overlap with all 87,939 ta and 39,626 ml DravidianCodeMix rows (sentiment + offensive); 0 validation/test overlap | Done; used only as binary out-of-domain evidence |
| D7 warnings v2-only | API contract §7.3 and fix F3 amended | Done (design only) |
| D8 Dakshina | Licence note with the conservative ShareAlike reading. Flags that production LID and transliteration already use Dakshina, and that E5 augmentation would use a Dakshina-trained transliterator | Done; one decision needed (below) |

## 3. Validation and tests

| Check | Result |
|---|---|
| Review tool: original API suite | 38/38 (unchanged behaviour without `--task`) |
| Review tool: original browser suite | 28/28 |
| Blind task API (only id / text sent; no label, gloss, category or candidate id in the response; saves; export; foreign origin rejected; source byte-identical) | 21/21 |
| Blind task browser (no proposed panel, filters or gloss; keys; persistence after reload with a query string; no console errors) | 14/14 |
| Dev task API | 14/14 |
| Second-annotation analysis pipeline (synthetic exports only) | 7/7 |
| Integrity: all 53 Stage 2 manifest files (candidate, adjudication, reviewed exports, source, DCM, Dakshina, IndicSentiment kn, production models and results) | **byte-identical**; 16 new files recorded in `DATASET_INTEGRITY_MANIFEST_stage3.json` |
| `E:\ECHO` | no tracked change; HEAD `2ad406b` |

## 4. Remaining human-review requirements

See `REVIEWER_REQUIREMENTS_AND_WORKFLOW.md`:
- **T1:** independent Kannada annotator for the 100-item blind package (about 2 h). This blocks the v1.0 freeze.
- **T2:** verification of the 184-row dev set (about 2–3 h). This blocks Kannada model selection in Stage 4.
- **T3:** verification of the negation and contrast spans (about 2–3 h). This blocks measuring R7 detection quality.
- **T4 / T5:** Tamil and Malayalam reviewers (two per language). These block any ta / ml claim beyond DCM
  in-domain results and binary out-of-domain results.

## 5. Decisions that need the owner

1. **Stage 4 start conditions.**
   - Kannada experiments need the verified dev set (T2), because DCM dev has almost no native-script neutral text.
   - Tamil and Malayalam have their prerequisites (DCM dev for selection, a clean DCM test, IndicSentiment out of
     domain), so Stage 4 could start there now.
   - Proposal: authorise ta / ml E1–E4, E7, E8 now; start kn when T2 is done.
2. **E5 transliteration augmentation and D8.** The ECHO transliterator is Dakshina-trained. Either:
   - (a) treat E5 models as research-only; or
   - (b) evaluate a non-ShareAlike transliterator first.
   Recommendation: (a) for now.
3. **The second-annotation scope was widened from 70 to 74 disputed-or-contested rows.** I scoped D1 in Stage 2 by
   category and missed 4 disputed rows in other categories. The package now includes them as a separate role,
   still 100 items. Confirm, or ask for the 70-only version.
4. **Reviewer recruitment** for T1–T5, and who may act as reviewer B (it must not be the adjudicator).
5. **ta / ml review tool:** add the small `language` field to the review tool when T4 / T5 start (no change made
   yet).
