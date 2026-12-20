"""Proof for mobile mode: one-time pairing, the certificates, the guard and the host check.

Playbook rules: UI-14, UI-01
Everything runs on 127.0.0.1 with throwaway certificates in a temp folder: nothing is opened to the network.
"""

import json
import ssl
import subprocess
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import memory
import mobile
import webapp
from test_webapp import ScriptedTutor


class Pairing(unittest.TestCase):
    def test_a_code_works_once(self):
        p = mobile.Pairing()
        token = p.current()["token"]
        sid = p.redeem(token)
        self.assertTrue(sid and p.valid(sid))
        self.assertIsNone(p.redeem(token))            # used up
        self.assertNotEqual(p.current()["token"], token)

    def test_the_six_digits_work_too(self):
        p = mobile.Pairing()
        self.assertTrue(p.redeem(p.current()["digits"]))

    def test_too_many_wrong_tries_change_the_code(self):
        p = mobile.Pairing()
        digits = p.current()["digits"]
        for _ in range(mobile.MAX_TRIES):
            self.assertIsNone(p.redeem("000000" if digits != "000000" else "111111"))
        self.assertIsNone(p.redeem(digits))           # the old code is gone

    def test_unknown_sessions_are_refused(self):
        p = mobile.Pairing()
        self.assertFalse(p.valid(None))
        self.assertFalse(p.valid("made-up"))


