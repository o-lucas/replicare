"""Fixed taxonomy for LLM objections."""
from __future__ import annotations

from enum import Enum


class ObjectionId(str, Enum):
    # Competitivo
    PRECO_PERCEBIDO = "preco_percebido"
    PRECO_AUSENTE = "preco_ausente"
    FRETE = "frete"
    PRAZO_ENTREGA = "prazo_entrega"
    PARCELAMENTO = "parcelamento"
    PIX_DESCONTO = "pix_desconto"
    # Metódico
    CONFIANCA_INSTITUCIONAL = "confianca_institucional"
    IDENTIDADE_LEGAL = "identidade_legal"
    GARANTIA = "garantia"
    PROVA_SOCIAL = "prova_social"
    ATENDIMENTO = "atendimento"
    # Espontâneo
    CLAREZA_OFERTA = "clareza_oferta"
    CTA_AUSENTE = "cta_ausente"
    HIERARQUIA_VISUAL = "hierarquia_visual"
    LEGIBILIDADE_MOBILE = "legibilidade_mobile"
    ADEQUACAO_PUBLICO = "adequacao_publico"


# Títulos em linguagem de balcão para o relatório do ME/MEI.
# O ID técnico continua sendo a chave canônica; este dicionário é só de
# apresentação e não altera a taxonomia nem a comparabilidade dos dados.
OBJECTION_MEI_TITLES: dict[ObjectionId, str] = {
    # Competitivo
    ObjectionId.PRECO_PERCEBIDO: "O preço parece alto pelo que entrega",
    ObjectionId.PRECO_AUSENTE: "Falta dizer quanto custa",
    ObjectionId.FRETE: "O frete encarece ou não está claro",
    ObjectionId.PRAZO_ENTREGA: "Não dá para saber quando chega",
    ObjectionId.PARCELAMENTO: "Falta informar opções de parcelamento ou condições de pagamento",
    ObjectionId.PIX_DESCONTO: "O Pix não mostra vantagem",
    # Metódico
    ObjectionId.CONFIANCA_INSTITUCIONAL: "Falta sinal de que quem anuncia é confiável",
    ObjectionId.IDENTIDADE_LEGAL: "Falta mostrar quem está vendendo",
    ObjectionId.GARANTIA: "Falta dizer se tem troca ou reembolso",
    ObjectionId.PROVA_SOCIAL: "Falta mostrar clientes ou avaliações",
    ObjectionId.ATENDIMENTO: "Falta dizer como falar com você",
    # Espontâneo
    ObjectionId.CLAREZA_OFERTA: "Não dá para entender de cara o que você vende",
    ObjectionId.CTA_AUSENTE: "Falta dizer onde comprar ou clicar",
    ObjectionId.HIERARQUIA_VISUAL: "Excesso de informação brigando por atenção",
    ObjectionId.LEGIBILIDADE_MOBILE: "O texto some na tela do celular",
    ObjectionId.ADEQUACAO_PUBLICO: "A oferta não fala com o público escolhido",
}


OBJECTION_DESCRIPTIONS: dict[ObjectionId, str] = {
    ObjectionId.PRECO_PERCEBIDO: "Preço visível percebido como alto para o benefício entregue.",
    ObjectionId.PRECO_AUSENTE: "Preço, lote ou condição de ingresso não informados.",
    ObjectionId.FRETE: "Frete pesa no total ou não está claro.",
    ObjectionId.PRAZO_ENTREGA: "Prazo de entrega incerto ou longo.",
    ObjectionId.PARCELAMENTO: "Faltam clareza e opções nas condições de pagamento.",
    ObjectionId.PIX_DESCONTO: "Pix mencionado sem vantagem percebida.",
    ObjectionId.CONFIANCA_INSTITUCIONAL: "Selos, reputação e sinais de segurança de quem anuncia.",
    ObjectionId.IDENTIDADE_LEGAL: "CNPJ, razão social, endereço e sinais de existência legal.",
    ObjectionId.GARANTIA: "Falta garantia, troca ou política de reembolso.",
    ObjectionId.PROVA_SOCIAL: "Faltam avaliações, clientes, prints ou outras provas sociais.",
    ObjectionId.ATENDIMENTO: "Canais de atendimento não estão claros.",
    ObjectionId.CLAREZA_OFERTA: "Não fica claro o que está sendo vendido.",
    ObjectionId.CTA_AUSENTE: "Chamada para ação fraca ou ausente.",
    ObjectionId.HIERARQUIA_VISUAL: "A informação principal não tem destaque suficiente.",
    ObjectionId.LEGIBILIDADE_MOBILE: "Texto pequeno, contraste baixo ou difícil no celular.",
    ObjectionId.ADEQUACAO_PUBLICO: "A oferta não conversa com o recorte selecionado.",
}

ARCHETYPE_OBJECTIONS: dict[str, tuple[ObjectionId, ...]] = {
    "Metodico": (
        ObjectionId.CONFIANCA_INSTITUCIONAL,
        ObjectionId.IDENTIDADE_LEGAL,
        ObjectionId.GARANTIA,
        ObjectionId.PROVA_SOCIAL,
        ObjectionId.ATENDIMENTO,
    ),
    "Competitivo": (
        ObjectionId.PRECO_PERCEBIDO,
        ObjectionId.PRECO_AUSENTE,
        ObjectionId.FRETE,
        ObjectionId.PRAZO_ENTREGA,
        ObjectionId.PARCELAMENTO,
        ObjectionId.PIX_DESCONTO,
    ),
    "Espontaneo": (
        ObjectionId.CLAREZA_OFERTA,
        ObjectionId.CTA_AUSENTE,
        ObjectionId.HIERARQUIA_VISUAL,
        ObjectionId.LEGIBILIDADE_MOBILE,
        ObjectionId.ADEQUACAO_PUBLICO,
    ),
}


def taxonomy_lines() -> list[str]:
    return [f"- {item.value}: {OBJECTION_DESCRIPTIONS[item]}" for item in ObjectionId]


def mei_title(objection_id: ObjectionId | str) -> str:
    """Rótulo de apresentação; devolve o ID se não houver tradução."""
    try:
        return OBJECTION_MEI_TITLES[ObjectionId(objection_id)]
    except (ValueError, KeyError):
        return str(objection_id)
