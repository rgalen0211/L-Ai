"""A SERIES Short request's card (AUTOPILOT 12-13) in REAL Chrome, with the REAL maker, the REAL request runner and a stand-in word-counter engine (a few bytes for a film; no speech model, no ffmpeg,
no network). Everything named here is invented. The browser and the server are closed at the end.

    py -I -B tools/check-series-card-chrome.py <a Ryagram folder that has ryagram/local (a kit folder or a checkout)> <scratch base folder on D:>

  S1 the list line says what Short it is (never "A compilation of every time"), and a series card asks for no folders
  S2 the two checkboxes (Title card, Hook caption) are off by default and only a person's press changes them (a script's change sends nothing)
  S3 Plan runs the word counter; the signature phrases come back as a pick list, the first picked; a press picks another
  S4 Build makes the Short; while its hits are not all ticked heard the card says so and has NO Share button; once they are, the note is gone
  S5 no page error, nothing asked of any address but this computer's
  S6 (12-14) no container in the request: Plan shows the engine's containers with hits and seconds, makes nothing and Build stays shut; too-few ones cannot be picked; a press picks one,
     Plan and Build pass it as --container
  S7 (12-14) the speed run and the context tail: a speed run row is offered for one politician (never in the engine's list); the context tail box is off by default; a press ticks
     it and Plan passes --context-tail; a speed run cannot be picked while it is on; once picked, the tail is locked off and Plan passes --container=speedrun:60 with no tail"""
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

PID = "33333333-2222-3333-4444-555555555555"
SHA = "ab" * 32
SERIES = {"template": "word-counter", "title_card": False, "hook_caption": False, "word_counter": {"politician": ["Alpha Person"], "signature": True}}
REQ = {"schema": "ryagram.compilation-request/0", "phrase": "Signature phrases", "search": "every", "folders": [], "song": False, "clean_cuts": False, "rules": [], "texts": [], "note": "", "series": SERIES}
HELP = ("usage: ryagram-local word-counter [-h] --library LIBRARY --politician\n                                  [--context-tail | --no-context-tail]\n  --politician SPEAKER[|SHOWN NAME[|PARTY]]\n"
        "  --container CONTAINER  what unifies the clips: year:2017, ..., or speedrun:60 (a speed run)\n")          # engine 9013ac48's shape


class FakeSignIn:
    def __init__(self):
        self.calls = []

    def status(self):
        return {"state": "signed_in"}

    def api(self, method, route, body):
        if route == RQ.ROUTE:
            return 200, {"requests": [{"project_id": PID, "title": "Shorts", "request": REQ, "sha256": SHA, "updated_at": "2026-12-13T10:00:00Z"}]}
        self.calls.append((route, body))
        return 200, {"run_id": len(self.calls)}


class Proc:
    def __init__(self, out):
        self.returncode, self.stdout, self.stderr = 0, io.StringIO(out), io.StringIO("")

    def poll(self):
        return self.returncode

    def kill(self):
        self.returncode = -9


class Engine:
    def __init__(self):
        self.cmds, self.heard = [], None

    def __call__(self, cmd, **kw):
        self.cmds.append(list(cmd))
        assert "word-counter" in cmd
        lines = ['  1. "never ever": 20 times in 5 recordings (3.1 per 10,000 words; other speakers 0.2)', '  2. "big deal": 9 times in 4 recordings (1.4 per 10,000 words; other speakers 0.3)']
        if not any(c.startswith("--container=") for c in cmd):          # the real engine's list when no container is named (ryagram 4b16d850)
            lines += ["Containers for 'never ever' (tightest first; pick one with --container SPEC):",
                      f"  {'year:2017':<32} {11:>3} hit(s) in 4 recording(s), about 32 s, enough: \"Every 'never ever' in Person's 2017 speeches\"",
                      f"  {'events:rallies':<32} {12:>3} hit(s) in 5 recording(s), about 30 s, enough: \"Every 'never ever' in Person's rallies\"",
                      f"  {'year:2019':<32} {1:>3} hit(s) in 1 recording(s), about 7 s, too few for a Short: \"Every 'never ever' in Person's 2019 speeches\"",
                      "Nothing was made: choose a container."]
            return Proc("\n".join(lines) + "\n")
        lines += ["Alpha Person: 'never ever' 12 time(s) in 5 recording(s)", "about 30 s, 12 of 12 clips shown"]
        if "--plan-only" not in cmd:
            films = Path(next(c.split("=", 1)[1] for c in cmd if c.startswith("--films-dir=")))
            film = films / ("Every phrase - Alpha Person %d.mp4" % len(self.cmds))
            film.write_bytes(b"film")
            film.with_suffix(".short.json").write_text(json.dumps({"hits": [{"n": i + 1, "heard": self.heard} for i in range(12)]}), encoding="utf-8")
            lines.append(f"made {film} (30 s); hit list: x.")
        return Proc("\n".join(lines) + "\n")


