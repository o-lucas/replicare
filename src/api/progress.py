"""Etapas de progresso expostas durante a simulação.

O payload é público: ele é servido por ``GET /api/v1/simulacoes/{id}`` e
alimenta o grafo da tela de carregamento. Só entram números agregados que o
relatório já publica (população, células, assentos, cobertura); nunca
``doador_id``, ``seed``, texto de persona ou resposta bruta.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

STAGE_RECEIVED = "recebido"
STAGE_TERRITORY = "territorio"
STAGE_SAMPLE = "amostra"
STAGE_READING = "leitura"
STAGE_SYNTHESIS = "sintese"

STAGE_ORDER = (
    STAGE_RECEIVED,
    STAGE_TERRITORY,
    STAGE_SAMPLE,
    STAGE_READING,
    STAGE_SYNTHESIS,
)

STATE_RUNNING = "em_curso"
STATE_DONE = "concluido"
STATE_STOPPED = "interrompido"

SAMPLE_KEYS = ("populacao", "celulas", "personas", "assentos", "m_eff", "cobertura")

ProgressSink = Callable[[dict[str, Any]], None]


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def initial_progress() -> dict[str, Any]:
    """Primeiro estado gravado junto com a criação da simulação."""
    return {
        "etapa": STAGE_RECEIVED,
        "indice": 1,
        "total": len(STAGE_ORDER),
        "estado": STATE_RUNNING,
        "chamadas_concluidas": 0,
        "chamadas_total": 0,
        "amostra": None,
        "atualizado_em": _now(),
    }


class ProgressTracker:
    """Monta o payload público e repassa cada mudança para um ``sink`` opcional.

    O ``sink`` é chamado no thread do event loop, então deve ser barato (uma
    escrita SQLite). Falhas do sink são responsabilidade de quem o fornece:
    progresso nunca deve derrubar a simulação.
    """

    def __init__(self, sink: ProgressSink | None = None) -> None:
        self.sink = sink
        self.data = initial_progress()

    def snapshot(self) -> dict[str, Any]:
        data = dict(self.data)
        if data.get("amostra") is not None:
            data["amostra"] = dict(data["amostra"])
        return data

    def emit(
        self,
        stage: str,
        *,
        chamadas_concluidas: int | None = None,
        chamadas_total: int | None = None,
        amostra: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if stage not in STAGE_ORDER:
            raise ValueError(f"etapa desconhecida: {stage}")
        self.data["etapa"] = stage
        self.data["indice"] = STAGE_ORDER.index(stage) + 1
        if chamadas_total is not None:
            self.data["chamadas_total"] = int(chamadas_total)
        if chamadas_concluidas is not None:
            self.data["chamadas_concluidas"] = int(chamadas_concluidas)
        if amostra:
            merged = dict(self.data["amostra"] or {})
            merged.update({key: value for key, value in amostra.items() if key in SAMPLE_KEYS and value is not None})
            self.data["amostra"] = merged or None
        self.data["atualizado_em"] = _now()
        self._publish()
        return self.snapshot()

    def finish(self, state: str) -> dict[str, Any]:
        """Estado terminal, gravado na mesma escrita que conclui ou falha a linha."""
        self.data["estado"] = state
        if state == STATE_DONE:
            self.data["etapa"] = STAGE_SYNTHESIS
            self.data["indice"] = len(STAGE_ORDER)
            self.data["chamadas_concluidas"] = self.data["chamadas_total"]
        self.data["atualizado_em"] = _now()
        return self.snapshot()

    def _publish(self) -> None:
        if self.sink is not None:
            self.sink(self.snapshot())
