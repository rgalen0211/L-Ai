"""Auto-build (tools/ryagram_batch.py, BUILDER 12-18) in the desktop app: the real app server with the REAL recipe check, bind check and folder
rules from a Ryagram checkout; Plan and Build run a stand-in `ryagram.local` (as tools/check-desktop-maker.py does: no speech model, no ffmpeg)
that also writes down the priority it was started at. The folder dialog is replaced (only that function). Screenshots go to the out folder.

    python tools/check-auto-build.py <Ryagram checkout with ryagram/local> <out folder for screenshots>
"""
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

if len(sys.argv) < 3:
    print("usage: python tools/check-auto-build.py <Ryagram checkout with ryagram/local> <out folder for screenshots>")
    sys.exit(2)
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
ENGINE = Path(sys.argv[1])
OUT = Path(sys.argv[2])
spec = importlib.util.spec_from_file_location("desktop_maker", ROOT / "tools" / "desktop_maker.py")
dm = importlib.util.module_from_spec(spec)
sys.modules["desktop_maker"] = dm
spec.loader.exec_module(dm)
import ryagram_batch as BATCH  # noqa: E402  (the module object the app imported)

BATCH.BUSY_WAIT_S = 0.3
BATCH.POLL_S = 0.2
RECIPE = {"schema": "ryagram.recipe/0", "name": "great news",
          "slots": [{"id": "source-1", "label": "First footage", "accepts": "video", "multiple": True},
                    {"id": "source-2", "label": "Second footage", "accepts": "video", "multiple": False}],
          "find": {"op": "words", "text": "well that is great news", "unit": "words", "slots": ["source-1", "source-2"]},
          "select": {"min_length": 1, "max_length": 8, "min_seconds": 0.05, "max_seconds": 4.0},
          "arrange": {"order": "text", "join": "cut", "crossfade_ms": 0},
          "effects": {"padding": {"lead_ms": 60, "trail_ms": 60}}, "render": {"preset": "720p30", "crf": 28}}

STUB_MAIN = r'''import sys, time, json, os
from pathlib import Path
a = sys.argv
cmd = a[1]
out = Path(a[a.index("--out") + 1])
joined = " ".join(x for x in a if "=" in x and not x.startswith("--"))
prio = "normal"
if os.name == "nt":
    import ctypes
    k = ctypes.windll.kernel32
    k.GetCurrentProcess.restype = ctypes.c_void_p
    k.GetPriorityClass.argtypes = [ctypes.c_void_p]
    prio = {0x4000: "below-normal", 0x20: "normal", 0x40: "idle"}.get(k.GetPriorityClass(k.GetCurrentProcess()), "other")
else:
    prio = "below-normal" if os.nice(0) > 0 else "normal"
with open(os.environ["STUB_LOG"], "a", encoding="utf-8") as fh:
    fh.write(json.dumps({"cmd": cmd, "prio": prio, "binds": joined}) + "\n")
if "slow" in joined:
    time.sleep(20)
if "boom" in joined:
    print("stand-in says boom", file=sys.stderr); sys.exit(1)
clips = [{"n": 1, "words": "well that is great news", "file_name": "a.mp4", "slot": "source-1", "start_ms": 100, "end_ms": 2000, "duration_ms": 1900}]
if cmd == "plan":
    gap = "gap" in joined
    print(json.dumps({"ok": not gap, "gaps": ["great news"] if gap else [], "clips": [] if gap else clips, "seconds_estimate": 2.0, "would_write": out.name, "model": "base", "network_attempts": 0}))
    sys.exit(3 if gap else 0)
out.parent.mkdir(parents=True, exist_ok=True)
out.write_bytes(b"\x00\x00\x00\x18ftypmp42" + bytes(range(256)) * 8)
out.with_suffix(".receipt.json").write_text(json.dumps({"schema": "ryagram.local-receipt/0", "recipe": "stub", "film": out.name, "seconds": 2.0, "model": "base", "network_attempts": 0, "clips": clips}))
'''
ok = True


def check(cond, what):
    global ok
    print(("  ok   " if cond else "  FAIL ") + what)
    ok = ok and bool(cond)


