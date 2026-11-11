from __future__ import annotations

import asyncio
import re
import unittest

from api.medoids import select_medoids
from api.model import discover_model_dir, load_model
from api.orchestrator import (
    CallOutcome,
    _aggregate,
    _overlap,
    generate_tic_tips,
    run_simulation,
)


class FakeProvider:
    def __init__(self, fail: bool = False):
        self.fail = fail
        self.calls: list[str] = []

    async def analyze(self, request):
        self.calls.append(request.prompt)
        if self.fail:
            raise RuntimeError("falha simulada")
        archetype = re.search(r"ARQUÉTIPO: (\w+)", request.prompt).group(1)
        objection = {
            "Metodico": "confianca_institucional",
            "Competitivo": "preco_percebido",
            "Espontaneo": "clareza_oferta",
        }[archetype]
        if "MODO: MEDOIDE 1:1" in request.prompt:
            return {
                "persona_id": "P01",
                "free_reaction": "Achei a arte chamativa, mas falta informação para decidir.",
                "praise": "Achei a arte chamativa.",
                "objections": [
                    {
                        "objection_id": objection,
                        "severity": 2,
                        "evidence": "A arte não mostra o sinal esperado.",
                    }
                ],
                "score": 8.0,
            }
        round_number = int(re.search(r"RODADA: (\d+)", request.prompt).group(1))
        top_fixes = [
            {
                "objection_id": objection,
                "axis": "visual",
                "visual_problem": "O rodapé está pequeno e sem contraste.",
                "adjustment_instruction": "Aumente o texto do rodapé e use uma faixa de cor sólida.",
            }
        ]
        return {
            "arquetipo": archetype,
            "rodada": round_number,
            "top_fixes": top_fixes,
            "personas": [
                {
                    "persona_id": f"P{i:02d}",
                    "free_reaction": "Achei a arte chamativa, mas falta informação para decidir.",
                    "praise": "Achei a arte chamativa.",
                    "objections": [
                        {
                            "objection_id": objection,
                            "severity": 2,
                            "evidence": "A arte não mostra o sinal esperado.",
                        }
                    ],
                    "score": 8.0,
                }
                for i in range(1, 13)
            ],
        }


class UnstableProvider(FakeProvider):
    async def analyze(self, request):
        raw = await super().analyze(request)
        if "ARQUÉTIPO: Metodico" in request.prompt and "RODADA: 2" in request.prompt:
            for persona in raw["personas"]:
                persona["score"] = 10.0
        return raw


class OrchestratorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = load_model(discover_model_dir())

    def test_six_calls_and_final_score(self):
        provider = FakeProvider()
        result = asyncio.run(
            run_simulation(
                self.model,
                provider,
                image=b"\x89PNG\r\n\x1a\nfake",
                mime="image/png",
                uf="PE",
                seed="test",
            )
        )
        self.assertEqual(result["status"], "ok")
        self.assertEqual(len(result["chamadas"]), 6)
        self.assertEqual(len({c["arquetipo"] + str(c["rodada"]) for c in result["chamadas"]}), 6)
        self.assertAlmostEqual(result["agregacao"]["nota_final"], 8.0)
        self.assertEqual(result["agregacao"]["m_eff"], 12)
        self.assertEqual(result["expansao"]["n"], 1000)
        self.assertEqual(len(provider.calls), 6)
        highlight = result["agregacao"]["destaques"]
        self.assertIsNotNone(highlight)
        positive = highlight["positivo"]
        negative = highlight["negativo"]
        self.assertTrue(positive["ponto_positivo"])
        self.assertTrue(negative["ponto_negativo"])
        self.assertNotEqual(positive["persona_id"], negative["persona_id"])
        self.assertIsNotNone(positive["idade"])
        self.assertIn(positive["sexo"], {"M", "F"})
        for item in result["agregacao"]["top3_geral"]:
            self.assertIsNotNone(item["evidencia"])
            self.assertTrue(item["evidencia"]["texto"])
        positives = result["agregacao"]["positivos"]
        self.assertEqual(set(positives), {"Metodico", "Competitivo", "Espontaneo"})
        for item in positives.values():
            self.assertTrue(item["texto"])
            self.assertIsNotNone(item["idade"])
        used_ids = {positive["persona_id"], negative["persona_id"]}
        used_ids.update(item["persona_id"] for item in positives.values() if item)
        self.assertEqual(len(used_ids), 5)
        for item in [positive, negative, *positives.values()]:
            self.assertTrue(item["assinatura"].startswith(("Mulher, ", "Homem, ")))
            self.assertIn(" · Renda ", item["assinatura"])
        for item in result["agregacao"]["top3_geral"]:
            self.assertTrue(item["titulo"])
            self.assertTrue(item["visual_problem"])
            self.assertTrue(item["adjustment_instruction"])
            self.assertTrue(item["evidencia"]["assinatura"])
        self.assertEqual(
            set(result["expansao"]["digital_tips"]),
            {"comprou_online", "usou_pix", "exclusivo_celular"},
        )
        cards = result["expansao"]["digital_cards"]
        self.assertEqual(len(cards), 3)
        self.assertTrue(all(card["action_tip"] for card in cards))
        self.assertIn("RODADA: 1", provider.calls[0])
        self.assertTrue(any("RODADA: 2" in p for p in provider.calls))

    def test_tic_tips_use_thresholds(self):
        tips = generate_tic_tips(
            {
                "comprou_online": 0.50,
                "usou_pix": 0.59,
                "exclusivo_celular": 0.25,
            }
        )
        self.assertIn("Mais da metade", tips["comprou_online"])
        self.assertIn("ainda não é hábito", tips["usou_pix"])
        self.assertIn("só usa celular", tips["exclusivo_celular"])
        self.assertIn("Pix já é hábito", generate_tic_tips({"usou_pix": 0.60})["usou_pix"])
        self.assertIn("Menos da metade", generate_tic_tips({"comprou_online": 0.49})["comprou_online"])

    def test_top_three_overall_uses_all_objections(self):
        # A objeção X fica em 4º lugar em todos os arquétipos. O Top-3
        # geral correto é a média de F_o de todas as objeções; portanto
        # X deve aparecer em 3º, mesmo sem estar no Top-3 de nenhum
        # arquétipo individual.
        donors = [{"persona_id": f"P{i:02d}", "peso_persona": 1.0 / 12.0} for i in range(1, 13)]

        def _batch(archetype: str, round_number: int, third_objection: str) -> dict:
            personas = []
            for i in range(1, 13):
                objections = [
                    {
                        "objection_id": "clareza_oferta",
                        "severity": 2,
                        "evidence": "Teste.",
                    }
                ]
                if i <= 11:
                    objections.append(
                        {
                            "objection_id": "cta_ausente",
                            "severity": 2,
                            "evidence": "Teste.",
                        }
                    )
                if i <= 7:
                    objections.append(
                        {
                            "objection_id": third_objection,
                            "severity": 2,
                            "evidence": "Teste.",
                        }
                    )
                if i >= 7:
                    objections.append(
                        {
                            "objection_id": "legibilidade_mobile",
                            "severity": 2,
                            "evidence": "Teste.",
                        }
                    )
                personas.append(
                    {
                        "persona_id": f"P{i:02d}",
                        "free_reaction": "Reação de teste com informações suficientes para decidir.",
                        "praise": "Ponto positivo de teste.",
                        "objections": objections,
                        "score": 8.0,
                    }
                )
            return {"arquetipo": archetype, "rodada": round_number, "personas": personas}

        outcomes = []
        for archetype, third_objection in (
            ("Metodico", "atendimento"),
            ("Competitivo", "preco_percebido"),
            ("Espontaneo", "hierarquia_visual"),
        ):
            for round_number in (1, 2):
                outcomes.append(
                    CallOutcome(
                        archetype=archetype,
                        round_number=round_number,
                        status="ok",
                        latency_ms=1,
                        attempts=1,
                        batch=_batch(archetype, round_number, third_objection),
                    )
                )

        agg = _aggregate(outcomes, donors, coverage_mass=1.0)
        self.assertEqual(
            [x["objection_id"] for x in agg["top3_geral"]],
            ["clareza_oferta", "legibilidade_mobile", "cta_ausente"],
        )
        self.assertEqual([x["axis"] for x in agg["top3_geral"]], ["offer", "visual", "channel"])
        channel = agg["top3_geral"][2]
        self.assertEqual(channel["family"], "channel_identity")
        self.assertEqual(set(channel["merged_from"]), {"atendimento", "cta_ausente"})
        self.assertIn("única faixa", channel["adjustment_instruction"])
        self.assertGreater(channel["frequencia"], 0.49)

    def test_channel_identity_family_is_merged_into_one_step(self):
        donors = [{"persona_id": f"P{i:02d}", "peso_persona": 1.0 / 12.0} for i in range(1, 13)]
        objections_by_archetype = {
            "Metodico": ("confianca_institucional", "identidade_legal", "atendimento"),
            "Competitivo": ("preco_ausente",),
            "Espontaneo": ("cta_ausente", "legibilidade_mobile"),
        }

        def _batch(archetype: str, objection_ids: tuple[str, ...]) -> dict:
            return {
                "arquetipo": archetype,
                "rodada": 1,
                "personas": [
                    {
                        "persona_id": f"P{i:02d}",
                        "free_reaction": "Reação de teste com informações suficientes para decidir.",
                        "praise": "Ponto positivo de teste.",
                        "objections": [
                            {"objection_id": objection_id, "severity": 2, "evidence": "Teste."}
                            for objection_id in objection_ids
                        ],
                        "score": 8.0,
                    }
                    for i in range(1, 13)
                ],
            }

        outcomes = [
            CallOutcome(
                archetype=archetype,
                round_number=1,
                status="ok",
                latency_ms=1,
                attempts=1,
                batch=_batch(archetype, objection_ids),
            )
            for archetype, objection_ids in objections_by_archetype.items()
        ]
        agg = _aggregate(
            outcomes,
            donors,
            coverage_mass=1.0,
            caption="Reserve pelo WhatsApp (11) 99999-0000 ou no Sympla.",
        )
        top = agg["top3_geral"]
        self.assertEqual([x["axis"] for x in top], ["offer", "visual", "channel"])
        self.assertEqual(len(top), 3)
        channel = top[2]
        self.assertEqual(channel["family"], "channel_identity")
        self.assertEqual(
            set(channel["merged_from"]),
            {"atendimento", "cta_ausente", "identidade_legal"},
        )
        self.assertIn("única faixa", channel["adjustment_instruction"])
        self.assertIn("não repita outro botão", channel["adjustment_instruction"])
        self.assertNotIn("CNPJ", channel["adjustment_instruction"])

    def test_overlap_handles_empty_and_partial_top_three(self):
        self.assertEqual(_overlap([], []), 1.0)
        self.assertEqual(_overlap([{"objection_id": "x"}], []), 0.0)
        self.assertEqual(
            _overlap([{"objection_id": "x"}], [{"objection_id": "x"}]),
            1.0,
        )

    def test_gate_5_failure_marks_result_not_publicable(self):
        provider = UnstableProvider()
        result = asyncio.run(
            run_simulation(
                self.model,
                provider,
                image=b"\x89PNG\r\n\x1a\nfake",
                mime="image/png",
                uf="PE",
                seed="test",
            )
        )
        self.assertEqual(result["agregacao"]["gate_5"]["status"], "fail")
        self.assertFalse(result["agregacao"]["publicavel"])
        metodico = result["agregacao"]["por_arquetipo"]["Metodico"]
        self.assertFalse(metodico["estabilidade"]["passa"])
        self.assertGreater(metodico["estabilidade"]["delta_nota"], 1.0)

    def test_retry_whole_call(self):
        provider = FakeProvider(fail=True)
        result = asyncio.run(
            run_simulation(
                self.model,
                provider,
                image=b"\x89PNG\r\n\x1a\nfake",
                mime="image/png",
                uf="PE",
                seed="test",
                timeout=1,
            )
        )
        self.assertEqual(result["status"], "parcial")
        self.assertEqual(len(provider.calls), 18)  # 6 calls x 3 attempts
        self.assertIsNone(result["agregacao"]["nota_final"])

    def test_select_medoids(self):
        result = select_medoids(self.model, "PE", k=4)
        self.assertEqual(len(result["medoids"]), 4)
        self.assertEqual(len({m["medoid_id"] for m in result["medoids"]}), 4)
        self.assertEqual(len({tuple(m["profile"].values()) for m in result["medoids"]}), 4)
        self.assertEqual([m["medoid_id"] for m in result["medoids"]], ["M01", "M02", "M03", "M04"])

    def test_medoid_audit_and_contamination(self):
        provider = FakeProvider()
        result = asyncio.run(
            run_simulation(
                self.model,
                provider,
                image=b"\x89PNG\r\n\x1a\nfake",
                mime="image/png",
                uf="PE",
                seed="test",
                audit_medoids=True,
            )
        )
        self.assertEqual(len(provider.calls), 18)
        self.assertEqual(result["auditoria_medoides"]["status"], "ok")
        self.assertEqual(len(result["auditoria_medoides"]["chamadas"]), 12)
        self.assertFalse(result["contaminacao"]["contaminacao_lote"])
        self.assertAlmostEqual(result["contaminacao"]["delta_media_nota"], 0.0)
        self.assertGreaterEqual(result["contaminacao"]["overlap_top3"], 2 / 3)

    def test_insufficient_batch_does_not_call_llm(self):
        target = next(r for r in self.model.targets if self.model.available_by_pool[r["pool_id"]] < 12)
        provider = FakeProvider()
        result = asyncio.run(
            run_simulation(
                self.model,
                provider,
                image=b"\x89PNG\r\n\x1a\nfake",
                mime="image/png",
                uf=target["uf_censo"],
                age=target["idade"],
                income=target["renda_sm"],
                education=target["escolaridade_solicitada"],
                sex=target["sexo"],
                seed="test",
            )
        )
        self.assertEqual(result["status"], "lote_insuficiente")
        self.assertEqual(provider.calls, [])
        self.assertIsNone(result["agregacao"]["nota_final"])


if __name__ == "__main__":
    unittest.main()
