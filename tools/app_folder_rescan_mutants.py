"""Planted faults for tests/test_app_folder_rescan.py (FACES 12-07: a chosen folder is read AGAIN when Plan or Build starts, and what changed is said in plain words). One fault at a time, on a fresh scratch
copy of tools/ and the test, BASELINE FIRST on an UNplanted copy. A fault is CAUGHT when a FAIL line of the test contains the text named for it; otherwise MISSED. A run that died with no FAIL line is a CRASH and a
fault whose target text is gone is BADPATTERN (stale: re-aim it); neither is a catch. Nothing is deleted: every run makes its own folder under RYAGRAM_MUT_WORK (a folder of your own inside D:\\Ryagram-scratch\\<session>\\).
py -I -B everywhere; the test carries the no-dialog guard and stubs every picker, and this runner sets RYAGRAM_NO_DIALOGS=1 as well.
Usage: py -I -B tools/app_folder_rescan_mutants.py [id ...]   (exit 0 only when the baseline is green and every fault is CAUGHT)"""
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
OUT = WORK / f"folderrescan-mut-results-{STAMP}.json"
FPM, DM, MS, SJ, SM = "tools/ryagram_folder_pick.py", "tools/desktop_maker.py", "tools/maker_song.py", "tools/maker-song/song.js", "tools/maker-song/song-model.js"
TEST = "tests/test_app_folder_rescan.py"
M = []


def m(mid, f, edits, expect):
    M.append(dict(id=mid, file=f, edits=edits if isinstance(edits, list) else [edits], expect=expect))


