# Human review: reviewer requirements and collection workflow (decisions D1, D3, D4, D5)

**Ground rule:** Claude may draft sentences, glosses, proposed labels and proposed spans. Every label or span that
is later called "verified" or "gold" must come from a named human reviewer through the workflow below. No human
annotation has been produced so far. Every file prepared in Stage 3 is a draft or a package awaiting a human.

## 1. Open human-review tasks

| Task | Decision | Package (ready) | Reviewer | Effort (estimate) |
|---|---|---|---|---|
| T1 Independent second annotation, Kannada | D1 | `datasets/gold/kn_sentiment_second_annotation/` (100 blind items) | Kannada reviewer **B**, independent of the owner | 1.5–2.5 h |
| T2 Verify the Kannada development set | D3 | `datasets/gold/kn_sentiment_dev/kn_sentiment_dev_v0.1_UNVERIFIED.csv` (184 rows) | Kannada reviewer (owner or B) | 2–3 h |
| T3 Verify negation and contrast spans | D4 | `datasets/gold/kn_sentiment_evidence/kn_evidence_rows_v0.1_DRAFT.csv` (541 sentences, 218 drafted spans) | Kannada reviewer (owner or B) | 2–3 h |
| T4 Tamil evaluation set (about 360 sentences) | D5 | not drafted yet (see §4) | Tamil reviewers **T1** (+ **T2** blind subset) | 4–5 h + 2 h |
| T5 Malayalam evaluation set (about 360 sentences) | D5 | not drafted yet (see §4) | Malayalam reviewers **M1** (+ **M2** blind subset) | 4–5 h + 2 h |

## 2. Reviewer requirements

| Requirement | Detail |
|---|---|
| Language | Native or fully fluent reader of the language **in both native script and the romanized form used online** (romanized is 54–80% of the training data) |
| Independence (T1, and the blind subsets of T4 / T5) | Has not seen the candidate, the draft or owner labels, the adjudication record or any analysis. Does not discuss items before exporting. Must not be the person who adjudicated |
| Policy | Reads the guidelines first: the annotator edition for T1, `ANNOTATION_GUIDELINES.md` for T2 and T3, the language-adapted guidelines for T4 and T5. Applies writer-expressed sentiment; factual event polarity is neutral |
| Calibration | Before T1 / T4 / T5: label 10 practice sentences that are not in any set (drafted for the purpose). Discuss only the practice items, then start |
| Conflicts | Reviewers do not label sentences they wrote or helped draft |
| Record | Pseudonymous reviewer id (e.g. `KN-B`), date, hours, tool version (git commit). Stored in the export file name and a `REVIEW_LOG.md` row. No personal data in the repository |
| Consent and compensation | Agreed outside the repository by the owner. Reviewers are told their labels are used for model evaluation |

## 3. Workflow per task

**T1: blind second annotation (Kannada)**
1. **Start the blind tool:**
   `E:\ECHO\.venv\Scripts\python tools\kn_eval_review\server.py --task tools\kn_eval_review\tasks\kn_second_annotation_v0.1.json`.
   It shows only the id and the sentence; the server never sends labels, glosses or categories.
2. **Hand over** the reviewer `ANNOTATOR_GUIDELINES_kn_v0.1.md` only. **Do not** give them the `key/` folder, the
   candidate, the dev set or this document's later sections.
3. **Reviewer labels and exports** all 100 items. The export lands in
   `datasets/gold/kn_sentiment_second_annotation/reviews/`.
4. **Analyse:** `E:\ECHO\.venv\Scripts\python experiments\sentiment_v2_research\stage3\analyze_second_annotation.py`
   reports agreement and Cohen's κ against the candidate, the owner and the draft, separately for:
   - the 70 contested rows;
   - the 4 other disputed rows;
   - the 26 controls.
5. **Owner decides** per disagreement (keep the candidate label, change it, set the alternative, or drop the row).
   That decision creates a new versioned file. The candidate itself is never edited.
6. **Freeze rule:** the owner freezes v1.0 only after step 5. Freezing records the new sha256, and every later
   result names it.

**T2: dev-set verification (Kannada)**
1. **Start the dev review:**
   `E:\ECHO\.venv\Scripts\python tools\kn_eval_review\server.py --task tools\kn_eval_review\tasks\kn_sentiment_dev_v0.1.json`.
   This mode shows the proposed labels, like the original candidate review.
2. **Verify every row** (`drop` allowed), then export to `datasets/gold/kn_sentiment_dev/reviews/`.
3. **Validate:** Claude validates the export exactly as was done for the candidate (hashes, preservation, agreement
   with the draft). The dev set becomes usable for model selection only then.

**T3: span verification (Kannada)**
1. **Open the rows sheet:** `kn_evidence_rows_v0.1_DRAFT.csv` (UTF-8 with BOM, opens in Excel). Each sentence
   shows the drafted negation cues and contrast markers.
2. **Correct the drafts:** for each sentence, add any **missed** cue words in `missed_cues` and explain wrong ones
   in `verifier_notes`. What counts as a cue:
   - a **negation cue** is the word carrying ಇಲ್ಲ / ಅಲ್ಲ / ‑ಲ್ಲ / ಬೇಡ / ‑ದೆ (negative), romanized illa / alla /
     ‑lla / beda, or English not / no;
   - a **contrast marker** is ಆದರೆ / ಆದ್ರೆ / ಆದರೂ / ‑ಅರೂ (concessive) / contrastive ಮಾತ್ರ, romanized aadre /
     aadru, or English but.
   - NPIs such as ಯಾರೂ and ಏನೂ are not cues.
3. **Rebuild:** save as a new file with `_VERIFIED_<reviewer>` in the name. Claude regenerates the span files from
   it; spans move from `claude_draft` to `verified`.

**T4 / T5: Tamil and Malayalam evaluation sets** (specification: Stage 2 report 05)
1. **Recruit first:** recruit T1 / M1 (and T2 / M2). No sentences are drafted until a reviewer has agreed, so
   unreviewable drafts never pile up.
2. **Adapt the guidelines:** Claude adapts the guidelines and examples per language, and a reviewer checks the
   adaptation.
3. **Draft:** Claude drafts about 360 sentences per language in the 15 categories, with at least 25% romanized
   and, for ml, at least 10% mixed script.
4. **Build:** the builder runs the leakage audit against DCM (all ta / ml files, including the offensive files) and
   IndicSentiment ta / ml before anyone sees the drafts.
5. **First verification:** T1 / M1 verify all rows (tool task, labels shown).
6. **Blind second annotation:** T2 / M2 label a blind 100-item subset (contested categories + controls) with the
   same blind task mode.
7. **Adjudicate and freeze:** the owner adjudicates and freezes, as for Kannada.

**Tool change needed for T4 / T5:** the review page currently sets `lang="kn"` and a Kannada title. A `language`
field in the task file will drive both. This is a small change, not made yet.

## 4. Acceptance criteria for using human-reviewed data

| Data | Usable when |
|---|---|
| Kannada evaluation set v1.0 | T1 analysed; owner has decided every disagreement; frozen file and sha256 recorded |
| Kannada dev set | T2 complete and validated |
| Span sets | T3 complete. Candidate spans stay held out (never used to build a cue lexicon) |
| ta / ml evaluation sets | T4 / T5 complete, including the blind subset, adjudication and freeze |

**Agreement:** report human–human κ for the contested categories. If κ < 0.6 on a category, it is reported with
that caveat and both strict and lenient scores, and no headline claim rests on that category alone.
