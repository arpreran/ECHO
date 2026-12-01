# ECHO 2.0 — Initial audit: prioritised defect list (before fixes)

Date: 2026-12-01. Evidence files: `experiments/results/audit/{lid_stress_test,verification,api_audit}.json`,
UI audit harness `scripts/e2e/` (74 interactive browser checks). No code was changed before this list was written.

| ID | Pri | Area | Finding | Evidence | Plan |
|---|---|---|---|---|---|
| D1 | **P1** | API | `POST /api/nlp/topics` returns **500** when every document is stopwords (sklearn "empty vocabulary" escapes) | api_audit.json → validation "topics stopwords only" = 500 | Map to 422 with a message; regression test |
| D2 | **P1** | LID v2 | Confidently wrong on some realistic inputs: English over-prediction for an English-majority Tamil code-mixed sentence (p = 0.84), Telugu→Tamil on “Naa peru Ravi.” (p = 0.84), Tamil→Malayalam (p = 0.49). 62/72 diagnostic items correct outright, 9 abstentions (v1.1: 64/72) | lid_stress_test.json | Model/data limitation (no informal Telugu, few short training sentences): not fixable safely without new data. Document; mitigate presentation (D4) |
| D3 | **P1** | Security | Vulnerable dependencies: react-router 7.x (high), starlette 0.46.2 via FastAPI 0.115.12 (multiple PYSEC advisories), dev tooling (cross-spawn, tinypool critical; minimatch, @vitest/mocker moderate) | `npm audit`, `pip-audit` | Upgrade within compatible ranges; keep only if all tests pass |
| D4 | P2 | UI | Decision badge says **“Confident”** for any prediction above the abstention threshold — including p = 0.49 (long-input threshold is 0.26) | stress test row “Exam ku padikkanum…”; UI | Rename to “Accepted” + show a probability band (high / moderate / low) |
| D5 | P2 | UI | Methodology page hardcodes stale v1.0-era figures (“~72%”, “72.8% … 74.2%”) that do not describe v1.1 or v2.0 | Methodology.tsx lines 35–36 | Replace with statements that point to live results |
| D6 | P2 | Research | Conflicting evidence on the default token tagger: synthetic benchmark favours v1.1 (93.8% vs 85.4%), the 7 auditor-labelled real code-mixed sentences favour v2.0 (82.9% vs 74.5%) | comparison_report.json; lid_stress_test.json | Do not flip on 7 sentences (would repeat test-set selection). Document as open; human gold set decides |
| D7 | P2 | Performance | LID v2 requests compute v2 token tags and then discard them when the default v1.1 tagger is used (v2 15 ms vs v1 3.5 ms per request) | api_audit.json latency | Skip v2 tagging unless requested |
| D8 | P2 | API | `POST` to unknown `/api/...` paths (e.g. removed `/api/companion/chat`) returns 405, not 404, because the SPA catch-all is GET-only | api_audit.json | API catch-all returning 404 for all methods |
| D9 | P3 | Performance | One uvicorn worker: ~22 req/s under 8–32 concurrent clients (p50 0.35–1.4 s) | api_audit.json concurrency | Document `--workers 2` (≈2 GB RAM per worker) |
| D10 | P3 | Results | Latency in comparison_report was measured before a later optimisation | Benchmarks note | Already disclosed; re-measure after D7 |
| D11 | P3 | Data | LID test split contains a few degenerate 1–2-letter romanized items (“O”, “M.”, “S s”) from Dakshina | verification.json | Document; datasets are not modified |
| D12 | P3 | NLP | Spelling fold does not merge th/t, dh/d variants (“preethisuttene” vs “pretisutene”) | Romanized Lab compare | Document (changing it would change sentiment features) |
| D13 | P3 | Tooling | 19 eslint `react-refresh/only-export-components` warnings (dev-time only) | `npx eslint src` | Leave; dev-only |
| D14 | P3 | Tests | No end-to-end UI test in the repository | — | Add the CDP UI audit harness under `scripts/e2e/` |

Not found: no hardcoded predictions, no mock outputs, no fake confidence values (rule decisions show no probability),
no training metrics presented as test metrics, no train/val/test leakage (0 overlapping keys), no secrets served
(path-traversal probes return the SPA shell or 404), no Companion UI or chat routes, no browser console exceptions.
Registry artifacts all exist with matching checksums; the service loads exactly the registered files; re-running the
deployed LID v2.0 reproduces 3,000/3,000 stored test predictions; report metrics re-computed with scikit-learn match.

## Outcome after fixes (same day)

| ID | Outcome | Verification |
|---|---|---|
| D1 | **Fixed**: 422 with message | `test_topics_stopword_only_documents_is_422_not_500`; api_audit 27/27 |
| D2 | Not fixed (model/data); documented in AUDIT_2.0.md §5–6 | stress test unchanged after the speed fix (62/72) |
| D3 | **Fixed**: react-router 7.18.7, vitest 5, FastAPI 0.165.0 / Starlette 1.10.0 | `npm audit` 0, `pip-audit` none; all suites pass |
| D4 | **Fixed**: “Accepted · high/moderate/low probability” | e2e 74/74; screenshot check |
| D5 | **Fixed**: figures replaced by pointers to live results | — |
| D6 | Documented as open | AUDIT_2.0.md §7 |
| D7 | **Fixed + extended**: skip unused tagging; contiguous weight matrices → LID v2 15.0 → 4.9 ms, bit-identical scores | verification: 3,000/3,000 predictions reproduced; max score diff 0.0 |
| D8 | **Fixed**: 404 for every method | `test_unknown_api_paths_are_404_for_every_method` |
| D9 | Re-measured: ~200 req/s per worker (the 22 req/s figure was a client artefact) | api_audit.json |
| D10–D13 | Documented | — |
| D14 | **Fixed**: `scripts/e2e/ui_audit.mjs` | 74/74 |
