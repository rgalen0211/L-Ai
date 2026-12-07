"""Planted faults for tests/test_app_karaoke.py (Karaoke Beta). One fault at a time, on a fresh copy of tools/ and the test files, baseline first. A fault is CAUGHT when a FAIL line of
the test starts with the check id named for it; otherwise MISSED (or CRASH when the run died without a FAIL line, which is NOT a catch). A pattern that is absent or appears twice is
BADPATTERN. py -I -B everywhere. RYAGRAM_MUT_WORK must be your own scratch folder inside D:\\Ryagram-scratch\\<session>\\. Usage: py app_kar_mutants.py [id ...]
Never run two runners at once."""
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
OUT = WORK / "mutkar-results.json"
KM, KC, JS, DM = "tools/maker_karaoke.py", "tools/karaoke_core.py", "tools/maker-karaoke/karaoke.js", "tools/desktop_maker.py"
TEST = "tests/test_app_karaoke.py"
COPY_TESTS = (TEST, "tests/test_app_voicematch.py")
M = []
NL = chr(10)


def m(mid, f, edits, expect):
    """edits: one (old, new) pair or a list of them, all applied to the one file. expect: the check id (with its trailing space) that must FAIL."""
    M.append(dict(id=mid, file=f, edits=edits if isinstance(edits, list) else [edits], expect=expect))


