"""Proof for T-04, T-06, PT-01..07 on the templates: scenes are complete, answerable, and in pt-PT.

Playbook rules: T-04, T-06, PT-05, PT-07, G-1, G-2, G-3
"""

import re
import unittest
from pathlib import Path

import scenes
import tts
from stt import normalize
from tutor import check_text

PLAYBOOK_IDS = set(re.findall(r"\*\*([A-Z]+-\d+)", (Path(__file__).parents[1] / "PLAYBOOK.md").read_text()))


class Scenes(unittest.TestCase):
    def setUp(self):
        self.all = scenes.load_all()

    def test_there_are_scenes_for_each_mode(self):
        kinds = {(s.kind, s.meta["mode"]) for s in self.all}
        self.assertIn(("roleplay", "girlfriend"), kinds)   # T-04
        self.assertIn(("roleplay", "family"), kinds)       # T-04
        self.assertIn(("listening", "family"), kinds)      # T-06

    def test_meta_is_valid(self):
        for s in self.all:
            self.assertIn(s.kind, {"roleplay", "listening"}, s.name)
            self.assertIn(s.meta["level"], {"A0", "A1", "A2", "B1", "B2", "C1"}, s.name)
            for rid in s.serves:
                self.assertIn(rid, PLAYBOOK_IDS, f"{s.name} serves unknown rule {rid}")

    def test_roleplays_are_complete(self):
        for s in self.all:
            if s.kind == "roleplay":
                for sec in ("Papel", "Situação", "Situación", "Palavras úteis"):
                    self.assertTrue(s.section(sec), f"{s.name}: missing {sec}")
                self.assertIn(s.meta.get("voice"), tts.VOICES, s.name)

    def test_listening_scenes_have_several_voices_and_answerable_questions(self):
        for s in self.all:
            if s.kind != "listening":
                continue
            voices = s.voices()
            self.assertGreaterEqual(len(set(voices.values())), 3, s.name)
            self.assertGreaterEqual(len(s.dialogue()), 5, s.name)
            for who, _ in s.dialogue():
                self.assertIn(voices.get(who), tts.VOICES, f"{s.name}: no voice for {who}")
            # who said it counts: each speaker has their own voice
            dialogue = normalize(" ".join(f"{who} {line}" for who, line in s.dialogue()))
            self.assertGreaterEqual(len(s.questions()), 2, s.name)
            for q, keywords in s.questions():
                self.assertTrue(any(normalize(k) in dialogue for k in keywords),
                                f"{s.name}: answer to '{q}' is not in the dialogue")

    def test_portuguese_text_is_european(self):
        """PT-01..07: everything the learner hears or reads in Portuguese passes the checkers."""
        for s in self.all:
            text = " ".join(s.section(n) for n in ("Situação", "Diálogo", "Perguntas", "Palavras úteis"))
            text = re.sub(r"^\s*\w+:", " ", text, flags=re.M)  # speaker names
            self.assertEqual(check_text(text, speaker="tutor"), [], s.name)


if __name__ == "__main__":
    unittest.main()
