"""Proof for P-03 with ElevenLabs: only voices the library marks European Portuguese are accepted.

Playbook rules: P-03, T-05
"""

import unittest

import eleven


class ElevenVoices(unittest.TestCase):
    def test_p03_european_metadata_is_accepted(self):
        v = {"language": "pt", "accent": "brazilian",
             "verified_languages": [{"language": "pt", "locale": "pt-PT", "accent": "standard"}]}
        self.assertIn("pt-PT", eleven.european_evidence(v))
        self.assertTrue(eleven.european_evidence({"language": "pt", "accent": "European Portuguese"}))
        self.assertTrue(eleven.european_evidence({"language": "pt", "accent": "lisbon"}))

    def test_p03_brazilian_or_unlabelled_voice_is_refused(self):
        self.assertIsNone(eleven.european_evidence({"language": "pt", "accent": "brazilian"}))
        self.assertIsNone(eleven.european_evidence(
            {"language": "pt", "verified_languages": [{"language": "pt", "locale": "pt-BR", "accent": "carioca"}]}))
        self.assertIsNone(eleven.european_evidence({"language": "pt"}))
        # Seen in the real library: English/Polish/Russian-accented voices filed as pt-BR.
        self.assertIsNone(eleven.european_evidence(
            {"language": "pt", "verified_languages": [{"language": "pt", "locale": "pt-BR", "accent": "pt-european"}]}))
        self.assertIsNone(eleven.european_evidence({"language": "es", "accent": "european"}))

    def test_t05_speed_is_slower_for_beginners_within_limits(self):
        self.assertEqual(eleven.speed_for(1.0), 1.0)
        self.assertLess(eleven.speed_for(1.3), 1.0)
        self.assertEqual(eleven.speed_for(1.5), 0.7)   # clamped to ElevenLabs' minimum
        self.assertEqual(eleven.speed_for(0.5), 1.2)   # and maximum


if __name__ == "__main__":
    unittest.main()


class ElevenRefusal(unittest.TestCase):
    """A refused account (e.g. free plan + library voice) switches ElevenLabs off at once."""

    def test_refusal_disables_for_the_run(self):
        import io
        import os
        import urllib.error
        from unittest import mock

        err = urllib.error.HTTPError("u", 402, "Payment Required", {}, io.BytesIO(
            b'{"detail":{"message":"Free users cannot use library voices via the API."}}'))
        with mock.patch.dict(os.environ, {"ELEVENLABS_API_KEY": "x"}), \
             mock.patch("urllib.request.urlopen", side_effect=err), \
             mock.patch.object(eleven, "load_config", return_value={"voices": {"joana": {"id": "v"}}}):
            self.assertTrue(eleven.configured("joana"))
            with self.assertRaises(eleven.ElevenError):
                eleven._call("POST", "/v1/text-to-speech/v", body={"text": "Olá"})
            self.assertIn("Free users", eleven.disabled)
            self.assertIsNone(eleven.configured("joana"))
        eleven.disabled = None
