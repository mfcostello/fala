"""Loads the scene templates in scenes/*.md (role-plays and family-table listening scenes).

Playbook rules: T-04, T-06, L-03

Template format (see any file in scenes/):
    # Title
    kind: roleplay | listening
    mode: girlfriend | family
    level: A0 | A1 | ...
    voice: joana | tugao            (roleplay: the voice of the character the tutor plays)
    serves: G-1, T-04, ...           (playbook ids the scene is written for)
    ---
    ## Section name
    text...
"""

import re
from dataclasses import dataclass
from pathlib import Path

SCENES_DIR = Path(__file__).with_name("scenes")
REQUIRED = {"kind", "mode", "level", "serves"}


@dataclass
class Scene:
    path: Path
    title: str
    meta: dict[str, str]
    sections: dict[str, str]

    @property
    def name(self) -> str:
        return self.path.stem

    @property
    def kind(self) -> str:
        return self.meta["kind"]

    @property
    def serves(self) -> list[str]:
        return [s.strip() for s in self.meta["serves"].split(",")]

    def section(self, name: str) -> str:
        return self.sections.get(name, "").strip()

    # listening scenes ------------------------------------------------------
    def voices(self) -> dict[str, str]:
        return dict(_pairs(self.section("Vozes")))

    def dialogue(self) -> list[tuple[str, str]]:
        return _pairs(self.section("Diálogo"))

    def questions(self) -> list[tuple[str, list[str]]]:
        """[(question, accepted answer keywords)] from lines '- Question? | ans1 / ans2'."""
        out = []
        for line in self.section("Perguntas").splitlines():
            line = line.strip().lstrip("-").strip()
            if "|" in line:
                q, a = line.split("|", 1)
                out.append((q.strip(), [x.strip() for x in a.split("/") if x.strip()]))
        return out


def _pairs(text: str) -> list[tuple[str, str]]:
    out = []
    for line in text.splitlines():
        if ":" in line:
            who, what = line.split(":", 1)
            out.append((who.strip(), what.strip()))
    return out


def parse(path: Path) -> Scene:
    text = path.read_text(encoding="utf-8")
    head, _, body = text.partition("\n---\n")
    lines = head.strip().splitlines()
    title = lines[0].lstrip("# ").strip()
    meta = {}
    for line in lines[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    missing = REQUIRED - meta.keys()
    if missing:
        raise ValueError(f"{path.name}: missing {sorted(missing)}")
    sections = {}
    for block in re.split(r"^## ", body, flags=re.MULTILINE)[1:]:
        name, _, content = block.partition("\n")
        sections[name.strip()] = content
    return Scene(path, title, meta, sections)


def load_all() -> list[Scene]:
    return [parse(p) for p in sorted(SCENES_DIR.glob("*.md"))]


def roleplay_prompt(scene: Scene) -> str:
    """The role text handed to the tutor LLM."""
    return (f"Role-play: {scene.title}.\n{scene.section('Papel')}\n"
            f"Situation: {scene.section('Situação')}\n"
            f"Words to bring in naturally: {scene.section('Palavras úteis')}")
