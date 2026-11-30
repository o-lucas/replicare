![Logotipo do Replicare](logo.png)

# Replicare

> **Snapshot público para o Hack Brasil 2026.** Este repositório é um retrato congelado do projeto para visualização e avaliação. Ele não recebe atualizações e **não concede licença de uso, cópia, modificação ou distribuição**. Todos os direitos são reservados; veja [LICENSE](LICENSE).

![Fluxo do Replicare em 3 etapas: 1. Arte, 2. Personas, 3. Diagnóstico](illustration.jpeg)

**1. Arte:** o empreendedor envia a imagem da sua comunicação e escolhe o público-alvo (UF, idade, renda e demais filtros).

**2. Personas:** o sistema cruza a demografia do IBGE (Censo 2022) com hábitos digitais (TIC 2025) e monta 12 personas-vozes representativas daquele recorte.

**3. Diagnóstico:** as personas leem a arte e geram um relatório prático apontando o que trava a decisão de compra (Confiança, Valor e Clareza) antes de a imagem ir para o ar.

**Em uma frase:** o Replicare é um ensaio de mercado rápido para pequenos negócios que precisam testar uma comunicação antes de publicá-la ou impulsioná-la.

## 🔗 Acesso à demo

Para experimentar sem instalar nada, há uma versão pública de testes:

