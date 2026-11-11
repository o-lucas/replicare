from __future__ import annotations

import asyncio
import base64
import json
import unittest

from unittest.mock import patch

from api.llm import (
    DeepSeekVisionProvider,
    FakeVisionProvider,
    VisionRequest,
    _extract_json,
    get_vision_provider,
)


class DeepSeekPayloadTest(unittest.TestCase):
    def setUp(self):
        self.provider = DeepSeekVisionProvider(api_key="test-key")
        self.request = VisionRequest(
            image=b"\x89PNG\r\n\x1a\nfake",
            mime="image/png",
            prompt="Descreva a imagem.",
        )

    def test_payload_uses_data_url(self):
        payload = self.provider.build_payload(self.request)
        self.assertEqual(payload["model"], "deepseek-flash")
        content = payload["messages"][0]["content"]
        self.assertEqual(content[0]["type"], "text")
        self.assertEqual(content[1]["type"], "image_url")
        data_url = content[1]["image_url"]["url"]
        self.assertTrue(data_url.startswith("data:image/png;base64,"))
        expected = base64.b64encode(self.request.image).decode("ascii")
        self.assertTrue(data_url.endswith(expected))

    def test_parse_response(self):
        payload = {"choices": [{"message": {"content": '{"score": 8}'}}]}
        self.assertEqual(self.provider.parse_response(payload), {"score": 8})

    def test_extract_json_from_code_fence(self):
        self.assertEqual(_extract_json('```json\n{"ok": true}\n```'), {"ok": True})

    def test_parse_rejects_non_object(self):
        with self.assertRaises(ValueError):
            self.provider.parse_response(
                {"choices": [{"message": {"content": "[1, 2]"}}]}
            )

    def test_provider_factory_reads_env(self):
        with patch.dict("os.environ", {
            "LLM_PROVIDER": "deepseek",
            "LLM_BASE_URL": "https://example.test/v1",
            "LLM_MODEL": "model-x",
            "LLM_API_KEY": "key-x",
        }, clear=False):
            provider = get_vision_provider()
        self.assertEqual(provider.base_url, "https://example.test/v1")
        self.assertEqual(provider.model, "model-x")
        self.assertEqual(provider.api_key, "key-x")

    def test_fake_provider_batch_and_medoid(self):
        provider = FakeVisionProvider()
        batch = asyncio.run(provider.analyze(VisionRequest(
            image=b"fake", mime="image/png",
            prompt="ARQUÉTIPO: Competitivo\nRODADA: 2",
        )))
        self.assertEqual(batch["arquetipo"], "Competitivo")
        self.assertEqual(batch["rodada"], 2)
        self.assertEqual(len(batch["personas"]), 12)
        self.assertEqual(batch["personas"][0]["persona_id"], "P01")
        self.assertLessEqual(len(batch["top_fixes"]), 4)
        self.assertIsNone(batch["draft_caption"])
        espontaneo = asyncio.run(provider.analyze(VisionRequest(
            image=b"fake", mime="image/png",
            prompt="ARQUÉTIPO: Espontaneo\nRODADA: 1",
        )))
        self.assertTrue(espontaneo["draft_caption"])
        self.assertIn("[data/horário]", espontaneo["draft_caption"])
        single = asyncio.run(provider.analyze(VisionRequest(
            image=b"fake", mime="image/png",
            prompt="MODO: MEDOIDE 1:1\nARQUÉTIPO: Espontaneo",
        )))
        self.assertEqual(single["persona_id"], "P01")

    def test_factory_fake(self):
        with patch.dict("os.environ", {"LLM_PROVIDER": "fake"}, clear=False):
            self.assertIsInstance(get_vision_provider(), FakeVisionProvider)

    def test_missing_api_key(self):
        with patch.dict("os.environ", {"LLM_API_KEY": "", "DEEPSEEK_API_KEY": ""}, clear=False):
            provider = DeepSeekVisionProvider(api_key="")
            with self.assertRaises(RuntimeError):
                import asyncio
                asyncio.run(provider.analyze(self.request))


if __name__ == "__main__":
    unittest.main()
