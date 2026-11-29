"""API routes.  Domain names are in Portuguese; code names are in English."""

from __future__ import annotations

import asyncio
import os
import uuid
from pathlib import Path
from typing import Annotated, Literal

from fastapi import (
    APIRouter,
    BackgroundTasks,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse

from .artifacts import (
    BINARY_INDICATORS,
    estimate,
    metadata,
)
from .config import settings
from .llm import DEFAULT_TEMPERATURE, configured_model, configured_provider_name
from .model import UF_SIGLA
from .orchestrator import PRODUCTION_ROUNDS
from .progress import initial_progress
from .schemas import (
    SegmentPreviewResponse,
    SimulationCreated,
    SimulationResponse,
)
from .service import execute_simulation
from .uploads import ImageTooLarge, InvalidImage, save_original, validate_image

router = APIRouter(prefix="/api/v1")

UF_VALIDAS = frozenset(UF_SIGLA.values())


def _parse_ufs(raw: str | None) -> str:
    """Normalize a UF selection for storage.

    Returns an empty string for all Brazil, otherwise a sorted comma-joined
    list of uppercase UF codes.
    """
    raw = (raw or "").strip()
    if not raw:
        return ""
    parts = [part.strip().upper() for part in raw.split(",") if part.strip()]
    invalid = [part for part in parts if part not in UF_VALIDAS]
    if invalid:
        raise HTTPException(status_code=404, detail=f"UF inválida: {', '.join(invalid)}")
    return ",".join(sorted(set(parts)))


def _artifacts(request: Request):
    art = getattr(request.app.state, "artifacts", None)
    if art is None:
        raise HTTPException(status_code=503, detail="Artefatos ainda não carregados.")
    return art


def _db(request: Request):
    db = getattr(request.app.state, "db", None)
    if db is None:
        raise HTTPException(status_code=503, detail="Banco ainda não inicializado.")
    return db


def _run_metadata(request: Request) -> dict:
    """Provider/model actually in force for this run, recorded with the row."""
    provider = getattr(request.app.state, "vision_provider", None)
    return {
        "provider": getattr(provider, "name", None) or configured_provider_name(),
        "modelo": getattr(provider, "model", None) or configured_model(),
        "temperatura": DEFAULT_TEMPERATURE,
        "engine_version": (os.getenv("REPLICARE_ENGINE_VERSION") or "").strip() or None,
        "n_rodadas": PRODUCTION_ROUNDS,
    }


def _response(row: dict) -> SimulationResponse:
    return SimulationResponse(
        simulacao_id=row["id"],
        status=row["status"],
        uf=row["uf"],
        filtros={
            "idade": row["idade"],
            "renda_sm": row["renda_sm"],
            "escolaridade": row["escolaridade"],
            "sexo": row["sexo"],
        },
        legenda=row.get("legenda"),
        contexto_oferta=row.get("contexto_oferta"),
        imagem={
            "url": f"/api/v1/simulacoes/{row['id']}/imagem",
            "sha256": row["imagem_sha256"],
            "mime": row["imagem_mime"],
            "bytes": row["imagem_bytes"],
        },
        progresso=row.get("progresso"),
        resultado=row["resultado"],
        erro=row["erro"],
        criada_em=row["criada_em"],
        atualizada_em=row["atualizada_em"],
    )


@router.get("/segmentos/previa", response_model=SegmentPreviewResponse)
def segment_preview(
    request: Request,
    uf: str = Query(..., min_length=2, max_length=2, description="Sigla da UF"),
    idade: Literal["18-29", "30-44", "45-59", "60+"] | None = None,
    renda_sm: Literal["ate_1", "1_3", "mais_3"] | None = None,
    escolaridade: Literal["Baixa", "Media", "Alta"] | None = None,
    sexo: Literal["M", "F"] | None = None,
) -> SegmentPreviewResponse:
    uf = uf.upper()
    art = _artifacts(request)
    filters = {
        "uf": uf,
        "idade": idade,
        "renda_sm": renda_sm,
        "escolaridade": escolaridade,
        "sexo": sexo,
    }
    try:
        meta = metadata(
            art,
            uf=uf,
            age=idade,
            income=renda_sm,
            education=escolaridade,
            sex=sexo,
        )
        profile = {
            indicator: estimate(
                art,
                uf=uf,
                indicator=indicator,
                age=idade,
                income=renda_sm,
                education=escolaridade,
                sex=sexo,
            )
            for indicator in BINARY_INDICATORS
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return SegmentPreviewResponse(uf=uf, filtros=filters, amostra_metadata=meta, perfil=profile)


@router.post(
    "/simulacoes",
    response_model=SimulationCreated,
    status_code=status.HTTP_202_ACCEPTED,
)
async def create_simulation(
    request: Request,
    background_tasks: BackgroundTasks,
    imagem: Annotated[UploadFile, File(..., description="JPEG, PNG, WebP ou GIF")],
    uf: str = Form(""),
    idade: Literal["18-29", "30-44", "45-59", "60+"] | None = Form(None),
    renda_sm: Literal["ate_1", "1_3", "mais_3"] | None = Form(None),
    escolaridade: Literal["Baixa", "Media", "Alta"] | None = Form(None),
    sexo: Literal["M", "F"] | None = Form(None),
    legenda: str | None = Form(None, max_length=2000),
    contexto_oferta: str | None = Form(None, max_length=500),
    audit_medoids: bool = Form(False),
    seed: str | None = Form(None),
) -> SimulationCreated:
    uf = _parse_ufs(uf)
    caption = (legenda or "").strip() or None
    offer_context = (contexto_oferta or "").strip() or None
    art = _artifacts(request)
    try:
        art.metadata(uf, age=idade, income=renda_sm, education=escolaridade, sex=sexo)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    data = await imagem.read(settings.max_upload_bytes + 1)
    await imagem.close()
    try:
        mime, extension, digest = validate_image(imagem.filename, imagem.content_type, data, settings.max_upload_bytes)
    except ImageTooLarge as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except InvalidImage as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc

    path = await asyncio.to_thread(save_original, data, digest, extension, settings.uploads_dir)
    simulation_id = uuid.uuid4().hex
    chosen_seed = (seed or "").strip() or simulation_id
    db = _db(request)
    row = await asyncio.to_thread(
        db.create,
        simulation_id=simulation_id,
        uf=uf,
        age=idade,
        income_sm=renda_sm,
        education=escolaridade,
        sex=sexo,
        caption=caption,
        offer_context=offer_context,
        seed=chosen_seed,
        audit_medoids=audit_medoids,
        imagem_path=str(path),
        imagem_sha256=digest,
        imagem_mime=mime,
        imagem_bytes=len(data),
        progress=initial_progress(),
        **_run_metadata(request),
    )
    background_tasks.add_task(execute_simulation, request.app.state, simulation_id)
    return SimulationCreated(
        simulacao_id=simulation_id,
        status=row["status"],
        imagem_sha256=digest,
        criada_em=row["criada_em"],
    )


@router.get("/simulacoes/{simulacao_id}/imagem", include_in_schema=False)
async def get_image(request: Request, simulacao_id: str) -> FileResponse:
    row = await asyncio.to_thread(_db(request).get, simulacao_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Simulação não encontrada.")
    path = Path(row["imagem_path"])
    if not path.exists():
        raise HTTPException(status_code=404, detail="Imagem não encontrada.")
    return FileResponse(path, media_type=row["imagem_mime"], content_disposition_type="inline")


@router.get("/simulacoes/{simulacao_id}", response_model=SimulationResponse)
async def get_simulation(
    request: Request,
    simulacao_id: str,
) -> SimulationResponse:
    row = await asyncio.to_thread(_db(request).get, simulacao_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Simulação não encontrada.")
    return _response(row)
