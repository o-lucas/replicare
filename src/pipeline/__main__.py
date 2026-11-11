"""CLI for the data pipeline: build artifacts and run the gate."""

from __future__ import annotations

import argparse
import json

from .build import build_all, discover_paths


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="pipeline")
    sub = parser.add_subparsers(dest="command", required=True)

    p_build = sub.add_parser("build", help="gera os artefatos do motor")
    p_build.add_argument("--out", default=None)

    p_gate = sub.add_parser("gate", help="roda o gate de validação do spike")
    p_gate.add_argument("--out", default=None)

    args = parser.parse_args(argv)
    paths = discover_paths(args.out)

    if args.command == "build":
        print(json.dumps(build_all(paths), ensure_ascii=False, indent=2))
    else:
        from .gate import gate_report

        print(json.dumps(gate_report(paths), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
