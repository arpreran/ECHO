# Deploying ECHO NLP Lab 2.0 publicly at zero cost

**Short answer:** the complete ECHO lab **does not fit Render's free tier** (measured, below). Hugging Face Docker
Spaces now require a paid plan, and the hosts with enough memory need a card. The genuinely free, no-card way to
give your teacher and friends a public link is to run the hardened deployment container on this PC and publish it
through a **Cloudflare quick tunnel** with `deploy/start_public_demo.ps1`. The whole app works that way; the
trade-off is that the link exists only while your PC runs the script.

## 1. Measured requirements

Image `deploy/Dockerfile`, built from `research/kn-sentiment-v2`, run in Docker Linux. Counters are from cgroup v2.

| Measure | Value |
|---|---|
| Image size (uncompressed) | 1.55 GB (Python 3.11-slim + scikit-learn/NumPy/SciPy/pandas + 168 MB of models + built React app) |
| Startup to healthy | 13 s on 1 CPU; **152 s at 0.1 CPU** (3 GB allowed). At 0.1 CPU the first transliteration takes 6.8 s |
| **Run at 512 MB / 0.1 CPU (Render free)** | **Killed by the out-of-memory killer during startup** (`OOMKilled=true`, exit 137), before any request |
| Memory after startup (no limit) | 1,007 MB (peak 1,070 MB) |
| Memory after every module was used once (471 + 5 requests, one at a time) | **1,258 MB steady**, peak 1,263 MB (`deploy/memory_report.json`) |
| Memory peak under concurrent page loads (full browser audit) | **2,064 MB** |
| Latency (warm, 1 CPU) | most endpoints 2–25 ms; LID v2 first call ~0.5 s; first transliteration per language ~0.5 s (model loads); first dataset-browser call 2.6 s |

**Where the memory goes** (cumulative, loaded in this order):

| Loaded | Adds | Running total |
|---|---|---|
| Python + libraries | 157 MB | 157 MB |
| LID v1.1 | +147 MB | 304 MB |
| LID v2.0 sentence | +309 MB | 613 MB |
| LID v2.0 word | +30 MB | 643 MB |
| Sentiment v1 (6) | +73 MB | 716 MB |
| Sentiment v2 (6) | +178 MB | 894 MB |
| Native refiner | +40 MB | 934 MB |
| Transliteration (4) | +150 MB | 1,084 MB |
| Dataset browser | +23 MB | 1,107 MB |

Even a v1-only subset (libraries, LID v1.1, Sentiment v1 and transliteration) needs about 527 MB, so no honest
subset fits 512 MB.

## 2. Hosting options checked (official pages read 2026-12-03)

| Option | Free, no card? | Resources | Verdict |
|---|---|---|---|
| **Render free web service** | $0; a card is not stated as required (without one, overage suspends the service rather than billing) | **512 MB RAM, 0.1 CPU**; spins down after 15 min idle, ~1 min to start again; 750 instance-hours/month | **Cannot run ECHO**: out of memory at startup (measured). Even with enough memory, 0.1 CPU took 152 s to start (measured), so a cold start would exceed Vercel's 120 s proxy timeout. Source: render.com/docs/free, render.com/pricing |
| **Vercel Hobby** | Free | Static hosting; can proxy `/api/*` to an external backend (120 s timeout) | Works for the frontend only. It needs a backend with a **stable** URL, which no free option here provides. Optional template: `deploy/vercel.json.template`. Source: vercel.com/docs/plans/hobby, /docs/limits, /docs/rewrites |
| Hugging Face Docker Space | **No**: "Gradio and Docker Spaces … require a paid plan to create" | 16 GB CPU basic (paid plan) | Rejected (your rule). Source: huggingface.co/docs/hub/spaces-overview |
| Hugging Face Gradio / Streamlit | — | — | Rejected: would replace the React frontend |
| Oracle Cloud Always Free | Card required at sign-up for verification (known requirement; page not re-read today) | 24 GB ARM | Rejected (no-card rule) |
| Fly.io, Google Cloud Run, Azure, AWS free tiers | Card / billing account required at sign-up (known requirement; not re-read today) | — | Rejected |
| GitHub Codespaces + public port | Free monthly quota for personal accounts, no card (not re-read today) | 2-core / 8 GB | Possible, but needs the repo **pushed to GitHub** (your approval), runs in a dev environment that stops when idle, and is meant for development previews |
| **This PC + Cloudflare quick tunnel** | Free, **no account and no card** | Your PC (16 GB RAM); the measured 1.3–2 GB fits easily | **Recommended for the demo.** Limits: the URL changes on every start, works only while the script runs, and Cloudflare describes quick tunnels as intended for testing and development |

## 3. Run the public demo (this PC)

```powershell
# Docker Desktop running, then:
powershell -ExecutionPolicy Bypass -File E:\ECHO-research\kn-sentiment-v2\deploy\start_public_demo.ps1
# prints  https://<random-words>.trycloudflare.com   -> share it; Ctrl+C stops everything
```

Check the public URL from any machine:

```powershell
E:\ECHO\.venv\Scripts\python E:\ECHO-research\kn-sentiment-v2\deploy\public_smoke.py https://<random-words>.trycloudflare.com
node E:\ECHO-research\kn-sentiment-v2\deploy\screenshots.mjs https://<random-words>.trycloudflare.com deploy\screenshots_public
```

For a demo day:
- start the script about 5 minutes before;
- keep the PC awake and on power;
- don't close the window.

## 4. Hardening in the public image

- **No debug pages:** `ECHO_DISABLE_DOCS=1` turns off `/docs`, `/redoc` and `/openapi.json`. Those paths return the
  normal app page (checked).
- **No private data:** the image contains no `datasets/gold` (annotation files), Dakshina raw data, downloads, tools,
  docs, tests, scripts or `.env` files (`.dockerignore` and an explicit COPY list).
- **Safe container:** it runs as a non-root user with one worker, binds only to `127.0.0.1` on the host, and is reached
  only through the tunnel.
- **No leaks or extra services:** no local filesystem paths appear in API responses (checked by
  `public_smoke.py`); the Companion API is absent (404).
- **Labelling kept:** research features keep their labels (Sentiment "v2 · research", the Language Detector
  "(research)" toggle, EXP badges on experimental modules).

## 5. Verified results (hardened container, local; the same image the tunnel serves)

| Test | Result |
|---|---|
| `deploy/public_smoke.py` (every module, hardening, frontend routes) | 35/35 |
| Browser: full-app audit (`scripts/e2e/ui_audit.mjs`, every page) | 82/82 |
| Browser: Sentiment v2 + v1 default | 26/26 |
| Browser: native-script refiner | 10/10 |
| Screenshots | `deploy/screenshots/` (9 pages) |

**Not yet verified:** the same tests through a public trycloudflare URL. Starting the tunnel from my session was
blocked by the permission system; run `start_public_demo.ps1` yourself, then `public_smoke.py <url>`.

## 6. Features unavailable on the free deployment

| Deployment | Unavailable |
|---|---|
| This PC + quick tunnel (recommended) | **None.** Every module and page works. The availability limits are the URL changing per start and the PC having to stay on |
| Render free (512 MB) | **Everything**: the server cannot start |
| Vercel alone | Every NLP function (static frontend only, no backend) |
