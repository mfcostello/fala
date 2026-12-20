"""European Portuguese speaking tutor: the 10-15 minute daily session and its parts.

Playbook rules: L-05, T-03, T-04, M-03, P-04, L-04, T-05, UI-01

    python main.py web             the tutor in your browser (recommended)
    python main.py web --movil     ...and on your iPhone, over the home Wi-Fi
    python main.py                 daily session in the terminal: drills (~5 min) -> scene (~8 min) -> summary
    python main.py talk [--scene NAME]   role-play (or free conversation without --scene)
    python main.py listen [--scene NAME] family-table listening scene
    python main.py drill           review due mistakes (SM-2)
    python main.py stats | scenes | voices | setup
    python main.py elevenlabs [voice=ID ...]  find European Portuguese ElevenLabs voices / use them
    python main.py prerender      generate the scenes' online audio ahead of time (run again after edits)
    python main.py level [A0..C1]  show or set your level
    python main.py check "texto"   run the Brazilianism + Spanish checkers on a sentence

Flags: --text (type instead of speaking), --mute (no audio), --whisper SIZE,
       --offline-voices (local voices only, nothing sent to Microsoft),
       --provider claude-code|ollama|anthropic, --model ID
         claude-code (default): Claude via `claude -p`, on a Claude Pro/Max subscription
         ollama: a local model (free, but needs more RAM than an 8 GB Mac has for good ones)
         anthropic: the Claude API (needs `ant auth login` or ANTHROPIC_API_KEY)
"""

import argparse
import os
import re
import sys
import time

import scenes as scenes_mod
import tts
from memory import GRADES, LEVELS, Memory
from stt import Listener, similarity
from tutor import FREE_ROLE, LEVELS as STYLE, TutorError, TutorSession, check_text, make_tutor

DRILL_BUDGET = 5 * 60   # L-05
SCENE_BUDGET = 8 * 60   # L-05
MAX_DRILL_TRIES = 3


