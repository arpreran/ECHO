# 6. Sentiment v2 feature requirements

**General rules:**
- **Opt-in only.** Every capability below is used only when a request asks for v2
  (`sentiment_version: "v2"`, see report 7). With no flag, the response is byte-for-byte today's v1 response,
  apart from the separately approved defect fixes in report 11.
- **Default off.** Nothing is enabled by default in production.
- **Evidence first.** A capability ships only if the experiment plan (report 8) shows measured evidence for it.
  Otherwise it stays research-only and is reported as such.

| ID | Requirement | Acceptance criteria (measured, not asserted) |
|---|---|---|
| R1 | **Four-class sentiment**: positive, negative, neutral, mixed, per language | Mixed F1 reported separately on DCM test (per language) and on the kn candidate. 3-class macro-F1 on the non-mixed rows must not drop vs the v1 baseline beyond the bootstrap CI. If mixed F1 is not clearly above a trivial baseline, mixed stays research-only |
| R2 | **Calibrated confidence** for every v2 model, including SVM (via a calibrator) | Calibrator fitted on DCM dev only. Test ECE (15 bins), Brier and NLL better than uncalibrated v1 LR on DCM test. Reliability diagram per language. The method is named in `confidence_type` |
| R3 | **Confidence-based abstention** | τ chosen on dev for a target selective risk. Coverage–risk curves on DCM test and the kn candidate. The response keeps the best-guess `label` and adds `abstained: true` and the reason. Abstention never hides the label |
| R4 | **Batch analysis** | New endpoint: 1–100 texts per call, each validated like single requests. Per-item errors do not fail the batch. Results identical to calling the single endpoint per text (tested). Latency budget: ≤ 1 s for 100 texts on the dev machine |
| R5 | **Script identification in the response** | `script.text_type` (native / romanized / mixed_script / other) plus the share of characters per script, from the existing `script_profile`. Equal to `script_profile` output (tested) |
| R6 | **Model version in the response** | `model_version` (semver per language and kind, e.g. `sentiment-kn-logreg-2.0.0`), `artifact_sha256_16`, `trained_on` (dataset and version), `sentiment_version`. Equal to the registry entry (tested) |
| R7 | **Negation and contrast analysis** | `linguistic_evidence` reports detected negation cues (span, cue, scope tokens) and contrast markers (span, clauses), from documented per-language cue lists that a native speaker has reviewed. Reported as **detected cues, not reasons**. Detection precision and recall measured on the kn candidate's negation and contrastive rows (span annotation to be added: see open decisions). Whether cues change the prediction is decided by experiment E4. If they don't help, evidence is still shown but marked "not used by the model" |
| R8 | **Language-mismatch and out-of-distribution warnings** | `warnings[]` with codes: `language_mismatch` (manual language ≠ LID), `unsupported_language_forced`, `low_confidence`, `very_short_input` (≤ 2 words), `out_of_domain_register` (heuristic, documented). Each code is tested |
| R9 | **Honest reliability metadata** | The model-level test metrics are moved to `model_metrics` with their dataset name. The UI text no longer suggests they describe the single prediction |
| R10 | **Preserved v1 capabilities in v2** | Exact linear explanation (tokens + non-token + bias = score), global features, LR / SVM choice, manual language, LID v1 / v2 routing, compare, analyze, `supported: false` handling: all available under v2 |

**Out of scope for v2:** emotion (PLANNED, report 9), NER / POS, and any transformer model until it is measured
and approved (E6 in report 8).
