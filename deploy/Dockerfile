# ECHO NLP Lab 2.0 (research build: Sentiment v2 opt-in, native-script refiner opt-in) for a free public demo.
# Build from the repository root:   docker build -f deploy/Dockerfile -t echo-lab .
# Serves the API (and, as a fallback, the built React app) on $PORT. Render sets PORT; default 10000.
#
# Public-deployment hardening (environment, set below and in render.yaml):
#   ECHO_DISABLE_DOCS=1     no /docs, /redoc, /openapi.json
#   ECHO_CORS_ORIGINS       only the Vercel frontend origin may call the API from a browser (the Vercel rewrite is
#                           same-origin, so CORS is needed only if the API URL is called directly)
# Not in the image: datasets/gold (unverified/private annotation files), datasets/downloads, Dakshina raw data,
# tools/, docs/, tests, research scratch, .env files (see deploy/.dockerignore notes in deploy/README.md).

FROM node:20-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    ECHO_DISABLE_DOCS=1 PORT=10000 \
    # one BLAS/OpenMP thread: the free instance has 0.1 CPU and every extra thread costs memory
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
WORKDIR /app
COPY deploy/requirements-runtime.txt deploy/requirements-runtime.txt
RUN pip install -r deploy/requirements-runtime.txt
COPY backend/app/ backend/app/
COPY backend/nlp_lab/ backend/nlp_lab/
COPY models/ models/
RUN rm -rf models/lid_v2/v2.0/superseded
COPY experiments/results/ experiments/results/
COPY experiments/sentiment_v2_research/stage4/results/ experiments/sentiment_v2_research/stage4/results/
COPY datasets/raw/dravidiancodemix/ datasets/raw/dravidiancodemix/
COPY --from=web /web/dist frontend/dist
RUN rm -rf experiments/results/lid_v2/train/train_data_cache.joblib experiments/results/*.log \
    && useradd --create-home --uid 10001 echo && chown -R echo /app
USER echo
WORKDIR /app/backend
EXPOSE 10000
HEALTHCHECK --interval=30s --timeout=10s --start-period=180s CMD python -c "import urllib.request,os; urllib.request.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('PORT','10000'), timeout=8)"
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --workers 1 --no-access-log"]
