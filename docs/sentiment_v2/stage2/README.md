# ECHO Sentiment v2: Stage 2 (dataset validation, research design, integration contracts)

- **Date:** 2026-12-02
- **Branch:** `research/kn-sentiment-v2` (local only)
- **Production:** `E:\ECHO` @ `2ad406b`, read only
- **Not done in this stage:** no training, no production change, no dataset change.

| # | Deliverable | File |
|---|---|---|
| 1 | Candidate dataset validation report | `01_CANDIDATE_VALIDATION_REPORT.md` (+ `experiments/sentiment_v2_research/stage2/results/candidate_validation.json`) |
| 2 | Dataset integrity manifest | `DATASET_INTEGRITY_MANIFEST.json` (generator: `experiments/sentiment_v2_research/stage2/build_manifest.py`) |
| 3 | Language-specific dataset audit | `03_LANGUAGE_DATASET_AUDIT.md` |
| 4 | Leakage assessment | `04_LEAKAGE_ASSESSMENT.md` (+ `results/leakage_audit.json`, script `leakage_audit.py`) |
| 5 | Tamil / Malayalam evaluation strategy | `05_TA_ML_EVALUATION_STRATEGY.md` |
| 6 | v2 feature requirements | `06_V2_FEATURE_REQUIREMENTS.md` |
| 7 | Backward-compatible API contract | `07_API_CONTRACT_V2.md` |
| 8 | Model experiment plan | `08_MODEL_EXPERIMENT_PLAN.md` |
| 9 | Emotion data requirements | `09_EMOTION_DATA_REQUIREMENTS.md` |
| 10 | Production regression-test plan | `10_REGRESSION_TEST_PLAN.md` |
| – | Stage 1 defect fix proposals (Decision 5) | `11_DEFECT_FIX_PROPOSALS.md` |

Re-run the checks:

```
E:\ECHO\.venv\Scripts\python experiments\sentiment_v2_research\stage2\validate_candidate.py
E:\ECHO\.venv\Scripts\python experiments\sentiment_v2_research\stage2\leakage_audit.py
E:\ECHO\.venv\Scripts\python experiments\sentiment_v2_research\stage2\build_manifest.py
```

## Open decisions (for approval before Stage 3 / 4)

| # | Decision | Recommendation |
|---|---|---|
| D1 | Freeze the candidate as v1.0 now, or first add a second independent human annotation of the 3 contested categories (factual_event_polarity, negation, contrastive: 70 rows) | Second annotator on those 70 rows; report both strict and lenient metrics either way |
| D2 | The kn DCM test split was observed for about 10 variants in the Stage 1 feasibility study | Accept it as "development-contaminated"; the candidate becomes the primary kn independent benchmark |
| D3 | No Kannada dev data covers native neutral / formal / negation / contrast; the candidate is test-only | Build a separate kn **dev** challenge set (about 150–200 sentences, same guidelines, human-reviewed). Do not split the candidate (per-category counts would be too small) |
| D4 | Span annotation of negation cues and contrast markers in the candidate's negation and contrastive rows, to measure R7 detection precision and recall | Add as a separate file `kn_sentiment_evidence_spans_v0.1.csv`; candidate labels untouched |
| D5 | Human-reviewed ta and ml challenge sets (about 360 each) need native-speaker reviewers | Approve the specification in report 5; identify reviewers |
| D6 | Download IndicSentiment ta / ml (CC0) for supplementary out-of-domain evaluation | Approve the download into `datasets/downloads/` (gitignored) |
| D7 | Fix F3 adds a `warnings` key to the default v1 response (additive) | Approve, or restrict warnings to v2 |
| D8 | Dakshina (CC BY-SA 4.0) as weak-neutral training data has ShareAlike implications for a production model | Research use only unless a licence decision is made |

**Stage 2 was approved on 2026-12-02 with D1–D8 as recommended** (D7: warnings v2-only). See `../DECISIONS.md`;
Stage 3 is in `../stage3/`.
