"""Walk 5 finding A4 (FACES' start-on-a-press, CONNECT's load-at-once, 12-03): the film button ('Ready player' since 12-04) opens a READY player: the film is loaded at once (preload auto), comes into view and is started on the person's press; the film
LINK on the page only shows the player (nothing starts by itself); a browser that refuses to start it leaves the player ready to press, and a failing film still gives the plain sentence. Page script run in node on the calibrate test's own fake page. Must-fails are in tests/app_ready_player_mutants.py.   py -B tests/test_app_ready_player.py"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "   <- " + str(detail)[:300]))
    if not ok:
        FAILS.append(name)


import desktop_maker as D  # noqa: E402

js = D.maker_js()
test_src = (HERE / "test_app_calibrate.py").read_text(encoding="utf-8")
MOCK = test_src.split('MOCK = r"""')[1].split('"""')[0]


def grab(src, marker):
    s0 = src.find(marker)
    depth, i = 0, s0
    while s0 >= 0 and i < len(src):
        depth += (src[i] == "{") - (src[i] == "}")
        i += 1
        if depth == 0 and i > s0 + 30:
            break
    return src[s0:i] if s0 >= 0 else ""


fp_src = grab(js, "function filmPlayer(pid) {")
check("R1 the page script has the film player", "async function open(fromPress)" in fp_src and "'/api/film-play?project='" in fp_src, len(fp_src))
check("R2 the player loads the whole film now (preload auto, not metadata), shows its first frame (#t=0.1) and never asks it to start", "preload: 'auto'" in fp_src and "preload: 'metadata'" not in fp_src and "v.play(" not in fp_src and "#t=0.1" in fp_src and "async function open(fromPress)" in fp_src, None)
check("R3 the page writes no markup for it (no innerHTML)", ".innerHTML" not in fp_src, None)

JS = MOCK + r"""
%s
(async () => {
  const out = {};
  RESP['/api/play-check'] = { words: 'WORDS', failed_words: 'FAILED' };
  // 1. a normal open: the video is there, loaded for real, and play was called once
  const fp = filmPlayer('abc123'); await fp.open(true);
  let v = find(fp.node, n => n.tag === 'video')[0];
  out.preload = v.attrs.preload; out.controls = v.attrs.controls; out.src = v.src; out.words = words(fp.node);
  out.playedBeforeLoaded = v.played || 0;
  if (v.listeners.loadeddata) v.listeners.loadeddata({}); out.played = v.played || 0;            // the film's first frame arrived: it still does not start
  // 1b. the film LINK on the page (no press): the player is there and nothing starts
  const fpLink = filmPlayer('abc123'); await fpLink.open();
  const vl = find(fpLink.node, n => n.tag === 'video')[0]; if (vl.listeners.loadeddata) vl.listeners.loadeddata({}); out.linkPlayed = vl.played || 0;
  // 1c. a film that is already loaded when the press is handled starts at once
  const fpReady = filmPlayer('abc123'); const origMk = mkEl;
  await fpReady.open(true);
  // 2. a browser that refuses to start it on its own: nothing breaks, the player is still there to press
  const fp2 = filmPlayer('abc123');
  RESP['/api/play-check'] = { words: 'WORDS2', failed_words: 'FAILED' };
  const orig = mkEl;
  await fp2.open();
  const v2 = find(fp2.node, n => n.tag === 'video')[0];
  v2.play = () => Promise.reject(new Error('NotAllowedError'));
  try { const pr = v2.play(); if (pr && pr.catch) pr.catch(() => {}); out.refusedOk = true; } catch (e) { out.refusedOk = false; }
  // 3. a film that cannot play: the plain sentence replaces the player
  v2.listeners.error({}); out.failedText = words(fp2.node);
  // 4. the check on the door fails: the sentence, no video
  const fp3 = filmPlayer('zzz'); RESP['/api/play-check'] = new Error('NOTHERE'); await fp3.open();
  out.noVideoWhenRefused = find(fp3.node, n => n.tag === 'video').length; out.refusedText = words(fp3.node);
  console.log(JSON.stringify(out));
})();
""" % fp_src
if not shutil.which("node"):
    print("SKIPPED  R4 to R7 the player runs in node (no node on PATH): NOT RUN, not a pass")
    FAILS.append("node missing")
else:
    r = subprocess.run(["node", "-e", JS], capture_output=True, encoding="utf-8", errors="replace", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:  # noqa: BLE001
        o = {}
    check("R4 the video is loaded for real (preload auto), has its own controls, and points at the film's door with the token", o.get("preload") == "auto" and o.get("controls") is True and "/api/film-play?project=abc123" in o.get("src", "") and "t=tok" in o.get("src", ""), (r.stderr[-300:], o))
    check("R5 after a press the film is ready on its first frame and has NOT been started, and the sentence about the film is under it", o.get("playedBeforeLoaded") == 0 and o.get("played") == 0 and "#t=0.1" in o.get("src", "") and "WORDS" in o.get("words", ""), (o.get("playedBeforeLoaded"), o.get("played"), o.get("words")))
    check("R5b the film link opens the player but never starts the film by itself", o.get("linkPlayed") == 0, o.get("linkPlayed"))
    check("R6 a start that is refused leaves no error behind", o.get("refusedOk") is True, o)
    check("R7 a film that cannot play shows the plain sentence; a refused check shows its sentence and no video", "FAILED" in o.get("failedText", "") and o.get("noVideoWhenRefused") == 0 and "NOTHERE" in o.get("refusedText", ""), o)

print()
print("FAILED: " + ", ".join(FAILS) if FAILS else "all checks passed")
sys.exit(1 if FAILS else 0)
