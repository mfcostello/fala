# Playbook: European Portuguese speaking tutor

The rules everything else must obey. Every file in the toolbox cites the rule IDs it implements;
a file that serves no rule gets deleted. Status: **DECIDED** (from your notes or the interview) or **OPEN**.

## 0. Goals (G): what success looks like in a couple of months
- **G-1**: A 5-minute conversation with your girlfriend in Portuguese without switching to Spanish or English.
- **G-2**: Getting the gist of what's being said at lunch with her family.
- **G-3**: A short one-to-one chat with her mum or dad.
- **G-4**: She says you sound Portuguese, not Brazilian or Spanish.

Every rule below exists to serve one of these.

## 1. The learner (L)
- **L-01 DECIDED**: Total beginner (A0–A1). The tutor starts from basics: short sentences, high-frequency words, a lot of repetition.
- **L-02 DECIDED**: Native Spanish + English. Expect interference from both, mostly Spanish ("portuñol"): false friends (*exquisito*, *embaraçada*, *polvo*), Spanish genders and prepositions carried over, Spanish spelling and sounds.
- **L-03 DECIDED**: Goal: talk properly with your girlfriend (from **Porto**) and impress her, talk more with her parents, and **follow conversations at the family table**, with several people talking fast at once. So listening comprehension matters as much as speaking.
- **L-04 DECIDED**: Explanations in very simple European Portuguese, with a short Spanish line underneath while you're a beginner (A0–A2). The Spanish line is dropped from B1. The tutor's reply can also be translated into Spanish on request (`t`).
- **L-05 DECIDED**: 10–15 minutes a day. A session is: due drills first (about 5 min), then one role-play or listening scene (about 8 min), then the summary.
- **L-06 DECIDED**: Masculine. The tutor uses masculine forms about you (*cansado*, *bem-vindo*), teaches them (*obrigado*, *estou cansado*), and corrects feminine forms you use for yourself (*obrigada* → *obrigado*) as a gender mistake.

## 2. The variety: what counts as European Portuguese (PT)
- **PT-01 DECIDED**: Target is pt-PT only. Brazilian forms are mistakes, even when they are "correct Portuguese".
- **PT-02 DECIDED**: Progressive is *estar a + infinitivo* (estou a fazer), never the gerund.
- **PT-03 DECIDED**: Portuguese vocabulary (comboio, pequeno-almoço, autocarro…), not Brazilian.
- **PT-04 DECIDED**: *tu* or a dropped pronoun where Portugal uses them, not *você* everywhere.
- **PT-05 DECIDED**: *Tu* with everyone, her parents included. The tutor teaches and checks only *tu* forms (no *o senhor / a senhora* drills).
- **PT-06 DECIDED**: Post-1990 Agreement spelling, as used in Portugal (*ação, ótimo, direto*, but *facto, contacto*, which Portugal keeps).
- **PT-07 DECIDED**: Standard European Portuguese is the base. Porto/North words and expressions you'll hear at the family table (*fino*, *cimbalino*, *carago*…) are taught as extras, labelled as northern, and never marked as mistakes.

## 3. The tutor's behaviour (T)
- **T-01 DECIDED**: Every turn returns structured output: `reply` + `corrections[{you_said, correct, type, explanation}]`.
- **T-02 DECIDED**: The tutor's own output is checked for Brazilianisms; a reply that slips gets regenerated.
- **T-03 DECIDED**: Light corrections during the conversation: at most 1–2 key corrections shown per turn, without interrupting. Every correction (shown or not) is logged, and a full summary comes at the end of the session.
- **T-04 DECIDED**: Three modes: role-plays with your girlfriend (everyday couple talk), role-plays with her family (meeting her parents, Sunday lunch, phone call with her mum…), and free conversation. No structured lessons.
- **T-05 DECIDED**: 1–2 short sentences, spoken slowly at first; length and speed grow with your level, which you set with `python main.py level A1` (and so on). A "repeat slower" key (`r`) is always available.
- **T-06 DECIDED**: Listening drills: short scenes at the family table with several speakers, played slowly, then at natural speed, followed by questions about what was said.

## 4. The pipeline (P)
- **P-01 DECIDED**: Speech-to-text with faster-whisper, `language="pt"`, local and free.
- **P-02 DECIDED**: Tutor LLM is swappable. Default: Claude via `claude -p` on the learner's Pro subscription (no API key). Also: a local Ollama model (too slow on 8 GB RAM for now) or the Claude API.
- **P-03 DECIDED**: Text-to-speech voice must be verified as pt-PT (many "Portuguese" voices are Brazilian). Microsoft's neural pt-PT voices online (edge-tts), with Piper and macOS Joana locally as the fallback.
- **P-04 DECIDED**: Mac terminal to start. Browser or phone can come later, without changing the rules.

