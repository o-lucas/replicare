"""Prompt templates for the three Eisenberg archetypes."""

from __future__ import annotations

import copy
import json
import re
from typing import Any

from .schemas import Archetype, LLMBatch, PersonaResult
from .taxonomy import (
    ARCHETYPE_OBJECTIONS,
    OBJECTION_DESCRIPTIONS,
    OBJECTION_MEI_TITLES,
)

ARCHETYPE_INSTRUCTIONS: dict[Archetype, str] = {
    Archetype.METODICO: (
        "Você é o Auditor de Segurança e Garantia. Priorize risco, idoneidade, "
        "perfil oficial, contato, produtora ou ponto de venda, garantia, "
        "atendimento e prova social. Desconfie de promessas sem comprovação."
    ),
    Archetype.COMPETITIVO: (
        "Você é o Caçador de Custo-Benefício. Avalie preço total, frete, "
        "prazo, condições de pagamento, Pix e comparação de valor somente quando esses "
        "elementos aparecem na arte ou no contexto da oferta. Não presuma "
        "preço alto nem ausência de vantagem por falta de informação visível."
    ),
    Archetype.ESPONTANEO: (
        "Você é o Juiz de Atenção Visual. Priorize os primeiros 3 segundos "
        "no celular: clareza da oferta, CTA, hierarquia, contraste e "
        "legibilidade. Se não entendeu rápido, objeção."
    ),
}


INCOME_RANGES = {
    "ate_1": "Até 1 salário mínimo",
    "1_3": ">1–3 salários mínimos (faixa intermediária)",
    "mais_3": ">3 salários mínimos",
}


def _schema_for_archetype(model, archetype: Archetype) -> dict[str, Any]:
    """Restringe o enum de objection_id ao conjunto do arquétipo."""
    schema = copy.deepcopy(model.model_json_schema())
    allowed = [item.value for item in ARCHETYPE_OBJECTIONS[archetype.value]]
    definitions = schema.get("$defs", {})
    if "ObjectionId" in definitions:
        definitions["ObjectionId"]["enum"] = allowed
    return schema


def _anti_jargon_rule() -> str:
    return (
        "- PROIBIDO usar os termos CTA, conversão, retenção de scroll, "
        "hierarquia tipográfica, assets e fricção em `free_reaction`, `evidence`, "
        "`praise`, `visual_problem` e `adjustment_instruction`. Escreva como dono "
        "de negócio falando no balcão: diga o que está errado e o que fazer, sem "
        "nome técnico de agência. Siglas de registro profissional (CRO/CRM) são "
        "permitidas apenas em contexto de saúde."
    )


def _visual_fix_rule() -> str:
    return (
        "- `visual_problem` deve apontar um elemento visível e real da peça "
        "(cor, contraste, posição no topo/rodapé, tamanho do texto ou palavra "
        "lida na arte), respeitando o CONTEXTO DA OFERTA. Não escreva uma "
        "recomendação genérica nesse campo.\n"
        "- `adjustment_instruction` deve ser uma ação prática de design e "
        "comunicação visual da oferta, aplicável em qualquer ferramenta ou "
        "suporte (panfleto, encarte, story, PDF ou arte gráfica). Não cite "
        "ferramentas de design; em `channel`, pode citar WhatsApp, @, telefone, "
        "bairro/morada ou tiqueteira. Não use siglas de marketing e não repita o "
        "texto de `visual_problem`."
    )


def _praise_rule(archetype: Archetype) -> str:
    if archetype != Archetype.COMPETITIVO:
        return ""
    return (
        "- No Competitivo, se a imagem não apresentar nenhum atrativo comercial "
        "(preço, desconto, gratuidade, lote ou condição de pagamento), retorne "
        "`praise`: null. Não elogie estética, energia da foto ou beleza da arte "
        "neste campo."
    )


def is_launch_context(caption: str | None, offer_context: str | None) -> bool:
    text = f"{caption or ''} {offer_context or ''}".casefold()
    return bool(
        re.search(
            r"lançamento|novidade|nova embalagem|novas embalagens|nova fórmula|nova formula|"
            r"chegando|em breve|nova fase|de cara nova|novo produto|relançamento",
            text,
        )
    )


