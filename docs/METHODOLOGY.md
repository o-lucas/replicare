# Metodologia amostral — Replicare v0.2-MVP

Documento normativo da metodologia de personas sintéticas, fallback, suavização estatística, confiança, lote LLM e gate.

> **Status de implementação:** o núcleo estatístico, as tabelas `dvry`, a tabela de doadores, a taxonomia, os schemas, os prompts, o orquestrador das 6 chamadas, a agregação, PAM/medoides, o diagnóstico 5b, o upload validado, o SQLite, o polling e a UI do MVP estão implementados. A inferência real multimodal já está funcional e calibrada em ambiente de teste com quatro peças reais (Guaraviton, ZZDINIZZ, Camarão Premium e Implante Dentário). A validação estatística formal do gate com amostra dedicada, a validação final da UI em produção e o deploy ainda estão pendentes. O `dvry` contém `censo_cells`, `tic_cells` e `tic_doadores_18m`; pools, fallback, células UF, taxas locais e posteriores são calculados em memória pela aplicação com prior empírico de 1 nível e IC por quantis Beta.

## Decisões da v0.2-MVP

| Tema | Decisão |
|---|---|
| Prior da suavização | **Prior empírico de 1 nível**: `Região × Sexo × Idade`, `k = 8`. Sem árvore de pais. |
| IC | Quantis exatos da Beta; sem aproximação normal e sem Monte Carlo. |
| Granularidade do posterior | **Por `pool_id`**, não por `target_cell_id`. |
| Posterior | Calculado em memória por `pool_id`; sem `p_post.parquet` e sem `pool_indicadores.parquet`. |
| Semáforo | 3 cores: verde, amarelo e vermelho. |
| Taxonomia | 16 IDs fixos em [`docs/TAXONOMY.md`](TAXONOMY.md), com `identidade_legal` separado de `confianca_institucional` e `preco_ausente` separado de `preco_percebido`. |
| Métricas de UI | `fallback_pop_rate`, `n_eff_min`, `n_eff_pond`. |
| Métricas de auditoria | `fallback_cell_rate`, `proxy_escolaridade_rate` e demais campos no JSON/log. |
| Documentação | README de produto; este arquivo para a especificação técnica. |
| Doadores do LLM | Tabela, orquestrador, PAM e medoides implementados. |
| Autenticação | **Fora do MVP.** A API roda sem auth nesta fase e não deve ser exposta publicamente. |
| Execução real do LLM | **Funcional em ambiente de teste.** Contratos, prompts, orquestrador e visão multimodal exercitados em quatro peças reais; gate estatístico formal e produção pendentes. |
| Protótipo | **Legado congelado.** Não será refatorado; a UI nova consome a API. |

### Por que 1B e não Jeffreys puro

O Jeffreys puro (`Beta(0.5, 0.5)`) é simples e resolve 0%/100%, mas muda materialmente as taxas em pools pequenos. Na auditoria dos 9.720 casos binários atuais:

- a diferença média foi de **6,9 p.p.** para `n_eff < 10`;
- a diferença máxima chegou a **38,1 p.p.**;
- 1.055 casos mudaram mais de 10 p.p.

Como o produto exibirá algumas taxas descritivas, o prior de 1 nível preserva o empréstimo de informação regional sem voltar à árvore de quatro níveis. O trade-off está documentado nas limitações.

## Glossário

Este README é técnico. Se você não é estatístico, comece por aqui. O glossário não substitui as regras das seções seguintes; ele só traduz o vocabulário.

**Bases e geografia**

- **Censo 2022:** pesquisa do IBGE com a demografia da população. No Replicare, define **quantas pessoas** existem em cada perfil e em cada UF.
- **TIC Domicílios 2025:** pesquisa sobre acesso e uso de internet. No Replicare, define **como** cada perfil se comporta digitalmente, mas apenas no nível de **macrorregião**.
- **UF:** unidade da federação (estado). O Censo tem UF; a TIC não.
- **Macrorregião:** Norte, Nordeste, Sudeste, Sul e Centro-Oeste. É o nível geográfico do comportamento digital.
- **SM:** Salário Mínimo. O Censo 2022 usa R$ 1.212,00; a TIC 2025 usa R$ 1.518,00.
- **IBGE:** Instituto Brasileiro de Geografia e Estatística; produz o Censo e a PNAD.
- **FGV:** Fundação Getulio Vargas. A classe econômica da FGV usa renda domiciliar per capita; está fora da v0.2.
- **NS/NR:** “não sabe / não respondeu”. Em renda, esses registros são excluídos do pool de doadores.
- **Sem renda:** pessoa ou domicílio sem renda declarada; entra em `Até 1 SM`.

**Termos do motor**

- **CEM:** *Cell Exact Matching*. É a célula formada pela combinação exata de características (região, sexo, idade, renda e escolaridade).
- **Célula-alvo (`target_cell_id`):** o recorte que o usuário pediu, no nível da UF.
- **Pool (`pool_id`):** o grupo de doadores que o motor realmente usa. Pode ser a célula exata ou um grupo mais amplo após fallback.
- **Pool vencedor:** o primeiro pool, na ordem do fallback, que atinge `n >= 10` e `n_eff >= 5,0`.
- **`n_eff_raw`:** o `n_eff` da célula antes de qualquer fallback; serve para auditoria.
- **Doador:** registro da TIC cujo bloco de respostas digitais é copiado para a persona.
- **Vetor do doador:** todas as respostas digitais de um doador. É copiado inteiro; não sorteamos atributos separados.
- **Fallback:** relaxamento controlado da regra quando a célula exata tem pouca amostra.
- **Proxy:** usar um grupo mais amplo quando o grupo exato tem pouca amostra. Ex.: `Alta` com `Média + Alta`. O uso é marcado com `proxy_escolaridade_usado = true`; expansões de `Média`/`Baixa` ficam em `escolaridade_expandida`.
- **Peso amostral:** quantas pessoas da população aquele registro representa.
- **Peso de sorteio (`peso_sorteio`):** probabilidade normalizada de escolher um doador dentro do pool.
- **Peso de mistura (`peso_mistura` / `w_censo`):** fatia da população que cada célula representa, segundo o Censo.
- **Área:** Urbana ou Rural. Na v0.2, fica apenas no vetor do doador e no relatório de validação; **não é input da UI nem filtro de sorteio**.
- **Insuficiente:** o pool final, mesmo após todos os fallbacks, ainda tem `n < 10` ou `n_eff < 5`. A UI fica vermelha e o intervalo é amplo.

**Termos de estatística**

- **`n`:** número de registros/doadores na célula ou pool. Ex.: `n = 17`.
- **`n_eff` (tamanho efetivo):** número de doadores “equivalentes” depois de descontar o efeito dos pesos. Se todos pesam igual, `n_eff` fica perto de `n`; se um doador domina, `n_eff` cai. É mais honesto que `n` bruto.
- **Taxa (`p`):** proporção entre 0 e 1. Ex.: `p = 0,85` significa 85%.
- **IC 95% (intervalo de credibilidade):** faixa de incerteza da estimativa. Quanto mais largo, menor a confiança. Não é uma garantia de que o valor “verdadeiro” está ali; é a faixa plausível do modelo.
- **Prior (plural: priors):** ponto de partida do modelo. No Replicare, é a taxa de um grupo maior (o “pai”).
- **Posterior:** estimativa atualizada que combina a taxa local com o prior.
- **Shrinkage:** “puxão” da taxa local em direção ao prior. Serve para evitar 0% ou 100% em células pequenas.
- **`k`:** força do puxão do prior. Na v0.2-MVP, `k = 8`, com prior de `Região × Sexo × Idade`.
- **Beta-Binomial:** modelo estatístico para taxas entre 0 e 1. Não é necessário decorar a fórmula; basta saber que ele produz uma taxa posterior e um IC.
- **Pai (`parent`):** grupo mais amplo usado como prior. Ex.: a taxa de `Média + Alta` pode ser o pai de `Alta`.
- **Monte Carlo:** não é usado na v0.2-MVP; o IC é calculado por quantis exatos da Beta.
- **Medoide:** doador “típico” de um grupo, escolhido por proximidade dos demais. Serve para auditoria, não para produção.
- **PAM / K-Medoids:** algoritmo que escolhe esses doadores típicos.
- **Raking:** calibração de pesos para bater marginais conhecidas. Não é usado na v0.2; fica como alternativa futura.
- **Variância (`Var`, `σ²`):** medida de dispersão. Não é preciso calcular à mão; o motor calcula.
- **Média (`μ`):** valor médio.
- **`n_eff_pond`:** média do `n_eff` das células, ponderada pela população do Censo.
- **`n_eff_min`:** o pior `n_eff` entre as células ativas. É a trava de qualidade.
- **`fallback_pop_rate`:** fatia da **população** que dependeu de fallback.
- **`fallback_cell_rate`:** fatia das **células** que dependeu de fallback.
- **`proxy_escolaridade_rate`:** fatia da população que usou proxy de **Alta** (`Alta → Média + Alta` ou `Alta → Todas`).

**Termos de produto e tecnologia**

