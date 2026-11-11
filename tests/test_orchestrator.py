from __future__ import annotations

import asyncio
import re
import unittest

from api.medoids import select_medoids
from api.model import discover_model_dir, load_model
from api.orchestrator import (
    CallOutcome,
    _aggregate,
    _art_badge_texts,
    _overlap,
    gerar_dicas_tic,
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
                "score": 8.0,
                "objections": [{
                    "objection_id": objection,
                    "severity": 2,
                    "evidence": "A arte não mostra o sinal esperado.",
                }],
                "summary": "Leitura simulada do medoide.",
                "ponto_positivo": "Achei a arte chamativa.",
                "ponto_negativo": "Senti falta de informação.",
            }
        round_number = int(re.search(r"RODADA: (\d+)", request.prompt).group(1))
        top_fixes = [{
            "objection_id": objection,
            "visual_problem": "O rodapé está pequeno e sem contraste.",
            "canva_instruction": "Aumente o texto do rodapé e use uma faixa de cor sólida.",
            "suggested_art_text": "Confira os detalhes",
        }]
        return {
            "arquetipo": archetype,
            "rodada": round_number,
            "top_fixes": top_fixes,
            "draft_caption": (
                "Confira os detalhes.\n[data/horário] · [local]\nLink na bio."
                if archetype == "Espontaneo" and round_number == 1
                else None
            ),
            "personas": [
                {
                    "persona_id": f"P{i:02d}",
                    "score": 8.0,
                    "objections": [{
                        "objection_id": objection,
                        "severity": 2,
                        "evidence": "A arte não mostra o sinal esperado.",
                    }],
                    "summary": "Leitura simulada.",
                    "ponto_positivo": "Achei a arte chamativa.",
                    "ponto_negativo": "Senti falta de informação.",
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
        result = asyncio.run(run_simulation(
            self.model,
            provider,
            image=b"\x89PNG\r\n\x1a\nfake",
            mime="image/png",
            uf="PE",
            seed="test",
        ))
        self.assertEqual(result["status"], "ok")
        self.assertEqual(len(result["chamadas"]), 6)
        self.assertEqual(len({c["arquetipo"] + str(c["rodada"]) for c in result["chamadas"]}), 6)
        self.assertAlmostEqual(result["agregacao"]["nota_final"], 8.0)
        self.assertEqual(result["agregacao"]["m_eff"], 12)
        self.assertEqual(result["expansao"]["n"], 1000)
        self.assertEqual(len(provider.calls), 6)
        destaque = result["agregacao"]["destaques"]
        self.assertIsNotNone(destaque)
        positive = destaque["positivo"]
        negative = destaque["negativo"]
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
            self.assertTrue(item["canva_instruction"])
            self.assertTrue(item["suggested_art_text"])
            self.assertTrue(item["evidencia"]["assinatura"])
        ready = result["agregacao"]["ready_to_use_copy"]
        self.assertIn(ready["art_badge_text"], ready["art_badge_texts"])
        self.assertLessEqual(len(ready["art_badge_texts"]), 2)
        self.assertIn("[data/horário]", ready["post_caption"])
        self.assertEqual(
            set(result["expansao"]["digital_tips"]),
            {"comprou_online", "usou_pix", "exclusivo_celular"},
        )
        cards = result["expansao"]["digital_cards"]
        self.assertEqual(len(cards), 3)
        self.assertTrue(all(card["action_tip"] for card in cards))
        self.assertIn("RODADA: 1", provider.calls[0])
        self.assertTrue(any("RODADA: 2" in p for p in provider.calls))

    def test_art_badge_prefers_action_and_price(self):
        texts = _art_badge_texts([
            {
                "objection_id": "clareza_oferta",
                "suggested_art_text": "[Nome do artista]",
            },
            {
                "objection_id": "preco_ausente",
                "suggested_art_text": "Ingressos a partir de R$ [valor]",
            },
            {
                "objection_id": "cta_ausente",
                "suggested_art_text": "Garanta seu ingresso",
            },
        ])
        self.assertEqual(texts, ["Garanta seu ingresso", "Ingressos a partir de R$ [valor]"])
        self.assertEqual(
            _art_badge_texts([{
                "objection_id": "clareza_oferta",
                "suggested_art_text": "[Nome do artista]",
            }]),
            ["[Nome do artista]"],
        )

    def test_tic_tips_use_thresholds(self):
        tips = gerar_dicas_tic({
            "comprou_online": 0.50,
            "usou_pix": 0.59,
            "exclusivo_celular": 0.25,
        })
        self.assertIn("Mais da metade", tips["comprou_online"])
        self.assertIn("ainda não é hábito", tips["usou_pix"])
        self.assertIn("só usa celular", tips["exclusivo_celular"])
        self.assertIn("Pix já é hábito", gerar_dicas_tic({"usou_pix": 0.60})["usou_pix"])
        self.assertIn("Menos da metade", gerar_dicas_tic({"comprou_online": 0.49})["comprou_online"])

    def test_top3_geral_uses_all_objections(self):
        # A objeção X fica em 4º lugar em todos os arquétipos. O Top-3
        # geral correto é a média de F_o de todas as objeções; portanto
        # X deve aparecer em 3º, mesmo sem estar no Top-3 de nenhum
        # arquétipo individual.
        donors = [
            {"persona_id": f"P{i:02d}", "peso_persona": 1.0 / 12.0}
            for i in range(1, 13)
        ]

        def lote(arquetipo: str, rodada: int, terceira: str) -> dict:
            personas = []
            for i in range(1, 13):
                objections = [{
                    "objection_id": "clareza_oferta",
                    "severity": 2,
                    "evidence": "Teste.",
                }]
                if i <= 11:
                    objections.append({
                        "objection_id": "cta_ausente",
                        "severity": 2,
                        "evidence": "Teste.",
                    })
                if i <= 7:
                    objections.append({
                        "objection_id": terceira,
                        "severity": 2,
                        "evidence": "Teste.",
                    })
                if i >= 7:
                    objections.append({
                        "objection_id": "legibilidade_mobile",
                        "severity": 2,
                        "evidence": "Teste.",
                    })
                personas.append({
                    "persona_id": f"P{i:02d}",
                    "score": 8.0,
                    "objections": objections,
                    "summary": "Teste.",
                    "ponto_positivo": "Ponto positivo de teste.",
                    "ponto_negativo": "Ponto negativo de teste.",
                })
            return {"arquetipo": arquetipo, "rodada": rodada, "personas": personas}

        outcomes = []
        for arquetipo, terceira in (
            ("Metodico", "atendimento"),
            ("Competitivo", "preco_percebido"),
            ("Espontaneo", "hierarquia_visual"),
        ):
            for rodada in (1, 2):
                outcomes.append(CallOutcome(
                    arquetipo=arquetipo,
                    rodada=rodada,
                    status="ok",
                    latencia_ms=1,
                    tentativas=1,
                    lote=lote(arquetipo, rodada, terceira),
                ))

        agg = _aggregate(outcomes, donors, coverage_mass=1.0)
        self.assertEqual(
            [x["objection_id"] for x in agg["top3_geral"]],
            ["clareza_oferta", "cta_ausente", "legibilidade_mobile"],
        )
        self.assertGreater(agg["top3_geral"][2]["frequencia"], 0.49)

    def test_overlap_handles_empty_and_partial_top3(self):
        self.assertEqual(_overlap([], []), 1.0)
        self.assertEqual(_overlap([{"objection_id": "x"}], []), 0.0)
        self.assertEqual(
            _overlap([{"objection_id": "x"}], [{"objection_id": "x"}]),
            1.0,
        )

    def test_gate_5_failure_marks_result_not_publicable(self):
        provider = UnstableProvider()
        result = asyncio.run(run_simulation(
            self.model,
            provider,
            image=b"\x89PNG\r\n\x1a\nfake",
            mime="image/png",
            uf="PE",
            seed="test",
        ))
        self.assertEqual(result["agregacao"]["gate_5"]["status"], "fail")
        self.assertFalse(result["agregacao"]["publicavel"])
        metodico = result["agregacao"]["por_arquetipo"]["Metodico"]
        self.assertFalse(metodico["estabilidade"]["passa"])
        self.assertGreater(metodico["estabilidade"]["delta_nota"], 1.0)

    def test_retry_whole_call(self):
        provider = FakeProvider(fail=True)
        result = asyncio.run(run_simulation(
            self.model,
            provider,
            image=b"\x89PNG\r\n\x1a\nfake",
            mime="image/png",
            uf="PE",
            seed="test",
            timeout=1,
        ))
        self.assertEqual(result["status"], "parcial")
        self.assertEqual(len(provider.calls), 18)  # 6 calls x 3 attempts
        self.assertIsNone(result["agregacao"]["nota_final"])

    def test_select_medoids(self):
        result = select_medoids(self.model, "PE", k=4)
        self.assertEqual(len(result["medoids"]), 4)
        self.assertEqual(len({m["medoid_id"] for m in result["medoids"]}), 4)
        self.assertEqual(len({tuple(m["profile"].values()) for m in result["medoids"]}), 4)
        self.assertEqual(
            [m["medoid_id"] for m in result["medoids"]], ["M01", "M02", "M03", "M04"]
        )

    def test_medoid_audit_and_contamination(self):
        provider = FakeProvider()
        result = asyncio.run(run_simulation(
            self.model,
            provider,
            image=b"\x89PNG\r\n\x1a\nfake",
            mime="image/png",
            uf="PE",
            seed="test",
            audit_medoids=True,
        ))
        self.assertEqual(len(provider.calls), 18)
        self.assertEqual(result["auditoria_medoides"]["status"], "ok")
        self.assertEqual(len(result["auditoria_medoides"]["chamadas"]), 12)
        self.assertFalse(result["contaminacao"]["contaminacao_lote"])
        self.assertAlmostEqual(result["contaminacao"]["delta_media_nota"], 0.0)
        self.assertGreaterEqual(result["contaminacao"]["overlap_top3"], 2 / 3)

    def test_insufficient_lote_does_not_call_llm(self):
        target = next(r for r in self.model.targets if self.model.available_by_pool[r["pool_id"]] < 12)
        provider = FakeProvider()
        result = asyncio.run(run_simulation(
            self.model,
            provider,
            image=b"\x89PNG\r\n\x1a\nfake",
            mime="image/png",
            uf=target["uf_censo"],
            idade=target["idade"],
            renda=target["renda_sm"],
            escolaridade=target["escolaridade_solicitada"],
            sexo=target["sexo"],
            seed="test",
        ))
        self.assertEqual(result["status"], "lote_insuficiente")
        self.assertEqual(provider.calls, [])
        self.assertIsNone(result["agregacao"]["nota_final"])


if __name__ == "__main__":
    unittest.main()
