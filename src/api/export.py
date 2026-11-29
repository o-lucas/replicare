"""CSV export: one row per simulation.

The values must match ``resultado_json``;
the columns exist so the pilot can be analysed without parsing JSON.

    PYTHONPATH=src python -m api.export --out runs.csv
"""

from __future__ import annotations

import argparse
import csv
import sqlite3
from collections.abc import Sequence
from pathlib import Path

from .config import settings

COLUMNS: tuple[str, ...] = (
    "id",
    "criada_em",
    "status",
    "uf",
    "idade",
    "renda_sm",
    "escolaridade",
    "sexo",
    "seed",
    "provider",
    "modelo",
    "temperatura",
    "engine_version",
    "n_rodadas",
    "experimental",
    "entrega",
    "gate5_status",
    "nota_final",
    "intervalo_json",
    "ressalvas_json",
    "llm_coverage_mass",
    "llm_coverage_status",
    "m_eff",
    "fallback_pop_rate",
    "n_eff_min",
    "confianca_global",
)


def export_runs(db_path: Path, out: Path) -> int:
    """Write one CSV row per simulation; return the number of rows written."""
    connection = sqlite3.connect(Path(db_path))
    connection.row_factory = sqlite3.Row
    try:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(simulacoes)")}
        missing = [column for column in COLUMNS if column not in columns]
        if missing:
            raise RuntimeError(
                "Banco não migrado (faltam: " + ", ".join(missing) + "). Rode a API uma vez ou Database.init()."
            )
        rows = connection.execute(
            f"SELECT {', '.join(COLUMNS)} FROM simulacoes ORDER BY criada_em, id"
        ).fetchall()
    finally:
        connection.close()
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(COLUMNS)
        for row in rows:
            writer.writerow([row[column] for column in COLUMNS])
    return len(rows)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Exporta uma linha por simulação em CSV.")
    parser.add_argument("--db", default=str(settings.db_path), help="Caminho do SQLite")
    parser.add_argument("--out", default="runs.csv", help="Arquivo CSV de saída")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    total = export_runs(Path(args.db), Path(args.out))
    print(f"{total} simulaçõ(es) exportada(s) para {args.out}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
