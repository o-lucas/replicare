from __future__ import annotations

import asyncio
import json
import re
import unittest
from typing import Any

from api.llm import VisionRequest
from api.model import discover_model_dir, load_model
from api.orchestrator import (
    ARCHETYPES,
    CallOutcome,
    _aggregate,
    _sanitize_caption_cta_fix,
    _sanitize_identity_fix,
    _sanitize_launch_fix,
    _score_std,
    _score_std_label,
    run_simulation,
)
from api.prompts import _donor_block, build_prompt
from api.schemas import Archetype, PersonaResult
from api.taxonomy import ARCHETYPE_OBJECTIONS


def _donor(persona_id: str = "P01") -> dict[str, Any]:
    return {
        "persona_id": persona_id,
        "sexo": "F",
        "idade": 30,
        "faixa_idade": "30-44",
        "renda_sm": "1_3",
        "escolaridade": "Media",
        "regiao_tic": "NE",
        "f1": 1,
        "f2": 1,
        "f3": 1,
        "f4": 1,
        "f5": 0,
        "f6": 0.5,
    }


def _persona(persona_id: str, archetype: str, score: float) -> dict[str, Any]:
    objection_id = ARCHETYPE_OBJECTIONS[archetype][0].value
    return {
        "persona_id": persona_id,
        "free_reaction": "Vi a oferta e entendi o que era, mas ainda falta uma informação para decidir.",
        "praise": "A informação principal aparece com clareza.",
        "objections": [
            {
                "objection_id": objection_id,
                "severity": 2,
                "evidence": "Falta uma informação importante para eu decidir.",
            }
        ],
        "score": score,
    }


def _batch(archetype: str, round_number: int, score: float) -> dict[str, Any]:
    return {
        "arquetipo": archetype,
        "rodada": round_number,
        "personas": [_persona(f"P{i:02d}", archetype, score) for i in range(1, 13)],
    }


class IncomeAwareProvider:
    """Provider de teste que simula condicionamento por renda.

    Não é uma prova do LLM real: é um teste do encanamento que compara coortes
    e verifica se o motor consegue detectar monotonicidade quando o modelo
    responde às restrições orçamentárias do prompt.
    """

    async def analyze(self, request: VisionRequest) -> dict[str, Any]:
        prompt = request.prompt
        archetype = re.search(r"ARQUÉTIPO: (\w+)", prompt).group(1)
        round_number = int(re.search(r"RODADA: (\d+)", prompt).group(1))
        if '"renda_sm": "mais_3"' in prompt:
            base = 7.5
        elif '"renda_sm": "ate_1"' in prompt:
            base = 3.5
        else:
            base = 5.5
        personas = [_persona(f"P{i:02d}", archetype, round(base + 0.1 * (i % 4), 2)) for i in range(1, 13)]
        return {"arquetipo": archetype, "rodada": round_number, "personas": personas}


class FlatProvider:
    """Provider que ignora demografia e simula o viés de positividade."""

    async def analyze(self, request: VisionRequest) -> dict[str, Any]:
        archetype = re.search(r"ARQUÉTIPO: (\w+)", request.prompt).group(1)
        round_number = int(re.search(r"RODADA: (\d+)", request.prompt).group(1))
        return {
            "arquetipo": archetype,
            "rodada": round_number,
            "personas": [_persona(f"P{i:02d}", archetype, 7.25) for i in range(1, 13)],
        }


class ScientificValidityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = load_model(discover_model_dir())

    def test_persona_schema_is_text_first_and_score_last(self):
        fields = list(PersonaResult.model_fields)
        self.assertEqual(
            fields,
            ["persona_id", "free_reaction", "praise", "objections", "score"],
        )
        self.assertEqual(fields[-1], "score")

    def test_prompts_include_anchors_and_generation_order(self):
        donors = [_donor(f"P{i:02d}") for i in range(1, 13)]
        for archetype in ARCHETYPES:
            prompt = build_prompt(archetype, donors)
            self.assertIn("ORDEM OBRIGATÓRIA DENTRO DE CADA PERSONA", prompt)
            self.assertIn("0.0–3.0", prompt)
            self.assertIn("3.5–6.0", prompt)
            self.assertIn("6.5–8.0", prompt)
            self.assertIn("8.5–10.0", prompt)
            self.assertIn("Não use 5.0 por padrão", prompt)

    def test_donor_payload_prioritizes_income_and_age(self):
        payload = json.loads(_donor_block(_donor()))
        keys = list(payload)
        self.assertEqual(keys[:6], ["persona_id", "renda_sm", "renda_faixa", "idade", "faixa_idade", "usa_so_celular"])
        self.assertEqual(payload["renda_faixa"], ">1–3 salários mínimos (faixa intermediária)")

    def test_prompt_prohibits_cnpj_and_adds_launch_and_visual_focus(self):
        donors = [_donor(f"P{i:02d}") for i in range(1, 13)]
        competitive = build_prompt(
            Archetype.COMPETITIVO,
            donors,
            caption="O Guaraviton tá de cara nova, com novas embalagens e uma nova fase.",
        )
        self.assertIn("NUNCA peça CNPJ, razão social ou endereço na arte", competitive)
        self.assertIn("CONTEXTO DE LANÇAMENTO/INSTITUCIONAL", competitive)
        self.assertIn("volume/ml", competitive)
        self.assertIn("DIRETIVA DE JULGAMENTO DE VALOR E ORÇAMENTO", competitive)
        self.assertIn("FLUXO DE CAIXA MENSAL", competitive)
        self.assertIn("R$ 1.518", competitive)
        self.assertIn("estrategista de comunicação visual", competitive)
        self.assertIn("Não fragmente identificação, atendimento e chamada", competitive)
        self.assertIn("Passo 1 oferta/condição", competitive)
        with_link = build_prompt(
            Archetype.METODICO,
            donors,
            caption="Show no Circo Voador. Chama e compra no Sympla: https://sympla.com.br/xyz",
        )
        self.assertIn("A OFERTA É IMAGEM + TEXTO DO POST", with_link)
        self.assertIn("CONFIANÇA CONTEXTUAL", with_link)
        self.assertIn("NOTA INDEPENDENTE POR PILAR", with_link)
        spontaneous = build_prompt(Archetype.ESPONTANEO, donors)
        self.assertIn("Não derrube a nota para a faixa 4.5", spontaneous)
        self.assertIn("RÉGUA OBJETIVA DE CLAREZA E ATENÇÃO", spontaneous)
        self.assertIn("entre 7.5 e 9.5", spontaneous)

    def test_identity_fix_sanitizer_removes_bureaucratic_terms(self):
        fix = {
            "objection_id": "identidade_legal",
            "visual_problem": "O rodapé não mostra CNPJ nem razão social.",
            "adjustment_instruction": "Inclua CNPJ e razão social no rodapé.",
        }
        sanitized = _sanitize_identity_fix(fix)
        self.assertNotIn("CNPJ", sanitized["visual_problem"])
        self.assertNotIn("razão social", sanitized["adjustment_instruction"])
        self.assertIn("perfil oficial", sanitized["adjustment_instruction"])

    def test_launch_fix_sanitizer_replaces_retail_price_with_specification(self):
        fix = {
            "objection_id": "preco_ausente",
            "visual_problem": "Não há preço nem valor na arte.",
            "adjustment_instruction": "Coloque o preço de cada garrafa abaixo da embalagem.",
        }
        sanitized = _sanitize_launch_fix(fix, "O Guaraviton tá de cara nova, com novas embalagens.", None)
        self.assertNotIn("coloque o preço", sanitized["adjustment_instruction"].casefold())
        self.assertIn("volume", sanitized["adjustment_instruction"].casefold())

    def test_caption_cta_sanitizer_acknowledges_post_text(self):
        fix = {
            "objection_id": "cta_ausente",
            "visual_problem": "Não há nenhuma indicação de onde comprar na arte.",
            "adjustment_instruction": "Inclua um botão de compra no rodapé.",
        }
        sanitized = _sanitize_caption_cta_fix(fix, "Chama e compra o ingresso: https://sympla.com.br/evento")
        self.assertIn("texto do post", sanitized["adjustment_instruction"].casefold())
        self.assertNotIn("Não há nenhuma indicação", sanitized["visual_problem"])

    def test_sigma_metrics_and_consensus_labels(self):
        self.assertEqual(_score_std([8.0, 8.0, 8.0]), 0.0)
        self.assertIsNone(_score_std([8.0]))
        self.assertEqual(_score_std_label(0.49), "Consenso alto entre perfis")
        self.assertEqual(_score_std_label(1.5), "Variação moderada por perfil")
        self.assertEqual(
            _score_std_label(2.1),
            "Opiniões fortemente divididas por faixa de renda/idade",
        )

    def test_low_variance_flag_only_with_open_filters(self):
        donors = [
            {
                "persona_id": f"P{i:02d}",
                "peso_persona": 1.0 / 12.0,
                "sexo": "F",
                "idade": 30,
                "renda_sm": "1_3",
                "regiao_tic": "NE",
            }
            for i in range(1, 13)
        ]
        outcomes = [
            CallOutcome(
                archetype=archetype.value,
                round_number=round_number,
                status="ok",
                latency_ms=1,
                attempts=1,
                batch=_batch(archetype.value, round_number, 8.0),
            )
            for archetype in ARCHETYPES
            for round_number in (1, 2)
        ]
        open_result = _aggregate(outcomes, donors, 1.0, uf="PE", filters={})
        closed_result = _aggregate(
            outcomes,
            donors,
            1.0,
            uf="PE",
            filters={"idade": "30-44", "renda": "1_3"},
        )
        self.assertEqual(open_result["score_std"], 0.0)
        self.assertEqual(open_result["score_std_global"], 0.0)
        self.assertEqual(open_result["consensus_label"], "Consenso alto entre perfis")
        self.assertTrue(open_result["low_variance_warning"])
        self.assertFalse(closed_result["low_variance_warning"])

    def test_income_monotonicity_harness(self):
        low = asyncio.run(
            run_simulation(
                self.model,
                IncomeAwareProvider(),
                image=b"\x89PNG\r\n\x1a\nfake",
                mime="image/png",
                uf="PE",
                income="ate_1",
                seed="scientific-low",
            )
        )
        high = asyncio.run(
            run_simulation(
                self.model,
                IncomeAwareProvider(),
                image=b"\x89PNG\r\n\x1a\nfake",
                mime="image/png",
                uf="PE",
                income="mais_3",
                seed="scientific-high",
            )
        )
        self.assertGreater(
            high["agregacao"]["por_arquetipo"]["Competitivo"]["nota"],
            low["agregacao"]["por_arquetipo"]["Competitivo"]["nota"],
        )
        self.assertEqual(
            high["amostra_metadata"]["score_std"],
            high["agregacao"]["score_std_global"],
        )
        self.assertEqual(
            high["amostra_metadata"]["consensus_label"],
            high["agregacao"]["consensus_label"],
        )

    def test_ablation_flat_provider_triggers_low_variance(self):
        flat = asyncio.run(
            run_simulation(
                self.model,
                FlatProvider(),
                image=b"\x89PNG\r\n\x1a\nfake",
                mime="image/png",
                uf="PE",
                seed="scientific-flat",
            )
        )
        self.assertTrue(flat["agregacao"]["low_variance_warning"])
        self.assertTrue(flat["amostra_metadata"]["low_variance_warning"])
        self.assertLess(flat["agregacao"]["score_std_global"], 0.5)


if __name__ == "__main__":
    unittest.main()