class App:
    def __init__(self, args):
        self.args = args
        self.mem = Memory()
        self.level = self.mem.level()
        self.style = STYLE[self.level]
        self.speaker = tts.Speaker(mute=args.mute, online=not args.offline_voices)
        self.listener = None if args.text else Listener(args.whisper)
        self.session_id = None

    # ---------------------------------------------------------------- input
    def ask(self, prompt: str) -> str:
        """Typed text, or (voice mode, empty Enter) a spoken answer transcribed by Whisper."""
        if self.args.text:
            return input(f"{prompt}: ").strip()
        typed = input(f"{prompt} [Enter = falar]: ").strip()
        if typed:
            return typed
        heard = self.listener.transcribe(self.listener.record())
        print(f"   (ouvi: {heard or '—'})")
        return heard

    def mode(self) -> str:
        return "text" if self.args.text else "voice"

    def es(self, line: str) -> None:
        """L-04: the Spanish line underneath, only while the level is A0-A2."""
        if self.style["spanish"] and line:
            print(f"      ES: {line}")

    # ---------------------------------------------------------------- drills (M-02, M-03)
    def drill(self, budget: float | None = None) -> int:
        queue = list(self.mem.due())
        if not queue:
            print("\nNada para rever hoje.")
            return 0
        print(f"\nRevisão: {len(queue)} erro(s)")
        start, done, tries = time.time(), 0, {}
        while queue and (budget is None or time.time() - start < budget):
            row = queue.pop(0)
            target = _corrected_sentence(row["context"] or "", row["you_said"], row["correct"],
                                         self.mem.corrections_in(row["context"] or ""))
            print(f"\n   Disseste: «{row['context'] or row['you_said']}»")
            print(f"   Dica: {row['explanation']}")
            self.es(row["explanation_es"])
            answer = self.ask("   Diz a frase correta")
            sim = similarity(answer, target)
            print(f"   Certo: {target}")
            self.speaker.say(target, voice="joana", slowness=self.style["slowness"])
            suggested = 3 if sim >= 0.9 else 2 if sim >= 0.7 else 1
            labels = " · ".join(f"{k} {v[0]}" for k, v in GRADES.items())
            g = input(f"   {labels}  [Enter = {suggested}]: ").strip()
            grade = int(g) if g in {"1", "2", "3", "4"} else suggested
            days = self.mem.review(row["id"], GRADES[grade][1])
            done += 1
            tries[row["id"]] = tries.get(row["id"], 0) + 1
            # SM-2: items graded below "Good" come back in the same session
            if GRADES[grade][1] < 4 and tries[row["id"]] < MAX_DRILL_TRIES:
                queue.append(row)
            else:
                print(f"   → volta daqui a {days} dia(s)")
        return done

    # ---------------------------------------------------------------- role-play (T-04)
    def talk(self, scene=None, budget: float | None = None) -> None:
        role = scenes_mod.roleplay_prompt(scene) if scene else FREE_ROLE
        voice = scene.meta.get("voice", "joana") if scene else "joana"
        if scene:
            print(f"\n== {scene.title} ==\n   {scene.section('Situação')}")
            self.es(scene.section("Situación"))
            print(f"   Palavras úteis: {scene.section('Palavras úteis')}")
        else:
            print("\n== Conversa livre com a Joana, do Porto.")
        print("   Comandos: r = repetir devagar · t = tradução · f = fim\n")

        session = TutorSession(make_tutor(self.args.provider, self.args.model), self.level, role)
        result = self._tutor_turn(session, "(Começa tu a conversa, com uma frase curta.)", log=False)
        start = time.time()
        while result is not None:
            if budget and time.time() - start > budget:
                print("\n⏰  Vamos ficar por aqui hoje. Até amanhã!")
                self.speaker.say("Vamos ficar por aqui hoje. Até amanhã!", voice=voice)
                break
            said = self.ask("Tu")
            cmd = said.lower()
            if cmd == "f":
                break
            if cmd == "r":
                self.speaker.say(result.reply, voice=voice, slowness=self.style["slowness"] * 1.3)
                continue
            if cmd == "t":
                print(f"   ES: {result.reply_es}")
                continue
            if not said:
                print("   Não ouvi nada. Tenta outra vez.")
                continue
            result = self._tutor_turn(session, said, voice=voice) or result

    def _tutor_turn(self, session, said, voice="joana", log=True):
        try:
            res = session.turn(said, mode=self.mode() if log else "text")
        except TutorError as e:
            print(f"   Aviso: {e}")
            return None
        except Exception as e:  # SDK errors (credentials, rate limit, network): explain, let them retry
            print(f"   Aviso: {_api_error_hint(e)}")
            return None
        if log:
            for c in res.corrections:
                self.mem.log_mistake(c, context=said, session_id=self.session_id)
            for c in res.shown:  # T-03: at most two on screen; all are logged
                print(f"   Correção: «{c.you_said}» → «{c.correct}»  {c.explanation}")
                self.es(c.explanation_es)
            if len(res.corrections) > len(res.shown):
                print(f"   (+{len(res.corrections) - len(res.shown)} no resumo final)")
        self.mem.log_turn(self.session_id, res.regenerations, res.rejected)
        flag = "  (aviso: pode ter formas não europeias)" if res.still_slipped else ""
        print(f"\n» {res.reply}{flag}")
        for word, meaning in res.porto_words:  # PT-07: labelled as northern
            print(f"   [Norte] palavra do Norte: {word} = {meaning}")
        self.speaker.say(res.reply, voice=voice, slowness=self.style["slowness"])
        return res

    # ---------------------------------------------------------------- listening (T-06)
    def listen(self, scene) -> None:
        import listening

        score = listening.run(scene, self.speaker, self.ask, spanish=self.style["spanish"])
        self.mem.log_scene(scene.name, "listening", score)

    # ---------------------------------------------------------------- summary (T-03)
    def summary(self) -> None:
        rows = self.mem.session_mistakes(self.session_id)
        print("\n" + "═" * 60 + "\nResumo da sessão")
        if not rows:
            print("   Sem erros registados. Muito bem!")
        current = None
        for r in rows:
            if r["type"] != current:
                current = r["type"]
                print(f"\n   [{current}]")
            times = f" ×{r['n_session']}" if r["n_session"] > 1 else ""
            print(f"   «{r['you_said']}» → «{r['correct']}»{times}  {r['explanation']}")
            self.es(r["explanation_es"])
        due = self.mem.stats()["due"]
        print(f"\n   Para rever: {due}. Até amanhã!\n" + "═" * 60)

    # ---------------------------------------------------------------- daily session (L-05)
    def daily(self) -> None:
        self.session_id = self.mem.start_session()
        print(f"Olá! Nível {self.level}. Sessão de hoje: revisão → cena → resumo.")
        self.drill(budget=DRILL_BUDGET)
        scene = pick_scene(self.mem, self.level)
        if scene is None:
            self.talk(budget=SCENE_BUDGET)
        elif scene.kind == "listening":
            self.listen(scene)
        else:
            self.talk(scene, budget=SCENE_BUDGET)
            self.mem.log_scene(scene.name, "roleplay")
        self.summary()


