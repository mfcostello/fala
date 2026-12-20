"""Tutor LLM behind a swappable interface, plus one conversation turn end to end.

Playbook rules: T-01, T-02, T-03, T-04, T-05, L-01, L-02, L-04, L-06, PT-05, PT-06, PT-07, P-02

One turn: learner text -> LLM -> {reply, reply_es, corrections} (T-01)
  -> the reply is checked for Brazilian / Spanish / pre-1990 forms and regenerated if it slips (T-02)
  -> the learner's text is checked by the same rule-based checkers, merged with the LLM's corrections
  -> at most 2 corrections are shown, all are returned for logging (T-03)
"""

import json
import os
import re
from dataclasses import dataclass, field
from typing import Literal, Protocol

from pydantic import BaseModel

import brazilianisms
import spanishisms

MistakeType = Literal[
    "verb_conjugation", "gender", "prepositions", "brazilianism", "spanish_interference",
    "clitics", "vocabulary", "word_order", "spelling", "other",
]


class Correction(BaseModel):
    you_said: str
    correct: str
    type: MistakeType
    explanation: str       # very simple European Portuguese (L-04)
    explanation_es: str    # Spanish line, shown while the level is A0-A2 (L-04)


class TutorTurn(BaseModel):
    reply: str
    reply_es: str          # Spanish translation of the reply, on request ("t")
    corrections: list[Correction]


class TutorError(Exception):
    pass


# T-05 / L-01 / L-04: everything that grows with the level.
LEVELS = {
    "A0": dict(length="one very short sentence (at most about 8 words)", vocab="only the most common everyday words; reuse words the learner already used",
               spanish=True, slowness=1.45),
    "A1": dict(length="one or two very short sentences", vocab="very common words, present tense mostly",
               spanish=True, slowness=1.3),
    "A2": dict(length="two short sentences", vocab="common words; past tenses are fine",
               spanish=True, slowness=1.15),
    "B1": dict(length="two or three sentences", vocab="natural everyday Portuguese", spanish=False, slowness=1.05),
    "B2": dict(length="two or three natural sentences", vocab="natural Portuguese, idioms welcome", spanish=False, slowness=1.0),
    "C1": dict(length="natural length", vocab="fully natural Portuguese, including fast colloquial speech", spanish=False, slowness=1.0),
}

SYSTEM_PROMPT = """You are a speaking partner for a learner of EUROPEAN Portuguese (português de \
Portugal). Never use Brazilian Portuguese.

The learner: CEFR level {level}. Native languages Spanish and English, so expect Spanish \
interference (Spanish words, "vou a comer", "me gusta", false friends such as padres/pais, \
exquisito, embaraçada, noiva/namorada). The learner's girlfriend is from Porto; the goal is to talk \
with her and her family.
- The learner is a man: use masculine forms about him ("Estás cansado?", "Bem-vindo!") and \
teach him the masculine forms ("obrigado", "estou cansado", "sou casado"). If he uses a feminine \
form for himself ("obrigada", "estou cansada"), correct it with type "gender".

Your role in this conversation:
{role}

The reply (it is read aloud by text-to-speech):
- European Portuguese only. Length: {length}. Vocabulary: {vocab}. No lists, emojis or markdown.
- Use "tu" with second-person verbs, always, also when you play her parents. Never "você", \
never "o senhor / a senhora".
- Post-1990 spelling as used in Portugal: ação, ótimo, direto, but facto, contacto.
- Northern / Porto words (fino, cimbalino, francesinha, sertã, carago…) are welcome where \
natural, especially when you play her family: they are what the learner will hear at the table.
- Stay in character and keep the conversation going, usually with a simple question.
- Never correct the learner inside the reply; corrections go in the list.
- reply_es: a Spanish translation of the reply.

The corrections, most important first (empty list if the learner's message was fine):
- you_said: the wrong fragment, quoted exactly as the learner wrote it, as short as possible.
- correct: the European Portuguese version of that fragment.
- type: verb_conjugation, gender, prepositions, brazilianism, spanish_interference, clitics, \
vocabulary, word_order, spelling or other.
- explanation: one very short sentence in very simple European Portuguese. Put any Portuguese \
word you mention inside «guillemets».
- explanation_es: the same explanation in one short Spanish sentence.
- Input mode is "{mode}". If "voice", the text came from speech recognition: ignore \
capitalisation, punctuation and accents, and make no spelling corrections.
"""

FREE_ROLE = ("You are Joana, a friendly young woman from Porto, chatting with the learner about "
             "anything. Follow their lead.")


def _json_schema() -> dict:
    corr_props = {
        "you_said": {"type": "string"},
        "correct": {"type": "string"},
        "type": {"type": "string", "enum": list(MistakeType.__args__)},
        "explanation": {"type": "string"},
        "explanation_es": {"type": "string"},
    }
    return {
        "type": "object",
        "properties": {
            "reply": {"type": "string"},
            "reply_es": {"type": "string"},
            "corrections": {
                "type": "array",
                "items": {"type": "object", "properties": corr_props,
                          "required": list(corr_props), "additionalProperties": False},
            },
        },
        "required": ["reply", "reply_es", "corrections"],
        "additionalProperties": False,
    }


