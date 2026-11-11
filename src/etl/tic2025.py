#!/usr/bin/env python3
"""Gera o de-para da TIC Domicílios 2025 e converte os CSVs em Parquet.

Uso:
    python src/etl/tic2025.py --mapping-only
    python src/etl/tic2025.py --convert
    python src/etl/tic2025.py --mapping-only --convert
    python src/etl/tic2025.py --convert --only individuos

Premissas:
- CSV bruto em data/raw/TIC/
- Dicionarios ODS em data/layouts/TIC/
- Parquet de stage em data/stage/TIC/
- Codigo + texto: cod_<atributo> e <atributo>
- Branco/vazio vira NULL
- Rotulos vem do dicionario ODS; codigos ausentes usam o fallback
  "Codigo N (sem rotulo no dicionario)".
- Alguns codigos ausentes no dicionario foram inferidos do proprio dicionario
  (ex.: 99 = Nao se aplica em indicadores derivados 0/1). Esses casos ficam
  documentados em EXTRA_LABELS e no de-para.
- Variaveis numericas de contagem com sentinela (99/999999999) sao mantidas
  numericas e o sentinela vira NULL.
"""

from __future__ import annotations

import argparse
import csv
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import duckdb

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "TIC"
LAYOUTS = ROOT / "data" / "layouts" / "TIC"
OUT = ROOT / "data" / "stage" / "TIC"

RECORDS = {
    "individuos": {
        "csv": RAW / "tic_domicilios_2025_individuos_base_de_microdados_v1.0.csv",
        "dict": LAYOUTS / "tic_domicilios_2025_individuos_dicionario_de_variaveis_v1.0.ods",
        "sheet": "Indivíduos",
    },
    "domicilios": {
        "csv": RAW / "tic_domicilios_2025_domicilios_base_de_microdados_v1.0.csv",
        "dict": LAYOUTS / "tic_domicilios_2025_domicilios_dicionario_de_variaveis_v1.0.ods",
        "sheet": "Domicílios",
    },
}

# Nomes amigáveis só para as variáveis mais usadas. As demais mantêm o nome
# original em minúsculas, que já é mnemônico (C1, C3, H2, TC4B_L etc.).
NAMES = {
    "QUEST": "id_questionario",
    "ID_DOMICILIO": "id_domicilio",
    "ID_MORADOR": "id_morador",
    "PESO": "peso_amostral",
    "COD_UF": "uf",
    "COD_REGIAO_2": "regiao",
    "AREA": "area",
    "SEXO": "sexo",
    "IDADE": "idade",
    "FAIXA_ETARIA": "faixa_etaria",
    "GRAU_INSTRUCAO_1": "grau_instrucao_1",
    "GRAU_INST_1": "grau_instrucao_agrupado",
    "RENDA_PESSOAL": "renda_pessoal",
    "RACA": "raca",
    "RELIGIAO": "religiao",
    "PEA": "pea",
    "PEA_2": "pea_2",
    "TIPO_OCUP": "tipo_ocupacao",
    "ESTUD": "estuda",
    "APOSENT": "aposentado",
    "RENDA_FAMILIAR": "renda_familiar",
    "RENDA_FAMILIAR_2": "renda_familiar_2",
    "TIPO_RM_NUM": "tipo_rm",
    # Domicílios
    "A4": "acesso_internet",
    "A4_COB": "acesso_internet_ampliado",
    "A1_AGREG": "tem_computador",
    "A7": "tipo_conexao",
    "A7A": "tem_wifi",
    "A7D": "morador_acessa_internet_domicilio",
    "A8A": "velocidade_internet",
    "A9A": "valor_internet",
    "A9_FAIXA": "faixa_valor_internet",
    "A9D": "valor_internet_isolado",
    "A5A": "motivo_principal_sem_internet",
    "A5_NENHUM": "nenhum_motivo_sem_internet",
    "DIC_CEL": "tem_celular",
    # Indivíduos — variáveis digitais-chave
    "C1": "ja_usou_internet",
    "C3": "ultimo_uso_internet",
    "C3J3": "indicador_ampliado_usuario_internet",
    "C4": "frequencia_uso_internet",
    "C5_DISPOSITIVOS": "dispositivos_internet",
    "C5_DISPOSITIVOS_B": "dispositivos_internet_agrupado",
    "C7_D1": "usou_redes_sociais",
    "C8_I": "usou_pix",
    "C13A": "usou_ia",
    "H2": "comprou_online_12m",
    "J3": "usou_internet_celular",
    "J3AB": "tipo_conexao_celular",
    "J5": "possui_celular",
    "J5_QTD_LINHAS": "quantidade_linhas_celular",
    "J6": "tipo_plano_celular",
    "J7": "pacote_dados_esgotou",
}