# -------------------------------------------------------------------- helpers
def _corrected_sentence(context: str, wrong: str, right: str, others=()) -> str:
    """The learner's sentence with this mistake and every other one logged for it fixed, so a
    drill never shows a "correct" sentence that still has an error. The fragment alone if the
    sentence doesn't contain it."""
    if not (context and re.search(re.escape(wrong), context, re.IGNORECASE)):
        return right
    fixed = context
    for w, r in [(wrong, right), *others]:
        fixed = re.sub(re.escape(w), lambda _: r, fixed, count=1, flags=re.IGNORECASE)
    return fixed


def pick_scene(mem: Memory, level: str):
    """Scenes at or below the level; alternate role-play / listening; least recently done first."""
    allowed = [s for s in scenes_mod.load_all() if LEVELS.index(s.meta["level"]) <= LEVELS.index(level)]
    if not allowed:
        return None
    want = "roleplay" if mem.last_kind() == "listening" else "listening"
    pool = [s for s in allowed if s.kind == want] or allowed
    last = mem.last_scene_runs()
    return min(pool, key=lambda s: last.get(s.name, 0.0))


def _api_error_hint(e: Exception) -> str:
    import anthropic

    if isinstance(e, anthropic.AuthenticationError) or "authentication" in str(e).lower():
        return ("Sem credenciais para o tutor. Corre `ant auth login` (ou define ANTHROPIC_API_KEY) "
                "e tenta outra vez.")
    if isinstance(e, anthropic.RateLimitError):
        return "Limite de pedidos atingido. Espera um pouco e tenta outra vez."
    if isinstance(e, anthropic.APIStatusError):
        return f"Erro da API ({e.status_code}): {e.message}"
    if isinstance(e, anthropic.APIConnectionError):
        return "Sem ligação à API. Verifica a internet."
    return f"{type(e).__name__}: {e}"


def elevenlabs_command(pairs: list[str]) -> None:
    """List European Portuguese ElevenLabs voices (with previews), or assign them: joana=ID ..."""
    import urllib.request

    import eleven

    if not eleven.key():
        sys.exit("Falta a chave: cria-a em elevenlabs.io → Developers → API Keys e põe no ~/.zshrc:\n"
                 "   export ELEVENLABS_API_KEY=...\nDepois abre um terminal novo.")
    voices = {v["voice_id"]: v for v in eleven.find_european()}
    if not pairs:
        folder = tts.VOICES_DIR / "elevenlabs-previews"
        folder.mkdir(parents=True, exist_ok=True)
        print(f"{len(voices)} vozes com sotaque de Portugal na biblioteca:\n")
        for v in voices.values():
            gender = v.get("gender") or "?"
            print(f"  {v['voice_id']}  {v.get('name', '?')[:28]:28} {gender:7} {v['evidence']}")
            if v.get("description"):
                print(f"      {v['description'][:110]}")
            url = eleven.preview_url(v)
            if url:
                urllib.request.urlretrieve(url, folder / f"{gender}-{v.get('name', v['voice_id'])[:30]}-{v['voice_id']}.mp3")
        print(f"\nOuve as amostras: open '{folder}'\n"
              "Depois escolhe: python main.py elevenlabs joana=ID tugao=ID joana-mac=ID")
        return
    cfg = eleven.load_config()
    for pair in pairs:
        name, _, vid = pair.partition("=")
        if name not in tts.VOICES:
            sys.exit(f"Voz desconhecida {name!r}: usa {', '.join(tts.VOICES)}")
        if vid not in voices:
            sys.exit(f"{vid} não aparece como voz de Portugal na biblioteca: recusada (P-03).")
        v = voices[vid]
        cfg["voices"][name] = {"id": eleven.add_to_account(v), "name": v.get("name"), "evidence": v["evidence"]}
        print(f"ok  {name} → {v.get('name')} ({v['evidence']})")
    eleven.save_config(cfg)


def find_scene(name: str):
    for s in scenes_mod.load_all():
        if s.name == name:
            return s
    sys.exit(f"Cena desconhecida: {name}. Vê: python main.py scenes")


