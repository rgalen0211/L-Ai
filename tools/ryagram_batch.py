"""AUTO-BUILD (BUILDER 12-18, Ryan): an opt-in list for people making lots of content. Standard library only.

By default nothing is built until the person presses Build, and that stays so. This card lets them put several requests on a list (what is
set up on the page, or one film per video in a folder) and, ONLY when they tick Auto-build, the app works through the list one item after
another: Plan, then Build, the same two steps and the same checks as the buttons (desktop_maker.start_job / job_status, so every door check,
receipt and clean-up applies unchanged), at low priority so the computer stays usable. A plan that finds missing words is NOT built: that
item fails with the plain reason, as a person would have seen it before pressing Build.

  * The list (queued / being made / done / failed / cancelled, each with a plain sentence) is kept in the work folder (auto-build.json), so
    it survives a restart. The Auto-build tick is never kept: the app always starts with it off.
  * One thing runs at a time: a request from the person or from their AI waits for the list, and the list waits for them.
  * Low priority: the engine runs at below-normal priority on Windows (its ffmpeg children inherit it) and niced on Mac and Linux.
  * The activity log gets counts and outcomes only, never a file name, a folder or a word.
"""
from __future__ import annotations

import json
import os
import secrets
import threading
import time
from pathlib import Path

FILE = "auto-build.json"
MAX_ITEMS = 500
MAX_FOLDER = 200
POLL_S = 1.0
BUSY_WAIT_S = 3.0
BELOW_NORMAL_PRIORITY_CLASS = 0x00004000
STATES = ("queued", "planning", "building", "done", "failed", "cancelled")
BUSY = ("Something is already running here", "A request from your AI is being worked on here")

#: the desktop_maker module (set by setup), the list, the tick, the worker
DM = None
LOCK = threading.RLock()
Q: dict = {"on": False, "items": [], "running": False, "current": None, "waiting": False, "stop": None}


class BatchProblem(ValueError):
    """A plain sentence for the person."""


def setup(dm) -> None:
    """Called by desktop_maker.make_server: load the list (never the tick), and mark anything left half-made by a closed app."""
    global DM
    DM = dm
    with LOCK:
        Q.update(on=False, items=[], running=False, current=None, waiting=False, stop=None)
        try:
            d = json.loads((_file()).read_text(encoding="utf-8"))
            items = d.get("items") if isinstance(d, dict) else None
        except (OSError, ValueError):
            items = None
        for it in items or []:
            if isinstance(it, dict) and it.get("state") in STATES and isinstance(it.get("body"), dict):
                if it["state"] in ("planning", "building"):
                    it.update(state="failed", why="The app was closed while this was being made, so nothing was kept. Press Try again.")
                Q["items"].append(it)
        del Q["items"][MAX_ITEMS:]


def _file() -> Path:
    return Path(DM.STATE["work"]) / FILE


def _save() -> None:
    try:
        f = _file()
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_name(f.name + ".tmp")
        tmp.write_text(json.dumps({"schema": "ryagram.auto-build/0", "items": Q["items"]}, ensure_ascii=True), encoding="utf-8")
        os.replace(tmp, f)
    except OSError:
        pass                                               # the list in memory still runs; it is only not kept for the next start


def low_priority(kwargs: dict, system: str | None = None) -> dict:
    """Popen keyword arguments that start the engine below normal priority (merged with the process-group ones it already has)."""
    out = dict(kwargs)
    if (system or os.name) in ("nt", "Windows"):
        out["creationflags"] = out.get("creationflags", 0) | BELOW_NORMAL_PRIORITY_CLASS
    else:
        out["preexec_fn"] = lambda: os.nice(10)
    return out


def is_batch_job(job) -> bool:
    return bool(job and job.get("batch"))


def busy() -> bool:
    """Is the list working (so a Plan or Build pressed on the page must wait)?"""
    with LOCK:
        return Q["running"]


# ------------------------------------------------------------------------------------------------ the list

def _clean_body(b) -> dict:
    if not isinstance(b, dict) or not isinstance(b.get("recipe"), str) or not b["recipe"]:
        raise BatchProblem("Choose a recipe first.")
    binds = b.get("binds") if isinstance(b.get("binds"), dict) else {}
    binds = {str(k)[:80]: [str(f)[:1000] for f in v][:500] for k, v in binds.items() if isinstance(v, list)}
    out = {"recipe": b["recipe"][:200], "binds": binds, "model": str(b.get("model") or "")[:20]}
    phrase = " ".join(str(b.get("phrase") or "").split())[:200]
    if phrase:
        out["phrase"] = phrase
    return out


