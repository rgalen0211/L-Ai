"""Make a song: "Hear this line" and "Hear this word" never go silent and never fake a sound (FACES 12-07, the walk of a real song plan: only beep tones were heard). THE REAL DIALOG IS NEVER SHOWN HERE
(tkinter is stubbed before any import, subprocess.run refuses a dialog command but lets ffmpeg and node through). Invented media only: a few seconds of generated sine tone and a generated test picture;
no speech, no lyrics, no real video. The real hear() runs with the real ffmpeg.

  A  the real hear(): a sound for a plain video, for a 10-bit HEVC .mkv (when this ffmpeg can make one), for an .mkv with two sound tracks and a subtitle, and for a video found through a folder
  B  every way hear() used to answer null now answers one plain sentence (no plan, other takes, a gap, a cut-off word, a video that moved, a file ffmpeg cannot read, ffmpeg gone or silent)
  C  null is kept only for a request that is not valid at all
  D  the page script (node): the sentence is shown and nothing is played; tones only on a page told it has no real sound, and then labelled BEFORE they play
  E  the new sentences are constants with no path in them

    py -I -B tests/test_app_song_hear.py         (prints ok / FAIL lines, exits 1 on a failure)
"""
from __future__ import annotations

import os
import re
import sys
import tempfile
import types
from pathlib import Path

# ---- no real dialog, even in-process: tkinter is replaced BEFORE anything imports it, and subprocess.run refuses a dialog command (FACES 12-07)
os.environ["RYAGRAM_NO_DIALOGS"] = "1"
_tk0 = types.ModuleType("tkinter")
_fd0 = types.ModuleType("tkinter.filedialog")
TK_HITS0 = []


def _no_tk_dialog0(*a, **k):
    TK_HITS0.append(1)          # nothing is drawn: it answers "cancelled" and the check at the end of the test FAILS
    return ""


_fd0.askdirectory = _fd0.askopenfilename = _fd0.askopenfilenames = _fd0.asksaveasfilename = _no_tk_dialog0
_tk0.filedialog = _fd0
_tk0.Tk = _no_tk_dialog0
sys.modules["tkinter"] = _tk0
sys.modules["tkinter.filedialog"] = _fd0
import subprocess as _sp0  # noqa: E402

_real_run0 = _sp0.run
DIALOG_REFUSED0 = []


def _no_dialog_run0(cmd, *a, **k):
    text = " ".join(map(str, cmd)) if isinstance(cmd, (list, tuple)) else str(cmd)
    if "filedialog" in text or "askdirectory" in text or ("ryagram_folder_pick" in text and "--com" in text):
        DIALOG_REFUSED0.append(text[:60])
        raise AssertionError("a test tried to open a real file or folder dialog: stub every picker it can reach")
    return _real_run0(cmd, *a, **k)


_sp0.run = _no_dialog_run0
# ---- end guard

import shutil  # noqa: E402
import subprocess  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))
import desktop_maker as dm  # noqa: E402
import maker_song as ms  # noqa: E402

ok = True


def check(c, w):
    global ok
    print(("  ok   " if c else "  FAIL ") + w)
    if not c:
        ok = False


FF = shutil.which("ffmpeg")
NODE = shutil.which("node")
tmp = Path(tempfile.mkdtemp(prefix="hear-test-"))
media = tmp / "media"
(media / "my clips" / "sub").mkdir(parents=True)


def ff(*args):
    p = subprocess.run([FF, "-v", "error", "-nostdin", "-y", *args], capture_output=True, text=True)
    return p.returncode == 0