- **Persona sintética:** perfil construído a partir de dados populacionais; não é uma pessoa real.
- **LLM:** modelo de linguagem que lê o criativo e produz objeções e notas.
- **Arquétipos (internos):** os três blocos de decisão usados no prompt: `Metodico` (segurança/garantia), `Competitivo` (custo-benefício) e `Espontaneo` (atenção visual).
- **Barreiras de compra:** nomenclatura de produto para os arquétipos internos: `Metodico` → **Confiança e segurança**; `Competitivo` → **Valor e custo**; `Espontaneo` → **Clareza e atenção**.
- **JSON:** formato de dados em texto, com pares de chave e valor.
- **JSON Schema:** contrato que define o formato exato da resposta do LLM.
- **Gate:** conjunto de critérios de aprovação. É *fail-closed*: todos precisam passar; se um falhar, o MVP externo não é publicado.
- **CRO:** *Conversion Rate Optimization*; otimização de conversão. Não confundir com o Conselho Regional de Odontologia, cuja sigla é permitida em contexto de saúde.
- **PNAD/POF:** pesquisas do IBGE para renda, consumo e despesa; ficam fora da v0.2.

**Notação matemática**

| Símbolo | Como ler | Exemplo |
|---|---|---|
| `Σ` | soma | `Σ w_i` = soma dos pesos |
| `Σ_c` | soma sobre as células | `Σ_c w_c` = soma dos pesos das células |
| `I(condição)` | 1 se a condição é verdadeira, 0 se falsa | `I(fallback)` |
| `min` | menor valor | `n_eff_min` |
| `max` | maior valor | `max(0, x)` |
| `p` | taxa/proporção | `p = 0,85` |
| `p_hat` | taxa estimada | `p_hat = 0,85` |
| `α`, `β` | parâmetros da distribuição Beta; controlam a forma do posterior | não precisa decorar |
| `w` | peso | `w_c` = peso da célula `c` |
| `n` | contagem de registros | `n = 17` |
| `N` | expansão sintética no DuckDB | `N = 1.000` |
| `m` | doadores enviados ao LLM | `m = 12` |
| `n_eff` | tamanho efetivo | `n_eff = 6,5` |
| `W_pool` | peso populacional de um pool | `W_pool = Σ w_c` |
| `∈` | “pertence a” | `c ∈ C` |
| `|Δ|` | diferença absoluta | `|Δ nota| <= 1,0` |

> **Como ler as fórmulas:** os blocos de código das seções 7, 8, 10, 11 e 12 vêm acompanhados de um parágrafo “Em palavras”. Se a fórmula travar, leia o parágrafo; ele explica a mesma ideia sem notação.

## Sumário Metodológico: Engenharia de Personas Sintéticas (v0.2-MVP)

> **Escopo da v0.2:** personas sintéticas para o público **18+**, com **UF no Censo** e **macrorregião na TIC**. O cruzamento é uma **imputação estatística**, não um join determinístico. O perfil digital é uma estimativa condicional do estrato, não uma medição individual.

**Decisões centrais da v0.2:**

- o eixo econômico é a **faixa de renda familiar total em SM**, em **3 faixas**: `Até 1 SM`, `>1–3 SM`, `>3 SM`; a classe FGV fica fora da v0.2;
- o Censo define a **demografia da UF**; a TIC fornece o **comportamento digital da macrorregião**;
- a grade é **estática**: 5 regiões × 4 idades × 3 rendas × 3 escolaridades × 2 sexos = **360 pools teóricos**; 357 não vazios;
- o usuário pode não informar renda, sexo ou escolaridade; nesse caso, o motor usa os pesos do Censo para a mistura;
- o **vetor completo do doador** é preservado; o shrinkage bayesiano estabiliza apenas taxas agregadas, IC e contexto do LLM;
- o fallback relaxa **escolaridade → renda → idade**; a geografia digital é sempre regional;
- **área urbana/rural** não é input da v0.2; fica apenas no vetor do doador e no relatório de validação;
- a TIC é usada com **LEFT JOIN indivíduos × domicílios** por `id_domicilio`;
- o LLM roda em **lote**: 12 doadores fixos, 3 arquétipos × 2 rodadas (6 chamadas), com **4 medoides** em 12 chamadas 1:1 de auditoria;
- **proibido reponderar doadores via shrinkage**; os pesos de sorteio e de mistura são independentes.

### 1. Objetivo

O objetivo é enriquecer a persona demográfica do Censo com um **bloco de comportamento digital e comercial** proveniente da TIC Domicílios 2025, preservando a coerência interna entre as respostas e mantendo os desenhos amostrais das duas pesquisas separados.

O resultado não é uma pessoa real nem uma previsão individual. É uma **persona sintética condicional** a um conjunto de características observáveis.

### 2. Bases, versões e papéis

| Base | Versão / caminho | Papel no pipeline | Unidade / universo |
|---|---|---|---|
| Censo Demográfico — microdados | `data/stage/IBGE/pessoas.parquet` e `domicilios.parquet` | Estrutura demográfica, renda domiciliar total (per capita fora do matching), composição domiciliar | Pessoa e domicílio; amostra com peso |
| Censo Demográfico — agregado | `data/raw/IBGE/agregados/` | Dimensionamento e validação municipal/UF | Município, UF, região |
| TIC Domicílios 2025 — indivíduos | `data/stage/TIC/individuos.parquet` | Doadora do bloco digital individual | 1 morador selecionado por domicílio, 10+ anos |
| TIC Domicílios 2025 — domicílios | `data/stage/TIC/domicilios.parquet` | Acesso do lar, conexão, velocidade, preço e barreiras | Domicílio |
| PNAD Contínua / POF | Não presentes no repositório | Enriquecimento futuro de renda, consumo e despesa | — |

**Censo:** fornece a espinha dorsal — idade, sexo, raça, escolaridade, ocupação, renda domiciliar total, renda per capita, tamanho do domicílio e UF/região. O microdado público é uma **amostra com peso de expansão**; o agregado é usado para dimensionamento e conferência. A v0.2 usa a **renda domiciliar total**; a renda per capita fica fora do matching.

**TIC indivíduos:** fornece o comportamento digital — uso atual de internet, frequência, dispositivo, local de uso, atividades, e-commerce, Pix, IA, redes sociais, conteúdo consumido, habilidades digitais e barreiras.

**TIC domicílios:** fornece o contexto do lar — acesso estrito (`A4`) e ampliado (`A4_COB`), tipo de conexão, velocidade, preço e motivos de não acesso. Os dois indicadores não são equivalentes. É usada para calibrar o ambiente doméstico, não para substituir o comportamento individual.

**Dicionários:** `data/layouts/TIC/tic_domicilios_2025_domicilios_dicionario_de_variaveis_v1.0.ods` e `data/layouts/TIC/tic_domicilios_2025_individuos_dicionario_de_variaveis_v1.0.ods`. De-para completo em `data/layouts/TIC/DE_PARA.md`.

**FGV:** fora da v0.2. Não entra no matching, no schema, na UI nem no stage. A TIC também não calcula classe FGV (`CLASSE_2015` é Critério Brasil 2015). A v0.2 usa apenas faixas de renda familiar total.

### 3. Universo, unidades e pesos

- **Universo da persona:** 18+ anos na v0.2. A TIC individual cobre 10+; portanto, é filtrada para 18+ antes do pareamento. A TIC tem **22.849 pessoas de 18+**; após excluir `NS/NR` de renda, restam **21.356 doadores válidos**.
- **Censo:** o peso amostral dimensiona a população simulada. O total deve ser conferido contra o agregado.
- **TIC indivíduos:** há **1 morador selecionado por domicílio**, não um roster. O peso representa a população de 10+; as réplicas (`rep1`–`rep200`) servem para erro amostral. As réplicas individuais somam o mesmo total do `PESO`.
- **TIC domicílios:** o peso representa domicílios. As réplicas de domicílios somam cerca de 68,6M contra 78,9M do `PESO`; usar réplicas de domicílios apenas para proporções e com cautela.
- **Regra de ouro:** o peso do Censo dimensiona a persona; o peso da TIC sorteia o doador. **Nunca multiplicar os dois pesos.**

### 4. Escopo e grade final da v0.2-MVP

A v0.2 é a **especificação normativa** do spike e do MVP externo. As grades de 5 e 4 faixas foram testadas e descartadas para o MVP. A grade de 5 faixas aprovava **18,0% das células UF** e **~56–57% em nível regional**; a de 4 faixas, **59,2% em nível regional**. A grade de 3 faixas é a única que cumpre o critério de fallback como exceção: **275/357 = 77,0%** de células aprovadas e **23,0%** de fallback.

**Trade-off aceito:** `>3 SM` agrega `3–5`, `5–10` e `10+ SM`. O MVP perde a distinção entre classe média remediada e alta renda, mas ganha estabilidade. A distinção pode voltar em versão futura, não na v0.2.

| Eixo | Resolução no Censo 2022 | Resolução na TIC 2025 | Cortes |
|---|---|---|---|
| Geografia | **UF** (27) para pesos demográficos | **Macrorregião** (5) para doadores digitais | Norte, Nordeste, Sudeste, Sul, Centro-Oeste |
| Idade | 4 faixas | 4 faixas | `18–29`, `30–44`, `45–59`, `60+` |
| Renda familiar | 3 faixas em SM de 2022 (R$ 1.212) | 3 faixas em SM (`RENDA_FAMILIAR_2`) | `Até 1 SM` (inclui sem renda), `>1–3 SM`, `>3 SM` |
| Escolaridade | 3 níveis | 3 níveis (`Alta` soft) | `Baixa`, `Média`, `Alta` |
| Sexo | 2 níveis | 2 níveis | `Masculino`, `Feminino` |

**Cortes etários:**

- `18–29`: Censo = `20–24` + 40% de `15–19` + `25–29`; TIC = idade exata `18–29`.
- `30–44`: Censo = `30–34` + `35–39` + `40–44`; TIC = idade exata.
- `45–59`: Censo = `45–49` + `50–54` + `55–59`; TIC = idade exata.
- `60+`: Censo = `60–64` até `80+`; TIC = idade exata.