def _label(body: dict) -> str:
    names = [Path(str(f).split("#")[0]).name for fs in body["binds"].values() for f in fs]
    what = ", ".join(names[:3]) + (f" and {len(names) - 3} more" if len(names) > 3 else "") if names else "no videos yet"
    words = body.get("phrase") or ""
    return (f"\u201c{words}\u201d from " if words else "") + what


def _new(body: dict, label: str | None = None) -> dict:
    return {"id": secrets.token_hex(6), "state": "queued", "label": (label or _label(body))[:240], "recipe": body["recipe"], "body": body,
            "why": "", "film": "", "added": time.strftime("%Y-%m-%d %H:%M"), "finished": ""}


def add(body) -> dict:
    """Put what is set up on the page on the list."""
    b = _clean_body(body)
    if not any(b["binds"].values()):
        raise BatchProblem("Choose the videos for this recipe first.")
    with LOCK:
        if len(Q["items"]) >= MAX_ITEMS:
            raise BatchProblem(f"The list is full ({MAX_ITEMS}). Clear the finished ones first.")
        it = _new(b)
        Q["items"].append(it)
        _save()
    _act("batch_added", count=1)
    _kick()
    return {"message": f"Added to the list: {it['label']}.", **view()}


def add_folder(body, folder: Path) -> dict:
    """One film per video in `folder` (the engine's own folder rules: which files, what order, how many), each with the recipe and words set
    up on the page. The video goes in the recipe's first slot; any other slot keeps what is chosen on the page."""
    b = _clean_body(body)
    R, E = DM.STATE["R"], DM.STATE["E"]
    try:
        rec = R.parse_recipe(DM.recipe_bytes(b))
    except Exception as e:  # noqa: BLE001
        raise BatchProblem(f"The recipe is refused: {str(e)[:200]}") from None
    slots = [s for s in rec.get("slots", []) if isinstance(s, dict) and s.get("accepts", "video") == "video"]
    if not slots:
        raise BatchProblem("This recipe has no place for a video, so a folder cannot be used with it.")
    if not hasattr(E, "expand_folder"):
        raise BatchProblem("This copy of Ryagram cannot read a whole folder yet. Add the requests one by one.")
    try:
        files, _info = E.expand_folder("slot", Path(folder))
    except E.Refused as e:
        raise BatchProblem(str(e)) from None
    files = [str(getattr(f, "path", f)) for f in files][:MAX_FOLDER]
    if not files:
        raise BatchProblem(f"No videos were found in {Path(folder).name}.")
    slot = slots[0]["id"]
    with LOCK:
        room = MAX_ITEMS - len(Q["items"])
        if room <= 0:
            raise BatchProblem(f"The list is full ({MAX_ITEMS}). Clear the finished ones first.")
        added = 0
        for f in files[:room]:
            nb = {**b, "binds": {**b["binds"], slot: [f]}}
            Q["items"].append(_new(nb, (f"\u201c{b['phrase']}\u201d from " if b.get("phrase") else "") + Path(f).name))
            added += 1
        _save()
    _act("batch_added", count=added)
    _kick()
    more = f" (the list holds {MAX_ITEMS}; the rest were left out)" if added < len(files) else ""
    return {"message": f"Added {added} film{'s' if added != 1 else ''} from {Path(folder).name}, one for each video{more}.", **view()}


def remove(ident) -> dict:
    with LOCK:
        it = _find(ident)
        if it["state"] in ("planning", "building") or it["id"] == Q["current"]:
            raise BatchProblem("That one is being made now. Press Stop the one being made first.")
        Q["items"].remove(it)
        _save()
    return {"message": "Taken off the list.", **view()}


def retry(ident) -> dict:
    with LOCK:
        it = _find(ident)
        if it["state"] not in ("failed", "cancelled"):
            raise BatchProblem("Only a film that failed or was stopped can be tried again.")
        it.update(state="queued", why="", film="", finished="")
        Q["items"].remove(it)
        Q["items"].append(it)                               # to the end of the list
        _save()
    _kick()
    return {"message": "Put back on the list.", **view()}


def clear_finished() -> dict:
    with LOCK:
        n = len(Q["items"])
        Q["items"][:] = [i for i in Q["items"] if i["state"] not in ("done", "failed", "cancelled")]
        gone = n - len(Q["items"])
        _save()
    return {"message": f"Cleared {gone} finished." if gone else "Nothing finished to clear.", **view()}


