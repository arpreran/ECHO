---
title: ECHO
emoji: 🗣️
colorFrom: indigo
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
short_description: Multilingual NLP research lab for romanized Dravidian text
---

# ECHO — Multilingual Intelligence Research Lab

> **Code:** https://github.com/arpreran/ECHO · **Live demo:** https://echo-q6ub.onrender.com (the hosted demo shows the most recently deployed build; it sleeps after 15 minutes without visitors, so the first visit can take about a minute).

ECHO is a research platform for **Kannada, Tamil, Malayalam, Telugu and English** text as people actually type it: in native script, in Latin letters (romanized), and mixed together. Its engines are classical, inspectable models trained in this project; no generative AI and no external AI API is used anywhere, and every number in the interface is read from an experiment output file.

| Area | Tools |
|---|---|
| **Language intelligence** | Language Detector (calibrated, abstaining LID v2.0) · Romanized Language Lab · Code-Mixing Analyzer (CMI, M-index, I-index, offsets) · Transliteration Studio (kn, ta, ml, te) |
| **Text analysis** | Sentiment with exact explanations (kn, ta, ml) · Keyword extraction (TF-IDF, YAKE, TextRank) · Topic modeling (LDA, NMF) · Text similarity · Extractive summarization |
| **Research** | Model Registry · Model Benchmarking (old vs new on identical data) · Dataset Explorer · Experiment History · Methodology |

Documentation: [`docs/ECHO_NLP_LAB_2.0.md`](docs/ECHO_NLP_LAB_2.0.md) (architecture, methods, datasets and licences, module status) and [`docs/RESULTS_2.0.md`](docs/RESULTS_2.0.md) (all results, generated from the experiment files). Paper: [`research_paper/ECHO_NLP_Lab_paper.md`](research_paper/ECHO_NLP_Lab_paper.md) with the 2.0 addendum [`research_paper/ECHO_NLP_Lab_2.0_addendum.md`](research_paper/ECHO_NLP_Lab_2.0_addendum.md).

## Architecture

```
Browser ── React + TypeScript (Vite, Tailwind) ──/api──► FastAPI (backend/app/main.py)
           /  landing page (src/landing: canvas 3D language network, live sample)
           app shell: sidebar · command palette (Ctrl/⌘ K)        └─ nlp_lab/  (models loaded once at start-up)
           lazy-loaded pages per tool                                 script.py      Unicode script identification
                                                                      lid.py         LID v1.1 (token decoder, sentiment features)
                                                                      lid_v2.py      LID v2.0 (calibrated, abstaining, 6 classes)
                                                                      codemix.py     code-mixing metrics
                                                                      transliterate.py  noisy-channel transliterator
                                                                      sentiment.py   sentiment + exact explanations
                                                                      textmine.py    keywords, topics, similarity, summaries
                                                                      registry.py    module status + model registry
```

* **No external AI.** Every prediction comes from scikit-learn models or deterministic rules in this repository.
* **Every number is sourced.** Results pages read JSON produced by the experiment scripts; the registry records the source file of each metric.
* **Abstains instead of guessing.** LID v2.0 returns *uncertain* (with its best guess shown separately) below a confidence threshold chosen on validation data.

## Project layout

```
backend/            FastAPI app: app/ (entry, settings), nlp_lab/ (engines + routes), tests/
frontend/           React + TypeScript + Vite + Tailwind + Recharts (charts load only on research pages)
experiments/        training, evaluation and report scripts; results/*.json (never overwritten)
datasets/           processed/ (LID v2 data with provenance), gold/ (annotation tooling), raw/ (downloads, not committed)
models/             trained models (v1 retained, lid_v2/, transliteration/, textmine/), registry.json
docs/               architecture/methodology and generated results
research_paper/     paper, references.bib, generated 2.0 addendum
```

## Requirements (Windows)

* Python 3.11+ and Node.js 20+. No API keys, no GPU.

