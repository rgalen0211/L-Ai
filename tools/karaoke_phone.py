"""Karaoke: the phone as the microphone (BETA, Ryan-only first; WORKER worker-karaoke-solo-1204). Standard library only.

MICROPHONE ONLY, OVER HTTPS (Ryan 12-06 09:3x). A phone's browser gives a live microphone only on https or localhost, so the room serves HTTPS on the home
Wi-Fi with this computer's OWN certificate (karaoke_tls.py: a per-install key made here, never sent anywhere). The phone shows 'not private' once; the pages explain
it. The phone page records AUDIO ONLY (getUserMedia + MediaRecorder) and sends it on Send. There is no camera fallback: if the phone cannot record audio, the page
says so in words. Before Send, the phone sends only its state and voice level (/k/status), never sound.

THE ROOM. One small web server on this computer's home Wi-Fi address (a private address only: 10.x, 172.16-31.x, 192.168.x), on a port the system picks, for at most
ROOM_TTL_S. It answers ONLY: GET /k (the page), /phone.js, /phone.css, POST /k/take (one recording, with the room's code: new for each room, 5 wrong tries close it) and POST /k/status (the phone
page's state in fixed words and its voice level 0..1, same code; at most 200 bytes; the room keeps only the latest, in memory, never on disk). Everything else is 404. The Host header must
be this exact address (no other name reaches it). MAX_TRIES wrong codes close the room. A second recording replaces the first.

WHAT IT NEVER DOES. It never sends anything to the phone except its own page: NOT the song's words (the lyrics rule: the words are on the computer only), not the file
names, not the result. It keeps the recording in the app's work folder only until it is scored and the person is done (discard()), and deletes it when the room closes.
No voice print is made (Karaoke is not Voice Match). All words are FOR RYAN'S YES."""
from __future__ import annotations

import base64
import hmac
import http.server
import ipaddress
import os
import re
import secrets
import shutil
import socket
import ssl
import subprocess
import threading
import time
from pathlib import Path

import karaoke_tls as TLS      # noqa: E402

HERE = Path(__file__).resolve().parent
PAGE_DIR = HERE / "maker-karaoke"
ROOM_TTL_S = 1800
MAX_TAKE_BYTES = 60_000_000          # about 10 minutes of a phone's compressed audio, with room to spare
MAX_TRIES = 5
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"         # no 0, O, 1, I or L
CODE_LEN = 6
TAKE_TYPES = {"audio/mp4": ".m4a", "audio/x-m4a": ".m4a", "audio/m4a": ".m4a", "audio/aac": ".aac", "audio/webm": ".webm", "audio/ogg": ".ogg",
              "audio/wav": ".wav", "audio/x-wav": ".wav", "audio/wave": ".wav", "audio/mpeg": ".mp3", "audio/3gpp": ".3gp", "video/3gpp": ".3gp",
              "audio/amr": ".amr", "audio/flac": ".flac", "video/mp4": ".mp4", "video/quicktime": ".mov", "video/webm": ".webm", "audio/x-caf": ".caf"}


LOOSE_TYPES = ("", "application/octet-stream", "binary/octet-stream")      # GAMES 15:36: iOS may send a recording with no type or a generic one: the content decides


def sniff(head: bytes) -> str | None:
    """The file kind from its first bytes (the CONTENT decides, never the name or the type the phone claims). None: not a recording this app reads."""
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return ".wav"
    if head[4:8] == b"ftyp":
        brand = head[8:12]
        if brand == b"qt  ":
            return ".mov"
        if brand[:3] in (b"3gp", b"3g2"):
            return ".3gp"
        if brand in (b"M4A ", b"M4B "):
            return ".m4a"
        return ".mp4"
    if head[:4] == b"OggS":
        return ".ogg"
    if head[:4] == b"\x1aE\xdf\xa3":
        return ".webm"
    if head[:4] == b"fLaC":
        return ".flac"
    if head[:5] == b"#!AMR":
        return ".amr"
    if head[:4] == b"caff":
        return ".caf"
    if head[:3] == b"ID3":
        return ".mp3"
    if len(head) >= 2 and head[0] == 0xFF and (head[1] & 0xF6) == 0xF0:
        return ".aac"
    if len(head) >= 2 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0:
        return ".mp3"
    return None


