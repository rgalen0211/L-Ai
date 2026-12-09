"""Planted faults for tests/test_app_merged_page.py (FACES 12-07: the song maker inside the compilation page: the mode strip, the song board mounted in it, /song as a redirect, the bundle). One fault at a
time, on a fresh scratch copy of tools/ and the test, BASELINE FIRST on an unplanted copy. A fault is CAUGHT when a FAIL line of the test contains the text named for it; otherwise MISSED. A run that died
with no FAIL line is a CRASH and a fault whose target text is gone is BADPATTERN (stale: re-aim it); neither is a catch. Each run makes its own folder under RYAGRAM_MUT_WORK (a folder of your own inside
D:\\Ryagram-scratch\\<session>\\) and removes THAT folder (and only that one, made by this run) right after its result is recorded, so at most one copy exists at a time. py -I -B everywhere; the real dialog
is never shown (the test guards tkinter and subprocess). The test reads a read-only engine folder (MERGED_PAGE_ENGINE: set it to the folder of an engine copy; unset, part C of the test reports DID NOT RUN).
Usage: py -I -B tools/app_merged_page_mutants.py [id ...]   (exit 0 only when the baseline is green and every fault is CAUGHT)"""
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
OUT = WORK / f"merged-page-mut-results-{STAMP}.json"
DM, SJ, SC, MB, MS = "tools/desktop_maker.py", "tools/maker-song/song.js", "tools/maker-song/song.css", "tools/make_app_bundle.py", "tools/maker_song.py"
TEST = "tests/test_app_merged_page.py"
M = []


def m(mid, f, edits, expect):
    M.append(dict(id=mid, file=f, edits=edits if isinstance(edits, list) else [edits], expect=expect))


# the words and the strip
m("P01", DM, ('MODE_COMPILATION = "Every time someone says..."', 'MODE_COMPILATION = "Every time someone says"'), "the two mode names are the owner's words")
m("P02", DM, ('MODE_SONG = "Make a song"  ', 'MODE_SONG = "Sing a song"  '), "the two mode names are the owner's words")
m("P03", DM, ('MODE_SONG_BETA_LINE = "Beta: early, expect rough results."', 'MODE_SONG_BETA_LINE = "Early, expect rough results."'), "the Beta line is one sentence, in a constant")
m("P04", DM, ("MODE_STRIP_SIGNED_OUT = True ", "MODE_STRIP_SIGNED_OUT = False "), "the strip shows signed out")
m("P05", DM, ("""'<button type="button" role="radio" id="mode-btn-compilation" data-mode="compilation" aria-checked="true" class="button primary">' + MODE_COMPILATION + '</button>'""",
              """'<button type="button" role="radio" id="mode-btn-compilation" data-mode="compilation" aria-checked="true" class="button primary">' + MODE_COMPILATION + ' <span class="beta-tag">Beta</span></button>'"""), "Beta sits on the song choice only")
