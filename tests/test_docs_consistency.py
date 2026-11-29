"""Documentation must match the snapshot published to the jury.

Checks:

1. Local links in README and docs resolve to files that exist.
2. Internal-only documents removed from the snapshot are not referenced.
3. Modules listed in ``docs/API.md`` exist in ``src/api``.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
API_DOC = ROOT / "docs" / "API.md"
DOC_FILES = sorted([ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))])

REMOVED_DOCS = (
    "PLANO_PRE_VALIDACAO.md",
    "docs/ROADMAP.md",
    "ROADMAP.md",
    "docs/VALIDATION_PROTOCOL.md",
    "VALIDATION_PROTOCOL.md",
    "docs/DESVIOS.md",
    "DESVIOS.md",
    "docs/PENDENCIAS_LGPD.md",
    "PENDENCIAS_LGPD.md",
    "docs/NAMING.md",
    "NAMING.md",
)

LINK = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")


class LocalLinksTest(unittest.TestCase):
    def test_local_links_resolve(self):
        broken: list[str] = []
        for doc in DOC_FILES:
            for target in LINK.findall(doc.read_text(encoding="utf-8")):
                target = target.strip()
                if target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                path = unquote(target.split("#", 1)[0].strip("<>"))
                if not path:
                    continue
                if not (doc.parent / path).exists():
                    broken.append(f"{doc.relative_to(ROOT)} -> {target}")
        self.assertEqual(broken, [])


class RemovedDocsTest(unittest.TestCase):
    def test_removed_docs_are_not_referenced(self):
        pattern = re.compile("|".join(re.escape(name) for name in REMOVED_DOCS))
        offenders: list[str] = []
        files = [
            *DOC_FILES,
            *sorted((ROOT / "src").rglob("*.py")),
            *sorted((ROOT / "tests").rglob("*.py")),
        ]
        for path in files:
            if path == Path(__file__).resolve():
                continue
            if pattern.search(path.read_text(encoding="utf-8")):
                offenders.append(str(path.relative_to(ROOT)))
        self.assertEqual(offenders, [])


class ApiDocTest(unittest.TestCase):
    def test_every_listed_module_exists(self):
        text = API_DOC.read_text(encoding="utf-8")
        block = text.split("```text", 1)[1].split("```", 1)[0]
        listed = re.findall(r"^\s{2}(\w+\.py)\b", block, re.MULTILINE)
        self.assertGreaterEqual(len(listed), 10, "árvore de módulos não encontrada em API.md")
        for name in listed:
            self.assertTrue((ROOT / "src" / "api" / name).exists(), f"API.md lista {name}, que não existe")


if __name__ == "__main__":
    unittest.main()
