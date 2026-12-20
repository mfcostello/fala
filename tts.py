"""Text-to-speech with European Portuguese voices only.

Playbook rules: P-03, T-05, T-06

Many voices labelled "Portuguese" are Brazilian (Piper ships 4 pt_BR voices and 1 pt_PT;
macOS ships 10 pt_BR and 1 pt_PT). So every voice is verified as pt_PT before it is used,
from the voice's own metadata, and a voice that fails is refused.

Each voice name is a character's voice, with an online neural voice and a local fallback:
  joana        - online: Microsoft "pt-PT-RaquelNeural" (female)  · local: macOS "Joana"
  tugao        - online: Microsoft "pt-PT-DuarteNeural" (male)    · local: Piper "pt_PT-tugão-medium"
  joana-mac    - a second female speaker for table scenes (T-06): always the local macOS "Joana",
                 a little faster, so she sounds clearly different from Raquel. (Microsoft only has
                 one pt-PT female voice, and its service rejects pitch changes.)
The online voices come from edge-tts (Microsoft Edge's read-aloud service: free, no key,
unofficial). They need internet and send the spoken text to Microsoft. When offline, with
--offline-voices, or if a line fails, the local voice speaks instead.
For a better local female voice, install "Joana (Enhanced)" in System Settings.
"""

import asyncio
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

VOICES_DIR = Path(__file__).with_name("voices")
PIPER_MODEL = VOICES_DIR / "pt_PT-tugao-medium.onnx"
PIPER_URL = ("https://huggingface.co/rhasspy/piper-voices/resolve/main/pt/pt_PT/"
             "tug%C3%A3o/medium/pt_PT-tug%C3%A3o-medium")
SAY_NATURAL_RATE = 180  # words per minute
ONLINE_CACHE = VOICES_DIR / "cache"   # online audio by (text, voice, rate): repeats are instant
ONLINE_TIMEOUT = 6.0                  # seconds per line before the local voice takes over


class VoiceNotEuropean(Exception):
    pass


@dataclass(frozen=True)
class Voice:
    name: str
    backend: str          # local fallback: "piper" or "say"
    online: str | None    # edge-tts neural voice; None = always the local voice
    rate_factor: float = 1.0


VOICES = {
    "tugao": Voice("tugao", "piper", "pt-PT-DuarteNeural"),
    "joana": Voice("joana", "say", "pt-PT-RaquelNeural"),
    "joana-mac": Voice("joana-mac", "say", None, rate_factor=1.1),
}


def download_piper_voice() -> None:
    """Piper's own downloader can't handle the 'ã' in the voice name, so fetch it directly."""
    import urllib.request

    VOICES_DIR.mkdir(exist_ok=True)
    for ext in (".onnx", ".onnx.json"):
        target = PIPER_MODEL.with_name(PIPER_MODEL.name.replace(".onnx", ext))
        if not target.exists():
            print(f"A descarregar {target.name}…")
            urllib.request.urlretrieve(PIPER_URL + ext, target)


def piper_language() -> str | None:
    cfg = PIPER_MODEL.with_name(PIPER_MODEL.name + ".json")
    if not cfg.exists():
        return None
    return json.loads(cfg.read_text())["language"]["code"]


def mac_pt_pt_voice() -> str | None:
    """Best installed macOS voice named Joana whose locale is exactly pt_PT."""
    try:
        listing = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, check=True).stdout
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None
    found = []
    for line in listing.splitlines():
        m = re.match(r"^(.+?)\s{2,}(\w\w_\w\w)\s+#", line)
        if m and m.group(2) == "pt_PT" and m.group(1).startswith("Joana"):
            found.append(m.group(1).strip())
    # Names may be localized ("Joana (Enhanced)", "Joana (mejorada)"): any variant beats the
    # plain compact voice, and Premium/Prémium beats Enhanced.
    rank = lambda n: (2 if re.search(r"pr[eé]mium", n.lower()) else 1 if "(" in n else 0)  # noqa: E731
    return max(found, key=rank) if found else None


