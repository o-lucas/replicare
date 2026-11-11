# Tabelas `dvry`

Camada de consulta do Replicare. Contém as tabelas base que o motor lê em runtime:

| Tabela | Conteúdo |
|---|---|
| `censo_cells.parquet` | Pesos demográficos do Censo por UF, sexo, idade, renda e escolaridade. |
| `tic_cells.parquet` | Agregados digitais da TIC por região, sexo, idade, renda e escolaridade. |
| `tic_doadores_18m.parquet` | 21.356 doadores elegíveis, com pesos, estrato, `f1`–`f6` e `pool_exato`. |

Pools, fallback, células UF, taxas locais e posteriores são calculados em memória pela aplicação a partir dessas tabelas. Não há `p_post.parquet`, `amostra_pools.parquet` nem `pool_indicadores.parquet`.

`manifest.json` e `gate_report.json` são artefatos de build/validação; `gate_report.json` é gerado pelo comando:

```bash
PYTHONPATH=src .venv/bin/python -m pipeline gate
```

As tabelas são pequenas e ficam versionadas temporariamente. `raw/` e `stage/` não vão para o Git.
