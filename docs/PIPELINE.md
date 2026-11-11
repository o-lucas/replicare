# Pipeline de dados — Replicare v0.2

Este diretório contém o código que transforma as bases públicas em artefatos pequenos para a aplicação. Ele **não** é a aplicação.

## O que fica aqui

- `build.py`: prepara Censo e TIC e grava `censo_cells`, `tic_cells` e `tic_doadores_18m` em `data/dvry/`.
- `gate.py`: validação de cobertura, fallback e proxy.
- `__main__.py`: CLI `build` e `gate`.

## Evolução da estrutura

A estrutura desejada é:

```text
raw/      CSV bruto
stage/    Parquet tratado, com todas as colunas
dvry/     Tabelas base prontas para consulta
layouts/  dicionários, layouts e de-para
```

Censo e TIC já têm `raw/` e `stage/`; `dvry/` tem `censo_cells`, `tic_cells` e `tic_doadores_18m`. Pools, fallback, posteriores e seleção de personas são calculados em runtime pela aplicação.

## O que não fica aqui

- leitura das tabelas base para o produto;
- API e prompts/LLM;
- UI.

A API e o motor ficam em `src/api/`; a UI, em `src/web/`.

## Comandos

```bash
# gerar as tabelas base e de doadores
.venv/bin/python src/build_engine.py

# equivalem a:
PYTHONPATH=src .venv/bin/python -m pipeline build

# rodar o gate (importa o modelo runtime da aplicação)
PYTHONPATH=src .venv/bin/python -m pipeline gate
```

## Saídas

Os arquivos são gravados em `data/dvry/`:

- `censo_cells.parquet`
- `tic_cells.parquet`
- `tic_doadores_18m.parquet`
- `manifest.json`
- `gate_report.json`

O build usa DuckDB e não exige NumPy/SciPy.