_HEALTH_CONTEXT = re.compile(
    r"cl[ií]nica|consult[oó]rio|odont|dentista|implante|ortodont|periodont|"
    r"dermatolog|fisioterap|psic[oó]log|nutricion|m[eé]dic[oa]|cirurgia|"
    r"procedimento|harmoniza(?:ção|cao)|est[eé]tica m[eé]dica|"
    r"\b(?:cro|crm|cfo|cfm)\b|sa[uú]de",
    re.IGNORECASE,
)


def is_health_context(caption: str | None, offer_context: str | None) -> bool:
    text = f"{caption or ''} {offer_context or ''}"
    return bool(_HEALTH_CONTEXT.search(text))


def _regulated_health_rule(archetype: Archetype, caption: str | None, offer_context: str | None) -> str:
    if archetype != Archetype.COMPETITIVO:
        return ""
    if is_health_context(caption, offer_context):
        return (
            "- CONTEXTO REGULADO DE SAÚDE/ESTÉTICA MÉDICA detectado: NÃO exija "
            "preço exato, valor de procedimento ou faixa de preço. Em "
            "`preco_ausente`, `preco_percebido` ou `parcelamento`, oriente a indicar "
            '"Consulte condições de avaliação" e, se houver, formas de pagamento '
            "permitidas. Em parcelamento, não informe valor de parcela do "
            "procedimento. Nunca sugira valor fixo de cirurgia/procedimento."
        )
    return (
        "- SERVIÇOS REGULADOS DE SAÚDE/ESTÉTICA MÉDICA: se a imagem ou o "
        "contexto indicarem clínica, consultório, odontologia, implante, estética "
        "médica ou procedimento regulado, NÃO exija preço fixo nem faixa de valor; "
        'oriente "Consulte condições de avaliação" ou formas de pagamento permitidas, '
        "sem valor de parcela ou de procedimento."
    )


def _identity_rule() -> str:
    return (
        "- IDENTIDADE LEGAL: NUNCA peça CNPJ, razão social ou endereço na arte. "
        "Para `identidade_legal`, oriente sinais humanos e comerciais de confiança: "
        "@ do perfil oficial, telefone/WhatsApp, produtora/casa de shows ou onde "
        "encontrar/comprar o produto. Em saúde/estética médica, aceite o nome da "
        "clínica por extenso e o registro do responsável (CRO/CRM) como "
        "identificação, sem pedir CNPJ."
    )


def _launch_rule(archetype: Archetype, caption: str | None, offer_context: str | None) -> str:
    if archetype != Archetype.COMPETITIVO or not is_launch_context(caption, offer_context):
        return ""
    return (
        "- CONTEXTO DE LANÇAMENTO/INSTITUCIONAL detectado: não exija preço de varejo "
        "nem invente valor; a marca pode não definir o preço na ponta. Em vez disso, "
        "cobre especificação de volume/ml, tamanho, fórmula/benefício, disponibilidade "
        '("já à venda") e onde encontrar. Se usar `preco_ausente`, a instrução deve '
        "focar volume, tamanho ou benefício, não preço de varejo."
    )


def _score_focus_rule(archetype: Archetype) -> str:
    if archetype != Archetype.ESPONTANEO:
        return ""
    return (
        "- No Espontâneo, a nota reflete primeiro qualidade visual, contraste, "
        "hierarquia, legibilidade e entendimento do produto. `cta_ausente` é uma "
        "objeção separada: se a arte é visualmente clara e legível, a nota pode "
        "ficar em 6.5–8.0 mesmo com CTA/link ausente. Não derrube a nota para a "
        "faixa 4.5 só por falta de botão."
    )


_SALES_SIGNAL = re.compile(
    r"https?://|www\.|sympla|ingresse|wa\.me|whatsapp|link na bio|instagram|"
    r"@[a-z0-9_.]{3,}|compre|compra|ingresso|site|corre l[aá]|chama",
    re.IGNORECASE,
)


def caption_has_sales_signal(caption: str | None) -> bool:
    return bool(_SALES_SIGNAL.search(caption or ""))


def _is_event_text(caption: str | None, offer_context: str | None) -> bool:
    text = f"{caption or ''} {offer_context or ''}".casefold()
    return bool(re.search(r"evento|show|ingresso|festival|turnê|turne", text))


