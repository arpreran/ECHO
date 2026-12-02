# Kannada sentiment evaluation review tool

A local, single-user page for verifying the proposed labels in
`datasets/gold/kn_sentiment_eval/kn_sentiment_eval_v0.1_UNVERIFIED.csv`.

It needs only the Python standard library: no packages, no ECHO backend, no model code.

## Run

```
E:\ECHO\.venv\Scripts\python E:\ECHO-research\kn-sentiment-v2\tools\kn_eval_review\server.py
```

This opens http://127.0.0.1:8765. Stop it with Ctrl+C. To use a different port, set `KN_REVIEW_PORT=8766`.

## Use

- **One sentence at a time:** the Kannada text, English gloss, category, proposed (draft) label, acceptable alternative and tags.
- **Choose your label** with the buttons or keys `1` positive, `2` negative, `3` neutral, `4` mixed, `5` drop. Pressing the chosen label again clears it.
- **Navigate** with `←` / `→`, Previous / Next, "Next unreviewed", or "Go to id" (e.g. `42`).
- **Notes:** press `N`, then `Esc` to leave. Use them for corrected Kannada wording or the reason you disagree. Choosing a label different from the draft shows a reminder to add one.
- **Filters:** by category, proposed label and status (not reviewed, reviewed, disagrees with draft, has notes, dropped).
- **Auto-advance (optional, off by default):** moves on only when your label matches the draft. When you disagree, it stays so you can add a note.
- **Export reviewed CSV** writes `reviews/kn_sentiment_eval_v0.1_REVIEWED_<time>_<n>of357.csv`. You can export a partial file at any time.

## Where your work is saved

| What | Where |
|---|---|
| Progress, written about 0.35 s after every change | `datasets/gold/kn_sentiment_eval/reviews/progress_v0.1.json` (only id → label, notes, time) |
| Backup copy | The browser's localStorage. On load the two copies are merged per sentence, and the newer edit wins. |
| Exports | `datasets/gold/kn_sentiment_eval/reviews/` |

## Safeguards

- **The source CSV is only ever read.** Its sha256 is checked against `build_report.json` on every load. If it doesn't match, the page shows a red warning.
- **Proposed labels are never changed.** An export copies every original column and value of every row from the source, in the original order. Only `verified_label` and `verifier_notes` are filled in.
- **Progress never stores sentence text**, so it cannot drift from the source.
- **Saved progress from a different version** of the source file is not loaded.
- **Writes are validated:** only known ids, labels in {positive, negative, neutral, mixed, drop}, notes up to 2,000 characters.
- **The server binds to 127.0.0.1 only.** Writes from other sites are rejected (403), and only the page and its three API routes are served.
- **`KN_REVIEW_DIR`** redirects progress and exports. It exists only for automated tests, so they never touch your real files.

## Tests (run during development)

- **API:** 18 checks, including byte-identical source, column-identical export, rejected bad labels, unknown ids, oversized notes and cross-origin writes.
- **Browser:** 22 checks in headless Chrome: keys, clicks, notes, filters, go-to, next-unreviewed, restore after reload, browser backup, export, 390 px phone layout, light and dark themes, no console errors.

Both test scripts live in the session scratchpad, not in this repository.
