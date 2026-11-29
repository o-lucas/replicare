"""Badge rule of the report screen (report.js), executed with Node.

The rule lives in JavaScript, so a Python test would only assert source text.
When Node is available we run the real function over a truth table; otherwise
the test skips.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

REPORT_JS = Path(__file__).resolve().parents[1] / "src" / "web" / "report.js"

HARNESS = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[1], 'utf8')
  .replace("document.addEventListener('DOMContentLoaded', init);", '')
  .replace(/^'use strict';\n/, '');
const document = {
  body: { dataset: {} },
  getElementById: () => null,
  addEventListener: () => {},
  querySelectorAll: () => [],
  createElement: () => ({ style: {}, classList: { add() {} } }),
};
const window = { location: { search: '', pathname: '/' }, addEventListener() {}, setTimeout() {}, assign() {} };
const fetch = async () => ({ ok: false });
const exposed = ['pillarStatus', 'isSuggestion', 'pillarConsensusText'];
eval(src + exposed.map((name) => `\nglobalThis.__${name} = ${name};`).join('')
  .replace(/__pillarConsensusText/g, '__text').replace(/__pillarStatus/g, '__status')
  .replace(/__isSuggestion/g, '__suggestion'));
const cases = JSON.parse(process.argv[2]);
const out = cases.map(([frequency, severity, note]) => {
  const top3 = frequency === null ? [] : [{ frequencia: frequency, severidade: severity }];
  return globalThis.__status({ nota: note, top3 });
});
const texts = JSON.parse(process.argv[3]);
const consensus = JSON.parse(process.argv[4] || '[]');
const consensusOut = consensus.map(([info, plan]) => globalThis.__text(info, { top3_geral: plan }));
process.stdout.write(JSON.stringify({
  statuses: out,
  suggestions: texts.map((t) => globalThis.__suggestion(t)),
  consensus: consensusOut,
}));
"""


def _node_available() -> str | None:
    return shutil.which("node")


@unittest.skipIf(_node_available() is None, "node não disponível")
class BadgeRuleTest(unittest.TestCase):
    def run_harness(self, cases, texts, consensus=None):
        result = subprocess.run(
            [
                _node_available(),
                "-e",
                HARNESS,
                str(REPORT_JS),
                json.dumps(cases),
                json.dumps(texts),
                json.dumps(consensus or []),
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=True,
        )
        return json.loads(result.stdout)

    def test_truth_table(self):
        # (F_o, severidade guardada — diluída pelo lote, nota interna, esperado)
        cases = [
            # atrito forte por frequência + nota baixa → crítico
            (0.50, 1.25, 4.5, "critico"),
            (0.35, 0.80, 4.9, "critico"),
            # atrito forte por severidade condicional (0,55/0,20 = 2,75) + nota baixa
            (0.20, 0.55, 4.0, "critico"),
            # severidade condicional alta mas nota no meio → atenção
            (0.20, 0.55, 5.5, "atencao"),
            # o caso da tela: F alto, nota 5,78 → atenção, não crítico
            (1.00, 2.17, 5.78, "atencao"),
            (0.56, 0.72, 6.12, "atencao"),
            # objeção elegível com nota alta ainda é atenção
            (0.20, 0.40, 8.00, "atencao"),
            # sem objeção, nota alta → forte
            (0.00, 0.00, 8.00, "forte"),
            (0.10, 0.10, 7.00, "forte"),
            # sem objeção, nota mediana → atenção
            (0.00, 0.00, 6.00, "atencao"),
            # nota baixa sem atrito forte não vira crítico
            (0.00, 0.00, 4.50, "atencao"),
            # sem nota → sem leitura
            (0.00, 0.00, None, None),
        ]
        got = self.run_harness([(c[0], c[1], c[2]) for c in cases], [])
        self.assertEqual(got["statuses"], [c[3] for c in cases])

    def test_suggestion_leak_is_recognised(self):
        texts = [
            "Mostra o valor total do combo para duas pessoas com as bebidas já inclusas.",
            "Inclua o preço na legenda.",
            "Use uma faixa no rodapé.",
            "O combo com duas bebidas ajuda a justificar o preço.",
            "Achei a arte chamativa e fácil de ler.",
            "Destaca-se a qualidade da foto.",
            "Deixa o preço mais visível.",
        ]
        got = self.run_harness([], texts)
        self.assertEqual(
            got["suggestions"],
            [True, True, True, False, False, False, True],
            "sugestão disfarçada de elogio precisa ser reconhecida; elogio real, não",
        )


    def test_pillar_subtext_reuses_the_plan_number(self):
        pillar = {
            "nota": 5.5,
            "top3": [
                {"objection_id": "identidade_legal", "frequencia": 1.00, "severidade": 2.1},
                {"objection_id": "atendimento", "frequencia": 0.85, "severidade": 1.8},
            ],
        }
        plan = [{"objection_id": "identidade_legal", "axis": "channel", "frequencia": 0.533}]
        got = self.run_harness([], [], [[pillar, plan]])
        self.assertEqual(
            got["consensus"],
            ["Principal trava citada por 53.3% do lote (cerca de 6 de 12 perfis)"],
        )

        other = {
            "nota": 6.1,
            "top3": [{"objection_id": "preco_percebido", "frequencia": 0.561, "severidade": 0.72}],
        }
        plan_small = [{"objection_id": "preco_percebido", "axis": "offer", "frequencia": 0.179}]
        got = self.run_harness([], [], [[other, plan_small]])
        self.assertEqual(
            got["consensus"],
            ["Principal trava citada por 17.9% do lote (cerca de 2 de 12 perfis)"],
        )

    def test_pillar_subtext_matches_the_merged_channel_step(self):
        pillar = {
            "nota": 5.5,
            "top3": [{"objection_id": "identidade_legal", "frequencia": 1.00, "severidade": 2.1}],
        }
        merged = [
            {
                "objection_id": "cta_ausente",
                "axis": "channel",
                "frequencia": 0.333,
                "family": "channel_identity",
                "merged_from": ["cta_ausente", "identidade_legal", "atendimento"],
            }
        ]
        got = self.run_harness([], [], [[pillar, merged]])
        self.assertEqual(
            got["consensus"],
            ["Principal trava citada por 33.3% do lote (cerca de 4 de 12 perfis)"],
        )

    def test_pillar_subtext_falls_back_to_the_barrier(self):
        # Eixo sem consenso: a trava existe na barreira mas não entrou no plano.
        pillar = {
            "nota": 6.5,
            "top3": [{"objection_id": "cta_ausente", "frequencia": 0.40, "severidade": 0.9}],
        }
        got = self.run_harness([], [], [[pillar, []]])
        self.assertEqual(got["consensus"], ["Principal trava citada por 40.0% desta barreira"])

        empty = {"nota": 8.0, "top3": []}
        got = self.run_harness([], [], [[empty, []]])
        self.assertEqual(got["consensus"], ["Sem travas relevantes neste pilar"])


if __name__ == "__main__":
    unittest.main()
