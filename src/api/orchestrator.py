"""LLM batch orchestration and aggregation for a simulation."""

from __future__ import annotations

import asyncio
import contextlib
import random
import re
import statistics
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .capture import capture_into, record
from .delivery import (
    BAND_LEVEL,
    BAND_METHOD,
    BARRIER_ORDER,
    barrier_delivery,
    build_interval,
    delivery_for,
    label_for_score,
    reading_for_score,
)
from .llm import VisionProvider, VisionRequest
from .medoids import select_medoids
from .model import Model
from .progress import STAGE_READING, STAGE_SAMPLE, STAGE_SYNTHESIS, STAGE_TERRITORY
from .prompts import (
    build_prompt,
    build_single_prompt,
    caption_has_sales_signal,
    is_health_context,
    is_launch_context,
)
from .schemas import FORBIDDEN_ECOMMERCE_PHRASES, Archetype, LLMBatch, PersonaResult
from .taxonomy import (
    ARCHETYPE_OBJECTIONS,
    OBJECTION_DESCRIPTIONS,
    OBJECTION_MEI_TITLES,
    ObjectionId,
)

ARCHETYPES = (Archetype.METODICO, Archetype.COMPETITIVO, Archetype.ESPONTANEO)
PRODUCTION_ROUNDS = 2

STABILITY_DELTA_MAX = 1.0
STABILITY_OVERLAP_MIN = 2.0 / 3.0
_EPS = 1e-12
LOW_VARIANCE_THRESHOLD = 0.5

# Identificação, atendimento e chamada são a mesma família editorial.
# No relatório global, três cartões pedindo @, WhatsApp e endereço são
# redundantes: o usuário resolve tudo com uma única faixa de rodapé.
CHANNEL_IDENTITY_IDS = frozenset(
    {
        ObjectionId.CTA_AUSENTE.value,
        ObjectionId.IDENTIDADE_LEGAL.value,
        ObjectionId.ATENDIMENTO.value,
    }
)
FIX_AXIS_ORDER = ("offer", "visual", "channel")
# Eixos canônicos do Plano Prático. A taxonomia de 16 IDs é preservada;
# o eixo é uma camada de apresentação/roteiro, não um novo objection_id.
# - offer: oferta, valor, condição e risco financeiro.
# - visual: leitura, hierarquia e adequação da peça ao recorte.
# - channel: identificação, confiança, prova social, atendimento e chamada.
OBJECTION_AXIS = {
    ObjectionId.PRECO_PERCEBIDO.value: "offer",
    ObjectionId.PRECO_AUSENTE.value: "offer",
    ObjectionId.FRETE.value: "offer",
    ObjectionId.PRAZO_ENTREGA.value: "offer",
    ObjectionId.PARCELAMENTO.value: "offer",
    ObjectionId.PIX_DESCONTO.value: "offer",
    ObjectionId.GARANTIA.value: "offer",
    ObjectionId.CLAREZA_OFERTA.value: "offer",
    ObjectionId.CONFIANCA_INSTITUCIONAL.value: "channel",
    ObjectionId.IDENTIDADE_LEGAL.value: "channel",
    ObjectionId.PROVA_SOCIAL.value: "channel",
    ObjectionId.ATENDIMENTO.value: "channel",
    ObjectionId.CTA_AUSENTE.value: "channel",
    ObjectionId.HIERARQUIA_VISUAL.value: "visual",
    ObjectionId.LEGIBILIDADE_MOBILE.value: "visual",
    ObjectionId.ADEQUACAO_PUBLICO.value: "visual",
}

# Filtro de consenso entre rodadas. Uma objeção só entra no Plano Prático
# se aparecer nas duas rodadas e tiver massa média mínima.
CONSENSUS_MIN_FREQUENCY = 0.15
TOP1_CONSENSUS_MIN_FREQUENCY = 0.25
SMALL_SET_OVERLAP_MIN = 0.50


def _emit(on_progress: Callable[..., None] | None, stage: str, **fields: Any) -> None:
    """Avisa a etapa atual; sem callback de progresso, não faz nada."""
    if on_progress is not None:
        on_progress(stage, **fields)


def _score_std(scores: list[float]) -> float | None:
    return statistics.stdev(scores) if len(scores) > 1 else None


def _score_std_label(value: float | None) -> str | None:
    if value is None:
        return None
    if value < 1.0:
        return "Consenso alto entre perfis"
    if value <= 2.0:
        return "Variação moderada por perfil"
    return "Opiniões fortemente divididas por faixa de renda/idade"


INCOME_SM_LABELS = {
    "ate_1": "Até 1 SM",
    "1_3": "1–3 SM",
    "mais_3": "+3 SM",
}
REGION_LABELS = {
    "N": "Norte",
    "NE": "Nordeste",
    "CO": "Centro-Oeste",
    "SE": "Sudeste",
    "S": "Sul",
}
UF_PREPOSITION = {
    "AC": "do",
    "AL": "de",
    "AP": "do",
    "AM": "do",
    "BA": "da",
    "CE": "do",
    "DF": "do",
    "ES": "do",
    "GO": "de",
    "MA": "do",
    "MT": "do",
    "MS": "do",
    "MG": "de",
    "PA": "do",
    "PB": "da",
    "PR": "do",
    "PE": "de",
    "PI": "do",
    "RJ": "do",
    "RN": "do",
    "RS": "do",
    "RO": "de",
    "RR": "de",
    "SC": "de",
    "SP": "de",
    "SE": "de",
    "TO": "do",
}


def generate_tic_tips(digital: dict[str, Any] | None) -> dict[str, str]:
    """Dicas determinísticas para os 3 indicadores digitais do relatório."""
    digital = digital or {}

    def value(key: str) -> float | None:
        raw = digital.get(key)
        return None if raw is None else float(raw)

    online = value("comprou_online")
    pix = value("usou_pix")
    celular = value("exclusivo_celular")
    return {
        "comprou_online": (
            "Mais da metade já compra online: deixe o botão e o link de compra bem visíveis."
            if online is not None and online >= 0.50
            else "Menos da metade compra online: explique que a compra é segura e mostre o passo a passo."
        ),
        "usou_pix": (
            "Pix já é hábito: deixe a opção visível e destaque a vantagem, se existir."
            if pix is not None and pix >= 0.60
            else "Pix ainda não é hábito: ofereça também cartão ou outra forma de pagamento."
        ),
        "exclusivo_celular": (
            "Parte do público só usa celular: teste a arte no celular e aumente o texto."
            if celular is not None and celular >= 0.25
            else "Pouca gente depende só do celular, mas mantenha a leitura fácil na tela pequena."
        ),
    }


def _persona_location(item: dict, uf: str | None) -> str:
    ufs = [part.strip().upper() for part in str(uf or "").split(",") if part.strip()]
    feminino = str(item.get("sexo") or "").upper() == "F"
    morador = "Moradora" if feminino else "Morador"
    if len(ufs) == 1:
        code = ufs[0]
        return f"{morador} {UF_PREPOSITION.get(code, 'de')} {code}"
    region = REGION_LABELS.get(str(item.get("regiao_tic") or "").upper())
    if region:
        return f"{morador} do {region}"
    return f"{morador} do Brasil"


def _persona_signature(item: dict, uf: str | None = None) -> str:
    sex = str(item.get("sexo") or "").upper()
    pessoa = "Mulher" if sex == "F" else ("Homem" if sex == "M" else "Pessoa")
    age = item.get("idade")
    income = INCOME_SM_LABELS.get(
        str(item.get("renda_sm") or ""),
        str(item.get("renda_sm") or "não informada"),
    )
    cabeca = pessoa
    if age is not None:
        with contextlib.suppress(TypeError, ValueError):
            cabeca = f"{pessoa}, {int(age)} anos"
    return f"{cabeca} · Renda {income} · {_persona_location(item, uf)}"


