"""MUST-FAIL runner for the clip padding sliders (tests/test_app_padding.py, CONNECT 12-03, Ryan's walk 4 finding 3). It plants ONE fault at a time in a SCRATCH COPY of tools/ and the two tests it
needs (the real files are never touched), runs tests/test_app_padding.py FROM THAT COPY, and requires a FAIL line (rc 1, never a crash). A baseline run on an unbroken copy must pass first, and each
fault's text must occur EXACTLY once. Nothing is deleted: every copy and log stays in the scratch folder.

    py -I -B tests/app_padding_mutants.py <a NEW scratch folder on D:>       rc 0 = every fault caught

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

PAD, REQ, CAL, DM, MAB = "tools/ryagram_padding.py", "tools/ryagram_requests.py", "tools/ryagram_calibrate.py", "tools/desktop_maker.py", "tools/make_app_bundle.py"
M = [
    (PAD, "the start ignores the padding the draft already carries", "    na = a + (baked_lead_s - lead_s) ", "    na = a - lead_s "),
    (PAD, "the end moves the wrong way", "    nb = b + (trail_s - baked_trail_s)", "    nb = b + (baked_trail_s - trail_s)"),
    (PAD, "the start may cut into the matched words", "        na = min(na, sp[0]) ", "        na = na "),
    (PAD, "the end may cut into the matched words", "        nb = max(nb, sp[1])", "        nb = nb"),
    (PAD, "the start may go below 0", "    na = max(0.0, na)\n", "    na = na\n"),
    (PAD, "the end may pass the end of the file", "    if file_s is not None and nb > file_s and file_s - na >= MIN_CLIP_S:", "    if False:"),
    (PAD, "a bool counts as a number", "    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None", "    return float(v) if isinstance(v, (int, float)) and math.isfinite(v) else None"),
    (PAD, "a value above 3 is accepted", " or n > MAX_S + 1e-9:", " or False:"),
    (PAD, "apply changes the draft's own edit list in place", "    out = copy.deepcopy(edit)\n    bl, bt = baked(out)", "    out = edit\n    bl, bt = baked(out)"),
    (PAD, "a card or a picture is moved like a video clip", 'not isinstance(c.get("slide"), dict) and not str(c.get("id", "")).startswith("card-") and ', ""),
    (PAD, "a file's length is asked even when the end does not get longer", '    if probe is not None and float(c["out_s"]) + (trail_s - bt) > float(c["out_s"]):', "    if probe is not None:"),
    (PAD, "a probe that fails refuses the build", "                except Exception:  # noqa: BLE001 -- a probe that fails", "                except KeyboardInterrupt:  # noqa: BLE001 -- a probe that fails"),
    (PAD, "effects.padding is not updated", '    eff["padding"] = {', '    eff["padding_unused"] = {'),
    (REQ, "Build ignores the person's padding", '            if j.get("pad"):  ', "            if False:  "),
    (REQ, "a bad number is kept as the choice", "                a, b = _pad.choice(lead, trail)\n", "                a, b = lead, trail\n"),
    (REQ, "a choice before Plan is accepted", '            if edit is None:\n                raise RunRefused("Press Plan first for this request, and wait for it to say it is ready.")\n            try:\n                a, b', '            if False:\n                raise RunRefused("Press Plan first for this request, and wait for it to say it is ready.")\n            try:\n                a, b'),
    (REQ, "today's padding is stored as a choice", '            self.job["pad"] = None if _pad.is_default(a, b, edit) else (a, b)', '            self.job["pad"] = (a, b)'),
    (REQ, "after Build started the card's clip forgets the choice", 'edit = self._drafted_edit(project_id, ("drafted", "building", "built"))', "edit = self._drafted_edit(project_id)"),
    (CAL, "the card's clip ignores the chosen padding", '                if pad is not None and "draft_in" in it and srcf is not None:', "                if False:"),
    (CAL, "the answer's listening time ignores the played window", '            win = it.get("win") or [', "            win = ["),
    (CAL, "a new window does not start the listening time again", '            if it.get("win") and it["win"] != prev_win:', "            if False:"),
    (CAL, "the file for another window is the one already cut", '                    tag = "|win%.3f-%.3f" % (it["win"][0], it["win"][1])', '                    tag = "|win"'),
    (DM, "the door takes any body", '    if set(body) != {"project_id", "lead", "trail"}:', "    if False:"),
    (DM, "the clip is served without the padding", '_calib_call(_calib().clip, pid, src["sha"], item, src["have"], _runner().pad_choice(pid))', '_calib_call(_calib().clip, pid, src["sha"], item, src["have"])'),
    (DM, "the view never carries the sliders", "    if pv:\n        v[\"pad\"]", "    if False:\n        v[\"pad\"]"),
    (DM, "a synthetic change moves the sliders", "onchange: ev => { if (!ev.isTrusted) return; setPad(key, ev.currentTarget.value); }", "onchange: ev => { setPad(key, ev.currentTarget.value); }"),
    (DM, "the page does not play the clip again after a move", "      if (cur) { setClip(cur); started = true;", "      if (false) { setClip(cur); started = true;"),
    (DM, "the clip needs no new listening after a move", "      heard.delete(playingId);\n      paint(r);\n      const cur", "      paint(r);\n      const cur"),
    (DM, "the door is not in the closed list of endpoints", '"calibrate-optin", "calibrate-pad", "calibrate-send",', '"calibrate-optin", "calibrate-send",'),
    (MAB, "the new tool does not travel in the app", 'RUNTIME_TOOLS = RUNTIME_TOOLS + ("ryagram_padding.py",)', "RUNTIME_TOOLS = RUNTIME_TOOLS + ()"),
]


def make_copy(name):
    d = BASE / name
    (d / "tools").mkdir(parents=True)
    (d / "tests").mkdir()
    for p in (ROOT / "tools").glob("*.py"):
        shutil.copy2(p, d / "tools" / p.name)
    for t in ("test_app_padding.py", "test_app_calibrate.py"):
        shutil.copy2(ROOT / "tests" / t, d / "tests" / t)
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
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", NO_PROXY="127.0.0.1,localhost")
    r = subprocess.run([sys.executable, "-I", "-B", str(d / "tests" / "test_app_padding.py")], cwd=str(d), capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=900)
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
