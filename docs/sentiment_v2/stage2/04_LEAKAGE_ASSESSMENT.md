# 4. Leakage and split-integrity assessment

- **Script:** `experiments/sentiment_v2_research/stage2/leakage_audit.py`. It is read-only and runs in about 20 s.
- **Output:** `experiments/sentiment_v2_research/stage2/results/leakage_audit.json`
- **Normalisation:** NFC, joiners removed, lower case, letters/marks/digits only, runs of more than 2 repeated
  characters cut to 2.
- **Near duplicate:** character 5-gram Jaccard ≥ 0.8. The search is approximate: each query is compared with rows
  that share one of its 10 rarest 5-grams.

## 4.1 Candidate vs every corpus a v2 model could train or tune on: clean

| Corpus | Rows | Exact | Near (≥0.8) | Similar (0.5–0.8) | Max J |
|---|---|---|---|---|---|
| DCM sentiment kn train / dev / test (all raw rows incl. mixed, not-kn) | 6,136 / 767 / 768 | 0 / 0 / 0 | 0 / 0 / 0 | 3 / 0 / 1 | 0.74 |
| DCM sentiment ta, ml (all splits) | 63,636 | 0 | 0 | 0 | 0.28 |
| DCM offensive kn train / dev / test | 6,217 / 777 / 778 | 0 | 0 | 2 / 2 / 0 | 0.74 |
| Dakshina kn dev / test, native + romanized | 20,000 | 0 | 0 | 0 | 0.30 |
| IndicSentiment kn validation / test | 156 / 1,000 | 0 | 0 | 0 | 0.30 |

- **The 4 "similar" DCM matches are generic short phrases.** For example, `ತುಂಬಾ ಚೆನ್ನಾಗಿದೆ` ("very good") is
  similar to `ತುಂಬಾ ಚೆನ್ನಾಗಿದೆ ಸಾರ್`, and both are positive. These are common expressions, not copied items.
- **No two candidate sentences have Jaccard ≥ 0.6.** The negation and contrast minimal pairs differ enough not to
  count as duplicates.

## 4.2 DravidianCodeMix split integrity (after the production cleaning)

The production cleaning already removed:
- conflicting duplicates: kn 48, ta 48, ml 133;
- within-split duplicates: kn 184, ta 226, ml 441;
- exact cross-split leakage: kn 36, ta 106, ml 249.

What remains under the stronger normalisation:

| Lang | Test rows also in train (label conflicts) | Dev rows also in train (conflicts) | Test near-dups of train, not exact (conflicts) | Test rows |
|---|---|---|---|---|
| kn | 5 (0) | 11 (2) | 5 (1) | 561 |
| ta | 7 (2) | 13 (3) | 32 (5) | 3,619 |
| ml | 4 (0) | 5 (0) | 6 (0) | 1,555 |

**Assessment:** residual leakage is at most 1.8% of test (kn 10/561, ta 39/3,619, ml 10/1,555). That is too small
to explain the published scores, but large enough to matter for small differences between models. v2 will apply
this stronger key in its cleaning, as a versioned `clean_for_sentiment_v2` in the research code. The baseline is
reported on **both** the original and the stricter test set, so the comparison stays like-for-like.

## 4.3 DravidianCodeMix offensive files: severe leakage risk if ever used

The offensive-language files contain the same comments as the sentiment files, **split differently**:

| Lang | Sentiment-test comments that appear in offensive **train** | Sentiment-train comments in offensive test |
|---|---|---|
| kn | 619 | 581 |
| ta | 3,511 | 3,512 |
| ml | 1,206 | 1,503 |

Production sentiment does not use these files. **Rule for v2:** offensive files must never be used for sentiment
training, augmentation, pre-training or multi-task learning unless they are re-split by sentiment-split
membership.

(Audit note: `data.parse_line` misreads the ta/ml offensive files, which use `text<TAB>label<TAB>`. The audit uses
its own reader. Production is unaffected, because it never reads those files.)

## 4.4 Process leakage: what has already been looked at

| Item | What happened | Consequence |
|---|---|---|
| kn DCM **test** split | The Stage 1 feasibility study (scratch) reported test scores for about 10 variants: retrain, script-balanced, translit-augmented, wiki-neutral, combined, abstention τ | The kn DCM test split is **development-contaminated** for those design choices. v2 selects only on dev. kn DCM test numbers are reported but labelled "seen during Stage 1 feasibility". The candidate is the primary independent kn benchmark |
| 7 `project_owner_manual_test` rows (in the candidate) | Used as a diagnostic probe in Stage 1 | Candidate results are also reported on the 350 rows without them |
| Candidate design | Categories were designed after seeing the production models' failure modes | It is a challenge set: it shows whether known weaknesses are fixed, not real-world accuracy |
| IndicSentiment kn val/test | Inspected qualitatively in Stage 2 (examples read, label counts) | Not tuned on. Allowed as supplementary out-of-domain evaluation; the test split is used once per final model |
| Dakshina kn test | Unlabelled probe in Stage 1 | Not a labelled benchmark; may continue as an unlabelled behavioural probe |
| ta, ml DCM test | Only the original production evaluation used them | Clean for v2, if used **once** per language for the final comparison |
| LID models | LID v1 and v2 train on DCM **train** only; test stays test (`train_lid.py:96–99`, `lid_v2/build_datasets.py` split policy) | No leakage from LID features into the sentiment test |

## 4.5 Rules for every later stage

1. **Test-only sets:** the candidate, DCM test (per language) and IndicSentiment test are never used for fitting,
   feature selection, hyperparameters, calibration, abstention thresholds or early stopping.
2. **Selection data:** model and feature selection, calibration (temperature / Platt / isotonic) and the abstention
   threshold τ are chosen on **DCM dev** (per language), or on a separate dev set if one is approved.
3. **One final evaluation:** each final model is evaluated **once** on each test set; every evaluation run is logged
   with the git commit and file hashes.
4. **Re-run the audit:** a new data source is added only after the audit is re-run with it included (it reports
   0 exact and 0 near duplicates against every test set).
5. **Offensive files:** excluded (4.3).
6. **Integrity:** `DATASET_INTEGRITY_MANIFEST.json` is re-generated and diffed at the start and end of every stage.
