# UI do MVP

HTML, CSS e JavaScript sem build, servidos pela FastAPI em `/` via `StaticFiles`.

## Fluxo

1. Upload da arte (dropzone horizontal) + texto do post (opcional) + contexto da oferta (opcional) + filtros em sliders com etapas.
2. Seleção de UF por regiões/estados, com mapa do Brasil sincronizado.
3. Resumo lateral (“regras de segmentação”) que acompanha o preenchimento; no hover das regiões, lista os estados selecionados.
4. `POST /api/v1/simulacoes` (a `legenda` e o `contexto_oferta` vão juntos e são persistidos).
5. Tapume branco com fases rotativas enquanto o polling de `GET /api/v1/simulacoes/{id}` acontece (2 s).
6. Ao concluir, redireciona para a **página de relatório** em `/relatorio/{id}`.
7. A página de relatório (`report.html` + `report.js`) busca a simulação pelo ID. O cabeçalho mantém apenas o kicker “Resultado”, o título “Leitura da arte” e a pílula de confiança; a UF não se repete ali, pois já aparece no resumo de filtros. A página renderiza a arte em uma caixa compacta, os parâmetros de entrada logo abaixo no mesmo card, uma voz positiva e uma negativa em balões de diálogo com avatares e assinatura regional da persona (ex.: “Homem, 25 anos · Renda 1–3 SM · Morador do RJ”), geradas por uma persona representativa, a avaliação final com as 3 notas por pilar ao lado (Confiança, Valor e Clareza), os detalhes técnicos de cobertura, estabilidade e dispersão das notas (σ) no acordeão, as objeções por barreira de compra e a base da análise (pessoas no Censo, registros TIC elegíveis, personas-vozes, cobertura e fallback). Quando a leitura é instável, aparece uma dica neutra de calibração abaixo da nota, sem banner vermelho de erro. A dica lista apenas os filtros que realmente estão em “Todas”. O bloco “Raio-X do cliente” abre com o kicker “Perfil real do seu público” e a nota de origem dos dados (Censo IBGE + TIC Domicílios), seguido de 3 atributos digitais acionáveis, faixa provável, uma dica `💡` por indicador e a composição demográfica. O diagnóstico por pilar é uma tabela única de 4 colunas (Critério, Nota, O que trava, O que já chamou atenção), com nota colorida por faixa e empilhamento no celular. O bloco “Passo a passo: 3 ajustes rápidos para fazer na arte agora” usa cartões horizontais numerados, com títulos em linguagem ME/MEI, “Na sua imagem:” (`visual_problem`) à esquerda e a caixa destacada “Como melhorar:” (`adjustment_instruction`) à direita. Os cartões seguem três dimensões distintas — oferta/condição, leitura visual e canal/ação — e a família Canal & Identificação aparece fundida em um único cartão quando identidade, atendimento e CTA coexistem. A recomendação é agnóstica de ferramenta de design; em canal, pode citar WhatsApp, @, telefone ou local. Em contexto de saúde/estética médica, os rótulos e fallbacks de preço/parcelamento trocam “valor” por “Consulte condições de avaliação” e formas de pagamento permitidas. Recarregar a URL mantém o relatório; se o processamento ainda estiver em andamento, ela continua consultando.

## Páginas

- `/` — formulário (`index.html` + `app.js`).
- `/relatorio/{id}` — relatório autocontido; a rota é servida pelo FastAPI e o ID é lido de `location.pathname` (aceita também `?id=`).

## Contrato com a API

- `uf` vazio = Brasil; lista separada por vírgula (`PE,SP`) = recorte multi-UF.
- `legenda` opcional (até 2.000 caracteres) é persistida e enviada ao LLM como contexto;
  a leitura continua sendo da arte. A UI apresenta as três lentes internas como barreiras de compra: confiança/segurança, valor/custo e clareza/atenção.
- `contexto_oferta` opcional (até 500 caracteres) informa o tipo de oferta
  (evento gratuito, venda de ingresso, produto etc.) e evita suposições do LLM.

## Demo sem chave

```bash
LLM_PROVIDER=fake
```

O banner de demonstração aparece quando `/health` informa `llm_provider=fake`. O fake não avalia a imagem.

## Fora do escopo

- autenticação;
- build/framework frontend;
- upload de vídeo/carrossel;
- uso público sem revisão da validação.
