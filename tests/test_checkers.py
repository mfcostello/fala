"""Proof for PT-01..07, L-02, L-04: the rule-based checkers.

Playbook rules: PT-01, PT-02, PT-03, PT-04, PT-05, PT-06, PT-07, L-02, L-04
"""

import unittest

import brazilianisms as br
import spanishisms as es
from tutor import check_text


def pairs(findings):
    return {(f.you_said.lower(), f.correct.lower()) for f in findings}


class Brazilianisms(unittest.TestCase):
    def test_examples_from_the_spec(self):
        found = pairs(br.check("Estou fazendo o café da manhã. Vou de trem ou de ônibus? Você quer?"))
        for p in [("estou fazendo", "estou a fazer"), ("café da manhã", "pequeno-almoço"),
                  ("trem", "comboio"), ("ônibus", "autocarro"), ("você", "tu")]:
            self.assertIn(p, found)

    def test_gerund_variants(self):
        self.assertIn(("estava comendo", "estava a comer"), pairs(br.check("Estava comendo.")))
        self.assertIn(("está partindo", "está a partir"), pairs(br.check("Ele está partindo.")))
        self.assertIn(("estou pondo", "estou a pôr"), pairs(br.check("Estou pondo a mesa.")))

    def test_gerund_false_positives(self):
        for ok in ["Onde estavas quando ela ligou?", "Está lindo!", "Fica no fundo da rua."]:
            self.assertEqual(br.check(ok), [], ok)

    def test_clitics(self):
        self.assertIn(("me chamo", "chamo-me"), pairs(br.check("Me chamo Mario.")))
        self.assertIn(("ele se chama", "ele chama-se"), pairs(br.check("O pai? Ele se chama Rui.")))

    def test_clitic_attractors_and_idioms_not_flagged(self):
        for ok in ["Não me chamo Rui.", "Acho que ele se lembra.", "Se calhar vamos amanhã.",
                   "Chamo-me Mario.", "Nos dias de festa comemos bacalhau.", "Se quiseres, vamos."]:
            self.assertEqual(br.check(ok), [], ok)

    def test_metro_is_european_metro_with_accent_is_not(self):  # PT-03
        self.assertEqual(check_text("Vamos de metro até à Foz.", speaker="tutor"), [])
        self.assertTrue(check_text("Vamos de metrô.", speaker="tutor"))

    def test_voces_plural_is_fine(self):
        self.assertEqual(br.check("Vocês querem café?"), [])

    def test_pt06_spelling(self):
        found = pairs(br.check("O contato e a recepção; uma acção óptima."))
        self.assertIn(("contato", "contacto"), found)
        self.assertIn(("recepção", "receção"), found)
        self.assertIn(("acção", "ação"), found)

    def test_pt06_spelling_skipped_for_learner_voice(self):
        self.assertEqual(br.check("o contato", speaker="learner", mode="voice"), [])
        self.assertNotEqual(br.check("o contato", speaker="tutor", mode="voice"), [])

    def test_pt07_porto_words_never_flagged_and_labelled(self):
        text = "Carago, bebemos um fino e um cimbalino, e depois uma francesinha!"
        self.assertEqual(br.check(text), [])
        self.assertEqual({w for w, _ in br.porto_words_in(text)},
                         {"carago", "fino", "cimbalino", "francesinha"})

    def test_l04_every_finding_has_pt_and_es_explanations(self):
        for f in br.check("Me chamo Ana, estou fazendo o suco. Você quer? O contato."):
            self.assertTrue(f.explanation and f.explanation_es and f.rule, f)

    def test_correct_european_text_is_clean(self):
        text = ("Olá! Chamo-me Joana e sou do Porto. Hoje estou a trabalhar, mas logo à noite "
                "apanho o autocarro. Queres tomar o pequeno-almoço comigo amanhã? "
                "Não me lembro do teu contacto.")
        self.assertEqual(check_text(text, speaker="tutor"), [])


class Spanishisms(unittest.TestCase):
    def test_words_and_false_friends(self):
        found = pairs(es.check("Yo quiero conhecer os teus padres y a tua noiva"))
        for p in [("yo", "eu"), ("quiero", "quero"), ("padres", "pais"), ("y", "e"), ("noiva", "namorada")]:
            self.assertIn(p, found)

    def test_constructions(self):
        self.assertIn(("vou a comer", "vou comer"), pairs(es.check("Vou a comer")))
        self.assertIn(("me gusta", "gosto de…"), pairs(es.check("Me gusta o vinho")))
        self.assertIn(("información", "informação"), pairs(es.check("a información")))

    def test_false_friends_not_flagged_for_tutor(self):
        self.assertEqual(es.check("Os padres da igreja", speaker="tutor"), [])

    def test_overlap_keeps_longest_and_short_words_survive(self):
        found = pairs(es.check("muy bien y tu"))
        self.assertIn(("muy", "muito"), found)
        self.assertIn(("y", "e"), found)

    def test_no_double_flag_across_checkers(self):
        # "Me gusta" is Spanish, not a clitic-placement error ("Gusta-me")
        found = pairs(check_text("Me gusta o vinho", speaker="learner"))
        self.assertIn(("me gusta", "gosto de…"), found)
        self.assertNotIn(("me gusta", "gusta-me"), found)


if __name__ == "__main__":
    unittest.main()
