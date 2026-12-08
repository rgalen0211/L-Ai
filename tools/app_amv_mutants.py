"""Planted faults for tests/test_app_amv.py (FACES 12-07, S1: Make an AMV, the third mode: the strip behind --amv, tools/maker_amv.py, the board tools/maker-amv, the stand-in engine, the bundle). One fault at a
time, on a fresh scratch copy of tools/ and the test, BASELINE FIRST on an unplanted copy. A fault is CAUGHT when a FAIL line of the test contains the text named for it; otherwise MISSED. A run that died
with no FAIL line is a CRASH and a fault whose target text is gone is BADPATTERN (stale: re-aim it); neither is a catch. Each run makes its own folder under RYAGRAM_MUT_WORK (a folder of your own inside
D:\\Ryagram-scratch\\<session>\\) and removes THAT folder (and only that one, made by this run) right after its result is recorded, so at most one copy exists at a time. py -I -B everywhere; the real dialog
is never shown (the test guards tkinter and subprocess). The test reads a read-only engine folder (AMV_TEST_ENGINE, default D:\\Ryagram-scratch\\CONNECT\\Ryagram-songreq-1206) and runs a stand-in AMV engine of its own (no real media).
Usage: py -I -B tools/app_amv_mutants.py [id ...]   (exit 0 only when the baseline is green and every fault is CAUGHT)"""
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
OUT = WORK / f"amv-mut-results-{STAMP}.json"
DM, MA, AJ, AM, AC, MB = "tools/desktop_maker.py", "tools/maker_amv.py", "tools/maker-amv/amv.js", "tools/maker-amv/amv-model.js", "tools/maker-amv/amv.css", "tools/make_app_bundle.py"
TEST = "tests/test_app_amv.py"
M = []


def m(mid, f, edits, expect):
    M.append(dict(id=mid, file=f, edits=edits if isinstance(edits, list) else [edits], expect=expect))


