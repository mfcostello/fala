"""Proof for T-01, T-02, T-03, T-05, PT-07, P-02: one conversation turn, with a fake LLM.

Playbook rules: T-01, T-02, T-03, T-05, P-02, PT-07, L-04
"""

import unittest

from tutor import LEVELS, Correction, TutorSession, TutorTurn, _json_schema


def turn(reply, corrections=()):
    return TutorTurn(reply=reply, reply_es="(es)", corrections=list(corrections))


def corr(said, right, type_="verb_conjugation"):
    return Correction(you_said=said, correct=right, type=type_, explanation="Explicação.", explanation_es="Explicación.")


class FakeTutor:
    """P-02: any object with generate() works as the tutor."""

    def __init__(self, *drafts):
        self.drafts, self.calls = list(drafts), []

    def generate(self, system, history, feedback=None):
        self.calls.append((system, list(history), feedback))
        return self.drafts.pop(0)


class TutorTurns(unittest.TestCase):
    def test_t01_schema_is_strict(self):
        s = _json_schema()
        self.assertFalse(s["additionalProperties"])
        item = s["properties"]["corrections"]["items"]
        self.assertEqual(set(item["required"]), {"you_said", "correct", "type", "explanation", "explanation_es"})

    def test_t02_brazilian_reply_is_regenerated(self):
        fake = FakeTutor(turn("Você está fazendo o quê?"), turn("O que estás a fazer?"))
        res = TutorSession(fake, "A0").turn("Olá")
        self.assertEqual(res.reply, "O que estás a fazer?")
        self.assertEqual(res.regenerations, 1)
        self.assertFalse(res.still_slipped)
        self.assertIsNone(fake.calls[0][2])
        self.assertIn("PT-02", fake.calls[1][2])
        self.assertEqual(len(res.rejected), 1)

    def test_t02_slips_in_corrections_count_too(self):
        bad = turn("Muito bem!", [corr("eu vai", "eu estou indo")])
        good = turn("Muito bem!", [corr("eu vai", "eu vou")])
        res = TutorSession(FakeTutor(bad, good), "A0").turn("eu vai")
        self.assertEqual(res.regenerations, 1)

    def test_t02_quoted_wrong_forms_are_allowed(self):
        t = turn("Muito bem!", [Correction(you_said="estou fazendo", correct="estou a fazer", type="brazilianism",
                                           explanation="Não se diz «estou fazendo»: diz-se «estou a fazer».",
                                           explanation_es="x")])
        res = TutorSession(FakeTutor(t), "A0").turn("estou fazendo")
        self.assertEqual(res.regenerations, 0)

    def test_t02_gives_up_after_two_regenerations_and_flags_it(self):
        fake = FakeTutor(turn("Você quer?"), turn("Você quer?"), turn("Você quer?"))
        res = TutorSession(fake, "A0").turn("Olá")
        self.assertEqual(len(fake.calls), 3)
        self.assertTrue(res.still_slipped)

    def test_t03_at_most_two_shown_all_logged(self):
        llm = [corr("eu tem", "eu tenho"), corr("a problema", "o problema", "gender"), corr("em a", "na", "prepositions")]
        res = TutorSession(FakeTutor(turn("Ok!", llm)), "A0").turn("eu tem a problema em a casa, y tu?")
        self.assertEqual(len(res.shown), 2)
        self.assertEqual(len(res.corrections), 4)  # 3 from the LLM + "y" from the Spanish checker
        self.assertIn("y", [c.you_said for c in res.shown])  # a checker finding makes the top 2

    def test_checker_does_not_duplicate_llm_correction(self):
        llm = [corr("estou fazendo", "estou a fazer", "brazilianism")]
        res = TutorSession(FakeTutor(turn("Ok!", llm)), "A0").turn("estou fazendo o jantar")
        self.assertEqual(len(res.corrections), 1)

    def test_pt07_porto_words_labelled(self):
        res = TutorSession(FakeTutor(turn("Queres um fino?")), "A0").turn("Olá")
        self.assertEqual([w for w, _ in res.porto_words], ["fino"])

    def test_t05_level_sets_length_speed_and_spanish(self):
        system = TutorSession(FakeTutor(), "A0").system("voice")
        self.assertIn(LEVELS["A0"]["length"], system)
        self.assertGreater(LEVELS["A0"]["slowness"], LEVELS["B1"]["slowness"])
        self.assertTrue(LEVELS["A2"]["spanish"])
        self.assertFalse(LEVELS["B1"]["spanish"])

    def test_history_window_starts_with_user(self):
        fake = FakeTutor(*[turn("Ok.") for _ in range(15)])
        s = TutorSession(fake, "A0")
        for i in range(15):
            s.turn(f"frase {i}")
        self.assertEqual(fake.calls[-1][1][0]["role"], "user")


if __name__ == "__main__":
    unittest.main()


class ClaudeCodePromptTest(unittest.TestCase):
    """P-02: the claude -p provider sends the whole conversation and the checker's note."""

    def test_prompt_has_history_and_feedback(self):
        from tutor import ClaudeCodeTutor, make_tutor

        prompt = ClaudeCodeTutor._prompt(
            [{"role": "assistant", "content": "Olá!"}, {"role": "user", "content": "Oi, tudo bem?"}],
            "Use «Olá» instead of «Oi».")
        self.assertIn("TUTOR: Olá!", prompt)
        self.assertIn("LEARNER: Oi, tudo bem?", prompt)
        self.assertIn("OPERATOR NOTE", prompt)
        self.assertNotIn("OPERATOR NOTE", ClaudeCodeTutor._prompt([], None))
        self.assertIsInstance(make_tutor(), ClaudeCodeTutor)
