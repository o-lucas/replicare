"""Pydantic contracts for the API and the LLM batch."""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from .taxonomy import ARCHETYPE_OBJECTIONS, ObjectionId

FORBIDDEN_WORDS = re.compile(r"\b(?:cta|assets)\b", re.IGNORECASE)
FORBIDDEN_PHRASES = (
    "conversão",
    "retenção de scroll",
    "hierarquia tipográfica",
    "fricção",
)
FORBIDDEN_ECOMMERCE_PHRASES = (
    "caixa de comentários",
    "caixa de comentarios",
    "comentários de clientes",
    "comentarios de clientes",
    "depoimentos",
    "depoimento de clientes",
    "cnpj no rodapé",
    "cnpj no rodape",
    "cnpj completo",
    "endereço fiscal",
    "endereco fiscal",
    "nota de avaliação tipo estrelas",
    "nota de avaliacao tipo estrelas",
    "avaliação tipo estrelas",
    "avaliacao tipo estrelas",
    "avaliação com estrelas",
    "avaliacao com estrelas",
)


def _reject_jargon(value: str) -> str:
    text = " ".join(value.split())
    normalized = text.casefold()
    if FORBIDDEN_WORDS.search(normalized) or any(term in normalized for term in FORBIDDEN_PHRASES):
        raise ValueError("texto contém jargão proibido")
    return text


def _reject_ecommerce_cliche(value: str) -> str:
    normalized = " ".join(value.casefold().split())
    if any(term in normalized for term in FORBIDDEN_ECOMMERCE_PHRASES):
        raise ValueError("texto contém clichê de e-commerce incompatível com imagem única")
    return value


class SegmentPreviewResponse(BaseModel):
    uf: str
    filtros: dict[str, str | None]
    amostra_metadata: dict
    perfil: dict[str, dict]


class Archetype(StrEnum):
    METODICO = "Metodico"
    COMPETITIVO = "Competitivo"
    ESPONTANEO = "Espontaneo"


class Objection(BaseModel):
    objection_id: ObjectionId
    severity: int = Field(ge=1, le=3)
    evidence: str = Field(min_length=1, max_length=500)

    @field_validator("evidence")
    @classmethod
    def no_jargon(cls, value: str) -> str:
        return _reject_jargon(value)


class PersonaResult(BaseModel):
    # A ordem dos campos é intencional: a reação textual e os pontos fortes
    # vêm antes da nota. O modelo autoregressivo calibra o score depois de
    # escrever a própria reação (Text-First Elicitation).
    persona_id: str = Field(pattern=r"^P(0[1-9]|1[0-2])$")
    free_reaction: str = Field(min_length=10, max_length=600)
    praise: str | None = Field(default=None, max_length=240)
    objections: list[Objection] = Field(default_factory=list, max_length=8)
    score: float = Field(ge=0.0, le=10.0)

    @field_validator("free_reaction", "praise")
    @classmethod
    def no_jargon(cls, value: str | None) -> str | None:
        return None if value is None else _reject_jargon(value)

    @model_validator(mode="after")
    def no_duplicate_objections(self):
        ids = [o.objection_id for o in self.objections]
        if len(ids) != len(set(ids)):
            raise ValueError("objection_id duplicado na mesma persona")
        return self


class FixAxis(StrEnum):
    VISUAL = "visual"
    OFFER = "offer"
    CHANNEL = "channel"


class PracticalFix(BaseModel):
    """Ajuste visual acionável, no nível da chamada (não por persona)."""

    objection_id: ObjectionId
    axis: FixAxis
    visual_problem: str = Field(min_length=8, max_length=240)
    adjustment_instruction: str = Field(min_length=8, max_length=240)

    @field_validator("visual_problem", "adjustment_instruction")
    @classmethod
    def strip_text(cls, value: str) -> str:
        value = " ".join(str(value).split())
        if not value:
            raise ValueError("texto não pode ser vazio")
        return _reject_jargon(_reject_ecommerce_cliche(value))

    @model_validator(mode="after")
    def problem_differs_from_instruction(self):
        problem = " ".join(self.visual_problem.split()).casefold()
        instruction = " ".join(self.adjustment_instruction.split()).casefold()
        if problem == instruction:
            raise ValueError("visual_problem e adjustment_instruction não podem ser idênticos")
        return self


class LLMBatch(BaseModel):
    arquetipo: Archetype
    rodada: Literal[1, 2]
    personas: list[PersonaResult] = Field(min_length=12, max_length=12)
    top_fixes: list[PracticalFix] = Field(default_factory=list, max_length=3)

    @model_validator(mode="after")
    def exactly_p01_to_p12(self):
        expected = {f"P{i:02d}" for i in range(1, 13)}
        actual = {p.persona_id for p in self.personas}
        if actual != expected:
            raise ValueError("personas deve conter exatamente P01..P12")
        return self

    @model_validator(mode="after")
    def objections_match_archetype(self):
        allowed = {item.value for item in ARCHETYPE_OBJECTIONS[self.arquetipo.value]}
        for persona in self.personas:
            for objection in persona.objections:
                if objection.objection_id.value not in allowed:
                    raise ValueError(
                        f"objection_id {objection.objection_id.value!r} não pertence "
                        f"ao arquétipo {self.arquetipo.value!r}"
                    )
        for fix in self.top_fixes:
            if fix.objection_id.value not in allowed:
                raise ValueError(
                    f"objection_id {fix.objection_id.value!r} de top_fixes não pertence "
                    f"ao arquétipo {self.arquetipo.value!r}"
                )
        return self

    @model_validator(mode="after")
    def unique_top_fixes(self):
        ids = [fix.objection_id for fix in self.top_fixes]
        if len(ids) != len(set(ids)):
            raise ValueError("objection_id duplicado em top_fixes")
        axes = [fix.axis for fix in self.top_fixes]
        if len(axes) != len(set(axes)):
            raise ValueError("eixo duplicado em top_fixes")
        instructions = [" ".join(fix.adjustment_instruction.casefold().split()) for fix in self.top_fixes]
        if len(instructions) != len(set(instructions)):
            raise ValueError("ajustes repetidos em top_fixes")
        return self


class SimulationCreated(BaseModel):
    simulacao_id: str
    status: str
    imagem_sha256: str
    criada_em: str


class ProgressResponse(BaseModel):
    """Marco público da simulação; alimenta o grafo da tela de carregamento."""

    etapa: Literal["recebido", "territorio", "amostra", "leitura", "sintese"]
    indice: int
    total: int
    estado: Literal["em_curso", "concluido", "interrompido"]
    chamadas_concluidas: int = 0
    chamadas_total: int = 0
    amostra: dict[str, float | int] | None = None
    atualizado_em: str


class SimulationResponse(BaseModel):
    simulacao_id: str
    status: str
    uf: str
    filtros: dict[str, str | None]
    legenda: str | None = None
    contexto_oferta: str | None = None
    imagem: dict[str, str | int]
    progresso: ProgressResponse | None = None
    resultado: dict | None = None
    erro: str | None = None
    criada_em: str
    atualizada_em: str