def online_locales() -> dict[str, str]:
    """{edge-tts voice: its locale}, from Microsoft's own voice list. Raises if offline."""
    import edge_tts

    voices = asyncio.run(edge_tts.list_voices())
    return {v["ShortName"]: v["Locale"] for v in voices}


def verify_online() -> dict[str, str]:
    """{voice: how it was verified} for the online voices. Raises VoiceNotEuropean if one isn't pt-PT."""
    locales = online_locales()
    report = {}
    for v in VOICES.values():
        if v.online is None:
            continue
        loc = locales.get(v.online)
        if loc != "pt-PT":
            raise VoiceNotEuropean(f"Online voice {v.online} has locale {loc!r}, not 'pt-PT'")
        report[v.name] = f"edge-tts voice list: {v.online} locale == pt-PT"
    return report


def verify() -> dict[str, str]:
    """{voice: how it was verified}. Raises VoiceNotEuropean for any voice that isn't pt_PT."""
    report = {}
    lang = piper_language()
    if lang != "pt_PT":
        raise VoiceNotEuropean(f"Piper voice language is {lang!r}, not 'pt_PT' (run: python main.py setup)")
    report["tugao"] = "Piper model config: language.code == pt_PT"
    mac = mac_pt_pt_voice()
    if not mac:
        raise VoiceNotEuropean("No macOS voice 'Joana' with locale pt_PT is installed")
    report["joana"] = report["joana-mac"] = f"macOS voice '{mac}': locale pt_PT"
    return report


async def _edge_save(text: str, voice: str, rate: str, path: Path) -> None:
    import edge_tts

    comm = edge_tts.Communicate(text, voice, rate=rate, max_retries=2, retry_delay=0.5)
    await asyncio.wait_for(comm.save(str(path)), ONLINE_TIMEOUT)


def clip_path(text: str, voice: str, slowness: float) -> Path:
    v = VOICES[voice]
    rate = f"{round((v.rate_factor / slowness - 1) * 100):+d}%"
    key = hashlib.sha256(f"{v.online}|{rate}|{text}".encode()).hexdigest()[:24]
    return ONLINE_CACHE / f"{key}.mp3"


def online_clip(text: str, voice: str, slowness: float) -> Path:
    """The cached online audio for this line, synthesized first if needed (raises on failure)."""
    v = VOICES[voice]
    mp3 = clip_path(text, voice, slowness)
    if not mp3.exists():
        ONLINE_CACHE.mkdir(parents=True, exist_ok=True)
        partial = mp3.with_suffix(".part")
        rate = f"{round((v.rate_factor / slowness - 1) * 100):+d}%"
        try:
            asyncio.run(_edge_save(text, v.online, rate, partial))
            partial.rename(mp3)
        finally:
            partial.unlink(missing_ok=True)
    return mp3


def prerender(lines: list[tuple[str, str, float]], attempts: int = 8, pause: float = 4.0) -> tuple[int, list]:
    """Synthesizes every (text, voice, slowness) ahead of time, patiently retrying the online
    service, so scenes never fall back to a local voice. Returns (ready, failed lines)."""
    import time

    import eleven

    def render(text, voice, slowness):
        if eleven.configured(voice):  # the voice the scene will actually use
            eleven.clip(text, voice, slowness, VOICES[voice].rate_factor)
            return "ElevenLabs"
        online_clip(text, voice, slowness)
        return VOICES[voice].online[6:-6]

    def ready(text, voice, slowness):
        if eleven.configured(voice):
            cfg, v = eleven.load_config(), eleven.configured(voice)
            return eleven.clip_path(text, v["id"], cfg.get("model", eleven.DEFAULT_MODEL),
                                    eleven.speed_for(slowness, VOICES[voice].rate_factor)).exists()
        return clip_path(text, voice, slowness).exists()

    todo = [ln for ln in dict.fromkeys(lines) if VOICES[ln[1]].online or eleven.configured(ln[1])]
    failed = []
    for i, (text, voice, slowness) in enumerate(todo, 1):
        if ready(text, voice, slowness):
            continue
        for attempt in range(attempts):
            try:
                who = render(text, voice, slowness)
                print(f"   [{i}/{len(todo)}] {who}: {text[:60]}", flush=True)
                break
            except Exception:
                time.sleep(pause * (attempt + 1))
        else:
            failed.append((text, voice, slowness))
            print(f"   [{i}/{len(todo)}] falhou: {text[:60]}", flush=True)
    return len(todo) - len(failed), failed


