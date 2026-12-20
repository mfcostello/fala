"""Proof that the toolbox is tied to the playbook: every file serves rules, every rule has a file.

Playbook rules: section 6 (toolbox map), section 7 (proof)
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1]
PLAYBOOK = (ROOT / "PLAYBOOK.md").read_text()
IDS = set(re.findall(r"\*\*([A-Z]+-\d+)", PLAYBOOK))
OPEN = set(re.findall(r"\*\*([A-Z]+-\d+) OPEN", PLAYBOOK))
MAP = PLAYBOOK[PLAYBOOK.index("## 6."):PLAYBOOK.index("## 7.")]
MAPPED = set(re.findall(r"^\| `([^`]+)`", MAP, flags=re.M))


def cited(path: Path) -> set[str]:
    m = re.search(r"Playbook rules: (.+)", path.read_text())
    return set(re.findall(r"\b[A-Z]+-\d+\b", m.group(1))) if m else set()


class ToolboxMap(unittest.TestCase):
    def test_every_mapped_file_exists(self):
        for name in MAPPED:
            target = ROOT / name.replace("/*.md", "").rstrip("/")
            self.assertTrue(target.exists(), name)

    def test_every_file_is_in_the_map(self):
        for py in ROOT.glob("*.py"):
            self.assertIn(py.name, MAPPED, f"{py.name} serves no rule in the toolbox map")
        self.assertIn("scenes/*.md", MAPPED)
        self.assertIn("tests/", MAPPED)
        self.assertIn("web/", MAPPED)

    def test_every_script_cites_existing_rules(self):
        web = [f for f in (ROOT / "web").iterdir() if f.suffix in (".html", ".js", ".css", ".py")]
        for py in list(ROOT.glob("*.py")) + list((ROOT / "tests").glob("test_*.py")) + web:
            if py.name == "test_playbook.py":
                continue
            ids = cited(py)
            self.assertTrue(ids, f"{py.name}: no 'Playbook rules:' line")
            self.assertFalse(ids - IDS, f"{py.name} cites unknown rules {ids - IDS}")

    def test_every_decided_rule_is_implemented_somewhere(self):
        covered = set()
        for py in [*ROOT.glob("*.py"), *[f for f in (ROOT / "web").glob("*.*") if f.suffix in (".html", ".js", ".css", ".py")], ROOT / "Abrir tutor.command", ROOT / "Abrir en el móvil.command"]:
            if py.suffix != ".svg":
                covered |= cited(py)
        for md in (ROOT / "scenes").glob("*.md"):
            m = re.search(r"^serves: (.+)$", md.read_text(), flags=re.M)
            covered |= set(re.findall(r"\b[A-Z]+-\d+\b", m.group(1)))
        missing = IDS - OPEN - covered
        self.assertFalse(missing, f"rules with no file implementing them: {sorted(missing)}")


    def test_no_emojis_anywhere(self):  # UI-09
        emoji = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F]")
        files = [*ROOT.glob("*.py"), *(ROOT / "tests").glob("*.py"), *(ROOT / "scenes").glob("*.md"),
                 *[f for f in (ROOT / "web").glob("*.*") if f.suffix in (".html", ".js", ".css", ".py")],
                 ROOT / "README.md", ROOT / "Abrir tutor.command", ROOT / "Abrir en el móvil.command"]
        for f in files:
            for n, line in enumerate(f.read_text().splitlines(), 1):
                self.assertIsNone(emoji.search(line), f"{f.name}:{n} has an emoji: {line.strip()[:80]}")

    def test_no_ai_look(self):  # UI-13: the signs of the "AI look" that code can catch
        css = (ROOT / "web" / "app.css").read_text()
        js = (ROOT / "web" / "app.js").read_text()
        for bad in ("gradient(", "backdrop-filter", "text-transform: uppercase", "border-left:", "font-style: italic"):
            self.assertNotIn(bad, css, f"app.css uses {bad}")
        for arrow in ("Continuar →", "← Sair", "→</button>", "→</a>"):
            self.assertNotIn(arrow, js, f"app.js has a decorative arrow: {arrow}")
        self.assertNotIn('class="stats"', js)       # no giant stat numbers
        self.assertNotIn("g.id}</span>", js)        # no "G-1" codes shown to the learner

if __name__ == "__main__":
    unittest.main()
