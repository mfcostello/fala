"""Proof for P-01, P-03, T-05: pt-PT voices are verified, speech is synthesized and recognized.

Playbook rules: P-01, P-03, T-05
Needs the downloaded voice and Whisper model (python main.py setup); skipped otherwise.
"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import tts

SENTENCE = "Hoje estou a aprender português com a minha namorada."


@unittest.skipUnless(tts.PIPER_MODEL.exists(), "voice not downloaded: run python main.py setup")
class Speech(unittest.TestCase):
    def test_p03_every_voice_is_pt_pt(self):
        report = tts.verify()
        self.assertEqual(set(report), set(tts.VOICES))
        self.assertEqual(tts.piper_language(), "pt_PT")

    def test_p03_brazilian_voice_is_refused(self):
        original = tts.piper_language
        tts.piper_language = lambda: "pt_BR"
        try:
            with self.assertRaises(tts.VoiceNotEuropean):
                tts.verify()
        finally:
            tts.piper_language = original

    def _synth(self, path, length_scale):
        subprocess.run([str(Path(sys.executable).with_name("piper")), "-m", str(tts.PIPER_MODEL),
                        "--length-scale", str(length_scale), "-f", path,
                        # no random phoneme-width noise: the two takes differ only in speed
                        "--noise-w-scale", "0"],
                       input=SENTENCE, text=True, check=True, capture_output=True)

    def test_t05_slow_speech_is_slower(self):
        import wave

        with tempfile.TemporaryDirectory() as d:
            slow, natural = os.path.join(d, "s.wav"), os.path.join(d, "n.wav")
            self._synth(slow, 1.45)
            self._synth(natural, 1.0)
            dur = lambda p: (lambda w: w.getnframes() / w.getframerate())(wave.open(p))  # noqa: E731
            self.assertGreater(dur(slow), dur(natural) * 1.2)

    @unittest.skipIf(os.environ.get("SKIP_WHISPER"), "SKIP_WHISPER set")
    def test_p01_whisper_understands_pt_pt_speech(self):
        from stt import Listener, load_wav, similarity

        with tempfile.TemporaryDirectory() as d:
            wav = os.path.join(d, "x.wav")
            self._synth(wav, 1.0)
            heard = Listener("small").transcribe(load_wav(wav))
        self.assertGreater(similarity(heard, SENTENCE), 0.85, heard)


if __name__ == "__main__":
    unittest.main()


def _online() -> bool:
    try:
        tts.online_locales()
        return True
    except Exception:
        return False


@unittest.skipUnless(_online(), "no internet: online voices not checked")
class OnlineVoices(unittest.TestCase):
    """P-03: the online neural voices are verified pt-PT from Microsoft's own list."""

    def test_p03_online_voices_are_pt_pt(self):
        self.assertEqual(set(tts.verify_online()), {n for n, v in tts.VOICES.items() if v.online})

    def test_p03_brazilian_online_voice_is_refused(self):
        original = tts.online_locales
        tts.online_locales = lambda: {v.online: "pt-BR" for v in tts.VOICES.values() if v.online}
        try:
            with self.assertRaises(tts.VoiceNotEuropean):
                tts.verify_online()
        finally:
            tts.online_locales = original

    def test_t05_slow_online_speech_is_slower(self):
        import edge_tts

        from edge_tts.exceptions import NoAudioReceived

        def size(rate):
            async def run():
                comm = edge_tts.Communicate(SENTENCE, "pt-PT-RaquelNeural", rate=rate,
                                            max_retries=4, retry_delay=1.0)
                n = 0
                async for chunk in comm.stream():
                    if chunk["type"] == "audio":
                        n += len(chunk["data"])
                return n
            return tts.asyncio.run(run())

        try:
            slow, natural = size("-31%"), size("+0%")
        except NoAudioReceived:
            self.skipTest("Microsoft's voice service is dropping requests right now")
        self.assertGreater(slow, natural * 1.2)  # same bitrate, so bytes track duration
