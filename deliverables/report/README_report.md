# ECHO project report v2 (NLP Lab 2.0)

**Output:**
- `ECHO_Project_Report_v2.docx` (66 pages, about 14,100 words)
- `ECHO_Project_Report_v2.pdf`

**Source:** `ECHO_Project_Report_original_2025-11-10.docx`, an exact copy of
`E:\ECHO\report_and_presentation\ECHO_Project_Report.docx` (sha256 prefix `4f5dd73546bb4d08`). The original is never
written to.

## Rebuild

1. Render the upgraded deck at 2400 px:
   `deliverables/build/render.ps1 -Pptx deliverables/build/ECHO_Project_Presentation_upgraded.pptx -OutDir <dir> -Width 2400`
2. Build the draft: `python build_report.py <dir> build_tmp.docx` (needs python-docx and Pillow).
3. Finalise in Word: `powershell -File finalize_word.ps1 -In build_tmp.docx -OutDocx ECHO_Project_Report_v2.docx -OutPdf ECHO_Project_Report_v2.pdf`.
   Word refreshes the contents, list of figures and list of tables.

## Sources of the numbers

- **LID v1.1:** `experiments/results/lid_results.json`, `short_text_lid.json`, `context_lid.json`. Original Chapter 5 tables, copied unchanged.
- **LID v2.0, langid.py and synthetic token tests:** `experiments/results/lid_v2/comparison_report.json`.
- **Native refiner:** `experiments/results/native_script/v1.json`.
- **Transliteration:** `experiments/results/transliteration/{kn,ta,ml,te}.json`.
- **Sentiment v1:** `experiments/results/sentiment_results.json`. Original Chapter 5 tables.
- **Sentiment v2:** `experiments/sentiment_v2_research/stage4/results/summary.json` and `kn_wiki_ablation.json`.
- **Code-mixing examples:** `deliverables/build/codemix_examples.json` (live API output). The figures are cropped from the deck.
- **Tests:** `deliverables/presentation_facts.json` and `experiments/results/audit_platform_2026-12-02/`.
- **Deployment:** `deploy/README.md` and `deploy/memory_report.json`.

## Check before submitting

These references are new in v2. They were written from memory and not checked against the publishers' pages:
- Rennie et al. 2003
- Guo et al. 2017
- Geifman & El-Yaniv 2017 (page numbers)
- Doddapaneni et al. 2023
- Madhani et al. 2023 (full author list)
- Mihalcea & Tarau 2004
- Campos et al. 2020
- Witten & Bell 1991
- Lee & Seung 1999
- Blei et al. 2003
