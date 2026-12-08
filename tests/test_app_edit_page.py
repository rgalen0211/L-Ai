"""The Edit your film page's look (FACES 12-08 restyle; the words, the ids and the script are unchanged): its stylesheet carries the app's house tokens (same names and values as /maker.css),
uses pill buttons with an orange primary, the house panels and fields, and the old green light-and-dark look is gone. It stays self-contained (no @import, no url()), because maker_edit.py
serves only the edit files under a style-src 'self' policy. Reads tools/maker-edit/ and tools/desktop_maker.py as text only; opens no window and talks to nothing. ASCII only.
Run:  py -I -B tests/test_app_edit_page.py        Must-fail: tools/app_edit_page_mutants.py"""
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
D = ROOT / "tools" / "maker-edit"
html = (D / "edit.html").read_text(encoding="utf-8").replace("\r\n", "\n")
css = (D / "edit.css").read_text(encoding="utf-8").replace("\r\n", "\n")
js = (D / "edit.js").read_text(encoding="utf-8")
maker = (ROOT / "tools" / "desktop_maker.py").read_text(encoding="utf-8")
kar = (ROOT / "tools" / "maker-karaoke" / "karaoke.html").read_text(encoding="ascii")
ok = True


def check(cond, what):
    global ok
    print(("  ok   " if cond else "  FAIL ") + what)
    ok = ok and bool(cond)


def root_tokens(text):
    m = re.search(r":root\{([^}]*)\}", text)
    return dict(re.findall(r"(--[a-z0-9-]+):([^;]+)", m.group(1))) if m else {}


mk = root_tokens(maker)
ed = root_tokens(css)
check("<title>Edit your film &middot; Ryagram</title>" in html and re.search(r"<title>[^<]+ &middot; Ryagram</title>", kar) is not None, "the title is 'Edit your film &middot; Ryagram', the same shape as the other pages")
same = ("--bg", "--paper", "--soft", "--ink", "--ink-2", "--muted", "--line", "--line-2", "--accent", "--accent-ink", "--ok", "--warn", "--bad", "--radius", "--radius-sm", "--s3", "--s4", "--shadow-1", "--surface-2")
check(all(k in ed and ed[k] == mk.get(k) for k in same), "the page's colour, spacing and surface tokens equal the house tokens in /maker.css")
check(ed.get("--brand") == "var(--accent)" and ed.get("--brand-ink") == "var(--accent-ink)", "the page's own --brand names point at the house orange")
check(not re.search(r"#(?:fff|ffffff|f3f6f5|14201d)\b", css, re.I) and "prefers-color-scheme" not in css and "0d7a64" not in css.lower(), "the old green light-and-dark look is gone")
check(not re.search(r"@import|url\(|https?:", css), "the stylesheet stays self-contained (no import, no url, no address)")
check(re.search(r"(?m)^button\{[^}]*border-radius:999px", css) is not None and "button.primary{background-color:#ff8a3c" in css, "buttons are pills and the primary button is the house orange")
check("[role=tab]{border-radius:999px}" in css and ".panel{background:var(--surface)" in css and ".stage{background:var(--surface)" in css, "the tabs, the panel and the stage use the house shapes")
check("var(--radius" in css and "var(--line-2)" in css and "var(--s" in css, "the rules use the house radius, line and spacing tokens")
toks = sorted(set(re.findall(r"var\((--[a-z0-9-]+)", css)))
check(all(t in ed or t == "--u" for t in toks), "every token the stylesheet uses is defined in it: " + ", ".join(toks))
check("class: 'primary'" in js and "button.card" in css and "[role=tab]" in css and "button.primary" in css, "the script's own class names (primary, card, tab) still have their rules")
ids = ("top", "live", "stage", "strip", "warns", "panels")
check(all(f'id="{i}"' in html for i in ids) and 'href="edit.css"' in html and "@import" not in html, "the page still has its six ids and loads its own stylesheet")
check(re.search(r"[^\x00-\x7f]", html + css) is None, "the page and its stylesheet stay ASCII")
check(not TK_HITS0, "no dialog was reached")
print("RESULT: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