def set_on(on: bool) -> dict:
    with LOCK:
        Q["on"] = bool(on)
        q = sum(1 for i in Q["items"] if i["state"] == "queued")      # counted before the first one starts
    _act("batch_on" if on else "batch_off")
    if on:
        _kick()
        msg = (f"Auto-build is on: {q} film{'s' if q != 1 else ''} will be made one after another, at low priority." if q
               else "Auto-build is on. Add requests and they are made one after another, at low priority.")
    else:
        msg = "Auto-build is off. The one being made now (if any) is finished; nothing else starts." if Q["running"] else "Auto-build is off. Nothing is built until you press Build."
    return {"message": msg, **view()}


def stop_current() -> dict:
    """Stop the film being made now (its part-made film is deleted, as for Cancel); the list goes on with the next one if Auto-build is on."""
    job = DM.STATE.get("job")
    if not is_batch_job(job) or job["proc"].poll() is not None:
        with LOCK:
            if not Q["current"]:
                return {"message": "Nothing from the list is being made now.", **view()}
            Q["stop"] = Q["current"]                       # it has not started yet (its checks, or waiting its turn): it never starts
        return {"message": "Stopped. Nothing of that film was kept.", **view()}
    with LOCK:
        Q["stop"] = Q["current"]                           # also between its Plan and its Build
    DM.cancel_job()
    return {"message": "Stopped. Nothing of that film was kept.", **view()}


def _find(ident) -> dict:
    for it in Q["items"]:
        if it["id"] == ident:
            return it
    raise BatchProblem("That item is not on the list any more.")


def view() -> dict:
    """What the page shows: the tick, counts, and each item's state, label (file names and the words typed) and sentence. Never a path."""
    with LOCK:
        items = [{k: it[k] for k in ("id", "state", "label", "why", "film", "added", "finished")} for it in Q["items"]]
        counts = {s: sum(1 for i in Q["items"] if i["state"] == s) for s in STATES}
        job = DM.STATE.get("job") if DM else None
        progress = ""
        if Q["running"] and is_batch_job(job) and job["proc"].poll() is None:
            if job["kind"] == "plan" and job.get("of"):
                progress = f"listening: {job['done']} of {job['of']} files"
            elif job["kind"] == "build":
                progress = "cutting and joining"
        elif Q["running"] and Q["current"]:
            progress = "waiting for the film being made above to finish" if Q["waiting"] else "getting ready"
        return {"on": Q["on"], "running": Q["running"], "counts": counts, "items": items, "progress": progress}


# ------------------------------------------------------------------------------------------------ the worker

def _kick() -> None:
    with LOCK:
        if not Q["on"] or Q["running"] or not any(i["state"] == "queued" for i in Q["items"]):
            return
        Q["running"] = True
    threading.Thread(target=_work, daemon=True, name="auto-build").start()


def _work() -> None:
    try:
        while True:
            with LOCK:
                nxt = next((i for i in Q["items"] if i["state"] == "queued"), None) if Q["on"] else None
                if nxt is None:
                    return
                Q["stop"] = None
                Q["current"] = nxt["id"]                   # still 'queued' until its Plan really starts (it may wait for one the person started)
            try:
                _make(nxt)
            except Exception as e:  # noqa: BLE001      never leave an item 'being made' for ever
                _end(nxt, "failed", why=f"Something went wrong here ({type(e).__name__}); nothing was kept. Press Try again.")
    finally:
        with LOCK:
            Q["running"] = False
            Q["current"] = None
            Q["waiting"] = False
            _save()


def _end(it, state, why="", film="") -> None:
    with LOCK:
        it.update(state=state, why=why[:400], film=film[:240], finished=time.strftime("%Y-%m-%d %H:%M"))
        _save()
    _act("batch_item_end", outcome=state)


def _start(kind, it) -> bool:
    """Start Plan or Build for the item, waiting while something else runs. False when the item ended instead (refused, or Auto-build off)."""
    body = {**it["body"], "_batch": True}
    while True:
        with LOCK:
            if Q["stop"] == it["id"]:
                Q["waiting"] = False
                _end(it, "cancelled", why="Stopped before it was made. Nothing was kept.")
                return False
        try:
            DM.start_job(kind, body)
            with LOCK:
                Q["waiting"] = False
            return True
        except DM.Problem as e:
            msg = str(e)
            if not msg.startswith(BUSY):
                _end(it, "failed", why=msg)
                return False
        with LOCK:
            Q["waiting"] = True
            if not Q["on"]:
                Q["waiting"] = False
                it.update(state="queued")                  # it never started: back to waiting
                _save()
                return False
        time.sleep(BUSY_WAIT_S)


