from __future__ import annotations

import json
import unittest
from pathlib import Path

from pipeline.build import discover_paths
from pipeline.gate import gate_report
from api.artifacts import (
    INDICADORES_BINARIOS,
    estimate,
    load_artifacts,
    metadata,
)


class EngineArtifactsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.paths = discover_paths()
        if not (cls.paths.output_dir / "censo_cells.parquet").exists():
            raise unittest.SkipTest("tabelas dvry não geradas; rode `src/build_engine.py`")
        cls.art = load_artifacts(cls.paths.output_dir)

    def test_pool_grid(self):
        self.assertEqual(len(self.art.pools), 360)
        nonempty = [p for p in self.art.pools if int(p["n"]) > 0]
        self.assertEqual(len(nonempty), 357)
        self.assertEqual(sum(1 for p in nonempty if p["passa_gate"]), 275)
        self.assertEqual(sum(1 for p in nonempty if not p["passa_gate"]), 82)
        empty = {
            (p["regiao_tic"], p["sexo"], p["idade"], p["renda_sm"], p["escolaridade_pool"])
            for p in self.art.pools if int(p["n"]) == 0
        }
        self.assertEqual(empty, {
            ("N", "F", "30-44", "mais_3", "Baixa"),
            ("NE", "F", "18-29", "mais_3", "Baixa"),
            ("S", "F", "18-29", "mais_3", "Baixa"),
        })

    def test_target_cells(self):
        self.assertEqual(len(self.art.targets), 1944)
        self.assertEqual(len({r["target_cell_id"] for r in self.art.targets}), 1944)
        self.assertTrue(all(float(r["w_censo"]) > 0 for r in self.art.targets))
        self.assertEqual(sum(1 for r in self.art.targets if r["resolucao"] == "fallback"), 409)
        self.assertEqual(sum(1 for r in self.art.targets if r["resolucao"] == "insuficiente"), 0)

    def test_pool_catalog_is_consistent(self):
        catalog = {p["pool_id"]: p for p in self.art.catalog}
        self.assertEqual(len(catalog), 443)
        self.assertEqual(sum(1 for p in catalog.values() if p["is_exact"]), 360)
        for cell in self.art.targets:
            self.assertIn(cell["pool_id"], catalog)

    def test_pool_posteriors(self):
        self.assertEqual(len(self.art.pool_indicators), 358)
        for pool in self.art.pool_indicators:
            self.assertGreaterEqual(pool["n_eff"], 0.0)
            for indicator in INDICADORES_BINARIOS:
                value = pool[f"post_{indicator}"]
                self.assertGreater(value, 0.0)
                self.assertLess(value, 1.0)
                self.assertLessEqual(pool[f"ic_low_{indicator}"], value)
                self.assertGreaterEqual(pool[f"ic_high_{indicator}"], value)
                self.assertGreaterEqual(pool[f"ic_low_{indicator}"], 0.0)
                self.assertLessEqual(pool[f"ic_high_{indicator}"], 1.0)
        self.assertTrue(all(0.0 <= p["media_habilidades"] <= 1.0 for p in self.art.pool_indicators))


    def test_donor_table(self):
        self.assertEqual(len(self.art.donors), 21356)
        self.assertEqual(len({d["doador_id"] for d in self.art.donors}), 21356)
        self.assertEqual(len({d["pool_exato"] for d in self.art.donors}), 357)
        for d in self.art.donors[:100]:
            self.assertIn(d["regiao_tic"], {"N", "NE", "SE", "S", "CO"})
            self.assertIn(d["sexo"], {"M", "F"})
            self.assertIn(d["renda_sm"], {"ate_1", "1_3", "mais_3"})
            self.assertIn(d["escolaridade"], {"Baixa", "Media", "Alta"})
            self.assertGreaterEqual(d["f6"], 0.0)
            self.assertLessEqual(d["f6"], 1.0)

    def test_select_donors(self):
        result = self.art.select_donors("PE", seed="test-seed")
        self.assertEqual(result["m_eff"], 12)
        ids = [d["doador_id"] for d in result["donors"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual([d["persona_id"] for d in result["donors"]], [f"P{i:02d}" for i in range(1, 13)])
        repeated = self.art.select_donors("PE", seed="test-seed")
        self.assertEqual(ids, [d["doador_id"] for d in repeated["donors"]])

    def test_select_donors_respects_pool_capacity(self):
        target = next(r for r in self.art.targets if self.art.available_by_pool[r["pool_id"]] < 12)
        result = self.art.select_donors(
            target["uf_censo"],
            idade=target["idade"],
            renda=target["renda_sm"],
            escolaridade=target["escolaridade_solicitada"],
            sexo=target["sexo"],
            seed="capacity-test",
        )
        self.assertLess(result["m_eff"], 12)
        self.assertEqual(result["m_eff"], len({d["doador_id"] for d in result["donors"]}))

    def test_expand_personas(self):
        result = self.art.expand_personas("PE", n=300, seed="exp-test")
        self.assertEqual(result["n"], 300)
        self.assertEqual(sum(result["distribuicao"]["idade"].values()), 300)
        self.assertEqual(sum(result["distribuicao"]["renda_sm"].values()), 300)
        for value in result["digital"].values():
            self.assertGreaterEqual(value, 0.0)
            self.assertLessEqual(value, 1.0)
        for key, interval in result["digital_interval"].items():
            self.assertLessEqual(interval["low"], result["digital"][key])
            self.assertGreaterEqual(interval["high"], result["digital"][key])

    def test_metadata_pe(self):
        meta = metadata(self.art, "PE")
        self.assertEqual(meta["n_cells_total"], 72)
        self.assertEqual(meta["n_cells_insufficient"], 0)
        self.assertAlmostEqual(meta["llm_coverage_mass"], 0.39046193730474, places=6)
        self.assertEqual(meta["llm_coverage_status"], "baixa")
        self.assertGreater(meta["populacao_censo_18mais"], 0)
        self.assertGreater(meta["tic_registros_elegiveis"], 0)
        self.assertGreater(meta["tic_populacao_representada"], 0)
        self.assertEqual(meta["confianca_global"], "verde")
        self.assertIn("Demografia: Censo 2022 (PE)", meta["ui_badges"][0])

    def test_metadata_single_cell(self):
        meta = metadata(
            self.art, "PE", idade="30-44", renda="1_3",
            escolaridade="Media", sexo="F",
        )
        self.assertEqual(meta["n_cells_total"], 1)
        self.assertEqual(meta["llm_coverage_mass"], 1.0)
        self.assertEqual(meta["confianca_global"], "verde")

    def test_estimate(self):
        est = estimate(self.art, "PE", "usa_internet")
        self.assertGreater(est["p_hat"], 0.5)
        self.assertLessEqual(est["ic_low"], est["p_hat"])
        self.assertGreaterEqual(est["ic_high"], est["p_hat"])
        self.assertEqual(est["n_cells"], 72)

    def test_gate(self):
        report = gate_report(self.paths)
        self.assertEqual(report["criteria"]["1_cobertura"]["status"], "pass")
        self.assertEqual(report["criteria"]["2_fallback"]["status"], "pass")
        self.assertEqual(report["criteria"]["3_proxy_alta"]["status"], "pass")
        self.assertEqual(report["overall"], "nao_aprovado")

    def test_manifest(self):
        manifest = json.loads((self.paths.output_dir / "manifest.json").read_text())
        self.assertIn("censo_cells", manifest["tables"])
        self.assertIn("tic_cells", manifest["tables"])
        self.assertEqual(manifest["output_dir"], ".")
        for value in manifest["tables"].values():
            self.assertFalse(Path(value).is_absolute(), value)
            self.assertEqual(Path(value).name, value)


if __name__ == "__main__":
    unittest.main()