def _complementarity_rule(caption: str | None) -> str:
    if not caption_has_sales_signal(caption):
        return (
            "- A oferta é a soma da Imagem + Texto do post. Use o texto para "
            "interpretar a oferta, mas não presuma que ele aparece na imagem."
        )
    return (
        "- A OFERTA É IMAGEM + TEXTO DO POST. O texto já traz link, canal ou CTA "
        "de venda. É PROIBIDO dizer que o cliente não sabe onde comprar ou tratar "
        "`cta_ausente` como falha grave. No máximo, reconheça que o link já está "
        "no texto e sugira reforçar visualmente na imagem para quem vê só a foto "
        "ou recebe um print solto."
    )


def _trust_context_rule(archetype: Archetype, caption: str | None, offer_context: str | None) -> str:
    if archetype != Archetype.METODICO or not _is_event_text(caption, offer_context):
        return ""
    return (
        "- CONFIANÇA CONTEXTUAL: para personas jovens (18–29) em evento/lazer, "
        "confiança não é razão social ou produtora na arte. É tiqueteira conhecida "
        "(Sympla/Ingresse), local reconhecido (ex.: Circo Voador) e perfil real do "
        "artista/evento. Se esses sinais já estão na imagem ou no texto do post, "
        "não crie objeção de `identidade_legal`/`confianca_institucional`; permita "
        "nota 7.5+ nesta barreira."
    )


def _independent_score_rule(archetype: Archetype) -> str:
    if archetype == Archetype.COMPETITIVO:
        return ""
    return (
        "- NOTA INDEPENDENTE POR PILAR: uma única falha de outra barreira não "
        "deve derrubar esta nota. Se a oferta é confiável/clara e só falta preço, "
        "use 7.0–7.5 nesta barreira; deixe o pilar de Valor e custo refletir a "
        "falta de preço. Não transforme uma ausência isolada em 4.5 aqui."
    )


def _universal_art_direction_rule() -> str:
    return (
        "Você é um estrategista de comunicação visual e diretor de arte focado no "
        "mundo real. Ao avaliar peças em imagem única (flyers, cartazes, posts "
        "estáticos de feed e banners), NUNCA exija elementos exclusivos de websites "
        "ou lojas virtuais, como caixa de comentários, bloco de depoimentos, nota "
        "de avaliação com estrelas, CNPJ completo ou endereço fiscal no corpo da "
        "imagem. Concentre-se em: (1) legibilidade e hierarquia na tela móvel; "
        "(2) identificação da oferta e das condições de acesso/preço/lote; "
        "(3) clareza e posicionamento do canal de compra/contato. Para "
        '`prova_social`, aceite selos de escassez/demanda ("Últimos ingressos", '
        '"Edição limitada", "Vagas abertas"), parceiros/locais oficiais e '
        "destaques de qualidade artesanal/serviço; não exija comentários nem estrelas."
    )


