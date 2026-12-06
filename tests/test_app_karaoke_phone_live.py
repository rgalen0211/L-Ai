"""The phone tells the computer what it is doing, and the computer shows it live (Ryan's iPhone walk 12-06: he sang a whole song before noticing the phone was not recording).
PC side: the state words, the level, whether Start may be pressed and whether a mid-song alert is said, are one pure function in sing.js that this test RUNS in node on invented states.
Phone side: source-level (the phone reports joined / allowed / blocked / recording / stopped / sent to /k/status with the code header; the exact iPhone settings paths).
Run:  py -I -B tests/test_app_karaoke_phone_live.py        Must-fail: tools/app_karaoke_phone_live_mutants.py        (needs node; exit 2 and a loud line when it is missing)"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent
D = ROOT / "tools" / "maker-karaoke"
rd = lambda n: (D / n).read_text(encoding="ascii").replace("\r\n", "\n")
sing_js, sing_html, ph_js = rd("sing.js"), rd("sing.html"), rd("phone.js")
node = shutil.which("node")
if not node:
    print("NOT RUN: node is not on PATH. Nothing was proved.")
    sys.exit(2)
ok = True


def check(cond, what):
    global ok
    print(("  ok   " if cond else "  FAIL ") + what)
    ok = ok and bool(cond)


m = re.search(r"// PHONE-STATE-BEGIN\n(.*?)// PHONE-STATE-END", sing_js, re.S)
check(m is not None, "sing.js holds the phone-state function between its markers")
CASES = {
    "none": None,
    "joined": {"s": "joined", "age_s": 1},
    "allowed": {"s": "allowed", "age_s": 1},
    "blocked": {"s": "blocked", "why": "denied", "age_s": 1},
    "blocked_chrome": {"s": "blocked", "why": "denied", "br": "chrome-ios", "age_s": 1},
    "blocked_safari": {"s": "blocked", "why": "denied", "br": "safari-ios", "age_s": 1},
    "blocked_odd": {"s": "blocked", "why": "denied", "br": "<b>x</b>", "age_s": 1},
    "rec": {"s": "recording", "lvl": 0.4, "age_s": 1},
    "rec_nolvl": {"s": "recording", "age_s": 1},
    "rec_loud": {"s": "recording", "lvl": 7, "age_s": 0},
    "rec_quiet": {"s": "recording", "lvl": 0.4, "age_s": 9},
    "stopped": {"s": "stopped", "age_s": 2},
    "early": {"s": "stopped", "why": "early", "age_s": 2},
    "sent": {"s": "sent", "age_s": 2},
}
res = {}
if m:
    tmp = Path(tempfile.mkdtemp(prefix="phonelive-", dir=os.environ.get("TEMP") or None))
    try:
        (tmp / "t.js").write_text("(function () {\n" + m.group(1) + "\nconst C = " + json.dumps(CASES) + ";\nconst o = {}; for (const k of Object.keys(C)) o[k] = phoneView(C[k]);\nconsole.log(JSON.stringify(o));\n})();\n", encoding="ascii")
        r = subprocess.run([node, str(tmp / "t.js")], capture_output=True, text=True, timeout=60)
        res = json.loads(r.stdout) if r.returncode == 0 else {}
        if r.returncode:
            print(r.stderr[-500:])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
g = lambda k: res.get(k, {})
check(bool(res), "the function runs in node on every state")
check(g("none").get("canStart") is False and "Waiting for the phone to join" in g("none").get("text", ""), "before the phone joins: Waiting for the phone to join, Start not allowed")
check(g("joined").get("canStart") is False and "Phone joined" in g("joined").get("text", ""), "phone joined, not recording: Start not allowed")
check(g("allowed").get("canStart") is False and "allowed" in g("allowed").get("text", ""), "microphone allowed, not yet recording: Start not allowed")
check(g("blocked").get("canStart") is False and "blocked: see the phone" in g("blocked").get("text", "") and g("blocked").get("alert") is True, "microphone blocked: said in words, Start not allowed, alert")
check(g("blocked_chrome").get("text") == "The phone's microphone is blocked: allow the microphone for Chrome on the phone, then reload." and "for Safari on the phone" in g("blocked_safari").get("text", "") and g("blocked_odd").get("text") == g("blocked").get("text") and g("blocked_chrome").get("alert") is True, "a blocked phone that says its browser is named on the computer (allow the microphone for Chrome on the phone, then reload); an unknown word falls back to see the phone")
check(g("rec").get("canStart") is True and g("rec").get("text") == "Phone recording" and g("rec").get("level") == 0.4 and g("rec").get("why") == "", "phone recording: Start allowed, the level is shown, no reason line")
check(g("rec_nolvl").get("level") is None and g("rec_nolvl").get("canStart") is True and "not available" in g("rec_nolvl").get("text", ""), "a phone whose level meter cannot run is recording but the computer shows NO bar (never a flat one as if it worked)")
check(g("rec_loud").get("level") == 1, "a level above 1 is shown as full, not past the bar")
check(g("rec_quiet").get("canStart") is False and g("rec_quiet").get("alert") is True and "gone quiet" in g("rec_quiet").get("text", "") and g("rec_quiet").get("level") is None, "recording but silent for over 5 s: gone quiet, alert, Start not allowed")
check(g("stopped").get("canStart") is False and g("stopped").get("alert") is False, "a normal Stop is not an alarm and does not allow Start")
check(g("early").get("alert") is True and "stopped early" in g("early").get("text", ""), "a recording that stopped early IS an alarm")
check(g("sent").get("canStart") is False and "sent" in g("sent").get("text", ""), "after Send the computer says so")
check(all(g(k).get("why") for k in ("none", "joined", "allowed", "blocked", "rec_quiet")), "every state that blocks Start says why in one line")
check('id="p-level"' in sing_html and 'id="start-why"' in sing_html and "phoneView(ph.phone_live)" in sing_js and "|| (open && !pv.canStart);" in sing_js, "the computer page shows the level and the reason, and Start waits on the phone")
check("if (run && pv.alert) say(pv.text)" in sing_js, "a phone that goes quiet during the song is said at once")
check(re.search(r"setInterval\(\(\) => api\('/api/karaoke/sing'\).*?, 1000\)", sing_js) is not None and "if (open && !poll)" in sing_js, "the computer asks the room once a second while the room is open")
for s in ("joined", "allowed", "blocked", "recording", "stopped", "sent"):
    check(f"report('{s}'" in ph_js and ("rec.start();" + chr(10) + "    report('allowed'); report('recording'" in ph_js if s in ("allowed", "recording") else True), f"the phone reports '{s}'")
check("'/k/status'" in ph_js and "'X-Ryagram-Code': c, 'Content-Type'" in ph_js and "setInterval(() => report('recording'" in ph_js, "reports go to /k/status with the code, and recording repeats every second")
check("why: 'early'" in ph_js and "why: denied ? 'denied' : 'nomic'" in ph_js and "why: 'video'" in ph_js, "the phone says why it is blocked or stopped, from the fixed list")
check(all(w in ph_js for w in ("Settings, then Chrome, then turn Microphone on", "aA button", "Website Settings, then Microphone, then Allow", "Or open this page in Safari")), "the blocked words give the exact iPhone paths for Chrome and for Safari, and 'or open in Safari'")
check(re.search(r"[^\x00-\x7f]", sing_js + ph_js + sing_html) is None, "the pages stay ASCII")
print("RESULT: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
