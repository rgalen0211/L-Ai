"""Karaoke phone room over HTTPS on the home network (WORKER worker-karaoke-https-1206; Ryan 12-06 09:3x: the phone is a MICROPHONE ONLY, no camera).

WHY. A phone's browser gives a live microphone (getUserMedia) only on https or localhost. The room is on the home Wi-Fi, so it must be https. There is no public
name for a home address, so no public certificate can be had: this computer makes its OWN certificate, and the phone shows "not private" once, which the person
accepts (the page explains it in plain words: it is their own computer).

WHAT THIS MAKES, standard library only (the app's Python has no 'cryptography' package and adding one would be a download):
- ONE private key per install: RSA 2048, made from the secrets module on first use, written next to the work folder (tls/room-key.pem) and NEVER sent anywhere.
  It is the only secret here; the room never serves it, and it is not part of any bundle (it is made at run time).
- A self-signed certificate for the room's home address only: the address in subjectAltName (iPAddress), serverAuth, not a CA, SHA-256, valid from a day
  before now (a phone's clock may run behind) for CERT_DAYS. It is made again, with the same key, when the address changes or it is near its end, so the
  phone asks once per address, not every time.
- The ssl.SSLContext the room wraps each connection with (TLS 1.2 or newer).

The X.509 and key encodings are written by hand below (DER). Tests prove that Python's own ssl module loads them and that a real TLS client which trusts ONLY
this certificate connects to the room by its IP address, with must-fails for a wrong address, an expired certificate and a key that does not match."""
from __future__ import annotations

import datetime as _dt
import hashlib
import ipaddress
import math
import os
import secrets
import ssl
from pathlib import Path

KEY_BITS = 2048
E = 65537
CERT_DAYS = 397                       # under the 398-day limit browsers set for server certificates
RENEW_DAYS = 30                       # made again when fewer days than this are left
CN = "Ryagram karaoke room on this computer"
KEY_NAME, CERT_NAME = "room-key.pem", "room-cert.pem"

# ------------------------------------------------------------------ primes
_SMALL = [p for p in range(3, 2000, 2) if all(p % q for q in range(3, int(p ** 0.5) + 1, 2))]