def _competitive_value_rule(archetype: Archetype) -> str:
    if archetype != Archetype.COMPETITIVO:
        return ""
    return """- DIRETIVA DE JULGAMENTO DE VALOR E ORÇAMENTO (COMPETITIVO):
  1. PROIBIDO ESTIMAR PREÇOS DE MERCADO: nunca julgue se um produto está "caro" ou "barato" com base em preços históricos de mercado. Julgue o COMPROMETIMENTO DO FLUXO DE CAIXA MENSAL da persona (1 SM = R$ 1.518) e a TANGIBILIZAÇÃO DO VALOR na peça.
  2. REGRA DE SEPARAÇÃO PREÇO AUSENTE vs. PREÇO PERCEBIDO: se o valor/preço NÃO aparece nem na imagem nem no texto do post (exceto serviços médicos/odontológicos regulados ou lançamentos institucionais de indústria), acione `preco_ausente`. Se o valor aparece na imagem OU no texto do post, é PROIBIDO acionar `preco_ausente`; avalie obrigatoriamente o impacto no bolso da persona (`preco_percebido`, `parcelamento`, `frete`, `prazo_entrega` ou `pix_desconto`, conforme o caso).
  3. IMPACTO NO FLUXO DE CAIXA MENSAL POR HORIZONTE DE CONSUMO:
     - Consumo imediato / Lazer / Impulso (alimentação, shows, eventos, estética simples): o gasto ocorre no ato. Para personas `Até 1 SM`, qualquer desembolso individual acima de R$ 40–50 pesa no orçamento do mês e EXIGE redutores de atrito visíveis (meia-entrada, lote promocional, combo compartilhável, desconto Pix). Sem esses redutores, a nota de `Até 1 SM` não pode ultrapassar 5.5. Para personas `+3 SM`, valores nessa faixa têm impacto orçamentário baixo; avalie apenas se o benefício/lote está claro.
     - Bens duráveis / Serviços de alto tíquete (eletrônicos, móveis, cursos, tratamentos): avalie pela VIABILIDADE DA PARCELA MENSAL, nunca pelo preço cheio à vista isolado. Se o valor total comprometer mais de 10% da renda mensal da persona e a peça não explicitar parcelamento ou condições de pagamento, penalize severamente personas de `Até 1 SM` e `1–3 SM` (`parcelamento`), mantendo nota mais alta para `+3 SM` se o diferencial técnico/garantia estiver claro.
  4. EQUAÇÃO DE VALOR (TANGIBILIZAÇÃO): penalize peças que exibem um preço solto sem especificar o que o cliente recebe em troca (volume/ml, porção/quantas pessoas serve, itens inclusos, duração) e recompense redutores claros de risco financeiro (Pix, parcelamento, frete/entrega). Para troca/reembolso, use `garantia`.
  - Esta diretiva prevalece sobre as âncoras genéricas de score para o Competitivo."""


def _spontaneous_clarity_rule(archetype: Archetype) -> str:
    if archetype != Archetype.ESPONTANEO:
        return ""
    return """- RÉGUA OBJETIVA DE CLAREZA E ATENÇÃO (ESPONTANEO):
  Antes de atribuir o `score`, verifique 3 elementos visuais na imagem:
  (A) O produto/evento/serviço principal é identificável em menos de 2 segundos?
  (B) O título principal e o gancho central são legíveis na tela do celular sem dar zoom?
  (C) Os textos secundários essenciais (data, local, validade ou chamada) têm contraste e tamanho legíveis, sem estarem espremidos ou rotacionados em fonte minúscula?
  - Se (A), (B) e (C) forem atendidos: o `score` deve ficar obrigatoriamente entre 7.5 e 9.5.
  - Se (A) e (B) forem atendidos, mas (C) falhar (por exemplo, rodapé pequeno ou texto lateral difícil de ler no celular, especialmente para doadores com `usa_so_celular = true` ou `60+`): o `score` deve ficar estritamente entre 5.5 e 7.0.
  - O `score` só pode cair abaixo de 5.0 se (A) ou (B) falharem gravemente.
  - Esta régua prevalece sobre as âncoras genéricas de score para o Espontâneo."""


def _text_first_rule() -> str:
    return (
        "- ORDEM OBRIGATÓRIA DENTRO DE CADA PERSONA: `persona_id`, "
        "`free_reaction`, `praise`, `objections`, `score`. Escreva a reação "
        "espontânea e as objeções ANTES de atribuir `score`; `score` é o último "
        "campo do objeto.\n"
        "- `free_reaction`: 1 a 3 frases em primeira pessoa, em português, "
        "dizendo o que a pessoa pensou nos primeiros 3 segundos ao ver a imagem "
        "e se compraria/participaria. Não resuma a arte em linguagem técnica.\n"
        "- `praise`: ponto forte percebido dentro do domínio do arquétipo, em "
        "primeira pessoa e com no máximo 240 caracteres; se não houver, retorne "
        "`null`.\n"
        "- Âncoras de `score` (0.0 a 10.0; maior = melhor):\n"
        "  0.0–3.0: rejeição imediata; falha visual ou ausência de informação "
        "impede totalmente a compra/ação.\n"
        "  3.5–6.0: dúvida/atrito alto; a oferta interessa, mas falta uma "
        "informação crítica para decidir.\n"
        "  6.5–8.0: intenção provável com ressalvas leves; oferta clara, "
        "confiável e com preço/ação visíveis.\n"
        "  8.5–10.0: intenção alta; tudo o que este arquétipo exige está "
        "explícito, legível e convincente na peça.\n"
        "- Não use 5.0 por padrão. O score deve ser consequência da reação e "
        "das objeções que a própria persona acabou de escrever."
    )