# Variáveis que permanecem numéricas mesmo tendo rótulo (geralmente sentinela).
NUMERIC_VARS = {
    "QUEST": "BIGINT",
    "ID_DOMICILIO": "BIGINT",
    "ID_MORADOR": "BIGINT",
    "IDADE": "BIGINT",
    "PESO": "DOUBLE",
    "J5_QTD_LINHAS": "BIGINT",
    "A2_QTD_DESK": "BIGINT",
    "A2_QTD_NOTE": "BIGINT",
    "A2_QTD_TAB": "BIGINT",
}

INT_SENTINELS = {
    "J5_QTD_LINHAS": 99,
    "A2_QTD_DESK": 999999999,
    "A2_QTD_NOTE": 999999999,
    "A2_QTD_TAB": 999999999,
}

# Códigos presentes nos dados e ausentes no dicionário. Quando o próprio
# dicionário deixa claro o padrão (0/1/99), o rótulo é inferido e marcado
# como "inferido" no de-para. Não inventamos rótulos de conteúdo.
EXTRA_LABELS: dict[str, dict[str, str]] = {
    "C1_COB_A": {"99": "Não se aplica"},
    "C1_COB_B": {"99": "Não se aplica"},
    "C1_COB_C1": {"99": "Não se aplica"},
    "C1_COB_D": {"99": "Não se aplica"},
    "C4_COB": {"99": "Não se aplica"},
    "C5_DISPOSITIVOS_B": {"8": "Outras combinações"},
    "C14_AGREG": {"0": "Não"},
    "G5_AGREG": {"0": "Não"},
    "F_C3_IDADE": {"0": "Não"},
    "F_C3_G1_AGREG": {"0": "Não"},
    "F_J5": {"0": "Não"},
    "G3A_I": {"97": "Não sabe", "98": "Não respondeu"},
    "TIPO_OCUP": {"99": "Não se aplica"},
    "A9_FAIXA": {"0": "Não paga nada"},
    "DIC_CEL": {"0": "Não possui"},
}

ODS_NS = {
    "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
    "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
}
TABLE = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"


def read_ods_rows(path: Path, sheet_name: str) -> list[list[str]]:
    """Lê uma aba ODS sem depender de odfpy/openpyxl."""
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("content.xml"))
    table = None
    for candidate in root.findall(".//table:table", ODS_NS):
        if candidate.get(TABLE + "name") == sheet_name:
            table = candidate
            break
    if table is None:
        raise RuntimeError(f"Aba {sheet_name!r} não encontrada em {path}")

    rows: list[list[str]] = []
    for row in table.findall("table:table-row", ODS_NS):
        vals: list[str] = []
        for cell in row.findall("table:table-cell", ODS_NS):
            rep = int(cell.get(TABLE + "number-columns-repeated", "1"))
            rep = min(rep, 100)
            paras = ["".join(p.itertext()) for p in cell.findall(".//text:p", ODS_NS)]
            vals.extend(["\n".join(paras)] * rep)
        while vals and not vals[-1].strip():
            vals.pop()
        rows.append(vals)
    return rows


def parse_labels(text: str) -> dict[str, str]:
    """Extrai linhas no formato 1=\"Rótulo\" de uma célula ODS."""
    out: dict[str, str] = {}
    for line in text.splitlines():
        m = re.match(r"^\s*(\d{1,12})\s*=\s*(.*)$", line)
        if not m:
            continue
        code = m.group(1)
        label = m.group(2).strip().strip('"').strip()
        label = re.sub(r"\s+", " ", label).strip()
        if label:
            out[code] = label
    return out