## 5. Memory and review (M)
- **M-01 DECIDED**: SQLite log of mistakes by type (verb conjugation, gender, prepositions, Brazilianisms…).
- **M-02 DECIDED**: Review schedule uses SM-2 (Anki's algorithm).
- **M-03 DECIDED**: Drills are spoken: you get the situation, say the correct sentence aloud, Whisper transcribes it and it's compared with the right answer, then you hear the right version in the pt-PT voice.

## 5b. Interface (UI): the tutor in the browser
- **UI-01 DECIDED**: A local page in the Mac's browser, started with `python main.py web` (or by double-clicking `Abrir tutor.command`). The server listens on 127.0.0.1 only and answers only requests addressed to 127.0.0.1/localhost (no DNS rebinding). Only mobile mode (UI-14) opens anything to the network. The terminal version keeps working (P-04).
- **UI-02 DECIDED**: A home screen about today: a ring filling towards 10 minutes (L-05), the session's three steps (revisão, cena, resumo) ticking off, one start button, streak and week minutes. Tabs: Falar (role-plays), Ouvir (family table), Rever (drills), Progresso.
- **UI-03 DECIDED**: Hold to talk: hold the mic button or the space bar while speaking, release to send. Typing is always possible too.
- **UI-04 DECIDED**: Corrections appear in a card under your own message, at most two per turn, with the Spanish line while A0–A2; the rest go to the summary (T-03).
- **UI-05 DECIDED**: Brand **FALA!** ("português de Portugal"). Navy main (#1D5E84), orange accents (#FA6400), champagne background (#FFEBD0), coffee text (#27180C); rounded Fredoka type. Own logo: azulejo flower as the dot of the "!", Dom Luís bridge and a rabelo boat. Palette and playful style inspired by a brand board seen online; its name, logo and symbols are not copied.
- **UI-06 DECIDED**: Menus and buttons in pt-PT, with the Spanish shown small underneath while A0–A2 (same rule as L-04).
- **UI-07 DECIDED**: The tutor's text is hidden at first (you listen); tap the bubble to see it, 🇪🇸 for the translation, 🐢 to hear it slower.
- **UI-08 DECIDED**: The Progresso page shows the streak and minutes per day, mistakes by type (and how many are mastered), and the four goals (G-1–4).
- **UI-09 DECIDED**: No emojis, in the page or the terminal (they look generic, "AI-made"). Icons are simple line drawings in the brand colours; the Spanish hint is a small "ES" tag, northern words get a "Norte" tag; the terminal uses plain words ("Dica:", "Aviso:", "ES:").
- **UI-10 DECIDED**: Responsive: the page works from a phone-sized window (360px) to a laptop. On narrow screens the tabs become a bottom bar with icons, the home tiles go two by two and the talk bar is compact; nothing scrolls sideways.
- **UI-11 DECIDED**: Readable: all text meets WCAG AA contrast (4.5:1, or 3:1 for large text). Text on the bright orange is dark coffee; orange text on light backgrounds uses the deeper orange (#B34700).
- **UI-12 DECIDED**: Waiting is visible and empty screens help. Your turn appears the moment you let go of the mic (dots while it is transcribed), the tutor shows "está a pensar", the mic ring follows your voice, replies fade in (not when the Mac is set to reduce motion). A screen with no data yet says what will appear there and links to how to start.
- **UI-13 DECIDED**: No "AI look" (checklist by @dave.parrado, 20 signs). No gradients, glass, neon on dark, uppercase code-style labels, italic words for flair, pill tags above titles, rows of identical cards, boxes inside boxes, colour stripes on card edges, decorative numbering or arrows, giant stat numbers, fake activity or generic marketing copy. Lists and plain sentences instead; numbers only where order is real (the session steps, the listening stages); one rounding for buttons, smaller for cards and labels.
- **UI-14 DECIDED**: Mobile mode, only when you ask for it: `python main.py web --movil` (or `Abrir en el móvil.command`) adds an https server on the home Wi-Fi for the iPhone. The phone gets in with a one-time code (QR on the Mac, or 6 digits; 5 wrong tries change it), then a session cookie that dies when the server stops. https uses FALA!'s own certificate authority, installed and trusted once on the phone, limited by name constraints to .local names and private addresses; its key stays on the Mac (mode 600). The pairing codes are shown only on the Mac's own page.

## 6. Toolbox map: every file and the rules it serves
Each script also names its rules in a `Playbook rules:` line at the top; `tests/test_playbook.py` checks that the two agree.

| File | Kind | Rules |
|---|---|---|
| `brazilianisms.py` | script: rule-based checker for Brazilian and pre-1990 forms, Porto words protected | PT-01–07, T-02, L-04, G-4 |
| `spanishisms.py` | script: checker for Spanish interference and false friends (*padres*, *noiva*…) | L-02, L-04, L-06, G-4 |
| `tutor.py` | script: tutor LLM behind a swappable interface; one turn with regeneration and merged corrections | T-01–05, L-01, L-02, L-04, L-06, PT-05–07, P-02 |
| `scenes.py` | script: loads the scene templates | T-04, T-06, L-03 |
| `scenes/*.md` | templates: role-plays (girlfriend, family) and table scenes for listening | T-04, T-06, PT-05, PT-07, L-06, G-1–3 |
| `stt.py` | script: push-to-talk + faster-whisper, answer comparison | P-01, M-03, T-06 |
| `tts.py` | script: pt-PT voices only (verified), online neural voices with local fallback, adjustable speed, three voices for scenes | P-03, T-05, T-06 |
| `eleven.py` | script: optional ElevenLabs voices (most human), accepted only if the library marks them European Portuguese; cached, with fallback | P-03, T-05, T-06 |
| `memory.py` | script: SQLite mistake log, SM-2, sessions, level, listening scores | M-01, M-02, L-01, L-05, T-02, T-03, T-06 |
| `listening.py` | script: table scenes slow, then natural speed, then questions | T-06, G-2, T-05, L-04 |
| `main.py` | script: the 10–15 min daily session (drills, scene, summary) and the CLI | L-05, T-03, T-04, M-03, P-04, L-04, T-05, UI-01 |
| `webapp.py` | script: the local web server and its JSON API, reusing the tutor, checkers, voices and memory; the guarded https server in mobile mode | UI-01–04, UI-14, UI-06–08, L-04, L-05, T-03–06, M-03, G-1–4 |
| `mobile.py` | script: mobile mode: the FALA! certificate authority and server certificate (openssl), one-time pairing codes, QR codes | UI-14, UI-01 |
| `Abrir en el móvil.command` | double-click: the tutor on the Mac and on the iPhone (mobile mode) | UI-14 |
| `web/` | page: `index.html`, `app.js` (screens, hold-to-talk mic), `app.css` (FALA! style); brand: `logo.svg`, `logotype.svg`, `submark.svg`, `pattern.svg`, made by `make_logo.py` from `fredoka.ttf` (OFL); `check_contrast.py` measures contrast (dev tool) | UI-01–14 |
| `Abrir tutor.command` | launcher: double-click to start the server and open the browser | UI-01 |
| `tests/` | proof: the automated checks behind section 7 | section 7 |
| `requirements.txt` | config: the local dependencies | P-01, P-02, P-03 |
| `README.md` | doc: what it is (for readers new to the project), how it works, setup, use, and "What makes it European Portuguese" | all |
| `docs/screenshots/` | doc: the README screenshots (home, a conversation with corrections, progress), taken with demo data and a scripted tutor | UI-02, UI-04, UI-08 |

Data, not tools: `voices/` (downloaded voice, `cache/` of spoken lines), `mistakes.db` (your log), `.venv/`.

## 7. Proof: what "done" means
Claude runs this before handing anything over. **Auto** = `python -m unittest discover tests` (the test named). **Manual** = needs you, a mic or the API.

| # | Rule | Done when | Check |
|---|---|---|---|
| 1 | PT-02 | "estou fazendo" → "estou a fazer", in every tense of *estar*; "onde estavas quando" not flagged | Auto: `test_checkers` gerund tests |
| 2 | PT-03 | trem, café da manhã, ônibus… flagged with the pt-PT word | Auto: `test_examples_from_the_spec` |
| 3 | PT-04, PT-05 | singular *você* flagged, plural *vocês* not; the tutor prompt forbids *você* and *o senhor* | Auto: `test_voces_plural_is_fine`, `test_t02_*` |
| 4 | PT-01 | "Me chamo" → "Chamo-me"; "não me chamo", "que ele se", "se calhar" left alone | Auto: `test_clitic*` |
| 5 | PT-06 | Brazilian and pre-1990 spellings flagged; not in your spoken input | Auto: `test_pt06_*` |
| 6 | PT-07 | Porto words never flagged, and labelled when the tutor uses them | Auto: `test_pt07_*` (both files) |
| 7 | L-02 | Spanish words, "vou a comer", "me gusta", false friends flagged; no double flag | Auto: `Spanishisms` |
| 8 | L-04 | every correction has a pt-PT and a Spanish line; Spanish dropped from B1 | Auto: `test_l04_*`, `test_t05_*` |
| 9 | T-01 | the output schema is strict, with all five correction fields | Auto: `test_t01_schema_is_strict` |
| 10 | T-02 | a Brazilian reply is regenerated with feedback; at most 2 times, then flagged | Auto: `test_t02_*` |
| 11 | T-03 | at most 2 corrections shown, all logged, summary counts repeats | Auto: `test_t03_*` |
| 12 | P-02 | any object with `generate()` can be the tutor | Auto: `FakeTutor` in `test_tutor` |
| 13 | M-01, M-02 | SM-2 intervals 1, 6, 15 with ef 2.5; fail resets; a repeated mistake comes back | Auto: `test_memory` |
| 13b | M-03 | a drill's "correct" sentence fixes every mistake logged for it, never just one | Auto: `test_m03_*` |
| 14 | T-04, T-06 | scenes for girlfriend, family and table; every question answerable from the dialogue; 3 voices | Auto: `test_scenes` |
| 15 | PT-01–07 | all Portuguese in the scenes passes the checkers | Auto: `test_portuguese_text_is_european` |
| 16 | P-03 | every voice verified pt_PT from its metadata; a pt_BR voice is refused | Auto: `test_p03_*` |
| 17 | T-05 | slow speech really is slower (≥1.2× the duration) | Auto: `test_t05_slow_speech_is_slower` |
| 18 | P-01 | Whisper transcribes pt-PT speech with ≥85% similarity | Auto: `test_p01_*` (synthesized speech) |
| 19b | UI-01–08 | the server serves the page on localhost only, refuses unsafe paths; talk, listening, drills, progress and the mic's PCM work through the API | Auto: `test_webapp` |
| 19c | UI-02–07 | the page works in a real browser: home, a conversation with hidden text and corrections, listening, drills, progress | Auto (browser): Claude clicks through it in headless Chrome before hand-over |
| 19d | UI-09 | no emoji in any page, script, scene or the README | Auto: `test_playbook` |
| 19e | UI-10 | at 360, 768 and 1280px wide: no sideways scroll, tabs at the bottom on the phone, talk bar fits | Auto (browser): Claude screenshots every screen at the three widths before hand-over |
| 19f | UI-11 | every text on every screen meets WCAG AA contrast | Auto (browser): `python web/check_contrast.py <url> --talk` against a test server reports 0 failures |
| 19g | UI-12 | the thinking bubble, your pending bubble, the mic ring and the empty states show up | Auto (browser): Claude screenshots them with the replies slowed down, before hand-over |
| 19h | UI-13 | the page has none of the "AI look" signs the code can catch: gradients, glass, uppercase labels, side stripes, arrows in buttons, italic hints | Auto: `test_playbook` |
| 19i | UI-14, UI-01 | pairing codes work once and change after 5 wrong tries; the CA is limited to the home network; the server certificate verifies and fits iOS; unpaired phones get only the code page; the phone never sees the codes; other Host headers are refused; a real https connection works | Auto: `test_mobile` |
| 19 | Map | every file is in the map, cites real rules, and every decided rule has a file | Auto: `test_playbook` |
| 20 | P-01, M-03 | your own voice, through the mic, is transcribed well enough to drill | Manual: `python main.py drill` |
| 21 | T-01–05 | a real conversation with the LLM: replies short, pt-PT, in character, 1–2 corrections | Manual: `python main.py talk --scene namorada-ola` (needs API credentials) |
| 22 | L-05 | a daily session fits in 10–15 minutes | Manual: `python main.py` |
| 22b | UI-03 | holding 🎤 (or space) records your voice in the browser and it's transcribed | Manual: `python main.py web` |
| 22c | UI-14 | on the iPhone: install and trust the certificate, scan the QR, hold to talk, hear the reply | Manual: `python main.py web --movil` |
| 23 | G-1–4 | the goals themselves | You, in a couple of months |