class Speaker:
    """Speaks text. `slowness` > 1 is slower (T-05: slow at first, natural speed as the level rises)."""

    def __init__(self, mute: bool = False, online: bool = True):
        self.mute = mute
        self.mac_voice = None if mute else mac_pt_pt_voice()
        self.online = False
        self.online_failures = 0
        self.eleven = False
        self.eleven_failures = 0
        if mute:
            return
        verify()  # the local fallbacks must always be pt_PT
        if online:
            import eleven

            self.eleven = bool(eleven.key() and eleven.load_config()["voices"])
            try:
                verify_online()
                self.online = True
            except VoiceNotEuropean:
                raise
            except Exception:  # no internet, or the service changed
                print("   (vozes online indisponíveis: uso as vozes locais)")

    def say(self, text: str, voice: str = "joana", slowness: float = 1.0) -> None:
        if self.mute or not text.strip():
            return
        subprocess.run(["afplay", str(self.render(text, voice, slowness))], check=True)

    def render(self, text: str, voice: str = "joana", slowness: float = 1.0) -> Path:
        """An audio file of this line (mp3 or wav, playable in a browser), from the best voice
        that works right now: ElevenLabs, then Microsoft, then the local voice."""
        v = VOICES[voice]
        if self.eleven:
            import eleven

            if eleven.configured(voice):
                try:
                    path = eleven.clip(text, voice, slowness, v.rate_factor)
                    self.eleven_failures = 0
                    return path
                except Exception as e:
                    self.eleven_failures += 1
                    if eleven.disabled or self.eleven_failures >= 3:
                        self.eleven = False
                        print(f"   (ElevenLabs falhou: {str(e)[:120]}; passo para as outras vozes)")
        if self.online and v.online:
            try:
                path = online_clip(text, v.name, slowness)
                self.online_failures = 0
                return path
            except Exception:
                # The service drops requests in bursts: this line goes local; after 3 failures
                # in a row, stop waiting on it for the rest of the session.
                self.online_failures += 1
                if self.online_failures >= 3:
                    self.online = False
                    print("   (vozes online falharam: passo para as vozes locais)")
        return self._local(text, v, slowness)

    def _local(self, text: str, v: Voice, slowness: float) -> Path:
        """Local voices, rendered to a cached 16-bit WAV (which every browser can play)."""
        engine = self.mac_voice if v.backend == "say" else PIPER_MODEL.name
        h = hashlib.sha256(f"local|{engine}|{v.name}|{slowness}|{text}".encode()).hexdigest()[:24]
        wav = ONLINE_CACHE / f"local-{h}.wav"
        if wav.exists():
            return wav
        ONLINE_CACHE.mkdir(parents=True, exist_ok=True)
        partial = wav.with_suffix(".part.wav")
        try:
            if v.backend == "piper":
                subprocess.run(
                    [str(Path(sys.executable).with_name("piper")), "-m", str(PIPER_MODEL),
                     "--length-scale", f"{slowness / v.rate_factor:.2f}", "-f", str(partial)],
                    input=text, text=True, check=True, capture_output=True)
            else:
                rate = int(SAY_NATURAL_RATE * v.rate_factor / slowness)
                subprocess.run(["say", "-v", self.mac_voice, "-r", str(rate), "--file-format=WAVE",
                                "--data-format=LEI16@22050", "-o", str(partial), text], check=True)
            partial.rename(wav)
        finally:
            partial.unlink(missing_ok=True)
        return wav
