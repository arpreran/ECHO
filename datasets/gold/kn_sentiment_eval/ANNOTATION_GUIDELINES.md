# ECHO Kannada sentiment evaluation set: annotation guidelines (v0.1)

**Status: DRAFT, NOT VERIFIED.** Claude drafted the sentences and proposed the labels. They are not ground truth
until a Kannada speaker has checked every row (see "Verification procedure"). Until then the file name carries
`_UNVERIFIED`, and no result computed on it may be called a gold-standard benchmark.

**Use restrictions.** This set is for evaluation only. It must never be used for training, model selection,
hyper-parameter search, feature design that inspects its errors, or choosing an abstention threshold. All of those use
DravidianCodeMix train/dev or other separately approved data.

## 1. What is annotated

- **Unit:** the whole input, which may be one or several sentences. It gets one label.
- **Perspective:** the stance of the **writer**, not whether the events described are good or bad.
  - "ಅಪಘಾತದಲ್ಲಿ ಇಬ್ಬರು ಮೃತಪಟ್ಟರು" ("Two people died in the accident"), reported flatly, is **neutral**.
  - "ಅವರ ನಿಧನದ ಸುದ್ದಿ ಕೇಳಿ ಮನಸ್ಸಿಗೆ ತುಂಬಾ ನೋವಾಯಿತು" ("Hearing of their death hurt me deeply") is **negative**, because the writer expresses an emotion.

## 2. Labels

| Label | Definition | Example |
|---|---|---|
| positive | The writer expresses a favourable evaluation, emotion, praise, thanks or good wishes, and no unfavourable one. | ಈ ಸಿನಿಮಾ ನಿಜವಾಗಿಯೂ ಅದ್ಭುತವಾಗಿದೆ, ಎಲ್ಲರೂ ನೋಡಲೇಬೇಕು. |
| negative | The writer expresses an unfavourable evaluation, complaint, anger, sadness or disappointment, and no favourable one. | ಈ ಉತ್ಪನ್ನದ ಗುಣಮಟ್ಟ ಅತ್ಯಂತ ಕಳಪೆಯಾಗಿದೆ. |
| neutral | No evaluative stance by the writer: facts, schedules, reports, information questions, requests and instructions. Also lukewarm "neither good nor bad" verdicts (rule 4c). | ರೈಲು ಬೆಳಿಗ್ಗೆ ಎಂಟು ಗಂಟೆಗೆ ಬೆಂಗಳೂರಿನಿಂದ ಹೊರಡುತ್ತದೆ. |
| mixed | The writer expresses both a favourable and an unfavourable evaluation, on the same or different aspects, and neither is marked as the overall verdict. | ಊಟ ರುಚಿಯಾಗಿತ್ತು, ಆದರೆ ಸೇವೆ ತುಂಬಾ ನಿಧಾನವಾಗಿತ್ತು. |

`acceptable_alternative`: a second label a careful annotator could defend.
- **Strict** metrics (the headline numbers) use only the gold label.
- **Lenient** metrics also accept the alternative.
- Both are always reported.

## 3. Decision rules (apply in order)

1. **Is there any evaluative stance or emotion from the writer?** If not, the label is **neutral**. This covers:
   - facts, including facts about good or bad events (rule 6);
   - plans and schedules;
   - information questions;
   - requests and instructions.
2. **One polarity only:** label it positive or negative. Intensifiers (ತುಂಬಾ, ಬಹಳ, ಅತ್ಯಂತ) don't change the polarity.
3. **Both polarities present:**
   - **a. Explicit overall verdict:** label it with the verdict's polarity, with `acceptable_alternative = mixed`. Examples of verdicts: ಒಟ್ಟಾರೆ ("overall"), "worth buying", "don't buy", "I'll come again", "I won't go again".
     - ಸ್ವಲ್ಪ ದುಬಾರಿ, ಆದರೆ ಒಟ್ಟಾರೆ ಖರೀದಿಸಲು ಯೋಗ್ಯ ("A bit expensive, but overall worth buying") → positive, alternative mixed.
   - **b. Otherwise:** label it **mixed**. This includes plain "X is good, but Y is bad". We do **not** follow the "clause after *but* wins" heuristic.
4. **Negation:**
   - **a. Negated positive is negative:** ಇಷ್ಟವಾಗಲಿಲ್ಲ ("didn't like"), ಚೆನ್ನಾಗಿಲ್ಲ ("not good"), ಶಿಫಾರಸು ಮಾಡುವುದಿಲ್ಲ ("won't recommend").
   - **b. Negated negative is positive**, with alternative neutral when it reads only as "acceptable":
     - ಒಂದು ಕ್ಷಣವೂ ಬೋರ್ ಆಗಲಿಲ್ಲ ("not boring for a moment") → positive.
     - ಪರವಾಗಿಲ್ಲ, ಒಮ್ಮೆ ನೋಡಬಹುದು ("not bad, can watch once") → positive, alternative neutral.
   - **c. Lukewarm, "neither good nor bad" is neutral**, with alternative mixed or negative:
     - ಕೆಟ್ಟದಲ್ಲ, ಆದರೆ ಅತ್ಯುತ್ತಮವೂ ಅಲ್ಲ ("not bad, but not excellent either") → neutral, alternative mixed. This is the project owner's expectation for test sentence 3.
     - A bare ಪರವಾಗಿಲ್ಲ ("it's alright") → neutral, alternative positive.
   - **d. Negating a fact stays neutral:** ಇಂದು ರೈಲು ಸಂಚಾರ ಇರುವುದಿಲ್ಲ ("There is no train service today").
