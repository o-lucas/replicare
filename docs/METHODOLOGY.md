# Metodologia — Replicare v0.2-MVP

Este documento explica a lógica do motor em alto nível. Detalhes de
implementação não fazem parte desta visão geral; o objetivo é tornar a
abordagem auditável sem transformar a documentação em uma especificação interna.

## 1. O que o motor faz

O Replicare recebe uma arte estática e um recorte de público, monta uma plateia
sintética ancorada em dados oficiais e devolve um diagnóstico antes da publicação:
uma leitura por barreira de compra, as objeções priorizadas e um plano de ajuste.

O resultado é **diagnóstico, não previsão de conversão**. Ele não foi validado
contra CTR/CVR reais e não substitui um teste de campo.

## 2. Bases, versões e papéis

| Base | Versão | Papel | Granularidade |
|---|---|---|---|
| Censo Demográfico (IBGE) | 2022 | Composição demográfica do público | UF × sexo × idade × renda × escolaridade |
| TIC Domicílios (Cetic.br/NIC.br) | 2025 | Comportamento digital | Macrorregião × sexo × idade × renda × escolaridade |

O motor não consulta o IBGE ou a TIC em runtime. Ele usa tabelas pequenas e
versionadas em `data/dvry/`, geradas pelo pipeline a partir das bases públicas.

O Censo diz **quantas pessoas** de cada perfil existem na UF. A TIC diz **como
perfis parecidos se comportam digitalmente** na macrorregião. A UF entra apenas
na demografia; a TIC não tem resolução estadual.

## 3. Universo e recorte

- População de 18 anos ou mais.
- Filtros do MVP: UF/região, faixa etária, renda familiar em salários mínimos,
  escolaridade e sexo. Renda é uma medida relativa em SM, não poder de compra.
- Registros sem informação e respostas “NS/NR” são excluídos; os pesos são
  normalizados dentro do recorte.
- Fora do escopo: município, urbano/rural, raça, renda per capita e deflação.

## 4. Como a plateia é montada

1. O Censo define a composição do recorte: quantas pessoas existem em cada
   combinação de idade, renda, escolaridade e sexo na UF escolhida.
2. A TIC fornece o comportamento digital agregado da macrorregião para perfis
   equivalentes.
3. As duas visões são combinadas: o Censo dimensiona, a TIC caracteriza.
4. A partir dessa base, o motor seleciona doadores reais anonimizados e monta as
   12 personas-vozes que vão ler a arte. A expansão usada no relatório chega a
   1.000 personas descritivas, mas a leitura do LLM é feita nas 12 vozes.

Quando a combinação pedida não tem amostra suficiente, o motor relaxa o recorte
para faixas adjacentes e registra o fallback. A confiança do relatório reflete a
cobertura obtida; amostra fraca nunca é escondida.

## 5. Leitura da arte

A arte é lida por três barreiras de compra, cada uma com um bloco fechado de
objeções:

| Barreira | Pergunta que orienta a leitura |
|---|---|
| Confiança e segurança | Quem anuncia parece confiável e identificável? |
| Valor e custo | A oferta, o preço e as condições ficam claros? |
| Clareza e atenção | Dá para entender a oferta e agir a partir dela? |

As 12 personas-vozes são fixas dentro de uma análise e passam pelas três
barreiras em duas rodadas, totalizando seis chamadas de visão. Cada persona
devolve uma reação espontânea, um ponto forte, objeções com evidência visual e
uma nota. A agregação combina frequência e severidade das objeções.

O Plano Prático usa no máximo um ajuste por eixo (oferta, leitura visual e
canal) e só inclui o que apareceu de forma consistente entre as rodadas. Quando
não há sinal suficiente, o plano é omitido em vez de inventar um passo.

A taxonomia é fechada para manter comparabilidade entre análises. O catálogo de
objeções e os títulos em linguagem ME/MEI estão em
[`docs/TAXONOMY.md`](TAXONOMY.md).

## 6. Confiança e entrega

O relatório carrega metadados de cobertura: tamanho e efetividade da amostra,
taxa de fallback e cobertura das respostas do LLM. O semáforo resume a cobertura
da base — verde significa “amostra suficiente”, não “alta precisão”.

A entrega pode ser `normal`, `com_ressalva` ou `retido`. Ressalvas são específicas
por barreira (por exemplo, nota instável entre rodadas) e aparecem no relatório
em vez de serem escondidas.

## 7. Limitações

- A nota é diagnóstica; não é uma previsão calibrada de conversão.
- O MVP avalia a arte estática. Legenda e contexto da oferta entram apenas como
  contexto, nunca como elementos visíveis da peça.
- Destino pós-clique, checkout, comentários reais e prova social fora da imagem
  não entram na análise.
- A TIC é regional; não há comportamento digital por estado nem por município.
- A amostra pode exigir fallback, e a cobertura do lote LLM pode ser menor que
  100%; a UI precisa deixar isso explícito.
- A variabilidade do modelo é reduzida por rodadas e agregação, mas não some.
  Doze leituras não valem como 1.000 avaliações independentes.
- O resultado é imputação estatística e leitura por LLM, não experimento causal.
