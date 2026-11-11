"""Replicare application CLI."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .artifacts import (
    AGE_BANDS,
    BINARY_INDICATORS,
    EDUCATION_LEVELS,
    INCOME_BANDS,
    SEXES,
    SKILLS_INDICATOR,
    discover_artifacts_dir,
    estimate,
    load_artifacts,
    metadata,
)


def _add_filters(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--uf", default=None, help="UF de duas letras; vazio = Brasil")
    parser.add_argument("--idade", choices=AGE_BANDS, default=None)
    parser.add_argument("--renda", choices=INCOME_BANDS, default=None)
    parser.add_argument("--escolaridade", choices=EDUCATION_LEVELS, default=None)
    parser.add_argument("--sexo", choices=SEXES, default=None)
    parser.add_argument("--out", default=None, help="diretório das tabelas dvry")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="replicare")
    sub = parser.add_subparsers(dest="command", required=True)

    p_meta = sub.add_parser("metadata", help="metadados de confiança do recorte")
    _add_filters(p_meta)

    p_est = sub.add_parser("estimate", help="estima uma taxa descritiva do recorte")
    _add_filters(p_est)
    p_est.add_argument(
        "--indicador",
        required=True,
        choices=(*BINARY_INDICATORS, SKILLS_INDICATOR),
    )

    p_don = sub.add_parser("donors", help="seleciona os doadores do recorte")
    _add_filters(p_don)
    p_don.add_argument("--seed", default="dev")
    p_don.add_argument("--total", type=int, default=12)

    args = parser.parse_args(argv)
    out = Path(args.out) if args.out else discover_artifacts_dir()
    model = load_artifacts(out)

    if args.command == "metadata":
        result = metadata(
            model,
            uf=args.uf,
            age=args.idade,
            income=args.renda,
            education=args.escolaridade,
            sex=args.sexo,
        )
    elif args.command == "donors":
        result = model.select_donors(
            uf=args.uf or "BR",
            age=args.idade,
            income=args.renda,
            education=args.escolaridade,
            sex=args.sexo,
            seed=args.seed,
            total=args.total,
        )
    else:
        result = estimate(
            model,
            uf=args.uf or "BR",
            indicator=args.indicador,
            age=args.idade,
            income=args.renda,
            education=args.escolaridade,
            sex=args.sexo,
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
