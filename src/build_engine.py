#!/usr/bin/env python3
"""Atalho para gerar os artefatos do motor Replicare.

O código de verdade fica em ``src/pipeline``; este script só ajusta o
PYTHONPATH e chama o pipeline.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.build import build_all, discover_paths  # noqa: E402


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=None)
    args = parser.parse_args()
    print(json.dumps(build_all(discover_paths(args.out)), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
