"""Must-fail proof for Karaoke SING (WORKER 12-04): each fault breaks ONE rule in a SCRATCH COPY of tools/ and tests/, and tests/test_app_karaoke_sing.py must then FAIL.
The unbroken copy passes first (a nonzero exit on a broken baseline is not a catch). The real tree is never written.

    py -I -B tools/karaoke_sing_mutants.py <scratch base folder on D:>"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if len(sys.argv) < 2:
    sys.exit("give a scratch base folder")
BASE = Path(sys.argv[1])
TEST = "tests/test_app_karaoke_sing.py"
PH, CO, SI, MK = "tools/karaoke_phone.py", "tools/karaoke_coach.py", "tools/karaoke_sing.py", "tools/maker_karaoke.py"
M = [
    ("F01 the phone room answers any Host name", PH, 'if self.headers.get("Host", "") != room.host:', 'if False:'),
    ("F02 wrong codes never close the room", PH, "            if self.tries >= MAX_TRIES:\n                self._close_locked()\n", ""),
    ("F03 a type that is not sound is taken", PH, "                if ctype not in TAKE_TYPES and ctype not in LOOSE_TYPES:\n", "                if False:\n"),
    ("F04 the size limit is gone", PH, "if n <= 0 or n > MAX_TAKE_BYTES:", "if n <= 0:"),
    ("F05 Done keeps the phone's recording", PH, "        if old is not None:\n            Path(old).unlink(missing_ok=True)\n\n    def _close_locked", "\n    def _close_locked"),
    ("F06 any address counts as a home network", PH, "    return a.version == 4 and a.is_private and not a.is_loopback and not a.is_link_local", "    return True"),
    ("F07 a lone Go is trusted (no count beeps needed)", CO, "COUNT_NEEDED = 2 ", "COUNT_NEEDED = 0 "),
    ("F08 vibrato is never recognised", CO, "    return hi > lo and float(np.max(ac[lo:hi + 1])) >= VIBRATO_CORR", "    return False"),
    ("F09 the scale is fixed at A440, not the singer's own", CO, "    return (a / (2.0 * math.pi) * 100.0) % 100.0", "    return 0.0"),
    ("F10 a slide says the wrong direction", CO, "{'down' if r['drift'] < 0 else 'up'}", "{'up' if r['drift'] < 0 else 'down'}"),
    ("F11 a fade is never noticed", CO, "FADE_SHARE = 0.45 ", "FADE_SHARE = 0.0 "),
    ("F12 the Go beep is kept in the singing", CO, "    y[: int(round(AFTER_GO_SKIP_S * sr))] = 0.0\n", ""),
    ("F13 the nudge moves the wrong way", SI, "y = y[shift:] if nudge_s > 0 else np.concatenate([np.zeros(shift), y])", "y = y[shift:] if nudge_s < 0 else np.concatenate([np.zeros(shift), y])"),
    ("F14 a true/false nudge is taken as a number", SI, "        if isinstance(nudge_s, bool):\n            raise MK.Refused(MK.W_BAD)\n", ""),
    ("F15 Sing answers with the switch off", MK, 'def get(path: str, query: str, send, send_json, auth, host_ok) -> bool:\n',
     'def get(path: str, query: str, send, send_json, auth, host_ok) -> bool:\n    import karaoke_sing  # noqa: PLC0415\n'
     '    if karaoke_sing.handles(path):\n        return karaoke_sing.get(path, query, send, send_json, auth, host_ok)\n'),  # GAMES 12-18: Sing answers before the switch check; anchored on get() itself, so the blocks after the check do not break it
    ("F16 the computer's page shows the words of no file (or another)", SI, '"lines": [show_line(ln) for ln in self._shown_lines()],', '"lines": [],'),
    ("F17 an irregular wobble is called vibrato", CO, "VIBRATO_CORR = 0.5 ", "VIBRATO_CORR = -1.0 "),
    ("F18 the room never closes itself", PH, "        return self._opened is not None and self._clock() - self._opened > self._ttl", "        return False"),
    ("F19 a body that is not sound is kept when it claims a sound type (GAMES 15:36)", PH, "        ext = sniff(head)\n", "        ext = sniff(head) or \".wav\"\n"),
    ("F21 a song loud in the recording is never said (music bleed)", CO, "BLEED_SHARE = 0.35 ", "BLEED_SHARE = 9.0 "),
    ("F22 the bleed words are said for every take", CO, '"bleed_words": W_BLEED if share is not None and share >= BLEED_SHARE else None}', '"bleed_words": W_BLEED}'),
    ("F23 a take drowned by the song is told it is speech or noise", SI, "raise MK.Refused(C.W_NO_VOICE_LOUD if share is not None and share >= C.BLEED_SHARE else MK.W_NO_VOICE)", "raise MK.Refused(MK.W_NO_VOICE)"),
    ("F20 a wrong code drops the connection instead of answering the phone", PH,
     "                    self._json(413, {\"error\": \"That recording is empty or too long (about 10 minutes at most). Record the song again.\"})\n                    return\n                code = self.headers.get(\"X-Ryagram-Code\", \"\").strip().upper()\n                if not room.check_code(code):\n                    self._drain(n)\n",
     "                    self._json(413, {\"error\": \"That recording is empty or too long (about 10 minutes at most). Record the song again.\"})\n                    return\n                code = self.headers.get(\"X-Ryagram-Code\", \"\").strip().upper()\n                if not room.check_code(code):\n"),
    ("F24 a phone video with no sound track is kept (Ryan's iPhone walk 12-05)", PH,
     '        if ext != ".wav" and has_sound(tmp) is False:', '        if False:'),
    ("F25 Score calls a video with no sound track 'damaged'", SI,
     "            if P.has_sound(path, ff) is False:", "            if False:"),
    ("F26 the QR code also carries the room's code", PH,
     'qr_image(address) if address and self.state != "closed" else None', 'qr_image(address + "#" + self.code) if address and self.state != "closed" else None'),
    ("F27 a closed room still shows its QR code", PH,
     'qr_image(address) if address and self.state != "closed" else None', 'qr_image(address) if address else None'),
    ("F28 the phone sends spaces typed with the code", "tools/maker-karaoke/phone.js",
     "$('code').value.replace(/\\s+/g, '').toUpperCase()", "$('code').value.toUpperCase()"),
    ("F29 the first Karaoke page is left in the old plain style (walk 12-05 item 5)", "tools/maker-karaoke/karaoke.css",
     '@import url("/maker.css");', ""),
    ("F30 the Score button is a plain unstyled button again", "tools/maker-karaoke/karaoke.html",
     'id="kar-go" class="button primary"', 'id="kar-go"'),
    ("F31 word tags are ignored: every line wipes as one piece (walk 12-05 item 3)", SI,
     '        out.append({"t": t, "text": ln["text"], "end": end, "words": words or None})', '        out.append({"t": t, "text": ln["text"], "end": end, "words": None})'),
    ("F32 a gap marker does not end the line before it", SI, "        ends += [g for g in gaps if g > t]\n", ""),
    ("F33 word tags out of order are trusted", SI, "if ts != sorted(ts) or ts[0] < t - 0.01", "if ts[0] < t - 0.01"),
    ("F34 the page never paints the wipe", "tools/maker-karaoke/sing.js", "      paint(cur, now);\n", ""),
    ("F35 a recording tune is also offered as a guide", SI, "                if low.endswith(MK.TEXT_EXTS):          # a melody", "                if True:          # a melody"),
    ("F36 removing the tune leaves its guide behind", SI, "                self._target = None\n                self._guide = None\n", "                self._target = None\n"),
    ("F37 the guide plays without the box ticked", "tools/maker-karaoke/sing.js", "if (!V.guide || !$('guide').checked) return;", "if (!V.guide) return;"),
    ("F38 Stop leaves the guide playing", "tools/maker-karaoke/sing.js", "  function stopWords() {\n    stopGuide();\n", "  function stopWords() {\n"),
    ('F39 the phone room is plain http again', PH,
     '        self._srv = TLSServer((ip, 0), H)\n', '        self._srv = http.server.ThreadingHTTPServer((ip, 0), H)\n'),
    ('F40 the certificate names another address', 'tools/karaoke_tls.py',
     '_tlv(0x87, addr.packed)', '_tlv(0x87, ipaddress.ip_address("10.9.8.7").packed)'),
    ('F41 an expired certificate is kept', 'tools/karaoke_tls.py',
     '    return end - now > _dt.timedelta(days=RENEW_DAYS)\n', '    return True\n'),
    ('F42 every certificate gets a new key', 'tools/karaoke_tls.py',
     '    if kp.exists():\n        k = _read_key(kp)\n', '    if False:\n        k = _read_key(kp)\n'),
    ('F43 the camera file input comes back on the phone page', 'tools/maker-karaoke/phone.html',
     '  <p id="msg" role="alert"></p>\n', '  <p><input id="take" type="file" accept="audio/*" capture="user"></p>\n  <p id="msg" role="alert"></p>\n'),
    ('F46 the room allows old TLS versions', 'tools/karaoke_tls.py',
     '    ctx.minimum_version = ssl.TLSVersion.TLSv1_2\n', '    ctx.minimum_version = ssl.TLSVersion.TLSv1\n'),
    ("F69 the computer's microphone keeps the browser's echo cancelling", "tools/maker-karaoke/sing.js", "audio: { echoCancellation: false, noiseSuppression", "audio: { echoCancellation: true, noiseSuppression"),
    ("F70 the computer's microphone asks for the camera too", "tools/maker-karaoke/sing.js", "autoGainControl: false }, video: false };", "autoGainControl: false }, video: true };"),
    ("F71 Stop leaves the computer's microphone recording", "tools/maker-karaoke/sing.js", "    if (mic && mic.state !== 'inactive') mic.stop();\n", ""),
    ("F72 the count-in starts before the recorder", "tools/maker-karaoke/sing.js", "    mic = rec; rec.start(1000); say(W_MIC_ON);\n    start();", "    start();\n    mic = rec; rec.start(1000); say(W_MIC_ON);"),
    ("F81 any browser text from the phone is kept", PH, "if br is not None and (not isinstance(br, str) or br not in STATUS_BROWSERS):", "if br is not None and (not isinstance(br, str)):"),
    ("F82 Play best line ignores how late the line was sung", SI, "        t = lines[n][\"t\"] + (lags[n] or 0.0)\n", "        t = lines[n][\"t\"]\n"),
    ("F83 Play ignores the nudge", SI, "    zero = (go or 0.0) + nudge_s\n", "    zero = go or 0.0\n"),
    ("F85 the tone is never passed to the scorer", SI, "                if TONE.clean_tone(tone) != \"kind\":\n                    kw[\"tone\"] = TONE.clean_tone(tone)\n", ""),
    ("F86 karaoke_tone is left out of the app", "tools/make_app_bundle.py", '"karaoke_sing.py", "karaoke_tone.py"', '"karaoke_sing.py"'),  # GAMES 12-18: no closing bracket, so tools listed after it (voice effects) do not break it
    ("F87 the timeline never marks the best line", SI, "\"heard\": bool(heard[n]), \"best\": best == n + 1})", "\"heard\": bool(heard[n]), \"best\": False})"),
    ("F88 the timeline ignores how late each line was sung", SI, "        a = zero + ln[\"t\"] + lag\n", "        a = zero + ln[\"t\"]\n"),
    ("F60 the microphone door has no size cap", SI, "    if n <= 0 or n > P.MAX_TAKE_BYTES:\n        close()\n        send_json(400, {\"error\": W_MIC_SIZE})", "    if n <= 0:\n        close()\n        send_json(400, {\"error\": W_MIC_SIZE})"),
    ("F61 the microphone recording's content is not checked", SI, "ext = P.sniff(head) if left == 0 else None", "ext = (P.sniff(head) or \".wav\") if left == 0 else None"),
    ("F62 the microphone recording's type is not checked", SI, " or (base not in P.TAKE_TYPES and base not in P.LOOSE_TYPES)", ""),
    ("F63 Done keeps the microphone recording", SI, "            self._take_file = None\n        self._drop_mic()\n", "            self._take_file = None\n"),  # GAMES 12-18: no longer tied to what follows (voice effects are dropped after it)
    ("F64 choosing a file keeps the microphone recording", SI, "                    self._take_file = str(got)\n                self._drop_mic()\n", "                    self._take_file = str(got)\n"),
    ("F65 the app closing keeps the microphone recording", SI, "        if mic:\n            Path(mic).unlink(missing_ok=True)\n", ""),
    ("F66 the microphone door answers with the switch off", MK, "def post_take(n: int, ctype: str, stream, send_json, close) -> None:\n    \"\"\"The Sing page's own microphone recording (a raw body, not JSON): karaoke_sing.post_take, behind the same switch.\"\"\"\n    if not on():", "def post_take(n: int, ctype: str, stream, send_json, close) -> None:\n    \"\"\"The Sing page's own microphone recording (a raw body, not JSON): karaoke_sing.post_take, behind the same switch.\"\"\"\n    if False:"),
    ("F67 an earlier microphone recording is left behind", SI, "            if str(old) != self._mic_file:\n                old.unlink(missing_ok=True)\n", "            pass\n"),
    ("F68 the page shows the microphone recording's file name", SI, "(W_MIC_NAME if (self._mic_file and self._take_file == self._mic_file) else os.path.basename(self._take_file))", "os.path.basename(self._take_file)"),
    ("F47 the phone's level is not range-checked", PH, " or not 0 <= lvl <= 1)", ")"),
    ("F48 an unknown phone state is kept", PH, "if not isinstance(st, str) or st not in STATUS_STATES:", "if not isinstance(st, str):"),
    ("F49 an unknown reason is kept", PH, "(not isinstance(why, str) or why not in STATUS_WHY)", "(not isinstance(why, str))"),
    ("F50 extra fields in a status are allowed", PH, ' or not set(d) <= {"s", "lvl", "why", "br"}', ""),
    ("F51 no size cap on a status", PH, "if n <= 0 or n > MAX_STATUS_BYTES:", "if n <= 0:"),
    ("F52 a status is kept without the code", PH,
     '                if not room.check_code(code):\n                    self._drain(n)\n                    self._json(403, {"error": "That code is not right. Look at the code on the computer and type it again." if room.state != "closed" else W_CLOSED})\n                    return\n                body = self.rfile.read(n)\n',
     '                body = self.rfile.read(n)\n'),
    ("F53 a good take does not say sent", PH, '            self._live = {"s": "sent", "lvl": None, "why": None, "br": self._live.get("br") if self._live else None, "seen": self._clock()}', "            pass"),
    ("F54 Done keeps the phone's old state", PH, "            self._live = None                                    # a new take starts from nothing heard\n", ""),
    ("F55 closing the room keeps the phone's state", PH, '        self.state = "closed"\n        self._live = None\n', '        self.state = "closed"\n'),
    ("F56 the computer's view leaves out phone_live", PH, '"phone_live": self._live_view()}', '"phone_live": None}'),
    ("F57 age_s never grows", PH, 'round(max(0.0, self._clock() - live["seen"]), 1)', "0.0"),
    ("F58 true is taken as a level", PH, "isinstance(lvl, bool) or ", ""),
]


def copy_tree(dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    for d in ("tools", "tests"):
        shutil.copytree(ROOT / d, dst / d, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "node_modules"))


def run(dst: Path) -> int:
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", NO_PROXY="127.0.0.1,localhost")
    r = subprocess.run([sys.executable, "-I", "-B", str(dst / TEST)], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=900, cwd=str(dst))
    if r.returncode == 0 and "all checks passed" in r.stdout:
        return 0
    return 1 if "FAILED: " in r.stdout else 3          # 3: the test file itself did not reach its own last line (a server thread's printed error is not that)


def edit(dst: Path, rel: str, old: str, new: str) -> bool:
    p = dst / rel
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("ascii").replace("\r\n", "\n")
    if s.count(old) != 1:
        return False
    s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("ascii"))
    return True


BASE.mkdir(parents=True, exist_ok=True)
work = BASE / "kar-sing-mut"
copy_tree(work)
if run(work) != 0:
    print("BASELINE FAILED: the unbroken copy does not pass, so no fault below would prove anything")
    sys.exit(2)
print("baseline  passes")
missed, bad = [], []
for name, rel, old, new in M:
    copy_tree(work)
    ok = edit(work, rel, old, new)
    if not ok:
        bad.append(name)
        print("BADPATTERN " + name)
        continue
    rc = run(work)
    if rc == 0:
        missed.append(name)
    print(("caught    " if rc == 1 else "CRASHED   " if rc == 3 else "MISSED    ") + name)
shutil.rmtree(work, ignore_errors=True)
print()
if missed or bad:
    print(f"{len(missed)} MISSED, {len(bad)} BADPATTERN")
    sys.exit(1)
print(f"all {len(M)} faults caught")