def _wait() -> dict:
    while True:
        st = DM.job_status()
        if st.get("state") != "running":
            return st
        time.sleep(POLL_S)


def _make(it) -> None:
    pc = DM.precheck(it["body"])
    if not pc["ok"]:
        _end(it, "failed", why="Not ready: " + " ".join(_sentence(p) for p in pc["problems"][:2]))
        return
    if not _start("plan", it):
        return
    with LOCK:
        it["state"] = "planning"
        _save()
    st = _wait()
    if st["state"] == "cancelled":
        _end(it, "cancelled", why="Stopped while listening. Nothing was kept.")
        return
    if st["state"] == "gaps":
        gaps = ", ".join(f"\u201c{g}\u201d" for g in ((st.get("plan") or {}).get("gaps") or [])[:5])
        _end(it, "failed", why=f"Not built: these words were not found in its videos: {gaps}. Change the words or the videos, then Try again." if gaps
             else "Not built: some words were not found in its videos.")
        return
    if st["state"] != "planned":
        _end(it, "failed", why=f"The plan stopped: {_sentence(st.get('words') or 'it did not finish')} Nothing was kept. Press Try again.")
        return
    with LOCK:
        it["state"] = "building"
        _save()
    if not _start("build", it):
        return
    st = _wait()
    if st["state"] == "built":
        skipped = st.get("skipped") or []
        _end(it, "done", film=Path(st.get("path") or "").name,
             why=f"Made. Left out because they were not found: {', '.join(skipped[:5])}." if skipped else "Made.")
    elif st["state"] == "cancelled":
        _end(it, "cancelled", why="Stopped while it was being made. Nothing was kept.")
    else:
        _end(it, "failed", why=f"The film was not made: {_sentence(st.get('words') or 'it did not finish')} Nothing was kept. Press Try again.")


def _sentence(t) -> str:
    t = " ".join(str(t).split())
    return t if t.endswith((".", "!", "?")) else t + "."


def _act(ev, **fields) -> None:
    try:
        DM.act(ev, **fields)
    except Exception:  # noqa: BLE001
        pass


# ------------------------------------------------------------------------------------------------ routes and page

def post(path: str, body: dict, send) -> bool:
    if not path.startswith("/api/batch"):
        return False
    try:
        if path == "/api/batch/add":
            send(200, add(body.get("request")))
        elif path == "/api/batch/add-folder":
            try:
                got = DM.pick_folder_path()
            except DM.FP.NothingChosen as e:
                raise BatchProblem(str(e)) from None
            send(200, add_folder(body.get("request"), Path(got)) if got else {"message": "", **view()})
        elif path == "/api/batch/on":
            send(200, set_on(body.get("on") is True))
        elif path == "/api/batch/remove":
            send(200, remove(str(body.get("id") or "")))
        elif path == "/api/batch/retry":
            send(200, retry(str(body.get("id") or "")))
        elif path == "/api/batch/clear":
            send(200, clear_finished())
        elif path == "/api/batch/stop":
            send(200, stop_current())
        else:
            send(404, {"error": "Not found."})
    except BatchProblem as e:
        send(200, {"error": str(e), **view()})
    return True


CARD = """<section class="logbox" id="batch" aria-labelledby="h-batch"><h2 id="h-batch">Auto-build: make many films in a row</h2>
<p class="note">For making lots of films. Put requests on this list, then tick Auto-build: each one is planned and built in turn, at low priority so your computer stays usable. A plan that cannot find all the words is not built; it is marked failed with the reason. With Auto-build off, nothing is built until you press Build.</p>
<div class="row"><button id="batch-add" type="button" class="button secondary">Add what is set up above</button><button id="batch-folder" type="button" class="button secondary">Add one film for each video in a folder&hellip;</button></div>
<label class="row" for="batch-on"><input type="checkbox" id="batch-on"> <span>Auto-build: make everything on this list, one after another, without pressing Build</span></label>
<p id="batch-msg" class="note" role="status" aria-live="polite"></p>
<p id="batch-counts" class="note"></p>
<div class="row" id="batch-tools" hidden><button id="batch-stop" type="button" class="button secondary small" hidden>Stop the one being made</button><button id="batch-clear" type="button" class="button quiet small">Clear finished</button></div>
<ol id="batch-list" class="calibrate-list" aria-labelledby="h-batch"></ol>
</section>
"""
SCRIPT_TAG = '<script src="/auto-build.js"></script>'

