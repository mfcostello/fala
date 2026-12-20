"""The tutor in the browser: a small local web server and its JSON API.

Playbook rules: UI-01, UI-14, UI-02, UI-03, UI-04, UI-06, UI-07, UI-08, L-04, L-05, T-03, T-04, T-05, T-06, M-03, G-1, G-2, G-3, G-4

    python main.py web          starts it on http://127.0.0.1:8765 and opens the browser
    python main.py web --movil  also opens it to the iPhone on the home Wi-Fi (UI-14, see mobile.py)

The page (web/) does the screens; this file does the work, with the same tutor, checkers,
voices and memory as the terminal version. It listens on 127.0.0.1 only: nothing on the
network can reach it, and it answers only requests addressed to 127.0.0.1/localhost (so a web page
can't reach it through DNS rebinding). Mobile mode adds a second, https server for the phone that
lets in only a paired phone (one-time code, then a session cookie). The browser records the mic as 16 kHz mono 16-bit PCM, so Whisper gets
the same input as from the terminal (no audio decoding needed).
"""

import json
import re
import ssl
import threading
import traceback
import urllib.parse
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np

import mobile
import scenes as scenes_mod
import tts
from memory import GRADES, LEVELS, Memory
from tutor import FREE_ROLE, LEVELS as STYLE, TutorError, TutorSession, make_tutor

ROOT = Path(__file__).parent
WEB = ROOT / "web"
DRILL_BUDGET, SCENE_BUDGET = 5 * 60, 8 * 60   # L-05, the same as the terminal session
DAILY_GOAL_MIN = 10                            # L-05: 10-15 minutes a day; the home ring fills at 10
FREE_SCENE = "conversa-livre"

TYPE_LABELS = {  # UI-06/UI-08: pt-PT name, Spanish hint
    "verb_conjugation": ("Verbos", "Conjugación"),
    "gender": ("Género", "Género"),
    "prepositions": ("Preposições", "Preposiciones"),
    "brazilianism": ("Português do Brasil", "Brasileñismos"),
    "spanish_interference": ("Espanhol", "Interferencia del español"),
    "clitics": ("Pronomes (me, te, se)", "Pronombres átonos"),
    "vocabulary": ("Vocabulário", "Vocabulario"),
    "spelling": ("Ortografia", "Ortografía"),
    "other": ("Outros", "Otros"),
}


class HttpError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


