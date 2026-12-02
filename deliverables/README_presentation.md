# ECHO project presentation: how it is built

**Output:** `deliverables/ECHO_Project_Presentation.pptx` (12 slides, 16:9).

## Template reuse

- **Template:** the project's own earlier deck, `E:\ECHO\report_and_presentation\ECHO_Presentation.pptx`
  (sha256 prefix `69c5d41cc42db175`).
  - Its style is kept: the RV University title slide, dark title banner with gold heading, logo, footer band,
    light cards, numbered circles, flow arrows and native charts.
  - It is only **copied**, never written to.
  - Other decks were found and not used: the generic DSU review template and other courses' decks in Downloads.
    This ECHO deck is the one previously used for this project.
- **Steps:**
  1. Copy the template.
  2. Duplicate the title slide (for "Thank You") with the pptx skill's `add_slide.py`.
  3. Reorder the slides to the new 12-slide structure, and remove the old "Live Demo" slide with `clean.py`.
  4. Repack, and validate against the original.
- **Content:** `build_presentation.py` replaces text, chart data and pictures inside the template's own shapes. Each
  paragraph keeps the template paragraph's own font, size, colour and bullet.

| # | Slide | Template slide reused |
|---|---|---|
| 1 | Title | 1 (title) |
| 2 | Introduction | 3 (three numbered cards) |
| 3 | Problem Statement | 2 (bullets, examples, stat) |
| 4 | Background and Existing System | 8 (bullets, screenshot, card) |
| 5 | Objectives | 6 (rows with status chips) |
| 6 | Technologies Used | 7 (chips and four cards) |
| 7 | Methodology and Architecture | 5 (flow with arrows) |
| 8 | Modules and Solution | 4 (chip grid) |
| 9 | Implementation and Results | 9 (stat cards; chart replaced by a real screenshot) |
| 10 | Conclusion | 10 (native chart and notes) |
| 11 | Future Scope | 12 (two columns and band) |
| 12 | Thank You | 1 (title, duplicated) |

## Sources of every number

- `experiments/sentiment_v2_research/stage4/results/summary.json`, `kn_wiki_ablation.json` (Sentiment v2)
- `experiments/results/lid_results.json` (LID v1.1, 13 classes)
- `experiments/results/lid_v2/comparison_report.json` (LID v2.0, langid.py)
- `deliverables/presentation_facts.json` (test counts and the v1/v2 example, written by `scripts/verify_all.py`)

Screenshots are in `deliverables/screenshots/`, captured from the running research build by
`scripts/e2e/sentiment_v2_ui.mjs`.

## Rebuild

1. Run the research app.
2. Run `E:\ECHO\.venv\Scripts\python scripts\verify_all.py http://127.0.0.1:8010`.
3. Run `build_presentation.py <prepared base.pptx>` with a Python that has `python-pptx`, `lxml` and `Pillow`.