class Tutor(Protocol):
    """P-02: anything with this method can be the tutor (an API model now, a local one later)."""

    def generate(self, system: str, history: list[dict], feedback: str | None = None) -> TutorTurn:
        """history alternates user/assistant text turns and ends with the user's turn.
        feedback, if given, is the checkers' note on the previous, rejected draft."""
        ...


class AnthropicTutor:
    def __init__(self, model: str = "claude-opus-5-5"):
        import anthropic

        self.client = anthropic.Anthropic()
        self.model = model

    def generate(self, system, history, feedback=None) -> TutorTurn:
        messages = list(history)
        if feedback:
            # Mid-conversation system message: an operator note on the rejected draft.
            messages.append({"role": "system", "content": feedback})
        response = self.client.beta.messages.create(
            model=self.model,
            max_tokens=4000,
            system=system,
            messages=messages,
            output_config={
                "effort": "low",  # a chat turn: keep spoken-conversation latency down
                "format": {"type": "json_schema", "schema": _json_schema()},
            },
            # If a safety classifier declines, the API retries on a fallback model.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        if response.stop_reason == "refusal":
            raise TutorError("The tutor declined to answer that message.")
        if response.stop_reason == "max_tokens":
            raise TutorError("The tutor's answer was cut off.")
        text = "".join(b.text for b in response.content if b.type == "text")
        try:
            return TutorTurn.model_validate(json.loads(text))
        except ValueError as e:
            raise TutorError(f"Tutor returned malformed output: {e}") from e


class OllamaTutor:
    """A local model through Ollama (free, offline). Same schema, same checks, same regeneration."""

    def __init__(self, model: str = "gemma4:e4b", host: str = "http://localhost:11434"):
        self.model, self.host = model, host

    def generate(self, system, history, feedback=None) -> TutorTurn:
        import urllib.error
        import urllib.request

        messages = [{"role": "system", "content": system}, *history]
        if feedback:
            messages.append({"role": "system", "content": feedback})
        body = json.dumps({
            "model": self.model, "messages": messages, "stream": False,
            "format": _json_schema(),   # constrained decoding to the T-01 schema
            "keep_alive": "30m",        # keep the model loaded between turns
        }).encode()
        req = urllib.request.Request(f"{self.host}/api/chat", data=body,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                data = json.load(r)
        except urllib.error.HTTPError as e:
            raise TutorError(f"Ollama: {e.read().decode(errors='replace')}") from e
        except urllib.error.URLError as e:
            raise TutorError("O Ollama não está a correr. Abre a app Ollama (ou corre `ollama serve`).") from e
        try:
            return TutorTurn.model_validate(json.loads(data["message"]["content"]))
        except (KeyError, ValueError) as e:
            raise TutorError(f"Tutor returned malformed output: {e}") from e


class ClaudeCodeTutor:
    """Claude through the `claude -p` CLI: runs on a Claude Pro/Max subscription, no API key.

    Each turn is one stateless `claude -p` call: the conversation so far goes in the prompt,
    the T-01 schema in --json-schema. Everything Claude Code would normally load (tools,
    MCP connectors, skills, settings, memory, CLAUDE.md) is switched off, so a turn costs
    ~1-2k tokens of the subscription's limits instead of ~70k."""

    def __init__(self, model: str = "opus", effort: str = "low"):
        self.model, self.effort = model, effort

    @staticmethod
    def _prompt(history: list[dict], feedback: str | None) -> str:
        names = {"user": "LEARNER", "assistant": "TUTOR"}
        lines = ["Conversation so far (your earlier turns are marked TUTOR):", ""]
        lines += [f"{names[m['role']]}: {m['content']}" for m in history]
        lines += ["", "Write the TUTOR's next turn as the JSON object."]
        if feedback:
            lines += ["", "OPERATOR NOTE on your previous draft, which was rejected:", feedback]
        return "\n".join(lines)

    def generate(self, system, history, feedback=None) -> TutorTurn:
        import shutil
        import subprocess
        import tempfile

        exe = shutil.which("claude")
        if not exe:
            raise TutorError("Não encontro o comando `claude`. Instala o Claude Code e faz login (`claude`, depois /login).")
        cmd = [exe, "-p", "--output-format", "json", "--model", self.model, "--effort", self.effort,
               "--system-prompt", system, "--json-schema", json.dumps(_json_schema()),
               "--tools", "", "--no-session-persistence", "--setting-sources", "",
               "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--disable-slash-commands"]
        env = {**os.environ, "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"}
        env.pop("ANTHROPIC_API_KEY", None)  # use the subscription login, never a stray key
        try:
            # Run from an empty temp dir so no project CLAUDE.md is picked up.
            proc = subprocess.run(cmd, input=self._prompt(history, feedback), capture_output=True,
                                  text=True, timeout=180, cwd=tempfile.gettempdir(), env=env)
        except subprocess.TimeoutExpired as e:
            raise TutorError("O Claude demorou demasiado (mais de 3 minutos).") from e
        try:
            data = json.loads(proc.stdout)
        except ValueError:
            msg = (proc.stderr or proc.stdout).strip()[-400:]
            raise TutorError(f"claude -p falhou: {msg or 'sem resposta'}")
        if data.get("is_error") or "structured_output" not in data:
            raise TutorError(f"claude -p: {str(data.get('result') or data.get('subtype'))[:400]}")
        try:
            return TutorTurn.model_validate(data["structured_output"])
        except ValueError as e:
            raise TutorError(f"Tutor returned malformed output: {e}") from e


PROVIDERS = {
    "claude-code": (ClaudeCodeTutor, "opus"),
    "ollama": (OllamaTutor, "gemma4:e4b"),
    "anthropic": (AnthropicTutor, "claude-opus-5-5"),
}


def make_tutor(provider: str = "claude-code", model: str | None = None) -> Tutor:
    if provider not in PROVIDERS:
        raise ValueError(f"Unknown tutor provider {provider!r}: add a class with a generate() method.")
    cls, default_model = PROVIDERS[provider]
    return cls(model or default_model)


# --------------------------------------------------------------------------- #
# Checking text (both directions)
# --------------------------------------------------------------------------- #
_QUOTED = re.compile(r"«[^»]*»|\"[^\"]*\"|“[^”]*”")


def _overlaps(a: str, b: str) -> bool:
    a, b = f" {a.lower()} ", f" {b.lower()} "
    return a in b or b in a


def check_text(text: str, *, speaker: str, mode: str = "text") -> list[brazilianisms.Finding]:
    """Both checkers. Spanish findings win where both flag the same words ("me gusta")."""
    spanish = spanishisms.check(text, speaker=speaker, mode=mode)
    brazil = [f for f in brazilianisms.check(text, speaker=speaker, mode=mode)
              if not any(_overlaps(f.you_said, s.you_said) for s in spanish)]
    return spanish + brazil


def tutor_slips(turn: TutorTurn) -> list[brazilianisms.Finding]:
    """T-02: everything the tutor itself wrote in Portuguese, minus quoted words (a reply or an
    explanation may legitimately quote a wrong form between «»)."""
    parts = [_QUOTED.sub(" ", turn.reply)]
    for c in turn.corrections:
        parts += [c.correct, _QUOTED.sub(" ", c.explanation)]
    slips = []
    for p in parts:
        slips += check_text(p, speaker="tutor")
    return slips


def _as_correction(f: brazilianisms.Finding) -> Correction:
    return Correction(you_said=f.you_said, correct=f.correct, type=f.type,
                      explanation=f.explanation, explanation_es=f.explanation_es)


# --------------------------------------------------------------------------- #
@dataclass
class TurnResult:
    reply: str
    reply_es: str
    corrections: list[Correction]       # everything, for the mistake log
    shown: list[Correction]             # at most 2, for the screen (T-03)
    porto_words: list[tuple[str, str]]  # northern words in the reply, labelled (PT-07)
    regenerations: int
    rejected: list[tuple[str, list]] = field(default_factory=list)  # (draft reply, slips)
    still_slipped: bool = False


class TutorSession:
    MAX_REGENERATIONS = 2
    MAX_HISTORY = 21  # odd, so the window always starts with a user turn

    def __init__(self, tutor: Tutor, level: str, role: str = FREE_ROLE):
        self.tutor, self.level, self.role = tutor, level, role
        self.history: list[dict] = []

    def system(self, mode: str) -> str:
        style = LEVELS[self.level]
        return SYSTEM_PROMPT.format(level=self.level, role=self.role, mode=mode,
                                    length=style["length"], vocab=style["vocab"])

    def turn(self, user_text: str, mode: str = "voice") -> TurnResult:
        self.history.append({"role": "user", "content": user_text})
        window = self.history[-self.MAX_HISTORY:]
        feedback, best, best_slips, rejected, calls = None, None, None, [], 0
        for _ in range(self.MAX_REGENERATIONS + 1):
            draft = self.tutor.generate(self.system(mode), window, feedback)
            calls += 1
            slips = tutor_slips(draft)
            if best is None or len(slips) < len(best_slips):
                best, best_slips = draft, slips
            if not slips:
                break
            rejected.append((draft.reply, slips))
            feedback = brazilianisms.feedback_for_tutor(slips)
        self.history.append({"role": "assistant", "content": best.reply})

        llm = list(best.corrections)
        checker = [_as_correction(f) for f in check_text(user_text, speaker="learner", mode=mode)
                   if not any(_overlaps(f.you_said, c.you_said) for c in llm)]
        shown = (llm[:1] + checker[:1] + llm[1:] + checker[1:])[:2]
        return TurnResult(
            reply=best.reply, reply_es=best.reply_es, corrections=llm + checker, shown=shown,
            porto_words=brazilianisms.porto_words_in(best.reply),
            regenerations=calls - 1,
            rejected=rejected, still_slipped=bool(best_slips),
        )