def _fix_list_rule(archetype: Archetype) -> str:
    base = (
        "- Preencha `top_fixes` com no máximo 3 itens, um para cada "
        "`objection_id` prioritário observado nas personas. Não repita o mesmo "
        "`objection_id` em dois itens. Cada item deve ter exatamente os campos "
        "`objection_id`, `axis` (`visual`, `offer` ou `channel`), "
        "`visual_problem` e `adjustment_instruction`. Use no máximo um item por "
        "eixo: Passo 1 oferta/condição, Passo 2 visual/leitura e Passo 3 "
        "canal/ação. Não fragmente identificação, atendimento e chamada em "
        "passos separados: todos pertencem ao eixo `channel`. Se a peça falha "
        "nesses três pontos, produza um único ajuste de canal com uma faixa de "
        "rodapé que reúna @ oficial, WhatsApp e bairro/morada. Proibido usar "
        "templates de marketplace.\n"
        "- Cada ajuste resolve apenas a própria objeção e não pode repetir a "
        "orientação de outro item."
    )
    if archetype == Archetype.COMPETITIVO:
        return base + (
            " Em objeções de preço (`preco_ausente`, `preco_percebido`, "
            "`parcelamento`, `pix_desconto`), oriente somente valor, lote ou "
            "condição de pagamento; não inclua convite para clicar, comprar ou "
            "acessar link."
        )
    if archetype == Archetype.ESPONTANEO:
        return base + (
            " Em `cta_ausente`, oriente somente onde e como comprar ou clicar; "
            "não repita preço, lote ou condição de pagamento. Em clareza, "
            "hierarquia e legibilidade, oriente somente o que destacar, "
            "encurtar ou tornar legível."
        )
    return base + (
        " Em confiança, identidade, garantia e atendimento, oriente somente "
        "prova, identificação ou política correspondente."
    )


def _price_absence_rule(archetype: Archetype) -> str:
    if archetype != Archetype.COMPETITIVO:
        return ""
    return (
        "- SEPARAÇÃO PREÇO AUSENTE vs. PREÇO PERCEBIDO: fora dos casos de saúde "
        "regulada e lançamento institucional, se o preço, valor, lote ou condição "
        "aparecer na imagem OU no texto do post, é PROIBIDO usar `preco_ausente`; "
        "avalie `preco_percebido`, `parcelamento`, `frete`, `prazo_entrega` ou "
        "`pix_desconto` conforme o caso. Use `preco_ausente` apenas quando não "
        "houver preço/condição em nenhum dos dois. Não transforme ausência de Pix "
        "em `pix_desconto`."
    )


def _offer_context_block(offer_context: str | None) -> str:
    text = (offer_context or "").strip()
    if not text:
        return (
            "CONTEXTO DA OFERTA: não informado.\n"
            "Não presuma que é evento pago, venda de ingresso ou produto físico. "
            "Se a arte não mostrar preço, ingresso, frete ou Pix, não invente esses dados."
        )
    return (
        "CONTEXTO DA OFERTA (informado pelo usuário; use para interpretar a oferta):\n"
        f'"""\n{text}\n"""\n'
        "Use este contexto para saber se há venda de ingresso, evento gratuito, produto, "
        "serviço etc. Não presuma informações que não estejam na arte ou neste contexto."
    )


def _caption_block(caption: str | None) -> str:
    text = (caption or "").strip()
    if not text:
        return "LEGENDA DO POST: não enviada.\nAvalie apenas a arte; não presuma texto que não aparece na imagem."
    return (
        "LEGENDA DO POST (contexto opcional escrito pelo anunciante):\n"
        f'"""\n{text}\n"""\n'
        "Use a legenda apenas como contexto da oferta e do tom. Ela não substitui a arte: "
        "não presuma elementos visuais que só existem no texto e não invente dados."
    )


