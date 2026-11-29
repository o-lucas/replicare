"""Provider-agnostic LLM adapters.

The first adapter targets DeepSeek's OpenAI-compatible Chat Completions
endpoint (``deepseek-flash``).  It uses only the standard library so the
MVP can be wired before adding an HTTP client dependency.  The rest of the
application depends on ``VisionProvider``, not on DeepSeek.
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import time
import urllib.request
from dataclasses import dataclass
from typing import Any, Protocol

from .capture import record
from .taxonomy import ARCHETYPE_OBJECTIONS, OBJECTION_MEI_TITLES

DEFAULT_TEMPERATURE = 0.4


@dataclass(frozen=True)
class VisionRequest:
    image: bytes
    mime: str
    prompt: str
    model: str = ""
    detail: str = "original"
    # Text-First Elicitation pede riqueza vocabular sem perder estabilidade.
    # 0.3–0.5 é a faixa do experimento; a média de 2 rodadas contém a variância.
    temperature: float = DEFAULT_TEMPERATURE


class VisionProvider(Protocol):
    async def analyze(self, request: VisionRequest) -> dict[str, Any]:
        """Return the parsed JSON object produced by the vision model."""
        ...


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        # tolerate ```json ... ``` even though the prompt asks for pure JSON
        lines = text.splitlines()
        if len(lines) >= 2:
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    value = json.loads(text)
    if not isinstance(value, dict):
        raise ValueError("A resposta do LLM não é um objeto JSON.")
    return value


class DeepSeekVisionProvider:
    """DeepSeek ``deepseek-flash`` vision adapter (OpenAI-compatible)."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
    ) -> None:
        self.api_key = api_key or os.getenv("LLM_API_KEY") or os.getenv("DEEPSEEK_API_KEY", "")
        self.base_url = (base_url or os.getenv("LLM_BASE_URL", "https://api.deepseek.com")).rstrip("/")
        self.model = model or os.getenv("LLM_MODEL", "deepseek-flash")
        self.timeout = timeout or float(os.getenv("LLM_TIMEOUT", "90"))

    def build_payload(self, request: VisionRequest) -> dict[str, Any]:
        encoded = base64.b64encode(request.image).decode("ascii")
        data_url = f"data:{request.mime};base64,{encoded}"
        return {
            "model": request.model or self.model,
            "temperature": request.temperature,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": request.prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": data_url,
                                "detail": request.detail,
                            },
                        },
                    ],
                }
            ],
        }

    def parse_response(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Return only the JSON content produced by the model.

        The `model` field and the token usage live in the envelope, not in the
        content; they are read by ``response_meta`` so the value is always the
        one the provider actually returned, never the configured one.
        """
        try:
            content = payload["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ValueError("Resposta do LLM sem choices/message/content.") from exc
        if isinstance(content, list):
            # Some compatible endpoints return typed content blocks.
            content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
        return _extract_json(str(content))

    @staticmethod
    def response_meta(payload: dict[str, Any]) -> dict[str, Any]:
        """Envelope metadata: served model, token usage and finish reason."""
        usage = payload.get("usage") or {}
        choices = payload.get("choices") or []
        first = choices[0] if choices and isinstance(choices[0], dict) else {}
        return {
            "modelo_retornado": payload.get("model"),
            "tokens_entrada": usage.get("prompt_tokens"),
            "tokens_saida": usage.get("completion_tokens"),
            "finish_reason": first.get("finish_reason"),
        }

    async def analyze(self, request: VisionRequest) -> dict[str, Any]:
        if not self.api_key:
            raise RuntimeError("LLM_API_KEY/DEEPSEEK_API_KEY não configurada.")
        return await asyncio.to_thread(self._post, request)

    def _post(self, request: VisionRequest) -> dict[str, Any]:
        body = json.dumps(self.build_payload(request)).encode("utf-8")
        http_request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=body,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        started = time.perf_counter()
        try:
            with urllib.request.urlopen(http_request, timeout=self.timeout) as response:
                text = response.read().decode("utf-8")
        except Exception as exc:
            record(
                camada="provider",
                erro=f"{type(exc).__name__}: {exc}",
                latencia_ms=int((time.perf_counter() - started) * 1000),
            )
            raise
        latency = int((time.perf_counter() - started) * 1000)
        try:
            payload = json.loads(text)
            content = self.parse_response(payload)
        except Exception as exc:
            record(camada="provider", resposta_bruta=text, erro=f"{type(exc).__name__}: {exc}", latencia_ms=latency)
            raise
        record(camada="provider", resposta_bruta=text, erro=None, latencia_ms=latency, **self.response_meta(payload))
        return content


class FakeVisionProvider:
    """Deterministic, non-network provider for UI development and tests.

    It does not inspect the image and must never be presented as a real
    evaluation. Enable with ``LLM_PROVIDER=fake``.
    """

    name = "fake"

    async def analyze(self, request: VisionRequest) -> dict[str, Any]:
        return self.build_response(request.prompt)

    @staticmethod
    def _archetype(prompt: str) -> str:
        match = re.search(r"ARQUÉTIPO: (\w+)", prompt)
        return match.group(1) if match else "Metodico"

    @staticmethod
    def _round(prompt: str) -> int:
        match = re.search(r"RODADA: (\d+)", prompt)
        return int(match.group(1)) if match else 1

    @classmethod
    def _objection(cls, archetype: str, index: int) -> dict[str, Any]:
        options = ARCHETYPE_OBJECTIONS[archetype]
        item = options[index % len(options)]
        return {
            "objection_id": item.value,
            "severity": 2 + (index % 2),
            "evidence": "Resposta sintética de demonstração; não é leitura da imagem.",
        }

    @classmethod
    def _fix(cls, archetype: str, index: int) -> dict[str, Any]:
        item = ARCHETYPE_OBJECTIONS[archetype][index % len(ARCHETYPE_OBJECTIONS[archetype])]
        return {
            "objection_id": item.value,
            "axis": ("visual", "offer", "channel")[index % 3],
            "visual_problem": (
                "Na parte de baixo da arte, o ponto "
                f"“{OBJECTION_MEI_TITLES[item].lower()}” aparece pequeno e sem destaque."
            ),
            "adjustment_instruction": (
                f"Ajuste {index + 1}: aumente esse texto, coloque sobre uma faixa de cor sólida "
                "e deixe a informação principal no topo."
            ),
        }

    @classmethod
    def _persona(cls, persona_id: str, archetype: str, index: int, round_number: int) -> dict:
        base = {"Metodico": 7.4, "Competitivo": 6.8, "Espontaneo": 7.9}[archetype]
        score = round(base + 0.1 * ((index + round_number) % 4), 1)
        return {
            "persona_id": persona_id,
            "free_reaction": "Vi a arte rapidamente e entendi a oferta, mas ainda falta uma informação para decidir.",
            "praise": "Achei a composição visual chamativa e fácil de reconhecer.",
            "objections": [cls._objection(archetype, i) for i in range(len(ARCHETYPE_OBJECTIONS[archetype]))],
            "score": score,
        }

    @classmethod
    def build_response(cls, prompt: str) -> dict[str, Any]:
        archetype = cls._archetype(prompt)
        if "MODO: MEDOIDE 1:1" in prompt:
            return cls._persona("P01", archetype, 0, 1)
        round_number = cls._round(prompt)
        fixes = [cls._fix(archetype, i) for i in range(min(3, len(ARCHETYPE_OBJECTIONS[archetype])))]
        return {
            "arquetipo": archetype,
            "rodada": round_number,
            "personas": [cls._persona(f"P{i:02d}", archetype, i, round_number) for i in range(1, 13)],
            "top_fixes": fixes,
        }


def configured_provider_name() -> str:
    """Provider requested by the environment (before factory validation)."""
    return (os.getenv("LLM_PROVIDER") or "deepseek").strip().lower()


def configured_model() -> str | None:
    """Model alias configured for the adapter.

    This is the *requested* model, not the one served: the served model is read
    from the response envelope (``response_meta``) and stored per call.
    """
    value = (os.getenv("LLM_MODEL") or "").strip()
    return value or None


def get_vision_provider(
    provider: str | None = None,
    **kwargs: Any,
) -> VisionProvider:
    """Factory for OpenAI-compatible vision providers.

    DeepSeek is the default. Any other OpenAI-compatible vision endpoint can
    be used by setting LLM_PROVIDER=openai_compatible and LLM_BASE_URL.
    """
    name = (provider or os.getenv("LLM_PROVIDER", "deepseek")).lower()
    if name in {"fake", "mock"}:
        return FakeVisionProvider()
    if name in {"deepseek", "openai_compatible"}:
        return DeepSeekVisionProvider(**kwargs)
    raise ValueError(f"Provedor LLM não suportado: {name}")
