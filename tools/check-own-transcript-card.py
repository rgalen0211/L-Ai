"""'A transcript you already have' (tools/ryagram_own_transcript.py, BUILDER 12-15) in the desktop app, against a REAL Ryagram engine checkout
(ryagram/local/own_transcript.py). The operating system's file dialogs cannot be driven by a script, so this check replaces only those two
functions; everything else is the real app server and the real engine command.

    python tools/check-own-transcript-card.py <Ryagram checkout> <out folder> [--real <video> <its .srt> <another video> <a wrong .srt>]

Without --real: the safety rules, the refusals and keep / list / forget, with tiny made-up files (no speech model). The line-up check itself is
replaced by a canned engine answer, so the page's three states are shown. With --real (a speech model and ffmpeg on this computer): the
engine really lines each transcript up with its video and listens to short stretches, and the page shows its real sentences.
Screenshots go to the out folder.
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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
if len(sys.argv) < 3:
    print("usage: python tools/check-own-transcript-card.py <Ryagram checkout with ryagram/local/own_transcript.py> <out folder for screenshots> [--real ...]")
    sys.exit(2)
ENGINE = Path(sys.argv[1])
OUT = Path(sys.argv[2])
REAL = sys.argv[sys.argv.index("--real") + 1:] if "--real" in sys.argv else None
spec = importlib.util.spec_from_file_location("desktop_maker", ROOT / "tools" / "desktop_maker.py")
dm = importlib.util.module_from_spec(spec)
sys.modules["desktop_maker"] = dm
spec.loader.exec_module(dm)
import ryagram_own_transcript as OWNT  # noqa: E402  (the same module object the app imported)

SRT = "1\n00:00:01,000 --> 00:00:03,000\nThe kettle whistled twice\n\n2\n00:00:03,500 --> 00:00:05,000\nand the gulls answered\n"
SECRET_WORD = "whistled"                     # a word of the transcript: it must never be on the page or in an answer
ok = True


def check(cond, what):
    global ok
    print(("  ok   " if cond else "  FAIL ") + what)
    ok = ok and bool(cond)


def req(url, body=None, headers=None):
    r = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json", **(headers or {})}, method="GET" if body is None else "POST")
    try:
        with urllib.request.urlopen(r, timeout=600) as f:
            raw = f.read()
            return f.status, (json.loads(raw) if raw[:1] in (b"{", b"[") else raw)
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def wait_check(base, tok, seconds):
    end = time.time() + seconds
    while time.time() < end:
        s = req(f"{base}/api/own-transcripts", headers=tok)[1]
        if not s["check"]["running"]:
            return s
        time.sleep(1)
    return None


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="own-card-"))
    clips = tmp / "clips"
    clips.mkdir()
    (clips / "harbour.mp4").write_bytes(b"not really a video: the keep step only reads its bytes for the content key" * 10)
    (clips / "harbour copy.mp4").write_bytes((clips / "harbour.mp4").read_bytes())
    (clips / "harbour.srt").write_text(SRT, encoding="utf-8")
    (clips / "notes.docx").write_text("x", encoding="utf-8")
    (clips / "huge.srt").write_bytes(b"1\n00:00:01,000 --> 00:00:02,000\nword\n\n" * 60000)
    (clips / "empty.srt").write_text("\n\n", encoding="utf-8")
    recipes = tmp / "recipes"
    recipes.mkdir()
    srv = dm.make_server(ENGINE, recipes, tmp / "work", tmp / "films", port=0, token="testtoken")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{dm.STATE['port']}"
    tok = {"X-Maker-Token": "testtoken"}
    picks = {"video": [], "file": ""}
    dm.pick_files = lambda multiple: list(picks["video"])                  # the operating system's dialogs, replaced (only these)
    OWNT.pick_transcript = lambda: picks["file"]
    try:
        print("safety")
        st, page = req(f"{base}/?t=testtoken")
        page = page.decode() if isinstance(page, bytes) else ""
        check(st == 200 and 'id="own"' in page and "A transcript you already have" in page, "the card is on the page")
        check(page.index('id="own"') < page.index('id="airq"'), "it sits with the Compilations cards, before 'What your AI asked for'")
        check(0 < page.find('<script src="/own-transcript.js"></script>') < page.find('<script src="/maker.js">'), "its script loads from this server, before the page script")
        check('type="file"' not in page, "no file upload field: the transcript is read where it is, on this computer")
        check(req(f"{base}/api/own-transcripts")[0] == 403, "the list without the token is refused")
        check(req(f"{base}/api/own-transcript/add", {"video": "x", "file": "y"})[0] == 403, "keeping a transcript without the token is refused")
        check(req(f"{base}/own-transcript.js", headers={"Host": "evil.example"})[0] == 403, "the script for another host name is refused")
        st, js = req(f"{base}/own-transcript.js")
        check(st == 200 and b"innerHTML" not in js and b"eval(" not in js, "the script writes text only (no innerHTML, no eval)")
        check(set(OWNT.CARD.split()) and not re.search(r"<script|on[a-z]+=", OWNT.CARD), "the card has no inline script or handlers (the page policy forbids them)")
        for ev in ("own_transcript_added", "own_transcript_checked", "own_transcript_removed"):
            check(ev in dm.ACTIVITY_EVENTS and all(f in dm.FIELD_RULES for f in dm.ACTIVITY_EVENTS[ev]), f"activity event {ev}: allowed, and every field has a rule")
        check(dm.FIELD_RULES["format"]("srt") and not dm.FIELD_RULES["format"]("harbour.srt") and dm.FIELD_RULES["verdict"]("poor") and not dm.FIELD_RULES["verdict"]("The kettle"),
              "the activity log takes the kind and the verdict only, never a name or a word")

        print("refusals, each in one sentence")
        a = lambda v, f: req(f"{base}/api/own-transcript/add", {"video": v, "file": f}, tok)[1]       # noqa: E731
        check(a("", str(clips / "harbour.srt")).get("error") == "Choose the video first.", "no video: 'Choose the video first.'")
        check(a(str(clips / "harbour.srt"), str(clips / "harbour.srt")).get("error") == "That is not a video this app reads.", "a transcript given as the video is refused")
        check(a(str(clips / "harbour.mp4"), str(clips / "notes.docx")).get("error") == "A transcript must be a .srt, .vtt or .txt file.", "a .docx is refused")
        check("too big" in a(str(clips / "harbour.mp4"), str(clips / "huge.srt")).get("error", ""), "a 2.4 MB file is refused as too big")
        e = a(str(clips / "harbour.mp4"), str(clips / "empty.srt")).get("error", "")
        check(e.startswith("empty.srt:") and len(e) < 200, f"an empty file is refused by the engine in its own sentence ({e!r})")
        check(a("relative.mp4", str(clips / "harbour.srt")).get("error") == "Choose the video first.", "a path that is not a full path is refused")
        check(req(f"{base}/api/own-transcript/remove", {"id": "../../x"}, tok)[1].get("error") == "That transcript is not known.", "forgetting needs a real id (no paths)")

        print("keep, list, forget (the real engine command)")
        canned = {"verdict": "good"}
        real_run = OWNT.run_engine

        def run(engine, work, args, timeout=120):
            if args[0] == "check" and not REAL:
                v = Path(args[1]).name
                s = {"good": "Your transcript lines up with the sound: in 4 short checks 93% of the words heard were in it, on average 0.11 s from where they are said.",
                     "poor": "Your transcript does not line up well with this video's sound (in 4 short checks only 1% of the words heard were in it), so the video is listened to instead.",
                     "unchecked": "Your transcript is used, but it could not be checked: the short stretches listened to had almost no speech in them."}[canned["verdict"]]
                got = real_run(engine, work, ["list"])["transcripts"]
                if "boom" in v:
                    raise RuntimeError("an engine fault the app did not expect")
                t = got[0]                                    # one video kept (its name is the last one it was given)
                t.update(verdict=canned["verdict"], sentence=s, used=canned["verdict"] != "poor")
                stored = Path(dm.STATE["work"]) / "saved-words" / "own-transcripts" / f"{t['id']}.json"
                d = json.loads(stored.read_text(encoding="utf-8"))
                d["last"] = {"verdict": canned["verdict"], "sentence": s}
                stored.write_text(json.dumps(d), encoding="utf-8")
                return t
            return real_run(engine, work, args, timeout)
        OWNT.run_engine = run
        picks.update(video=[str(clips / "harbour.mp4")], file=str(clips / "harbour.srt"))
        check(req(f"{base}/api/own-transcript/pick-video", {}, tok)[1].get("name") == "harbour.mp4", "Choose the video: the dialog's file, by name")
        check(req(f"{base}/api/own-transcript/pick-file", {}, tok)[1].get("name") == "harbour.srt", "Choose its transcript: the dialog's file, by name")
        picks.update(video=[], file="")
        check(req(f"{base}/api/own-transcript/pick-video", {}, tok)[1] == {"video": None}, "a closed dialog changes nothing")
        got = a(str(clips / "harbour.mp4"), str(clips / "harbour.srt"))
        check("Kept harbour.srt (8 words) for harbour.mp4" in got.get("message", ""), f"kept: {got.get('message', got)!r}")
        s = wait_check(base, tok, 60)
        d = (s or {}).get("check", {}).get("done") or {}
        if REAL:                                       # the made-up file has no sound: the real engine says so in a sentence, and the video is listened to
            print(f"    a file with no sound: {d}")
            check(d.get("verdict") is None and "listening instead" in (d.get("error") or "") and len(d["error"]) < 300,
                  "a 'video' with no sound: the check ends with the engine's plain reason, shown as a warning")
        else:
            check(d.get("verdict") == "good", "the check ran after keeping it, and its sentence is shown")
        lst = s["transcripts"] if s else []
        check(len(lst) == 1 and lst[0]["video"] == "harbour.mp4" and lst[0]["words"] == 8 and lst[0]["kind"] == "srt", "the kept transcript is listed by name, kind and word count")
        check(SECRET_WORD not in json.dumps(s), "no word of the transcript is in the list or the check's answer")
        kept = Path(dm.STATE["work"]) / "saved-words" / "own-transcripts"
        check(kept.is_dir() and len(list(kept.glob("*.json"))) == 1, "kept in the work folder's saved-words folder (the one every engine run uses)")
        got = a(str(clips / "harbour copy.mp4"), str(clips / "harbour.srt"))
        check(len(list(kept.glob("*.json"))) == 1, "the same video under another name is the same entry (keyed by its content)")
        wait_check(base, tok, 60)
        r = req(f"{base}/api/own-transcript/check", {"video": str(clips / "harbour.mp4")}, tok)[1]
        r2 = req(f"{base}/api/own-transcript/check", {"video": str(clips / "harbour.mp4")}, tok)[1]
        check("Checking" in r.get("message", "") and (r2.get("error", "").startswith("A transcript is being checked already") or "Checking" in r2.get("message", "")),
              "Check again runs one check at a time")
        wait_check(base, tok, 60)
        if not REAL:
            (clips / "boom.mp4").write_bytes(b"another made-up video" * 10)
            OWNT.start_check(ENGINE, dm.STATE["work"], clips / "boom.mp4", "small")
            s = wait_check(base, tok, 30)
            check(s and "stopped before it finished" in (s["check"]["done"] or {}).get("error", ""), "a fault inside the check ends it with a sentence (never 'being checked' for ever)")
            OWNT.JOB["running"] = True
            got = a(str(clips / "harbour.mp4"), str(clips / "harbour.srt"))
            OWNT.JOB["running"] = False
            check("Kept harbour.srt" in got.get("message", "") and "lined up the next time" in got.get("message", "") and "error" not in got,
                  "keeping a transcript while another is checked keeps it, and says when it is lined up")
            s = req(f"{base}/api/own-transcripts", headers=tok)[1]
            check(s["transcripts"][0]["verdict"] is None, "a transcript kept again is 'not checked yet' until it is lined up again")
            req(f"{base}/api/own-transcript/check", {"video": str(clips / "harbour.mp4")}, tok)
            wait_check(base, tok, 60)
            shots(base, clips, picks, canned)
        else:
            real(base, tok, picks)
        lst = req(f"{base}/api/own-transcripts", headers=tok)[1]["transcripts"]
        gone = req(f"{base}/api/own-transcript/remove", {"id": lst[0]["id"]}, tok)[1]
        check(gone.get("message") == "Forgotten. That video will be listened to again.", "Forget: in one sentence")
        check(len(req(f"{base}/api/own-transcripts", headers=tok)[1]["transcripts"]) == len(lst) - 1, "and it is gone from the list")
        check(req(f"{base}/api/own-transcript/remove", {"id": lst[0]["id"]}, tok)[1].get("message") == "There was no transcript kept for that.", "forgetting it twice says so")
        log = Path(dm.STATE["work"]) / "activity"
        text = " ".join(p.read_text(encoding="utf-8", errors="replace") for p in Path(dm.STATE["work"]).rglob("*.jsonl")) if Path(dm.STATE["work"]).is_dir() else ""
        check(SECRET_WORD not in text and "harbour" not in text, "the activity log has no file name and no word of a transcript")
        print("own transcript card: " + ("every check passed" if ok else "SOME CHECKS FAILED"))
    finally:
        srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)
    return 0 if ok else 1


def browser():
    from playwright.sync_api import sync_playwright
    pw = sync_playwright().start()
    b = pw.chromium.launch(channel=os.environ.get("MAKER_BROWSER", "chrome"))
    pg = b.new_page(viewport={"width": 1280, "height": 900})
    return pw, b, pg


def shoot(pg, name):
    el = pg.locator("#own")
    el.scroll_into_view_if_needed()
    el.screenshot(path=str(OUT / name))
    print(f"  shot {OUT / name}")


def shots(base, clips, picks, canned):
    print("the page in a browser")
    pw, b, pg = browser()
    try:
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        pg.goto(f"{base}/?t=testtoken#compilations", wait_until="load")
        pg.wait_for_selector("#own-list li")
        check(pg.locator("#own-add").is_disabled(), "'Use this transcript' waits for both files")
        check(pg.locator("#own-list li").count() == 1 and "Lined up" in pg.locator("#own-list").inner_text(), "the kept transcript shows 'Lined up' and its sentence")
        shoot(pg, "own-01-lined-up.png")
        picks.update(video=[str(clips / "harbour.mp4")], file=str(clips / "harbour.srt"))
        pg.click("#own-video")
        pg.click("#own-file")
        pg.locator("#own-add:not([disabled])").wait_for()
        check(pg.locator("#own-video-name").inner_text() == "harbour.mp4" and pg.locator("#own-file-name").inner_text() == "harbour.srt", "the chosen files are shown by name")
        shoot(pg, "own-02-chosen.png")
        canned["verdict"] = "poor"
        pg.click("#own-add")
        pg.locator("#own-msg.warn").wait_for(timeout=60000)
        pg.locator("#own-list .badge.warn").wait_for(timeout=60000)
        txt = pg.locator("#own").inner_text()
        check("Does not line up" in txt and "so the video is listened to instead" in txt, "a poor line-up is said plainly, in the warning style")
        check(SECRET_WORD not in txt.lower(), "no word of the transcript on the page")
        shoot(pg, "own-03-does-not-line-up.png")
        pg.set_viewport_size({"width": 390, "height": 900})
        shoot(pg, "own-04-narrow.png")
        w = pg.locator("#own").evaluate("el => el.scrollWidth <= el.clientWidth + 1")
        check(w, "at 390 px nothing sticks out sideways")
        check(not errors, f"no script errors ({errors[:2]})")
    finally:
        b.close()
        pw.stop()


def real(base, tok, picks):
    """The engine really lines each transcript up (a speech model listens to short stretches)."""
    video, srt, other, wrong = REAL[:4]
    print("real line-up (a speech model listens to short stretches)")
    for v, f, want in ((video, srt, "good"), (other, wrong, "poor")):
        t0 = time.time()
        got = req(f"{base}/api/own-transcript/add", {"video": v, "file": f}, tok)[1]
        check("Kept" in got.get("message", ""), f"kept {Path(f).name} for {Path(v).name}")
        s = wait_check(base, tok, 1800)
        d = (s or {}).get("check", {}).get("done") or {}
        print(f"    {Path(v).name}: {d.get('verdict')} in {time.time() - t0:.0f} s: {d.get('sentence') or d.get('error')}")
        check(d.get("verdict") == want, f"{Path(v).name}: the verdict is {want}")
    pw, b, pg = browser()
    try:
        pg.goto(f"{base}/?t=testtoken#compilations", wait_until="load")
        pg.locator("#own-list li").nth(1).wait_for()
        txt = pg.locator("#own-list").inner_text()
        check("Lined up" in txt and "Does not line up" in txt, "both shown: one lined up, one that does not line up")
        shoot(pg, "own-real-01-list.png")
    finally:
        b.close()
        pw.stop()


if __name__ == "__main__":
    sys.exit(main())
