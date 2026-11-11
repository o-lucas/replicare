# Replicare

> **Snapshot público de hackathon.** Este repositório é um retrato congelado do projeto para visualização e avaliação. Ele não recebe atualizações e **não concede licença de uso, cópia, modificação ou distribuição**. Todos os direitos são reservados; veja [LICENSE](LICENSE).

## Teste sua oferta antes de gastar com anúncio

Todo pequeno negócio já viveu isso: a arte está pronta, a oferta parece boa, mas ninguém sabe se vai funcionar. A alternativa é colocar no ar e deixar o algoritmo consumir verba enquanto aprende — muitas vezes com o dinheiro de quem tem menos margem para errar.

O Replicare é um **ensaio de mercado** para micro, pequenos negócios e empreendedores. Você envia a peça, escolhe para quem quer falar e recebe uma leitura de risco antes de investir: uma nota de 0 a 10, um semáforo de confiança, as objeções que mais pesam e um plano prático de ajuste na arte e na oferta.

A plateia não é um chute. O motor combina dados oficiais do IBGE — Censo 2022 para demografia e TIC Domicílios 2025 para comportamento digital — com barreiras de compra, 1.000 personas simuladas e leitura visual por LLM. Não é um gerador genérico de personas: é uma esteira estatística que preserva a coerência do perfil e mostra quando a amostra é fraca.

**Em uma frase:** o Replicare é um ensaio de mercado barato para quem precisa decidir rápido, não tem equipe de pesquisa e quer chegar ao teste real com uma hipótese melhor.

### O que você recebe

- **Um diagnóstico antes da mídia:** nota de risco, semáforo e leitura de confiança.
- **Objeções priorizadas:** o que trava a decisão de compra em cada barreira: confiança, valor e clareza.
- **Um plano de ajuste:** mudanças concretas de clareza, prova, preço, ação e oferta.
- **Contexto do público:** quem é a plateia simulada, de onde vêm os dados e qual é o limite da estimativa.

### Para quem

- **MEIs, microempresas e pequenos lojistas** que criam as próprias peças e não têm equipe de pesquisa.
- **Social commerce, WhatsApp, Instagram, marketplaces e loja própria.**
- **Gestores de tráfego e consultores** que precisam explicar por que uma peça tem baixa propensão de conversão antes de subir campanha.

### Como funciona

1. **Você envia a arte e escolhe o público.**  
   No MVP: imagem estática e filtros de idade, renda familiar em Salário Mínimo e UF/região.

2. **O motor monta a plateia.**  
   O Censo diz quantas pessoas existem em cada perfil na UF. A TIC diz como perfis parecidos se comportam digitalmente na macrorregião.

3. **O criativo é lido por barreiras de compra.**  
   São 3 barreiras — confiança/segurança, valor/custo e clareza/atenção — com 12 personas-vozes e duas rodadas para reduzir variação. A base simulada expande 1.000 personas a partir do Censo + TIC. Internamente, os blocos continuam se chamando `Metodico`, `Competitivo` e `Espontaneo`.

4. **Você recebe o diagnóstico.**  
   Nota, semáforo, objeções e recomendações. A metodologia completa está em [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md).

### O que o MVP faz — e o que não faz

| Faz agora | Fica para depois |
|---|---|
| Imagem estática (PNG/JPG/WEBP), com legenda/contexto como apoio | Destino pós-clique, vídeo, carrossel e stories |
| Faixa etária, renda em SM e UF/região | Mais filtros e granularidade geográfica |
| 3 barreiras de compra | Benchmarks por categoria |
| 12 doadores + auditoria de medoides | Mais personas e experimentos |
| Censo 2022 + TIC 2025 | PNAD, POF e outras bases de consumo |
| Nota e objeções heurísticas | Calibração com conversão real |

O MVP é deliberadamente enxuto para provar o valor central: **entregar uma leitura útil antes do gasto**. Não é uma garantia de conversão; é uma hipótese melhor para testar.

### Dados e credibilidade

- **Demografia:** Censo Demográfico 2022, por UF — fonte: IBGE.
- **Comportamento digital:** TIC Domicílios 2025, por macrorregião — fonte: Cetic.br/NIC.br.
- **Documentação das bases:** [`data/layouts/README.md`](data/layouts/README.md).
- **Metodologia, glossário, fallback, prior e limitações:** [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md).

O motor não consulta o IBGE em runtime. Ele usa artefatos pequenos e versionados em `data/dvry/`.

