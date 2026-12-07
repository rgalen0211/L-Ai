"""The game-night tone SWITCH on the Sing page: Kind (default) or Roast and hype; saved in this browser only; Kind sends nothing extra; roast lines are shown beside the plain words (never instead),
as text only. Source-level on sing.html, sing.js, sing.css (the tone table and its banned-words check are tests/test_karaoke_tone.py). ASCII only.
Run:  py -I -B tests/test_app_karaoke_tone_page.py        Must-fail: tools/app_karaoke_tone_page_mutants.py"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent
D = ROOT / "tools" / "maker-karaoke"
html = (D / "sing.html").read_text("ascii").replace("\r\n", "\n")
js = (D / "sing.js").read_text("ascii").replace("\r\n", "\n")
css = (D / "sing.css").read_text("utf-8").replace("\r\n", "\n")
ok = True


def check(cond, what):
    global ok
    print(("  ok   " if cond else "  FAIL ") + what)
    ok = ok and bool(cond)


check('id="tone-kind"' in html and 'id="tone-roast"' in html and "Kind" in html and "Roast and hype" in html and 'type="radio" name="tone"' in html, "the page has the two-way switch, Kind and Roast and hype")
check("checked" not in html and "$('tone-kind').checked = true;" in js, "Kind is the default (set by the page, not by the roast box)")
check("localStorage.setItem(TONE_KEY, tone())" in js and "localStorage.getItem(TONE_KEY) === 'roast'" in js and "sessionStorage" not in js.split("TONE_KEY")[1][:400], "the choice is kept in this browser only (localStorage), not sent anywhere on its own")
check("tone() === 'roast' ? { nudge_s: nudge, tone: 'roast' } : { nudge_s: nudge }" in js, "Kind sends exactly what it always sent; only Roast adds the word 'roast'")
check(re.search(r"r\.lines\.forEach\(l => \{ box\.append\(p\(l\.words, 'line'\)\); if \(l\.tone_words\) box\.append\(p\(l\.tone_words, 'tone-line'\)\)", js) is not None, "each roast line is shown BESIDE the plain line words, never instead of them")
check("r.tone_open ? [p(r.tone_open, 'tone-line')] : []), p(r.timing_words, 'head')" in js and "if (r.tone_close) box.append(p(r.tone_close, 'tone-line'));" in js and "box.append(p(r.caveat, 'note'), p(r.beta, 'note'))" in js, "the opening line comes first, the closing line last, the caveat and Beta notes stay")
check("e.textContent = text" in js and "innerHTML" not in js, "everything on the page is set as plain text (no innerHTML)")
check(".tone-line" in css, "the roast lines have their own look")
check(re.search(r"[^\x00-\x7f]", html + js) is None, "the pages stay ASCII")
print("RESULT: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
