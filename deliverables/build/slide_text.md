<!-- Slide number: 1 -->
![A picture containing text, logo, font, graphics Description automatically generated](Google Shape;60;p14)
School of Computer Science and Engineering
ECHO
Complete Multilingual NLP Research Platform
Language identification · Code-mixing · Transliteration · Sentiment analysis
Project Guide:
Priyanka S Shivaramaiah
Assistant Professor
School of Computer Science and Engineering
RV University, Bengaluru
Presented by
Preran A R
USN: 1RUA24CSE0332
B.Tech (Hons.) CSE

### Notes:
Good morning. ECHO is a multilingual NLP research platform for the way people in India actually type: their own languages, often in English letters, mixed with English. Today I cover the whole platform and the new Sentiment v2 research build.

<!-- Slide number: 2 -->
Introduction
1
2
3
Identify
Language and script of every sentence and word: 13 languages, native or English letters
Analyse
Code-mixing scores, transliteration, sentiment, keywords, topics and summaries
Explain and evaluate
Exact explanations, model registry, benchmarks and dataset tools
Purpose: a research lab for mixed, romanized Indian text. Classical models trained in this project; no external AI API.

### Notes:
ECHO does three things. It identifies the language and script of every sentence and word. It analyses the text: how mixed it is, what it says in native script, and the sentiment. And it explains and evaluates every model, so the results can be checked.

<!-- Slide number: 3 -->
Problem Statement
People type Indian languages in English letters
They mix languages inside one sentence
One word, many spellings: naan, nan, nanu
Sentiment models trained on comments misread formal or factual text
Kannada + English
“nan office ge hogbeku today”
Factual Kannada → v1 says positive
“ಕಂಪನಿಯ ವಾರ್ಷಿಕ ಸಭೆ ನಾಳೆ ಬೆಳಿಗ್ಗೆ ಹತ್ತು ಗಂಟೆಗೆ ನಡೆಯಲಿದೆ.”
6.0%
of 68,329 romanized test sentences identified correctly by langid.py

### Notes:
Standard tools assume native script. On 68,329 romanized test sentences the popular langid.py identified only 6.0%. A second problem appears in sentiment: models trained on YouTube comments call a plain factual Kannada sentence positive.

<!-- Slide number: 4 -->
Background and Existing System
General LID tools (e.g. langid.py) assume native script
Shared-task baselines on DravidianCodeMix: 3 classes, YouTube comments only
Transformers (IndicBERT, MuRIL): heavy to train and serve, hard to explain
ECHO v1: 3 classes, uncalibrated confidence, no abstention, no batch
![v1_sentiment_4434840x945664.png](Picture 99)
Motivation
Explainable, CPU-only models for romanized and code-mixed text
that also say when they are unsure
Above: ECHO v1 explains every token's contribution (v1 stays the production default).

### Notes:
Existing tools either assume native script, or are trained on one domain, or are large models that are hard to explain and run. ECHO v1 already explained every prediction, but it had three classes, no calibrated confidence and no way to say it was unsure. That motivated Sentiment v2.

<!-- Slide number: 5 -->
Objectives
Identify 13 languages in native and English letters
LID v1.1 and v2.0, sentence and word level
Done
Measure code-mixing and normalise spellings
CMI, M-index, I-index, switch points
Done
4-class sentiment with calibrated confidence
v2: abstention, batch, evidence
Research
Honest evaluation on independent data
gold sets, leakage audits, human review
Ongoing
Constraint: classical, CPU-only models trained in this project; every number traceable to a results file.

### Notes:
The objectives: identify thirteen languages, measure code-mixing, build an explainable four-class sentiment model that reports calibrated confidence and abstains when unsure, and evaluate honestly on independent data.

<!-- Slide number: 6 -->
Technologies Used
Python
FastAPI
scikit-learn
React + TS
Tailwind
All models run on CPU; no external AI API is ever called
Backend
API
FastAPI + Uvicorn
Pydantic-validated REST endpoints
Models
ML
Char + word TF-IDF
Logistic Regression, Linear SVM, n-gram LM transliterator
Frontend
UI
React 19, Recharts
Research-lab pages for every module
Quality
QA
pytest, Vitest, headless Chrome
SHA-256 manifests, leakage audits

### Notes:
The stack is Python with FastAPI and scikit-learn on the backend, and React with TypeScript on the frontend. The models are TF-IDF character and word n-grams with Logistic Regression and Linear SVM. Quality is checked with pytest, Vitest and headless-Chrome tests, plus checksums and leakage audits for every dataset.