def req(url, body=None, headers=None):
    r = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json", **(headers or {})}, method="GET" if body is None else "POST")
    try:
        with urllib.request.urlopen(r, timeout=60) as f:
            raw = f.read()
            return f.status, (json.loads(raw) if raw[:1] in (b"{", b"[") else raw)
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def until(fn, seconds=30, step=0.2):
    end = time.time() + seconds
    while time.time() < end:
        v = fn()
        if v:
            return v
        time.sleep(step)
    return None


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="auto-build-"))
    log = tmp / "stub-log.jsonl"
    log.write_text("", encoding="utf-8")
    os.environ["STUB_LOG"] = str(log)
    eng = tmp / "engine"
    shutil.copytree(ENGINE / "ryagram", eng / "ryagram", ignore=shutil.ignore_patterns("__pycache__", "globe3d", "trends"))
    (eng / "ryagram" / "local" / "__main__.py").write_text(STUB_MAIN, encoding="utf-8")
    recipes = tmp / "recipes"
    recipes.mkdir()
    (recipes / "great-news.json").write_text(json.dumps(RECIPE), encoding="utf-8")
    clips = tmp / "clips"
    (clips / "season one").mkdir(parents=True)
    for n in ("a.mp4", "b.mkv", "c.mp4", "gap.mp4", "boom.mp4", "slow.mp4", "manual-slow.mp4"):
        (clips / n).write_bytes(b"not really a video; the checks only look at the name and that it exists")
    for n in ("ep1.mp4", "ep2.mp4", "ep3.mkv"):
        (clips / "season one" / n).write_bytes(b"made-up episode")
    (clips / "season one" / "notes.txt").write_text("x", encoding="utf-8")
    films = tmp / "films"
    srv = dm.make_server(eng, recipes, tmp / "work", films, port=0, token="testtoken")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{dm.STATE['port']}"
    tok = {"X-Maker-Token": "testtoken"}
    dm.pick_folder_path = lambda: str(clips / "season one")        # the operating system's folder dialog, replaced (only this)

    def body(s1, s2="b.mkv", phrase=None):
        b = {"recipe": "great-news.json", "binds": {"source-1": [str(clips / s1)], "source-2": [str(clips / s2)]}, "model": "base"}
        if phrase:
            b["phrase"] = phrase
        return b

    def bv():
        return req(f"{base}/api/batch", headers=tok)[1]

    def states():
        return [(i["label"], i["state"]) for i in bv()["items"]]

    def log_rows():
        return [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines() if x.strip()]
    try:
        print("off by default")
        st, page = req(f"{base}/?t=testtoken")
        page = page.decode()
        check('id="batch"' in page and page.index('id="manual"') < page.index('id="batch"') < page.index("</details>", page.index('id="batch"')),
              "the Auto-build card sits under Plan and Build, inside 'Make a film by hand'")
        check(re.search(r'<input type="checkbox" id="batch-on">', page) is not None, "the Auto-build tick is off on the page")
        check(0 < page.find(BATCH.SCRIPT_TAG) < page.find('<script src="/maker.js">'), "its script loads before the page script")
        check(page.find("share-model.js") < page.find(BATCH.SCRIPT_TAG), "Share's scripts stay first (tests/test_app_share.py S5)")
        check(req(f"{base}/api/batch")[0] == 403 and req(f"{base}/api/batch/add", {"request": body("a.mp4")})[0] == 403, "the list and its buttons need the token")
        check(req(f"{base}/auto-build.js", headers={"Host": "evil.example"})[0] == 403, "the script for another host name is refused")
        st, js = req(f"{base}/auto-build.js")
        check(st == 200 and b"innerHTML" not in js and b"eval(" not in js, "the script writes text only")
        check(bv()["on"] is False, "the list starts with Auto-build off")
        for b in (body("a.mp4", phrase="well that is great news"), body("gap.mp4"), body("boom.mp4"), body("c.mp4"), body("missing.mp4")):
            got = req(f"{base}/api/batch/add", {"request": b}, tok)[1]
        check(got.get("message", "").startswith("Added to the list: missing.mp4, b.mkv"), f"added, named by its files ({got.get('message')!r})")
        check(req(f"{base}/api/batch/add", {"request": {"recipe": "great-news.json", "binds": {}}}, tok)[1].get("error") == "Choose the videos for this recipe first.",
              "a request with no videos is not added")
        check(req(f"{base}/api/batch/add", {"request": None}, tok)[1].get("error") == "Choose a recipe first.", "nor one with no recipe")
        time.sleep(2)
        check([s for _l, s in states()] == ["queued"] * 5 and not log_rows() and not list(films.glob("*.mp4")), "with Auto-build off nothing is planned or built (5 queued, no engine run, no film)")
        view_json = json.dumps(bv())
        check(str(clips) not in view_json and str(tmp) not in view_json, "the list on the page names files, never a folder path")
        check(json.loads((tmp / "work" / "auto-build.json").read_text(encoding="utf-8"))["items"][0]["state"] == "queued", "the list is kept in the work folder")

        print("Auto-build on: one after another, low priority")
        check("5 films will be made one after another, at low priority" in req(f"{base}/api/batch/on", {"on": True}, tok)[1].get("message", ""), "ticking it says what happens")
        until(lambda: bv()["running"], 10)
        st, refusal = req(f"{base}/api/plan", body("c.mp4"), tok)
        check(st == 400 and b"Auto-build is making the films on its list" in (refusal if isinstance(refusal, bytes) else json.dumps(refusal).encode()),
              "Plan pressed on the page while the list works is refused in a sentence")
        check(req(f"{base}/api/job", headers=tok)[1] == {"state": "none"}, "a film from the list does not show up as the page's own Plan")
        done = until(lambda: (lambda v: v if not v["running"] else None)(bv()), 60)
        items = {i["label"].split(",")[0].split(" from ")[-1]: i for i in done["items"]}
        check(items["a.mp4"]["state"] == "done" and items["a.mp4"]["film"].endswith(".mp4") and (films / items["a.mp4"]["film"]).is_file(), "a.mp4: done, its film is in the films folder")
        check(items["a.mp4"]["label"].startswith("\u201cwell that is great news\u201d from a.mp4"), "the words typed are part of its name on the list")
        check(items["c.mp4"]["state"] == "done", "c.mp4: done (the list went on after two failures)")
        check(items["gap.mp4"]["state"] == "failed" and "\u201cgreat news\u201d" in items["gap.mp4"]["why"] and "Not built" in items["gap.mp4"]["why"],
              f"gap.mp4: a plan with missing words is NOT built ({items['gap.mp4']['why']!r})")
        check(items["boom.mp4"]["state"] == "failed" and items["boom.mp4"]["why"].startswith("The plan stopped:"), f"boom.mp4: failed with the reason ({items['boom.mp4']['why'][:70]!r})")
        check(items["boom.mp4"]["why"].endswith("Nothing was kept. Press Try again.") and "Press Plan again" not in items["boom.mp4"]["why"], "and says what to do on this list (Try again), not the page's Plan advice")
        check(items["missing.mp4"]["state"] == "failed" and items["missing.mp4"]["why"].startswith("Not ready:"), f"missing.mp4: the door check's sentence ({items['missing.mp4']['why'][:70]!r})")
        check(len(list(films.glob("*.mp4"))) == 2, "exactly two films written (no part-made ones)")
        rows = log_rows()
        order = [Path(r["binds"].split()[0].partition("=")[2]).name for r in rows if r["cmd"] == "plan"]
        check(order == ["a.mp4", "gap.mp4", "boom.mp4", "c.mp4"], f"planned in list order, one at a time ({order})")
        check([r["cmd"] for r in rows].count("build") == 2, "built only the two whose plan was ready")
        if os.name == "nt":
            check(rows and all(r["prio"] == "below-normal" for r in rows), f"every list job ran below normal priority ({sorted({r['prio'] for r in rows})})")
        req(f"{base}/api/batch/on", {"on": False}, tok)
        log.write_text("", encoding="utf-8")
        dm.STATE["planned"] = None
        req(f"{base}/api/plan", body("c.mp4"), tok)
        until(lambda: req(f"{base}/api/job", headers=tok)[1].get("state") not in ("running", None), 20)
        check(log_rows() and log_rows()[0]["prio"] == "normal", "Plan pressed by the person still runs at normal priority")
        check(req(f"{base}/api/job", headers=tok)[1].get("state") == "planned", "and the page's own Plan works as before with Auto-build off")

        print("try again, stop, untick, waiting its turn")
        got = req(f"{base}/api/batch/retry", {"id": items["gap.mp4"]["id"]}, tok)[1]
        check(got.get("message") == "Put back on the list." and got["items"][-1]["label"] == "gap.mp4, b.mkv" and got["items"][-1]["state"] == "queued", "Try again puts it at the end, queued")
        check(req(f"{base}/api/batch/retry", {"id": items["a.mp4"]["id"]}, tok)[1].get("error") == "Only a film that failed or was stopped can be tried again.", "a done one cannot be tried again")
        req(f"{base}/api/batch/remove", {"id": got["items"][-1]["id"]}, tok)
        req(f"{base}/api/batch/add", {"request": body("slow.mp4")}, tok)
        req(f"{base}/api/batch/add", {"request": body("c.mp4", "a.mp4")}, tok)
        req(f"{base}/api/batch/on", {"on": True}, tok)
        until(lambda: bv()["progress"].startswith("listening"), 10)
        shoot_list(base, "auto-01-working.png")
        stopped = req(f"{base}/api/batch/stop", {}, tok)[1]
        check(stopped.get("message") == "Stopped. Nothing of that film was kept.", "Stop the one being made")
        v = until(lambda: (lambda v: v if not v["running"] else None)(bv()), 30)
        last = v["items"][-2:]
        check(last[0]["state"] == "cancelled" and last[1]["state"] == "done", "the stopped one is marked stopped and the next one was made")
        req(f"{base}/api/batch/add", {"request": body("slow.mp4")}, tok)
        req(f"{base}/api/batch/add", {"request": body("a.mp4", "c.mp4")}, tok)
        until(lambda: bv()["progress"].startswith("listening"), 10)
        off = req(f"{base}/api/batch/on", {"on": False}, tok)[1]
        check("The one being made now (if any) is finished; nothing else starts" in off.get("message", ""), "unticking says the one being made is finished first")
        req(f"{base}/api/batch/stop", {}, tok)
        v = until(lambda: (lambda v: v if not v["running"] else None)(bv()), 30)
        check(v["items"][-1]["state"] == "queued", "after unticking, the next one stays queued")
        dm.STATE["planned"] = None
        req(f"{base}/api/plan", body("manual-slow.mp4"), tok)                         # the person's own Plan is running ...
        req(f"{base}/api/batch/on", {"on": True}, tok)                                # ... so the list waits its turn
        time.sleep(1.5)
        w = bv()
        check(w["items"][-1]["state"] == "queued" and w["progress"] == "waiting for the film being made above to finish" and w["running"],
              f"the list waits while the person's own Plan runs, and says so ({w['progress']!r})")
        check(req(f"{base}/api/batch/remove", {"id": w["items"][-1]["id"]}, tok)[1].get("error", "").startswith("That one is being made now"), "the one waiting its turn cannot be taken off mid-way")
        req(f"{base}/api/cancel", {}, tok)
        v = until(lambda: (lambda v: v if not v["running"] and v["items"][-1]["state"] == "done" else None)(bv()), 30)
        check(v is not None, "and then makes it")

        req(f"{base}/api/batch/add", {"request": body("slow.mp4", "c.mp4")}, tok)              # Stop before its Plan has started: it never starts
        BATCH.Q["stop"] = None
        until(lambda: BATCH.Q["current"], 10, 0.01)
        early = req(f"{base}/api/batch/stop", {}, tok)[1]
        v = until(lambda: (lambda v: v if not v["running"] else None)(bv()), 30)
        check(early.get("message") == "Stopped. Nothing of that film was kept." and v and v["items"][-1]["state"] == "cancelled" and not any("slow.mp4" in r["binds"] and "c.mp4" in r["binds"] for r in log_rows()),
              "Stop pressed before its Plan started: it never starts")
        print("a folder of sources")
        got = req(f"{base}/api/batch/add-folder", {"request": body("a.mp4", "b.mkv", phrase="well that is great news")}, tok)[1]
        check(got.get("message") == "Added 3 films from season one, one for each video.", f"{got.get('message')!r}")
        new = got["items"][-3:]
        check([i["label"] for i in new] == ["\u201cwell that is great news\u201d from ep1.mp4", "\u201cwell that is great news\u201d from ep2.mp4", "\u201cwell that is great news\u201d from ep3.mkv"],
              "one per video, in the engine's order, the text file left out")
        bodies = [i["body"] for i in BATCH.Q["items"][-3:]]
        check(all(b["binds"]["source-2"] == [str(clips / "b.mkv")] and len(b["binds"]["source-1"]) == 1 for b in bodies), "each video goes in the first slot; the other slot keeps what was chosen")
        v = until(lambda: (lambda v: v if not v["running"] and v["counts"]["queued"] == 0 else None)(bv()), 60)
        check(v and all(i["state"] == "done" for i in v["items"][-3:]), "all three made")
        dm.pick_folder_path = lambda: None
        check(req(f"{base}/api/batch/add-folder", {"request": body("a.mp4")}, tok)[1].get("message") == "", "a closed folder dialog adds nothing")
        empty = tmp / "empty"
        empty.mkdir()
        dm.pick_folder_path = lambda: str(empty)
        e = req(f"{base}/api/batch/add-folder", {"request": body("a.mp4")}, tok)[1].get("error", "")
        check(e.startswith("There are no videos in the folder"), f"an empty folder: the engine's sentence ({e[:60]!r})")
        shoot_list(base, "auto-02-done-and-failed.png", narrow=True)

        print("kept across a restart; activity log")
        n = len(bv()["items"])
        BATCH.Q["items"][0]["state"] = "building"
        BATCH._save()
        BATCH.setup(dm)
        v = bv()
        check(v["on"] is False and len(v["items"]) == n, "after a restart the list is back, with Auto-build off")
        check(v["items"][0]["state"] == "failed" and "The app was closed" in v["items"][0]["why"], "one that was being made when the app closed is marked failed, with Try again")
        c = req(f"{base}/api/batch/clear", {}, tok)[1]
        check(c.get("message", "").startswith("Cleared") and not c["items"], "Clear finished")
        for ev in ("batch_added", "batch_item_end", "batch_on", "batch_off"):
            check(ev in dm.ACTIVITY_EVENTS and all(f in dm.FIELD_RULES for f in dm.ACTIVITY_EVENTS[ev]), f"activity event {ev}: allowed, every field has a rule")
        check(dm.FIELD_RULES["outcome"]("done") and not dm.FIELD_RULES["outcome"]("ep1.mp4"), "the outcome field takes an outcome, never a name")
        text = " ".join(p.read_text(encoding="utf-8", errors="replace") for d in (tmp / "work", films) for p in d.rglob("*.jsonl"))
        check("ep1" not in text and "season" not in text, "the activity log has no file or folder name")
        print("auto-build: " + ("every check passed" if ok else "SOME CHECKS FAILED"))
    finally:
        BATCH.Q["on"] = False
        job = dm.STATE.get("job")
        if job and job["proc"].poll() is None:
            dm.cancel_job()
        srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)
    return 0 if ok else 1


def shoot_list(base, name, narrow=False):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel=os.environ.get("MAKER_BROWSER", "chrome"))
        try:
            pg = b.new_page(viewport={"width": 1280, "height": 3200})      # tall, so the app's sticky top bar never sits over the card in the shot
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.goto(f"{base}/?t=testtoken#compilations", wait_until="load")
            pg.locator("#manual > summary").click()
            pg.locator("#batch-list li").first.wait_for()
            el = pg.locator("#batch")
            el.scroll_into_view_if_needed()
            el.screenshot(path=str(OUT / name))
            print(f"  shot {OUT / name}")
            if narrow:
                pg.set_viewport_size({"width": 390, "height": 5200})
                el.screenshot(path=str(OUT / name.replace(".png", "-narrow.png")))
                check(el.evaluate("e => e.scrollWidth <= e.clientWidth + 1"), "at 390 px nothing sticks out sideways")
            check(not errors, f"no script errors ({errors[:2]})")
        finally:
            b.close()


if __name__ == "__main__":
    sys.exit(main())
