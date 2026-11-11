# Roadmap — Replicare

Documento de produto e arquitetura para evoluções **não implementadas** na v0.2-MVP.

## v0.3 — Segmentos por maturidade digital

**Status:** proposta, não implementada. Depende de validação de produto e de uma nova rodada de metodologia/gate.

### Motivação

A v0.2 usa três **barreiras de compra** sobre as mesmas 12 personas:

- Confiança e segurança (`Metodico`);
- Valor e custo (`Competitivo`);
- Clareza e atenção (`Espontaneo`).

Isso é bom para diagnosticar o que trava a decisão, mas não responde “qual grupo de clientes está mais travado”. A v0.3 propõe separar:

- **segmento:** quem é o cliente;
- **barreira:** o que trava a decisão.

### Segmentos propostos

Segmentação por **maturidade digital/comercial**, usando variáveis observáveis da TIC (`f1`–`f6`) e demografia do Censo. Não é segmentação psicográfica; “cínico”, “metódico” e “impulsivo” continuam sendo barreiras/lentes, não rótulos medidos.

| Segmento | Sinais observáveis | O que costuma travar | Ação principal |
|---|---|---|---|
| **Digital comprador** | usa internet, já comprou online, usa Pix, maior habilidade digital | clareza da oferta, preço, CTA, fricção de compra | mostrar oferta, valor, condições e caminho de compra |
| **Conectado, mas cauteloso** | usa internet/redes, mas compra online pouco ou nunca; Pix baixo/ausente | confiança, identidade legal, garantia, atendimento | provar que existe, quem organiza, quem já comprou e como falar |
| **Pouco digital / celular-only** | baixa habilidade digital, uso exclusivo de celular, pouca familiaridade com compra online | legibilidade, simplicidade, canal de contato | simplificar texto, hierarquia e caminho de contato |

A regra exata de atribuição ainda precisa ser validada. Opções:

1. regras determinísticas sobre `f1`–`f6` + demografia;
2. clusters (PAM/k-means) sobre `f1`–`f6` + demografia;
3. híbrido: clusters para descoberta e regras para interpretabilidade.

**Não usar LLM para inventar o segmento de uma persona.** O segmento deve ser atribuído antes da chamada, a partir de dados observáveis.

### Arquitetura proposta

```text
Censo + TIC
  → atribuição de segmento
  → 24 personas (8 por segmento)
  → 3 barreiras × 2 rodadas = 6 chamadas
  → nota por segmento
  → nota geral ponderada pelo tamanho do segmento
```

- Cada persona recebe um campo `segmento` no prompt e no schema.
- As 3 barreiras continuam sendo avaliadas para todas as personas.
- O relatório mostra **3 cartões de segmento**, não 9 combinações.
- Cada cartão traz:
  - tamanho do segmento (% da população representada);
  - nota do segmento;
  - barreira principal;
  - o que funciona (positivos);
  - o que trava (negativos);
  - 1–2 ações prioritárias.
- A nota geral é ponderada pelo tamanho populacional do segmento, não média simples.

### Tamanho amostral

Com 12 personas, três segmentos teriam 4 personas cada. É pouco para uma nota estável.

Proposta inicial:

- **24 personas**;
- **8 por segmento**;
- 6 chamadas (3 barreiras × 2 rodadas);
- cada chamada recebe as 24 personas com o segmento identificado;
- gate de estabilidade e cobertura passa a ser calculado **por segmento**.

Custo: mais tokens por chamada, mas o número de chamadas continua 6. Se o custo for proibitivo, a alternativa é 12 personas com 4 por segmento e confiança explicitamente reduzida.

### Comentários positivos e negativos

Decisão de produto já validada e **aplicada no MVP**: **Opção B**.

Adicionar dois campos curtos por persona:

- `free_reaction` (reação espontânea em primeira pessoa);
- `praise` (ponto forte do domínio, ou `null`).

A fala negativa do destaque é derivada da evidência da objeção mais severa.

Regras:

- texto livre;
- limite curto (proposta: 180–240 caracteres por campo);
- primeira pessoa: “Achei que…”, “Gostei de…”, “Senti falta de…”;
- o relatório seleciona 2–3 comentários representativos por segmento/barreira;
- não entram na nota; são leitura qualitativa.

Esses campos já estão no schema/prompt do MVP. A v0.3 herda os campos e passa a exibi-los por segmento. A síntese por barreira/segmento deve sair **na mesma chamada** do lote. Se a qualidade for insuficiente, avaliar uma chamada separada no futuro.

### Comportamento digital no relatório

Decisão de produto já validada: **não vira filtro**.

- O comportamento digital é exibido como contexto do que foi considerado.
- Pode mostrar:
  - taxas populacionais da TIC com IC (ex.: usa internet, comprou online, usou Pix);
  - distribuição resumida entre as personas do lote.
- Não altera o sorteio, a cobertura ou o gate.
- Se no futuro o produto quiser filtrar por comportamento digital, isso será uma nova feature de segmentação/filtro, não um ajuste de UI.

### Contrato de dados proposto

Campos novos, sujeitos a validação:

```text
persona.segmento
persona.free_reaction
persona.praise

agregacao.por_segmento[segmento].nota
agregacao.por_segmento[segmento].peso_populacional
agregacao.por_segmento[segmento].barreira_principal
agregacao.por_segmento[segmento].top_positivos
agregacao.por_segmento[segmento].top_negativos
agregacao.publicavel
```

Compatibilidade:

- os nomes internos `Metodico`, `Competitivo` e `Espontaneo` podem permanecer no código;
- a UI continua usando **Confiança e segurança**, **Valor e custo** e **Clareza e atenção**;
- a v0.3 deve versionar o schema para não misturar resultados antigos e novos.

