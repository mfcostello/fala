"""Spanish-interference checker ("portuñol"): rule-based and deterministic.

Playbook rules: L-02, L-04, L-06, G-4

A native Spanish speaker's most common slips: Spanish words, Spanish constructions, and false
friends that matter most for talking with your girlfriend and her family (G-1, G-3).
Rules marked learner_only are real Portuguese words with another meaning, so they are only
flagged in your speech, never in the tutor's.
"""

import re

from brazilianisms import Finding

# (regex, Portuguese, explanation pt, explanation es, learner_only)
_WORDS: list[tuple[str, str, str, str, bool]] = [
    (r"pero", "mas", "«Pero» é espanhol. Em português: «mas».", "«Pero» → «mas».", False),
    (r"muy", "muito", "Em português: «muito».", "«Muy» → «muito».", False),
    (r"mucho|mucha", "muito", "Em português: «muito».", "«Mucho» → «muito».", False),
    (r"muchos|muchas", "muitos", "Em português: «muitos / muitas».", "«Muchos» → «muitos».", False),
    (r"yo", "eu", "Em português: «eu».", "«Yo» → «eu».", False),
    (r"y", "e", "Em português: «e».", "La conjunción «y» → «e».", False),
    (r"el", "o", "Em português o artigo é «o».", "El artículo «el» → «o».", False),
    (r"una", "uma", "Em português: «uma».", "«Una» → «uma».", False),
    (r"con", "com", "Em português: «com».", "«Con» → «com».", False),
    (r"hola", "olá", "Em português: «olá».", "«Hola» → «olá».", False),
    (r"gracias", "obrigado", "Diz «obrigado».",
     "«Gracias» → «obrigado» (un hombre dice «obrigado»).", False),
    (r"bueno", "bom / pronto", "Em português: «bom» ou «pronto».", "«Bueno» → «bom», «pronto».", False),
    (r"también", "também", "Em português: «também».", "«También» → «também».", False),
    (r"entonces", "então", "Em português: «então».", "«Entonces» → «então».", False),
    (r"ahora", "agora", "Em português: «agora».", "«Ahora» → «agora».", False),
    (r"hoy", "hoje", "Em português: «hoje».", "«Hoy» → «hoje».", False),
    (r"mañana", "amanhã", "Em português: «amanhã».", "«Mañana» → «amanhã».", False),
    (r"cuando", "quando", "Em português: «quando».", "«Cuando» → «quando».", False),
    (r"quiero", "quero", "Em português: «quero».", "«Quiero» → «quero».", False),
    (r"tengo", "tenho", "Em português: «tenho».", "«Tengo» → «tenho».", False),
    (r"estoy", "estou", "Em português: «estou».", "«Estoy» → «estou».", False),
    (r"soy", "sou", "Em português: «sou».", "«Soy» → «sou».", False),
    (r"hermano", "irmão", "Em português: «irmão».", "«Hermano» → «irmão».", False),
    (r"hermana", "irmã", "Em português: «irmã».", "«Hermana» → «irmã».", False),
    (r"suegros?", "sogro", "Em português: «sogro».", "«Suegro» → «sogro».", False),
    (r"suegras?", "sogra", "Em português: «sogra».", "«Suegra» → «sogra».", False),
    (r"novia", "namorada", "Em português: «namorada».", "«Novia» → «namorada».", False),
    (r"novio", "namorado", "Em português: «namorado».", "«Novio» → «namorado».", False),
    (r"desayuno", "pequeno-almoço", "Em português: «pequeno-almoço».", "«Desayuno» → «pequeno-almoço».", False),
    (r"almuerzo", "almoço", "Em português: «almoço».", "«Almuerzo» → «almoço».", False),
    (r"cerveza", "cerveja", "Em português: «cerveja» (no Porto, um «fino»).",
     "«Cerveza» → «cerveja»; en Oporto una caña es un «fino».", False),
    (r"España", "Espanha", "Em português: «Espanha».", "«España» → «Espanha».", False),
    (r"exquisit[oa]", "delicioso", "Para comida: «delicioso» ou «está muito bom».",
     "«Exquisito» no existe; y «esquisito» significa raro. Di «delicioso».", False),
    (r"embarazada", "grávida", "Em português: «grávida».",
     "«Embarazada» → «grávida». (¡«Embaraçada» significa avergonzada!)", False),
    (r"(?:me\s+)?llamo", "chamo-me", "Em português: «chamo-me».", "«Me llamo» → «chamo-me».", False),
    # False friends: real Portuguese words that a Spanish speaker uses with the Spanish meaning.
    (r"padres", "pais", "Os teus pais / os pais dela = «pais». «Padres» são sacerdotes!",
     "Padres (mamá y papá) = «pais». En portugués «padres» son curas.", True),
    (r"noiva", "namorada", "Se é a tua namorada (não noiva de casamento): «namorada».",
     "«Noiva» es prometida o novia de boda. Tu novia = «namorada».", True),
    (r"noivo", "namorado", "Namorado (não noivo de casamento): «namorado».",
     "«Noivo» es prometido o novio de boda. Novio = «namorado».", True),
    (r"vaso", "copo", "Para beber: «copo». «Vaso» é para flores.",
     "Un vaso para beber = «copo». «Vaso» es un jarrón.", True),
]
_WORDS_RE = [(re.compile(rf"\b(?:{p})\b", re.IGNORECASE), c, pt, es, lo) for p, c, pt, es, lo in _WORDS]

