"""Mobile mode: FALA! on your iPhone over the home Wi-Fi, only when you ask for it.

Playbook rules: UI-14, UI-01

    python main.py web --movil      the Mac page as always, plus https://<mac>.local:8766 for the phone

Three pieces:
- Certificates. The iPhone only lets a page use the mic over https, so FALA! makes its own small
  certificate authority (CA) once. You install it on the phone and trust it once (README has the steps).
  The CA is limited by name constraints to .local names and private home-network addresses, so it
  can't vouch for any real website even if its key leaked. Its key stays in certs/ (mode 600) on this Mac.
- Pairing. The phone gets in with a one-time code: scan the QR on the Mac (or type the 6 digits).
  Each code works once; 5 wrong tries and it changes. The phone then holds a session cookie that
  lasts while mobile mode runs; stopping the server ends every session.
- QR. The Mac page shows the QR codes (the CA download and the pairing link).
"""

from __future__ import annotations

import hmac
import ipaddress
import secrets
import socket
import ssl
import subprocess
import tempfile
import threading
import time
from pathlib import Path

CERTS = Path(__file__).with_name("certs")
CA_KEY, CA_CERT = CERTS / "fala-ca.key", CERTS / "fala-ca.crt"
SERVER_KEY, SERVER_CERT = CERTS / "server.key", CERTS / "server.crt"
SERVER_DAYS = 397            # iOS refuses server certificates valid for more than 825 days
CA_DAYS = 3650
COOKIE = "fala_movil"
MAX_TRIES = 5

CA_CONFIG = """[req]
distinguished_name = dn
prompt = no
x509_extensions = v3_ca
[dn]
CN = FALA local CA
O = FALA
[v3_ca]
basicConstraints = critical, CA:TRUE, pathlen:0
keyUsage = critical, keyCertSign, cRLSign
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always
nameConstraints = critical, permitted;DNS:.local, permitted;DNS:localhost, permitted;IP:192.168.0.0/255.255.0.0, permitted;IP:10.0.0.0/255.0.0.0, permitted;IP:172.16.0.0/255.240.0.0, permitted;IP:127.0.0.0/255.0.0.0
"""


# --------------------------------------------------------------------------- where the Mac is
def mac_hostname() -> str:
    """The Mac's Bonjour name (e.g. MacBook-Air.local): the iPhone finds it even if the IP changes."""
    try:
        name = subprocess.run(["scutil", "--get", "LocalHostName"], capture_output=True, text=True,
                              check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        name = socket.gethostname().split(".")[0]
    return f"{name}.local"


def lan_ip() -> str | None:
    """The Mac's address on the home network (no packet is sent: UDP connect only picks a route)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.168.0.1", 9))
        ip = s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()
    return ip if ipaddress.ip_address(ip).is_private and not ip.startswith("127.") else None


# --------------------------------------------------------------------------- certificates
def _openssl(*args: str) -> None:
    subprocess.run(["openssl", *args], check=True, capture_output=True)


def ensure_ca() -> Path:
    """Makes the FALA! CA once. Returns the certificate the phone has to install."""
    CERTS.mkdir(mode=0o700, exist_ok=True)
    if not (CA_KEY.exists() and CA_CERT.exists()):
        with tempfile.NamedTemporaryFile("w", suffix=".cnf", delete=False) as f:
            f.write(CA_CONFIG)
        try:
            _openssl("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", str(CA_KEY),
                     "-out", str(CA_CERT), "-days", str(CA_DAYS), "-sha256", "-config", f.name)
        finally:
            Path(f.name).unlink()
        CA_KEY.chmod(0o600)
    return CA_CERT


def _cert_text(path: Path) -> str:
    return subprocess.run(["openssl", "x509", "-in", str(path), "-noout", "-text"],
                          capture_output=True, text=True, check=True).stdout


def _server_cert_ok(names: list[str], ips: list[str]) -> bool:
    if not (SERVER_KEY.exists() and SERVER_CERT.exists()):
        return False
    # still valid for at least a week, and covers today's name and address
    if subprocess.run(["openssl", "x509", "-in", str(SERVER_CERT), "-noout", "-checkend", str(7 * 86400)],
                      capture_output=True).returncode != 0:
        return False
    text = _cert_text(SERVER_CERT)
    return all(f"DNS:{n}" in text for n in names) and all(f"IP Address:{i}" in text for i in ips)


def ensure_server_cert(names: list[str], ips: list[str]) -> tuple[Path, Path]:
    """A server certificate signed by the FALA! CA for the Mac's .local name and IP (remade when they change)."""
    ensure_ca()
    if _server_cert_ok(names, ips):
        return SERVER_CERT, SERVER_KEY
    san = ",".join([f"DNS:{n}" for n in names] + [f"IP:{i}" for i in ips])
    with tempfile.TemporaryDirectory() as d:
        csr, ext = Path(d) / "server.csr", Path(d) / "ext.cnf"
        ext.write_text(f"basicConstraints = critical, CA:FALSE\nkeyUsage = critical, digitalSignature, keyEncipherment\n"
                       f"extendedKeyUsage = serverAuth\nsubjectAltName = {san}\n"
                       "subjectKeyIdentifier = hash\nauthorityKeyIdentifier = keyid,issuer\n")
        _openssl("req", "-new", "-newkey", "rsa:2048", "-nodes", "-keyout", str(SERVER_KEY),
                 "-out", str(csr), "-subj", f"/CN={names[0]}/O=FALA")
        _openssl("x509", "-req", "-in", str(csr), "-CA", str(CA_CERT), "-CAkey", str(CA_KEY),
                 "-CAcreateserial", "-out", str(SERVER_CERT), "-days", str(SERVER_DAYS), "-sha256",
                 "-extfile", str(ext))
    SERVER_KEY.chmod(0o600)
    return SERVER_CERT, SERVER_KEY


def ssl_context(names: list[str], ips: list[str]) -> ssl.SSLContext:
    cert, key = ensure_server_cert(names, ips)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(cert, key)
    return ctx


# --------------------------------------------------------------------------- pairing
class Pairing:
    """One-time codes for the phone, and the sessions they open. Lives only while mobile mode runs."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.sessions: dict[str, float] = {}
        self._new_code()

    def _new_code(self) -> None:
        self.token = secrets.token_urlsafe(24)               # in the QR link
        self.digits = f"{secrets.randbelow(10**6):06d}"      # to type, if the camera won't scan
        self.tries = 0

    def current(self) -> dict:
        with self._lock:
            return {"token": self.token, "digits": self.digits}

    def redeem(self, code: str) -> str | None:
        """A session id if `code` is the current token or 6 digits; the code is then used up."""
        with self._lock:
            ok = hmac.compare_digest(code.encode(), self.token.encode()) or \
                hmac.compare_digest(code.encode(), self.digits.encode())
            if not ok:
                self.tries += 1
                if self.tries >= MAX_TRIES:   # too many guesses: the code changes
                    self._new_code()
                return None
            self._new_code()
            sid = secrets.token_urlsafe(32)
            self.sessions[sid] = time.time()
            return sid

    def valid(self, sid: str | None) -> bool:
        with self._lock:
            return bool(sid) and any(hmac.compare_digest(sid.encode(), s.encode()) for s in self.sessions)


# --------------------------------------------------------------------------- QR
def qr_svg(text: str) -> str:
    import qrcode
    import qrcode.image.svg

    img = qrcode.make(text, image_factory=qrcode.image.svg.SvgPathImage, box_size=8, border=2)
    return img.to_string(encoding="unicode")