A aproximação `20–24 + 40% de 15–19` assume distribuição uniforme dentro de `15–19`; é uma aproximação documentada, não um dado exato.

**De-para de escolaridade:**

| Nível | Censo (`nivel_instrucao`) | TIC (`GRAU_INSTRUCAO_1`) |
|---|---|---|
| `Baixa` | Sem instrução e menos de 1 ano; fundamental incompleto; fundamental completo | Não frequentou escola; creche/pré-escola; CA; alfabetização de adultos; 1º–9º ano do fundamental; EJA fundamental |
| `Média` | Médio incompleto; médio completo | 1º e 2º ano do médio; 3º ano do médio; EJA médio |
| `Alta` | Superior incompleto; superior completo | Superior incompleto; superior completo; especialização; mestrado; doutorado |

O Censo não separa pós-graduação; ela fica em `Superior completo` e, portanto, em `Alta`.

**Grade teórica:** 5 regiões × 4 idades × 3 rendas × 3 escolaridades × 2 sexos = **360 pools regionais**. Desses, **357 são não vazios** e **3 são estruturalmente vazios**:

- `Sul / Feminino / 18–29 / Baixa / >3 SM`;
- `Nordeste / Feminino / 18–29 / Baixa / >3 SM`;
- `Norte / Feminino / 30–44 / Baixa / >3 SM`.

Essas três células não são erro: entram no fallback e aparecem no relatório do gate.

### 5. Preparação das bases, filtros e missing

**Censo 2022:**

- Filtrar pessoas para **18+**.
- Aplicar peso `0,4` às pessoas de `15–19` para construir `18–29`; as demais faixas usam os grupos de 5 anos.
- Renda: `rendimento_domiciliar` total, em reais nominais de 2022, dividida por **R$ 1.212,00**.
- `rendimento_domiciliar IS NULL`: excluir do cálculo de `w_censo` e renormalizar os pesos válidos da célula.
- `rendimento_domiciliar = 0`: alocar em `Até 1 SM`.
- Se uma célula Censo tiver `w_censo = 0` após a exclusão, ela não entra na mistura. Se todo o recorte tiver zero, usar a distribuição da UF; se a UF também tiver zero, usar a região. Registrar `censo_peso_fallback`.

**TIC 2025:**

- Filtrar indivíduos para **18+**: **22.849** pessoas.
- Excluir `RENDA_FAMILIAR_2` em `NS/NR`: restam **21.356 doadores válidos**. A taxa de exclusão e a cobertura devem ser reportadas.
- `RENDA_FAMILIAR_2 = Não tem renda`: alocar em `Até 1 SM`.
- `RENDA_FAMILIAR_2` usa o SM de 2025 (R$ 1.518,00). **Não há deflação por IPCA na v0.2.** A escolha é documentada e precisa de análise de sensibilidade no relatório.
- Fazer `LEFT JOIN` `individuos.parquet × domicilios.parquet` por `id_domicilio` **antes** do CEM, preservando `peso_amostral` individual e trazendo `A4`, `A4_COB`, tipo de conexão, velocidade e preço.
- A TIC não tem município; o comportamento digital é sempre regional.

**Área urbana/rural:** **não é input da v0.2**. O usuário escolhe idade, renda e UF/região; não escolhe Urbano/Rural. Portanto, não há filtro de área no sorteio. `area` permanece no vetor do doador e no relatório de validação, mas não entra no matching. Isso evita uma etapa órfã e a falácia ecológica de assumir que o split urbano/rural da TIC é igual ao do Censo. A regra soft fica para uma versão futura, caso a UI passe a perguntar área.

### 6. Três pesos independentes

| Peso | Origem | Uso | Regra |
|---|---|---|---|
| `peso_original` | TIC `peso_amostral` | Marginais, cobertura de NS/NR, auditoria | Nunca é alterado |
| `peso_sorteio` | TIC `peso_amostral` normalizado dentro do `pool_id` vencedor | Sorteio do doador | `Σ_{i ∈ pool} w_i = 1` |
| `peso_mistura` | Censo 2022, `w_censo` | Combinação de células-alvo | `Σ_{c ∈ C} w_c = 1` no recorte |

**Regra de ouro:** o Censo dimensiona a persona; a TIC sorteia o doador. **Nunca multiplicar os dois pesos.**

**Proibido:** reponderar doadores usando posteriores do shrinkage. O shrinkage estabiliza taxas agregadas, IC e contexto do LLM; não altera a matriz de correlação do doador. Se múltiplos indicadores gerassem pesos diferentes, o vetor deixaria de ser uma amostra coerente.

### 7. Estimador UF-Censo × Região-TIC

Para um recorte com UF `u`, região `R(u)` e filtros abertos ou fechados:

```text
p_hat(y | u, filtros) =
  Σ_c w_censo(c | u, filtros) × p_post_TIC(y | R(u), c)
```

Onde:

- `c` é a célula-alvo: `idade × renda × escolaridade × sexo`; se o usuário fixou um eixo, a soma percorre apenas os eixos abertos;
- `w_censo(c | u, filtros)` é a proporção da população 18+ da UF naquela célula, normalizada para 1;
- `p_post_TIC(y | R(u), c)` é a taxa posterior do pool doador da região, após fallback e shrinkage;
- a UF entra apenas nos pesos demográficos; o comportamento digital é regional.

> **Em palavras:** o Censo diz quantas pessoas de cada perfil existem na UF. A TIC diz como esse perfil se comporta digitalmente na região. O resultado é a média desses comportamentos, ponderada pelo tamanho de cada perfil.

**Exemplo:** se o usuário escolhe `PE`, o Censo calcula a distribuição de idade, renda, escolaridade e sexo de PE. A TIC fornece o comportamento digital do Nordeste para cada célula. O badge deve dizer:

> **Demografia: Censo 2022 (PE) · Comportamento digital: TIC 2025 (Nordeste)**

**Múltiplas células no mesmo pool:** se duas ou mais células-alvo caem no mesmo `pool_id`, agrupe primeiro:

```text
W_pool = Σ_{c → pool} w_c
p_mix = Σ_pool W_pool × p_post_pool
Var(p_mix) = Σ_pool W_pool^2 × Var(p_post_pool) + covariância residual
```

Agrupar por pool elimina exatamente a covariância entre células que usam o mesmo pool, a custo zero. A covariância residual vem de priors compartilhados no shrinkage; a v0.2 a ignora como aproximação documentada. O relatório deve informar a taxa de pools compartilhados.

### 8. Grafo determinístico de fallback

**Critério de aprovação:** uma célula ou pool passa se, simultaneamente, `n >= 10` e `n_eff >= 5,0`, com:

```text
n_eff = (Σ w)^2 / Σ w^2
```

> **Em palavras:** `n_eff` é o número de doadores “equivalentes” depois de descontar o efeito dos pesos. Se todos pesam igual, `n_eff` fica perto de `n`; se um doador domina, `n_eff` cai.

O fallback percorre os passos abaixo **na ordem exata** e para no primeiro pool que passar. A geografia é sempre `Região`; não existe fallback `UF → região` na TIC. O sexo é sempre preservado. O arquétipo **não** altera o pool; ele entra apenas no prompt do LLM.

**Passo 1 — Escolaridade** (mesma Região, Sexo, Idade e Renda):

| Escolaridade solicitada | Ordem de pools |
|---|---|
| `Alta` | `Média + Alta` → `Baixa + Média + Alta` |
| `Média` | `Baixa + Média` → `Média + Alta` → `Baixa + Média + Alta` |
| `Baixa` | `Baixa + Média` → `Baixa + Média + Alta` |

`escolaridade_expandida = true` sempre que `escolaridade_pool != escolaridade_solicitada`. Já `proxy_escolaridade_usado = true` **somente** quando a escolaridade solicitada é `Alta` e o pool é `Média + Alta` ou `Todas`. As expansões de `Média` e `Baixa` são registradas em `escolaridade_expandida`, mas não contam como proxy de Alta.

Essa separação é importante: o gate 3 mede o proxy de Alta; a taxa de expansão de escolaridade (`school_fallback_rate`) é um diagnóstico separado.

**Passo 2 — Renda** (mantendo a escolaridade colapsada do Passo 1; mesma Região, Sexo e Idade):

| Renda solicitada | Ordem de pools |
|---|---|
| `Até 1 SM` | `Até 1 + >1–3` → `Todas` |
| `>3 SM` | `>1–3 + >3` → `Todas` |
| `>1–3 SM` | `>1–3 + Até 1` → `Todas` |

**Passo 3 — Idade** (mantendo escolaridade e renda colapsadas; mesma Região e Sexo):

| Idade solicitada | Ordem de pools |
|---|---|
| `18–29` | `30–44` |
| `30–44` | `18–29` → `45–59` |
| `45–59` | `30–44` → `60+` |
| `60+` | `45–59` |

**Regra terminal:** se após o Passo 3 o pool ainda tiver `n < 10` ou `n_eff < 5,0`, gravar `resolucao = "insuficiente"`, manter o pool do Passo 3, forçar `confianca_global = "vermelho"` e exibir intervalo amplo. É proibido usar um pool minúsculo silenciosamente.

**Área na v0.2:** não há filtro de área. O usuário não escolhe Urbano/Rural, então o motor não tem “área do doador-alvo” para aplicar. A variável `area` fica no vetor do doador e no relatório de validação; `area_match` é gravado como `"not_applicable"`. A regra soft (`strict`/`pooled`) fica reservada para a v0.3, se a UI passar a perguntar área.

**Enums de fallback:**

