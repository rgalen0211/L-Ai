"""Planted faults for tests/test_app_game_feedback.py (v15: the Game night card's own Beta feedback control, part games). One fault at a time, on a fresh copy of tools/ and the
test file, baseline first. A fault is CAUGHT when a FAIL line of the test contains the text named for it; otherwise MISSED (or CRASH when the run died without a FAIL line, which is NOT a catch).
py -I -B everywhere. RYAGRAM_MUT_WORK must be your own scratch folder inside D:\\Ryagram-scratch\\<session>\\. Usage: py app_v15b_mutants.py [id ...]"""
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
OUT = WORK / "mut15b-results.json"
FB, DM = "tools/ryagram_feedback.py", "tools/desktop_maker.py"
TEST = "tests/test_app_game_feedback.py"
M = []


def m(mid, f, edits, expect):
    """edits: one (old, new) pair or a list of them, all applied to the one file."""
    M.append(dict(id=mid, file=f, edits=edits if isinstance(edits, list) else [edits], expect=expect))


# ---- the app's doors and forms (desktop_maker.py)
m("J01", DM, ('"gamenight-feedback-send")', ')'), "v15 P1.1")
m("J02", DM, ('STATE["feedback_games"] = _feedback_mod().Feedback(STATE["signin"], part="games")', 'STATE["feedback_games"] = _feedback_mod().Feedback(STATE["signin"], part="compilations_app")'), "v15 P1.17")
m("J03", DM, ('return _fb_call(_fb("feedback_games").send, body["choice"], body["note"])', 'return _fb_call(_fb().send, body["choice"], body["note"])'), "v15 P1.13")
m("J04", DM, ('def gamenight_feedback_send(body: dict) -> dict:\n    """ONE report about the night, on the person\'s press: only {choice, note}; the app adds part games and nothing else."""\n    if set(body) != {"choice", "note"}:',
              'def gamenight_feedback_send(body: dict) -> dict:\n    """ONE report about the night, on the person\'s press: only {choice, note}; the app adds part games and nothing else."""\n    if not {"choice", "note"} <= set(body):'), "v15 P1.8 the page cannot choose the part")
m("J05", DM, ('def gamenight_feedback_view() -> dict:\n    return _fb("feedback_games").view()', 'def gamenight_feedback_view() -> dict:\n    return _fb().view()'), "v15 P1.2")
m("J06", DM, ('def gamenight_feedback_open(body: dict) -> dict:\n    if body:\n        raise Problem("Bad request.")', 'def gamenight_feedback_open(body: dict) -> dict:\n    if False:\n        raise Problem("Bad request.")'), "v15 P1.4")
m("J07", DM, ('def gamenight_feedback_close(body: dict) -> dict:\n    if body:\n        raise Problem("Bad request.")', 'def gamenight_feedback_close(body: dict) -> dict:\n    if False:\n        raise Problem("Bad request.")'), "v15 P1.4")
m("J08", DM, ('        elif path == "/api/gamenight-feedback":\n            if self._auth():', '        elif path == "/api/gamenight-feedback":\n            if True:'), "v15 P1.3")
m("J09", DM, ('    return _fb_call(_fb("feedback_games").open)', '    return _fb_call(_fb().open)'), "v15 P1.7")
m("J10", DM, ('def _fb(key="feedback"):\n    f = STATE.get(key)\n', 'def _fb(key="feedback"):\n    f = STATE.get("feedback")\n'), "v15 P1.2")
m("J11", DM, ('            elif path == "/api/gamenight-feedback-close":\n                self._json(200, gamenight_feedback_close(body))', '            elif path == "/api/gamenight-feedback-close":\n                self._json(200, feedback_close(body))'), "v15 P1.15")
# ---- the page
m("J20", DM, ("call('/api/gamenight-feedback-close')", "call('/api/feedback-close')"), "v15 P2.2")
m("J21", DM, ("call('/api/gamenight-feedback-send', { choice, note })", "call('/api/gamenight-feedback-send', { choice, note, part: 'games' })"), "v15 P2.2")
m("J22", DM, ("if (v.ready && v.state === 'ended') GFB.ensureLoaded(); else GFB.hide();", "GFB.ensureLoaded();"), "v15 P2.6")
m("J23", DM, ("body.replaceChildren(...kids); GFB.hide(); return; }", "body.replaceChildren(...kids); return; }"), "v15 P2.6")
m("J24", DM, ("if (v.ready && v.state === 'ended') GFB.ensureLoaded();", "if (v.ready && v.state === 'failed') GFB.ensureLoaded();"), "v15 P2.7")
m("J25", DM, ("if (v.ready && v.state === 'ended') GFB.ensureLoaded(); else GFB.hide();", "if (v.ready && (v.state === 'ended' || v.state === 'running')) GFB.ensureLoaded(); else GFB.hide();"), "v15 P2.7")
m("J26", DM, ('<div id="gn-body"></div><div id="gn-fb"></div>', '<div id="gn-body"></div>'), "v15 P2.5")
m("J27", DM, ("id: 'gn-feedback-note'", "id: 'feedback-note'"), "v15 P2.2")
m("J28", DM, ("el('label', { for: 'gn-feedback-note' }, v.note_label)", "el('label', { for: 'gn-feedback-note' }, 'Say more')"), "v15 P2.2")
m("J29", DM, ("name: 'gn-feedback-choice', value: c.key, checked: choice === c.key, disabled: busy, onchange: ev => { if (!ev.isTrusted) return; choice = c.key; paint(); }", "name: 'gn-feedback-choice', value: c.key, checked: choice === c.key, disabled: busy, onchange: ev => { choice = c.key; paint(); }"), "v15 P2.2")
# ---- the module (the games form's body)
m("J30", FB, ('"games": {"open_label": W_OPEN_GAMES, "heading": W_HEADING_GAMES}}', '"games": {"open_label": W_OPEN, "heading": W_HEADING_GAMES}}'), "v15 P1.2")
m("J31", FB, ("send_feedback(self.signin, choice, cleaned, self.part)", "send_feedback(self.signin, choice, cleaned, DEFAULT_PART)"), "v15 P1.10")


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
        results[x["id"]] = {"status": status, "expect": x["expect"], "rc": rc, "n_fail": len(fails), "caught_by": caught[:2], "other_fails": [f[:90] for f in fails if f not in caught][:3], "tail": tail if status != "CAUGHT" else ""}
        print(x["id"], status, "|", x["expect"][:60], "| fails:", len(fails), flush=True)
        shutil.rmtree(d, ignore_errors=True)
        OUT.write_text(json.dumps(results, indent=1))
    OUT.write_text(json.dumps(results, indent=1))
    n = sum(1 for x in M if (not ids or x["id"] in ids))
    c = sum(1 for x in M if (not ids or x["id"] in ids) and results.get(x["id"], {}).get("status") == "CAUGHT")
    print(f"CAUGHT {c} of {n}", flush=True)
    bad = [i for i, r in results.items() if r.get("status") == "BADPATTERN" and (not ids or i in ids)]
    if bad:                                     # a fault whose target line is gone proves nothing: it must fail the run, not pass
        print("BADPATTERN (stale fault, re-aim it):", ", ".join(bad), flush=True)
        sys.exit(1)


main()