JS = r"""(function () {
  'use strict';
  const T = new URLSearchParams(location.search).get('t') || sessionStorage.getItem('maker-token') || '';
  const $ = (id) => document.getElementById(id);
  if (!$('batch')) return;
  let timer = null;
  const NAMES = { queued: 'Queued', planning: 'Listening', building: 'Being made', done: 'Done', failed: 'Failed', cancelled: 'Stopped' };
  const BADGE = { done: 'ok', failed: 'warn', cancelled: 'warn', planning: 'soon', building: 'soon', queued: '' };
  async function api(path, body) {
    const r = await fetch(path, { method: body ? 'POST' : 'GET', headers: { 'X-Maker-Token': T, 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined });
    return r.json();
  }
  function say(text, warn) { const m = $('batch-msg'); m.textContent = text || ''; m.className = warn ? 'warn' : 'note'; }
  function button(text, cls, label, fn) { const b = document.createElement('button'); b.type = 'button'; b.className = 'button ' + cls + ' small'; b.textContent = text; b.setAttribute('aria-label', label); b.addEventListener('click', fn); return b; }
  function draw(s) {
    $('batch-on').checked = !!s.on;
    const c = s.counts || {};
    const parts = [];
    if (c.planning || c.building) parts.push('1 being made' + (s.progress ? ' (' + s.progress + ')' : ''));
    if (c.queued) parts.push(c.queued + ' queued');
    if (c.done) parts.push(c.done + ' done');
    if (c.failed) parts.push(c.failed + ' failed');
    if (c.cancelled) parts.push(c.cancelled + ' stopped');
    $('batch-counts').textContent = parts.length ? parts.join(' \u00b7 ') : 'The list is empty.';
    const list = $('batch-list'); list.textContent = '';
    (s.items || []).forEach((it) => {
      const li = document.createElement('li');
      const head = document.createElement('div'); head.className = 'row';
      const b = document.createElement('span'); b.className = 'badge ' + (BADGE[it.state] || ''); b.textContent = NAMES[it.state] || it.state;
      const name = document.createElement('span'); name.textContent = it.label;
      head.append(b, name);
      li.append(head);
      const line = it.film ? it.why + ' ' + it.film + ' is in your films folder.' : it.why;
      if (line) { const p = document.createElement('p'); p.className = it.state === 'failed' ? 'warn' : 'note'; p.textContent = line; li.append(p); }
      const act = document.createElement('div'); act.className = 'row';
      if (it.state === 'failed' || it.state === 'cancelled') act.append(button('Try again', 'secondary', 'Try again: ' + it.label, () => run('/api/batch/retry', { id: it.id })));
      if (it.state !== 'planning' && it.state !== 'building') act.append(button('Take off the list', 'quiet', 'Take off the list: ' + it.label, () => run('/api/batch/remove', { id: it.id })));
      if (act.childNodes.length) li.append(act);
      list.append(li);
    });
    $('batch-tools').hidden = !(s.items || []).length;
    $('batch-stop').hidden = !(c.planning || c.building);
    if (s.running || (s.on && c.queued)) { if (!timer) timer = setInterval(refresh, 2000); }
    else if (timer) { clearInterval(timer); timer = null; }
  }
  async function refresh() { draw(await api('/api/batch')); }
  async function run(path, body) {
    const a = await api(path, body);
    if (a.error) say(a.error, true); else if (a.message) say(a.message);
    if (a.items) draw(a);
  }
  function request() {
    const m = window.RyagramMaker;
    if (!m || !m.reqBody()) { say('Choose a recipe above first.', true); return null; }
    if (m.needsWords()) { say('Type the words for this recipe above first.', true); return null; }
    return m.reqBody();
  }
  $('batch-add').addEventListener('click', () => { const r = request(); if (r) run('/api/batch/add', { request: r }); });
  $('batch-folder').addEventListener('click', () => { const r = request(); if (r) run('/api/batch/add-folder', { request: r }); });
  $('batch-on').addEventListener('change', () => run('/api/batch/on', { on: $('batch-on').checked }));
  $('batch-stop').addEventListener('click', () => run('/api/batch/stop', {}));
  $('batch-clear').addEventListener('click', () => run('/api/batch/clear', {}));
  refresh();
})();
"""


def js() -> str:
    return JS
