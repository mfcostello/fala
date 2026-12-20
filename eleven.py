"""ElevenLabs voices: the most human-sounding option, optional, needs an API key.

Playbook rules: P-03, T-05, T-06

ElevenLabs has no pt-PT "locale" on its own voices: Portuguese voices from Brazil and Portugal
share one language code ("pt"). So a voice is only accepted if the Voice Library's own metadata
says it's European Portuguese (a pt-PT locale, or a Portugal / European / Lisbon / Porto accent),
and you confirm it by ear from its preview.

Setup:
    export ELEVENLABS_API_KEY=...            (in ~/.zshrc; never paste it into a chat)
    python main.py elevenlabs                list European Portuguese voices + download previews
    python main.py elevenlabs joana=ID tugao=ID joana-mac=ID     use them (any subset)

Config lives in voices/elevenlabs.json. Each line is cached in voices/cache/, so scenes cost
credits once. When ElevenLabs fails (no credits, no internet), the Microsoft voice, then the
local voice, says the line instead.
"""

import hashlib
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.elevenlabs.io"
CONFIG = Path(__file__).with_name("voices") / "elevenlabs.json"
CACHE = Path(__file__).with_name("voices") / "cache"
DEFAULT_MODEL = "eleven_multilingual_v2"
TIMEOUT = 15.0
EUROPEAN_HINTS = ("pt-pt", "portugal", "european", "europe", "lisbon", "lisboa", "porto", "portugues")


class ElevenError(Exception):
    pass


# Set when ElevenLabs refuses the account itself (bad key, missing permission, plan or credits):
# retrying won't help, so for the rest of the run every line goes to the next voice at once.
disabled: str | None = None


def key() -> str | None:
    return os.environ.get("ELEVENLABS_API_KEY") or None


def _call(method: str, path: str, query: dict | None = None, body: dict | None = None) -> bytes:
    if not key():
        raise ElevenError("ELEVENLABS_API_KEY não está definida.")
    url = API + path + ("?" + urllib.parse.urlencode(query) if query else "")
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"xi-api-key": key(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        global disabled
        detail = e.read().decode(errors="replace")
        try:
            message = json.loads(detail)["detail"]["message"]
        except (ValueError, KeyError, TypeError):
            message = detail[:300]
        if e.code in (401, 402, 403):
            disabled = message
        raise ElevenError(f"ElevenLabs {e.code}: {message}") from e
    except (urllib.error.URLError, TimeoutError) as e:
        raise ElevenError(f"ElevenLabs: sem ligação ({e})") from e


def european_evidence(v: dict) -> str | None:
    """Why the library says this voice is European Portuguese, or None if it doesn't."""
    for lang in v.get("verified_languages") or []:
        loc = (lang.get("locale") or "").lower()
        acc = (lang.get("accent") or "").lower()
        # A locale, when given, decides: "pt-BR" with an accent tag like "pt-european" is a
        # foreign-accented voice filed under Brazil, not European Portuguese.
        if lang.get("language") == "pt" and (loc == "pt-pt" or (not loc and any(h in acc for h in EUROPEAN_HINTS))):
            return f"verified language pt, locale {lang.get('locale')!r}, accent {lang.get('accent')!r}"
    acc = (v.get("accent") or "").lower()
    if (v.get("language") or "").lower().startswith("pt") and any(h in acc for h in EUROPEAN_HINTS):
        return f"language {v.get('language')!r}, accent {v.get('accent')!r}"
    return None


def find_european(limit: int = 100) -> list[dict]:
    """Shared Voice Library voices in Portuguese whose metadata says European Portuguese."""
    found = {}
    for query in ({"language": "pt"}, {"language": "pt", "search": "portugal"},
                  {"language": "pt", "search": "european"}):
        data = json.loads(_call("GET", "/v1/shared-voices", {**query, "page_size": limit}))
        for v in data.get("voices", []):
            why = european_evidence(v)
            if why:
                found[v["voice_id"]] = {**v, "evidence": why}
    return list(found.values())


def preview_url(v: dict) -> str | None:
    for lang in v.get("verified_languages") or []:
        if lang.get("language") == "pt" and lang.get("preview_url"):
            return lang["preview_url"]
    return v.get("preview_url")


def add_to_account(v: dict) -> str:
    """Library voices are added to your account before use. Returns the voice id to use."""
    data = json.loads(_call("POST", f"/v1/voices/add/{v['public_owner_id']}/{v['voice_id']}",
                            body={"new_name": f"pt-PT {v.get('name', v['voice_id'])}"}))
    return data.get("voice_id", v["voice_id"])


def load_config() -> dict:
    return json.loads(CONFIG.read_text()) if CONFIG.exists() else {"model": DEFAULT_MODEL, "voices": {}}


def save_config(cfg: dict) -> None:
    CONFIG.parent.mkdir(exist_ok=True)
    CONFIG.write_text(json.dumps(cfg, indent=2, ensure_ascii=False))


def configured(voice: str) -> dict | None:
    """The ElevenLabs voice set for one of our character voices, if a key and config exist."""
    if not key() or disabled:
        return None
    return load_config()["voices"].get(voice)


def speed_for(slowness: float, rate_factor: float = 1.0) -> float:
    # ElevenLabs accepts roughly 0.7-1.2; slower than that is clamped.
    return max(0.7, min(1.2, round(rate_factor / slowness, 2)))


def clip_path(text: str, voice_id: str, model: str, speed: float) -> Path:
    h = hashlib.sha256(f"eleven|{voice_id}|{model}|{speed}|{text}".encode()).hexdigest()[:24]
    return CACHE / f"el-{h}.mp3"


def clip(text: str, voice: str, slowness: float, rate_factor: float = 1.0) -> Path:
    """Cached ElevenLabs audio for this line (synthesized first if needed). Raises ElevenError."""
    cfg, v = load_config(), configured(voice)
    if not v:
        raise ElevenError(f"Sem voz ElevenLabs para {voice!r}.")
    model, speed = cfg.get("model", DEFAULT_MODEL), speed_for(slowness, rate_factor)
    path = clip_path(text, v["id"], model, speed)
    if not path.exists():
        body = {"text": text, "model_id": model, "voice_settings": {"speed": speed}}
        if model != "eleven_multilingual_v2":   # that model ignores/rejects language_code
            body["language_code"] = "pt"
        audio = _call("POST", f"/v1/text-to-speech/{v['id']}", {"output_format": "mp3_44100_128"}, body)
        if len(audio) < 1000:
            raise ElevenError("ElevenLabs devolveu áudio vazio.")
        CACHE.mkdir(parents=True, exist_ok=True)
        path.write_bytes(audio)
    return path
