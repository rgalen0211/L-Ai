"""The song maker inside the compilation page, end to end in REAL headless Chrome, local only (FACES 12-07). Nothing is live, nothing leaves 127.0.0.1, no real song, no real videos, no speech model.

    py -I -B tools/check-merged-page-chrome.py <a Ryagram folder that has ryagram/local (read only)> <scratch base folder on D:>

The engine is the stand-in the song wire check uses (tools/check-maker-song-wire.py: its STUB_MAIN is read from that file, not copied): a copy of the engine checkout whose __main__ plans from made-up timings and
writes a tiny made-up film. The media are a few seconds of generated picture and sine tone (ffmpeg); no speech, no lyrics of anyone's. The operating system's file dialogs are replaced by functions that answer
from a list, and the no-dialog guard is at the top, so no window can open.

  1  signed out: the mode strip is there with both choices; compilation mode shows the sign-in line and no new-compilation form; song mode opens with no sign-in; back shows the sign-in line again
  2  signed in (a stand-in for the AI's list): compilation mode draws the new-compilation form and the request card; the request card is still shown in song mode
  3  song mode: plan with the stand-in engine, look at the board, make the film, the film appears inline under the plan, with its path
  4  going back and forth keeps what was typed in each mode; no id is used twice; no inline style or script; no console error; no request leaves this computer
  5  a phone-width window (375 px): no sideways scroll in either mode, the strip's buttons are at least 44 px tall
"""
# ---- no real dialog, ever: a check that reaches a picker it did not stub FAILS here instead of opening a window on the desktop (FACES 12-07)
import os as _os0
import subprocess as _sp0
import sys as _sys0
import types as _types0
_os0.environ["RYAGRAM_NO_DIALOGS"] = "1"
_tk0 = _types0.ModuleType("tkinter")
_fd0 = _types0.ModuleType("tkinter.filedialog")
TK_HITS0 = []


def _no_tk_dialog0(*a, **k):
    TK_HITS0.append(1)
    return ""


_fd0.askdirectory = _fd0.askopenfilename = _fd0.askopenfilenames = _fd0.asksaveasfilename = _no_tk_dialog0
_tk0.filedialog = _fd0
_tk0.Tk = _no_tk_dialog0
_sys0.modules["tkinter"] = _tk0
_sys0.modules["tkinter.filedialog"] = _fd0
_real_run0 = _sp0.run
DIALOG_REFUSED0 = []


def _no_dialog_run0(cmd, *a, **k):
    text = " ".join(map(str, cmd)) if isinstance(cmd, (list, tuple)) else str(cmd)
    if "filedialog" in text or "askdirectory" in text or ("ryagram_folder_pick" in text and "--com" in text):
        DIALOG_REFUSED0.append(text[:60])
        raise AssertionError("a check tried to open a real file or folder dialog: stub every picker it can reach")
    return _real_run0(cmd, *a, **k)


_sp0.run = _no_dialog_run0
# ---- end guard
import ast
import importlib.util
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if len(sys.argv) < 3:
    raise SystemExit("usage: py -I -B tools/check-merged-page-chrome.py <engine folder, read only> <scratch base folder on D:>")
ENGINE = Path(sys.argv[1]).resolve()
BASE = Path(sys.argv[2]).resolve()
sys.path.insert(0, str(HERE))
FAILED = []


def check(ok, what):
    print(("  ok   " if ok else "  FAIL ") + what)
    if not ok:
        FAILED.append(what)


try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("  FAIL playwright is not installed here: the page walk DID NOT RUN")
    raise SystemExit(1)

spec = importlib.util.spec_from_file_location("desktop_maker", HERE / "desktop_maker.py")
dm = importlib.util.module_from_spec(spec)
sys.modules["desktop_maker"] = dm
spec.loader.exec_module(dm)
import maker_song as ms  # noqa: E402
import ryagram_requests as RQ  # noqa: E402
import ryagram_signin as si  # noqa: E402


