"""Must-fail proof for tools/check-app-home-chrome.py (FACES 12-06). Each mutant plants ONE fault in a scratch copy of tools/ and the check must then FAIL on a check line that CONTAINS one of the words named
for it (a crash, a timeout, a mutant that did not apply, or a FAIL on some other line is NOT a catch). The unbroken copy must pass first.

    py -I -B tools/check-app-home-chrome-mutants.py <a Ryagram folder that has ryagram/local> <scratch base folder on D:>          exit 0 only when every mutant is caught"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = Path(sys.argv[1]).resolve()
BASE = Path(sys.argv[2])
DM, SH, ED = "desktop_maker.py", "maker_app_shell.py", "maker-edit/edit.html"
# (file, what is planted, old text, new text, words one of which must be in a FAIL line)
M = [
    (SH, "a tile has a Start button inside it", "{title}</h2><p id=", "{title}</h2><button type=\"button\" class=\"button\">Start</button><p id=", ("no tile has a button", "no Start or Open")),
    (SH, "Karaoke is back in the top bar", '("games", "Game night", "Game night"),', '("games", "Game night", "Game night"), ("karaoke", "Karaoke", "Karaoke"),', ("exactly the five items", "Karaoke is not in the top bar")),
    (DM, "the AI tile shows with nothing waiting", "    tile.hidden = !n;", "    tile.hidden = false;", ("AI tile is absent",)),
    (DM, "the top-right item shows the whole address", "return i < 1 ? '' : Array.from(s)[0] + '***' + s.slice(i);", "return s;", ("masked address", "whole address")),
    (DM, "Settings opens where the old page was scrolled, not at the top", "    window.scrollTo(0, 0);\n    const h1", "    const h1", ("scrolled to the TOP",)),
    (SH, "Settings blocks are jumbo again", ".app-settings>.logbox{margin:0;padding:var(--s3) var(--s4);", ".app-settings>.logbox{margin:0;padding:var(--s8) var(--s4);", ("under 220",)),
    (DM, "the Karaoke link is missing inside Game night", '"<!--KAR-->", (KAR_LINK if STATE.get("kar_on") else "")', '"<!--KAR-->", ""', ("Karaoke link",)),
    (DM, "Space does nothing on a tile", "e.key === ' ' && e.target", "e.key === 'Space-never' && e.target", ("Space opens",)),
    (SH, "Home loses its log line", "return log_note_line() + f'<p", "return f'<p", ("log line", "log is kept")),
    (SH, "the website link opens with no noopener", 'target="_blank" rel="noopener noreferrer"', 'target="_blank"', ("noopener",)),
    (DM, "the tab title does not follow the view", "    document.title = VIEW_TITLES[v] + ' \\u00b7 Ryagram';\n", "", ("tab title follows",)),
    (DM, "the Karaoke link shows with the feature off", '"<!--KAR-->", (KAR_LINK if STATE.get("kar_on") else "")', '"<!--KAR-->", (KAR_LINK if True else "")', ("no Karaoke link without",)),
    (DM, "a hidden view is still shown", "s.hidden = n !== v;", "s.hidden = false;", ("shows only", "truly hidden")),
    (SH, "the Make a song tile shows with the feature off", "    if song_on:\n", "    if True:\n", ("without the song feature", "three tiles")),
    (ED, "a separate page keeps a generic title", "<title>Edit your film &middot; Ryagram</title>", "<title>Desktop maker</title>", ("separate page",)),
    (SH, "a bar link is too short to press", ".app-nav a{display:inline-flex;align-items:center;min-height:44px;", ".app-nav a{display:inline-flex;align-items:center;min-height:30px;", ("at least 44",)),
    (SH, "the phone layout runs off the side", ".app-tiles{grid-template-columns:1fr}", ".app-tiles{grid-template-columns:600px}", ("no sideways scroll",)),
    (DM, "signed out still says Signed in", "else { a.textContent = 'Sign in';", "else { a.textContent = 'Signed in';", ("Sign in",)),
    (SH, "the account item goes to Home, not Settings", 'href="#settings" hidden></a>', 'href="#home" hidden></a>', ("Settings",)),
    (SH, "a tile has no hover state", ".app-tile:hover{border-color:var(--line-strong);transform:translateY(-1px)}", ".app-tile:hover{}", ("hover state",)),
    (SH, "a focused tile shows no ring", "a.app-tile:focus-visible{outline:3px solid var(--accent);outline-offset:3px;border-color:var(--line-strong)}", "a.app-tile:focus-visible{outline:none}", ("focus ring",)),
    (DM, "the AI card sits in Settings", '<div class="app-settings">\n', '<div class="app-settings"><div id="airq"></div>\n', ("AI card is not in Settings",)),
    (DM, "the address no longer picks the view", "window.addEventListener('hashchange', () => showView(true));", "", ("opens it", "Back button")),
    (SH, "a comment in the shell module names a house folder", 'TITLE_SUFFIX = " &middot; Ryagram"', 'TITLE_SUFFIX = " &middot; Ryagram"      # copied from D:/Ryagram-scratch/mockup', ("no house folder",)),
    (DM, "a comment in the shell's page script names a session", "// ---- THE APP SHELL:", "// ---- THE APP SHELL (FACES):", ("no house folder",)),
    (ED, "a separate page's file names a session", "<title>Edit your film &middot; Ryagram</title>", "<title>Edit your film &middot; Ryagram</title><!-- WEB -->", ("no house folder",)),
    (DM, "the Data films link is missing from Home", '.replace("<!--DATAFILMS-->", sh.data_films_link())', '.replace("<!--DATAFILMS-->", "")', ("slim link",)),
]
EXTRA = {}


def run(tools: Path):
    p = subprocess.run([sys.executable, "-I", "-B", str(tools / "check-app-home-chrome.py"), str(ENGINE), str(BASE)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900,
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
    root = Path(tempfile.mkdtemp(prefix="ZZThomemut-", dir=str(BASE)))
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
                print(f"  caught     {what}  ({len(failed)} FAIL line(s); e.g. {hit[0][:90]!r})".encode("ascii", "backslashreplace").decode())
            else:
                print(f"  MISSED     {what}  (rc {rc}; {len(failed)} FAIL lines{': ' + failed[0][:90] if failed else ''}{'; crashed' if 'Traceback' in out else ''})".encode("ascii", "backslashreplace").decode())
                bad.append(what)
            shutil.rmtree(root / f"m{i}", ignore_errors=True)
        print(f"{caught} of {len(M)} planted faults caught")
        return 0 if not bad else 1
    finally:
        shutil.rmtree(root, ignore_errors=True)


sys.exit(main())
