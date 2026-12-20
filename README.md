# FALA! A voice tutor for European Portuguese

FALA! is a speaking tutor for **European Portuguese (pt-PT)**, the Portuguese of Portugal, not Brazil.
You hold real conversations with it out loud: it listens, answers in a natural pt-PT voice, and
corrects you the way a Portuguese speaker would, gently and at most twice per turn. Every mistake
goes into a log, and the log comes back as spoken drills on a spaced-repetition schedule (SM-2,
the algorithm behind Anki). It runs locally on a Mac as a small web app, and also on an iPhone over
the home network.

![Home: today's session, a ring filling towards 10 minutes, streak and week minutes](docs/screenshots/home.png)

| A conversation, with a correction under the learner's message | Progress: minutes per day, mistakes by type, goals |
|---|---|
| ![Conversation in a café role-play, with a correction card](docs/screenshots/conversation.png) | ![Progress page](docs/screenshots/progress.png) |

The screenshots use demo data and a scripted tutor, not a real learner's history.

## How it works

```
mic -> faster-whisper (local) -> tutor LLM -> Brazilianism / Spanish checkers -> pt-PT voice -> speaker
                                      |               | slips? regenerate with feedback (max 2)
                                      +-- corrections +-> SQLite mistake log -> SM-2 spoken drills
```

- **Speech to text, on the device.** [faster-whisper](https://github.com/SYSTRAN/faster-whisper)
  transcribes the learner's speech locally, primed with a pt-PT prompt. The browser records 16 kHz
  mono PCM through an AudioWorklet and posts it to the local server.
- **Claude as a swappable tutor.** The tutor is any object with a `generate()` method. The default
  calls Claude through `claude -p`, with the Claude API and a local Ollama model as alternatives.
  Every turn must come back as structured output, validated with Pydantic:
  `reply`, `reply_es`, and `corrections[{you_said, correct, type, explanation, explanation_es}]`.
- **Checkers that don't trust the model.** Language models drift into Brazilian Portuguese, because
  there is far more of it in their training data. Two rule-based checkers, with no LLM involved,
  read both sides of the conversation:
  - on the learner: they add the corrections the model missed (Brazilianisms, and Spanish
    interference such as *muy*, *vou a comer* or *padres* for "parents");
  - on the tutor: a draft that slips is thrown away, and the model is told exactly what it got wrong
    (`«estou fazendo» -> «estou a fazer» (rule PT-02)`) and writes the turn again, at most twice.
    Rejected drafts are logged, so the regeneration rate can be measured.
- **Memory and drills.** SQLite stores every mistake with its context, sessions, minutes and
  listening scores. SM-2 decides when each mistake comes back. A drill gives the situation, you say
  the right sentence aloud, Whisper transcribes it, and it is compared with the answer.
- **Voices that are verified, not trusted.** Most "Portuguese" text-to-speech voices are Brazilian.
  Each voice is checked against its own metadata (`pt-PT`) before use, and a Brazilian one is refused.
  The default is Microsoft's neural pt-PT voices through [edge-tts](https://github.com/rany2/edge-tts),
  cached on disk. [Piper](https://github.com/rhasspy/piper) and the macOS voice are the offline
  fallback, and ElevenLabs is optional.
- **A local web app, plus an optional phone mode.** A standard-library HTTP server and a
  dependency-free JavaScript page, listening on 127.0.0.1 only, with a Host-header check against DNS
  rebinding. Phone mode opens an https server on the home network while a window is open:
  - its own certificate authority, name-constrained to `.local` and private addresses so it cannot
    vouch for real websites;
  - a one-time QR or 6-digit pairing code, which changes after 5 wrong tries;
  - an HttpOnly, Secure session cookie.

## Built spec-first

Before any code there was [PLAYBOOK.md](PLAYBOOK.md): the goals, the learner, what counts as
European Portuguese, how the tutor behaves, the pipeline, memory and interface, each as a numbered
rule (`PT-02`, `T-03`, `UI-14`...). Then:

- **Every file maps to rules.** Each script starts with a `Playbook rules:` line, and the playbook's
  toolbox map lists every file with the rules it serves. A test checks that the two agree, that
  every cited rule exists, and that every decided rule has a file.
- **Every rule maps to a check.** Section 7 of the playbook lists what "done" means for each rule,
  with the test that proves it. A few items need a human: a real voice, a real conversation, a timed
  session.

## Setup

Needs macOS with Python 3.12+ and the `claude` command (Claude Code), logged in.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python main.py setup     # downloads the pt-PT voice and the Whisper model, verifies voices
```

To use another tutor, pass `--provider anthropic` (the Claude API, through `ant auth login` or
`ANTHROPIC_API_KEY`) or `--provider ollama` (a local model). You can also set `PT_TUTOR_PROVIDER` once.

## Usage

```bash
.venv/bin/python main.py web          # the web app at http://127.0.0.1:8765
.venv/bin/python main.py web --movil  # the same, plus phone mode (QR codes on the Mac's page)
.venv/bin/python main.py              # the daily session in the terminal: drills, scene, summary
.venv/bin/python main.py talk --scene namorada-cafe
.venv/bin/python main.py listen --scene mesa-almoco
.venv/bin/python main.py drill
.venv/bin/python main.py check "Me chamo Ana, estou fazendo o café da manhã"
```

In the web app, hold the mic button or the space bar while you speak, or type. The tutor's text
stays hidden until you tap it, so you listen first. *ES* translates it, and *Mais devagar* repeats it
more slowly. The scenes are role-plays (a café, the metro, meeting the parents, a phone call) and
listening scenes at a family table with several speakers.

## Tests

```bash
.venv/bin/python -m unittest discover tests     # 83 tests
```

What they cover:

- the checkers, with each rule's examples and the cases that must *not* be flagged;
- the strict output schema, and regeneration with feedback;
- SM-2 intervals;
- that every Portuguese line in the scenes passes the checkers;
- voice verification;
- slow speech being really slower, and Whisper on synthesized pt-PT speech;
- the web API end to end, with a scripted tutor;
- phone mode: certificates, verified with openssl and a real https connection, and pairing;
- that no page contains emojis.

## What makes it European Portuguese

| A learner says | pt-PT | Rule |
|---|---|---|
| estou fazendo, estava comendo | estou a fazer, estava a comer | progressive is *estar a* + infinitive |
| trem, café da manhã, ônibus, celular | comboio, pequeno-almoço, autocarro, telemóvel | Portuguese vocabulary |
| Me chamo..., ele se chama... | Chamo-me..., ele chama-se... | pronoun after the verb (but *não me chamo*) |
| você (to a friend) | tu, or no pronoun: *Queres...?* | *tu* with everyone, family included |
| contato, recepção, óptimo | contacto, receção, ótimo | post-1990 spelling, as used in Portugal |

Northern words from Porto (*fino*, *cimbalino*, *francesinha*...) are never flagged, and are
labelled *Norte* when the tutor uses them. Spanish interference gets its own checker, because a
Spanish speaker's mistakes are predictable: *yo*, *pero*, *me gusta*, *-ción*, and the false friends
that matter at a family table (*padres* means priests, *exquisito* is not "delicious").

## Known limits

- **Whisper has one "pt" for every variety.** A pt-PT prompt nudges it, but the `small` model
  still mishears some words. `--whisper medium` is more accurate, and slower.
- **The checkers are heuristics**, tuned to avoid false alarms, so they miss some things. The
  model catches most of the rest.
- **Few pt-PT voices exist.** There are two online neural voices, and the offline ones sound more
  robotic.
- **The level is set by hand** (`main.py level A1`). It doesn't go up on its own.

The Fredoka font is by the Fredoka Project Authors, under the SIL Open Font License
(`web/OFL-Fredoka.txt`).
