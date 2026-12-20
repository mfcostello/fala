"""Speech-to-text: push-to-talk recording + faster-whisper (local, free), and answer checking.

Playbook rules: P-01, M-03, T-06

Whisper has a single "pt" language code for every variety, so an initial prompt in European
Portuguese nudges it toward pt-PT spelling and words.
"""

import difflib
import re
import unicodedata

import numpy as np

SAMPLE_RATE = 16000
INITIAL_PROMPT = "Olá! Estou a aprender português de Portugal. Apanhei o autocarro e o comboio."


class Listener:
    def __init__(self, model_size: str = "small"):
        self.model_size = model_size
        self._model = None

    @property
    def model(self):
        if self._model is None:
            from faster_whisper import WhisperModel

            self._model = WhisperModel(self.model_size, device="cpu", compute_type="int8")
        return self._model

    def record(self) -> np.ndarray:
        """Records from the mic until Enter is pressed (the caller already asked to start)."""
        import sounddevice as sd

        chunks: list[np.ndarray] = []
        with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32",
                            callback=lambda data, *_: chunks.append(data.copy())):
            input("A gravar… Enter para parar.")
        return np.concatenate(chunks).flatten() if chunks else np.zeros(0, dtype=np.float32)

    def transcribe(self, audio: np.ndarray) -> str:
        if audio.size < SAMPLE_RATE * 0.3:
            return ""
        segments, _ = self.model.transcribe(audio, language="pt", vad_filter=True,
                                            initial_prompt=INITIAL_PROMPT)
        return " ".join(s.text.strip() for s in segments).strip()


def load_wav(path: str) -> np.ndarray:
    """A 16-bit mono WAV file as 16 kHz float32, the same input the mic produces."""
    import wave

    with wave.open(path) as w:
        rate, frames = w.getframerate(), w.readframes(w.getnframes())
    audio = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768
    n = int(len(audio) * SAMPLE_RATE / rate)
    return np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio).astype(np.float32)


def normalize(text: str) -> str:
    """Lowercase, no accents, no punctuation: Whisper's accents and commas don't count."""
    text = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    return " ".join(re.sub(r"[^\w\s-]", " ", text).split())


def similarity(said: str, target: str) -> float:
    return difflib.SequenceMatcher(None, normalize(said), normalize(target)).ratio()


def contains_any(answer: str, keywords: list[str]) -> bool:
    words = f" {normalize(answer)} "
    return any(f" {normalize(k)} " in words for k in keywords)