def _negative_evidence(persona: dict) -> str:
    """Usa a objeção mais severa como fala negativa da persona."""
    objections = persona.get("objections") or []
    if not objections:
        return ""
    strongest = max(
        objections,
        key=lambda item: (int(item.get("severity", 0)), len(str(item.get("evidence") or ""))),
    )
    return str(strongest.get("evidence") or "").strip()


_IDENTITY_BUREAUCRACY = re.compile(r"\bcnpj\b|raz[aã]o social", re.IGNORECASE)


def _sanitize_identity_fix(fix: dict) -> dict:
    if fix.get("objection_id") != ObjectionId.IDENTIDADE_LEGAL.value:
        return fix
    text = f"{fix.get('visual_problem', '')} {fix.get('adjustment_instruction', '')}"
    if not _IDENTITY_BUREAUCRACY.search(text):
        return fix
    return {
        **fix,
        "visual_problem": "A arte não mostra o perfil oficial, um contato ou onde encontrar a oferta.",
        "adjustment_instruction": "Inclua o @ do perfil oficial, um contato ou onde encontrar/comprar a oferta.",
    }


_PRICE_BUREAUCRACY = re.compile(r"\bpre[çc]o\b|\bvalor\b|faixa de pre[çc]o|r\$", re.IGNORECASE)


def _sanitize_launch_fix(fix: dict, caption: str | None, offer_context: str | None) -> dict:
    if not is_launch_context(caption, offer_context):
        return fix
    if fix.get("objection_id") != ObjectionId.PRECO_AUSENTE.value:
        return fix
    text = f"{fix.get('visual_problem', '')} {fix.get('adjustment_instruction', '')}"
    if not _PRICE_BUREAUCRACY.search(text):
        return fix
    return {
        **fix,
        "visual_problem": "A arte não informa volume/ml, tamanho ou benefício principal da novidade.",
        "adjustment_instruction": (
            "Destaque o volume (ml), o tamanho ou o benefício principal perto das "
            "embalagens; se a marca não define o valor de venda, não invente."
        ),
    }


_HEALTH_PRICE_IDS = frozenset(
    {
        ObjectionId.PRECO_AUSENTE.value,
        ObjectionId.PRECO_PERCEBIDO.value,
        ObjectionId.PARCELAMENTO.value,
    }
)
_HEALTH_PRICE_TITLES = {
    ObjectionId.PRECO_AUSENTE.value: "Falta indicar como consultar as condições de avaliação",
    ObjectionId.PRECO_PERCEBIDO.value: "O valor do procedimento não deve ser o foco",
    ObjectionId.PARCELAMENTO.value: "Faltam condições de pagamento permitidas",
}
_HEALTH_PRICE_DESCRIPTIONS = {
    ObjectionId.PRECO_AUSENTE.value: "Condições de avaliação ou de pagamento não informadas.",
    ObjectionId.PRECO_PERCEBIDO.value: "O valor do procedimento não deve ser o foco da comunicação.",
    ObjectionId.PARCELAMENTO.value: "Formas de pagamento permitidas pela clínica não estão claras.",
}


def _has_health_context(outcomes: list[CallOutcome], caption: str | None, offer_context: str | None) -> bool:
    if is_health_context(caption, offer_context):
        return True
    for outcome in outcomes:
        if outcome.status != "ok" or not outcome.batch:
            continue
        for persona in outcome.batch.get("personas", []):
            texts = [str(persona.get("free_reaction") or ""), str(persona.get("praise") or "")]
            texts.extend(str(item.get("evidence") or "") for item in persona.get("objections", []))
            if is_health_context(" ".join(texts), None):
                return True
    return False


def _apply_health_price_titles(item: dict, health_context: bool) -> None:
    if not health_context:
        return
    objection_id = str(item.get("objection_id") or "")
    if title := _HEALTH_PRICE_TITLES.get(objection_id):
        item["titulo"] = title
    if description := _HEALTH_PRICE_DESCRIPTIONS.get(objection_id):
        item["descricao"] = description


def _sanitize_health_price_fix(
    fix: dict,
    caption: str | None,
    offer_context: str | None,
    health_context: bool = False,
) -> dict:
    objection_id = str(fix.get("objection_id") or "")
    if objection_id not in _HEALTH_PRICE_IDS:
        return fix
    text = f"{fix.get('visual_problem', '')} {fix.get('adjustment_instruction', '')}"
    if not health_context and not is_health_context(f"{caption or ''} {offer_context or ''} {text}", None):
        return fix
    if objection_id == ObjectionId.PARCELAMENTO.value:
        return {
            **fix,
            "visual_problem": "A arte não informa as formas de pagamento permitidas pela clínica.",
            "adjustment_instruction": (
                "Informe apenas as formas de pagamento permitidas pela clínica, sem valor fixo de procedimento."
            ),
        }
    return {
        **fix,
        "visual_problem": "A arte não indica como o paciente pode consultar as condições de avaliação.",
        "adjustment_instruction": (
            'Inclua uma chamada discreta como "Consulte condições de avaliação" e, '
            "se houver, formas de pagamento permitidas. Não divulgue preço fixo de "
            "procedimento."
        ),
    }


def _sanitize_ecommerce_fix(fix: dict) -> dict:
    text = f"{fix.get('visual_problem', '')} {fix.get('adjustment_instruction', '')}".casefold()
    if not any(term in text for term in FORBIDDEN_ECOMMERCE_PHRASES):
        return fix
    if fix.get("objection_id") == ObjectionId.PROVA_SOCIAL.value:
        return {
            **fix,
            "visual_problem": "A arte não usa um sinal visual de autoridade adequado ao formato de imagem única.",
            "adjustment_instruction": (
                'Adicione um selo de demanda como "Últimos ingressos", "Edição limitada" '
                'ou "Vagas abertas", ou cite um parceiro/local oficial. Não use '
                "elementos de site."
            ),
        }
    return {
        **fix,
        "visual_problem": "A imagem não deixa clara a oferta, a condição ou o próximo passo.",
        "adjustment_instruction": (
            "Ajuste a hierarquia para deixar oferta, condição e próximo passo visíveis, sem elementos de site."
        ),
    }


def _sanitize_caption_cta_fix(fix: dict, caption: str | None) -> dict:
    if fix.get("objection_id") != ObjectionId.CTA_AUSENTE.value:
        return fix
    if not caption_has_sales_signal(caption):
        return fix
    return {
        **fix,
        "visual_problem": "A imagem não repete o canal de compra que já aparece no Texto do post.",
        "adjustment_instruction": (
            "Você já indicou o link/canal no texto do post. Para quem vê só a imagem "
            'ou recebe um print solto, inclua um selo discreto com "Vendas no Sympla", '
            'o @ oficial ou "Link na bio".'
        ),
    }


def _top_fixes_index(outcomes: list[CallOutcome]) -> dict[str, dict]:
    index: dict[str, dict] = {}
    valid = [outcome for outcome in outcomes if outcome.status == "ok" and outcome.batch]
    for outcome in sorted(valid, key=lambda item: (item.round_number, item.archetype)):
        for fix in outcome.batch.get("top_fixes", []):
            objection_id = str(fix.get("objection_id") or "")
            if objection_id and objection_id not in index:
                index[objection_id] = fix
    return index


@dataclass
class CallOutcome:
    archetype: str
    round_number: int
    status: str
    latency_ms: int
    attempts: int
    batch: dict[str, Any] | None = None
    error: str | None = None
    score_std: float | None = None
    modelo_retornado: str | None = None
    tokens_entrada: int | None = None
    tokens_saida: int | None = None
    finish_reason: str | None = None


@dataclass
class MedoidCallOutcome:
    medoid_id: str
    archetype: str
    status: str
    latency_ms: int
    attempts: int
    persona: dict[str, Any] | None = None
    error: str | None = None
    modelo_retornado: str | None = None
    tokens_entrada: int | None = None
    tokens_saida: int | None = None
    finish_reason: str | None = None


