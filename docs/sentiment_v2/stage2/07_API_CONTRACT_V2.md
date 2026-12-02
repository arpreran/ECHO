# 7. Backward-compatible API contract proposal

This follows the pattern ECHO already uses for LID (`version: "v1" | "v2"`, default v1).
**Nothing here is implemented.**

## 7.1 Compatibility guarantees

1. **v1 unchanged:**
   - every existing endpoint, request field and default stays;
   - a request without `sentiment_version` returns the v1 schema with v1 models;
   - responses match today's outputs (golden tests in report 10);
   - the only exception is approved defect fixes, which are additive (report 11).
2. **v2 is additive:**
   - every v1 key keeps its name, type and meaning;
   - new keys are only added;
   - `label` may be `"mixed"` **only** under v2, because current clients type `label` as `positive | negative | neutral`.
3. **Unknown fields:** extra request fields stay ignored, as now (pydantic default), so old clients that send
   extra fields keep working.
4. **Model artifacts:**
   - v1 models stay loaded, selectable and unchanged (hashes in the manifest);
   - v2 models live in `models/sentiment_v2/` with their own registry ids (`sentiment-v2-<lang>_<kind>`).

## 7.2 Request changes

```text
SentimentIn (POST /api/nlp/sentiment, /compare, /analyze)
  text: str (1..2000, not blank)                     unchanged
  model: "logreg" | "linear_svm" = "logreg"          unchanged (ignored by /compare, documented)
  language: "auto" | "kn" | "ta" | "ml" = "auto"     unchanged
  lid_version: "v1" | "v2" = "v1"                    unchanged; honoured by /compare and /analyze after fix F1
  sentiment_version: "v1" | "v2" = "v1"              NEW
  abstain: bool = true                               NEW, v2 only: whether to apply the abstention threshold
```

## 7.3 v2 single-prediction response (`sentiment_version: "v2"`)

```jsonc
{
  // ---- every v1 key, same meaning ----
  "supported": true,
  "label": "neutral",                       // best guess; may be "mixed" in v2
  "model": "Logistic Regression", "model_kind": "logreg",
  "feature_config": "...", "feature_config_description": "...",
  "trained_on": "kn", "language_name": "Kannada",
  "decision_scores": {"negative": -0.41, "neutral": 0.92, "positive": -0.30, "mixed": -1.2},
  "probabilities": {"negative": 0.12, "neutral": 0.71, "positive": 0.10, "mixed": 0.07},  // calibrated
  "confidence": 0.71,
  "confidence_type": "calibrated probability (temperature scaling fitted on DravidianCodeMix dev)",
  "margin": null,                           // SVM only, as in v1
  "explanation": { /* v1 structure; decomposes the uncalibrated class score exactly */ },
  "routing": { /* v1 structure */ },
  "test_macro_f1": 0.70,                    // kept for compatibility; see model_metrics

  // ---- new in v2 ----
  "sentiment_version": "v2",
  "model_version": "sentiment-kn-logreg-2.0.0",
  "artifact_sha256_16": "0123456789abcdef",
  "classes": ["negative", "neutral", "positive", "mixed"],
  "uncalibrated_probabilities": {"negative": 0.09, "neutral": 0.80, "positive": 0.07, "mixed": 0.04},
  "abstained": false,
  "abstention": {"threshold": 0.55, "chosen_on": "DravidianCodeMix kn dev", "reason": null},
  "script": {"text_type": "native", "scripts": {"Kannada": 0.97, "Latin": 0.03}},
  "language": {"detected": "kn", "detected_name": "Kannada (native script)", "lid_confidence": 1.0,
               "lid_version": "v1", "selected_by": "lid"},
  "warnings": [],                           // codes: language_mismatch, unsupported_language_forced,
                                            //        low_confidence, very_short_input, out_of_domain_register
  "linguistic_evidence": {
    "negation": [{"cue": "ಇಲ್ಲ", "start": 12, "end": 15, "scope": ["ಚೆನ್ನಾಗಿ"]}],
    "contrast": [{"marker": "ಆದರೆ", "start": 20, "end": 24, "clauses": [[0, 19], [25, 48]]}],
    "used_by_model": true,
    "method": "Rule-based cue detection from a documented, reviewed cue list; cues are evidence, not the reason for the prediction."
  },
  "model_metrics": {"dataset": "DravidianCodeMix-2020 kn test (cleaned)", "macro_f1": 0.70, "n": 561,
                    "note": "Model-level held-out score. Not a reliability estimate for this prediction."}
}
```

**Abstention:**
- `abstained: true` keeps `label` as the best guess and sets `abstention.reason`, e.g.
  `"confidence 0.41 < threshold 0.55"`;
- clients that ignore the new keys still get a valid label;
- the UI shows "Not confident: best guess X".

**Warnings are v2-only (decision D7):** `warnings` never appears in a v1 response. This includes
`language_mismatch` when a language is forced.

**Unsupported language (v2):** same as v1 (`supported: false, routing, message`), plus `sentiment_version`,
`script`, `language` and `warnings`.

## 7.4 New endpoints

| Endpoint | Request | Response |
|---|---|---|
| `POST /api/nlp/sentiment/batch` | `{texts: [str] (1..100, each 1..2000), model, language, lid_version, sentiment_version = "v1", abstain}` | `{sentiment_version, n, results: [{index, ok: true, ...single response...} \| {index, ok: false, error: {code, message}}], summary: {label_counts, abstained, unsupported, errors}, ms}`. An item error (e.g. blank text) does not fail the batch; malformed JSON or more than 100 items gives 422 for the whole request |
| `GET /api/nlp/models?sentiment_version=v2` | query param, default v1 | v1: unchanged list (6 models). v2: the v2 list with `model_version`, classes, calibration and abstention metadata, test metrics per evaluation set |
| `GET /api/nlp/models/{id}/features` | ids `sentiment-v2-...` accepted | unchanged shape; `classes` may contain `mixed` |

`/api/nlp/status` adds `sentiment_v2_models: [...]`. The existing `sentiment_models` stays v1-only, because the
Overview checks for exactly 6.

## 7.5 Frontend (proposal only; separate approval)

- **Opt-in control:** a "Model generation: v1 (production) / v2 (research)" segmented control on the Sentiment
  page, default v1. Under v2 it adds:
  - a Mixed colour;
  - an abstention banner;
  - script, version and warnings badges;
  - an evidence panel;
  - a batch tab (paste or upload up to 100 lines, results table, CSV download).
- **Type safety:** the TypeScript type `SentimentPrediction` keeps v1 fields. A new `SentimentPredictionV2` extends
  it, so v1 code paths cannot receive `"mixed"`.
- **No removals:** no existing control, page or route is removed.