SIX = "song page Build: a 6th file says 6 videos and 1 new since you chose it"
SLOT6 = "maker slot Plan: a 6th file says 6 videos and 1 new since you chose it"
# the re-scan removed
m("R01", MS, ('        changed = _rescan(fname, folder)\n', '        changed = None\n'), SIX)                                                                       # song page: removed at Plan/Build
m("R02", DM, ('                if ch:\n                    refreshed.append({"slot": info["slot"], **ch})\n', '                if ch:\n                    pass\n'), SLOT6)      # compilation slots: removed at Plan (the check)
m("R03", DM, ('    if pc.get("refreshed"):\n        ans["refreshed"] = pc["refreshed"]\n', '    if False:\n        ans["refreshed"] = pc["refreshed"]\n'), "maker slot Build: the start answer carries the same sentence")   # removed at Build
m("R04", DM, ('    refreshed = request_refreshed(pid)\n    ans = _run_call(r.plan, pid, model)\n', '    refreshed = []\n    ans = _run_call(r.plan, pid, model)\n'), "AI card Plan: a 6th file")
m("R05", DM, ('    refreshed = request_refreshed(pid)\n    ans = _run_call(r.build, pid)\n', '    refreshed = []\n    ans = _run_call(r.build, pid)\n'), "AI card Build: a 6th file")
m("R06", DM, ('        refreshed = request_refreshed(pid)\n        ans = _song_call(r.plan, pid, model)\n', '        refreshed = []\n        ans = _song_call(r.plan, pid, model)\n'), "song card Plan: a 6th file")
m("R07", DM, ('        refreshed = request_refreshed(pid)\n        ans = _song_call(r.build, pid)\n', '        refreshed = []\n        ans = _song_call(r.build, pid)\n'), "song card Build: a 6th file")
m("R08", MS, ('return {"plan": view, "refreshed": notes} if notes else {"plan": view}', 'return {"plan": view}'), SIX)                         # the answer drops the refreshed fact
# the words
m("W01", FPM, ('    if new and not gone:\n', '    if new and not gone:\n        return ""\n'), SIX)                                                          # the new-file sentence dropped
m("W02", FPM, ('    if gone and not new:\n', '    if gone and not new:\n        return ""\n'), "song page Build: a video that is gone says it is gone and 4 are used")      # the gone-file sentence dropped
m("W03", FPM, ("video{'' if gone == 1 else 's'} that", "video that"), "two gone are said in the plural")
m("W04", FPM, ('    if now["found"] > now["used"]:', '    if False:'), "a folder over the engine's cap says the engine's own words")                 # the cap branch removed: a count that is wrong
m("W05", FPM, ('        return now["message"] + (f" It had {wf:,} when you chose it." if now["found"] != wf else "")\n', '        return f"Using all {now[\'found\']:,} videos in {name}."\n'), "a folder over the engine's cap says the engine's own words")
# a stale count kept
m("S01", MS, ('"found": now["found"], "used": now["used"], "note": note', '"found": S()["seen"][fname]["found"], "used": S()["seen"][fname]["used"], "note": note'), "song page Build: the refreshed answer carries the new count and all 6 names")
m("S02", DM, ('return {"folder": p.name, "found": now["found"], "used": now["used"], "note": note} if note else None', 'return {"folder": p.name, "found": was["found"], "used": was["used"], "note": note} if note else None'), SLOT6)
m("S03", MS, ('S().setdefault("seen", {})[folder.name] = FP.folder_state(folder, binds, info)', 'S().setdefault("seen", {})'), SIX)                  # what it held when chosen is not kept
m("S04", DM, ('STATE.setdefault("folder_seen", {})[str(Path(got).resolve())] = FP.folder_state(Path(got), _files, info)', 'STATE.setdefault("folder_seen", {})'), SLOT6)
# the pages
m("P01", SJ, ("const noted = M.applyRefreshed(S, r.refreshed);", "const noted = [];"), "song page script: Build applies the refreshed folders")        # the page script ignores the refreshed field
m("P02", SM, ("    if (!Array.isArray(list)) return notes;\n", "    return notes;\n"), "song page script: applyRefreshed gives back the sentence to say")
m("P03", DM, ("      refreshNotes(c.refreshed);\n", ""), "maker page script: Plan and Build show the refreshed sentence under the slot")
m("P04", DM, ("refreshNotes(bo.refreshed);", ""), "maker page script: Plan and Build show the refreshed sentence under the slot")
m("P05", DM, ("if (ks.length) drawSlots(); return ks.length;", "return ks.length;"), "maker page script: refreshNotes puts the sentence in the slot's note and draws the slots")
m("P06", DM, ("for (const k of ks) folderNotes[k] = got[k];", ""), "maker page script: refreshNotes puts the sentence in the slot's note and draws the slots")
m("P07", DM, ("try { await api('/api/request-plan', { project_id: x.project_id }).then(refreshSaid); }", "try { await api('/api/request-plan', { project_id: x.project_id }); }"), "AI card page script")
m("P08", DM, ("const a = await api(path, { project_id: x.project_id, ...(extra || {}) }); if (a && a.refreshed && a.refreshed.length) msg.textContent = a.refreshed.map(f => f.note).join(' '); return a;", "const a = await api(path, { project_id: x.project_id, ...(extra || {}) }); return a;"), "song card page script")
m("P09", SM, ("const folderNote = f => f.note ? f.note : f.used < f.found", "const folderNote = f => f.used < f.found"), "song page script: the folder row shows the refreshed sentence")
# the refusals and the nagging
m("P10", DM, ("      const refreshSaid = a => {", "      const mine2 = 1; const mine2 = 2; const refreshSaid = a => {"), "page scripts compile (node --check): the maker page script")      # a name clash makes the whole page blank (found at the final run)
m("P11", SJ, ("const noted = M.applyRefreshed(S, r.refreshed);", "const noted = M.applyRefreshed(S, r.refreshed)); ("), "page scripts compile (node --check): the song page script")
m("G01", MS, ("    return f is not None and f.is_dir()\n", "    return False\n"), "song page Build: a video the page still lists that is gone is not refused any more")
m("G02", MS, ("    return f is not None and f.is_dir()\n", "    return f is not None\n"), "song page Build: a whole folder that is gone keeps today's refusal sentence")
m("G03", MS, ('        raise Problem(plain(str(e), "other")) from None\n    now = FP.folder_state(folder, binds, info)', '        return None\n    now = FP.folder_state(folder, binds, info)'), "a folder that is empty now is refused in the engine's words")
m("N01", MS, ('"videos": names} if note else None', '"videos": names} if True else None'), "song page Build: nothing changed says nothing extra")           # the page would nag
m("N02", DM, ('    if refreshed:\n        res["refreshed"] = refreshed\n', '    if True:\n        res["refreshed"] = refreshed\n'), "maker slot Plan: nothing changed adds no refreshed answer")
m("N03", MS, ('    note = FP.rescan_note(fname, S().setdefault("seen", {}).get(fname), now)\n', '    note = FP.rescan_note(fname, S().setdefault("seen", {}).get(fname), now) or now["message"]\n'), "song page Build: nothing changed says nothing extra")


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
    r = subprocess.run(["py", "-I", "-B", str(d / TEST)], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=300, cwd=str(d))
    fails = [ln[7:] for ln in r.stdout.splitlines() if ln.startswith("  FAIL ")]
    return r.returncode, fails, (r.stdout + r.stderr)[-600:], sum(1 for ln in r.stdout.splitlines() if ln.startswith("  ok ")), "SKIPPED" in r.stdout


def fresh(name: str) -> Path:
    d = WORK / f"{name}-{STAMP}"
    (d / "tests").mkdir(parents=True)
    shutil.copytree(SRC / "tools", d / "tools", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(SRC / TEST, d / TEST)
    return d


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    ids = sys.argv[1:]
    results = {}
    d = fresh("base")
    t = time.time()
    rc, fails, tail, npass, skipped = run(d)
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
            results[x["id"]] = {"status": "BADPATTERN", "detail": str(e)}
            print(x["id"], "BADPATTERN", e, flush=True)
            continue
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
