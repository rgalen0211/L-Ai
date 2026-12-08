"""The Voice Match page's look (FACES 12-08 restyle; the words, the ids and the script are unchanged): it loads the maker's house style first, uses the shared tokens and the shared
button classes, has the same '<Page> &middot; Ryagram' title as the other pages, and the old plain look (white page, black text, bare buttons) is gone.
Reads tools/maker-voicematch/ and tools/desktop_maker.py as text only; opens no window and talks to nothing. ASCII only.
Run:  py -I -B tests/test_app_voicematch_page.py        Must-fail: tools/app_voicematch_page_mutants.py"""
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
D = ROOT / "tools" / "maker-voicematch"
html = (D / "voicematch.html").read_text(encoding="utf-8").replace("\r\n", "\n")
css = (D / "voicematch.css").read_text(encoding="utf-8").replace("\r\n", "\n")
js = (D / "voicematch.js").read_text(encoding="ascii")
maker = (ROOT / "tools" / "desktop_maker.py").read_text(encoding="utf-8")
kar = (ROOT / "tools" / "maker-karaoke" / "karaoke.html").read_text(encoding="ascii")
ok = True


def check(cond, what):
    global ok
    print(("  ok   " if cond else "  FAIL ") + what)
    ok = ok and bool(cond)


check("<title>Voice Match &middot; Ryagram</title>" in html and re.search(r"<title>[^<]+ &middot; Ryagram</title>", kar) is not None, "the title is 'Voice Match &middot; Ryagram', the same shape as the other pages")
check(css.startswith('@import url("/maker.css");') and css.count("@import") == 1, "the maker's house style is loaded first")
toks = sorted(set(re.findall(r"var\((--[a-z0-9-]+)", css)))
check(len(toks) >= 5 and all(("\n  " + t + ":") in maker or (t + ":") in maker for t in toks), "every token the page uses is defined in /maker.css: " + ", ".join(toks))
check("--s3" in toks and "--line" in toks and "--radius-sm" in toks and "--ink-2" in toks, "the file rows use the house spacing, line, radius and ink tokens")
check(not re.search(r"#(?:fff|ffffff|111|111111|eee)\b", css, re.I) and "prefers-color-scheme" not in css and "currentColor" not in css, "the old plain look (white page, black text, own dark switch, currentColor border) is gone")
check(not re.search(r"^\s*(?:body|main|button)\b[^{]*\{", css, re.M), "the page no longer restyles body, main or bare buttons itself")
check(html.count('class="button secondary"') == 3 and 'id="vm-go" class="button primary"' in html and 'id="vm-back" class="button secondary"' in html, "the two Choose buttons and Back are secondary buttons and Compare is the primary button")
check('class="lede"' in html and ".lede" in css and "vm-row" in css and "vm-label" in css and "vm-name" in css, "the intro and the file rows have their rules")
ids = ("vm-title", "vm-intro", "vm-rights", "vm-beta", "vm-mine-label", "vm-mine-name", "vm-mine-btn", "vm-ref-label", "vm-ref-name", "vm-ref-btn", "vm-go", "vm-msg", "vm-result", "vm-back")
check(all(f'id="{i}"' in html and (f"$('{i}')" in js) for i in ids), "every id the script reaches is still on the page")
check(re.search(r"[^\x00-\x7f]", html + css) is None, "the page and its stylesheet stay ASCII")
check(not TK_HITS0, "no dialog was reached")
print("RESULT: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
