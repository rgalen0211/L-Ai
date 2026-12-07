"""Planted faults for tests/test_app_song_hear.py (FACES 12-07: Hear this line and Hear this word never go silent). One fault at a time, on a fresh scratch copy of tools/ and the
test, BASELINE FIRST on an unplanted copy. A fault is CAUGHT when a FAIL line of the test contains the text named for it; otherwise MISSED. A run that died with no FAIL line is a CRASH and a fault whose target
text is gone is BADPATTERN (stale: re-aim it); neither is a catch. Each run makes its own folder under RYAGRAM_MUT_WORK (a folder of your own inside D:\\Ryagram-scratch\\<session>\\) and removes THAT folder
(and only that one, made by this run) right after its result is recorded, so at most one copy exists at a time. py -I -B everywhere; the real dialog is never shown (the test guards tkinter and subprocess).
Usage: py -I -B tools/app_song_hear_mutants.py [id ...]   (exit 0 only when the baseline is green and every fault is CAUGHT)"""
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
STAMP = time.strftime("%H%M%S")
OUT = WORK / f"songhear-mut-results-{STAMP}.json"
MS, JS, FX = "tools/maker_song.py", "tools/maker-song/song.js", "tools/maker-song/fixture.js"
TEST = "tests/test_app_song_hear.py"
M = []


def m(mid, f, edits, expect):
    M.append(dict(id=mid, file=f, edits=edits if isinstance(edits, list) else [edits], expect=expect))


# a way to answer null (silent tones) comes back
m("H01", MS, ("    if not ans:\n        return _why(PREVIEW_NO_PLAN_WORDS)\n", "    if not ans:\n        return None\n"), "no plan yet answers a plain sentence")
m("H02", MS, ("    if kind == \"alt\":\n        return _why(PREVIEW_OTHER_TAKES_WORDS)\n", "    if kind == \"alt\":\n        return None\n"), "another take answers a plain sentence")
m("H03", MS, ("        if r[\"state\"] != \"placed\":\n            return _why(PREVIEW_NO_CLIP_WORDS)\n", "        if r[\"state\"] != \"placed\":\n            return None\n"), "a word nobody says (a gap) answers a plain sentence")
m("H04", MS, ("        path = _clip_path(r[\"clip\"])\n        if path is None:\n            return _why(PREVIEW_MOVED_WORDS)\n", "        path = _clip_path(r[\"clip\"])\n        if path is None:\n            return None\n"), "a word whose video is no longer there answers a plain sentence")
m("H05", MS, ("            path = _clip_path(r[\"clip\"])\n            if path is None:\n                return _why(PREVIEW_MOVED_WORDS)\n", "            path = _clip_path(r[\"clip\"])\n            if path is None:\n                return None\n"), "a line with a video that is no longer there answers a plain sentence")
m("H06", MS, ("        out.unlink(missing_ok=True)\n        return _why(PREVIEW_CANNOT_WORDS)\n", "        out.unlink(missing_ok=True)\n        return None\n"), "a file ffmpeg cannot read answers the sentence that Make the film uses the real audio")
m("H07", MS, ('PREVIEW_CANNOT_WORDS = "This video cannot be played for a preview here; Make the film uses the real audio."', 'PREVIEW_CANNOT_WORDS = "This video cannot be played."'), "the cannot-be-played sentence is the one the owner asked for")
m("H08", MS, ("    except (subprocess.TimeoutExpired, OSError):\n", "    except OSError:\n"), "ffmpeg taking too long answers the plain sentence")
m("H09", MS, ("    if bad or not out.is_file() or out.stat().st_size < 100:\n", "    if bad:\n"), "ffmpeg ending well but making no sound answers the plain sentence")
m("H10", MS, ("    p = S()[\"videos\"].get(clip) or S().get(\"bare\", {}).get(clip)", "    p = S()[\"videos\"].get(clip)"), "a video found through a folder (looked up by its own file name)")
m("H11", MS, ("        out.unlink(missing_ok=True)\n        return _why(PREVIEW_CANNOT_WORDS)\n", "        return _why(PREVIEW_CANNOT_WORDS)\n"), "no half-made sound file is left behind after a failure")
m("H12", MS, ("        if not placed:\n            return _why(PREVIEW_NO_LINE_WORDS)\n", "        if not placed:\n            return None\n"), "a line with no placed word answers a plain sentence")
m("H13", MS, ("    if kind not in (\"word\", \"line\", \"alt\") or", "    if kind not in (\"word\", \"line\") or"), "another take answers a plain sentence")
m("H14", MS, ("not 0 <= i < len(rows):\n            return None\n", "not 0 <= i < len(rows):\n            return _why(PREVIEW_NO_CLIP_WORDS)\n"), "not valid: a word number past the line answers null")
m("H15", MS, ('PREVIEW_NO_LINE_WORDS = "No word of this line has a clip, so there is nothing to hear."', 'PREVIEW_NO_LINE_WORDS = "No clip says this word, so there is nothing to hear."'), "no two are the same")
# the page
m("H16", JS, ("      if (r && typeof r.why === 'string' && r.why) { err(r.why); return; }", "      if (false) { err(r.why); return; }"), "the page shows the sentence the maker gave and plays nothing at all")
m("H17", JS, ("    if (host.practiceSound !== true) { err(NO_SOUND_WORDS); return; }", "    if (false) { err(NO_SOUND_WORDS); return; }"), "never plays a tone silently")
m("H18", JS, ("    say(PRACTICE_SOUND_WORDS);\n", ""), "labels its tones as a practice sound BEFORE playing them")
m("H19", JS, ("        if (r && typeof r.why === 'string' && r.why) return { why: r.why };\n", ""), "the real host passes the maker's sentence on")
m("H20", FX, ("    practiceSound: true,", "    practiceSound: false,"), "the practice build's host is the only one")
m("H21", JS, ("await a.play(); err(''); say('Playing.'); return; }", "await a.play(); err(''); say('Playing.'); }"), "a real sound plays in the player and no tone")
m("H22", JS, ("const PRACTICE_SOUND_WORDS = 'This is only a practice sound, not the real clip.';", "const PRACTICE_SOUND_WORDS = 'Tones.';"), "labels its tones as a practice sound BEFORE playing them")


