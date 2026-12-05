"""Planted faults for the v17 checks of tests/test_app_play_here.py (Play it here: the film door, the link that opens the app's page at a film, the runner's note of which film each request made). One fault at a
time, on a fresh copy of tools/ and the test file, baseline first. A fault is CAUGHT when a FAIL line of the test contains the text named for it; otherwise MISSED (or CRASH when the run died without a FAIL line,
which is NOT a catch). py -I -B everywhere. RYAGRAM_MUT_WORK must be your own scratch folder inside D:\\Ryagram-scratch\\<session>\\. Usage: py app_v17_mutants.py [id ...]"""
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
OUT = WORK / "mut17-results.json"
RQ, DM = "tools/ryagram_requests.py", "tools/desktop_maker.py"
TEST = "tests/test_app_play_here.py"
M = []


def m(mid, f, edits, expect):
    """edits: one (old, new) pair or a list of them, all applied to the one file."""
    M.append(dict(id=mid, file=f, edits=edits if isinstance(edits, list) else [edits], expect=expect))


CYR_A = chr(0x430)           # a Cyrillic letter that looks like a Latin a, written without an escape
# ---- the door: who may ask, what it takes
m("P01", DM, ('            if set(q) - {"project", "t"} or len(q.get("project") or []) != 1:', '            if len(q.get("project") or []) != 1:'), "v17 6 an extra address part")
m("P02", DM, ('    return film_inside(rec, STATE["out"])\n\n\ndef play_check', '    return Path(rec)\n\n\ndef play_check'), "v17 7 a file outside the films folder")
m("P03", DM, ("f, o = Path(film).resolve(strict=True), Path(out_dir).resolve(strict=True)", "f, o = Path(os.path.abspath(film)), Path(os.path.abspath(out_dir))"), "v17 7 a junction inside the films folder")
m("P04", DM, ("or not f.is_relative_to(o):", "or not str(f).startswith(str(o)):"), "v17 7 a sibling folder")
m("P05", DM, ('        if not self._auth(query_ok=True):\n            return\n        q = parse_qs(urlparse(self.path).query)\n        try:\n            if set(q) - {"project", "t"}',
               '        if not self._host_ok():\n            self._json(403, {"error": "no"})\n            return\n        q = parse_qs(urlparse(self.path).query)\n        try:\n            if set(q) - {"project", "t"}'), "v17 5 no token")
m("P06", DM, ("        return host in (f\"127.0.0.1:{STATE['port']}\", f\"localhost:{STATE['port']}\")", "        return True"), "v17 5 a wrong Host name")
m("P07", DM, ('        self.send_header("Cross-Origin-Resource-Policy", "same-origin")\n        self.end_headers()\n        if self._head:', '        self.send_header("Cross-Origin-Resource-Policy", "same-origin")\n        self.send_header("Access-Control-Allow-Origin", "*")\n        self.end_headers()\n        if self._head:'), "v17 2 a nosniff header")
m("P08", DM, ("        if m and (m.group(1) or m.group(2)):\n            if m.group(1):", "        if False and m:\n            if m.group(1):"), "v17 4 bytes=0-99")
m("P09", DM, ('self.send_header("Content-Length", str(end - start + 1))', 'self.send_header("Content-Length", str(end - start))'), "v17 2 the door sends the whole film")
m("P10", DM, ("start = max(0, size - int(m.group(2)))", "start = int(m.group(2))"), "v17 4 bytes=-50")
m("P11", DM, ("            if start > end:\n                self.send_response(416)", "            if False:\n                self.send_response(416)"), "v17 4 a start at or past the end")
m("P12", DM, ("            self._head = True\n            self._film_play()", "            self._film_play()"), "v17 3 HEAD sends the headers and then no bytes")
m("P13", DM, ('        if urlparse(self.path).path == "/api/film-play":\n            self._head = True', '        if False:\n            self._head = True'), "v17 3 HEAD answers 200")
m("P14", DM, ('self.send_header("Content-Type", "video/mp4")', 'self.send_header("Content-Type", "application/octet-stream")'), "v17 2 the door sends the whole film")
m("P15", DM, ('        self.send_header("Cache-Control", "no-store")\n        self.send_header("Content-Security-Policy", CSP)\n        self.send_header("X-Content-Type-Options", "nosniff")\n        self.send_header("Cross-Origin',
               '        self.send_header("Content-Security-Policy", CSP)\n        self.send_header("X-Content-Type-Options", "nosniff")\n        self.send_header("Cross-Origin'), "v17 2 it says it takes ranges")