def ffmpeg_path() -> str | None:
    """The app's own ffmpeg (FFMPEG_PATH), else one on PATH, else None."""
    p = os.environ.get("FFMPEG_PATH", "")
    if p and Path(p).is_file():
        return p
    return shutil.which("ffmpeg")


def has_sound(path, ff: str | None = None) -> bool | None:
    """Does the file carry a sound track? True / False, or None when it cannot be told (no ffmpeg, or ffmpeg lists no streams at all,
    as for a damaged file). WORKER 12-05, Ryan's iPhone walk: the Record button opened the CAMERA and iOS recorded a video with NO
    sound track (the browser was not allowed the microphone); that must be told plainly, not as 'damaged'."""
    ff = ff or ffmpeg_path()
    if not ff:
        return None
    try:
        import ryagram_platform as RP      # noqa: PLC0415
        hide = RP.popen_group_kwargs(RP.current(), hide_window=True)
    except Exception:  # noqa: BLE001
        hide = {}
    try:
        r = subprocess.run([ff, "-nostdin", "-hide_banner", "-i", str(path)], capture_output=True, timeout=30, **hide)
    except (OSError, subprocess.SubprocessError):
        return None
    listing = r.stderr.decode("utf-8", errors="replace")
    streams = re.findall(r"^\s*Stream #\S+.*?: (\w+):", listing, flags=re.M)
    if not streams:
        return None
    return "Audio" in streams


def qr_image(text: str) -> str | None:
    """A QR code of the phone address as an SVG data image for the COMPUTER's page (Ryan's walk 12-05: a typed address picked up a
    space). Game night's own encoder (ryagram/games/qr.py, the engine's); None when this engine has none, and the page then shows the
    address only. The code is NOT in it: the person still types the code, so a photo of the screen alone does not let a phone in."""
    try:
        from ryagram.games import qr      # noqa: PLC0415
        return "data:image/svg+xml;base64," + base64.b64encode(qr.svg(text).encode("utf-8")).decode("ascii")
    except Exception:  # noqa: BLE001
        return None


PHONE_CSP = "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
PHONE_PAGES = ("phone.html", "line-phone.html")      # GAMES 12-15: line-phone.html is the Voice Match game's words; the script is the same
ASSETS = {"/k": ("phone.html", "text/html; charset=utf-8"), "/phone.js": ("phone.js", "text/javascript; charset=utf-8"), "/phone.css": ("phone.css", "text/css; charset=utf-8")}

W_NOT_HOME = ("This computer does not seem to be on a home Wi-Fi network, so a phone cannot reach it. Connect the computer to your home Wi-Fi, "
              "or choose a recording file on this computer instead.")
W_CLOSED = "The phone room is closed. Press Use my phone again on the computer."
W_STATUS_BAD = "That phone status is not one this app knows."
# POST /k/status (FACES 12-06): the phone page says what it is doing, so the computer can show it. Only these words; the room keeps the latest in memory.
STATUS_STATES = ("joined", "allowed", "blocked", "recording", "stopped", "sent")
STATUS_WHY = ("denied", "nomic", "video", "early")
STATUS_BROWSERS = ("chrome-ios", "safari-ios", "firefox-ios", "edge-ios", "chrome-android", "samsung-android", "firefox-android", "other")   # Ryan 12-06 11:30 item 1
MAX_STATUS_BYTES = 200
STATUS_DRAIN_BYTES = 65536          # an over-cap status up to this size is read and dropped (never kept) before the 400
W_NOT_SOUND = "That is not a sound recording this app can read. Record again with the phone's recorder, then press Send."
W_NO_SOUND_TRACK = ("That recording has no sound in it: the phone recorded a video without its microphone. In the phone's settings, "
                    "let this browser use the microphone, then press Record again and Send.")


class Refused(ValueError):
    """A plain sentence for the person."""