def stub_main_text():
    """the stand-in engine's __main__, read from the song wire check (one copy of it in the house)"""
    tree = ast.parse((HERE / "check-maker-song-wire.py").read_text(encoding="utf-8"))
    for n in tree.body:
        if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "STUB_MAIN" for t in n.targets):
            return ast.literal_eval(n.value)
    raise SystemExit("STUB_MAIN not found in check-maker-song-wire.py")


def ffmpeg(*args):
    r = subprocess.run([shutil.which("ffmpeg"), "-v", "error", "-y", *args], capture_output=True)
    assert r.returncode == 0, r.stderr
    return True


PID = "11111111-2222-3333-4444-555555555555"
ROW = {"project_id": PID, "title": "Moon film", "request": {"schema": "ryagram.compilation-request/0", "phrase": "lift-off", "search": "every", "note": "For Friday."}, "sha256": "a" * 64, "updated_at": "2026-10-30T10:00:00Z"}


class FakeAirq:
    def status(self, force=False):
        return {"on": True, "requests": [RQ._clean(ROW)], "message": ""}


class _Bind:
    def __init__(self, p):
        self.path = p


def until(p, js, ms_=60000):
    """poll a page expression (the page's content policy forbids Playwright's string-eval wait_for_function)"""
    end = time.time() + ms_ / 1000
    while time.time() < end:
        if p.evaluate("() => " + js):
            return True
        time.sleep(0.15)
    raise AssertionError("timed out waiting for: " + js)


