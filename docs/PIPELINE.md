# Pipeline de dados — Replicare v0.2

Código que transforma as bases públicas em artefatos pequenos para a aplicação.
Ele não faz parte do runtime e não é chamado pela API.

## Estrutura

```text
data/
  raw/      CSV bruto do IBGE e da TIC      (fora do Git)
  stage/    Parquet tratado, todas as colunas (fora do Git)
  dvry/     tabelas prontas para consulta    (versionado)
  layouts/  dicionários, layouts e de-para
```

- `build.py`: prepara Censo e TIC e grava as tabelas de `dvry/`.
- `gate.py`: valida cobertura, fallback e proxies do recorte.
- `__main__.py`: CLI `build` e `gate`.

## Comandos

```bash
# gerar as tabelas base e de doadores
.venv/bin/python src/build_engine.py

# equivalente
PYTHONPATH=src .venv/bin/python -m pipeline build

# conferir cobertura e fallback
PYTHONPATH=src .venv/bin/python -m pipeline gate
```

O build usa DuckDB e não exige NumPy/SciPy.

## Saídas em `data/dvry/`

- `censo_cells.parquet` — pesos demográficos por UF.
- `tic_cells.parquet` — agregados digitais por macrorregião.
- `tic_doadores_18m.parquet` — doadores elegíveis com pesos e estratos.
- `manifest.json` e `gate_report.json` — artefatos de build e validação.

As tabelas são pequenas e ficam versionadas para que o app rode sem depender das
bases brutas. `raw/` e `stage/` não vão para o Git.