# the words
m("M01", MA, ('"need_song": "Choose your music first."', '"need_song": "Choose your music first\u2019."'), "every new sentence is plain ASCII")
m("M02", AM, ("const SHOW_NOTICE = false;", "const SHOW_NOTICE = true;"), "the personal-use notice is only a DRAFT")
# the tick comes first
m("M03", MA, ('    if not st["rights"]:\n        raise Problem(WORDS["need_rights"])', '    if False:\n        raise Problem(WORDS["need_rights"])'), "plan WITHOUT the tick")
m("M04", MA, ('    if set(body) - {"ok"} or not isinstance(body.get("ok"), bool):', '    if set(body) - {"ok"}:'), "the tick takes a plain true or false")
m("M05", MA, ('    st["rights"] = False                                     # a new choice needs a new tick', '    pass'), "choosing other music needs a new tick")
m("M06", AM, ("      look: idle && chosen && !!st.rights,", "      look: idle && chosen,"), "the tick can be ticked only once the music AND the folder are chosen")
# nothing raw, no path
m("M07", MA, ('    t = clean_text(ans.get("error")) if isinstance(ans, dict) else None\n    return t or fallback', '    return str(ans.get("error")) if isinstance(ans, dict) and ans.get("error") else fallback'), "the engine's answer for pathrefuse")
m("M08", MA, ('    if not t or len(t) > limit or _PATHY.search(t):', '    if not t or len(t) > limit:'), "a warning with a path in it is dropped")
m("M09", MA, ('    except ValueError:\n        return None\n    return ans if isinstance(ans, dict) else None', '    except ValueError:\n        return {"ok": False, "error": (out or "")[:200]}\n    return ans if isinstance(ans, dict) else None'), "the engine's answer for chatter")
m("M10", MA, ('"song": st["song"].name if st["song"] else None', '"song": str(st["song"]) if st["song"] else None'), "no path is in either answer")
m("M11", MA, ('    name = re.sub(r"[\\x00-\\x1f]", "", str(name).replace("\\\\", "/").rsplit("/", 1)[-1])[:80] if isinstance(name, str) else ""', '    name = name if isinstance(name, str) else ""'), "progress: a plain stage word")
m("M12", MA, ('"stage": STAGE_WORDS.get(str(raw.get("stage")), STAGE_DEFAULT)', '"stage": str(raw.get("stage"))'), "progress: a plain stage word")
m("M13", MA, ('        raise Problem(WORDS["network"])\n    mt = ans.get("metrics")', '        pass\n    mt = ans.get("metrics")'), "the engine's answer for net")
m("M14", MA, ('    return {"opened": True}', '    return {"opened": True, "folder": str(f)}'), "Open the folder shows the film")
m("M15", MA, ('            made = _dm.film_inside(out, _dm.STATE["out"])', '            made = out'), "an engine that says ok but made no film")
# only the plan that was shown
m("M16", MA, ('    if body["plan_id"] != shown["plan_id"]:', '    if False:'), "Make it with a plan id that was not shown")
m("M17", MA, ('    if set(body) - {"plan_id"} or not isinstance(body.get("plan_id"), str):', '    if not isinstance(body.get("plan_id"), str):'), "Make it with a plan id that was not shown")
m("M18", MA, ('req.update(plan_id=shown["plan_id"], out=str(out))', 'req.update(plan_id="plan00000000", out=str(out))'), "the engine got the plan id that was shown")
m("M19", MA, ('    if st["plan_sig"] != _signature():', '    if False:'), "the music changed after the plan was looked at")
m("M20", AJ, ("act(() => host.build(p.plan_id))", "act(() => host.build('plan00000000'))"), "Make it sends the plan id")
# the mode is hidden without --amv
m("M21", DM, ('    amv = bool(STATE.get("amv_on"))\n', '    amv = True\n'), "WITHOUT --amv (and without --song) the page has no strip")
m("M22", DM, ('CSP_SONG_MODE if (STATE.get("song_on") or STATE.get("amv_on")) else None)', 'CSP_SONG_MODE)'), "WITHOUT --amv: the page the server sends has no strip")
m("M23", DM, ('<section class="song-mode" id="mode-amv" aria-labelledby="h-amv" hidden>', '<section class="song-mode" id="mode-amv" aria-labelledby="h-amv">'), "the section starts hidden")
m("M24", DM, ("      amvMounted = true;\n", ""), "keeps the same board")
m("M25", DM, ("""'<button type="button" role="radio" id="mode-btn-amv" data-mode="amv" aria-checked="false" tabindex="-1" class="button secondary">' + MODE_AMV + ' <span class="beta-tag">'""", """'<button type="button" role="radio" id="mode-btn-amv" data-mode="amv" aria-checked="false" tabindex="-1" class="button secondary">' + MODE_AMV + ' <span class="beta-tag">Beta</span> <span class="beta-tag">'"""), "Beta sits on the AMV choice only")
m("M26", DM, ("""                    self._send(302, b"", "text/plain; charset=utf-8", extra=[("Location", "/" + ("?t=" + quote(t, safe="") if t else "") + AMV_MODE_HASH)])""", """                    self._send(302, b"", "text/plain; charset=utf-8", extra=[("Location", "/?" + u.query + AMV_MODE_HASH)])"""), "a redirect to the page, AMV mode")
m("M27", DM, ("""                if self._auth(query_ok=True):
                    t = (parse_qs(u.query).get("t") or [""])[0]
                    self._send(302, b"", "text/plain; charset=utf-8", extra=[("Location", "/" + ("?t=" + quote(t, safe="") if t else "") + AMV_MODE_HASH)])""", """                if True:
                    t = (parse_qs(u.query).get("t") or [""])[0]
                    self._send(302, b"", "text/plain; charset=utf-8", extra=[("Location", "/" + ("?t=" + quote(t, safe="") if t else "") + AMV_MODE_HASH)])"""), "/amv with no token, a wrong token")
