"""Application settings (flat, no new dependency required)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .artifacts import discover_artifacts_dir

ROOT = Path(__file__).resolve().parents[2]


def _load_dotenv(path: Path) -> None:
    """Load KEY=VALUE pairs from ``path`` without overriding os.environ.

    Stdlib-only replacement for python-dotenv: the process environment always
    wins, so exports and ``uv run --env-file`` keep precedence.
    """
    try:
        content = path.read_text(encoding="utf-8")
    except OSError:
        return
    for raw in content.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv(ROOT / ".env")


def _env_flag(name: str, default: bool) -> bool:
    """Parse a boolean env var, failing closed on anything but an explicit no."""
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() not in {"0", "false", "no", "off"}


@dataclass(frozen=True)
class Settings:
    app_name: str = "Replicare API"
    version: str = "0.2.0"
    api_prefix: str = "/api/v1"
    artifacts_dir: Path = Path(os.getenv("REPLICARE_ARTIFACTS_DIR", str(discover_artifacts_dir())))
    storage_dir: Path = Path(os.getenv("REPLICARE_STORAGE_DIR", str(ROOT / "storage")))
    max_upload_bytes: int = int(os.getenv("REPLICARE_MAX_UPLOAD_BYTES", str(10 * 1024 * 1024)))
    llm_timeout: float = float(os.getenv("LLM_TIMEOUT", "90"))
    auth_enabled: bool = _env_flag("REPLICARE_AUTH_ENABLED", True)
    auth_user: str = os.getenv("REPLICARE_AUTH_USER", "demouser")
    auth_password: str = os.getenv("REPLICARE_AUTH_PASSWORD", "hackbrasil")

    @property
    def uploads_dir(self) -> Path:
        return self.storage_dir / "uploads"

    @property
    def db_path(self) -> Path:
        return self.storage_dir / "replicare.sqlite3"


settings = Settings()
