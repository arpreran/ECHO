# ECHO Sentiment Analysis: Stage 1 functional audit and feature inventory

Audited: production checkout `E:\ECHO`, branch `release/nlp-lab-2.0` @ `2ad406b` (read only, nothing modified).
Date: 2026-12-02. Method: code reading plus in-process API probes (FastAPI TestClient, no server, no writes).

This inventory is the functional specification for Sentiment v2. Every row marked **Exists** must remain
available, with the same request shape and a superset of the response fields, unless a separately approved
versioned change says otherwise.

## 1. Code map

| Layer | File | What it does |
|---|---|---|
| Model + explanation | `backend/nlp_lab/sentiment.py` | 3 views per text (`basic`, `norm`, `langfeat`), 6 feature configs, LR / LinearSVC factory, `SentimentModel.predict` (argmax, :125–151), exact linear `explain` (:153–203), `global_top_features` (:205) |
| Service | `backend/nlp_lab/service.py` | loads 6 joblib models at start (:56–60), `route` (:171), `sentiment` (:189), `compare` (:205), `analyze` (:220), `models_info` (:225), `global_features` (:238), `results` (:245), `samples` (:261), `research_v2` (:333) |
| API | `backend/nlp_lab/routes.py` | request schemas (:15–36), endpoints (:107–166, :226) |
| Training | `experiments/run_sentiment.py` | data cleaning, config × C grid on dev, test once, bootstrap significance, pooled vs routed, writes models + `sentiment_results.json` |
| Data | `backend/nlp_lab/data.py` | DravidianCodeMix loader, `LABEL_MAP` (:32), `clean_for_sentiment` (:97) |
| Routing study | `experiments/sentiment_v2/routing_comparison.py` | LID v1.1 vs v2.0 routing → `experiments/results/sentiment_v2/routing_comparison.json` |
| Registry | `backend/nlp_lab/registry.py`, `models/registry.json` | module status (sentiment = COMPLETE), model cards with artifact sha256, version `1.0` |
| UI | `frontend/src/lab/Sentiment.tsx`, `shared.tsx`, `Explainability.tsx` (`GlobalFeatures`), `ModelComparison.tsx`, `Benchmarks.tsx` (`SentimentTab`), `Analytics.tsx`, `Workbench.tsx`, `DatasetExplorer.tsx`, `SampleBrowser.tsx`, `ModelRegistry.tsx`, `Overview.tsx` |
| Client | `frontend/src/lib/api.ts` | `SentimentPrediction` type (:111–130), `api.nlp.*` (:154–164), `api2.sentiment` with `lid_version` (:312) |
| Tests | `backend/tests/test_nlp_api.py` (:69, :85, :90, :97, :103), `scripts/e2e/ui_audit.mjs` (:233, :242, :275, :285) |

## 2. Deployed models (served today)

| id | Features | C | Train n | Test n | Acc | Macro-F1 | Weighted-F1 | F1 neg / neu / pos |
|---|---|---|---|---|---|---|---|---|
| kn_logreg | char | 3.0 | 4,462 | 561 | 0.729 | 0.680 | 0.734 | 0.686 / 0.557 / 0.797 |
| kn_linear_svm | word+char+lang | 0.1 | 4,462 | 561 | 0.752 | 0.693 | 0.751 | 0.678 / 0.573 / 0.826 |
| ta_logreg | word+char+norm | 1.0 | 29,364 | 3,619 | 0.696 | 0.615 | 0.712 | 0.522 / 0.519 / 0.803 |
| ta_linear_svm | word+char+norm+lang | 0.03 | 29,364 | 3,619 | 0.720 | 0.615 | 0.726 | 0.509 / 0.507 / 0.829 |
| ml_logreg | word+char+norm+lang | 1.0 | 13,054 | 1,555 | 0.791 | 0.772 | 0.792 | 0.699 / 0.786 / 0.831 |
| ml_linear_svm | word+char+norm+lang | 0.1 | 13,054 | 1,555 | 0.783 | 0.758 | 0.782 | 0.667 / 0.780 / 0.826 |

All metrics are on the cleaned DravidianCodeMix-2020 test split (YouTube comments), read from the pickled
model metadata. Config and C were chosen on dev. Classes: `negative, neutral, positive`. Training data
licence: CC BY 4.0. Each language has its own models; there is no pooled model in production.

## 3. Feature inventory

Status: **Exists** = implemented and reachable by users; **Partial** = present but incomplete or
inconsistent; **Absent** = not implemented anywhere (cannot be "preserved"; adding it is a new feature).

### 3.1 API