## Setup

From `E:\ECHO` in PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\pip install -r backend\requirements.txt
npm --prefix frontend install
```

Trained models, processed data and experiment results are included.

## Run

Two terminals from `E:\ECHO`:

```powershell
.venv\Scripts\python -m uvicorn app.main:app --app-dir backend --port 8000
```

```powershell
npm --prefix frontend run dev
```

Open http://localhost:5173 (landing page) or http://localhost:5173/lab (research dashboard). API docs: http://localhost:8000/docs. Health: http://localhost:8000/api/health.

Single-server mode (as in the Docker image): `npm --prefix frontend run build`, then start uvicorn and open http://localhost:8000.

Performance (laptop CPU, measured by `experiments/audit/api_audit.py`): language identification about 5 ms per request, about 200 requests/s on one worker; cold start about 10 s; about 2 GB RAM per worker (the 800k-feature v2 vocabulary). For more concurrent users add `--workers 2`. No GPU is used: every model is a linear classifier.

**Demonstration path:** Research Dashboard → Language Detector (`Yeno hengidiyaa`, `nan`, `ಇವತ್ತು class ತುಂಬಾ boring ide`, `123 !!`) → Code-Mixing Analyzer → Transliteration Studio → Model Benchmarking → Model Registry. Tools accept deep links, e.g. `/lab/language?text=nan%20office%20ge%20hogbeku`.

## Tests

```powershell
.venv\Scripts\python -m pytest -c backend\pytest.ini --rootdir backend backend\tests
npm --prefix frontend test
npm --prefix frontend run build
node scripts\e2e\ui_audit.mjs          # end-to-end: 82 interactive browser checks, including the landing page (needs Chrome and the server on :8000 serving the build)
```

Audit tools (December 2026; results in `experiments/results/audit/`, report in [`docs/AUDIT_2.0.md`](docs/AUDIT_2.0.md)):

```powershell
.venv\Scripts\python experiments\audit\verify_models_and_results.py   # registry vs disk, prediction reproduction, metric recomputation, leakage
.venv\Scripts\python experiments\audit\lid_stress_test.py             # 72-item diagnostic LID probe (auditor-written, not a gold set)
.venv\Scripts\python experiments\audit\api_audit.py                   # endpoints, validation, latency, concurrency, static-file safety
```

The NLP tests use the trained models; they include a check that each sentiment explanation exactly reproduces the model score, that token offsets index the original text, that the processed splits are leak-free, and that the v1 API contract is unchanged.

## API overview

* `GET /api/health`
* **Language intelligence:** `POST /api/nlp/language-identification` and `/code-mixing` (`"version": "v1"` default, or `"v2"`; v2 accepts `"token_tagger": "v1.1" | "v2.0"`), `POST /api/nlp/romanized/normalize`, `POST /api/nlp/transliterate`, `GET /api/nlp/lid/v2/info`
* **Text analysis:** `POST /api/nlp/sentiment` (`"lid_version": "v1" | "v2"`), `/compare`, `/analyze`, `/keywords`, `/topics`, `/similarity`, `/summarize`
* **Research:** `GET /api/nlp/modules`, `/registry`, `/benchmarks/lid`, `/research/v2`, `/experiments`, `/datasets/inventory`, `/datasets`, `/datasets/samples`, `/models`, `/models/{id}/features`, `/results`, `/inference-log` (latencies only, no text)

## Data and models

To rebuild everything from the raw corpora (Dakshina v1.0, Aksharantar, DravidianCodeMix-2020, Tatoeba; download locations and checksums are in `datasets/processed/lid_v2/manifest.json`):

```powershell
# v1 (historical, retained)
.venv\Scripts\python experiments\train_lid.py
.venv\Scripts\python experiments\context_lid.py
.venv\Scripts\python experiments\short_text_lid.py
.venv\Scripts\python experiments\run_sentiment.py
# 2.0
.venv\Scripts\python experiments\lid_v2\build_datasets.py
foreach ($f in 'char25','char26','word12','char25+word12','char26+word12') { .venv\Scripts\python experiments\lid_v2\train_v2.py bench --feature $f }
.venv\Scripts\python experiments\lid_v2\train_v2.py final
.venv\Scripts\python experiments\lid_v2\train_v2.py ablate
.venv\Scripts\python experiments\lid_v2\train_v2.py word
.venv\Scripts\python experiments\lid_v2\train_v2.py tune-context
.venv\Scripts\python experiments\lid_v2\train_v2.py predict-test
foreach ($s in 'v1.1','v1.0','langid') { .venv\Scripts\python experiments\lid_v2\baseline.py predict --system $s }
.venv\Scripts\python experiments\lid_v2\compare_report.py
.venv\Scripts\python experiments\transliteration\train_translit.py
.venv\Scripts\python experiments\textmine\build_resources.py
.venv\Scripts\python experiments\sentiment_v2\routing_comparison.py
.venv\Scripts\python experiments\build_registry.py
.venv\Scripts\python experiments\build_research_index.py
.venv\Scripts\python experiments\make_results_doc.py
```

All runs are seeded (42). Key outputs:

| File | Contents |
|---|---|
| `models\lid\*.joblib` | LID v1.1 (retained: v1 API, default token tagger, sentiment features) |
| `models\lid_v2\v2.0\` | LID v2.0 sentence + word models and metadata (temperature, thresholds, context weights) |
| `models\lid_v2\baselines\v1_0_5class\` | Historical v1.0 system, restored for comparison |
| `models\sentiment\*.joblib` | Sentiment models (kn, ta, ml × LR, SVM) |
| `models\transliteration\v1\*.joblib` | Transliterators (kn, ta, ml, te) |
| `models\registry.json` | Generated model registry |
| `experiments\results\lid_v2\comparison_report.json` | v1.0 / v1.1 / langid / v2.0 on the same cleaned test split |
| `experiments\results\experiment_index.json`, `dataset_inventory.json` | Indexes behind Experiment History and Dataset Explorer |

## Module status

| Module | Status |
|---|---|
| Language identification (v2.0), transliteration, sentiment, evaluation center | COMPLETE |
| Romanized processing, code-mixing analysis, keywords, topics, similarity, summarization | EXPERIMENTAL (not adequately validated; see the Overview page for the reason per module) |
| Emotion detection, named entity recognition, POS tagging | PLANNED (no labelled data or validated model in the project; not shown in the interface) |

## Troubleshooting

| Symptom | Fix |
|---|---|
| Banner “models missing” / status dot red | Run the training commands above, or check `GET /api/health` → `nlp_lab.errors`. |
| `InconsistentVersionWarning` from scikit-learn | Install the pinned versions: `.venv\Scripts\pip install -r backend\requirements.txt`. |
| `npm` build fails with `esbuild ... ENOENT` | Keep the project in a normal folder such as `E:\ECHO`. |
| Port already in use | Stop the other process, or run uvicorn with `--port 8001` and change the proxy target in `frontend\vite.config.ts`. |

## Known limitations

* No human-annotated gold set exists yet (tooling in `datasets/gold/lid_v2/`); code-mixed token accuracy is measured on synthetic data only.
* Telugu data is formal (Dakshina) only; informal romanized Telugu is not covered.
* Validation and test data come from the same corpora as training (in-domain).
* Short inputs remain the hardest case; LID v2.0 abstains more often there by design.
* Sentiment covers Kannada, Tamil and Malayalam YouTube comments only.
* Historical v1.1 evaluation (kept for comparison): 13-class sentence LID reached 93.9–99.5% on inputs of four or more words but 58.3% on 1–3-word inputs; word-level LID 60% on held-out words. Corrected v1 metrics are in `experiments/results/lid_v2/v1_metrics_corrected.json`.
