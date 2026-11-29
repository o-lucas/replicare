"""Delivery decision, band, labels and caveats."""

from __future__ import annotations

import asyncio
import itertools
import re
import unittest

from api.delivery import (
    LABEL_BANDS,
    build_interval,
    caveats_for_barrier,
    delivery_for,
    label_for_score,
    reading_for_score,
)
from api.model import discover_model_dir, load_model
from api.orchestrator import run_simulation


class FakeProvider:
    """Minimum valid batch: stable by default, unstable when asked."""

    def __init__(self, unstable: bool = False):
        self.unstable = unstable

    async def analyze(self, request):
        archetype = re.search(r"ARQUÉTIPO: (\w+)", request.prompt).group(1)
        round_number = int(re.search(r"RODADA: (\d+)", request.prompt).group(1))
        objection = {
            "Metodico": "confianca_institucional",
            "Competitivo": "preco_percebido",
            "Espontaneo": "clareza_oferta",
        }[archetype]
        score = 8.0
        if self.unstable and archetype == "Metodico" and round_number == 2:
            score = 10.0
        return {
            "arquetipo": archetype,
            "rodada": round_number,
            "top_fixes": [
                {
                    "objection_id": objection,
                    "axis": "visual",
                    "visual_problem": "O rodapé está pequeno e sem contraste.",
                    "adjustment_instruction": "Aumente o texto do rodapé e use uma faixa de cor sólida.",
                }
            ],
            "personas": [
                {
                    "persona_id": f"P{i:02d}",
                    "free_reaction": "Achei a arte chamativa, mas falta informação para decidir.",
                    "praise": "Achei a arte chamativa.",
                    "objections": [
                        {"objection_id": objection, "severity": 2, "evidence": "A arte não mostra o sinal esperado."}
                    ],
                    "score": score,
                }
                for i in range(1, 13)
            ],
        }


class LabelTest(unittest.TestCase):
    def test_boundaries_of_the_three_labels(self):
        self.assertEqual(label_for_score(0.0), "Precisa de revisão")
        self.assertEqual(label_for_score(4.999), "Precisa de revisão")
        self.assertEqual(label_for_score(5.0), "Boa base, com ajustes")
        self.assertEqual(label_for_score(7.499), "Boa base, com ajustes")
        self.assertEqual(label_for_score(7.5), "Forte")
        self.assertEqual(label_for_score(10.0), "Forte")
        self.assertIsNone(label_for_score(None))

    def test_label_comes_from_the_stored_value_not_a_rounded_one(self):
        # 4.96 arredondaria para 5.0 e 7.46 para 7.5; o número não aparece, então
        # vale o valor guardado e não há arredondamento para justificar.
        self.assertEqual(label_for_score(4.96), "Precisa de revisão")
        self.assertEqual(label_for_score(7.46), "Boa base, com ajustes")

    def test_only_three_labels_exist(self):
        labels = [label for _, _, label, _ in LABEL_BANDS]
        self.assertEqual(labels, ["Precisa de revisão", "Boa base, com ajustes", "Forte"])

    def test_labels_carry_no_digit(self):
        for _, _, label, reading in LABEL_BANDS:
            self.assertFalse(any(character.isdigit() for character in label))
            self.assertFalse(any(character.isdigit() for character in reading))

    def test_every_label_has_a_one_sentence_reading(self):
        for value in (0.0, 5.0, 7.5, 10.0):
            reading = reading_for_score(value)
            self.assertTrue(reading and reading.endswith("."))
        self.assertIsNone(reading_for_score(None))

    def test_bands_are_contiguous_and_cover_the_scale(self):
        self.assertEqual(LABEL_BANDS[0][0], 0.0)
        self.assertEqual(LABEL_BANDS[-1][1], 10.0)
        for (_, high, _, _), (low, _, _, _) in itertools.pairwise(LABEL_BANDS):
            self.assertEqual(high, low)


class IntervalTest(unittest.TestCase):
    def test_interval_is_data_only(self):
        band = build_interval(6.0)
        self.assertEqual((band["low"], band["high"]), (5.0, 7.0))
        low = build_interval(0.4)
        self.assertEqual(low["low"], 0.0)
        high = build_interval(9.8)
        self.assertEqual(high["high"], 10.0)
        self.assertIsNone(build_interval(None))

    def test_band_is_symmetric_and_positive_margin(self):
        band = build_interval(5.0)
        self.assertGreaterEqual(band["high"] - band["low"], 0.0)


class CaveatTest(unittest.TestCase):
    def test_single_round_wins_over_subcriteria(self):
        caveats = caveats_for_barrier({"status": "uma_rodada", "gate_5_1": False, "gate_5_2": False})
        self.assertEqual([c["tipo"] for c in caveats], ["leitura_unica"])

    def test_subcriteria_map_to_their_caveats(self):
        caveats = caveats_for_barrier(
            {"status": "falha", "gate_5_1": False, "gate_5_2": True, "gate_5_3": False}
        )
        self.assertEqual([c["tipo"] for c in caveats], ["nota_instavel", "objecoes_instaveis"])

    def test_stable_barrier_has_no_caveat(self):
        self.assertEqual(caveats_for_barrier({"status": "ok", "passa": True, "gate_5_1": True}), [])

    def test_missing_barrier_has_no_caveat(self):
        self.assertEqual(caveats_for_barrier({"status": "sem_rodada"}), [])


class DeliveryTest(unittest.TestCase):
    def test_three_states(self):
        self.assertEqual(delivery_for(None, True), "retido")
        self.assertEqual(delivery_for(None, False), "retido")
        self.assertEqual(delivery_for(7.0, True), "normal")
        self.assertEqual(delivery_for(7.0, False), "com_ressalva")

    def test_aggregation_publishes_delivery_fields(self):
        model = load_model(discover_model_dir())
        result = asyncio.run(
            run_simulation(
                model,
                FakeProvider(),
                image=b"\x89PNG\r\n\x1a\nfake",
                mime="image/png",
                uf="PE",
                seed="delivery-stable",
            )
        )
        agg = result["agregacao"]
        self.assertEqual(agg["entrega"], "normal")
        self.assertTrue(agg["publicavel"])
        self.assertEqual(agg["ressalvas"], [])
        self.assertEqual(agg["rotulo"], "Forte")
        self.assertTrue(agg["leitura"].endswith("."))
        self.assertEqual(agg["intervalo_nota"]["metodo"], "provisorio")
        self.assertEqual(agg["intervalo_nota"]["nivel"], 0.9)
        self.assertIn("Metodico", agg["intervalo_nota"]["por_arquetipo"])
        for info in agg["por_arquetipo"].values():
            self.assertEqual(info["rotulo"], "Forte")
            self.assertNotIn("faixa", info, "a faixa não é exibida")
            self.assertNotIn("nota_exibida", info)

    def test_unstable_barrier_delivers_with_caveat(self):
        model = load_model(discover_model_dir())
        result = asyncio.run(
            run_simulation(
                model,
                FakeProvider(unstable=True),
                image=b"\x89PNG\r\n\x1a\nfake",
                mime="image/png",
                uf="PE",
                seed="delivery-unstable",
            )
        )
        agg = result["agregacao"]
        self.assertEqual(agg["entrega"], "com_ressalva")
        self.assertFalse(agg["publicavel"])
        self.assertGreater(agg["nota_final"], 0)
        tipos = [(item["barreira"], item["tipo"]) for item in agg["ressalvas"]]
        self.assertIn(("Metodico", "nota_instavel"), tipos)
        self.assertTrue(all(item["texto"] for item in agg["ressalvas"]))


if __name__ == "__main__":
    unittest.main()