| # | Capability | Status | Contract today |
|---|---|---|---|
| A1 | `POST /api/nlp/sentiment` | Exists | body `{text (1–2000 chars, not blank), model: logreg\|linear_svm = logreg, language: auto\|kn\|ta\|ml = auto, lid_version: v1\|v2 = v1}` |
| A2 | Supported response | Exists | `supported, label, model, model_kind, feature_config, feature_config_description, trained_on, language_name, decision_scores, probabilities, confidence, confidence_type, explanation, routing, test_macro_f1`; SVM adds `margin` and returns `probabilities: null, confidence: null` |
| A3 | Unsupported-language response | Exists | `{supported: false, routing, message}`: HTTP 200, not an error |
| A4 | `POST /api/nlp/compare` | Partial | runs both classifiers for the routed language, adds `test_macro_f1, test_accuracy, agree`. **Accepts `lid_version` and `model` but ignores both** (always LID v1.1; probe: `lid_version: v2` → `routing.source = "lid"`) |
| A5 | `POST /api/nlp/analyze` | Partial | LID v1 + code-mixing v1 + sentiment in one call. **Ignores `lid_version`** (probe confirmed) |
| A6 | `GET /api/nlp/models` | Exists | per model: id, language, config, C, train size, dev macro-F1, test metrics (acc, macro P/R/F1, per-class, confusion matrix, n), n_features |
| A7 | `GET /api/nlp/models/{id}/features?n=5..100` | Exists | top ± weights per class (global explanation); 404 on unknown id |
| A8 | `GET /api/nlp/results` | Exists | `sentiment_results.json` (ablation by config, C grid, bootstrap significance, pooled vs routed, script-type breakdown) |
| A9 | `GET /api/nlp/datasets`, `/datasets/samples` | Exists | sources + licences + audit; comment browser filtered by lang / label (pos/neg/neu only) / text_type / split / substring, paginated |
| A10 | `GET /api/nlp/research/v2` | Exists | `sentiment_routing` (LID v1.1 vs v2.0 routing accuracy and end-to-end macro-F1) |
| A11 | `GET /api/nlp/registry`, `/modules`, `/status`, `/api/health` | Exists | model cards (version 1.0, artifact sha256), module status, models loaded |
| A12 | Inference log | Exists | latency per call to `/sentiment` (not `/compare`, `/analyze`) in `/api/nlp/inference-log` |
| A13 | Batch endpoint | **Absent** | no endpoint accepts more than one text |

### 3.2 Prediction behaviour

| # | Capability | Status | Notes |
|---|---|---|---|
| P1 | Classes | Exists (3) | negative / neutral / positive. **Mixed: Absent.** DravidianCodeMix `Mixed_feelings` rows are excluded in training |
| P2 | Languages | Exists | kn, ta, ml, one model pair each. Telugu and English: routed to "unsupported" |
| P3 | Auto routing | Exists | LID v1.1 by default (`kn_rom` → kn); LID v2.0 selectable on `/sentiment` only. v2 `unknown` → unsupported |
| P4 | Manual language override | Exists | `language: kn\|ta\|ml` skips LID routing, still runs LID tagging for features. Probe: English text forced to kn → `positive`, 0.685, no warning |
| P5 | Romanized and code-mixed input | Exists | via `norm` view (spelling fold for Latin tokens tagged Indic) and `langfeat` (CMI, switch points, fraction English/romanized/native) |
| P6 | Probabilities | Partial | LR: softmax probabilities, **not calibrated, calibration never measured** for sentiment. SVM: decision scores and top-2 margin only |
| P7 | Abstention / low-confidence warning | **Absent** | always argmax. Only non-language inputs (emoji, digits, punctuation) are refused, by LID routing (probe: all `supported: false`) |
| P8 | Explanation (local) | Exists | exact linear decomposition: token contributions + non-token + bias = class score (tested to 1e-3). Explains the score of the predicted class |
| P9 | Explanation (global) | Exists | top weights per class per model |
| P10 | Detected script in response | Partial | not returned. Available only indirectly (`routing.lid.primary_language`, e.g. `kn_rom`; `text_type` is used as a feature but not returned) |
| P11 | Model version in response | Partial | response names model kind and feature config, not the registry version or artifact hash |
| P12 | Linguistic evidence (negation, contrast) | **Absent** | bag of n-grams; no negation scope or contrast handling |
| P13 | Emotion analysis | **Absent** | registry status PLANNED: "No labelled multilingual … emotion dataset is available"; nav test bans an emotion entry |
| P14 | Keyword extraction | Separate module | `POST /api/nlp/keywords` (TF-IDF / YAKE / TextRank), EXPERIMENTAL, not connected to sentiment |
| P15 | Reliability caption | Exists | every prediction carries the in-domain test macro-F1, and the UI notes that short or out-of-domain text is less reliable |
| P16 | Latency | — | ≈3.8 ms per `/sentiment` call in process (20 calls, LR + SVM) |

### 3.3 Input validation (probed)

| Input | Result |
|---|---|
| `""`, whitespace only, > 2000 chars, non-string `text`, missing `text`, malformed JSON, `language: te`, `lid_version: v3`, `model: bert` | 422 |
| Exactly 2000 chars | 200 |
| Emoji only, digits only, punctuation only | 200, `supported: false` (routed to `other`) |
| One Kannada word | 200, positive 0.889 |
| Unknown extra JSON fields | ignored, 200 |
| NUL byte, ZWJ inside a word | accepted, 200 |
| Model file missing | 503 (`NotReady`) |

