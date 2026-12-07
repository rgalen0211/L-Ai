"""Planted faults for tests/test_app_song_polish.py (FACES 12-07: the film served in chunks, and both Plan buttons off while a film is made). One fault at a time, on a fresh scratch copy of tools/ and the
test, BASELINE FIRST on an unplanted copy. A fault is CAUGHT when a FAIL line of the test contains the text named for it; otherwise MISSED. A run that died with no FAIL line is a CRASH and a fault whose target
text is gone is BADPATTERN (stale: re-aim it); neither is a catch. Each run makes its own folder under RYAGRAM_MUT_WORK (a folder of your own inside D:\\Ryagram-scratch\\<session>\\) and removes THAT folder
(and only that one, made by this run) right after its result is recorded, so at most one copy exists at a time. py -I -B everywhere; the real dialog is never shown (the test guards tkinter and subprocess).
Usage: py -I -B tools/app_song_polish_mutants.py [id ...]   (exit 0 only when the baseline is green and every fault is CAUGHT)"""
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
OUT = WORK / f"songpolish-mut-results-{STAMP}.json"
MS, JS, DM = "tools/maker_song.py", "tools/maker-song/song.js", "tools/desktop_maker.py"
TEST = "tests/test_app_song_polish.py"
M = []


def m(mid, f, edits, expect):
    M.append(dict(id=mid, file=f, edits=edits if isinstance(edits, list) else [edits], expect=expect))


m("P01", MS, ("buf = fh.read(min(chunk, left))", "buf = fh.read(left)"), "copy_chunks never asks the file for more than one chunk at a time")
m("P02", MS, ("send_file(200, f, \"video/mp4\", SONG_CSP)", "send(200, f.read_bytes(), \"video/mp4\", SONG_CSP)"), "the server never calls read_bytes on the film")
m("P03", DM, ("size = os.fstat(fh.fileno()).st_size\n            self.send_response(code)\n            self.send_header(\"Content-Type\", ctype)\n            self.send_header(\"Content-Length\", str(size))\n", "size = os.fstat(fh.fileno()).st_size\n            self.send_response(code)\n            self.send_header(\"Content-Type\", ctype)\n"), "it carries its Content-Length")
m("P04", MS, ("if f is None or f.stat().st_size > FILM_PLAY_MAX:", "if f is None:"), "a film over the 700 MB cap is not served")
m("P05", JS, ("for (const id of ['build', 'plan-again']) { const pb", "for (const id of ['plan-again']) { const pb"), "while a film is made the top Plan my song and the Plan again buttons are both off")
m("P06", JS, ("async function build() {\n    if (S.rendering) { err('A render is already running. Wait for it to finish.'); return; }\n", "async function build() {\n"), "pressing either Plan button during the render starts no plan")
m("P07", JS, ("pb.disabled = S.building || S.rendering;", "pb.disabled = S.building;"), "while a film is made the top Plan my song and the Plan again buttons are both off")
m("P08", MS, ("FILM_CHUNK = 1 << 20", "FILM_CHUNK = 1 << 30"), "the film is copied one megabyte at a time")
m("P09", MS, ("and f.resolve().is_relative_to(Path(_dm.STATE[\"out\"]).resolve()):", "and True:"), "a film outside the films folder is not served")
m("P10", MS, ("f.is_file() and f.suffix.lower() == \".mp4\" and", "f.is_file() and"), "a file that is not an mp4 is not served")
m("P11", DM, ("                (_song_mod() or _amv_mod()).copy_chunks(fh, self.wfile.write, size)", "                self.wfile.write(fh.read())"), "the server wrote it in")
m("P13", DM, ("self.send_header(\"Content-Security-Policy\", csp or CSP)\n            self.send_header(\"X-Content-Type-Options\", \"nosniff\")\n            self.send_header(\"Referrer-Policy\", \"no-referrer\")\n            self.end_headers()\n            if not self._head:", "self.send_header(\"Content-Security-Policy\", CSP)\n            self.send_header(\"X-Content-Type-Options\", \"nosniff\")\n            self.send_header(\"Referrer-Policy\", \"no-referrer\")\n            self.end_headers()\n            if not self._head:"), "the same headers as before")
m("P12", JS, ("    S.rendering = false; drawStatus();\n    if (done) await showFilm(done);", "    S.rendering = false;\n    if (done) await showFilm(done);"), "after the film is made every button is back on")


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
    shutil.copy(SRC / "tests" / "test_app_song_flow.py", d / "tests" / "test_app_song_flow.py")      # its page driver is read by the new test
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