tmp = Path(tempfile.mkdtemp(prefix="ZZTmerged-chrome-", dir=str(BASE)))
srv = None
try:
    eng = tmp / "engine"
    shutil.copytree(ENGINE / "ryagram", eng / "ryagram", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(ENGINE / "recipes", eng / "recipes")
    (eng / "ryagram" / "local" / "__main__.py").write_text(stub_main_text(), encoding="utf8")
    rec = tmp / "recipes"
    rec.mkdir()
    shutil.copy(eng / "recipes" / "song-mode.json", rec / "song-mode.json")
    media = tmp / "media"
    media.mkdir()
    ffmpeg("-f", "lavfi", "-i", "testsrc=duration=3:size=320x180:rate=10", "-f", "lavfi", "-i", "sine=frequency=330:duration=3", "-t", "3", "-pix_fmt", "yuv420p", "-c:a", "aac", str(media / "walk.mp4"))
    ffmpeg("-f", "lavfi", "-i", "testsrc=duration=3:size=320x180:rate=10", "-f", "lavfi", "-i", "sine=frequency=550:duration=3", "-t", "3", "-pix_fmt", "yuv420p", "-c:a", "aac", str(media / "talk.mp4"))
    ffmpeg("-f", "lavfi", "-i", "sine=frequency=220:duration=12", str(media / "my-song.wav"))
    srv = dm.make_server(eng, rec, tmp / "work", tmp / "films", port=0, token="tok", activity=False, site="https://jxtkfishqfxuptwjzczz.supabase.co/functions/v1/node", signin_store=si.MemoryStore(), approval_hosts=("uselai.com",))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    ms.attach(dm)
    dm.STATE["song_on"] = True
    dm.faster_whisper_missing = lambda: False
    picks = {"videos": [str(media / "walk.mp4"), str(media / "talk.mp4")], "audio": str(media / "my-song.wav")}
    dm.pick_files = lambda multiple: list(picks["videos"])
    ms.pick_audio_file = lambda: picks["audio"]
    ms.pick_folder_dialog = lambda: None
    dm.STATE["search_roots"] = [media]
    dm.STATE["recent_dirs"] = []
    base = f"http://127.0.0.1:{dm.STATE['port']}"
    url = f"{base}/?t=tok"
    errors, outside = [], []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        try:
            ctx = b.new_context(viewport={"width": 1000, "height": 1100})

            def route(r):
                u = r.request.url
                if u.startswith(base) or u.startswith("blob:") or u.startswith("data:"):
                    r.continue_()
                else:
                    outside.append(u)
                    r.abort()
            ctx.route("**/*", route)
            p = ctx.new_page()
            p.on("pageerror", lambda e: errors.append(str(e)))
            p.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)

            # ---- 1  signed out
            print("1  signed out")
            p.goto(url, wait_until="load")
            p.wait_for_function("() => !document.getElementById('signin').hidden", timeout=30000)
            check(p.locator("#modes").is_visible() and p.locator("#mode-btn-compilation").is_visible() and p.locator("#mode-btn-song").is_visible(), "the mode strip is there with both choices, signed out")
            check(p.inner_text("#mode-btn-compilation").strip() == dm.MODE_COMPILATION and p.inner_text("#mode-btn-song").replace("\n", " ").startswith(dm.MODE_SONG), "the choices are named as the page's constants say")
            check(p.get_attribute("#mode-btn-compilation", "aria-checked") == "true" and p.locator("#signin").is_visible() and p.locator("#signin-start").count() == 1 and p.locator("#newreq").is_hidden(), "compilation mode signed out: the sign-in line is shown, and there is no new-compilation form")
            check(p.locator("#manual").is_visible() and p.locator("#song-beta").is_hidden() and p.locator("#mode-song").is_hidden(), "the by-hand recipe is there, and the song section (with its Beta line) is hidden")
            p.screenshot(path=str(BASE / "merged-1-compilation-signed-out.png"), full_page=True)
            p.click("#mode-btn-song")
            p.wait_for_selector("#song-lyrics", timeout=15000)
            check(p.locator("#mode-song").is_visible() and p.locator("#song-beta").inner_text() == dm.MODE_SONG_BETA_LINE and "mode=song" in p.url, "song mode opens signed out (no sign-in asked), shows its Beta line, and the address says so")
            check(p.locator("#signin").is_hidden() and p.locator("#manual").is_hidden() and p.locator("#modes").is_visible(), "the compilation cards step aside; the strip stays")
            p.click("#mode-btn-compilation")
            check(p.locator("#signin").is_visible() and p.locator("#mode-song").is_hidden(), "back to compilation mode: the sign-in line is there again")

            # ---- 2  signed in (the stand-in for the AI's list) and 3  the song
            print("2  signed in, 3  the song")
            dm.STATE["airq"] = FakeAirq()
            p.goto(url, wait_until="load")
            p.wait_for_function("() => !document.getElementById('newreq').hidden && !document.getElementById('airq').hidden", timeout=60000)
            check(p.locator("#newreq-form").is_visible() and "Words to look for" in p.inner_text("#newreq") and "Moon film" in p.inner_text("#airq"), "compilation mode signed in: the new-compilation form and the AI's request card are drawn, as before")
            p.fill("#newreq-phrase", "purple banana")
            p.click("#mode-btn-song")
            p.wait_for_selector("#song-lyrics", timeout=15000)
            check(p.locator("#airq").is_visible() and "Moon film" in p.inner_text("#airq") and p.locator("#newreq").is_hidden(), "in song mode the AI's request card is still shown; the new-compilation form steps aside")
            p.fill("#song-lyrics", "walk and talk together\none more line to sing")
            p.get_by_role("button", name="Choose your videos").click()
            p.wait_for_selector("text=talk.mp4")
            p.get_by_role("button", name="Choose your music").click()
            p.wait_for_selector("text=my-song.wav")
            p.get_by_role("button", name="Plan my song").click()
            p.wait_for_selector("#song-s-board:not([hidden])", timeout=60000)
            check(p.locator("#song-s-board button.chip").count() == 9, "plan with the stand-in engine: the board shows the 9 words")
            p.locator("#song-s-board [data-key='hear-line-1']").click()
            until(p, "document.getElementById('song-player').src.startsWith('blob:')", 15000)
            check("tok" not in p.evaluate("() => document.getElementById('song-player').src"), "Hear this line plays from a blob: address with no token in it (the page allows it)")
            p.screenshot(path=str(BASE / "merged-2-song-board.png"), full_page=True)
            # back and forth: what was typed is still there, the board is not rebuilt
            p.click("#mode-btn-compilation")
            check(p.input_value("#newreq-phrase") == "purple banana" and p.locator("#newreq-form").is_visible() and p.locator("#mode-song").is_hidden(), "back to compilation mode: the words typed there are still there")
            p.click("#mode-btn-song")
            check(p.input_value("#song-lyrics").startswith("walk and talk together") and p.locator("#song-s-board button.chip").count() == 9, "back to song mode: the lyrics and the planned board are still there")
            p.locator("#song-render-bottom").click()
            until(p, "document.getElementById('song-live').textContent.includes('Your film is ready')", 90000)
            until(p, "!!document.getElementById('song-film') && document.getElementById('song-film').src.startsWith('blob:')", 20000)
            fpath = p.locator("#song-film-path").inner_text()
            made = sorted((tmp / "films").glob("song-*.mp4"))
            check(len(made) >= 1 and str(made[-1]) in fpath and p.locator("#song-s-film").is_visible() and p.locator("#song-open-folder").count() == 1 and p.locator("#song-progress").count() == 0, "make the film: the film shows inline under the plan (a blob: address), its path is printed, Open the folder is offered, the progress card is gone")
            p.screenshot(path=str(BASE / "merged-3-song-film.png"), full_page=True)
            p.click("#mode-btn-compilation")
            p.click("#mode-btn-song")
            check(p.locator("#song-film").count() == 1 and p.locator("#song-film-path").inner_text() == fpath, "the film stays in its panel after switching away and back")

            # ---- 4  ids, inline code, errors
            print("4  ids, inline code, errors")
            dupes = p.evaluate("() => { const seen = {}, d = []; for (const e of document.querySelectorAll('[id]')) { if (seen[e.id]) d.push(e.id); seen[e.id] = 1; } return d; }")
            check(dupes == [], f"no id is used twice on the page with the song board in it ({dupes[:4]})")
            inline = p.evaluate("() => ({ scripts: [...document.scripts].filter(s => !s.src).length, styles: document.querySelectorAll('style').length })")
            check(inline == {"scripts": 0, "styles": 0}, f"no inline script and no style element ({inline}); a policy violation would be a console error below")

            # ---- 5  phone width
            print("5  a phone-width window")
            p.set_viewport_size({"width": 375, "height": 800})
            p.wait_for_timeout(400)
            over_song = p.evaluate("() => document.scrollingElement.scrollWidth - document.scrollingElement.clientWidth")
            p.click("#mode-btn-compilation")
            p.wait_for_timeout(300)
            over_comp = p.evaluate("() => document.scrollingElement.scrollWidth - document.scrollingElement.clientWidth")
            heights = p.evaluate("() => [...document.querySelectorAll('#modes button')].map(b => b.getBoundingClientRect().height)")
            check(over_song <= 1 and over_comp <= 1, f"375 px wide: no sideways scroll in song mode ({over_song}) or compilation mode ({over_comp})")
            check(len(heights) == 2 and all(h >= 44 for h in heights), f"375 px wide: the strip's buttons are at least 44 px tall ({heights})")
            p.screenshot(path=str(BASE / "merged-4-phone.png"), full_page=True)
            ctx.close()
        finally:
            b.close()
    check(not errors, f"no page error and no console error in the whole walk ({errors[:2]})")
    check(not outside, f"every request to another host was refused ({len(outside)})")
    check(not TK_HITS0 and not DIALOG_REFUSED0, "no file or folder dialog was reached")
finally:
    if srv is not None:
        srv.shutdown()
    shutil.rmtree(tmp, ignore_errors=True)
print()
print("RESULT: " + ("PASS" if not FAILED else "FAIL"))
sys.exit(1 if FAILED else 0)
