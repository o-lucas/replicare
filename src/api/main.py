"""FastAPI application entry point."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .artifacts import load_artifacts
from .auth import require_basic_auth
from .config import settings
from .llm import configured_provider_name
from .routes import router
from .storage import Database

WEB_DIR = Path(__file__).resolve().parents[1] / "web"


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.artifacts = load_artifacts(settings.artifacts_dir)
    db = Database(settings.db_path)
    db.init()
    db.recover_stuck()
    app.state.db = db
    yield


app = FastAPI(title=settings.app_name, version=settings.version, lifespan=lifespan)
app.include_router(router)


@app.middleware("http")
async def revalidate_assets(request: Request, call_next):
    """Força revalidação dos arquivos estáticos.

    Sem ``Cache-Control``, o navegador aplica cache heurístico e pode servir um
    ``app.js`` antigo por horas — o que já produziu formulário vazio após uma
    mudança no front. ``no-cache`` mantém o ETag (304 barato) sem servir cópia
    velha.
    """
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-cache"
    return response


# Registered after ``revalidate_assets`` so it wraps every response, including
# 401s, and no route (static files included) escapes the gate.
app.middleware("http")(require_basic_auth)


@app.get("/health")
def health(request: Request) -> dict:
    art = getattr(request.app.state, "artifacts", None)
    return {
        "status": "ok" if art is not None else "starting",
        "version": settings.version,
        "llm_provider": configured_provider_name(),
        "artifacts": {
            "pools": len(art.pools) if art else 0,
            "cells": len(art.targets) if art else 0,
            "posteriors": len(art.pool_indicators) if art else 0,
        },
    }


@app.get("/", include_in_schema=False)
def home_page() -> FileResponse:
    """Serve the public landing page; the application lives at ``/simulate``."""
    return FileResponse(WEB_DIR / "index.html")


@app.get("/simulate", include_in_schema=False)
def simulate_page() -> FileResponse:
    """Serve the simulation form.

    ``StaticFiles(html=True)`` does not map ``/simulate`` to ``simulate.html``,
    so the clean URL needs an explicit route. Assets and ``fetch`` calls use
    root-absolute paths, which is what keeps them working from this sub-route.
    """
    return FileResponse(WEB_DIR / "simulate.html")


@app.get("/relatorio/{simulacao_id}", include_in_schema=False)
def report_page(simulacao_id: str) -> FileResponse:
    """Serve the report page; the ID is consumed by ``report.js``."""
    return FileResponse(WEB_DIR / "report.html")


if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
