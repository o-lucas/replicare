"""Delivery decision, caveats and labels.

Norm: ``docs/METHODOLOGY.md``. The stability check does not block delivery; it
decides whether the report carries a caveat, and the caveat names the barrier
that failed.

The screen shows a **label**, never the note: three wide bands, because a
narrow band would change label between runs given ±1 point of variation. The
note and the repetition interval stay in ``resultado_json`` and ``nota_final``
for analysis, the canary and the experiments; they are not displayed.
"""

from __future__ import annotations

from typing import Any

PROVISIONAL_MARGIN = 1.0
BAND_LEVEL = 0.90
BAND_METHOD = "provisorio"

# Três faixas largas, fechadas à esquerda e abertas à direita (a última fechada).
# Os cortes são provisórios; ajustá-los para diferenciar as peças é aceitável,
# ajustá-los para o produto parecer melhor não é.
LABEL_BANDS: tuple[tuple[float, float, str, str], ...] = (
    (0.0, 5.0, "Precisa de revisão", "Há problemas que provavelmente fazem a pessoa desistir."),
    (5.0, 7.5, "Boa base, com ajustes", "Funciona em parte; vale corrigir os pontos listados."),
    (7.5, 10.0, "Forte", "Poucos problemas relevantes; ainda há pontos pequenos."),
)

CAVEATS: dict[str, str] = {
    "nota_instavel": "Este rótulo pode mudar numa nova leitura: a nota desta barreira variou entre as duas.",
    "objecoes_instaveis": (
        "Parte das objeções mudou entre as duas leituras; trate os passos como hipóteses a conferir."
    ),
    "leitura_unica": "Só uma das duas leituras foi concluída; não foi possível medir a estabilidade.",
}

BARRIER_ORDER = ("Metodico", "Competitivo", "Espontaneo")


def _band_for(value: float) -> tuple[float, float, str, str] | None:
    last_index = len(LABEL_BANDS) - 1
    for index, band in enumerate(LABEL_BANDS):
        low, high = band[0], band[1]
        if low <= value < high or (index == last_index and value == high):
            return band
    return None


def label_for_score(value: float | None) -> str | None:
    """Label of the **stored** value; the note is never rounded for this."""
    if value is None:
        return None
    band = _band_for(float(value))
    return band[2] if band else None


def reading_for_score(value: float | None) -> str | None:
    """One-sentence reading of the label, shown under it."""
    if value is None:
        return None
    band = _band_for(float(value))
    return band[3] if band else None


def build_interval(note: float | None, margin: float = PROVISIONAL_MARGIN) -> dict[str, float] | None:
    """Band around a note, clipped to the 0–10 scale."""
    if note is None:
        return None
    return {
        "low": max(0.0, note - margin),
        "high": min(10.0, note + margin),
    }


def caveats_for_barrier(stability: dict[str, Any] | None) -> list[dict[str, str]]:
    """Caveats of one barrier, most specific cause first.

    ``leitura_unica`` wins: when a round is missing, 5.1/5.2/5.3 are false by
    absence of data, not by measured instability.
    """
    stability = stability or {}
    status = stability.get("status")
    if status == "uma_rodada":
        return [{"tipo": "leitura_unica", "texto": CAVEATS["leitura_unica"]}]
    # "ok" e "falha" são os dois estados com as duas rodadas medidas.
    if status not in {"ok", "falha"}:
        return []
    caveats: list[dict[str, str]] = []
    if stability.get("gate_5_1") is False:
        caveats.append({"tipo": "nota_instavel", "texto": CAVEATS["nota_instavel"]})
    if stability.get("gate_5_2") is False or stability.get("gate_5_3") is False:
        caveats.append({"tipo": "objecoes_instaveis", "texto": CAVEATS["objecoes_instaveis"]})
    return caveats


def delivery_for(note: float | None, gate5_pass: bool) -> str:
    if note is None:
        return "retido"
    return "normal" if gate5_pass else "com_ressalva"


def barrier_delivery(note: float | None, stability: dict[str, Any] | None) -> dict[str, Any]:
    """Everything one barrier shows: label, reading and caveats. No number."""
    return {
        "rotulo": label_for_score(note),
        "leitura": reading_for_score(note),
        "ressalvas": caveats_for_barrier(stability),
    }
