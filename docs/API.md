# Aplicação — Replicare

Aplicação FastAPI, com módulos **flat** na raiz de `src/api/`:

```text
src/api/
  main.py       # FastAPI app + lifespan
  config.py     # configuração por env var
  routes.py     # endpoints em português
  schemas.py    # modelos Pydantic de resposta
  model.py      # pools, fallback, posteriores, metadata, estimate e doadores
  artifacts.py  # fachada de compatibilidade para o modelo runtime
  stats.py      # Beta incompleta, quantis e intervalos
  llm.py        # interface VisionProvider + adaptador DeepSeek
  taxonomy.py   # 16 objection_id canônicos
  prompts.py    # prompts das 3 barreiras de compra (arquétipos internos) + schema no prompt
  orchestrator.py # 6 chamadas, retry, agregação, estabilidade e 5b
  medoids.py    # PAM exato ponderado e seleção de medoides
  uploads.py    # validação MIME/extensão/tamanho e imagem original
  storage.py    # SQLite WAL: simulações e chamadas LLM
  service.py    # job em background: rodar e persistir a simulação
  __init__.py   # CLI de metadata/estimate/donors
  __main__.py
```

## Escopo atual

- `GET /` — UI estática em `src/web/` (fora do pacote Python).
- `GET /relatorio/{id}` — página de relatório (`report.html`); o ID é usado por `report.js` para buscar `GET /api/v1/simulacoes/{id}`.
- `GET /health`
- `GET /api/v1/segmentos/previa`
  - query params: `uf`, `idade`, `renda_sm`, `escolaridade`, `sexo`
  - devolve `amostra_metadata` + `perfil` descritivo com IC.
- `POST /api/v1/simulacoes` (multipart, imagem + filtros + legenda/contexto opcionais).
  - `uf`: sigla (`PE`), lista separada por vírgula (`PE,SP`) ou vazio (Brasil).
  - `legenda`: texto do post, opcional, até 2.000 caracteres; é persistido e
    enviado ao LLM como contexto (não substitui a leitura visual da arte).
  - `contexto_oferta`: contexto da oferta, opcional, até 500 caracteres; é
    persistido e enviado ao LLM para distinguir, por exemplo, evento gratuito,
    venda de ingresso, produto ou serviço.
- `GET /api/v1/simulacoes/{id}` (polling; devolve `legenda`, `contexto_oferta`, `imagem.url`, `expansao` descritiva e o resultado).
  - `expansao.digital_cards` traz um card por indicador (`comprou_online`, `usou_pix`, `exclusivo_celular`) com `value` e `action_tip` determinístico; `expansao.digital_tips` mantém o mapa simples para compatibilidade.
  - Cada persona do lote segue a ordem Text-First: `persona_id`, `free_reaction`, `praise`, `objections`, `score` (último campo).
  - `resultado.agregacao.top3_geral[*]` traz `titulo` em linguagem ME/MEI, `axis`, `visual_problem` e `adjustment_instruction` quando houver ajuste correspondente. A instrução é agnóstica de ferramenta de design; em `channel`, pode citar WhatsApp, @, telefone ou local. O Top-3 global tem no máximo um item por eixo (`offer`, `visual`, `channel`); quando identidade, atendimento e CTA coexistem, eles são fundidos em um único item de canal com `family: "channel_identity"` e `merged_from`. Em contexto de saúde/estética médica, os títulos de `preco_ausente`, `preco_percebido` e `parcelamento` são normalizados para “Consulte condições de avaliação” ou “condições de pagamento permitidas”.
  - `resultado.agregacao` traz `score_std`, `score_std_global`, `score_std_label`/`consensus_label` e `low_variance_warning`; `chamadas[*].score_std` é o desvio das 12 personas da chamada; `por_arquetipo[*].score_std` cobre as duas rodadas da barreira; `score_std_global` consolida todas as personas válidas do lote. Os mesmos campos aparecem em `amostra_metadata` para auditoria.
  - Citações de personas carregam `assinatura` no formato `Sexo, idade anos · Renda faixa · UF/região`.
- `GET /api/v1/simulacoes/{id}/imagem` — serve a arte original enviada; usado pelo relatório.
- Upload original com SHA-256; SQLite WAL com `simulacoes` e `chamadas_llm`.
- UI em `src/web/`: formulário + tapume de progresso + página de relatório; sem build.
- Provedor `fake` determinístico para demo/UI sem chave (`LLM_PROVIDER=fake`).
- CLI de `metadata`, `estimate` e `donors`.
- Base do cliente LLM: `VisionProvider` + `DeepSeekVisionProvider`
  (`deepseek-flash`, Chat Completions OpenAI-compatible, imagem base64).

## O que ainda não está aqui

- validação estatística formal do gate com amostra dedicada (a inferência real já foi exercitada em ambiente de teste com quatro peças);
- validação final da UI em produção;
- SSE (hoje o polling é por `GET /simulacoes/{id}`);
- deploy.

**Fora do MVP:** autenticação. A API não deve ser exposta publicamente nesta fase.

A transformação Censo/TIC e a geração de `censo_cells`/`tic_cells` ficam em `src/pipeline`. Pools, fallback, posteriores e metadata são calculados em runtime por `model.py`.

## Rodar a API

`uvicorn` ainda não foi adicionado por decisão de escopo. Quando for aprovado:

```bash
PYTHONPATH=src uvicorn api.main:app --workers 1
```
