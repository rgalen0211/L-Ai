"""Must-fail proof for tools/check-ai-card-chrome.py (FACES 12-06). Each mutant plants ONE fault in a scratch copy of tools/ and the check must then FAIL on a check line that CONTAINS one of the words named
for it (a crash, a timeout, a mutant that did not apply, or a FAIL on some other line is NOT a catch). The unbroken copy must pass first.

    py -I -B tools/check-ai-card-chrome-mutants.py <a Ryagram folder that has ryagram/local> <scratch base folder on D:>          exit 0 only when every mutant is caught"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = Path(sys.argv[1]).resolve()
BASE = Path(sys.argv[2])
DM, RQ = "desktop_maker.py", "ryagram_requests.py"
# (file, what is planted, old text, new text, words one of which must be in a FAIL line)
M = [
    (DM, "Hide details: the card is drawn again at every poll (the root cause of the lost clicks)", "      if (sig !== lastSig) {\n", "      if (true) {\n", ("not drawn again", "same button")),
    (DM, "Hide details: a press held across a change of state is lost (no hold-off while a press is down)", "      // a newer question was asked meanwhile: only the newest answer is drawn, and only one chain of questions runs\n      if (typeof pressedIn !== 'undefined' && pressedIn === box) { timer = setTimeout(draw, 250); return; }      // a press is held down on this card: draw after it is let go\n", "      // a newer question was asked meanwhile: only the newest answer is drawn, and only one chain of questions runs\n", ("held down while the plan finished",)),
    (DM, "Hide details: a made-here card forgets that its Details were open", "open: () => reqOpen.has(x.project_id), remember:", "remember:", ("stays open when another request is saved",)),
    (DM, "Hide details: the open state is not kept across a redraw (the card starts closed each time)", "[foundBox].filter(Boolean));\n      det.hidden = !open;\n", "[foundBox].filter(Boolean));\n      det.hidden = true;\n", ("still open after the card was drawn again", "stays open")),
    (DM, "Planning says nothing plain", "const phaseWords = st === 'planning' ? 'Planning: Ryagram is listening", "const phaseWords = st === 'planning' ? 'Listening: Ryagram is listening", ("while Planning the card says",)),
    (DM, "Building has no sentence", "(st === 'building' ? 'Building: Ryagram is making your film on this computer now.' : '')", "''", ("Building has its own sentence",)),
    (DM, "Build is not tied to the lock sentence", "'aria-describedby': st === 'planning' ? 'build-hint-' + x.project_id : null, ", "", ("described by that sentence",)),
    (DM, "Build is not locked while Planning", "disabled: st !== 'drafted', onclick:", "disabled: false, onclick:", ("Build is locked",)),
    (DM, "the lock sentence is not on the page", "const hint = st === 'planning' ? el('p', { class: 'note build-hint'", "const hint = false ? el('p', { class: 'note build-hint'", ("VISIBLE text",)),
    (DM, "a script's change turns the switch on", "onchange: async ev => { if (!ev.isTrusted) return; const bx = ev.currentTarget; try { await api('/api/request-auto-build'", "onchange: async ev => { const bx = ev.currentTarget; try { await api('/api/request-auto-build'", ("script's change",)),
    (DM, "the switch's state travels with more than the person chose", "{ project_id: x.project_id, on: bx.checked }); msg.textContent = ''; }", "{ project_id: x.project_id, on: bx.checked, folders: x.folders }); msg.textContent = ''; }", ("turns it on", "only thing sent about the switch")),
    (DM, "the page asks for an automatic Build whether or not one is due", "if (st === 'drafted' && run.auto_due === true && !autoGo) {", "if (st === 'drafted' && !autoGo) {", ("asked for no automatic Build",)),
    (DM, "a SONG request goes through the compilation card", "if (x.song === true && x.project_id && (x.folders || []).length) return el('li', { class: 'req' }, songBlock", "if (false && x.song === true && x.project_id && (x.folders || []).length) return el('li', { class: 'req' }, songBlock", ("song card has ONE Details", "SONG request's card")),
    (DM, "after an automatic build the match list does not show", "(st === 'built' && run.auto_built === true ? ' review' : '');      // after an automatic Build", "(false ? ' review' : '');      // after an automatic Build", ("after an AUTOMATIC build",)),
    (DM, "the match list shows after a build the person pressed themselves too", "(st === 'built' && run.auto_built === true ? ' review' : '');      // after an automatic Build", "(st === 'built' ? ' review' : '');      // after an automatic Build", ("stays behind Details",)),
    (DM, "the Details button's width follows its label", "width:7.5em;min-width:7.5em;max-width:7.5em;", "", ("same spot with the same width",)),
    (DM, "the Details button sits among the other buttons again", "el('span', { class: 'req-btns' }, plan, build, cancel), moreBtn);", "el('span', { class: 'req-btns' }, plan, build, cancel, moreBtn));", ("same spot and width on every card", "same spot with the same width")),
    (RQ, "retroactive: a switch turned on after the plan is ready fires", 'if not j or j.get("state") != "drafted" or not j.get("auto") or j.get("auto_taken") or j["rep"].final:', 'if not j or j.get("state") != "drafted" or j.get("auto_taken") or j["rep"].final:', ("no build fired by itself",)),
    (RQ, "a plan made with the switch off is built by itself", 'if not got or self._is_song(got[0]) or not self.settings.auto_build(pid):\n            return False', 'if not got or self._is_song(got[0]):\n            return False', ("nothing is built until the person presses Build", "asked for no automatic Build", "waited for the page to show")),
    (RQ, "the switch is on by default", 'return project_id in self._auto', 'return True', ("OFF by default", "waited for the page to show")),
    (RQ, "a SONG request is offered the switch (and refused it by no door)", 'if not got or self._is_song(got[0]):\n            return {"available": False}', 'if not got:\n            return {"available": False}', ("the app's door refuses the switch for the song request",)),
]
# the last mutant also needs the setter fault to reach the door; planted together
EXTRA = {"a SONG request is offered the switch (and refused it by no door)": (RQ, '        if self._is_song(got[0]):\n            raise RunRefused(AUTO_SONG)\n', '')}


def run(tools: Path):
    p = subprocess.run([sys.executable, "-I", "-B", str(tools / "check-ai-card-chrome.py"), str(ENGINE), str(BASE)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900,
                       env={**os.environ, "NO_PROXY": "127.0.0.1,localhost"})
    return p.returncode, p.stdout + p.stderr


def plant(d: Path, fname, old, new):
    f = d / fname
    txt = f.read_bytes().decode("utf-8")
    crlf = "\r\n" in txt
    lf = txt.replace("\r\n", "\n")
    if lf.count(old) != 1:
        return lf.count(old)
    lf = lf.replace(old, new)
    f.write_bytes((lf.replace("\n", "\r\n") if crlf else lf).encode("utf-8"))
    return 1


def main():
    root = Path(tempfile.mkdtemp(prefix="ZZTcardmut-", dir=str(BASE)))
    try:
        base = root / "base" / "tools"
        shutil.copytree(HERE, base, ignore=shutil.ignore_patterns("__pycache__", "node_modules"))
        rc, out = run(base)
        print(f"baseline (unbroken copy): rc {rc}, {out.count('  ok   ')} ok, {out.count('  FAIL ')} FAIL")
        if rc != 0 or "RESULT: PASS" not in out:
            print(out[-1500:])
            print("BASELINE DID NOT PASS: nothing below proves anything")
            return 2
        caught, bad = 0, []
        for i, (fname, what, old, new, want) in enumerate(M, 1):
            d = root / f"m{i}" / "tools"
            shutil.copytree(base, d)
            n = plant(d, fname, old, new)
            if n == 1 and what in EXTRA:
                n = plant(d, *EXTRA[what])
            if n != 1:
                print(f"  RAN BADLY  {what}: the planted text matched {n} times")
                bad.append(what)
                continue
            rc, out = run(d)
            failed = [ln.strip()[len("FAIL "):] for ln in out.splitlines() if ln.startswith("  FAIL ")]
            hit = [x for x in failed if any(w in x for w in want)]
            if rc != 0 and hit:
                caught += 1
                print(f"  caught     {what}  ({len(failed)} FAIL line(s); e.g. {hit[0][:90]!r})")
            else:
                print(f"  MISSED     {what}  (rc {rc}; {len(failed)} FAIL lines{': ' + failed[0][:90] if failed else ''}{'; crashed' if 'Traceback' in out else ''})")
                bad.append(what)
            shutil.rmtree(root / f"m{i}", ignore_errors=True)
        print(f"{caught} of {len(M)} planted faults caught")
        return 0 if not bad else 1
    finally:
        shutil.rmtree(root, ignore_errors=True)


sys.exit(main())
