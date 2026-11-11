"""Replicare data pipeline: stage -> dvry.

Only two query-ready tables are materialized:
- censo_cells.parquet
- tic_cells.parquet

Pools, fallback, posteriors and metadata are computed at runtime by the
application from these tables.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import duckdb


@dataclass(frozen=True)
class DataPaths:
    censo_pessoas: Path
    censo_domicilios: Path
    tic_individuos: Path
    tic_domicilios: Path
    output_dir: Path


def discover_paths(output_dir: str | Path | None = None) -> DataPaths:
    root = Path(__file__).resolve().parents[2]
    out = Path(output_dir) if output_dir else root / "data" / "dvry"
    return DataPaths(
        censo_pessoas=root / "data" / "stage" / "IBGE" / "pessoas.parquet",
        censo_domicilios=root / "data" / "stage" / "IBGE" / "domicilios.parquet",
        tic_individuos=root / "data" / "stage" / "TIC" / "individuos.parquet",
        tic_domicilios=root / "data" / "stage" / "TIC" / "domicilios.parquet",
        output_dir=out,
    )


def _lit(value: str | Path) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def _copy(con: duckdb.DuckDBPyConnection, sql: str, path: Path) -> None:
    con.execute(
        f"COPY ({sql}) TO {_lit(path)} (FORMAT PARQUET, COMPRESSION ZSTD)"
    )


def build_censo_cells(paths: DataPaths) -> Path:
    out = paths.output_dir / "censo_cells.parquet"
    paths.output_dir.mkdir(parents=True, exist_ok=True)
    sql = f"""
    WITH p AS (
        SELECT
            CAST(cod_uf AS VARCHAR) AS cod_uf,
            CAST(cod_regiao AS VARCHAR) AS cod_regiao,
            CASE cod_sexo WHEN '1' THEN 'M' WHEN '2' THEN 'F' END AS sexo,
            CASE
                WHEN cod_faixa_etaria IN ('04','05','06') THEN '18-29'
                WHEN cod_faixa_etaria IN ('07','08','09') THEN '30-44'
                WHEN cod_faixa_etaria IN ('10','11','12') THEN '45-59'
                WHEN cod_faixa_etaria IN ('13','14','15','16','17') THEN '60+'
            END AS idade,
            CASE
                WHEN cod_nivel_instrucao IN ('1','2','3') THEN 'Baixa'
                WHEN cod_nivel_instrucao IN ('4','5') THEN 'Media'
                WHEN cod_nivel_instrucao IN ('6','7') THEN 'Alta'
            END AS escolaridade,
            CASE WHEN cod_faixa_etaria = '04' THEN 0.4 ELSE 1.0 END
                * peso_amostral AS peso,
            id_domicilio
        FROM read_parquet({_lit(paths.censo_pessoas)})
        WHERE cod_faixa_etaria IN (
            '04','05','06','07','08','09','10','11','12',
            '13','14','15','16','17'
        )
    ),
    j AS (
        SELECT p.*, d.rendimento_domiciliar
        FROM p
        LEFT JOIN read_parquet({_lit(paths.censo_domicilios)}) d
          USING (id_domicilio)
    ),
    b AS (
        SELECT
            cod_uf, cod_regiao, sexo, idade, escolaridade,
            CASE
                WHEN rendimento_domiciliar <= 1212 THEN 'ate_1'
                WHEN rendimento_domiciliar <= 3636 THEN '1_3'
                WHEN rendimento_domiciliar > 3636 THEN 'mais_3'
            END AS renda,
            peso
        FROM j
        WHERE rendimento_domiciliar IS NOT NULL
    )
    SELECT
        cod_uf, cod_regiao, sexo, idade, renda, escolaridade,
        SUM(peso) AS w_censo,
        COUNT(*) AS n_censo
    FROM b
    GROUP BY cod_uf, cod_regiao, sexo, idade, renda, escolaridade
    """
    _copy(con := duckdb.connect(), sql, out)
    con.close()
    return out


def build_tic_cells(paths: DataPaths) -> Path:
    out = paths.output_dir / "tic_cells.parquet"
    paths.output_dir.mkdir(parents=True, exist_ok=True)
    f6 = """(
        CASE WHEN i.cod_i1a_nenhum = '1' THEN 0 ELSE
            (CASE WHEN i.cod_i1a_a = '1' THEN 1 ELSE 0 END
           + CASE WHEN i.cod_i1a_b = '1' THEN 1 ELSE 0 END
           + CASE WHEN i.cod_i1a_c = '1' THEN 1 ELSE 0 END
           + CASE WHEN i.cod_i1a_d = '1' THEN 1 ELSE 0 END
           + CASE WHEN i.cod_i1a_e = '1' THEN 1 ELSE 0 END
           + CASE WHEN i.cod_i1a_f = '1' THEN 1 ELSE 0 END
           + CASE WHEN i.cod_i1a_g = '1' THEN 1 ELSE 0 END
           + CASE WHEN i.cod_i1a_h = '1' THEN 1 ELSE 0 END
           + CASE WHEN i.cod_i1a_i = '1' THEN 1 ELSE 0 END
           + CASE WHEN i.cod_i1a_j = '1' THEN 1 ELSE 0 END
           + CASE WHEN i.cod_i1a_k = '1' THEN 1 ELSE 0 END
           + CASE WHEN i.cod_i1a_l = '1' THEN 1 ELSE 0 END
            ) / 12.0
        END
    )"""
    sql = f"""
    WITH b AS (
        SELECT
            CASE i.cod_regiao
                WHEN '1' THEN 'SE' WHEN '2' THEN 'NE' WHEN '3' THEN 'S'
                WHEN '4' THEN 'N'  WHEN '5' THEN 'CO'
            END AS regiao_tic,
            CASE i.cod_sexo WHEN '1' THEN 'M' WHEN '2' THEN 'F' END AS sexo,
            CASE
                WHEN i.idade BETWEEN 18 AND 29 THEN '18-29'
                WHEN i.idade BETWEEN 30 AND 44 THEN '30-44'
                WHEN i.idade BETWEEN 45 AND 59 THEN '45-59'
                ELSE '60+'
            END AS idade,
            CASE
                WHEN i.cod_renda_familiar_2 IN ('1','7') THEN 'ate_1'
                WHEN i.cod_renda_familiar_2 IN ('2','3') THEN '1_3'
                WHEN i.cod_renda_familiar_2 IN ('4','5','6') THEN 'mais_3'
            END AS renda,
            CASE
                WHEN i.cod_grau_instrucao_agrupado IN ('1','2') THEN 'Baixa'
                WHEN i.cod_grau_instrucao_agrupado = '3' THEN 'Media'
                WHEN i.cod_grau_instrucao_agrupado = '4' THEN 'Alta'
            END AS escolaridade,
            i.peso_amostral AS peso,
            CASE WHEN i.cod_ultimo_uso_internet = '1' THEN 1 ELSE 0 END AS f1,
            CASE WHEN i.cod_comprou_online_12m = '1' THEN 1 ELSE 0 END AS f2,
            CASE WHEN i.cod_usou_pix = '1' THEN 1 ELSE 0 END AS f3,
            CASE WHEN d.cod_acesso_internet = '1' THEN 1 ELSE 0 END AS f4,
            CASE WHEN i.cod_dispositivos_internet_agrupado = '1' THEN 1 ELSE 0 END AS f5,
            {f6} AS f6
        FROM read_parquet({_lit(paths.tic_individuos)}) i
        LEFT JOIN read_parquet({_lit(paths.tic_domicilios)}) d
          USING (id_domicilio)
        WHERE i.idade >= 18
          AND i.cod_renda_familiar_2 NOT IN ('97', '98')
          AND i.cod_renda_familiar_2 IS NOT NULL
    )
    SELECT
        regiao_tic, sexo, idade, renda, escolaridade,
        COUNT(*) AS n,
        SUM(peso) AS sw,
        SUM(peso * peso) AS sw2,
        SUM(peso * f1) AS sw_f1,
        SUM(peso * f2) AS sw_f2,
        SUM(peso * f3) AS sw_f3,
        SUM(peso * f4) AS sw_f4,
        SUM(peso * f5) AS sw_f5,
        SUM(peso * f6) AS sw_f6
    FROM b
    GROUP BY regiao_tic, sexo, idade, renda, escolaridade
    """
    _copy(con := duckdb.connect(), sql, out)
    con.close()
    return out



def build_tic_donors(paths: DataPaths) -> Path:
    """Build the donor table used by the LLM batch and medoids.

    Keeps the fields the application actually uses; the full individual
    Parquet remains in stage for audit.
    """
    out = paths.output_dir / "tic_doadores_18m.parquet"
    paths.output_dir.mkdir(parents=True, exist_ok=True)
    f6 = """(
        CASE WHEN i.cod_i1a_nenhum = '1' THEN 0 ELSE
            (CASE WHEN i.cod_i1a_a = '1' THEN 1 ELSE 0 END
           + CASE WHEN i.cod_i1a_b = '1' THEN 1 ELSE 0 END
           + CASE WHEN i.cod_i1a_c = '1' THEN 1 ELSE 0 END
           + CASE WHEN i.cod_i1a_d = '1' THEN 1 ELSE 0 END
           + CASE WHEN i.cod_i1a_e = '1' THEN 1 ELSE 0 END
           + CASE WHEN i.cod_i1a_f = '1' THEN 1 ELSE 0 END
           + CASE WHEN i.cod_i1a_g = '1' THEN 1 ELSE 0 END
           + CASE WHEN i.cod_i1a_h = '1' THEN 1 ELSE 0 END
           + CASE WHEN i.cod_i1a_i = '1' THEN 1 ELSE 0 END
           + CASE WHEN i.cod_i1a_j = '1' THEN 1 ELSE 0 END
           + CASE WHEN i.cod_i1a_k = '1' THEN 1 ELSE 0 END
           + CASE WHEN i.cod_i1a_l = '1' THEN 1 ELSE 0 END
            ) / 12.0
        END
    )"""
    sql = f"""
    WITH b AS (
        SELECT
            CAST(i.id_questionario AS BIGINT) AS doador_id,
            CAST(i.id_domicilio AS BIGINT) AS id_domicilio,
            CAST(i.id_morador AS BIGINT) AS id_morador,
            i.peso_amostral,
            CASE i.cod_regiao
                WHEN '1' THEN 'SE' WHEN '2' THEN 'NE' WHEN '3' THEN 'S'
                WHEN '4' THEN 'N'  WHEN '5' THEN 'CO'
            END AS regiao_tic,
            CASE i.cod_sexo WHEN '1' THEN 'M' WHEN '2' THEN 'F' END AS sexo,
            i.idade,
            CASE
                WHEN i.idade BETWEEN 18 AND 29 THEN '18-29'
                WHEN i.idade BETWEEN 30 AND 44 THEN '30-44'
                WHEN i.idade BETWEEN 45 AND 59 THEN '45-59'
                ELSE '60+'
            END AS faixa_idade,
            CASE
                WHEN i.cod_renda_familiar_2 IN ('1','7') THEN 'ate_1'
                WHEN i.cod_renda_familiar_2 IN ('2','3') THEN '1_3'
                WHEN i.cod_renda_familiar_2 IN ('4','5','6') THEN 'mais_3'
            END AS renda_sm,
            CASE
                WHEN i.cod_grau_instrucao_agrupado IN ('1','2') THEN 'Baixa'
                WHEN i.cod_grau_instrucao_agrupado = '3' THEN 'Media'
                WHEN i.cod_grau_instrucao_agrupado = '4' THEN 'Alta'
            END AS escolaridade,
            i.area,
            CASE WHEN i.cod_ultimo_uso_internet = '1' THEN 1 ELSE 0 END AS f1,
            CASE WHEN i.cod_comprou_online_12m = '1' THEN 1 ELSE 0 END AS f2,
            CASE WHEN i.cod_usou_pix = '1' THEN 1 ELSE 0 END AS f3,
            CASE WHEN d.cod_acesso_internet = '1' THEN 1 ELSE 0 END AS f4,
            CASE WHEN i.cod_dispositivos_internet_agrupado = '1' THEN 1 ELSE 0 END AS f5,
            {f6} AS f6
        FROM read_parquet({_lit(paths.tic_individuos)}) i
        LEFT JOIN read_parquet({_lit(paths.tic_domicilios)}) d
          USING (id_domicilio)
        WHERE i.idade >= 18
          AND i.cod_renda_familiar_2 NOT IN ('97', '98')
          AND i.cod_renda_familiar_2 IS NOT NULL
    )
    SELECT
        doador_id, id_domicilio, id_morador, peso_amostral,
        regiao_tic, sexo, idade, faixa_idade, renda_sm, escolaridade, area,
        regiao_tic || '|' || sexo || '|' || faixa_idade || '|' ||
            renda_sm || '|' || escolaridade AS pool_exato,
        f1, f2, f3, f4, f5, f6
    FROM b
    """
    _copy(con := duckdb.connect(), sql, out)
    con.close()
    return out


def build_all(paths: DataPaths | None = None) -> dict:
    paths = paths or discover_paths()
    paths.output_dir.mkdir(parents=True, exist_ok=True)
    censo_path = build_censo_cells(paths)
    tic_path = build_tic_cells(paths)
    donors_path = build_tic_donors(paths)
    # Manifest portátil: o diretório é relativo ao próprio arquivo e as
    # tabelas usam apenas o nome. Evita commitar caminho absoluto da máquina.
    manifest = {
        "version": "0.2.0",
        "output_dir": ".",
        "tables": {
            "censo_cells": censo_path.name,
            "tic_cells": tic_path.name,
            "tic_doadores_18m": donors_path.name,
        },
    }
    (paths.output_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest
