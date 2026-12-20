"""Brazilianism checker: rule-based and deterministic, no LLM involved.

Playbook rules: PT-01, PT-02, PT-03, PT-04, PT-05, PT-06, PT-07, T-02, L-04, G-4

Runs in two directions:
  * on the learner's words -> extra corrections, logged for drills
  * on the tutor's output  -> a reply that slips into Brazilian forms is regenerated (T-02)

Heuristics tuned for few false positives rather than full coverage: a wrong flag teaches
something false, while a missed one is still likely to be caught by the tutor LLM.
"""

import re
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class Finding:
    you_said: str
    correct: str
    type: str            # "brazilianism", "spelling" or "spanish_interference"
    explanation: str     # very simple European Portuguese (L-04)
    explanation_es: str  # the Spanish line underneath (L-04)
    rule: str            # the playbook rule it enforces


# --------------------------------------------------------------------------- #
# PT-07: Porto / North words. Taught as extras, never flagged.
# --------------------------------------------------------------------------- #
PORTO_WORDS = {
    "fino": "imperial (cerveja de pressão)",
    "cimbalino": "bica (café expresso)",
    "francesinha": "prato típico do Porto",
    "sertã": "frigideira",
    "aloquete": "cadeado",
    "sapatilhas": "ténis",
    "picheleiro": "canalizador",
    "cruzeta": "cabide",
    "molete": "papo-seco (pão)",
    "carago": "expressão do Norte (surpresa, ênfase)",
    "ganda": "grande (informal)",
}
_PORTO_RE = re.compile(rf"\b({'|'.join(PORTO_WORDS)})\b", re.IGNORECASE)


def porto_words_in(text: str) -> list[tuple[str, str]]:
    """Northern words in `text`, with their standard meaning, to label them as extras."""
    seen = {}
    for m in _PORTO_RE.finditer(text):
        seen.setdefault(m.group(1).lower(), PORTO_WORDS[m.group(1).lower()])
    return list(seen.items())


# --------------------------------------------------------------------------- #
# PT-02: progressive with gerund. "estou fazendo" -> "estou a fazer"
# --------------------------------------------------------------------------- #
_ESTAR = (
    "estou|estás|está|estamos|estão|estava|estavas|estávamos|estavam|"
    "estive|estiveste|esteve|estivemos|estiveram|estarei|estarás|estará|estaremos|estarão|"
    "estaria|estarias|estaríamos|estariam|estar|estiver|estiveres|estivermos|estiverem|"
    "esteja|estejas|estejamos|estejam|estivesse|estivesses|estivéssemos|estivessem|"
    "fico|ficas|fica|ficamos|ficam|ficar|ficou|ficava|ficavam"
)
_GERUND_RE = re.compile(rf"\b({_ESTAR})\s+(\w+?)ndo\b", re.IGNORECASE)
# Stems of words in -ndo that are not gerunds: "onde estava quando", "está lindo".
_NOT_GERUNDS = {"qua", "mu", "segu", "fu", "profu", "redo", "li", "oriu", "vagabu", "rotu", "fecu"}


def _infinitive(stem: str) -> str:
    # falando -> falar, comendo -> comer, partindo -> partir, pondo -> pôr, compondo -> compor
    return "pôr" if stem.lower() == "po" else stem + "r"


def _check_gerund(text: str) -> list[Finding]:
    out = []
    for m in _GERUND_RE.finditer(text):
        aux, stem = m.group(1), m.group(2)
        if stem.lower() in _NOT_GERUNDS:
            continue
        out.append(Finding(
            m.group(0), f"{aux} a {_infinitive(stem)}", "brazilianism",
            "Em Portugal: estar a + infinitivo («estou a fazer»).",
            "En Portugal no se usa el gerundio así: «estar a + infinitivo».",
            "PT-02",
        ))
    return out


# --------------------------------------------------------------------------- #
# PT-03 vocabulary, PT-06 spelling (Brazilian or pre-1990 forms)
# --------------------------------------------------------------------------- #
WORD, BR_SPELLING, OLD_SPELLING = "word", "br_spelling", "old_spelling"

_FORMS: list[tuple[str, str, str]] = [
    # (regex, European Portuguese form, kind)
    (r"trem", "comboio", WORD),
    (r"trens", "comboios", WORD),
    (r"caf[ée] da manh[ãa]", "pequeno-almoço", WORD),
    (r"[ôo]nibus", "autocarro", WORD),
    (r"celular", "telemóvel", WORD),
    (r"celulares", "telemóveis", WORD),
    (r"banheiros?", "casa de banho", WORD),
    (r"geladeiras?", "frigorífico", WORD),
    (r"suco", "sumo", WORD),
    (r"sucos", "sumos", WORD),
    (r"x[íi]caras?", "chávena", WORD),
    (r"sorvetes?", "gelado", WORD),
    (r"aeromoças?", "hospedeira de bordo", WORD),
    (r"ped[áa]gios?", "portagem", WORD),
    (r"caronas?", "boleia", WORD),
    (r"bondes?", "elétrico", WORD),
    (r"gar[çc]om|gar[çc]ons", "empregado de mesa", WORD),
    (r"card[áa]pios?", "ementa", WORD),
    (r"usu[áa]rios?", "utilizador", WORD),
    (r"esportes?", "desporto", WORD),
    (r"camisetas?", "t-shirt", WORD),
    (r"calcinhas?", "cuecas", WORD),
    (r"metrô", "metro", WORD),  # only the accented form: "metro" is the pt-PT word
    (r"cad[êe]", "onde está", WORD),
    (r"moleques?", "miúdo", WORD),
    (r"bacana", "fixe", WORD),
    (r"grana", "dinheiro", WORD),
    (r"oi", "olá", WORD),
    (r"registros?", "registo", BR_SPELLING),
    (r"contatos?", "contacto", BR_SPELLING),
    (r"recep[çc][ãa]o", "receção", BR_SPELLING),
    (r"aspectos?", "aspeto", BR_SPELLING),
    (r"perspectivas?", "perspetiva", BR_SPELLING),
    (r"econ[ô]mic[oa]s?", "económico", BR_SPELLING),
    (r"acad[ê]mic[oa]s?", "académico", BR_SPELLING),
    (r"g[ê]neros?", "género", BR_SPELLING),
    (r"fen[ô]menos?", "fenómeno", BR_SPELLING),
    (r"pr[ê]mios?", "prémio", BR_SPELLING),
    (r"beb[ê]s?", "bebé", BR_SPELLING),
    (r"t[ê]nis", "ténis", BR_SPELLING),
    (r"ant[ô]nio", "António", BR_SPELLING),
    (r"an[ô]nim[oa]s?", "anónimo", BR_SPELLING),
    (r"eletr[ô]nic[oa]s?", "eletrónico", BR_SPELLING),
    (r"c[ô]mod[oa]s?", "cómodo", BR_SPELLING),
    (r"pol[ê]micas?", "polémica", BR_SPELLING),
    (r"acção", "ação", OLD_SPELLING),
    (r"acções", "ações", OLD_SPELLING),
    (r"óptim[oa]s?", "ótimo", OLD_SPELLING),
    (r"direcção", "direção", OLD_SPELLING),
    (r"director", "diretor", OLD_SPELLING),
    (r"actual", "atual", OLD_SPELLING),
    (r"actualmente", "atualmente", OLD_SPELLING),
    (r"colecção", "coleção", OLD_SPELLING),
    (r"objectivos?", "objetivo", OLD_SPELLING),
    (r"excepção", "exceção", OLD_SPELLING),
]
_FORMS_RE = [(re.compile(rf"\b(?:{p})\b", re.IGNORECASE), c, k) for p, c, k in _FORMS]


def _form_finding(said: str, correct: str, kind: str) -> Finding:
    if kind == WORD:
        return Finding(said, correct, "brazilianism",
                       f"Em Portugal diz-se «{correct}».",
                       f"«{said}» es de Brasil; en Portugal se dice «{correct}».", "PT-03")
    if kind == BR_SPELLING:
        return Finding(said, correct, "spelling",
                       f"Em Portugal escreve-se «{correct}».",
                       f"«{said}» es ortografía de Brasil; en Portugal: «{correct}».", "PT-06")
    return Finding(said, correct, "spelling",
                   f"Hoje escreve-se «{correct}».",
                   f"«{said}» es la ortografía de antes de 1990; hoy: «{correct}».", "PT-06")


def _check_forms(text: str, skip_spelling: bool) -> list[Finding]:
    out = []
    for rx, correct, kind in _FORMS_RE:
        if skip_spelling and kind != WORD:
            continue
        out.extend(_form_finding(m.group(0), correct, kind) for m in rx.finditer(text))
    return out


# --------------------------------------------------------------------------- #
# PT-01 pronoun placement: "Me chamo" -> "Chamo-me", "ele se chama" -> "ele chama-se"
# --------------------------------------------------------------------------- #
# Sentence-initial clitic is always wrong in pt-PT. "Se" and "nos" are left out because
# at the start of a sentence they are usually "if" and "em + os".
_INITIAL_CLITIC_RE = re.compile(r"(?:^|(?<=[.!?…:;]\s))\s*(me|te|lhe|lhes)\s+(\w+)", re.IGNORECASE | re.MULTILINE)
_SUBJ_CLITIC_RE = re.compile(
    r"(?:\b(\w+)\s+)?\b(eu|tu|ele|ela|nós|eles|elas)\s+(me|te|se|lhe|lhes|nos)\s+(\w+)", re.IGNORECASE
)
# Words that pull the pronoun before the verb in pt-PT ("que ele se lembre", "não me chamo").
_ATTRACTORS = {
    "que", "não", "nunca", "já", "também", "só", "quando", "se", "onde", "como", "porque", "quem",
    "talvez", "ainda", "sempre", "bem", "todos", "tudo", "nada", "ninguém", "alguém", "mesmo",
    "jamais", "embora", "enquanto", "caso", "qual", "quanto", "pois", "logo",
}
_NOT_VERBS = {"calhar"}  # "se calhar" = maybe


def _clitic_finding(said: str, correct: str) -> Finding:
    return Finding(said, correct, "brazilianism",
                   f"Em Portugal o pronome vem depois do verbo: «{correct}».",
                   "En Portugal el pronombre va detrás del verbo (salvo tras «não», «que», «já»…).",
                   "PT-01")


def _check_clitics(text: str) -> list[Finding]:
    out = []
    for m in _INITIAL_CLITIC_RE.finditer(text):
        pron, verb = m.group(1), m.group(2)
        if verb.lower() not in _NOT_VERBS:
            fixed = f"{verb}-{pron.lower()}"
            out.append(_clitic_finding(m.group(0).strip(), fixed[0].upper() + fixed[1:]))
    for m in _SUBJ_CLITIC_RE.finditer(text):
        before, subj, pron, verb = m.groups()
        if (before and before.lower() in _ATTRACTORS) or verb.lower() in _NOT_VERBS:
            continue
        said = m.group(0)[len(before):].lstrip() if before else m.group(0)
        out.append(_clitic_finding(said, f"{subj} {verb}-{pron.lower()}"))
    return out


# --------------------------------------------------------------------------- #
# PT-04 / PT-05: "você" where Portugal uses "tu" (tu with everyone, her parents included)
# --------------------------------------------------------------------------- #
_VOCE_RE = re.compile(r"\bvocê\b", re.IGNORECASE)  # singular only: "vocês" is normal in pt-PT


def _check_voce(text: str) -> list[Finding]:
    return [
        Finding(m.group(0), "tu", "brazilianism",
                "Usa «tu»: «Tu queres…?», ou só «Queres…?».",
                "Con ella y con su familia, usa «tu». «Você» suena distante o brasileño.",
                "PT-05")
        for m in _VOCE_RE.finditer(text)
    ]


# --------------------------------------------------------------------------- #
def _fold(s: str) -> str:
    return unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()


def check(text: str, *, speaker: str = "learner", mode: str = "text") -> list[Finding]:
    """Brazilian (and pre-1990) forms found in `text`.

    speaker: "learner" or "tutor". mode "voice" skips spelling rules for the learner, since
    the spelling then comes from speech recognition, not from them.
    """
    findings = (
        _check_gerund(text)
        + _check_forms(text, skip_spelling=(speaker == "learner" and mode == "voice"))
        + _check_clitics(text)
        + _check_voce(text)
    )
    porto = {_fold(w) for w, _ in porto_words_in(text)}
    unique, seen = [], set()
    for f in findings:
        key = (f.you_said.lower(), f.correct.lower())
        said_words = set(_fold(f.you_said).split())
        if key in seen or said_words & porto:  # PT-07: never flag a northern word
            continue
        seen.add(key)
        unique.append(f)
    return unique


def feedback_for_tutor(findings: list[Finding]) -> str:
    """Operator note sent back to the tutor LLM when its draft slips (T-02)."""
    lines = "\n".join(f"- «{f.you_said}» → «{f.correct}» (rule {f.rule})" for f in findings)
    return (
        "Your previous draft broke the European Portuguese rules:\n"
        f"{lines}\n"
        "Write the whole turn again (reply, corrections and Portuguese explanations) "
        "in European Portuguese only."
    )
