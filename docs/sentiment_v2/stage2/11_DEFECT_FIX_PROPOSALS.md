# 11. Stage 1 defects: isolated fix proposals (not applied)

Each fix is one small commit, applied only after approval, with its own test. None changes the default
prediction for any request that is valid today.

| # | Defect (evidence) | Proposed fix | Contract impact | Test |
|---|---|---|---|---|
| F1 | `/compare` and `/analyze` accept `lid_version` but always route with LID v1.1 (`routes.py:114,119`; `service.py:205–222`; probe: `lid_version: v2` → `routing.source = "lid"`) | Pass `lid_version` through: `compare(text, language, lid_version)` → `route(text, language, lid_version)`; `analyze` passes it to `sentiment()`. `analyze`'s LID / code-mixing blocks stay v1, as documented | Behaviour changes only for clients that explicitly send `lid_version: "v2"`, who now get what they asked for. Default unchanged | `/compare` and `/analyze` with v2 → `routing.source == "lid-v2"`; default still `"lid"` |
| F2 | `/compare` accepts `model` and ignores it | Separate `CompareIn(TextIn)` without `model`; extra fields are ignored, so old clients still work. Document that compare always runs both classifiers | None (the field was already without effect) | OpenAPI schema test; request with `model` still 200 |
| F3 | No warning for a mismatched or forced language: English forced to kn → positive 0.685, silently (`service.py:171–174`) | When `language` is manual, still run LID v1 (already run for features) and add `warnings: [{code: "language_mismatch", detected, selected}]` when they differ; `unsupported_language_forced` when the detected language has no model | **Additive** key `warnings` on v1 responses (empty list when no warning). Needs explicit approval because it changes the default response shape | English forced to kn → warning; Kannada forced to kn → `[]` |
| F4 | UI sample "Padam kollam, pakshe climax mosham aayi" is captioned "Malayalam, mixed", but the models have no mixed class (`Sentiment.tsx:13`) | Caption → "Malayalam, contrast (positive then negative)" | Frontend text only | ui_audit snapshot of the sample list |
| F5 | Test macro-F1 shown on each prediction reads as per-prediction reliability (`service.py:202`; caption in `shared.tsx` `SentimentSummary`) | Keep the `test_macro_f1` key. Change the UI text to "Model-level macro-F1 on the DravidianCodeMix test set (not the reliability of this prediction)". v2 adds `model_metrics` with the dataset name | None for the API; UI text only | ui_audit text check |
| F6 | Explainability page: `/lab/explainability` redirects to `/lab/sentiment?tab=features`; the `Explainability` component (local + global) is no longer routed, so it is dead code (`App.tsx:51`; only `GlobalFeatures` is imported) | Keep the redirect (old links work). Remove the unused `Explainability` export after confirming no imports, or route it back if the user prefers a stand-alone page. Its local explanation already exists on the Sentiment page | None | Build + ui_audit redirect check (exists at `ui_audit.mjs:40`) |

**Order:** F2, F1, F4, F5, F6 (no default change), then F3 (additive key, needs explicit approval).

> **Amended 2026-12-02 by decision D7:** F3 is **v2-only**.
> - The default v1 response does not gain a `warnings` key.
> - Language-mismatch and forced-language warnings are emitted only when the request sets `sentiment_version: "v2"`, as specified in report 7 (§7.3).
> - The v1 golden-response test (report 10, G1) therefore expects **no** new keys on v1 responses.