def _envelope_fields(call: CallOutcome | MedoidCallOutcome) -> dict[str, Any]:
    """Provider envelope metadata, included only when the provider returned it."""
    fields = {
        "modelo_retornado": call.modelo_retornado,
        "tokens_entrada": call.tokens_entrada,
        "tokens_saida": call.tokens_saida,
        "finish_reason": call.finish_reason,
    }
    return {key: value for key, value in fields.items() if value is not None}


def _call_to_public(call: CallOutcome) -> dict[str, Any]:
    return {
        "arquetipo": call.archetype,
        "rodada": call.round_number,
        "status": call.status,
        "latencia_ms": call.latency_ms,
        "tentativas": call.attempts,
        "lote": call.batch,
        "erro": call.error,
        "score_std": call.score_std,
        **_envelope_fields(call),
    }


def _medoid_call_to_public(call: MedoidCallOutcome) -> dict[str, Any]:
    return {
        "medoid_id": call.medoid_id,
        "arquetipo": call.archetype,
        "status": call.status,
        "latencia_ms": call.latency_ms,
        "tentativas": call.attempts,
        "persona": call.persona,
        "erro": call.error,
        **_envelope_fields(call),
    }


def _permuted_donors(donors: list[dict], round_number: int, seed: str) -> list[dict]:
    ordered = list(donors)
    if round_number == 2:
        rng = random.Random(f"{seed}|permutacao-r2")
        rng.shuffle(ordered)
    return ordered


def _context(model: Model, metadata: dict, donors: list[dict]) -> dict:
    keys = (
        "n_cells_total",
        "n_eff_pond",
        "n_eff_min",
        "fallback_pop_rate",
        "confianca_global",
        "llm_coverage_mass",
    )
    pool_ids = sorted({d["pool_id"] for d in donors})
    pool_rates = {}
    for pool_id in pool_ids:
        row = model.pool_index[pool_id]
        pool_rates[pool_id] = {
            key: row[key] for key in row if key.startswith("p_") or key.startswith("post_") or key in {"n", "n_eff"}
        }
    return {
        "amostra_metadata": {key: metadata.get(key) for key in keys},
        "pool_rates": pool_rates,
    }


def _flush_capture(buffer: list[dict[str, Any]], chave: dict[str, Any], capture: list[dict[str, Any]] | None) -> None:
    if capture is None:
        return
    for item in buffer:
        item.setdefault("chave", chave)
        capture.append(item)


def _envelope(buffer: list[dict[str, Any]]) -> dict[str, Any]:
    """Envelope of the last successful provider exchange in this call."""
    for item in reversed(buffer):
        if item.get("camada") == "provider" and not item.get("erro"):
            return {
                "modelo_retornado": item.get("modelo_retornado"),
                "tokens_entrada": item.get("tokens_entrada"),
                "tokens_saida": item.get("tokens_saida"),
                "finish_reason": item.get("finish_reason"),
            }
    return {}


async def _run_call(
    provider: VisionProvider,
    image: bytes,
    mime: str,
    prompt: str,
    archetype: Archetype,
    round_number: int,
    timeout: float,
    semaphore: asyncio.Semaphore,
    capture: list[dict[str, Any]] | None = None,
    on_done: Callable[[], None] | None = None,
) -> CallOutcome:
    last_error = ""
    chave = {"tipo": "producao", "arquetipo": archetype.value, "rodada": round_number, "medoid_id": None}
    buffer: list[dict[str, Any]] = []
    async with semaphore:
        started = time.perf_counter()
        try:
            with capture_into(buffer):
                for attempt in range(1, 4):
                    attempt_started = time.perf_counter()
                    try:
                        request = VisionRequest(image=image, mime=mime, prompt=prompt)
                        raw = await asyncio.wait_for(provider.analyze(request), timeout=timeout)
                        batch = LLMBatch.model_validate(raw)
                        if batch.arquetipo != archetype:
                            raise ValueError("Arquétipo devolvido diferente do solicitado.")
                        if batch.rodada != round_number:
                            raise ValueError("Rodada devolvida diferente da solicitada.")
                        scores = [float(persona.score) for persona in batch.personas]
                        record(
                            camada="orquestrador",
                            n_tentativa=attempt,
                            valida_schema=True,
                            erro_schema=None,
                            latencia_ms=int((time.perf_counter() - attempt_started) * 1000),
                        )
                        return CallOutcome(
                            archetype=archetype.value,
                            round_number=round_number,
                            status="ok",
                            latency_ms=int((time.perf_counter() - started) * 1000),
                            attempts=attempt,
                            batch=batch.model_dump(mode="json"),
                            score_std=_score_std(scores),
                            **_envelope(buffer),
                        )
                    except Exception as exc:  # retry whole call, as specified
                        last_error = f"{type(exc).__name__}: {exc}"
                        record(
                            camada="orquestrador",
                            n_tentativa=attempt,
                            valida_schema=False,
                            erro_schema=last_error,
                            latencia_ms=int((time.perf_counter() - attempt_started) * 1000),
                        )
                return CallOutcome(
                    archetype=archetype.value,
                    round_number=round_number,
                    status="erro",
                    latency_ms=int((time.perf_counter() - started) * 1000),
                    attempts=3,
                    error=last_error,
                )
        finally:
            _flush_capture(buffer, chave, capture)
            if on_done is not None:
                on_done()


def _round_score(batch: dict, donors: list[dict]) -> float | None:
    {p["persona_id"]: p for p in batch.get("personas", [])}
    weights = {d["persona_id"]: float(d.get("peso_persona", 0.0)) for d in donors}
    total = sum(weights.get(p["persona_id"], 0.0) for p in batch.get("personas", []))
    if total <= 0:
        return None
    return sum(weights.get(p["persona_id"], 0.0) * float(p["score"]) for p in batch["personas"]) / total


def _objections(batch: dict, donors: list[dict]) -> dict[str, dict]:
    weights = {d["persona_id"]: float(d.get("peso_persona", 0.0)) for d in donors}
    total = sum(weights.get(p["persona_id"], 0.0) for p in batch.get("personas", []))
    if total <= 0:
        return {}
    out: dict[str, dict] = {}
    for p in batch["personas"]:
        w = weights.get(p["persona_id"], 0.0)
        for obj in p.get("objections", []):
            key = obj["objection_id"]
            item = out.setdefault(key, {"frequencia": 0.0, "severidade": 0.0})
            item["frequencia"] += w
            item["severidade"] += w * float(obj["severity"])
    for key, item in out.items():
        # A frequência é uma proporção e nunca pode passar de 1,0.
        # O clamp evita ruído de ponto flutuante em somas de pesos.
        item["frequencia"] = min(1.0, item["frequencia"] / total)
        item["severidade"] = min(3.0, max(0.0, item["severidade"] / total)) if total else 0.0
        oid = ObjectionId(key)
        item["descricao"] = OBJECTION_DESCRIPTIONS.get(oid, "")
        item["titulo"] = OBJECTION_MEI_TITLES.get(oid, key)
    return out


def _top_three(obj_map: dict[str, dict]) -> list[dict]:
    items = [{"objection_id": key, **value} for key, value in obj_map.items()]
    items.sort(key=lambda x: (-x["frequencia"], -x["severidade"], x["objection_id"]))
    return items[:3]


def _default_axis(objection_id: str) -> str:
    return OBJECTION_AXIS.get(objection_id, "visual")


def _set_overlap(left: set[str], right: set[str]) -> float:
    if not left and not right:
        return 1.0
    if not left or not right:
        return 0.0
    return len(left & right) / max(len(left), len(right))


def _relevant_ids(obj_map: dict[str, dict]) -> set[str]:
    """Top-3 do arquétipo, filtrado por massa mínima de 0,15."""
    return {
        item["objection_id"] for item in _top_three(obj_map) if float(item["frequencia"]) >= CONSENSUS_MIN_FREQUENCY
    }