# Spanish constructions
_IR_A_INF_RE = re.compile(r"\b(vou|vais|vai|vamos|vão)\s+a\s+(\w+[aei]r)\b", re.IGNORECASE)
_GUSTA_RE = re.compile(r"\b(?:me\s+)?gust(?:a|an|o)\b", re.IGNORECASE)
_ME_GOSTA_RE = re.compile(r"\bme\s+gost(?:a|am)\b", re.IGNORECASE)
_CION_RE = re.compile(r"\b(\w+)ci[óo]n\b", re.IGNORECASE)


def _f(said, correct, pt, es) -> Finding:
    return Finding(said, correct, "spanish_interference", pt, es, "L-02")


def check(text: str, *, speaker: str = "learner", mode: str = "text") -> list[Finding]:
    hits: list[tuple[tuple[int, int], Finding]] = []
    for rx, correct, pt, es, learner_only in _WORDS_RE:
        if learner_only and speaker != "learner":
            continue
        hits += [(m.span(), _f(m.group(0), correct, pt, es)) for m in rx.finditer(text)]
    if speaker == "learner":  # "vou a andar" can be colloquial pt-PT, so never flag the tutor
        hits += [(m.span(), _f(m.group(0), f"{m.group(1)} {m.group(2)}",
                               "Em português não há «a»: «vou comer».",
                               "Ir + infinitivo sin «a»: «vou comer» (no «vou a comer»)."))
                 for m in _IR_A_INF_RE.finditer(text)]
    for rx in (_ME_GOSTA_RE, _GUSTA_RE):
        hits += [(m.span(), _f(m.group(0), "gosto de…",
                               "Em português: «eu gosto de…» («gosto de ti», «gosto de vinho»).",
                               "«Me gusta X» → «gosto de X»: el sujeto eres tú y lleva «de»."))
                 for m in rx.finditer(text)]
    hits += [(m.span(), _f(m.group(0), m.group(1) + "ção",
                           f"Em português: «{m.group(1)}ção».", "«-ción» → «-ção»."))
             for m in _CION_RE.finditer(text)]
    # Keep the longest match where matches overlap ("me gusta" over "gusta"), in text order.
    hits.sort(key=lambda h: (h[0][0] - h[0][1], h[0][0]))
    taken: list[tuple[int, int]] = []
    kept = []
    for (a, b), f in hits:
        if any(a < y and x < b for x, y in taken):
            continue
        taken.append((a, b))
        kept.append(((a, b), f))
    return [f for _, f in sorted(kept, key=lambda h: h[0][0])]
