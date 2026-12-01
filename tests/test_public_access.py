"""A aplicação não tem autenticação: páginas e assets respondem direto."""

from __future__ import annotations

import asyncio
import unittest


def _get(path: str) -> tuple[int, bytes]:
    from api.main import app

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
        "headers": [],
        "scheme": "https",
        "server": ("testserver", 443),
        "client": ("127.0.0.1", 1234),
    }
    asyncio.run(app(scope, receive, send))
    return result["status"], result["body"]


class PublicAccessTest(unittest.TestCase):
    def test_pages_and_assets_load_without_credentials(self):
        for path in ("/", "/simulate", "/relatorio/abc", "/app.js", "/styles.css"):
            with self.subTest(path=path):
                status, _ = _get(path)
                self.assertEqual(status, 200)

    def test_landing_still_sends_visitors_to_the_form(self):
        status, body = _get("/")
        self.assertEqual(status, 200)
        self.assertIn('href="/simulate"', body.decode())


if __name__ == "__main__":
    unittest.main()