- `nivel_fallback_escolaridade`: `nenhum`, `escolaridade_adjacente`, `todas_escolaridades`, `insuficiente`.
- `nivel_fallback_renda`: `nenhum`, `renda_adjacente`, `todas_rendas`, `insuficiente`.
- `nivel_fallback_idade`: `nenhum`, `idade_adjacente_1`, `idade_adjacente_2`, `insuficiente`.
- `resolucao`: `ok`, `fallback`, `insuficiente`.
- `area_match`: `not_applicable` na v0.2; `strict` e `pooled` ficam reservados para a v0.3.

`resolucao = "fallback"` quando houve qualquer relaxamento e o pool final passou; `resolucao = "insuficiente"` somente na regra terminal.

### 9. `dvry` mínimo e estruturas de runtime

O `dvry` guarda duas tabelas agregadas e uma tabela de doadores:

**`censo_cells.parquet`**

- Uma linha por UF × sexo × idade × renda × escolaridade.
- Campos: `cod_uf`, `cod_regiao`, `sexo`, `idade`, `renda`, `escolaridade`, `w_censo`, `n_censo`.
- É a fonte dos pesos demográficos da UF.

**`tic_cells.parquet`**

- Uma linha por região × sexo × idade × renda × escolaridade.
- Campos: `regiao_tic`, `sexo`, `idade`, `renda`, `escolaridade`, `n`, `sw`, `sw2`, `sw_f1`–`sw_f6`.
- É a fonte dos agregados digitais e do prior `Região × Sexo × Idade`.

**`tic_doadores_18m.parquet`**

- 21.356 doadores TIC 18+ com renda válida.
- Campos: `doador_id`, `id_domicilio`, `id_morador`, `peso_amostral`, `regiao_tic`, `sexo`, `idade`, `faixa_idade`, `renda_sm`, `escolaridade`, `area`, `pool_exato`, `f1`–`f6`.
- `doador_id = id_questionario`; `pool_exato` é `região|sexo|faixa_idade|renda|escolaridade`.
- Usada para sortear P01–P12 e calcular os medoides.

A aplicação monta em memória, no boot ou na primeira consulta:

| Estrutura | Conteúdo |
|---|---|
| `pools` | 360 pools exatos; 357 não vazios; 3 vazios estruturais. |
| `catalog` | 443 pools reais (360 exatos + 83 agregados de fallback). |
| `targets` | 1.944 células UF com `pool_id` vencedor, `w_censo`, `n`, `n_eff` e flags. |
| `pool_indicators` | 358 pools usados, com taxas locais, `post_*`, IC e `var_post_*`. |

**Não há `amostra_pools.parquet`, `amostra_pool_catalog.parquet`, `amostra_disponivel.parquet`, `p_post.parquet` nem `pool_indicadores.parquet` no `dvry`.** Essas estruturas existem apenas em memória.

**`pool_indicators`** tem uma linha por pool efetivamente usado:

- `pool_id`, `n`, `n_eff`;
- `p_usa_internet`, `p_comprou_online`, `p_usou_pix`, `p_domicilio_conectado`, `p_exclusivo_celular`, `media_habilidades`;
- `post_*`, `ic_low_*`, `ic_high_*`, `var_post_*` para os indicadores binários.

O `pool_id` usa as coordenadas reais do pool, não as solicitadas. Ex.: `NE|F|18-29|mais_3|Media+Alta`.

**Por que runtime:** as tabelas base são pequenas, e a montagem de pools/fallback/targets é determinística e rápida. Evita versionar tabelas derivadas e mantém uma única fonte de verdade.

**Células vazias:** as 3 células estruturais listadas na seção 4 existem no conjunto em memória; na base atual elas são resolvidas por fallback e não geram `insuficiente`.

### 10. Suavização bayesiana por pool (prior empírico de 1 nível)

O shrinkage é aplicado **somente** a taxas agregadas, IC e contexto do LLM. O vetor do doador permanece 100% intacto; os pesos de sorteio não são alterados por posteriores.

**Prior escolhido:** `Região × Sexo × Idade`, usando todos os doadores TIC 18+ válidos do estrato, independentemente de renda e escolaridade. São 5 × 2 × 4 = **40 taxas fixas por indicador**.

**Fórmula para desfechos binários:**

```text
p_local = Σ(w_i × y_i) / Σw_i
n_eff = (Σw_i)^2 / Σw_i^2

p_prior = taxa ponderada do estrato Região × Sexo × Idade

α_post = k × p_prior + n_eff × p_local
β_post = k × (1 - p_prior) + n_eff × (1 - p_local)
p_post = α_post / (α_post + β_post)
```

> **Em palavras:** a taxa local é a média dos doadores do pool. O prior é a taxa de um grupo maior — mesma região, sexo e idade. O posterior é um meio-termo: quando a amostra local é pequena, ele puxa a taxa para esse grupo; quando é grande, respeita mais a taxa local. `k = 8` define a força do puxão.

- `k = 8` na v0.2-MVP.
- **Não existe árvore de `p_parent`.** O prior é sempre o mesmo estrato de 1 nível.
- **Não existe `parent_fallback`.** Se o estrato tiver dados, a taxa existe; a TIC tem volume suficiente nesse nível.
- `p_local` e `n_eff` são calculados sobre o `pool_id` vencedor, após fallback.
- **`p_post` é calculado uma vez por pool**, não por célula-alvo.
- Os 5 indicadores binários usam Beta-Binomial; `habilidades_digitais` é contínua e entra como média descritiva.
- `p_prior` é limitado a `[1e-9, 1-1e-9]` para evitar Beta com parâmetro zero.

**Intervalo de credibilidade:**

```text
IC_95% = [
  Beta.ppf(0.025, α_post, β_post),
  Beta.ppf(0.975, α_post, β_post)
]
```

Usar **quantis exatos da Beta**. Não usar aproximação normal nem Monte Carlo. O `stats.py` já implementa a função Beta incompleta e o quantil por bisseção.

**Por que não Jeffreys puro:**

O Jeffreys puro `Beta(0.5, 0.5)` é mais simples, mas puxa pools pequenos para 50%, não para a realidade regional. Na auditoria dos 9.720 casos binários:

| Faixa de `n_eff` | Diferença média vs hierárquico | Diferença máxima |
|---|---:|---:|
| `< 10` | 6,9 p.p. | 38,1 p.p. |
| `10–20` | 4,5 p.p. | 19,7 p.p. |
| `20–50` | 1,9 p.p. | 11,0 p.p. |
| `50+` | 0,5 p.p. | 2,3 p.p. |

Como o produto exibirá algumas taxas descritivas, o prior de 1 nível é mais defensável do que Jeffreys puro. O trade-off está nas limitações.

**Limitação:** a covariância entre pools que compartilham o mesmo prior não é modelada. O IC 95% é das taxas descritivas da TIC; ele não se aplica à nota do LLM, que tem outra variância (seção 12).

### 11. `amostra_metadata` e confiança global

Para o conjunto de células-alvo ativas `C`, com `Σ w_c = 1`:

```text
n_cells_total = n_cells_ok + n_cells_fallback + n_cells_insufficient

populacao_censo_18mais = Σ_c w_censo_c

tic_registros_elegiveis = |{doadores únicos nos pools das células ativas}|
tic_populacao_representada = Σ peso_amostral dos doadores únicos

n_eff_pond = Σ_c w_c × n_eff_c
n_eff_min = min_c (n_eff_c), para w_c > 0

fallback_pop_rate = Σ_c w_c × I(resolucao_c != "ok")
fallback_cell_rate = (n_cells_fallback + n_cells_insufficient) / n_cells_total
proxy_escolaridade_rate = Σ_c w_c × I(proxy_escolaridade_usado_c == true)
school_fallback_rate = Σ_c w_c × I(escolaridade_expandida_c == true)
llm_coverage_mass = Σ_{pools com assento} W_pool
```

> **Em palavras:** `populacao_censo_18mais` é a população 18+ estimada pelo Censo para o recorte. `tic_registros_elegiveis` é o número de registros TIC únicos nos pools que atendem ao recorte; `tic_populacao_representada` é a soma dos pesos desses registros. `n_eff_pond` é a média do tamanho efetivo das células, ponderada pela população. `n_eff_min` é o pior caso. `fallback_pop_rate` é a fatia da população que precisou de fallback. `fallback_cell_rate` é a fatia das células. `proxy_escolaridade_rate` é a fatia da população em proxy de Alta; `school_fallback_rate` é a fatia em qualquer expansão de escolaridade. `llm_coverage_mass` é a fatia da população coberta pelos pools que receberam assento no lote LLM.

`n_eff_pond` é uma média ponderada, não um tamanho efetivo exato de mistura; é a métrica de UI da v0.2-MVP. `n_eff_min` é a trava de qualidade e deve ser calculado após fallback.

`n_eff_pond`, `n_eff_min` e o IC 95% valem para as **taxas descritivas da TIC** (ex.: “% que usa Pix”). Eles **não** valem para a nota 0–10 do LLM.

**Semáforo de 3 cores:**

```text
VERDE — "Boa cobertura" / "Amostra adequada":
  n_cells_insufficient == 0
  E n_eff_min >= 5,0
  E n_eff_pond >= 15,0
  E fallback_pop_rate <= 0,15

AMARELO — "Cobertura parcial com aproximação":
  n_cells_insufficient == 0
  E n_eff_min >= 5,0
  E fallback_pop_rate <= 0,35
  E não atende verde

VERMELHO — "Amostra insuficiente":
  n_cells_insufficient > 0
  OU n_eff_min < 5,0
  OU fallback_pop_rate > 0,35
```

A ordem é `if / else if`, sem buraco lógico.

