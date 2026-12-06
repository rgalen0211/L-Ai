"""The Karaoke FIRST page's layout (FACES 12-06 restyle; the words are unchanged): the page leads with the Sing card, the three files and Score sit below it as one group, the Result follows,
the rights and Beta notes are small print at the bottom, and Back is a styled button. Reads karaoke.html and karaoke.css only; talks to nothing. ASCII only (the page is served as ascii).
Run:  py -I -B tests/test_app_karaoke_page.py        Must-fail: tools/app_karaoke_page_mutants.py"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent
html = (ROOT / "tools" / "maker-karaoke" / "karaoke.html").read_text(encoding="ascii").replace("\r\n", "\n")
css = (ROOT / "tools" / "maker-karaoke" / "karaoke.css").read_text(encoding="utf-8").replace("\r\n", "\n")
ok = True


def check(cond, what):
    global ok
    print(("  ok   " if cond else "  FAIL ") + what)
    ok = ok and bool(cond)


def at(s):
    return html.find(s)


check(0 < at('id="kar-intro"') < at('id="kar-sing"') < at('id="kar-take-label"'), "the Sing card comes right after the intro and before the three files")
check(at('id="kar-sing"') > 0 and 'class="kar-hero"' in html and at('class="kar-hero"') < at('id="kar-sing"') < at('class="kar-files"'), "the Sing link sits inside its own hero card")
check(at('id="kar-go"') > at('id="kar-target-btn"') and at('class="kar-files"') < at('id="kar-go"') < at('id="kar-result"'), "Score stays inside the files group, above the result")
check(at('id="kar-result"') < at('id="kar-rights"') and at('id="kar-rights"') < at('id="kar-beta"') < at('id="kar-back"'), "the rights and Beta notes are small print after the result, and Back is last")
check('id="kar-back" class="button secondary"' in html, "Back is a styled button, not a bare link")
check(all(f'id="kar-{k}-name"' in html for k in ("take", "lrc", "target")) and html.count('class="button secondary"') >= 4, "the three file rows and their buttons are still there")
check(all(re.search(re.escape(sel) + r"\s*\{", css) for sel in (".kar-hero", ".kar-files", ".kar-notes", ".lede")) and "border: 1px solid var(--accent" in css, "the stylesheet styles the hero card, the files group, the notes and the intro")
check(css.count("@import") == 1 and css.startswith('@import url("/maker.css");'), "the maker's house style is still loaded first")
check(re.search(r"[^\x00-\x7f]", html) is None, "the page stays ASCII")
print("RESULT: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
