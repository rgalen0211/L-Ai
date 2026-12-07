"""Walk 5 finding A1 (CONNECT 12-03): the desktop app's page carries the Ryagram mark: the tab icon, the logo beside the name, and the page's own name is Ryagram (no 'Desktop maker', no L'Ai).
The mark is the 128 px frame of the site icon, byte for byte. Must-fails: tests/app_icon_mutants.py.   py -B tests/test_app_icon.py"""
from __future__ import annotations

import hashlib
import http.client
import json
import struct
import sys
import tempfile
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "   <- " + str(detail)[:300]))
    if not ok:
        FAILS.append(name)


import desktop_maker as D  # noqa: E402
import ryagram_icon as I  # noqa: E402

b = I.png()
check("I1 the mark is a real PNG, 128 by 128 pixels", b[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", b[16:24]) == (128, 128), b[:24])
PINS = json.loads((HERE.parent / "brand" / "PINS.json").read_text(encoding="utf-8"))
check("I2 its SHA-256 is the one pinned in brand/PINS.json (no silent change)", hashlib.sha256(b).hexdigest() == PINS["png128_sha256"] == I.PNG_128_SHA256, hashlib.sha256(b).hexdigest())
ico = HERE.parent / "brand" / "Ryagram.ico"
if ico.is_file():
    d = ico.read_bytes()
    n = struct.unpack("<H", d[4:6])[0]
    frames = {}
    for i in range(n):
        w, h, _, _, _, _, size, off = struct.unpack("<BBBBHHII", d[6 + 16 * i:22 + 16 * i])
        frames[w or 256] = d[off:off + size]
    check("I3 it is byte for byte the 128 px frame of the logo icon (brand/Ryagram.ico), the file pinned in brand/PINS.json", frames.get(128) == b and hashlib.sha256(d).hexdigest() == PINS["ico_sha256"], hashlib.sha256(d).hexdigest()[:16])
else:
    print("SKIPPED  I3 brand/Ryagram.ico is not beside the tests here (a scratch copy): the byte compare with the logo icon is NOT RUN in this copy")

page = D.page_html()      # the page with its top bar (FACES 12-06: the brand moved from the h1 into the bar)
check("I4 the page names itself Ryagram: the tab title and the heading, and neither says Desktop maker or L'Ai", "&middot; Ryagram</title>" in page and "<span>Ryagram</span>" in page and "<h1>Desktop maker" not in page and "<title>Desktop maker" not in page and "L'Ai" not in page and "L’Ai" not in page, None)
check("I5 the tab icon and the logo beside the name both come from the app's own address (no other website)", 'rel="icon" type="image/png" href="/ryagram-mark.png"' in page and '<img src="/ryagram-mark.png" alt="" width="32" height="32">' in page, None)
check("I6 the stylesheet has the logo's size, and the page script and sheet use no inline style", ".brand-mark{" in D.CSS and "style=" not in page, None)
check("I7 the mark travels in the app: ryagram_icon.py is a runtime tool of the bundle", "ryagram_icon.py" in __import__("make_app_bundle").RUNTIME_TOOLS, None)

with tempfile.TemporaryDirectory() as tmp:
    saved = {k: D.STATE.get(k) for k in ("token", "port")}
    D.STATE.update(token="tok-icon")
    srv = D.LocalServer(("127.0.0.1", 0), D.Handler)
    port = srv.server_address[1]
    D.STATE["port"] = port
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def get(path, host=None):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        c.putrequest("GET", path, skip_host=True)
        c.putheader("Host", host or "127.0.0.1:%d" % port)
        c.endheaders()
        r = c.getresponse()
        data = r.read()
        h = {k.lower(): v for k, v in r.getheaders()}
        c.close()
        return r.status, h, data

    try:
        for p in ("/ryagram-mark.png", "/favicon.ico"):
            s, h, d = get(p)
            check(f"I8 {p}: 200, image/png, the mark's own bytes, nosniff, not kept by the browser", s == 200 and h.get("content-type") == "image/png" and d == b and h.get("x-content-type-options") == "nosniff" and "no-store" in h.get("cache-control", ""), (s, h.get("content-type")))
        s, h, d = get("/ryagram-mark.png", host="evil.example")
        check("I9 a request for another host name is refused (as the stylesheet's is)", s == 403 and d != b, s)
        s, h, d = get("/?t=tok-icon")
        check("I10 the page itself opens with the token and names the mark's address", s == 200 and b"/ryagram-mark.png" in d and b"<title>Home &middot; Ryagram</title>" in d, s)
    finally:
        srv.shutdown()
        srv.server_close()
        D.STATE.update(saved)

print()
print("FAILED: " + ", ".join(FAILS) if FAILS else "all checks passed")
sys.exit(1 if FAILS else 0)
