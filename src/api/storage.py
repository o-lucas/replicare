"""SQLite persistence for simulations and LLM calls (stdlib only)."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS simulacoes (
    id TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    uf TEXT NOT NULL,
    idade TEXT,
    renda_sm TEXT,
    escolaridade TEXT,
    sexo TEXT,
    legenda TEXT,
    contexto_oferta TEXT,
    seed TEXT NOT NULL,
    audit_medoids INTEGER NOT NULL DEFAULT 0,
    imagem_path TEXT NOT NULL,
    imagem_sha256 TEXT NOT NULL,
    imagem_mime TEXT NOT NULL,
    imagem_bytes INTEGER NOT NULL,
    resultado_json TEXT,
    erro TEXT,
    criada_em TEXT NOT NULL,
    atualizada_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chamadas_llm (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    simulacao_id TEXT NOT NULL,
    tipo TEXT NOT NULL,
    arquetipo TEXT,
    rodada INTEGER,
    medoid_id TEXT,
    status TEXT NOT NULL,
    tentativas INTEGER NOT NULL,
    latencia_ms INTEGER NOT NULL,
    erro TEXT,
    criada_em TEXT NOT NULL,
    FOREIGN KEY (simulacao_id) REFERENCES simulacoes(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_simulacoes_status ON simulacoes(status);
CREATE INDEX IF NOT EXISTS idx_chamadas_simulacao ON chamadas_llm(simulacao_id);
"""


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


class Database:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def _connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA synchronous=NORMAL")
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=10000")
        return connection

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def init(self) -> None:
        with self._connection() as connection:
            connection.executescript(SCHEMA)
            self._migrate(connection)

    @staticmethod
    def _migrate(connection: sqlite3.Connection) -> None:
        """Add columns introduced after the first schema without losing data."""
        existing = {row["name"] for row in connection.execute("PRAGMA table_info(simulacoes)").fetchall()}
        if "legenda" not in existing:
            connection.execute("ALTER TABLE simulacoes ADD COLUMN legenda TEXT")
        if "contexto_oferta" not in existing:
            connection.execute("ALTER TABLE simulacoes ADD COLUMN contexto_oferta TEXT")

    def create(
        self,
        *,
        simulation_id: str,
        uf: str,
        age: str | None,
        income_sm: str | None,
        education: str | None,
        sex: str | None,
        caption: str | None = None,
        seed: str,
        audit_medoids: bool,
        imagem_path: str,
        imagem_sha256: str,
        imagem_mime: str,
        imagem_bytes: int,
        offer_context: str | None = None,
    ) -> dict[str, Any]:
        now = _now()
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO simulacoes (
                    id, status, uf, idade, renda_sm, escolaridade, sexo, legenda,
                    contexto_oferta, seed, audit_medoids, imagem_path,
                    imagem_sha256, imagem_mime, imagem_bytes, criada_em, atualizada_em
                ) VALUES (?, 'processando', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    simulation_id,
                    uf,
                    age,
                    income_sm,
                    education,
                    sex,
                    caption,
                    offer_context,
                    seed,
                    int(audit_medoids),
                    imagem_path,
                    imagem_sha256,
                    imagem_mime,
                    imagem_bytes,
                    now,
                    now,
                ),
            )
        return self.get(simulation_id)  # type: ignore[return-value]

    def get(self, simulation_id: str) -> dict[str, Any] | None:
        with self._connection() as connection:
            row = connection.execute("SELECT * FROM simulacoes WHERE id = ?", (simulation_id,)).fetchone()
        if row is None:
            return None
        item = dict(row)
        raw = item.pop("resultado_json", None)
        item["resultado"] = json.loads(raw) if raw else None
        item["audit_medoids"] = bool(item["audit_medoids"])
        return item

    def mark_processing(self, simulation_id: str) -> None:
        with self._connection() as connection:
            connection.execute(
                "UPDATE simulacoes SET status = 'processando', erro = NULL, atualizada_em = ? WHERE id = ?",
                (_now(), simulation_id),
            )

    def complete(self, simulation_id: str, result: dict[str, Any]) -> None:
        with self._connection() as connection:
            connection.execute(
                """
                UPDATE simulacoes
                SET status = 'concluida', resultado_json = ?, erro = NULL, atualizada_em = ?
                WHERE id = ?
                """,
                (_json(result), _now(), simulation_id),
            )

    def fail(self, simulation_id: str, error: str) -> None:
        with self._connection() as connection:
            connection.execute(
                """
                UPDATE simulacoes
                SET status = 'erro', erro = ?, atualizada_em = ?
                WHERE id = ?
                """,
                (error[:2000], _now(), simulation_id),
            )

    def replace_calls(self, simulation_id: str, result: dict[str, Any]) -> None:
        now = _now()
        rows: list[tuple] = []
        for call in result.get("chamadas", []):
            rows.append(
                (
                    simulation_id,
                    "producao",
                    call.get("arquetipo"),
                    call.get("rodada"),
                    None,
                    call.get("status", "erro"),
                    int(call.get("tentativas", 0)),
                    int(call.get("latencia_ms", 0)),
                    call.get("erro"),
                    now,
                )
            )
        audit = result.get("auditoria_medoides") or {}
        for call in audit.get("chamadas", []):
            rows.append(
                (
                    simulation_id,
                    "medoide",
                    call.get("arquetipo"),
                    None,
                    call.get("medoid_id"),
                    call.get("status", "erro"),
                    int(call.get("tentativas", 0)),
                    int(call.get("latencia_ms", 0)),
                    call.get("erro"),
                    now,
                )
            )
        with self._connection() as connection:
            connection.execute("DELETE FROM chamadas_llm WHERE simulacao_id = ?", (simulation_id,))
            if rows:
                connection.executemany(
                    """
                    INSERT INTO chamadas_llm (
                        simulacao_id, tipo, arquetipo, rodada, medoid_id,
                        status, tentativas, latencia_ms, erro, criada_em
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    rows,
                )

    def recover_stuck(self) -> int:
        """Mark simulations left in 'processando' by a previous process as errors."""
        message = "Processamento interrompido pelo reinício do servidor."
        with self._connection() as connection:
            cursor = connection.execute(
                """
                UPDATE simulacoes
                SET status = 'erro', erro = ?, atualizada_em = ?
                WHERE status = 'processando'
                """,
                (message, _now()),
            )
            return cursor.rowcount