def _top1_id(obj_map: dict[str, dict]) -> str | None:
    top = _top_three(obj_map)
    return top[0]["objection_id"] if top else None


def _axis_candidates(obj_maps: dict[int, dict[str, dict]]) -> dict[str, list[dict]]:
    """Candidatos por eixo, com a frequência de cada rodada.

    A sobrevivência é decidida no **eixo**, não no ID: se duas leituras apontam
    o mesmo problema com IDs diferentes (`legibilidade_mobile` numa,
    `poluicao_visual` na outra), o eixo continua vivo e o relatório não perde
    o cartão. A escolha do campeão prefere o ID presente nas duas rodadas —
    sem isso, um par de IDs que só coincidem por acaso empataria.
    """
    rounds = sorted(obj_maps)
    keys = set().union(*(set(obj_maps.get(round_number, {})) for round_number in rounds)) if rounds else set()
    by_axis: dict[str, list[dict]] = {}
    for key in keys:
        per_round = {round_number: obj_maps.get(round_number, {}).get(key) for round_number in rounds}
        measured = {round_number: item for round_number, item in per_round.items() if item}
        reached = [
            round_number
            for round_number, item in measured.items()
            if float(item["frequencia"]) >= CONSENSUS_MIN_FREQUENCY
        ]
        if not reached:
            continue
        frequencies = [float(item["frequencia"]) for item in measured.values()]
        severities = [float(item["severidade"]) for item in measured.values()]
        source = measured[reached[0]]
        by_axis.setdefault(_default_axis(key), []).append(
            {
                "objection_id": key,
                "frequencia": sum(frequencies) / len(rounds),
                "frequencia_max": max(frequencies),
                "rodadas_presentes": len(reached),
                "severidade": sum(severities) / len(severities),
                "descricao": source.get("descricao") or "",
                "titulo": source.get("titulo") or key,
            }
        )
    for candidates in by_axis.values():
        candidates.sort(
            key=lambda item: (
                -item["rodadas_presentes"],
                -item["frequencia"],
                -item["frequencia_max"],
                -item["severidade"],
                item["objection_id"],
            )
        )
    return by_axis


def _axis_has_signal(obj_maps: dict[int, dict[str, dict]], axis: str) -> bool:
    """Um eixo só entra no Plano se teve sinal mínimo em **todas** as rodadas."""
    rounds = sorted(obj_maps) or [1]
    for round_number in rounds:
        if not any(
            _default_axis(key) == axis and float(item["frequencia"]) >= CONSENSUS_MIN_FREQUENCY
            for key, item in obj_maps.get(round_number, {}).items()
        ):
            return False
    return True


def _canonical_plan(obj_maps: dict[int, dict[str, dict]]) -> list[dict]:
    """Um campeão por eixo, na ordem offer -> visual -> channel.

    - Eixos sem sinal mínimo em qualquer rodada ficam de fora (omissão honesta).
    - Eixos com sinal nas duas rodadas entram mesmo que os IDs não coincidam.
    - No canal, se houver 2+ membros da família de identificação, eles são
      fundidos em um único passo. Caso contrário, vence o primeiro candidato.
    """
    by_axis = _axis_candidates(obj_maps)
    selected: dict[str, dict] = {}
    for axis in FIX_AXIS_ORDER:
        candidates = by_axis.get(axis, [])
        if not candidates or not _axis_has_signal(obj_maps, axis):
            continue
        if axis == "channel":
            identity = [candidate for candidate in candidates if candidate["objection_id"] in CHANNEL_IDENTITY_IDS]
            if len(identity) >= 2:
                representative = identity[0]
                selected["channel"] = {
                    **representative,
                    "family": "channel_identity",
                    "merged_from": [member["objection_id"] for member in identity],
                    "titulo": "Falta um canal direto de contato e a localização",
                    "descricao": (
                        "A arte não reúne, no mesmo bloco, a identificação de quem vende "
                        "e o canal direto de contato/compra."
                    ),
                }
            else:
                selected["channel"] = candidates[0]
        else:
            selected[axis] = candidates[0]
    for axis in selected:
        selected[axis]["axis"] = axis
    return [selected[axis] for axis in FIX_AXIS_ORDER if axis in selected]


def _weak_signal_step(obj_maps: dict[int, dict[str, dict]]) -> dict | None:
    """Último recurso: o sinal mais forte disponível, marcado como fraco.

    Um relatório com rótulo "Precisa de revisão" ou "Boa base, com ajustes" e
    nenhum passo é um beco sem saída para o dono do negócio. O piso entrega o
    único sinal que existe, marcado com `sinal_fraco`, em vez de nada.
    """
    best: dict | None = None
    for round_number in sorted(obj_maps):
        for key, item in obj_maps[round_number].items():
            frequency = float(item["frequencia"])
            if frequency <= 0:
                continue
            candidate = {
                "objection_id": key,
                "frequencia": frequency,
                "frequencia_max": frequency,
                "rodadas_presentes": 1,
                "severidade": float(item["severidade"]),
                "descricao": item.get("descricao") or "",
                "titulo": item.get("titulo") or key,
                "sinal_fraco": True,
            }
            if best is None or (frequency, candidate["severidade"], key) > (
                best["frequencia_max"],
                best["severidade"],
                best["objection_id"],
            ):
                best = candidate
    return best


def _top_distinct_dimensions(obj_map: dict[str, dict]) -> list[dict]:
    """Legacy: Top-3 global por ranking livre, mantido para compatibilidade.

    O fluxo atual usa ``_axis_candidates`` + ``_axis_has_signal`` + ``_canonical_plan``.
    """
    items = [{"objection_id": key, **value} for key, value in obj_map.items()]
    items.sort(key=lambda x: (-x["frequencia"], -x["severidade"], x["objection_id"]))
    selected: dict[str, dict] = {}
    channel_members: list[dict] = []
    for item in items:
        axis = _default_axis(item["objection_id"])
        if axis == "channel":
            channel_members.append(item)
            continue
        selected.setdefault(axis, item)

    if channel_members:
        representative = channel_members[0]
        if len(channel_members) > 1:
            selected["channel"] = {
                **representative,
                "family": "channel_identity",
                "merged_from": [member["objection_id"] for member in channel_members],
                "titulo": "Falta um canal direto de contato e a localização",
                "descricao": (
                    "A arte não reúne, no mesmo bloco, a identificação de quem vende "
                    "e o canal direto de contato/compra."
                ),
            }
        else:
            selected["channel"] = representative

    return [selected[axis] for axis in FIX_AXIS_ORDER if axis in selected]


def _channel_identity_fix(objection_id: str, caption: str | None) -> dict:
    if caption_has_sales_signal(caption):
        instruction = (
            "Use uma única faixa no rodapé com @ oficial, WhatsApp e bairro/morada. "
            "Como o link já está no texto do post, não repita outro botão de compra."
        )
    else:
        instruction = (
            "Use uma única faixa no rodapé com @ oficial, WhatsApp, bairro/morada e o "
            "caminho de compra. Não espalhe contato, arroba e endereço em blocos separados."
        )
    return {
        "objection_id": objection_id,
        "axis": "channel",
        "visual_problem": (
            "A arte não reúne, em um mesmo bloco legível, o canal direto de contato/reserva "
            "e a identificação/localização de quem vende."
        ),
        "adjustment_instruction": instruction,
    }


def _overlap(a: list[dict], b: list[dict]) -> float:
    ids_a = {x["objection_id"] for x in a}
    ids_b = {x["objection_id"] for x in b}
    if not ids_a and not ids_b:
        # Duas listas vazias são estáveis: não há objeção para divergir.
        return 1.0
    if not ids_a or not ids_b:
        return 0.0
    return len(ids_a & ids_b) / max(len(ids_a), len(ids_b))