def _donor_block(donor: dict[str, Any]) -> str:
    faixa = INCOME_RANGES.get(str(donor.get("renda_sm", "")))
    payload = {
        "persona_id": donor.get("persona_id"),
        "renda_sm": donor.get("renda_sm"),
        "renda_faixa": faixa,
        "idade": donor.get("idade"),
        "faixa_idade": donor.get("faixa_idade"),
        "usa_so_celular": float(donor.get("f5") or 0.0) >= 0.5,
        "escolaridade": donor.get("escolaridade"),
        "regiao_tic": donor.get("regiao_tic"),
        "f1": donor.get("f1"),
        "f2": donor.get("f2"),
        "f3": donor.get("f3"),
        "f4": donor.get("f4"),
        "f5": donor.get("f5"),
        "f6": donor.get("f6"),
    }
    return json.dumps(payload, ensure_ascii=False, sort_keys=False)


def build_prompt(
    archetype: Archetype | str,
    donors: list[dict[str, Any]],
    context: dict[str, Any] | None = None,
    round_number: int = 1,
    caption: str | None = None,
    offer_context: str | None = None,
) -> str:
    archetype = Archetype(archetype)
    if len(donors) != 12:
        raise ValueError("O prompt de lote exige exatamente 12 doadores.")
    allowed_items = ARCHETYPE_OBJECTIONS[archetype.value]
    taxonomy = "\n".join(
        f"- {item.value}: {OBJECTION_DESCRIPTIONS[item]} (no relatório: {OBJECTION_MEI_TITLES[item]})"
        for item in allowed_items
    )
    allowed = ", ".join(item.value for item in allowed_items)
    schema = json.dumps(_schema_for_archetype(LLMBatch, archetype), ensure_ascii=False)
    context_text = json.dumps(context or {}, ensure_ascii=False, sort_keys=True)
    donor_text = "\n".join(_donor_block(d) for d in donors)
    price_rule = _price_absence_rule(archetype)
    anti_jargon = _anti_jargon_rule()
    visual_fix = _visual_fix_rule()
    fix_list = _fix_list_rule(archetype)
    praise_rule = _praise_rule(archetype)
    text_first = _text_first_rule()
    identity_rule = _identity_rule()
    launch_rule = _launch_rule(archetype, caption, offer_context)
    score_focus_rule = _score_focus_rule(archetype)
    complementarity_rule = _complementarity_rule(caption)
    trust_context_rule = _trust_context_rule(archetype, caption, offer_context)
    independent_score_rule = _independent_score_rule(archetype)
    universal_rule = _universal_art_direction_rule()
    budget_rule = _competitive_value_rule(archetype)
    spontaneous_rule = _spontaneous_clarity_rule(archetype)
    health_rule = _regulated_health_rule(archetype, caption, offer_context)
    return f"""{ARCHETYPE_INSTRUCTIONS[archetype]}

{universal_rule}

Você avalia uma arte publicitária estática para um pequeno negócio brasileiro.
A imagem será enviada junto com este prompt. Não invente dados que não estão na imagem.

{_caption_block(caption)}

{_offer_context_block(offer_context)}

ARQUÉTIPO: {archetype.value}
RODADA: {round_number}
OBJEÇÕES PRIORITÁRIAS DESTE ARQUÉTIPO: {allowed}

TAXONOMIA OBRIGATÓRIA (use somente estes objection_id):
{taxonomy}

CONTEXTO AGREGADO DO PÚBLICO:
{context_text}

DOADORES (12 personas; responda exatamente uma vez para cada):
{donor_text}

REGRAS:
- Retorne somente JSON válido, sem markdown.
- `personas` deve ter exatamente 12 itens.
- Use os `persona_id` P01 a P12 exatamente como fornecidos.
{text_first}
{praise_rule}
{identity_rule}
{launch_rule}
{score_focus_rule}
{complementarity_rule}
{trust_context_rule}
{independent_score_rule}
{budget_rule}
{spontaneous_rule}
- `severity` vai de 1 a 3.
- Cada `objection_id` deve vir da taxonomia DESTE arquétipo; não use IDs de outro arquétipo.
- `evidence` deve citar o que na arte justifica a objeção, em primeira pessoa e de forma curta.
- Adapte identidade legal, garantia e atendimento ao contexto da oferta. Para evento/show, cobre produtora, casa de shows ou tiqueteira oficial; não exija CNPJ nem política de troca de produto.
{price_rule}
{health_rule}
{anti_jargon}
{visual_fix}
{fix_list}
- Use a faixa de renda exatamente como informada. `1_3` é a faixa intermediária; só use "baixa renda" para `ate_1`.
- Não presuma que o Texto do post aparece na imagem, mas use-o para não inventar falhas que ele já resolve.
- O contexto da oferta, quando existir, informa o tipo de oferta; não o trate como elemento visível da arte.
- Não repita `objection_id` na mesma persona.
- Se não houver objeção legítima do seu arquétipo, devolva `objections` vazio; não importe objeção de outro arquétipo.
- Se a arte estiver boa, `objections` pode ser vazio.

SCHEMA JSON:
{schema}
"""


