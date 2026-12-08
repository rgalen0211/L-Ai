"""The Karaoke phone page's look (FACES 12-08 restyle; the words, the ids and the script are unchanged): its stylesheet carries the app's house tokens (same names and values as /maker.css),
uses pill buttons with an orange Start/Send, keeps every touch target at 44 px or more, and wraps on a 360 px phone and at large text. The old light-and-dark look is gone. It stays self-contained
(no @import, no url()), because karaoke_phone.py serves only its own files under a style-src 'self' policy. Reads tools/maker-karaoke/ and tools/desktop_maker.py as text only; opens no window and
talks to nothing. ASCII only.
Run:  py -I -B tests/test_app_karaoke_phone_page.py        Must-fail: tools/app_karaoke_phone_page_mutants.py"""
import os
import re
import sys
from pathlib import Path

# ---- no real dialog, even in-process (same guard as tests/test_app_look.py): nothing here imports tkinter, but a stub keeps it that way
os.environ["RYAGRAM_NO_DIALOGS"] = "1"
import types  # noqa: E402

_tk0 = types.ModuleType("tkinter")
TK_HITS0 = []
_tk0.Tk = lambda *a, **k: TK_HITS0.append(1)
sys.modules["tkinter"] = _tk0
# ---- end guard

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent
D = ROOT / "tools" / "maker-karaoke"
html = (D / "phone.html").read_text(encoding="utf-8").replace("\r\n", "\n")
css = (D / "phone.css").read_text(encoding="utf-8").replace("\r\n", "\n")
maker = (ROOT / "tools" / "desktop_maker.py").read_text(encoding="utf-8")
ok = True


def check(cond, what):
    global ok
    print(("  ok   " if cond else "  FAIL ") + what)
    ok = ok and bool(cond)


def root_tokens(text):
    m = re.search(r":root\{([^}]*)\}", text)
    return dict(re.findall(r"(--[a-z0-9-]+):([^;]+)", m.group(1))) if m else {}


mk = root_tokens(maker)
ph = root_tokens(css)
same = ("--bg", "--paper", "--soft", "--ink", "--ink-2", "--muted", "--line", "--line-2", "--accent", "--accent-ink", "--ok", "--warn", "--bad", "--radius", "--radius-sm", "--s3", "--s4", "--shadow-1", "--surface-2")
check(all(k in ph and ph[k] == mk.get(k) for k in same), "the page's colour, spacing and surface tokens equal the house tokens in /maker.css")
check(ph.get("--brand") == "var(--accent)" and ph.get("--brand-ink") == "var(--accent-ink)", "the page's own --brand names point at the house orange")
check(not re.search(r"#(?:fff|ffffff|111|eee)\b", css, re.I) and "prefers-color-scheme" not in css, "the old white-and-black light-and-dark look is gone")
check(not re.search(r"@import|url\(|https?:", css), "the stylesheet stays self-contained (no import, no url, no address)")
check(re.search(r"(?m)^\.button, button \{[^}]*border-radius: 999px", css) is not None and "button#rec, button#send { background-color: #ff8a3c" in css, "buttons are pills and Start/Send is the house orange")
check(re.search(r"(?m)^\.button, button \{[^}]*min-height: 44px", css) is not None and re.search(r"(?m)^input#code \{[^}]*min-height: 44px", css) is not None, "the buttons and the code field are at least 44 px tall")
check("[hidden] { display: none !important; }" in css and "max-width: 100%" in css and "width: min(12rem, 100%)" in css and "overflow-wrap: anywhere" in css, "nothing forces a sideways scroll at 360 px, and the hidden controls stay hidden")
check(not re.search(r"font(-size)?:[^;}]*\d+px", css) and "1.1rem" in css and not re.search(r"(?<![\w-])height: *\d+px", css), "text sizes are in rem (they grow with large text) and no box is a fixed pixel height")
check("meter#level {" in css and "canvas#wave {" in css and "input#code {" in css and ".note {" in css and "#msg {" in css, "the page's own ids and note class still have their rules")
toks = sorted(set(re.findall(r"var\((--[a-z0-9-]+)", css)))
check(all(t in ph for t in toks), "every token the stylesheet uses is defined in it: " + ", ".join(toks))
check(all(f'id="{i}"' in html for i in ("code", "rec", "stop", "level", "wave", "reload", "chosen", "send", "msg")) and 'href="phone.css"' in html and "@import" not in html, "the page still has its ids and loads its own stylesheet")
check(re.search(r"[^\x00-\x7f]", html + css) is None, "the page and its stylesheet stay ASCII")
check(not TK_HITS0, "no dialog was reached")
print("RESULT: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
