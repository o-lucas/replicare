from __future__ import annotations

import asyncio
import base64
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from starlette.requests import Request
from starlette.responses import PlainTextResponse

from api.auth import require_basic_auth


def _request(path: str = "/simulate", authorization: str | None = None) -> Request:
    headers = [] if authorization is None else [(b"authorization", authorization.encode())]
    scope = {
        "type": "http",
        "method": "GET",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "headers": headers,
        "scheme": "https",
        "server": ("testserver", 443),
        "client": ("127.0.0.1", 1234),
    }
    return Request(scope)


def _basic(user: str, password: str) -> str:
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    return f"Basic {token}"


async def _ok(request: Request) -> PlainTextResponse:
    return PlainTextResponse("ok")


class BasicAuthMiddlewareTest(unittest.TestCase):
    def _call(self, request: Request):
        return asyncio.run(require_basic_auth(request, _ok))

    def test_missing_credentials_are_rejected(self):
        response = self._call(_request())
        self.assertEqual(response.status_code, 401)
        self.assertIn("Basic", response.headers["www-authenticate"])
        self.assertEqual(response.headers["cache-control"], "no-store")

    def test_wrong_credentials_are_rejected(self):
        response = self._call(_request(authorization=_basic("demouser", "errada")))
        self.assertEqual(response.status_code, 401)

    def test_static_credentials_are_accepted(self):
        response = self._call(_request(authorization=_basic("demouser", "hackbrasil")))
        self.assertEqual(response.status_code, 200)

    def test_scheme_is_case_insensitive(self):
        token = base64.b64encode(b"demouser:hackbrasil").decode()
        response = self._call(_request(authorization=f"bAsIc {token}"))
        self.assertEqual(response.status_code, 200)

    def test_health_is_public(self):
        self.assertEqual(self._call(_request(path="/health")).status_code, 200)
        self.assertEqual(self._call(_request(path="/health/")).status_code, 200)

    def test_landing_and_its_assets_are_public(self):
        paths = (
            "/",
            "/styles.css",
            "/piloto-camarao.jpg",
            "/favicon.svg",
            "/favicon-32.png",
            "/apple-touch-icon.png",
        )
        for path in paths:
            with self.subTest(path=path):
                self.assertEqual(self._call(_request(path=path)).status_code, 200)

    def test_application_pages_are_gated(self):
        for path in ("/simulate", "/app.js", "/api/v1/simulacoes", "/api/v1/segmentos/previa"):
            with self.subTest(path=path):
                self.assertEqual(self._call(_request(path=path)).status_code, 401)

    def test_report_share_links_are_public(self):
        paths = ("/relatorio/abc", "/report.js", "/api/v1/simulacoes/abc", "/api/v1/simulacoes/abc/imagem")
        for path in paths:
            with self.subTest(path=path):
                self.assertEqual(self._call(_request(path=path)).status_code, 200)

    def test_malformed_header_is_rejected(self):
        headers = (
            "Basic !!!",
            "Basic " + base64.b64encode(b"sem-separador").decode(),
            "Bearer token",
        )
        for header in headers:
            with self.subTest(header=header):
                self.assertEqual(self._call(_request(authorization=header)).status_code, 401)

    def test_gate_can_be_disabled(self):
        disabled = SimpleNamespace(auth_enabled=False, auth_user="x", auth_password="y")
        with patch("api.auth.settings", disabled):
            self.assertEqual(self._call(_request()).status_code, 200)

    def test_credentials_come_from_settings(self):
        custom = SimpleNamespace(auth_enabled=True, auth_user="outro", auth_password="senha")
        with patch("api.auth.settings", custom):
            self.assertEqual(self._call(_request(authorization=_basic("outro", "senha"))).status_code, 200)
            self.assertEqual(self._call(_request(authorization=_basic("demouser", "hackbrasil"))).status_code, 401)

    def test_empty_configured_credentials_block_access(self):
        empty = SimpleNamespace(auth_enabled=True, auth_user="", auth_password="")
        with patch("api.auth.settings", empty):
            self.assertEqual(self._call(_request(authorization=_basic("", ""))).status_code, 401)
            self.assertEqual(self._call(_request(path="/health")).status_code, 200)


class ApplicationGateTest(unittest.TestCase):
    def _get(self, path: str, authorization: str | None = None) -> tuple[int, bytes]:
        from api.main import app

        headers = [] if authorization is None else [(b"authorization", authorization.encode())]
        result = {"status": 0, "body": b""}
        request_sent = False

        async def receive():
            nonlocal request_sent
            if not request_sent:
                request_sent = True
                return {"type": "http.request", "body": b"", "more_body": False}
            await asyncio.Event().wait()

        async def send(message):
            if message["type"] == "http.response.start":
                result["status"] = message["status"]
            elif message["type"] == "http.response.body":
                result["body"] += message.get("body", b"")

        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "path": path,
            "raw_path": path.encode(),
            "query_string": b"",
            "headers": headers,
            "scheme": "https",
            "server": ("testserver", 443),
            "client": ("127.0.0.1", 1234),
        }
        asyncio.run(app(scope, receive, send))
        return result["status"], result["body"]

    def test_form_page_requires_credentials(self):
        self.assertEqual(self._get("/simulate")[0], 401)

    def test_form_page_loads_with_credentials(self):
        status, body = self._get("/simulate", _basic("demouser", "hackbrasil"))
        self.assertEqual(status, 200)
        self.assertIn("Formulário de simulação", body.decode())

    def test_report_page_is_public(self):
        status, body = self._get("/relatorio/abc")
        self.assertEqual(status, 200)
        self.assertIn("report.js", body.decode())

    def test_landing_page_stays_public(self):
        status, body = self._get("/")
        self.assertEqual(status, 200)
        html = body.decode()
        self.assertIn("Testar minha arte", html)
        self.assertIn('href="/simulate"', html)

    def test_landing_assets_stay_public(self):
        for path in ("/styles.css", "/piloto-camarao.jpg", "/favicon.svg"):
            with self.subTest(path=path):
                self.assertEqual(self._get(path)[0], 200)

    def test_health_probe_stays_public(self):
        self.assertEqual(self._get("/health")[0], 200)


if __name__ == "__main__":
    unittest.main()
