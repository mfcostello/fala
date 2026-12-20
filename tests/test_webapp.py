"""Proof for the browser interface: the real HTTP server, a fake tutor, a temporary database.

Playbook rules: UI-01, UI-02, UI-03, UI-04, UI-06, UI-07, UI-08, L-05, T-03, T-06, M-03
Voices are the local ones (no internet, no credits); the tutor is scripted, so nothing is billed.
"""

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import numpy as np

import memory
import webapp
from tutor import Correction, TutorTurn

ROOT = Path(__file__).parents[1]


class ScriptedTutor:
    """Replies in pt-PT; corrects 'muy' and 'Me chamo' when the learner says them."""

    def generate(self, system, history, feedback=None):
        said = history[-1]["content"]
        fixes = []
        if "muy" in said:
            fixes.append(Correction(you_said="muy", correct="muito", type="spanish_interference",
                                    explanation="Diz-se «muito».", explanation_es="«Muy» es «muito»."))
        if "Me chamo" in said:
            fixes.append(Correction(you_said="Me chamo", correct="Chamo-me", type="clitics",
                                    explanation="O «me» vem depois.", explanation_es="El «me» va después."))
        if "pão" in said:
            fixes.append(Correction(you_said="pão", correct="o pão", type="other",
                                    explanation="Com artigo.", explanation_es="Con artículo."))
        return TutorTurn(reply="Olá! Queres um fino?", reply_es="¡Hola! ¿Quieres una caña?", corrections=fixes)


class WebApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = tempfile.mkstemp(suffix=".db")[1]
        cls.patch = mock.patch.object(webapp.Tutor, "mem", staticmethod(lambda: memory.Memory(cls.db)))
        cls.patch.start()
        cls.main_patch = mock.patch("main.Memory", lambda: memory.Memory(cls.db))
        cls.main_patch.start()
        cls.tutor = webapp.Tutor(online_voices=False, make=ScriptedTutor)
        cls.tutor.speaker.eleven = False
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), webapp.make_handler(cls.tutor))
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.patch.stop()
        cls.main_patch.stop()

    def get(self, path):
        with urllib.request.urlopen(self.base + path) as r:
            return r.status, r.headers.get("Content-Type"), r.read()

    def api(self, path, body=None, raw=None):
        data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
        req = urllib.request.Request(self.base + path, data=data, method="POST" if data is not None else "GET",
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            with e:
                return {"status": e.code, **json.load(e)}

    # UI-01 / UI-05 / UI-06: the page and its files are served, with Spanish hints in the markup
    def test_ui01_page_and_assets_are_served(self):
        status, ctype, body = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", ctype)
        html = body.decode()
        for needle in ("app.js", "app.css", 'lang="pt-PT"', "Falar", 'class="es">Hablar'):
            self.assertIn(needle, html)
        for asset, kind in (("/app.js", "javascript"), ("/app.css", "css"), ("/logo.svg", "svg"), ("/submark.svg", "svg"),
                            ("/fredoka.ttf", "font")):
            self.assertIn(kind, self.get(asset)[1])

    def test_ui01_only_safe_paths_are_served(self):
        for bad in ("/../webapp.py", "/webapp.py", "/audio/../../mistakes.db", "/audio/x.db"):
            with self.assertRaises(urllib.error.HTTPError) as cm:
                self.get(bad)
            cm.exception.close()

    def test_ui01_listens_on_localhost_only(self):
        src = (ROOT / "webapp.py").read_text()
        self.assertIn('_bind("127.0.0.1", port', src)
        # the network ("0.0.0.0") is opened only inside mobile mode (UI-14)
        mobile_part = src[src.index("def start_mobile("):src.index("def serve(")]
        self.assertEqual(src.count('"0.0.0.0"'), mobile_part.count('"0.0.0.0"'))

    # UI-02 / UI-06: home data, with the Spanish hints switched off from B1
    def test_ui02_home_and_level(self):
        home = self.api("/api/home")
        self.assertEqual(home["level"], "A0")
        self.assertTrue(home["spanish"])
        self.assertIn("next_scene", home)
        self.assertEqual(home["daily_goal"], 10)   # L-05: the home ring fills at 10 minutes
        before = home["scenes_today"]
        memory.Memory(self.db).log_scene("namorada-ola", "roleplay")
        self.assertEqual(self.api("/api/home")["scenes_today"], before + 1)   # the scene step ticks
        self.assertFalse(self.api("/api/level", {"level": "B1"})["spanish"])
        self.assertEqual(self.api("/api/level", {"level": "Z9"})["status"], 400)
        self.api("/api/level", {"level": "A0"})

    # T-04 / UI-04 / UI-07 / T-03: a conversation, with corrections shown (max 2) and all logged
    def test_ui04_talk_shows_at_most_two_corrections_and_logs_all(self):
        sid = self.api("/api/session/start", {})["session_id"]
        start = self.api("/api/talk/start", {"scene": "namorada-ola", "session_id": sid})
        self.assertEqual(start["who"], "Namorada")
        self.assertIn("situacao", start["intro"])
        self.assertTrue(start["turn"]["audio"].startswith("/audio/"))
        self.assertEqual(start["turn"]["reply_es"], "¡Hola! ¿Quieres una caña?")  # UI-07: ES (translation) button
        self.assertEqual(start["turn"]["porto_words"][0]["word"], "fino")          # PT-07 label
        status, ctype, audio = self.get(start["turn"]["audio"])
        self.assertTrue(ctype.startswith("audio/") and len(audio) > 1000)

        r = self.api("/api/talk/turn", {"talk_id": start["talk_id"], "text": "Me chamo Mario, muy bem, pão"})
        self.assertEqual(len(r["corrections"]), 2)
        self.assertEqual(r["more"], 1)
        self.assertTrue(r["corrections"][0]["explanation_es"])  # A0: Spanish line present (L-04)
        slow = self.api("/api/talk/slower", {"talk_id": start["talk_id"]})
        self.assertNotEqual(slow["audio"], r["turn"]["audio"])  # T-05: a slower rendering
        self.api("/api/talk/end", {"talk_id": start["talk_id"]})

        summary = self.api(f"/api/summary?session_id={sid}")
        self.assertEqual({m["you_said"].lower() for m in summary["mistakes"]}, {"muy", "me chamo", "pão"})
        self.assertEqual(self.api("/api/talk/turn", {"talk_id": start["talk_id"], "text": "x"})["status"], 404)

    def test_empty_turn_is_refused(self):
        start = self.api("/api/talk/start", {"scene": None})
        self.assertEqual(start["who"], "Joana")
        self.assertEqual(self.api("/api/talk/turn", {"talk_id": start["talk_id"], "text": "  "})["status"], 400)

    # UI-03: the mic's 16 kHz PCM reaches Whisper; silence gives no text
    def test_ui03_transcribe_accepts_pcm(self):
        self.assertEqual(self.api("/api/transcribe", raw=b"\x00\x00" * 100), {"text": ""})
        fake = mock.Mock()
        fake.transcribe.return_value = "olá"
        self.tutor.listener = fake
        pcm = (np.sin(np.arange(16000) / 5) * 8000).astype("<i2").tobytes()
        self.assertEqual(self.api("/api/transcribe", raw=pcm), {"text": "olá"})
        audio = fake.transcribe.call_args[0][0]
        self.assertEqual(audio.dtype, np.float32)
        self.assertEqual(len(audio), 16000)
        self.assertLessEqual(float(np.abs(audio).max()), 1.0)
        self.tutor.listener = None

    # T-06: listening scene, slow and natural audio, questions checked by keyword
    def test_t06_listening(self):
        sc = self.api("/api/listen/start?scene=mesa-almoco")
        self.assertEqual(len(sc["lines"]), 6)
        self.assertNotEqual(sc["lines"][0]["slow"], sc["lines"][0]["natural"])
        self.assertTrue(sc["questions"])
        self.assertTrue(self.api("/api/listen/check", {"scene": "mesa-almoco", "i": 1, "answer": "na cozinha"})["right"])
        self.assertFalse(self.api("/api/listen/check", {"scene": "mesa-almoco", "i": 1, "answer": "no carro"})["right"])
        self.assertEqual(self.api("/api/listen/start?scene=nao-existe")["status"], 404)

    # M-02 / M-03: drill queue, check against the fully corrected sentence, grade with SM-2
    def test_m03_drill_round(self):
        m = memory.Memory(self.db)
        c = Correction(you_said="estou fazendo", correct="estou a fazer", type="brazilianism",
                       explanation="Em Portugal: estar a + infinitivo.", explanation_es="Sin gerundio.")
        mid = m.log_mistake(c, context="Agora estou fazendo o jantar")
        items = self.api("/api/drill/queue")["items"]
        self.assertIn(mid, [i["id"] for i in items])
        r = self.api("/api/drill/check", {"id": mid, "answer": "Agora estou a fazer o jantar"})
        self.assertEqual(r["target"], "Agora estou a fazer o jantar")
        self.assertEqual(r["suggested"], 3)
        g = self.api("/api/drill/grade", {"id": mid, "grade": 3})
        self.assertEqual((g["days"], g["again"]), (1, False))
        self.assertEqual(self.api("/api/drill/grade", {"id": mid, "grade": 9})["status"], 400)

    # UI-08: progress has minutes, streak, mistakes by type and the four goals
    def test_ui08_progress(self):
        p = self.api("/api/progress")
        self.assertEqual(len(p["days"]), 7)
        self.assertEqual([g["id"] for g in p["goals"]], ["G-1", "G-2", "G-3", "G-4"])
        self.assertIn("streak", p)
        for g in p["goals"]:   # a goal not started yet says so, instead of showing a bare 0
            self.assertIn("empty", g)
            if g["empty"] is None:
                self.assertTrue(g["stat"])
        for t in p["by_type"]:
            self.assertTrue(t["label"] and t["label_es"])

    def test_l05_daily_scene_and_budgets(self):
        s = self.api("/api/session/start", {})
        self.assertEqual((s["drill_budget"], s["scene_budget"]), (300, 480))
        self.assertIn(self.api("/api/daily/scene")["scene"]["kind"], ("roleplay", "listening"))


class Streak(unittest.TestCase):
    def test_ui08_streak_and_minutes(self):
        import time

        m = memory.Memory(tempfile.mkstemp(suffix=".db")[1])
        for days_ago in (0, 1, 2, 4):  # today, yesterday, 2 days ago; a gap; 4 days ago
            t = time.time() - days_ago * 86400
            m.conn.execute("INSERT INTO sessions (started_at, level, ended_at) VALUES (?, 'A0', ?)", (t, t + 600))
        m.conn.commit()
        self.assertEqual(m.streak(), 3)
        self.assertAlmostEqual(m.minutes_by_day(7)[-1][1], 10, places=3)


if __name__ == "__main__":
    unittest.main()
