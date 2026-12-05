"""Planted faults for the v20 checks (v22 sliders) of tests/test_app_beta_feedback.py (the email refusal sentence: the server's NEW words, word for word, one constant, the old one gone). One fault at a
time, on a fresh copy of tools/ and the test file, baseline first. A fault is CAUGHT when a FAIL line of the test contains the text named for it; otherwise MISSED (or CRASH when the run died without a FAIL line,
which is NOT a catch). py -I -B everywhere. RYAGRAM_MUT_WORK must be your own scratch folder inside D:\\Ryagram-scratch\\<session>\\. Usage: py app_v19_mutants.py [id ...]"""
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
OUT = WORK / "mutvm-results.json"
VM, JS = "tools/maker_voicematch.py", "tools/maker-voicematch/voicematch.js"
TEST = "tests/test_app_voicematch.py"
FX = ""
M = []


def m(mid, f, edits, expect, env=None):
    """edits: one (old, new) pair or a list of them, all applied to the one file."""
    M.append(dict(id=mid, file=f, edits=edits if isinstance(edits, list) else [edits], expect=expect, env=env or {}))


m("V01", VM, ("BAND_CLOSE, BAND_SOME = 0.50, 0.25", "BAND_CLOSE, BAND_SOME = 0.30, 0.25"), "VM1")
m("V02", VM, ("        if w[2] < sim - 0.10:\n", "        if True:\n"), "VM4")
m("V03", VM, ('"mine": os.path.basename(self._files["mine"]) if self._files["mine"] else None', '"mine": self._files["mine"]'), "VM13")
m("V04", VM, ('    if not path.startswith("/api/voicematch"):\n        return False\n    if not on():\n        send_json(404, {"error": "Not found."})\n        return True\n', '    if not path.startswith("/api/voicematch"):\n        return False\n'), "VM19")
m("V05", VM, ("            except Exception:  # noqa: BLE001\n                raise Refused(W_FAILED) from None", "            except Exception as e:  # noqa: BLE001\n                raise Refused(str(e)) from None"), "VM17")
m("V06", JS, ("$('vm-go').addEventListener('click', async ev => {\n    if (!ev.isTrusted) return;\n", "$('vm-go').addEventListener('click', async ev => {\n"), "VM26")
m("V07", VM, ("MIN_S = 1.5 ", "MIN_S = 0.1 "), "FM8")
m("V08", VM, ("        with self._lock:\n            self._busy = False\n        return {", "        return {"), "VM14")

# one planted fault per failure message (CC1 dispatch 3)
m("W01", VM, ("W_NEED_BOTH if not (self._files[" + chr(34) + "mine" + chr(34) + "] or self._files[" + chr(34) + "ref" + chr(34) + "]) else", "W_NEED_MINE if not (self._files[" + chr(34) + "mine" + chr(34) + "] or self._files[" + chr(34) + "ref" + chr(34) + "]) else"), "FM1")
m("W02", VM, ("(W_NEED_REF if self._files[" + chr(34) + "mine" + chr(34) + "] else W_NEED_MINE)", "(W_NEED_MINE if self._files[" + chr(34) + "mine" + chr(34) + "] else W_NEED_REF)"), "FM2")
m("W03", VM, ("mp3, m4a or mp4." + chr(34) + " % WHO[who]", "mp3, m4a or mp4." + chr(34) + " % WHO[" + chr(34) + "mine" + chr(34) + "]"), "FM4")
m("W04", VM, ("            for who in (" + chr(34) + "mine" + chr(34) + ", " + chr(34) + "ref" + chr(34) + "):" + chr(10) + "                if not self._exists(self._files[who]):" + chr(10) + "                    raise Refused(w_cant_open(who))" + chr(10), ""), "FM5")
m("W05", VM, ("raise Refused(w_unreadable(who)) from None" + chr(10) + "        if len(w) == 0:", "raise Refused(w_cant_open(who)) from None" + chr(10) + "        if len(w) == 0:"), "FM6")
m("W06", VM, ("if float(np.sqrt(np.mean(w.astype(" + chr(34) + "float64" + chr(34) + ") ** 2))) < SILENT_RMS:", "if False:"), "FM7")
m("W07", VM, ("if len(w) / sr < MIN_S:" + chr(10) + "            raise Refused(w_short(who, len(w) / sr))", "if len(w) / sr < MIN_S:" + chr(10) + "            raise Refused(w_short(" + chr(34) + "mine" + chr(34) + ", len(w) / sr))"), "FM8")
m("W08", VM, ("Nothing is wrong with your recordings. Add the model file", "Add the model file"), "FM9")
m("W09", VM, ("if _mixed([e for _, _, e in em]):", "if False:"), "FM11")
m("W10", VM, ("if _mixed(er):", "if False:"), "FM12")
m("W11", VM, ("MIX_PAIR, MIX_SHARE, MIX_MIN_WIN = 0.05, 0.35, 4", "MIX_PAIR, MIX_SHARE, MIX_MIN_WIN = 0.05, 0.35, 2"), "FM13")
m("W12", VM, ("Wait for it to finish, then press Compare again.", "Please hold on."), "FM14")
m("W13", VM, ("The reference clip is not chosen yet. Press Choose a file next to Reference clip, then press Compare.", "The reference clip is not chosen yet."), "FM16")
m("W14", VM, ("Press Compare again. If it stops again, try shorter clips.", "Press Compare again."), "FM15")


def apply(path: Path, edits):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in edits:
        assert s.count(old) == 1, (path.name, s.count(old), old[:70])
        s = s.replace(old, new)
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


def run(d: Path, extra=None):
    env = dict(os.environ, **(extra or {}), TEMP=str(d / "tmp"), TMP=str(d / "tmp"), TMPDIR=str(d / "tmp"), NO_PROXY="127.0.0.1,localhost", PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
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
            rc, fails, tail, npass, _sk = run(d, {k: (FX if v == "@FX" else v) for k, v in x["env"].items()})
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


main()
