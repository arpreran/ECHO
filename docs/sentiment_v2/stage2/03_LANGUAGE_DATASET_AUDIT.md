# 3. Language-specific dataset audit

Sources:
- the audit output `experiments/sentiment_v2_research/stage2/results/leakage_audit.json` (sections D and B);
- the production cleaning `backend/nlp_lab/data.py:clean_for_sentiment`;
- the Stage 1 IndicSentiment inspection (kn files) and the IndicXTREME paper, appendix G.

No dataset was modified.

## 3.1 DravidianCodeMix-2020 sentiment (YouTube movie-trailer comments, CC BY 4.0)

**Raw labels (all splits).** Mixed_feelings and not-<lang> rows are dropped by the 3-class cleaning.

| Lang | Rows | positive | negative | unknown_state (→ neutral) | Mixed_feelings | not-<lang> |
|---|---|---|---|---|---|---|
| kn | 7,671 | 3,518 | 1,484 | 842 | 691 | 1,136 |
| ta | 44,020 | 24,873 | 5,228 | 6,904 | 4,928 | 2,086 (+1 empty label) |
| ml | 19,616 | 7,907 | 2,600 | 6,502 | 1,162 | 1,445 |

**After production cleaning (3-class, as used by the deployed models):**

| Lang | Split | negative | neutral | positive | n |
|---|---|---|---|---|---|
| kn | train / dev / test | 1,179 / 157 / 142 | 655 / 77 / 83 | 2,628 / 319 / 336 | 4,462 / 553 / 561 |
| ta | train / dev / test | 4,143 / 517 / 544 | 5,497 / 716 / 619 | 19,724 / 2,409 / 2,456 | 29,364 / 3,642 / 3,619 |
| ml | train / dev / test | 1,964 / 241 / 262 | 4,909 / 605 / 581 | 6,181 / 731 / 712 | 13,054 / 1,577 / 1,555 |

**Script profile of the cleaned data:**

| Lang | romanized | native | mixed script |
|---|---|---|---|
| kn | 3,799 (68%) | 976 (18%) | 801 (14%) |
| ta | 29,382 (80%) | 5,503 (15%) | 1,737 (5%) |
| ml | 8,807 (54%) | 4,347 (27%) | 3,030 (19%) |

**Label × script, cleaned, all splits:**

| Lang | positive (rom / nat / mix) | negative | neutral |
|---|---|---|---|
| kn | 2,045 / 761 / 477 | 1,050 / 160 / 268 | 704 / **55** / 56 |
| ta | 19,627 / 3,933 / 1,028 | 4,456 / 528 / 220 | 5,299 / 1,042 / 489 |
| ml | 4,348 / 1,832 / 1,444 | 1,291 / 741 / 435 | 3,168 / 1,774 / 1,151 |

### Per-language findings

**Kannada**
- **Smallest set:** 4,462 training rows.
- **Native-script neutral is nearly absent:** 55 rows across all splits. Native-script negative has only 160.
  This is the data-side root cause of the Stage 1 failures: Kannada morphology was learned as polarity, and
  factual native sentences come out positive or negative.
- **Mixed_feelings:** 691 rows, 72% romanized and only 88 native.
- **Gap:** no in-domain source of native neutral or native mixed text exists in the project.

**Tamil**
- **Largest set, most skewed:** 67% positive in train, and 80% romanized.
- **Low macro-F1:** the deployed macro-F1 (0.615) is limited by the negative and neutral F1 (about 0.51).
- **Largest Mixed_feelings pool:** 4,928 rows.

**Malayalam**
- **Most balanced:** 38% neutral, and the native share (27%) is the best of the three.
- **Highest deployed F1:** macro-F1 0.77.
- **Mixed_feelings:** 1,162 rows.

**All three languages**
- **Domain:** one domain (movie-trailer comments); no formal, news or product text.
- **Label quality:**
  - `unknown_state` was defined by the dataset as "no sentiment expressed", which fits the strict neutral policy;
  - Mixed_feelings has no documented agreement figure in the project files;
  - a `not-<lang>` rate of 5–15% shows label noise from language mixing.

## 3.2 IndicSentiment (CC0; ai4bharat, IndicXTREME)

| Property | Value |
|---|---|
| Origin | Annotator-written English product reviews, manually translated into 13 Indic languages (**13-way parallel**: the same items in every language) |
| Labels | Positive / Negative only (no neutral, no mixed); 2 annotators per language |
| kn files present | `datasets/downloads/indicsentiment_kn/kn_validation.jsonl` (156: 75 pos / 81 neg), `kn_test.jsonl` (1,000: 506 pos / 492 neg / 2 with no label; 2 duplicate texts) |
| ta, ml | **Not downloaded yet.** The paper describes the same parallel items, so the label distribution should mirror kn. To be verified on download |
| Domain / register | Product reviews, native script, formal written register, median about 16 words; some "positive" items are feature descriptions |
| Use allowed (Decision 4) | Supplementary out-of-domain evaluation only. Never trained on; test split never used for tuning |

Because the items are parallel, kn, ta and ml results on IndicSentiment are **not independent of one another**,
and per-language differences partly reflect translation, not data diversity.

## 3.3 Dakshina v1.0 kn (CC BY-SA 4.0)

- **Content:** 5,000 dev and 5,000 test Wikipedia sentences, each in native script and in human romanization.
- **Labels:** unlabelled for sentiment.
- **Past use:** the Stage 1 feasibility used the dev split as weak-neutral training data and the test split
  as an unlabelled probe.
- **Known risk:** adding Wikipedia text as "neutral" teaches register (formal = neutral). In Stage 1 this flipped
  strong formal negatives to neutral. Any reuse must be controlled (see the experiment plan).
- **Licence:** ShareAlike. A model trained on Dakshina text may count as an adaptation, so attribution and
  ShareAlike terms need a licence decision before any production use. The research use is fine.

## 3.4 Kannada candidate (see report 1)

- **Size and labels:** 357 rows in 4 classes and 15 categories.
- **Origin:** mostly AI-drafted, user-verified, adjudicated to the strict policy.
- **Use:** the only labelled Kannada data with neutral factual, formal, negation, contrast and mixed coverage in
  native script. It is **test-only**.

## 3.5 Gaps that block specific v2 claims

| Claim | Missing data |
|---|---|
| Kannada 4-class quality on native text | Native mixed training data: 88 DCM rows |
| Kannada neutral factual / formal behaviour | Any native-neutral training or **dev** data. The candidate is test-only |
| Tamil / Malayalam neutral factual, negation, contrast, formal | Any labelled evaluation data outside YouTube comments |
| Tamil / Malayalam 4-class beyond YouTube comments | Same |
| Emotion | Any labelled data (report 9) |
