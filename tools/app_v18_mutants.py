"""Planted faults for the v18 checks of tests/test_app_clip_play.py (Check your matches: the video's own play control unlocks Confirm and Reject by the one meaning of "played", and a check clip keeps 1 s each side). One fault at a
time, on a fresh copy of tools/ and the test file, baseline first. A fault is CAUGHT when a FAIL line of the test contains the text named for it; otherwise MISSED (or CRASH when the run died without a FAIL line,
which is NOT a catch). py -I -B everywhere. RYAGRAM_MUT_WORK must be your own scratch folder inside D:\\Ryagram-scratch\\<session>\\. Usage: py app_v18_mutants.py [id ...]"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

SRC = Path(__file__).resolve().parents[1]
_work = os.environ.get("RYAGRAM_MUT_WORK", "")
if not _work:
    sys.exit("Set RYAGRAM_MUT_WORK to your own scratch folder inside D:\\Ryagram-scratch\\<session>\\. Nothing was run.")
WORK = Path(_work).resolve()
_scratch = Path(r"D:\Ryagram-scratch").resolve()
if _scratch not in WORK.parents or len(WORK.relative_to(_scratch).parts) < 2 or WORK.is_symlink():
    sys.exit(f"RYAGRAM_MUT_WORK must be a folder inside D:\\Ryagram-scratch\\<session>\\, not {WORK}. Nothing was run.")
OUT = WORK / "mut18-results.json"
CAL, DM = "tools/ryagram_calibrate.py", "tools/desktop_maker.py"
TEST = "tests/test_app_clip_play.py"
M = []


def m(mid, f, edits, expect):
    """edits: one (old, new) pair or a list of them, all applied to the one file."""
    M.append(dict(id=mid, file=f, edits=edits if isinstance(edits, list) else [edits], expect=expect))


# ---- the padding (module)
m("F01", CAL, ("CLIP_PAD_S = 1.0 ", "CLIP_PAD_S = 0.0 "), "v18 P1 the padding is 1 s on each side")
m("F02", CAL, ("return round(max(0.0, a - pad), 3), round(b + pad, 3)", "return round(a - pad, 3), round(b + pad, 3)"), "never a negative start")
m("F03", CAL, ("return round(max(0.0, a - pad), 3), round(b + pad, 3)", "return round(max(0.0, a - pad), 3), round(b, 3)"), "gets 1 s before and 1 s after")
m("F04", CAL, ('"in_s": pa, "out_s": pb,', '"in_s": round(a, 3), "out_s": round(b, 3),'), "the list holds the padded windows")
m("F05", CAL, ('iid = item_id(project_id, c.get("file_name", ""), a, b)', 'iid = item_id(project_id, c.get("file_name", ""), a - 1.0, b + 1.0)'), "row ids come from the draft's own window")
m("F06", CAL, ('if it["out_s"] > fl and fl - it["in_s"] >= MIN_CLIP_S:', 'if False and fl - it["in_s"] >= MIN_CLIP_S:'), "a phrase near a file's end")
m("F07", CAL, ('tag = "|pad" + str(CLIP_PAD_S)', 'tag = ""'), "an unpadded clip left by the v17 app")
m("F08", CAL, ('if got.get("pad") != CLIP_PAD_S:', 'if False:'), "a list kept from an older app")
m("F09", CAL, ('                    got["pad"] = CLIP_PAD_S\n', ''), "and a second ensure does not pad it again")
m("F10", CAL, ('if t0 is None or self.clock() - t0 < need:', 'if t0 is None:'), "an answer right after the fetch is refused")
m("F11", CAL, ('if t0 is None or self.clock() - t0 < need:', 'if self.clock() - t0 < need if t0 is not None else False:'), "an answer before the clip was fetched")
m("F12", CAL, ('if t0 is None or self.clock() - t0 < need:', 'if t0 is None or self.clock() - t0 < 1.0:'), "still refused, for a 3 s clip")
m("F13", CAL, ('            self._heard.setdefault((k, it["id"]), self.clock())', '            self._heard[(k, it["id"])] = self.clock() - 3600'), "an answer right after the fetch is refused")
# ---- the page: one meaning of 'played'
m("F20", DM, ("player.addEventListener('ended', ev => { if (trusted(ev) && playingId && started && playedEnough(END_TAIL_S)) unlock(playingId); });", "player.addEventListener('ended', ev => { if (playingId && started && playedEnough(END_TAIL_S)) unlock(playingId); });"), "the browser's own end event after real play")
m("F21", DM, ("if (!trusted(ev) || !playingId || !started || player.paused || player.seeking) { lastT = null; return; }", "if (!playingId || !started || player.paused || player.seeking) { lastT = null; return; }"), "a script's updates and end")
m("F20b", DM, ("player.addEventListener('ended', ev => { if (trusted(ev) && playingId && started && playedEnough(END_TAIL_S)) unlock(playingId); });", ""), "the browser's own end event")
m("F20c", DM, ("player.addEventListener('ended', ev => { if (trusted(ev) && playingId && started && playedEnough(END_TAIL_S)) unlock(playingId); });", "player.addEventListener('ended', ev => { if (trusted(ev) && playingId && started && playedEnough(9)) unlock(playingId); });"), "0.9 s of a 3 s clip")
m("F22", DM, ("onclick: ev => { if (!ev.isTrusted) return; playClip(it); } }, thumb(it)", "onclick: ev => { playClip(it); } }, thumb(it)"), "a press on Play that a script made")
m("F23", DM, ("return d > 0 && credit >= Math.max(", "return credit >= Math.max("), "a zero-length element")
m("F24", DM, ("if (!trusted(ev) || !playingId || !started || player.paused || player.seeking) { lastT = null; return; }", "if (!trusted(ev) || !playingId || !started || player.seeking) { lastT = null; return; }"), "a paused element")
m("F25", DM, ("credit >= Math.max(Math.min(PLAY_MIN_S, d), d - slack)", "credit >= 0"), "a play of 0 s")
m("F26", DM, ("credit >= Math.max(Math.min(PLAY_MIN_S, d), d - slack)", "credit >= Math.min(PLAY_MIN_S, d)"), "0.9 s of a 3 s clip")
m("F27", DM, ("credit += Math.min(dm, dr + 0.05);", "credit += dm;"), "play faster than real time")
m("F28", DM, ("if (dm > 0 && dm <= 1.5) credit", "if (dm > 0) credit"), "a jump of seconds between two updates")
m("F29", DM, ("if (userActive()) started = true; track();", "started = true; track();"), "a play that no press started")
m("F30", DM, ("      started = true;\n      if (typeof player.play === 'function')", "      if (typeof player.play === 'function')"), "the row's Play button still works")
m("F31", DM, ("if (userActive()) started = true; track();", "track();"), "the video's OWN play control")
m("F32", DM, ("playsinline: true, preload: 'none',", "playsinline: true, preload: 'auto',"), "without preloading")
m("F33", DM, ("const nx = v.items.find(i => !i.answer && !i.unplayable); if (nx) setClip(nx); }", "const nx = null; if (nx) setClip(nx); }"), "the video already holds the first clip")
m("F34", DM, ("function openButtons(id) { if (!(last && last.sent)) (answerBtns[id] || []).forEach(b => { b.disabled = false; }); }", "function openButtons(id) { if (!(last && last.sent)) Object.values(answerBtns).flat().forEach(b => { b.disabled = false; }); }"), "and no other row's")
m("F35", DM, ("function resetPlay() { started = false; credit = 0; lastT = null; }", "function resetPlay() { started = false; lastT = null; }"), "the credit of one clip does not count for the next")
m("F36", DM, ("function resetPlay() { started = false; credit = 0; lastT = null; }", "function resetPlay() { credit = 0; lastT = null; }"), "a new clip needs its own press")
m("F40", DM, ("player.addEventListener('click', ev => { if (trusted(ev) && player.paused", "player.addEventListener('click', ev => { if (player.paused"), "a click on the video's picture starts a clip")
m("F41", DM, ("player.paused && player.readyState === 0 && typeof player.play", "player.paused && typeof player.play"), "a click on the video's picture starts a clip")
m("F37", DM, ("'data-answer': a, disabled: !ok,", "'data-answer': a, disabled: false,"), "Confirm is closed before any play")
m("F38", DM, ("if (!ev.isTrusted) return; answer(it, a); } }, label);", "answer(it, a); } }, label);"), "a press the browser did not make sends nothing")
m("F39", DM, ("      if (!v.sent && (!cur || cur.answer || cur.unplayable)) {", "      if (false) {"), "moves the player on to the next clip")


def apply(path: Path, edits):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in edits:
        assert s.count(old) == 1, (path.name, s.count(old), old[:70])
        s = s.replace(old, new)
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


def run(d: Path):
    env = dict(os.environ, TEMP=str(d / "tmp"), TMP=str(d / "tmp"), TMPDIR=str(d / "tmp"), NO_PROXY="127.0.0.1,localhost", PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
    (d / "tmp").mkdir(exist_ok=True)
    r = subprocess.run(["py", "-I", "-B", str(d / TEST)], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=300, cwd=str(d))
    fails = [ln[6:].split("  <-")[0] for ln in r.stdout.splitlines() if ln.startswith("FAIL  ")]
    return r.returncode, fails, (r.stdout + r.stderr)[-600:], sum(1 for ln in r.stdout.splitlines() if ln.startswith("PASS")), "SKIPPED" in r.stdout


def fresh(name: str) -> Path:
    d = WORK / name
    if d.exists():
        shutil.rmtree(d, ignore_errors=True)
    (d / "tests").mkdir(parents=True)
    shutil.copytree(SRC / "tools", d / "tools", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(SRC / TEST, d / TEST)
    return d


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    ids = sys.argv[1:]
    results = json.loads(OUT.read_text()) if OUT.exists() else {}
    if "baseline" not in results or not ids:
        d = fresh("base")
        t = time.time()
        rc, fails, tail, npass, skipped = run(d)
        results["baseline"] = {"rc": rc, "pass": npass, "fails": fails, "skipped": skipped, "secs": round(time.time() - t)}
        print("BASELINE", results["baseline"], flush=True)
        shutil.rmtree(d, ignore_errors=True)
        OUT.write_text(json.dumps(results, indent=1))
        if rc != 0:
            print("baseline is not green: no fault is run (exit 2 = NOT RUN, never a pass)")      # CONNECT 12-05 (WORKER 07:44): this used to return, so rc 0 read as a pass
            sys.exit(2)
    for x in M:
        if ids and x["id"] not in ids:
            continue
        d = fresh(x["id"])
        try:
            apply(d / x["file"], x["edits"])
            rc, fails, tail, npass, _sk = run(d)
        except subprocess.TimeoutExpired:
            rc, fails, tail, npass = -1, [], "timeout", 0
        except AssertionError as e:
            results[x["id"]] = {"status": "BADPATTERN", "detail": str(e)}
            print(x["id"], "BADPATTERN", e, flush=True)
            shutil.rmtree(d, ignore_errors=True)
            continue
        caught = [f for f in fails if x["expect"] in f]
        status = "CAUGHT" if caught else ("CRASH" if rc != 0 and not fails else "MISSED")
        results[x["id"]] = {"status": status, "expect": x["expect"], "rc": rc, "n_fail": len(fails), "caught_by": caught[:2], "other_fails": [f[:90] for f in fails if f not in caught][:3], "tail": tail[-200:] if status != "CAUGHT" else ""}
        print(x["id"], status, "|", x["expect"][:60], "| fails:", len(fails), flush=True)
        shutil.rmtree(d, ignore_errors=True)
        OUT.write_text(json.dumps(results, indent=1))
    OUT.write_text(json.dumps(results, indent=1))
    n = sum(1 for x in M if (not ids or x["id"] in ids))
    c = sum(1 for x in M if (not ids or x["id"] in ids) and results.get(x["id"], {}).get("status") == "CAUGHT")
    print(f"CAUGHT {c} of {n}", flush=True)
    bad = [i for i, r in results.items() if r.get("status") == "BADPATTERN" and (not ids or i in ids)]
    if bad:                                     # a fault whose target line is gone proves nothing: it must fail the run, not pass as 36 of 37
        print("BADPATTERN (stale fault, re-aim it):", ", ".join(bad), flush=True)
        sys.exit(1)


main()
