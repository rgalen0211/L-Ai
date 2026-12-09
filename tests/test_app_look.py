"""FACES 12-08: the desktop app takes WEB's updated house tokens (CSS only, words unchanged), and a browser that opens a refused or unknown address gets a small styled page.
THE REAL DIALOG IS NEVER SHOWN HERE (guard block below). Invented token only; no media; the server is the real tools/desktop_maker.py on a free 127.0.0.1 port over a read-only engine folder.

  A  the tokens: new values present in /maker.css, old values gone from every stylesheet the app serves; headings system sans 800; h3 700; wordmark still serif; header on the house tint
  B  contrast: every text pair on the changed grounds reads at 4.5:1 or better (numbers printed)
  C  no sideways scroll rule was touched (body overflow-x:clip, nav scroll, the error page has a viewport and no fixed width)
  D  403 and 404 over real HTTP: HTML for a browser (Accept text/html), JSON exactly as before for a fetch, an /api/ call and a request with no Accept
  E  the error page: new words, no path, no token, no engine text, its own content policy, no script

    py -I -B tests/test_app_look.py         (prints ok / FAIL lines, exits 1 on a failure)
Must-fails: tools/app_look_mutants.py plants one fault at a time."""
from __future__ import annotations

import os
import re
import sys
import tempfile
import threading
import types
from pathlib import Path

# ---- no real dialog, even in-process: tkinter is replaced BEFORE anything imports it, and subprocess.run refuses a dialog command (FACES 12-07)
os.environ["RYAGRAM_NO_DIALOGS"] = "1"
_tk0 = types.ModuleType("tkinter")
_fd0 = types.ModuleType("tkinter.filedialog")
TK_HITS0 = []


def _no_tk_dialog0(*a, **k):
    TK_HITS0.append(1)          # nothing is drawn: it answers "cancelled" and the check at the end of the test FAILS
    return ""


_fd0.askdirectory = _fd0.askopenfilename = _fd0.askopenfilenames = _fd0.asksaveasfilename = _no_tk_dialog0
_tk0.filedialog = _fd0
_tk0.Tk = _no_tk_dialog0
sys.modules["tkinter"] = _tk0
sys.modules["tkinter.filedialog"] = _fd0
import subprocess as _sp0  # noqa: E402

_real_run0 = _sp0.run
DIALOG_REFUSED0 = []


def _no_dialog_run0(cmd, *a, **k):
    text = " ".join(map(str, cmd)) if isinstance(cmd, (list, tuple)) else str(cmd)
    if "filedialog" in text or "askdirectory" in text or ("ryagram_folder_pick" in text and "--com" in text):
        DIALOG_REFUSED0.append(text[:60])
        raise AssertionError("a test tried to open a real file or folder dialog: stub every picker it can reach")
    return _real_run0(cmd, *a, **k)


_sp0.run = _no_dialog_run0
# ---- end guard

import http.client  # noqa: E402
import json  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))
ENGINE = Path(os.environ.get("MERGED_PAGE_ENGINE") or os.path.join(tempfile.gettempdir(), "Ryagram-songreq-1206"))     # read only
FAILS = []


def check(ok, what):
    print(("  ok   " if ok else "  FAIL ") + what)
    if not ok:
        FAILS.append(what)


import desktop_maker as dm  # noqa: E402
import maker_app_shell as shell  # noqa: E402

CSS = dm.CSS
SHELL = shell.css_text()
SHEETS = {"maker.css": CSS, "shell": SHELL}
for f in sorted((TOOLS).glob("maker-*/*.css")):
    SHEETS[f.parent.name + "/" + f.name] = f.read_text(encoding="utf-8")
OLD_HEX = ("#0b0c11", "#12141c", "#1a1c26", "#9cc0f2", "#85858f")
OLD_RGBA = ("rgba(11,12,17", "rgba(11, 12, 17")

