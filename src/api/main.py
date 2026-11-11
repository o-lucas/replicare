"""FastAPI application entry point."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .artifacts import load_artifacts
from .config import settings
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


@app.get("/health")
def health(request: Request) -> dict:
    art = getattr(request.app.state, "artifacts", None)
    return {
        "status": "ok" if art is not None else "starting",
        "version": settings.version,
        "llm_provider": os.getenv("LLM_PROVIDER", "deepseek"),
        "artifacts": {
            "pools": len(art.pools) if art else 0,
            "cells": len(art.targets) if art else 0,
            "posteriors": len(art.pool_indicators) if art else 0,
        },
    }


@app.get("/relatorio/{simulacao_id}", include_in_schema=False)
def relatorio_page(simulacao_id: str) -> FileResponse:
    """Serve the report page; the ID is consumed by ``report.js``."""
    return FileResponse(WEB_DIR / "report.html")


if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