def _probable_prime(n: int, rounds: int = 40) -> bool:
    if n < 2:
        return False
    for p in _SMALL:
        if n % p == 0:
            return n == p
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for _ in range(rounds):
        a = 2 + secrets.randbelow(n - 3)
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _r in range(s - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def _prime(bits: int) -> int:
    while True:
        c = secrets.randbits(bits) | (1 << (bits - 1)) | (1 << (bits - 2)) | 1     # top two bits set: p*q has the full key length
        if c % E != 1 and _probable_prime(c):
            return c


def new_key(bits: int = KEY_BITS) -> dict:
    """A new RSA key: n, e, d, p, q and the CRT values."""
    while True:
        p, q = _prime(bits // 2), _prime(bits // 2)
        if p == q:
            continue
        phi = (p - 1) * (q - 1)
        if math.gcd(E, phi) != 1:
            continue
        n = p * q
        if n.bit_length() != bits:
            continue
        d = pow(E, -1, phi)
        return {"n": n, "e": E, "d": d, "p": p, "q": q, "dp": d % (p - 1), "dq": d % (q - 1), "qi": pow(q, -1, p)}


# ------------------------------------------------------------------ DER
def _len(n: int) -> bytes:
    if n < 0x80:
        return bytes([n])
    b = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return bytes([0x80 | len(b)]) + b


def _tlv(tag: int, body: bytes) -> bytes:
    return bytes([tag]) + _len(len(body)) + body


def _int(v: int) -> bytes:
    b = v.to_bytes(max(1, (v.bit_length() + 8) // 8), "big")          # one spare byte keeps a positive number positive
    while len(b) > 1 and b[0] == 0 and b[1] < 0x80:
        b = b[1:]
    return _tlv(0x02, b)


def _seq(*parts: bytes) -> bytes:
    return _tlv(0x30, b"".join(parts))


def _set(*parts: bytes) -> bytes:
    return _tlv(0x31, b"".join(parts))


def _oid(dotted: str) -> bytes:
    a = [int(x) for x in dotted.split(".")]
    out = bytes([40 * a[0] + a[1]])
    for v in a[2:]:
        chunk = [v & 0x7F]
        v >>= 7
        while v:
            chunk.append(0x80 | (v & 0x7F))
            v >>= 7
        out += bytes(reversed(chunk))
    return _tlv(0x06, out)


def _bits(body: bytes, unused: int = 0) -> bytes:
    return _tlv(0x03, bytes([unused]) + body)


def _octets(body: bytes) -> bytes:
    return _tlv(0x04, body)


def _time(t: _dt.datetime) -> bytes:
    if t.year < 2050:
        return _tlv(0x17, t.strftime("%y%m%d%H%M%SZ").encode())
    return _tlv(0x18, t.strftime("%Y%m%d%H%M%SZ").encode())


NULL = b"\x05\x00"
RSA_ENC = _seq(_oid("1.2.840.113549.1.1.1"), NULL)
SHA256_RSA = _seq(_oid("1.2.840.113549.1.1.11"), NULL)
_DIGEST_INFO = bytes.fromhex("3031300d060960864801650304020105000420")


def _pem(kind: str, der: bytes) -> str:
    import base64
    b = base64.b64encode(der).decode()
    return f"-----BEGIN {kind}-----\n" + "\n".join(b[i:i + 64] for i in range(0, len(b), 64)) + f"\n-----END {kind}-----\n"


def key_pem(k: dict) -> str:
    """PKCS#1 'RSA PRIVATE KEY', the form OpenSSL (and so Python's ssl) reads."""
    return _pem("RSA PRIVATE KEY", _seq(_int(0), *(_int(k[x]) for x in ("n", "e", "d", "p", "q", "dp", "dq", "qi"))))


def _sign(k: dict, data: bytes) -> bytes:
    """RSASSA-PKCS1-v1_5 with SHA-256, using the CRT values."""
    size = (k["n"].bit_length() + 7) // 8
    t = _DIGEST_INFO + hashlib.sha256(data).digest()
    em = b"\x00\x01" + b"\xff" * (size - len(t) - 3) + b"\x00" + t
    m = int.from_bytes(em, "big")
    s1, s2 = pow(m, k["dp"], k["p"]), pow(m, k["dq"], k["q"])
    s = s2 + k["q"] * ((k["qi"] * (s1 - s2)) % k["p"])
    if pow(s, k["e"], k["n"]) != m:                                   # a fault in the arithmetic never leaves the computer as a bad signature
        raise ValueError("signature check failed")
    return s.to_bytes(size, "big")


def cert_der(k: dict, ip: str, now: _dt.datetime | None = None, days: int = CERT_DAYS) -> bytes:
    """A self-signed X.509 v3 certificate for exactly one home address."""
    now = (now or _dt.datetime.now(_dt.timezone.utc)).replace(microsecond=0)
    addr = ipaddress.ip_address(ip)
    name = _seq(_set(_seq(_oid("2.5.4.3"), _tlv(0x0C, CN.encode()))))
    spki = _seq(RSA_ENC, _bits(_seq(_int(k["n"]), _int(k["e"]))))
    ext = _seq(
        _seq(_oid("2.5.29.17"), _octets(_seq(_tlv(0x87, addr.packed)))),                       # subjectAltName: this address only
        _seq(_oid("2.5.29.19"), b"\x01\x01\xff", _octets(_seq())),                             # basicConstraints, critical: not a CA
        _seq(_oid("2.5.29.15"), b"\x01\x01\xff", _octets(_bits(b"\xa0", 5))),                  # keyUsage, critical: digitalSignature, keyEncipherment
        _seq(_oid("2.5.29.37"), _octets(_seq(_oid("1.3.6.1.5.5.7.3.1")))),                     # extKeyUsage: serverAuth
    )
    tbs = _seq(
        _tlv(0xA0, _int(2)),
        _int(int.from_bytes(secrets.token_bytes(16), "big") >> 1 | 1),
        SHA256_RSA,
        name,
        _seq(_time(now - _dt.timedelta(days=1)), _time(now + _dt.timedelta(days=days))),
        name,
        spki,
        _tlv(0xA3, ext),
    )
    return _seq(tbs, SHA256_RSA, _bits(_sign(k, tbs)))


def cert_pem(k: dict, ip: str, now=None, days: int = CERT_DAYS) -> str:
    return _pem("CERTIFICATE", cert_der(k, ip, now, days))


# ------------------------------------------------------------------ on disk
def _write_private(path: Path, text: str) -> None:
    tmp = path.with_suffix(".part")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)        # owner only (on Windows the folder's own rights apply)
    with os.fdopen(fd, "w", encoding="ascii", newline="\n") as f:
        f.write(text)
    os.replace(tmp, path)


def _cert_info(cert_path: Path) -> dict | None:
    """What Python's ssl reads back from a certificate file, or None when it cannot.

    This uses a private helper of Python's ssl module. If a later bundled Python changes it, this returns None, _still_good says no,
    and a new certificate is made at every room start (phones would see the not-private screen every time). So: whenever the
    bundled Python moves, rerun tests/test_app_karaoke_sing.py; S100, S102 and S104b fail if this stops reading certificates."""
    try:
        return ssl._ssl._test_decode_cert(str(cert_path))           # noqa: SLF001  (the stdlib's own decoder, used by its tests)
    except Exception:                                                # noqa: BLE001
        return None


def _still_good(cert_path: Path, ip: str, now: _dt.datetime) -> bool:
    info = _cert_info(cert_path)
    if not info:
        return False
    if ("IP Address", ip) not in tuple(info.get("subjectAltName", ())):
        return False
    try:
        end = _dt.datetime.fromtimestamp(ssl.cert_time_to_seconds(info["notAfter"]), _dt.timezone.utc)
    except Exception:                                                # noqa: BLE001
        return False
    return end - now > _dt.timedelta(days=RENEW_DAYS)


def ensure(tls_dir, ip: str, now: _dt.datetime | None = None) -> tuple[Path, Path]:
    """The key (made once per install) and a certificate for this address (made again when the address changes or it is near its end). Returns (cert, key)."""
    d = Path(tls_dir)
    d.mkdir(parents=True, exist_ok=True)
    kp, cp = d / KEY_NAME, d / CERT_NAME
    now = now or _dt.datetime.now(_dt.timezone.utc)
    k = None
    if kp.exists():
        k = _read_key(kp)
    if k is None:
        k = new_key()
        _write_private(kp, key_pem(k))
        if cp.exists():
            cp.unlink()
    if not cp.exists() or not _still_good(cp, ip, now):
        _write_private(cp, cert_pem(k, ip, now))
    return cp, kp


def _read_key(kp: Path) -> dict | None:
    """Reads back a key this module wrote (PKCS#1). Anything else: None, and a new key is made."""
    import base64
    try:
        body = "".join(line for line in kp.read_text("ascii").splitlines() if line and not line.startswith("-----"))
        der = base64.b64decode(body, validate=True)
        vals, i = [], 0
        if der[0] != 0x30:
            return None
        i = 1
        n0 = der[i]
        i += 1 + ((n0 & 0x7F) if n0 & 0x80 else 0)
        while i < len(der):
            if der[i] != 0x02:
                return None
            ln = der[i + 1]
            i += 2
            if ln & 0x80:
                nb = ln & 0x7F
                ln = int.from_bytes(der[i:i + nb], "big")
                i += nb
            vals.append(int.from_bytes(der[i:i + ln], "big"))
            i += ln
        if len(vals) != 9 or vals[0] != 0:
            return None
        k = dict(zip(("n", "e", "d", "p", "q", "dp", "dq", "qi"), vals[1:]))
        if k["p"] * k["q"] != k["n"] or k["n"].bit_length() < KEY_BITS:
            return None
        return k
    except Exception:                                                # noqa: BLE001
        return None


def server_context(cert: Path, key: Path) -> ssl.SSLContext:
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(str(cert), str(key))                         # raises when the key does not match the certificate
    return ctx
