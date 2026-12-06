"""Must-fail proof for tests/test_app_auto_build.py (FACES 12-06). Each mutant plants ONE fault in a scratch copy of tools/ and tests/ and the test must then FAIL on the check line(s) named for it
(a crash, a timeout, a mutant that did not apply, or a FAIL on some other line is NOT a catch). The unbroken copy must pass first.

    py -I -B tests/test_app_auto_build_mutants.py <scratch base folder on D:>          exit 0 only when every mutant is caught"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = Path(sys.argv[1])
DM, RQ = "desktop_maker.py", "ryagram_requests.py"
# (file in tools/, what is planted, old text, new text, FAIL line prefixes of which at least one must appear)
M = [
    (RQ, "a SONG request is offered the switch", 'if not got or self._is_song(got[0]):\n            return {"available": False}', 'if not got:\n            return {"available": False}', ("B3", "D10", "E2")),
    (RQ, "the setter takes a SONG request", '        if self._is_song(got[0]):\n            raise RunRefused(AUTO_SONG)\n', '', ("B4", "E3")),
    (RQ, "a claim for a SONG request passes", 'return bool(got) and not self._is_song(got[0]) and self.settings.auto_build(pid)', 'return bool(got) and self.settings.auto_build(pid)', ("D11",)),
    (RQ, "a plan made with the switch OFF is due an automatic Build", 'if not got or self._is_song(got[0]) or not self.settings.auto_build(pid):\n            return False', 'if not got or self._is_song(got[0]):\n            return False', ("C2", "C3", "E12")),
    (RQ, "an automatic Build with the switch off at the claim", 'return bool(got) and not self._is_song(got[0]) and self.settings.auto_build(pid)', 'return bool(got) and not self._is_song(got[0])', ("D6", "C4", "E12")),
    (RQ, "one plan builds by itself twice (the claim is not used up)", '            j["auto_taken"] = True\n', '            pass\n', ("D2", "D5", "E11", "E14")),
    (RQ, "retroactive: a switch turned on after the plan is ready fires", 'if not j or j.get("state") != "drafted" or not j.get("auto") or j.get("auto_taken") or j["rep"].final:', 'if not j or j.get("state") != "drafted" or j.get("auto_taken") or j["rep"].final:', ("C3", "C4", "E12")),
    (RQ, "the switch state is sent to the site", '        self.settings.set_auto_build(project_id, on)\n        return self.auto_build_view(project_id)', '        self.settings.set_auto_build(project_id, on)\n        self.signin.api("POST", "/node/auto", {"auto": on})\n        return self.auto_build_view(project_id)', ("F1", "F4")),
    (RQ, "a plan that found no places is built by itself", 'if not (isinstance(found, dict) and isinstance(found.get("places"), int) and found["places"] >= 1):\n            return False', 'if False:\n            return False', ("D7",)),
    (RQ, "a plan that finished while the page was closed is built by itself", 'if self.clock() - self.last_seen > self.page_grace_s:\n            return False', 'if False:\n            return False', ("D8",)),
    (RQ, "the switch is not kept", '[-AUTO_CAP:] if on else have\n            self._save()', '[-AUTO_CAP:] if on else have\n', ("A3", "A5")),
    (RQ, "the switch is on by default", 'return project_id in self._auto', 'return True', ("A1", "B1", "C2")),
    (RQ, "one request's switch turns on every request's", 'return project_id in self._auto', 'return bool(self._auto)', ("A2",)),
    (RQ, "the sentence is shown while the switch is off", '"note": AUTO_NOTE if on else ""}', '"note": AUTO_NOTE}', ("B1", "E1")),
    (RQ, "the switch label is reworded", 'AUTO_LABEL = "Build automatically when the plan is ready"', 'AUTO_LABEL = "Build automatically"', ("B1", "E1")),
    (RQ, "the settings file is not size-capped by id shape", '[x for x in data["auto_build"] if isinstance(x, str) and re.fullmatch(r"[0-9A-Za-z_-]{1,64}", x)]', '[x for x in data["auto_build"]]', ("A6",)),
    (DM, "an automatic Build is accepted without a claim", '    if body.get("auto") is True:\n        _run_call(r.auto_claim, pid)\n', '', ("E12", "E11", "E14")),
    (DM, "'auto' may be anything", ' or ("auto" in body and body["auto"] is not True)', '', ("E8",)),
    (RQ, "the film an automatic Build made is not marked (no review list)", 'j["auto_built"] = True', 'pass', ("D4b", "E10b")),
    (RQ, "a film the person built themselves is marked automatic", 'if j.get("auto_built") and j["state"] in ("building", "built"):', 'if j["state"] in ("building", "built"):', ("D13",)),
    (DM, "the card's view has no switch", ', "auto": r.auto_build_view(project_id)}', '}', ("E1", "E2")),
]


def run(root: Path):
    p = subprocess.run([sys.executable, "-I", "-B", str(root / "tests" / "test_app_auto_build.py")], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900,
                       env={**os.environ, "NO_PROXY": "127.0.0.1,localhost"})
    return p.returncode, p.stdout + p.stderr


def main():
    root = Path(tempfile.mkdtemp(prefix="ZZTautomut-", dir=str(BASE)))
    try:
        base = root / "base"
        for d in ("tools", "tests"):
            shutil.copytree(ROOT / d, base / d, ignore=shutil.ignore_patterns("__pycache__", "node_modules"))
        rc, out = run(base)
        print(f"baseline (unbroken copy): rc {rc}, {out.count('PASS  ')} PASS, {out.count('FAIL  ')} FAIL")
        if rc != 0 or "all passed" not in out:
            print(out[-1500:])
            print("BASELINE DID NOT PASS: nothing below proves anything")
            return 2
        caught, bad = 0, []
        for i, (fname, what, old, new, want) in enumerate(M, 1):
            d = root / f"m{i}"
            shutil.copytree(base, d)
            f = d / "tools" / fname
            txt = f.read_bytes().decode("utf-8")
            crlf = "\r\n" in txt
            lf = txt.replace("\r\n", "\n")
            if lf.count(old) != 1:
                print(f"  RAN BADLY  {what}: the planted text matched {lf.count(old)} times")
                bad.append(what)
                continue
            f.write_bytes((lf.replace(old, new).replace("\n", "\r\n") if crlf else lf.replace(old, new)).encode("utf-8"))
            rc, out = run(d)
            failed = [ln.split()[1] for ln in out.splitlines() if ln.startswith("FAIL  ")]
            if rc != 0 and any(w in failed for w in want):
                caught += 1
                print(f"  caught     {what}  (FAIL {', '.join(failed[:6])})")
            else:
                print(f"  MISSED     {what}  (rc {rc}; failed lines {failed[:6]}; wanted one of {want}{'; crashed' if 'Traceback' in out else ''})")
                bad.append(what)
            shutil.rmtree(d, ignore_errors=True)
        print(f"{caught} of {len(M)} planted faults caught")
        return 0 if not bad else 1
    finally:
        shutil.rmtree(root, ignore_errors=True)


sys.exit(main())
