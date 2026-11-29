"""Progresso público consumido pelo grafo da tela de carregamento."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from api.progress import (
    SAMPLE_KEYS,
    STAGE_ORDER,
    STAGE_READING,
    STAGE_RECEIVED,
    STAGE_SAMPLE,
    STAGE_TERRITORY,
    STATE_DONE,
    STATE_RUNNING,
    STATE_STOPPED,
    ProgressTracker,
    initial_progress,
)
from api.storage import Database


class ProgressTrackerTest(unittest.TestCase):
    def test_stage_advances_and_sample_accumulates(self):
        events: list[dict] = []
        tracker = ProgressTracker(events.append)

        tracker.emit(STAGE_TERRITORY, amostra={"populacao": 10_000_000, "celulas": 24})
        snapshot = tracker.emit(
            STAGE_SAMPLE,
            amostra={"personas": 1000, "assentos": 12, "m_eff": 11.5, "cobertura": 0.92},
        )

        self.assertEqual(snapshot["etapa"], "amostra")
        self.assertEqual(snapshot["indice"], 3)
        self.assertEqual(snapshot["total"], len(STAGE_ORDER))
        self.assertEqual(snapshot["estado"], STATE_RUNNING)
        self.assertEqual(snapshot["amostra"]["populacao"], 10_000_000)
        self.assertEqual(snapshot["amostra"]["personas"], 1000)
        self.assertEqual(len(events), 2)

    def test_reading_counts_then_finish(self):
        tracker = ProgressTracker()
        tracker.emit(STAGE_READING, chamadas_total=6)
        snapshot = tracker.emit(STAGE_READING, chamadas_concluidas=4)

        self.assertEqual(snapshot["chamadas_concluidas"], 4)
        self.assertEqual(snapshot["chamadas_total"], 6)

        done = tracker.finish(STATE_DONE)
        self.assertEqual(done["estado"], STATE_DONE)
        self.assertEqual(done["etapa"], "sintese")
        self.assertEqual(done["indice"], done["total"])
        self.assertEqual(done["chamadas_concluidas"], 6)

    def test_finish_keeps_the_stage_where_it_stopped(self):
        tracker = ProgressTracker()
        tracker.emit(STAGE_SAMPLE, amostra={"personas": 1000})
        stopped = tracker.finish(STATE_STOPPED)

        self.assertEqual(stopped["estado"], STATE_STOPPED)
        self.assertEqual(stopped["etapa"], STAGE_SAMPLE)
        self.assertEqual(stopped["amostra"]["personas"], 1000)

    def test_unknown_stage_is_rejected(self):
        with self.assertRaises(ValueError):
            ProgressTracker().emit("inventado")

    def test_payload_only_carries_aggregate_numbers(self):
        snapshot = ProgressTracker().emit(
            STAGE_SAMPLE,
            amostra={"personas": 1000, "doador_id": "x", "seed": "s"},
        )

        self.assertEqual(
            set(snapshot),
            {
                "etapa",
                "indice",
                "total",
                "estado",
                "chamadas_concluidas",
                "chamadas_total",
                "amostra",
                "atualizado_em",
            },
        )
        self.assertEqual(set(snapshot["amostra"]), {"personas"})
        self.assertTrue(set(snapshot["amostra"]) <= set(SAMPLE_KEYS))


class ProgressStorageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Database(Path(self.tmp.name) / "replicare.sqlite3")
        self.db.init()

    def tearDown(self):
        self.tmp.cleanup()

    def _row(self, progress=None):
        return self.db.create(
            simulation_id="s1",
            uf="PE",
            age=None,
            income_sm=None,
            education=None,
            sex=None,
            seed="x",
            audit_medoids=False,
            imagem_path="/tmp/x.png",
            imagem_sha256="abc",
            imagem_mime="image/png",
            imagem_bytes=3,
            progress=progress,
        )

    def test_initial_progress_is_persisted_with_the_row(self):
        row = self._row(initial_progress())
        self.assertEqual(row["progresso"]["etapa"], STAGE_RECEIVED)
        self.assertEqual(row["progresso"]["estado"], STATE_RUNNING)

    def test_terminal_writes_keep_the_last_stage(self):
        self._row(initial_progress())
        self.db.set_progress("s1", {**initial_progress(), "etapa": STAGE_READING, "indice": 4})
        self.assertEqual(self.db.get("s1")["progresso"]["etapa"], STAGE_READING)

        self.db.complete("s1", {}, progress={**initial_progress(), "estado": STATE_DONE})
        progress = self.db.get("s1")["progresso"]
        self.assertEqual(progress["estado"], STATE_DONE)

        self.db.fail("s1", "boom", progress={**initial_progress(), "estado": STATE_STOPPED})
        self.assertEqual(self.db.get("s1")["progresso"]["estado"], STATE_STOPPED)

    def test_rows_without_progress_stay_null(self):
        row = self._row()
        self.assertIsNone(row["progresso"])


if __name__ == "__main__":
    unittest.main()
