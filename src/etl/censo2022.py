#!/usr/bin/env python3
"""Gera o de-para oficial do Censo 2022 e converte os CSVs publicos em Parquet.

Uso:
    python src/etl/censo2022.py --mapping-only
    python src/etl/censo2022.py --convert
    python src/etl/censo2022.py --mapping-only --convert

Premissas:
- CSV bruto em data/raw/IBGE/
- Layout/dicionario em data/layouts/IBGE/
- Parquet de stage em data/stage/IBGE/
- Codigo + texto: cod_<atributo> e <atributo>
- Branco/vazio vira NULL
- 9/99 usam o rotulo exato do layout/dicionario; quando a flag tem 9 sem
  rotulo explicito, usa-se "Nao aplicavel"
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
RAW = ROOT / "data" / "raw" / "IBGE"
STAGE = ROOT / "data" / "stage" / "IBGE"
LAYOUTS = ROOT / "data" / "layouts" / "IBGE"
OUT = STAGE
LAYOUT_XLSX = LAYOUTS / "Layout Microdados CD2022 - acesso Publico.xlsx"

STAGE_LABEL = "data/stage/IBGE"
RAW_LABEL = "data/raw/IBGE"
LAYOUT_LABEL = "data/layouts/IBGE"

REGISTROS = {
    "DOMI": ("domicilios", "Domicilios"),
    "PESS": ("pessoas", "Pessoas"),
    "MORT": ("mortalidade", "Mortalidade"),
    "FAMI": ("familia", "Familia"),
}

# Nomes amigaveis em portugues. A chave e a variavel original.
NOMES = {
    # Domicilios
    "D0010": "regiao",
    "D0020": "uf",
    "D0100": "id_domicilio",
    "D0110": "peso_amostral",
    "D0120": "situacao_setor",
    "D0130": "especie_unidade_visitada",
    "D0140": "situacao_domicilio",
    "D0150": "numero_moradores",
    "D0160": "numero_criancas_0_9",
    "D0170": "sexo_responsavel",
    "D0180": "faixa_etaria_responsavel",
    "D0190": "condicao_ocupacao",
    "D0200": "tipo_domicilio",
    "D0210": "material_paredes",
    "D0220": "numero_comodos",
    "D0230": "numero_comodos_dormitorio",
    "D0240": "moradores_por_comodo_dormitorio",
    "D0250": "esgotamento_sanitario",
    "D0260": "abastecimento_agua",
    "D0270": "banheiros_uso_exclusivo",
    "D0280": "banheiros_chuveiro_vaso",
    "D0290": "acesso_rede_agua",
    "D0300": "agua_canalizada",
    "D0310": "destino_lixo",
    "D0320": "maquina_lavar_roupa",
    "D0330": "acesso_internet",
    "D0340": "ocorrencia_obito_morador",
    "D0350": "rendimento_domiciliar",
    "D0370": "total_homens_domicilio",
    "D0380": "total_mulheres_domicilio",
    "D0390": "total_moradores_deficiencia",
    "D0400": "total_adultos_deficiencia",
    "D0410": "total_criancas_deficiencia",
    # Pessoas
    "P0010": "regiao",
    "P0020": "uf",
    "P0100": "id_domicilio",
    "P0101": "numero_ordem_morador",
    "P0110": "peso_amostral",
    "P0115": "numero_ordem_familia",
    "P0120": "situacao_setor",
    "P0130": "especie_unidade_visitada",
    "P0140": "situacao_domicilio",
    "P0150": "sexo",
    "P0170": "condicao_no_domicilio",
    "P0180": "faixa_etaria",
    "P0200": "forma_declaracao_idade",
    "P0210": "cor_raca",
    "P0220": "pessoa_indigena",
    "P0230": "fala_portugues_domicilio",
    "P0240": "status_declaracao_etnia",
    "P0250": "status_declaracao_lingua_indigena",
    "P0260": "pessoa_quilombola",
    "P0270": "registro_nascimento",
    "P0280": "convivencia_conjuge",
    "P0290": "natureza_uniao",
    "P0300": "mae_mora_domicilio",
    "P0310": "pai_mora_domicilio",
    "P0320": "filhos_homens_nascidos_vivos",
    "P0330": "filhas_mulheres_nascidas_vivas",
    "P0340": "filhos_nascidos_vivos",
    "P0350": "filhos_homens_vivos",
    "P0360": "filhas_mulheres_vivas",
    "P0370": "filhos_vivos",
    "P0380": "faixa_etaria_ultimo_filho",
    "P0390": "forma_declaracao_idade_ultimo_filho",
    "P0400": "filho_nascido_12_meses",
    "P0410": "religiao",
    "P0420": "deficiencia_visual",
    "P0430": "deficiencia_auditiva",
    "P0440": "deficiencia_motora",
    "P0450": "dificuldade_pegar_objetos",
    "P0460": "deficiencia_mental_intelectual",
    "P0470": "indicador_deficiencia",
    "P0480": "local_nascimento",
    "P0490": "uf_nascimento",
    "P0520": "nacionalidade",
    "P0530": "morou_outro_municipio_pais",
    "P0540": "ano_fixacao_residencia",
    "P0550": "tempo_moradia_municipio",
    "P0560": "local_moradia_anterior",
    "P0570": "uf_moradia_anterior",
    "P0600": "local_moradia_5_anos",
    "P0610": "uf_moradia_5_anos",
    "P0640": "alfabetizacao",
    "P0650": "frequencia_escolar",
    "P0660": "curso_frequentado",
    "P0670": "ano_curso_frequentado",
    "P0680": "serie_curso_frequentado",
    "P0690": "concluiu_outro_superior",
    "P0700": "curso_mais_elevado",
    "P0710": "duracao_curso_fundamental",
    "P0720": "ultimo_ano_concluido",
    "P0730": "ultima_serie_concluida",
    "P0740": "concluiu_curso_anterior",
    "P0760": "nivel_instrucao",
    "P0770": "nivel_instrucao_2010",
    "P0780": "frequencia_escolar_adequada_idade",
    "P0790": "anos_estudo",
    "P0800": "local_estudo",
    "P0810": "uf_estudo",
    "P0840": "trabalho_remunerado_dinheiro",
    "P0850": "trabalho_remunerado_produtos",
    "P0860": "bico_atividade_ocasional",
    "P0870": "trabalho_nao_remunerado_ajuda",
    "P0880": "afastamento_temporario_trabalho",
    "P0890": "trabalho_producao_alimentacao",
    "P0900": "quantidade_trabalhos",
    "P0910": "pessoa_10_anos_ou_mais",
    "P0920": "pessoa_14_anos_ou_mais",
    "P0930": "pessoa_14_anos_forca_trabalho",
    "P0940": "contribuinte_previdencia",
    "P0950": "pessoa_14_anos_ocupada",
    "P0960": "pessoa_10_anos_ocupada",
    "P0990": "posicao_ocupacao",
    "P1000": "carteira_trabalho_assinada",
    "P1010": "registro_cnpj",
    "P1020": "posicao_ocupacao_detalhada",
    "P1050": "providencia_conseguir_trabalho",
    "P1060": "disponibilidade_trabalhar",
    "P1070": "tipo_rendimento",
    "P1080": "rendimento_trabalho",
    "P1090": "recebe_outros_rendimentos",
    "P1100": "rendimento_outras_fontes",
    "P1110": "rendimento_total",
    "P1120": "local_trabalho",
    "P1130": "uf_trabalho",
    "P1160": "retorna_trabalho_casa",
    "P1170": "meio_transporte_trabalho",
    "P1180": "tempo_deslocamento_trabalho",
    "P1190": "tempo_deslocamento_minutos",
    "P1200": "diagnostico_autismo",
    "P1210": "quem_prestou_informacoes",
    "P1220": "numero_ordem_informante",
    # Familia
    "F0010": "regiao",
    "F0020": "uf",
    "F0100": "id_domicilio",
    "F0101": "numero_ordem_familia",
    "F0110": "peso_amostral",
    "F0120": "situacao_setor",
    "F0130": "especie_unidade_visitada",
    "F0140": "situacao_domicilio",
    "F0150": "identificacao_familia",
    "F0160": "numero_pessoas_familia",
    "F0170": "sexo_responsavel_familia",
    "F0180": "faixa_etaria_responsavel_familia",
    "F0190": "nivel_instrucao_responsavel_familia",
    "F0200": "cor_raca_responsavel_familia",
    "F0210": "tipologia_familia_principal",
    "F0220": "tipologia_familia_secundaria",
    "F0230": "filhos_menores_10_nao_economicamente_ativos",
    "F0240": "total_homens_familia",
    "F0250": "total_mulheres_familia",
    "F0270": "participacao_renda_familiar",
    # Mortalidade
    "M0010": "regiao",
    "M0020": "uf",
    "M0100": "id_domicilio",
    "M0101": "numero_ordem_falecido",
    "M0110": "peso_amostral",
    "M0120": "situacao_setor",
    "M0130": "especie_unidade_visitada",
    "M0140": "situacao_domicilio",
    "M0150": "ano_obito",
    "M0160": "sexo_falecido",
    "M0170": "faixa_etaria_falecido",
    # Flag sem variavel base no CSV publico
    "MP0411": "flag_imputacao_religiao_detalhada",
}

UF_VARS = ["P0490", "P0570", "P0610", "P0810", "P1130"]
UF_EXTRA = {"88": "Não sabe UF", "99": "Ignorado"}
UF_LABELS = {
    "11": "Rondônia",
    "12": "Acre",
    "13": "Amazonas",
    "14": "Roraima",
    "15": "Pará",
    "16": "Amapá",
    "17": "Tocantins",
    "21": "Maranhão",
    "22": "Piauí",
    "23": "Ceará",
    "24": "Rio Grande do Norte",
    "25": "Paraíba",
    "26": "Pernambuco",
    "27": "Alagoas",
    "28": "Sergipe",
    "29": "Bahia",
    "31": "Minas Gerais",
    "32": "Espírito Santo",
    "33": "Rio de Janeiro",
    "35": "São Paulo",
    "41": "Paraná",
    "42": "Santa Catarina",
    "43": "Rio Grande do Sul",
    "50": "Mato Grosso do Sul",
    "51": "Mato Grosso",
    "52": "Goiás",
    "53": "Distrito Federal",
    **UF_EXTRA,
}
F0220_EXTRA = {"5": "Código 5 (sem rótulo no layout)"}
F0150_EXTRA = {"11": "Código 11 (sem rótulo no layout)"}
FLAG_EXTRA = {"9": "Não aplicável"}


def parse_labels(text: str) -> dict[str, str]:
    """Extrai linhas 'codigo - rotulo' de uma celula do layout/dicionario."""
    out: dict[str, str] = {}
    for line in text.splitlines():
        m = re.match(r"^\s*(\d{1,10})\s*[-–]\s*(.+?)\s*$", line)
        if not m:
            continue
        code, label = m.group(1), re.sub(r"\s+", " ", m.group(2)).strip()
        if label:
            out[code] = label
    return out


def read_xlsx_rows(path: Path) -> dict[str, list[list[str]]]:
    """Le as 4 abas do layout publico sem depender de openpyxl."""
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    with zipfile.ZipFile(path) as z:
        shared: list[str] = []
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(ns + "si"):
            shared.append("".join(t.text or "" for t in si.iter(ns + "t")))

        def cell_value(cell) -> str:
            t = cell.get("t")
            v = cell.find(ns + "v")
            if v is None:
                return ""
            if t == "s":
                return shared[int(v.text)]
            if t == "inlineStr":
                return "".join(x.text or "" for x in cell.iter(ns + "t"))
            return v.text

        wb = ET.fromstring(z.read("xl/workbook.xml"))
        sheet_names = [s.get("name") for s in wb.iter(ns + "sheet")]
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        rel_map = {r.get("Id"): r.get("Target") for r in rels}
        rid_map = {}
        for sheet in wb.iter(ns + "sheet"):
            rid_map[sheet.get("name")] = sheet.get(
                "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
            )

        result: dict[str, list[list[str]]] = {}
        for name in sheet_names:
            target = rel_map[rid_map[name]]
            if not target.startswith("xl/"):
                target = "xl/" + target.lstrip("/")
            root = ET.fromstring(z.read(target))
            rows: list[list[str]] = []
            for row in root.iter(ns + "row"):
                vals = [cell_value(c) for c in row.findall(ns + "c")]
                if any(vals):
                    rows.append(vals)
            result[name] = rows
        return result


def build_mapping() -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    layout = read_xlsx_rows(LAYOUT_XLSX)

    layout_labels: dict[str, dict[str, str]] = {}
    for sheet in layout:
        for row in layout[sheet][2:]:
            if row and row[0]:
                layout_labels[row[0]] = parse_labels(row[1])

    # Rotulos do layout.
    valores_origem: dict[str, dict[str, str]] = {}
    all_codes: dict[str, dict[str, str]] = {}
    for var, labels in layout_labels.items():
        if labels:
            all_codes[var] = dict(labels)
            valores_origem[var] = {code: "layout" for code in labels}

    # UF: o layout publico nao repete os rotulos em P0490/P0570/P0610/P0810/P1130.
    # Os rotulos abaixo vem do dicionario oficial.
    for var in UF_VARS:
        all_codes[var] = dict(UF_LABELS)
        valores_origem[var] = {code: "dicionario" for code in UF_LABELS}

    # Codigos presentes nos dados, mas ausentes no layout/dicionario.
    for var, extra in (("F0220", F0220_EXTRA), ("F0150", F0150_EXTRA)):
        if var in all_codes:
            all_codes[var].update(extra)
            valores_origem.setdefault(var, {}).update({code: "inferido" for code in extra})

    # Flags: 9 = Nao aplicavel quando o layout so descreve 0/1.
    for sheet, (_, _) in REGISTROS.items():
        for row in layout[sheet][2:]:
            if not row or not row[0]:
                continue
            var = row[0]
            if not var.startswith(("MD", "MP", "MF", "MM")):
                continue
            all_codes.setdefault(var, {})
            if "0" not in all_codes[var]:
                all_codes[var]["0"] = "Não imputado"
                valores_origem.setdefault(var, {})["0"] = "layout"
            if "1" not in all_codes[var]:
                all_codes[var]["1"] = "Imputado"
                valores_origem.setdefault(var, {})["1"] = "layout"
            if "9" not in all_codes[var]:
                all_codes[var].update(FLAG_EXTRA)
                valores_origem.setdefault(var, {}).update({code: "inferido" for code in FLAG_EXTRA})

    colunas: list[dict[str, str]] = []
    valores: list[dict[str, str]] = []
    for sheet, (registro, _) in REGISTROS.items():
        for ordem, row in enumerate(layout[sheet][2:], start=1):
            if not row or not row[0]:
                continue
            var = row[0]
            is_flag = var.startswith(("MD", "MP", "MF", "MM"))
            if var not in NOMES and not (is_flag and var[1:] in NOMES):
                continue
            nome_oficial = re.sub(r"\s+", " ", row[1].replace("\n", " ")).strip()
            tipo_layout = (row[6] or "").strip()
            labels = all_codes.get(var, {})
            if is_flag:
                nome = NOMES.get(var) or ("flag_imputacao_" + NOMES[var[1:]])
                col_codigo = "cod_" + nome
                col_texto = nome
                tipo_parquet = "VARCHAR"
            elif labels:
                nome = NOMES[var]
                col_codigo = "cod_" + nome
                col_texto = nome
                tipo_parquet = "VARCHAR"
            else:
                nome = NOMES[var]
                col_codigo = nome
                col_texto = ""
                if tipo_layout == "N":
                    dec = int(row[5] or 0)
                    tipo_parquet = "DOUBLE" if dec > 0 else "BIGINT"
                else:
                    tipo_parquet = "VARCHAR"

            observacao = ""
            if var in ("F0220", "F0150"):
                codigo = "5" if var == "F0220" else "11"
                observacao = f"Código {codigo} presente nos dados, mas ausente no layout/dicionário; mantido como 'Código {codigo} (sem rótulo no layout)'."
            elif is_flag and "9" in labels and valores_origem.get(var, {}).get("9") == "inferido":
                observacao = (
                    "Código 9 mapeado como 'Não aplicável' (ausente no layout, consistente com as demais flags)."
                )
            elif var in UF_VARS:
                observacao = "Rótulos de UF preenchidos a partir do dicionário oficial; o layout público não os repete nesta variável."

            colunas.append(
                {
                    "registro": registro,
                    "ordem": str(ordem),
                    "var_original": var,
                    "nome_amigavel": nome,
                    "coluna_codigo": col_codigo,
                    "coluna_texto": col_texto,
                    "tipo_layout": tipo_layout,
                    "tipo_parquet": tipo_parquet,
                    "tem_rotulos": "sim" if labels else "nao",
                    "flag_imputacao": "sim" if is_flag else "nao",
                    "nome_oficial": nome_oficial,
                    "observacao": observacao,
                }
            )
            for code, label in sorted(labels.items(), key=lambda kv: (int(kv[0]) if kv[0].isdigit() else 0, kv[0])):
                valores.append(
                    {
                        "registro": registro,
                        "var_original": var,
                        "codigo": code,
                        "rotulo": label,
                        "origem": valores_origem.get(var, {}).get(code, "layout"),
                    }
                )

    # Sanidade: nomes de saida unicos por tabela.
    for registro in {c["registro"] for c in colunas}:
        nomes = []
        for c in colunas:
            if c["registro"] != registro:
                continue
            nomes.append(c["coluna_codigo"])
            if c["coluna_texto"]:
                nomes.append(c["coluna_texto"])
        dups = sorted({n for n in nomes if nomes.count(n) > 1})
        if dups:
            raise RuntimeError(f"Colunas duplicadas em {registro}: {dups}")

    return colunas, valores


def write_mapping(colunas: list[dict[str, str]], valores: list[dict[str, str]]) -> None:
    LAYOUTS.mkdir(parents=True, exist_ok=True)
    campos_col = list(colunas[0].keys())
    campos_val = list(valores[0].keys())
    with (LAYOUTS / "mapeamento_colunas.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=campos_col, delimiter=";", lineterminator="\n")
        w.writeheader()
        w.writerows(colunas)
    with (LAYOUTS / "mapeamento_valores.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=campos_val, delimiter=";", lineterminator="\n")
        w.writeheader()
        w.writerows(valores)

    n_flags = sum(1 for c in colunas if c["flag_imputacao"] == "sim")
    n_texto = sum(1 for c in colunas if c["coluna_texto"])
    lines = [
        "# De-para dos microdados do Censo Demografico 2022",
        "",
        "Arquivos gerados por `src/etl/censo2022.py` a partir de:",
        "",
        f"- `{(LAYOUT_XLSX).relative_to(ROOT)}` (layout oficial de acesso publico)",
        "- `Dicionario de Variaveis - Microdados CD2022.pdf` (rotulos de UF)",
        "",
        "## Estrutura",
        "",
        "```",
        "data/",
        "  raw/IBGE/             CSVs originais do IBGE (nao alterados)",
        "  stage/IBGE/           parquet tratado com todas as colunas",
        "  layouts/IBGE/         layout, dicionario e de-para",
        "```",
        "",
        "## Convencoes",
        "",
        "- Nomes em portugues, `snake_case`.",
        "- Variaveis categoricas: `cod_<atributo>` (codigo original) + `<atributo>` (texto).",
        "- Variaveis numericas/IDs: apenas `<atributo>`.",
        "- Flags: `cod_flag_imputacao_<atributo>` + `flag_imputacao_<atributo>`.",
        "- Branco/vazio permanece `NULL`.",
        "- Codigos 9/99 recebem o rotulo exato do layout/dicionario; nao ha regra geral de 'Ignorado'.",
        "- Flags sem 9 no layout: 9 = `Nao aplicavel` (inferido do padrao dos dados).",
        "- `F0220 = 5` e `F0150 = 11` nao existem no layout/dicionario; rotulos provisorios: `Codigo 5 (sem rotulo no layout)` e `Codigo 11 (sem rotulo no layout)`.",
        "- Nenhuma coluna derivada (sem faixas de renda, classe social, sigla de UF etc.).",
        "",
        f"Total: {len(colunas)} variaveis originais, {n_flags} flags, {n_texto} colunas de texto e {len(valores)} rotulos.",
        "",
        "## Consulta rapida",
        "",
        "```python",
        "import duckdb",
        f"duckdb.sql(\"select * from '{STAGE_LABEL}/pessoas.parquet' limit 10\")",
        "```",
        "",
    ]
    (LAYOUTS / "DE_PARA.md").write_text("\n".join(lines), encoding="utf-8")


def quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def sql_literal(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


def build_text_case(var: str, labels: dict[str, str]) -> str:
    whens = " ".join(
        f"WHEN {quote(var)} = {sql_literal(code)} THEN {sql_literal(label)}"
        for code, label in sorted(labels.items(), key=lambda kv: (int(kv[0]) if kv[0].isdigit() else 0, kv[0]))
    )
    return (
        f"CASE WHEN {quote(var)} IS NULL OR {quote(var)} = '' THEN NULL "
        f"{whens} ELSE 'Código ' || {quote(var)} || ' (sem rótulo no layout)' END"
    )


def convert(colunas: list[dict[str, str]], valores: list[dict[str, str]], only: set[str] | None = None) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    labels_by_var: dict[str, dict[str, str]] = {}
    for v in valores:
        labels_by_var.setdefault(v["var_original"], {})[v["codigo"]] = v["rotulo"]

    con = duckdb.connect()
    con.execute("SET threads = 4")
    con.execute("SET memory_limit = '8GB'")
    con.execute("SET preserve_insertion_order = false")

    for _sheet, (registro, prefixo) in REGISTROS.items():
        if only and registro not in only:
            continue
        cols = [c for c in colunas if c["registro"] == registro]
        select_parts: list[str] = []
        for c in cols:
            var = c["var_original"]
            cod = c["coluna_codigo"]
            txt = c["coluna_texto"]
            if c["flag_imputacao"] == "sim" or c["tem_rotulos"] == "sim":
                select_parts.append(f"NULLIF({quote(var)}, '') AS {quote(cod)}")
                select_parts.append(f"{build_text_case(var, labels_by_var.get(var, {}))} AS {quote(txt)}")
            elif c["tipo_parquet"] in ("BIGINT", "DOUBLE"):
                select_parts.append(f"TRY_CAST(NULLIF({quote(var)}, '') AS {c['tipo_parquet']}) AS {quote(cod)}")
            else:
                select_parts.append(f"NULLIF({quote(var)}, '') AS {quote(cod)}")

        glob = str(RAW / f"{prefixo}_*_publico.csv")
        sql = f"""
        COPY (
            SELECT {", ".join(select_parts)}
            FROM read_csv(
                {sql_literal(glob)},
                delim = ';',
                header = true,
                all_varchar = true,
                union_by_name = true
            )
        ) TO {sql_literal(str(OUT / (registro + ".parquet")))} (
            FORMAT PARQUET,
            COMPRESSION ZSTD
        )
        """
        print(f"[{registro}] convertendo {glob} -> {OUT / (registro + '.parquet')}", flush=True)
        con.execute(sql)
        n = con.execute(f"SELECT count(*) FROM {sql_literal(str(OUT / (registro + '.parquet')))}").fetchone()[0]
        print(f"[{registro}] ok: {n:,} linhas", flush=True)
    con.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mapping-only", action="store_true")
    parser.add_argument("--convert", action="store_true")
    parser.add_argument(
        "--only",
        default="",
        help="lista separada por virgula: domicilios,pessoas,familia,mortalidade",
    )
    args = parser.parse_args()
    if not args.mapping_only and not args.convert:
        args.mapping_only = True
        args.convert = True

    colunas, valores = build_mapping()
    if args.mapping_only:
        write_mapping(colunas, valores)
        print(f"De-para gravado em {LAYOUTS}")
        print(f"  {len(colunas)} variaveis, {len(valores)} rotulos")
    if args.convert:
        only = {x.strip() for x in args.only.split(",") if x.strip()} or None
        convert(colunas, valores, only)


if __name__ == "__main__":
    main()
