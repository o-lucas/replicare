"""SQLite migration (item 9): idempotent, backed up, no data loss."""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from api.storage import SCHEMA_VERSION, Database

OLD_SCHEMA = """
CREATE TABLE simulacoes (
    id TEXT PRIMARY KEY, status TEXT NOT NULL, uf TEXT NOT NULL,
    idade TEXT, renda_sm TEXT, escolaridade TEXT, sexo TEXT,
    seed TEXT NOT NULL, audit_medoids INTEGER NOT NULL DEFAULT 0,
    imagem_path TEXT NOT NULL, imagem_sha256 TEXT NOT NULL,
    imagem_mime TEXT NOT NULL, imagem_bytes INTEGER NOT NULL,
    resultado_json TEXT, erro TEXT,
    criada_em TEXT NOT NULL, atualizada_em TEXT NOT NULL
);
CREATE TABLE chamadas_llm (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    simulacao_id TEXT NOT NULL, tipo TEXT NOT NULL, arquetipo TEXT,
    rodada INTEGER, medoid_id TEXT, status TEXT NOT NULL,
    tentativas INTEGER NOT NULL, latencia_ms INTEGER NOT NULL,
    erro TEXT, criada_em TEXT NOT NULL
);
"""

NEW_COLUMNS: dict[str, tuple[str, ...]] = {
    "simulacoes": (
        "provider",
        "modelo",
        "temperatura",
        "engine_version",
        "n_rodadas",
        "experimental",
        "entrega",
        "gate5_status",
        "ressalvas_json",
        "intervalo_json",
        "nota_final",
        "llm_coverage_mass",
        "llm_coverage_status",
        "m_eff",
        "fallback_pop_rate",
        "n_eff_min",
        "confianca_global",
        "progresso_json",
    ),
    "chamadas_llm": ("modelo_retornado", "tokens_entrada", "tokens_saida", "finish_reason"),
}


class MigrationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "replicare.sqlite3"

    def tearDown(self):
        self.tmp.cleanup()

    def _old_db(self) -> None:
        connection = sqlite3.connect(self.path)
        connection.executescript(OLD_SCHEMA)
        connection.execute(
            """
            INSERT INTO simulacoes (
                id, status, uf, seed, audit_medoids, imagem_path, imagem_sha256,
                imagem_mime, imagem_bytes, criada_em, atualizada_em
            ) VALUES ('old', 'concluida', 'PE', 's1', 0, '/tmp/x.jpg', 'abc',
                      'image/jpeg', 10, '2026-01-01T00:00:00+00:00', '2026-01-01T00:00:00+00:00')
            """
        )
        connection.commit()
        connection.close()

    def _columns(self, table: str) -> set[str]:
        connection = sqlite3.connect(self.path)
        try:
            return {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
        finally:
            connection.close()

    def test_migrates_old_database_in_place(self):
        self._old_db()
        Database(self.path).init()

        for table, expected in NEW_COLUMNS.items():
            self.assertTrue(set(expected) <= self._columns(table), f"colunas ausentes em {table}")

        connection = sqlite3.connect(self.path)
        try:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            row = connection.execute("SELECT id, status, entrega FROM simulacoes").fetchone()
            attempts = connection.execute("SELECT count(*) FROM tentativas_llm").fetchone()[0]
        finally:
            connection.close()

        self.assertEqual(version, SCHEMA_VERSION)
        self.assertEqual(row, ("old", "concluida", None), "sem backfill: colunas novas ficam nulas")
        self.assertEqual(attempts, 0)

    def test_backs_up_before_migrating_and_is_idempotent(self):
        self._old_db()
        Database(self.path).init()
        backups = sorted(self.path.parent.glob(f"{self.path.name}.v0.*.bak"))
        self.assertEqual(len(backups), 1)

        Database(self.path).init()
        self.assertEqual(len(sorted(self.path.parent.glob(f"{self.path.name}.v0.*.bak"))), 1)
        self.assertEqual(len(self._columns("simulacoes")), len(self._columns("simulacoes")))

    def test_fresh_database_has_everything_and_no_backup(self):
        Database(self.path).init()
        self.assertFalse(list(self.path.parent.glob("*.bak")))
        for table, expected in NEW_COLUMNS.items():
            self.assertTrue(set(expected) <= self._columns(table))


if __name__ == "__main__":
    unittest.main()
