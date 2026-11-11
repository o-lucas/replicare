# Censo Demográfico 2022 — microdados de acesso público

## Estrutura

```text
data/
  raw/IBGE/                    CSVs originais do IBGE (8,3 GB)
  stage/IBGE/                  4 Parquet com todas as colunas (1,2 GB)
  layouts/IBGE/                dicionário, layout e de-para
```

**Volumetria:** 108 CSVs brutos (8,3 GB), 4 Parquet (1,2 GB), 36.209.490 registros no total e 478 colunas somadas entre as quatro tabelas. Os pesos somam 203.080.756 pessoas e 73.313.618 domicílios; são universos diferentes.

## Bases de stage (`data/stage/IBGE/`)

| Arquivo | Linhas | Colunas | Tamanho |
|---|---:|---:|---:|
| `domicilios.parquet` | 7.689.914 | 95 | 152 MB |
| `pessoas.parquet` | 21.538.508 | 320 | 909 MB |
| `familia.parquet` | 6.550.107 | 38 | 106 MB |
| `mortalidade.parquet` | 430.961 | 25 | 5,3 MB |
| **Total** | **36.209.490** | **478** | **1,2 GB** |

Os Parquet usam compressão ZSTD. As linhas batem com os CSVs brutos (descontando o cabeçalho de cada arquivo).

## De-para

- `data/layouts/IBGE/mapeamento_colunas.csv`: uma linha por variável original, com nome amigável, coluna de código, coluna de texto, tipo e observações.
- `data/layouts/IBGE/mapeamento_valores.csv`: uma linha por código/rotulo, com a origem do rotulo (`layout`, `dicionario` ou `inferido`).
- `DE_PARA.md`: convenções e ressalvas.
- Separador dos CSVs de de-para: `;` (UTF-8 com BOM, para abrir no Excel).

Convenção principal:

- Categóricas: `cod_<atributo>` (código original) + `<atributo>` (texto).
- Numéricas/IDs: apenas `<atributo>`.
- Flags: `cod_flag_imputacao_<atributo>` + `flag_imputacao_<atributo>`.
- Branco/vazio: `NULL`.
- Nenhuma coluna derivada.

## Chaves de ligação

- Domicílio: `id_domicilio` — presente em `Domicilios` (`D0100`), `Pessoas` (`P0100`), `Familia` (`F0100`) e `Mortalidade` (`M0100`).
- Morador: `numero_ordem_morador` (`P0101`).
- Família: `numero_ordem_familia` (`P0115`/`F0101`).
- Falecido: `numero_ordem_falecido` (`M0101`).

## Pesos: amostral e populacional

### `peso_amostral`

É o **fator de expansão oficial do IBGE**. Cada registro da amostra representa um número variável de pessoas, domicílios ou famílias. O peso não é uma contagem: ele corrige probabilidades desiguais de seleção, não-resposta e calibrações feitas pelo IBGE.

Exemplo real da base, em Rondônia, mulheres de 25 a 29 anos:

| Métrica | Valor |
|---|---:|
| Registros na amostra (`n_amostral`) | 6.579 |
| Soma dos pesos (`peso_populacional`) | 64.283 |
| Peso médio | 9,77 |

Ou seja: 6.579 mulheres amostradas representam aproximadamente **64.283 mulheres** em Rondônia nessa faixa etária. Um registro individual com peso `9,699` “vale por” cerca de 9,7 mulheres.

### `peso_populacional`

Não é uma coluna do Parquet. É o nome usado para a soma dos pesos de um grupo, segmento ou persona:

```sql
SUM(peso_amostral)
```

Em uma persona, os dois números são úteis:

| Campo | Significado |
|---|---|
| `n_amostral` | Quantidade de registros reais que sustentam a persona (suporte amostral) |
| `peso_populacional` | Quantidade estimada de pessoas que a persona representa (tamanho de mercado) |

Uma persona pode ter `peso_populacional` grande e `n_amostral` pequeno: representa muita gente, mas com pouca base amostral.

### Como calcular

**População estimada:**

```sql
SELECT SUM(peso_amostral)
FROM 'data/stage/IBGE/pessoas.parquet';
-- ~203.080.756 (população do Brasil em 2022)
```

**Percentual ponderado:**

```sql
SELECT
  100.0 * SUM(peso_amostral) FILTER (WHERE sexo = 'Feminino')
        / SUM(peso_amostral) AS percentual_feminino
FROM 'data/stage/IBGE/pessoas.parquet';
```

**Média ponderada:**

```sql
SELECT
  SUM(rendimento_total * peso_amostral) / SUM(peso_amostral) AS renda_media
FROM 'data/stage/IBGE/pessoas.parquet'
WHERE cod_faixa_etaria NOT IN ('01','02','03');
```

**Tamanho de uma persona:**

```sql
SELECT
  uf,
  faixa_etaria,
  sexo,
  COUNT(*) AS n_amostral,
  SUM(peso_amostral) AS peso_populacional
FROM 'data/stage/IBGE/pessoas.parquet'
GROUP BY 1, 2, 3;
```

**Mediana ponderada:**

```sql
WITH x AS (
  SELECT
    rendimento_total AS v,
    peso_amostral AS w,
    SUM(peso_amostral) OVER (
      ORDER BY rendimento_total
      ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cum,
    SUM(peso_amostral) OVER () AS total
  FROM 'data/stage/IBGE/pessoas.parquet'
  WHERE cod_faixa_etaria NOT IN ('01','02','03')
    AND rendimento_total IS NOT NULL
)
SELECT MIN(v) FILTER (WHERE cum >= 0.50 * total) AS mediana_ponderada
FROM x;
```

### Pesos por tabela

Cada base tem seu próprio peso:

| Base | Coluna | Universo |
|---|---|---|
| `pessoas.parquet` | `peso_amostral` (`P0110`) | Pessoas |
| `domicilios.parquet` | `peso_amostral` (`D0110`) | Domicílios |
| `familia.parquet` | `peso_amostral` (`F0110`) | Famílias |
| `mortalidade.parquet` | `peso_amostral` (`M0110`) | Óbitos |

Para distribuição de pessoas, use o peso de pessoas. Para estimar domicílios, use o peso de domicílios. A soma dos pesos de pessoas é ~203 milhões; a de domicílios, ~73 milhões — são universos diferentes.

### Cuidados

- **Não use `COUNT(*)`** para estimar população ou fazer percentuais.
- **Percentuais e médias devem ser ponderados** por `peso_amostral`.
- A função `median()` do DuckDB é **não ponderada**; para mediana ponderada, use a soma acumulada de pesos.
- Ao juntar pessoas com domicílios, use o peso de pessoas para distribuições de pessoas.
- O peso é uma estimativa: os totais podem variar levemente por arredondamentos e pelos tratamentos de confidencialidade do IBGE.

## Ressalvas

- O microdado público **não tem município**, apenas Grande Região e UF.
- Não há idade exata em número; a faixa etária é `faixa_etaria` (`P0180`).
- `F0150 = 11` (1 registro) e `F0220 = 5` (87 registros) existem nos dados, mas não no layout/dicionário. Foram mantidos como `Código 11 (sem rótulo no layout)` e `Código 5 (sem rótulo no layout)`.
- Algumas flags têm `9` sem rótulo explícito no layout; foi mapeado como `Não aplicável`, consistente com o padrão dos dados.

## Reprodução

```bash
python src/etl/censo2022.py --mapping-only
python src/etl/censo2022.py --convert
```

Para reconverter apenas uma base:

```bash
python src/etl/censo2022.py --convert --only familia
```
