"""Fault runner for tests/test_app_share.py (FACES 12-09): plants ONE fault per fresh copy of tools/ and tests/test_app_share.py and the test must then print a FAIL line that begins with the named
text (a crash, a timeout, a fault that did not apply, or a FAIL on some other line is NOT a catch). The unbroken copy must pass first. The copy is removed after each result, and at the end.
Offline: no browser, no share sheet, no platform page, no engine of the owner's. One runner at a time, alone:
  RYAGRAM_MUT_WORK=<a scratch folder on D:, new or empty> AMV_TEST_ENGINE=<the read-only engine folder> py -I -B tools/app_share_mutants.py        exit 0 only when every fault is caught"""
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
MARK = ".app-share-mutants-work"   # written on the first run; a folder that has other content and no mark is never emptied
WORK = WORK.resolve()
if WORK == ROOT or WORK in ROOT.parents or ROOT in WORK.parents:
    print("NOT RUN: RYAGRAM_MUT_WORK must be its own scratch folder, not the repo, a parent of it, or inside it. Nothing was proved.")
    sys.exit(2)
if WORK.exists() and any(WORK.iterdir()) and not (WORK / MARK).exists():
    print("NOT RUN: RYAGRAM_MUT_WORK exists, is not empty and has no mark from this runner; point it at a new or empty folder. Nothing was proved.")
    sys.exit(2)