m("M28", DM, ('        return bool(ma is not None and ma.S().get("busy"))', '        return False'), "the page's own one-at-a-time check sees the AMV run")
# the paths and the film
m("M29", MA, ('    ok = (_inside(req.get("song"), [st["song"]]) and', '    ok = (True and'), "the guard refuses song elsewhere")
m("M30", MA, ('(not out_ok or _inside(req.get("out"), [_dm.STATE["out"]]))', '(True)'), "the guard refuses film outside")
m("M31", MA, ('f.suffix.lower() == ".mp4" and f.resolve().is_relative_to(Path(_dm.STATE["out"]).resolve()):', 'f.suffix.lower() == ".mp4":'), "a film that is not inside the films folder is not served")
m("M32", MA, ('"plan_dir": str(st["work"] / "plan")', '"plan_dir": str(st["folder"])'), "its own files are inside the app's work folder")
m("M33", MA, ('out = out_dir / f"amv-{time.strftime', 'out = st["folder"] / f"amv-{time.strftime'), "the engine got the plan id that was shown and a film path inside the films folder")
# Stop
m("M34", MA, ('    ans = engine_call("cancel", flag)\n    if not (isinstance(ans, dict) and ans.get("ok") is True):', '    ans = {"ok": True}\n    if not (isinstance(ans, dict) and ans.get("ok") is True):'), "Stop reaches the engine as a flag file")
m("M35", AJ, ("act(() => host.cancel())", "act(() => host.status())"), "Stop is wired")
m("M36", AM, ("      stop: !!st.busy && !st.stopping,", "      stop: false,"), "while it builds: only Stop works")
m("M37", MA, ('            _drop_partial(out)\n            _done(state="cancelled", message=WORDS["stopped"])', '            _done(state="cancelled", message=WORDS["stopped"])'), "a stopped build leaves no film behind")
m("M38", MA, ('    if not st["busy"] or st["cancel_flag"] is None:\n        raise Problem(WORDS["nothing_running"])', '    if st["cancel_flag"] is None:\n        raise Problem(WORDS["nothing_running"])'), "Stop when nothing runs")
# the board
m("M39", AJ, ("(k === 'id' || k === 'for' || k === 'aria-describedby') ? PFX + String(v) : String(v)", "String(v)"), "the AMV board ran mounted under node")
m("M40", AJ, ("onclick: e => { if (e && e.isTrusted === false) return; act(() => host.plan()); }", "onclick: e => { act(() => host.plan()); }"), "a press that is not a person's")
m("M41", AJ, ("if (opts.root) { opts.root.classList.add('amv-mount'); skeleton(opts.root); }", "if (opts.root) { skeleton(opts.root); }"), "carries the amv-mount class")
m("M42", AJ, ("window.ryagramAmvMount = (root, hostIn, opts) => { if (!mounted) mounted = start(", "window.ryagramAmvMount = (root, hostIn, opts) => { mounted = start("), "a second mount call is the same mount")
m("M43", AM, ("    if (p.shortfall) out.push(p.shortfall);", "    if (false) out.push(p.shortfall);"), "the plan view: length, cuts, the shortfall line")
m("M44", AJ, ("h('p', { id: 'progress-line', class: 'note' }, M.progressLine(pr))", "h('p', { id: 'progress-line', class: 'note' }, JSON.stringify(pr))"), "while it builds: only Stop works")
# the style
m("M45", AC, (".amv-mount [hidden]{display:none!important}", "[hidden]{display:none!important}"), "every selector of amv.css starts with .amv-mount")
m("M46", AC, (".amv-mount{--a-ink:var(--ink,#14201d);", ".amv-mount{--a-ink:#14201d;"), "its own colours are variables of .amv-mount that read the page's")
# the bundle
m("M47", MB, ("    if not amv:\n        drop |= set(AMV_TOOLS)", "    if False:\n        drop |= set(AMV_TOOLS)"), "a build without --amv carries neither maker_amv.py")
m("M48", MB, ('("maker-amv", amv)) if on)', '("maker-amv", True)) if on)'), "a build without --amv carries neither maker_amv.py")
m("M49", "tools/maker_song.py", ('S()["busy"] or _dm._amv_running():', 'S()["busy"]:'), "the song maker refuses to start while an AMV run is busy")
m("M50", MA, ('or (ms is not None and ms.S().get("busy")):', ':'), "an AMV run refuses to start while the song maker is busy")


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
    return r.returncode, fails, (r.stdout + r.stderr)[-600:], sum(1 for ln in r.stdout.splitlines() if ln.startswith("  ok ")), "DID NOT RUN" in r.stdout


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
    results["baseline"] = {"rc": rc, "ok_lines": npass, "fails": fails, "did_not_run": skipped, "secs": round(time.time() - t)}
    print("BASELINE", results["baseline"], flush=True)
    OUT.write_text(json.dumps(results, indent=1))
    if rc != 0 or skipped:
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
