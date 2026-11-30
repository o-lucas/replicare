from __future__ import annotations

import unittest
from types import SimpleNamespace
from typing import ClassVar

from api.artifacts import discover_artifacts_dir, load_artifacts
from api.config import settings
from api.main import app, health
from api.routes import segment_preview


class ApiRouteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (settings.artifacts_dir / "censo_cells.parquet").exists():
            raise unittest.SkipTest("artefatos não gerados; rode src/build_engine.py")
        cls.art = load_artifacts(discover_artifacts_dir())
        cls.app = SimpleNamespace(state=SimpleNamespace(artifacts=cls.art))
        cls.request = SimpleNamespace(app=cls.app)

    def test_app_imports(self):
        self.assertEqual(app.title, "Replicare API")
        self.assertIn("/api/v1/segmentos/previa", app.openapi()["paths"])
        paths = {getattr(route, "path", None) for route in app.routes}
        self.assertIn("/relatorio/{simulacao_id}", paths)
        self.assertIn("/simulate", paths)

    def test_previa_pe(self):
        response = segment_preview(
            self.request,
            uf="pe",
            idade=None,
            renda_sm=None,
            escolaridade=None,
            sexo=None,
        )
        self.assertEqual(response.uf, "PE")
        self.assertEqual(response.amostra_metadata["n_cells_total"], 72)
        self.assertIn("usa_internet", response.perfil)
        self.assertLessEqual(
            response.perfil["usa_internet"]["ic_low"],
            response.perfil["usa_internet"]["p_hat"],
        )

    def test_health(self):
        result = health(self.request)
        self.assertEqual(result["status"], "ok")
        self.assertGreater(result["artifacts"]["cells"], 0)
        self.assertIn("llm_provider", result)

    def test_ui_assets_exist(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        web = root / "src" / "web"
        for name in ("index.html", "simulate.html", "styles.css", "app.js", "report.html", "report.js"):
            self.assertTrue((web / name).exists(), name)
        report_html = (web / "report.html").read_text()
        report_js = (web / "report.js").read_text()
        self.assertIn("criterios-table", report_html)
        self.assertIn("criterios-body", report_html)
        self.assertIn("score-pillars", report_html)
        self.assertIn("calibration-note", report_html)
        simulate_html = (web / "simulate.html").read_text()
        self.assertIn("overlay-graph", simulate_html)
        self.assertIn('data-stage="leitura"', simulate_html)
        self.assertIn("renderProgress", (web / "app.js").read_text())
        self.assertIn("Perfil real do seu público", report_html)
        self.assertIn("Dados oficiais da população (Censo IBGE)", report_html)
        self.assertIn("renderCriteriaTable", report_js)
        self.assertIn("renderPillarScores", report_js)
        self.assertIn("fix-step", report_js)
        self.assertIn("1º Lote", report_js)
        self.assertNotIn("Ingressos a partir de R$ X no Sympla", report_js)

    def test_landing_sends_visitors_to_the_form(self):
        from pathlib import Path

        web = Path(__file__).resolve().parents[1] / "src" / "web"
        landing = (web / "index.html").read_text()
        self.assertIn('href="/simulate"', landing)
        self.assertIn("Teste sua comunicação antes de publicar ou impulsionar", landing)
        self.assertIn('class="report-preview"', landing)
        self.assertIn("Camarão Premium", landing)
        self.assertIn("https://github.com/o-lucas/replicare", landing)
        self.assertIn('href="/styles.css"', landing)
        self.assertIn('src="/piloto-camarao.jpg"', landing)
        self.assertTrue((web / "piloto-camarao.jpg").is_file())
        self.assertIn('status-critico">Crítico', landing)
        self.assertEqual(landing.count('status-atencao">Atenção'), 2)
        self.assertNotIn('id="form"', landing)
        simulate = (web / "simulate.html").read_text()
        self.assertIn('id="form"', simulate)
        for asset in ('href="/styles.css"', 'src="/app.js"', 'src="/br-states.js"'):
            self.assertIn(asset, simulate)
        self.assertIn('href="/simulate"', (web / "report.html").read_text())
        self.assertIn("/simulate?repetir=", (web / "report.js").read_text())


if __name__ == "__main__":
    unittest.main()


class SimulationApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (settings.artifacts_dir / "censo_cells.parquet").exists():
            raise unittest.SkipTest("artefatos não gerados; rode src/build_engine.py")
        cls.art = load_artifacts(discover_artifacts_dir())

    def setUp(self):
        import tempfile
        from pathlib import Path

        from api.config import Settings
        from api.storage import Database

        self.tmp = tempfile.TemporaryDirectory()
        self.temp_settings = Settings(
            storage_dir=Path(self.tmp.name),
            max_upload_bytes=1024 * 1024,
        )
        self.db = Database(self.temp_settings.db_path)
        self.db.init()
        self.state = SimpleNamespace(
            artifacts=self.art,
            db=self.db,
            vision_provider=self._provider(),
        )
        self.request = SimpleNamespace(app=SimpleNamespace(state=self.state))

    def tearDown(self):
        self.tmp.cleanup()

    @staticmethod
    def _provider():
        import re

        class Fake:
            calls: ClassVar[list[str]] = []

            async def analyze(self, request):
                self.calls.append(request.prompt)
                archetype = re.search(r"ARQUÉTIPO: (\w+)", request.prompt).group(1)
                objection = {
                    "Metodico": "confianca_institucional",
                    "Competitivo": "preco_percebido",
                    "Espontaneo": "clareza_oferta",
                }[archetype]
                if "MODO: MEDOIDE 1:1" in request.prompt:
                    return {
                        "persona_id": "P01",
                        "free_reaction": "Achei a arte chamativa, mas falta informação para decidir.",
                        "praise": "Achei a arte chamativa.",
                        "objections": [
                            {
                                "objection_id": objection,
                                "severity": 2,
                                "evidence": "Leitura simulada.",
                            }
                        ],
                        "score": 8.0,
                    }
                round_number = int(re.search(r"RODADA: (\d+)", request.prompt).group(1))
                return {
                    "arquetipo": archetype,
                    "rodada": round_number,
                    "personas": [
                        {
                            "persona_id": f"P{i:02d}",
                            "free_reaction": "Achei a arte chamativa, mas falta informação para decidir.",
                            "praise": "Achei a arte chamativa.",
                            "objections": [
                                {
                                    "objection_id": objection,
                                    "severity": 2,
                                    "evidence": "Leitura simulada.",
                                }
                            ],
                            "score": 8.0,
                        }
                        for i in range(1, 13)
                    ],
                }

        return Fake()

    def _upload(self, data=b"\x89PNG\r\n\x1a\nfake", filename="arte.png", mime="image/png"):
        import io

        from fastapi import UploadFile
        from starlette.datastructures import Headers

        return UploadFile(
            file=io.BytesIO(data),
            filename=filename,
            headers=Headers({"content-type": mime}),
        )

    def _create(self, *, audit=False, upload=None, uf="pe", caption=None, offer_context=None):
        import asyncio
        from unittest.mock import patch

        from fastapi import BackgroundTasks

        from api.routes import create_simulation

        async def scenario():
            background = BackgroundTasks()
            with (
                patch("api.routes.settings", self.temp_settings),
                patch("api.service.settings", self.temp_settings),
            ):
                created = await create_simulation(
                    self.request,
                    background,
                    imagem=upload or self._upload(),
                    uf=uf,
                    idade=None,
                    renda_sm=None,
                    escolaridade=None,
                    sexo=None,
                    legenda=caption,
                    contexto_oferta=offer_context,
                    audit_medoids=audit,
                    seed="teste-api",
                )
                self.assertEqual(created.status, "processando")
                await background()
            from api.routes import get_simulation

            return created, await get_simulation(self.request, created.simulacao_id)

        return asyncio.run(scenario())

    def test_upload_run_and_poll(self):
        import sqlite3

        created, response = self._create()
        self.assertEqual(response.status, "concluida")
        self.assertIsNotNone(response.resultado)
        self.assertIsNotNone(response.resultado["agregacao"]["nota_final"])
        self.assertEqual(len(response.resultado["chamadas"]), 6)
        self.assertEqual(response.resultado["expansao"]["n"], 1000)
        self.assertIsNotNone(response.progresso)
        self.assertEqual(response.progresso.estado, "concluido")
        self.assertEqual(response.progresso.etapa, "sintese")
        self.assertEqual(response.progresso.indice, response.progresso.total)
        self.assertEqual(response.progresso.chamadas_concluidas, 6)
        self.assertEqual(response.progresso.chamadas_total, 6)
        self.assertEqual(response.progresso.amostra["personas"], 1000)
        self.assertEqual(response.progresso.amostra["assentos"], 12)
        self.assertNotIn("doador_id", response.progresso.amostra)
        self.assertEqual(
            response.imagem["url"],
            f"/api/v1/simulacoes/{created.simulacao_id}/imagem",
        )
        saved = self.temp_settings.uploads_dir / f"{created.imagem_sha256}.png"
        self.assertTrue(saved.exists())
        self.assertEqual(saved.read_bytes(), b"\x89PNG\r\n\x1a\nfake")
        from contextlib import closing

        with closing(sqlite3.connect(self.temp_settings.db_path)) as connection:
            count = connection.execute("SELECT COUNT(*) FROM chamadas_llm").fetchone()[0]
        self.assertEqual(count, 6)

    def test_image_endpoint_serves_original(self):
        import asyncio
        from pathlib import Path

        from api.routes import get_image

        created, _response = self._create()
        file = asyncio.run(get_image(self.request, created.simulacao_id))
        self.assertEqual(file.media_type, "image/png")
        self.assertEqual(Path(file.path).read_bytes(), b"\x89PNG\r\n\x1a\nfake")

    def test_audit_medoids_is_persisted(self):
        _created, response = self._create(audit=True)
        self.assertEqual(response.status, "concluida")
        self.assertEqual(len(response.resultado["auditoria_medoides"]["chamadas"]), 12)
        self.assertIn("contaminacao", response.resultado)
        import sqlite3
        from contextlib import closing

        with closing(sqlite3.connect(self.temp_settings.db_path)) as connection:
            count = connection.execute("SELECT COUNT(*) FROM chamadas_llm").fetchone()[0]
        self.assertEqual(count, 18)

    def test_caption_is_persisted_and_fed_to_llm(self):
        caption = "Promoção de inverno, frete grátis e Pix com desconto."
        _created, response = self._create(caption=caption)
        self.assertEqual(response.status, "concluida")
        self.assertEqual(response.legenda, caption)
        self.assertEqual(response.resultado["legenda"], caption)
        prompts = self.state.vision_provider.calls
        self.assertEqual(len(prompts), 6)
        for prompt in prompts:
            self.assertIn(caption, prompt)
            self.assertIn("LEGENDA DO POST", prompt)

    def test_empty_caption_stays_null(self):
        _created, response = self._create(caption="   ")
        self.assertIsNone(response.legenda)
        for prompt in self.state.vision_provider.calls:
            self.assertIn("LEGENDA DO POST: não enviada", prompt)

    def test_offer_context_is_persisted_and_fed_to_llm(self):
        offer_context = "Evento gratuito, sem venda de ingressos."
        _created, response = self._create(offer_context=offer_context)
        self.assertEqual(response.contexto_oferta, offer_context)
        self.assertEqual(response.resultado["contexto_oferta"], offer_context)
        prompts = self.state.vision_provider.calls
        self.assertEqual(len(prompts), 6)
        for prompt in prompts:
            self.assertIn("CONTEXTO DA OFERTA", prompt)
            self.assertIn(offer_context, prompt)

    def test_multi_uf_and_brazil(self):
        _created, multi = self._create(uf="pe,sp")
        self.assertEqual(multi.uf, "PE,SP")
        self.assertEqual(multi.status, "concluida")
        _created, brasil = self._create(uf="")
        self.assertEqual(brasil.uf, "")
        self.assertEqual(brasil.status, "concluida")

    def test_invalid_uf_is_rejected(self):
        from fastapi import HTTPException

        with self.assertRaises(HTTPException) as ctx:
            self._create(uf="XX")
        self.assertEqual(ctx.exception.status_code, 404)

    def test_migration_adds_caption_to_old_database(self):
        import sqlite3
        from pathlib import Path

        from api.storage import Database

        old = Database(Path(self.tmp.name) / "old.sqlite3")
        connection = sqlite3.connect(old.path)
        connection.execute(
            """CREATE TABLE simulacoes (
                id TEXT PRIMARY KEY, status TEXT NOT NULL, uf TEXT NOT NULL,
                idade TEXT, renda_sm TEXT, escolaridade TEXT, sexo TEXT,
                seed TEXT NOT NULL, audit_medoids INTEGER NOT NULL DEFAULT 0,
                imagem_path TEXT NOT NULL, imagem_sha256 TEXT NOT NULL,
                imagem_mime TEXT NOT NULL, imagem_bytes INTEGER NOT NULL,
                resultado_json TEXT, erro TEXT,
                criada_em TEXT NOT NULL, atualizada_em TEXT NOT NULL
            )"""
        )
        connection.commit()
        connection.close()
        old.init()
        from contextlib import closing

        with closing(sqlite3.connect(old.path)) as check:
            columns = {row[1] for row in check.execute("PRAGMA table_info(simulacoes)")}
        self.assertIn("legenda", columns)
        self.assertIn("contexto_oferta", columns)
        old.init()  # idempotente

    def test_rejects_invalid_mime(self):
        from fastapi import HTTPException

        with self.assertRaises(HTTPException) as ctx:
            self._create(upload=self._upload(data=b"hello", filename="a.txt", mime="text/plain"))
        self.assertEqual(ctx.exception.status_code, 415)

    def test_rejects_oversize(self):
        from pathlib import Path

        from fastapi import HTTPException

        from api.config import Settings

        self.temp_settings = Settings(storage_dir=Path(self.tmp.name), max_upload_bytes=3)
        with self.assertRaises(HTTPException) as ctx:
            self._create()
        self.assertEqual(ctx.exception.status_code, 413)

    def test_recover_stuck_simulation(self):
        self.db.create(
            simulation_id="presa",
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
        )
        self.assertEqual(self.db.get("presa")["status"], "processando")
        self.assertEqual(self.db.recover_stuck(), 1)
        self.assertEqual(self.db.get("presa")["status"], "erro")

    def test_unknown_simulation_404(self):
        import asyncio

        from fastapi import HTTPException

        from api.routes import get_simulation

        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(get_simulation(self.request, "nao-existe"))
        self.assertEqual(ctx.exception.status_code, 404)
