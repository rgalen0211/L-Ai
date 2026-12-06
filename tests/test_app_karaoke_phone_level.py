"""The phone page's level meter must MOVE, or say it cannot (Ryan's iPhone walk 12-06: a flat white bar the whole song). Runs the REAL phone.js in node against a fake phone whose AudioContext behaves like iOS:
born suspended, and only running if resume() was called inside the tap, before the Allow prompt. Also: a refused first try says Reload first (then the exact settings path) and offers a Reload button, the code survives a
reload, the waveform is drawn, and a meter that cannot run is said in words and never reports a level to the computer. Invented signals only. Needs node (exit 2 and a loud line when missing).
Run:  py -I -B tests/test_app_karaoke_phone_level.py        Must-fail: tools/app_karaoke_phone_level_mutants.py"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent
D = ROOT / "tools" / "maker-karaoke"
node = shutil.which("node")
if not node:
    print("NOT RUN: node is not on PATH. Nothing was proved.")
    sys.exit(2)
ok = True


def check(cond, what):
    global ok
    print(("  ok   " if cond else "  FAIL ") + what)
    ok = ok and bool(cond)


r = subprocess.run([node, str(HERE / "phone_level_harness.js"), str(D / "phone.js")], capture_output=True, text=True, timeout=120)
res = {}
if r.returncode == 0:
    res = {x["name"]: x for x in json.loads(r.stdout.strip().splitlines()[-1])}
else:
    print(r.stderr[-600:])
check(len(res) == 5, "the real phone.js runs in the fake phone, all five scenarios")
a, n, m, dc, ds = (res.get(k, {}) for k in ("ios_ok", "never_runs", "muted", "denied_chrome", "denied_safari"))
num = lambda x: x if isinstance(x, (int, float)) else 0
check(num(a.get("level")) > 0.1 and a.get("levelRowHidden") is False and a.get("msg") == "", "the level bar MOVES when the phone's audio was resumed in the tap (an iOS-style suspended context otherwise)")
check(a.get("strokes", 0) > 0, "the waveform is drawn")
check(a.get("recPosts") and all(isinstance(p.get("lvl"), (int, float)) for p in a.get("recPosts", [])), "a working meter sends its level to the computer")
check(n.get("levelRowHidden") is True and n.get("msg", "").startswith("Level meter not available; your recording is still being made"), "a context that cannot run: the bar is hidden and the page says the meter is not available")
check(n.get("recPosts") and all("lvl" not in p for p in n.get("recPosts", [])), "a meter that cannot run never sends a level (no flat bar passed off as a working one)")
check(m.get("msg", "").startswith("The microphone hears nothing yet"), "about 3 s of exact silence is said in words, not shown as a working bar")
check(dc.get("msg", "").startswith("Reload this page first") and "Settings, then Chrome" in dc.get("msg", "") and "Or open this page in Safari" in dc.get("msg", ""), "a refused first try on iPhone Chrome says Reload first, then the Settings path, then Safari")
check(ds.get("msg", "").startswith("Reload this page first") and "aA button" in ds.get("msg", ""), "on iPhone Safari it says Reload first, then the aA path")
check(dc.get("reloadRowHidden") is False and a.get("reloadRowHidden") is True, "a Reload button shows after a refusal and not otherwise")
check(dc.get("ctxClosed") is True and dc.get("blocked") == [{"s": "blocked", "br": "chrome-ios", "why": "denied"}] and ds.get("blocked") == [{"s": "blocked", "br": "safari-ios", "why": "denied"}], "a refusal closes the audio context and tells the computer 'blocked, denied' with the browser as one fixed word")
check(a.get("stored") == "ABCDEF", "the code is kept for the reload")
html = (D / "phone.html").read_text("ascii")
check('id="wave"' in html and 'id="reload"' in html and re.search(r"[^\x00-\x7f]", html + (D / "phone.js").read_text("ascii")) is None, "the page has the waveform and the Reload button, and stays ASCII")
print("RESULT: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