### 3.4 Frontend

| # | Surface | Route | Sentiment content |
|---|---|---|---|
| U1 | Sentiment Analysis, "Analyse & explain" tab | `/lab/sentiment` | text box + 5 samples; LR / SVM toggle; Auto / kn / ta / ml; Route v1.1 / v2.0 (Auto only); label badge; probability bars (LR) or decision scores + margin (SVM); routing badge; test macro-F1 caption; "Run the kn/ta/ml model anyway" when unsupported; token heat strip + top-features view with the decomposition formula; model card with test macro-F1 of all 6 models; routing evidence panel; limitations panel |
| U2 | Sentiment Analysis, "Model features (global)" tab | `/lab/sentiment?tab=features` | model selector (6) × class selector; top ± weights |
| U3 | Pipeline Workbench | `/lab/workbench` | LID → code-mixing → normalisation → sentiment → explanation (uses `/analyze`) |
| U4 | Model Benchmarking, Sentiment tab | `/lab/benchmarks?tab=sentiment` | end-to-end macro-F1 by router (oracle / v1.1 / v2.0); routing accuracy by language; model comparison: macro-F1 bar chart, details table, 6 confusion matrices, "compare both models on your text" with agree / disagree badge |
| U5 | Model Benchmarking, v1 historical tab | `/lab/benchmarks?tab=v1` | sentiment ablation by feature config, paired-bootstrap significance table, macro-F1 by script type, pooled vs routed |
| U6 | Dataset Explorer | `/lab/datasets` | sentiment label distribution after cleaning, cleaning steps; comment browser |
| U7 | Model Registry | `/lab/registry`, `/lab/registry/sentiment-*` | 6 sentiment model cards |
| U8 | Overview, landing page | `/lab`, `/` | readiness dot "Sentiment (kn · ta · ml × LR, SVM)" (expects exactly 6 models); landing card linking to `POST /api/nlp/sentiment` |
| U9 | Retired redirects | `/lab/explainability`, `/lab/models`, `/lab/analytics` | redirect to U2, U4, U5 |

Note: `Overview.tsx:90` checks `sentiment_models.length === 6`, and `ui_audit.mjs:278` expects 6 sentiment
registry cards. Adding models changes both, so new versions must be registered without breaking these checks.

## 4. Defects and inconsistencies found (not fixed; production is frozen for this work)

| # | Severity | Finding | Evidence |
|---|---|---|---|
| F1 | Medium | `/compare` and `/analyze` accept `lid_version` but silently route with LID v1.1; `/compare` also ignores `model` | `routes.py:114,119`; probe |
| F2 | High (reliability) | No abstention and no out-of-distribution warning: forcing a model language on English text returns a positive label at 0.685 | probe; `sentiment.py:130` |
| F3 | High (reliability) | LR "confidence" is an uncalibrated softmax; no ECE or reliability diagram exists for any sentiment model | `sentiment.py:140–143`; no calibration entry in `sentiment_results.json` |
| F4 | Medium | The UI sample "Padam kollam, pakshe climax mosham aayi" is captioned "Malayalam, mixed", but the models cannot output mixed | `Sentiment.tsx:13` |
| F5 | Low | Every prediction shows the in-domain test macro-F1, which can read as a per-prediction reliability score | `service.py:202`; `shared.tsx` caption |
| F6 | Low | The response omits the detected script and the model version, although both are known | `service.py:189–203` |
| F7 | Low | `Explainability` page component is no longer routed (only `GlobalFeatures` is used); dead code | `App.tsx:51` |
| F8 | Info | Kannada root causes from the earlier Stage 1 audit still apply: neutral scarcity in native script, morphology learned as polarity, negation and intensifier failures | earlier audit (`scratchpad/kn_sent/audit_kn.json`) |

## 5. Items in the v2 directive that do not exist today

These cannot be "preserved"; each would be a new, separately approved feature:

1. **Mixed class**: no model, no training data for ta/ml in use, and the API `label` type is a 3-value union.
2. **Emotion analysis**: PLANNED; no labelled data in the project. Adding it would require a dataset first.
3. **Batch analysis**: no endpoint.
4. **Calibrated confidence and abstention**: absent.
5. **Negation / contrast evidence**: absent.
6. **Detected script and model version in the response**: absent (data available internally).

Keyword extraction exists only as the separate Keywords module; it is not part of sentiment.

## 6. Compatibility rules for v2 (proposed)

- Keep `POST /api/nlp/sentiment`, `/compare`, `/analyze`, `/models`, `/models/{id}/features` and their v1
  request fields and defaults. New behaviour is opt-in through a new optional request field
  (e.g. `sentiment_version: "v1" | "v2"`, default `v1`), as LID already does with `version`.
- v2 responses keep every v1 key with the same type. New keys are added, never renamed.
  If a v2 model can say `mixed` or abstain, that only appears when v2 is requested, because current clients
  type `label` as `positive | negative | neutral`.
- v1 models and artifacts stay loadable and selectable, unchanged.