SM, SJ, SC = "tools/maker-share/share-model.js", "tools/maker-share/share.js", "tools/maker-share/share.css"
DM, AMV, SONG, MAB = "tools/desktop_maker.py", "tools/maker-amv/amv.js", "tools/maker-song/song.js", "tools/make_app_bundle.py"
# name: (file, old text (LF), new text, the FAIL line must begin with this)
FAULTS = {
    "M01 the legal line is reworded": (SM, "const LEGAL_LINE = \"You're posting this yourself. Only share what you have the rights to.\";", "const LEGAL_LINE = \"Post freely.\";", "S1 LEGAL"),
    "M02 the caption is not encoded for X": (SM, "encodeURIComponent(wellFormed(cut(text, X_MAX)))", "wellFormed(cut(text, X_MAX))", "S2 X and WhatsApp take the caption"),
    "M03 Email opens a new tab": (SM, "newTab: false, inUrl: true", "newTab: true, inUrl: true", "S2 Email takes the subject"),
    "M04 YouTube carries something in its address": (SM, "youtube: '/upload', tiktok", "youtube: '/upload?t=1', tiktok", "S2 YouTube, TikTok, Instagram and Facebook open"),
    "M05 Facebook opens the sharer page": (SM, "facebook: '/' }", "facebook: '/sharer/sharer.php?u=' }", "S2 YouTube, TikTok, Instagram and Facebook open"),
    "M06 the guard is one byte short": (SM, "n > 0 && n <= SHARE_FILE_MAX", "n > 0 && n < SHARE_FILE_MAX", "S3 the size guard"),
    "M07 the guard is ten times bigger": (SM, "const SHARE_FILE_MAX = 200000000;", "const SHARE_FILE_MAX = 2000000000;", "S3 the size guard"),
    "M08 a path with a slash is not seen as a path": (SM, "/[\\/]/.test(s) || ", "", "S1 a name that holds a path"),
    "M09 the stamp is kept": (SM, ".replace(/[-_ ]?\\d{8}[-_]\\d{4,6}([-_][0-9a-fA-F]{2,8})?$/, '')", "", "S1 a bare amv or song name"),
    "M10 the caption is made from the raw name": (SM, "const title = titleFromName(name);", "const title = oneLine(name) || WORDS.fallbackTitle;", "S1 the caption is the film's own title"),
    "M11 canShare's answer is ignored": (SM, "}) === true;", "}) !== undefined;", "S3 the share sheet only when"),
    "M12 the legal mark is gone from the code": (SM, "// LEGAL (counsel list): LEGAL_LINE", "// LEGAL: LEGAL_LINE", "S6 LEGAL"),
    "M13 a web link has no noreferrer": (SJ, "rel: first.newTab ? 'noopener noreferrer' : false", "rel: first.newTab ? 'noopener' : false", "S4 every web platform"),
    "M14 a web link has no new tab": (SJ, "target: first.newTab ? '_blank' : false", "target: false", "S4 every web platform"),
    "M15 a script's press on a platform goes through": (SJ, "        if (!person(e)) { e.preventDefault(); return; }\n", "", "S4 a platform press a script made"),
    "M16 the caption is not copied": (SJ, "const ok = await copyText(text, area);\n        const place", "const ok = true;\n        const place", "S4 a press on X copies"),
    "M17 the address is not set from the edit": (SJ, "        a.setAttribute('href', p.href);", "", "S4 a press on X copies"),
    "M18 the legal line is not on the box": (SJ, "h('p', { class: 'share-legal', id: 'share-legal' }, W.legal)", "h('p', { class: 'share-legal', id: 'share-legal' }, '')", "S4 the one line about posting"),
    "M19 the size is not checked before the read": (SJ, "if (isFinite(len) && len > 0 && !M.sizeOk(len))", "if (false)", "S3 a film over the guard"),
    "M20 the sheet is shown with no detection": (SJ, "!!opts.source.url && M.canShareFiles(navigator, File);", "!!opts.source.url;", "S3 a browser whose canShare says no"),
    "M21 the edited text is not shared": (SJ, "title: t, text: area.value", "title: t, text: ''", "S4 Share this video"),
    "M22 the box is not a modal": (SJ, "if (!d.open) d.showModal();", "if (!d.open) d.open = true;", "S6 the box is a modal dialog"),
    "M23 markup is parsed from a string": (SJ, "  const person = e =>", "  const bad = el => { el.innerHTML = ''; };\n  const person = e =>", "S6 no innerHTML"),
    "M24 a non-ASCII character is added": (SM, "folderOpened: 'Opened the folder.'", "folderOpened: 'Opened the folder" + chr(8230) + "'", "S7 the Share box's three files are ASCII"),
    "M25 the files are served to any Host": (DM, "            if self._host_ok():\n                self._send(200, (SHARE_DIR", "            if True:\n                self._send(200, (SHARE_DIR", "S5 the three files are refused"),
    "M26 the film's path is given": (DM, "return {\"film\": f.name, \"size\": f.stat().st_size}", "return {\"film\": str(f), \"size\": f.stat().st_size}", "S5 with a film made"),
    "M27 the film's name is given with no token": (DM, "        elif path == \"/api/share-film\":\n            if self._auth():", "        elif path == \"/api/share-film\":\n            if True:", "S5 the film's name is not given"),
    "M28 the page does not load the box": (DM, "SHARE_SCRIPTS + '<script src=\"/maker.js\">', 1)", "'<script src=\"/maker.js\">', 1)", "S5 the page loads"),
    "M29 the AMV board has no button": (AMV, "window.ryagramShare.button({ name: st.film,", "window.ryagramShare.buttonX({ name: st.film,", "S6 the AMV board mounts"),
    "M30 the song board has no button": (SONG, "window.ryagramShare.button({ name: made,", "window.ryagramShare.buttonX({ name: made,", "S6 the song board mounts"),
    "M31 My films has no button": (DM, "$('film-share-body').replaceChildren(window.ryagramShare.button({", "$('film-share-body').replaceChildren(window.ryagramShare.buttonX({", "S6 the page script mounts the button"),
    "M32 the request card has no button": (DM, "window.ryagramShare ? window.ryagramShare.button({ name: run.film,", "window.ryagramShare ? window.ryagramShare.buttonX({ name: run.film,", "S6 the page script mounts the button"),
    "M33 a rule of the style is not scoped": (SC, ".share-dialog::backdrop{", "body{margin:0}\n.share-dialog::backdrop{", "S7 every rule of share.css starts"),
    "M34 a fallback colour drifts from the house": (SC, "color:var(--accent-ink,#1a1008)", "color:var(--accent-ink,#000000)", "S7 every fallback"),
    "M35 the buttons are too short": (SC, "min-height:44px;min-width:44px", "min-height:40px;min-width:40px", "S7 the buttons are at least 44"),
    "M37 the Made with Ryagram tick starts on": (SJ, "d.querySelector('#share-made').checked = false;", "d.querySelector('#share-made').checked = true;", "S4 Add Made with Ryagram"),
    "M38 Made with Ryagram is added by default": (SM, "withMade ? [WORDS.madeWithLine] : []", "[WORDS.madeWithLine]", "S1 Made with Ryagram is added only"),
    "M39 a dialog word drifts from GAMES": (SM, "shareHint: " + chr(34) + "Opens your computer's share menu with the video file." + chr(34), "shareHint: " + chr(34) + "Opens your share menu." + chr(34), "S1 GAMES' dialog words"),
    "M40 a film over the guard leaves no Open the folder": (SJ, "setMode(d, folder ? 'folder' : 'none'); shareBtn.disabled = false;", "setMode(d, 'none'); shareBtn.disabled = false;", "S3 a film over the guard"),
    "M41 the phone-app line is dropped": (SJ, "((id === 'tiktok' || id === 'instagram') ?", "(false ?", "S4 after a platform press"),
    "M42 Posted is said as if Ryagram did it": (SM, "copiedNoteEmail: 'Caption copied. Email is open.'", "copiedNoteEmail: 'Posted. Email is open.'", "S1 no word says"),
    "N01 the title is cut by code unit": (SM, "return cps.length > TITLE_MAX ? cps.slice(0, TITLE_MAX).join('').trim() : n;", "return n.length > TITLE_MAX ? n.slice(0, TITLE_MAX).trim() : n;", "S1 the title is cut by code point"),
    "N02 the cut for X is by code unit": (SM, "const c = Array.from(s); return c.length > n ? c.slice(0, n - 3).join('').trim() + '...' : s;", "return s.length > n ? s.slice(0, n - 3).trim() + '...' : s;", "S2 the cut for X"),
    "N03 a lone surrogate is not repaired": (SM, "encodeURIComponent(wellFormed(text))", "encodeURIComponent(text)", "S2 a lone surrogate"),
    "N04 an address that cannot be encoded throws": (SM, "} catch (e) { return { href: null, newTab: id !== 'email', inUrl: false, failed: true }; }", "} catch (e) { throw e; }", "S2 if the address cannot be encoded"),
    "N05 the mail body keeps bare line feeds": (SM, ".replace(/" + chr(92) + "r?" + chr(92) + "n/g, '" + chr(92) + "r" + chr(92) + "n')", "", "S2 Email takes"),
    "N06 a zero-byte film passes the size check": (SM, "n > 0 && n <= SHARE_FILE_MAX;", "n >= 0 && n <= SHARE_FILE_MAX;", "S3 the size guard"),
    "N07 a zero-byte blob is called too big": (SJ, "    if (blob.size === 0) throw new Error(W.noRead);      // an empty film is not shared\n", "", "S3 a film of zero bytes"),
    "N08 a platform address is built with http": (SM, "const web = (id, rest) => 'https://' + HOSTS[id] + rest;", "const web = (id, rest) => 'http://' + HOSTS[id] + rest;", "S2 one table of https hosts"),
    "N09 a missing Share folder crashes the handler": (DM, "                except OSError:                                        # the folder is not there", "                except ZeroDivisionError:                              # the folder is not there", "S5 a copy with no Share folder"),
    "N10 the bundle names only two Share files": (MAB, 'SHARE_FILES = ("share-model.js", "share.js", "share.css")', 'SHARE_FILES = ("share-model.js", "share.js")', "S7 the bundle builder"),
    "N11 the too-big sentence loses its GAMES ending": (SM, "Use Open the folder instead.'", "Use Open the folder.'", "S1 GAMES' dialog words"),
    "N12 a failed address is not said": (SJ, "        else if (p.failed) note(d, W.urlFail, true);\n", "", "S4 if the address cannot be built"),
    "N13 a failed address overwrites the link": (SJ, "        if (p.href) a.setAttribute('href', p.href);", "        a.setAttribute('href', p.href);", "S4 if the address cannot be built"),
    "M36 the bundle does not carry the folder": (MAB, "ALWAYS_PAGE_DIRS = (\"maker-share\",)", "ALWAYS_PAGE_DIRS = ()", "S7 the bundle builder"),
}