**Licença dos dados:** a licença deste repositório cobre apenas o código e a documentação originais do Replicare. Dados, dicionários e layouts de terceiros (IBGE e Cetic.br/NIC.br) permanecem sujeitos aos seus próprios termos e exigências de atribuição. Consulte [`data/layouts/`](data/layouts/) antes de reutilizar esses materiais.

### Arquitetura de alto nível

```mermaid
flowchart LR
    A["Arte + público"] --> B["API FastAPI"]
    B --> C["Motor local<br/>Censo + TIC<br/>DuckDB"]
    C --> D["12 personas<br/>3 barreiras"]
    D --> E["6 chamadas LLM<br/>2 rodadas"]
    E --> F["Nota, objeções<br/>e ajustes"]
    B --> G["SQLite<br/>relatórios"]
    G --> F
```

A aplicação lê os artefatos de `data/dvry/`, calcula a amostra do recorte, chama o LLM e persiste o resultado. O código-fonte fica em `src/`: a API em `src/api/`, a UI em `src/web/` e o pipeline em `src/pipeline/`.

### Organização do repositório

| Caminho | Papel |
|---|---|
| `src/api/` | Aplicação FastAPI, leitura de artefatos, metadata e estimativas. |
| `src/web/` | UI estática do MVP, servida pela própria FastAPI em `/`. |
| `src/pipeline/` | Pipeline de dados: Censo + TIC, pools, fallback, posteriores e gate. |
| `src/etl/` | Scripts de conversão Censo 2022 e TIC 2025. |
| `src/build_engine.py` | Atalho para gerar as tabelas `dvry`. |
| `data/raw/` | CSVs brutos do IBGE e da TIC. **Fora do Git.** |
| `data/stage/` | Parquet com todas as colunas. **Fora do Git.** |
| `data/layouts/` | READMEs, dicionários, layouts e de-para. |
| `data/dvry/` | Tabelas base e de doadores, pequenas, consultadas em runtime e versionadas temporariamente. |
| `storage/` | Uploads originais e SQLite local. **Fora do Git.** |
| `docs/` | Metodologia, taxonomia e documentação. |

### Como rodar

```bash
# 0. instalar ambiente e ferramentas de desenvolvimento
uv sync --group dev

# 1. gerar as tabelas base
.venv/bin/python src/build_engine.py

# 2. ver a confiança de um recorte
PYTHONPATH=src .venv/bin/python -m api metadata --uf PE

# 3. estimar uma taxa descritiva
PYTHONPATH=src .venv/bin/python -m api estimate --uf PE --indicador usa_internet

# 3b. selecionar os doadores de um recorte
PYTHONPATH=src .venv/bin/python -m api donors --uf PE --seed dev

# 4. rodar o gate de dados
PYTHONPATH=src .venv/bin/python -m pipeline gate

# 5. rodar testes, lint e cobertura
PYTHONPATH=src .venv/bin/pytest -q -W error
.venv/bin/ruff check .
.venv/bin/ruff format --check .
PYTHONPATH=src .venv/bin/pytest -q --cov --cov-report=term-missing
```

### API

A API já cobre o fluxo de simulação:

- `GET /` — UI do MVP (HTML/CSS/JS, sem build);
- `GET /health`
- `GET /api/v1/segmentos/previa?uf=PE`
  - filtros: `idade`, `renda_sm`, `escolaridade`, `sexo`
  - devolve `amostra_metadata` e perfil descritivo com intervalo de confiança.
- `POST /api/v1/simulacoes`
  - `multipart/form-data`;
  - `imagem`: JPEG, PNG, WebP ou GIF, até 10 MiB;
  - `uf` e filtros opcionais (`idade`, `renda_sm`, `escolaridade`, `sexo`);
  - `legenda` e `contexto_oferta` opcionais;
  - `audit_medoids=true` liga a auditoria 1:1 dos 4 medoides;
  - devolve `202` com `simulacao_id`, `status=processando` e SHA-256 da imagem.
- `GET /api/v1/simulacoes/{simulacao_id}`
  - polling do status (`processando`, `concluida`, `erro`);
  - quando concluída, devolve `resultado` com nota, Top-3, estabilidade e, se ligada, contaminação 5b.

A imagem original é preservada em `storage/uploads/` com o SHA-256 no nome; não há conversão para WebP. Metadados e chamadas LLM ficam em `storage/replicare.sqlite3` (WAL).

A UI em `src/web/` consome esse fluxo em duas páginas: o formulário em `/` (upload, filtros e tapume de progresso) e o relatório em `/relatorio/{id}` (nota, objeções, ajustes e badges de confiança). Ela não usa autenticação e não deve ser exposta publicamente nesta fase.

Para desenvolver a UI sem chave real, use o provedor determinístico:

```bash
LLM_PROVIDER=fake
```