# ------------------------------------------------------------------------------------------------ A  the tokens
print("A  the tokens")
for tok in ("--bg:#14141a;", "--paper:#1b1b23;", "--soft:#23232d;", "--faint:#8f8f99;", "--link:#8fb6ea;", "--header-bg:rgba(20,20,26,.92);"):
    check(tok in CSS, f"/maker.css carries {tok}")
check(not [(n, o) for n, s in SHEETS.items() for o in OLD_HEX + OLD_RGBA if o in s.lower()], "the old values (page 0b0c11, paper 12141c, soft 1a1c26, link 9cc0f2, faint 85858f, rgba 11,12,17) are in none of the app's stylesheets")
h1 = CSS.split("\nh1{")[1].split("}")[0]
h2 = CSS.split("\nh2{")[1].split("}")[0]
h3 = CSS.split("\nh3{")[1].split("}")[0]
check(h1.startswith("font:800 ") and "var(--sans)" in h1 and "var(--serif)" not in h1 and "letter-spacing:-.03em" in h1 and "text-wrap:balance" in h1, "h1 is system sans 800, -.03em, balanced wrap: " + h1[:70])
check(h2.startswith("font:800 ") and "var(--sans)" in h2 and "var(--serif)" not in h2 and "letter-spacing:-.03em" in h2 and "text-wrap:balance" in h2, "h2 is system sans 800, -.03em, balanced wrap: " + h2[:70])
check(h3.startswith("font:700 "), "h3 is 700")
check(".app-brand{" in SHELL and "var(--serif)" in SHELL.split(".app-brand{")[1].split("}")[0], "the serif wordmark in the top bar is unchanged")
top = SHELL.split(".app-top{")[1].split("}")[0]
check("background:var(--header-bg)" in top and "backdrop-filter:blur(8px)" in top and "border-bottom:1px solid var(--line-2)" in top, "the top bar takes the house tint, a blur and a 1px border")
check("--accent:#ff8a3d" in CSS and "--accent-2:#ffb27a" in CSS and "border-radius:999px" in CSS.split(".button{")[1].split("}")[0] and "--radius:20px" in CSS and "color-scheme:dark" in CSS, "the dark theme, the orange accent, the pill button and the 20px card radius are unchanged")
for n in ("song-mount", "amv-mount"):
    s = [v for k, v in SHEETS.items() if k.endswith(("song.css", "amv.css")) and n in v]
    check(bool(s) and all("var(--" in x for x in s), f"the scoped {n} board still reads the page's variables")

# ------------------------------------------------------------------------------------------------ B  contrast


def lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def ratio(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


print("B  contrast")
BG, PAPER, SOFT = "#14141a", "#1b1b23", "#23232d"
pairs = {"ink on bg": ("#f4f3ef", BG), "ink on paper": ("#f4f3ef", PAPER), "ink-2 on bg": ("#c9c8c2", BG), "ink-2 on paper": ("#c9c8c2", PAPER), "ink-2 on soft": ("#c9c8c2", SOFT),
         "muted on bg": ("#9a99a3", BG), "muted on paper": ("#9a99a3", PAPER), "muted on soft": ("#9a99a3", SOFT), "faint on bg": ("#8f8f99", BG), "faint on paper": ("#8f8f99", PAPER),
         "link on bg": ("#8fb6ea", BG), "link on paper": ("#8fb6ea", PAPER), "link on soft": ("#8fb6ea", SOFT), "accent-2 on bg": ("#ffb27a", BG), "accent-2 on paper": ("#ffb27a", PAPER),
         "bad on bg": ("#ffb4a8", BG), "bad on paper": ("#ffb4a8", PAPER), "ok on bg": ("#8fe3cf", BG), "ok on paper": ("#8fe3cf", PAPER), "warn on bg": ("#f0c05a", BG), "warn on paper": ("#f0c05a", PAPER)}
nums = {k: round(ratio(*v), 2) for k, v in pairs.items()}
print("     " + "; ".join(f"{k} {v}" for k, v in nums.items()))
check(all(v >= 4.5 for v in nums.values()), "every text pair reads at 4.5:1 or better on the new grounds: lowest " + str(min(nums.items(), key=lambda kv: kv[1])))
check(ratio("#1a1008", "#ff7a26") >= 4.5 and ratio("#1a1008", "#ffa05c") >= 4.5, "the primary button text is unchanged and still reads at 4.5:1")

# ------------------------------------------------------------------------------------------------ C  no sideways scroll rule touched
print("C  no sideways scroll rule touched")
check("overflow-x:clip" in CSS.split("\nbody{")[1].split("}")[0], "body keeps overflow-x:clip")
check("overflow-x:auto" in SHELL.split(".app-nav{")[1].split("}")[0] and "min-width:0" in SHELL.split(".app-nav{")[1].split("}")[0], "the top bar's nav keeps its own scroll and min-width:0")
check("img,video{max-width:100%}" in CSS and "main{max-width:860px" in CSS, "media stays inside its box and main keeps its max width")
# ------------------------------------------------------------------------------------------------ D  403 and 404 over real HTTP
print("D  403 and 404 over real HTTP")
if not (ENGINE / "ryagram" / "local" / "engine.py").is_file():
    check(False, f"the read-only engine folder {ENGINE} is not here: part D DID NOT RUN")
    PAGES = {}
else:
    tmp = Path(tempfile.mkdtemp(prefix="app-look-"))
    for d in ("rec", "work", "films"):
        (tmp / d).mkdir()
    TOK = "tok-A_b.9"
    srv = dm.make_server(ENGINE, tmp / "rec", tmp / "work", tmp / "films", port=0, token=TOK)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = dm.STATE["port"]
    HTML = {"Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8"}

    def get(path, headers=None, host=None):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
        c.putrequest("GET", path, skip_host=True)
        c.putheader("Host", host or f"127.0.0.1:{port}")
        for k, v in (headers or {}).items():
            c.putheader(k, v)
        c.endheaders()
        r = c.getresponse()
        out = (r.status, {k.lower(): v for k, v in r.getheaders()}, r.read())
        c.close()
        return out
    PAGES = {}
    try:
        cases = {"wrong token": (f"/?t=wrong", 403), "no token": ("/", 403), "unknown address": (f"/nothing-here?t={TOK}", 404), "unknown with the token": (f"/zzz/qqq.html", 404)}
        for name, (path, want) in cases.items():
            st, h, body = get(path, HTML)
            if st != want and name == "unknown address":
                pass
            PAGES[name] = (st, h, body)
        st, h, body = get(f"/?t=wrong", HTML)
        check(st == 403 and h["content-type"].startswith("text/html") and body.startswith(b"<!doctype html>") and dm.ERROR_PAGE_403.encode() in body, "a browser with a wrong token gets a 403 HTML page that says " + dm.ERROR_PAGE_403)
        st, h, body = get("/", HTML)
        check(st == 403 and h["content-type"].startswith("text/html") and dm.ERROR_PAGE_403.encode() in body, "a browser with no token gets the same 403 page")
        st, h, body = get("/?t=wrong&x=C:/Users/secret/film.mp4", HTML)
        check(st == 403 and b"secret" not in body and b"film.mp4" not in body and b"wrong" not in body and b"C:" not in body, "the 403 page for a wrong token repeats no part of the address (no path, no query)")
        st, h, body = get(f"/?t={TOK}", HTML, host="evil.example")
        check(st == 403 and h["content-type"].startswith("text/html") and b"evil" not in body and TOK.encode() not in body, "another host name: the 403 page, and it repeats neither the host nor the token")
        st, h, body = get("/nothing-here", HTML)
        check(st in (403, 404) and h["content-type"].startswith("text/html"), f"an unknown address without the token is an HTML page too (status {st})")
        st, h, body = get(f"/nothing-here?t={TOK}", HTML)
        check(st == 404 and h["content-type"].startswith("text/html") and dm.ERROR_PAGE_404.encode() in body and b"nothing-here" not in body, "an unknown address with the token: a 404 HTML page that says " + dm.ERROR_PAGE_404 + " and does not repeat the path")
        # JSON exactly as before
        for hd, lab in (({}, "no Accept"), ({"Accept": "*/*"}, "Accept */* (a fetch)"), ({"Accept": "application/json"}, "Accept application/json")):
            st, h, body = get("/?t=wrong", hd)
            check(st == 403 and h["content-type"] == "application/json; charset=utf-8" and json.loads(body) == {"error": "Open the address the server printed when it started (it has the token in it)."}, f"a wrong token with {lab}: the JSON answer, word for word")
            st, h, body = get(f"/nothing-here?t={TOK}", hd)
            check(st == 404 and h["content-type"] == "application/json; charset=utf-8" and json.loads(body) == {"error": "Not found."}, f"an unknown address with {lab}: the JSON answer, word for word")
        st, h, body = get("/api/nothing-here", HTML)
        check(st in (403, 404) and h["content-type"].startswith("application/json"), f"an /api/ address stays JSON even when the Accept header names text/html (status {st})")
        st, h, body = get(f"/api/nothing-here", {"Accept": "text/html", "X-Maker-Token": TOK})
        check(st == 404 and h["content-type"].startswith("application/json") and json.loads(body) == {"error": "Not found."}, "an /api/ address with the token and text/html: 404 JSON")
        st, h, body = get(f"/?t={TOK}", HTML)
        check(st == 200 and h["content-type"].startswith("text/html") and b"This page is not available." not in body, "the real page still opens with the token (200)")
        st, h, body = get("/maker.css", {"Accept": "text/css,*/*;q=0.1"})
        check(st == 200 and b"--bg:#14141a;" in body, "/maker.css served by the real server carries the new page colour")
    finally:
        srv.shutdown()

# ------------------------------------------------------------------------------------------------ E  the error page itself
print("E  the error page")
page = dm.error_page_html(dm.ERROR_PAGE_403)
check(dm.ERROR_PAGE_403 == "This page is not available." and dm.ERROR_PAGE_404 == "That address is not found.", "the two new sentences are the ones listed for the owner's yes")
check(all(s.isascii() and not re.search(r"[A-Za-z]:\\|/|\.(mkv|mp4|py)|token|json|http|error|python|server", s, re.I) for s in (dm.ERROR_PAGE_403, dm.ERROR_PAGE_404)), "the new sentences are plain ASCII with no path and no program word")
check("<script" not in page and "http" not in page.lower() and "src=" not in page and "href=" not in page, "the page has no script, no web address, no link and no image")
check("default-src 'none'" in dm.ERROR_PAGE_CSP and "script-src" not in dm.ERROR_PAGE_CSP and "connect-src" not in dm.ERROR_PAGE_CSP and "frame-ancestors 'none'" in dm.ERROR_PAGE_CSP, "its own content policy allows no script and no connection")
check("#14141a" in page and "#0b0c11" not in page and "font:800" in page and "Iowan Old Style" in page, "it wears the new look: page colour 14141a, headings 800, the serif wordmark")
check('name="viewport"' in page and "width:" not in re.sub(r"max-width:\d+rem", "", dm.ERROR_PAGE_CSS).replace("min-width", ""), "it has a viewport and no fixed width (no sideways scroll)")
check(PAGES == {} or all(b"Traceback" not in v[2] and b"error" not in v[2].lower().replace(b"noindex", b"") for v in PAGES.values() if v[1]["content-type"].startswith("text/html")), "no raw engine text or the word error on any HTML answer")
check(dm.Handler._json.__code__.co_names.count("error_page_html") == 1 and "ERROR_PAGE_SAYS" in dm.Handler._json.__code__.co_names, "the page text comes only from fixed constants (a fixed list of two sentences or the two new ones), never from a request")

print("the end: no dialog was reached")
check(not TK_HITS0 and not DIALOG_REFUSED0, f"no picker was reached in this whole run (tk hits {len(TK_HITS0)}, refused dialog commands {len(DIALOG_REFUSED0)})")
print()
print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
sys.exit(1 if FAILS else 0)
