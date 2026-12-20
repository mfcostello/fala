"""Listening drills: a family-table scene played slowly, then at natural speed, then questions.

Playbook rules: T-06, G-2, T-05, L-04

The goal is following the family table (G-2): several voices, overlapping topics, getting faster
as the level rises. Answers are spoken (or typed in text mode) and checked by keyword.
"""

from typing import Callable

from scenes import Scene
from stt import contains_any
from tts import Speaker

SLOW, NATURAL = 1.5, 1.0
QUESTION_SLOWNESS = 1.2


def spoken_lines(scene: Scene) -> list[tuple[str, str, float]]:
    """Every (text, voice, slowness) this scene speaks, for pre-generating its audio."""
    voices = scene.voices()
    lines = [(line, voices.get(who, "joana"), s) for s in (SLOW, NATURAL) for who, line in scene.dialogue()]
    return lines + [(q, "joana", QUESTION_SLOWNESS) for q, _ in scene.questions()]


def play(scene: Scene, speaker: Speaker, slowness: float, show_text: bool) -> None:
    voices = scene.voices()
    for who, line in scene.dialogue():
        if show_text:
            print(f"   {who}: {line}")
        speaker.say(line, voice=voices.get(who, "joana"), slowness=slowness)


def run(scene: Scene, speaker: Speaker, ask: Callable[[str], str], spanish: bool) -> float:
    """Plays the scene and asks the questions. `ask(prompt)` returns the learner's answer.
    Returns the share of questions answered right."""
    print(f"\n== {scene.title} ==\n   {scene.section('Situação')}")
    if spanish:
        print(f"   ({scene.section('Situación')})")

    print("\n— Primeiro devagar —")
    play(scene, speaker, SLOW, show_text=False)
    print("\n— Agora à velocidade normal —")
    play(scene, speaker, NATURAL, show_text=False)

    right = 0
    questions = scene.questions()
    for question, keywords in questions:
        print(f"\nPergunta: {question}")
        speaker.say(question, voice="joana", slowness=QUESTION_SLOWNESS)
        answer = ask("A tua resposta (r = ouvir outra vez)")
        if answer.strip().lower() == "r":
            play(scene, speaker, SLOW, show_text=False)
            answer = ask("A tua resposta")
        if contains_any(answer, keywords):
            right += 1
            print(f"   Certo! ({keywords[0]})")
        else:
            print(f"   Não. Resposta: {keywords[0]}")

    print("\n— O diálogo —")
    for who, line in scene.dialogue():
        print(f"   {who}: {line}")
    score = right / len(questions) if questions else 0.0
    print(f"\n   {right}/{len(questions)} certas")
    return score
