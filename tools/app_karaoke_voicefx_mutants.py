"""Must-fail runner for tests/test_app_karaoke_voicefx.py (the Karaoke voice-effects hookup, Beta): each planted fault breaks ONE thing in a fresh scratch COPY and the test must FAIL on its own named line.
Baseline first; a pattern that is absent or occurs twice is BADPATTERN (exit 1); a crash is not a catch; the copy is removed after each result. The copy holds the tools folder's .py files, tools/maker-karaoke/ and the
test. Offline: no browser, no server, no dialog, no Postgres. Without RYAGRAM_VOICEFX_ENGINE the real-engine lines (H) are not run and the runner says so; give it a read-only engine copy to cover them. One runner at a time, alone:
  RYAGRAM_MUT_WORK=<a scratch folder on D: of its own> [RYAGRAM_VOICEFX_ENGINE=<read-only engine copy>] py -I -B tools/app_karaoke_voicefx_mutants.py"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = Path(os.environ.get("RYAGRAM_MUT_WORK", ""))
if not WORK.parts:
    print("NOT RUN: set RYAGRAM_MUT_WORK to a scratch folder on D:. Nothing was proved.")
    sys.exit(2)
MARK = ".app-karaoke-voicefx-mutants-work"   # written on the first run; a folder that has other content and no mark is never emptied
WORK = WORK.resolve()
if WORK == ROOT or WORK in ROOT.parents or ROOT in WORK.parents:
    print("NOT RUN: RYAGRAM_MUT_WORK must be its own scratch folder, not the repo, a parent of it, or inside it. Nothing was proved.")
    sys.exit(2)
if WORK.exists() and any(WORK.iterdir()) and not (WORK / MARK).exists():
    print("NOT RUN: RYAGRAM_MUT_WORK exists, is not empty and has no mark from this runner; point it at a new or empty folder. Nothing was proved.")
    sys.exit(2)
ENGINE = os.environ.get("RYAGRAM_VOICEFX_ENGINE", "")
KM, VF, KJ, FJ, KC, DM = "tools/maker_karaoke.py", "tools/maker_karaoke_voicefx.py", "tools/maker-karaoke/karaoke.js", "tools/maker-karaoke/voicefx.js", "tools/maker-karaoke/karaoke.css", "tools/desktop_maker.py"
FAULTS = {
    "V01 the switch is ON by default (Karaoke side)": (KM, '_FX_SWITCH = {"on": False}', '_FX_SWITCH = {"on": True}', "A1 the voice-effects switch is OFF by default"),
    "V03 the voice-effects switch works without Karaoke": (KM, '        return False\n    return on()\n', '        return False\n    return True\n', "A4 the voice-effects switch alone does nothing"),
    "V04 the view always carries the voice-effects part": (KM, '        if _fx_on():\n            v["voicefx"]', '        if True:\n            v["voicefx"]', "A2 with the switch off the Karaoke view has no voice-effects part"),
    "V05 the script is served with the switch off": (KM, 'if not _fx_on() or not host_ok():', 'if not host_ok():', "A3 with the switch off the control's script and its route are 404"),
    "V06 the script ignores the host check": (KM, 'if not _fx_on() or not host_ok():', 'if not _fx_on():', "A7 the control's script is refused for a wrong host"),
    "V07 the maker flag is gone": (DM, '"--karaoke-voicefx", action', '"--karaoke-voicefxx", action', "A8 the maker has the flag --karaoke-voicefx"),
    "V08 a taken name is reused (an overwrite)": (VF, '        if not cand.exists():', '        if True:', "C4 a second copy with the same effect gets a (2) name"),
    "V09 the answer shows the whole path": (VF, 'words = [w_done(out.name)]', 'words = [w_done(str(out))]', "C1 echo: the engine is called once"),
    "V10 a non-wav recording goes to the engine": (VF, 'if not str(take_path).lower().endswith(".wav"):', 'if False:', "C8 a recording that is not a wav, or is gone"),
    "V11 a key is accepted with an effect that has none": (VF, 'if key is not None or scale is not None:\n            raise Refused(W_BAD)', 'if False:\n            raise Refused(W_BAD)', "C7 an unknown key, scale or effect"),
    "V12 the time limit is not sent": (VF, 'max_seconds=MAX_SECONDS, **params', '**params', "C2 the engine got the recording"),
    "V13 the engine's own sentence is passed on": (VF, 'raise Refused(refusal_words(ans.get("error") if isinstance(ans, dict) else None, (take_path, str(tmp), str(out), Path(take_path).name, tmp.name, out.name)))', 'raise Refused(str(ans.get("error")))', "D1 every engine refusal becomes one of the app's own sentences"),
    "V14 no steady voice is no longer told in words": (VF, '"no steady singing voice" in t', '"no steady singing voicex" in t', "D1 every engine refusal becomes one of the app's own sentences"),
    "V15 a fixed engine path is built in": (VF, '    return d or None', '    return d or "D:/voicefx-engine"', "E4 the module names no fixed drive"),
    "V16 a second press runs while one is running": (VF, 'if self._busy:\n                raise Refused(W_BUSY)', 'if False:\n                raise Refused(W_BUSY)', "F4 a second press while one effect is being made"),
    "V17 the busy flag is never cleared": (VF, 'finally:\n            with self._lock:\n                self._busy = False', 'finally:\n            pass', "F4 a second press while one effect is being made"),
    "V18 Tune it maps to the wrong engine effect": (VF, '"tune": ("pitch_correct", ', '"tune": ("pitch_shift", ', "C5 every effect id maps to the engine's effect"),
    "V19 the control's script loads without a voice-effects view": (KJ, "if (v.voicefx && !$('kar-fx-js'))", "if (!$('kar-fx-js'))", "G1 the Karaoke script loads the control's script only when"),
    "V20 the control builds itself with no voice-effects view": (FJ, "if (!v.voicefx || $('kar-fx')) return;", "if ($('kar-fx')) return;", "G3 the control builds itself only when the view holds"),
    "V21 the control puts words in with innerHTML": (FJ, "out.replaceChildren(...r.words.map(w => el('p', {}, w)));", "out.innerHTML = r.words.join('');", "G2 the control acts only on a press a person made"),
    "V22 the control acts on a script-made click": (FJ, "if (!ev.isTrusted) return;", "", "G2 the control acts only on a press a person made"),
    "V23 a raw colour in the control's styles": (KC, "color: inherit; font: inherit;", "color: #ffffff; font: inherit;", "G4 the control's styles use only the house tokens"),
    "V24 the choice box shrinks under 44 px": (KC, "min-height: 44px; padding: 0 var(--s3", "min-height: 30px; padding: 0 var(--s3", "G5 the control's choice box is at least 44 px tall"),
    "V25 a non-ASCII character in a sentence": (VF, 'W_BETA = "Beta: this', 'W_BETA = "Beta \u2014 this', "G6 the new module, script, styles and this test are ASCII only"),
    "V26 an exclamation mark in a sentence": (VF, 'W_BUSY = "An effect is already being made. Wait for it to finish."', 'W_BUSY = "An effect is already being made. Wait for it to finish!"', "B2 every fixed sentence is plain ASCII"),
    "V27 the engine is called a second place": (VF, 'out = free_name(take_path, tag)', 'out = free_name(take_path, tag)\n    if take_path is None:\n        mod.apply(str(take_path), str(out), eng)', "G7 the module imports no network library"),
    "V28 the service takes a request without my_voice": (VF, '        if body.get("my_voice") is not True:\n            raise Refused(W_NEED_VOICE)', '        if False:\n            raise Refused(W_NEED_VOICE)', "I2 the service refuses a request without my_voice true"),
    "V29 run_effect works without my_voice": (VF, '    if my_voice is not True:\n        raise Refused(W_NEED_VOICE)', '    if False:\n        raise Refused(W_NEED_VOICE)', "I1 run_effect without my_voice true"),
    "V30 a file name is read as refusal words": (VF, 't = without_names(engine_text, names).lower()', 't = str(engine_text or "").lower()', "J2 the engine's text with the full temporary path"),
    "V31 without_names takes nothing out": (VF, 't = t.replace(v, " ").replace(v.lower(), " ")', 'pass', "J3 without_names removes a path"),
    "V32 an older engine is said to be not installed": (VF, '        raise Refused(W_OLD)\n', '        raise Refused(W_NOT_HERE)\n', "K1 an engine that is there but has no apply"),
    "V33 the engine signature is not checked": (VF, '    return all(n in ps for n in ENGINE_ARGS) and any(p.kind is inspect.Parameter.VAR_KEYWORD for p in ps.values())', '    return True', "K1 an engine that is there but has no apply"),
    "V34 the engine writes straight to the real name": (VF, 'ans = mod.apply(str(take_path), str(tmp),', 'ans = mod.apply(str(take_path), str(out),', "C2 the engine got the recording"),
    "V35 the temporary file stays when the move fails": (VF, '    except OSError:\n        drop(tmp)\n        raise Refused(W_NO_SAVE) from None', '    except OSError:\n        raise Refused(W_NO_SAVE) from None', "L2 if the real name got taken"),
    "V36 the move overwrites a taken name": (VF, '        if out.exists():\n            raise OSError("name taken")\n        os.rename(tmp, out)', '        os.replace(tmp, out)', "L2 if the real name got taken"),
    "V37 a silent take goes to the engine": (VF, 'if peak is not None and peak < SILENT_PEAK:', 'if False:', "L4 a silent take is refused"),
    "V38 a silent result is kept": (VF, 'if made is not None and made < SILENT_PEAK:', 'if False:', "L5 a result that came out silent"),
    "V39 a half file stays after an engine crash": (VF, '    except Exception:  # noqa: BLE001\n        drop(tmp)\n        raise Refused(W_FAILED) from None', '    except Exception:  # noqa: BLE001\n        raise Refused(W_FAILED) from None', "L3 an engine that stops part way"),
    "V40 the view has no label for the tick": (VF, ' "my_voice_label": W_MY_VOICE,', '', "I4 the view carries the label for the tick"),
    "V41 the page never sends my_voice": (FJ, "    body.my_voice = $('kar-fx-myvoice').checked === true;\n", "", "G8 the page has the tick"),
    "V42 the tick stays across takes": (FJ, "c.checked = false;", "c.checked = c.checked;", "G8 the page has the tick"),
    "V43 the Karaoke script does not tell the control a take was chosen": (KJ, "    if (which === 'take') document.dispatchEvent(new Event('kar-take-chosen'));", "", "G8 the page has the tick"),
    "V44 the tick starts ticked": (FJ, "{ type: 'checkbox', id: 'kar-fx-myvoice' }", "{ type: 'checkbox', id: 'kar-fx-myvoice', checked: '' }", "G8 the page has the tick"),
}


def fresh():
    shutil.rmtree(WORK, ignore_errors=True)
    (WORK / "tests").mkdir(parents=True)
    (WORK / MARK).write_text("mark", encoding="ascii")
    (WORK / "tools" / "maker-karaoke").mkdir(parents=True)
    for f in (ROOT / "tools").glob("*.py"):
        shutil.copy(f, WORK / "tools" / f.name)
    for f in (ROOT / "tools" / "maker-karaoke").iterdir():
        if f.is_file():
            shutil.copy(f, WORK / "tools" / "maker-karaoke" / f.name)
    shutil.copy(ROOT / "tests" / "test_app_karaoke_voicefx.py", WORK / "tests" / "test_app_karaoke_voicefx.py")


def run():
    env = dict(os.environ, RYAGRAM_NO_DIALOGS="1", PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, "-I", "-B", str(WORK / "tests" / "test_app_karaoke_voicefx.py")], capture_output=True, text=True, timeout=300, env=env)
    return r.returncode, r.stdout + r.stderr


def done(code):
    shutil.rmtree(WORK, ignore_errors=True)
    sys.exit(code)


fresh()
rc, out = run()
if rc != 0:
    print("BASELINE FAILS (nothing proved):\n" + out[-800:])
    done(2)
print("baseline passes" + ("" if ENGINE else " (real-engine lines H1-H6 NOT RUN: RYAGRAM_VOICEFX_ENGINE is not set)"))
caught = missed = 0
bad = []
for name, (rel, old, new, line) in FAULTS.items():
    fresh()
    p = WORK / rel
    s = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in s
    o, n = (old.replace("\n", "\r\n"), new.replace("\n", "\r\n")) if crlf else (old, new)
    if s.count(o) != 1:
        print(f"BADPATTERN  {name} ({s.count(o)} matches)")
        bad.append(name)
        continue
    p.write_bytes(s.replace(o, n, 1).encode("utf-8"))
    rc, out = run()
    if rc == 1 and ("  FAIL " + line) in out:
        print("CAUGHT     ", name)
        caught += 1
    else:
        print("MISSED     ", name, "(rc", rc, ")")
        missed += 1
shutil.rmtree(WORK, ignore_errors=True)
print(f"{caught} caught, {missed} missed, {len(bad)} badpattern")
sys.exit(1 if (missed or bad) else 0)
