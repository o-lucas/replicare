from __future__ import annotations

import unittest
from typing import Any

from api.orchestrator import CallOutcome, _aggregate, _sanitize_health_price_fix
from api.prompts import build_prompt, is_health_context
from api.schemas import Archetype, PracticalFix


def _donor(persona_id: str) -> dict[str, Any]:
    return {
        "persona_id": persona_id,
        "sexo": "F",
        "idade": 34,
        "faixa_idade": "30-44",
        "renda_sm": "1_3",
        "escolaridade": "Media",
        "regiao_tic": "SE",
        "f1": 1,
        "f2": 1,
        "f3": 1,
        "f4": 1,
        "f5": 0,
        "f6": 0.5,
    }


def _price_fix() -> dict[str, str]:
    return {
        "objection_id": "preco_ausente",
        "axis": "offer",
        "visual_problem": "A arte não mostra o valor da avaliação nem a faixa de preço do implante.",
        "adjustment_instruction": "Inclua o valor da avaliação ou a faixa de preço do implante.",
    }


class HealthContextTest(unittest.TestCase):
    def test_detects_regulated_health_terms(self):
        self.assertTrue(is_health_context("Clínica odontológica especializada em implantes.", None))
        self.assertTrue(is_health_context("Post educativo sobre saúde bucal.", None))
        self.assertTrue(is_health_context(None, "Harmonização facial e estética médica."))
        self.assertFalse(is_health_context("Pizza artesanal de fermentação natural.", None))

    def test_competitive_prompt_blocks_fixed_procedure_price(self):
        donors = [_donor(f"P{i:02d}") for i in range(1, 13)]
        prompt = build_prompt(
            Archetype.COMPETITIVO,
            donors,
            caption="Clínica odontológica especializada em implante dentário.",
        )
        self.assertIn("CONTEXTO REGULADO DE SAÚDE/ESTÉTICA MÉDICA", prompt)
        self.assertIn("NÃO exija preço exato", prompt)
        self.assertIn("Consulte condições de avaliação", prompt)
        self.assertIn("formas de pagamento permitidas", prompt)

    def test_health_professional_registration_is_not_rejected_as_jargon(self):
        fix = PracticalFix.model_validate(
            {
                "objection_id": "confianca_institucional",
                "axis": "visual",
                "visual_problem": "O logo está pequeno e sem o nome da clínica por extenso.",
                "adjustment_instruction": "Escreva o nome da clínica e inclua um selo curto com o CRO do responsável.",
            }
        )
        self.assertIn("CRO", fix.adjustment_instruction)

    def test_health_sanitizer_replaces_fixed_price_with_evaluation_conditions(self):
        sanitized = _sanitize_health_price_fix(_price_fix(), None, None)
        self.assertIn("Consulte condições de avaliação", sanitized["adjustment_instruction"])
        self.assertNotIn("R$", sanitized["adjustment_instruction"])
        self.assertNotIn("faixa de preço", sanitized["adjustment_instruction"].casefold())

    def test_health_sanitizer_handles_payment_without_procedure_value(self):
        fix = {
            "objection_id": "parcelamento",
            "axis": "offer",
            "visual_problem": "Não mostra em quantas vezes o implante pode ser pago.",
            "adjustment_instruction": "Informe o valor de cada parcela do implante.",
        }
        sanitized = _sanitize_health_price_fix(fix, "Clínica odontológica", None)
        self.assertIn("formas de pagamento permitidas", sanitized["adjustment_instruction"])
        self.assertNotIn("valor de cada parcela", sanitized["adjustment_instruction"])

    def test_non_health_price_fix_is_unchanged(self):
        fix = {
            "objection_id": "preco_ausente",
            "axis": "offer",
            "visual_problem": "A pizza não mostra o preço.",
            "adjustment_instruction": "Inclua o preço da pizza no rodapé.",
        }
        self.assertEqual(_sanitize_health_price_fix(fix, "Pizza artesanal", None), fix)

    def test_aggregator_uses_health_title_and_instruction_from_llm_evidence(self):
        donors = [
            {
                "persona_id": f"P{i:02d}",
                "peso_persona": 1.0 / 12.0,
                "sexo": "F",
                "idade": 34,
                "renda_sm": "1_3",
                "regiao_tic": "SE",
            }
            for i in range(1, 13)
        ]
        batch = {
            "arquetipo": "Competitivo",
            "rodada": 1,
            "personas": [
                {
                    "persona_id": f"P{i:02d}",
                    "free_reaction": "Entendi o tratamento, mas não sei como consultar as condições.",
                    "praise": "As dicas são diretas e educativas.",
                    "objections": [
                        {
                            "objection_id": "preco_ausente",
                            "severity": 2,
                            "evidence": "Não aparece o nome da clínica nem como consultar a avaliação.",
                        }
                    ],
                    "score": 6.0,
                }
                for i in range(1, 13)
            ],
            "top_fixes": [_price_fix()],
        }
        outcomes = [
            CallOutcome(
                archetype="Competitivo",
                round_number=round_number,
                status="ok",
                latency_ms=1,
                attempts=1,
                batch={**batch, "rodada": round_number},
            )
            for round_number in (1, 2)
        ]
        agg = _aggregate(
            outcomes,
            donors,
            coverage_mass=1.0,
            caption="Post educativo do consultório sobre cuidado com implantes.",
        )
        top = agg["top3_geral"][0]
        self.assertEqual(top["objection_id"], "preco_ausente")
        self.assertEqual(top["titulo"], "Falta indicar como consultar as condições de avaliação")
        self.assertIn("Consulte condições de avaliação", top["adjustment_instruction"])
        self.assertNotIn("R$", top["adjustment_instruction"])
        self.assertEqual(
            agg["por_arquetipo"]["Competitivo"]["top3"][0]["titulo"],
            "Falta indicar como consultar as condições de avaliação",
        )


if __name__ == "__main__":
    unittest.main()
