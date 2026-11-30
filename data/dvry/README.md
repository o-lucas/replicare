# Tabelas `dvry`

Dados já tratados pelo pipeline do Replicare, prontos para a aplicação consumir em runtime. Não é preciso baixar microdados nem rodar ETL para usar o sistema: basta ler estes arquivos.

O conteúdo vem de duas fontes públicas:

- **Censo 2022 (IBGE):** população por UF, sexo, faixa de idade, renda e escolaridade.
- **TIC Domicílios 2025 (Cetic.br / NIC.br):** entrevistados e indicadores de uso da internet por macrorregião, sexo, faixa de idade, renda e escolaridade.

| Arquivo | O que tem dentro |
|---|---|
| `censo_cells.parquet` | 1.944 células do Censo. Cada linha traz UF, macrorregião, sexo, faixa de idade, renda, escolaridade, o peso populacional (`w_censo`) e a contagem de pessoas (`n_censo`). |
| `tic_cells.parquet` | 357 células da TIC por macrorregião. Traz o tamanho da amostra (`n`) e os pesos e fatores de calibração (`sw`, `sw2`, `sw_f1` a `sw_f6`). É a base para estimar comportamento digital, como uso de internet, compra online e Pix. |
| `tic_doadores_18m.parquet` | 21.356 entrevistados elegíveis da TIC, com peso amostral, domicílio, morador, faixa de idade, renda, escolaridade, `pool_exato` e fatores `f1` a `f6`. É dessa base que o motor seleciona os doadores anonimizados que formam as 12 personas-vozes. |

`manifest.json` guarda a versão e os nomes das tabelas geradas. `gate_report.json` registra o resultado da última checagem de qualidade do pipeline. Os dois são apoio de build; a aplicação lê apenas os três Parquet.

Estes arquivos são gerados a partir de `data/raw/` e `data/stage/`. Só `data/dvry/` vai para o Git. Para regerar, veja [docs/PIPELINE.md](../../docs/PIPELINE.md).
