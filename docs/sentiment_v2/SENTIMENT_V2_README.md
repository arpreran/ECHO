# ECHO Sentiment v2 (research build)

v2 is **opt-in**. The production v1 sentiment (3 classes) is unchanged and remains the default everywhere.

## Run it locally

From PowerShell, with the existing ECHO Python environment (`E:\ECHO\.venv`, used read-only):

```powershell
# build the frontend and serve app + API on http://127.0.0.1:8010
powershell -ExecutionPolicy Bypass -File E:\ECHO-research\kn-sentiment-v2\scripts\run_research_app.ps1
# then open  http://127.0.0.1:8010/lab/sentiment?gen=v2
```

Port 8010 keeps it apart from the production backend on :8000. Use `-Port 8011` for another port, or `-SkipBuild`
after the first build.

Development mode, with hot reload:

```powershell
cd E:\ECHO-research\kn-sentiment-v2
E:\ECHO\.venv\Scripts\python -m uvicorn app.main:app --app-dir backend --port 8010
# second terminal:
cd E:\ECHO-research\kn-sentiment-v2\frontend; $env:ECHO_API='http://127.0.0.1:8010'; npm run dev -- --port 5180
```

## What v2 adds

| Capability | Where |
|---|---|
| 4 classes: positive, negative, neutral, mixed | `POST /api/nlp/sentiment` with `sentiment_version: "v2"` |
| Calibrated confidence | `probabilities` = softmax(decision scores / T); T fitted per model on DravidianCodeMix dev |
| Abstention | `abstained`, `abstention.threshold` (chosen on dev; target selective risk 0.25, min coverage 0.5); `abstain: false` turns it off; the best-guess `label` is always returned |
| Language, script, model version | `language`, `script`, `model_version`, `artifact_sha256_16`, `licence_note` |
| Warnings (v2 only, decision D7) | `language_mismatch`, `unsupported_language_forced`, `very_short_input`, `low_confidence` |
| Negation and contrast evidence | `linguistic_evidence` (cue spans and clauses). Kannada rules were checked against AI-drafted spans; Tamil and Malayalam lists are unvalidated |
| Batch | `POST /api/nlp/sentiment/batch` (1–100 texts, v1 or v2; per-item errors inline) |
| LR vs SVM, analyze | `/api/nlp/compare` and `/api/nlp/analyze` with `sentiment_version: "v2"` (v2 honours `lid_version`) |
| Models, global features, evaluation | `GET /api/nlp/models?sentiment_version=v2`, `/models/{id}/features?sentiment_version=v2`, `GET /api/nlp/sentiment/v2/info` |
| UI | Sentiment page → "Model generation: v2", with tabs Analyse & explain, LR vs SVM, Batch, Evaluation, Model features |

Everything from v1 is kept in v2:
- automatic and manual language selection, LID v1 / v2 routing;
- romanized and code-mixed input;
- LR and SVM;
- decision scores;
- exact token explanations;
- global features.

## Training and evaluation (reproducible)

```powershell
cd E:\ECHO-research\kn-sentiment-v2
E:\ECHO\.venv\Scripts\python experiments\sentiment_v2_research\stage4\train_v2.py kn      # also: ta, ml
E:\ECHO\.venv\Scripts\python experiments\sentiment_v2_research\stage4\ablation_wiki_kn.py # research ablation, not served
E:\ECHO\.venv\Scripts\python experiments\sentiment_v2_research\stage4\summarize.py        # results/SUMMARY.md
```

**Selection protocol:**
- **Data:** DravidianCodeMix 4-class (Mixed_feelings → mixed).
- **Grid:** the v1 feature configs and `word+char+norm+lang`, with or without cue features, with or without
  romanized→native augmentation, × C × {LR, SVM}.
- **Selection:** highest **dev** 4-class macro-F1.
- **Test sets:** DCM test, IndicSentiment and the Kannada candidate are each evaluated once, after selection.

Results are in `experiments/sentiment_v2_research/stage4/results/` (`SUMMARY.md`).

## Tests

```powershell
cd E:\ECHO-research\kn-sentiment-v2\backend; E:\ECHO\.venv\Scripts\python -m pytest -q            # incl. tests/test_sentiment_v2.py
cd E:\ECHO-research\kn-sentiment-v2; node scripts\e2e\sentiment_v2_ui.mjs http://127.0.0.1:8010   # needs the app running
```

## Licences and limits

- **Licences:**
  - models trained with transliteration augmentation are **research-only** (Dakshina-trained transliterator,
    CC BY-SA 4.0, D8); the model's `licence_note` says so;
  - DravidianCodeMix is CC BY 4.0; IndicSentiment (CC0) is used for evaluation only.
- **Kannada candidate:** the 357-row set is unfrozen (second annotator pending), so its results are provisional.
- **Emotion:** remains PLANNED. No emotion output exists.