Ele não olha a imagem e serve apenas para demonstração/teste. A UI mostra um aviso quando esse modo está ativo.

### Chaves de API (` .env `)

Copie o modelo e preencha a chave:

```bash
cp .env.example .env
# edite LLM_API_KEY
```

O `src/api/config.py` carrega o `.env` da raiz automaticamente (loader stdlib, sem dependência extra).
Variáveis já exportadas no shell têm prioridade sobre o arquivo — e o `.env` está no `.gitignore`.

| Variável | Padrão | Descrição |
|---|---|---|
| `LLM_PROVIDER` | `deepseek` | `deepseek`, `openai_compatible` ou `fake` |
| `LLM_API_KEY` / `DEEPSEEK_API_KEY` | vazio | chave do provedor (obrigatória fora do fake) |
| `LLM_BASE_URL` | `https://api.deepseek.com` | endpoint compatível com OpenAI |
| `LLM_MODEL` | `deepseek-flash` | modelo de visão |
| `LLM_TIMEOUT` | `90` | segundos por chamada |
| `REPLICARE_STORAGE_DIR` | `storage` | uploads e SQLite |
| `REPLICARE_MAX_UPLOAD_BYTES` | `10485760` | limite de upload |

Reinicie o uvicorn depois de criar ou alterar o `.env`: as variáveis são lidas no start.
Sem `.env`, dá para usar `uv run --env-file .env uvicorn api.main:app` ou exportar no shell.

Rodar a API:

```bash
uv run uvicorn api.main:app
```

### Status do MVP

O pipeline de dados, as tabelas base, a tabela de doadores, a taxonomia, o schema LLM, os prompts, o orquestrador das 6 chamadas, a agregação, PAM/medoides, o diagnóstico 5b, a metadata, a estimativa, o upload, o SQLite, o polling e a UI do MVP estão implementados. O gate de dados aprova cobertura, fallback e proxy. A inferência real multimodal já foi exercitada e calibrada em ambiente de teste com quatro peças reais (Guaraviton, ZZDINIZZ, Camarão Premium e Implante Dentário). A validação estatística formal do gate, a validação final da UI em produção e o deploy continuam pendentes.

A suavização estatística da v0.2-MVP está implementada: prior empírico de 1 nível, `Região × Sexo × Idade`, IC por quantis Beta e semáforo de 3 cores. Pools, fallback e posteriores são calculados em runtime a partir de `censo_cells` e `tic_cells`; os doadores vêm de `tic_doadores_18m`.

### Limitações conhecidas

- A nota do LLM é diagnóstica; não é uma previsão calibrada de conversão.
- O MVP avalia a arte estática; a legenda do post e o contexto da oferta são opcionais, entram apenas como contexto para o LLM e não são tratados como parte visível da arte. Destino pós-clique, checkout, marketplace, comentários reais e prints de avaliação não entram; canal e prova social são avaliados apenas pelos sinais visíveis na arte ou declarados no contexto.
- A TIC não tem resolução estadual; o comportamento digital é regional.
- A amostra pode exigir fallback; o semáforo mostra isso.
- A cobertura do lote LLM é menor que 100%; a UI precisa deixar isso claro.
- O upload, o SQLite, o polling e a UI já estão ligados; a inferência real já foi calibrada em teste, mas faltam a validação estatística formal do gate, a validação final da UI em produção e o deploy.
- A validação da imagem confere MIME, extensão e tamanho; não faz inspeção profunda de conteúdo.
- A API **não tem autenticação** nesta fase; não deve ser exposta publicamente.
- O provedor fake continua disponível para testes automatizados e demo; a inferência real já foi executada em ambiente de teste, mas o gate formal e o deploy continuam pendentes.

### Licença e uso

Copyright (c) 2026 Lucas Nascimento. **Todos os direitos reservados.**

Este snapshot público é disponibilizado apenas para visualização e avaliação. Não é concedida licença, expressa ou implícita, para usar, copiar, modificar, publicar, distribuir, sublicenciar ou vender qualquer parte do código ou da documentação original, exceto com autorização prévia por escrito do titular. Consulte [`LICENSE`](LICENSE).

### Documentação

- [Metodologia amostral](docs/METHODOLOGY.md)
- [Taxonomia de objeções](docs/TAXONOMY.md)
- [Roadmap v0.3 — segmentos por maturidade digital](docs/ROADMAP.md)
- [API](docs/API.md)
- [UI do MVP](docs/UI.md)
- [Convenção de nomes](docs/NAMING.md)
- [Layouts e dicionários](data/layouts/README.md)
- [Pipeline](docs/PIPELINE.md)