<!-- Slide number: 7 -->
Methodology and Architecture
Input
Native, romanized or mixed text
single text or batch
Script + LID
Unicode script profile
LID per sentence and word
Analysis
Code-mixing scores
spelling folding, transliteration
Sentiment
v1: 3 classes
v2: 4 classes, calibrated
React lab → FastAPI /api/nlp → classical engines → versioned models and registry
Selection on dev data only; each test set used once; results and models SHA-256 tracked
Every sentiment answer decomposes exactly into word and feature contributions

### Notes:
Text flows from the React lab to the FastAPI backend. First the script profile and language identification, then code-mixing analysis and normalisation, then sentiment. Models are chosen on development data only, and each test set is used once.

<!-- Slide number: 8 -->
Modules and Solution
Language ID
Word tagging
Code-mixing
Romanized text
Transliteration
Sentiment v1
Sentiment v2
Keywords
Topics
Similarity
Summaries
NER / POS (planned)
Emotion (planned)
Gold = complete and evaluated on held-out data · teal = experimental or research · grey = planned (no labelled data)
13-language LID: 93.8% on 67,021 test sentences; DravidianCodeMix, Dakshina, Aksharantar, IndicSentiment
Built-in dataset explorer, model registry, benchmarks and experiment history

### Notes:
These are the modules. Gold ones are complete and evaluated on held-out data. Teal ones work but are experimental or research, including Sentiment v2. NER, POS and emotion are planned only, because no labelled data exists in the project.

<!-- Slide number: 9 -->
Implementation and Results
Live: Sentiment v2, 4 classes with calibrated confidence
98.2%
LID v2.0 on 129,548 test sentences (langid.py: 49.1%)
![v2_analyse_contrast_ml_5623560x2724912.png](Picture 101)
326/326
automated checks pass: backend, browser and data tools

### Notes:
Language identification v2 reaches 98.2% on 129,548 held-out sentences. 326 of 326 automated checks pass. On the right is the working Sentiment v2 page: it predicts one of four classes, shows calibrated confidence, highlights the negation word, and explains the score.

<!-- Slide number: 10 -->
Conclusion

### Chart

| Category | v1 (production) | v2 (3-class readout) |
| --- | --- | --- |
| Kannada | 0.68 | 0.71 |
| Tamil | 0.61 | 0.61 |
| Malayalam | 0.77 | 0.76 |
| Kannada gold* | 0.35 | 0.36 |

Macro-F1, same test rows for v1 and v2
LR · v2 scored on its 3 v1 classes · *357 reviewed Kannada sentences (provisional)
v2 adds mixed, calibration (test ECE ≤ 0.05), abstention, batch and evidence
Polarity quality held in all 3 languages; Kannada SVM on the gold set +0.06
Not solved: factual Kannada still read as polar (95%)

### Notes:
To conclude: v2 keeps in-domain quality and adds the mixed class, calibrated confidence, abstention, batch analysis and evidence. On the reviewed Kannada set the SVM improves significantly, but factual Kannada sentences are still read as positive or negative. That needs verified native-script data, which is the next step. The chart scores v2 on the three classes v1 knows. Counted as full 4-class output, v2's 'mixed' predictions on rows without a mixed label cost between 0 and 0.03 macro-F1, most for Tamil, whose data has the largest mixed class.

<!-- Slide number: 11 -->
Future Scope
Data and evaluation
Second annotator, then freeze the Kannada gold set
Verify the 184-sentence Kannada dev set
Human-reviewed Tamil and Malayalam sets
Native-script neutral training data
Platform
Sentiment for Telugu and more languages
Emotion, NER, POS once labelled data exists
Compare IndicBERT / MuRIL within a CPU budget
Deploy v2 (runs locally; not deployed yet)
Tried and rejected: Wikipedia text as neutral, it taught "formal = neutral"

### Notes:
Next steps are mainly data: a second annotator to freeze the Kannada gold set, a verified development set, and reviewed Tamil and Malayalam sets. Adding Wikipedia text as neutral made factual sentences neutral but also turned formal opinions neutral, so it was rejected. The v2 research build runs locally; it has not been deployed.

<!-- Slide number: 12 -->
![A picture containing text, logo, font, graphics Description automatically generated](Google Shape;60;p14)
School of Computer Science and Engineering
Thank You
Questions are welcome
ECHO · Multilingual NLP Research Platform
Project Guide:
Priyanka S Shivaramaiah
Assistant Professor
School of Computer Science and Engineering
RV University, Bengaluru
Presented by
Preran A R
USN: 1RUA24CSE0332
B.Tech (Hons.) CSE

### Notes:
Thank you. I am happy to take questions or show the live lab.