class Tutor:
    """State shared by all requests: one learner, one browser."""

    def __init__(self, provider: str = "claude-code", model: str | None = None, whisper: str = "small",
                 online_voices: bool = True, make=None):
        self.provider, self.model, self.whisper = provider, model, whisper
        self.make_tutor = make or (lambda: make_tutor(provider, model))
        self.speaker = tts.Speaker(online=online_voices)
        self.listener = None
        self.talks: dict[str, dict] = {}
        self.voice_lock, self.ear_lock = threading.Lock(), threading.Lock()

    # helpers -------------------------------------------------------------
    @staticmethod
    def mem() -> Memory:
        return Memory()  # one connection per request: sqlite connections stay in their thread

    def style(self, mem: Memory) -> dict:
        return STYLE[mem.level()]

    def audio(self, text: str, voice: str, slowness: float) -> str:
        with self.voice_lock:
            return "/audio/" + self.speaker.render(text, voice, slowness).name

    def scene(self, name: str):
        for s in scenes_mod.load_all():
            if s.name == name:
                return s
        raise HttpError(404, f"Cena desconhecida: {name}")

    # home and progress (UI-02, UI-08) -------------------------------------
    def home(self, _q=None) -> dict:
        from main import pick_scene

        mem = self.mem()
        days = mem.minutes_by_day(7)
        nxt = pick_scene(mem, mem.level())
        return {
            "level": mem.level(), "levels": list(LEVELS), "spanish": self.style(mem)["spanish"],
            "streak": mem.streak(), "today_minutes": round(days[-1][1]),
            "week_minutes": round(sum(m for _, m in days)), "due": mem.stats()["due"],
            "next_scene": nxt and {"name": nxt.name, "title": nxt.title, "kind": nxt.kind},
            "scenes_today": mem.scenes_today(), "daily_goal": DAILY_GOAL_MIN,
        }

    def scenes(self, _q=None) -> dict:
        mem = self.mem()
        last = mem.last_scene_runs()
        out = []
        for s in scenes_mod.load_all():
            out.append({"name": s.name, "title": s.title, "kind": s.kind, "mode": s.meta.get("mode"),
                        "level": s.meta["level"], "situacao": s.section("Situação"),
                        "situacion": s.section("Situación"), "done": s.name in last,
                        "open": LEVELS.index(s.meta["level"]) <= LEVELS.index(mem.level())})
        return {"scenes": out}

    def progress(self, _q=None) -> dict:
        mem = self.mem()
        modes = {s.name: s.meta.get("mode") for s in scenes_mod.load_all()}
        modes[FREE_SCENE] = "girlfriend"
        runs = {"girlfriend": 0, "family": 0, "listening": 0}
        scores = []
        for r in mem.scene_counts():
            if r["kind"] == "listening":
                runs["listening"] += r["n"]
                if r["avg_score"] is not None:
                    scores.append(r["avg_score"])
            elif modes.get(r["scene"]) in runs:
                runs[modes[r["scene"]]] += r["n"]
        recent = mem.conn.execute("SELECT score FROM scene_runs WHERE kind = 'listening' "
                                  "ORDER BY at DESC LIMIT 5").fetchall()
        listen_avg = round(100 * sum(r[0] for r in recent) / len(recent)) if recent else None
        this_week, last_week = mem.accent_mistakes_by_week()
        by_type = [{**t, "label": TYPE_LABELS.get(t["type"], (t["type"], t["type"]))[0],
                    "label_es": TYPE_LABELS.get(t["type"], (t["type"], t["type"]))[1]}
                   for t in mem.mistakes_by_type()]
        return {
            "streak": mem.streak(), "days": mem.minutes_by_day(7), "by_type": by_type,
            "spanish": self.style(mem)["spanish"],
            "goals": [
                {"id": "G-1", "title": "Conversar 5 minutos com a namorada",
                 "es": "Hablar 5 minutos con tu novia", "stat": f"{runs['girlfriend']} conversas",
                 "empty": None if runs["girlfriend"] else "Ainda não começaste. Uma conversa curta chega."},
                {"id": "G-2", "title": "Perceber a mesa da família", "es": "Entender la mesa familiar",
                 "stat": f"{runs['listening']} cenas ouvidas"
                         + (f" · {listen_avg}% certas (últimas 5)" if listen_avg is not None else ""),
                 "empty": None if runs["listening"] else "Ainda não ouviste nenhuma cena da mesa."},
                {"id": "G-3", "title": "Falar com os pais dela", "es": "Hablar con sus padres",
                 "stat": f"{runs['family']} conversas com a família",
                 "empty": None if runs["family"] else "Ainda não falaste com os pais dela."},
                {"id": "G-4", "title": "Soar português", "es": "Sonar portugués",
                 "stat": f"{this_week} erros de sotaque esta semana (semana passada: {last_week})",
                 "trend": "down" if this_week < last_week else "up" if this_week > last_week else "same",
                 "empty": None if this_week or last_week or any(runs.values())
                 else "Aparece depois das primeiras conversas: menos erros de sotaque é bom sinal."},
            ],
        }

    def set_level(self, body) -> dict:
        mem = self.mem()
        try:
            mem.set_level(body["level"])
        except ValueError as e:
            raise HttpError(400, str(e))
        return self.home()

    # sessions (L-05, T-03) --------------------------------------------------
    def session_start(self, _body=None) -> dict:
        return {"session_id": self.mem().start_session(), "drill_budget": DRILL_BUDGET,
                "scene_budget": SCENE_BUDGET}

    def daily_scene(self, _q=None) -> dict:
        from main import pick_scene

        mem = self.mem()
        s = pick_scene(mem, mem.level())
        return {"scene": s and {"name": s.name, "title": s.title, "kind": s.kind}}

    def summary(self, q) -> dict:
        mem = self.mem()
        sid = int(q["session_id"])
        mem.touch_session(sid)
        rows = [dict(r) for r in mem.session_mistakes(sid)]
        for r in rows:
            r["label"] = TYPE_LABELS.get(r["type"], (r["type"],))[0]
        return {"mistakes": rows, "due": mem.stats()["due"], "spanish": self.style(mem)["spanish"],
                "minutes": round(mem.minutes_by_day(1)[-1][1])}

    # speech (UI-03) ----------------------------------------------------------
    def transcribe(self, pcm: bytes) -> dict:
        from stt import SAMPLE_RATE, Listener

        audio = np.frombuffer(pcm[: len(pcm) // 2 * 2], dtype="<i2").astype(np.float32) / 32768.0
        if audio.size < SAMPLE_RATE * 0.3:
            return {"text": ""}
        with self.ear_lock:
            if self.listener is None:
                self.listener = Listener(self.whisper)
            return {"text": self.listener.transcribe(audio)}

    # role-play (T-04, UI-04, UI-07) ------------------------------------------
    def talk_start(self, body) -> dict:
        mem = self.mem()
        name = body.get("scene")
        scene = self.scene(name) if name else None
        role = scenes_mod.roleplay_prompt(scene) if scene else FREE_ROLE
        voice = scene.meta.get("voice", "joana") if scene else "joana"
        tid = uuid.uuid4().hex[:12]
        session = TutorSession(self.make_tutor(), mem.level(), role)
        self.talks[tid] = {"session": session, "voice": voice, "scene": name or FREE_SCENE,
                           "session_id": body.get("session_id"), "last": None, "turns": 0}
        res = self._run(session, "(Começa tu a conversa, com uma frase curta.)", "text")
        self.talks[tid]["last"] = res
        mem.log_turn(body.get("session_id"), res.regenerations, res.rejected)
        intro = scene and {"title": scene.title, "situacao": scene.section("Situação"),
                           "situacion": scene.section("Situación"),
                           "palavras": scene.section("Palavras úteis")}
        return {"talk_id": tid, "intro": intro, "who": _speaker_name(scene), "turn": self._turn(res, voice, mem)}

    def talk_turn(self, body) -> dict:
        t = self._talk(body)
        said = (body.get("text") or "").strip()
        if not said:
            raise HttpError(400, "Não ouvi nada. Tenta outra vez.")
        mem = self.mem()
        res = self._run(t["session"], said, body.get("mode", "text"))
        t["last"], t["turns"] = res, t["turns"] + 1
        for c in res.corrections:  # T-03: every correction is logged...
            mem.log_mistake(c, context=said, session_id=t["session_id"])
        mem.log_turn(t["session_id"], res.regenerations, res.rejected)
        mem.touch_session(t["session_id"])
        style = self.style(mem)
        return {  # ...but at most two are shown (UI-04)
            "corrections": [{"you_said": c.you_said, "correct": c.correct, "explanation": c.explanation,
                             "explanation_es": c.explanation_es if style["spanish"] else None}
                            for c in res.shown],
            "more": len(res.corrections) - len(res.shown),
            "turn": self._turn(res, t["voice"], mem),
        }

    def talk_slower(self, body) -> dict:
        t = self._talk(body)
        slowness = self.style(self.mem())["slowness"] * 1.3
        return {"audio": self.audio(t["last"].reply, t["voice"], slowness)}

    def talk_end(self, body) -> dict:
        t = self.talks.pop(body.get("talk_id"), None)
        if t and t["turns"]:
            mem = self.mem()
            mem.log_scene(t["scene"], "roleplay")
            mem.touch_session(t["session_id"])
        return {"ok": True}

    def _talk(self, body) -> dict:
        t = self.talks.get(body.get("talk_id"))
        if not t:
            raise HttpError(404, "Esta conversa já terminou. Começa outra.")
        return t

    def _run(self, session, said, mode):
        try:
            return session.turn(said, mode=mode)
        except TutorError as e:
            raise HttpError(502, str(e))

    def _turn(self, res, voice, mem) -> dict:
        style = self.style(mem)
        return {"reply": res.reply, "reply_es": res.reply_es,
                "audio": self.audio(res.reply, voice, style["slowness"]),
                "porto_words": [{"word": w, "meaning": m} for w, m in res.porto_words],
                "flagged": bool(res.still_slipped)}

    # listening (T-06, G-2) -----------------------------------------------------
    def listen_start(self, q) -> dict:
        import listening

        scene = self.scene(q["scene"])
        voices = scene.voices()
        lines = [{"who": who, "text": line,
                  "slow": self.audio(line, voices.get(who, "joana"), listening.SLOW),
                  "natural": self.audio(line, voices.get(who, "joana"), listening.NATURAL)}
                 for who, line in scene.dialogue()]
        questions = [{"q": text, "audio": self.audio(text, "joana", listening.QUESTION_SLOWNESS)}
                     for text, _ in scene.questions()]
        return {"name": scene.name, "title": scene.title, "situacao": scene.section("Situação"),
                "situacion": scene.section("Situación"), "lines": lines, "questions": questions,
                "spanish": self.style(self.mem())["spanish"]}

    def listen_check(self, body) -> dict:
        from stt import contains_any

        scene = self.scene(body["scene"])
        _, keywords = scene.questions()[int(body["i"])]
        return {"right": contains_any(body.get("answer", ""), keywords), "answer": keywords[0]}

    def listen_finish(self, body) -> dict:
        mem = self.mem()
        mem.log_scene(body["scene"], "listening", float(body["score"]))
        mem.touch_session(body.get("session_id"))
        return {"ok": True}

    # drills (M-02, M-03) ---------------------------------------------------------
    def drill_queue(self, _q=None) -> dict:
        mem = self.mem()
        return {"items": [{"id": r["id"], "said": r["context"] or r["you_said"], "type": r["type"],
                           "explanation": r["explanation"],
                           "explanation_es": r["explanation_es"] if self.style(mem)["spanish"] else None}
                          for r in mem.due()],
                "grades": {k: v[0] for k, v in GRADES.items()}}

    def drill_check(self, body) -> dict:
        from main import _corrected_sentence
        from stt import similarity

        mem = self.mem()
        row = mem.conn.execute("SELECT * FROM mistakes WHERE id = ?", (int(body["id"]),)).fetchone()
        if not row:
            raise HttpError(404, "Esse erro já não existe.")
        target = _corrected_sentence(row["context"] or "", row["you_said"], row["correct"],
                                     mem.corrections_in(row["context"] or ""))
        sim = similarity(body.get("answer", ""), target)
        mem.touch_session(body.get("session_id"))
        return {"target": target, "similarity": round(sim, 2),
                "suggested": 3 if sim >= 0.9 else 2 if sim >= 0.7 else 1,
                "audio": self.audio(target, "joana", self.style(mem)["slowness"])}

    def drill_grade(self, body) -> dict:
        grade = int(body["grade"])
        if grade not in GRADES:
            raise HttpError(400, "Nota inválida.")
        mem = self.mem()
        days = mem.review(int(body["id"]), GRADES[grade][1])
        mem.touch_session(body.get("session_id"))
        return {"days": days, "again": GRADES[grade][1] < 4}


def _speaker_name(scene) -> str:
    if scene is None:
        return "Joana"
    if scene.meta.get("mode") == "family":
        return "Pai" if scene.meta.get("voice") == "tugao" else "Mãe"
    return "Namorada"


# ------------------------------------------------------------------ HTTP
GET_ROUTES = {"/api/home": "home", "/api/scenes": "scenes", "/api/progress": "progress",
              "/api/summary": "summary", "/api/daily/scene": "daily_scene",
              "/api/listen/start": "listen_start", "/api/drill/queue": "drill_queue"}
POST_ROUTES = {"/api/level": "set_level", "/api/session/start": "session_start",
               "/api/talk/start": "talk_start", "/api/talk/turn": "talk_turn",
               "/api/talk/slower": "talk_slower", "/api/talk/end": "talk_end",
               "/api/listen/check": "listen_check", "/api/listen/finish": "listen_finish",
               "/api/drill/check": "drill_check", "/api/drill/grade": "drill_grade"}
STATIC = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
          ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml",
          ".ttf": "font/ttf"}
AUDIO = {".mp3": "audio/mpeg", ".wav": "audio/wav"}
SAFE_NAME = re.compile(r"^[\w.-]+$")


LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost"})


def _host_name(header: str | None) -> str:
    host = (header or "").strip().lower()
    if host.startswith("["):              # [::1]:8765
        return host[1:host.find("]")]
    return host.rsplit(":", 1)[0] if host.count(":") == 1 else host


LOGIN_PAGE = """<!DOCTYPE html><html lang="pt-PT"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>FALA! no telemóvel</title>
<style>body{font:17px -apple-system,sans-serif;background:#FFEBD0;color:#27180C;margin:0;padding:40px 22px}
main{max-width:420px;margin:0 auto;background:#FFF9F1;border:3px solid #1D5E84;border-radius:12px;padding:24px}
h1{color:#1D5E84;margin:0 0 10px;font-size:1.5rem}small{display:block;color:#7a6858}p.err{color:#B34700;font-weight:600}
input{font:600 1.6rem ui-monospace,monospace;letter-spacing:.3em;width:100%;box-sizing:border-box;padding:12px;
border:3px solid #e8d6bd;border-radius:10px;margin:14px 0}button{font:600 1.05rem -apple-system,sans-serif;
background:#1D5E84;color:#FFEBD0;border:0;border-radius:999px;padding:13px 26px;width:100%}</style></head>
<body><main><h1>FALA! no telemóvel</h1>
<p>Lê o código QR que aparece no Mac, ou escreve aqui os 6 números.
<small>Escanea el código QR que aparece en el Mac, o escribe aquí los 6 números.</small></p>
%ERROR%<form method="post" action="/entrar"><input name="c" inputmode="numeric" autocomplete="one-time-code"
maxlength="6" pattern="[0-9]{6}" required aria-label="Código"><button>Entrar</button></form></main></body></html>"""


def make_handler(tutor: Tutor, pairing=None, allowed_hosts=LOCAL_HOSTS, mobile_info=None):
    """pairing (mobile.Pairing) set = the phone's server: only paired phones get in.
    mobile_info() (Mac server only) tells the Mac page what to show for pairing."""

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # quiet terminal
            pass

        def _allowed(self) -> bool:
            if _host_name(self.headers.get("Host")) not in allowed_hosts:
                self._json(421, {"error": "host não permitido"})
                return False
            if pairing is None:
                return True
            from http.cookies import SimpleCookie

            jar = SimpleCookie(self.headers.get("Cookie") or "")
            if pairing.valid(jar[mobile.COOKIE].value if mobile.COOKIE in jar else None):
                return True
            if urllib.parse.urlparse(self.path).path.startswith("/api/"):
                self._json(401, {"error": "Liga o telemóvel com o código do Mac."})
            else:
                self._login()
            return False

        def _login(self, error: str = "") -> None:
            msg = f'<p class="err">{error}</p>' if error else ""
            self._send(200 if not error else 403, LOGIN_PAGE.replace("%ERROR%", msg).encode(), STATIC[".html"])

        def _enter(self, code: str) -> None:
            sid = pairing.redeem(code.strip())
            if not sid:
                return self._login("Código errado ou já usado. Vê o código novo no Mac. / Código incorrecto o ya usado.")
            self.send_response(303)
            self.send_header("Location", "/")
            # Lax (not Strict): the QR opens this link from the camera, a cross-site navigation
            self.send_header("Set-Cookie", f"{mobile.COOKIE}={sid}; Path=/; Max-Age=2592000; HttpOnly; Secure; SameSite=Lax")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def _send(self, status: int, body: bytes, ctype: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: int, data) -> None:
            self._send(status, json.dumps(data, ensure_ascii=False).encode(), "application/json")

        def _api(self, fn, arg) -> None:
            try:
                self._json(200, fn(arg))
            except HttpError as e:
                self._json(e.status, {"error": str(e)})
            except Exception as e:
                traceback.print_exc()
                self._json(500, {"error": f"{type(e).__name__}: {e}"})

        def do_GET(self) -> None:
            url = urllib.parse.urlparse(self.path)
            if pairing is not None and url.path == "/entrar":
                if _host_name(self.headers.get("Host")) not in allowed_hosts:
                    return self._json(421, {"error": "host não permitido"})
                return self._enter(urllib.parse.parse_qs(url.query).get("c", [""])[0])
            if not self._allowed():
                return
            if url.path == "/api/mobile":   # the pairing codes: only on the Mac's own page
                return self._json(200, mobile_info() if (mobile_info and pairing is None) else {"active": False})
            if url.path in GET_ROUTES:
                q = {k: v[0] for k, v in urllib.parse.parse_qs(url.query).items()}
                return self._api(getattr(tutor, GET_ROUTES[url.path]), q)
            if url.path.startswith("/audio/"):
                name = url.path[len("/audio/"):]
                path = tts.ONLINE_CACHE / name
                if SAFE_NAME.match(name) and path.suffix in AUDIO and path.is_file():
                    return self._send(200, path.read_bytes(), AUDIO[path.suffix])
                return self._json(404, {"error": "sem áudio"})
            name = "index.html" if url.path in ("/", "") else url.path.lstrip("/")
            path = WEB / name
            if SAFE_NAME.match(name) and path.suffix in STATIC and path.is_file():
                return self._send(200, path.read_bytes(), STATIC[path.suffix])
            self._json(404, {"error": "não existe"})

        def do_POST(self) -> None:
            url = urllib.parse.urlparse(self.path)
            body = self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 20_000_000))
            if pairing is not None and url.path == "/entrar":
                if _host_name(self.headers.get("Host")) not in allowed_hosts:
                    return self._json(421, {"error": "host não permitido"})
                return self._enter(urllib.parse.parse_qs(body.decode("utf-8", "replace")).get("c", [""])[0])
            if not self._allowed():
                return
            if url.path == "/api/transcribe":
                return self._api(tutor.transcribe, body)
            if url.path in POST_ROUTES:
                try:
                    data = json.loads(body or b"{}")
                except ValueError:
                    return self._json(400, {"error": "JSON inválido"})
                return self._api(getattr(tutor, POST_ROUTES[url.path]), data)
            self._json(404, {"error": "não existe"})

    return Handler


