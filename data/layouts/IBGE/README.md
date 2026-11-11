# Censo Demográfico 2022

Base pública do IBGE usada pelo Replicare para dimensionar a população brasileira por UF, sexo, faixa etária, renda domiciliar e escolaridade.

## Estrutura

```text
data/
  raw/IBGE/                     CSVs originais do IBGE (8,3 GB)
    agregados/                  2 CSVs agregados
  stage/IBGE/                   4 Parquet com todas as colunas (1,2 GB)
  layouts/IBGE/                 este README, dicionários, layouts e de-para
    agregados/                  dicionários dos agregados
```

## Volumetria

| Item | Arquivos | Registros | Colunas | Tamanho |
|---|---:|---:|---:|---:|
| Microdados — CSV brutos | 108 | 36.209.490 | 478 (somadas as 4 tabelas) | 8,3 GB |
| Microdados — stage | 4 | 36.209.490 | 478 | 1,2 GB |
| Agregados municipais | 2 CSV + 2 dicionários | — | — | 2,0 MB |

### Tabelas tratadas

| Arquivo | Registros | Colunas | Tamanho |
|---|---:|---:|---:|
| `data/stage/IBGE/pessoas.parquet` | 21.538.508 | 320 | 909 MB |
| `data/stage/IBGE/domicilios.parquet` | 7.689.914 | 95 | 152 MB |
| `data/stage/IBGE/familia.parquet` | 6.550.107 | 38 | 106 MB |
| `data/stage/IBGE/mortalidade.parquet` | 430.961 | 25 | 5,3 MB |

### Pesos e universos

| Universo | Soma de `peso_amostral` |
|---|---:|
| Pessoas | 203.080.756 |
| Domicílios | 73.313.618 |
| Pessoas 18+ (aproximação documentada) | ~154,3 milhões |

Os pesos de pessoas e de domicílios representam universos diferentes. Para distribuições de pessoas, use o peso de `pessoas.parquet`; para estimativas de domicílios, use o peso de `domicilios.parquet`.

## Documentação detalhada

- [`MICRODADOS.md`](MICRODADOS.md): estrutura, chaves, pesos, SQL de população/percentual/média/mediana e reprodução do ETL.
- [`DE_PARA.md`](DE_PARA.md): convenções do de-para gerado por `src/etl/censo2022.py`.

## Fonte

Microdados e agregados baixados do FTP oficial do IBGE:

<https://ftp.ibge.gov.br/Censos/Censo_Demografico_2022/>

## Reprodução

```bash
python src/etl/censo2022.py --mapping-only
python src/etl/censo2022.py --convert
```

O ETL lê `data/raw/IBGE/`, usa os layouts de `data/layouts/IBGE/` e grava o stage em `data/stage/IBGE/`. As variáveis de renda domiciliar per capita (`D0360` e `F0260`) são excluídas do stage da v0.2.
