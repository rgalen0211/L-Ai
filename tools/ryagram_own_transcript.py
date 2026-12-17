"""A TRANSCRIPT YOU ALREADY HAVE (BUILDER 12-15, Ryan): the desktop app's card for giving a video's subtitles or transcript (.srt, .vtt or
.txt) instead of having the video listened to. Standard library only.

The engine does the work (Ryagram ryagram/local/own_transcript.py): it keeps the text in the saved-words folder (own-transcripts/, keyed by the
video's content, so it is reused for that video in any folder), lines its words up with the sound, listens to a few short stretches to
check, and says in one plain sentence when they do not line up (the video is then listened to as before). This file only:

  * opens the operating system's own dialogs (a video, then a transcript file): paths on this computer, never an upload;
  * runs `python -m ryagram.local.own_transcript add | list | remove | check --json` with the same environment as every engine run
    (ryagram_words_cache.child_env), and shows its answers;
  * serves the card's script (/own-transcript.js).

Nothing here touches the network, and no word of a transcript is shown on the page or written to the activity log (names and counts only).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import ryagram_words_cache as WC

EXTS = (".srt", ".vtt", ".txt")
MAX_BYTES = 2_000_000                       # the engine's own limit (owntext.MAX_BYTES): refused here first, in the same words
VIDEO_EXTS = (".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v")
MODELS = ("tiny", "base", "small", "medium")
CHECK_TIMEOUT_S = 3 * 3600

CARD = """<section class="logbox" id="own" aria-labelledby="h-own"><h2 id="h-own">A transcript you already have</h2>
<p class="note">Have subtitles or a transcript for one of your videos? Give it here and its words are used instead of listening to the whole video. They are lined up with the sound first, and a few short stretches are listened to as a check; if they do not line up, you are told so and the video is listened to instead. The transcript stays on this computer and is used again whenever that video is.</p>
<div class="row"><button id="own-video" type="button" class="button secondary">Choose the video&hellip;</button><span id="own-video-name" class="note">No video chosen</span></div>
<div class="row"><button id="own-file" type="button" class="button secondary">Choose its transcript (.srt, .vtt or .txt)&hellip;</button><span id="own-file-name" class="note">No transcript chosen</span></div>
<div class="row"><button id="own-add" type="button" class="button primary" disabled aria-describedby="own-add-why">Use this transcript</button><span id="own-add-why" class="note">Choose the video and its transcript first.</span></div>
<p id="own-msg" class="note" role="status" aria-live="polite"></p>
<h3 id="h-own-list" hidden>Transcripts kept on this computer</h3>
<ul id="own-list" class="calibrate-list" aria-labelledby="h-own-list"></ul>
</section>
"""
SCRIPT_TAG = '<script src="/own-transcript.js"></script>'

#: the one check running now (a check listens to short stretches: a minute or more on a long video)
JOB: dict = {"running": False, "video": "", "started": 0.0, "done": None}
_LOCK = threading.Lock()


class OwnProblem(ValueError):
    """A plain sentence for the person."""


def pick_transcript() -> str:
    """The operating system's own file dialog for ONE transcript file. "" when closed."""
    code = ("import tkinter as tk\nfrom tkinter import filedialog\nr = tk.Tk(); r.withdraw(); r.attributes('-topmost', True)\n"
            "res = filedialog.askopenfilename(title='Choose the transcript', filetypes=[('Subtitles or transcript', '*.srt *.vtt *.txt')])\n"
            "import json; print(json.dumps(res or ''))")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", timeout=600)
    try:
        return str(json.loads(r.stdout.strip().splitlines()[-1]))
    except Exception:  # noqa: BLE001
        return ""


