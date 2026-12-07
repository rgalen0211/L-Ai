"""The 'New compilation' box on the desktop maker's page, in REAL Chrome (walk 5 finding A6, CONNECT 12-04).

    py -I tools/check-maker-newreq-chrome.py <a Ryagram folder that has ryagram/local (a kit folder or a checkout)> <scratch base folder on D:>

Starts the real maker in this process (a sign-in object with an empty memory store, never used) with a stand-in for the 'what your AI asked for' read (signed in, one request from the AI, no site, no network), opens the page in Chrome and does what a person does:
the box is there, a press that is not made by a person saves nothing, a real press with words and two folder names saves ONE request that shows under 'Made on this computer' (apart from the AI's one, which
is one line with Details), the folder names are listed with a choice each, no place on this computer is shown, a bad entry says why in plain words, the request is still there after a reload, and the page asks
nothing of any host but 127.0.0.1. The browser and the server are closed at the end; a screenshot is left in the scratch folder."""
import importlib.util
import json
import re
import shutil
import sys
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
ENGINE = Path(sys.argv[1]).resolve()
BASE = Path(sys.argv[2])
FAILED = []


def check(ok, what):
    print(("  ok   " if ok else "  FAIL ") + what)
    if not ok:
        FAILED.append(what)


spec = importlib.util.spec_from_file_location("desktop_maker", HERE / "desktop_maker.py")
dm = importlib.util.module_from_spec(spec)
sys.modules["desktop_maker"] = dm
spec.loader.exec_module(dm)
import ryagram_requests as RQ  # noqa: E402
import ryagram_signin as si  # noqa: E402

PID = "11111111-2222-3333-4444-555555555555"
ROW = {"project_id": PID, "title": "Moon film", "request": {"schema": "ryagram.compilation-request/0", "phrase": "lift-off", "search": "every", "note": "For Friday."}, "sha256": "a" * 64,
       "updated_at": "2026-10-30T10:00:00Z"}


class FakeAirq:
    def status(self, force=False):
        return {"on": True, "requests": [RQ._clean(ROW)], "message": ""}