def build_single_prompt(
    archetype: Archetype | str,
    donor: dict[str, Any],
    context: dict[str, Any] | None = None,
    caption: str | None = None,
    offer_context: str | None = None,
) -> str:
    """Prompt for a 1:1 medoid audit call."""
    archetype = Archetype(archetype)
    allowed_items = ARCHETYPE_OBJECTIONS[archetype.value]
    taxonomy = "\n".join(f"- {item.value}: {OBJECTION_DESCRIPTIONS[item]}" for item in allowed_items)
    allowed = ", ".join(item.value for item in allowed_items)
    schema = json.dumps(_schema_for_archetype(PersonaResult, archetype), ensure_ascii=False)
    context_text = json.dumps(context or {}, ensure_ascii=False, sort_keys=True)
    price_rule = _price_absence_rule(archetype)
    anti_jargon = _anti_jargon_rule()
    praise_rule = _praise_rule(archetype)
    text_first = _text_first_rule()
    identity_rule = _identity_rule()
    launch_rule = _launch_rule(archetype, caption, offer_context)
    score_focus_rule = _score_focus_rule(archetype)
    complementarity_rule = _complementarity_rule(caption)
    trust_context_rule = _trust_context_rule(archetype, caption, offer_context)
    independent_score_rule = _independent_score_rule(archetype)
    universal_rule = _universal_art_direction_rule()
    budget_rule = _competitive_value_rule(archetype)
    spontaneous_rule = _spontaneous_clarity_rule(archetype)
    health_rule = _regulated_health_rule(archetype, caption, offer_context)
    return f"""MODO: MEDOIDE 1:1
{ARCHETYPE_INSTRUCTIONS[archetype]}

{universal_rule}

Você avalia uma arte publicitária estática para um pequeno negócio brasileiro.
A imagem será enviada junto com este prompt. Não invente dados que não estão na imagem.

{_caption_block(caption)}

{_offer_context_block(offer_context)}

ARQUÉTIPO: {archetype.value}
PERSONA_ID: P01
OBJEÇÕES PERMITIDAS: {allowed}

TAXONOMIA OBRIGATÓRIA (use somente estes objection_id):
{taxonomy}

CONTEXTO AGREGADO:
{context_text}

DOADOR:
{_donor_block({**donor, "persona_id": "P01"})}

REGRAS:
- Retorne somente JSON válido, sem markdown.
- Retorne um único objeto de persona.
- Use `persona_id = "P01"`.
{text_first}
{praise_rule}
{identity_rule}
{launch_rule}
{score_focus_rule}
{complementarity_rule}
{trust_context_rule}
{independent_score_rule}
{budget_rule}
{spontaneous_rule}
- `severity` vai de 1 a 3.
- Cada `objection_id` deve vir da taxonomia DESTE arquétipo; não use IDs de outro arquétipo.
- `evidence` deve citar o que na arte justifica a objeção, em primeira pessoa e de forma curta.
- Adapte identidade legal, garantia e atendimento ao contexto da oferta. Para evento/show, cobre produtora, casa de shows ou tiqueteira oficial; não exija CNPJ nem política de troca de produto.
{price_rule}
{health_rule}
{anti_jargon}
- Use a faixa de renda exatamente como informada. `1_3` é a faixa intermediária; só use "baixa renda" para `ate_1`.
- Não presuma que o Texto do post aparece na imagem, mas use-o para não inventar falhas que ele já resolve.
- O contexto da oferta, quando existir, informa o tipo de oferta; não o trate como elemento visível da arte.
- Não repita `objection_id`.
- Se não houver objeção legítima do seu arquétipo, devolva `objections` vazio; não importe objeção de outro arquétipo.

SCHEMA JSON:
{schema}
"""
