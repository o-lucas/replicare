# TIC Domicílios 2025

Base da TIC Domicílios 2025 tratada para uso no Replicare. Gerada por `src/etl/tic2025.py`.

## Estrutura

```text
data/
├── raw/TIC/                  CSVs originais (não alterados)
├── stage/TIC/                Parquet com todas as colunas
└── layouts/TIC/              este README, ODS e de-para
```

Arquivos principais:

| Arquivo | Registros | Colunas | Tamanho | Universo |
|---|---:|---:|---:|---|
| `data/stage/TIC/individuos.parquet` | 24.535 | 742 | 28 MB | 1 morador selecionado por domicílio, 10+ anos |
| `data/stage/TIC/domicilios.parquet` | 27.177 | 336 | 17 MB | domicílios |

**Volumetria:** 108 MB em 2 CSVs brutos, 44 MB em 2 Parquet e 256 KB em layouts; 51.712 registros no total (24.535 indivíduos + 27.177 domicílios).

O de-para completo está em [`DE_PARA.md`](DE_PARA.md), com colunas, rótulos, convenções e contagens.

## Convenções

- Nomes em português, `snake_case`.
- Categóricas: `cod_<atributo>` + `<atributo>`.
- Numéricas/IDs: apenas `<atributo>`.
- Branco/vazio vira `NULL`.
- Códigos 97/98/99 seguem o rótulo do dicionário quando existir.
- Códigos ausentes no dicionário recebem `Código N (sem rótulo no dicionário)`, exceto os casos inferidos e marcados como `origem=inferido` no de-para.
- Nenhuma coluna derivada nova: as variáveis derivadas da TIC são preservadas como vieram.

## Pesos

- `peso_amostral` é o peso da tabela correspondente.
- `rep1`–`rep200` são réplicas para erro amostral.
- O peso individual representa a população de 10+ anos: **185.408.635** pessoas.
- O peso de domicílios representa domicílios: **78.861.026** domicílios.
- As réplicas individuais somam o mesmo total do peso individual.
- As réplicas de domicílios somam **68.580.301**, distinta do peso de domicílios; usar com cautela.
- 18+ na TIC: **22.849** pessoas; após excluir `NS/NR` de renda, **21.356** doadores válidos.
- Nunca multiplicar o peso da TIC pelo peso do Censo.

## Variáveis-chave

| Original | Coluna no Parquet | Tabela | Leitura |
|---|---|---|---|
| `C1` | `ja_usou_internet` | indivíduos | já usou internet (alguma vez) |
| `C3` | `ultimo_uso_internet` | indivíduos | último uso; `cod_ultimo_uso_internet = 1` é uso nos últimos 3 meses |
| `C3J3` | `indicador_ampliado_usuario_internet` | indivíduos | indicador ampliado de usuários de Internet da TIC |
| `H2` | `comprou_online_12m` | indivíduos | compra online nos últimos 12 meses |
| `C8_I` | `usou_pix` | indivíduos | uso de Pix |
| `C13A` | `usou_ia` | indivíduos | uso de ferramenta de IA |
| `A4` | `acesso_internet` | domicílios | acesso estrito do domicílio |
| `A4_COB` | `acesso_internet_ampliado` | domicílios | acesso ampliado (inclui Wi-Fi ou alguém que acessa no domicílio) |

## Fonte

Microdados baixados do CETIC.br:

<https://cetic.br/pt/arquivos/domicilios/2025/individuos/>

## Limitações

- A TIC não tem município; a granularidade máxima é UF/região/área.
- A TIC individual tem **um morador selecionado por domicílio**, não um roster.
- A TIC individual não tem tamanho do domicílio; não calcula renda per capita.
- A `CLASSE_2015` é Critério Brasil 2015, não classe FGV, e não é incluída no stage da v0.2.
- A `RENDA_FAMILIAR` é renda familiar, não per capita.
- A raça da TIC diverge do Censo; calibrar antes de usar.
- O split urbano/rural por UF não coincide com o Censo.
- A TIC é transversal; não é painel.
- Uso, compra, Pix e IA são auto-relatados.

## Consulta rápida

```python
import duckdb

duckdb.sql("""
    select cod_ultimo_uso_internet, ultimo_uso_internet, count(*) n
    from 'data/stage/TIC/individuos.parquet'
    group by 1, 2
    order by n desc
""")
```
