"""Must-fail proof for tools/check-song-request-card.py (FACES 12-06). Each mutant plants ONE fault in a scratch copy of tools/ and the check must then FAIL by its own check lines
(a crash, a timeout or a mutant that did not apply is NOT a catch). The unbroken copy must pass first.

    py -I -B tools/check-song-request-card-mutants.py <a Ryagram folder that has ryagram/local> <scratch base folder on D:>      exit 0 only when every mutant is caught"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ENGINE = Path(sys.argv[1]).resolve()
BASE = Path(sys.argv[2])
MOD, DM, RQ = "ryagram_song_requests.py", "desktop_maker.py", "ryagram_requests.py"
M = [
    (DM, "Build runs when the card is opened or read", '    return _song_runner().view(project_id)', '    v = _song_runner().view(project_id)\n    if v.get("can_build"):\n        _song_call(_song_runner().build, project_id)\n    return v'),
    (MOD, "Build without the plan id", 'f"--song={song}", f"--approve-plan={plan_id}"]', 'f"--song={song}"]'),
    (MOD, "Build with a stale plan id after a changed song", 'if plan["sig"] != self._sig(pid, req, sha):\n                raise SongRefused(W_STALE)', 'pass'),
    (MOD, "the phrase is shown without quotes", 'return "\\u201c" + _plain(phrase, 300) + "\\u201d"', 'return _plain(phrase, 300)'),
    (MOD, "the song path is taken from the request", 'plan_command(self.python, reqfile, wd, out, model, pairs, st["song"])', 'plan_command(self.python, reqfile, wd, out, model, pairs, req.get("song_file") or st["song"])'),
    (MOD, "the plan step runs the build command", '"ryagram.local", "song-plan-request", f"--work-dir={wd}"', '"ryagram.local", "song-build-request", f"--work-dir={wd}"'),
    (DM, "a song request is shown as the plain compilation card", "if (x.song === true && x.project_id", "if (false && x.project_id"),
    (RQ, "a song request is not told apart on the list", 'out["song"] = True', 'out["song"] = False'),
    (DM, "a script's click presses Build", "onclick: async ev => { if (!ev.isTrusted) return; build.disabled = true; await act('/api/request-song-build'); draw(); } }, 'Build')", "onclick: async ev => { build.disabled = true; await act('/api/request-song-build'); draw(); } }, 'Build')"),
    (MOD, "a file that is not a sound is accepted as the song", "if p.suffix.lower() not in _ms.AUDIO_EXTS or not p.is_file():", "if False:"),
    (MOD, "the song module can reach the network", "import threading\n", "import threading\nimport urllib.request\n"),
    (MOD, "one plan builds again and again", 'st["plan"] = None                                   # one press, one plan: another build needs its own plan', "pass"),
    (MOD, "the right-to-use tick is not needed", 'if not st["rights"]:\n                raise SongRefused(W_NEED_RIGHTS)', "if False:\n                raise SongRefused(W_NEED_RIGHTS)"),
    (MOD, "Build does not look at the tick again", 'if not st["rights"]:                                # the tick can be taken back after the plan: no Build without it\n                raise SongRefused(W_NEED_RIGHTS)', 'if False:\n                raise SongRefused(W_NEED_RIGHTS)'),
    (MOD, "a changed folder does not make the plan out of date", '"folders": sorted((n, str(have.get(n))) for n in self._names(req))}', '"folders": []}'),
]


def run(tools: Path):
    p = subprocess.run([sys.executable, "-I", "-B", str(tools / "check-song-request-card.py"), str(ENGINE), str(BASE)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900,
                       env={**__import__("os").environ, "NO_PROXY": "127.0.0.1,localhost"})
    return p.returncode, p.stdout + p.stderr


def main():
    root = Path(tempfile.mkdtemp(prefix="ZZTsongmut-", dir=str(BASE)))
    try:
        base = root / "base" / "tools"
        shutil.copytree(HERE, base, ignore=shutil.ignore_patterns("__pycache__", "node_modules"))
        rc, out = run(base)
        print(f"baseline (unbroken copy): rc {rc}, {out.count('  ok   ')} ok, {out.count('  FAIL ')} FAIL")
        if rc != 0 or "all passed" not in out:
            print(out[-1500:])
            print("BASELINE DID NOT PASS: nothing below proves anything")
            return 2
        caught, bad = 0, []
        for i, (fname, what, old, new) in enumerate(M, 1):
            d = root / f"m{i}" / "tools"
            shutil.copytree(base, d)
            f = d / fname
            txt = f.read_bytes().decode("utf-8")
            crlf = "\r\n" in txt
            lf = txt.replace("\r\n", "\n")
            if lf.count(old) != 1:
                print(f"  RAN BADLY  {what}: the planted text matched {lf.count(old)} times")
                bad.append(what)
                continue
            lf = lf.replace(old, new)
            f.write_bytes((lf.replace("\n", "\r\n") if crlf else lf).encode("utf-8"))
            rc, out = run(d)
            fails = out.count("  FAIL ")
            if rc != 0 and fails > 0 and "Traceback" not in out.split("FAILED:")[0][-3000:]:
                caught += 1
                print(f"  caught     {what}  ({fails} check line(s) failed)")
            elif rc != 0 and fails > 0:
                caught += 1
                print(f"  caught     {what}  ({fails} check line(s) failed, and it also crashed)")
            else:
                print(f"  MISSED     {what}  (rc {rc}, {fails} FAIL lines{', crashed' if 'Traceback' in out else ''})")
                bad.append(what)
            shutil.rmtree(root / f"m{i}", ignore_errors=True)
        print(f"{caught} of {len(M)} planted faults caught")
        return 0 if not bad else 1
    finally:
        shutil.rmtree(root, ignore_errors=True)


sys.exit(main())
