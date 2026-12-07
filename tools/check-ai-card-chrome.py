"""The "What your AI asked for" card and the "Made on this computer" card in REAL Chrome, with the REAL maker, the REAL request runner and a stand-in engine (FACES 12-06; Ryan's walk of the card).

    py -I -B tools/check-ai-card-chrome.py <a Ryagram folder that has ryagram/local (a kit folder or a checkout)> <scratch base folder on D:>

Three things, each with trusted clicks (playwright's own mouse, so isTrusted is true) while the page's own polling runs:
  A  CLARITY: while a request is Planning the card says in plain words that nothing is made yet (the phrase only as quoted text, never as markup) and that Build unlocks when the plan is ready; the Build
     button is locked and described by that sentence; the "Listening to video i of n" line sits under it; Building has its own different sentence.
  B  DETAILS / HIDE DETAILS on every card and state (not started, needs folders, planning, ready to build, building, done, stopped, a request with no folders): a press held down across the page's
     poll still toggles, the button under the pointer is the same element after a poll, the keyboard focus stays, and what is open stays open when the card is drawn again.
  C  THE SWITCH "Build automatically when the plan is ready": off by default, remembered on this computer, only a person's press turns it on, never on a song request's card, one automatic Build for
     a plan that was made with it on, none with it off, none when it is turned on after the plan is ready, nothing about it sent anywhere.
The engine is a stand-in (a draft and a film made of a few bytes; no speech model, no ffmpeg, no network). Everything named here is invented. The browser and the server are closed at the end."""
import importlib.util
import io
import json
import re
import shutil
import sys
import tempfile
import threading
import time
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

PID = "11111111-2222-3333-4444-555555555555"       # a plain compilation from the AI, two folders
PID_NF = "22222222-2222-3333-4444-555555555555"    # a plain request with no folder to choose (only a note behind Details)
SONG_PID = "99999999-8888-7777-6666-555555555555"  # a SONG request: its own card, never the switch
SHA = "ab" * 32
NAMES = ["Holiday Clips", "Birthday Tapes"]
FILES = ["a.mp4", "b.mp4"]
PHRASE = "purple banana"
BASE_REQ = {"schema": "ryagram.compilation-request/0", "search": "every", "song": False, "clean_cuts": False, "rules": []}
HELP = "usage: ryagram.local draft-request [--report-file REPORT_FILE] [--project PROJECT] [--preview] [--request-sha256 HEX] [--progress-file FILE] request"
PLAN_SAYS = "Planning: Ryagram is listening to your videos to find every “" + PHRASE + "”. Nothing is made yet. You'll see the moments it found, then press Build."
HINT = "Build unlocks when the plan is ready."
BUILD_SAYS = "Building: Ryagram is making your film on this computer now."
SWITCH = "Build automatically when the plan is ready"
SWITCH_ON = "This will build as soon as the plan is ready."
READY_AUTO = "This plan is already ready, so press Build yourself."


class FakeSignIn:
    def __init__(self):
        self.calls = []

    def status(self):
        return {"state": "signed_in"}

    def api(self, method, route, body):
        if route == RQ.ROUTE:
            rows = [("Moon film", PID, {**BASE_REQ, "phrase": PHRASE, "folders": NAMES, "note": "For Friday."}, SHA),
                    ("Quiet one", PID_NF, {**BASE_REQ, "phrase": "orange door", "folders": [], "note": "Nothing to choose here."}, "cd" * 32),
                    ("A song", SONG_PID, {**BASE_REQ, "song": True, "phrase": "la la la", "folders": ["Songs"]}, "ef" * 32)]
            return 200, {"requests": [{"project_id": p, "title": t, "request": r, "sha256": s, "updated_at": "2026-12-06T10:00:00Z"} for t, p, r, s in rows]}
        self.calls.append((method, route, json.loads(json.dumps(body))))
        return 200, {"run_id": len(self.calls)}


class GateProc:
    """An engine process that runs until its gate is opened, then ends with rc."""

    def __init__(self, gate, rc, out=""):
        self.gate, self.rc, self.returncode = gate, rc, None
        self.stdout, self.stderr = io.StringIO(out), io.StringIO("")

    def poll(self):
        if self.returncode is None and self.gate.is_set():
            self.returncode = self.rc
        return self.returncode

    def kill(self):
        self.returncode = -9


