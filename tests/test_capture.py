"""Capture of raw exchanges: two retry layers, no leak into resultado_json."""

from __future__ import annotations

import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from api.capture import capture_into, record
from api.llm import DeepSeekVisionProvider, VisionRequest
from api.storage import Database


class FakeResponse:
    def __init__(self, body: bytes):
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _payload(content: dict) -> bytes:
    return json.dumps(
        {
            "model": "deepseek-flash-2026-11",
            "usage": {"prompt_tokens": 1200, "completion_tokens": 340},
            "choices": [{"message": {"content": json.dumps(content)}, "finish_reason": "stop"}],
        }
    ).encode("utf-8")


class CaptureRecordTest(unittest.TestCase):
    def test_record_is_a_noop_without_a_sink(self):
        record(camada="provider", resposta_bruta="x")

    def test_nested_contexts_are_isolated(self):
        outer: list[dict] = []
        inner: list[dict] = []
        with capture_into(outer):
            record(a=1)
            with capture_into(inner):
                record(a=2)
            record(a=3)
        self.assertEqual([item["a"] for item in outer], [1, 3])
        self.assertEqual([item["a"] for item in inner], [2])

    def test_provider_records_envelope_and_raw_text(self):
        provider = DeepSeekVisionProvider(api_key="k", base_url="http://example.invalid")
        sink: list[dict] = []
        with (
            mock.patch("api.llm.urllib.request.urlopen", return_value=FakeResponse(_payload({"ok": True}))),
            capture_into(sink),
        ):
            content = provider._post(VisionRequest(image=b"x", mime="image/png", prompt="p"))
        self.assertEqual(content, {"ok": True})
        self.assertEqual(len(sink), 1)
        item = sink[0]
        self.assertEqual(item["camada"], "provider")
        self.assertEqual(item["modelo_retornado"], "deepseek-flash-2026-11")
        self.assertEqual(item["tokens_entrada"], 1200)
        self.assertEqual(item["tokens_saida"], 340)
        self.assertEqual(item["finish_reason"], "stop")
        self.assertIn("deepseek-flash-2026-11", item["resposta_bruta"])

    def test_parse_error_keeps_the_raw_answer(self):
        provider = DeepSeekVisionProvider(api_key="k", base_url="http://example.invalid")
        sink: list[dict] = []
        broken = json.dumps(
            {"model": "m", "choices": [{"message": {"content": "não é json"}}]}, ensure_ascii=False
        ).encode()
        with (
            mock.patch("api.llm.urllib.request.urlopen", return_value=FakeResponse(broken)),
            capture_into(sink),
            self.assertRaises(ValueError),
        ):
            provider._post(VisionRequest(image=b"x", mime="image/png", prompt="p"))
        self.assertEqual(len(sink), 1)
        self.assertIsNotNone(sink[0]["erro"])
        self.assertIn("não é json", sink[0]["resposta_bruta"])


class OrchestratorLayerTest(unittest.TestCase):
    def test_failed_attempts_are_recorded_with_the_call_key(self):
        from api.orchestrator import _run_call
        from api.schemas import Archetype

        class Broken:
            async def analyze(self, request):
                raise RuntimeError("falha simulada")

        sink: list[dict] = []
        outcome = asyncio.run(
            _run_call(
                Broken(),
                image=b"x",
                mime="image/png",
                prompt="ARQUÉTIPO: Metodico\nRODADA: 1",
                archetype=Archetype.METODICO,
                round_number=1,
                timeout=5.0,
                semaphore=asyncio.Semaphore(1),
                capture=sink,
            )
        )
        self.assertEqual(outcome.status, "erro")
        camada = [item for item in sink if item["camada"] == "orquestrador"]
        self.assertEqual(len(camada), 3)
        self.assertTrue(all(item["valida_schema"] is False for item in camada))
        self.assertTrue(all(item["erro_schema"] for item in camada))
        self.assertTrue(all(item["chave"]["arquetipo"] == "Metodico" for item in sink))
        self.assertTrue(all(item["chave"]["tipo"] == "producao" for item in sink))


class PersistenceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Database(Path(self.tmp.name) / "db.sqlite3")
        self.db.init()

    def tearDown(self):
        self.tmp.cleanup()

    def test_attempts_are_linked_to_the_call_and_camada(self):
        self.db.create(
            simulation_id="s1",
            uf="PE",
            age=None,
            income_sm=None,
            education=None,
            sex=None,
            seed="seed",
            audit_medoids=False,
            imagem_path="/tmp/x.jpg",
            imagem_sha256="abc",
            imagem_mime="image/jpeg",
            imagem_bytes=10,
            provider="deepseek",
            modelo="deepseek-flash",
            temperatura=0.4,
            engine_version=None,
            n_rodadas=2,
        )
        result = {
            "chamadas": [
                {
                    "arquetipo": "Metodico",
                    "rodada": 1,
                    "status": "ok",
                    "tentativas": 2,
                    "latencia_ms": 900,
                    "modelo_retornado": "deepseek-flash-2026-11",
                    "tokens_entrada": 10,
                    "tokens_saida": 20,
                    "finish_reason": "stop",
                }
            ],
            "agregacao": {"nota_final": 7.5, "entrega": "normal", "gate_5": {"status": "pass"}},
        }
        attempts = [
            {
                "chave": {"tipo": "producao", "arquetipo": "Metodico", "rodada": 1, "medoid_id": None},
                "n_tentativa": 1,
                "camada": "orquestrador",
                "resposta_bruta": None,
                "valida_schema": False,
                "erro_schema": "ValidationError",
                "latencia_ms": 100,
            },
            {
                "chave": {"tipo": "producao", "arquetipo": "Metodico", "rodada": 1, "medoid_id": None},
                "n_tentativa": 2,
                "camada": "provider",
                "resposta_bruta": '{"resposta": "crua"}',
                "valida_schema": True,
                "erro_schema": None,
                "latencia_ms": 800,
            },
        ]
        self.db.complete("s1", result)
        self.db.replace_calls("s1", result, attempts)

        row = self.db.get("s1")
        self.assertEqual(row["entrega"], "normal")
        self.assertEqual(row["nota_final"], 7.5)
        self.assertEqual(row["gate5_status"], "pass")
        self.assertEqual(row["provider"], "deepseek")

        import sqlite3

        connection = sqlite3.connect(self.db.path)
        try:
            calls = connection.execute(
                "SELECT modelo_retornado, tokens_entrada, tokens_saida, finish_reason FROM chamadas_llm"
            ).fetchall()
            tentativas = connection.execute(
                "SELECT n_tentativa, camada, valida_schema, resposta_bruta FROM tentativas_llm ORDER BY n_tentativa"
            ).fetchall()
        finally:
            connection.close()
        self.assertEqual(calls, [("deepseek-flash-2026-11", 10, 20, "stop")])
        self.assertEqual(len(tentativas), 2)
        self.assertEqual(tentativas[1][1], "provider")
        self.assertEqual(tentativas[1][3], '{"resposta": "crua"}')

    def test_raw_answer_never_reaches_the_result_json(self):
        self.db.create(
            simulation_id="s2",
            uf="PE",
            age=None,
            income_sm=None,
            education=None,
            sex=None,
            seed="seed",
            audit_medoids=False,
            imagem_path="/tmp/x.jpg",
            imagem_sha256="abc",
            imagem_mime="image/jpeg",
            imagem_bytes=10,
        )
        result = {"chamadas": [], "agregacao": {}}
        attempts = [
            {
                "chave": {"tipo": "producao", "arquetipo": "Metodico", "rodada": 1, "medoid_id": None},
                "n_tentativa": 1,
                "camada": "provider",
                "resposta_bruta": "SEGREDO DO CLIENTE",
            }
        ]
        self.db.complete("s2", result)
        self.db.replace_calls("s2", result, attempts)
        self.assertNotIn("SEGREDO DO CLIENTE", json.dumps(self.db.get("s2")["resultado"], ensure_ascii=False))


if __name__ == "__main__":
    unittest.main()