### Gate e validação

Critérios adicionais propostos:

- cobertura mínima por segmento;
- `n_eff` mínimo por segmento;
- estabilidade por segmento (Δ nota e overlap Top-3);
- número mínimo de personas por segmento;
- comparação da nota ponderada com a média simples;
- relatório de divergência Censo × TIC continua obrigatório.

### Questões abertas

1. Qual regra/cluster define cada segmento?
2. 8 personas por segmento é suficiente ou precisamos de mais?
3. Assentos iguais por segmento ou proporcionais à população?
4. Como tratar personas que não se encaixam claramente em um segmento?
5. A nota geral deve ser ponderada pela população ou ter pesos iguais por decisão de produto?
6. Qual o custo/latência aceitável para 24 personas por chamada?
7. Como validar que os segmentos são acionáveis para o microempreendedor?
8. Qual o critério de publicação quando um segmento falha no gate?

### Fora de escopo da v0.3

- psychographic labeling sem variável observável;
- filtro por “usa Pix” no formulário;
- expansão para além de N = 1.000 personas descritivas;
- validação preditiva de conversão.

## Pós-MVP / v0.4 — Highlights na mídia

**Status:** não implementado. Documentado como evolução pós-MVP; não entra no caminho crítico de publicação do MVP.

### Objetivo

Permitir que o relatório mostre marcadores sobre a arte, ligados a comentários das personas.

Exemplo:

- marcador sobre o título;
- clique abre um popup:
  - “Título poderia ser mais intuitivo”;
  - persona que falou;
  - barreira relacionada;
  - severidade e ajuste sugerido.

O valor percebido é alto, mas o risco de um marcador errado também é alto. Por isso não é feature de MVP.

### O que é fácil e o que é difícil

| Camada | Dificuldade | Risco |
|---|---|---|
| Popup e marcador sobre a imagem | Baixa | Baixo |
| Contrato de dados e agregação | Média | Médio |
| LLM devolvendo coordenadas | Média/alta | Alto |
| OCR/detecção de texto + mapeamento | Média | Médio |
| Grounding visual genérico | Alta | Alto |
| Gate de qualidade dos highlights | Média/alta | Alto se ignorado |

### Nem todo comentário é localizável

**Localizáveis:**

- título/artista;
- CTA;
- preço;
- data/local;
- logo/produtora;
- contato;
- prova social visível;
- hierarquia e legibilidade;
- foto principal.

**Não localizáveis, porque descrevem ausência:**

- falta de identificação oficial/comercial;
- falta de garantia/reembolso;
- falta de prova social;
- falta de preço;
- falta de CTA;
- falta de atendimento.

Para ausências, o correto é manter o comentário na lista, sem marcador na imagem, ou usar um marcador de “elemento ausente” fora da mídia. Não apontar para um pixel arbitrário.

### Caminhos técnicos

1. **Coordenadas diretas pela LLM**
   - mesma chamada;
   - rápido de prototipar;
   - maior risco de caixa errada, duplicada ou inventada;
   - não usar como verdade principal sem benchmark.

2. **OCR + mapeamento semântico** *(recomendado para começar)*
   - OCR encontra títulos, CTA, preço, data, contato;
   - LLM devolve o alvo semântico (`titulo`, `cta`, `preco`, `data_local`, `contato`, `logo`);
   - backend mapeia o alvo para a caixa do OCR;
   - melhor precisão para anúncios e cartazes textuais.

3. **Grounding visual**
   - detecção/segmentação de elementos visuais;
   - maior custo e complexidade;
   - fica para uma fase posterior.

### Contrato proposto

Adicionar em `Objection` ou na persona um campo opcional:

```json
"highlight": {
  "x": 0.10,
  "y": 0.20,
  "w": 0.80,
  "h": 0.10,
  "label": "título",
  "confidence": 0.78,
  "source": "ocr"
}
```

Regras:

- coordenadas normalizadas de 0 a 1, não pixels;
- validar `x + w <= 1` e `y + h <= 1`;
- campo opcional;
- highlight inválido é descartado sem derrubar a chamada inteira;
- `source` em `ocr`, `llm` ou `manual`;
- highlights não entram na nota.

### Agregação

Não exibir dezenas de marcadores. O alvo é:

- no máximo 3–5 highlights por análise;
- agrupar por `objection_id` + região aproximada;
- escolher um comentário representativo por grupo;
- usar limiar de confiança;
- se não houver localização confiável, mostrar o comentário apenas na lista.

### UI

- overlay com `position: absolute` sobre a imagem;
- posição calculada pelas coordenadas normalizadas;
- popup com comentário, persona, barreira e ajuste;
- suporte a mobile, teclado e leitores de tela;
- evitar sobreposição de marcadores;
- manter a arte legível.

### Gate e benchmark

Antes de produção:

- anotar manualmente 20–50 imagens;
- medir se o marcador caiu na região correta;
- medir duplicação e falsos positivos;
- definir critério de acerto aceitável;
- rodar como beta, com rótulo explícito;
- não bloquear o MVP atual por causa de highlights.

### Fases sugeridas

1. Protótipo offline com OCR em 20–50 imagens; sem UI de produção.
2. Mapeamento semântico para título, CTA, preço, data e contato.
3. Beta com até 3 marcadores e rótulo “beta”.
4. Expansão para elementos visuais e highlights positivos.
5. Gate de qualidade e eventual promoção a feature estável.

### Questões abertas

1. Quais elementos podem receber marcador?
2. O que fazer com objeções de ausência?
3. Quantos marcadores no máximo?
4. Highlights positivos e negativos juntos ou separados?
5. OCR local ou serviço de nuvem?
6. Qual taxa de acerto mínima para publicar?
7. A feature é gratuita ou premium?