tmp = Path(tempfile.mkdtemp(prefix="ZZTseries-", dir=str(BASE)))
srv = None
try:
    rec = tmp / "recipes"
    rec.mkdir()
    srv = dm.make_server(ENGINE, rec, tmp / "work", tmp / "films", port=0, token="tok", activity=False, site="https://jxtkfishqfxuptwjzczz.supabase.co/functions/v1/node", signin_store=si.MemoryStore(), approval_hosts=("uselai.com",))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    fake = FakeSignIn()
    airq = RQ.AiRequests(fake)
    airq.status(force=True)
    run = dm.STATE["runner"]
    eng = Engine()
    run.airq, run.signin, run.popen, run._probe, run.kill = airq, fake, eng, (lambda: (0, HELP)), (lambda p: p.kill())
    run.poll_s, run.reap_s = 0.05, 0.05
    run.library = tmp / "library.db"
    run.library.write_bytes(b"made-up index")
    dm.STATE["airq"] = airq
    if dm.STATE.get("songrunner") is not None:
        dm.STATE["songrunner"].airq = airq
    url = f"http://127.0.0.1:{dm.STATE['port']}/?t=tok"
    outside, posts, errors = [], [], []
    CARD = "#airq-list > li"
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome")
        pg = b.new_context(viewport={"width": 1100, "height": 2000}).new_page()
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("request", lambda r: outside.append(r.url) if not re.match(r"^(http://127\.0\.0\.1:\d+/|data:|blob:)", r.url) else None)
        pg.on("request", lambda r: posts.append((r.url.split("/api/")[-1].split("?")[0], r.post_data)) if r.method == "POST" else None)

        def waitf(expr, timeout=30000):
            try:
                pg.wait_for_function(expr, timeout=timeout)
                return True
            except Exception:  # noqa: BLE001
                return False

        def card_text():
            return pg.inner_text(CARD) if pg.locator(CARD).count() else ""

        pg.goto(url + "#compilations", wait_until="load")
        check(waitf("() => document.querySelector('#airq-list .series-box')"), "the series card is drawn")
        summ = pg.inner_text("#airq-list .req-sum")
        check(summ.startswith("A word counter Short: Alpha Person, their signature phrases") and "compilation" not in summ.lower(), f"S1 the list line says what Short it is ({summ!r})")
        check("Choose where each folder is" not in card_text() and pg.locator(CARD + " .req-details li").count() == 0, "S1 a word counter card asks for no folders")
        tc, hc = pg.locator(CARD + " [data-k=series-title]"), pg.locator(CARD + " [data-k=series-hook]")
        check(tc.count() == 1 and hc.count() == 1 and not tc.is_checked() and not hc.is_checked(), "S2 Title card and Hook caption are there and off by default")
        check("Title card" in pg.inner_text(CARD + " .series-box") and "Hook caption" in pg.inner_text(CARD + " .series-box"), "S2 each has its words")
        n = len(posts)
        pg.evaluate("() => { const b = document.querySelector('[data-k=series-title]'); b.checked = true; b.dispatchEvent(new Event('change', { bubbles: true })); }")
        pg.wait_for_timeout(600)
        check(not any(p[0] == "request-series" for p in posts[n:]), "S2 a script's change (not a person's press) sends nothing")
        pg.reload(wait_until="load")
        waitf("() => document.querySelector('[data-k=series-title]')")
        pg.locator(CARD + " [data-k=series-title]").click()
        check(waitf("() => document.querySelector('[data-k=series-title]') && document.querySelector('[data-k=series-title]').checked") and run.series_view(PID)["title_card"] is True,
              "S2 a person's press turns the title card on, and the app holds it")
        check(any(p[0] == "request-series" and json.loads(p[1]) == {"project_id": PID, "title_card": True} for p in posts), "S2 the door is asked with exactly the project and the one switch")
        check("Press Plan to find their signature phrases" in pg.inner_text(CARD + " .series-box"), "S3 before Plan the card says Plan finds their signature phrases")
        tl = pg.locator(CARD + " [data-k=series-tail]")
        check(tl.count() == 1 and not tl.is_checked() and not tl.is_disabled() and "Context tail" in pg.inner_text(CARD + " .series-tail"), "S7 the context tail box is there, off by default")
        sr = pg.locator(CARD + " [data-k='box-speedrun:60']")
        check(sr.count() == 1 and not sr.is_checked() and "A speed run: as many as fit in under a minute" in pg.inner_text(CARD + " .series-container"), "S7 a speed run is offered before any Plan")
        pg.locator(CARD + " button[data-k=plan]").click()
        check(waitf("() => document.querySelectorAll('#airq-list .series-pick input[type=radio]').length === 2", 30000), "S3 after Plan the two signature phrases are a pick list")
        check(len(eng.cmds) == 1 and "--plan-only" in eng.cmds[0] and "--pick=1" in eng.cmds[0], f"S3 Plan ran the word counter with the first pick ({eng.cmds[:1]})")
        radios = pg.locator(CARD + " .series-pick input[type=radio]")
        check(radios.nth(0).is_checked() and not radios.nth(1).is_checked() and "never ever" in pg.inner_text(CARD + " .series-pick"), "S3 the first is picked, the phrases shown as text")
        radios.nth(1).click()
        check(waitf("() => { const r = document.querySelectorAll('#airq-list .series-pick input[type=radio]'); return r.length === 2 && r[1].checked; }") and run.series_view(PID).get("pick") == 2,
              "S3 a press picks the second")
        check(waitf("() => { const s = document.querySelector('#airq-list .req-state'); return s && s.textContent === 'Pick a container'; }") and run.status().get("state") == "choose",
              "S6 Plan with no container: the card asks for a container and nothing was made")
        boxes = pg.locator(CARD + " .series-container input[type=radio]:not([data-k='box-speedrun:60'])")
        btxt = pg.inner_text(CARD + " .series-container") if boxes.count() else ""
        check(boxes.count() == 3 and "year:2017: 11 hits in 4 recordings, about 32 s" in btxt and "(too few for a Short)" in btxt, f"S6 the containers are listed with hits and seconds ({btxt[:200]!r})")
        check(not boxes.nth(0).is_disabled() and not boxes.nth(1).is_disabled() and boxes.nth(2).is_disabled(), "S6 one with too few clips cannot be picked")
        check(pg.locator(CARD + " button[data-k=build]").is_disabled() and not any("--films-dir" in " ".join(c) for c in eng.cmds), "S6 Build stays shut and no film was made")
        rpt = [b for (r, b) in fake.calls if r == RQ.REPORT_ROUTE]
        check(rpt and rpt[-1].get("state") == "cancelled", f"S6 the run on Ryagram ended cancelled ({rpt[-1] if rpt else None})")
        boxes.nth(0).click()
        check(waitf("() => { const r = document.querySelectorAll('#airq-list .series-container input[type=radio]'); return r.length === 4 && r[0].checked; }") and run.series_view(PID).get("container_choice") == "year:2017",
              "S6 a press picks year:2017, and the app holds it")
        check(any(p[0] == "request-series" and json.loads(p[1]) == {"project_id": PID, "container": "year:2017"} for p in posts), "S6 the door is asked with exactly the project and the container")
        pg.locator(CARD + " button[data-k=plan]").click()
        end = time.time() + 30
        while time.time() < end and not (len(eng.cmds) >= 2 and run.status().get("state") == "drafted"):
            time.sleep(0.1)
        check(len(eng.cmds) == 2 and waitf("() => { const s = document.querySelector('#airq-list .req-state'); return s && s.textContent === 'Ready to build'; }"), "S3 Plan again: ready to build")
        check("--pick=2" in eng.cmds[-1] and "--container=year:2017" in eng.cmds[-1], "S3 the second Plan used the new pick and S6 the picked container")
        pg.locator(CARD + " button[data-k=build]").click()
        check(waitf("() => document.querySelector('#airq-list .film-card')", 30000), "S4 Build makes the Short and the film card shows")
        check(waitf("() => document.querySelector('#airq-list .share-locked')", 10000) and "ticked heard" in pg.inner_text(CARD + " .share-locked"), "S4 the card says Share opens once every clip is ticked heard")
        share_shut = pg.locator(CARD + " .film-card .actions > *").count()
        check(share_shut == 2, f"S4 only Open the folder and Ready player: no Share button ({share_shut} controls)")
        check("--title-card" in eng.cmds[-1] and "--no-hook-caption" in eng.cmds[-1] and "--container=year:2017" in eng.cmds[-1], "S4 Build used the card's switches and S6 the container")
        rep = [b for (r, b) in fake.calls if r == RQ.REPORT_ROUTE]
        check(rep and rep[-1].get("state") == "done" and rep[-1].get("hits_confirmed") is False, f"S4 done was reported with hits_confirmed false ({rep[-1] if rep else None})")
        # every hit ticked heard: the note goes; Share is offered when the share box is on this page
        eng.heard = True
        pg.locator(CARD + " button[data-k=plan]").click()
        end = time.time() + 30
        while time.time() < end and not (len(eng.cmds) >= 4 and run.status().get("state") == "drafted"):
            time.sleep(0.1)
        waitf("() => { const s = document.querySelector('#airq-list .req-state'); return s && s.textContent === 'Ready to build'; }")
        pg.locator(CARD + " button[data-k=build]").click()
        check(waitf("() => document.querySelector('#airq-list .film-card') && !document.querySelector('#airq-list .share-locked')", 30000), "S4 every hit ticked heard: the note is gone")
        has_share = pg.evaluate("() => !!window.ryagramShare")
        n_ctl = pg.locator(CARD + " .film-card .actions > *").count()
        check(n_ctl == (3 if has_share else 2), f"S4 and Share is offered again when this page has the share box ({n_ctl} controls, share box {has_share})")
        # S7 the context tail, then a speed run
        n = len(eng.cmds)
        pg.locator(CARD + " [data-k=series-tail]").click()
        check(waitf("() => document.querySelector('[data-k=series-tail]') && document.querySelector('[data-k=series-tail]').checked") and run.series_view(PID).get("context_tail") is True,
              "S7 a press ticks the context tail, and the app holds it")
        check(any(p[0] == "request-series" and json.loads(p[1]) == {"project_id": PID, "context_tail": True} for p in posts), "S7 the door is asked with exactly the project and the tail")
        check("each clip to the end of its sentence" in pg.inner_text(CARD + " .series-sum"), "S7 the card line says each clip runs to the end of its sentence")
        pg.locator(CARD + " button[data-k=plan]").click()
        end = time.time() + 30
        while time.time() < end and not (len(eng.cmds) > n and run.status().get("state") == "drafted"):
            time.sleep(0.1)
        check(len(eng.cmds) == n + 1 and "--context-tail" in eng.cmds[-1] and "--container=year:2017" in eng.cmds[-1], f"S7 Plan passes --context-tail ({eng.cmds[-1][-6:]})")
        waitf("() => { const s = document.querySelector('#airq-list .req-state'); return s && s.textContent === 'Ready to build'; }")
        pg.locator(CARD + " [data-k='box-speedrun:60']").click()
        pg.wait_for_timeout(800)
        check(run.series_view(PID).get("container_choice") == "year:2017" and "speed run is cut tight" in card_text(), "S7 a speed run cannot be picked while the tail is on, said in words")
        pg.locator(CARD + " [data-k=series-tail]").click()
        waitf("() => document.querySelector('[data-k=series-tail]') && !document.querySelector('[data-k=series-tail]').checked")
        pg.locator(CARD + " [data-k='box-speedrun:60']").click()
        check(waitf("() => { const b = document.querySelector('[data-k=\"box-speedrun:60\"]'); const t = document.querySelector('[data-k=series-tail]'); return b && b.checked && t && t.disabled; }")
              and run.series_view(PID).get("container_choice") == "speedrun:60", "S7 the speed run is picked; the tail box is locked off")
        check("a speed run: as many as fit in under a minute (your pick)" in pg.inner_text(CARD + " .series-sum") and "cut tight" in pg.inner_text(CARD + " .series-tail"),
              "S7 the card line and the tail note say it is a speed run")
        check("No container is picked yet" not in card_text(), "S7 once the speed run is picked the card no longer says no container is picked")
        n = len(eng.cmds)
        pg.locator(CARD + " button[data-k=plan]").click()
        end = time.time() + 30
        while time.time() < end and not (len(eng.cmds) > n and run.status().get("state") == "drafted"):
            time.sleep(0.1)
        check(len(eng.cmds) == n + 1 and "--container=speedrun:60" in eng.cmds[-1] and "--context-tail" not in eng.cmds[-1], f"S7 Plan passes --container=speedrun:60 and no tail ({eng.cmds[-1][-6:]})")
        check(not errors, f"S5 no page error ({errors[:2]})")
        check(not outside, f"S5 nothing asked of any address but this computer's ({outside[:2]})")
        pg.screenshot(path=str(tmp / "series-card.png"), full_page=False)
        b.close()
finally:
    if srv is not None:
        srv.shutdown()
        srv.server_close()
    try:
        run.join(10)
    except Exception:  # noqa: BLE001
        pass

print()
print("RESULT: " + ("PASS" if not FAILED else f"FAIL ({len(FAILED)})") + f"   (screenshot: {tmp / 'series-card.png'})")
sys.exit(1 if FAILED else 0)
