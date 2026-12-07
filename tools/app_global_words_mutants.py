"""Planted faults for tests/test_app_global_words.py (FACES 12-07: one saved-words folder for every engine run, and the already-heard note). One fault at a time, on a fresh scratch copy of tools/ and the
test, BASELINE FIRST on an unplanted copy. A fault is CAUGHT when a FAIL line of the test contains the text named for it; otherwise MISSED. A run that died with no FAIL line is a CRASH and a fault whose target
text is gone is BADPATTERN (stale: re-aim it); neither is a catch. Each run makes its own folder under RYAGRAM_MUT_WORK (a folder of your own inside D:\\Ryagram-scratch\\<session>\\) and removes THAT folder
(and only that one, made by this run) right after its result is recorded, so at most one copy exists at a time. py -I -B everywhere; the real dialog is never shown (the test guards tkinter and subprocess).
Usage: py -I -B tools/app_global_words_mutants.py [id ...]   (exit 0 only when the baseline is green and every fault is CAUGHT)"""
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
OUT = WORK / f"globalwords-mut-results-{STAMP}.json"
WCM, DM, MS, ME, RQ, SRQ, MAB, JS = ("tools/ryagram_words_cache.py", "tools/desktop_maker.py", "tools/maker_song.py", "tools/maker_edit.py", "tools/ryagram_requests.py", "tools/ryagram_song_requests.py",
                                     "tools/make_app_bundle.py", "tools/maker-song/song.js")
TEST = "tests/test_app_global_words.py"
OWN = 'dict(os.environ, PYTHONPATH=str(%s), PYTHONIOENCODING="utf-8", NO_PROXY="127.0.0.1,localhost")'
M = []


def m(mid, f, edits, expect):
    M.append(dict(id=mid, file=f, edits=edits if isinstance(edits, list) else [edits], expect=expect))


# a spawn site that builds its own env again: the variable is not set there
m("G01", DM, ('WC.child_env(STATE["engine"], STATE.get("work"))', OWN % 'STATE["engine"]'), "desktop_maker.start_job (plan/build): work base on D:")
m("G02", MS, ('WC.child_env(_dm.STATE["engine"], _dm.STATE.get("work"))', OWN % '_dm.STATE["engine"]'), "maker_song._run (song plan and build): work base on D:")
m("G03", ME, ('WC.child_env(_dm.STATE["engine"], _dm.STATE.get("work"))', OWN % '_dm.STATE["engine"]'), "maker_edit._run_engine (picture film): work base on D:")
m("G04", RQ, ("WC.child_env(self.engine_dir, self.work_dir)", OWN % "self.engine_dir"), "RequestRunner._start (a request's plan and build): work base on D:")
m("G05", SRQ, ("WC.child_env(self.engine_dir, self.work_dir)", OWN % "self.engine_dir"), "SongRunner._start (a song request's plan and build): work base on D:")
# the rule
m("G06", WCM, ('    if not ALLOW_C_DRIVE and _is_windows_path(p) and p[0].upper() == "C":\n        return None, "on-c"\n', ""), "with ALLOW_C_DRIVE False a work base on C: gives None")
m("G07", WCM, ('FOLDER_NAME = "saved-words"', 'FOLDER_NAME = "words"'), "work base on D: gives")
m("G08", WCM, ('        if v and _is_windows_path(v) == _is_windows_path(p) and _inside(p, v):\n', '        if False:\n'), "INSIDE a video folder")
m("G09", WCM, ('    if p.startswith(("\\\\\\\\", "//")) or not (_is_windows_path(p) or posixpath.isabs(p)):\n        return None, "not-local"\n', ""), "a relative base")
m("G10", WCM, ("    if folder:\n        env[ENV_NAME] = folder\n", "    env[ENV_NAME] = folder\n"), "child_env: a base on C: leaves the variable out")
m("G11", WCM, ("        env[ENV_NAME] = folder\n", "        env[ENV_NAME] = os.environ[ENV_NAME] = folder\n"), "the parent process was not changed")
m("G12", MAB, ('RUNTIME_TOOLS = RUNTIME_TOOLS + ("ryagram_words_cache.py",)', "RUNTIME_TOOLS = RUNTIME_TOOLS + ()"), "RUNTIME_TOOLS lists ryagram_words_cache.py")
# the note
m("G13", WCM, ('HEARD_NOTE = "Already heard."', 'HEARD_NOTE = "Heard it."'), "the one sentence is the constant")
m("G14", WCM, [('        got = ans.get("heard_videos") if isinstance(ans, dict) else None\n', '        got = ans["heard_videos"]\n'), ("    except Exception:  # noqa: BLE001  a note is never worth an error\n", "    except ZeroDivisionError:\n")], "a missing or odd field never raises an error")
m("G15", WCM, ("        if not isinstance(got, list):\n            return []\n", "        if not isinstance(got, list):\n            got = list(got or [])\n"), "a field of the wrong kind shows nothing")
m("G16", SRQ, ('"heard": [h["name"] for h in WC.heard_notes(obj)]}', '"heard": ["unknown.mp4"]}'), "with no field has an empty list")
m("G17", SRQ, ('"notes": [], "heard": [], "heard_note": WC.HEARD_NOTE, "film": "",', '"notes": [], "film": "",'), "the song request card status carries the heard names")
m("G18", SRQ, ("\"heard\": [h[\"name\"] for h in WC.heard_notes(obj)]}", "\"heard\": WC.heard_notes(obj)}"), "the song request plan keeps the heard names")
m("G19", MS, ('        if heard:\n            out["heard"] = heard\n', '        out["heard"] = heard\n'), "the song maker's plan answer carries the heard list only when there is one")
m("G20", JS, ("S.heardVideos = Array.isArray(r.heard) ? ", "S.heardVideos = r.heard.length ? "), "tolerates no field")
m("G21", DM, ("el('ul', { class: 'note song-heard' }", "el('ul', { class: 'note song-heards' }"), "the song request card draws a note per heard video")
m("G22", JS, ("(S.heardVideos || []).length ? h('ul', { class: 'note', id: 'heard-videos'", "(S.heardVideos || []).length ? h('ul', { class: 'note', id: 'heard-list'"), "the song maker page draws a note per heard video")
m("G23", SRQ, ("        env = WC.child_env(self.engine_dir, self.work_dir)      # FACES 12-07: the one saved-words folder for every engine run\n", "        env = WC.child_env(self.engine_dir, self.work_dir)\n        env2 = " + OWN % "self.engine_dir" + "\n"), "ryagram_song_requests.py has no engine env of its own left")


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
    env.pop("RYAGRAM_WORDS_CACHE", None)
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
