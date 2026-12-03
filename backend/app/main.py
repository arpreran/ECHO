"""ECHO — Multilingual Intelligence Research Lab: FastAPI backend.

  /api/health   service health + model status
  /api/nlp/*    NLP research engines (classical ML only; no external AI API is ever called)

Run from the project root:  .venv\\Scripts\\python -m uvicorn app.main:app --app-dir backend --port 8000
"""
from __future__ import annotations

import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from nlp_lab.routes import router as nlp_router
from nlp_lab.service import NLPService

from .config import Settings, settings as default_settings

FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
VERSION = "2.0.0"


def create_app(settings: Settings | None = None, nlp: NLPService | None = None) -> FastAPI:
    settings = settings or default_settings

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = settings
        app.state.started_at = time.strftime("%Y-%m-%dT%H:%M:%S")
        app.state.nlp = nlp or NLPService()
        yield

    # Public deployments set ECHO_DISABLE_DOCS=1: no interactive /docs, /redoc or /openapi.json (local default unchanged).
    no_docs = os.getenv("ECHO_DISABLE_DOCS", "").strip() == "1"
    app = FastAPI(title="ECHO — Multilingual Intelligence Research Lab", version=VERSION, lifespan=lifespan,
                  description="Classical NLP engines for Kannada, Tamil, Malayalam, Telugu and English: language "
                              "identification, code-mixing, transliteration, sentiment and text analytics.",
                  docs_url=None if no_docs else "/docs", redoc_url=None if no_docs else "/redoc",
                  openapi_url=None if no_docs else "/openapi.json")
    app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins), allow_credentials=False,
                       allow_methods=["GET", "POST"], allow_headers=["Content-Type"])

    @app.get("/api/health")
    def health():
        return {"status": "ok", "version": VERSION, "started_at": app.state.started_at, "nlp_lab": app.state.nlp.status()}

    app.include_router(nlp_router)

    @app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"], include_in_schema=False)
    def api_not_found(path: str):
        raise HTTPException(404, "Not found")

    # Single-server deployment (e.g. the hosted demo): serve the built React app from frontend/dist.
    # In development the Vite dev server serves the frontend instead and this block is skipped.
    if (FRONTEND_DIST / "index.html").is_file():
        app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str):
            if path.startswith("api/"):
                raise HTTPException(404, "Not found")
            f = (FRONTEND_DIST / path).resolve()
            if path and f.is_file() and FRONTEND_DIST.resolve() in f.parents:
                return FileResponse(f)
            return FileResponse(FRONTEND_DIST / "index.html")   # client-side routes
    return app


app = create_app()
