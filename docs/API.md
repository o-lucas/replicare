# API — Replicare

Aplicação FastAPI com módulos flat em `src/api/`:

```text
src/api/
  main.py         # app FastAPI + lifespan
  auth.py         # gate HTTP Basic do piloto
  config.py       # configuração por ambiente
  routes.py       # endpoints
  schemas.py      # modelos Pydantic
  model.py        # pools, fallback, posteriores e metadata
  artifacts.py    # fachada de leitura das tabelas dvry
  stats.py        # distribuições e intervalos
  llm.py          # interface de visão + adaptador DeepSeek
  taxonomy.py     # catálogo de objeções
  prompts.py      # prompts das três barreiras
  orchestrator.py # execução, agregação e estabilidade
  progress.py     # etapas públicas da simulação
  delivery.py     # entrega, ressalvas e rótulos
  capture.py      # captura das respostas cruas
  export.py       # exportação CSV do piloto
  medoids.py      # seleção de medoides
  uploads.py      # validação e armazenamento da imagem
  storage.py      # SQLite (simulações e chamadas LLM)
  service.py      # job em background
  __init__.py     # CLI de metadata/estimate/donors
  __main__.py
```

## Endpoints

| Rota | Descrição |
|---|---|
| `GET /` | Landing page pública (`src/web/index.html`). |
| `GET /simulate` | Formulário da aplicação (`simulate.html` + `app.js`). |
| `GET /relatorio/{id}` | Página pública de relatório; o ID é usado pelo `report.js`. |
| `GET /health` | Probe de saúde. |
| `GET /api/v1/segmentos/previa` | Prévia da amostra e do perfil do recorte. |
| `POST /api/v1/simulacoes` | Inicia uma análise (`multipart/form-data`). |
| `GET /api/v1/simulacoes/{id}` | Polling de status, progresso e resultado. |
| `GET /api/v1/simulacoes/{id}/imagem` | Serve a imagem original enviada. |
| `GET /docs`, `/redoc`, `/openapi.json` | Documentação interativa. |

### `GET /api/v1/segmentos/previa`

Query params: `uf`, `idade`, `renda_sm`, `escolaridade`, `sexo`. Devolve
`amostra_metadata` (cobertura e confiança) e um perfil descritivo do recorte.

### `POST /api/v1/simulacoes`

Campos: `imagem` (JPEG, PNG, WebP ou GIF, até 10 MiB), filtros do recorte,
`legenda` (opcional, até 2.000 caracteres) e `contexto_oferta` (opcional, até 500
caracteres). `uf` aceita sigla, lista separada por vírgula ou vazio (Brasil).

Responde `202` e processa em background. A imagem é validada e guardada com
SHA-256; nenhuma resposta crua do modelo é exposta pela API.

### `GET /api/v1/simulacoes/{id}`

Devolve status, `progresso` e, quando concluída, `resultado` com a leitura por
barreira, as personas-vozes, as objeções priorizadas, o Plano Prático e os
metadados de cobertura.

`progresso` segue o grafo da tela de carregamento: `recebido`, `territorio`,
`amostra`, `leitura` e `sintese`, com números agregados da amostra.

### Estados

`status`: `processando`, `concluida` ou `erro`. `entrega`: `normal`,
`com_ressalva` ou `retido`. As ressalvas são específicas por barreira.

## Autenticação

São públicas a landing (`GET /`), seu CSS (`/styles.css`), a miniatura da arte
do piloto (`/piloto-camarao.jpg`), os favicons, o probe `GET /health`, o
`report.js`, as páginas `GET /relatorio/{id}` e as leituras `GET
/api/v1/simulacoes/{id}` e `/imagem`. O ID do relatório funciona como link
compartilhável. O formulário, a prévia de segmento e a criação de simulação
exigem HTTP Basic. A credencial de demonstração é `demouser` / `hackbrasil`,
fixa no projeto (em `Settings`). O gate não implementa usuários, sessão, rate
limit nem autorização por recurso.

## Rodar

```bash
uv sync
cp .env.example .env  # preencha LLM_API_KEY
uv run uvicorn api.main:app
```

Para demo sem chave: `LLM_PROVIDER=fake uv run uvicorn api.main:app`.

A landing fica em `http://localhost:8000/` e o formulário (protegido pelo gate)
em `http://localhost:8000/simulate`. Para detalhes de UI e fluxo, consulte
[`docs/UI.md`](UI.md). O pipeline que gera as tabelas está em
[`docs/PIPELINE.md`](PIPELINE.md).