- **Landing:** [replicare.onrender.com](https://replicare.onrender.com)
- **Formulário:** [replicare.onrender.com/simulate](https://replicare.onrender.com/simulate)
- **Relatório pronto:** [exemplo já processado](https://replicare.onrender.com/relatorio/6de73de0dcc54670a7aae6681f43f6b3)
- **Usuário:** `demouser`
- **Senha:** `hackbrasil`

A landing é aberta. Ao clicar em **Testar minha arte**, o navegador abre a janela de login do gate: é só preencher o usuário e a senha acima. Cada simulação real conversa com a API da DeepSeek, por isso o formulário é protegido por essas credenciais de demonstração. O relatório pronto abre sem login, basta o link, e serve de exemplo quando não der para rodar uma simulação ao vivo. Na primeira visita, o servidor pode levar alguns segundos para responder.

## 🎯 O problema

A arte está pronta, a oferta parece boa, mas ninguém sabe se vai funcionar. A alternativa é publicar e esperar — correndo o risco de ficar no vácuo nos grupos de clientes, não ter engajamento no feed ou gastar verba de anúncio enquanto o algoritmo "aprende".

O Replicare funciona como um **painel de controle antes do clique**: uma leitura estruturada do que pode travar a venda, com base em dados oficiais em vez de intuição.

### Onde usar

- **WhatsApp e redes sociais:** descobrir se a oferta está clara para quem lê no celular.
- **Comparação de artes e preços:** rodar duas versões e ver qual gera menos atrito.
- **Mídia paga:** ajustar o criativo antes de colocar dinheiro no gerenciador de anúncios.

### O que o MVP entrega

- **Diagnóstico visual por barreira:** Confiança, Valor e Clareza.
- **Objeções priorizadas:** o que mais pesa na decisão de compra, com evidência na arte.
- **Plano prático:** mudanças concretas de texto, prova, preço ou legibilidade.
- **Contexto do público:** composição da plateia simulada, origem dos dados e confiança da amostra.

**Para quem é:** MEIs, microempresas e pequenos lojistas que criam as próprias peças; social commerce, WhatsApp, Instagram e loja própria; gestores de tráfego e consultores que precisam explicar por que uma peça tem baixa propensão de conversão.

## ⚙️ Arquitetura de alto nível

```mermaid
flowchart LR
    A["Arte + público"] --> B["API FastAPI"]
    B --> C["Motor local<br/>Censo + TIC<br/>DuckDB"]
    C --> D["12 personas<br/>3 barreiras"]
    D --> E["Leitura por LLM<br/>2 rodadas"]
    E --> F["Nota, objeções<br/>e ajustes"]
    B --> G["SQLite<br/>relatórios"]
    G --> F
```

A aplicação lê as tabelas de `data/dvry/`, calcula a amostra do recorte, chama o
provedor de visão e persiste o resultado. O código-fonte fica em `src/`: API em
`src/api/`, UI em `src/web/` e pipeline em `src/pipeline/`.

## 📊 Dados e credibilidade

- **Demografia:** Censo Demográfico 2022, por UF — IBGE.
- **Comportamento digital:** TIC Domicílios 2025, por macrorregião — Cetic.br/NIC.br.
- **Documentação das bases:** [`data/layouts/README.md`](data/layouts/README.md).
- **Metodologia, escopo e limitações:** [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md).

O motor não consulta o IBGE em runtime: usa artefatos pequenos e versionados em
`data/dvry/`. O repositório é um snapshot; não há atualização automática dos dados.

**Licença dos dados:** a licença deste repositório cobre apenas o código e a
documentação originais do Replicare. Dados, dicionários e layouts de terceiros
(IBGE e Cetic.br/NIC.br) permanecem sujeitos aos seus próprios termos e exigências
de atribuição. Consulte [`data/layouts/`](data/layouts/) antes de reutilizar.

---

## 🏃 Como rodar

Pré-requisitos: [uv](https://docs.astral.sh/uv/) e Python 3.14+.

```bash
uv sync
cp .env.example .env
# edite LLM_API_KEY
uv run uvicorn api.main:app
```

A única variável obrigatória é `LLM_API_KEY`. O provedor é DeepSeek por padrão;
modelo, endpoint e gate são fixos:

| Item | Valor |
|---|---|
| Provider | `deepseek` (padrão) ou `fake` para demo sem chave |
| Modelo | `deepseek-flash` |
| Endpoint | `https://api.deepseek.com` |
| Gate | HTTP Basic com `demouser` / `hackbrasil` |

| Variável | Descrição |
|---|---|
| `LLM_API_KEY` | chave do provedor (também aceita `DEEPSEEK_API_KEY`) |
| `LLM_PROVIDER` | opcional; `deepseek` (padrão) ou `fake` |
| `REPLICARE_STORAGE_DIR` | opcional; diretório do SQLite e uploads (no Render, use o caminho do disco persistente) |

Para demonstrar o fluxo sem chave e sem chamadas reais:

```bash
LLM_PROVIDER=fake uv run uvicorn api.main:app
```

O provedor fake não avalia a imagem.

A landing fica em `http://localhost:8000/` e é pública. O formulário fica em
`http://localhost:8000/simulate` e pede a credencial do gate. O gate é uma
credencial única e estática para o piloto — não há usuários, sessão nem rate
limit. Para exposição pública, use HTTPS. Para trocar usuário/senha, altere
`Settings` em `src/api/config.py` e faça um novo deploy.

## 📁 Organização do repositório

| Caminho | Papel |
|---|---|
| `src/api/` | Aplicação FastAPI, motor de amostragem, LLM e persistência. |
| `src/web/` | UI estática do MVP: landing em `/` e formulário em `/simulate`. |
| `src/pipeline/` | Pipeline que gera as tabelas `dvry` a partir das bases públicas. |
| `src/etl/` | Conversão dos microdados do Censo 2022 e da TIC 2025. |
| `data/dvry/` | Tabelas pequenas consultadas em runtime e versionadas. |
| `data/layouts/` | READMEs, dicionários, layouts e de-para das bases públicas. |
| `tests/` | Testes automatizados do motor, da API e da UI. |
| `docs/` | Metodologia, taxonomia, API, UI e pipeline. |

`data/raw/` e `data/stage/` ficam fora do Git; `storage/` guarda SQLite e uploads
locais e também não é versionado.

## ⚠️ Limitações conhecidas

- A nota é diagnóstica; **não é uma previsão calibrada de conversão**.
- O MVP avalia a arte estática; legenda e contexto da oferta entram apenas como
  contexto, não como parte visível da peça.
- A TIC é regional: não há comportamento digital por estado ou município.
- A amostra pode exigir fallback, e a cobertura do lote LLM pode ser menor que
  100%.
- Não há validação preditiva contra campanhas reais; a calibração existente mede
  consistência e ancoragem, não acerto de mercado.
- O gate de acesso é uma credencial de demonstração, adequada ao piloto — não a
  produção.

## 📄 Licença e uso

Copyright (c) 2026 Lucas Nascimento. **Todos os direitos reservados.**

Este snapshot público é disponibilizado apenas para visualização e avaliação. Não
é concedida licença, expressa ou implícita, para usar, copiar, modificar, publicar,
distribuir, sublicenciar ou vender qualquer parte do código ou da documentação
original, exceto com autorização prévia por escrito do titular. Consulte
[`LICENSE`](LICENSE).

## 📚 Documentação

- [Metodologia e limitações](docs/METHODOLOGY.md)
- [Taxonomia de objeções](docs/TAXONOMY.md)
- [API](docs/API.md)
- [UI do MVP](docs/UI.md)
- [Pipeline de dados](docs/PIPELINE.md)
- [Layouts e dicionários](data/layouts/README.md)
- [Tabelas `dvry`](data/dvry/README.md)