def _validate_persona_for_archetype(persona: PersonaResult, archetype: Archetype) -> None:
    allowed = {item.value for item in ARCHETYPE_OBJECTIONS[archetype.value]}
    invalid = [
        objection.objection_id.value for objection in persona.objections if objection.objection_id.value not in allowed
    ]
    if invalid:
        raise ValueError(f"objection_id fora do arquétipo {archetype.value}: {', '.join(invalid)}")


def _representative_evidence(
    objection_id: str,
    outcomes: list[CallOutcome],
    target_score: float | None,
    donors_by_persona: dict[str, dict],
    uf: str | None = None,
) -> dict | None:
    candidates = []
    for outcome in outcomes:
        if outcome.status != "ok" or not outcome.batch:
            continue
        for persona in outcome.batch.get("personas", []):
            for objection in persona.get("objections", []):
                if objection.get("objection_id") != objection_id:
                    continue
                text = str(objection.get("evidence") or "").strip()
                if not text:
                    continue
                donor = donors_by_persona.get(persona["persona_id"], {})
                candidates.append(
                    {
                        "texto": text,
                        "persona_id": persona["persona_id"],
                        "arquetipo": outcome.archetype,
                        "rodada": outcome.round_number,
                        "score": float(persona["score"]),
                        "severity": int(objection.get("severity", 0)),
                        "sexo": donor.get("sexo"),
                        "idade": donor.get("idade"),
                        "renda_sm": donor.get("renda_sm"),
                        "regiao_tic": donor.get("regiao_tic"),
                    }
                )
    if not candidates:
        return None
    target = target_score if target_score is not None else candidates[0]["score"]
    chosen = min(
        candidates,
        key=lambda item: (
            abs(item["score"] - target),
            -item["severity"],
            item["persona_id"],
            item["arquetipo"],
            item["rodada"],
        ),
    )
    chosen["assinatura"] = _persona_signature(chosen, uf)
    return chosen


