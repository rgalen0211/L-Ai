"""The result TIMELINE BAR on the Sing page (Ryan 12-06 11:47): one bar for the whole take, a segment per scored line in the take's own time, the best line in orange, a line that could not be heard
dim, pressing a segment plays that line, a playhead follows the audio. The real timelineBar() from sing.js runs in node against a fake DOM on an invented take. Needs node (exit 2 when missing).
Run:  py -I -B tests/test_app_karaoke_timeline.py        Must-fail: tools/app_karaoke_timeline_mutants.py"""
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
node = shutil.which("node")
if not node:
    print("NOT RUN: node is not on PATH. Nothing was proved.")
    sys.exit(2)
ok = True


def check(cond, what):
    global ok
    print(("  ok   " if cond else "  FAIL ") + what)
    ok = ok and bool(cond)


js = (D / "sing.js").read_text("ascii").replace("\r\n", "\n")
css = (D / "sing.css").read_text("utf-8").replace("\r\n", "\n")
m = re.search(r"// TIMELINE-BEGIN\n(.*?)// TIMELINE-END", js, re.S)
check(m is not None, "sing.js holds the timeline function between its markers")
HARNESS = r"""
function mk(tag) { const e = { tag, className: '', id: '', type: '', title: '', kids: [], attrs: {}, st: {}, handlers: {},
  style: { setProperty(k, v) { e.st[k] = v; } }, setAttribute(k, v) { e.attrs[k] = v; }, addEventListener(t, f) { e.handlers[t] = f; }, append(...x) { e.kids.push(...x); } }; return e; }
const r = { lines: [{ words: 'line one words' }, { words: 'line two words' }, { words: 'line three: could not be heard clearly.' }, { words: 'line four words' }] };
const play = { best: { from_s: 11, to_s: 19 }, total_s: 40, lines: [
  { from_s: 2, to_s: 10, heard: true, best: false }, { from_s: 11, to_s: 19, heard: true, best: true },
  { from_s: 20, to_s: 28, heard: false, best: false }, { from_s: 30, to_s: 38, heard: true, best: false }] };
const played = [];
const bar = timelineBar(r, play, (a, b) => played.push([a, b]), mk);
const track = bar.kids[0], segs = track.kids.filter(k => k.tag === 'button'), head = track.kids.find(k => k.id === 'tl-head');
segs[1].handlers.click({ isTrusted: true }); segs[0].handlers.click({ isTrusted: false });
bar.moveHead(20);
const bad = timelineBar(r, { total_s: 0, lines: [{ from_s: 0, to_s: 5, heard: true, best: false }] }, () => {}, mk);
console.log(JSON.stringify({
  n: segs.length, cls: segs.map(s => s.className), left: segs.map(s => parseFloat(s.st.left)), width: segs.map(s => parseFloat(s.st.width)),
  labels: segs.map(s => s.attrs['aria-label']), played, head: head && head.st.left, role: bar.attrs.role, aria: bar.attrs['aria-label'], id: bar.id,
  guard: parseFloat(bad.kids[0].kids[0].st.width) }));
"""
res = {}
if m:
    tmp = Path(tempfile.mkdtemp(prefix="tline-", dir=os.environ.get("TEMP") or None))
    try:
        (tmp / "t.js").write_text("(function () {\n" + m.group(1) + HARNESS + "\n})();\n", encoding="ascii")
        r = subprocess.run([node, str(tmp / "t.js")], capture_output=True, text=True, timeout=60)
        if r.returncode == 0:
            res = json.loads(r.stdout.strip().splitlines()[-1])
        else:
            print(r.stderr[-500:])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
check(bool(res), "the function runs in node on an invented take")
check(res.get("n") == 4, "one segment per scored line")
check(res.get("cls", []).count("tl-seg best") == 1 and res.get("cls", [None, None])[1] == "tl-seg best", "exactly one segment is the best line, and it is the right one")
check(res.get("cls", [None] * 3)[2] == "tl-seg unheard", "a line that could not be heard is dim")
L, W = res.get("left", []), res.get("width", [])
check(len(L) == 4 and all(L[i] < L[i + 1] for i in range(3)) and abs(L[1] - 27.5) < 0.1 and abs(W[1] - 20.0) < 0.1 and abs(L[3] + W[3] - 95.0) < 0.1, "segments sit in the take's own time (11 s of 40 s starts at 27.5 percent, 8 s is 20 percent wide) and never overlap")
check(res.get("played") == [[11, 19]], "pressing a segment plays exactly that line (a script-made click does nothing)")
check(res.get("head") == "50.00%", "the playhead follows the audio (20 s of 40 s is halfway)")
check((res.get("labels", [""] * 3)[2] or "").startswith("line three") and res.get("role") == "group" and "Press a part to hear it" in res.get("aria", ""), "every segment is read out with its own line words, and the bar is a labelled group")
check((res.get("guard") or 0) > 0 and res.get("id") == "timeline", "a take with no length cannot divide by zero")
check("timelineBar(r, r.play, (from, to) => playTake(from, to)" in js and "Orange is your best line. A dim part could not be heard clearly." in js and "tlBar.moveHead(takeAudio.currentTime)" in js and "innerHTML" not in js, "the page draws the bar under the best line, explains the colours, moves the playhead with the audio, and uses no HTML strings")
check(all(s in css for s in (".tl-seg.best { background: #ff8a3d; }", ".tl-seg.unheard { opacity: 0.35; }", ".tl-head")), "the bar has its orange best line, its dim lines and its playhead in the stylesheet")
check(re.search(r"[^\x00-\x7f]", js) is None, "sing.js stays ASCII")
check(js.index("box.append(bp)") < js.index("tlBar = timelineBar(") < js.index("b.id = 'b-play-take'") < js.index("h.textContent = 'Tips'"), "the result card reads: best line with Play, the bar, then Play my whole take, then the tips")
print("RESULT: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