**Métricas de auditoria:** `n_eff_pond`, `fallback_cell_rate` e `proxy_escolaridade_rate` continuam no JSON/log e no Gate de 7 critérios, mas não aparecem no semáforo da UI.

`llm_coverage_mass` não entra na cor da amostra, mas entra no badge e no gate de qualidade do LLM. Na base atual, a consulta nacional tem cobertura de **16,4%** (12 assentos para 360 pools); uma UF típica com 72 células fica em **~39%** (PE) a **~46%** (DF). Isso é um alerta de representatividade, não um erro de cálculo.

**Exemplo de payload:**

```json
{
  "amostra_metadata": {
    "fonte_demografica": "Censo 2022",
    "uf_demografica": "PE",
    "fonte_digital": "TIC 2025",
    "regiao_digital": "Nordeste",
    "resolucao_geografica_digital": "regiao",
    "n_cells_total": 72,
    "n_cells_ok": 63,
    "n_cells_fallback": 9,
    "n_cells_insufficient": 0,
    "n_eff_min": 5.32,
    "n_eff_pond": 42.89,
    "fallback_pop_rate": 0.029,
    "fallback_cell_rate": 0.125,
    "proxy_escolaridade_rate": 0.010,
    "school_fallback_rate": 0.029,
    "llm_coverage_mass": 0.39,
    "llm_coverage_status": "baixa",
    "confianca_global": "verde",
    "ui_badges": [
      "Demografia: Censo 2022 (PE) · Comportamento digital: TIC 2025 (Nordeste)",
      "3% da população simulada em fallback · proxy Alta 1%",
      "Cobertura do lote LLM: 39% da massa do recorte"
    ]
  }
}
```

O badge usa `fallback_pop_rate`; o relatório deve mostrar também `fallback_cell_rate` e `proxy_escolaridade_rate` para auditoria.

### 12. Lote LLM: 12 assentos, 6 chamadas e 4 medoides

**O que é `N = 100–1.000` e o que é `m = 12`**

| Camada | Papel | O que não é |
|---|---|---|
| Expansão DuckDB (`N = 1.000` no MVP) | Distribuições, taxas descritivas, exemplos de personas e auditoria de reuso | Não é avaliação do LLM; não transforma 12 leituras em 1.000 |
| Lote LLM (`m = 12`) | Leitura semântica do criativo, nota 0–10 e objeções | Não é uma amostra populacional de 1.000; não reduz a variância da TIC |

A nota do LLM tem três fontes de variância: a amostra TIC, a subamostra finita de 12 assentos e a variabilidade do próprio LLM. O IC 95% das taxas descritivas da TIC **não se aplica** à nota do LLM. A v0.2 reporta estabilidade entre rodadas e o diagnóstico de contaminação; não reporta IC completo da nota.

**Agregação da nota final**

A nota é uma média ponderada, não uma média simples dos 12. Cada assento representa seu pool:

```text
W_pool = Σ_{c → pool} w_censo
k_pool  = número de assentos do pool no lote
w_j     = W_pool / k_pool
```

Normalize `w_j` para 1 entre as personas com resposta válida na rodada. Para cada arquétipo `a` e rodada `r`:

```text
S_{a,r} = Σ_j w_j × score_{a,r,j}
```

A nota do arquétipo é a média das duas rodadas válidas:

```text
S_a = (S_{a,1} + S_{a,2}) / 2
```

Se uma rodada for inválida, usar a outra e marcar `estabilidade = "uma_rodada"`. As duas rodadas usam os mesmos 12 doadores; a média melhora robustez, mas **não** deve ser tratada como redução independente de variância.

A nota final é a média das três barreiras de compra (internamente, arquétipos), com pesos iguais:

```text
S_final = (S_metodico + S_competitivo + S_espontaneo) / 3
```

Pesos iguais porque as barreiras são **lentes de estresse**, não fatias populacionais. A nota é de aprovação: **maior = melhor**.

**Elicitação Text-First (Maier et al., 2025):** cada persona preenche, nesta ordem estrita: `persona_id`, `free_reaction`, `praise`, `objections` e só então `score`. Pedir a reação textual antes da nota reduz a regressão automática para o centro da escala e força o score a ser coerente com o que a persona acabou de escrever. O prompt inclui âncoras explícitas: 0.0–3.0 rejeição imediata; 3.5–6.0 dúvida/atrito alto; 6.5–8.0 intenção provável com ressalvas leves; 8.5–10.0 intenção alta. A temperatura padrão é 0.4 (faixa 0.3–0.5) e as duas rodadas são usadas para conter a variância sem transformar a média em redução independente de variância.

**Dispersão intralote:** o orquestrador calcula o desvio padrão das 12 notas em cada chamada (`chamadas[*].score_std`), o desvio por arquétipo nas duas rodadas (`por_arquetipo[*].score_std`) e o `score_std_global` (alias `score_std`) no consolidado de todas as personas válidas do lote — até 72 pontos quando as 6 chamadas retornam 12 personas. O rótulo legível fica em `consensus_label`/`score_std_label`. Com filtros de idade e renda abertos, `score_std_global < 0.5` liga `low_variance_warning = true`, sinal de possível regressão à média. A leitura de produto usa: `σ < 1.0` = “Consenso alto entre perfis”; `1.0 ≤ σ ≤ 2.0` = “Variação moderada por perfil”; `σ > 2.0` = “Opiniões fortemente divididas por faixa de renda/idade”.

**Comentários qualitativos:** cada persona retorna `free_reaction`, em primeira pessoa, e `praise` restrito ao domínio do arquétipo (ou `null`). A agregação escolhe uma **voz representativa** por lote: a avaliação de persona mais próxima da nota final, e expõe a fala positiva e a evidência da objeção mais severa como fala negativa em `destaques`, junto com os atributos da persona (sexo, idade, faixa de renda, escolaridade e região) para a UI montar a assinatura regional. Também expõe em `positivos` o `praise` representativo por barreira, usado na coluna “O que impulsiona a decisão”. Os comentários de destaque e positivos usam personas diferentes quando há candidatos suficientes, para evitar repetição da mesma voz; quando o filtro de sexo/renda está aberto, a seleção alterna esses atributos sempre que houver candidato.

**Ajustes práticos:** a chamada de lote pode trazer até 3 `top_fixes` na raiz, um por eixo (`offer`/condição, `visual`/leitura e `channel`/ação), cada um com `visual_problem` e `adjustment_instruction`. O agregador pareia esses ajustes com o Top-3 global. A instrução de ajuste é agnóstica de ferramenta de design: não cita Canva, Instagram ou anúncio pago. Em `channel`, pode citar WhatsApp, @, telefone, bairro/morada ou tiqueteira, porque o canal é o próprio conteúdo do passo. Cada ajuste resolve apenas a própria objeção: preço/lote/condição não inclui convite para clicar ou comprar, e `cta_ausente` não repete preço ou condição. A diretriz universal de imagem única proíbe exigir caixa de comentários, depoimentos, estrelas, CNPJ completo ou endereço fiscal na arte; `prova_social` aceita selos de demanda, parceiros/locais oficiais e qualidade artesanal/serviço. No Competitivo, a sensibilidade de orçamento calibra R$ 30–90 como impacto alto para `Até 1 SM` e exige clareza do que está incluso no pacote/lote para `+3 SM`. Em serviços regulados de saúde/estética médica (clínica, consultório, odontologia, implante, procedimento), o prompt e o agregador não exigem preço fixo nem faixa de valor: a orientação é indicar “Consulte condições de avaliação” e, quando houver, formas de pagamento permitidas, sem valor de parcela do procedimento.

**Desduplicação do Top-3 global:** o agregador distribui o Plano Prático em três dimensões distintas, nesta ordem: oferta/condição, leitura visual e canal/ação. `identidade_legal`, `atendimento` e `cta_ausente` pertencem à mesma família de **Canal & Identificação**. Quando mais de uma dessas objeções aparece, elas são fundidas em um único cartão, com uma instrução que reúne @ oficial, WhatsApp e bairro/morada em uma faixa de rodapé. Isso evita três cartões pedindo a mesma intervenção e libera os outros dois passos para oferta e leitura visual. Se a legenda já tem sinal de venda, a faixa não repete o botão de compra.

**Adaptação ao contexto:** as objeções de identidade legal, garantia e atendimento são interpretadas conforme o contexto da oferta. Para evento/show, a cobrança é produtora, casa de shows e tiqueteira oficial. A identidade legal nunca pede CNPJ, razão social ou endereço na arte: pede perfil oficial, contato, produtora ou ponto de venda. Em contexto de lançamento/novidade institucional, o pilar Valor e custo cobra volume/ml, tamanho, fórmula/benefício e disponibilidade em vez de preço de varejo. No Espontâneo, a nota prioriza qualidade visual, hierarquia e legibilidade; `cta_ausente` é uma objeção separada e não apaga o mérito de uma arte visualmente clara. A oferta é sempre **Imagem + Texto do post**: se a legenda já traz link, canal ou CTA, o motor não trata `cta_ausente` como falha grave e, no máximo, sugere reforçar o canal na imagem. Para personas de 18–29 em evento/lazer, confiança é tiqueteira conhecida, local reconhecido e perfil real — não burocracia empresarial na arte. A nota de cada pilar é independente: uma única falha de preço não derruba Confiança e Clareza.

**Regras normativas do motor (checklist):**

