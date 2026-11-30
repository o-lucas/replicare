"""Copy guard: honest disclaimers are allowed, assertive claims are not."""

from __future__ import annotations

import unittest
from pathlib import Path

WEB_DIR = Path(__file__).resolve().parents[1] / "src" / "web"

# Frases aprovadas de produto. São removidas antes da varredura, porque usam
# os mesmos termos em negação ("não previsão de conversão").
APPROVED_PHRASES = (
    "Diagnóstico, não previsão de conversão.",
    "Diagnóstico, não previsão de conversão",
    "não previsão de conversão",
)

FORBIDDEN_TERMS = (
    "previsão",
    "aprovação do público",
    "taxa de conversão",
)

FORBIDDEN_SUBJECTS = (
    "nota do público",
    "nota do publico",
)

# A tela mostra rótulo, nunca o número da nota nem a faixa (especificação dos
# rótulos, 2026-11). Qualquer resíduo de renderização numérica é regressão.
FORBIDDEN_NOTE_RENDERING = (
    "scoreText",
    "score-band",
    "scoreClass",
    "nota_exibida",
    "/10",
    "nota_final",
)


def _remainder(text: str) -> str:
    for phrase in APPROVED_PHRASES:
        text = text.replace(phrase, " ")
    return text.casefold()


class CopyTest(unittest.TestCase):
    def _files(self) -> list[Path]:
        suffix = {".html", ".js", ".css"}
        return sorted(path for path in WEB_DIR.rglob("*") if path.suffix in suffix)

    def test_web_copy_has_no_assertive_claims(self):
        self.assertTrue(self._files(), "nenhum arquivo de UI encontrado")
        for path in self._files():
            text = _remainder(path.read_text(encoding="utf-8"))
            for term in FORBIDDEN_TERMS:
                self.assertNotIn(term, text, f"{path.name} contém termo proibido: {term}")

    def test_public_report_is_not_called_a_score_of_the_audience(self):
        for path in self._files():
            text = path.read_text(encoding="utf-8").casefold()
            for term in FORBIDDEN_SUBJECTS:
                self.assertNotIn(term, text, f"{path.name} usa {term}")

    def test_no_numeric_note_is_rendered(self):
        files = [path for path in self._files() if path.suffix in {".html", ".js"}]
        for path in files:
            text = path.read_text(encoding="utf-8")
            for token in FORBIDDEN_NOTE_RENDERING:
                self.assertNotIn(token, text, f"{path.name} ainda renderiza nota numérica: {token}")

    def test_report_shows_a_diagnosis_headline_and_pillar_badges(self):
        html = (WEB_DIR / "report.html").read_text(encoding="utf-8")
        self.assertIn('id="score"', html)
        self.assertIn('id="score-reading"', html)
        self.assertIn("Diagnóstico geral", html)
        self.assertIn('<th class="col-status">Status</th>', html)
        self.assertNotIn('<th class="col-nota">', html)
        js = (WEB_DIR / "report.js").read_text(encoding="utf-8")
        for token in ("planHeadline", "pillarStatus", "pillarBadge", "pillarConsensusText"):
            self.assertIn(token, js)
        self.assertIn("top3_geral", js)

    def test_pillar_badges_use_one_word_labels(self):
        js = (WEB_DIR / "report.js").read_text(encoding="utf-8")
        for label in ("Crítico", "Atenção", "Forte"):
            self.assertIn(label, js)
        # As labels longas não voltam para a tela.
        for stale in ("Boa base, com ajustes", "Precisa de revisão"):
            self.assertNotIn(stale, js)

    def test_report_offers_a_repeat_action_that_returns_to_the_form(self):
        html = (WEB_DIR / "report.html").read_text(encoding="utf-8")
        self.assertIn('id="repeat"', html)
        self.assertIn("Repetir análise", html)
        js = (WEB_DIR / "report.js").read_text(encoding="utf-8")
        self.assertIn("?repetir=", js)
        # O snapshot estático não tem API para buscar a arte: o botão fica escondido.
        self.assertIn("dataset.modo", js)
        self.assertIn("snapshot", js)

    def test_repeat_form_restores_every_field(self):
        js = (WEB_DIR / "app.js").read_text(encoding="utf-8")
        for token in (
            "repeatFormState",
            "restoreRepeat",
            "pendingFile",
            "legenda",
            "contexto_oferta",
            "sliders",
            "ufs",
            "imageUrl",
        ):
            self.assertIn(token, js)
        simulate = (WEB_DIR / "simulate.html").read_text(encoding="utf-8")
        self.assertIn('id="repeat-notice"', simulate)

    def test_artwork_resolution_is_shared_by_summary_preview_and_submit(self):
        """A arte restaurada precisa contar no resumo, na prévia e no envio."""
        js = (WEB_DIR / "app.js").read_text(encoding="utf-8")
        self.assertIn("function currentArtwork()", js)
        self.assertIn("const file = currentArtwork();", js)
        # O padrão antigo, que lia só o input, ignorava o arquivo recuperado.
        self.assertNotIn("const file = $('imagem').files[0];", js)
        self.assertIn("renderPreview(currentArtwork())", js)

    def test_the_approved_disclaimer_still_exists(self):
        """A guarda não pode passar por acidente: a frase honesta precisa existir."""
        occurrences = sum(
            path.read_text(encoding="utf-8").count("não previsão de conversão") for path in self._files()
        )
        self.assertGreaterEqual(occurrences, 2)


if __name__ == "__main__":
    unittest.main()