def build_mapping() -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    columns: list[dict[str, str]] = []
    values: list[dict[str, str]] = []

    for record, meta in RECORDS.items():
        rows = read_ods_rows(meta["dict"], meta["sheet"])
        header_i = next(i for i, row in enumerate(rows) if any("ID_variável" in cell for cell in row))
        order = 0
        for row in rows[header_i + 1 :]:
            if len(row) < 4 or not row[1].strip():
                continue
            var = row[1].strip()
            if re.fullmatch(r"CLASSE_\d{4}", var):
                continue
            official_name = re.sub(r"\s+", " ", row[2].strip())
            original_type = row[3].strip()
            labels = parse_labels(row[4] if len(row) > 4 else "")

            # O dicionário lista as 200 réplicas como uma única variável
            # ("rep1 a rep200"), mas o CSV tem colunas separadas (rep1..rep200
            # no individual e REP1..REP200 nos domicílios).
            if re.match(r"^rep1\s+a\s+rep200$", var, re.IGNORECASE):
                prefix = "rep" if record == "individuos" else "REP"
                for i in range(1, 201):
                    order += 1
                    columns.append(
                        {
                            "registro": record,
                            "ordem": str(order),
                            "var_original": f"{prefix}{i}",
                            "nome_amigavel": f"rep{i}",
                            "coluna_codigo": f"rep{i}",
                            "coluna_texto": "",
                            "tipo_original": original_type,
                            "tipo_parquet": "DOUBLE",
                            "tem_rotulos": "nao",
                            "nome_oficial": official_name,
                            "observacao": "Coluna expandida a partir de 'rep1 a rep200' no dicionário.",
                        }
                    )
                continue

            extras = EXTRA_LABELS.get(var, {})
            for code, label in extras.items():
                labels.setdefault(code, label)

            base = NAMES.get(var, var.lower())
            is_numeric = var in NUMERIC_VARS or bool(re.match(r"^rep\d+$", var))

            if is_numeric:
                col_codigo = base
                text_column = ""
                if var == "PESO" or re.match(r"^rep\d+$", var):
                    parquet_type = "DOUBLE"
                else:
                    parquet_type = NUMERIC_VARS.get(var, "BIGINT")
                has_labels = "parcial" if labels else "nao"
                note = "Variável numérica; rótulos de sentinela mantidos apenas no de-para." if labels else ""
            else:
                col_codigo = "cod_" + base
                text_column = base
                parquet_type = "VARCHAR"
                has_labels = "sim" if labels else "nao"
                note = ""

            if extras:
                codes = ", ".join(sorted(extras))
                note = (note + " " if note else "") + f"Código(s) {codes} inferido(s) do padrão do dicionário."

            order += 1
            columns.append(
                {
                    "registro": record,
                    "ordem": str(order),
                    "var_original": var,
                    "nome_amigavel": base,
                    "coluna_codigo": col_codigo,
                    "coluna_texto": text_column,
                    "tipo_original": original_type,
                    "tipo_parquet": parquet_type,
                    "tem_rotulos": has_labels,
                    "nome_oficial": official_name,
                    "observacao": note,
                }
            )

            for code, label in sorted(
                labels.items(),
                key=lambda kv: (int(kv[0]) if kv[0].isdigit() else 0, kv[0]),
            ):
                values.append(
                    {
                        "registro": record,
                        "var_original": var,
                        "codigo": code,
                        "rotulo": label,
                        "origem": "inferido" if code in extras else "dicionario",
                    }
                )

    for record in {c["registro"] for c in columns}:
        names: list[str] = []
        for c in columns:
            if c["registro"] != record:
                continue
            names.append(c["coluna_codigo"])
            if c["coluna_texto"]:
                names.append(c["coluna_texto"])
        dups = sorted({n for n in names if names.count(n) > 1})
        if dups:
            raise RuntimeError(f"Colunas duplicadas em {record}: {dups}")

    return columns, values


