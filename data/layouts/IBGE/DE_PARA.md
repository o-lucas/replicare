# De-para dos microdados do Censo Demografico 2022

Arquivos gerados por `src/etl/censo2022.py` a partir de:

- `data/layouts/IBGE/Layout Microdados CD2022 - acesso Publico.xlsx` (layout oficial de acesso publico)
- `Dicionario de Variaveis - Microdados CD2022.pdf` (rotulos de UF)

## Estrutura

```
data/
  raw/IBGE/             CSVs originais do IBGE (nao alterados)
  stage/IBGE/           parquet tratado com todas as colunas
  layouts/IBGE/         layout, dicionario e de-para
```

## Convencoes

- Nomes em portugues, `snake_case`.
- Variaveis categoricas: `cod_<atributo>` (codigo original) + `<atributo>` (texto).
- Variaveis numericas/IDs: apenas `<atributo>`.
- Flags: `cod_flag_imputacao_<atributo>` + `flag_imputacao_<atributo>`.
- Branco/vazio permanece `NULL`.
- Codigos 9/99 recebem o rotulo exato do layout/dicionario; nao ha regra geral de 'Ignorado'.
- Flags sem 9 no layout: 9 = `Nao aplicavel` (inferido do padrao dos dados).
- `F0220 = 5` e `F0150 = 11` nao existem no layout/dicionario; rotulos provisorios: `Codigo 5 (sem rotulo no layout)` e `Codigo 11 (sem rotulo no layout)`.
- Nenhuma coluna derivada (sem faixas de renda, classe social, sigla de UF etc.).

Total: 261 variaveis originais, 95 flags, 217 colunas de texto e 1171 rotulos.

## Consulta rapida

```python
import duckdb
duckdb.sql("select * from 'data/stage/IBGE/pessoas.parquet' limit 10")
```