m("P16", DM, [("PLAY_ID = re.compile(", "_PLAYED = {}\nPLAY_ID = re.compile("), ('            f = play_film_file(q["project"][0])\n            f.stat()', '            f = _PLAYED.get(q["project"][0]) or _PLAYED.setdefault(q["project"][0], play_film_file(q["project"][0]))\n            f.stat()')], "v17 8 the film is deleted")
m("P17", DM, ("Path(film).resolve(strict=True), Path(out_dir).resolve(strict=True)", "Path(film).resolve(), Path(out_dir).resolve()"), "v17 8 the film is deleted")
# ---- the runner's note of which film each request made
m("P20", RQ, ('            self._remember_film(job["project_id"], job["film"])\n', ""), "v17 1 Build writes the film's NAME")
m("P21", RQ, ("            d[project_id.lower()] = name\n", "            d[project_id.lower()] = str(film)\n"), "v17 1 Build writes the film's NAME")
m("P22", RQ, ('v == Path(v).name and not any(c in v for c in "/:" + chr(92)) and ', ""), "v17 1 a name with a folder part")
m("P23", RQ, ('if j and j["project_id"].lower() == project_id.lower() and j["state"] == "built" and j.get("film"):', 'if j and j["state"] == "built" and j.get("film"):'), "v17 1 the film for a request is the one that request made")
m("P24", RQ, ("            d = dict(list(d.items())[-FILMS_KEEP:])\n", "            d = dict(list(d.items()))\n"), "v17 1 the file is kept to the newest")
m("P25", RQ, ("        except (OSError, ValueError):\n            return {}\n        return {k: v for k, v in d.items()", "        except OSError:\n            return {}\n        return {k: v for k, v in d.items()"), "v17 1 a damaged file")
# ---- the link from the site or an AI chat
m("P30", DM, ("            here = True\n        except Problem:\n            here = False\n", "            here = True\n        except Problem:\n            here = True\n"), "v17 10 a link with a film this computer does not have")
m("P31", DM, ("or self.headers.get(\"X-Maker-Token\") or not self._host_ok() or not PLAY_ID", "or self.headers.get(\"X-Maker-Token\") or not PLAY_ID"), "v17 10 a wrong Host name")
m("P32", DM, ('        if set(q) != {"film"} or len(q["film"]) != 1 or', '        if "film" not in q or len(q["film"]) != 1 or'), "v17 10 an extra part")
m("P33", DM, ('or not self._host_ok() or not PLAY_ID.match(q["film"][0]):', "or not self._host_ok():"), "v17 10 not an id")
m("P34", DM, ('extra=(("Cross-Origin-Resource-Policy", "same-origin"), ("Cross-Origin-Opener-Policy", "same-origin")))', "extra=())"), "v17 10 ... a response only this website")
m("P35", DM, ('        elif path == "/api/play-check":\n            if self._auth():', '        elif path == "/api/play-check":\n            if True:'), "v17 9 the question needs the token")
m("P36", DM, ('{"playable": True, "name": f.name,', '{"playable": True, "name": str(f),'), "v17 9 the page's question gives yes")
m("P37", DM, ('                    if set(q) - {"project"}:\n                        raise Problem("Bad request.")\n                    self._json(200, play_check', '                    self._json(200, play_check'), "v17 9 an extra part in the question")
m("P38", DM, ("        else:\n            self.send_error(501, \"Unsupported method ('HEAD')\")        # as before v17: nothing else answers HEAD", "        else:\n            self._head = True\n            self.do_GET()"), "v17 3 HEAD on any other address")
# ---- the page
m("P40", DM, ("v.src = '/api/film-play?project=' + encodeURIComponent(pid) + '&t='", "v.src = '/api/film-play?project=' + encodeURIComponent(pid) + '&name=' + encodeURIComponent(pid) + '&t='"), "v17 11 the player's code asks only with the id")
m("P41", DM, ("new URLSearchParams(location.search).get('film') ||", "new URLSearchParams(location.search).get('movie') ||"), "v17 11 the card for a linked film reads the id")
m("P42", DM, ('PLAY_OK_WORDS = "This plays from this computer only. Nothing is sent anywhere."', 'PLAY_OK_WORDS = "This pl' + CYR_A + 'ys from this computer only. Nothing is sent anywhere."'), "v17 11 the sentence PLAY_OK_WORDS")
m("P43", DM, ('PLAY_NOT_HERE = "This film is not on this computer. A film plays only on the computer that made it."', 'PLAY_NOT_HERE = "This film is not on this computer."'), "v17 11 the sentence PLAY_NOT_HERE")
m("P44", DM, ("    if (sig !== reqSig) { reqSig = sig;", "    if (true) { reqSig = sig;"), "v17 11 the list of the AI's requests")
m("P45", DM, ("      const playBtn = el('button', { type: 'button', class: 'button secondary', onclick: () => { playBtn.disabled = true; fp.open(true).then(() => { playBtn.disabled = false; }); } }, 'Ready player');", "      const playBtn = el('button', { type: 'button', class: 'button secondary', onclick: () => { playBtn.disabled = true; fp.open(true).then(() => { playBtn.disabled = false; }); } }, 'Play');"), "v17 11 the button next to")
m("P47", DM, ("}); } }, 'Ready player');", "}); } }, 'Play it here');"), "12-04 the old film-button words")                       # the old label put back
m("P48", DM, ("{ type: 'button', class: 'button secondary', onclick: () => { playBtn.disabled = true; fp.open(true)", "{ type: 'button', class: 'button secondary', title: 'Play it here', onclick: () => { playBtn.disabled = true; fp.open(true)"), "12-04 the old film-button words")   # kept only as a hover title
m("P46", DM, ('Content-Range", f"bytes {start}-{end}/{size}")', 'Content-Range", f"bytes {start}-{end}/{size - 1}")'), "v17 4 bytes=0-99")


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
    if bad:                                     # a fault whose target line is gone proves nothing: it must fail the run, not pass as 38 of 39
        print("BADPATTERN (stale fault, re-aim it):", ", ".join(bad), flush=True)
        sys.exit(1)


main()