def run_engine(engine, work, args, timeout=120) -> dict:
    """One `own_transcript` command in the engine, its --json answer as a dict. A refusal comes back as {"error": sentence}."""
    if not engine:
        raise OwnProblem("This app does not know where the Ryagram engine is, so a transcript cannot be kept.")
    env = WC.child_env(engine, work)
    if not env.get(WC.ENV_NAME):
        raise OwnProblem("Choose a work folder first: the transcript is kept in its saved-words folder.")
    cmd = [sys.executable, "-m", "ryagram.local.own_transcript", *args, "--json"]
    try:
        p = subprocess.run(cmd, cwd=str(engine), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        raise OwnProblem("That took too long and was stopped.") from None
    lines = [ln for ln in (p.stdout or "").splitlines() if ln.startswith("{")]
    if not lines:
        raise OwnProblem("The engine did not answer (it may need updating to a version that takes transcripts).")
    try:
        got = json.loads(lines[-1])
    except ValueError:
        raise OwnProblem("The engine's answer could not be read.") from None
    return got if isinstance(got, dict) else {"error": "The engine's answer could not be read."}


def _video(path) -> Path:
    p = Path(str(path or ""))
    if not str(path or "").strip() or not p.is_absolute() or not p.is_file():
        raise OwnProblem("Choose the video first.")
    if p.suffix.lower() not in VIDEO_EXTS:
        raise OwnProblem("That is not a video this app reads.")
    return p


def _transcript(path) -> Path:
    p = Path(str(path or ""))
    if not str(path or "").strip() or not p.is_absolute() or not p.is_file():
        raise OwnProblem("Choose the transcript file.")
    if p.suffix.lower() not in EXTS:
        raise OwnProblem("A transcript must be a .srt, .vtt or .txt file.")
    if p.stat().st_size > MAX_BYTES:
        raise OwnProblem(f"That file is too big for a transcript (the limit is {MAX_BYTES // 1000} KB).")
    return p


def _view(t: dict) -> dict:
    """What the page shows of one kept transcript: names, counts and the plain verdict, nothing else."""
    return {"id": str(t.get("id") or "")[:64], "video": str(t.get("video_name") or "")[:200], "file": str(t.get("transcript_name") or "")[:200],
            "kind": str(t.get("kind") or "")[:8], "words": int(t.get("words") or 0), "verdict": t.get("verdict") if t.get("verdict") in ("good", "poor", "unchecked") else None,
            "sentence": str(t.get("sentence") or "")[:400]}


def state(engine, work) -> dict:
    """GET /api/own-transcripts: the kept transcripts and the check running now."""
    try:
        got = run_engine(engine, work, ["list"])
    except OwnProblem as e:
        return {"transcripts": [], "message": str(e), "check": _job_view()}
    items = got.get("transcripts") if isinstance(got.get("transcripts"), list) else []
    return {"transcripts": [_view(t) for t in items if isinstance(t, dict)][:200], "check": _job_view()}


def _job_view() -> dict:
    with _LOCK:
        return {"running": JOB["running"], "video": JOB["video"], "done": JOB["done"]}


def start_check(engine, work, video: Path, model: str, act=None) -> None:
    """Line the kept transcript up with the video now (in the background), so Plan does not have to."""
    with _LOCK:
        if JOB["running"]:
            raise OwnProblem("A transcript is being checked already; wait for it to finish.")
        JOB.update(running=True, video=video.name, started=time.time(), done=None)

    def work_():
        done = {"video": video.name, "error": "The check stopped before it finished; the video is listened to as before."}
        try:
            got = run_engine(engine, work, ["check", str(video), "--model", model], timeout=CHECK_TIMEOUT_S)
            done = {"video": video.name, "error": str(got["error"])[:300]} if got.get("error") else {"video": video.name, **_view(got), "used": bool(got.get("used"))}
            if not done.get("error") and not done.get("verdict") and got.get("note"):
                done["error"] = str(got["note"])[:300]          # the engine's reason it was not used (no sound, say), shown as a warning
        except OwnProblem as e:
            done = {"video": video.name, "error": str(e)}
        except Exception:  # noqa: BLE001      (never leave 'being checked' on for ever)
            pass
        finally:
            with _LOCK:
                JOB.update(running=False, done=done)
        if act:
            act("own_transcript_checked", verdict=done.get("verdict") or "error")
    threading.Thread(target=work_, daemon=True).start()


def post(path: str, body: dict, send, engine, work, pick_video, model: str = "small", act=None) -> bool:
    """The card's POST routes. True when the path was one of them (the answer is sent)."""
    if not path.startswith("/api/own-transcript"):
        return False
    log = act or (lambda *_a, **_k: None)
    try:
        if path == "/api/own-transcript/pick-video":
            got = pick_video()
            v = got[0] if got else ""
            send(200, {"video": v, "name": Path(v).name} if v else {"video": None})
        elif path == "/api/own-transcript/pick-file":
            f = pick_transcript()
            send(200, {"file": f, "name": Path(f).name} if f else {"file": None})
        elif path == "/api/own-transcript/add":
            v, t = _video(body.get("video")), _transcript(body.get("file"))
            got = run_engine(engine, work, ["add", str(v), str(t)])
            if got.get("error"):
                raise OwnProblem(str(got["error"])[:300])
            log("own_transcript_added", format=str(got.get("kind") or ""), count=int(got.get("words") or 0))
            m = model if model in MODELS else "small"
            kept = f"Kept {Path(t).name} ({int(got.get('words') or 0)} words) for {v.name}."
            try:
                start_check(engine, work, v, m, act)
            except OwnProblem:                                      # another check is running: the transcript is kept all the same
                send(200, {"message": kept + " Another transcript is being checked now, so this one is lined up the next time the video is used.", "check": _job_view()})
                return True
            send(200, {"message": kept + " Now lining it up with the sound and checking it ...", "check": _job_view()})
        elif path == "/api/own-transcript/check":
            v = _video(body.get("video"))
            start_check(engine, work, v, model if model in MODELS else "small", act)
            send(200, {"message": f"Checking the transcript for {v.name} ...", "check": _job_view()})
        elif path == "/api/own-transcript/remove":
            ident = str(body.get("id") or "")
            if len(ident) != 64 or any(c not in "0123456789abcdef" for c in ident):
                raise OwnProblem("That transcript is not known.")
            got = run_engine(engine, work, ["remove", ident])
            log("own_transcript_removed")
            send(200, {"message": "Forgotten. That video will be listened to again." if got.get("removed") else "There was no transcript kept for that."})
        else:
            send(404, {"error": "Not found."})
    except OwnProblem as e:
        send(200, {"error": str(e)})
    return True


JS = r"""(function () {
  'use strict';
  const T = new URLSearchParams(location.search).get('t') || sessionStorage.getItem('maker-token') || '';
  const $ = (id) => document.getElementById(id);
  const card = $('own');
  if (!card) return;
  let video = null, file = null, polling = null, videos = {};
  async function api(path, body) {
    const r = await fetch(path, { method: body ? 'POST' : 'GET', headers: { 'X-Maker-Token': T, 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined });
    return r.json();
  }
  function say(text, warn) { const m = $('own-msg'); m.textContent = text || ''; m.className = warn ? 'warn' : 'note'; }
  function ready() {
    $('own-add').disabled = !(video && file);
    $('own-add-why').textContent = video && file ? '' : !video && !file ? 'Choose the video and its transcript first.' : !video ? 'Choose the video first.' : 'Choose its transcript first.';
  }
  function row(t) {
    const li = document.createElement('li');
    const head = document.createElement('div'); head.className = 'row';
    const b = document.createElement('span'); b.className = 'badge ' + (t.verdict === 'good' ? 'ok' : t.verdict === 'poor' ? 'warn' : '');
    b.textContent = t.verdict === 'good' ? 'Lined up' : t.verdict === 'poor' ? 'Does not line up' : t.verdict === 'unchecked' ? 'Used, not checked' : 'Not checked yet';
    const name = document.createElement('strong'); name.textContent = t.video;
    const meta = document.createElement('span'); meta.className = 'note'; meta.textContent = t.file + ' \u00b7 ' + t.words + ' words';
    head.append(b, name, meta);
    li.append(head);
    if (t.sentence) { const p = document.createElement('p'); p.className = t.verdict === 'poor' ? 'warn' : 'note'; p.textContent = t.sentence; li.append(p); }
    const act = document.createElement('div'); act.className = 'row';
    if (videos[t.id]) {
      const c = document.createElement('button'); c.type = 'button'; c.className = 'button secondary small'; c.textContent = 'Check again';
      c.addEventListener('click', async () => { const a = await api('/api/own-transcript/check', { video: videos[t.id] }); say(a.error || a.message, !!a.error); if (!a.error) poll(); });
      act.append(c);
    }
    const f = document.createElement('button'); f.type = 'button'; f.className = 'button quiet small'; f.textContent = 'Forget this transcript';
    f.setAttribute('aria-label', 'Forget the transcript for ' + t.video);
    f.addEventListener('click', async () => { const a = await api('/api/own-transcript/remove', { id: t.id }); say(a.error || a.message, !!a.error); load(); });
    act.append(f);
    li.append(act);
    return li;
  }
  async function load() {
    const s = await api('/api/own-transcripts');
    const list = $('own-list'); list.textContent = '';
    (s.transcripts || []).forEach((t) => list.append(row(t)));
    $('h-own-list').hidden = !(s.transcripts || []).length;
    const c = s.check || {};
    if (c.running) { say('Lining up the transcript for ' + c.video + ' with the sound and listening to a few short stretches to check it ...'); poll(); }
    else if (c.done) { say(c.done.error || c.done.sentence || '', !!c.done.error || c.done.verdict === 'poor'); }
    else if (s.message) { say(s.message, true); }
    return s;
  }
  function poll() {
    if (polling) return;
    polling = setInterval(async () => { const s = await load(); if (!(s.check || {}).running) { clearInterval(polling); polling = null; } }, 2000);
  }
  $('own-video').addEventListener('click', async () => {
    const a = await api('/api/own-transcript/pick-video', {});
    if (a.video) { video = a.video; $('own-video-name').textContent = a.name; }
    ready();
  });
  $('own-file').addEventListener('click', async () => {
    const a = await api('/api/own-transcript/pick-file', {});
    if (a.file) { file = a.file; $('own-file-name').textContent = a.name; }
    ready();
  });
  $('own-add').addEventListener('click', async () => {
    $('own-add').disabled = true;
    const a = await api('/api/own-transcript/add', { video: video, file: file });
    say(a.error || a.message, !!a.error);
    if (!a.error) {
      const s = await api('/api/own-transcripts');
      (s.transcripts || []).forEach((t) => { if (t.video === $('own-video-name').textContent) videos[t.id] = video; });
      video = null; file = null; $('own-video-name').textContent = 'No video chosen'; $('own-file-name').textContent = 'No transcript chosen';
      poll();
    }
    ready();
  });
  load();
})();
"""


def js() -> str:
    return JS