1. **Escopo:** a peça avaliada é uma imagem única — flyer, cartaz, post estático de feed ou banner. A legenda e o contexto da oferta entram como contexto, nunca como elementos visíveis da arte. Não entram vídeo, carrossel, stories animados, destino pós-clique, checkout, marketplace, comentários reais, prints de avaliação nem tracking.
2. **Oferta:** Oferta = Imagem + Texto do post. Se a legenda já tem link, canal ou CTA, `cta_ausente` não é falha grave; no máximo, a imagem deve repetir um canal discreto para quem vê só o print.
3. **Identidade:** nunca pedir CNPJ, razão social ou endereço fiscal na arte. Usar @ oficial, contato, produtora, tiqueteira, ponto de venda ou local. Em saúde/estética médica, aceitar o nome da clínica por extenso e o registro do responsável (CRO/CRM) como identificação.
4. **Evento/show:** cobrar produtora, casa de shows e tiqueteira oficial; para 18–29 em lazer, confiança é tiqueteira conhecida, local reconhecido e perfil real, não burocracia empresarial.
5. **Lançamento/novidade:** cobrar volume/ml, tamanho, fórmula/benefício, disponibilidade e onde encontrar, não preço de varejo.
6. **Saúde/estética médica:** não exigir preço fixo, valor de procedimento, faixa de preço ou valor de parcela. Orientar “Consulte condições de avaliação” e formas de pagamento permitidas. O título do relatório também troca “quanto custa” por “como consultar as condições de avaliação”. A detecção usa legenda/contexto e também evidências, reações e elogios das personas, para reconhecer o nicho quando ele aparece só na imagem.
7. **Direção de arte universal:** não exigir elementos exclusivos de website/loja virtual — caixa de comentários, depoimentos, estrelas, CNPJ completo ou endereço fiscal no corpo da imagem. Focar em legibilidade/hierarquia no celular, oferta/condições e canal de compra/contato.
8. **Prova social:** usar sinais de autoridade adequados à imagem única: selos de demanda (“Últimos ingressos”, “Edição limitada”, “Vagas abertas”), parceiros/locais oficiais ou qualidade artesanal/serviço. Não pedir caixa de comentários nem nota com estrelas.
9. **Valor e orçamento:** no Competitivo, R$ 30–90 tem impacto alto para `Até 1 SM`; falta de parcelamento, meia-entrada ou benefício gera atrito. Para `+3 SM`, o valor direto pesa menos, mas o que está incluso no pacote/lote precisa estar claro.
10. **Notas independentes por pilar:** uma falha de preço não derruba Confiança ou Clareza. No Espontâneo, a nota prioriza qualidade visual, hierarquia e legibilidade; `cta_ausente` não apaga o mérito da arte.
11. **Text-First:** a persona escreve `free_reaction`, `praise` e `objections` antes de `score`; âncoras 0–3, 3.5–6, 6.5–8 e 8.5–10; temperatura padrão 0.4.
12. **Plano prático:** até 3 `top_fixes`, um por eixo (`offer`, `visual`, `channel`), na ordem oferta/condição → leitura visual → canal/ação. Cada ajuste resolve apenas a própria objeção e não repete a orientação de outro. Se uma dimensão não tiver objeção observada, o relatório não inventa um passo: mostra apenas as dimensões presentes.
13. **Desduplicação:** `identidade_legal`, `atendimento` e `cta_ausente` formam a família **Canal & Identificação**. Quando mais de uma aparece, o Top-3 global as funde em um único cartão com uma faixa de rodapé (@ oficial, WhatsApp e bairro/morada); se a legenda já tem link, a faixa não repete o botão.
14. **Validação do contrato:** `top_fixes` tem no máximo 3 itens e um `axis` único por item. `visual_problem` e `adjustment_instruction` têm até 240 caracteres, não podem ser idênticos, não usam jargão de agência e não podem conter clichês de e-commerce incompatíveis com imagem única. O agregador também aplica sanitizadores determinísticos para identidade, lançamento, CTA na legenda, saúde e clichês de e-commerce.
15. **Fallback da UI:** em saúde, rótulos e ações de preço/parcelamento usam “Consulte condições de avaliação” e formas de pagamento permitidas; saúde tem precedência sobre evento/lançamento no fallback de preço.

**Objeções:** cada persona deve retornar `objection_id` do bloco do seu arquétipo (taxonomia fixa e exclusiva por arquétipo) e `severity` (1–3). A frequência ponderada é:

```text
F_o = Σ_j w_j × I(objection_id_j == o)
Sev_o = Σ_j w_j × severity_j / Σ_j w_j
```

Top 3 por barreira (arquétipo interno): maior `F_o`; desempate por `Sev_o`. Top 3 geral: média de `F_o` entre as três barreiras; desempate por `Sev_o`. Texto livre do LLM não entra na agregação; só o `objection_id` canônico.

**Falhas:** se uma persona falhar após 2 retries, renormalizar `w_j` entre as personas válidas da rodada. Se mais de 20% dos assentos da rodada falharem, marcar a rodada como inválida. Se as duas rodadas falharem, não emitir nota final.

**Alocação dos 12 doadores** (`estrato = pool_id`):

> **Correção de implementação:** o rascunho v0.2 dizia `estrato = target_cell_id` e citava “36 células” no Brasil. Com a grade final, existem 1.944 células UF; usá-las no lote faria SP/MG dominarem os 12 assentos. O lote LLM é alocado por **`pool_id` regional** (360 pools), com peso `W_pool = Σ w_c` das células-alvo que apontam para o pool. O Censo continua mandando no peso; a unidade de sorteio é o pool.

1. Calcular `W_pool` para cada pool ativo, somando `w_c` das células-alvo mapeadas.
2. Calcular `available[p]`: quantidade de doadores elegíveis no `pool_id`.
3. Ordenar os pools por `W_pool` decrescente; desempate por `pool_id`.
4. Se `M <= 12` pools tiverem `W_pool >= 0,05`: dar 1 assento inicial a cada um, limitado por `available[p]`.
5. Distribuir os assentos restantes pelo método dos maiores restos sobre a cota residual `max(0, 12 × W_pool - assentos_iniciais_pool)`, sempre respeitando `available[p]`.
6. Se `M > 12`: priorizar os pools de maior `W_pool`, mas remanejar quando `available[p]` acabar.
7. Se a capacidade total for menor que 12, usar `m_eff = Σ assentos` e marcar cobertura parcial.

Depois da alocação, calcular:

```text
llm_coverage_mass = Σ_{pools com assento} W_pool
m_eff = Σ_{pools} assentos
```

Na base atual, a cobertura é **~39% em PE**, **~41% em SP** e **~46% no DF** para o recorte com 72 células. O badge e o gate devem mostrar esse número; `llm_coverage_status = "baixa"` quando `< 0,80`. A nota do LLM não deve ser apresentada como estimativa de 100% do público quando a cobertura for baixa.

### Seleção dos doadores: A-Res

Dentro de cada pool contemplado, sortear `seats[p]` doadores **sem reposição** com A-Res (Efraimidis–Sprakis):

```text
para cada doador i:
    u_i ~ Uniforme(0,1)
    chave_i = u_i ** (1 / peso_i)
selecionar os k maiores chave_i
```

`peso_i` é o `peso_amostral` da TIC, normalizado dentro do pool. A-Res garante tamanho fixo, sem duplicatas, e é determinística com seed.

- Seed: `hash(simulacao_id + pool_id + "doadores-v1")`.
- Se `seats[p] >= available[p]`, usar todos os doadores do pool.
- Se `Σ seats < 12`, usar `m_eff` e registrar cobertura parcial.
- Nunca repetir doador.
- Congelar `P01`–`P12`; a Rodada 2 só permuta a ordem.

**Contrato do lote:** o prompt recebe uma projeção compacta do doador — sexo, idade, renda, escolaridade, região, `f1`–`f6` — e não as 742 colunas brutas. Os IDs reais ficam apenas no SQLite/auditoria.

**Chamadas:** os mesmos 12 doadores, com os mesmos atributos brutos e o cabeçalho de taxas agregadas pós-shrinkage, são enviados para:

- 3 arquétipos: `Metodico`, `Competitivo`, `Espontaneo`;
- 2 rodadas por arquétipo;
- total: **6 chamadas**.

A Rodada 2 **não sorteia novamente**: aplica permutação determinística com seed fixa na ordem das 12 linhas. O mesmo conjunto P01–P12 é usado nos 3 arquétipos.

**Latência e concorrência:** as 6 chamadas de produção rodam em paralelo (`asyncio.gather` / `Promise.all`), com *prompt caching* da imagem e timeout por chamada. As 12 chamadas de medoides são **auditoria offline**, não caminho crítico. A produção não executa 18 chamadas em sequência.

**Medoides (auditoria offline):**

> **Em palavras:** medoide é o doador mais “típico” de um grupo. Em vez de mandar 12 doadores aleatórios para a auditoria, o motor escolhe 4 representantes típicos e os avalia um a um, em cada arquétipo, para ver se o lote não perdeu diversidade.

- `K = 4` medoides, extraídos de **todos os doadores únicos elegíveis do recorte**, não apenas dos 12.
- **PAM exato**, não CLARA. Como `f1`–`f5` são binárias e `f6` tem 13 valores (`0/12` a `12/12`), existem no máximo `2^5 × 13 = 416` perfis únicos de features no Brasil. Agrupar doadores com o mesmo perfil e rodar PAM sobre esses perfis é barato e exato.
- **Peso do medoide:** `W_pool × peso_sorteio`, agregado por perfil único. Em um recorte de um único pool, `W_pool = 1` e o peso reduz a `peso_sorteio`; em recortes com vários pools, o `W_pool` impede que um pool minúsculo tenha o mesmo peso de um pool grande.
- Essa multiplicação é uma **exceção documentada** à regra de não multiplicar Censo × TIC: ela vale apenas para a auditoria de medoides, não para o sorteio dos 12 doadores.
- Deduplicar por `id_questionario`; o doador pertence a um único `pool_exato`.
- Se os medoides não estiverem no lote de 12, comparar a distribuição do lote com a distribuição dos 4 medoides (não pareado).
- Distância de Manhattan sobre 6 features normalizadas em `[0,1]`.
- 4 medoides × 3 arquétipos = **12 chamadas 1:1**; total **18 chamadas** com o lote.

