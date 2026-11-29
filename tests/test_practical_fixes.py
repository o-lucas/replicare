from __future__ import annotations

import unittest

from pydantic import ValidationError

from api.orchestrator import CallOutcome, _aggregate, _sanitize_ecommerce_fix
from api.schemas import LLMBatch, PracticalFix
from api.taxonomy import ObjectionId


def _persona(index: int) -> dict:
    return {
        "persona_id": f"P{index:02d}",
        "free_reaction": "Reação de teste suficientemente longa para o contrato.",
        "praise": "Ponto forte de teste.",
        "objections": [
            {
                "objection_id": "prova_social",
                "severity": 3,
                "evidence": "Não há sinal de demanda ou autoridade na arte.",
            }
        ],
        "score": 4.5,
    }


def _batch_with_fixes(fixes: list[dict]) -> dict:
    return {
        "arquetipo": "Metodico",
        "rodada": 1,
        "personas": [_persona(i) for i in range(1, 13)],
        "top_fixes": fixes,
    }


class PracticalFixContractTest(unittest.TestCase):
    def test_rejects_ecommerce_only_phrases(self):
        for phrase in (
            "Inclua uma caixa de comentários no rodapé.",
            "Adicione depoimentos de clientes com foto.",
            "Coloque CNPJ no rodapé.",
            "Inclua nota de avaliação tipo estrelas.",
        ):
            with self.subTest(phrase=phrase), self.assertRaises(ValidationError):
                PracticalFix.model_validate(
                    {
                        "objection_id": "prova_social",
                        "axis": "visual",
                        "visual_problem": "A arte não mostra autoridade visual.",
                        "adjustment_instruction": phrase,
                    }
                )

    def test_requires_one_fix_per_axis(self):
        fix = {
            "objection_id": "prova_social",
            "axis": "visual",
            "visual_problem": "A arte não mostra autoridade visual.",
            "adjustment_instruction": "Adicione um selo de edição limitada.",
        }
        with self.assertRaises(ValidationError):
            LLMBatch.model_validate(_batch_with_fixes([fix, {**fix, "objection_id": "garantia"}]))

    def test_sanitizer_replaces_ecommerce_cliche_with_demand_signal(self):
        sanitized = _sanitize_ecommerce_fix(
            {
                "objection_id": "prova_social",
                "axis": "visual",
                "visual_problem": "Falta uma caixa de comentários na arte.",
                "adjustment_instruction": "Inclua depoimentos de clientes e estrelas.",
            }
        )
        self.assertIn("Últimos ingressos", sanitized["adjustment_instruction"])
        self.assertNotIn("caixa de comentários", sanitized["adjustment_instruction"])
        self.assertNotIn("depoimentos", sanitized["adjustment_instruction"])


class AggregatorRegressionTest(unittest.TestCase):
    def test_zzdinizz_social_proof_fix_does_not_use_web_ecommerce_template(self):
        donors = [
            {
                "persona_id": f"P{i:02d}",
                "peso_persona": 1.0 / 12.0,
                "sexo": "F",
                "idade": 21,
                "renda_sm": "1_3",
                "regiao_tic": "SE",
            }
            for i in range(1, 13)
        ]
        bad_fix = {
            "objection_id": "prova_social",
            "axis": "visual",
            "visual_problem": "Falta uma caixa de comentários de clientes na arte.",
            "adjustment_instruction": "Inclua depoimentos de clientes e nota de avaliação tipo estrelas.",
        }
        lote = {
            "arquetipo": "Metodico",
            "rodada": 1,
            "personas": [_persona(i) for i in range(1, 13)],
            "top_fixes": [bad_fix],
        }
        outcomes = [
            CallOutcome(
                archetype="Metodico",
                round_number=round_number,
                status="ok",
                latency_ms=1,
                attempts=1,
                batch={**lote, "rodada": round_number},
            )
            for round_number in (1, 2)
        ]
        result = _aggregate(
            outcomes,
            donors,
            1.0,
            uf="RJ",
            filters={"idade": "18-29", "renda": None},
            caption="Chama e compra o ingresso no Sympla: https://sympla.com.br/evento",
        )
        top = next(item for item in result["top3_geral"] if item["objection_id"] == "prova_social")
        text = f"{top['visual_problem']} {top['adjustment_instruction']}".casefold()
        for forbidden in ("caixa de comentários", "depoimentos de clientes", "estrelas"):
            self.assertNotIn(forbidden, text)
        self.assertIn("últimos ingressos", text)
        self.assertEqual(top["axis"], "channel")
        self.assertEqual(ObjectionId.PROVA_SOCIAL.value, top["objection_id"])


if __name__ == "__main__":
    unittest.main()
