"""Proof for M-01, M-02, L-01, T-03: the mistake log and SM-2.

Playbook rules: M-01, M-02, M-03, L-01, T-03
"""

import tempfile
import time
import unittest
from pathlib import Path

from memory import Memory, sm2
from tutor import Correction


def c(said="eu tem", right="eu tenho"):
    return Correction(you_said=said, correct=right, type="verb_conjugation", explanation="pt", explanation_es="es")


class SM2(unittest.TestCase):
    def test_good_answers_follow_1_6_ef_intervals(self):
        state = (0, 0, 2.5)
        intervals = []
        for _ in range(3):
            state = sm2(4, *state)
            intervals.append(state[1])
        self.assertEqual(intervals, [1, 6, 15])
        self.assertAlmostEqual(state[2], 2.5)

    def test_easy_raises_ef_and_fail_resets(self):
        self.assertAlmostEqual(sm2(5, 0, 0, 2.5)[2], 2.6)
        reps, interval, ef = sm2(1, 5, 40, 2.5)
        self.assertEqual((reps, interval), (0, 1))
        self.assertAlmostEqual(ef, 1.96)

    def test_ef_floor(self):
        self.assertEqual(sm2(0, 0, 0, 1.3)[2], 1.3)


class Log(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.mem = Memory(Path(self.tmp.name) / "t.db")

    def tearDown(self):
        self.mem.conn.close()
        self.tmp.cleanup()

    def test_m01_new_mistake_is_due_now(self):
        sid = self.mem.start_session()
        self.mem.log_mistake(c(), "eu tem fome", sid)
        self.assertEqual(len(self.mem.due()), 1)

    def test_m02_review_schedules_and_repeat_resets(self):
        mid = self.mem.log_mistake(c(), "eu tem fome")
        self.assertEqual(self.mem.review(mid, 4), 1)
        self.assertEqual(self.mem.due(), [])
        self.mem.log_mistake(c(), "eu tem sede")  # the same mistake again
        row = self.mem.due()[0]
        self.assertEqual((row["times_made"], row["reps"], row["context"]), (2, 0, "eu tem sede"))

    def test_t03_session_summary_counts_repeats(self):
        sid = self.mem.start_session()
        self.mem.log_mistake(c(), "a", sid)
        self.mem.log_mistake(c(), "b", sid)
        self.mem.log_mistake(c("y", "e"), "c", sid)
        rows = {r["you_said"]: r["n_session"] for r in self.mem.session_mistakes(sid)}
        self.assertEqual(rows, {"eu tem": 2, "y": 1})

    def test_m03_drill_target_fixes_every_mistake_in_the_sentence(self):
        from main import _corrected_sentence

        ctx = "Me chamo Mario e estou fazendo o jantar"
        self.mem.log_mistake(c("me chamo", "Chamo-me"), ctx)
        self.mem.log_mistake(c("estou fazendo", "estou a fazer"), ctx)
        target = _corrected_sentence(ctx, "me chamo", "Chamo-me", self.mem.corrections_in(ctx))
        self.assertEqual(target, "Chamo-me Mario e estou a fazer o jantar")

    def test_l01_level_default_and_validation(self):
        self.assertEqual(self.mem.level(), "A0")
        self.mem.set_level("A2")
        self.assertEqual(self.mem.level(), "A2")
        with self.assertRaises(ValueError):
            self.mem.set_level("Z9")


if __name__ == "__main__":
    unittest.main()