**Features exatas dos medoides:**

| Feature | Coluna | Codificação |
|---|---|---|
| `f1_uso_internet` | `cod_ultimo_uso_internet` | `1` se `== '1'` (usou nos últimos 3 meses), senão `0` |
| `f2_compra_online` | `cod_comprou_online_12m` | `1` se `== '1'`, senão `0` |
| `f3_uso_pix` | `cod_usou_pix` | `1` se `== '1'`, senão `0` |
| `f4_domicilio_conectado` | `cod_acesso_internet` (domicílios) | `1` se `== '1'`, senão `0` |
| `f5_exclusivo_celular` | `cod_dispositivos_internet_agrupado` | `1` se `== '1'` / “Apenas telefone celular”, senão `0` |
| `f6_habilidades_digitais` | `cod_i1a_a` … `cod_i1a_l` | soma de flags `== '1'` dividida por 12; `0` se `cod_i1a_nenhum == '1'` |

**Correção importante:** `c5_agreg == 1` significa “Total - Computador”, **não** “apenas celular”. Para `f5`, usar `cod_dispositivos_internet_agrupado == '1'` ou o rótulo `Apenas telefone celular`.

**Nota sobre `f6`:** em Manhattan, uma diferença em uma flag binária vale 1,0; uma diferença de 4 habilidades digitais vale 4/12 = 0,33. Portanto, `f6` tem influência menor e funciona principalmente como desempate. Isso é comportamento esperado da métrica na v0.2; se houver necessidade de equilibrar, usar Gower ou pesos de feature em versão futura.

**Contrato LLM:** JSON Schema estrito com `personas[12]`, ordem Text-First (`free_reaction` antes de `score`), retry da **chamada inteira** por até 2 tentativas, log de modelo/versão/temperatura, IDs explícitos e validação de todos os campos. A saída do LLM nunca é usada para calcular medoides. O schema rejeita jargões de agência, clichês de e-commerce incompatíveis com imagem única e instruções de ajuste repetidas; `top_fixes` exige `axis` único, no máximo um item por eixo. A taxonomia fechada e as regras completas do contrato estão em [`docs/TAXONOMY.md`](TAXONOMY.md).

**Provedor agnóstico:** o orquestrador recebe um `VisionProvider`; a configuração fica em variáveis de ambiente:

```text
LLM_PROVIDER=deepseek
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-flash
LLM_API_KEY=...
```

O adaptador DeepSeek usa Chat Completions OpenAI-compatible. Não há LiteLLM; trocar para outro provedor compatível é trocar `base_url`, `model` e o adaptador.

### 13. UI do MVP (protótipo descartado)

O protótipo HTML está **congelado e não será refatorado**. Ele foi útil para explorar o fluxo, mas usa classes econômicas antigas e dados mockados. A UI do MVP foi construída do zero em `src/web/` e consome a API real (`POST /simulacoes` + polling).

Requisitos da UI nova:

1. Upload com JPEG, PNG, WebP ou GIF; filtros de UF, idade, renda, escolaridade e sexo; legenda e contexto da oferta opcionais.
2. Estado de processamento com polling de `GET /api/v1/simulacoes/{id}` a cada 2 s.
3. Relatório com nota final, nota/estabilidade por arquétipo e Top-3 objeções.
4. Badges data-driven: semáforo de 3 cores, `llm_coverage_mass`, `m_eff` e fallback.
5. Separar visualmente **“Perfis sintéticos (N)”** de **“Leitura do criativo (12 doadores)”**. O N é expansão descritiva do DuckDB; não aumenta a precisão da nota.
6. Aviso fixo:

> **Diagnóstico da arte estática.** Legenda e contexto da oferta entram apenas como contexto. Destino pós-clique, comentários reais, prints de avaliação e dados de checkout/marketplace não entram. `prova_social` é avaliada apenas pelos sinais visíveis na própria arte (selos, parceiros, qualidade).

7. Se `resultado.status == "lote_insuficiente"`, não exibir nota; explicar que o recorte não comporta 12 doadores.
8. Se todas as chamadas falharem, exibir `erro`, não uma nota vazia.

A UI está implementada em `src/web/` e é servida pela própria FastAPI em `/`. Ela não terá autenticação nesta fase. O servidor não deve ser exposto publicamente.

Para demo sem chave real, usar `LLM_PROVIDER=fake`. O fake é determinístico, não olha a imagem e a UI exibe um aviso de demonstração. Ele serve para testes automatizados e demo, mas não substitui a validação com visão real, que já foi exercitada em ambiente de teste com as quatro peças.

### 14. Gate de validação da v0.2-MVP

O spike só é **APROVADO** para MVP externo se cumprir os **7 critérios** + **1 diagnóstico**. O gate é *fail-closed* para os 7 critérios: qualquer falha bloqueia a publicação. O diagnóstico 5b não bloqueia sozinho; ele rebaixa a confiança e pede reexecução.

> **Em palavras:** não existe “quase aprovado” nos 7 critérios. O 5b é um alarme de contaminação do lote: se tocar, a nota não é publicada como final sem reexecução.

1. **Cobertura de células:** `>= 75,0%` sobre as **357 células não vazias** dos 360 pools calculados em runtime; atualmente `275/357 = 77,0%`. Listar as 3 células vazias.
2. **Fallback de células:** `<= 25,0%` sobre as 357; atualmente `82/357 = 23,0%`.
3. **Proxy de escolaridade:** `proxy_escolaridade_rate <= 10,0%`, calculado sobre o peso populacional do Censo em consulta nacional sem filtros. Valor atual: **5,1%** (proxy de Alta). A taxa de qualquer expansão de escolaridade, `school_fallback_rate`, é **14,25%** e fica como diagnóstico, não como critério de bloqueio.
4. **Contrato JSON:** `100%` de respostas válidas no schema, com retry de até 2 tentativas.
5. **Estabilidade LLM:** sobreposição `>= 2/3` nas Top-3 objeções por arquétipo e `|Δ nota| <= 1,0` entre Rodada 1 e Rodada 2 permutada. A sobreposição usa o maior conjunto como denominador; se ambos os Top-3 estiverem vazios, a sobreposição é `1,0`; se apenas um estiver vazio, é `0,0`.
5b. **Contaminação de lote (diagnóstico):** comparar a distribuição das notas do lote (12 juntas) com as 4 chamadas 1:1 dos medoides. Critério: `|média_lote - média_medoides| <= 1,0` e sobreposição Top-3 `>= 2/3`. Se os medoides estiverem no lote, comparar pareado por medoide; exigir pelo menos 3 de 4 com `|Δ| <= 1,0`. Falha não bloqueia sozinha, mas marca `batch_contamination = true`, rebaixa a confiança e pede reexecução.
6. **Sanidade de UI:** zero taxas 0% ou 100% sem IC pós-shrinkage e os requisitos da UI nova implementados.
7. **Relatório de divergência:** publicar Censo 2022 × TIC 2025, incluindo `Até 1 SM` (24,5% TIC vs 17,3% Censo) e taxa de exclusão `NS/NR`.

**Status atual do spike (artefatos gerados):**

| Critério | Status | Valor |
|---|---|---|
| 1. Cobertura | passa | 275/357 = 77,0% |
| 2. Fallback | passa | 82/357 = 23,0% |
| 3. Proxy Alta | passa | 5,1% |
| 4. JSON LLM | funcional em teste | 4 peças reais executadas com schema aceito |
| 5. Estabilidade LLM | funcional em teste | 4 peças reais comparadas; gate estatístico formal pendente |
| 5b. Contaminação | funcional em teste | 4 peças reais executadas; auditoria formal pendente |
| 6. UI | funcional em teste | 4 relatórios reais revisados; validação final/deploy pendentes |
| 7. Divergência | não publicado | — |

O relatório completo fica em `data/dvry/gate_report.json`; o status global é **não aprovado** enquanto a validação estatística formal do gate com amostra dedicada, a publicação da divergência e o deploy não fecharem. As quatro análises reais já fecham a calibração qualitativa do pipeline, mas não substituem essa etapa formal.

### 15. Limitações e fora do escopo da v0.2-MVP