tmp = Path(tempfile.mkdtemp(prefix="ZZTnewreq-chrome-", dir=str(BASE)))
srv = None
try:
    rec = tmp / "recipes"
    rec.mkdir()
    for n in list((ENGINE / "recipes").glob("*.json"))[:2]:
        shutil.copy(n, rec / n.name)
    videos = tmp / "Videos"
    videos.mkdir()
    srv = dm.make_server(ENGINE, rec, tmp / "work", tmp / "films", port=0, token="tok", activity=False, site="https://jxtkfishqfxuptwjzczz.supabase.co/functions/v1/node", signin_store=si.MemoryStore(), approval_hosts=("uselai.com",))      # the sign-in object is made (it is what builds the runner and the local list) but nothing asks the site: the AI's read is the stand-in below
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    dm.STATE["airq"] = FakeAirq()
    dm.STATE["search_roots"] = [videos]
    dm.STATE["recent_dirs"] = []
    url = f"http://127.0.0.1:{dm.STATE['port']}/?t=tok"
    outside = []
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome")
        pg = b.new_context(viewport={"width": 1100, "height": 1700}).new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("request", lambda r: outside.append(r.url) if not re.match(r"^(http://127\.0\.0\.1:\d+/|data:|blob:)", r.url) else None)
        saves = []
        pg.on("request", lambda r: saves.append(r.post_data) if "/api/local-request-save" in r.url else None)
        pg.goto(url + "#compilations", wait_until="load")
        pg.wait_for_function("() => !document.getElementById('newreq').hidden && !document.getElementById('airq').hidden", timeout=60000)
        text = pg.inner_text("#newreq")
        check("New compilation" in text and "Made and kept on this computer. Nothing is sent." in text and "Words to look for" in text and "Folder names, one on each line" in text, "the box is there, with its words, next to the AI's request")
        check(pg.locator("#newreq-list > li").count() == 0 and not pg.locator("#newreq-h").is_visible(), "nothing is listed under 'Made on this computer' yet")
        # a press the browser did not make itself saves nothing
        pg.fill("#newreq-phrase", "purple banana")
        pg.fill("#newreq-folders", "Holiday Clips\nBirthday Tapes")
        pg.evaluate("() => document.querySelector('#newreq-form button.primary').dispatchEvent(new MouseEvent('click', { bubbles: true }))")
        pg.wait_for_timeout(500)
        check(len(saves) == 0 and pg.locator("#newreq-list > li").count() == 0, "a press made by a script (not by a person) saves nothing and sends nothing")
        # a bad entry says why, in plain words, and keeps what was typed
        pg.fill("#newreq-folders", "C:\\Users\\Ana\\Videos")
        pg.click("#newreq-form button.primary")
        pg.wait_for_function("() => document.getElementById('newreq-msg').textContent.length > 0", timeout=30000)
        check("not a place on this computer" in pg.inner_text("#newreq-msg") or "short name" in pg.inner_text("#newreq-msg"), f"a place typed as a folder is refused in plain words ({pg.inner_text('#newreq-msg')!r})")
        check(pg.locator("#newreq-list > li").count() == 0, "and nothing was kept")
        # a good one
        pg.fill("#newreq-folders", "Holiday Clips\nBirthday Tapes")
        pg.click("#newreq-form button.primary")
        pg.wait_for_function("() => document.querySelectorAll('#newreq-list > li').length === 1", timeout=60000)
        pg.wait_for_function("() => document.querySelector('#newreq-list li .req-row .req-more')", timeout=60000)
        row = pg.inner_text("#newreq-list li .req-row")
        check("A compilation of every time: “purple banana”" in row and row.count("purple banana") == 1, f"the row says what it is, once ({row.replace(chr(10), ' | ')[:90]!r})")
        check("Needs folders" in row and "Plan" in row and "Build" in row and "Details" in row, f"it is ONE compact row with its state and its buttons, like the AI's ({row.replace(chr(10), ' | ')[:90]!r})")
        pg.click("#newreq-list li .req-more")
        pg.wait_for_function("() => !document.querySelector('#newreq-list li .req-details').hidden", timeout=30000)
        li = pg.inner_text("#newreq-list > li")
        check("purple banana" in li and "A compilation of every time" in li, f"ONE request now shows under 'Made on this computer' ({li[:80]!r})")
        check("Holiday Clips" in li and "Birthday Tapes" in li and li.count("Choose where it is") == 2, "behind Details its two folder names are listed, each to be chosen")
        check(not re.search(r"[A-Za-z]:\\|/Users/", li + pg.inner_text("#newreq")), "no place on this computer is shown")
        check(pg.locator("#newreq-phrase").input_value() == "" and pg.locator("#newreq-folders").input_value() == "", "the box is emptied for the next one")
        check("Moon film" in pg.inner_text("#airq") and "purple banana" not in pg.inner_text("#airq"), "the AI's request is still its own list, apart from the one made here")
        pg.screenshot(path=str(tmp / "newreq.png"), full_page=True)
        # a narrow window (a phone-width browser, 420 px): the one-line rows wrap or cut with an ellipsis, nothing runs off the side, every button can still be pressed
        pg.set_viewport_size({"width": 420, "height": 1700})
        pg.wait_for_timeout(500)
        over = pg.evaluate("() => ({ page: document.scrollingElement.scrollWidth - document.scrollingElement.clientWidth, rows: [...document.querySelectorAll('#newreq-list .req-row, #airq-list .req-row')].map(r => r.scrollWidth - r.clientWidth) })")
        check(over["page"] <= 1 and all(x <= 1 for x in over["rows"]), f"in a 420 px wide window nothing runs off the side ({over})")
        boxes = pg.evaluate("() => [...document.querySelectorAll('#newreq-list .req-row button, #airq-list .req-row button')].map(b => { const r = b.getBoundingClientRect(); return [r.left, r.right, r.width, r.height]; })")
        check(bool(boxes) and all(l >= -1 and r <= 421 and w >= 20 and h >= 20 for l, r, w, h in boxes), f"and every button in a row is inside the window and big enough to press ({boxes[:3]})")
        pg.screenshot(path=str(tmp / "newreq-narrow.png"), full_page=True)
        pg.set_viewport_size({"width": 1100, "height": 1700})
        # still there after a reload
        pg.reload(wait_until="load")
        pg.wait_for_function("() => document.querySelectorAll('#newreq-list > li').length === 1", timeout=60000)
        check("purple banana" in pg.inner_text("#newreq-list > li"), "it is still there after a reload (kept on this computer)")
        check(len(saves) == 2 and all(json.loads(s).keys() == {"phrase", "folders", "search"} for s in saves), "the only things sent to the maker's own door were the words, the folder NAMES and the search kind")
        check(not errors, f"no page errors ({errors[:1]})")
        check(not outside, f"nothing was requested from outside 127.0.0.1 ({outside[:2]})")
        b.close()
finally:
    if srv:
        srv.shutdown()
        srv.server_close()
print()
print("RESULT: " + ("FAIL: " + "; ".join(FAILED) if FAILED else "PASS") + f"   (screenshot: {tmp / 'newreq.png'})")
sys.exit(1 if FAILED else 0)