def _aggregate(
    outcomes: list[CallOutcome],
    donors: list[dict],
    coverage_mass: float,
    uf: str | None = None,
    filters: dict[str, Any] | None = None,
    caption: str | None = None,
    offer_context: str | None = None,
) -> dict:
    filters = filters or {}
    by_arch: dict[str, list[CallOutcome]] = {a.value: [] for a in ARCHETYPES}
    for outcome in outcomes:
        by_arch[outcome.archetype].append(outcome)
    donors_by_persona = {d["persona_id"]: d for d in donors}
    health_context = _has_health_context(outcomes, caption, offer_context)

    per_archetype: dict[str, dict] = {}
    positive_candidates_by_archetype: dict[str, list[dict]] = {}
    combined_by_archetype: dict[str, dict[str, dict]] = {}
    round_maps_by_archetype: dict[str, dict[int, dict[str, dict]]] = {}
    for archetype in ARCHETYPES:
        calls = sorted(by_arch[archetype.value], key=lambda c: c.round_number)
        valid = [c for c in calls if c.status == "ok" and c.batch]
        scores = {c.round_number: _round_score(c.batch, donors) for c in valid}
        score = None
        if scores:
            score = sum(scores.values()) / len(scores)
        obj_maps = {c.round_number: _objections(c.batch, donors) for c in valid}
        round_maps_by_archetype[archetype.value] = obj_maps
        combined: dict[str, dict] = {}
        if obj_maps:
            for obj_map in obj_maps.values():
                for key, item in obj_map.items():
                    target = combined.setdefault(
                        key,
                        {
                            "frequencia": 0.0,
                            "severidade": 0.0,
                            "descricao": item["descricao"],
                            "titulo": item["titulo"],
                        },
                    )
                    target["frequencia"] += item["frequencia"] / len(obj_maps)
                    target["severidade"] += item["severidade"] / len(obj_maps)
            top = _top_three(combined)
            for item in top:
                _apply_health_price_titles(item, health_context)
        else:
            top = []
        combined_by_archetype[archetype.value] = combined

        if len(scores) == 2:
            r1 = _top_three(obj_maps.get(1, {}))
            r2 = _top_three(obj_maps.get(2, {}))
            delta = abs(scores[1] - scores[2])
            overlap = _overlap(r1, r2)
            relevant_1 = _relevant_ids(obj_maps.get(1, {}))
            relevant_2 = _relevant_ids(obj_maps.get(2, {}))
            overlap_relevantes = _set_overlap(relevant_1, relevant_2)
            top1_1 = _top1_id(obj_maps.get(1, {}))
            top1_2 = _top1_id(obj_maps.get(2, {}))
            max_frequency_1 = max(
                (float(item["frequencia"]) for item in obj_maps.get(1, {}).values()),
                default=0.0,
            )
            max_frequency_2 = max(
                (float(item["frequencia"]) for item in obj_maps.get(2, {}).values()),
                default=0.0,
            )
            gate_5_1 = delta <= STABILITY_DELTA_MAX + _EPS
            gate_5_2 = True
            if max_frequency_1 >= TOP1_CONSENSUS_MIN_FREQUENCY and top1_1 is not None and top1_1 not in relevant_2:
                gate_5_2 = False
            if max_frequency_2 >= TOP1_CONSENSUS_MIN_FREQUENCY and top1_2 is not None and top1_2 not in relevant_1:
                gate_5_2 = False
            if len(relevant_1) <= 2 and len(relevant_2) <= 2:
                gate_5_3 = overlap_relevantes >= SMALL_SET_OVERLAP_MIN - _EPS and top1_1 == top1_2
            else:
                gate_5_3 = overlap_relevantes >= STABILITY_OVERLAP_MIN - _EPS
            passa = gate_5_1 and gate_5_2 and gate_5_3
            stability = {
                "delta_nota": delta,
                "overlap_top3": overlap,
                "overlap_relevantes": overlap_relevantes,
                "relevantes_r1": sorted(relevant_1),
                "relevantes_r2": sorted(relevant_2),
                "top1_r1": top1_1,
                "top1_r2": top1_2,
                "gate_5_1": gate_5_1,
                "gate_5_2": gate_5_2,
                "gate_5_3": gate_5_3,
                "passa": passa,
                "status": "ok" if passa else "falha",
            }
        elif len(scores) == 1:
            stability = {
                "delta_nota": None,
                "overlap_top3": None,
                "overlap_relevantes": None,
                "relevantes_r1": [],
                "relevantes_r2": [],
                "top1_r1": None,
                "top1_r2": None,
                "gate_5_1": False,
                "gate_5_2": False,
                "gate_5_3": False,
                "passa": False,
                "status": "uma_rodada",
            }
        else:
            stability = {
                "delta_nota": None,
                "overlap_top3": None,
                "overlap_relevantes": None,
                "relevantes_r1": [],
                "relevantes_r2": [],
                "top1_r1": None,
                "top1_r2": None,
                "gate_5_1": False,
                "gate_5_2": False,
                "gate_5_3": False,
                "passa": False,
                "status": "sem_rodada",
            }

        positive_candidates = []
        for call in valid:
            for persona in call.batch.get("personas", []):
                text = str(persona.get("praise") or "").strip()
                if not text:
                    continue
                donor = donors_by_persona.get(persona["persona_id"], {})
                positive_candidates.append(
                    {
                        "persona_id": persona["persona_id"],
                        "arquetipo": archetype.value,
                        "rodada": call.round_number,
                        "score": float(persona["score"]),
                        "sexo": donor.get("sexo"),
                        "idade": donor.get("idade"),
                        "faixa_idade": donor.get("faixa_idade"),
                        "renda_sm": donor.get("renda_sm"),
                        "escolaridade": donor.get("escolaridade"),
                        "regiao_tic": donor.get("regiao_tic"),
                        "texto": text,
                    }
                )
        positive_candidates_by_archetype[archetype.value] = positive_candidates
        archetype_scores = [float(persona["score"]) for call in valid for persona in call.batch.get("personas", [])]

        per_archetype[archetype.value] = {
            "nota": score,
            "notas_rodada": scores,
            "score_std": _score_std(archetype_scores),
            "top3": top,
            "estabilidade": stability,
            "chamadas_ok": len(valid),
            **barrier_delivery(score, stability),
        }

    notes = [v["nota"] for v in per_archetype.values() if v["nota"] is not None]
    final_score = sum(notes) / len(notes) if len(notes) == len(ARCHETYPES) else None

    # Uma voz representativa do lote: a avaliação de persona mais próxima
    # da nota geral. Isso evita escolher só o extremo positivo/negativo e
    # dá ao relatório um par coerente de fala positiva e negativa.
    highlights = None
    if final_score is not None:
        evaluations = []
        for outcome in outcomes:
            if outcome.status != "ok" or not outcome.batch:
                continue
            for persona in outcome.batch.get("personas", []):
                positive_text = str(persona.get("praise") or "").strip()
                negative_text = _negative_evidence(persona)
                if not positive_text or not negative_text:
                    continue
                donor = donors_by_persona.get(persona["persona_id"], {})
                evaluations.append(
                    {
                        "persona_id": persona["persona_id"],
                        "arquetipo": outcome.archetype,
                        "rodada": outcome.round_number,
                        "score": float(persona["score"]),
                        "sexo": donor.get("sexo"),
                        "idade": donor.get("idade"),
                        "faixa_idade": donor.get("faixa_idade"),
                        "renda_sm": donor.get("renda_sm"),
                        "escolaridade": donor.get("escolaridade"),
                        "regiao_tic": donor.get("regiao_tic"),
                        "praise": positive_text,
                        "ponto_positivo": positive_text,
                        "ponto_negativo": negative_text,
                        "free_reaction": str(persona.get("free_reaction") or "").strip(),
                    }
                )
        if evaluations:
            positive = min(
                evaluations,
                key=lambda item: (
                    abs(item["score"] - final_score),
                    -item["score"],
                    item["persona_id"],
                    item["arquetipo"],
                    item["rodada"],
                ),
            )
            negative_candidates = [item for item in evaluations if item["persona_id"] != positive["persona_id"]]
            if not filters.get("sexo"):
                sexes = {item.get("sexo") for item in evaluations if item.get("sexo")}
                if len(sexes) > 1:
                    other_sex = [item for item in negative_candidates if item.get("sexo") != positive.get("sexo")]
                    if other_sex:
                        negative_candidates = other_sex
            if not filters.get("renda"):
                other_income = [
                    item for item in negative_candidates if item.get("renda_sm") != positive.get("renda_sm")
                ]
                if other_income:
                    negative_candidates = other_income
            negative = None
            if negative_candidates:
                negative = min(
                    negative_candidates,
                    key=lambda item: (
                        abs(item["score"] - final_score),
                        -item["score"],
                        item["persona_id"],
                        item["arquetipo"],
                        item["rodada"],
                    ),
                )
            highlights = {"positivo": positive, "negativo": negative}

    positives_by_archetype: dict[str, dict | None] = {}
    used_personas: set[str] = set()
    income_counts: Counter = Counter()
    sex_counts: Counter = Counter()
    last_sex: str | None = None
    last_income: str | None = None
    if isinstance(highlights, dict):
        for slot in ("positivo", "negativo"):
            item = highlights.get(slot)
            if not item:
                continue
            item["assinatura"] = _persona_signature(item, uf)
            used_personas.add(item["persona_id"])
            if item.get("renda_sm"):
                income_counts[item["renda_sm"]] += 1
            if item.get("sexo"):
                sex_counts[item["sexo"]] += 1
            last_sex = item.get("sexo")
            last_income = item.get("renda_sm")
    for archetype in ARCHETYPES:
        candidates = positive_candidates_by_archetype.get(archetype.value, [])
        if not candidates:
            positives_by_archetype[archetype.value] = None
            continue
        available = [item for item in candidates if item["persona_id"] not in used_personas] or candidates
        if not filters.get("renda"):
            preferred = [item for item in available if income_counts.get(item.get("renda_sm"), 0) < 2]
            if preferred:
                available = preferred
        target = per_archetype[archetype.value]["nota"]
        if target is None:
            target = available[0]["score"]

        def candidate_key(
            item: dict,
            last_sex: str | None = last_sex,
            last_income: str | None = last_income,
            target: float = target,
        ) -> tuple[float, float, float, str, int]:
            income = item.get("renda_sm")
            repeated = income_counts.get(income, 0)
            penalty = 0.45 * max(0, repeated - 1)
            if not filters.get("sexo"):
                penalty += 0.30 * sex_counts.get(item.get("sexo"), 0)
                if last_sex and item.get("sexo") == last_sex:
                    penalty += 0.35
            if not filters.get("renda") and last_income and income == last_income:
                penalty += 0.35
            return (
                abs(item["score"] - target) + penalty,
                abs(item["score"] - target),
                -item["score"],
                item["persona_id"],
                item["rodada"],
            )

        chosen = min(available, key=candidate_key)
        chosen["assinatura"] = _persona_signature(chosen, uf)
        positives_by_archetype[archetype.value] = chosen
        used_personas.add(chosen["persona_id"])
        if chosen.get("renda_sm"):
            income_counts[chosen["renda_sm"]] += 1
        if chosen.get("sexo"):
            sex_counts[chosen["sexo"]] += 1
        last_sex = chosen.get("sexo")
        last_income = chosen.get("renda_sm")

        # O Plano Prático global exige consenso entre as duas rodadas.
        # Primeiro agregamos F_o por rodada (média entre arquétipos); depois
        # filtramos objeções presentes nas duas rodadas com F_o >= 0,15 e
        # alocamos no máximo um campeão por eixo canônico.
    overall_by_round: dict[int, dict[str, dict]] = {1: {}, 2: {}}
    for round_number in (1, 2):
        for archetype in ARCHETYPES:
            for key, item in round_maps_by_archetype.get(archetype.value, {}).get(round_number, {}).items():
                target = overall_by_round[round_number].setdefault(
                    key,
                    {
                        "frequencia": 0.0,
                        "severidade": 0.0,
                        "descricao": item["descricao"],
                        "titulo": item["titulo"],
                    },
                )
                target["frequencia"] += item["frequencia"] / len(ARCHETYPES)
                target["severidade"] += item["severidade"] / len(ARCHETYPES)
    top_overall = _canonical_plan(overall_by_round)
    if not top_overall and label_for_score(final_score) not in (None, "Forte"):
        weak = _weak_signal_step(overall_by_round)
        if weak:
            top_overall = [weak]
    fixes_by_objection = _top_fixes_index(outcomes)
    for item in top_overall:
        item["evidencia"] = _representative_evidence(item["objection_id"], outcomes, final_score, donors_by_persona, uf)
        _apply_health_price_titles(item, health_context)
        if item.get("family") == "channel_identity":
            fix = _channel_identity_fix(item["objection_id"], caption)
            fix = _sanitize_ecommerce_fix(fix)
        else:
            fix = _sanitize_identity_fix(fixes_by_objection.get(item["objection_id"], {}))
            fix = _sanitize_launch_fix(fix, caption, offer_context)
            fix = _sanitize_health_price_fix(fix, caption, offer_context, health_context)
            fix = _sanitize_caption_cta_fix(fix, caption)
            fix = _sanitize_ecommerce_fix(fix)
        item["axis"] = _default_axis(item["objection_id"])
        item["visual_problem"] = fix.get("visual_problem")
        item["adjustment_instruction"] = fix.get("adjustment_instruction")

    gate5_by_archetype = {}
    for archetype, info in per_archetype.items():
        stability = info.get("estabilidade") or {}
        gate5_by_archetype[archetype] = {
            "status": "pass" if stability.get("passa") else "fail",
            "delta_nota": stability.get("delta_nota"),
            "overlap_top3": stability.get("overlap_top3"),
            "overlap_relevantes": stability.get("overlap_relevantes"),
            "top1_r1": stability.get("top1_r1"),
            "top1_r2": stability.get("top1_r2"),
            "gate_5_1": stability.get("gate_5_1"),
            "gate_5_2": stability.get("gate_5_2"),
            "gate_5_3": stability.get("gate_5_3"),
        }
    gate5_pass = all(item["status"] == "pass" for item in gate5_by_archetype.values())
    gate_5 = {
        "status": "pass" if gate5_pass else "fail",
        "thresholds": {
            "delta_nota_max": STABILITY_DELTA_MAX,
            "overlap_top3_min": STABILITY_OVERLAP_MIN,
            "relevancia_min": CONSENSUS_MIN_FREQUENCY,
            "top1_frequencia_min": TOP1_CONSENSUS_MIN_FREQUENCY,
            "overlap_pequeno_min": SMALL_SET_OVERLAP_MIN,
        },
        "por_arquetipo": gate5_by_archetype,
    }
    entrega = delivery_for(final_score, gate5_pass)
    interval_overall = build_interval(final_score)
    publishable = entrega == "normal"
    ressalvas = [
        {"barreira": barrier, **caveat}
        for barrier in BARRIER_ORDER
        for caveat in (per_archetype.get(barrier, {}).get("ressalvas") or [])
    ]
    global_scores = [
        float(persona["score"])
        for outcome in outcomes
        if outcome.status == "ok" and outcome.batch
        for persona in outcome.batch.get("personas", [])
    ]
    score_std_global = _score_std(global_scores)
    consensus_label = _score_std_label(score_std_global)
    open_filters = not filters.get("idade") and not filters.get("renda")
    low_variance_warning = bool(
        open_filters and score_std_global is not None and score_std_global < LOW_VARIANCE_THRESHOLD
    )

    return {
        "nota_final": final_score,
        "por_arquetipo": per_archetype,
        "top3_geral": top_overall,
        "destaques": highlights,
        "positivos": positives_by_archetype,
        "score_std": score_std_global,
        "score_std_global": score_std_global,
        "score_std_label": consensus_label,
        "consensus_label": consensus_label,
        "low_variance_warning": low_variance_warning,
        "gate_5": gate_5,
        "entrega": entrega,
        "ressalvas": ressalvas,
        "plano_sinal_fraco": any(item.get("sinal_fraco") for item in top_overall),
        "rotulo": label_for_score(final_score),
        "leitura": reading_for_score(final_score),
        "intervalo_nota": {
            "nivel": BAND_LEVEL,
            "metodo": BAND_METHOD,
            "geral": interval_overall,
            # Dado para análise, canário e efeito mínimo relevante; não é exibido.
            "por_arquetipo": {
                barrier: build_interval(per_archetype.get(barrier, {}).get("nota")) for barrier in BARRIER_ORDER
            },
        },
        "publicavel": publishable,
        "llm_coverage_mass": coverage_mass,
        "m_eff": len(donors),
        "status": "ok" if final_score is not None else "parcial",
    }


