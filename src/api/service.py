"""Background simulation job: load upload, run the LLM batch, persist result."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any

from .config import settings
from .llm import VisionProvider, get_vision_provider
from .orchestrator import run_simulation

logger = logging.getLogger(__name__)


def _vision_provider(state: Any) -> VisionProvider:
    configured = getattr(state, "vision_provider", None)
    if configured is not None:
        return configured
    return get_vision_provider()


async def execute_simulation(
    state: Any,
    simulation_id: str,
    *,
    timeout: float | None = None,
) -> None:
    """FastAPI background task. Never raises to the client."""
    db = state.db
    row = await asyncio.to_thread(db.get, simulation_id)
    if row is None:
        logger.error("simulação %s não encontrada", simulation_id)
        return
    try:
        image = await asyncio.to_thread(Path(row["imagem_path"]).read_bytes)
        provider = _vision_provider(state)
        result = await run_simulation(
            state.artifacts,
            provider,
            image=image,
            mime=row["imagem_mime"],
            uf=row["uf"],
            age=row["idade"],
            income=row["renda_sm"],
            education=row["escolaridade"],
            sex=row["sexo"],
            caption=row.get("legenda"),
            offer_context=row.get("contexto_oferta"),
            seed=row["seed"],
            timeout=timeout or settings.llm_timeout,
            audit_medoids=bool(row["audit_medoids"]),
        )
        final = result.get("agregacao", {}).get("nota_final")
        if result.get("status") == "parcial" and final is None:
            failures = [
                call.get("erro") or "chamada sem resultado"
                for call in result.get("chamadas", [])
                if call.get("status") != "ok"
            ]
            await asyncio.to_thread(db.replace_calls, simulation_id, result)
            await asyncio.to_thread(
                db.fail,
                simulation_id,
                "Nenhuma chamada LLM válida: " + "; ".join(failures[:3]),
            )
            return
        await asyncio.to_thread(db.complete, simulation_id, result)
        await asyncio.to_thread(db.replace_calls, simulation_id, result)
    except asyncio.CancelledError:
        await asyncio.to_thread(db.fail, simulation_id, "Processamento cancelado.")
        raise
    except Exception as exc:
        logger.exception("falha na simulação %s", simulation_id)
        await asyncio.to_thread(db.fail, simulation_id, f"{type(exc).__name__}: {exc}")