- **Prior de 1 nível, não Jeffreys puro:** o prior é `Região × Sexo × Idade` com `k=8`. Jeffreys puro seria mais simples, mas puxaria pools pequenos para 50% e divergiria do modelo hierárquico anterior em até **38,1 p.p.** em `n_eff < 10`. Como algumas taxas serão exibidas, foi escolhido o prior de 1 nível.
- **`p_post` por pool:** a taxa posterior não varia por `target_cell_id`. Isso elimina `p_post.parquet` e simplifica o runtime, mas abre mão de um prior específico por célula.
- **Semáforo de 3 cores:** `n_eff_pond`, `fallback_cell_rate` e `proxy_escolaridade_rate` continuam no JSON/log e no gate, mas não aparecem na UI. O verde significa **boa cobertura**, não “alta precisão”.
- **Exibição de atributos:** o bloco “Perfil real do seu público / Raio-X do cliente” informa a origem dos dados (Censo IBGE + TIC Domicílios) e mostra a composição da base simulada (idade, renda, escolaridade e sexo) e 3 atributos digitais acionáveis (comprou online, usou Pix e celular exclusivo), com faixa provável calculada sobre a expansão de 1.000 personas. `usa internet` e `internet em casa` ficam no JSON técnico. As taxas descritivas da TIC com IC continuam disponíveis em `segmentos/previa`.
- **Medoides, upload, persistência e UI implementados; inferência real calibrada em teste:** a tabela de doadores, as 6 chamadas, prompts, schema, agregação, PAM, diagnóstico 5b, upload com SHA-256, SQLite e a UI em `src/web/` existem; a inferência multimodal foi exercitada em quatro peças reais, mas a validação estatística formal do gate, a validação final da UI em produção e o deploy ainda não.
- **Autenticação fora do MVP:** a API não tem auth nesta fase; não deve ser exposta publicamente. O provedor fake continua disponível para testes automatizados e demo; a inferência real já foi exercitada em ambiente de teste, mas o gate formal e o deploy continuam pendentes.
- **Sem validação preditiva:** a nota 0–10 não tem backtest contra conversão real; o gate mede consistência, não validade preditiva.
- **3 faixas:** `>3 SM` agrega `3–5`, `5–10` e `10+`; a distinção de topo fica para versão futura.
- **Sem FGV e sem renda per capita:** a v0.2 usa renda familiar total; famílias de tamanhos diferentes na mesma faixa podem ter sensibilidades diferentes.
- **Sem raça:** excluída para evitar ruído de divergência amostral.
- **Sem deflação por IPCA:** Censo 2022 usa SM de R$ 1.212; TIC 2025 usa SM de R$ 1.518. É uma medida relativa em SM, não poder de compra real; o relatório deve trazer sensibilidade.
- **Auto-relato da TIC:** a renda da TIC é comprimida para baixo (24,5% em `Até 1 SM` vs 17,3% no Censo). O Censo corrige a composição, não o viés condicional dentro da faixa.
- **Sem comportamento digital estadual:** a TIC é regional; a UF é apenas demografia.
- **Contexto pós-clique limitado:** a v0.2 avalia a imagem estática (PNG/JPG/WEBP). A **legenda do post** e o **contexto da oferta** são opcionais: são persistidos e enviados ao LLM apenas como contexto da oferta e do tom, nunca como elementos visíveis da arte; o prompt instrui o modelo a não presumir elementos que só existem no texto. O contexto da oferta serve para distinguir evento gratuito, venda de ingresso, produto ou serviço. O motor avalia canal/CTA e prova social apenas pelo que aparece na imagem ou é declarado no contexto; não ingere destino pós-clique, checkout, marketplace, comentários reais, prints de avaliação nem tracking. Uma arte que parece “incompleta” pode ser intencionalmente limpa; o produto deve falar de **arte**, não de “anúncio completo”. Roadmap: `canal_destino` e `url_destino` como campos opcionais.
- **Sem ajuste urbano/rural:** área não é input da v0.2; os pesos do Censo não são estratificados por `area`. O comportamento digital é regional e não corrige diferenças urbano/rural. A regra soft fica para versão futura.
- **Nota do LLM ≠ taxa da TIC:** `n_eff` e IC 95% valem para as taxas descritivas da TIC. A nota 0–10 vem de 12 assentos e tem variância de subamostragem e do modelo; a v0.2 reporta estabilidade e contaminação, não IC completo da nota.
- **N = 1.000 ≠ 12 do LLM:** a expansão DuckDB serve para distribuições e taxas descritivas; não transforma as 12 leituras em 1.000 avaliações do criativo. O MVP materializa `N = 1.000` personas descritivas a partir dos pesos do Censo e dos vetores TIC.
- **Contaminação de lote:** 12 personas juntas podem homogeneizar ou criar contraste artificial. O gate 5b compara lote vs medoides 1:1; falha rebaixa confiança, mas não substitui um teste estatístico formal.
- **Medoides e `f6`:** em Manhattan, as 5 flags binárias dominam a distância; `f6` (habilidades digitais) funciona como desempate. Isso é esperado na v0.2.
- **Sem causalidade:** o resultado é imputação estatística, não experimento.
- **Sem município, POF/PNAD, elasticidade de preço, frete, marca ou urgência.**
- **Sem reweighting de doadores por shrinkage:** o vetor é preservado; a variância é aproximada.
- **Pools compartilhados:** a variância agrupa células pelo mesmo `pool_id` e elimina a covariância de pools idênticos; a covariância residual dos priors compartilhados é ignorada como aproximação de MVP.
- **LLM e CRO de marketing:** objeções e recomendações continuam heurísticas, calibradas por arquétipo, não por experimento causal.

### 16. Resumo operacional

1. Filtrar Censo e TIC para 18+.
2. Calcular `w_censo` por UF × idade × renda × escolaridade × sexo; excluir nulls e renormalizar.
3. Filtrar TIC para 18+; excluir `NS/NR`; alocar `Não tem renda` em `Até 1 SM`.
4. Fazer `LEFT JOIN` TIC indivíduos × domicílios por `id_domicilio`, preservando `peso_amostral`.
5. Construir, em runtime, os 360 pools exatos, o catálogo de 443 pools e calcular `n`, `n_eff`, `n_eff_raw`.
6. Aplicar o grafo de fallback; gravar `pool_id`, `resolucao`, `proxy` e níveis de fallback. Não há filtro de área na v0.2; `area_match = "not_applicable"`.
7. Construir, em runtime, as 1.944 células UF com `w_censo` e o `pool_id` vencedor.
8. Calcular `p_post` **por pool** com prior `Região × Sexo × Idade`, `k=8` e IC 95% por quantis Beta; manter as taxas e ICs em memória.
9. Montar `amostra_metadata`: `n_eff_pond`, `n_eff_min`, `fallback_pop_rate`, `fallback_cell_rate`, `proxy_escolaridade_rate`, `school_fallback_rate`, `llm_coverage_mass` e semáforo de 3 cores.
10. Alocar 12 assentos com capacidade, selecionar doadores com A-Res sem reposição, congelar P01–P12 e calcular `llm_coverage_mass`/`m_eff`; rodar as 6 chamadas de produção em paralelo (3 arquétipos × 2 rodadas), com prompt caching da imagem.
11. Se o modo auditoria estiver ativo, rodar 4 medoides × 3 arquétipos = 12 chamadas 1:1 **offline**, fora do caminho crítico; produção = 6 chamadas.
12. Validar os 7 critérios + o diagnóstico 5b; se qualquer critério falhar, não publicar o MVP externo.

### 17. Fluxo de simulação, upload e persistência

O motor é síncrono do ponto de vista do contrato, mas a execução é assíncrona na API:

1. `POST /api/v1/simulacoes` recebe `multipart/form-data` com a imagem e os filtros.
2. A imagem é validada por MIME (`image/jpeg`, `image/png`, `image/webp`, `image/gif`), extensão compatível e tamanho máximo configurável (padrão 10 MiB).
3. O SHA-256 é calculado e o arquivo **original** é salvo em `storage/uploads/` sem conversão para WebP ou recompressão; o nome é o hash + extensão.
4. A linha é criada em `simulacoes` com status `processando`; a API responde `202` imediatamente.
5. Um background task carrega o arquivo, monta o provedor configurado por env, chama `run_simulation` e grava `resultado_json` + as chamadas.
6. O cliente consulta `GET /api/v1/simulacoes/{id}` até `concluida` ou `erro`.

Persistência SQLite:

| Tabela | Conteúdo |
|---|---|
| `simulacoes` | id, status, UF, filtros, seed, flag de auditoria, caminho/hash/MIME/tamanho da imagem, resultado JSON, erro e timestamps. |
| `chamadas_llm` | uma linha por chamada de produção (6) e, se ligada, por chamada de medoide (12), com status, tentativas, latência e erro. |

Regras operacionais:

- `PRAGMA journal_mode=WAL`, `synchronous=NORMAL` e `busy_timeout` para leitura durante escrita.
- Cada operação abre e fecha sua própria conexão; não há conexão global compartilhada entre threads.
- No startup, simulações presas em `processando` por reinício são marcadas como `erro`; não há retomada automática.
- Se todas as chamadas de produção falharem, o status final é `erro`, não `concluida`; falhas ficam em `chamadas_llm`.
- `audit_medoids=true` é opcional e adiciona 12 chamadas; o caminho padrão continua com 6.
- A imagem é preservada para auditoria; o relatório devolve apenas SHA-256, MIME e tamanho, não o caminho interno.
- O polling é suficiente para o MVP; SSE fica para depois. `uvicorn` e o deploy continuam fora do escopo desta fase.

## 18. Roadmap v0.3 — Segmentos por maturidade digital

A v0.2 usa **três barreiras de compra** sobre as mesmas 12 personas, com nota final igual para as três. A próxima versão proposta é uma **segmentação por maturidade digital/comercial**, documentada em [`docs/ROADMAP.md`](ROADMAP.md).

Resumo:

- três segmentos observáveis: **Digital comprador**, **Conectado, mas cauteloso** e **Pouco digital / celular-only**;
- 24 personas (8 por segmento) para reduzir a instabilidade das notas segmentadas;
- 3 barreiras × 2 rodadas = 6 chamadas, com o segmento identificado em cada persona;
- nota por segmento e nota geral ponderada pelo tamanho populacional do segmento;
- relatório com 3 cartões de segmento, não 9 combinações de segmento × barreira.

**Status:** não implementado. Depende de validação de produto sobre a regra de segmentação, tamanho amostral, custo e critérios de gate.

Highlights na mídia ficam para o pós-MVP/v0.4 e estão documentados no mesmo roadmap. Eles exigem OCR/grounding, agregação de coordenadas e um gate de acurácia próprio; não entram na nota nem no caminho crítico do MVP.
