# 1. Kannada candidate dataset: validation report

**Result: valid. 37/37 hard checks pass, plus 1 warning.** Status stays **CANDIDATE, UNFROZEN**. No label, sentence
or file was changed.

- **Script:** `experiments/sentiment_v2_research/stage2/validate_candidate.py`. It is read-only and exits 1 on any hard failure.
- **Output:** `experiments/sentiment_v2_research/stage2/results/candidate_validation.json`
- **Run on:** 2026-12-02.

## 1.1 Files and hashes

| Role | Path (research worktree) | sha256 | Expected | Result |
|---|---|---|---|---|
| Adjudication record (22 rows) | `datasets/gold/kn_sentiment_adjudication_v0.1.csv` | `5f6862615f51e61d17fb2d970b4a031a0c6c4b424dba08b3e0bf58d8906fa7d0` | user-supplied | match |
| Candidate (357 rows) | `datasets/gold/kn_sentiment_gold_candidate_v1.0.csv` | `1ac2434d1a074398c4155601e717772bc6af6b67dbe633c885c10e8625b23643` | user-supplied | match |
| Reviewed export | `datasets/gold/kn_sentiment_eval/reviews/kn_sentiment_eval_v0.1_REVIEWED_20261202-203553_357of357.csv` | `ae13e35c73e3479d0628639ade5686c1363fd17e0c7cf1140a4aab1e4b637496` | user-supplied | match |
| Unverified source | `datasets/gold/kn_sentiment_eval/kn_sentiment_eval_v0.1_UNVERIFIED.csv` | `16290828476c7d2a160879d00efcdc67321e568403d32c287f797416e46040eb` | `build_report.json` | match |

The adjudication hash in the correction message contains one upper-case `A` (`…424dbA08…`). sha256 hex is
case-insensitive, so the hash is the same.

## 1.2 Checks

| Area | Check | Result |
|---|---|---|
| Structure | 357 rows; 22 adjudication rows | pass |
| | Candidate columns = 13 export columns + `adjudicated_label`, `adjudication_rationale`, `adjudication_status` | pass |
| | ids unique; same ids, same order as the source and the export | pass |
| Preservation | All 11 source columns (id, source, category, proposed_label, acceptable_alternative, tags, script, n_words, length_bucket, text, gloss_en) identical to the unverified source | pass |
| | All 13 export columns (incl. `verified_label`, `verifier_notes`) identical to the reviewed export | pass |
| | Export `verified_label` = review-tool progress file; progress file is tied to the source hash | pass |
| Labels | proposed, verified and adjudicated present for every row, all in {positive, negative, neutral, mixed} | pass |
| | `acceptable_alternative` empty or a valid class; no `drop` rows | pass |
| Adjudication (check 4) | All 22 record ids exist in the candidate | pass |
| | `adjudicated_label` in the record = candidate, for all 22 | pass |
| | Record text, gloss, category, proposed label, user label and rationale = candidate | pass |
| | Rows marked `adjudicated_candidate` = exactly the 22 record ids | pass |
| | The 22 = exactly the rows where the user label ≠ the draft label (no disagreement left unadjudicated) | pass |
| | The other 335 rows: adjudicated = verified = proposed | pass |
| | Every adjudicated label is either the draft or the user label | pass (21 draft, 1 user) |
| Text integrity | NFC; no U+FFFD, control characters or mojibake; Kannada block only (no other Indic script); `script` and `n_words` recomputed and equal | pass |
| | No duplicate sentences; ZWNJ/ZWJ count unchanged (32) | pass |
| Notes | Reviewer notes on disagreements | **WARN:** 0 of 357 rows have notes, so none of the 22 disagreements is explained by the reviewer; the rationale exists only in the adjudication record |

## 1.3 Label statistics

| | positive | negative | neutral | mixed |
|---|---|---|---|---|
| Claude draft (`proposed_label`) | 92 | 93 | 130 | 42 |
| User (`verified_label`) | 91 | 102 | 117 | 47 |
| **Candidate (`adjudicated_label`)** | **91** | **93** | **131** | **42** |

| Agreement | Rows | Cohen's κ |
|---|---|---|
| User vs Claude draft | 335 / 357 (93.8%) | 0.915 |
| Candidate vs draft | 356 / 357 | 0.996 |
| Candidate vs user | 336 / 357 | 0.919 |

The user-vs-draft figure is agreement between one human and an AI draft. It is **not** inter-annotator
agreement between two independent humans.

**Disagreements** (rows = draft label, columns = user label; diagonal not shown):

| draft \ user | positive | negative | neutral | mixed |
|---|---|---|---|---|
| positive | – | 0 | 1 | 2 |
| negative | 0 | – | 0 | 3 |
| neutral | 2 | **10** | – | 2 |
| mixed | 0 | 2 | 0 | – |

**By category:** user/draft disagreements happened only in factual_event_polarity (8/16), negation (5/30),
contrastive (5/24), romanized (2/36), mixed (1/30) and short (1/18). All other categories agree 100%.

**By script (candidate labels):**

| Script | Rows | Labels |
|---|---|---|
| native | 309 | 76 pos / 80 neg / 118 neu / 35 mix |
| romanized | 36 | 11 / 10 / 10 / 5 |
| mixed script | 12 | 4 / 3 / 3 / 2 |

**By length:** 70 short (≤3 words), 276 medium, 11 long (≥20 words).

## 1.4 Findings that affect how the candidate may be used

1. **The candidate encodes the strict policy, and the user's own first reading differed on exactly the strict-policy
   categories.** 21 of the 22 adjudications kept the draft label, so the candidate is nearly identical to the AI draft
   (κ 0.996). Each disputed row has a written rationale based on the approved policy (writer-expressed sentiment
   only), so this is a policy decision, not a defect. But it means:
   - The factual-event, negation and contrastive categories measure agreement with the strict policy, and a
     reasonable reader can disagree with it.
   - **For all 22 disputed rows, the user's label is already recorded as `acceptable_alternative`.** Lenient scoring
     (prediction ∈ {label, alternative}) therefore credits the user's reading. Both strict and lenient metrics
     must be reported for these categories.
2. **No second independent human annotation exists.** Human agreement on the contested categories is unknown.
   This should be resolved before freezing as v1.0 (see open decisions in the README).
3. **350 of the 357 sentences were drafted by Claude.** It is a designed challenge set, not a sample of natural
   text. Its metrics describe behaviour on the targeted phenomena, not expected real-world accuracy.
4. **The 7 `project_owner_manual_test` rows were seen during development.** They were used as a diagnostic probe
   in the Stage 1 feasibility runs (never for training or selection). Results must also be reported on the
   350-row subset without them.
5. **Small strata:** romanized has 36 rows, mixed script 12 and long 11, with 2–11 per class. Per-script results
   on these slices need confidence intervals and must not be over-interpreted.
6. **Mixed for 3-class metrics:** the 42 mixed rows are excluded from 3-class macro-F1 and reported separately,
   as approved earlier.