5. **Questions:**
   - An information question is neutral, even if it contains polarity words: ಈ ಫೋನ್ ಒಳ್ಳೆಯದೇ ಅಥವಾ ಕೆಟ್ಟದೇ? ("Is this phone good or bad?").
   - A rhetorical or evaluative question takes the polarity it implies: ಇಷ್ಟು ಕೆಟ್ಟ ಸೇವೆಯನ್ನು ಯಾರಾದರೂ ಸಹಿಸುತ್ತಾರಾ? ("Would anyone put up with such bad service?") → negative.
6. **Reported events with an obvious polarity:**
   - Neutral by rule 1, with alternative set to the event's polarity, and tagged `event_positive` / `event_negative`.
   - Examples: a team won, a price fell, a fire broke out.
   - These are reported separately, so false positives and false negatives on factual text can be measured both strictly and leniently.
7. **The writer's emotional reaction is not neutral:** ಬೇಸರವಾಯಿತು ("I got upset"), ಹೆಮ್ಮೆ ತಂದಿದೆ ("made us proud"), ನೋವಾಯಿತು ("it hurt").
8. **Greetings and thanks are positive**, with alternative neutral for a bare ಧನ್ಯವಾದಗಳು ("thank you"). A bare acknowledgement (ಸರಿ, "OK") is neutral.
9. **Spelling and script never change the label.** A romanized or misspelt sentence gets the same label as its standard Kannada-script form.

**Out of scope in v0.1:** sarcasm and irony, offensive or hate speech, and comparisons between two products. These are listed as limitations, not silently labelled.

## 4. How mixed sentences are evaluated

The current production models have only three classes and cannot output *mixed*. Mixed items are therefore:
- **never merged into neutral** and never dropped;
- reported in their own table:
  - the distribution of predictions;
  - the abstention or "uncertain" rate for models that can abstain;
  - mixed recall and precision for any model that has a mixed output;
- **excluded from the 3-class macro-F1**, which is computed over positive, negative and neutral gold items only, with a note saying so.

## 5. Categories

| Category | n | What it tests |
|---|---|---|
| strong_positive / strong_negative | 31 / 31 | Clear single-polarity opinions across domains (product, service, film, food, travel, public life, health) |
| neutral_factual_everyday | 33 | Everyday statements with no opinion, including product and service vocabulary used neutrally |
| neutral_formal | 24 | News and encyclopedic register with no opinion |
| formal_opinion | 24 | The **same formal register** but opinionated (12 positive, 12 negative). It guards against the "formal = neutral" shortcut. |
| factual_event_polarity | 16 | Reported good or bad events (rule 6) |
| mixed | 30 | Both polarities, no overall verdict |
| negation | 30 | Negated positive (12), negated negative (8), lukewarm (6), negated facts (4) |
| contrastive | 24 | ಆದರೆ / ಆದರೂ / -ಇದ್ದರೂ / ಆದ್ರೆ: overall verdict (8), non-evaluative contrast (6), concessive (6), colloquial (4) |
| question | 18 | Information questions (11) and rhetorical evaluative questions (7) |
| short | 18 | 1 to 3 words |
| long | 12 | Multi-clause, mostly 20 words or more |
| spelling_variation | 18 | Spoken forms, slang, misspellings, elongation, an explicit ZWNJ, English written in Kannada script |
| romanized | 36 | Latin-script Kannada (the dominant form in the training data) |
| code_mixed | 12 | Kannada script plus English words in Latin script |

**Facets (`tags`)** cut across categories and are reported as their own groups: `negation`, `contrast`, `formal`, `colloquial`, `intensifier`, `question`, `code_mixed`, `event_positive`, `event_negative`, `lukewarm`, and the domain tags. Script (`native`, `romanized`, `mixed_script`) and `length_bucket` are **computed** from the text by `build_eval.py`, not typed by hand.

## 6. Verification procedure

1. **Open** `kn_sentiment_eval_v0.1_UNVERIFIED.csv`. It is UTF-8 with BOM, so Kannada displays correctly in Excel.
2. **For every row, fill `verified_label`** with one of:
   - `positive`, `negative`, `neutral` or `mixed`;
   - `drop`, if the sentence is unnatural, ungrammatical or ambiguous beyond repair.
3. **Use `verifier_notes`** for corrected Kannada wording, a different `acceptable_alternative`, or a reason.
   - If you correct the text, the corrected text replaces the draft and the row is re-checked for overlap with the training data.
4. **If possible, a second Kannada speaker labels the same file independently**, so human–human agreement can be measured.
5. **What I will report:**
   - agreement between the draft labels and each verifier: raw agreement and Cohen's κ, per category;
   - agreement between the two verifiers;
   - every disagreement.
6. **The verified file becomes `kn_sentiment_eval_v1.0.csv`.**
   - Its sha256 is recorded in `build_report.json`.
   - It is frozen: any later change creates a new version, and results always name the version they used.

## 7. Known limitations of this draft

- **Written by a model, not collected from real users.** It is cleaner and more standard than real comments, and some phrasing may be unnatural. Verifiers should flag this.
- **The romanized (36) and code-mixed (12) portions are small.** Their per-group metrics will have wide confidence intervals, which will be reported.
- **Small groups:** most cells have 12 to 30 items. Results are reported with bootstrap 95% confidence intervals, and no claim is made from a difference smaller than its interval.
- **Seven sentences come from the project owner's manual test** (`source = project_owner_manual_test`). They are kept so the original observations are re-measured. Because they motivated this work, results are also reported with them excluded.
- **No overlap with training data:** `build_eval.py` found no exact overlap with any of the 7,671 DravidianCodeMix Kannada rows. The two near-matches are the generic phrases ಸೂಪರ್ ("super") and ತುಂಬಾ ಚೆನ್ನಾಗಿದೆ ("very good").