MOBILE_PORT = 8766   # https, for the phone; MOBILE_PORT + 1 serves only the CA certificate, over http


class QuietServer(ThreadingHTTPServer):
    """Phones (Safari especially) open connections and drop them half-way: that's normal, not an error.
    Only real errors still print."""

    def handle_error(self, request, client_address):
        import sys

        if isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError, ssl.SSLError)):
            return
        super().handle_error(request, client_address)


class TLSServer(QuietServer):
    """https with the TLS handshake in each request's own thread, so one slow phone can't block the rest."""

    ssl_context = None

    def finish_request(self, request, client_address):
        request.settimeout(20)
        try:
            tls = self.ssl_context.wrap_socket(request, server_side=True)
        except (OSError, ValueError):   # not https, or the phone doesn't trust the certificate yet
            return
        try:
            self.RequestHandlerClass(tls, client_address, self)
        finally:
            tls.close()


def _bind(host: str, port: int, handler, tries: int = 20, cls=QuietServer) -> ThreadingHTTPServer:
    for p in range(port, port + tries):
        try:
            return cls((host, p), handler)
        except OSError:
            continue
    raise SystemExit("Não encontrei uma porta livre.")


def _ca_handler(ca_cert: Path):
    """Plain http, home network: serves the CA certificate and nothing else (it's public, not secret)."""

    class CA(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path.split("?")[0] == "/fala-ca.crt":
                body, ctype = ca_cert.read_bytes(), "application/x-x509-ca-cert"
                self.send_response(200)
                self.send_header("Content-Disposition", 'attachment; filename="FALA-certificado.crt"')
            else:
                body, ctype = b"", "text/plain"
                self.send_response(404)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return CA


def start_mobile(tutor: Tutor, port: int = MOBILE_PORT):
    """Starts the phone's https server and the CA download. Returns (pairing, info function, servers)."""
    host, ip = mobile.mac_hostname(), mobile.lan_ip()
    names, ips = [host], [ip] if ip else []
    ctx = mobile.ssl_context(names, ips)
    pairing = mobile.Pairing()
    allowed = frozenset(n.lower() for n in names + ips)
    phone = _bind("0.0.0.0", port, make_handler(tutor, pairing=pairing, allowed_hosts=allowed), cls=TLSServer)
    phone.ssl_context = ctx
    ca = _bind("0.0.0.0", phone.server_address[1] + 1, _ca_handler(mobile.CA_CERT), tries=1)
    for srv in (phone, ca):
        threading.Thread(target=srv.serve_forever, daemon=True).start()
    # The IP, not the .local name: iPhones sometimes try the Mac's IPv6 address for .local and hang.
    addr = ip or host
    base = f"https://{addr}:{phone.server_address[1]}"
    ca_url = f"http://{addr}:{ca.server_address[1]}/fala-ca.crt"

    def info() -> dict:
        code = pairing.current()
        link = f"{base}/entrar?c={code['token']}"
        return {"active": True, "url": base + "/", "ca_url": ca_url, "digits": code["digits"],
                "paired": len(pairing.sessions), "qr_pair": mobile.qr_svg(link), "qr_ca": mobile.qr_svg(ca_url)}

    return pairing, info, (phone, ca)


def serve(tutor: Tutor, port: int = 8765, open_browser: bool = True, mobile_mode: bool = False) -> None:
    import webbrowser

    info, extra = None, ()
    if mobile_mode:
        _, info, extra = start_mobile(tutor)
    server = _bind("127.0.0.1", port, make_handler(tutor, mobile_info=info))
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"FALA! aberto em {url}  (Ctrl+C para fechar)")
    if info:
        i = info()
        print(f"Modo telemóvel: {i['url']}  ·  código {i['digits']}  ·  o QR está na página do Mac (botão Telemóvel)")
        print("Ao fechar, o telemóvel deixa de ter acesso.")
    if open_browser:
        threading.Timer(0.5, webbrowser.open, (url,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nAté amanhã!")
    finally:
        server.server_close()
        for srv in extra:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    serve(Tutor())
