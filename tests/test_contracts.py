from __future__ import annotations

import unittest

from pydantic import ValidationError

from api.prompts import build_prompt
from api.schemas import Archetype, LLMBatch, PracticalFix
from api.taxonomy import OBJECTION_DESCRIPTIONS, OBJECTION_MEI_TITLES, ObjectionId


def persona(i: int, objection: ObjectionId | None = None) -> dict:
    return {
        "persona_id": f"P{i:02d}",
        "free_reaction": "Achei a arte clara, mas senti falta de informação para decidir.",
        "praise": "Achei a arte clara.",
        "objections": []
        if objection is None
        else [
            {
                "objection_id": objection.value,
                "severity": 2,
                "evidence": "A arte não mostra o dado.",
            }
        ],
        "score": 7.0,
    }


def batch() -> dict:
    return {
        "arquetipo": "Metodico",
        "rodada": 1,
        "personas": [persona(i) for i in range(1, 13)],
    }


class ContractTest(unittest.TestCase):
    def test_taxonomy_has_16_ids(self):
        self.assertEqual(len(ObjectionId), 16)
        self.assertIn(ObjectionId.IDENTIDADE_LEGAL, ObjectionId)

    def test_valid_batch(self):
        value = LLMBatch.model_validate(batch())
        self.assertEqual(len(value.personas), 12)
        self.assertEqual(value.personas[0].persona_id, "P01")

    def test_batch_requires_p01_to_p12(self):
        data = batch()
        data["personas"][0]["persona_id"] = "P13"
        with self.assertRaises(ValidationError):
            LLMBatch.model_validate(data)

    def test_batch_requires_12_personas(self):
        data = batch()
        data["personas"] = data["personas"][:11]
        with self.assertRaises(ValidationError):
            LLMBatch.model_validate(data)

    def test_duplicate_objection_is_rejected(self):
        data = batch()
        data["personas"][0]["objections"] = [
            {"objection_id": "confianca_institucional", "severity": 2, "evidence": "x"},
            {"objection_id": "confianca_institucional", "severity": 3, "evidence": "y"},
        ]
        with self.assertRaises(ValidationError):
            LLMBatch.model_validate(data)

    def test_invalid_taxonomy_id_is_rejected(self):
        data = batch()
        data["personas"][0]["objections"] = [
            {"objection_id": "objeção_inventada", "severity": 2, "evidence": "x"},
        ]
        with self.assertRaises(ValidationError):
            LLMBatch.model_validate(data)

    def test_persona_allows_missing_praise(self):
        data = batch()
        del data["personas"][0]["praise"]
        value = LLMBatch.model_validate(data)
        self.assertIsNone(value.personas[0].praise)

    def test_practical_fix_rejects_identical_problem_and_instruction(self):
        with self.assertRaises(ValidationError):
            PracticalFix.model_validate(
                {
                    "objection_id": "confianca_institucional",
                    "axis": "visual",
                    "visual_problem": "O rodapé está ilegível.",
                    "adjustment_instruction": "O rodapé está ilegível.",
                }
            )

    def test_practical_fix_limits_text(self):
        with self.assertRaises(ValidationError):
            PracticalFix.model_validate(
                {
                    "objection_id": "confianca_institucional",
                    "axis": "visual",
                    "visual_problem": "x" * 241,
                    "adjustment_instruction": "Aumente o texto do rodapé.",
                }
            )
        fix = PracticalFix.model_validate(
            {
                "objection_id": "confianca_institucional",
                "axis": "visual",
                "visual_problem": "O rodapé está ilegível.",
                "adjustment_instruction": "Aumente o texto do rodapé.",
            }
        )
        self.assertEqual(fix.objection_id, ObjectionId.CONFIANCA_INSTITUCIONAL)

    def test_batch_accepts_top_fixes(self):
        data = batch()
        data["arquetipo"] = "Espontaneo"
        data["top_fixes"] = [
            {
                "objection_id": "cta_ausente",
                "axis": "visual",
                "visual_problem": "O rodapé não mostra onde comprar.",
                "adjustment_instruction": "Adicione um botão no rodapé com a palavra Comprar.",
            }
        ]
        value = LLMBatch.model_validate(data)
        self.assertEqual(len(value.top_fixes), 1)

    def test_batch_rejects_duplicate_top_fix(self):
        data = batch()
        fix = {
            "objection_id": "confianca_institucional",
            "axis": "visual",
            "visual_problem": "O rodapé não mostra quem vende.",
            "adjustment_instruction": "Inclua o nome do negócio no rodapé.",
        }
        data["top_fixes"] = [fix, fix]
        with self.assertRaises(ValidationError):
            LLMBatch.model_validate(data)

    def test_llm_contract_rejects_agency_jargon(self):
        data = batch()
        data["personas"][0]["objections"] = [
            {"objection_id": "confianca_institucional", "severity": 2, "evidence": "Preciso melhorar o CTA."},
        ]
        with self.assertRaises(ValidationError):
            LLMBatch.model_validate(data)
        data = batch()
        data["personas"][0]["praise"] = "Boa hierarquia tipográfica."
        with self.assertRaises(ValidationError):
            LLMBatch.model_validate(data)
        with self.assertRaises(ValidationError):
            PracticalFix.model_validate(
                {
                    "objection_id": "confianca_institucional",
                    "axis": "visual",
                    "visual_problem": "O rodapé está ilegível.",
                    "adjustment_instruction": "Reduza a fricção no CTA.",
                }
            )

    def test_batch_rejects_repeated_adjustment_instructions(self):
        data = batch()
        data["arquetipo"] = "Espontaneo"
        data["top_fixes"] = [
            {
                "objection_id": "cta_ausente",
                "axis": "visual",
                "visual_problem": "O rodapé não mostra onde comprar.",
                "adjustment_instruction": "Inclua um botão de compra no rodapé.",
            },
            {
                "objection_id": "clareza_oferta",
                "axis": "visual",
                "visual_problem": "O título não diz o que é a oferta.",
                "adjustment_instruction": "Inclua um botão de compra no rodapé.",
            },
        ]
        with self.assertRaises(ValidationError):
            LLMBatch.model_validate(data)

    def test_foreign_archetype_objection_is_rejected(self):
        data = batch()
        data["personas"][0]["objections"] = [
            {"objection_id": "clareza_oferta", "severity": 2, "evidence": "x"},
        ]
        with self.assertRaises(ValidationError):
            LLMBatch.model_validate(data)

    def test_prompt_contains_12_donors(self):
        donors = [
            {
                "persona_id": f"P{i:02d}",
                "sexo": "F",
                "idade": 30,
                "renda_sm": "1_3",
                "escolaridade": "Media",
                "regiao_tic": "NE",
                "f1": 1,
                "f2": 0,
                "f3": 1,
                "f4": 1,
                "f5": 0,
                "f6": 0.5,
            }
            for i in range(1, 13)
        ]
        prompt = build_prompt(Archetype.METODICO, donors)
        self.assertIn("P01", prompt)
        self.assertIn("P12", prompt)
        self.assertIn("identidade_legal", prompt)
        self.assertIn("personas", prompt)

    def test_prompt_requires_12_donors(self):
        with self.assertRaises(ValueError):
            build_prompt("Metodico", [])

    def test_prompt_restricts_taxonomy_to_archetype(self):
        donors = [
            {
                "persona_id": f"P{i:02d}",
                "sexo": "F",
                "idade": 30,
                "renda_sm": "1_3",
                "escolaridade": "Media",
                "regiao_tic": "NE",
                "f1": 1,
                "f2": 0,
                "f3": 1,
                "f4": 1,
                "f5": 0,
                "f6": 0.5,
            }
            for i in range(1, 13)
        ]
        prompt = build_prompt(Archetype.METODICO, donors)
        self.assertIn("identidade_legal", prompt)
        self.assertIn("faixa intermediária", prompt)
        self.assertNotIn("clareza_oferta", prompt)
        self.assertNotIn("preco_percebido", prompt)
        self.assertIn(
            '"enum": ["confianca_institucional", "identidade_legal", "garantia", "prova_social", "atendimento"]',
            prompt,
        )

    def test_prompt_includes_offer_context(self):
        donors = [
            {
                "persona_id": f"P{i:02d}",
                "sexo": "F",
                "idade": 30,
                "renda_sm": "1_3",
                "escolaridade": "Media",
                "regiao_tic": "NE",
                "f1": 1,
                "f2": 0,
                "f3": 1,
                "f4": 1,
                "f5": 0,
                "f6": 0.5,
            }
            for i in range(1, 13)
        ]
        prompt = build_prompt(
            Archetype.COMPETITIVO,
            donors,
            offer_context="Evento gratuito, sem venda de ingressos.",
        )
        self.assertIn("CONTEXTO DA OFERTA", prompt)
        self.assertIn("Evento gratuito, sem venda de ingressos.", prompt)

    def test_prompt_includes_caption_when_present(self):
        donors = [
            {
                "persona_id": f"P{i:02d}",
                "sexo": "F",
                "idade": 30,
                "renda_sm": "1_3",
                "escolaridade": "Media",
                "regiao_tic": "NE",
                "f1": 1,
                "f2": 0,
                "f3": 1,
                "f4": 1,
                "f5": 0,
                "f6": 0.5,
            }
            for i in range(1, 13)
        ]
        prompt = build_prompt(
            Archetype.METODICO,
            donors,
            caption="Frete grátis acima de R$ 99 e parcelamento em 3x.",
        )
        self.assertIn("LEGENDA DO POST", prompt)
        self.assertIn("Frete grátis acima de R$ 99", prompt)
        self.assertIn("Não presuma que o Texto do post aparece na imagem", prompt)

    def test_prompt_states_caption_absent(self):
        donors = [
            {
                "persona_id": f"P{i:02d}",
                "sexo": "F",
                "idade": 30,
                "renda_sm": "1_3",
                "escolaridade": "Media",
                "regiao_tic": "NE",
                "f1": 1,
                "f2": 0,
                "f3": 1,
                "f4": 1,
                "f5": 0,
                "f6": 0.5,
            }
            for i in range(1, 13)
        ]
        prompt = build_prompt(Archetype.METODICO, donors, caption=None)
        self.assertIn("LEGENDA DO POST: não enviada", prompt)
        self.assertNotIn("contexto opcional escrito pelo anunciante", prompt)

    def test_mei_titles_are_channel_and_business_neutral(self):
        items = {item.value: title for item, title in OBJECTION_MEI_TITLES.items()}
        self.assertNotIn("loja", items["confianca_institucional"].lower())
        self.assertNotIn("parcelar", items["parcelamento"].lower())
        self.assertEqual(
            items["parcelamento"],
            "Falta informar opções de parcelamento ou condições de pagamento",
        )

    def test_identity_legal_description_uses_commercial_signals(self):
        description = OBJECTION_DESCRIPTIONS[ObjectionId.IDENTIDADE_LEGAL].casefold()
        self.assertNotIn("cnpj", description)
        self.assertNotIn("razão social", description)
        self.assertIn("perfil oficial", description)

    def test_prompt_has_anti_jargon_and_neutral_adjustment_rules(self):
        donors = [
            {
                "persona_id": f"P{i:02d}",
                "sexo": "F",
                "idade": 30,
                "renda_sm": "1_3",
                "escolaridade": "Media",
                "regiao_tic": "NE",
                "f1": 1,
                "f2": 0,
                "f3": 1,
                "f4": 1,
                "f5": 0,
                "f6": 0.5,
            }
            for i in range(1, 13)
        ]
        espontaneo = build_prompt(Archetype.ESPONTANEO, donors, round_number=1)
        self.assertIn("PROIBIDO usar os termos CTA, conversão", espontaneo)
        self.assertIn("Siglas de registro profissional (CRO/CRM) são permitidas", espontaneo)
        self.assertIn("`adjustment_instruction`", espontaneo)
        self.assertIn("Não cite ferramentas", espontaneo)
        self.assertIn("não repita o texto de `visual_problem`", espontaneo)
        self.assertIn("Cada ajuste resolve apenas a própria objeção", espontaneo)
        self.assertIn("Em `cta_ausente`, oriente somente onde e como", espontaneo)
        self.assertNotIn("Canva", espontaneo)
        competitivo = build_prompt(Archetype.COMPETITIVO, donors)
        self.assertIn("`praise`: null", competitivo)
        self.assertIn("não inclua convite para clicar", competitivo)


if __name__ == "__main__":
    unittest.main()