async def _run_medoid_call(
    provider: VisionProvider,
    image: bytes,
    mime: str,
    prompt: str,
    medoid_id: str,
    archetype: Archetype,
    timeout: float,
    semaphore: asyncio.Semaphore,
    capture: list[dict[str, Any]] | None = None,
) -> MedoidCallOutcome:
    last_error = ""
    chave = {"tipo": "medoide", "arquetipo": archetype.value, "rodada": None, "medoid_id": medoid_id}
    buffer: list[dict[str, Any]] = []
    async with semaphore:
        started = time.perf_counter()
        try:
            with capture_into(buffer):
                for attempt in range(1, 4):
                    attempt_started = time.perf_counter()
                    try:
                        request = VisionRequest(image=image, mime=mime, prompt=prompt)
                        raw = await asyncio.wait_for(provider.analyze(request), timeout=timeout)
                        persona = PersonaResult.model_validate(raw)
                        if persona.persona_id != "P01":
                            raise ValueError("Medoide deve retornar persona_id P01.")
                        _validate_persona_for_archetype(persona, archetype)
                        record(
                            camada="orquestrador",
                            n_tentativa=attempt,
                            valida_schema=True,
                            erro_schema=None,
                            latencia_ms=int((time.perf_counter() - attempt_started) * 1000),
                        )
                        return MedoidCallOutcome(
                            medoid_id=medoid_id,
                            archetype=archetype.value,
                            status="ok",
                            latency_ms=int((time.perf_counter() - started) * 1000),
                            attempts=attempt,
                            persona=persona.model_dump(mode="json"),
                            **_envelope(buffer),
                        )
                    except Exception as exc:
                        last_error = f"{type(exc).__name__}: {exc}"
                        record(
                            camada="orquestrador",
                            n_tentativa=attempt,
                            valida_schema=False,
                            erro_schema=last_error,
                            latencia_ms=int((time.perf_counter() - attempt_started) * 1000),
                        )
                return MedoidCallOutcome(
                    medoid_id=medoid_id,
                    archetype=archetype.value,
                    status="erro",
                    latency_ms=int((time.perf_counter() - started) * 1000),
                    attempts=3,
                    error=last_error,
                )
        finally:
            _flush_capture(buffer, chave, capture)


def _medoid_objections(calls: list[MedoidCallOutcome], medoids: list[dict]) -> dict[str, dict]:
    weights = {m["medoid_id"]: float(m["weight"]) for m in medoids}
    total = sum(weights.values()) or 1.0
    out: dict[str, dict] = {}
    for call in calls:
        if call.status != "ok" or not call.persona:
            continue
        w = weights.get(call.medoid_id, 0.0) / total
        for obj in call.persona.get("objections", []):
            key = obj["objection_id"]
            item = out.setdefault(key, {"frequencia": 0.0, "severidade": 0.0})
            item["frequencia"] += w
            item["severidade"] += w * float(obj["severity"])
    for key, item in out.items():
        oid = ObjectionId(key)
        item["descricao"] = OBJECTION_DESCRIPTIONS.get(oid, "")
        item["titulo"] = OBJECTION_MEI_TITLES.get(oid, key)
        if item["frequencia"]:
            item["severidade"] /= item["frequencia"]
        item["frequencia"] = min(1.0, item["frequencia"])
    return out


async def run_medoid_audit(
    model: Model,
    provider: VisionProvider,
    image: bytes,
    mime: str,
    uf: str,
    age: str | None = None,
    income: str | None = None,
    education: str | None = None,
    sex: str | None = None,
    caption: str | None = None,
    offer_context: str | None = None,
    seed: str = "replicare",
    timeout: float = 90.0,
    k: int = 4,
    capture: list[dict[str, Any]] | None = None,
) -> dict:
    metadata = model.metadata(uf, age, income, education, sex)
    selected = select_medoids(model, uf, age, income, education, sex, k=k)
    medoids = selected["medoids"]
    if not medoids:
        return {"medoids": [], "chamadas": [], "scores": [], "top3": [], "status": "sem_medoides"}
    context = _context(model, metadata, [m["doador"] for m in medoids])
    semaphore = asyncio.Semaphore(6)
    tasks = []
    for medoid in medoids:
        for archetype in ARCHETYPES:
            prompt = build_single_prompt(archetype, medoid["doador"], context, caption, offer_context)
            tasks.append(
                _run_medoid_call(
                    provider,
                    image,
                    mime,
                    prompt,
                    medoid["medoid_id"],
                    archetype,
                    timeout,
                    semaphore,
                    capture,
                )
            )
    calls = await asyncio.gather(*tasks)
    scores = []
    for call in calls:
        if call.status == "ok" and call.persona:
            medoid = next(m for m in medoids if m["medoid_id"] == call.medoid_id)
            scores.append(
                {
                    "medoid_id": call.medoid_id,
                    "arquetipo": call.archetype,
                    "score": float(call.persona["score"]),
                    "weight": float(medoid["weight"]),
                }
            )
    top = _top_three(_medoid_objections(calls, medoids))
    return {
        "medoids": medoids,
        "n_profiles": selected["n_profiles"],
        "n_donors": selected["n_donors"],
        "chamadas": [_medoid_call_to_public(c) for c in calls],
        "scores": scores,
        "top3": top,
        "status": "ok" if all(c.status == "ok" for c in calls) else "parcial",
    }


