"""Static-credential gate for public demo deployments.

There is no user database: one shared credential, fixed in ``Settings``,
protects the application. Only the health probe and the institutional landing
page (with the CSS, the pilot art thumbnail and the icons it loads) stay public;
the form at ``/simulate``, reports and the API remain behind the gate. It exists
only to keep public pilot links from draining the LLM provider quota.
"""

from __future__ import annotations

import base64
import binascii
import secrets
from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse

from .config import settings

PUBLIC_PATHS = frozenset(
    {
        "/health",
        "/",
        "/styles.css",
        "/piloto-camarao.jpg",
        "/favicon.svg",
        "/favicon-32.png",
        "/apple-touch-icon.png",
    }
)
_PUBLIC_PATHS = frozenset(path.rstrip("/") for path in PUBLIC_PATHS)
REALM = "Replicare (demo)"


def _unauthorized() -> JSONResponse:
    return JSONResponse(
        {"detail": "Autenticação necessária."},
        status_code=401,
        headers={
            "WWW-Authenticate": f'Basic realm="{REALM}", charset="UTF-8"',
            "Cache-Control": "no-store",
        },
    )


def _parse_basic(header: str | None) -> tuple[str, str] | None:
    if not header:
        return None
    scheme, _, token = header.partition(" ")
    token = token.strip()
    if scheme.lower() != "basic" or not token:
        return None
    try:
        decoded = base64.b64decode(token, validate=True).decode("utf-8")
    except binascii.Error, UnicodeDecodeError:
        return None
    user, separator, password = decoded.partition(":")
    if not separator:
        return None
    return user, password


def _matches(user: str, password: str) -> bool:
    # ``&`` instead of ``and``: both comparisons always run.
    return secrets.compare_digest(user.encode(), settings.auth_user.encode()) & secrets.compare_digest(
        password.encode(), settings.auth_password.encode()
    )


async def require_basic_auth(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    if not settings.auth_enabled:
        return await call_next(request)
    if request.url.path.rstrip("/") in _PUBLIC_PATHS:
        return await call_next(request)
    if not settings.auth_user or not settings.auth_password:
        return _unauthorized()
    credentials = _parse_basic(request.headers.get("authorization"))
    if credentials is None or not _matches(*credentials):
        return _unauthorized()
    return await call_next(request)