# the maths
# the line floor (WORKER's own fault LF1, 14:07, was missed; and the floor counted tune frames, so a blip was judged)
m("L01", KC, ("LINE_MIN_FRAMES = 8 ", "LINE_MIN_FRAMES = 1 "), "K70 ")                                                                     # the 0.2 s floor lowered to one frame
m("L02", KC, ("        if len(used) >= LINE_MIN_FRAMES and first is not None:", "        if len(errs) >= LINE_MIN_FRAMES and first is not None:"), "K70 ")   # the floor counted on tune frames, not sung frames
m("C01", KC, [("    off = float(np.nanmedian(tc) - np.nanmedian(gc))", "    off = 0.0"), ("        off += float(np.median(err0))" + NL, "        pass" + NL)], "K13 ")                  # key-free offset removed
m("C02", KC, ('    return (np.asarray(c, dtype="float64") + 600.0) % 1200.0 - 600.0', '    return np.asarray(c, dtype="float64")'), "K81 ")                                         # octave fold dropped
m("C03", KC, ("BAND_S = 2.0 ", "BAND_S = 20.0 "), "K20 ")                                                                                  # DTW band dropped (widened far past the take)
m("C04", KC, ("ON_CENTS, OFF_CENTS = 50.0, 150.0", "ON_CENTS, OFF_CENTS = 150.0, 150.0"), "K16 ")                                           # 'on' threshold moved
m("C05", KC, ("ON_CENTS, OFF_CENTS = 50.0, 150.0", "ON_CENTS, OFF_CENTS = 50.0, 400.0"), "K15 ")                                            # 'lost' threshold moved
m("C06", KC, ("ON_TIME_S, LATE_S = 0.25, 0.60", "ON_TIME_S, LATE_S = 1.0, 0.60"), "K17 ")                                                   # on-time window too wide
m("C07", KC, ('"on time" if abs(lag) <= ON_TIME_S else ("late" if lag > 0 else "early"))', '"on time" if abs(lag) <= ON_TIME_S else ("late" if lag < 0 else "early"))'), "K17 ")   # late sign flipped
m("C08", KC, ("lag = (first[1] - first[0]) * HOP_S", "lag = (first[0] - first[1]) * HOP_S"), "K18 ")                                        # lag measured backwards
m("C09", KC, ("res[" + chr(34) + "best" + chr(34) + "] = min(heard,", "res[" + chr(34) + "best" + chr(34) + "] = max(heard,"), "K25 ")  # best line = worst line
m("C10", KC, ("MIN_TAKE_S = 1.5 ", "MIN_TAKE_S = 0.5 "), "K22 ")                                                                            # short take scored
m("C11", KC, ("MIN_VOICED_FRAMES = 8 ", "MIN_VOICED_FRAMES = 0 "), "K22 ")                                                                 # noise not refused
m("C12", KC, ("    if rms < SILENT_RMS:", "    if False:"), "K22 ")                                                                         # silence scored
m("C13", KC, ("        entries.sort(key=lambda e: e[0])", "        pass"), "K2 ")                                                          # several stamps not put in order
m("C14", KC, ("        if entries[k][0] <= entries[k - 1][0]:", "        if entries[k][0] < entries[k - 1][0]:"), "K4 ")                          # an equal time accepted
# the app
m("A01", KM, ('"names": {k: (os.path.basename(self._files[k]) if self._files[k] else None) for k in WHICH}', '"names": {k: self._files[k] for k in WHICH}'), "K47 ")   # a path in the answer
m("A02", KM, ('    if not on():' + NL + '        send_json(404, {"error": "Not found."})' + NL + '        return True' + NL + '    import karaoke_sing  # noqa: PLC0415' + NL + '    if path.startswith("/api/karaoke/sing"):', '    import karaoke_sing  # noqa: PLC0415' + NL + '    if path.startswith("/api/karaoke/sing"):'), "K60 ")                    # switch ignored on POST
m("A03", KM, ('    if not on():' + NL + '        send_json(404, {"error": "Not found."})' + NL + '        return True' + NL + '    import karaoke_sing  # noqa: PLC0415  WORKER worker-karaoke-solo-1204', '    import karaoke_sing  # noqa: PLC0415  WORKER worker-karaoke-solo-1204'), "K61 ")       # switch ignored on GET (page served)
m("A04", DM, ('    if not STATE.get("kar_on"):' + NL + '        return None' + NL + '    _tools_on_path()' + NL + '    import maker_karaoke', '    if False:' + NL + '        return None' + NL + '    _tools_on_path()' + NL + '    import maker_karaoke'), "K67 ")   # maker loads it with the flag off
m("A05", DM, ('(KAR_LINK if STATE.get("kar_on") else "")', '(KAR_LINK if True else "")'), "K67 ")                                              # link shown with the flag off
m("A06", KM, ("script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; media-src blob:", "script-src *; style-src 'self'; connect-src 'self'; img-src 'self' data:; media-src blob:"), "K63 ")
m("A07", KM, ("low.endswith(LRC_EXTS)", "True"), "K49 ")                                                                                    # a wav accepted as a timing file
m("A08", KM, ("        except BaseException:" + NL + "            with self._lock:" + NL + "                self._busy = False" + NL + "            raise", "        except BaseException:" + NL + "            raise"), "K55 ")    # left busy
m("A09", KM, ("            except Exception:  # noqa: BLE001" + NL + "                raise Refused(W_FAILED) from None", "            except Exception as e:  # noqa: BLE001" + NL + "                raise Refused(str(e)) from None"), "K53 ")   # exception text shown
m("A10", KM, ("    if abs(off) >= 100.0:", "    if False:"), "K30 ")                                                                         # no key words
m("A11", JS, ("$('kar-go').addEventListener('click', async ev => {" + NL + "    if (!ev.isTrusted) return;" + NL, "$('kar-go').addEventListener('click', async ev => {" + NL), "K72 ")
# one planted fault per failure message
m("W01", KM, ("W_NEED_ALL = " + chr(34) + "No file is chosen yet. Choose your recording, the timing file and the song's tune, then press Score.", "W_NEED_ALL = " + chr(34) + "Nothing yet."), "K50 ")
m("W02", KM, ("            if not any(self._files.values()):" + NL + "                raise Refused(W_NEED_ALL)", "            if False:" + NL + "                raise Refused(W_NEED_ALL)"), "K50 ")
m("W03", KM, ('"lrc": "The timing file is not chosen yet. Press Choose a file next to Timing file, then press Score."', '"lrc": "The timing file is not chosen yet."'), "K51 ")
m("W04", KM, ('Choose it again." % LABELS[which]', '" % LABELS[which]'), "K37 ")
m("W05", KM, ("Your recording could not be read as sound. It may be damaged or have no audio track. Choose another file.", "Your recording could not be read as sound."), "K38 ")
m("W06", KM, ("Save or convert it as a wav file, choose it again, then press Score.", "Save it."), "K39 ")
m("W07", KC, ("Fix the order of the times in the file, or choose another timing file.", "Bad."), "K4 ")
m("W08", KC, ("Choose a timing file (.lrc) whose lines start with a time such as [00:12.50].", "No."), "K3 ")
m("W09", KC, ("Fix that line, or choose another melody file.", "Bad."), "K10 ")
m("W10", KM, ("Record again with the microphone on, then press Score.", "Silent."), "K42 ")
m("W11", KM, ("Record again closer to the microphone and sing the song, then press Score.", "Try again."), "K43 ")
m("W12", KM, ("Record the whole song, or at least a line, then press Score.", "Too short."), "K44 ")
m("W13", KM, ("so there is nothing to compare with.", "so be it."), "K45 ")
m("W14", KM, ("Wait for it to finish, then press Score again.", "Please hold on."), "K54 ")
m("W15", KM, ("The scoring stopped part way and nothing was kept. Press Score again. If it stops again, try a shorter recording.", "The scoring stopped."), "K53 ")
m("W16", KM, ("The song's tune is not a melody text file or a sound file. Choose a text file (.txt or .csv) of notes, or a recording such as wav or mp3.", "The song's tune is not a melody text file or a sound file."), "K56 ")
m("W17", KM, ("It is not a judgment of you.", "It is a judgment of you."), "K28 ")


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
    for t in COPY_TESTS:
        shutil.copy(SRC / t, d / t)
    return d


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    ids = sys.argv[1:]
    results = {}
    d = fresh("base")
    t = time.time()
    rc, fails, tail, npass, skipped = run(d)
    results["baseline"] = {"rc": rc, "pass": npass, "fails": fails, "skipped": skipped, "secs": round(time.time() - t)}
    print("BASELINE", results["baseline"], flush=True)
    shutil.rmtree(d, ignore_errors=True)
    OUT.write_text(json.dumps(results, indent=1))
    if rc != 0 or skipped:
        print("baseline is not green: no fault is run")
        return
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
        caught = [f for f in fails if f.startswith(x["expect"])]
        status = "CAUGHT" if caught else ("CRASH" if rc != 0 and not fails else "MISSED")
        results[x["id"]] = {"status": status, "expect": x["expect"], "rc": rc, "n_fail": len(fails), "caught_by": caught[:2], "other_fails": [f[:90] for f in fails if f not in caught][:3], "tail": tail[-200:] if status != "CAUGHT" else ""}
        print(x["id"], status, "|", x["expect"], "| fails:", len(fails), flush=True)
        shutil.rmtree(d, ignore_errors=True)
        OUT.write_text(json.dumps(results, indent=1))
    OUT.write_text(json.dumps(results, indent=1))
    n = sum(1 for x in M if (not ids or x["id"] in ids))
    c = sum(1 for x in M if (not ids or x["id"] in ids) and results.get(x["id"], {}).get("status") == "CAUGHT")
    print(f"CAUGHT {c} of {n}", flush=True)


main()
