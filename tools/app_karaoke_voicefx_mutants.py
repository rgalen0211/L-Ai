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
    "V02 the switch is ON by default (module side)": (VF, '_FLAG = {"on": False}', '_FLAG = {"on": True}', "A1 the voice-effects switch is OFF by default"),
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
    "V13 the engine's own sentence is passed on": (VF, 'raise Refused(refusal_words(ans.get("error") if isinstance(ans, dict) else None))', 'raise Refused(str(ans.get("error")))', "D1 every engine refusal becomes one of the app's own sentences"),
    "V14 no steady voice is no longer told in words": (VF, '"no steady singing voice" in t', '"no steady singing voicex" in t', "D1 every engine refusal becomes one of the app's own sentences"),
    "V15 a fixed engine path is built in": (VF, '    return d or None', '    return d or "D:/Ryagram-scratch/FACES/voicefx-engine"', "E4 the module names no fixed drive"),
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