# -------------------------------------------------------------------- CLI
def main() -> None:
    p = argparse.ArgumentParser(description="Tutor de português europeu")
    p.add_argument("command", nargs="?", default="daily",
                   choices=["daily", "talk", "listen", "drill", "stats", "scenes", "voices", "setup", "level", "check",
                            "prerender", "elevenlabs", "web"])
    p.add_argument("value", nargs="*", help="level for 'level', text for 'check', voice=ID for 'elevenlabs'")
    p.add_argument("--scene")
    p.add_argument("--text", action="store_true", help="type instead of speaking")
    p.add_argument("--mute", action="store_true", help="no audio output")
    p.add_argument("--offline-voices", action="store_true",
                   help="use only the local voices (nothing is sent to Microsoft's voice service)")
    p.add_argument("--whisper", default="small", help="faster-whisper model size")
    p.add_argument("--movil", action="store_true",
                   help="web: also open it to your iPhone on the home Wi-Fi, with a one-time code (UI-14)")
    p.add_argument("--provider", default=os.environ.get("PT_TUTOR_PROVIDER", "claude-code"),
                   choices=["claude-code", "ollama", "anthropic"],
                   help="tutor LLM: Claude via `claude -p` (default), local Ollama, or the Claude API")
    p.add_argument("--model", help="model (default: opus for claude-code, gemma4:e4b for ollama, "
                                   "claude-opus-5-5 for anthropic)")
    args = p.parse_args()
    if args.command != "elevenlabs":
        args.value = " ".join(args.value) or None

    if args.command == "check":
        for f in check_text(args.value or "", speaker="learner", mode="text"):
            print(f"[{f.rule}] «{f.you_said}» → «{f.correct}»  {f.explanation}\n        ES: {f.explanation_es}")
        return
    if args.command == "level":
        m = Memory()
        if args.value:
            m.set_level(args.value.upper())
        print(f"Nível: {m.level()}")
        return
    if args.command == "scenes":
        for s in scenes_mod.load_all():
            print(f"{s.name:28} {s.kind:10} {s.meta['level']}  {s.title}")
        return
    if args.command == "setup":
        tts.download_piper_voice()
        Listener(args.whisper).model  # downloads the Whisper model on first use
        args.command = "prerender"
    if args.command == "elevenlabs":
        return elevenlabs_command(args.value)
    if args.command == "web":
        import webapp

        return webapp.serve(webapp.Tutor(args.provider, args.model, args.whisper,
                                         online_voices=not args.offline_voices),
                            mobile_mode=args.movil)
    if args.command == "prerender":
        import listening

        lines = []
        for s in scenes_mod.load_all():
            if s.kind == "listening":
                lines += listening.spoken_lines(s)
            else:
                lines.append(("Vamos ficar por aqui hoje. Até amanhã!", s.meta.get("voice", "joana"), 1.0))
        print("A preparar o áudio das cenas (vozes online)…")
        ready, failed = tts.prerender(lines)
        print(f"{ready} frases prontas" + (f", {len(failed)} falharam: corre outra vez mais tarde"
                                             if failed else ""))
        args.command = "voices"
    if args.command == "voices":
        for voice, how in tts.verify().items():
            print(f"ok  {voice:13} local:  {how}")
        try:
            for voice, how in tts.verify_online().items():
                print(f"ok  {voice:13} online: {how}")
        except tts.VoiceNotEuropean:
            raise
        except Exception as e:
            print(f"Aviso: vozes online indisponíveis ({type(e).__name__}): uso as locais")
        import eleven

        for voice, v in eleven.load_config()["voices"].items():
            state = "ativa" if eleven.key() else "sem ELEVENLABS_API_KEY"
            print(f"ok  {voice:13} ElevenLabs: {v['name']} ({v['evidence']}) [{state}]")
        return
    if args.command == "stats":
        s = Memory().stats()
        print(f"Nível {s['level']} · {s['sessions']} sessões · {s['mistakes']} erros registados · {s['due']} para rever")
        for r in s["by_type"]:
            print(f"   {r['type']:22} {r['n']} erros, {r['made']} vezes")
        print("Mais repetidos:")
        for r in s["top"]:
            print(f"   «{r['you_said']}» → «{r['correct']}» ×{r['times_made']}")
        if s["turns"]:
            print(f"Tutor: {s['turns_regenerated']}/{s['turns']} respostas regeneradas pelos verificadores")
        if s["listening_avg"] is not None:
            print(f"Compreensão (cenas à mesa): {s['listening_avg']:.0%}")
        return

    app = App(args)
    try:
        if args.command == "daily":
            app.daily()
        elif args.command == "drill":
            app.drill()
        elif args.command == "talk":
            app.session_id = app.mem.start_session()
            app.talk(find_scene(args.scene) if args.scene else None)
            app.summary()
        elif args.command == "listen":
            scene = find_scene(args.scene) if args.scene else next(
                (s for s in scenes_mod.load_all() if s.kind == "listening"), None)
            app.listen(scene)
    except (KeyboardInterrupt, EOFError):
        if app.session_id:
            app.summary()


if __name__ == "__main__":
    main()