def apply(path: Path, edits):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in edits:
        assert s.count(old) == 1, (path.name, s.count(old), old[:70])
        s = s.replace(old, new)
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


def run(d: Path):
    env = dict(os.environ, TEMP=str(d / "tmp"), TMP=str(d / "tmp"), TMPDIR=str(d / "tmp"), NO_PROXY="127.0.0.1,localhost", PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8", RYAGRAM_NO_DIALOGS="1")
    (d / "tmp").mkdir(exist_ok=True)
    r = subprocess.run([sys.executable, "-I", "-B", str(d / TEST)], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=300, cwd=str(d))
    fails = [ln[7:] for ln in r.stdout.splitlines() if ln.startswith("  FAIL ")]
    return r.returncode, fails, (r.stdout + r.stderr)[-600:], sum(1 for ln in r.stdout.splitlines() if ln.startswith("  ok ")), "SKIPPED" in r.stdout


def fresh(name: str) -> Path:
    d = WORK / f"{name}-{STAMP}"
    (d / "tests").mkdir(parents=True)
    shutil.copytree(SRC / "tools", d / "tools", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(SRC / TEST, d / TEST)
    return d


def drop(d: Path):
    if d.parent == WORK and d.name.endswith("-" + STAMP):          # only a folder this run made, straight under the scratch work folder
        shutil.rmtree(d, ignore_errors=True)


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    ids = sys.argv[1:]
    results = {}
    d = fresh("base")
    t = time.time()
    rc, fails, tail, npass, skipped = run(d)
    drop(d)
    results["baseline"] = {"rc": rc, "ok_lines": npass, "fails": fails, "skipped": skipped, "secs": round(time.time() - t)}
    print("BASELINE", results["baseline"], flush=True)
    OUT.write_text(json.dumps(results, indent=1))
    if rc != 0:
        print("baseline is not green: no fault is run (exit 2 = NOT RUN, never a pass)")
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
            drop(d)
            results[x["id"]] = {"status": "BADPATTERN", "detail": str(e)}
            print(x["id"], "BADPATTERN", e, flush=True)
            continue
        drop(d)
        caught = [f for f in fails if x["expect"] in f]
        status = "CAUGHT" if caught else ("CRASH" if rc != 0 and not fails else "MISSED")
        results[x["id"]] = {"status": status, "expect": x["expect"], "rc": rc, "n_fail": len(fails), "caught_by": caught[:2], "other_fails": [f[:90] for f in fails if f not in caught][:3], "tail": tail[-200:] if status != "CAUGHT" else ""}
        print(x["id"], status, "|", x["expect"][:60], "| fails:", len(fails), flush=True)
        OUT.write_text(json.dumps(results, indent=1))
    n = sum(1 for x in M if (not ids or x["id"] in ids))
    c = sum(1 for x in M if (not ids or x["id"] in ids) and results.get(x["id"], {}).get("status") == "CAUGHT")
    print(f"CAUGHT {c} of {n}", flush=True)
    if c != n:
        sys.exit(1)


main()