def fresh():
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir(parents=True)
    (WORK / MARK).write_text("mark", encoding="ascii")
    shutil.copytree(ROOT / "tools", WORK / "tools", ignore=shutil.ignore_patterns("__pycache__", "node_modules"))
    (WORK / "tests").mkdir()
    shutil.copy(ROOT / "tests" / "test_app_share.py", WORK / "tests" / "test_app_share.py")
    (WORK / "proposals").mkdir()
    shutil.copy(ROOT / "proposals" / "FACES-SHARE-FILM-1209.md", WORK / "proposals" / "FACES-SHARE-FILM-1209.md")


def run():
    r = subprocess.run([sys.executable, "-I", "-B", str(WORK / "tests" / "test_app_share.py")], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    return r.returncode, r.stdout + r.stderr


fresh()
rc, out = run()
if rc != 0:
    print("BASELINE FAILS (nothing proved):\n" + out[-800:])
    shutil.rmtree(WORK, ignore_errors=True)
    sys.exit(2)
print(f"baseline passes ({out.count('  ok   ')} ok)")
caught = missed = 0
bad = []
ONLY = [x for x in os.environ.get("RYAGRAM_MUT_ONLY", "").split(",") if x]       # optional: only the faults whose name starts with one of these (a PARTIAL run; the summary says so)
for name, (rel, old, new, line) in FAULTS.items():
    if ONLY and not any(name.startswith(x) for x in ONLY):
        continue
    fresh()
    p = WORK / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    if s.count(old) != 1:
        print(f"BADPATTERN  {name} ({s.count(old)} matches)")
        bad.append(name)
        shutil.rmtree(WORK, ignore_errors=True)
        continue
    s = s.replace(old, new, 1)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    rc, out = run()
    if rc == 1 and ("  FAIL " + line) in out and " FAILED" in out:        # the test ran to its own end (no crash) and the named line failed
        print("CAUGHT     ", name)
        caught += 1
    else:
        failed = [x[7:45] for x in out.splitlines() if x.startswith("  FAIL ")]
        print("MISSED     ", name, "(rc", rc, "; failed:", failed[:4], ")")
        missed += 1
    shutil.rmtree(WORK, ignore_errors=True)
shutil.rmtree(WORK, ignore_errors=True)
print(f"{caught} caught, {missed} missed, {len(bad)} badpattern" + (" (PARTIAL: only " + ",".join(ONLY) + ")" if ONLY else ""))
sys.exit(1 if (missed or bad) else 0)
