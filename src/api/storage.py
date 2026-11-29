"""SQLite persistence for simulations and LLM calls (stdlib only)."""

from __future__ import annotations

import json
import shutil
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 3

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
    provider TEXT,
    modelo TEXT,
    temperatura REAL,
    engine_version TEXT,
    n_rodadas INTEGER,
    experimental INTEGER NOT NULL DEFAULT 0,
    entrega TEXT,
    gate5_status TEXT,
    ressalvas_json TEXT,
    intervalo_json TEXT,
    nota_final REAL,
    llm_coverage_mass REAL,
    llm_coverage_status TEXT,
    m_eff INTEGER,
    fallback_pop_rate REAL,
    n_eff_min REAL,
    confianca_global TEXT,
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
    modelo_retornado TEXT,
    tokens_entrada INTEGER,
    tokens_saida INTEGER,
    finish_reason TEXT,
    criada_em TEXT NOT NULL,
    FOREIGN KEY (simulacao_id) REFERENCES simulacoes(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS tentativas_llm (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chamada_id INTEGER NOT NULL,
    n_tentativa INTEGER NOT NULL,
    camada TEXT NOT NULL,
    resposta_bruta TEXT,
    valida_schema INTEGER,
    erro_schema TEXT,
    latencia_ms INTEGER,
    criada_em TEXT NOT NULL,
    FOREIGN KEY (chamada_id) REFERENCES chamadas_llm(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_simulacoes_status ON simulacoes(status);
CREATE INDEX IF NOT EXISTS idx_chamadas_simulacao ON chamadas_llm(simulacao_id);
CREATE INDEX IF NOT EXISTS idx_tentativas_chamada ON tentativas_llm(chamada_id);
"""

# Colunas adicionadas depois da primeira versão do schema. A migração é
# idempotente: `init` pode rodar em banco novo, antigo ou já migrado.
SIMULACOES_COLUMNS: dict[str, str] = {
    "legenda": "TEXT",
    "contexto_oferta": "TEXT",
    "provider": "TEXT",
    "modelo": "TEXT",
    "temperatura": "REAL",
    "engine_version": "TEXT",
    "n_rodadas": "INTEGER",
    "experimental": "INTEGER NOT NULL DEFAULT 0",
    "entrega": "TEXT",
    "gate5_status": "TEXT",
    "ressalvas_json": "TEXT",
    "intervalo_json": "TEXT",
    "nota_final": "REAL",
    "llm_coverage_mass": "REAL",
    "llm_coverage_status": "TEXT",
    "m_eff": "INTEGER",
    "fallback_pop_rate": "REAL",
    "n_eff_min": "REAL",
    "confianca_global": "TEXT",
    "progresso_json": "TEXT",
}

CHAMADAS_COLUMNS: dict[str, str] = {
    "modelo_retornado": "TEXT",
    "tokens_entrada": "INTEGER",
    "tokens_saida": "INTEGER",
    "finish_reason": "TEXT",
}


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
        existed = self.path.exists() and self.path.stat().st_size > 0
        with self._connection() as connection:
            version = int(connection.execute("PRAGMA user_version").fetchone()[0])
            if existed and version < SCHEMA_VERSION:
                self._backup(version)
            connection.executescript(SCHEMA)
            self._migrate(connection)
            if version < SCHEMA_VERSION:
                connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    def _backup(self, version: int) -> Path:
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        target = self.path.with_name(f"{self.path.name}.v{version}.{stamp}.bak")
        shutil.copy2(self.path, target)
        return target

    @staticmethod
    def _add_columns(connection: sqlite3.Connection, table: str, columns: dict[str, str]) -> None:
        existing = {row["name"] for row in connection.execute(f"PRAGMA table_info({table})").fetchall()}
        for name, definition in columns.items():
            if name not in existing:
                connection.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")

    @classmethod
    def _migrate(cls, connection: sqlite3.Connection) -> None:
        """Add columns introduced after the first schema without losing data."""
        cls._add_columns(connection, "simulacoes", SIMULACOES_COLUMNS)
        cls._add_columns(connection, "chamadas_llm", CHAMADAS_COLUMNS)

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
        provider: str | None = None,
        modelo: str | None = None,
        temperatura: float | None = None,
        engine_version: str | None = None,
        n_rodadas: int | None = None,
        experimental: bool = False,
        progress: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        now = _now()
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO simulacoes (
                    id, status, uf, idade, renda_sm, escolaridade, sexo, legenda,
                    contexto_oferta, seed, audit_medoids, imagem_path,
                    imagem_sha256, imagem_mime, imagem_bytes, provider, modelo,
                    temperatura, engine_version, n_rodadas, experimental,
                    progresso_json, criada_em, atualizada_em
                ) VALUES (?, 'processando', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                    provider,
                    modelo,
                    temperatura,
                    engine_version,
                    n_rodadas,
                    int(experimental),
                    _json(progress) if progress else None,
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
        progress = item.pop("progresso_json", None)
        item["progresso"] = json.loads(progress) if progress else None
        item["audit_medoids"] = bool(item["audit_medoids"])
        return item

    def set_progress(self, simulation_id: str, progress: dict[str, Any]) -> None:
        """Grava um marco intermediário; o polling lê daqui enquanto processa."""
        with self._connection() as connection:
            connection.execute(
                "UPDATE simulacoes SET progresso_json = ?, atualizada_em = ? WHERE id = ?",
                (_json(progress), _now(), simulation_id),
            )

    def mark_processing(self, simulation_id: str) -> None:
        with self._connection() as connection:
            connection.execute(
                "UPDATE simulacoes SET status = 'processando', erro = NULL, atualizada_em = ? WHERE id = ?",
                (_now(), simulation_id),
            )

    def complete(self, simulation_id: str, result: dict[str, Any], *, progress: dict[str, Any] | None = None) -> None:
        """Persist the result and the indexed summary columns derived from it."""
        agg = result.get("agregacao") or {}
        meta = result.get("amostra_metadata") or {}
        gate = agg.get("gate_5") or {}
        with self._connection() as connection:
            connection.execute(
                """
                UPDATE simulacoes
                SET status = 'concluida', resultado_json = ?, erro = NULL, atualizada_em = ?,
                    nota_final = ?, entrega = ?, gate5_status = ?, ressalvas_json = ?,
                    intervalo_json = ?, llm_coverage_mass = ?, llm_coverage_status = ?,
                    m_eff = ?, fallback_pop_rate = ?, n_eff_min = ?, confianca_global = ?,
                    progresso_json = COALESCE(?, progresso_json)
                WHERE id = ?
                """,
                (
                    _json(result),
                    _now(),
                    agg.get("nota_final"),
                    agg.get("entrega"),
                    gate.get("status"),
                    _json(agg.get("ressalvas")) if agg.get("ressalvas") else None,
                    _json(agg.get("intervalo_nota")) if agg.get("intervalo_nota") else None,
                    agg.get("llm_coverage_mass"),
                    meta.get("llm_coverage_status"),
                    agg.get("m_eff"),
                    meta.get("fallback_pop_rate"),
                    meta.get("n_eff_min"),
                    meta.get("confianca_global"),
                    _json(progress) if progress else None,
                    simulation_id,
                ),
            )

    def fail(self, simulation_id: str, error: str, *, progress: dict[str, Any] | None = None) -> None:
        with self._connection() as connection:
            connection.execute(
                """
                UPDATE simulacoes
                SET status = 'erro', erro = ?, atualizada_em = ?,
                    progresso_json = COALESCE(?, progresso_json)
                WHERE id = ?
                """,
                (error[:2000], _now(), _json(progress) if progress else None, simulation_id),
            )

    def replace_calls(
        self,
        simulation_id: str,
        result: dict[str, Any],
        attempts: list[dict[str, Any]] | None = None,
    ) -> None:
        """Rewrite ``chamadas_llm`` and, when captured, ``tentativas_llm``.

        Raw model answers are kept only here: they cite the client's art and
        caption and must never reach ``resultado_json`` or the public report.
        """
        now = _now()
        calls: list[tuple[tuple, tuple]] = []
        for call in result.get("chamadas", []):
            key = ("producao", call.get("arquetipo"), call.get("rodada"), None)
            calls.append(
                (
                    key,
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
                        call.get("modelo_retornado"),
                        call.get("tokens_entrada"),
                        call.get("tokens_saida"),
                        call.get("finish_reason"),
                        now,
                    ),
                )
            )
        audit = result.get("auditoria_medoides") or {}
        for call in audit.get("chamadas", []):
            key = ("medoide", call.get("arquetipo"), None, call.get("medoid_id"))
            calls.append(
                (
                    key,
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
                        call.get("modelo_retornado"),
                        call.get("tokens_entrada"),
                        call.get("tokens_saida"),
                        call.get("finish_reason"),
                        now,
                    ),
                )
            )
        with self._connection() as connection:
            connection.execute("DELETE FROM chamadas_llm WHERE simulacao_id = ?", (simulation_id,))
            ids: dict[tuple, int] = {}
            for key, row in calls:
                cursor = connection.execute(
                    """
                    INSERT INTO chamadas_llm (
                        simulacao_id, tipo, arquetipo, rodada, medoid_id,
                        status, tentativas, latencia_ms, erro, modelo_retornado,
                        tokens_entrada, tokens_saida, finish_reason, criada_em
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    row,
                )
                ids[key] = int(cursor.lastrowid or 0)
            rows = []
            for attempt in attempts or []:
                chave = attempt.get("chave") or {}
                key = (
                    chave.get("tipo", "producao"),
                    chave.get("arquetipo"),
                    chave.get("rodada"),
                    chave.get("medoid_id"),
                )
                chamada_id = ids.get(key)
                if chamada_id is None:
                    continue
                valid = attempt.get("valida_schema")
                rows.append(
                    (
                        chamada_id,
                        int(attempt.get("n_tentativa", 0)),
                        str(attempt.get("camada", "orquestrador")),
                        attempt.get("resposta_bruta"),
                        None if valid is None else int(bool(valid)),
                        attempt.get("erro_schema"),
                        attempt.get("latencia_ms"),
                        now,
                    )
                )
            if rows:
                connection.executemany(
                    """
                    INSERT INTO tentativas_llm (
                        chamada_id, n_tentativa, camada, resposta_bruta,
                        valida_schema, erro_schema, latencia_ms, criada_em
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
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