class Engine:
    """The stand-in engine: what Plan and Build do, and how long they take (the test opens the gates)."""

    def __init__(self):
        self.calls, self.mode, self.gate, self.progress_file, self.places = [], "ok", threading.Event(), None, 6
        self.gate.set()

    def hold(self):
        self.gate = threading.Event()

    def release(self):
        self.gate.set()

    def progress(self, **d):
        with open(self.progress_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(d) + "\n")

    def __call__(self, cmd, **kw):
        arg = lambda flag: next(c[len(flag) + 1:] for c in cmd if c.startswith(flag + "="))      # noqa: E731
        if "draft-request" in cmd:
            self.calls.append("plan")
            if self.mode == "fail":
                return GateProc(self.gate, 1)
            n = self.places
            clips = [{"file_name": NAMES[i % 2] + "/" + FILES[i % 2], "in_s": 2.0 + i * 5, "out_s": 4.0 + i * 5, "text": PHRASE} for i in range(n)]
            edit = {"schema": "ryagram.edit/0", "mode": "compilation", "clips": clips, "effects": {"padding": {"lead_ms": 120, "trail_ms": 160}}}
            Path(arg("--out")).write_text(json.dumps({"schema": "ryagram.request-draft/0", "found": n, "edit": edit}), encoding="utf-8")
            Path(arg("--report-file")).write_text(json.dumps({"project_id": arg("--project"), "request_sha256": "cd" * 32, "state": "done", "matches": n, "clips": n, "film_seconds": 9.0, "error_code": None}) + "\n", encoding="utf-8")
            self.progress_file = arg("--progress-file")
            self.progress(phase="listening", file_index=1, file_count=3, file_name="Clip_1.mp4", file_percent=20, percent=10)
            return GateProc(self.gate, 0)
        if "build-edit" in cmd:
            self.calls.append("build")
            Path(arg("--out")).write_bytes(b"film")
            return GateProc(self.gate, 0, "built x.mp4 (9.0 s) from 6 clip(s); receipt beside it\n")
        raise AssertionError("unexpected command " + " ".join(cmd[:4]))


def until(fn, secs=40.0, step=0.1):
    end = time.time() + secs
    while time.time() < end:
        if fn():
            return True
        time.sleep(step)
    return fn()


tmp = Path(tempfile.mkdtemp(prefix="ZZTaicard-", dir=str(BASE)))
srv = None
try:
    rec = tmp / "recipes"
    rec.mkdir()
    for n in list((ENGINE / "recipes").glob("*.json"))[:2]:
        shutil.copy(n, rec / n.name)
    videos = tmp / "Videos"
    videos.mkdir()
    srv = dm.make_server(ENGINE, rec, tmp / "work", tmp / "films", port=0, token="tok", activity=False, site="https://jxtkfishqfxuptwjzczz.supabase.co/functions/v1/node", signin_store=si.MemoryStore(), approval_hosts=("uselai.com",))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    fake = FakeSignIn()
    airq = RQ.AiRequests(fake)
    airq.status(force=True)
    run = dm.STATE["runner"]
    eng = Engine()
    run.airq, run.signin, run.popen, run._probe = airq, fake, eng, (lambda: (0, HELP))
    dm.STATE["songrunner"].airq = airq      # the song card reads the same stand-in list
    run.kill = lambda p: p.kill()
    run.poll_s, run.reap_s = 0.05, 0.05
    dm.STATE["airq"] = airq
    dm.STATE["search_roots"] = [videos]
    dm.STATE["recent_dirs"] = []
    for nm in NAMES:
        d = tmp / "Users" / "Ana" / ("Private_" + nm.replace(" ", "_"))
        d.mkdir(parents=True, exist_ok=True)
        for f in FILES:
            (d / f).write_bytes(b"not a real video")
        run.folders.set(PID, nm, d)
    url = f"http://127.0.0.1:{dm.STATE['port']}/?t=tok"
    settings_file = tmp / "work" / RQ.SETTINGS_NAME
    outside, posts, errors = [], [], []
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome")
        pg = b.new_context(viewport={"width": 1100, "height": 2400}).new_page()
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("request", lambda r: outside.append(r.url) if not re.match(r"^(http://127\.0\.0\.1:\d+/|data:|blob:)", r.url) else None)
        pg.on("request", lambda r: posts.append((r.url.split("/api/")[-1].split("?")[0], r.post_data)) if r.method == "POST" else None)
        def waitf(expr, arg=None, timeout=30000):
            """A wait that never crashes the check: a timeout is a FAIL line of its own."""
            try:
                pg.wait_for_function(expr, arg=arg, timeout=timeout)
                return True
            except Exception:  # noqa: BLE001
                check(False, "waited for the page to show: " + expr[:90])
                return False

        pg.goto(url + "#compilations", wait_until="load")
        waitf("() => !document.getElementById('airq').hidden && document.querySelectorAll('#airq-list > li').length >= 3", timeout=60000)
        waitf("() => !document.getElementById('newreq').hidden", timeout=60000)
        AI = '#airq-list > li:has-text("' + PHRASE + '")'
        NF = '#airq-list > li:has-text("orange door")'
        SONG = '#airq-list > li:has-text("A song film")'
        # a request written here (kept on this computer): its folders are not chosen, so it "Needs folders"
        pg.fill("#newreq-phrase", "silver spoon")
        pg.fill("#newreq-folders", "Wedding Reels")
        pg.click("#newreq-form button.primary")
        waitf("() => document.querySelectorAll('#newreq-list > li').length === 1", timeout=60000)
        LOC = '#newreq-list > li:has-text("silver spoon")'
        local_id = dm.STATE["local"].listing()[0]["project_id"]
        waitf("() => document.querySelector('#newreq-list li .req-state')", timeout=60000)

        def text(sel):
            return pg.locator(sel).first.inner_text() if pg.locator(sel).count() else ""

        dm.pick_folder_path = lambda: ""      # the operating system's own folder window is never opened by this check
        dm._request_model_problem = lambda model: None      # the listening model is not what is tried here: Plan's own press, door and runner are

        def press_plan(card):
            pg.locator(card + " .req-btns button", has_text="Plan").first.click()

        def state_of(card):
            return pg.locator(card + " .req-state").first.inner_text()

        def wait_state(card_phrase, word, secs=40):
            try:
                waitf("(a) => { const l = [...document.querySelectorAll('#airq-list > li, #newreq-list > li')].find(x => x.querySelector('.req-sum') && x.querySelector('.req-sum').textContent.includes(a[0])); const e = l && l.querySelector('.req-state'); return !!e && e.textContent === a[1]; }", arg=[card_phrase, word], timeout=secs * 1000)
            except Exception:
                pass
            got = state_of(CARD[card_phrase])
            if got != word:
                print(f"   (waited for {word!r} on the {card_phrase!r} card, it says {got!r}; runner: {run.status()}; engine: {eng.calls})")
            return got == word

        CARD = {PHRASE: AI, "silver spoon": LOC, "orange door": NF}

        def toggle_by_press(card, hold_ms=0):
            """A person's press on Details / Hide details: mouse down, held for hold_ms (the page's poll runs meanwhile), mouse up. Returns the label before and after."""
            btn = pg.locator(card + " .req-more").first
            btn.scroll_into_view_if_needed()
            before = btn.inner_text()
            box = btn.bounding_box()
            pg.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
            pg.mouse.down()
            if hold_ms:
                pg.wait_for_timeout(hold_ms)
            pg.mouse.up()
            pg.wait_for_timeout(250)
            return before, pg.locator(card + " .req-more").first.inner_text()

        def details_hidden(card):
            return pg.locator(card + " .req-details").first.evaluate("n => n.hidden")

        GEO = {}

        def geom(card):
            """Where the Details button sits in its card: distance from the card's right edge, from the card's top, and its width."""
            c = pg.locator(card).first.bounding_box()
            b = pg.locator(card + " .req-more").first.bounding_box()
            return (round(c["x"] + c["width"] - (b["x"] + b["width"])), round(b["y"] - c["y"]), round(b["width"]))

        def same_geom(a, b):
            return all(abs(x - y) <= 2 for x, y in zip(a, b))

        def geom_check(label, card, group):
            """The ONE toggle is in the same spot with the same width folded and open, and (within the group) in every state and on every card."""
            pg.locator(card + " .req-more").first.evaluate("n => n.scrollIntoView({ block: 'center' })")
            pg.wait_for_timeout(150)
            g1 = geom(card)
            lab1 = pg.locator(card + " .req-more").first.inner_text()
            toggle_by_press(card)
            g2 = geom(card)
            lab2 = pg.locator(card + " .req-more").first.inner_text()
            toggle_by_press(card)
            check(same_geom(g1, g2) and lab1 != lab2 and {lab1, lab2} == {"Details", "Hide details"}, f"{label}: the Details button is in the same spot with the same width folded and open ({lab1!r} {g1} / {lab2!r} {g2})")
            GEO.setdefault(group, []).append((label, g1))

        def geom_group(group):
            rows = GEO.get(group, [])
            ok = bool(rows) and all(same_geom(g, rows[0][1]) for _l, g in rows)
            check(ok, f"{group}: the button is at the top right, same spot and width on every card and state ({len(rows)} measured: {rows[0][1] if rows else None}; odd ones: {[(l, g) for l, g in rows if rows and not same_geom(g, rows[0][1])][:2]})")

        def full_cycle(card, label, hold_ms=0, fresh=True):
            """Open then close Details on one card in its present state, with a press that is held for hold_ms across the page's poll (when the card is polling)."""
            if not details_hidden(card):
                toggle_by_press(card)
            pg.locator(card + " .req-more").first.evaluate("n => { n.__mark = 7; }")
            a0, a1 = toggle_by_press(card, hold_ms)
            same = pg.locator(card + " .req-more").first.evaluate("n => n.__mark === 7") if hold_ms else True
            opened = (a0, a1) == ("Details", "Hide details") and not details_hidden(card)
            b0, b1 = toggle_by_press(card, hold_ms)
            closed = (b0, b1) == ("Hide details", "Details") and details_hidden(card)
            check(opened, f"{label}: a press on Details opens it ({a0!r} -> {a1!r}), held {hold_ms} ms across the page's poll")
            check(closed, f"{label}: a press on Hide details hides it again ({b0!r} -> {b1!r}), held {hold_ms} ms across the page's poll")
            if hold_ms:
                check(same, f"{label}: the button under the pointer was still the same button after the page's poll")

        # ============================================================ B (first half): every state of the AI card, not started .. building .. done .. stopped
        print("B. Details and Hide details, every card and state")
        check(state_of(AI) == "Not started", f"the AI's request is Not started ({state_of(AI)!r})")
        full_cycle(AI, "AI card, not started")
        geom_check("AI card, not started", AI, "airq")
        full_cycle(NF, "AI request with no folders to choose")
        geom_check("AI request with no folders to choose", NF, "airq")
        check(state_of(LOC) == "Needs folders", f"the request written here Needs folders ({state_of(LOC)!r})")
        full_cycle(LOC, "made-here card, needs folders")
        geom_check("made-here card, needs folders", LOC, "newreq")
        check(pg.locator(SONG + " .req-more").count() == 1 and pg.locator(SONG + " .req-more").first.inner_text() == "Hide details", "the song card has ONE Details button, and its choices are open to begin with")
        check(pg.locator(SONG + " .req-row > .req-more").count() == 1, "it sits in the card header, like the plain card's")
        toggle_by_press(SONG)
        check(details_hidden(SONG) and not pg.locator("#song-rights-" + SONG_PID).is_visible() and pg.locator(SONG + " .req-more").first.inner_text() == "Details", "song card: Hide details folds the folders, the song and the right-to-use tick away")
        geom_check("song card", SONG, "airq")
        toggle_by_press(SONG)
        check(not details_hidden(SONG) and pg.locator("#song-rights-" + SONG_PID).is_visible(), "song card: Details brings them back")

        # ============================================================ A: Planning
        print("A. Planning says so")
        eng.hold()
        eng.mode = "ok"
        press_plan(AI)
        check(wait_state(PHRASE, "Planning"), "the card says Planning")
        waitf("(a) => { const l = [...document.querySelectorAll('#airq-list > li')].find(x => x.textContent.includes(a)); return l && l.querySelector('.phase-says'); }", arg=PHRASE, timeout=20000)
        says = text(AI + " .phase-says")
        check(says == PLAN_SAYS, f"while Planning the card says what is happening, in plain words ({says!r})")
        hint = pg.locator(AI + " .build-hint").first
        check(hint.is_visible() and hint.inner_text() == HINT, "Build unlocks when the plan is ready. is VISIBLE text under the sentence")
        bbtn = pg.locator(AI + " .req-btns button", has_text="Build").first
        did = bbtn.get_attribute("aria-describedby")
        check(bbtn.is_disabled() and did and did == hint.get_attribute("id"), f"Build is locked and described by that sentence (aria-describedby={did!r})")
        waitf("(a) => { const l = [...document.querySelectorAll('#airq-list > li')].find(x => x.textContent.includes(a)); return l && l.querySelector('.progress-head') && l.querySelector('.progress-head').textContent.includes('Listening to video 1 of 3'); }", arg=PHRASE, timeout=20000)
        top_says = pg.locator(AI + " .phase-says").first.bounding_box()["y"]
        top_prog = pg.locator(AI + " .progress-head").first.bounding_box()["y"]
        check(top_says < top_prog, "the 'Listening to video 1 of 3' line stays, under the Planning sentence")
        check(pg.locator(AI + " .phase-says b, " + AI + " .phase-says i").count() == 0, "the sentence is plain text")
        check(pg.locator(AI + " .phase-says").first.get_attribute("role") == "status", "a screen reader is told in the quiet status line")
        # B: planning state
        pg.screenshot(path=str(tmp / "planning.png"), full_page=True)
        eng.progress(phase="listening", file_index=1, file_count=3, file_name="Clip_1.mp4", file_percent=60, percent=20)
        pg.locator(AI + " .req-more").first.evaluate("n => { n.__mark = 9; }")
        pg.wait_for_timeout(5200)
        check(pg.locator(AI + " .req-more").first.evaluate("n => n.__mark === 9"), "the card is not drawn again at every poll (the very same Details button after two polls, the progress having moved)")
        full_cycle(AI, "AI card, planning", hold_ms=2600)
        geom_check("AI card, planning", AI, "airq")
        # a held press across polls, while the progress keeps moving, and the open state survives
        toggle_by_press(AI)
        check(not details_hidden(AI), "Details is open while Planning")
        pg.locator(AI + " .req-more").first.focus()
        eng.progress(phase="listening", file_index=2, file_count=3, file_name="Clip_2.mp4", file_percent=10, percent=40)
        waitf("(a) => { const l = [...document.querySelectorAll('#airq-list > li')].find(x => x.textContent.includes(a)); return l && l.querySelector('.progress-head').textContent.includes('video 2 of 3'); }", arg=PHRASE, timeout=20000)
        pg.wait_for_timeout(2500)
        check(pg.evaluate("() => document.activeElement && document.activeElement.classList.contains('req-more')"), "the key a person is on (Details) keeps the keyboard focus while the page asks again")
        check(pg.locator(AI + " .req-more").first.inner_text() == "Hide details" and not details_hidden(AI), "the progress moved on (video 2 of 3) and Details stayed open")
        # the press on Hide details is held down while the plan finishes (the card changes under the pointer): it still counts when it is let go
        btn = pg.locator(AI + " .req-more").first
        box = btn.bounding_box()
        pg.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        pg.mouse.down()
        eng.release()
        until(lambda: run.status().get("state") == "drafted", 30)
        pg.wait_for_timeout(3500)
        pg.mouse.up()
        pg.wait_for_timeout(500)
        check(wait_state(PHRASE, "Ready to build"), "the plan finishes: Ready to build")
        check(pg.locator(AI + " .req-more").first.inner_text() == "Details" and details_hidden(AI), "a press on Hide details held down while the plan finished (the state changed under the pointer) still hides it")
        check(pg.locator(AI + " .phase-says").count() == 0 and pg.locator(AI + " .build-hint").count() == 0, "the Planning sentence and the lock sentence are gone")
        check(pg.locator(AI + " .req-btns button", has_text="Build").first.is_enabled(), "Build is unlocked")
        full_cycle(AI, "AI card, ready to build")
        geom_check("AI card, ready to build", AI, "airq")

        # ============================================================ Building
        print("A/B. Building")
        eng.hold()
        toggle_by_press(AI)
        check(not details_hidden(AI), "Details opened before Build")
        pg.locator(AI + " .req-btns button", has_text="Build").first.click()
        check(wait_state(PHRASE, "Building"), "the person's press of Build: the card says Building")
        check(not details_hidden(AI) and pg.locator(AI + " .req-more").first.inner_text() == "Hide details", "Details, opened before Build, is still open after the card was drawn again (Ready to build -> Building)")
        waitf("(a) => { const l = [...document.querySelectorAll('#airq-list > li')].find(x => x.textContent.includes(a)); return l && l.querySelector('.phase-says'); }", arg=PHRASE, timeout=20000)
        bsays = text(AI + " .phase-says")
        check(bsays == BUILD_SAYS and "Planning" not in bsays and pg.locator(AI + " .build-hint").count() == 0, f"Building has its own sentence, never the Planning one ({bsays!r})")
        check("Listening to video" not in text(AI), "and no 'Listening to video' line while Building")
        full_cycle(AI, "AI card, building", hold_ms=2600)
        geom_check("AI card, building", AI, "airq")
        toggle_by_press(AI)
        eng.release()
        check(wait_state(PHRASE, "Done"), "the film is made: Done")
        check(not details_hidden(AI), "and Details is still open when it is Done")
        full_cycle(AI, "AI card, done")
        geom_check("AI card, done", AI, "airq")
        check(pg.locator(AI + " .phase-says").count() == 0, "no sentence about Planning or Building once Done")

        # ============================================================ Stopped
        eng.mode = "fail"
        press_plan(AI)
        check(wait_state(PHRASE, "Stopped"), "a plan that failed: Stopped")
        full_cycle(AI, "AI card, stopped")
        geom_check("AI card, stopped", AI, "airq")
        eng.mode = "ok"

        # ============================================================ B: the made-here card keeps Details open when the list is drawn again
        toggle_by_press(LOC)
        check(not details_hidden(LOC), "made-here card: Details opened")
        pg.fill("#newreq-phrase", "golden ticket")
        pg.fill("#newreq-folders", "Birthday Tapes")
        pg.click("#newreq-form button.primary")
        waitf("() => document.querySelectorAll('#newreq-list > li').length === 2", timeout=60000)
        pg.wait_for_timeout(500)
        check(not details_hidden(LOC) and pg.locator(LOC + " .req-more").first.inner_text() == "Hide details", "made-here card: Details stays open when another request is saved and the list is drawn again")
        toggle_by_press(LOC)
        check(details_hidden(LOC), "made-here card: and it can be hidden")
        # the same on a made-here card that is Planning (a folder chosen for it first)
        d = tmp / "Users" / "Ana" / "Private_Wedding_Reels"
        d.mkdir(parents=True, exist_ok=True)
        for f in FILES:
            (d / f).write_bytes(b"not a real video")
        run.folders.set(local_id, "Wedding Reels", d)
        pg.reload(wait_until="load")
        waitf("() => document.querySelectorAll('#newreq-list > li').length === 2 && document.querySelector('#newreq-list .req-state')", timeout=60000)
        eng.hold()
        press_plan(LOC)
        check(wait_state("silver spoon", "Planning"), "the request written here is Planning")
        waitf("() => [...document.querySelectorAll('#newreq-list > li')].some(l => l.textContent.includes('silver spoon') && l.querySelector('.phase-says'))", timeout=20000)
        lsays = text(LOC + " .phase-says")
        check(lsays == PLAN_SAYS.replace(PHRASE, "silver spoon"), f"the made-here card says the same ({lsays!r})")
        pg.wait_for_timeout(3000)
        full_cycle(LOC, "made-here card, planning", hold_ms=2600)
        geom_check("made-here card, planning", LOC, "newreq")
        eng.release()
        check(wait_state("silver spoon", "Ready to build"), "made-here card: Ready to build")
        run.cancel()
        run.join(10)

        # ============================================================ A: the phrase is only ever text, and no phrase drops the clause
        print("A. the phrase as quoted text; no phrase")
        mocks = {"phrase": "<i>x</i> & \"q\" <img src=x onerror=window.__pwned=1>"}

        def route_list(r):
            row = json.loads(json.dumps({"on": True, "message": "", "requests": [{"project_id": PID, "title": "", "phrase": mocks["phrase"], "mode": "phrase", "search": "every", "note": "", "updated_at": "", "folders": NAMES, "sha256": SHA}], "local": []}))
            r.fulfill(status=200, content_type="application/json", body=json.dumps(row))

        def route_run(r):
            run_ = {"state": "planning", "project_id": PID, "progress": {"headline": "Listening to video 1 of 3", "files": 3, "detail": "", "overall": 10, "file_pct": 20}}
            r.fulfill(status=200, content_type="application/json", body=json.dumps({"folders": [{"name": n, "chosen": True} for n in NAMES], "run": run_, "hole": {"available": False}, "auto": {"available": True, "on": False, "label": SWITCH, "note": ""}}))
        pg2 = b.new_context(viewport={"width": 1100, "height": 1800}).new_page()
        pg2.route("**/api/ai-requests", route_list)
        pg2.route("**/api/request-run?*", route_run)
        pg2.goto(url + "#compilations", wait_until="load")
        pg2.wait_for_function("() => document.querySelector('#airq-list .phase-says')", timeout=30000)
        s2 = pg2.inner_text("#airq-list .phase-says")
        check(s2 == "Planning: Ryagram is listening to your videos to find every “" + mocks["phrase"] + "”. Nothing is made yet. You'll see the moments it found, then press Build.", f"a phrase with markup in it is shown as quoted text ({s2[:70]!r})")
        check(pg2.locator("#airq-list .phase-says i, #airq-list .phase-says img").count() == 0 and pg2.evaluate("() => window.__pwned === undefined"), "no markup in it was made into elements or run")
        mocks["phrase"] = ""
        pg2.reload(wait_until="load")
        try:
            pg2.wait_for_function("() => document.querySelector('#airq-list .phase-says')", timeout=30000)
        except Exception:
            pass
        s3 = pg2.inner_text("#airq-list .phase-says") if pg2.locator("#airq-list .phase-says").count() else ""
        check(s3 == "Planning: Ryagram is listening to your videos. Nothing is made yet. You'll see the moments it found, then press Build.", f"with no phrase the quoted clause is dropped ({s3[:80]!r})")
        pg2.context.close()

        # ============================================================ C: the switch
        print("C. Build automatically when the plan is ready")
        check(pg.locator(AI + " label.logswitch", has_text=SWITCH).count() == 1 and pg.locator(AI + " .auto-build label").first.inner_text().strip() == SWITCH, "the switch is on the AI's compilation card, with exactly its words")
        check(pg.locator(LOC + " .auto-build label").first.inner_text().strip() == SWITCH, "and on the card of a request written here")
        check(pg.locator(NF + " .auto-build").count() == 0, "a request with no folders has no Plan, so no switch")
        check(pg.locator(SONG + " .auto-build").count() == 0 and "Build automatically" not in text(SONG) and pg.locator("#auto-" + SONG_PID).count() == 0, "a SONG request's card has no such switch (song films are built only on the person's own press)")
        sw = pg.locator("#auto-" + PID)
        check(not sw.is_checked() and pg.locator(AI + " .auto-note").count() == 0, "it is OFF by default, with no sentence")
        check(sw.get_attribute("id") and pg.locator("label[for='auto-" + PID + "']").count() == 1, "the label is tied to the check box")
        # a press the browser did not make itself does nothing
        before = len(posts)
        pg.evaluate("(id) => { const b = document.getElementById(id); b.checked = true; b.dispatchEvent(new Event('change', { bubbles: true })); }", "auto-" + PID)
        pg.wait_for_timeout(600)
        check(not any(p[0] == "request-auto-build" for p in posts[before:]) and not settings_file.exists() or "auto_build" not in settings_file.read_text(encoding="utf-8"), "a script's change (not a person's press) sends and saves nothing")
        pg.reload(wait_until="load")
        waitf("() => document.querySelector('#auto-" + PID + "')", timeout=30000)
        pg.locator("#auto-" + PID).click()
        waitf("() => document.querySelector('#airq-list .auto-note')", timeout=20000)
        check(pg.locator("#auto-" + PID).is_checked() and text(AI + " .auto-note") == SWITCH_ON, f"a person's press turns it on, and the card says so ({text(AI + ' .auto-note')!r})")
        check(PID in settings_file.read_text(encoding="utf-8") and "auto_build" in settings_file.read_text(encoding="utf-8"), "it is remembered in the app's own settings file on this computer")
        pg.reload(wait_until="load")
        waitf("() => document.querySelector('#auto-" + PID + "')", timeout=30000)
        check(pg.locator("#auto-" + PID).is_checked() and not pg.locator("#auto-" + SONG_PID).count(), "after a reload it is still on for that request only")
        # plan with it on: the app builds, once
        eng.calls.clear()
        eng.hold()
        press_plan(AI)
        check(wait_state(PHRASE, "Planning") and text(AI + " .auto-note") == SWITCH_ON, "while Planning with the switch on the card says: This will build as soon as the plan is ready.")
        n_req = len([p for p in posts if p[0] == "request-build"])
        eng.release()
        check(until(lambda: eng.calls.count("build") == 1, 40), f"the plan finished and the app started the Build itself ({eng.calls})")
        check(wait_state(PHRASE, "Building") or wait_state(PHRASE, "Done"), "the card shows it building")
        eng.hold()
        eng.release()
        check(wait_state(PHRASE, "Done"), "and the film is Done")
        waitf("(a) => { const l = [...document.querySelectorAll('#airq-list > li')].find(x => x.textContent.includes(a)); const c = l && l.querySelector('.calibrate-card'); return !!c && !c.hidden && c.offsetHeight > 0; }", arg=PHRASE, timeout=20000)
        cc = pg.locator(AI + " .calibrate-card").first
        if not (cc.count() and cc.is_visible()):
            print("   (the match list's own answer:", pg.evaluate("async (p) => { const r = await fetch('/api/calibrate?project=' + p, { headers: { 'X-Maker-Token': 'tok' } }); return r.status + ' ' + (await r.text()).slice(0, 300); }", PID), ")")
        check(details_hidden(AI) and cc.is_visible() and "Check each match" in cc.inner_text(), "after an AUTOMATIC build the list of matches (the same 'Check each match' box) shows by itself, with Details folded")
        check(text(AI + " .review-note") == "This film was built automatically. The matches it used are listed below, so you can check them now.", f"and a line says why it is there ({text(AI + ' .review-note')!r})")
        check(pg.locator(AI + " .calibrate-card .calibrate-row").count() >= 1, "it lists the matches (one row each)")
        pg.wait_for_timeout(6000)
        autos = [p for p in posts[:] if p[0] == "request-build" and p[1] and json.loads(p[1]).get("auto") is True]
        check(eng.calls.count("build") == 1 and len([p for p in posts if p[0] == "request-build"]) - n_req == 1 and len(autos) >= 1, f"exactly ONE build for that plan, one automatic request ({eng.calls}, {len(autos)} auto asks in all)")
        check(sorted(json.loads(autos[-1][1])) == ["auto", "project_id"], "the automatic ask carries only the project id and auto")
        # a new plan with the switch still on: its own one automatic Build
        eng.hold()
        press_plan(AI)
        wait_state(PHRASE, "Planning")
        eng.release()
        check(until(lambda: eng.calls.count("build") == 2, 40), f"a NEW plan with the switch still on is built by itself once more ({eng.calls})")
        eng.hold()
        eng.release()
        wait_state(PHRASE, "Done")
        pg.wait_for_timeout(4000)
        check(eng.calls.count("build") == 2, "and still only one build per plan")
        # off: a plan waits for the person
        pg.locator("#auto-" + PID).click()
        waitf("() => !document.querySelector('#auto-" + PID + "').checked && !document.querySelector('#airq-list .auto-note')", timeout=20000)
        check(PID not in settings_file.read_text(encoding="utf-8"), "turned off: forgotten in the settings file")
        eng.calls.clear()
        n_posts_off = len(posts)
        eng.hold()
        press_plan(AI)
        wait_state(PHRASE, "Planning")
        eng.release()
        check(wait_state(PHRASE, "Ready to build"), "with the switch off the plan is Ready to build")
        pg.wait_for_timeout(6000)
        check(eng.calls.count("build") == 0 and state_of(AI) == "Ready to build", "and nothing is built until the person presses Build (6 s later still waiting)")
        check(not [p for p in posts[n_posts_off:] if p[0] == "request-build"], "the page asked for no automatic Build (nor any Build) while the switch was off")
        # turned on AFTER the plan is ready: no retroactive Build
        pg.locator("#auto-" + PID).click()
        waitf("() => document.querySelector('#airq-list .auto-note')", timeout=20000)
        check(text(AI + " .auto-note") == READY_AUTO, f"turned on after the plan is ready, the card says the plan is ready and the person presses Build ({text(AI + ' .auto-note')!r})")
        pg.wait_for_timeout(6000)
        check(eng.calls.count("build") == 0 and state_of(AI) == "Ready to build", "no build fired by itself for the plan that was already ready")
        eng.hold()
        pg.locator(AI + " .req-btns button", has_text="Build").first.click()
        check(until(lambda: eng.calls.count("build") == 1, 30), "the person's own press of Build builds it")
        eng.release()
        wait_state(PHRASE, "Done")
        pg.wait_for_timeout(1500)
        check(pg.locator(AI + " .review-note").count() == 0 and not pg.locator(AI + " .calibrate-card").first.is_visible(), "after a build the person pressed themselves the list stays behind Details as before (it is for automatic builds)")
        # the request written here has the switch too (own id, own memory)
        pg.locator("#auto-" + local_id).click()
        waitf("(l) => [...document.querySelectorAll('#newreq-list > li')].some(x => x.textContent.includes('silver spoon') && x.querySelector('.auto-note'))", arg=local_id, timeout=20000)
        eng.calls.clear()
        eng.hold()
        press_plan(LOC)
        wait_state("silver spoon", "Planning")
        eng.release()
        check(until(lambda: eng.calls.count("build") == 1, 40), "a request written here with the switch on is built by itself once its plan is ready")
        eng.hold()
        eng.release()
        wait_state("silver spoon", "Done")
        # the song door
        bad = pg.evaluate("async (pid) => { const r = await fetch('/api/request-auto-build', { method: 'POST', headers: { 'X-Maker-Token': 'tok', 'Content-Type': 'application/json' }, body: JSON.stringify({ project_id: pid, on: true }) }); return r.status; }", SONG_PID)
        check(bad == 400 and SONG_PID not in settings_file.read_text(encoding="utf-8"), "the app's door refuses the switch for the song request (400)")
        check(eng.calls.count("plan") == 1, "no song plan was ever started (only the one made-here plan ran)")
        # network
        autoposts = [p for p in posts if p[0] == "request-auto-build"]
        check(bool(autoposts) and all(sorted(json.loads(p[1])) == ["on", "project_id"] for p in autoposts), "the only thing sent about the switch is its own door on this computer: the project id and on/off")
        check(not outside, f"nothing was requested from outside 127.0.0.1 ({outside[:2]})")
        check(not [c for c in fake.calls if "auto" in json.dumps(c).lower()], "the site was told nothing about the switch")
        check(not errors, f"no page errors ({errors[:1]})")
        for g in ("airq", "newreq"):
            geom_group(g)
        pg.set_viewport_size({"width": 390, "height": 2400})
        pg.wait_for_timeout(800)
        pg.locator("#auto-" + PID).click()
        pg.wait_for_function("() => !document.querySelector('#auto-" + PID + "').checked", timeout=20000)
        geom_check("phone: AI card, done", AI, "airq390")
        geom_check("phone: request with no folders", NF, "airq390")
        geom_check("phone: song card", SONG, "airq390")
        geom_check("phone: made-here card", LOC, "newreq390")
        eng.hold()
        press_plan(AI)
        wait_state(PHRASE, "Planning")
        geom_check("phone: AI card, planning", AI, "airq390")
        eng.release()
        wait_state(PHRASE, "Ready to build")
        geom_check("phone: AI card, ready to build", AI, "airq390")
        eng.hold()
        pg.locator(AI + " .req-btns button", has_text="Build").first.click()
        wait_state(PHRASE, "Building")
        geom_check("phone: AI card, building", AI, "airq390")
        eng.release()
        wait_state(PHRASE, "Done")
        geom_check("phone: AI card, done again", AI, "airq390")
        eng.mode = "fail"
        press_plan(AI)
        wait_state(PHRASE, "Stopped")
        geom_check("phone: AI card, stopped", AI, "airq390")
        for g in ("airq390", "newreq390"):
            geom_group(g)
        over = pg.evaluate("() => [...document.querySelectorAll('#airq-list .req-row, #newreq-list .req-row')].map(r => r.scrollWidth - r.clientWidth)")
        check(bool(over) and all(x <= 1 for x in over), f"on a phone-width window no card header runs off the side ({over})")
        pg.set_viewport_size({"width": 1100, "height": 2400})
        pg.screenshot(path=str(tmp / "card.png"), full_page=True)
        b.close()
except Exception as e:  # noqa: BLE001
    check(False, 'the check itself stopped before the end: ' + repr(e)[:160])
finally:
    if srv:
        srv.shutdown()
        srv.server_close()
print()
print("RESULT: " + ("FAIL: " + "; ".join(FAILED) if FAILED else "PASS") + f"   (screenshots: {tmp})")
sys.exit(1 if FAILED else 0)
