"""Pydantic contracts for the API and the LLM batch."""
from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from .taxonomy import ARCHETYPE_OBJECTIONS, ObjectionId


class SegmentoPreviaResponse(BaseModel):
    uf: str
    filtros: dict[str, str | None]
    amostra_metadata: dict
    perfil: dict[str, dict]


class Archetype(str, Enum):
    METODICO = "Metodico"
    COMPETITIVO = "Competitivo"
    ESPONTANEO = "Espontaneo"


class Objection(BaseModel):
    objection_id: ObjectionId
    severity: int = Field(ge=1, le=3)
    evidence: str = Field(min_length=1, max_length=500)


class PersonaResult(BaseModel):
    persona_id: str = Field(pattern=r"^P(0[1-9]|1[0-2])$")
    score: float = Field(ge=0.0, le=10.0)
    objections: list[Objection] = Field(default_factory=list, max_length=8)
    summary: str = Field(min_length=1, max_length=500)
    # `ponto_positivo` é o campo de elogio (praise) restrito ao domínio do
    # arquétipo. Mantemos o nome histórico para não quebrar relatórios salvos.
    ponto_positivo: str | None = Field(default=None, max_length=240)
    ponto_negativo: str | None = Field(default=None, max_length=240)

    @model_validator(mode="after")
    def no_duplicate_objections(self):
        ids = [o.objection_id for o in self.objections]
        if len(ids) != len(set(ids)):
            raise ValueError("objection_id duplicado na mesma persona")
        return self


class PracticalFix(BaseModel):
    """Ajuste visual acionável, no nível da chamada (não por persona)."""

    objection_id: ObjectionId
    visual_problem: str = Field(min_length=8, max_length=240)
    canva_instruction: str = Field(min_length=8, max_length=240)
    suggested_art_text: str = Field(min_length=1, max_length=60)

    @field_validator("visual_problem", "canva_instruction", "suggested_art_text")
    @classmethod
    def strip_text(cls, value: str) -> str:
        value = " ".join(str(value).split())
        if not value:
            raise ValueError("texto não pode ser vazio")
        return value

    @field_validator("suggested_art_text")
    @classmethod
    def max_seven_words(cls, value: str) -> str:
        if len(value.split()) > 7:
            raise ValueError("suggested_art_text deve ter no máximo 7 palavras")
        return value

    @model_validator(mode="after")
    def problem_differs_from_instruction(self):
        problem = " ".join(self.visual_problem.split()).casefold()
        instruction = " ".join(self.canva_instruction.split()).casefold()
        if problem == instruction:
            raise ValueError(
                "visual_problem e canva_instruction não podem ser idênticos"
            )
        return self


class LoteLLM(BaseModel):
    arquetipo: Archetype
    rodada: Literal[1, 2]
    personas: list[PersonaResult] = Field(min_length=12, max_length=12)
    top_fixes: list[PracticalFix] = Field(default_factory=list, max_length=4)
    # Preenchido apenas pelo Espontaneo na Rodada 1; None nas demais chamadas.
    draft_caption: str | None = Field(default=None, max_length=1000)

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
        return self

    @model_validator(mode="after")
    def draft_caption_only_espontaneo_r1(self):
        if self.draft_caption is not None and not (
            self.arquetipo == Archetype.ESPONTANEO and self.rodada == 1
        ):
            raise ValueError(
                "draft_caption só pode ser preenchido no Espontaneo da Rodada 1"
            )
        return self


class SimulacaoCriada(BaseModel):
    simulacao_id: str
    status: str
    imagem_sha256: str
    criada_em: str


class SimulacaoResposta(BaseModel):
    simulacao_id: str
    status: str
    uf: str
    filtros: dict[str, str | None]
    legenda: str | None = None
    contexto_oferta: str | None = None
    imagem: dict[str, str | int]
    resultado: dict | None = None
    erro: str | None = None
    criada_em: str
    atualizada_em: str
