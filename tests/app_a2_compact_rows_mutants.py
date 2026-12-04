"""MUST-FAIL runner for the compact request rows (tests/test_app_a2_compact_rows.py, CONNECT 12-03, Ryan's walk 5 finding A2). It plants ONE fault at a time in a SCRATCH COPY of tools/ and the two tests it
needs (the real files are never touched), runs tests/test_app_a2_compact_rows.py FROM THAT COPY, and requires a FAIL line (rc 1, never a crash). A baseline run on an unbroken copy must pass first, and each
fault's text must occur EXACTLY once. Nothing is deleted: every copy and log stays in the scratch folder.

    py -I -B tests/app_a2_compact_rows_mutants.py <a NEW scratch folder on D:>       rc 0 = every fault caught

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

DM = "tools/desktop_maker.py"
M = [
    (DM, "Plan does not ask for the folders it needs", "const missing = (r.folders || []).filter(f => !f.chosen);", "const missing = [];"),
    (DM, "Plan asks for every folder, even the ones already chosen", "const missing = (r.folders || []).filter(f => !f.chosen);", "const missing = (r.folders || []);"),
    (DM, "Plan goes on planning after a chooser was closed without a choice", "Press Plan again when you are ready to choose it.'; draw(); return; }", "Press Plan again when you are ready to choose it.'; draw(); }"),
    (DM, "the request block's Details start open", "      det.hidden = !open;\n      const moreBtn", "      det.hidden = false;\n      const moreBtn"),
    (DM, "pressing Details does not open the block's details", "onclick: () => { open = !open; det.hidden = !open; box.className", "onclick: () => { open = !open; box.className"),
    (DM, "the block does not tell the list it was opened", "if (opts.remember) opts.remember(open); } }, open ? 'Hide details' : 'Details');", "} }, open ? 'Hide details' : 'Details');"),
    (DM, "the block's class is not set open (the matches card would stay hidden)", "box.className = open ? 'runreq open' : 'runreq'; moreBtn.textContent", "moreBtn.textContent"),
    (DM, "a request with a name that has no folder still says Not started", "(needs ? 'Needs folders' : 'Not started')", "'Not started'"),
    (DM, "the finished state is worded Finished, not Done", "(st === 'built' ? 'Done'", "(st === 'built' ? 'Finished'"),
    (DM, "the row loses its Cancel button", "el('span', { class: 'req-btns' }, plan, build, cancel, moreBtn)", "el('span', { class: 'req-btns' }, plan, build, moreBtn)"),
    (DM, "a failure is not said outside Details", "...(st === 'failed' ? [el('p', { class: 'note' }, words)] : []), ...[filmBox]", "...[filmBox]"),
    (DM, "a failure is said twice (outside and inside Details)", "...(st === 'failed' ? [] : [el('p', { class: 'note' }, words)]), ...[foundBox]", "el('p', { class: 'note' }, words), ...[foundBox]"),
    (DM, "the finished film's card is put behind Details", "...[foundBox].filter(Boolean));\n      det.hidden", "...[foundBox, filmBox].filter(Boolean));\n      det.hidden"),
    (DM, "the list forgets a Details that was shut (it opens again on the next draw)", "if (on) reqOpen.add(rkey); else reqOpen.delete(rkey);", "if (on) reqOpen.add(rkey);"),
    (DM, "a request with no folders forgets its Details on a redraw", "      let open = reqOpen.has(rkey);", "      let open = false;"),
    (DM, "the block is not started open when the list remembers it open", "open: () => reqOpen.has(rkey), remember } }));", "open: () => false, remember } }));"),
    (DM, "the AI's note is put in the one line", "const summary = what + (x.title ? ' (project: ' + x.title + ')' : '');", "const summary = what + (x.title ? ' (project: ' + x.title + ')' : '') + (x.note ? ' - ' + x.note : '');"),
    (DM, "a request with nothing behind Details still gets a Details button", "kids.length ? more : null", "more"),
    (DM, "pressing Details on a request with no folders does not say it is open (aria-expanded)", "if (more.setAttribute) more.setAttribute('aria-expanded', open ? 'true' : 'false'); remember(open);", "remember(open);"),
    (DM, "the style sheet no longer shuts a shut Details", ".req-details[hidden]{display:none}", ""),
    (DM, "the style sheet shows the matches card with Details shut", ".runreq:not(.open) .calibrate-card{display:none}", ""),
    (DM, "the whole line is not kept as the tooltip", "el('span', { class: 'req-sum', title: summary }, summary), el('span', { class: 'req-state' }", "el('span', { class: 'req-sum' }, summary), el('span', { class: 'req-state' }"),
    (DM, "the list is drawn with the old block (the request block gets no row text from the list)", "runBlock({ ...x, ui: { summary,", "runBlock({ ...x, ui: { summary: '',"),
]


def make_copy(name):
    d = BASE / name
    (d / "tools").mkdir(parents=True)
    (d / "tests").mkdir()
    for p in (ROOT / "tools").glob("*.py"):
        shutil.copy2(p, d / "tools" / p.name)
    for t in ("test_app_a2_compact_rows.py", "test_app_calibrate.py"):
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
    r = subprocess.run([sys.executable, "-I", "-B", str(d / "tests" / "test_app_a2_compact_rows.py")], cwd=str(d), capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=900)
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
