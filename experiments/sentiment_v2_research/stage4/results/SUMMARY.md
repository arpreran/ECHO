# Sentiment v2: results summary

Each test set was evaluated once after selection on DravidianCodeMix dev. Kannada DCM test is development-contaminated (D2); Kannada candidate is unfrozen (provisional).

| Model | Selected on dev | Dev 4-cl F1 | Test 4-cl F1 [CI] | ECE test | v1 F1 (v1 rows) | v2 F1, mixed counted wrong | v2 restricted to 3 classes | Δ restricted − v1 [CI] | IndicSentiment polar v1 → v2 |
|---|---|---|---|---|---|---|---|---|---|
| kn logreg | word+char+norm+lang+cues+translit, C=3.0 | 0.574 | 0.584 [0.539, 0.6254] | 0.047 | 0.680 | 0.694 | 0.710 | +0.030 [-0.0008, 0.0601] | 0.517 → 0.572 |
| kn linear_svm | word+char+lang+translit, C=0.1 | 0.594 | 0.565 [0.5201, 0.6147] | 0.040 | 0.693 | 0.694 | 0.692 | -0.000 [-0.0214, 0.0213] | 0.356 → 0.415 |
| ta logreg | word+char+norm+lang, C=1.0 | 0.506 | 0.490 [0.473, 0.507] | 0.023 | 0.615 | 0.587 | 0.615 | +0.000 [-0.007, 0.0077] | 0.509 → 0.516 |
| ta linear_svm | word+char+norm+translit, C=0.1 | 0.517 | 0.503 [0.4839, 0.5201] | 0.018 | 0.615 | 0.607 | 0.630 | +0.015 [0.0028, 0.0262] | 0.397 → 0.539 |
| ml logreg | word+char+norm+lang+translit, C=1.0 | 0.682 | 0.685 [0.6577, 0.7109] | 0.023 | 0.772 | 0.749 | 0.764 | -0.008 [-0.019, 0.0036] | 0.608 → 0.601 |
| ml linear_svm | word+char+norm+lang, C=0.1 | 0.679 | 0.686 [0.6572, 0.7163] | 0.036 | 0.757 | 0.757 | 0.769 | +0.011 [0.0033, 0.02] | 0.627 → 0.620 |

## Kannada candidate (357 rows, provisional)

| Model | Strict 3-cl F1 v1 → v2 | Δ [CI] | Lenient v2 | 4-cl F1 v2 | Mixed recall | Factual neutral called polar v1 → v2 |
|---|---|---|---|---|---|---|
| logreg | 0.355 → 0.356 | +0.001 [-0.0475, 0.0489] | 0.374 | 0.299 | 0.17 | 0.97 → 0.95 |
| linear_svm | 0.231 → 0.295 | +0.065 [0.0228, 0.1075] | 0.315 | 0.233 | 0.07 | 1.00 → 0.99 |

## Ablation (not deployed): + Dakshina Wikipedia as weak neutral, kn LR

factual neutral called polar 0.95 → 0.01; formal opinion accuracy → 0.04; strong negative → 0.00; DCM dev 4-cl F1 0.574 → 0.559. Register shortcut: rejected.
