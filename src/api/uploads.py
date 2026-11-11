"""Image upload validation and original-file persistence."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

ALLOWED_MIME: dict[str, str] = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}
EXTENSION_MIME: dict[str, str] = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
}


class ImagemInvalida(ValueError):
    """Invalid image upload (HTTP 400/415)."""


class ImagemMuitoGrande(ImagemInvalida):
    """Image exceeds the configured limit (HTTP 413)."""


def normalize_mime(content_type: str | None) -> str:
    value = (content_type or "").split(";")[0].strip().lower()
    if value == "image/jpg":
        value = "image/jpeg"
    return value


def validate_image(
    filename: str | None,
    content_type: str | None,
    data: bytes,
    max_bytes: int,
) -> tuple[str, str, str]:
    """Return ``(mime, extension, sha256)`` for a valid original image."""
    if not data:
        raise ImagemInvalida("Arquivo de imagem vazio.")
    if len(data) > max_bytes:
        raise ImagemMuitoGrande(
            f"Imagem maior que o limite de {max_bytes} bytes."
        )

    mime = normalize_mime(content_type)
    suffix = Path(filename or "").suffix.lower()
    if suffix == ".jpeg":
        suffix = ".jpg"

    if mime not in ALLOWED_MIME:
        raise ImagemInvalida(
            "Formato não aceito. Envie JPEG, PNG, WebP ou GIF."
        )
    expected_suffix = ALLOWED_MIME[mime]
    if suffix:
        if suffix not in EXTENSION_MIME:
            raise ImagemInvalida("Extensão de imagem não aceita.")
        if EXTENSION_MIME[suffix] != mime:
            raise ImagemInvalida("Extensão e Content-Type não conferem.")
    else:
        suffix = expected_suffix

    digest = hashlib.sha256(data).hexdigest()
    return mime, suffix, digest


def save_original(data: bytes, digest: str, extension: str, uploads_dir: Path) -> Path:
    """Store the original bytes, deduplicated by SHA-256. No conversion."""
    uploads_dir.mkdir(parents=True, exist_ok=True)
    target = uploads_dir / f"{digest}{extension}"
    if not target.exists():
        temporary = uploads_dir / f".{digest}.{os.getpid()}.tmp"
        temporary.write_bytes(data)
        os.replace(temporary, target)
    return target
