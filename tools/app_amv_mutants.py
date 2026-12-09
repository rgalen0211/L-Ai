"""Planted faults for tests/test_app_amv.py (FACES 12-07, S1: Make an AMV, the third mode: the strip behind --amv, tools/maker_amv.py, the board tools/maker-amv, the stand-in engine, the bundle). One fault at a
time, on a fresh scratch copy of tools/ and the test, BASELINE FIRST on an unplanted copy. A fault is CAUGHT when a FAIL line of the test contains the text named for it; otherwise MISSED. A run that died
with no FAIL line is a CRASH and a fault whose target text is gone is BADPATTERN (stale: re-aim it); neither is a catch. Each run makes its own folder under RYAGRAM_MUT_WORK (a folder of your own inside
D:\\Ryagram-scratch\\<session>\\) and removes THAT folder (and only that one, made by this run) right after its result is recorded, so at most one copy exists at a time. py -I -B everywhere; the real dialog
is never shown (the test guards tkinter and subprocess). The test reads a read-only engine folder (AMV_TEST_ENGINE, no default: set it to a read-only copy of the engine, e.g. the CONNECT one) and runs a stand-in AMV engine of its own (no real media).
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
MARK = ".app-amv-mutants-work"                  # written on the first run: a folder with other content and no mark is never used
if WORK == SRC or WORK in SRC.parents or SRC in WORK.parents:
    sys.exit("RYAGRAM_MUT_WORK must be its own scratch folder, not the repo, a parent of it, or inside it. Nothing was run.")
if WORK.exists() and any(WORK.iterdir()) and not (WORK / MARK).exists():
    sys.exit("RYAGRAM_MUT_WORK exists, is not empty and has no mark from this runner: point it at a new or empty folder. Nothing was run.")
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
m("M07", MA, ('    t = clean_text(ans.get("error"), REFUSAL_LIMIT) if isinstance(ans, dict) else None\n    t = t or _without_advice(', '    t = str(ans.get("error")) if isinstance(ans, dict) and ans.get("error") else None\n    t = t or _without_advice('), "the engine's answer for pathrefuse")
m("M08", MA, ('    if not t or len(t) > limit or _PATHY.search(t):', '    if not t or len(t) > limit:'), "a warning with a path in it is dropped")
m("M09", MA, ('    except ValueError:\n        _ended(kind, ("text", proc.returncode), _err)\n        return None\n', '    except ValueError:\n        return {"ok": False, "error": (out or "")[:200]}\n'), "the engine's answer for chatter")
m("M10", MA, ('"song": st["song"].name if st["song"] else None', '"song": str(st["song"]) if st["song"] else None'), "no path is in either answer")
m("M11", MA, ('    name = re.sub(r"[\\x00-\\x1f]", "", str(name).replace("\\\\", "/").rsplit("/", 1)[-1])[:80] if isinstance(name, str) else ""', '    name = name if isinstance(name, str) else ""'), "with the bare file name")
m("M12", MA, ('"working": STAGE_DEFAULT}[phase]', '"working": str(raw.get("stage"))}[phase]'), "a stage we do not know is just Working on it")
m("M13", MA, ('        raise Problem(WORDS["network"])\n    mt = ans.get("metrics")', '        pass\n    mt = ans.get("metrics")'), "the engine's answer for net")
m("M14", MA, ('    return {"opened": True}', '    return {"opened": True, "folder": str(f)}'), "Open the folder shows the film")
m("M15", MA, ('            made = _dm.film_inside(Path(_dm.STATE["out"]) / out.name, _dm.STATE["out"])', '            made = out'), "an engine that says ok but made no film")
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
m("M27", DM, ("""                if self._auth(query_ok=True):\n                    t = (parse_qs(u.query).get("t") or [""])[0]\n                    self._send(302, b"", "text/plain; charset=utf-8", extra=[("Location", "/" + ("?t=" + quote(t, safe="") if t else "") + AMV_MODE_HASH)])""", """                if True:\n                    t = (parse_qs(u.query).get("t") or [""])[0]\n                    self._send(302, b"", "text/plain; charset=utf-8", extra=[("Location", "/" + ("?t=" + quote(t, safe="") if t else "") + AMV_MODE_HASH)])"""), "/amv with no token, a wrong token")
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
m("M36", AM, ("      stop: !!st.busy && !st.stopping && !(st.state === 'building' && !!st.progress && st.progress.phase === 'making'),", "      stop: false,"), "while it builds: only Stop works")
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

# the CC2 points: the engine's REAL answer shapes (ENGINE 8626f905), the progress file, the stop as an answer, the engine timeout
m("M51", MA, ('            "shortfall": sf, "short": ans.get("short") is True,', '            "shortfall": sf, "short": ans.get("short") is True, "summary": str(ans.get("summary"))[:400],'), "CC2 1  the engine's five-line summary")
m("M52", AM, ("    return out;                                                         // the engine's own summary", "    if (p.summary) out.push(p.summary);\n    return out;                                                         // the engine's own summary"), "CC2 1  the engine's own summary")
m("M53", MA, ('"effects": _effects(ans.get("effects"))', '"effects": _strings(ans.get("effects"))'), "CC2 2  the effects dict of counts")
m("M54", MA, ("        n = _count(fx.get(key))\n        if n:", "        n = _count(fx.get(key))\n        if n is not None:"), "CC2 2  the effects dict of counts")
m("M55", MA, ('        if fx.get(key) is True or _count(fx.get(key)):', '        if _count(fx.get(key)):'), "CC2 2  the effects dict of counts")
m("M56", MA, ('"beats_per_cut": _beats(ans.get("beats_per_cut"))', '"beats_per_cut": None'), "CC2 3  beats per cut")
m("M57", AM, ("'Cuts last ' + b.min + ' to ' + b.max + ' beats.'", "'Cuts last ' + b.max + ' to ' + b.min + ' beats.'"), "CC2 1  the plan summary is built on the page")
m("M58", MA, ('"parts": _parts(ans.get("parts"))', '"parts": {"loud": 0, "calm": 0, "labels": []}'), "CC2 3  parts with a label that is None")
m("M59", MA, ('        t = clean_text(x.get("label"), 40)', '        t = str(x.get("label"))'), "CC2 3  parts with a label that is None")
m("M60", MA, ("    clip = min(k + 1, n) if", "    clip = k if"), "CC2 4  clip 1 (from 0) of 3")
m("M61", MA, ('        return {"phase": "start", "stage": STAGE_START, "clip": None, "of": None, "name": ""}', '        return None'), "CC2 4  before the first clip")
m("M62", MA, ('    if phase == "reading" and st["state"] == "building" and age is not None and age >= LAST_CLIP_GUESS_S and last:', '    if False:'), "F1  after the guess (30 minutes")
m("M63", MA, ('    if phase == "reading" and st["state"] == "building" and age is not None and age >= LAST_CLIP_GUESS_S and last:', '    if phase == "reading" and age is not None and age >= LAST_CLIP_GUESS_S and last:'), "CC2 4  a plan has no film to make")
m("M64", AM, ("    if (pr.phase === 'reading' && isNum(pr.clip)", "    if (isNum(pr.clip)"), "F1/F3  the long quiet after the last clip")
m("M65", AJ, ("    if (st.state === 'building' || st.state === 'planning') {", "    if (st.state === 'building') {"), "CC2 4  a plan that is being read")
m("M66", AJ, ("else if (st.state === 'cancelled') stopped(st.message);", "else if (st.state === 'cancelled') err(st.message);"), "CC2 5  the state cancelled is drawn as Stopped")
m("M67", MA, ('        if ans.get("cancelled") is True:                     # a stop ends', '        if "stop" in str(ans.get("error")).lower():          # a stop ends'), "CC2 5  a plan that ends as an answer with cancelled true")
m("M68", MA, ('        if ans.get("cancelled") is True:\n            _drop_partial(out)', '        if ans.get("cancelled") is True or (st["stop_asked"] and ans.get("ok") is not True):\n            _drop_partial(out)'), "CC2 5  Stop was pressed but the engine answered a refusal")
m("M69", MA, ('            Path(flag).unlink(missing_ok=True)', '            pass'), "CC2 5  the stop flag is deleted")
m("M70", MA, ("        _dm._plat().kill_tree(proc)", "        proc.kill()"), "the engine timeout ends the engine and what it started")
m("M71", MA, ('            if name is not None and name != out.name:', '            if False:'), "an engine that names another film")
m("M72", MA, ('"warnings": [w for w in _strings(ans.get("warnings")) if w != sf]', '"warnings": _strings(ans.get("warnings"))'), "the shortfall is not said twice")
m("M73", MA, ('_ID = re.compile(r"[0-9A-Za-z_-]{6,80}")', '_ID = re.compile(r"[0-9A-Za-z_-]{6,40}")'), "the engine's shape (a long plan id")
m("M74", AM, ("    return { max: pr.of, value: Math.max(0, Math.min(pr.of - 1, pr.clip - 1)) };", "    return { max: pr.of, value: Math.max(0, Math.min(pr.of, pr.clip)) };"), "F1/F4  at the LAST clip")
m("M75", MA, ('        loud += x.get("kind") == "loud"\n', '        loud += x.get("kind") == "calm"\n'), "CC2 3  parts with a label that is None")

# the REAL run of 12-08 (recorded answers, tests/fixtures/amv_real)
m("M76", MA, ('and age >= LAST_CLIP_GUESS_S and last:', 'and age >= LAST_CLIP_GUESS_S:'), "F1  a long quiet at clip 2 of 3 (not the last)")
m("M77", MA, ('_ID = re.compile(r"[0-9A-Za-z_-]{6,80}")', '_ID = re.compile(r"[0-9A-Za-z_-]{20,80}")'), "REAL  the engine's own plan answer")
m("M78", MA, ('|--[a-z]|\\bryagram[._]', '|\\bryagram[._]'), "REAL  a real sentence that names a program switch")
m("M79", AM, ("if (pt && (pt.loud || pt.calm)) out.push", "if (pt) out.push"), "draws no 'Parts: 0 loud, 0 calm' line")

# the five AMV page fixes of 12-09 (F1 and F4 honest stage words, F2 the refusal, F3 Stop, F5 the folder words)
FPK = "tools/ryagram_folder_pick.py"
m("M80", MA, ('STAGE_UNSURE = "Working on it, still reading or making. This can take a while."', 'STAGE_UNSURE = "Making your film"'), "F1  the unsure words are Working on it")
m("M81", MA, ("LAST_CLIP_GUESS_S = 1800.0 ", "LAST_CLIP_GUESS_S = 4.0 "), "F1  the last clip announced a minute ago")
m("M82", MA, ('    if stage_raw == "making" and st["state"] == "building":', '    if False:'), "F1  the engine's own making stage ({stage making, done 1")
m("M83", MA, ('    if stage_raw == "making" and st["state"] == "building":', '    if stage_raw == "making":'), "F1  a making stage during a Look is not trusted")
m("M84", AM, ("    return st.progress && st.progress.phase === 'making' ? WORDS.making : WORDS.working;", "    return WORDS.making;"), "F1/F4  the card is headed Working on your film")
m("M85", AM, ("    if (pr.phase !== 'reading' || !isNum(pr.clip)) return null;", "    if (!isNum(pr.clip)) return null;"), "F4  a stage the page does not know says Working on it")
m("M86", AM, ("isNum(pr.done) ? { max: pr.of, value: Math.max(0, Math.min(pr.of, pr.done)) } : null;", "{ max: pr.of, value: isNum(pr.done) ? pr.done : pr.of };"), "F1  a making stage with no count")
m("M87", MA, ("REFUSAL_LIMIT = 600 ", "REFUSAL_LIMIT = 300 "), "F2  a refusal keeps its reason up to 600")
m("M88", MA, ('    t = clean_text(ans.get("error"), REFUSAL_LIMIT) if isinstance(ans, dict) else None\n    t = t or _without_advice(', '    t = clean_text(ans.get("error")) if isinstance(ans, dict) else None\n    t = t or _without_advice('), "the engine's answer for bigrefuse")
m("M89", MA, ("    return _own_words(t)\n", "    return t\n"), "F2  the words show folder are said as your folder")
m("M90", MA, ('lambda m: "Your folder" if m.group(0)[0] == "T" else "your folder"', 'lambda m: "your folder"'), "REAL  the engine's own plain sentences")
m("M91", MA, ("REFUSAL_LIMIT = 600 ", "REFUSAL_LIMIT = 6000 "), "F2  a refusal keeps its reason up to 600")
m("M92", MA, ('        if phase == "making":\n            raise Problem(WORDS["cannot_stop"])', '        if False:\n            raise Problem(WORDS["cannot_stop"])'), "F3  Stop in the making stage")
m("M94", MA, ('        if st["stop_asked"]:                                 # a Stop was pressed and the film was finished anyway', '        if False:                                            # a Stop was pressed and the film was finished anyway'), "F3  Stop pressed but the film was finished anyway")
m("M95", AM, ("      stop: !!st.busy && !st.stopping && !(st.state === 'building' && !!st.progress && st.progress.phase === 'making'),", "      stop: !!st.busy && !st.stopping,"), "F1/F3  only the engine's making stage")
m("M96", AJ, ("sn ? h('p', { id: 'stop-note', class: 'note' }, sn) : null", "null"), "F1/F3  only the engine's making stage")
m("M97", MA, ('        st["stop_asked"] = False                             # the flag was not set: nothing was asked\n', ''), "F3  a Stop the engine could not take")
m("M98", MA, ('    except FP.NothingChosen:\n        raise Problem(WORDS["no_folder"]) from None', '    except FP.NothingChosen as e:\n        raise Problem(str(e)) from None'), "F5  the folder dialog gave nothing usable")
m("M99", FPK, ('again, or pick it from the folder above."', 'again."'), "F5  the compilation page's sentence")
m("M100", MA, ('"no_folder": "No folder was chosen. Press Choose the folder of your videos and select the folder again.",', '"no_folder": "No folder was chosen. Press Choose the folder of your videos and select the folder again, or pick it from the folder above.",'), "F5  the folder dialog gave nothing usable")

# the tempo box (RC3, 12-09): the engine's beat refusal in the page's words, the tempo typed, kept for the Look and the Make
m("M201", MA, ('    return BeatProblem(WORDS["beat_refused"] + " " + (WORDS["tempo_again"] if tempo_given else WORDS["tempo_ask"]), hint)', '    return BeatProblem(t, hint)'), "T1  the beat refusal is shown")
m("M202", MA, ('    return float(v) if TEMPO_MIN <= v <= TEMPO_MAX else None', '    return float(v) if v > 0 else None'), "T9  a tempo is a real number")
m("M204", MA, ('s.st_mtime_ns, st["bpm"])', 's.st_mtime_ns)'), "T5  a Make with another tempo")
m("M205", MA, ('        req["bpm"] = st["bpm"]  ', '        pass  '), "T4  the next Look sends the tempo")
m("M206", MA, ('    if not ok or ("bpm" in req and valid_tempo(req["bpm"]) is None):', '    if not ok:'), "D  the guard refuses bpm as text")
m("M207", MA, ('    S()["bpm"], S()["tempo_box"], S()["tempo_hint"] = None, False, None ', '    pass '), "T7  choosing a new song clears the tempo")
m("M208", MA, ('    if new != st["bpm"]:\n        st["bpm"] = new\n', '    if new != st["bpm"]:\n        st["bpm"] = new\n        return status()\n'), "T6  a changed tempo drops the plan")
m("M209", MA, ('valid_tempo(float(hint.group(1))) if hint else None', 'float(hint.group(1)) if hint else None'), "T8  a beat refusal with a tempo of 300")
m("M210", MA, ('tempo_box=True, tempo_hint=e.hint)', 'tempo_box=False, tempo_hint=None)'), "T1  the beat refusal is shown")
m("M211", MA, ('    if not t.startswith(BEAT_START):', '    if True:'), "T8  the exact sentence")
m("M212", AJ, ("onchange: e => { if (e && e.isTrusted === false) return; const r = M.parseTempo", "onchange: e => { const r = M.parseTempo"), "T10  the tempo box is hidden")
m("M213", AJ, ("inp.value = typeof t.bpm === 'number' ? String(t.bpm) : '';", "inp.value = typeof t.bpm === 'number' ? String(t.bpm) : (t.hint ? String(t.hint) : '');"), "T10  a good tempo is sent")
m("M214", AM, ("    if (!/^\\d{1,3}(\\.\\d{1,2})?$/.test(t)) return { ok: false, value: null };\n", ""), "T11  the tempo box takes")
m("M215", AM, ("return n >= 40 && n <= 250 ? { ok: true, value: n }", "return n >= 1 ? { ok: true, value: n }"), "T11  the tempo box takes")
m("M216", AM, ("typeof n === 'number' && n >= 40 && n <= 250 ?", "typeof n === 'number' && n > 0 ?"), "T11  the engine's guess")
m("M217", AM, ("    if (typeof p.tempo_given === 'number') out.push", "    if (false) out.push"), "T11  the plan says the tempo")

m("M93", MA, ('        if phase == "making":\n            raise Problem(WORDS["cannot_stop"])\n', '        if phase in ("making", "unsure"):\n            raise Problem(WORDS["cannot_stop"])\n'), "F3  Stop while the page is not sure it still works")
m("M218", MA, ('    while kept and re.search(r"--[a-z]", kept[-1]):', '    while False:'), "T8  another engine sentence loses only")
m("M219", AM, ("!(st.state === 'building' && !!st.progress && st.progress.phase === 'making'),", "!stopNote(st),"), "F1/F3  the long quiet")
m("M220", MA, ('(WORDS["tempo_again"] if tempo_given else WORDS["tempo_ask"])', 'WORDS["tempo_ask"]'), "T8  a Look with a tempo that still fails")
m("M221", MA, ('beat_problem(ans.get("error"), S()["bpm"] is not None)', 'beat_problem(ans.get("error"))'), "T7  a Look with a tempo typed that still fails")
m("M222", MA, ('    return float(v) if TEMPO_MIN <= v <= TEMPO_MAX else None', '    return float(v) if TEMPO_MIN < v < TEMPO_MAX else None'), "T9  a tempo is a real number")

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
    shutil.copytree(SRC / "tests" / "fixtures" / "amv_real", d / "tests" / "fixtures" / "amv_real")      # the recorded real answers of part I
    return d


def drop(d: Path):
    if d.parent == WORK and d.name.endswith("-" + STAMP):          # only a folder this run made, straight under the scratch work folder
        shutil.rmtree(d, ignore_errors=True)


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / MARK).write_text("mark", encoding="ascii")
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
