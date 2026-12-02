# 8. Model experiment plan (Stages 3–4; nothing trained in Stage 2)

**Principles:**
- **Independent languages:** each language is tuned on its own data. No Kannada choice is applied to Tamil or
  Malayalam, and the best configuration may differ per language.
- **Selection on dev only:** see the leakage rules (report 4.5). Every run logs the git commit, data hashes,
  seed 42, configuration and runtime.

## 8.1 Stage 3: reproduce the baseline

- **E0:** re-run `experiments/run_sentiment.py` logic in the research tree, writing to a separate results folder.
  - Confirm the 6 deployed models' dev and test metrics match to 4 decimals. The production pickles stay untouched;
    they are re-loaded read-only.
  - Add the metrics production never computed: balanced accuracy, weighted F1, ECE / Brier / NLL (LR),
    per-script slices, and coverage–risk curves.
  - Run the v1 models on:
    - the kn candidate (strict and lenient; 3-class excluding mixed; mixed separately; per category; per script;
      the 350-row subset; false-positive / false-negative rates on factual neutral rows);
    - IndicSentiment kn (binary).
  - Report DCM test results on both the original and the stricter cleaning.

## 8.2 Stage 4: experiments (per language, selected on dev)

| ID | Experiment | Variants | Notes |
|---|---|---|---|
| E1 | Features | word, char, word+char, +norm, +lang; char n-gram range; min_df; sublinear TF | Re-uses the production grid, plus finer char ranges |
| E2 | Classifier | LR vs LinearSVC (+ calibrated SVM); C grid | Compare at equal calibration |
| E3 | Class scheme | (a) 3-class (v1 scheme); (b) 4-class with DCM Mixed_feelings; (c) 3-class + separate mixed detector; (d) mixed from calibrated P(pos) and P(neg) both ≥ m (m on dev) | Mixed annotation quality in DCM is undocumented: report per-class confusion |
| E4 | Negation and contrast | Cue lexicons per language (native + romanized spellings), reviewed: kn ಇಲ್ಲ / ಅಲ್ಲ / ಬೇಡ / -ಲ್ಲ, illa / alla / beda; ta இல்லை / அல்ல, illa / illai / alla; ml ഇല്ല / അല്ല, illa / alla; contrast kn ಆದರೆ / ಆದ್ರೆ / aadre / adre, ta ஆனால் / aana / aanaa, ml പക്ഷേ / pakshe, + "but". Features: NEG_-marked tokens inside the scope (to the clause boundary), and clause-position features (pre / post contrast) | Cue lists are documented data files; native-speaker review is required for ta / ml. No sentence-specific rules |
| E5 | Romanized ↔ native augmentation | Transliterate training rows with the existing ECHO transliteration models (kn, ta, ml); weight sweep | Stage 1 scratch result (kn SVM test 0.6925 → 0.7121) was **seen on test**, so it must be re-established on dev |
| E6 | Native neutral data (kn) | (a) none; (b) Dakshina dev Wikipedia as weak neutral at low weight; (c) (b) + register-balanced polar formal text, if a licensed source is found | Stage 1 showed (b) creates a register shortcut. Accept only if it does not flip formal opinions. That needs dev data the project does not have (open decision D3) |
| E7 | Calibration | Temperature scaling (LR), Platt and isotonic (SVM, LR) fitted on dev | ECE, Brier, NLL; reliability diagrams |
| E8 | Abstention | τ for selective-risk targets (e.g. 10% and 20% error), chosen on dev | Coverage–risk on test and candidate; never tuned on test |
| E9 | Multilingual transformer alternatives (**measure only, no install without approval**) | e.g. MuRIL / IndicBERT (fine-tuned) or sentence embeddings + LR | Document disk, RAM, CPU latency on the dev machine and the Oracle ARM target first. Needs a dependency approval |

## 8.3 Model selection and acceptance

- **Selection on dev:**
  - primary score: dev macro-F1 (3-class, or 4-class for E3);
  - constraints: no per-class dev F1 below the v1 baseline minus 0.02, and dev ECE not worse than baseline;
  - tie-break: the simpler model.
- **Final evaluation, once per test set:**
  - macro-F1, weighted F1, balanced accuracy, per-class P / R / F1, confusion matrices, ECE / Brier / NLL,
    coverage–risk;
  - slices: per script, per length, per category (kn candidate);
  - paired bootstrap (10,000 resamples) with 95% CI of Δ macro-F1 vs baseline, plus McNemar's test.
- **Production-candidate bar (per language):**
  - DCM test Δ macro-F1 CI above 0, or not significantly worse with clearly better calibration and a documented
    trade-off;
  - kn only: candidate strict 3-class macro-F1 improves with CI above 0, and the factual-neutral false-polarity
    rate falls;
  - no slice regresses beyond its CI, with romanized and code-mixed slices checked explicitly;
  - IndicSentiment polar macro-F1 not worse.
- **Honesty:** if a language does not meet the bar, its v1 model stays. That is reported, not tuned around.

## 8.4 Outputs

- **Folders:**
  - `experiments/sentiment_v2_research/stage3/` (reproduction);
  - `experiments/sentiment_v2_research/stage4/` (one JSON per experiment, plus a combined report);
  - `models_research/sentiment_v2/` (gitignored; artifacts with sha256 and metadata).
- **Production untouched:** nothing is written to `models/` or `E:\ECHO`.
