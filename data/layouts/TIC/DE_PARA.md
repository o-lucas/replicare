# De-para dos microdados da TIC Domicílios 2025

Arquivos gerados por `src/etl/tic2025.py` a partir de:

- `data/layouts/TIC/tic_domicilios_2025_individuos_dicionario_de_variaveis_v1.0.ods`
- `data/layouts/TIC/tic_domicilios_2025_domicilios_dicionario_de_variaveis_v1.0.ods`

## Estrutura

```
data/
  raw/TIC/              CSVs originais (não alterados)
  stage/TIC/            parquet tratado com todas as colunas
  layouts/TIC/          dicionários ODS e de-para
```

## Convenções

- Nomes em português, `snake_case`, com nomes amigáveis para as variáveis-chave.
- Variáveis categóricas: `cod_<atributo>` (código original) + `<atributo>` (texto).
- Variáveis numéricas/IDs: apenas `<atributo>`.
- Branco/vazio permanece `NULL`.
- Códigos 97/98/99 recebem o rótulo do dicionário quando existir.
- Códigos ausentes no dicionário recebem `Código N (sem rótulo no dicionário)`, exceto os casos inferidos do padrão do próprio dicionário (marcados como `origem=inferido` no de-para).
- Sentinela numérica (`99` ou `999999999`) vira `NULL` nas variáveis de contagem.
- Nenhuma coluna derivada nova é criada; variáveis derivadas da TIC são preservadas como vieram.

Total: 745 variáveis originais; 333 categóricas (código + texto) e 412 numéricas; 1712 rótulos (16 inferidos). Colunas no Parquet: 1078.

## Universos e pesos

- `individuos.parquet`: 24.535 registros; 1 morador selecionado por domicílio, 10+ anos; `peso_amostral` representa a população de 10+.
- `domicilios.parquet`: 27.177 registros; `peso_amostral` representa domicílios.
- `rep1`–`rep200` são réplicas para erro amostral.
- As réplicas de indivíduos somam o mesmo total do peso; as de domicílios têm soma distinta e devem ser usadas com cautela.

## Variáveis-chave

| Variável original | Coluna no Parquet | Tabela | Leitura |
|---|---|---|---|
| `C1` | `ja_usou_internet` | indivíduos | já usou internet (alguma vez) |
| `C3` | `ultimo_uso_internet` | indivíduos | último uso; `cod_ultimo_uso_internet = 1` é uso nos últimos 3 meses |
| `C3J3` | `indicador_ampliado_usuario_internet` | indivíduos | indicador ampliado de usuários de Internet da TIC |
| `H2` | `comprou_online_12m` | indivíduos | compra online nos últimos 12 meses |
| `C8_I` | `usou_pix` | indivíduos | uso de Pix |
| `C13A` | `usou_ia` | indivíduos | uso de ferramenta de IA |
| `A4` | `acesso_internet` | domicílios | acesso estrito do domicílio |
| `A4_COB` | `acesso_internet_ampliado` | domicílios | acesso ampliado (inclui Wi-Fi ou alguém que acessa no domicílio) |

## Consulta rápida

```python
import duckdb
duckdb.sql("select * from 'data/stage/TIC/individuos.parquet' limit 10")
```
