# ECHO Sentiment v2: authorised project decisions

The project owner records decisions here. Later stages must follow them; changing one needs a new owner
decision with a date.

## 2026-12-02: Stage 1 approved

The feature inventory (`STAGE1_FEATURE_INVENTORY.md`) is the functional specification. No existing capability may
be removed, simplified or disabled.

## 2026-12-02: Stage 2 approved; decisions D1–D8 (from `stage2/README.md`)

| # | Decision (as authorised) | Consequence for the work |
|---|---|---|
| D1 | Obtain a **second independent annotator for the 70 contested rows** (factual_event_polarity, negation, contrastive) before freezing. The 357-row candidate stays **UNFROZEN** | Blind second-annotation package and tool mode prepared (Stage 3). No freeze, no relabel. Candidate metrics are labelled PROVISIONAL |
| D2 | The DravidianCodeMix **Kannada test split is compromised** and is not the primary independent benchmark | Reported, labelled "development-contaminated"; the candidate (once frozen) is the primary kn benchmark |
| D3 | Create a **separate human-reviewed Kannada development set** of about 150–200 sentences. Do not split or reuse the candidate | Draft dev set built and checked against the candidate; it is UNVERIFIED until a human reviews it. Only then may it be used for selection |
| D4 | Create a **separate annotation file** marking negation words and contrast markers. Do not modify candidate labels or sentences | Draft span file created (AI-drafted, UNVERIFIED); candidate untouched |
| D5 | Approve the human-reviewed ta / ml evaluation-set specification (Stage 2 report 05). Prepare **reviewer requirements and the collection workflow** | Workflow document prepared; no ta / ml sentences drafted yet |
| D6 | **Download IndicSentiment ta and ml** for supplementary out-of-domain evaluation only. Respect its licence and limitations; not a four-class benchmark; not an independent cross-language dataset | Downloaded to `datasets/downloads/` (gitignored), hashed, leakage-checked; parallelism verified |
| D7 | Keep the missing-language warning **out of the default v1 response**; design it as a **v2-only** capability | API contract and fix F3 amended: `warnings` appears only with `sentiment_version: "v2"` |
| D8 | Keep **Dakshina research-only**; document and respect CC BY-SA 4.0 obligations; do not add it to production training data | Licence note written; no production model may train on Dakshina text |

## Standing constraints (from the owner's instructions)

- **Workspace:** research worktree only.
- **Production untouched:** no change to `E:\ECHO`, production code, models, APIs or frontend.
- **Git:** no push, merge or deploy.
- **Datasets:**
  - do not freeze or relabel the candidate;
  - do not overwrite original datasets or reviewed exports;
  - never invent human annotations, or describe AI-drafted material as human-reviewed.
- **Training:** none until the evaluation-data prerequisites are met and the experiment plan authorises it.
- **Stages:** stop after each stage for approval.
