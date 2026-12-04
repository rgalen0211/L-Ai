"""MUST-FAIL runner for 'New compilation' (tests/test_app_local_requests.py, CONNECT 12-03, Ryan's walk 5 finding A6). It plants ONE fault at a time in a SCRATCH COPY of tools/ and the tests and the connector
file it needs (the real files are never touched), runs tests/test_app_local_requests.py FROM THAT COPY, and requires a FAIL line (rc 1, never a crash). A baseline run on an unbroken copy must pass first, and
each fault's text must occur EXACTLY once. Nothing is deleted: every copy and log stays in the scratch folder.

    py -I -B tests/app_local_requests_mutants.py <a NEW scratch folder on D:>       rc 0 = every fault caught

Run it ALONE in this tree (one runner at a time).
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None
if BASE is None or (BASE.exists() and any(BASE.iterdir())) or not str(BASE).upper().startswith("D:"):
    sys.exit("Give a NEW scratch folder on D:.")
BASE.mkdir(parents=True, exist_ok=True)

RQ, LRM, CAL, DM, MAB = "tools/ryagram_requests.py", "tools/ryagram_local_requests.py", "tools/ryagram_calibrate.py", "tools/desktop_maker.py", "tools/make_app_bundle.py"
M = [
    (RQ, "a local run's steps are handed to the report sender", "        if self.local:\n            self.sent.append(p)", "        if False:\n            self.sent.append(p)"),
    (RQ, "report_run no longer refuses a local id (a report could be sent for one)", "        if _lr.is_local(body.get(\"project_id\")):\n            return \"app_refused\"", "        if False:\n            return \"app_refused\""),
    (RQ, "a reporter for a local id sends heartbeats", "            if self.local or self.final or self.beats_off", "            if self.final or self.beats_off"),
    (RQ, "a local id is looked up in the site's list, not in the local one", "        if _lr.is_local(project_id):\n            return self.local if self.local is not None else _NoLocal()", "        if False:\n            return self.local if self.local is not None else _NoLocal()"),
    (RQ, "a plan made here is closed 'on Ryagram' when the page is quiet", "                    if not rep.local:", "                    if True:"),
    (RQ, "a site row carrying a local-looking id is believed (an id that could collide)", " and _UUID.match(pid) and not _lr.is_local(pid) else", " and _UUID.match(pid) else"),
    (RQ, "a plan made here tells the person to keep the page open for Ryagram", "(\"Press Build.\" if rep.local else", "(\"Press Build.\" if False else"),
    (LRM, "a place on the computer is taken in the words (a path can be stored)", "    if _PLACE.search(phrase) or _PATHISH.search(phrase):", "    if False:"),
    (LRM, "nine folders are taken (the cap of 8 is gone)", "    if len(names) > MAX_FOLDERS:", "    if len(names) > 80:"),
    (LRM, "a phrase of any length is taken (the connector's 200 is gone)", "    if len(phrase) > PHRASE_MAX:", "    if len(phrase) > 100000:"),
    (LRM, "extra keys in the body (a song, a note, a path) are accepted", "    if not isinstance(body, dict) or set(body) != set(KEYS):", "    if not isinstance(body, dict) or not set(KEYS) <= set(body):"),
    (LRM, "a hand-edited file's request is believed as written (a song comes back)", "    return got if got == req else None", "    return req"),
    (LRM, "the local id is made with a version-4 digit, like a site id", "-0{sha[4:7]}-", "-4{sha[4:7]}-"),
    (LRM, "is_local accepts a version-4 id (it could stand for a site id)", "_LOCAL_ID = re.compile(r\"^00000000-[0-9a-f]{4}-0[0-9a-f]{3}-", "_LOCAL_ID = re.compile(r\"^00000000-[0-9a-f]{4}-[0-9a-f]{4}-"),
    (LRM, "the file is written in place, not made whole and moved over", "        os.replace(tmp, self.path)", "        self.path.write_bytes(tmp.read_bytes())"),
    (LRM, "no cap on how many are kept", "            rows = rows[-MAX_KEPT:]", "            rows = rows[-MAX_KEPT * 10:]"),
    (LRM, "a '=' in a folder name is taken", " or \"=\" in f or ", " or "),
    (LRM, "the same request saved again becomes a second row", "            rows = [x for x in self._rows if x[\"id\"] != row[\"id\"]] + [row]", "            rows = list(self._rows) + [row]"),
    (CAL, "the answers of a request written here can be sent", "        if _lr.is_local(project_id):\n            raise Refused(W_LOCAL)                      # a request written in this app: nothing about it leaves this computer", "        if False:\n            raise Refused(W_LOCAL)"),
    (DM, "the Check-each-match view is not marked as written here (the page would offer Send)", "        v = {**v, \"local\": True, \"opt_in\": False, \"can_send\": False,", "        v = {**v, \"opt_in\": False, \"can_send\": False,"),
    (DM, "a press the browser did not make itself saves a request", "onclick: ev => { if (!ev.isTrusted) return; save(); } }, 'Save');", "onclick: ev => { save(); } }, 'Save');"),
    (DM, "the new door is missing from the closed list of endpoints", "\"request-open-folder\", \"local-request-save\", \"calibrate\",", "\"request-open-folder\", \"calibrate\","),
    (MAB, "the new tool does not travel in the app", "RUNTIME_TOOLS = RUNTIME_TOOLS + (\"ryagram_local_requests.py\",)", "RUNTIME_TOOLS = RUNTIME_TOOLS + ()"),
    (DM, "the list made here is shown while signed out", "    const list = r && r.on && Array.isArray(r.local) ? r.local : null;", "    const list = r && Array.isArray(r.local) ? r.local : null;"),
    (DM, "a request written here shows the opt-in and Send in the matches card", "        ...(v.local ? [el('p', { class: 'note', role: 'status' }, msg)] :", "        ...(false ? [el('p', { class: 'note', role: 'status' }, msg)] :"),
    (DM, "the list made here is drawn again at every question (a run that is going loses its block)", "    if (sig === localSig) return;", "    if (false) return;"),
]


def make_copy(name):
    d = BASE / name
    (d / "tools").mkdir(parents=True)
    (d / "tests").mkdir()
    (d / "supabase" / "functions" / "connect-core").mkdir(parents=True)
    for p in (ROOT / "tools").glob("*.py"):
        shutil.copy2(p, d / "tools" / p.name)
    for t in ("test_app_local_requests.py", "test_app_calibrate.py"):
        shutil.copy2(ROOT / "tests" / t, d / "tests" / t)
    shutil.copy2(ROOT / "supabase" / "functions" / "connect-core" / "tools.ts", d / "supabase" / "functions" / "connect-core" / "tools.ts")
    return d


def replace_once(path: Path, old: str, new: str) -> int:
    raw = path.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") // 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    n = s.count(old)
    if n != 1:
        return n
    path.write_bytes((s.replace(old, new).replace("\n", "\r\n") if crlf else s.replace(old, new)).encode("utf-8"))
    return 1


def run(d: Path, tag: str):
    tmp = BASE / f"temp-{tag}"
    tmp.mkdir()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", NO_PROXY="127.0.0.1,localhost", TEMP=str(tmp), TMP=str(tmp), TMPDIR=str(tmp))
    r = subprocess.run([sys.executable, "-I", "-B", str(d / "tests" / "test_app_local_requests.py")], cwd=str(d), capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=900)
    (BASE / f"log-{tag}.txt").write_text(r.stdout + r.stderr, encoding="utf-8")
    fails = [l.strip() for l in r.stdout.splitlines() if l.startswith("FAIL")]
    return r.returncode, fails, ("Traceback" in r.stderr)


def main() -> int:
    d = make_copy("base")
    rc, fails, crashed = run(d, "base")
    print(f"baseline (unbroken copy): rc {rc}, {len(fails)} failures")
    if rc != 0:
        print("The unbroken copy does not pass, so no fault can be judged. Stopped.")
        return 2
    caught = 0
    for i, (fn, what, old, new) in enumerate(M):
        d = make_copy(f"m{i}")
        n = replace_once(d / fn, old, new)
        if n != 1:
            print(f"  BROKEN m{i}: {what} (the text to change was found {n} times in {fn}, need 1)")
            continue
        rc, fails, crashed = run(d, f"m{i}")
        hit = rc == 1 and bool(fails) and not crashed
        caught += hit
        print(f"  {'CAUGHT' if hit else 'MISSED'} m{i}: {what}  [rc {rc}; {len(fails)} failed; first: {fails[0][:90] if fails else ('crashed' if crashed else 'none')}]")
    print(f"faults caught: {caught} of {len(M)}")
    return 0 if caught == len(M) else 1


if __name__ == "__main__":
    sys.exit(main())
