from __future__ import annotations

import unittest

from pydantic import ValidationError

from api.prompts import build_prompt
from api.schemas import Archetype, LoteLLM, PracticalFix
from api.taxonomy import ObjectionId


def persona(i: int, objection: ObjectionId | None = None) -> dict:
    return {
        "persona_id": f"P{i:02d}",
        "score": 7.0,
        "objections": [] if objection is None else [{
            "objection_id": objection.value,
            "severity": 2,
            "evidence": "A arte não mostra o dado.",
        }],
        "summary": "Leitura sintética.",
        "ponto_positivo": "Achei a arte clara.",
        "ponto_negativo": "Senti falta de informação.",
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
        value = LoteLLM.model_validate(batch())
        self.assertEqual(len(value.personas), 12)
        self.assertEqual(value.personas[0].persona_id, "P01")

    def test_batch_requires_p01_to_p12(self):
        data = batch()
        data["personas"][0]["persona_id"] = "P13"
        with self.assertRaises(ValidationError):
            LoteLLM.model_validate(data)

    def test_batch_requires_12_personas(self):
        data = batch()
        data["personas"] = data["personas"][:11]
        with self.assertRaises(ValidationError):
            LoteLLM.model_validate(data)

    def test_duplicate_objection_is_rejected(self):
        data = batch()
        data["personas"][0]["objections"] = [
            {"objection_id": "confianca_institucional", "severity": 2, "evidence": "x"},
            {"objection_id": "confianca_institucional", "severity": 3, "evidence": "y"},
        ]
        with self.assertRaises(ValidationError):
            LoteLLM.model_validate(data)

    def test_invalid_taxonomy_id_is_rejected(self):
        data = batch()
        data["personas"][0]["objections"] = [
            {"objection_id": "objeção_inventada", "severity": 2, "evidence": "x"},
        ]
        with self.assertRaises(ValidationError):
            LoteLLM.model_validate(data)

    def test_persona_allows_missing_positive_and_negative_messages(self):
        data = batch()
        del data["personas"][0]["ponto_positivo"]
        value = LoteLLM.model_validate(data)
        self.assertIsNone(value.personas[0].ponto_positivo)

    def test_practical_fix_rejects_identical_problem_and_instruction(self):
        with self.assertRaises(ValidationError):
            PracticalFix.model_validate({
                "objection_id": "confianca_institucional",
                "visual_problem": "O rodapé está ilegível.",
                "canva_instruction": "O rodapé está ilegível.",
                "suggested_art_text": "Compra segura",
            })

    def test_practical_fix_limits_text_and_badge_words(self):
        with self.assertRaises(ValidationError):
            PracticalFix.model_validate({
                "objection_id": "confianca_institucional",
                "visual_problem": "x" * 241,
                "canva_instruction": "Aumente o texto do rodapé.",
                "suggested_art_text": "Compra segura",
            })
        with self.assertRaises(ValidationError):
            PracticalFix.model_validate({
                "objection_id": "confianca_institucional",
                "visual_problem": "O rodapé está ilegível.",
                "canva_instruction": "Aumente o texto do rodapé.",
                "suggested_art_text": "Um selo com muitas palavras demais aqui mesmo",
            })
        fix = PracticalFix.model_validate({
            "objection_id": "confianca_institucional",
            "visual_problem": "O rodapé está ilegível.",
            "canva_instruction": "Aumente o texto do rodapé.",
            "suggested_art_text": "Compra segura e garantida",
        })
        self.assertEqual(fix.objection_id, ObjectionId.CONFIANCA_INSTITUCIONAL)

    def test_batch_accepts_top_fixes_and_draft_caption(self):
        data = batch()
        data["arquetipo"] = "Espontaneo"
        data["top_fixes"] = [{
            "objection_id": "cta_ausente",
            "visual_problem": "O rodapé não mostra onde comprar.",
            "canva_instruction": "Adicione um botão no rodapé com a palavra Comprar.",
            "suggested_art_text": "Compre agora pelo link",
        }]
        data["draft_caption"] = "Garanta o seu.\n[data/horário] · [local]\nLink na bio."
        value = LoteLLM.model_validate(data)
        self.assertEqual(len(value.top_fixes), 1)
        self.assertTrue(value.draft_caption)

    def test_draft_caption_is_restricted_to_espontaneo_round_one(self):
        data = batch()
        data["draft_caption"] = "Legenda fora da chamada permitida."
        with self.assertRaises(ValidationError):
            LoteLLM.model_validate(data)

    def test_batch_rejects_duplicate_top_fix(self):
        data = batch()
        fix = {
            "objection_id": "confianca_institucional",
            "visual_problem": "O rodapé não mostra quem vende.",
            "canva_instruction": "Inclua o nome da loja no rodapé.",
            "suggested_art_text": "Loja com CNPJ",
        }
        data["top_fixes"] = [fix, fix]
        with self.assertRaises(ValidationError):
            LoteLLM.model_validate(data)

    def test_foreign_archetype_objection_is_rejected(self):
        data = batch()
        data["personas"][0]["objections"] = [
            {"objection_id": "clareza_oferta", "severity": 2, "evidence": "x"},
        ]
        with self.assertRaises(ValidationError):
            LoteLLM.model_validate(data)

    def test_prompt_contains_12_donors(self):
        donors = [
            {"persona_id": f"P{i:02d}", "sexo": "F", "idade": 30, "renda_sm": "1_3",
             "escolaridade": "Media", "regiao_tic": "NE",
             "f1": 1, "f2": 0, "f3": 1, "f4": 1, "f5": 0, "f6": 0.5}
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
            {"persona_id": f"P{i:02d}", "sexo": "F", "idade": 30, "renda_sm": "1_3",
             "escolaridade": "Media", "regiao_tic": "NE",
             "f1": 1, "f2": 0, "f3": 1, "f4": 1, "f5": 0, "f6": 0.5}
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

    def test_prompt_includes_oferta_context(self):
        donors = [
            {"persona_id": f"P{i:02d}", "sexo": "F", "idade": 30, "renda_sm": "1_3",
             "escolaridade": "Media", "regiao_tic": "NE",
             "f1": 1, "f2": 0, "f3": 1, "f4": 1, "f5": 0, "f6": 0.5}
            for i in range(1, 13)
        ]
        prompt = build_prompt(
            Archetype.COMPETITIVO, donors,
            contexto_oferta="Evento gratuito, sem venda de ingressos.",
        )
        self.assertIn("CONTEXTO DA OFERTA", prompt)
        self.assertIn("Evento gratuito, sem venda de ingressos.", prompt)

    def test_prompt_includes_legenda_when_present(self):
        donors = [
            {"persona_id": f"P{i:02d}", "sexo": "F", "idade": 30, "renda_sm": "1_3",
             "escolaridade": "Media", "regiao_tic": "NE",
             "f1": 1, "f2": 0, "f3": 1, "f4": 1, "f5": 0, "f6": 0.5}
            for i in range(1, 13)
        ]
        prompt = build_prompt(
            Archetype.METODICO, donors,
            legenda="Frete grátis acima de R$ 99 e parcelamento em 3x.",
        )
        self.assertIn("LEGENDA DO POST", prompt)
        self.assertIn("Frete grátis acima de R$ 99", prompt)
        self.assertIn("não a trate como parte visível da arte", prompt)

    def test_prompt_states_legenda_absent(self):
        donors = [
            {"persona_id": f"P{i:02d}", "sexo": "F", "idade": 30, "renda_sm": "1_3",
             "escolaridade": "Media", "regiao_tic": "NE",
             "f1": 1, "f2": 0, "f3": 1, "f4": 1, "f5": 0, "f6": 0.5}
            for i in range(1, 13)
        ]
        prompt = build_prompt(Archetype.METODICO, donors, legenda=None)
        self.assertIn("LEGENDA DO POST: não enviada", prompt)
        self.assertNotIn("contexto opcional escrito pelo anunciante", prompt)

    def test_prompt_has_anti_jargon_visual_fix_and_caption_rules(self):
        donors = [
            {"persona_id": f"P{i:02d}", "sexo": "F", "idade": 30, "renda_sm": "1_3",
             "escolaridade": "Media", "regiao_tic": "NE",
             "f1": 1, "f2": 0, "f3": 1, "f4": 1, "f5": 0, "f6": 0.5}
            for i in range(1, 13)
        ]
        espontaneo = build_prompt(Archetype.ESPONTANEO, donors, round_number=1)
        self.assertIn("PROIBIDO usar os termos CTA, CRO, conversão", espontaneo)
        self.assertIn("`draft_caption` com uma legenda de 2 a 4 linhas", espontaneo)
        self.assertIn("R$ [valor]", espontaneo)
        self.assertIn("não pode repetir o texto de `visual_problem`", espontaneo)
        metodico = build_prompt(Archetype.METODICO, donors, round_number=1)
        self.assertIn("`draft_caption` deve ser null", metodico)
        competitivo = build_prompt(Archetype.COMPETITIVO, donors)
        self.assertIn("`ponto_positivo`: null", competitivo)


if __name__ == "__main__":
    unittest.main()