def write_mapping(columns: list[dict[str, str]], values: list[dict[str, str]]) -> None:
    LAYOUTS.mkdir(parents=True, exist_ok=True)
    with (LAYOUTS / "mapeamento_colunas.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(columns[0].keys()), delimiter=";", lineterminator="\n")
        w.writeheader()
        w.writerows(columns)
    with (LAYOUTS / "mapeamento_valores.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(values[0].keys()), delimiter=";", lineterminator="\n")
        w.writeheader()
        w.writerows(values)

    text_count = sum(1 for c in columns if c["coluna_texto"])
    n_num = sum(1 for c in columns if not c["coluna_texto"])
    n_inferidos = sum(1 for v in values if v["origem"] == "inferido")
    lines = [
        "# De-para dos microdados da TIC Domicílios 2025",
        "",
        "Arquivos gerados por `src/etl/tic2025.py` a partir de:",
        "",
        "- `data/layouts/TIC/tic_domicilios_2025_individuos_dicionario_de_variaveis_v1.0.ods`",
        "- `data/layouts/TIC/tic_domicilios_2025_domicilios_dicionario_de_variaveis_v1.0.ods`",
        "",
        "## Estrutura",
        "",
        "```",
        "data/",
        "  raw/TIC/              CSVs originais (não alterados)",
        "  stage/TIC/            parquet tratado com todas as colunas",
        "  layouts/TIC/          dicionários ODS e de-para",
        "```",
        "",
        "## Convenções",
        "",
        "- Nomes em português, `snake_case`, com nomes amigáveis para as variáveis-chave.",
        "- Variáveis categóricas: `cod_<atributo>` (código original) + `<atributo>` (texto).",
        "- Variáveis numéricas/IDs: apenas `<atributo>`.",
        "- Branco/vazio permanece `NULL`.",
        "- Códigos 97/98/99 recebem o rótulo do dicionário quando existir.",
        "- Códigos ausentes no dicionário recebem `Código N (sem rótulo no dicionário)`, exceto os casos inferidos do padrão do próprio dicionário (marcados como `origem=inferido` no de-para).",
        "- Sentinela numérica (`99` ou `999999999`) vira `NULL` nas variáveis de contagem.",
        "- Nenhuma coluna derivada nova é criada; variáveis derivadas da TIC são preservadas como vieram.",
        "",
        f"Total: {len(columns)} variáveis originais; {text_count} categóricas (código + texto) e {n_num} numéricas; {len(values)} rótulos ({n_inferidos} inferidos). Colunas no Parquet: {len(columns) + text_count}.",
        "",
        "## Universos e pesos",
        "",
        "- `individuos.parquet`: 24.535 registros; 1 morador selecionado por domicílio, 10+ anos; `peso_amostral` representa a população de 10+.",
        "- `domicilios.parquet`: 27.177 registros; `peso_amostral` representa domicílios.",
        "- `rep1`–`rep200` são réplicas para erro amostral.",
        "- As réplicas de indivíduos somam o mesmo total do peso; as de domicílios têm soma distinta e devem ser usadas com cautela.",
        "",
        "## Variáveis-chave",
        "",
        "| Variável original | Coluna no Parquet | Tabela | Leitura |",
        "|---|---|---|---|",
        "| `C1` | `ja_usou_internet` | indivíduos | já usou internet (alguma vez) |",
        "| `C3` | `ultimo_uso_internet` | indivíduos | último uso; `cod_ultimo_uso_internet = 1` é uso nos últimos 3 meses |",
        "| `C3J3` | `indicador_ampliado_usuario_internet` | indivíduos | indicador ampliado de usuários de Internet da TIC |",
        "| `H2` | `comprou_online_12m` | indivíduos | compra online nos últimos 12 meses |",
        "| `C8_I` | `usou_pix` | indivíduos | uso de Pix |",
        "| `C13A` | `usou_ia` | indivíduos | uso de ferramenta de IA |",
        "| `A4` | `acesso_internet` | domicílios | acesso estrito do domicílio |",
        "| `A4_COB` | `acesso_internet_ampliado` | domicílios | acesso ampliado (inclui Wi-Fi ou alguém que acessa no domicílio) |",
        "",
        "## Consulta rápida",
        "",
        "```python",
        "import duckdb",
        "duckdb.sql(\"select * from 'data/stage/TIC/individuos.parquet' limit 10\")",
        "```",
        "",
    ]
    (LAYOUTS / "DE_PARA.md").write_text("\n".join(lines), encoding="utf-8")


def q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def sql_literal(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


def build_text_case(var: str, labels: dict[str, str]) -> str:
    whens = " ".join(
        f"WHEN {q(var)} = {sql_literal(code)} THEN {sql_literal(label)}"
        for code, label in sorted(
            labels.items(),
            key=lambda kv: (int(kv[0]) if kv[0].isdigit() else 0, kv[0]),
        )
    )
    return (
        f"CASE WHEN {q(var)} IS NULL OR {q(var)} = '' THEN NULL "
        f"{whens} ELSE 'Código ' || {q(var)} || ' (sem rótulo no dicionário)' END"
    )


def convert(
    columns: list[dict[str, str]],
    values: list[dict[str, str]],
    only: set[str] | None = None,
) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    labels_by_var: dict[str, dict[str, str]] = {}
    for v in values:
        labels_by_var.setdefault(v["var_original"], {})[v["codigo"]] = v["rotulo"]

    con = duckdb.connect()
    con.execute("SET threads = 4")
    con.execute("SET memory_limit = '8GB'")
    con.execute("SET preserve_insertion_order = false")

    for record, meta in RECORDS.items():
        if only and record not in only:
            continue
        cols = [c for c in columns if c["registro"] == record]
        select_parts: list[str] = []
        for c in cols:
            var = c["var_original"]
            cod = c["coluna_codigo"]
            txt = c["coluna_texto"]
            if c["coluna_texto"]:
                select_parts.append(f"NULLIF({q(var)}, '') AS {q(cod)}")
                select_parts.append(f"{build_text_case(var, labels_by_var.get(var, {}))} AS {q(txt)}")
            elif c["tipo_parquet"] == "DOUBLE":
                select_parts.append(f"TRY_CAST(REPLACE(NULLIF({q(var)}, ''), ',', '.') AS DOUBLE) AS {q(cod)}")
            elif c["tipo_parquet"] == "BIGINT":
                expr = f"TRY_CAST(NULLIF({q(var)}, '') AS BIGINT)"
                sentinel = INT_SENTINELS.get(var)
                if sentinel is not None:
                    expr = f"NULLIF({expr}, {sentinel})"
                select_parts.append(f"{expr} AS {q(cod)}")
            else:
                select_parts.append(f"NULLIF({q(var)}, '') AS {q(cod)}")

        out_path = OUT / f"{record}.parquet"
        sql = f"""
        COPY (
            SELECT {", ".join(select_parts)}
            FROM read_csv(
                {sql_literal(str(meta["csv"]))},
                delim = ';',
                header = true,
                all_varchar = true,
                union_by_name = true
            )
        ) TO {sql_literal(str(out_path))} (
            FORMAT PARQUET,
            COMPRESSION ZSTD
        )
        """
        print(f"[{record}] convertendo {meta['csv']} -> {out_path}", flush=True)
        con.execute(sql)
        n = con.execute(f"SELECT count(*) FROM {sql_literal(str(out_path))}").fetchone()[0]
        ncols = len(con.execute(f"DESCRIBE SELECT * FROM {sql_literal(str(out_path))}").fetchall())
        print(f"[{record}] ok: {n:,} linhas, {ncols} colunas", flush=True)
    con.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mapping-only", action="store_true")
    parser.add_argument("--convert", action="store_true")
    parser.add_argument(
        "--only",
        default="",
        help="lista separada por virgula: individuos,domicilios",
    )
    args = parser.parse_args()
    if not args.mapping_only and not args.convert:
        args.mapping_only = True
        args.convert = True

    columns, values = build_mapping()
    if args.mapping_only:
        write_mapping(columns, values)
        print(f"De-para gravado em {LAYOUTS}")
        print(f"  {len(columns)} variaveis, {len(values)} rotulos")
    if args.convert:
        only = {x.strip() for x in args.only.split(",") if x.strip()} or None
        convert(columns, values, only)


if __name__ == "__main__":
    main()