def make_media():
    """Invented: a generated test picture and a sine tone. Nothing is spoken or sung."""
    pic = ["-f", "lavfi", "-i", "testsrc=duration=4:size=320x180:rate=24"]
    tone = lambda hz: ["-f", "lavfi", "-i", f"sine=frequency={hz}:duration=4"]    # noqa: E731
    made = {}
    made["plain"] = ff(*pic, *tone(330), "-pix_fmt", "yuv420p", "-c:a", "aac", str(media / "plain-one.mp4"))
    enc = subprocess.run([FF, "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    made["hevc"] = "libx265" in enc and ff(*pic, *tone(440), "-c:v", "libx265", "-pix_fmt", "yuv420p10le", "-x265-params", "log-level=error", "-c:a", "aac", "-shortest", str(media / "hevc-ten.mkv"))
    if made["hevc"]:
        (media / "sub.srt").write_text("1\n00:00:00,000 --> 00:00:02,000\nlabel\n", encoding="ascii")
        made["multi"] = ff(*pic, *tone(220), *tone(550), "-i", str(media / "sub.srt"), "-map", "0:v", "-map", "1:a", "-map", "2:a", "-map", "3:s", "-c:v", "libx265", "-pix_fmt", "yuv420p10le",
                           "-x265-params", "log-level=error", "-c:a", "aac", "-c:s", "srt", "-shortest", str(media / "hevc-multi.mkv"))
    made["folder"] = ff(*pic, *tone(262), "-pix_fmt", "yuv420p", "-c:a", "aac", str(media / "my clips" / "sub" / "ep-three.mkv"))
    (media / "broken.mkv").write_bytes(b"this is text, not a video " * 50)
    return made


print("setup: invented media")
MADE = make_media() if FF else {}
check(bool(FF) and MADE.get("plain"), "a plain test video was made with ffmpeg")
if not MADE.get("hevc"):
    print("  SKIPPED  this ffmpeg has no libx265 or could not make a 10-bit HEVC file: the HEVC cases DID NOT RUN")
if not NODE:
    print("  SKIPPED  node is not here: the page script cases (D) DID NOT RUN")


def row(line, n, state="placed", clip="plain-one.mp4", a=500, b=1500, sung=0):
    r = {"n": n, "line": line, "word": "w%d" % n, "sung_start_ms": sung, "sung_end_ms": sung + 400, "state": state}
    if state == "placed":
        r.update(clip=clip, src_start_ms=a, src_end_ms=b, stretch=1.0, flags=[], preview=None)
    else:
        r.update(reason="x", flags=[])
    return r


ROWS = [row(1, 0, clip="plain-one.mp4"), row(1, 1, clip="hevc-ten.mkv", a=300, b=1200, sung=600),
        row(2, 2, state="gap"), row(2, 3, state="cut_off", sung=600),
        row(3, 4, clip="ep-three.mkv", a=400, b=1400),
        row(4, 5, clip="gone.mp4"), row(4, 6, clip="plain-one.mp4", sung=600),
        row(5, 7, clip="broken.mkv"),
        row(6, 8, state="gap"), row(6, 9, state="gap", sung=600),
        row(7, 10, clip="hevc-multi.mkv", a=200, b=1100)]
VIDEOS = {"plain-one.mp4": media / "plain-one.mp4", "hevc-ten.mkv": media / "hevc-ten.mkv", "hevc-multi.mkv": media / "hevc-multi.mkv", "broken.mkv": media / "broken.mkv",
          "gone.mp4": media / "gone.mp4", "my clips/sub/ep-three.mkv": media / "my clips" / "sub" / "ep-three.mkv"}
BARE = {"ep-three.mkv": media / "my clips" / "sub" / "ep-three.mkv"}      # a video found through a folder: kept under its folder-relative name AND its own file name (the engine names a clip by file name)

ms.attach(dm)
S = ms.S()
S.update(plan={"rows": ROWS}, work=tmp / "work", videos=dict(VIDEOS), bare=dict(BARE))
(tmp / "work").mkdir()


def hear(**k):
    return ms.hear(k)


def is_sound(r):
    if not isinstance(r, dict) or not str(r.get("url", "")).startswith("/api/song/audio?id="):
        return False
    p = ms.audio_file("id=" + r["url"].split("id=")[1])
    return p is not None and p.read_bytes()[:4] == b"RIFF" and p.stat().st_size > 20000


def why_of(r):
    return r.get("why") if isinstance(r, dict) and set(r) == {"why"} else None


# ---------------------------------------------------------------------------------------------------- A  the real hear()
print("A  the real hear(), the real ffmpeg")
check(is_sound(hear(kind="word", n=1, i=0)), "Hear this word gives a real wav for a plain video")
if MADE.get("hevc"):
    check(is_sound(hear(kind="word", n=1, i=1)), "Hear this word gives a real wav for a 10-bit HEVC mkv")
    check(is_sound(hear(kind="line", n=1)), "Hear this line gives a real wav from a plain video and a 10-bit HEVC mkv placed on their beats")
    check(is_sound(hear(kind="word", n=7, i=0)), "Hear this word gives a real wav for a 10-bit HEVC mkv that has two sound tracks and a subtitle")
if MADE.get("folder"):
    check(is_sound(hear(kind="word", n=3, i=0)), "Hear this word gives a real wav for a video found through a folder (looked up by its own file name)")
    check(is_sound(hear(kind="line", n=3)), "Hear this line gives a real wav for a video found through a folder")

# ---------------------------------------------------------------------------------------------------- B  no silent null
print("B  every way it used to answer null")
check(why_of(hear(kind="word", n=2, i=0)) == ms.PREVIEW_NO_CLIP_WORDS, "a word nobody says (a gap) answers a plain sentence")
check(why_of(hear(kind="word", n=2, i=1)) == ms.PREVIEW_NO_CLIP_WORDS, "a word cut off at the end of the film answers a plain sentence")
check(why_of(hear(kind="line", n=6)) == ms.PREVIEW_NO_LINE_WORDS, "a line with no placed word answers a plain sentence")
check(why_of(hear(kind="alt", n=1, i=0)) == ms.PREVIEW_OTHER_TAKES_WORDS, "another take answers a plain sentence")
check(why_of(hear(kind="word", n=4, i=0)) == ms.PREVIEW_MOVED_WORDS, "a word whose video is no longer there answers a plain sentence")
check(why_of(hear(kind="line", n=4)) == ms.PREVIEW_MOVED_WORDS, "a line with a video that is no longer there answers a plain sentence")
check(why_of(hear(kind="word", n=5, i=0)) == ms.PREVIEW_CANNOT_WORDS, "a file ffmpeg cannot read answers the sentence that Make the film uses the real audio")
check(why_of(hear(kind="line", n=5)) == ms.PREVIEW_CANNOT_WORDS, "a line with a file ffmpeg cannot read answers the same sentence")
real_run = ms.subprocess.run


class _Proc:
    def __init__(self, rc):
        self.returncode, self.stdout, self.stderr = rc, b"", b"Error at some-file.mkv"


def timed_out(cmd, *a, **k):
    raise subprocess.TimeoutExpired(cmd, 1)


def cannot_start(cmd, *a, **k):
    raise OSError("no such program")


def tiny_sound(cmd, *a, **k):
    Path(cmd[-1]).write_bytes(b"RIFF....")          # a few bytes at the place the sound goes, and an ending that says all is well
    return _Proc(0)


hear_dir = tmp / "work" / "hear"
before = sorted(p.name for p in hear_dir.glob("*.wav"))
for what, fake in (("ffmpeg taking too long", timed_out), ("ffmpeg that cannot start", cannot_start), ("ffmpeg ending well but making no sound", lambda cmd, *a, **k: _Proc(0)),
                   ("ffmpeg ending well but leaving only a few bytes", tiny_sound)):
    ms.subprocess.run = fake
    try:
        try:
            r = hear(kind="word", n=1, i=0)
        except Exception as e:  # noqa: BLE001
            r = "raised " + type(e).__name__
    finally:
        ms.subprocess.run = real_run
    check(why_of(r) == ms.PREVIEW_CANNOT_WORDS, f"{what} answers the plain sentence ({r if not isinstance(r, dict) else 'ok'})")
leftovers = [p for p in hear_dir.glob("*.wav") if p.name not in before]
check(not leftovers, "no half-made sound file is left behind after a failure")
S["plan"] = None
check(why_of(hear(kind="word", n=1, i=0)) == ms.PREVIEW_NO_PLAN_WORDS, "no plan yet answers a plain sentence")
S["plan"] = {"rows": ROWS}

# ---------------------------------------------------------------------------------------------------- C  null only when not valid
print("C  null only for a request that is not valid at all")
for what, req in (("an unknown kind", dict(kind="song", n=1)), ("no line number", dict(kind="line")), ("line number 0", dict(kind="line", n=0)), ("a line number as text", dict(kind="line", n="1")),
                  ("a line that is not in the plan", dict(kind="word", n=99, i=0)), ("a word number past the line", dict(kind="word", n=1, i=5)), ("a negative word number", dict(kind="word", n=1, i=-1)),
                  ("a word number as text", dict(kind="word", n=1, i="0")), ("a true as the line number", dict(kind="line", n=True))):
    check(hear(**req) is None, f"not valid: {what} answers null")

# ---------------------------------------------------------------------------------------------------- E  the sentences
print("E  the sentences")
check(ms.PREVIEW_CANNOT_WORDS == "This video cannot be played for a preview here; Make the film uses the real audio.", "the cannot-be-played sentence is the one the owner asked for")
SENT = [ms.PREVIEW_CANNOT_WORDS, ms.PREVIEW_NO_PLAN_WORDS, ms.PREVIEW_NO_CLIP_WORDS, ms.PREVIEW_NO_LINE_WORDS, ms.PREVIEW_MOVED_WORDS, ms.PREVIEW_OTHER_TAKES_WORDS]
check(all(s.isascii() and s.endswith(".") and not re.search(r"[A-Za-z]:|\\|/|\.(mkv|mp4)", s) for s in SENT) and len(set(SENT)) == len(SENT), "every sentence is plain ASCII, ends in a full stop, holds no path or file name, and no two are the same")

# ---------------------------------------------------------------------------------------------------- D  the page
print("D  the page script (node)")
DRIVER = r"""
const fs = require('fs'), vm = require('vm');
const src = fs.readFileSync(process.argv[2], 'utf8').replace(/\r\n/g, '\n');
const fix = fs.readFileSync(process.argv[3], 'utf8');
const cut = (a, b) => { const i = src.indexOf(a), j = src.indexOf(b, i); if (i < 0 || j < 0) throw new Error('page text not found: ' + a); return src.slice(i, j); };
const consts = cut("  const PRACTICE_SOUND_WORDS", "  const say = ");
const hearSrc = cut("  function stopAudio()", "  // ---- the three steps ----");
const apiSrc = cut("  function apiHost(o) {", "  let host = null;");
const out = [];
function run(host, S0) {
  const log = [];
  const ctxs = [];
  class Ctx { constructor() { log.push('context'); ctxs.push(this); this.currentTime = 0; this.destination = {}; }
    createOscillator() { return { frequency: {}, connect() {}, start() { log.push('tone'); }, stop() {} }; }
    createGain() { return { gain: { setValueAtTime() {}, exponentialRampToValueAtTime() {} }, connect() {} }; } close() {} }
  const player = { src: '', paused: false, play: async () => { log.push('player'); }, pause() {} };
  const sandbox = { window: { AudioContext: Ctx }, document: { getElementById: id => id === 'player' ? player : null }, host, S: S0,
    $: id => id === 'player' ? player : null, say: t => log.push('say:' + t), err: t => log.push('err:' + t) };
  vm.runInNewContext(consts + '\n' + hearSrc + '\nthis.hear = hear;', sandbox);
  return sandbox.hear({ kind: 'line', n: 1 }).then(() => log);
}
const plan = () => ({ audio: null, heard: [], plan: { lines: [{ words: [{ w: 'a', status: 'whole', speaker_id: 's', beat_s: 1, end_s: 1.5 }] }], cast: [{ id: 's' }] } });
(async () => {
  out.push(['why', await run({ hear: async () => ({ why: 'SAID IT' }) }, plan())]);
  out.push(['nullreal', await run({ hear: async () => null }, plan())]);
  out.push(['nullpractice', await run({ hear: async () => null, practiceSound: true }, plan())]);
  out.push(['url', await run({ hear: async () => ({ url: 'blob:x' }) }, plan())]);
  out.push(['throws', await run({ hear: async () => { throw new Error('BROKE'); } }, plan())]);
  // the real host object: a why from the server reaches the page, with no sound fetched
  const store = {};
  const fetched = [];
  const sb = { location: { search: '?t=tok' }, sessionStorage: { getItem: k => store[k] || null, setItem: (k, v) => { store[k] = v; } }, URLSearchParams, URL: { revokeObjectURL() {}, createObjectURL: () => 'blob:y' },
    fetch: async (p) => { fetched.push(p); return { ok: true, json: async () => ({ why: 'FROM SERVER' }) }; } };
  vm.runInNewContext(apiSrc + '\nthis.apiHost = apiHost;', sb);
  const api = sb.apiHost();
  out.push(['api', { why: await api.hear({ kind: 'word', n: 1, i: 0 }), fetched, practice: api.practiceSound === true }]);
  sb.fetch = async () => ({ ok: true, json: async () => null });
  out.push(['apinull', await api.hear({ kind: 'word', n: 1, i: 0 })]);
  out.push(['fixture', /practiceSound:\s*true/.test(fix)]);
  console.log(JSON.stringify(out));
})().catch(e => { console.log('DRIVER ERROR ' + e.stack); process.exit(1); });
"""
if NODE:
    (tmp / "driver.js").write_text(DRIVER, encoding="utf-8")
    import json
    p = subprocess.run([NODE, str(tmp / "driver.js"), str(TOOLS / "maker-song" / "song.js"), str(TOOLS / "maker-song" / "fixture.js")], capture_output=True, text=True, encoding="utf-8")
    try:
        got = dict(json.loads(p.stdout.strip().splitlines()[-1]))
    except Exception:  # noqa: BLE001
        got = {}
        print("  driver said:", (p.stdout + p.stderr)[-300:])
    check(bool(got), "the page driver ran")
    w = got.get("why", [])
    check(w == ["err:SAID IT"], f"the page shows the sentence the maker gave and plays nothing at all ({w})")
    n = got.get("nullreal", [])
    check(len(n) == 1 and n[0].startswith("err:") and "context" not in n and "tone" not in n, f"a page with real sound and an answer of null says nothing was played and never plays a tone silently ({n})")
    t = got.get("nullpractice", [])
    check("tone" in t and t and t[0].startswith("say:This is only a practice sound, not the real clip.") and t.index("tone") > 0 and t.index("context") > 0, f"the practice page labels its tones as a practice sound BEFORE playing them ({t})")
    check(t and t[-1].startswith("say:This is only a practice sound, not the real clip."), f"the label is still said after the tones start ({t[-1:]})")
    u = got.get("url", [])
    check(u == ["player", "err:", "say:Playing."], f"a real sound plays in the player and no tone ({u})")
    x = got.get("throws", [])
    check(x == ["err:BROKE"], f"an error from the maker is shown and no tone is played ({x})")
    a = got.get("api", {})
    check(a.get("why") == {"why": "FROM SERVER"} and len(a.get("fetched", [])) == 1 and not a.get("practice"), f"the real host passes the maker's sentence on, fetches no sound, and has no practice sound ({a})")
    check(got.get("apinull") is None, "the real host passes an answer of null on as null")
    check(got.get("fixture") is True, "the practice build's host is the only one that says it has no real sound")

check(not TK_HITS0 and not DIALOG_REFUSED0, "no picker or dialog was reached (the stubs and the guard were never hit)")
shutil.rmtree(tmp, ignore_errors=True)
print("RESULT: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