def lan_ip() -> str:
    """This computer's address on the home network, found by asking the system which address it WOULD use (a UDP socket that is never sent on). Private only."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 9))                 # TEST-NET-1: nothing is sent, the system only picks the outgoing address
        ip = s.getsockname()[0]
    except OSError:
        raise Refused(W_NOT_HOME) from None
    finally:
        s.close()
    if not is_home_address(ip):
        raise Refused(W_NOT_HOME)
    return ip


def is_home_address(ip: str) -> bool:
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return a.version == 4 and a.is_private and not a.is_loopback and not a.is_link_local


def new_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LEN))


class Room:
    """One phone room. start() returns at once; the server runs on its own thread until close() or ROOM_TTL_S."""

    def __init__(self, work_dir, ip: str | None = None, allow_loopback: bool = False, ttl_s: float = ROOM_TTL_S, clock=time.monotonic, tls_dir=None, page: str = "phone.html"):
        self.work = Path(work_dir)
        if page not in PHONE_PAGES:
            raise ValueError("unknown phone page")
        self.page = page                   # GAMES 12-15: the words on the phone (Sing, or the Voice Match game); the same script and the same microphone-only recorder
        self.tls_dir = Path(tls_dir) if tls_dir else self.work / "tls"      # the per-install key and the certificate for this address (karaoke_tls.ensure)
        self._ip_given, self._allow_loopback, self._ttl, self._clock = ip, allow_loopback, ttl_s, clock
        self.code = new_code()
        self.state = "new"                 # new -> waiting -> received ... -> closed
        self.tries = 0
        self.take_path: Path | None = None
        self.take_bytes = 0
        self._live = None                  # the phone's latest /k/status: {s, lvl, why, seen}; in memory only, never on disk or in a log
        self._lock = threading.Lock()
        self._srv = None
        self._opened = None

    # ------------------------------------------------------------------ life
    def start(self) -> "Room":
        ip = self._ip_given or lan_ip()
        if not (is_home_address(ip) or (self._allow_loopback and ip == "127.0.0.1")):
            raise Refused(W_NOT_HOME)
        self.work.mkdir(parents=True, exist_ok=True)
        room = self

        class H(http.server.BaseHTTPRequestHandler):
            server_version = "Ryagram"
            sys_version = ""

            def log_message(self, *a):        # nothing about the phone is logged
                pass

            def _send(self, code, body=b"", ctype="application/json; charset=utf-8", csp=None):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                if csp:
                    self.send_header("Content-Security-Policy", csp)
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(body)

            def _json(self, code, words):
                import json
                self._send(code, json.dumps(words).encode("utf-8"))

            def _door(self) -> bool:
                if room.expired():
                    room.close()
                if room.state == "closed":
                    self._json(410, {"error": W_CLOSED})
                    return False
                if self.headers.get("Host", "") != room.host:
                    self._send(403, b"")
                    return False
                return True

            def do_GET(self):
                if not self._door():
                    return
                path = self.path.split("?", 1)[0]
                if path not in ASSETS:
                    self._send(404, b"")
                    return
                name, ctype = ASSETS[path]
                if path == "/k":
                    name = room.page
                self._send(200, (PAGE_DIR / name).read_bytes(), ctype, PHONE_CSP)

            def do_POST(self):
                if not self._door():
                    return
                if self.path == "/k/status":
                    self._status()
                    return
                if self.path != "/k/take":
                    self._send(404, b"")
                    return
                try:
                    n = int(self.headers.get("Content-Length", ""))
                except ValueError:
                    n = -1
                if n <= 0 or n > MAX_TAKE_BYTES:                       # checked BEFORE anything is read; the connection is closed after the words
                    self.close_connection = True
                    self._json(413, {"error": "That recording is empty or too long (about 10 minutes at most). Record the song again."})
                    return
                code = self.headers.get("X-Ryagram-Code", "").strip().upper()
                if not room.check_code(code):
                    self._drain(n)
                    self._json(403, {"error": "That code is not right. Look at the code on the computer and type it again." if room.state != "closed" else W_CLOSED})
                    return
                ctype = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
                if ctype not in TAKE_TYPES and ctype not in LOOSE_TYPES:
                    self._drain(n)
                    self._json(415, {"error": W_NOT_SOUND})
                    return
                got = room.receive(self.rfile, n)
                if got == "short":
                    return                                               # the phone went away mid-send: nothing is kept, nobody to answer
                if got == "not sound":
                    self._json(415, {"error": W_NOT_SOUND})
                    return
                if got == "no sound":
                    self._json(422, {"error": W_NO_SOUND_TRACK})
                    return
                self._json(200, {"ok": True, "words": "Sent. Look at the computer for your result."})

            def _status(self):
                """The phone page's latest state (FACES 12-06). Same door and code as /k/take; at most MAX_STATUS_BYTES; anything else is a 400 and nothing is kept."""
                try:
                    n = int(self.headers.get("Content-Length", ""))
                except ValueError:
                    n = -1
                if n <= 0 or n > MAX_STATUS_BYTES:                     # checked BEFORE anything is read
                    self.close_connection = True
                    if 0 < n <= STATUS_DRAIN_BYTES:
                        self._drain(n)                                   # a little over: read and dropped, so the phone gets the words, not a reset
                    self._json(400, {"error": W_STATUS_BAD})
                    return
                code = self.headers.get("X-Ryagram-Code", "").strip().upper()
                if not room.check_code(code):
                    self._drain(n)
                    self._json(403, {"error": "That code is not right. Look at the code on the computer and type it again." if room.state != "closed" else W_CLOSED})
                    return
                body = self.rfile.read(n)
                if len(body) != n or not room.set_status(body):
                    self._json(400, {"error": W_STATUS_BAD})
                    return
                self._json(200, {"ok": True})

            def _drain(self, n):
                """A refused body is read to the end (within the cap), so the phone's browser gets the words instead of a broken connection."""
                left = n
                while left > 0:
                    chunk = self.rfile.read(min(1 << 16, left))
                    if not chunk:
                        break
                    left -= len(chunk)

        cert, key = TLS.ensure(self.tls_dir, ip)
        ctx = TLS.server_context(cert, key)

        class TLSServer(http.server.ThreadingHTTPServer):
            def finish_request(self, request, client_address):
                request.settimeout(15)                                 # a phone that stalls in the handshake never holds a thread
                try:
                    tls = ctx.wrap_socket(request, server_side=True)    # the handshake runs on this connection's own thread
                except (ssl.SSLError, OSError):                        # first visit: the phone refuses our certificate until the person accepts it
                    return
                try:
                    self.RequestHandlerClass(tls, client_address, self)
                finally:
                    try:
                        tls.close()
                    except OSError:
                        pass

            def handle_error(self, request, client_address):          # nothing about the phone is logged
                pass

        self._srv = TLSServer((ip, 0), H)
        self.cert_path = cert
        self._srv.daemon_threads = True
        self.ip, self.port = ip, self._srv.server_address[1]
        self.host = f"{ip}:{self.port}"
        self.address = f"https://{self.host}/k"
        self._opened = self._clock()
        self.state = "waiting"
        threading.Thread(target=self._srv.serve_forever, kwargs={"poll_interval": 0.2}, daemon=True).start()
        return self

    def set_status(self, body: bytes) -> bool:
        """Keeps the phone's latest status if it is exactly {"s": one of STATUS_STATES, optional "lvl": 0..1, optional "why": one of STATUS_WHY}. Anything else: False, nothing kept."""
        import json
        import math
        def no_constant(name):
            raise ValueError(name)
        try:
            d = json.loads(body.decode("utf-8"), parse_constant=no_constant)
        except (UnicodeDecodeError, ValueError):
            return False
        if not isinstance(d, dict) or "s" not in d or not set(d) <= {"s", "lvl", "why", "br"}:
            return False
        st, lvl, why = d["s"], d.get("lvl"), d.get("why")
        if not isinstance(st, str) or st not in STATUS_STATES:
            return False
        if lvl is not None and (isinstance(lvl, bool) or not isinstance(lvl, (int, float)) or not math.isfinite(lvl) or not 0 <= lvl <= 1):
            return False
        if why is not None and (not isinstance(why, str) or why not in STATUS_WHY):
            return False
        br = d.get("br")
        if br is not None and (not isinstance(br, str) or br not in STATUS_BROWSERS):
            return False
        with self._lock:
            if self.state == "closed":
                return False
            old_br = self._live.get("br") if self._live else None
            self._live = {"s": st, "lvl": None if lvl is None else float(lvl), "why": why, "br": br or old_br, "seen": self._clock()}
        return True

    def expired(self) -> bool:
        return self._opened is not None and self._clock() - self._opened > self._ttl

    def check_code(self, code: str) -> bool:
        with self._lock:
            if self.state == "closed":
                return False
            if len(code) == CODE_LEN and hmac.compare_digest(code, self.code):
                return True
            self.tries += 1
            if self.tries >= MAX_TRIES:
                self._close_locked()
            return False

    def receive(self, stream, n: int) -> str:
        """Reads exactly n bytes into the work folder, then names the file by its CONTENT. 'ok', 'short' (the phone went away: nothing kept) 'not sound' (deleted) or 'no sound' (a video with no sound track: deleted)."""
        part = self.work / ("karaoke-take-" + secrets.token_hex(8) + ".part")
        left, head = n, b""
        with open(part, "wb") as f:
            while left > 0:
                chunk = stream.read(min(1 << 16, left))
                if not chunk:
                    break
                if len(head) < 16:
                    head += chunk[: 16 - len(head)]
                f.write(chunk)
                left -= len(chunk)
        if left > 0:
            part.unlink(missing_ok=True)
            return "short"
        ext = sniff(head)
        if ext is None:
            part.unlink(missing_ok=True)
            return "not sound"
        tmp = part.with_suffix(ext)
        part.rename(tmp)
        if ext != ".wav" and has_sound(tmp) is False:       # a video with no sound track (an iPhone camera without the microphone)
            tmp.unlink(missing_ok=True)
            return "no sound"
        with self._lock:
            old = self.take_path
            self.take_path, self.take_bytes, self.state = tmp, n, "received"
            self._live = {"s": "sent", "lvl": None, "why": None, "br": self._live.get("br") if self._live else None, "seen": self._clock()}   # a good take: the phone has sent
        if old is not None:
            Path(old).unlink(missing_ok=True)
        return "ok"

    def discard(self) -> None:
        """The person is done with this recording: it is deleted; the room waits for the next one."""
        with self._lock:
            old, self.take_path, self.take_bytes = self.take_path, None, 0
            self._live = None                                    # a new take starts from nothing heard
            if self.state == "received":
                self.state = "waiting"
        if old is not None:
            Path(old).unlink(missing_ok=True)

    def _close_locked(self) -> None:
        self.state = "closed"
        self._live = None
        old, self.take_path = self.take_path, None
        if old is not None:
            Path(old).unlink(missing_ok=True)
        srv, self._srv = self._srv, None
        if srv is not None:
            threading.Thread(target=lambda: (srv.shutdown(), srv.server_close()), daemon=True).start()

    def close(self) -> None:
        with self._lock:
            if self.state != "closed":
                self._close_locked()

    def view(self) -> dict:
        """What the COMPUTER's page shows (never sent to the phone)."""
        if self.expired():
            self.close()
        address = getattr(self, "address", None)
        return {"state": self.state, "address": address, "code": self.code if self.state != "closed" else None,
                "qr": qr_image(address) if address and self.state != "closed" else None,
                "received_mb": round(self.take_bytes / 1_000_000, 1) if self.take_path else None,
                "phone_live": self._live_view()}

    def _live_view(self) -> dict | None:
        """The phone's latest status for the Sing view, with age_s (seconds since it was posted). None before the phone has ever posted, and once the room is closed."""
        with self._lock:
            live = self._live if self.state != "closed" else None
            if live is None:
                return None
            return {"s": live["s"], "lvl": live["lvl"], "why": live["why"], "br": live.get("br"), "age_s": round(max(0.0, self._clock() - live["seen"]), 1)}
