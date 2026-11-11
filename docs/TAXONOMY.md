# Taxonomia de objeções — v0.2-MVP

A taxonomia é **fechada e separada por barreira de compra**: cada barreira só pode devolver os 5 `objection_id` do seu bloco. Internamente, os blocos continuam com os nomes `Metodico`, `Competitivo` e `Espontaneo`. Texto livre não entra na agregação.

## Valor e custo — `Competitivo` (6)

| ID | Leitura técnica | Título no relatório (linguagem ME/MEI) |
|---|---|---|
| `preco_percebido` | Preço visível percebido como alto para o benefício. | O preço parece alto pelo que entrega |
| `preco_ausente` | Preço, lote ou condição de ingresso não informados. | Falta dizer quanto custa |
| `frete` | Frete pesa no total ou não está claro. | O frete encarece ou não está claro |
| `prazo_entrega` | Prazo incerto ou longo. | Não dá para saber quando chega |
| `parcelamento` | Faltam clareza e opções nas condições de pagamento. | Falta informar opções de parcelamento ou condições de pagamento |
| `pix_desconto` | Pix mencionado sem vantagem percebida. | O Pix não mostra vantagem |

## Confiança e segurança — `Metodico` (5)

| ID | Leitura técnica | Título no relatório (linguagem ME/MEI) |
|---|---|---|
| `confianca_institucional` | Selos, reputação e sinais de segurança de quem anuncia. | Falta sinal de que quem anuncia é confiável |
| `identidade_legal` | Perfil oficial, contato, produtora ou ponto de venda; identificação humana e comercial. | Falta mostrar quem está vendendo |
| `garantia` | Falta garantia, troca ou reembolso. | Falta dizer se tem troca ou reembolso |
| `prova_social` | Faltam sinais de autoridade, demanda ou qualidade (selos, parceiros, edições ou avaliações quando aplicável). | Falta mostrar prova ou sinal de demanda |
| `atendimento` | Canais de atendimento não estão claros. | Falta dizer como falar com você |

## Clareza e atenção — `Espontaneo` (5)

| ID | Leitura técnica | Título no relatório (linguagem ME/MEI) |
|---|---|---|
| `clareza_oferta` | Não fica claro o que está sendo vendido. | Não dá para entender de cara o que você vende |
| `cta_ausente` | Chamada para ação fraca ou ausente. | Falta dizer onde comprar ou clicar |
| `hierarquia_visual` | A informação principal não tem destaque. | Excesso de informação brigando por atenção |
| `legibilidade_mobile` | Texto pequeno, contraste baixo ou difícil no celular. | O texto some na tela do celular |
| `adequacao_publico` | A oferta não conversa com o recorte selecionado. | A oferta não fala com o público escolhido |

**Total: 16 IDs.**

## Severidade

| Valor | Significado |
|---:|---|
| 1 | Fricção leve; não bloqueia a compra. |
| 2 | Fricção relevante; reduz a propensão de compra. |
| 3 | Fricção crítica; pode impedir a compra. |

## Contrato

- `personas` deve ter exatamente 12 itens, `P01`–`P12`.
- Ordem Text-First em cada persona: `persona_id`, `free_reaction`, `praise`, `objections`, `score`. O `score` é o último campo e vai de 0 a 10; maior = melhor.
- `free_reaction` é a reação espontânea em primeira pessoa; `praise` é o ponto forte do domínio do arquétipo ou `null`.
- Cada `objection_id` precisa existir no bloco da barreira de compra da chamada.
- Ausência de preço/condição comercial usa `preco_ausente`; `preco_percebido` só vale quando o preço aparece e é percebido como alto. Ausência de Pix não é `pix_desconto`.
- Não pode repetir `objection_id` na mesma persona.
- `evidence` deve citar o que na arte justifica a objeção, em primeira pessoa e de forma curta.
- O agregador usa `praise` como fala positiva e a evidência da objeção mais severa como fala negativa nos destaques.
- A chamada de lote pode retornar até 3 `top_fixes` na raiz, um por `objection_id`, com `axis` (`offer`, `visual` ou `channel`), `visual_problem` e `adjustment_instruction`. Use no máximo um item por eixo, na ordem oferta/condição, visual/leitura e canal/ação. Os ajustes ficam fora das 12 personas para não inflar o lote.
- `PracticalFix` valida `objection_id`, `axis`, `visual_problem` e `adjustment_instruction`. Não pode haver dois itens com o mesmo `objection_id`, o mesmo `axis` ou a mesma instrução. Os textos têm até 240 caracteres e `visual_problem` não pode ser igual a `adjustment_instruction`.
- O contrato rejeita jargão de agência (`CTA`, `assets`, “conversão”, “retenção de scroll”, “hierarquia tipográfica”, “fricção”) e clichês de e-commerce incompatíveis com imagem única: “caixa de comentários”, “comentários/depoimentos de clientes”, “CNPJ no rodapé/completo”, “endereço fiscal”, “nota de avaliação tipo estrelas” e “avaliação com estrelas”. Siglas de registro profissional (CRO/CRM) são permitidas em contexto de saúde.
- No Top-3 global, `identidade_legal`, `atendimento` e `cta_ausente` formam a família **Canal & Identificação** e são fundidos em um único cartão quando mais de um aparece. O cartão pede uma faixa única de rodapé com @ oficial, WhatsApp e bairro/morada, em vez de repetir contato e localização em passos separados. O item expõe `family: "channel_identity"` e `merged_from`; se a legenda já tem sinal de venda, a instrução não repete o botão de compra.
- Em contexto de saúde/estética médica, `preco_ausente`, `preco_percebido` e `parcelamento` não pedem valor fixo de procedimento. A orientação é “Consulte condições de avaliação” e formas de pagamento permitidas; o título do relatório também muda para não sugerir que o preço deveria estar na arte. Nesse contexto, o nome da clínica por extenso e o registro do responsável (CRO/CRM) são sinais válidos de identificação e autoridade.
- `adjustment_instruction` é agnóstica de ferramenta de design: descreve design e comunicação visual da oferta, sem citar Canva, Instagram ou anúncio pago. Em `channel`, pode citar WhatsApp, @, telefone, bairro/morada ou tiqueteira.
- Cada ajuste resolve apenas a própria objeção: preço/lote/condição não inclui convite para clicar ou comprar; `cta_ausente` não repete preço ou condição.
- Nunca peça CNPJ, razão social ou endereço na arte; use @ oficial, contato, produtora ou ponto de venda.
- O lote não inclui legenda pronta nem texto para colar na imagem.
- Proibido exigir elementos de website/loja virtual em imagem única: caixa de comentários, depoimentos de clientes, CNPJ no rodapé ou nota de avaliação com estrelas. Para `prova_social`, use selos de demanda, parceiros/locais oficiais ou qualidade artesanal/serviço.
