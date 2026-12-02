# 9. Emotion analysis: data requirements (status stays PLANNED)

No emotion labels, models or predictions will be produced. This file records what would be needed before
emotion analysis could be built honestly.

## 9.1 Why it cannot be built now

- **No data:** the project has no emotion-labelled text in kn, ta, ml or te (native or romanized).
- **No substitutes:** sentiment labels cannot be converted to emotions; negative does not tell you anger vs fear
  vs sadness.
- **Not validated:** a lexicon or zero-shot approach would produce outputs nobody has checked. The registry entry
  already rejects that (`registry.py`: "a lexicon or zero-shot substitute would be unvalidated").

## 9.2 Requirements before any emotion work starts

| Area | Requirement |
|---|---|
| Label scheme | Decide and document before annotation: e.g. Ekman-6 + neutral, or a task-specific set. Single-label or multi-label must be decided up front, since it changes metrics and UI |
| Definition | Writer-expressed emotion, consistent with the sentiment policy. Emotion of people described in the text is not the writer's emotion |
| Guidelines | Written guidelines with at least 3 examples per class per language, plus the hard cases (sarcasm, quoted speech, questions, mixed emotion) |
| Annotators | At least 2 independent native speakers per language; report Cohen's / Fleiss' κ per class; adjudication record like the kn sentiment one |
| Size (minimum to report anything per class) | About 300 training and 100 test items **per class per language**, with script coverage matching use (romanized share as in DCM) |
| Splits | Fixed train / dev / test; leakage audit against all sentiment sets; test-only discipline as in report 4.5 |
| Licence | Redistributable licence recorded per source; no scraping of platforms whose terms forbid it |
| Existing public data | Candidates must be checked for availability, licence, label scheme and quality before use. For example, DravidianLangTech shared tasks have released Tamil emotion data from YouTube comments. **Not verified here:** availability, licence and the label set must be confirmed, and similar resources for kn and ml are not known to exist |
| Evaluation | Per-class P / R / F1, macro-F1, confusion matrix, calibration; per-script slices; human-reviewed challenge set like the kn sentiment candidate |
| Product | Opt-in research endpoint first. UI wording shows emotion as an estimate with confidence, never as a diagnosis of a person |

## 9.3 Decision points

1. **Label set:** which scheme to use.
2. **Languages:** which languages first (Tamil is the only one with plausible public data).
3. **Funding:** whether to fund human annotation (at least 2 annotators × about 2,000 items per language).
