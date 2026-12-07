"""Planted faults for tests/test_app_song_flow.py (FACES 12-07: Plan my song, look at every word, Make my film, and the film shown inline with its path). One fault at a time, on a fresh scratch copy of tools/ and the
test, BASELINE FIRST on an unplanted copy. A fault is CAUGHT when a FAIL line of the test contains the text named for it; otherwise MISSED. A run that died with no FAIL line is a CRASH and a fault whose target
text is gone is BADPATTERN (stale: re-aim it); neither is a catch. Each run makes its own folder under RYAGRAM_MUT_WORK (a folder of your own inside D:\\Ryagram-scratch\\<session>\\) and removes THAT folder
(and only that one, made by this run) right after its result is recorded, so at most one copy exists at a time. py -I -B everywhere; the real dialog is never shown (the test guards tkinter and subprocess).
Usage: py -I -B tools/app_song_flow_mutants.py [id ...]   (exit 0 only when the baseline is green and every fault is CAUGHT)"""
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
OUT = WORK / f"songflow-mut-results-{STAMP}.json"
MS, JS, CSS = "tools/maker_song.py", "tools/maker-song/song.js", "tools/maker-song/song.css"
TEST = "tests/test_app_song_flow.py"
M = []


def m(mid, f, edits, expect):
    M.append(dict(id=mid, file=f, edits=edits if isinstance(edits, list) else [edits], expect=expect))


# the page: the flow
m("F01", JS, ("id: 'render-bottom', class: 'primary big'", "id: 'render-b2', class: 'primary big'"), "the board ends with a big Make my film button")
m("F02", JS, ("for (const id of ['render', 'render-bottom'])", "for (const id of ['render'])"), "while the film is made both Make my film buttons and Plan again are off")
m("F03", JS, ("PLAN_AGAIN = 'Plan again'", "PLAN_AGAIN = 'Build again'"), "the board ends with a big Make my film button and a Plan again button")
m("F04", JS, ("MAKE_BTN = 'Make my film'", "MAKE_BTN = 'Make the film'"), "the top button is Make my film")
m("F05", JS, ("S.building ? PLAN_BUSY : PLAN_BTN", "S.building ? PLAN_BUSY : (S.plan ? 'Build again' : PLAN_BTN)"), "the top and the bottom Make my film are both on once there is a plan, and Plan again is on")
m("F06", JS, ("say('Starting the render.'); showProgress(MAKE_TITLE, MAKE_STAGES);", "say('Starting the render.');"), "while the film is made a progress card shows its stages")
m("F07", JS, ("S.dirty = false; stageAt(1); const r = await host.render", "S.dirty = false; const r = await host.render"), "while the film is made a progress card shows its stages")
m("F08", JS, ("say(PLANNING_SAY); showProgress(PLAN_TITLE, PLAN_STAGES);", "say(PLANNING_SAY);"), "while it plans a progress card shows what it is doing")
m("F09", JS, ("function clearFilm() { stopTick(); S.film", "function clearFilm() { S.film"), "when the plan is ready the card goes and its clock stops")
m("F10", JS, ("path ? h('p', { id: 'film-path' }, FILM_PATH_LABEL, h('code', {}, path)) : null", "null"), "the output path is printed in plain text")
m("F11", JS, ("if (S.film && S.film.name === made) v.src = f.url;", "if (S.film && S.film.name === made) v.title = f.url;"), "the finished film is shown inline with play controls")
m("F12", JS, ("fetch('/api/song/film', { headers", "fetch('/api/song/film?t=' + token, { headers"), "the film is fetched with the token in a header")
m("F13", JS, ("call('/api/open-folder', {})", "call('/api/open-folder', { path: lastFilm })"), "Open the folder asks the maker's own door and sends no path")
m("F14", JS, ("S.failed = true; put(box, h('p', { class: 'msg', id: 'film-failed' }, text));", "S.failed = true;"), "a failed render shows its sentence under the plan")
m("F15", JS, ("const PLANNED_SAY = 'Your song is planned. Look at each line, then press Make my film.';", "const PLANNED_SAY = 'Your song is planned. Look at each line, then press Make the film.';"), "the page says the plan is ready and what to press")
m("F16", JS, ("put(box, h('p', { class: 'note', id: 'film-noplay' }, FILM_NOPLAY_WORDS));", ""), "a film that cannot be fetched says so")
m("F17", JS, ("note.textContent = FOLDER_OPENED_WORDS;", "note.textContent = '';"), "Open the folder asks the maker's own door")
m("F18", JS, ("and press Plan again.'));", "and press Build again.'));"), "the old words (Build my song, Build again, Building..., Make the film) are gone from the page")
m("F19", JS, ("typeof host.openFolder === 'function' ? h('button'", "false ? h('button'"), "Open the folder is offered, the card is gone and the buttons are back")
m("F20", JS, ("h('progress', { 'aria-label': title })", "h('span', { 'aria-label': title })"), "while it plans a progress card shows what it is doing")
m("F21", CSS, ("min-height:140px;resize:vertical}", "min-height:140px;resize:both}"), "the words box resizes up and down only")
m("F22", "tools/maker-song/song.html", ('  <section class="panel" id="s-film" aria-label="Your film" hidden></section>\n', ""), "the film panel sits right under the plan")
# the maker's side
m("F23", MS, ('"film": out.name, "path": str(out)}', '"film": out.name}'), "the render answer names the film's own path")
m("F24", MS, ('        _dm.STATE["last_film"] = str(out)  ', '        _dm.STATE["unused_film"] = str(out)  '), "the maker's own last film is the one just made")
m("F25", MS, ("and f.resolve().is_relative_to(Path(_dm.STATE[\"out\"]).resolve()):", "and True:"), "a film outside the films folder is never served")
m("F26", MS, ('and f.suffix.lower() == ".mp4" and f.resolve()', 'and f.resolve()'), "a file that is not an mp4 is never served")
m("F27", MS, ("if f is None or f.stat().st_size > FILM_PLAY_MAX:", "if f is None:"), "a film bigger than the player limit is not read into the page")
m("F28", MS, ('    if not auth():\n        return True\n    if path == "/api/song":', '    if path == "/api/song":'), "the film route needs the maker's token door")
m("F29", MS, ('send(200, b"".join(parts), "video/mp4", SONG_CSP)', 'send(200, b"".join(parts), "video/mp4")'), "the film route serves the film, as video/mp4, with the song page's own content policy")
m("F30", MS, ("Press Plan again, look at it, then press Make my film.\"\n    if \"only from", "Press Build again, look at it, then make the film.\"\n    if \"only from"), "the maker's sentences for the song page no longer send the person to a Build button")
m("F31", MS, ('FILM_GONE_WORDS = "That film is not there any more."', 'FILM_GONE_WORDS = "Gone"'), "the film-gone sentence is the one written")
m("F32", MS, ('        S()["film"] = out  ', '        S()["unused"] = out  '), "the page's own film is the one just made")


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