class Certificates(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.patches = [mock.patch.object(mobile, n, self.dir / getattr(mobile, n).name)
                        for n in ("CA_KEY", "CA_CERT", "SERVER_KEY", "SERVER_CERT")]
        self.patches.append(mock.patch.object(mobile, "CERTS", self.dir))
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def text(self, path):
        return subprocess.run(["openssl", "x509", "-in", str(path), "-noout", "-text"],
                              capture_output=True, text=True, check=True).stdout

    def test_the_ca_only_vouches_for_the_home_network(self):
        mobile.ensure_ca()
        text = self.text(mobile.CA_CERT)
        self.assertIn("Name Constraints: critical", text)
        for allowed in ("DNS:.local", "IP:192.168.0.0/255.255.0.0", "IP:10.0.0.0/255.0.0.0"):
            self.assertIn(allowed, text)
        self.assertEqual(mobile.CA_KEY.stat().st_mode & 0o777, 0o600)

    def test_the_server_certificate_is_signed_and_fits_ios(self):
        mobile.ensure_server_cert(["test-mac.local"], ["192.168.1.50"])
        text = self.text(mobile.SERVER_CERT)
        self.assertIn("DNS:test-mac.local", text)
        self.assertIn("IP Address:192.168.1.50", text)
        self.assertIn("TLS Web Server Authentication", text)
        ok = subprocess.run(["openssl", "verify", "-CAfile", str(mobile.CA_CERT), str(mobile.SERVER_CERT)],
                            capture_output=True, text=True)
        self.assertIn("OK", ok.stdout, ok.stderr)
        self.assertLessEqual(mobile.SERVER_DAYS, 825)   # iOS limit

    def test_a_new_ip_gets_a_new_certificate_from_the_same_ca(self):
        mobile.ensure_server_cert(["test-mac.local"], ["192.168.1.50"])
        ca = mobile.CA_CERT.read_bytes()
        mobile.ensure_server_cert(["test-mac.local"], ["192.168.1.77"])
        self.assertIn("IP Address:192.168.1.77", self.text(mobile.SERVER_CERT))
        self.assertEqual(mobile.CA_CERT.read_bytes(), ca)   # the phone doesn't reinstall anything

    def test_https_end_to_end(self):
        """A real TLS connection that trusts only the FALA! CA reaches the guarded phone server."""
        ctx = mobile.ssl_context(["localhost"], ["127.0.0.1"])
        pairing = mobile.Pairing()
        tutor = webapp.Tutor(online_voices=False, make=ScriptedTutor)
        server = webapp.TLSServer(("127.0.0.1", 0), webapp.make_handler(
            tutor, pairing=pairing, allowed_hosts=frozenset({"localhost"})))
        server.ssl_context = ctx
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            client = ssl.create_default_context(cafile=str(mobile.CA_CERT))
            with urllib.request.urlopen(f"https://localhost:{server.server_address[1]}/", context=client) as r:
                self.assertIn(b"FALA! no telem", r.read())   # not paired yet: the code page
        finally:
            server.shutdown()
            server.server_close()


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Guard(unittest.TestCase):
    """The phone's server logic over plain http on 127.0.0.1 (TLS is tested above)."""

    @classmethod
    def setUpClass(cls):
        cls.db = tempfile.mkstemp(suffix=".db")[1]
        cls.patch = mock.patch.object(webapp.Tutor, "mem", staticmethod(lambda: memory.Memory(cls.db)))
        cls.patch.start()
        cls.tutor = webapp.Tutor(online_voices=False, make=ScriptedTutor)
        cls.tutor.speaker.eleven = False
        cls.pairing = mobile.Pairing()
        cls.phone = ThreadingHTTPServer(("127.0.0.1", 0), webapp.make_handler(
            cls.tutor, pairing=cls.pairing, allowed_hosts=frozenset({"127.0.0.1"})))
        cls.mac = ThreadingHTTPServer(("127.0.0.1", 0), webapp.make_handler(
            cls.tutor, mobile_info=lambda: {"active": True, "digits": cls.pairing.current()["digits"]}))
        for s in (cls.phone, cls.mac):
            threading.Thread(target=s.serve_forever, daemon=True).start()
        cls.phone_url = f"http://127.0.0.1:{cls.phone.server_address[1]}"
        cls.mac_url = f"http://127.0.0.1:{cls.mac.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        for s in (cls.phone, cls.mac):
            s.shutdown()
            s.server_close()
        cls.patch.stop()

    def open(self, url, cookie=None, host=None, data=None):
        req = urllib.request.Request(url, data=data)
        if cookie:
            req.add_header("Cookie", cookie)
        if host:
            req.add_header("Host", host)
        opener = urllib.request.build_opener(_NoRedirect)
        try:
            with opener.open(req) as r:
                return r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, dict(e.headers), e.read()

    def pair(self):
        status, headers, _ = self.open(f"{self.phone_url}/entrar?c={self.pairing.current()['token']}")
        self.assertEqual(status, 303)
        cookie = headers["Set-Cookie"]
        for flag in ("HttpOnly", "Secure", "SameSite=Lax"):
            self.assertIn(flag, cookie)
        return cookie.split(";")[0]

    def test_without_pairing_nothing_but_the_code_page(self):
        self.assertEqual(self.open(f"{self.phone_url}/api/home")[0], 401)
        status, _, body = self.open(f"{self.phone_url}/")
        self.assertEqual(status, 200)
        self.assertIn(b"6 n\xc3\xbameros", body)
        self.assertEqual(self.open(f"{self.phone_url}/app.js")[0], 200)  # the code page, not the app
        self.assertNotIn(b"holdToTalk", self.open(f"{self.phone_url}/app.js")[2])

    def test_pairing_opens_the_app_and_the_code_is_used_up(self):
        token = self.pairing.current()["token"]
        cookie = self.pair()
        status, _, body = self.open(f"{self.phone_url}/api/home", cookie=cookie)
        self.assertEqual(status, 200)
        self.assertIn("level", json.loads(body))
        self.assertEqual(self.open(f"{self.phone_url}/entrar?c={token}")[0], 403)

    def test_typing_the_six_digits(self):
        status, headers, _ = self.open(f"{self.phone_url}/entrar",
                                       data=f"c={self.pairing.current()['digits']}".encode())
        self.assertEqual(status, 303)
        self.assertIn("fala_movil=", headers["Set-Cookie"])

    def test_the_phone_never_sees_the_pairing_codes(self):
        cookie = self.pair()
        _, _, body = self.open(f"{self.phone_url}/api/mobile", cookie=cookie)
        self.assertEqual(json.loads(body), {"active": False})
        _, _, body = self.open(f"{self.mac_url}/api/mobile")
        self.assertTrue(json.loads(body)["active"])          # the Mac's own page does

    def test_requests_for_other_hosts_are_refused(self):
        """DNS rebinding: a web page that points its own name at this Mac gets nothing."""
        self.assertEqual(self.open(f"{self.mac_url}/api/home", host="evil.example")[0], 421)
        self.assertEqual(self.open(f"{self.mac_url}/api/mobile", host="evil.example:8765")[0], 421)
        self.assertEqual(self.open(f"{self.mac_url}/api/home", host="localhost")[0], 200)
        self.assertEqual(self.open(f"{self.phone_url}/entrar?c=x", host="evil.example")[0], 421)


if __name__ == "__main__":
    unittest.main()