m("P06", DM, ("""MODE_BETA_WORD + '</span></button></div>')""", """MODE_BETA_WORD + '</span></button><p class="note">' + MODE_SONG_BETA_LINE + '</p></div>')"""), "the Beta line is in the song section only, once")
m("P07", DM, ("""+ MODE_SONG + ' <span class="beta-tag">'""", """+ MODE_SONG + ' AMV <span class="beta-tag">'"""), "without the AMV switch nothing of the AMV mode is built or shown")
m("P08", DM, ('<div class="modes" id="modes" role="radiogroup"', '<div class="modes" id="modes"'), "with the switch on the strip is a radio group with its label")
m("P09", DM, ('page = page.replace("<!--MODES-->", modes_html(song, amv))', 'page = page.replace("<!--MODES-->", MODES_HTML)'), "with the song switch off there is no strip")
# signed out
m("P10", DM, ("    const show = STRIP_WHEN_SIGNED_OUT || signedIn;", "    const show = signedIn;"), "SIGNED OUT, strip allowed: the strip is shown")
m("P11", DM, ("$('mode-comp-a').hidden = m !== 'compilation'; $('mode-comp-b').hidden = m !== 'compilation';", "$('mode-comp-a').hidden = m !== 'compilation' || !signedIn; $('mode-comp-b').hidden = m !== 'compilation';"), "SIGNED OUT, strip allowed: the strip is shown and the compilation cards")
m("P12", DM, ("    if (m === 'song' && !STRIP_WHEN_SIGNED_OUT && !signedIn) m = 'compilation';\n", ""), "the other answer: signed out hides the strip, stays in compilation mode")
m("P13", DM, ("    if (!show && mode !== 'compilation') setMode('compilation', false);\n", ""), "the other answer: signing out while in song mode goes back to compilation mode")
# the cards
m("P14", DM, ("    if ($('mode-song')) $('mode-song').hidden = m !== 'song';\n", "    if ($('mode-song')) $('mode-song').hidden = m !== 'song';\n    if ($('airq')) $('airq').hidden = m === 'song';\n"), "the mode block never touches the request card")
m("P16", DM, ("""    if (m === 'song' && !songMounted && window.ryagramSongMount""", """    if (m === 'song' && window.ryagramSongMount"""), "going to song again keeps the same board")
m("P17", DM, ("window.ryagramSongApiHost({ token: T, back:", "window.ryagramSongApiHost({ token: '', back:"), "the board is mounted in its slot with the page's own token")
m("P18", DM, ("{ idPrefix: 'song-', heading: false, noBack: true });", "{ idPrefix: 'song-', heading: false });"), "the board is mounted in its slot with the page's own token")
m("P19", DM, ("back: () => { setMode('compilation', true); return true; } })", "back: () => false })"), "the board's way back")
m("P20", DM, ("setMode(/^#mode=song$/.test(location.hash) ? 'song' : /^#mode=amv$/.test(location.hash) ? 'amv' : 'compilation', false);", "setMode('compilation', false);"), "an address with #mode=song opens in song mode")
m("P21", DM, ("""'<script src="/maker.js">', SONG_SCRIPTS + '<script src="/maker.js">', 1)""", """'<script src="/maker.js">', '<script src="/maker.js">' + SONG_SCRIPTS, 1)"""), "scripts: the model and the board first")
# the server: content policy and the redirect
m("P22", DM, ('"text/html; charset=utf-8", CSP_SONG_MODE if (STATE.get("song_on") or STATE.get("amv_on")) else None)', '"text/html; charset=utf-8", CSP_SONG_MODE)'), "song off: the page keeps its old content policy")
m("P23", DM, ('CSP_SONG_MODE = CSP.replace("media-src \'self\'", "media-src \'self\' blob:")', 'CSP_SONG_MODE = CSP'), "song on: the page allows blob:")
m("P24", DM, ('                if self._auth(query_ok=True):\n                    t = (parse_qs(u.query).get("t") or [""])[0]\n                    self._send(302, b"", "text/plain; charset=utf-8", extra=[("Location", "/" + ("?t=" + quote(t, safe="") if t else "") + SONG_MODE_HASH)])', '                if True:\n                    t = (parse_qs(u.query).get("t") or [""])[0]\n                    self._send(302, b"", "text/plain; charset=utf-8", extra=[("Location", "/" + ("?t=" + quote(t, safe="") if t else "") + SONG_MODE_HASH)])'), "refused, and no Location header")
m("P25", DM, ('SONG_MODE_HASH = "#mode=song"', 'SONG_MODE_HASH = ""'), "the old address lands on #mode=song")
m("P26", DM, ('self._send(302, b"", "text/plain; charset=utf-8", extra=[("Location", "/" + ("?t=" + quote(t, safe="") if t else "") + SONG_MODE_HASH)])', 'self._send(302, b"", "text/plain; charset=utf-8", extra=[("Location", "/?" + u.query + SONG_MODE_HASH)])'), "nothing else from the request is copied into the Location")
m("P27", DM, ('("?t=" + quote(t, safe="") if t else "") + SONG_MODE_HASH', '("?t=" + quote(STATE["token"], safe="")) + SONG_MODE_HASH'), "a redirect with no token in the address")
m("P28", DM, ('            if path == "/song":                                  # FACES 12-07', '            if path == "/song-old":                                  # FACES 12-07'), "a redirect to the page, song mode")
m("P29", MS, ('ASSETS = {"/song.js"', 'ASSETS = {"/song": ("song.html", "text/html; charset=utf-8"), "/song.js"'), "the song module itself no longer serves the old page")
# the board
m("P30", SJ, ("(k === 'id' || k === 'for' || k === 'aria-describedby') ? PFX + String(v) : String(v)", "String(v)"), "the board ran mounted under node")
m("P31", SJ, ("(k === 'id' || k === 'for' || k === 'aria-describedby') ? PFX", "(k === 'id' || k === 'for') ? PFX"), "labels and described-by notes point at ids that exist")
m("P32", SJ, ("const $ = id => document.getElementById(PFX + id);", "const $ = id => document.getElementById(id);"), "the board ran mounted under node")
m("P33", SJ, ("  if (document.getElementById('top') && document.getElementById('s-words')) start();", "  start();"), "the practice page still boots itself from the nodes song.html has")
m("P34", SJ, ("if (!mounted) mounted = start(", "mounted = start("), "a second mount call is the same mount")
m("P35", SJ, ("opts.noBack ? null : h('button', { id: 'back'", "h('button', { id: 'back'"), "no heading of its own and no Back to Plan")
m("P36", SJ, ("(opts.root || document.documentElement).setAttribute('data-ready', '1');", "document.documentElement.setAttribute('data-ready', '1');"), "the root is marked ready")
m("P37", SJ, ("if (opts.root) { opts.root.classList.add('song-mount'); skeleton(opts.root); }", "if (opts.root) { skeleton(opts.root); }"), "carries the song-mount class")
m("P38", SJ, ("document.querySelectorAll('#' + PFX + 'progress li')", "document.querySelectorAll('#progress li')"), "Make my film: the board's own progress card")
# the style
m("P39", SC, (".song-mount *{box-sizing:border-box}", "*{box-sizing:border-box}"), "every selector of song.css starts with .song-mount")
m("P40", SC, (".song-mount [hidden]{display:none!important}", "[hidden]{display:none!important}"), "every selector of song.css starts with .song-mount")
m("P41", SC, (".song-mount{--s-ink:var(--ink,#14201d);", ".song-mount{--s-ink:#14201d;"), "its own colours are variables of .song-mount that read the page's")
# the bundle
m("P42", MB, ('    # FACES 12-07: maker_song.py ALWAYS travels', '    if not (song or edit or live):\n        drop |= {"maker_song.py"}\n    # FACES 12-07: maker_song.py ALWAYS travels'), "a build with no switch carries maker_song.py")
m("P43", MB, ('("maker-song", song)', '("maker-song", True)'), "the board's page folder still travels only with the song switch")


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