def evaluate_contamination(batch: dict, audit: dict) -> dict:
    batch_top = batch.get("agregacao", {}).get("top3_geral", [])
    medoid_top = audit.get("top3", [])
    batch_scores = []
    weights = {d["persona_id"]: float(d.get("peso_persona", 0.0)) for d in batch.get("selecao", {}).get("doadores", [])}
    for call in batch.get("chamadas", []):
        if call.get("status") != "ok" or not call.get("lote"):
            continue
        for persona in call["lote"]["personas"]:
            batch_scores.append((weights.get(persona["persona_id"], 0.0), float(persona["score"])))
    medoid_scores = [(s["weight"], s["score"]) for s in audit.get("scores", [])]

    def mean_weighted(items):
        total = sum(w for w, _ in items)
        return sum(w * s for w, s in items) / total if total else None

    bmean = mean_weighted(batch_scores)
    mmean = mean_weighted(medoid_scores)
    delta = abs(bmean - mmean) if bmean is not None and mmean is not None else None
    ids_b = {x["objection_id"] for x in batch_top}
    ids_m = {x["objection_id"] for x in medoid_top}
    overlap = len(ids_b & ids_m) / 3.0
    contaminated = delta is None or delta > 1.0 or overlap < (2.0 / 3.0)
    return {
        "contaminacao_lote": contaminated,
        "delta_media_nota": delta,
        "overlap_top3": overlap,
        "media_lote": bmean,
        "media_medoides": mmean,
    }


async def run_simulation(
    model: Model,
    provider: VisionProvider,
    image: bytes,
    mime: str,
    uf: str,
    age: str | None = None,
    income: str | None = None,
    education: str | None = None,
    sex: str | None = None,
    caption: str | None = None,
    offer_context: str | None = None,
    seed: str = "replicare",
    timeout: float = 90.0,
    total: int = 12,
    audit_medoids: bool = False,
    capture: list[dict[str, Any]] | None = None,
    on_progress: Callable[..., None] | None = None,
) -> dict:
    metadata = model.metadata(uf, age, income, education, sex)
    _emit(
        on_progress,
        STAGE_TERRITORY,
        amostra={
            "populacao": metadata["populacao_censo_18mais"],
            "celulas": metadata["n_cells_total"],
        },
    )
    selection = model.select_donors(uf, age, income, education, sex, seed=seed, total=total)
    donors = selection["donors"]
    expansion = model.expand_personas(uf, age, income, education, sex, seed=seed)
    # As 3 taxas dos cartões do Raio-X usam o posterior exato da mistura de
    # pools, não a média amostral da expansão de 1.000 personas. Isso remove
    # a variação entre seeds na camada demográfica exibida ao cliente.
    deterministic_digital = {
        indicator: float(
            model.estimate(
                uf,
                indicator,
                age=age,
                income=income,
                education=education,
                sex=sex,
            )["p_hat"]
        )
        for indicator in ("comprou_online", "usou_pix", "exclusivo_celular")
    }
    expansion.setdefault("digital", {}).update(deterministic_digital)
    expansion["digital_rates_source"] = "posterior_exato"
    digital_tips = generate_tic_tips(expansion.get("digital"))
    expansion["digital_tips"] = digital_tips
    expansion["digital_cards"] = [
        {
            "key": key,
            "value": (expansion.get("digital") or {}).get(key),
            "action_tip": digital_tips[key],
        }
        for key in ("comprou_online", "usou_pix", "exclusivo_celular")
    ]
    _emit(
        on_progress,
        STAGE_SAMPLE,
        amostra={
            "personas": expansion["n"],
            "assentos": len(donors),
            "m_eff": selection["m_eff"],
            "cobertura": selection["coverage_mass"],
        },
    )
    filters = {
        "idade": age,
        "renda": income,
        "escolaridade": education,
        "sexo": sex,
    }
    base = {
        "uf": uf,
        "filtros": filters,
        "legenda": caption,
        "contexto_oferta": offer_context,
        "amostra_metadata": metadata,
        "expansao": expansion,
        "selecao": {
            "seats": selection["seats"],
            "m_eff": selection["m_eff"],
            "coverage_mass": selection["coverage_mass"],
            "doadores": [
                {
                    "persona_id": d["persona_id"],
                    "doador_id": d["doador_id"],
                    "pool_id": d["pool_id"],
                    "peso_persona": d["peso_persona"],
                }
                for d in donors
            ],
        },
    }
    if selection["m_eff"] < 12:
        _emit(on_progress, STAGE_SYNTHESIS)
        return {
            **base,
            "status": "lote_insuficiente",
            "chamadas": [],
            "agregacao": {
                "nota_final": None,
                "por_arquetipo": {},
                "top3_geral": [],
                "destaques": None,
                "positivos": {},
                "gate_5": {"status": "not_applicable", "por_arquetipo": {}},
                "entrega": "retido",
                "publicavel": False,
                "llm_coverage_mass": selection["coverage_mass"],
                "m_eff": selection["m_eff"],
                "status": "lote_insuficiente",
            },
        }

    context = _context(model, metadata, donors)
    semaphore = asyncio.Semaphore(6)
    calls_total = len(ARCHETYPES) * PRODUCTION_ROUNDS
    completed = 0

    def call_finished() -> None:
        nonlocal completed
        completed += 1
        _emit(on_progress, STAGE_READING, chamadas_concluidas=completed, chamadas_total=calls_total)

    tasks = []
    for archetype in ARCHETYPES:
        for round_number in range(1, PRODUCTION_ROUNDS + 1):
            ordered = _permuted_donors(donors, round_number, seed)
            prompt = build_prompt(archetype, ordered, context, round_number, caption, offer_context)
            tasks.append(
                _run_call(
                    provider,
                    image,
                    mime,
                    prompt,
                    archetype,
                    round_number,
                    timeout,
                    semaphore,
                    capture,
                    on_done=call_finished,
                )
            )
    _emit(on_progress, STAGE_READING, chamadas_concluidas=0, chamadas_total=calls_total)
    outcomes = await asyncio.gather(*tasks)
    _emit(on_progress, STAGE_SYNTHESIS)
    result = {
        **base,
        "status": "ok" if all(o.status == "ok" for o in outcomes) else "parcial",
        "chamadas": [_call_to_public(o) for o in outcomes],
        "agregacao": _aggregate(
            outcomes,
            donors,
            selection["coverage_mass"],
            uf=uf,
            filters=filters,
            caption=caption,
            offer_context=offer_context,
        ),
        "seed": seed,
    }
    result["amostra_metadata"].update(
        {
            "score_std": result["agregacao"].get("score_std_global"),
            "score_std_label": result["agregacao"].get("score_std_label"),
            "consensus_label": result["agregacao"].get("consensus_label"),
            "low_variance_warning": result["agregacao"].get("low_variance_warning"),
        }
    )
    if audit_medoids:
        audit = await run_medoid_audit(
            model,
            provider,
            image,
            mime,
            uf,
            age,
            income,
            education,
            sex,
            caption=caption,
            offer_context=offer_context,
            seed=seed,
            timeout=timeout,
            capture=capture,
        )
        result["auditoria_medoides"] = audit
        result["contaminacao"] = evaluate_contamination(result, audit)
    return result
