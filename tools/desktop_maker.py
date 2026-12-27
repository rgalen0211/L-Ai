"""Desktop maker (INTERNAL prototype, for Sam): a one-page screen on THIS computer for ENGINE's local build. Pick a recipe, see its slots, pick a local video file for each slot (or paste the
`--bind slot=FILE` lines WORKER's `library find --emit-binds` prints), press Plan to see exactly what Build would do, then Build, which runs ENGINE's CLI (`python -m ryagram.local build`).

    py tools/desktop_maker.py [--open] [--engine <the Ryagram folder>] [--recipes <a folder of recipe .json files>] [--work-dir <folder>] [--out-dir <folder>] [--port 8765]

For a person who does not use a terminal: double-click tools/start-maker.bat (it runs this with --open).

What it is not: no upload (the page has no file input and the server never sends or receives file bytes, only paths on this computer), no Supabase, no account, no network call of its own. The server
listens on 127.0.0.1 only; every request must carry a random token that is printed once at start-up and must name the local host (a web page on another site cannot drive it). The page and its script and style
are served by this server under a strict policy (no inline script or style, no outside connections). Plan writes no film; Build writes the MP4 and its receipt to the out folder and everything else to the work folder. A file may be a span of a video: slot=FILE#START_MS-END_MS.
Plan runs ENGINE's own `plan` command (it listens to the files, writes NO film and no receipt, and keeps the words it heard in the work folder so Build does not listen again); before it, this tool runs the door checks (ENGINE's recipe and bind checks, every slot filled, ffmpeg, disk room). Build is allowed only for exactly the files a Plan said were ready.
Stdlib only. The file picker is the operating system's own dialog (tkinter), opened by the server on this computer."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

if str(Path(__file__).resolve().parent) not in sys.path:      # run with -I the program folder is not on the path yet
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import ryagram_folder_pick as FP  # noqa: E402                 # FACES 12-07: the one folder dialog (inside the folder with the Folder box empty takes the open folder)
import ryagram_words_cache as WC                  # FACES 12-07: where the saved-words folder is (never C:), and the environment of each engine run
import ryagram_batch as BATCH                     # BUILDER 12-18 (Ryan): Auto-build, an opt-in list made one after another at low priority
import ryagram_own_transcript as OWNT             # BUILDER 12-15 (Ryan): a transcript the person already has, lined up with the sound instead of listening

HERE = Path(__file__).resolve().parent
MODELS = ("tiny", "base", "small")
#: What a person sees instead of a speech-model name (Ryan 12:22: Sam would not know which to pick). The Whisper names stay in the receipt and the activity log only.
#: The sizes are the real model folders on disk (tiny 75, base 142, small 464 MB). A choice is offered only if the ENGINE offers that model (engine.MODELS), so
#: "Most accurate" appears the day the engine adds the medium model; today the biggest offered is the Balanced one.
PLAIN_MODELS = (
    ("tiny", "Quickest test (very rough)", 75),
    ("base", "Fast (rough)", 142),
    ("small", "Balanced (recommended)", 464),
    ("medium", "Most accurate (slower)", 1530),
)
SHOW_ORDER = ("base", "small", "medium", "tiny")          # the quickest test goes last
DEFAULT_MODEL = "small"     # Balanced: Ryan chose it on 2026-10-20 17:18 ("almost not worth doing anything less")
#: BUILDER 11-21 (Ryan 10:11: sell what exists): who a person contacts when something goes wrong. A build names it (--support, from
#: make_app_bundle --support-contact); plain characters only, so it is safe in the page and in its script. Never a name from the page.
SUPPORT_DEFAULT = "the person or company that gave you this app"
SUPPORT_OK = re.compile(r"^[A-Za-z0-9 .,@:/_\-]{1,120}$")


def support() -> str:
    return STATE.get("support") or SUPPORT_DEFAULT


EXIT_HELP = {
    0: ("Done.", "Nothing more to do."),
    1: ("Something unexpected went wrong.", "Press Plan again. If it happens again, send the lines below to {support}; nothing was kept as a film."),
    2: ("Refused: the recipe or one of the files is not right, so nothing was run.", "Read the lines below: they name the file or slot. Fix it, then press Plan again."),
    3: ("Nobody says some of these words in your videos.", "Try different words, or add more videos."),
    4: ("Blocked: the build tried to use the network, which it must not. Nothing was kept.", "Do not use this film. Tell {support} exactly what you chose, and send the lines below."),
    5: ("Cancelled.", "Anything half-made is in the work folder; no film was kept. Press Plan to start again."),
}
STATE = {"engine": None, "recipes": None, "work": None, "out": None, "token": "", "port": 0, "job": None, "planned": None, "R": None, "E": None}
LOCK = threading.RLock()


# ---------------------------------------------------------------------------------------------------- engine

def load_engine(engine_dir: Path):
    """Import ENGINE's recipe and local-build modules from the checkout (read-only; nothing in it is run except these imports)."""
    if not (engine_dir / "ryagram" / "local" / "engine.py").is_file():
        raise SystemExit(f"{engine_dir} has no ryagram/local/engine.py: point --engine at a Ryagram checkout that has the local build (branch local-mvp).")
    sys.path.insert(0, str(engine_dir))
    from ryagram import recipe as R  # noqa: PLC0415
    from ryagram.local import engine as E  # noqa: PLC0415
    return R, E


def list_recipes(folder: Path) -> list[dict]:
    R = STATE["R"]
    out = []
    for p in sorted(folder.glob("*.json")):
        try:
            rec = R.parse_recipe(p.read_bytes())
        except Exception as e:  # noqa: BLE001
            out.append({"file": p.name, "ok": False, "problem": str(e)[:200]})
            continue
        out.append({"file": p.name, "ok": True, "name": rec["name"], "slots": [{"id": s["id"], "label": s["label"], "multiple": bool(s["multiple"]), "optional": bool(s.get("optional", False)), "accepts": s["accepts"]} for s in rec["slots"]],
                    "find": (rec.get("find") or {}).get("text", ""), "has_find": isinstance(rec.get("find"), dict), "op": (rec.get("find") or {}).get("op", "words")})
    return out


def _phrase(body: dict) -> str:
    """The words the person typed on the page (one line, at most 200 letters), or "" to keep the words in the recipe file."""
    return " ".join(str(body.get("phrase") or "").split())[:200]


def recipe_bytes(body: dict) -> bytes:
    """The recipe as it will be run: the file as it is, or (when words were typed on the page) a copy whose find text is those words. The recipe file itself is never changed."""
    raw = recipe_path(body.get("recipe")).read_bytes()
    typed = _phrase(body)
    if not typed:
        return raw
    d = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(d, dict) or not isinstance(d.get("find"), dict) or d["find"].get("text") == typed:
        return raw
    d["find"]["text"] = typed
    return json.dumps(d, indent=1, ensure_ascii=False).encode("utf-8")


def recipe_file_for(body: dict) -> Path:
    """The recipe file to hand to the engine: the original, or the copy with the typed words, saved in this choice's own work folder."""
    orig = recipe_path(body.get("recipe"))
    data = recipe_bytes(body)
    if data == orig.read_bytes():
        return orig
    copy = _work_for(body) / "recipe-with-typed-words.json"
    copy.parent.mkdir(parents=True, exist_ok=True)
    copy.write_bytes(data)
    return copy


def recipe_path(name: str) -> Path:
    p = (STATE["recipes"] / Path(str(name)).name)           # the file NAME only: no folder tricks
    if p.suffix.lower() != ".json" or not p.is_file() or p.parent.resolve() != STATE["recipes"].resolve():
        raise Problem("That recipe is not in the recipes folder.")
    return p


class Problem(ValueError):
    """A sentence for the person."""


# ---------------------------------------------------------------------------------------------------- binds

BIND_RE = re.compile(r"^(?:--bind\s+)?(?P<slot>[a-z][a-z0-9-]{0,23})=(?P<file>.+)$")


def parse_pasted(text: str) -> tuple[dict, list[str]]:
    """Lines like `--bind source-1=C:\\clips\\a.mp4` or `source-1=C:\\clips\\a.mp4` (quotes allowed) to {slot: [paths]}; lines that do not fit are returned in words, never guessed."""
    binds: dict[str, list[str]] = {}
    bad: list[str] = []
    for n, line in enumerate(str(text or "").splitlines(), 1):
        t = line.strip()
        if not t or t.startswith("#"):
            continue
        m = BIND_RE.match(t)
        if not m:
            bad.append(f"line {n}: not a slot=file line")
            continue
        f = m.group("file").strip()
        if len(f) >= 2 and f[0] == f[-1] and f[0] in "\"'":
            f = f[1:-1]
        binds.setdefault(m.group("slot"), []).append(f)
    return binds, bad


def _listen_seconds(b):
    """What the engine will listen to for this file: the span when one is given, else the whole file."""
    if b.start_ms is not None:
        return (b.end_ms - b.start_ms) / 1000
    return media_seconds(b.path)


def _bind_args(raw) -> list[str]:
    return [f"{slot}={f}" for slot, files in (raw.items() if isinstance(raw, dict) else []) for f in (files if isinstance(files, list) else [])]


def _span(b) -> str:
    return "" if b.start_ms is None else f", only {b.start_ms / 1000:.2f} to {b.end_ms / 1000:.2f} s"


ADDON_STEP = 'Type this in a PowerShell window, then double-click this file again:  python -m pip install faster-whisper "av<19"'


def faster_whisper_missing() -> bool:
    """Is the speech add-on (faster-whisper) missing from the Python that runs the maker? Found without importing it (it is big)."""
    import importlib.util
    return importlib.util.find_spec("faster_whisper") is None


def offered_models() -> tuple:
    """The models this engine will run, as far as the maker knows them."""
    known = {n for n, _l, _m in PLAIN_MODELS}
    got = tuple(m for m in tuple(getattr(STATE.get("E"), "MODELS", ()) or ()) if m in known)
    return got or MODELS


def model_label(name) -> str:
    return next((l for n, l, _m in PLAIN_MODELS if n == name), "this setting")


def model_mb(name) -> int:
    return next((m for n, _l, m in PLAIN_MODELS if n == name), 0)


def model_choices() -> list:
    """What the list on the page offers, in the order a person reads it: the name for a person, the size, and whether it is already on this computer (None = not known)."""
    root = os.environ.get("RYAGRAM_MODEL_DIR")
    have = models_present(root) if root else None
    off = offered_models()
    return [{"name": n, "label": model_label(n), "mb": model_mb(n), "ready": (n in have) if have is not None else None} for n in SHOW_ORDER if n in off]


def default_model(choices=None) -> str:
    """Balanced when it is ready (or when nothing is known); else the first choice that IS on this computer, so the first Plan never starts on a missing download."""
    choices = choices if choices is not None else model_choices()
    by = {c["name"]: c for c in choices}
    if DEFAULT_MODEL in by and by[DEFAULT_MODEL]["ready"] is not False:
        return DEFAULT_MODEL
    return next((c["name"] for c in choices if c["ready"]), DEFAULT_MODEL if DEFAULT_MODEL in by else (choices[0]["name"] if choices else DEFAULT_MODEL))


def model_hint() -> str:
    return "Balanced works for most videos. Pick Fast for a quick try" + (", Most accurate if words come out wrong" if "medium" in offered_models() else "") + "."


def models_present(root) -> list[str]:
    """Which listening models have their weights in this folder (the layout the engine's model download writes: models--Systran--faster-whisper-<size>/snapshots/<id>/model.bin)."""
    root = Path(root)
    return [m for m, _l, _s in PLAIN_MODELS if any(root.glob(f"models--Systran--faster-whisper-{m}/snapshots/*/model.bin"))]


def missing_model_sentence(model: str) -> str:
    label, mb = model_label(model), model_mb(model)
    return (f"The \u201c{label}\u201d listening model is not on this computer yet (about {mb} MB, downloaded once). "
            f"Press \u201cDownload the listening model\u201d on this page, wait for it to finish, then press Plan again.")


def _download_mod():
    """tools/model_download.py sits beside this file: the ONE place this app fetches a listening model (fixed host, pinned sizes and SHA-256)."""
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    import model_download
    return model_download


DL = {"state": "idle", "model": "", "done": 0, "total": 0, "file": "", "message": "", "cancel": None}
DL_LOCK = threading.Lock()


def model_dl_status() -> dict:
    with DL_LOCK:
        d = {k: DL[k] for k in ("state", "model", "done", "total", "file", "message")}
    d["can"] = bool(os.environ.get("RYAGRAM_MODEL_DIR"))
    d["host"] = _download_mod().HOST
    return d


def _model_dl_run(model: str, root: str, cancel) -> None:
    md = _download_mod()

    def progress(done, total, name):
        with DL_LOCK:
            DL.update(done=done, total=total, file=name)

    try:
        md.download(model, root, progress=progress, cancel=cancel)
        end, msg, ev = "done", f"Done. The \u201c{model_label(model)}\u201d listening model is ready.", "model_download_done"
    except md.Cancelled:
        end, msg, ev = "cancelled", "Cancelled. Nothing was kept.", "model_download_cancelled"
    except md.ModelRefused as e:
        end, msg, ev = "failed", str(e), "model_download_failed"
    except Exception:  # noqa: BLE001
        end, msg, ev = "failed", "Something unexpected went wrong with the download. Nothing was kept. Try again; if it happens again, contact " + support() + ".", "model_download_failed"
    with DL_LOCK:
        DL.update(state=end, message=msg, cancel=None)
    act(ev, model=model)


def model_dl_start(model: str) -> dict:
    md = _download_mod()
    root = os.environ.get("RYAGRAM_MODEL_DIR")
    if not root:
        raise Problem("This copy does not know where to keep the listening model, so it cannot download one.")
    if model not in offered_models():
        raise Problem("Pick one of the choices in the listening list on the page.")
    try:
        info = md.model_info(model)
    except md.ModelRefused as e:
        raise Problem(str(e)) from None
    with DL_LOCK:
        if DL["state"] == "running":
            raise Problem("A download is already running.")
        cancel = threading.Event()
        DL.update(state="running", model=model, done=0, total=info["total_bytes"], file="", message="", cancel=cancel)
    act("model_download_started", model=model)
    threading.Thread(target=_model_dl_run, args=(model, root, cancel), daemon=True).start()
    return model_dl_status()


def model_dl_cancel() -> dict:
    with DL_LOCK:
        c = DL.get("cancel")
    if c is not None:
        c.set()
    return model_dl_status()


def precheck(body: dict) -> dict:
    """The door checks, before ENGINE's plan is run (fast, writes nothing): ENGINE's own recipe check and bind check, every slot filled, ffmpeg, disk room."""
    R, E = STATE["R"], STATE["E"]
    problems: list[str] = []
    rec = None
    try:
        rec = R.parse_recipe(recipe_bytes(body))
    except Problem as e:
        problems.append(str(e))
    except Exception as e:  # noqa: BLE001
        problems.append(f"The recipe is refused: {str(e)[:200]}")
    model = body.get("model") or default_model()
    if model not in offered_models():
        problems.append("Pick one of the choices in the listening list on the page.")
    mroot = os.environ.get("RYAGRAM_MODEL_DIR")
    if model in offered_models() and mroot and model not in models_present(mroot):
        problems.append(missing_model_sentence(model))
    if faster_whisper_missing():
        problems.append('The speech add-on is not installed on this PC. Type this in a PowerShell window, then press Plan again:  python -m pip install faster-whisper "av<19"')
    args = _bind_args(body.get("binds") or {})
    binds: dict = {}
    groups = []                                         # (folder info, the files it gave, the slot): listed ONCE as a folder, not as hundreds of files
    refreshed: list = []                                # FACES 12-07: a chosen folder that holds something else now than when it was chosen (read again, here, by the engine)
    for pair in args:
        try:
            got = E.parse_binds([pair])
            for slot, items in got.items():
                binds.setdefault(slot, []).extend(items)
            for info in getattr(got, "folders", []) or []:
                groups.append((info, list(got.get(info["slot"], []))))
                ch = folder_refreshed(pair.partition("=")[2], got.get(info["slot"], []), info)
                if ch:
                    refreshed.append({"slot": info["slot"], **ch})
        except E.Refused as e:
            problems.append(str(e))
    remember_dirs([b.path for items in binds.values() for b in items])
    lines: list[dict] = []
    if rec:
        extra = sorted(set(binds) - {s["id"] for s in rec["slots"]})
        if extra:
            problems.append("Not a slot of this recipe: " + ", ".join(extra))
        none_filled = not any(binds.get(s["id"]) for s in rec["slots"])
        for s in rec["slots"]:
            items = binds.get(s["id"], [])
            if not items and (not s.get("optional") or (none_filled and s is rec["slots"][0])):       # an OPTIONAL slot may stay empty (ENGINE 89ccb18a); if every slot is empty the first one is named, as the engine does
                problems.append(f"The slot \u201c{s['label']}\u201d has no file yet.")
            if len(items) > 1 and not s["multiple"]:
                problems.append(f"The slot \u201c{s['label']}\u201d takes one file; it has {len(items)}.")
            in_folder = {id(b) for g in groups for b in g[1]}
            entries = [{"name": b.path.name + _span(b), "mb": round(b.path.stat().st_size / 1e6, 1), "seconds": _listen_seconds(b), "key": f"{b.path}|{b.start_ms}|{b.end_ms}"} for b in items if id(b) not in in_folder]
            for info, fl in groups:
                if info["slot"] != s["id"]:
                    continue
                secs_f = [_listen_seconds(b) for b in fl]
                entries.append({"name": f"{info['folder']} (a folder: {info['used']} video{'s' if info['used'] != 1 else ''})", "mb": round(sum(b.path.stat().st_size for b in fl) / 1e6, 1),
                                "seconds": None if any(x is None for x in secs_f) else sum(secs_f), "key": "folder:" + "|".join(str(b.path) for b in fl), "count": len(fl), "message": info["message"]})
            lines.append({"slot": s["id"], "label": s["label"], "files": entries})
    work = STATE["work"]
    anchor = work if work.exists() else work.parent if work.parent.exists() else Path(work.anchor)
    free_gb = round(shutil.disk_usage(anchor).free / 1e9, 1)
    if shutil.which("ffmpeg") is None:
        problems.append("ffmpeg is not on this computer's PATH, and the build cuts the files with it.")
    total_mb = sum(f["mb"] for ln in lines for f in ln["files"])
    if free_gb < max(2.0, total_mb / 1000 * 1.5):
        problems.append(f"Only {free_gb} GB free where the work folder is; choose a drive with more room.")
    film = (re.sub(r"[^A-Za-z0-9._-]+", "-", rec["name"]).strip("-")[:60] or "film") if rec else None
    secs = [f["seconds"] for ln in lines for f in ln["files"]]
    distinct = {f["key"]: f["seconds"] for ln in lines for f in ln["files"]}           # a file (or span) bound to several slots is listened to ONCE: the engine reuses the words it already heard
    total_s = None if (not secs or any(x is None for x in distinct.values())) else sum(distinct.values())
    res = {"ok": not problems, "listen_words": wait_words(total_s, model), "listen_seconds": total_s, "bind_count": sum(f.get("count", 1) for ln in lines for f in ln["files"]),
            "folders": [g[0] for g in groups],
            "film_stamped": f"{film}-<date and time>.mp4" if film else None, "problems": problems, "recipe": rec["name"] if rec else None, "find": (rec.get("find") or {}).get("text", "") if rec else "", "slots": lines, "model": model,
            "film": f"{film}.mp4" if film else None, "model_label": model_label(model), "out_dir": str(STATE["out"]), "free_gb": free_gb, "args": args, "network": "none (the build has a guard that stops any network attempt)"}
    if refreshed:
        res["refreshed"] = refreshed
    return res


def _work_for(body: dict) -> Path:
    """One work folder for one choice of recipe, files and model, so Build reuses the words Plan already heard instead of listening again."""
    key = hashlib.sha1(json.dumps([body.get("recipe"), sorted(_bind_args(body.get("binds") or {})), body.get("model"), _phrase(body)]).encode("utf-8")).hexdigest()[:10]
    return STATE["work"] / key


#: words whose absence turns a sentence into its opposite (CC1 13:31): leaving one out is not a harmless gap, so it is shown before Build, first, as a warning.
NEGATIONS = {"not", "no", "never", "none", "nobody", "nothing", "nowhere", "neither", "nor", "without", "cannot", "hardly", "barely", "refuse", "deny", "denied"}


def meaning_risk(words) -> list[str]:
    out = []
    for w in words or []:
        for t in _wordlist(w):
            if (t in NEGATIONS or t.endswith("n't")) and t not in out:
                out.append(t)
    return out


def _wordlist(text) -> list[str]:
    return re.findall(r"[a-z0-9']+", str(text or "").lower().replace("’", "'"))


def start_job(kind: str, body: dict) -> dict:
    with LOCK:                                      # held from "is something running" to "the job is stored": two quick presses cannot start two jobs
        return _start_job_locked(kind, body)


def _start_job_locked(kind: str, body: dict) -> dict:
    job = STATE["job"]
    if job and job["proc"].poll() is None:
        raise Problem("Something is already running here. Cancel it or wait for it to finish.")
    rr = STATE.get("runner")
    if (rr is not None and rr.busy()) or (STATE.get("songrunner") is not None and STATE["songrunner"].busy()):
        raise Problem("A request from your AI is being worked on here. Cancel it or wait for it to finish.")
    if _amv_running():
        raise Problem("Something is already running here. Cancel it or wait for it to finish.")
    if BATCH.busy() and not body.get("_batch"):
        raise Problem("Auto-build is making the films on its list. Untick Auto-build (the one being made is finished first) or stop it, then press this again.")
    room = clip_room_problem()                      # NEXT-WORKER 76: a site film on the graphics card and too little room for both
    if room:
        raise Problem(room)
    if kind == "build" and blur_refusal():
        raise Problem(blur_refusal())
    pc = precheck(body)
    if not pc["ok"]:
        raise Problem("Fix what is listed first: " + " ".join(pc["problems"][:3]))
    if kind == "build":
        last = STATE.get("planned")
        if not last or last != _plan_key(body):
            raise Problem("Press Plan first for exactly these files, and wait for it to say it is ready.")
    out_dir = STATE["out"]
    stamp = time.strftime("%Y%m%d-%H%M%S")
    out = out_dir / (pc["film"] if kind == "plan" else f"{Path(pc['film']).stem}-{stamp}.mp4")
    cmd = [sys.executable, "-m", "ryagram.local", kind, str(recipe_file_for(body)), "--work-dir", str(_work_for(body)), "--model", pc["model"], "--out", str(out)]
    if kind == "plan":
        cmd.append("--json")
    for a in pc["args"]:
        cmd += ["--bind", a]
    if kind == "build":
        out_dir.mkdir(parents=True, exist_ok=True)
    env = WC.child_env(STATE["engine"], STATE.get("work"))      # FACES 12-07: the one saved-words folder for every engine run
    pk = _plat().popen_group_kwargs()
    proc = subprocess.Popen(cmd, cwd=str(STATE["engine"]), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
                            **(BATCH.low_priority(pk) if body.get("_batch") else pk))      # BUILDER 12-18: the Auto-build list runs below normal priority
    job = {"batch": bool(body.get("_batch")), "proc": proc, "kind": kind, "out": out, "lines": [], "stdout": [], "started": time.time(), "cancelled": False, "id": stamp, "key": _plan_key(body), "args": list(pc["args"]),
           "of": pc["bind_count"], "done": 0, "current": "", "expect_s": listen_expect_s(pc["listen_seconds"], pc["model"])}
    skipped = body.get("skipped") if isinstance(body.get("skipped"), list) else []
    skipped = _wordlist(" ".join(str(x) for x in skipped))[:20]
    job["find"] = _phrase(body) or pc["find"]
    job["note"] = {"typed": " ".join(str(body.get("typed") or "").split())[:200], "built_from_words": job["find"], "skipped": skipped} if skipped else None
    if skipped:
        act("words_skipped", count=len(skipped))
    threading.Thread(target=_pump, args=(job, proc.stderr, "lines"), daemon=True).start()
    threading.Thread(target=_pump, args=(job, proc.stdout, "stdout"), daemon=True).start()
    STATE["job"] = job
    if kind == "plan":
        try:
            STATE["last_recipe"] = json.loads(recipe_bytes(body).decode("utf-8-sig"))      # the recipe AS RUN (with the words typed on the page): what 'Share this film as a recipe' starts from
        except (ValueError, OSError):
            STATE["last_recipe"] = None
    if kind == "plan":
        STATE["planned"] = None
        STATE["sound"] = None
    STATE["attempts"][kind] = STATE["attempts"].get(kind, 0) + 1
    ls = pc["listen_seconds"]
    act("job_start", kind=kind, attempt=STATE["attempts"][kind], recipe=recipe_stem(body), model=pc["model"], files=pc["bind_count"],
        video_minutes=-1 if ls is None else int(round(ls / 60)), phrase_chars=len(_phrase(body)), words_changed=bool(_phrase(body)))
    ans = {"id": stamp, "kind": kind, "film": out.name}
    if pc.get("refreshed"):
        ans["refreshed"] = pc["refreshed"]
    return ans


def _plan_key(body: dict) -> str:
    return json.dumps([body.get("recipe"), sorted(_bind_args(body.get("binds") or {})), body.get("model"), _phrase(body)])


def _pump(job, stream, field):
    for line in stream:
        job[field].append(line.rstrip("\n")[:2000] if field == "stdout" else line.rstrip()[:300])
        if field == "lines":
            del job["lines"][:-60]
            t = line.strip()
            m = re.match(r"^listening to (.+?) \.\.\.$", t)
            if m:
                job["current"] = m.group(1)
            elif re.search(r": [0-9]+ words in [0-9.]+ s of audio$", t) or t.endswith("heard before, using the saved words"):
                job["done"] += 1


def _progress_words(lines) -> str:
    for ln in reversed(lines):
        m = re.search(r'"stage":\s*"(listening|planning|cutting)"', ln)
        if m:
            return m.group(1)
    return ""


def _discard_outputs(job) -> None:
    """A build that stopped or was cancelled keeps nothing: ENGINE may leave a film with missing words or a part-written MP4 at --out, so delete it and its receipt here."""
    if job["kind"] == "build":
        for f in (job["out"], job["out"].with_suffix(".receipt.json")):
            f.unlink(missing_ok=True)


def job_status() -> dict:
    out = _job_status()
    if out.get("state") == "planned":
        STATE["last_plan"] = out.get("plan")
        if STATE.get("job"):
            STATE["last_plan_args"] = STATE["job"].get("args") or []
        _new_plan(out.get("plan"))
    job = STATE["job"]
    if job and not job.get("logged") and out.get("state") in JOB_STATES:
        job["logged"] = True
        try:
            plan = out.get("plan") or {}
            rc = out.get("receipt") or {}
            act("job_end", kind=job["kind"], state=out["state"], code=int(out.get("code", 0)), seconds=int(out.get("seconds", 0)),
                clips=len(plan.get("clips", [])) if plan else len(rc.get("clips", [])), gaps=len(plan.get("gaps", [])) if plan else 0,
                film_seconds=int(round(rc.get("seconds", 0))), network_attempts=int(rc.get("network_attempts", 0)))
        except Exception:  # noqa: BLE001
            pass
    return out


def _job_status() -> dict:
    job = STATE["job"]
    if not job:
        return {"state": "none"}
    code = job["proc"].poll()
    base = {"id": job["id"], "kind": job["kind"], "seconds": round(time.time() - job["started"]), "lines": job["lines"][-12:], "film": job["out"].name}
    if code is None:
        run = {**base, "state": "running"}
        if job["kind"] == "plan":
            run["progress"] = {"done": job["done"], "of": job["of"], "current": job["current"], "expect_s": job["expect_s"]}
        return run
    if code is not None:
        time.sleep(0.15)                                       # let the readers drain the last lines
    if job["cancelled"]:
        _discard_outputs(job)
        what, nxt = EXIT_HELP[5]
        return {**base, "state": "cancelled", "words": what, "next": nxt}
    what, nxt = EXIT_HELP.get(code, EXIT_HELP[1])
    nxt = nxt.replace("{support}", support())
    if code != 0:
        _discard_outputs(job)
    out = {**base, "state": "stopped", "code": code, "words": what, "next": nxt}
    if job["kind"] == "plan" and code in (0, 3):
        try:
            ans = json.loads("\n".join(job["stdout"]))
        except Exception:  # noqa: BLE001
            ans = None
        if ans is not None:
            out.update(state="planned" if ans.get("ok") else "gaps", plan=ans)
            risk = meaning_risk(list(ans.get("meaning_risk") or []) + list(ans.get("skipped") or []) + list((job.get("note") or {}).get("skipped") or []))
            if risk:
                out["meaning_risk"] = risk
            if ans.get("skipped") and not job.get("skip_logged"):
                job["skip_logged"] = True
                act("words_skipped", count=len(ans["skipped"]))
            if not ans.get("ok"):
                gone = {w for g in ans.get("gaps", []) for w in _wordlist(g)}
                kept = [w for w in _wordlist(job.get("find", "")) if w not in gone]
                if ans.get("clips") and kept and gone:
                    out["skip_phrase"] = " ".join(kept)                  # what is left to say once the missing words are left out
            if ans.get("ok"):
                with LOCK:
                    STATE["planned"] = job["key"]
                out["words"], out["next"] = "Ready to build. No film has been written yet.", "Press Build. It reuses the words Plan already heard."
    if job["kind"] == "build" and code == 0:
        rp = job["out"].with_suffix(".receipt.json")
        try:
            out["receipt"] = json.loads(rp.read_text(encoding="utf-8")) if rp.is_file() else None
        except Exception:  # noqa: BLE001
            out["receipt"] = None
        eng = [str(x.get("word", "")) if isinstance(x, dict) else str(x) for x in ((out.get("receipt") or {}).get("skipped") or [])]
        left_out = _wordlist(" ".join(eng)) or list((job.get("note") or {}).get("skipped") or [])        # the engine's own list first; else the words the maker left out itself
        out.update(state="built", path=str(job["out"]), film_url="/film", skipped=left_out, meaning_risk=meaning_risk(left_out))
        if left_out and not job.get("noted"):
            job["noted"] = True
            find, note = job.get("find", ""), job.get("note") or {}
            doc = {"schema": "ryagram.maker-notes/0", "typed": note.get("typed") or find, "built_from_words": note.get("built_from_words") or " ".join(w for w in _wordlist(find) if w not in set(left_out)),
                   "skipped": left_out, "meaning_risk": meaning_risk(left_out), "written": time.strftime("%Y-%m-%d %H:%M")}
            try:
                job["out"].with_suffix(".maker-notes.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
            except OSError:
                pass
        STATE["last_film"] = str(job["out"])
    return out


def cancel_job() -> dict:
    job = STATE["job"]
    if not job or job["proc"].poll() is not None:
        return {"state": "none"}
    job["cancelled"] = True
    _plat().kill_tree(job["proc"])                       # my own job, by its PID and its children, never by name (tools/ryagram_platform.py)
    job["proc"].wait(timeout=10)
    return job_status()


# ---------------------------------------------------------------------------------------------------- maker v2: pictures and rules (OFF unless started with --v2)
# CONNECT's share of CONNECT-MAKER-V2-DESIGN.md section 5: accept pictures like videos, check them, take the person's rights tick, build the rule "every time WORDS are said, show PICTURE for
# N seconds", list where the rule would fire in the built film, and save it all as overlays.json (docs/maker-v2-engine-contract.md). ENGINE's part (word times, the finishing pass that draws
# the pictures) is NOT here: until it exists the occurrences are APPROXIMATE (words spread evenly over each clip) and the page says plainly that nothing is drawn into the film yet.
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")
MAX_IMAGE_BYTES = 20_000_000
MAX_IMAGE_PIXELS = 25_000_000
RULE_MODES = ("full", "centre", "corner", "lower_third")
RULE_LIMITS = {"seconds": (0.5, 10.0), "fade_s": (0.0, 1.0), "phrase_chars": 200, "rules": 20, "images": 20}
OVERLAYS_SCHEMA = "ryagram.maker-overlays/0"


def _sniff_image(head: bytes):
    """(kind, width, height, animated) from a picture file's own first bytes; kind None when it is not a png, jpeg or webp."""
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        i, w, h, anim = 8, None, None, False
        while i + 8 <= len(head):
            ln, typ = int.from_bytes(head[i:i + 4], "big"), head[i + 4:i + 8]
            if typ == b"IHDR" and i + 16 <= len(head):
                w, h = int.from_bytes(head[i + 8:i + 12], "big"), int.from_bytes(head[i + 12:i + 16], "big")
            if typ == b"acTL":
                anim = True
            if typ in (b"IDAT", b"IEND"):
                break
            i += 12 + ln
        return ("png", w, h, anim) if w else (None, None, None, False)
    if head[:3] == b"\xff\xd8\xff":
        i = 2
        while i + 9 < len(head):
            if head[i] != 0xFF:
                i += 1
                continue
            m = head[i + 1]
            if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
                return "jpeg", (head[i + 7] << 8) | head[i + 8], (head[i + 5] << 8) | head[i + 6], False
            i += 2 + ((head[i + 2] << 8) | head[i + 3])
        return "jpeg", None, None, False
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        tag = head[12:16]
        if tag == b"VP8X" and len(head) >= 30:
            return "webp", 1 + int.from_bytes(head[24:27], "little"), 1 + int.from_bytes(head[27:30], "little"), bool(head[20] & 0x02)
        if tag == b"VP8L" and len(head) >= 25 and head[20] == 0x2F:
            bits = int.from_bytes(head[21:25], "little")
            return "webp", (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1, False
        if tag == b"VP8 " and len(head) >= 30 and head[23:26] == b"\x9d\x01\x2a":
            return "webp", int.from_bytes(head[26:28], "little") & 0x3FFF, int.from_bytes(head[28:30], "little") & 0x3FFF, False
        return "webp", None, None, False
    return None, None, None, False


def inspect_image(path) -> dict:
    """Is this file a real, still, reasonably sized picture? Judged by its own bytes, never by its name. {ok, name, problem, kind, width, height, bytes, sha256, id}."""
    p = Path(path)
    out = {"ok": False, "name": p.name, "problem": ""}
    if p.suffix.lower() not in IMAGE_EXTS:
        out["problem"] = f"{p.name} is not a picture type this tool reads (png, jpg or webp)."
        return out
    try:
        size = p.stat().st_size
        with open(p, "rb") as fh:
            head = fh.read(1 << 20)
    except OSError:
        out["problem"] = f"{p.name} could not be read."
        return out
    if size > MAX_IMAGE_BYTES:
        out["problem"] = f"{p.name} is larger than {MAX_IMAGE_BYTES // 1_000_000} MB."
        return out
    kind, w, h, anim = _sniff_image(head)
    want = {".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".webp": "webp"}[p.suffix.lower()]
    if kind is None:
        out["problem"] = f"{p.name} does not look like a real picture (its first bytes are something else)."
    elif kind != want:
        out["problem"] = f"{p.name} is named like a {want.upper()} picture but is really a {kind.upper()} one; rename it or save it again."
    elif anim:
        out["problem"] = f"{p.name} is an animated picture; use a single still picture."
    elif not w or not h:
        out["problem"] = f"The size of {p.name} could not be read, so it cannot be used."
    elif w * h > MAX_IMAGE_PIXELS:
        out["problem"] = f"{p.name} has more than {MAX_IMAGE_PIXELS // 1_000_000} million pixels ({w} x {h}); use a smaller copy."
    if out["problem"]:
        return out
    hs = hashlib.sha256()
    with open(p, "rb") as fh:
        for blk in iter(lambda: fh.read(1 << 20), b""):
            hs.update(blk)
    out.update(ok=True, kind=kind, width=w, height=h, bytes=size, sha256=hs.hexdigest(), id="img-" + hs.hexdigest()[:8])
    return out


def pick_images() -> list[str]:
    """The operating system's own file window for pictures (own process, as for videos)."""
    code = ("import tkinter as tk\nfrom tkinter import filedialog\nr = tk.Tk(); r.withdraw(); r.attributes('-topmost', True)\n"
            "res = filedialog.askopenfilenames(title='Choose pictures', filetypes=[('Pictures', '*.png *.jpg *.jpeg *.webp')])\n"
            "import json; print(json.dumps(list(res)))")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", timeout=600)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:  # noqa: BLE001
        return []


def _words(text) -> list[str]:
    return re.findall(r"[a-z0-9']+", str(text or "").lower().replace("’", "'"))


def clean_rule(r, images: dict) -> dict:
    """One rule as the person typed it, or a sentence for the person. Needs a real picture the person has ticked the rights box for."""
    if not isinstance(r, dict):
        raise Problem("A rule is not in the right form.")
    phrase = " ".join(str(r.get("phrase") or "").split())[:RULE_LIMITS["phrase_chars"]]
    if not _words(phrase):
        raise Problem("Type the word or short phrase the rule listens for.")
    img = images.get(str(r.get("image_id")))
    if not img:
        raise Problem("Choose one of the pictures you added.")
    if not img.get("rights"):
        raise Problem(f"Tick “I have the right to use this picture” for {img['name']} first.")
    try:
        seconds, fade = float(r.get("seconds", 2.0)), float(r.get("fade_s", 0.2))
    except (TypeError, ValueError):
        raise Problem("The seconds and the fade must be numbers.") from None
    lo, hi = RULE_LIMITS["seconds"]
    if not lo <= seconds <= hi:
        raise Problem(f"Show a picture for between {lo:g} and {hi:g} seconds.")
    lo, hi = RULE_LIMITS["fade_s"]
    if not lo <= fade <= hi or fade * 2 > seconds:
        raise Problem(f"The fade must be between {lo:g} and {hi:g} seconds and at most half of the time the picture is shown.")
    mode = str(r.get("mode") or "full")
    if mode not in RULE_MODES:
        raise Problem("Choose where the picture goes from the list.")
    return {"phrase": phrase, "image_id": img["id"], "seconds": round(seconds, 2), "mode": mode, "fade_s": round(fade, 2)}


def find_occurrences(plan: dict | None, phrase: str, pad_ms: int = 0) -> list[dict]:
    """Where the phrase is said in the BUILT film, from the plan's clips (their words and lengths). APPROXIMATE until ENGINE reports word times: the words of a clip are spread evenly over
    its length. A phrase may run across two clips. Returns [{at_s, approximate}]."""
    want = _words(phrase)
    if not plan or not want:
        return []
    flat, t = [], 0.0                                           # (word, time the word starts in the film)
    for c in plan.get("clips", []):
        ws = _words(c.get("words"))
        dur = (c.get("duration_ms") or 0) / 1000.0
        for k, w in enumerate(ws):
            flat.append((w, t + pad_ms / 1000.0 + dur * k / max(1, len(ws))))
        t += dur + 2 * pad_ms / 1000.0
    seq = [w for w, _ in flat]
    return [{"at_s": round(flat[i][1], 2), "approximate": True} for i in range(len(seq) - len(want) + 1) if seq[i:i + len(want)] == want]


def images_view() -> list[dict]:
    return [{"id": i["id"], "name": i["name"], "width": i["width"], "height": i["height"], "bytes": i["bytes"], "rights": bool(i.get("rights"))} for i in STATE["images"].values()]


def overlays_view() -> dict:
    plan = STATE.get("last_plan")
    pad = 0
    occ, warn = [], []
    for k, r in enumerate(STATE["rules"]):
        hits = find_occurrences(plan, r["phrase"], pad)
        occ.append({"rule": k, "at_s": [h["at_s"] for h in hits], "approximate": all(h["approximate"] for h in hits)})
        if plan and not hits:
            warn.append(f"“{r['phrase']}” is not said in the film the plan found, so this rule would never show its picture.")
    if STATE["rules"] and not plan:
        warn.append("Press Plan to see where each rule would show its picture.")
    return {"images": images_view(), "rules": list(STATE["rules"]), "occurrences": occ, "warnings": warn}


def write_overlays() -> None:
    """The stub interface for ENGINE: overlays.json in the work folder (paths stay on this computer; a receipt names pictures by name and hash only)."""
    ov = overlays_view()
    doc = {"schema": OVERLAYS_SCHEMA, "saved": time.strftime("%Y-%m-%d %H:%M:%S"),
           "images": [{"id": i["id"], "file_name": i["name"], "path": i["path"], "sha256": i["sha256"], "width": i["width"], "height": i["height"], "bytes": i["bytes"], "rights_ticked": bool(i.get("rights"))}
                      for i in STATE["images"].values()],
           "rules": STATE["rules"], "occurrences": ov["occurrences"]}
    STATE["work"].mkdir(parents=True, exist_ok=True)
    (STATE["work"] / "overlays.json").write_text(json.dumps(doc, indent=1), encoding="utf-8")


def _add_images(paths) -> dict:
    added, refused = 0, []
    for pth in paths:
        if len(STATE["images"]) >= RULE_LIMITS["images"]:
            refused.append({"name": Path(pth).name, "problem": f"At most {RULE_LIMITS['images']} pictures at a time."})
            continue
        res = inspect_image(pth)
        if not res["ok"]:
            refused.append({"name": res["name"], "problem": res["problem"]})
            act("image_refused")
            continue
        if res["id"] not in STATE["images"]:
            STATE["images"][res["id"]] = {**res, "path": str(Path(pth).resolve()), "rights": False}
            added += 1
    if added:
        act("image_added", count=added)
        remember_dirs([i["path"] for i in STATE["images"].values()])
    return {**overlays_view(), "refused": refused}


def v2_post(path: str, body: dict) -> dict:
    if path == "/api/image/pick":
        return _add_images(pick_images())
    if path == "/api/image/locate":
        found = locate(body.get("name"), body.get("size"), body.get("mtime_ms"), exts=IMAGE_EXTS)
        if len(found["matches"]) == 1:
            return _add_images(found["matches"])
        why = "More than one file looks like that one; use Add a picture instead." if found["matches"] else "I could not find where that file is on this computer; use Add a picture instead."
        return {**overlays_view(), "refused": [{"name": Path(str(body.get("name") or "file")).name, "problem": why}]}
    if path == "/api/image/rights":
        img = STATE["images"].get(str(body.get("id")))
        if not img:
            raise Problem("That picture is not in the list.")
        img["rights"] = bool(body.get("ok"))
        act("image_rights", ok=img["rights"])
        if not img["rights"]:
            STATE["rules"] = [r for r in STATE["rules"] if r["image_id"] != img["id"]]
        write_overlays()
        return overlays_view()
    if path == "/api/image/remove":
        img = STATE["images"].pop(str(body.get("id")), None)
        if img:
            STATE["rules"] = [r for r in STATE["rules"] if r["image_id"] != img["id"]]
            act("image_removed")
            write_overlays()
        return overlays_view()
    if path == "/api/overlays":
        rules = body.get("rules")
        if not isinstance(rules, list) or len(rules) > RULE_LIMITS["rules"]:
            raise Problem(f"At most {RULE_LIMITS['rules']} rules.")
        STATE["rules"] = [clean_rule(r, STATE["images"]) for r in rules]
        ov = overlays_view()
        act("rule_saved", count=len(STATE["rules"]))
        act("occurrences_listed", count=sum(len(o["at_s"]) for o in ov["occurrences"]))
        write_overlays()
        return ov
    raise Problem("Not found.")


V2_HTML = """<section id="v2" aria-labelledby="h-v2"><h2 id="h-v2">4. Pictures to show when a word is said (test feature)</h2>
<p class="note" id="v2-note">Test feature: your pictures and rules are saved and checked here, but this test version does not draw them into the film yet.</p>
<div class="row"><button id="v2-add" type="button" class="button secondary">Add a picture&hellip;</button></div>
<p class="note" id="v2-dropnote">Or drag a picture file onto this box. Pictures: png, jpg or webp, one still picture each (not animated).</p>
<ul id="v2-images"></ul><p id="v2-refused" class="problems" role="alert"></p>
<h3>A rule</h3>
<label for="v2-phrase">Every time this is said</label><input id="v2-phrase" type="text" maxlength="200" autocomplete="off" spellcheck="false">
<label for="v2-image">show this picture</label><select id="v2-image"></select>
<label for="v2-seconds">for this many seconds</label><input id="v2-seconds" type="number" min="0.5" max="10" step="0.5" value="2">
<label for="v2-mode">placed</label><select id="v2-mode"><option value="full">Full frame</option><option value="centre">Centre</option><option value="corner">Corner</option><option value="lower_third">Lower third</option></select>
<label for="v2-fade">fading in and out over this many seconds</label><input id="v2-fade" type="number" min="0" max="1" step="0.1" value="0.2">
<div class="actions"><button id="v2-rule" type="button" class="button secondary">Add this rule</button></div>
<p id="v2-ruleerr" class="problems" role="alert"></p><ul id="v2-rules"></ul><div id="v2-occ" role="status"></div></section>
"""


# FACES 12-07: the song maker lives INSIDE this page (a mode strip at the top). New sentences, for the owner's yes: every one is a constant here.
MODE_COMPILATION = "Every time someone says..."          # the existing compilation flow
MODE_SONG = "Make a song"                                # the song board (tools/maker-song), mounted in this page
MODE_SONG_BETA_LINE = "Beta: early, expect rough results."
MODE_STRIP_LABEL = "Choose what to make"
MODE_BETA_WORD = "Beta"                                  # the tag on the song choice (the same word the other Beta cards carry)
MODE_STRIP_SIGNED_OUT = True                             # the owner's answer is pending: True = the strip shows to a person who is not signed in (compilation mode then shows the sign-in line or the by-hand recipe as before, song mode works); False = the strip shows only while signed in
MODE_AMV = "Make an AMV"                                 # the third choice (tools/maker-amv), shown ONLY when the app runs with --amv (off by default)
MODE_AMV_BETA_LINE = "Beta: early, expect rough results."   # the same sentence as the song choice carries
AMV_MODE_HASH = "#mode=amv"
SONG_MODE_HASH = "#mode=song"                            # where the old /song address now lands
MODES_HTML = (
    '<div class="modes" id="modes" role="radiogroup" aria-label="' + MODE_STRIP_LABEL + '">'
    '<button type="button" role="radio" id="mode-btn-compilation" data-mode="compilation" aria-checked="true" class="button primary">' + MODE_COMPILATION + '</button>'
    '<button type="button" role="radio" id="mode-btn-song" data-mode="song" aria-checked="false" tabindex="-1" class="button secondary">' + MODE_SONG + ' <span class="beta-tag">' + MODE_BETA_WORD + '</span></button></div>')
SONG_MODE_HTML = (
    '<section class="song-mode" id="mode-song" aria-labelledby="h-song" hidden><h2 id="h-song">' + MODE_SONG + '</h2>'
    '<p class="note" id="song-beta">' + MODE_SONG_BETA_LINE + '</p><div id="song-board"></div></section>')
MODE_AMV_BTN = '<button type="button" role="radio" id="mode-btn-amv" data-mode="amv" aria-checked="false" tabindex="-1" class="button secondary">' + MODE_AMV + ' <span class="beta-tag">' + MODE_BETA_WORD + '</span></button>'
AMV_MODE_HTML = (
    '<section class="song-mode" id="mode-amv" aria-labelledby="h-amv" hidden><h2 id="h-amv">' + MODE_AMV + '</h2>'
    '<p class="note" id="amv-beta">' + MODE_AMV_BETA_LINE + '</p><div id="amv-board"></div></section>')
AMV_HEAD = '<link rel="stylesheet" href="/amv.css">'
AMV_SCRIPTS = '<script src="/amv-model.js"></script><script src="/amv.js"></script>'
# FACES 12-09: the Share box on every finished film (tools/maker-share). Loaded on every page (the compilation card and My films have no switch); it uploads nothing: the person posts the film themselves.
SHARE_HEAD = '<link rel="stylesheet" href="/share.css">'
SHARE_SCRIPTS = '<script src="/share-model.js"></script><script src="/share.js"></script>'
SHARE_DIR = Path(__file__).resolve().parent / "maker-share"
SHARE_ASSETS = {"/share-model.js": ("share-model.js", "text/javascript; charset=utf-8"), "/share.js": ("share.js", "text/javascript; charset=utf-8"), "/share.css": ("share.css", "text/css; charset=utf-8")}      # fixed names, read only from the folder above


def modes_html(song: bool, amv: bool) -> str:
    """The strip as the page carries it: the compilation choice always, the song choice with --song, the AMV choice with --amv; "" when neither switch is on."""
    if not (song or amv):
        return ""
    head = MODES_HTML.split('<button type="button" role="radio" id="mode-btn-song"')[0]
    strip = MODES_HTML if song else head + "</div>"
    return strip.replace("</button></div>", "</button>" + MODE_AMV_BTN + "</div>") if amv else strip


SONG_HEAD = '<link rel="stylesheet" href="/song.css">'
SONG_SCRIPTS = '<script src="/song-model.js"></script><script src="/song.js"></script>'
VM_LINK = '<p><a id="vm-link" class="button secondary" href="/voicematch">Voice Match (Beta)</a></p>'      # only with --voice-match (Ryan-only first)
KAR_LINK = '<p><a id="kar-link" class="button secondary" href="/karaoke">Karaoke (Beta)</a></p>'      # only with --karaoke (Ryan-only first)
LINE_LINK = '<p><a id="line-link" class="button secondary" href="/karaoke/line">Voice Match game (Beta)</a></p>'      # GAMES 12-15: only with --karaoke AND --karaoke-line
LIVE_LINK = '<p><a id="live-link" class="button secondary" href="/live">New editor: edit your film live (after Plan)</a></p>'
LIVE_CARD = (
    '<section class="logbox" id="live-card" aria-labelledby="h-live"><h2 id="h-live">Your film and your AI</h2>'
    '<p class="note">The live editor works on this computer only, on your own videos. If you want your Ryagram website editor, or your connected AI, to see this film\u2019s clip list and suggest changes, '
    'choose the Ryagram project it belongs to and switch it on. What is sent is only the names of your clips, their times and any words you typed. Your videos, pictures, sound and where they are '
    'kept on this computer never leave it. Your AI\u2019s changes arrive here as drafts you can undo. It cannot build, spend credits or publish. Switch it off at any time and the list is removed.</p>'
    '<label for="live-project">The Ryagram project this film belongs to</label> <select id="live-project"><option value="">None</option></select>'
    '<label class="logswitch" for="live-mirror"><input id="live-mirror" type="checkbox"> Show this film\u2019s clip list in my Ryagram website editor</label>'
    '<label class="logswitch" for="live-ai"><input id="live-ai" type="checkbox"> Let my AI see my track list</label>'
    '<p id="live-msg" class="note" role="status"></p></section>')
DOWNLOAD_CARD = (
    '<section class="logbox" id="dl-card" aria-labelledby="h-dl"><h2 id="h-dl">Downloads your AI asked for</h2>'
    '<p class="note">Your AI can ask this program to download a data file for you. Nothing is downloaded until you press <b>Download</b> on a request. The file comes straight from the website to a folder you choose on this computer; '
    'Ryagram does not get a copy, and the program never opens or runs it.</p>'
    '<p><button type="button" id="dl-folder" class="button secondary">Choose the folder for my data</button> <span id="dl-folder-note" class="note"></span></p>'
    '<ul id="dl-list"></ul><p id="dl-msg" class="note" role="status"></p></section>')
SHARE_CARD = (
    '<section class="logbox" id="share-card" aria-labelledby="h-share"><h2 id="h-share">Share your film as a recipe</h2>'
    '<p class="note">After you have built a final film in the editor, you can save its recipe: the words you kept, in the order you put them, so another person can make the same kind of film from their own videos. '
    'Nothing of yours goes in it: no file names, no folders, no pictures and no music. It is saved as a file beside your films; send it to whoever you like.</p>'
    '<p><button type="button" id="share-go" class="button secondary">Share this film as a recipe</button></p>'
    '<p id="share-msg" class="note" role="status"></p><ul id="share-notes"></ul>'
    '<h2 id="h-blur">Faces in your film</h2>'
    '<label class="logswitch" for="blur-on"><input id="blur-on" type="checkbox"> Blur faces I haven' + chr(8217) + 't named</label>'
    '<p id="blur-msg" class="note" role="status"></p></section>')
EDIT_LINK = '<p><a id="edit-link" class="button secondary" href="/edit">Edit your film (after Plan)</a></p>'


def _plat():
    """tools/ryagram_platform.py: the few things that differ between Windows, macOS and Linux (the start file runs this with python -I, so its folder is put on the path first)."""
    _tools_on_path()
    import ryagram_platform
    return ryagram_platform


def _tools_on_path() -> None:
    """The portable folder starts this file with python -I, which leaves its own folder off the path: put it on, so the page modules beside this file can be imported."""
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))


def _new_plan(plan) -> None:
    """A second Plan is a new film: drop the edit list and the live draft made from the old one (tools/maker_edit.py plan_changed). Never raises into the job status."""
    if not plan or not STATE.get("edit_on"):
        return
    try:
        if _edit_mod().plan_changed(plan) and STATE.get("live_on"):
            _live_mod().plan_changed()
    except Exception as e:  # noqa: BLE001
        print(f"note: the editor could not start again from the new plan ({str(e)[:120]})", flush=True)


BLUR_BUILD_REFUSAL = ("Blur faces is switched on, and this Build does not blur, so nothing was made. Switch it off to build here, "
                      "or press Plan, then 'New editor: edit your film live', and press Build final film there: that one blurs every face it finds.")


def blur_refusal() -> str:
    """The sentence for a Build button that cannot blur while the switch is on (a film that looks unblurred without a word would be worse than none); '' when it may go ahead."""
    me = _edit_mod()
    return BLUR_BUILD_REFUSAL if me is not None and me.blur_wanted() else ""


def _edit_mod():
    """tools/maker_edit.py when the maker was started with --edit, else None (the routes then do not exist)."""
    if not STATE.get("edit_on"):
        return None
    _tools_on_path()
    import maker_edit  # noqa: PLC0415
    return maker_edit


def _amv_mod():
    """tools/maker_amv.py when the maker was started with --amv, else None (the routes then do not exist)."""
    if not STATE.get("amv_on"):
        return None
    _tools_on_path()
    import maker_amv  # noqa: PLC0415
    return maker_amv


def _live_mod():
    """tools/maker_live.py when the maker was started with --live, else None (the routes then do not exist)."""
    if not STATE.get("live_on"):
        return None
    _tools_on_path()
    import maker_live  # noqa: PLC0415
    return maker_live


def _song_mod():
    """tools/maker_song.py when the maker was started with --song, else None (the routes then do not exist)."""
    if not STATE.get("song_on"):
        return None
    _tools_on_path()
    import maker_song  # noqa: PLC0415
    return maker_song


def _vm_mod():
    """tools/maker_voicematch.py when the maker was started with --voice-match, else None (the routes then do not exist)."""
    if not STATE.get("vm_on"):
        return None
    _tools_on_path()
    import maker_voicematch  # noqa: PLC0415
    return maker_voicematch


def _kar_mod():
    """tools/maker_karaoke.py when the maker was started with --karaoke, else None (the routes then do not exist)."""
    if not STATE.get("kar_on"):
        return None
    _tools_on_path()
    import maker_karaoke  # noqa: PLC0415
    return maker_karaoke


def _shell():
    """tools/maker_app_shell.py: the top bar, the Home tiles and the shell stylesheet."""
    _tools_on_path()
    import maker_app_shell  # noqa: PLC0415
    return maker_app_shell


def page_html() -> str:
    sh = _shell()
    page = PAGE.replace("<!--TOPBAR-->", sh.top_bar()).replace("<!--TILES-->", sh.tiles(bool(STATE.get("song_on")), bool(STATE.get("kar_on")))).replace("<!--DATAFILMS-->", sh.data_films_link())
    page = page.replace('<section class="logbox" id="airq"', OWNT.CARD + '<section class="logbox" id="airq"', 1)      # BUILDER 12-15: a transcript you already have (its script is added last, below)
    page = page.replace("<!--CARDS-->", (LIVE_CARD if STATE.get("live_on") else "") + (SHARE_CARD if STATE.get("edit_on") else "") + (DOWNLOAD_CARD if STATE.get("data_on") else ""))      # these cards sit in Compilations, below the AI's requests and above the by-hand section
    song = bool(STATE.get("song_on"))
    amv = bool(STATE.get("amv_on"))
    page = page.replace("<!--MODES-->", modes_html(song, amv)).replace("<!--SONGMODE-->", (SONG_MODE_HTML if song else "") + (AMV_MODE_HTML if amv else ""))
    page = page.replace('<link rel="stylesheet" href="/maker.css">', '<link rel="stylesheet" href="/maker.css">' + SHARE_HEAD, 1).replace('<script src="/maker.js">', SHARE_SCRIPTS + '<script src="/maker.js">', 1)      # FACES 12-09: the Share box, before the boards and the page script
    if song:                                                  # the song board's style and scripts load before the page script, which mounts it
        page = page.replace('<link rel="stylesheet" href="/maker.css">', '<link rel="stylesheet" href="/maker.css">' + SONG_HEAD, 1).replace('<script src="/maker.js">', SONG_SCRIPTS + '<script src="/maker.js">', 1)
    if amv:                                                   # the AMV board's style and scripts load before the page script, which mounts it
        page = page.replace('<link rel="stylesheet" href="/maker.css">', '<link rel="stylesheet" href="/maker.css">' + AMV_HEAD, 1).replace('<script src="/maker.js">', AMV_SCRIPTS + '<script src="/maker.js">', 1)
    page = page.replace('<div id="results"></div></section>\n</details>', '<div id="results"></div></section>\n' + BATCH.CARD + '</details>', 1)      # BUILDER 12-18: Auto-build, under Plan and Build
    page = page.replace('<script src="/maker.js">', BATCH.SCRIPT_TAG + OWNT.SCRIPT_TAG + '<script src="/maker.js">', 1)      # BUILDER 12-18: the transcript card's script goes last, just before the page script (Share's two stay first: tests/test_app_share.py S5)
    return page.replace("<!--V2-->", V2_HTML if STATE.get("v2") else "").replace("<!--SONG-->", (VM_LINK if STATE.get("vm_on") else "") + (EDIT_LINK if STATE.get("edit_on") else "") + (LIVE_LINK if STATE.get("live_on") else "")).replace(
        "<!--KAR-->", (KAR_LINK if STATE.get("kar_on") else "") + (LINE_LINK if (STATE.get("kar_on") and STATE.get("line_on")) else "")).replace("__SUPPORT__", support())      # the Karaoke link sits inside Game night; the song link is the Make a song tile (shown only with --song)


def maker_js() -> str:
    """the page script as served: its support line filled in (BUILDER 11-21)"""
    return JS.replace("__SUPPORT__", support()).replace("__MODE_STRIP_SIGNED_OUT__", "yes" if MODE_STRIP_SIGNED_OUT else "no")


def pick_recipe_file() -> str:
    """The operating system's own file dialog for ONE recipe file (.json). Returns its path, or "" when the person closed the dialog."""
    # Real newlines: chr(92) + "n" here sent a backslash and an n, so `python -c` stopped on a SyntaxError and the dialog never
    # opened ("Use a recipe from a file" did nothing on any computer since 10-27; Ryan's Mac test 12-05). tools/check-maker-pickers.py.
    code = ("import tkinter as tk\nfrom tkinter import filedialog\nr = tk.Tk(); r.withdraw(); r.attributes('-topmost', True)\n"
            "res = filedialog.askopenfilename(title='Choose a recipe file', filetypes=[('Recipe files', '*.json')])\n"
            "import json; print(json.dumps(res or ''))")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", timeout=600)
    try:
        return str(json.loads(r.stdout.strip().splitlines()[-1]))
    except Exception:  # noqa: BLE001
        return ""


def import_recipe(path: str | None = None) -> dict:
    """'Use a recipe from a file': the person picks a recipe file; the engine checks it (the recipe rules and the portability check: no place on a computer, no address, no episode number) and a COPY goes into the
    recipes folder, where it shows in the list. Nothing is run. The original file is only read."""
    got = path if path is not None else pick_recipe_file()
    if not got:
        return {"file": None}
    try:
        raw = Path(got).read_bytes()[:200_000]
    except OSError:
        raise Problem("That file could not be read.") from None
    try:
        rec = STATE["R"].parse_recipe(raw)
    except Exception as e:  # noqa: BLE001
        raise Problem("That file is not a recipe this program can use: " + str(e)[:160]) from None
    try:
        from ryagram.recipe import portable  # noqa: PLC0415
    except ImportError:
        raise Problem("This app cannot check recipe files yet, so that recipe was not added.") from None       # never add a file that could not be checked
    try:
        portable.check(rec)
    except Exception as e:  # noqa: BLE001
        raise Problem("That recipe was not added: " + str(e)[:200]) from None
    stem = re.sub(r"[^a-z0-9]+", "-", str(rec.get("name") or "recipe").lower()).strip("-")[:40] or "recipe"
    dest = STATE["recipes"] / f"{stem}.json"
    n = 2
    while dest.exists():
        if dest.read_bytes() == raw:
            return {"file": dest.name, "name": rec["name"], "message": f"\u201c{rec['name']}\u201d is already in your list."}
        dest = STATE["recipes"] / f"{stem}-{n}.json"
        n += 1
    dest.write_bytes(raw)
    return {"file": dest.name, "name": rec["name"], "message": f"\u201c{rec['name']}\u201d was added to your list. Give each slot your own videos, then press Plan."}


def pick_files(multiple: bool) -> list[str]:
    """The operating system's own file dialog, opened in its own process (tkinter must own its thread). Returns paths on this computer."""
    code = ("import tkinter as tk\nfrom tkinter import filedialog\nr = tk.Tk(); r.withdraw(); r.attributes('-topmost', True)\n"
            "ft = [('Video files', '*.mp4 *.mkv *.mov *.avi *.webm *.m4v')]\n"
            + ("res = filedialog.askopenfilenames(title='Choose video files', filetypes=ft)\n" if multiple else "res = filedialog.askopenfilename(title='Choose a video file', filetypes=ft)\nres = [res] if res else []\n")
            + "import json; print(json.dumps(list(res)))")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", timeout=600)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:  # noqa: BLE001
        return []


def pick_folder_path() -> str | None:
    """The operating system's own dialog for ONE folder of videos (tools/ryagram_folder_pick.py makes it; with the Folder box empty it takes the folder that is open). A path on this computer, None for a cancel, or FP.NothingChosen
    (a plain sentence) when nothing usable came back. The check replaces only this function."""
    return FP.pick_folder("Choose a folder of videos")


def pick_folder_answer() -> dict:
    """What /api/pick-folder answers: the chosen folder's answer, {"folder": None} for a cancel (silent), or {"folder": None, "message": <plain sentence>} when nothing usable was chosen."""
    try:
        got = pick_folder_path()
    except FP.NothingChosen as e:
        return {"folder": None, "message": str(e)}
    act("files_picked", multiple=True, count=0) if got else None
    return folder_answer(got) if got else {"folder": None}


def folder_answer(got: str) -> dict:
    """What the page is told about a chosen folder: the engine's own rules say which videos are used (any depth, a fixed order, at most its cap), in its own plain sentence."""
    E = STATE["E"]
    if not hasattr(E, "expand_folder"):
        raise Problem("This copy of Ryagram cannot read a whole folder yet. Choose the videos one by one.")
    try:
        _files, info = E.expand_folder("slot", Path(got))
    except E.Refused as e:
        raise Problem(str(e)) from None
    remember_dirs([Path(got) / "x"])
    STATE.setdefault("folder_seen", {})[str(Path(got).resolve())] = FP.folder_state(Path(got), _files, info)       # what it held when chosen: Plan and Build say what changed since
    return {"folder": str(Path(got)), "found": info["found"], "used": info["used"], "message": info["message"]}


def folder_refreshed(path, binds, info) -> dict | None:
    """FACES 12-07: a folder was read AGAIN (binds and info are the engine's expand_folder answer). None when it holds what it held when it was chosen here (or was never chosen here), else
    {"folder": its NAME, "found", "used", "note": the plain sentence}. Names only."""
    p = Path(path)
    was = STATE.get("folder_seen", {}).get(str(p.resolve()))
    if not was:
        return None
    now = FP.folder_state(p, binds, info)
    note = FP.rescan_note(p.name, was, now)
    return {"folder": p.name, "found": now["found"], "used": now["used"], "note": note} if note else None


def request_refreshed(project_id: str) -> list:
    """Plan and Build on an AI card: every folder chosen for the request is read again with the engine's own expand_folder (what the picker used) and what changed since it was chosen is said, by the request's
    folder NAME. A folder that is gone or empty adds nothing here: the run keeps its own refusal sentence."""
    r, E = STATE.get("runner"), STATE.get("E")
    if r is None or E is None or not hasattr(E, "expand_folder"):
        return []
    try:
        names = [f["name"] for f in r.listing(project_id)["folders"]]
        have = r.folders.get(project_id)
    except (KeyError, TypeError, ValueError, OSError):
        return []
    out = []
    for n in names:
        p = have.get(n)
        if not p or not Path(p).is_dir():
            continue
        try:
            files, info = E.expand_folder("slot", Path(p))
        except E.Refused:
            continue
        ch = folder_refreshed(p, files, info)
        if ch:
            out.append({"name": n, **ch})
    return out


# ---------------------------------------------------------------------------------------------------- activity log (kit r8)
# A LOCAL activity log, so Ryan can see where a first-time person got stuck. It is one text file (one JSON object a line) in the OUT folder, next to
# the films and my-answers.txt, and it NEVER leaves this computer: this program has no network code, and the log code imports none and opens no socket.
# What can be written is fixed HERE, in ACTIVITY_EVENTS: each event, the only fields it may carry, and for every field a rule that a value must satisfy
# (a number, a yes/no, or a word from a short fixed list). Anything else is written as "?". So a file name, a folder, the words the person typed, an answer, a
# user name or a computer name CANNOT reach the file whatever the page sends. It stops growing at ACTIVITY_MAX_BYTES. A failure to write is ignored (the log
# never breaks the maker), and deleting the file or the folder is fine: the next line makes them again. Off: the page switch writes one last line and then
# no line at all; the choice is remembered by an empty marker file in the same folder; --no-activity-log starts it off.
ACTIVITY_NAME = "maker-activity-log.jsonl"
ACTIVITY_OFF_NAME = "maker-activity-log.off"
ACTIVITY_MAX_BYTES = 2_000_000
MAKER_REVISION = "r8"
PROBLEM_KINDS = ("model", "addon", "ffmpeg", "disk", "slot_empty", "slot_many", "recipe", "file", "other")
ENDPOINTS = ("play-check", "film-play", "check", "plan", "build", "cancel", "sound", "pick-folder", "open-folder", "answers", "pick", "locate", "paste", "event", "log", "signin", "signin-start", "signin-poll", "signin-cancel", "signin-check", "signin-remove", "ai-requests", "ai-checklist", "links", "links-upload", "rights", "remove", "overlays", "node", "node-switch", "model-download", "model-cancel", "request-run", "request-folder", "request-song", "request-song-pick", "request-song-rights", "request-song-plan", "request-song-build", "request-song-cancel", "request-plan", "request-build", "request-cancel", "request-hole-pass", "request-auto-build", "request-open-folder", "local-request-save", "calibrate", "calibrate-clip", "calibrate-thumb", "calibrate-answer", "calibrate-optin", "calibrate-pad", "calibrate-send", "feedback", "feedback-open", "feedback-close", "feedback-send", "gamenight", "gamenight-start", "gamenight-end", "gamenight-open-tv", "gamenight-pick", "gamenight-feedback", "gamenight-feedback-open", "gamenight-feedback-close", "gamenight-feedback-send")
JOB_STATES = ("cancelled", "stopped", "planned", "gaps", "built")


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _one_of(*words):
    return lambda v: isinstance(v, str) and v in words


def _kinds(v):
    return isinstance(v, str) and all(w in PROBLEM_KINDS for w in v.split()) and len(v) <= 80


def _numbers(v):
    return isinstance(v, str) and re.fullmatch(r"[0-9]{1,2}( [0-9]{1,2}){0,29}", v) is not None


FIELD_RULES = {
    "maker": _one_of(MAKER_REVISION), "python": lambda v: isinstance(v, str) and re.fullmatch(r"[0-9]{1,2}\.[0-9]{1,2}", v) is not None,
    "os": _one_of("Windows", "Darwin", "Linux"), "ok": lambda v: isinstance(v, bool), "problems": _kinds,
    "files": _is_int, "kind": _one_of("plan", "build"), "state": _one_of(*JOB_STATES), "code": _is_int, "seconds": _is_int, "clips": _is_int, "gaps": _is_int,
    "film_seconds": _is_int, "network_attempts": _is_int, "attempt": _is_int, "video_minutes": _is_int, "phrase_chars": _is_int, "words_changed": lambda v: isinstance(v, bool),
    "model": _one_of(*[n for n, _l, _s in PLAIN_MODELS]), "recipe": lambda v: isinstance(v, str) and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,30}", v) is not None, "multiple": lambda v: isinstance(v, bool),
    "result": _one_of("found", "none", "many", "error"), "timed_out": lambda v: isinstance(v, bool), "lines": _is_int, "not_used": _is_int, "warnings": _is_int,
    "checked": _is_int, "answered": _numbers, "count": _is_int, "endpoint": _one_of(*ENDPOINTS), "exception": _one_of("ValueError", "KeyError", "TypeError", "IndexError", "AttributeError", "OSError", "FileNotFoundError", "PermissionError", "RuntimeError", "UnicodeError", "JSONDecodeError", "TimeoutExpired", "ModuleNotFoundError", "ImportError"),
    "chars": _is_int,
    "outcome": _one_of("done", "failed", "cancelled"),
    "format": _one_of("srt", "vtt", "text"), "verdict": _one_of("good", "poor", "unchecked", "error"),      # BUILDER 12-15: a kept transcript
}
ACTIVITY_EVENTS = {
    "session_start": ("maker", "python", "os"), "session_end": (), "page_opened": (),
    "check": ("ok", "problems", "files"), "job_start": ("kind", "attempt", "recipe", "model", "files", "video_minutes", "phrase_chars", "words_changed"),
    "job_end": ("kind", "state", "code", "seconds", "clips", "gaps", "film_seconds", "network_attempts"), "cancel_pressed": (),
    "files_picked": ("multiple", "count"), "file_dropped": ("result", "timed_out"), "paste_used": ("lines", "not_used"), "sound_started": ("files",),
    "sound_done": ("checked", "warnings"), "folder_opened": (), "answers_saved": ("answered", "count"),
    "ui_recipe_changed": ("recipe",), "ui_model_changed": ("model",), "ui_words_edited": ("chars",), "ui_slot_cleared": (),
    "problem_shown": ("endpoint",), "error_shown": ("endpoint", "exception"), "log_off": (), "log_on": (), "log_full": (), "words_skipped": ("count",),
    "signin_started": (), "signin_done": (), "signin_ended": (), "signin_removed": (),
    "model_download_started": ("model",), "model_download_done": ("model",), "model_download_failed": ("model",), "model_download_cancelled": ("model",),
    "node_on": (), "node_off": (), "node_job_done": (), "node_job_failed": (), "node_job_refused": (),
    "links_upload_started": (), "links_upload_done": (), "links_upload_failed": (),
    "calibrate_answer": (), "calibrate_sent": (), "calibrate_send_failed": (),
    "gamenight_start": (), "gamenight_end": (),          # GAMES 11-29: Game night (no file name, no code: only that it was started or ended)
    "image_added": ("count",), "image_refused": (), "image_rights": ("ok",), "image_removed": (), "rule_saved": ("count",), "occurrences_listed": ("count",),
    "batch_added": ("count",), "batch_item_end": ("outcome",), "batch_on": (), "batch_off": (),      # BUILDER 12-18: Auto-build (counts and outcomes only)
    "own_transcript_added": ("format", "count"), "own_transcript_checked": ("verdict",), "own_transcript_removed": (),      # BUILDER 12-15: kind and counts only, never a name or a word
}
CLIENT_EVENTS = {"recipe_changed": "ui_recipe_changed", "model_changed": "ui_model_changed", "words_edited": "ui_words_edited", "slot_cleared": "ui_slot_cleared"}


class ActivityLog:
    def __init__(self, folder, enabled: bool = True):
        self.folder = Path(folder)
        self.enabled = bool(enabled)
        self.session = secrets.token_hex(3)
        self.n = 0
        self.lock = threading.Lock()

    @property
    def path(self) -> Path:
        return self.folder / ACTIVITY_NAME

    def log(self, ev: str, **fields) -> bool:
        """One line, or nothing. Never raises."""
        if not self.enabled or ev not in ACTIVITY_EVENTS:
            return False
        try:
            rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "s": self.session, "ev": ev}
            for k in ACTIVITY_EVENTS[ev]:
                if k in fields:
                    v = fields[k]
                    rec[k] = v if FIELD_RULES[k](v) else "?"
            with self.lock:
                self.folder.mkdir(parents=True, exist_ok=True)
                if self.path.exists() and self.path.stat().st_size > ACTIVITY_MAX_BYTES:
                    return False
                self.n += 1
                rec["n"] = self.n
                with open(self.path, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec, ensure_ascii=True, separators=(",", ":")) + "\n")
            return True
        except Exception:  # noqa: BLE001
            return False

    def set_enabled(self, on: bool) -> None:
        """The page switch. Turning off writes one last line first; the choice is remembered by an empty marker file."""
        marker = self.folder / ACTIVITY_OFF_NAME
        if on:
            try:
                marker.unlink(missing_ok=True)
            except OSError:
                pass
            if not self.enabled:
                self.enabled = True
                self.log("log_on")
        else:
            self.log("log_off")
            self.enabled = False
            try:
                self.folder.mkdir(parents=True, exist_ok=True)
                marker.write_bytes(b"")
            except OSError:
                pass


def act(ev: str, **fields) -> None:
    a = STATE.get("activity")
    if a is not None:
        a.log(ev, **fields)


def problem_kinds(problems) -> str:
    kinds: list[str] = []
    for p in problems:
        t = str(p).lower()
        k = ("model" if "listening model" in t else "addon" if "speech add-on" in t else "ffmpeg" if "ffmpeg" in t else "disk" if "gb free" in t
             else "slot_empty" if "has no file yet" in t else "slot_many" if "takes one file" in t else "recipe" if "recipe" in t
             else "file" if ("not found" in t or "bind" in t or "file" in t) else "other")
        if k not in kinds:
            kinds.append(k)
    return " ".join(kinds)


def recipe_stem(body: dict) -> str:
    try:
        return recipe_path(body.get("recipe")).stem[:31]
    except Exception:  # noqa: BLE001
        return "?"


# ---------------------------------------------------------------------------------------------------- the page

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Home &middot; Ryagram</title><link rel="icon" type="image/png" href="/ryagram-mark.png"><link rel="stylesheet" href="/maker.css"><link rel="stylesheet" href="/app-shell.css"></head>
<body><!--TOPBAR--><main class="app-main" id="main">
<div class="app-view" id="view-home" data-view="home">
<p class="banner" role="note">Runs on this computer only. Nothing is uploaded; there is no account.</p>
<h1 tabindex="-1">What do you want to make?</h1>
<div class="app-tiles"><!--TILES--></div>
<!--DATAFILMS-->
</div>
<div class="app-view" id="view-compilations" data-view="compilations" hidden>
<h1 tabindex="-1">Compilations</h1>
<!--MODES-->
<div id="mode-comp-a"><!--SONG--></div>
<section class="logbox" id="airq" aria-labelledby="h-airq" hidden><h2 id="h-airq">What your AI asked for <span class="beta-tag" id="airq-beta">Beta</span></h2>
<p class="note">These were written down by your connected AI. They are only notes until you press Plan on one: then this computer looks through the folders you choose, and only how far it got (counts, never a file, a folder or a word) is told to Ryagram. Your videos and your film never leave this computer.</p>
<div id="airq-model" hidden><p class="note" id="airq-model-note"></p>
<div class="row"><button id="airq-model-go" type="button" class="button primary small">Download the listening model</button><button id="airq-model-stop" type="button" class="button secondary small" hidden>Cancel</button><button id="airq-model-pick" type="button" class="button quiet small">Choose a different listening model</button></div>
<progress id="airq-model-bar" max="100" value="0" hidden aria-label="Download progress"></progress>
<p class="note" id="airq-model-status" role="status"></p></div>
<ul id="airq-list"></ul><p id="airq-msg" class="note" role="status"></p><div id="airq-fb"></div></section>
<div id="mode-comp-b">
<section class="logbox" id="newreq" aria-labelledby="h-newreq" hidden><h2 id="h-newreq">New compilation</h2><div id="newreq-form"></div>
<h3 id="newreq-h" hidden>Made on this computer</h3><ul id="newreq-list"></ul></section>
<!--CARDS-->
<details class="advanced" id="manual"><summary>Make a film by hand (advanced)</summary>
<p class="note">You do not need this for a request from your AI: press Plan on the request above. This is for making a film yourself, from a recipe and your own files.</p>
<p class="intro">Make a film from a recipe and your own video files, on this computer. Choose a recipe, give each slot a file, press Plan to hear the files and see what would be built, then Build.</p>
<section aria-labelledby="h-recipe"><h2 id="h-recipe">1. Recipe</h2>
<label for="recipe">Recipe</label><select id="recipe"></select>
<p><button type="button" id="recipe-import" class="button secondary">Use a recipe from a file</button></p>
<p id="recipe-note" class="note" role="status"></p>
<label for="words">The words to find in your videos</label><input id="words" type="text" maxlength="200" autocomplete="off" spellcheck="false" aria-describedby="words-note">
<p id="words-note" class="note">The film is cut from these words, in this order. Change them here if you like; the recipe file stays as it is.</p></section>
<section aria-labelledby="h-files"><h2 id="h-files">2. Your files</h2>
<div id="slots"></div>
<details class="paste" hidden><summary>Paste bind lines instead</summary>
<label for="paste">One line for each file, like <code>--bind source-1=C:\\clips\\a.mp4</code> (what <code>library find --emit-binds</code> prints; a span of a file is <code>slot=FILE#START_MS-END_MS</code>)</label>
<textarea id="paste" rows="4" spellcheck="false"></textarea><button id="use-paste" type="button" class="button secondary">Use these lines</button>
<p id="paste-note" class="note" role="status"></p></details>
<label for="model">How carefully to listen</label><select id="model"></select>
<p class="note" id="model-hint">Balanced works for most videos. Pick Fast for a quick try.</p>
<div id="model-dl" hidden><p class="note" id="model-dl-note"></p>
<div class="row"><button id="model-dl-go" type="button" class="button primary">Download the listening model</button><button id="model-dl-stop" type="button" class="button secondary" hidden>Cancel</button></div>
<progress id="model-dl-bar" max="100" value="0" hidden aria-label="Download progress"></progress>
<p class="note" id="model-dl-status" role="status"></p></div></section>
<section aria-labelledby="h-plan"><h2 id="h-plan">3. Plan, then Build</h2>
<div class="actions"><button id="plan" type="button" class="button secondary" aria-describedby="why">Plan</button><button id="build" type="button" class="button primary" aria-describedby="why" disabled>Build</button><button id="cancel" type="button" class="button secondary" hidden>Cancel</button></div>
<p id="why" class="note">Build turns on after a Plan says the files are ready.</p>
<p id="job-status" class="sr-only" role="status"></p>
<div id="plan-out"></div>
<div id="job-out"></div>
<div id="sound-out"></div>
<div id="results"></div></section>
</details>
<!--V2-->
</div>
<!--SONGMODE-->
</div>
<div class="app-view" id="view-games" data-view="games" hidden>
<h1 tabindex="-1">Game night</h1>
<section class="logbox" id="gamenight" aria-labelledby="h-gn"><h2 id="h-gn">Game night <span class="beta-tag">Beta</span></h2><div id="gn-body"></div><div id="gn-fb"></div><p id="gn-msg" class="note" role="status"></p></section>
<!--KAR-->
</div>
<div class="app-view" id="view-films" data-view="films" hidden>
<h1 tabindex="-1">My films</h1>
<p class="note" id="films-note">Films made on this computer.</p>
<section class="logbox" id="play-card" aria-labelledby="h-play" hidden><h2 id="h-play">Your film</h2><div id="play-body"></div></section>
<section class="logbox" id="film-share" aria-labelledby="h-fshare" hidden><h2 id="h-fshare">Share your film</h2><p id="film-share-name" class="note"></p><div id="film-share-body"></div></section>
<section class="logbox" id="links" aria-labelledby="h-links" hidden><h2 id="h-links">A private link to your finished film</h2>
<p id="links-what" class="note">Your film stays on this computer. If you press the button, this one finished film is sent to Ryagram and kept for 30 days, private: only you can open it. Your original videos are never sent.</p>
<p id="links-film" class="note"></p>
<p><label for="links-title">Name for the link</label> <input id="links-title" type="text" maxlength="200" autocomplete="off"></p>
<label class="logswitch" for="links-rights"><input id="links-rights" type="checkbox"> I have the right to share what is in this film</label>
<p><button type="button" id="links-go" class="button primary" disabled>Get a private link</button></p>
<p id="links-msg" class="note" role="status"></p><ul id="links-list"></ul></section>
</div>
<div class="app-view" id="view-settings" data-view="settings" hidden>
<h1 tabindex="-1">Settings</h1>
<div class="app-settings">
<section class="logbox" id="signin" aria-labelledby="h-signin" hidden><h2 id="h-signin">Your Ryagram account</h2><div id="signin-body"></div><p id="signin-msg" class="note" role="status"></p></section>
<section class="logbox" id="node" aria-labelledby="h-node" hidden><h2 id="h-node">This computer renders my site films</h2>
<p id="node-what">While this is on, this computer checks the Ryagram site about every half minute for a film you ordered there, makes it here, and sends back only the finished film. Your own videos never leave this computer, and it uses no credits.</p>
<label class="logswitch" for="node-on"><input id="node-on" type="checkbox"> Let this computer make my site films</label>
<p id="node-state" class="note" role="status"></p><ul id="node-uploads"></ul></section>
<section class="logbox" id="log-card" aria-labelledby="h-log"><h2 id="h-log">A note about a small log</h2>
<p id="log-notice">This kit keeps a short activity log on this computer, in <code id="log-path">(loading)</code>, to help make it better. It records which buttons you press and when, how long things took, and counts. It never records file names, the words you type, your answers, or anything from your videos. Nothing is sent anywhere. You can delete the file at any time, or untick the box below to stop it.</p>
<label class="logswitch" for="log-on"><input id="log-on" type="checkbox" checked> Keep this log</label><p id="log-state" class="note" role="status"></p></section>
</div>
</div>
</main><script src="/maker.js"></script></body></html>
"""

CSS = """/* RYAGRAM HOUSE STYLE FOR THE DESKTOP APP PAGE (WEB, 2026-11-27).
   One self-contained file: no imports, no external URLs, no images, no font files (system fonts only).
   Taken from the live site's assets/ryagram-ds.css (origin/main 079350f8); the doc docs/house-style-for-app-1127.md lists the file:line of every token.
   Unlike the site sheet it is NOT scoped under body.ryagram-ds.ryagram-look: it styles plain elements and the app page's existing class names,
   so the app page only has to replace its stylesheet (and drop the old green rules). Dark only, like the site. */

:root{
  color-scheme:dark;
  /* colour (site: ryagram-ds.css 11-17) */
  --bg:#14141a;--bg-2:#10121a;--paper:#1b1b23;--soft:#23232d;
  --ink:#f4f3ef;--ink-2:#c9c8c2;--muted:#9a99a3;--faint:#8f8f99;
  --line:rgba(255,255,255,.09);--line-2:rgba(255,255,255,.16);--line-strong:rgba(255,255,255,.28);
  --accent:#ff8a3d;--accent-2:#ffb27a;--accent-ink:#1a1008;--glow:rgba(255,138,61,.28);
  --link:#8fb6ea;--ok:#8fe3cf;--warn:#f0c05a;--bad:#ffb4a8;--header-bg:rgba(20,20,26,.92);
  /* spacing, 8 pt scale (site line 19) */
  --s1:4px;--s2:8px;--s3:12px;--s4:16px;--s5:24px;--s6:32px;--s7:48px;--s8:64px;
  /* type (site 23-25): headings and text in the system sans (12-08 house look); the serif stays for the wordmark only */
  --serif:"Iowan Old Style","Palatino Linotype",Palatino,Georgia,serif;
  --sans:ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;
  --mono:ui-monospace,SFMono-Regular,Consolas,"Liberation Mono",monospace;
  --t-h1:clamp(2rem,4.2vw,3rem);--t-h2:clamp(1.5rem,2.6vw,2rem);--t-h3:1.25rem;--t-body:1rem;--t-small:.875rem;--t-caption:.75rem;
  /* surfaces (site 27-32) */
  --radius:20px;--radius-sm:12px;--radius-xs:8px;
  --shadow-1:0 1px 0 rgba(255,255,255,.05) inset,0 8px 24px rgba(0,0,0,.35);
  --shadow-2:0 1px 0 rgba(255,255,255,.08) inset,0 24px 64px rgba(0,0,0,.5);
  --surface:linear-gradient(180deg,rgba(255,255,255,.06),rgba(255,255,255,.02));
  --surface-2:linear-gradient(180deg,rgba(255,255,255,.09),rgba(255,255,255,.03));
  --ease:cubic-bezier(.2,.7,.2,1);
}
*{box-sizing:border-box}
[hidden]{display:none!important}
html{background:var(--bg)}
body{margin:0;min-height:100vh;color:var(--ink);font:400 var(--t-body)/1.6 var(--sans);-webkit-font-smoothing:antialiased;overflow-x:clip;
  background:radial-gradient(1200px 600px at 20% -10%,rgba(255,138,61,.08),transparent 60%),radial-gradient(900px 500px at 100% 0,rgba(120,150,255,.07),transparent 55%),var(--bg)}
main{max-width:860px;margin:0 auto;padding:var(--s5) var(--s5) var(--s8)}
img,video{max-width:100%}
video{width:100%;max-height:60vh;background:#000;border-radius:var(--radius-sm)}
:focus-visible{outline:3px solid var(--accent);outline-offset:3px;border-radius:6px}
::placeholder{color:var(--faint)}
a{color:var(--link);text-underline-offset:.15em}
.sr-only{position:absolute;width:1px;height:1px;margin:-1px;padding:0;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}

/* ---- type */
h1{font:800 var(--t-h1)/1.1 var(--sans);letter-spacing:-.03em;text-wrap:balance;margin:var(--s3) 0 var(--s4)}
.brand-mark{width:40px;height:40px;vertical-align:middle;margin-right:var(--s2)}
h2{font:800 var(--t-h2)/1.2 var(--sans);letter-spacing:-.03em;text-wrap:balance;margin:var(--s6) 0 var(--s3)}
h3{font:700 var(--t-h3)/1.3 var(--sans);letter-spacing:-.01em;margin:0 0 var(--s2)}
.intro,.lede{font-size:1.125rem;line-height:1.6;color:var(--ink-2);max-width:42em}
.note,.small,.meta{font-size:var(--t-small);color:var(--muted);margin:var(--s2) 0}
.eyebrow{font-size:var(--t-caption);letter-spacing:.16em;text-transform:uppercase;color:var(--accent-2);margin:0 0 var(--s3);font-weight:600}
code{font-family:var(--mono);font-size:.9em;background:rgba(255,255,255,.08);padding:1px 6px;border-radius:6px}

/* ---- buttons (site 100-110): pill, glossy; primary = orange gradient + the soft glow */
.button{position:relative;overflow:hidden;display:inline-flex;align-items:center;justify-content:center;gap:var(--s2);min-height:48px;padding:0 var(--s5);border-radius:999px;border:1px solid var(--line-2);background:var(--surface-2);color:var(--ink);font:600 var(--t-small)/1 var(--sans);text-decoration:none;cursor:pointer;box-shadow:var(--shadow-1);transition:transform .25s var(--ease),border-color .25s var(--ease),box-shadow .25s var(--ease)}
.button::after{content:"";position:absolute;inset:0;background:linear-gradient(110deg,transparent 30%,rgba(255,255,255,.22) 48%,transparent 66%);transform:translateX(-120%);transition:transform .7s var(--ease);pointer-events:none}
.button:hover{transform:translateY(-1px);border-color:var(--line-strong);text-decoration:none}
.button:hover::after{transform:translateX(120%)}
.button.primary{background-color:#ff8a3c;background-image:linear-gradient(180deg,#ffa05c,#ff7a26);border-color:rgba(255,200,150,.55);color:var(--accent-ink);box-shadow:0 1px 0 rgba(255,255,255,.4) inset,0 10px 30px var(--glow)}
.button.primary:hover{filter:brightness(1.06)}
.button.secondary{background:var(--surface-2);border-color:var(--line-2);color:var(--ink)}
.button.small{min-height:44px;padding:0 var(--s4)}
.button.quiet{background:transparent;border-color:transparent;box-shadow:none;color:var(--ink-2)}
.button.danger{background:linear-gradient(180deg,#c24a4a,#a83a3a);border-color:rgba(255,160,160,.4);color:#fff}
.button:disabled,.button[disabled],.button[aria-disabled=true]{opacity:.55;cursor:not-allowed;transform:none;filter:none}
.button:disabled::after,.button[disabled]::after{display:none}
.row{display:flex;gap:var(--s3);flex-wrap:wrap;align-items:center}
.actions{display:flex;gap:var(--s4);flex-wrap:wrap;margin:var(--s3) 0}

/* ---- cards and panels (site 115): .logbox is the app page's current card; .slot is a file slot */
.card,.logbox,.slot,.panel{position:relative;padding:var(--s5);border-radius:var(--radius);border:1px solid var(--line);background:var(--surface);box-shadow:var(--shadow-1);margin:var(--s4) 0}
.logbox h2,.card h2{margin-top:0}
.slot{border-radius:var(--radius-sm);padding:var(--s4) var(--s5)}
.slot h3{font-size:1rem;margin:0 0 var(--s1)}
.slot ul{margin:var(--s2) 0;padding-left:20px}.slot li{margin:2px 0;word-break:break-all}
.slot.drop-over{outline:3px dashed var(--accent);outline-offset:3px;background:var(--surface-2)}
.panel dt{font-weight:700}.panel dd{margin:0 0 var(--s2);color:var(--ink-2)}
.log{font:.85rem/1.5 var(--mono);white-space:pre-wrap;background:rgba(0,0,0,.28);border:1px solid var(--line);border-radius:var(--radius-xs);padding:var(--s2) var(--s3);max-height:240px;overflow:auto;color:var(--ink-2)}
.code{display:inline-block;font:700 1.6rem/1.2 var(--mono);letter-spacing:.12em;background:rgba(0,0,0,.28);border:1px solid var(--line-2);padding:.35em .6em;border-radius:var(--radius-xs);margin:.2em 0}

/* ---- form fields (site 137): 48 px tall, dark well, orange focus ring */
label{display:block;font-weight:650;margin:var(--s4) 0 var(--s2);color:var(--ink)}
input:not([type=checkbox]):not([type=radio]):not([type=range]):not([type=color]),textarea,select{width:100%;max-width:100%;min-height:48px;padding:var(--s3) var(--s4);border-radius:var(--radius-sm);border:1px solid var(--line-2);background:rgba(0,0,0,.28);color:var(--ink);font:inherit}
select{appearance:auto}
select option{background:var(--bg-2);color:var(--ink)}
textarea{font-family:var(--mono);font-size:.9rem;min-height:96px}
.question textarea{min-height:76px}
input:not([type=checkbox]):not([type=radio]):focus-visible,textarea:focus-visible,select:focus-visible{outline:3px solid var(--accent);outline-offset:2px;border-color:var(--accent)}
input:disabled,textarea:disabled,select:disabled{opacity:.55;cursor:not-allowed}
/* checkboxes: a 24 px box in the accent colour inside a 44 px-high row */
.logswitch,.check{display:flex;align-items:center;gap:var(--s3);min-height:44px;font-weight:400;margin:var(--s1) 0;cursor:pointer}
input[type=checkbox],input[type=radio]{appearance:auto;accent-color:var(--accent);width:24px;height:24px;min-height:0;margin:0;flex:0 0 auto;cursor:pointer}

/* ---- status and alert text (never colour alone: keep the words) */
.ok{color:var(--ok)}
.problems{color:var(--bad);margin:var(--s2) 0}
.warn{border:1px solid rgba(240,192,90,.35);background:rgba(240,192,90,.1);color:var(--warn);border-radius:var(--radius-sm);padding:var(--s3) var(--s4);margin:var(--s3) 0}
.badge{display:inline-flex;align-items:center;gap:var(--s2);height:28px;padding:0 var(--s3);border-radius:999px;font-size:var(--t-caption);font-weight:650;letter-spacing:.04em;background:rgba(255,255,255,.08);border:1px solid var(--line);color:var(--ink-2)}
.badge.ok{color:var(--ok);background:rgba(143,227,207,.1);border-color:rgba(143,227,207,.25)}
.badge.warn{color:var(--warn);background:rgba(240,192,90,.1);border-color:rgba(240,192,90,.25)}
.badge.soon{color:var(--accent-2);background:rgba(255,138,61,.1);border-color:rgba(255,138,61,.28)}

/* ---- banners: .banner is the quiet "runs on this computer" note; .banner.mock is the mock-mode one */
.banner{background:rgba(255,255,255,.06);color:var(--ink-2);border:1px solid var(--line-2);border-radius:var(--radius-sm);padding:var(--s3) var(--s4);margin:0;font-size:var(--t-small)}
.banner.mock{background:rgba(255,138,61,.12);color:var(--accent-2);border:1px dashed rgba(255,138,61,.55);font-weight:600}

/* ---- progress bar: native <progress> and the div form (.progress > .progress__bar[style=width:45%]) */
progress{appearance:none;-webkit-appearance:none;display:block;width:100%;height:12px;border:1px solid var(--line-2);border-radius:999px;background:rgba(0,0,0,.35);overflow:hidden;accent-color:var(--accent)}
progress::-webkit-progress-bar{background:rgba(0,0,0,.35);border-radius:999px}
progress::-webkit-progress-value{background:linear-gradient(180deg,#ffa05c,#ff7a26);border-radius:999px;box-shadow:0 0 12px var(--glow)}
progress::-moz-progress-bar{background:linear-gradient(180deg,#ffa05c,#ff7a26);border-radius:999px}
.progress{height:12px;border:1px solid var(--line-2);border-radius:999px;background:rgba(0,0,0,.35);overflow:hidden}
.progress__bar{height:100%;width:0;border-radius:999px;background:linear-gradient(180deg,#ffa05c,#ff7a26);box-shadow:0 0 12px var(--glow);transition:width .4s var(--ease)}

/* ---- spinner: a ring in house colours; with reduced motion it stops and shows as a still ring (the words beside it carry the meaning) */
.spinner{display:inline-block;width:20px;height:20px;border-radius:50%;border:3px solid rgba(255,255,255,.18);border-top-color:var(--accent);vertical-align:-4px;animation:house-spin .9s linear infinite}
@keyframes house-spin{to{transform:rotate(360deg)}}

/* ---- collapsible: <details class="paste"> ("Make a film by hand (advanced)") */
details.paste,details.advanced{margin:var(--s4) 0;border:1px solid var(--line);border-radius:var(--radius-sm);background:var(--surface);padding:0 var(--s4)}
details.paste summary,details.advanced summary{display:flex;align-items:center;gap:var(--s2);min-height:48px;cursor:pointer;font-weight:650;color:var(--ink);list-style:none}
details.paste summary::-webkit-details-marker,details.advanced summary::-webkit-details-marker{display:none}
details.paste summary::before,details.advanced summary::before{content:"";width:8px;height:8px;border-right:2px solid var(--accent-2);border-bottom:2px solid var(--accent-2);transform:rotate(-45deg);transition:transform .2s var(--ease);flex:0 0 auto}
details.paste[open] summary::before,details.advanced[open] summary::before{transform:rotate(45deg)}
details.paste[open],details.advanced[open]{padding-bottom:var(--s4)}
details.paste[open] summary,details.advanced[open] summary{border-bottom:1px solid var(--line);margin-bottom:var(--s2)}

#gn-lines{white-space:pre-wrap;overflow-wrap:anywhere}#gn-body summary{padding:10px 0;cursor:pointer}#gn-body>.button{margin:var(--s1) var(--s2) var(--s1) 0}
@media (max-width:600px){#gn-body>.button{margin-right:0}main{padding:var(--s4) var(--s3) var(--s7)}.card,.logbox{padding:var(--s4)}.button{width:100%}.row .button,.actions .button{flex:1 1 auto}}
@media (prefers-reduced-motion:reduce){
  *,*::before,*::after{transition-duration:.01ms!important;scroll-behavior:auto!important}
  .spinner{animation:none;border-color:var(--accent);border-style:dotted}
  .button:hover{transform:none}.button::after{display:none}
  .progress__bar{transition:none}
}
/* ---- kept from the old sheet (classes the page script draws) */
.drop-note{margin:6px 0}.drop-note ul{list-style:none;padding:0}.results h3{margin:1.2em 0 .3em;font-size:1.05rem}
/* ---- FACES v9: the request card (progress, the listening-model block, its buttons), on the same tokens */
#airq-list{list-style:none;margin:var(--s3) 0;padding:0}
#airq-list>li{padding:var(--s4) var(--s5);margin:var(--s3) 0;border:1px solid var(--line);border-radius:var(--radius-sm);background:rgba(0,0,0,.2)}
#airq-list>li.req{padding:var(--s3) var(--s4)}
.req-row{display:flex;flex-wrap:wrap;align-items:center;gap:var(--s3)}
.req-row{display:grid;grid-template-columns:minmax(0,1fr) auto auto 7.5em}
.req-row>.req-sum{grid-column:1}.req-row>.req-state{grid-column:2}.req-row>.req-btns{grid-column:3}
.req-row>.req-more{grid-column:4;grid-row:1;width:7.5em;min-width:7.5em;max-width:7.5em;justify-self:end;box-sizing:border-box;white-space:nowrap}
@media (max-width:600px){.req-row{grid-template-columns:minmax(0,1fr) 7.5em}.req-row>.req-sum{grid-column:1;grid-row:1}.req-row>.req-more{grid-column:2;grid-row:1}.req-row>.req-state{grid-column:1 / span 2;grid-row:2}.req-row>.req-btns{grid-column:1 / span 2;grid-row:3}}
.req-sum{flex:1 1 14em;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.req-state{font-weight:600;white-space:nowrap}
.req-btns{display:flex;flex-wrap:wrap;gap:var(--s2);align-items:center}
.req-details{margin-top:var(--s3)}.req-details[hidden]{display:none}
.phase-says{margin:var(--s3) 0 var(--s2);font-weight:600}.build-hint,.auto-note,.auto-build{margin:var(--s2) 0}
.runreq:not(.open) .calibrate-card{display:none}
.runreq.review .calibrate-card{display:block}
.review-note{margin:var(--s3) 0 var(--s2);font-weight:600}
.runreq p.note:empty{display:none}
.songreq .song-line{font-size:1.1em;margin:var(--s2) 0}.songreq .song-says{margin:var(--s2) 0}
#airq-list .runreq{margin-top:0}#airq-list .runreq ul{padding-left:20px}#airq-list .runreq li{margin:var(--s2) 0}
.runreq .button{min-width:44px}.runreq .actions{margin:var(--s3) 0}
.progress-card{margin:var(--s3) 0;padding:var(--s4) var(--s5);border:1px solid var(--line-2);border-radius:var(--radius-sm);background:rgba(255,138,61,.06)}
.progress-card .row{gap:var(--s3);margin-bottom:var(--s3)}.progress-card progress{margin:var(--s2) 0}
.found-card,.film-card{margin:var(--s3) 0;padding:var(--s4) var(--s5);border:1px solid var(--line-2);border-radius:var(--radius-sm);background:rgba(255,138,61,.06)}
.found-card p,.film-card p{margin:var(--s2) 0}.film-name{overflow-wrap:anywhere}
#airq-model{margin:var(--s3) 0;padding:var(--s4) var(--s5);border:1px solid rgba(255,138,61,.35);border-radius:var(--radius-sm);background:rgba(255,138,61,.06)}
#airq-model .row{margin:var(--s2) 0}
.advanced>:not(summary){max-width:100%}
/* ---- FACES v11: the two progress bars in order, and Check your matches */
.progress-card{display:flex;flex-direction:column}
.progress-card>.row{order:0}.progress-card>.bar-label-all{order:1}.progress-card>.progress-all{order:2}.progress-card>.bar-label-video{order:3}.progress-card>.progress-video{order:4}.progress-card>.note{order:5}
.bar-label{display:block;font-size:.85em;margin:var(--s2) 0 0}
/* ---- FACES v13: the Beta label and Tell us what broke or rate this */
.modes{display:flex;gap:var(--s3);flex-wrap:wrap;margin:var(--s4) 0}
.modes .button .beta-tag{margin-left:var(--s2)}
.beta-tag{display:inline-block;vertical-align:middle;margin-left:var(--s2);padding:1px var(--s2);border:1px solid var(--line-2);border-radius:var(--radius-sm);font-size:.7em;font-weight:600;letter-spacing:.04em;text-transform:uppercase}
.feedback-card{margin:var(--s4) 0 0;padding:var(--s4) var(--s5);border:1px solid var(--line-2);border-radius:var(--radius-sm);background:rgba(255,138,61,.06)}
.feedback-card h3{margin:0 0 var(--s2)}
.feedback-card fieldset{border:0;margin:var(--s3) 0;padding:0}.feedback-card legend{font-weight:600;padding:0}
.feedback-card textarea{display:block;width:100%;box-sizing:border-box;min-height:88px;margin:var(--s2) 0}
.feedback-card .actions{display:flex;flex-wrap:wrap;gap:var(--s2);align-items:center;margin:var(--s2) 0}
.calibrate-card{margin:var(--s3) 0;padding:var(--s4) var(--s5);border:1px solid var(--line-2);border-radius:var(--radius-sm);background:rgba(255,138,61,.06)}
.calibrate-card h3{margin:0 0 var(--s2)}
.play-video{display:block;width:100%;max-height:70vh;background:#000;border-radius:var(--radius-sm);margin:var(--s3) 0}
.calibrate-player{display:block;width:100%;max-height:220px;background:#000;border-radius:var(--radius-sm);margin:var(--s3) 0}
/* ---- FACES v21: 16:9 players, the first frame as the picture, a plain count for the clip being checked */
.play-video,.calibrate-player{aspect-ratio:16/9;height:auto;max-height:none;object-fit:contain}
.calibrate-which{font-weight:600;margin:var(--s2) 0}
.calibrate-play{display:inline-flex;align-items:center;gap:var(--s2);padding:var(--s1)}.calibrate-thumb{display:block;width:112px;height:63px;object-fit:cover;background:#000;border-radius:var(--radius-sm)}
.calibrate-list{list-style:none;margin:var(--s3) 0;padding:0}
#airq-list .calibrate-list{padding:0}
/* ---- CONNECT 12-03 (walk 5 A6): the New compilation box and the list of what was made here (its own rules; the AI list's are untouched) */
#newreq-list{list-style:none;margin:var(--s3) 0;padding:0}
#newreq-list>li{padding:var(--s4) var(--s5);margin:var(--s3) 0;border:1px solid var(--line);border-radius:var(--radius-sm);background:rgba(0,0,0,.2)}
#newreq-list .runreq{margin-top:var(--s3)}#newreq-list .runreq ul{padding-left:20px}#newreq-list .runreq li{margin:var(--s2) 0}
#newreq-list .calibrate-list{padding:0}
.newreq-form label{display:block;margin:var(--s3) 0 var(--s2)}.newreq-form label.logswitch{display:flex}.newreq-form .actions{display:flex;flex-wrap:wrap;gap:var(--s2);align-items:center;margin:var(--s3) 0}
.calibrate-row{margin:var(--s3) 0;padding:var(--s3) 0;border-top:1px solid var(--line)}
.calibrate-n{overflow-wrap:anywhere}
.calibrate-row.current .calibrate-n{font-weight:600}
.calibrate-row .actions{display:flex;flex-wrap:wrap;gap:var(--s2);align-items:center;margin:var(--s2) 0}
.hole-pass{margin:var(--s3) 0}
.calibrate-pad{margin:var(--s3) 0;padding:var(--s3) var(--s4);border:1px solid var(--line);border-radius:var(--radius-sm)}.calibrate-pad h4{margin:0 0 var(--s2)}
.calibrate-pad-row{display:flex;align-items:center;gap:var(--s3);margin:var(--s2) 0}.calibrate-pad-label{min-width:8em}.calibrate-pad-row input[type=range]{flex:1 1 auto;min-height:44px}.calibrate-pad-value{min-width:4em;text-align:right;font-variant-numeric:tabular-nums}
.calibrate-optin{margin:var(--s4) 0;padding:var(--s3) var(--s4);border:1px dashed var(--line-2);border-radius:var(--radius-sm)}
"""

JS = r"""(function () {
  'use strict';
  const T = new URLSearchParams(location.search).get('t') || sessionStorage.getItem('maker-token') || '';
  try { sessionStorage.setItem('maker-token', T); } catch (e) { /* the page still works without it */ }
  const $ = id => document.getElementById(id);
  // ---- FACES 12-07: the mode strip. One page, two modes: the compilation flow (everything below the strip, as it was) and the song board (tools/maker-song, mounted once, kept while you switch back and forth).
  // The strip is there only when the song switch is on. Signed out: the strip still shows (MODE_STRIP_SIGNED_OUT) and compilation mode shows the sign-in line or the by-hand recipe as it always did; song mode needs no sign-in.
  const STRIP_WHEN_SIGNED_OUT = '__MODE_STRIP_SIGNED_OUT__' === 'yes';
  let mode = 'compilation', songMounted = false, amvMounted = false, signedIn = false;
  const modeBtns = () => [...document.querySelectorAll('#modes [role=radio]')];
  function setMode(m, fromPerson) {
    if (!(m === 'song' && $('mode-song')) && !(m === 'amv' && $('mode-amv'))) m = 'compilation';
    if (m === 'song' && !STRIP_WHEN_SIGNED_OUT && !signedIn) m = 'compilation';
    if (m === 'amv' && !STRIP_WHEN_SIGNED_OUT && !signedIn) m = 'compilation';
    mode = m;
    if ($('mode-comp-a')) { $('mode-comp-a').hidden = m !== 'compilation'; $('mode-comp-b').hidden = m !== 'compilation'; }
    if ($('mode-song')) $('mode-song').hidden = m !== 'song';
    if ($('mode-amv')) $('mode-amv').hidden = m !== 'amv';
    for (const b of modeBtns()) { const on = b.dataset.mode === m; b.setAttribute('aria-checked', String(on)); b.tabIndex = on ? 0 : -1; b.classList.toggle('primary', on); b.classList.toggle('secondary', !on); }
    if (m === 'song' && !songMounted && window.ryagramSongMount && window.ryagramSongApiHost) {     // the board gets the page's own token and its own way back: the compilation mode
      songMounted = true;
      window.ryagramSongMount($('song-board'), window.ryagramSongApiHost({ token: T, back: () => { setMode('compilation', true); return true; } }), { idPrefix: 'song-', heading: false, noBack: true });
    }
    if (m === 'amv' && !amvMounted && window.ryagramAmvMount && window.ryagramAmvApiHost) {     // the amv board gets the page's own token, the amv- id prefix and no way of its own back
      amvMounted = true;
      window.ryagramAmvMount($('amv-board'), window.ryagramAmvApiHost({ token: T }), { idPrefix: 'amv-' });
    }
    if (fromPerson) { try { history.replaceState(null, '', location.pathname + location.search + '#mode=' + m); } catch (e) { /* the mode still changes */ } }
  }
  function modeGate(st) {      // called with the sign-in answer: with the switch off, a person who is not signed in sees no strip and stays in compilation mode
    signedIn = !!st && st.state === 'signed_in';
    const strip = $('modes');
    if (!strip) return;
    const show = STRIP_WHEN_SIGNED_OUT || signedIn;
    strip.hidden = !show;
    if (!show && mode !== 'compilation') setMode('compilation', false);
  }
  if ($('modes')) {
    for (const b of modeBtns()) {
      b.addEventListener('click', () => setMode(b.dataset.mode, true));
      b.addEventListener('keydown', e => { if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return; const all = modeBtns(), k = (all.indexOf(b) + (e.key === 'ArrowRight' ? 1 : all.length - 1)) % all.length; e.preventDefault(); all[k].focus(); setMode(all[k].dataset.mode, true); });
    }
    setMode(/^#mode=song$/.test(location.hash) ? 'song' : /^#mode=amv$/.test(location.hash) ? 'amv' : 'compilation', false);
  }
  if ($('vm-link')) $('vm-link').href = '/voicematch?t=' + encodeURIComponent(T);
  if ($('kar-link')) $('kar-link').href = '/karaoke?t=' + encodeURIComponent(T);
  if ($('line-link')) $('line-link').href = '/karaoke/line?t=' + encodeURIComponent(T);
  if ($('edit-link')) $('edit-link').href = '/edit?t=' + encodeURIComponent(T);
  if ($('live-link')) $('live-link').href = '/live?t=' + encodeURIComponent(T) + '&mode=compilation&project=local';
  // ---- THE APP SHELL: one document, five views, switched by the hash (#home #compilations #games #films #settings); Home is the default; a hidden view is truly hidden
  const VIEW_TITLES = { home: 'Home', compilations: 'Compilations', games: 'Game night', films: 'My films', settings: 'Settings' };
  const viewFromHash = () => {
    const h = location.hash.replace(/^#/, '');
    if (Object.prototype.hasOwnProperty.call(VIEW_TITLES, h)) return h;
    if (h === 'manual') return 'compilations';
    if (/^mode=(song|amv|compilation)$/.test(h)) return 'compilations';      // the Make a song tile and the mode strip: the strip lives in Compilations
    if (/^film=/.test(h) || (!h && new URLSearchParams(location.search).get('film'))) return 'films';
    if (!h && new URLSearchParams(location.search).get('advanced') === '1') return 'compilations';
    return 'home';
  };
  function showView(moved) {
    const v = viewFromHash();
    for (const n of Object.keys(VIEW_TITLES)) { const s = $('view-' + n); if (s) s.hidden = n !== v; }
    for (const a of document.querySelectorAll('.app-nav a')) { if (a.dataset.view === v) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); }
    document.title = VIEW_TITLES[v] + ' \u00b7 Ryagram';
    if (location.hash === '#manual' && $('manual')) { $('manual').scrollIntoView(); return; }      // the by-hand section itself is opened by the line below, at load
    if ($('modes') && moved) { const mm = /^#mode=(song|amv)$/.exec(location.hash); if (mm) setMode(mm[1], false); else if (location.hash === '#compilations') setMode('compilation', false); }      // a tile or a bar link picks the mode too
    if (v === 'films' && typeof refreshFilmShare === 'function') refreshFilmShare();
    window.scrollTo(0, 0);
    const h1 = document.querySelector('#view-' + v + ' > h1');
    if (moved && h1) h1.focus({ preventScroll: true });
  }
  window.addEventListener('hashchange', () => showView(true));
  showView(false);
  const maskEmail = e => { const s = String(e || ''), i = s.lastIndexOf('@'); return i < 1 ? '' : Array.from(s)[0] + '***' + s.slice(i); };      // the first character, three stars, then @domain: never the whole address
  function drawAccount(st) {
    const a = $('app-account'); if (!a) return;
    if (!st || !st.enabled) { a.hidden = true; return; }
    a.hidden = false;
    if (st.state === 'signed_in') { const m = maskEmail(st.email); a.textContent = m || 'Signed in'; a.setAttribute('aria-label', (m ? 'Account ' + m : 'Signed in') + '. Opens Settings'); }
    else { a.textContent = 'Sign in'; a.setAttribute('aria-label', 'Sign in. Opens Settings'); }
  }
  function drawAiTile(r) {      // the Home tile exists only while a request is waiting, and says how many
    const tile = $('tile-ai'); if (!tile) return;
    const n = r && r.on && Array.isArray(r.requests) ? r.requests.length : 0;
    tile.hidden = !n;
    $('tile-ai-d').textContent = n + ' waiting';
  }
  document.addEventListener('keydown', e => { if (e.key === ' ' && e.target && e.target.classList && e.target.classList.contains('app-tile')) { e.preventDefault(); e.target.click(); } });      // a tile is one link: Enter works by itself, Space is made to work like a button
  if (new URLSearchParams(location.search).get('advanced') === '1') { document.querySelector('details.paste').hidden = false; $('manual').open = true; }
  if (location.hash === '#manual') $('manual').open = true;      // the advanced paste box; a first-time person never needs it
  const el = (tag, attrs, ...kids) => { const n = document.createElement(tag); for (const [k, v] of Object.entries(attrs || {})) { if (k === 'class') n.className = v; else if (k.startsWith('on')) n.addEventListener(k.slice(2), v); else if (v !== false && v != null) n.setAttribute(k, v === true ? '' : v); } for (const c of kids.flat()) if (c != null) n.append(c); return n; };
  async function api(path, body) {
    const r = await fetch(path, { method: body ? 'POST' : 'GET', headers: { 'X-Maker-Token': T, 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined });
    const j = await r.json().catch(() => ({ error: 'The server did not answer.' }));
    if (!r.ok) throw new Error(j.error || 'That did not work.');
    return j;
  }
  const ev = (name, extra) => { api('/api/event', Object.assign({ name }, extra || {})).catch(() => {}); };
  api('/api/log').then(r => { $('log-path').textContent = r.path; $('log-on').checked = r.on; $('log-state').textContent = r.on ? '' : 'The log is off. Nothing is being written.'; }).catch(() => { $('log-path').textContent = '(unavailable)'; });
  $('log-on').addEventListener('change', async ev2 => {
    const box = ev2.currentTarget; box.disabled = true;
    try { const r = await api('/api/log', { on: box.checked }); box.checked = r.on; $('log-state').textContent = r.on ? 'The log is on.' : 'The log is off. Nothing is being written.'; }
    catch (e) { $('log-state').textContent = e.message; box.checked = !box.checked; } finally { box.disabled = false; }
  });
  // ---- r9: Sign in to Ryagram (shown only when the server was started with a site address). No password is typed here; the token never reaches this page.
  let siTimer = null;
  const siMsg = t => { $('signin-msg').textContent = t || ''; };
  async function siCall(name, btn) {
    if (btn) btn.disabled = true;
    try { const r = await api('/api/signin-' + name, {}); drawSignin(r); if (r.message) siMsg(r.message); }
    catch (e) { siMsg(e.message); if (btn) btn.disabled = false; }
  }
  function drawSignin(st) {
    modeGate(st);
    const box = $('signin'), body = $('signin-body');
    drawAccount(st);
    clearTimeout(siTimer);
    if (!st || !st.enabled) { box.hidden = true; return; }
    box.hidden = false;
    document.querySelector('.banner').replaceChildren('Runs on this computer only. Your videos are never uploaded. Signing in only tells the Ryagram website that this computer is yours.');
    siMsg('');
    if (st.state !== 'signed_in') drawNode(null); else refreshNode();
    if (st.state === 'unavailable') { body.replaceChildren(el('p', { class: 'problems', role: 'alert' }, st.message)); return; }
    if (st.state === 'waiting') {
      body.replaceChildren(el('p', {}, 'On the Ryagram website, check that the code is this one, then press Approve:'), el('p', { class: 'code', id: 'signin-code', 'aria-label': 'Your code: ' + st.user_code.split('').join(' ') }, st.user_code),
        el('p', {}, el('a', { id: 'signin-open', href: st.open_url, target: '_blank', rel: 'noopener noreferrer' }, 'Open the approval page on the Ryagram website')),
        el('p', { class: 'note' }, `Only approve a code you can see on THIS screen right now. It ends in about ${Math.max(1, Math.round(st.seconds_left / 60))} minute${Math.round(st.seconds_left / 60) === 1 ? '' : 's'}.`),
        el('button', { type: 'button', id: 'signin-cancel', class: 'button secondary', onclick: ev => siCall('cancel', ev.currentTarget) }, 'Cancel'));
      siTimer = setTimeout(() => siCall('poll'), Math.max(1, st.interval || 5) * 1000);
      return;
    }
    if (st.state === 'signed_in') {
      const fmtDate = s => { const d = new Date(s + 'T12:00:00'); return isNaN(d.getTime()) ? s : d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' }); };
      const ago = n => n <= 0 ? 'today' : n === 1 ? 'yesterday' : `${n} days ago`;
      body.replaceChildren(...[el('p', { id: 'signin-who' }, `Signed in as ${st.email || '(your account)'}. This computer is called \u201c${st.computer_name}\u201d. Works until ${st.approved_until ? fmtDate(st.approved_until) : '(unknown)'}.`),
        el('p', { class: 'note', id: 'signin-checked' }, st.days_since_check != null ? `Last checked ${ago(st.days_since_check)}. Site features on this computer pause after 7 days without a check; your own clip films never do.` : 'Not checked yet.'),
        st.note ? el('p', { class: st.paused ? 'warn' : 'note', role: 'status', id: 'signin-note' }, st.note) : null,
        el('div', { class: 'row' }, el('button', { type: 'button', id: 'signin-check', class: 'button secondary', onclick: ev => siCall('check', ev.currentTarget) }, 'Check my account'),
          el('button', { type: 'button', id: 'signin-remove', class: 'button secondary', onclick: ev => siCall('remove', ev.currentTarget) }, 'Remove from this computer')),
        el('p', { class: 'note', id: 'signin-kept' }, 'Your sign-in is kept on this computer in Windows, under your account, not in a file. Programs you run can read it, the same as a browser\u2019s saved sign-ins. You can remove it any time.')].filter(Boolean));
      return;
    }
    body.replaceChildren(el('p', {}, 'Sign in to link this computer to your Ryagram account. That is how the website can send your site films to be made on this computer, if your account allows it. Your own videos never leave this computer. You do not type a password here: the website shows you a short code to check, and you approve this computer there.'),
      el('button', { type: 'button', id: 'signin-start', class: 'button primary', onclick: ev => siCall('start', ev.currentTarget) }, 'Sign in to Ryagram'));
  }
  // ---- r9 M4: the switch for "this computer renders my site films" (only for a signed-in account that the site says may; off until the person turns it on)
  let nodeTimer = null;
  function drawNode(n) {
    clearTimeout(nodeTimer);
    const box = $('node');
    if (!n || !n.enabled || !n.allowed && n.phase !== 'paused') { box.hidden = true; return; }
    const g = n.message || '';
    box.hidden = false;
    $('node-on').checked = !!n.on;
    const cannot = n.can_render === false && !n.on;              // this copy has no renderer: never offer a switch it cannot keep (WORKER 52)
    $('node-on').disabled = cannot;
    $('node-state').textContent = (cannot ? 'This copy of the app cannot make site films yet, so the switch stays off.' : !n.on ? 'It is off. Nothing is being checked.' : (g || 'Waiting for a film to make.')) + (n.last ? ' ' + n.last : '');
    $('node-uploads').replaceChildren(...(n.uploads || []).map(u => el('li', {}, `${u.name} (${Math.max(1, Math.round(u.bytes / 1024))} KB)`)));
    if (n.on) nodeTimer = setTimeout(refreshNode, 5000);
  }
  async function refreshNode() { try { drawNode(await api('/api/node')); } catch (e) { /* the card keeps what it had */ } }
  $('node-on').addEventListener('change', async ev2 => {
    const box = ev2.currentTarget; box.disabled = true;
    try { drawNode(await api('/api/node-switch', { on: box.checked })); box.disabled = $('node-on').disabled; } catch (e) { $('node-state').textContent = e.message; box.checked = !box.checked; box.disabled = false; }
  });
  let linksTimer = null;
  function drawLinks(r) {
    clearTimeout(linksTimer);
    const box = $('links');
    box.hidden = !(r && r.on);
    if (box.hidden) return;
    const up = r.upload || {}, busy = ['checking', 'hashing', 'sending', 'finishing'].includes(up.phase);
    $('links-film').textContent = r.film ? 'Film: ' + r.film + (r.max_film ? ' (your plan allows up to ' + r.max_film + ' for a private link)' : '') : 'Build a film first. Then it can get a private link.';
    if (r.film && !$('links-title').value) $('links-title').value = r.film.replace(/\.mp4$/i, '');
    $('links-go').disabled = !(r.allowed && r.film) || busy;
    $('links-msg').textContent = busy || up.phase === 'done' || up.phase === 'failed' ? up.message : (r.reason || (r.offline ? 'Using your plan as last checked ' + (r.days_old || 0) + ' days ago.' : ''));
    $('links-list').replaceChildren(...(r.links || []).map(x => el('li', {}, x.title + ' (kept until ' + x.expires_at + ')')));
    if (busy) linksTimer = setTimeout(refreshLinks, 2000);
  }
  const FB = feedbackView();
  if ($('airq-fb')) $('airq-fb').replaceChildren(FB.node);
  // NEW COMPILATION (CONNECT 12-03, walk 5 finding A6): the person writes a request HERE instead of through their AI: the words to look for, the folder NAMES (one on each line) and one switch. It is made and
  // kept on this computer only (nothing is sent) and runs through the same Plan, Check each match and Build as a request the AI wrote. A press the browser did not make itself (isTrusted false) saves nothing.
  function newRequestView(onSaved) {
    const phrase = el('input', { type: 'text', id: 'newreq-phrase', autocomplete: 'off' });
    const folders = el('textarea', { id: 'newreq-folders', rows: '3', spellcheck: 'false' });
    const order = el('input', { type: 'checkbox', id: 'newreq-order' });
    const msg = el('p', { class: 'note', role: 'status', id: 'newreq-msg' });
    const go = el('button', { type: 'button', class: 'button primary', onclick: ev => { if (!ev.isTrusted) return; save(); } }, 'Save');
    async function save() {
      go.disabled = true; msg.textContent = '';
      const names = String(folders.value || '').split(/\r?\n/).map(s => s.trim()).filter(Boolean);
      try {
        const r = await api('/api/local-request-save', { phrase: String(phrase.value || ''), folders: names, search: order.checked ? 'words' : 'every' });
        msg.textContent = r.words || ''; phrase.value = ''; folders.value = ''; order.checked = false;
        if (onSaved) onSaved();
      } catch (e) { msg.textContent = e.message; }
      go.disabled = false;
    }
    const node = el('div', { class: 'newreq-form', role: 'group', 'aria-label': 'New compilation' }, el('p', { class: 'note' }, 'Made and kept on this computer. Nothing is sent.'),
      el('label', { for: 'newreq-phrase' }, 'Words to look for'), phrase, el('label', { for: 'newreq-folders' }, 'Folder names, one on each line'), folders,
      el('label', { class: 'logswitch', for: 'newreq-order' }, order, ' Find the words in this order, one place each'), el('div', { class: 'actions' }, go), msg);
    return { node, save };
  }
  const NR = newRequestView(() => { refreshRequests(); });
  if ($('newreq-form')) $('newreq-form').replaceChildren(NR.node);
  let localSig = '';
  function drawLocal(r) {      // what was written here: the same Plan, Check each match and Build block as the AI's requests; shown only while this computer is signed in
    const list = r && r.on && Array.isArray(r.local) ? r.local : null;
    if ($('newreq')) $('newreq').hidden = !list;
    if (!list || !$('newreq-list')) return;
    const sig = JSON.stringify(list);       // the same list again is not drawn again, so a run that is going keeps its block
    if (sig === localSig) return;
    localSig = sig;
    $('newreq-h').hidden = !list.length;
    $('newreq-list').replaceChildren(...list.map(x => el('li', {}, runBlock({ ...x, ui: { ...(x.ui || {}), open: () => reqOpen.has(x.project_id), remember: on => { if (on) reqOpen.add(x.project_id); else reqOpen.delete(x.project_id); }, summary: 'A compilation' + (x.search === 'words' ? ' of the words' : ' of every time') + ': \u201c' + x.phrase + '\u201d' } }))));      // the row's own line says what it is (once)
  }
  let reqSig = '';
  const reqOpen = new Set();      // A2: the requests whose Details are open (kept here, so a list drawn again does not close them)
  function drawRequests(r) {
    drawLocal(r);
    const box = $('airq');
    box.hidden = !(r && r.on && ((r.requests || []).length || r.message));
    const sig = JSON.stringify((r && r.requests) || []);      // v17: the same list again (the page asks every minute) is not drawn again, so a film that is playing in a card is not stopped
    if (sig !== reqSig) { reqSig = sig; $('airq-list').replaceChildren(...((r && r.requests) || []).map(x => {
      const what = x.series ? seriesSum(x.series) : (x.song === true || x.mode === 'song' ? 'A song film' : 'A compilation') + (x.search === 'words' ? ' of the words' : ' of every time') + ': \u201c' + x.phrase + '\u201d';      // AUTOPILOT 12-13: a series request is a Short, never a phrase search
      const summary = what + (x.title ? ' (project: ' + x.title + ')' : '');      // A2: one line; the AI's note and everything else are behind Details
      const rkey = x.project_id || summary;
      const kids = [];
      if (x.note) kids.push(el('p', { class: 'note' }, x.note));
      if ((x.checklist || []).length) {
        // guided footage (NEXT-CONNECT 161): footage YOU get yourself, with a tick for each item; Ryagram downloads nothing
        kids.push(el('p', { class: 'note' }, 'Footage your AI suggests you get yourself. Ryagram downloads nothing: put the files in the folder named on each line, and the line ticks itself.'));
        kids.push(el('ul', { class: 'ckl' }, ...x.checklist.map(c => {
          const box = el('input', { type: 'checkbox', id: 'ck-' + c.key, 'aria-label': c.what });
          box.checked = !!c.done;
          box.addEventListener('change', async () => { try { await api('/api/ai-checklist', { key: c.key, done: box.checked }); } catch (e) { /* the box shows the truth on the next refresh */ } refreshRequests(); });
          const parts = [c.what, c.from ? 'Where to look: ' + c.from : '', c.must_contain ? 'It must contain: ' + c.must_contain : '',
            'Put it in the folder \u201c' + c.folder + '\u201d' + (c.found ? ' (' + c.have + ' of ' + c.count + ' video' + (c.count === 1 ? '' : 's') + ' there)' : ' (that folder is not among the places Ryagram looks yet)')].filter(Boolean);
          return el('li', {}, box, el('label', { for: 'ck-' + c.key }, ' ' + parts.join(' \u2014 ')));
        })));
      }
      const remember = on => { if (on) reqOpen.add(rkey); else reqOpen.delete(rkey); };
      if (x.song === true && x.project_id && (x.folders || []).length) return el('li', { class: 'req' }, songBlock({ ...x, ui: {} }));      // a SONG request: the song card
      const wcRuns = !!(x.series && x.series.template === 'word-counter' && !x.series.problem);      // AUTOPILOT 12-13: a word counter has no folders (it reads the library) and still gets Plan and Build
      if (x.project_id && ((x.folders || []).length || wcRuns)) return el('li', { class: 'req' }, runBlock({ ...x, ui: { summary, extra: kids, open: () => reqOpen.has(rkey), remember } }));
      if (x.series) kids.unshift(el('p', { class: 'note series-not-here' }, x.series.problem ? 'This Short request could not be read: ' + x.series.problem : 'The app cannot make a ' + (x.series.name || 'series') + ' Short from a request yet: only a word counter runs from here.'));
      // a request with no folders to choose: the same one line, with its Details
      let open = reqOpen.has(rkey);
      const det = el('div', { class: 'req-details' }, ...kids);
      det.hidden = !open;
      const more = el('button', { type: 'button', class: 'button secondary small req-more', 'aria-expanded': open ? 'true' : 'false', onclick: () => { open = !open; det.hidden = !open; more.textContent = open ? 'Hide details' : 'Details'; if (more.setAttribute) more.setAttribute('aria-expanded', open ? 'true' : 'false'); remember(open); } }, open ? 'Hide details' : 'Details');
      return el('li', { class: 'req' }, el('div', { class: 'req-row' }, el('span', { class: 'req-sum', title: summary }, summary), kids.length ? more : null), det);
    })); }
    $('airq-msg').textContent = (r && r.message) || '';
    if (box.hidden) FB.hide(); else FB.ensureLoaded();       // v13: the Beta feedback control is asked for once, while the card is showing
  }
  // A SONG request (FACES 12-06): its own card, never the compilation card. The line the AI asked for is shown only as quoted text (the server quotes it); the person chooses the real folders and their OWN song;
  // "See the plan" makes a plan and no film; "Build" is the person's own press on THAT plan. Nothing here is sent anywhere.
  function songBlock(x) {
    const box = el('div', { class: 'runreq songreq open', 'data-song-card': 'yes' });
    const msg = el('p', { class: 'note', role: 'status' });
    const top = el('div', {});
    box.replaceChildren(top);
    let timer = null, drawn = false, open = true, gen = 0, lastSig = '';      // FACES 12-06: the choices fold behind Details like the plain card's (open to begin with: they are the first thing to do)
    const q = p => p + '?project=' + encodeURIComponent(x.project_id);
    async function act(path, extra) { msg.textContent = ''; try { const a = await api(path, { project_id: x.project_id, ...(extra || {}) }); if (a && a.refreshed && a.refreshed.length) msg.textContent = a.refreshed.map(f => f.note).join(' '); return a; } catch (e) { msg.textContent = e.message; return null; } }      // 12-07: a folder that changed since it was chosen says so, where this card shows its messages
    async function draw() {
      clearTimeout(timer);
      if (drawn && !box.isConnected) return;
      drawn = true;
      const my = ++gen;
      let v; try { v = await api(q('/api/request-song')); } catch (e) { msg.textContent = e.message; timer = setTimeout(draw, 4000); return; }
      if (my !== gen) return;      // a newer question was asked meanwhile
      if (!v || v.song !== true) { top.replaceChildren(el('p', { class: 'note' }, msg.textContent || '')); return; }
      if (typeof pressedIn !== 'undefined' && pressedIn === box) { timer = setTimeout(draw, 250); return; }      // a press is held down on this card: draw after it is let go
      const sig = JSON.stringify(v);
      if (sig === lastSig) { if (v.busy) timer = setTimeout(draw, 2000); return; }      // nothing changed: the buttons stay where they are
      lastSig = sig;
      const rows = v.folders.map(f => el('li', {}, '\u201c' + f.name + '\u201d: ' + (f.chosen ? 'chosen on this computer ' : 'not chosen yet '),
        el('button', { type: 'button', class: 'button secondary small', disabled: v.busy, onclick: async ev => { if (!ev.isTrusted) return; ev.currentTarget.disabled = true; const a = await act('/api/request-folder', { name: f.name }); if (a && a.chosen) msg.textContent = a.message || ''; draw(); } }, f.chosen ? 'Choose again' : 'Choose where it is')));
      const songBtn = el('button', { type: 'button', class: 'button secondary small', id: 'song-pick-' + x.project_id, disabled: v.busy, onclick: async ev => { if (!ev.isTrusted) return; ev.currentTarget.disabled = true; await act('/api/request-song-pick'); draw(); } }, v.song_chosen ? 'Choose another song' : 'Choose your song');
      const tick = el('input', { type: 'checkbox', id: 'song-rights-' + x.project_id, checked: v.rights, disabled: !v.song_chosen || v.busy, onchange: async ev => { if (!ev.isTrusted) return; await act('/api/request-song-rights', { ok: ev.currentTarget.checked }); draw(); } });
      const plan = el('button', { type: 'button', class: 'button ' + (v.can_build ? 'secondary' : 'primary'), disabled: !v.can_plan, onclick: async ev => { if (!ev.isTrusted) return; plan.disabled = true; await act('/api/request-song-plan'); draw(); } }, 'See the plan');
      const build = el('button', { type: 'button', class: 'button ' + (v.can_build ? 'primary' : 'secondary'), disabled: !v.can_build, onclick: async ev => { if (!ev.isTrusted) return; build.disabled = true; await act('/api/request-song-build'); draw(); } }, 'Build');
      const cancel = el('button', { type: 'button', class: 'button secondary', disabled: !v.busy, onclick: async ev => { if (!ev.isTrusted) return; await act('/api/request-song-cancel'); draw(); } }, 'Cancel');
      const planBits = [];
      if (v.says) planBits.push(el('p', { class: 'song-says' }, v.says));
      if (typeof v.seconds === 'number') planBits.push(el('p', { class: 'note song-seconds' }, 'About ' + v.seconds + ' seconds.'));
      if ((v.gaps || []).length) planBits.push(el('p', { class: 'note song-gaps' }, 'Words left out of the song: ' + v.gaps.join(', ') + '.'));
      for (const n of (v.notes || [])) planBits.push(el('p', { class: 'note song-note' }, n));
      if (Array.isArray(v.heard) && v.heard.length) planBits.push(el('ul', { class: 'note song-heard' }, v.heard.map(n => el('li', {}, String(n) + ': ' + String(v.heard_note || '')))));
      const stateWord = { needs: 'Needs your choices', ready: 'Ready for a plan', planning: 'Planning', planned: 'Ready to build', cannot: 'Cannot be sung', stale: 'Plan out of date', building: 'Building', built: 'Done', refused: 'Stopped', bug: 'Stopped', failed: 'Stopped', cancelled: 'Stopped' }[v.state] || '';
      const film = v.film ? el('p', { class: 'note song-film' }, 'File: ', el('span', { class: 'film-name' }, v.film)) : null;
      const det = el('div', { class: 'req-details' }, el('ul', {}, ...rows),
        el('p', {}, el('span', { class: 'song-name' }, v.song_chosen ? 'Your song: ' + v.song_name + ' ' : 'No song chosen yet. '), songBtn),
        el('label', { class: 'logswitch', for: 'song-rights-' + x.project_id }, tick, ' I have the right to use this song.'));
      det.hidden = !open;
      const moreBtn = el('button', { type: 'button', 'data-k': 'more', class: 'button secondary small req-more', 'aria-expanded': open ? 'true' : 'false', onclick: () => { open = !open; det.hidden = !open; moreBtn.textContent = open ? 'Hide details' : 'Details'; moreBtn.setAttribute('aria-expanded', open ? 'true' : 'false'); } }, open ? 'Hide details' : 'Details');
      top.replaceChildren(
        el('div', { class: 'req-row' }, el('span', { class: 'req-sum' }, 'A song film'), el('span', { class: 'req-state' }, stateWord), moreBtn),
        el('p', { class: 'note' }, 'Your AI asked for a song film. It wants this line sung:'),
        el('p', { class: 'song-line' }, v.line),
        el('p', { class: 'note' }, v.yours_words),
        det,
        el('div', { class: 'actions' }, plan, build, cancel),
        ...planBits, el('p', { class: 'note song-words', role: 'status' }, v.words), ...[film].filter(Boolean), msg,
        el('p', { class: 'note' }, v.local_words), el('p', { class: 'note' }, v.only_after));
      if (v.busy) timer = setTimeout(draw, 2000);
    }
    draw();
    return box;
  }
  // PROGRESS while Plan and Build run: a moving ring, what it is doing now, how far. This computer's page only: the file name is shown here and is never reported.
  // The block is built once and updated in place, so the ring keeps turning between the page's questions.
  function progressView() {
    const spin = el('span', { class: 'spinner', 'aria-hidden': 'true' });
    const head = el('strong', { class: 'progress-head' });
    const bar = el('progress', { class: 'progress-all', max: '100', value: '0', 'aria-label': 'Overall progress' });
    const detail = el('p', { class: 'note' });
    const vbar = el('progress', { class: 'progress-video', max: '100', value: '0', 'aria-label': 'This video' });      // v11: the video being listened to, as its own bar (the detail line says its percent too)
    const lAll = el('span', { class: 'bar-label bar-label-all' }), lVid = el('span', { class: 'bar-label bar-label-video' });      // v21: each bar says what it measures (placed by the style's order; they come last in the card so nothing else moves)
    const node = el('div', { class: 'progress-card', role: 'group', 'aria-label': 'How far it has got' }, el('div', { class: 'row' }, spin, head), bar, detail, vbar, lAll, lVid);
    node.hidden = true; vbar.hidden = true; lVid.hidden = true;
    return {
      node,
      show(p, fallback) {
        const has = !!(p && p.headline), known = has && typeof p.overall === 'number', vknown = has && typeof p.file_pct === 'number';
        head.textContent = has ? p.headline : fallback;
        detail.textContent = has ? (p.detail || '') : '';
        const one = has && p.files === 1;                      // v21: ONE video is one bar; several videos are two (all of them, then the one being heard)
        lAll.textContent = one ? 'This video' : 'All videos'; lVid.textContent = 'This video';
        bar.hidden = !known; lAll.hidden = !known; if (known) bar.value = p.overall;
        vbar.hidden = !vknown || one; lVid.hidden = !vknown || one; if (vknown) vbar.value = p.file_pct;
        node.hidden = false;
      },
      hide() { node.hidden = true; },
    };
  }
  // PLAY IT HERE (v17): the finished film plays in this page, from this computer. The page names only the request (its id); the app finds the film it built and serves only a file inside its own films folder.
  // v21: the finished film's heading in numbers when this computer knows them ("Your film: 12 clips, 48 s"); the file's name sits under it as a note
  // AUTOPILOT 12-13: a series Short request in one line, from the app's own plain view of it (names and words as text only)
  function seriesSum(v) {
    if (!v || v.problem) return 'A Short request that could not be read';
    let t = 'A ' + (v.name || 'series') + ' Short';
    if (v.template === 'word-counter') {
      t += ': ' + (v.politicians || []).join(', ') + (v.signature ? ', their signature phrases' : ' saying \u201c' + (v.phrase || '') + '\u201d') + (v.dates ? ' (' + v.dates + ')' : '');
      const box = v.container || (v.container_open ? v.container_choice : null);
      t += box === 'speedrun:60' ? ', a speed run: as many as fit in under a minute' + (v.container ? '' : ' (your pick)') : (v.container ? ', from ' + v.container : (v.container_open ? (v.container_choice ? ', from ' + v.container_choice + ' (your pick)' : ', no container picked yet') : ''));
      t += v.context_tail ? ', each clip to the end of its sentence' : '';
      t += v.narration ? ', with a narration line' : ', in their own voice';
    }
    return t;
  }
  function filmLabel(run) {
    const n = Number.isInteger(run.clips) ? run.clips : (Array.isArray(run.clips) ? run.clips.length : null), sec = typeof run.film_seconds === 'number' && isFinite(run.film_seconds) ? Math.round(run.film_seconds) : null;
    if (n === null || sec === null || n < 0 || sec < 0) return 'Your film';
    return 'Your film: ' + n + ' clip' + (n === 1 ? '' : 's') + ', ' + sec + ' s';
  }
  // walk 5 A4 (12-04, 'player loaded with first frame'): a press on 'Ready player' calls open(true): the player comes into view, loaded and showing its first frame, and does NOT start; the person presses play. The film link on the page calls open() and only shows it
  function filmPlayer(pid) {
    const node = el('div', { class: 'play-box' });
    node.hidden = true;
    async function open(fromPress) {
      node.hidden = false;
      node.replaceChildren(el('p', { class: 'note', role: 'status' }, 'Getting your film ready...'));
      let r; try { r = await api('/api/play-check?project=' + encodeURIComponent(pid)); } catch (e) { node.replaceChildren(el('p', { class: 'note play-words', role: 'status' }, e.message)); return; }
      const v = el('video', { class: 'play-video', controls: true, playsinline: true, preload: 'auto', 'aria-label': 'Your film' });      // walk 5 A4: a READY player: it loads the film now and waits on its first frame (nothing starts by itself: the person presses play)
      v.addEventListener('error', () => { node.replaceChildren(el('p', { class: 'note play-words', role: 'status' }, r.failed_words)); });
      v.src = '/api/film-play?project=' + encodeURIComponent(pid) + '&t=' + encodeURIComponent(T) + '#t=0.1';      // #t=0.1: the browser shows the first frame, not a black box
      node.replaceChildren(v, el('p', { class: 'note play-words' }, r.words));
      if (fromPress) { try { node.scrollIntoView({ block: 'nearest' }); } catch (e) { /* an old page: it stays where it is */ } }
    }
    return { node, open };
  }
  // a link to this page that names a film (/?film=<the request's id>): the card at the top plays it, or says in one sentence that it is not on this computer. Nothing starts and nothing is sent.
  (function () {
    const q = new URLSearchParams(location.search).get('film') || (location.hash.match(/^#film=([0-9A-Za-z-]{1,64})$/) || [])[1] || '';
    if (!q || !$('play-card')) return;
    const fp = filmPlayer(q.slice(0, 64));
    $('play-body').replaceChildren(fp.node);
    $('play-card').hidden = false;
    fp.open();
  })();
  // CHECK YOUR MATCHES (v11): after a Plan, the person's own matches, one row each: Play, Confirm, Reject. The clips are played from this computer. The buttons act only on a press the browser says a person made
  // (isTrusted); the app refuses an answer for a clip that was not played here. The rows carry a phrase and an answer, never a file name. Nothing is sent until the person ticks the box and presses Send.
  function calibrateView(x) {
    const node = el('div', { class: 'calibrate-card', role: 'group', 'aria-label': 'Check your matches' });
    node.hidden = true;
    const player = el('video', { class: 'calibrate-player', controls: true, playsinline: true, preload: 'none', controlsList: 'nodownload', disablepictureinpicture: true, 'aria-label': 'The clip you are checking' });
    const heard = new Set();
    let loaded = false, last = null, msg = '', playingId = '';
    // v18: ONE meaning of "the clip was played", whichever control started it (the row's Play button or the video's own play control or a click on the video). It counts only what the BROWSER reports (isTrusted),
    // only after a person's press started it (the Play press, or the browser's transient user activation at the play event), and only for real forward play of the loaded clip: seeking does not count, a paused or
    // zero-length element does not count, and play faster than real time counts only as real time. The app's own door still needs the clip fetched and its length passed before it takes an answer.
    let started = false, credit = 0, lastT = null, lastW = 0;
    const PLAY_MIN_S = 0.8, END_SLACK_S = 0.3, END_TAIL_S = 0.6;
    const userActive = () => !(typeof navigator !== 'undefined' && navigator.userActivation) || navigator.userActivation.isActive === true;
    const durationOf = () => { const d = player.duration; return typeof d === 'number' && isFinite(d) && d > 0 ? d : 0; };
    const playedEnough = slack => { const d = durationOf(); return d > 0 && credit >= Math.max(Math.min(PLAY_MIN_S, d), d - slack); };      // real play of nearly the whole clip, and at least 0.8 s (the browser's own end event allows for a missed tick or two)
    let answerBtns = {};                              // row id -> its Confirm and Reject buttons on the page now
    function openButtons(id) { if (!(last && last.sent)) (answerBtns[id] || []).forEach(b => { b.disabled = false; }); }
    function unlock(id) { if (id && !heard.has(id)) { heard.add(id); openButtons(id); } }
    function resetPlay() { started = false; credit = 0; lastT = null; }
    function setClip(it) { playingId = it.id; resetPlay(); player.src = url('/api/calibrate-clip') + '&item=' + encodeURIComponent(it.id) + '&t=' + encodeURIComponent(T); }
    const url = p => p + '?project=' + encodeURIComponent(x.project_id);
    async function call(path, body) { try { const r = await api(path, { project_id: x.project_id, ...body }); msg = ''; return r; } catch (e) { msg = e.message; return null; } }
    function playClip(it) {                          // a person's press on the row's Play button (the caller has checked isTrusted)
      if (playingId !== it.id || !player.src) setClip(it);
      started = true;
      if (typeof player.play === 'function') { const pr = player.play(); if (pr && pr.catch) pr.catch(() => {}); }
    }
    const trusted = ev => !!ev && ev.isTrusted === true;
    const track = () => { lastT = typeof player.currentTime === 'number' ? player.currentTime : null; lastW = performance.now(); };
    player.addEventListener('play', ev => { if (!trusted(ev)) return; if (userActive()) started = true; track(); });
    player.addEventListener('playing', ev => { if (trusted(ev)) track(); });
    ['pause', 'seeking', 'waiting', 'emptied'].forEach(k => player.addEventListener(k, ev => { if (trusted(ev)) lastT = null; }));
    player.addEventListener('timeupdate', ev => {
      if (!trusted(ev) || !playingId || !started || player.paused || player.seeking) { lastT = null; return; }
      const t = player.currentTime, w = performance.now();
      if (typeof t !== 'number' || !isFinite(t)) { lastT = null; return; }
      if (lastT !== null) { const dm = t - lastT, dr = (w - lastW) / 1000; if (dm > 0 && dm <= 1.5) credit += Math.min(dm, dr + 0.05); }
      lastT = t; lastW = w;
      if (playedEnough(END_SLACK_S)) unlock(playingId);
    });
    player.addEventListener('ended', ev => { if (trusted(ev) && playingId && started && playedEnough(END_TAIL_S)) unlock(playingId); });
    player.addEventListener('click', ev => { if (trusted(ev) && player.paused && player.readyState === 0 && typeof player.play === 'function') { const pr = player.play(); if (pr && pr.catch) pr.catch(() => {}); } });      // a click on the picture starts a clip that is not loaded yet (the browser does this itself once it has loaded)
    player.addEventListener('error', () => { if (playingId) { msg = 'This clip could not be played here.'; load(true); } });
    async function answer(it, a) { const r = await call('/api/calibrate-answer', { item: it.id, answer: a }); if (r) paint(r); else if (last) paint(last); }
    async function optin(on) { const r = await call('/api/calibrate-optin', { on }); if (r) paint(r); else if (last) paint(last); }
    async function send() { const r = await call('/api/calibrate-send', {}); if (r) { msg = r.words || ''; paint(r.view || last); } else if (last) paint(last); }
    function thumb(it) {                              // v21: the first frame of the match from this computer; when it cannot be made the picture removes itself and the plain Play button remains
      const im = el('img', { class: 'calibrate-thumb', alt: '', loading: 'lazy', width: '112', height: '63' });
      im.addEventListener('error', () => { im.remove(); });
      im.src = url('/api/calibrate-thumb') + '&item=' + encodeURIComponent(it.id) + '&t=' + encodeURIComponent(T);
      return im;
    }
    // CONNECT 12-03 (walk 4 finding 3): two sliders for ALL clips. A press or a key by the person (isTrusted) saves the choice on this computer, plays the clip being checked again with exactly that padding
    // (it is the clip Build will make), and asks for it to be heard again before an answer. Build uses the same numbers for every clip and does not plan again.
    const padInputs = {};
    const fmtS = n => Number(n).toFixed(2) + ' s';
    async function setPad(key, val) {
      const p = last && last.pad; if (!p) return;
      const lead = key === 'lead' ? Number(val) : Number(padInputs.lead ? padInputs.lead.value : p.lead);
      const trail = key === 'trail' ? Number(val) : Number(padInputs.trail ? padInputs.trail.value : p.trail);
      const r = await call('/api/calibrate-pad', { lead, trail });
      if (!r) { if (last) paint(last); return; }
      heard.delete(playingId);
      paint(r);
      const cur = r.items.find(i => i.id === playingId);
      if (cur) { setClip(cur); started = true; if (typeof player.play === 'function') { const pr = player.play(); if (pr && pr.catch) pr.catch(() => {}); } }
      const f = padInputs[key]; if (f && typeof f.focus === 'function') f.focus();
    }
    function padBox(v) {
      const p = v.pad; if (!p) return null;
      const one = (key, label) => {
        const out = el('output', { class: 'calibrate-pad-value' }, fmtS(p[key]));
        const inp = el('input', { type: 'range', class: 'calibrate-pad-' + key, min: String(p.min), max: String(p.max), step: String(p.step), value: String(p[key]), 'aria-label': label,
          oninput: ev => { out.textContent = fmtS(ev.currentTarget.value); }, onchange: ev => { if (!ev.isTrusted) return; setPad(key, ev.currentTarget.value); } });
        padInputs[key] = inp;
        return el('label', { class: 'calibrate-pad-row' }, el('span', { class: 'calibrate-pad-label' }, label), inp, out);
      };
      const reset = el('button', { type: 'button', class: 'button quiet small calibrate-pad-reset', disabled: Math.abs(p.lead - p.default_lead) < 1e-6 && Math.abs(p.trail - p.default_trail) < 1e-6,
        onclick: ev => { if (!ev.isTrusted) return; (async () => { const r = await call('/api/calibrate-pad', { lead: p.default_lead, trail: p.default_trail }); if (r) { heard.delete(playingId); paint(r); } else if (last) paint(last); })(); } }, p.words.reset);
      return el('div', { class: 'calibrate-pad' }, el('h4', {}, p.words.title), one('lead', p.words.start), one('trail', p.words.end), el('p', { class: 'note' }, p.words.hint), reset);
    }
    function row(it, v) {
      const ok = heard.has(it.id) && !v.sent && !it.unplayable;
      const mk = (label, a) => { const b = el('button', { type: 'button', class: 'button ' + (it.answer === a ? 'primary' : 'secondary') + ' small', 'data-answer': a, disabled: !ok, onclick: ev => { if (!ev.isTrusted) return; answer(it, a); } }, label); (answerBtns[it.id] = answerBtns[it.id] || []).push(b); return b; };
      const state = it.answer === 'confirm' ? 'Confirmed' : it.answer === 'reject' ? 'Rejected' : (it.unplayable ? 'Could not be played here' : '');
      return el('li', { class: 'calibrate-row' + (it.id === playingId ? ' current' : '') }, el('span', { class: 'calibrate-n' }, 'Clip ' + it.n + ': \u201c' + it.phrase + '\u201d'),
        el('div', { class: 'actions' }, el('button', { type: 'button', class: 'button secondary small calibrate-play', 'data-play': it.id, disabled: v.sent || it.unplayable, 'aria-label': 'Play clip ' + it.n, onclick: ev => { if (!ev.isTrusted) return; playClip(it); } }, thumb(it), el('span', { class: 'calibrate-play-word' }, 'Play')), mk('Confirm', 'confirm'), mk('Reject', 'reject'), el('span', { class: 'calibrate-state', role: 'status' }, state)));
    }
    function paint(v) {
      last = v;
      if (!v || !v.available) { node.hidden = true; return; }
      answerBtns = {};
      const cur = v.items.find(i => i.id === playingId);                  // the video always holds a clip, so its own play control works: the one chosen, else the first not yet answered
      if (!v.sent && (!cur || cur.answer || cur.unplayable)) { const nx = v.items.find(i => !i.answer && !i.unplayable); if (nx) setClip(nx); }
      const box = el('input', { type: 'checkbox', checked: !!v.opt_in, disabled: !!v.sent, onchange: ev => { if (!ev.isTrusted) return; optin(ev.currentTarget.checked); } });      // (a request written here has no opt-in and no Send: v.local)
      const sendBtn = el('button', { type: 'button', class: 'button secondary', disabled: !v.can_send, onclick: ev => { if (!ev.isTrusted) return; send(); } }, v.send_label);
      const at = Math.max(0, v.items.findIndex(i => i.id === playingId)) + 1;
      const pbox = padBox(v);
      node.replaceChildren(el('h3', {}, v.title), el('p', { class: 'note' }, v.intro), el('p', { class: 'calibrate-which', role: 'status' }, 'Check each match: clip ' + at + ' of ' + v.items.length), player, el('p', { class: 'note' }, v.hint), ...(pbox ? [pbox] : []), el('ul', { class: 'calibrate-list' }, ...v.items.map(it => row(it, v))),
        el('p', {}, el('strong', { class: 'calibrate-progress' }, v.progress_words)),
        ...(v.local ? [el('p', { class: 'note', role: 'status' }, msg)] : [el('div', { class: 'calibrate-optin' }, el('label', { class: 'logswitch' }, box, ' ' + v.optin_words), el('p', { class: 'note' }, v.optin_note), el('div', { class: 'actions' }, sendBtn), el('p', { class: 'note', role: 'status' }, msg || v.send_words))]));
      node.hidden = false;
    }
    async function load(force) { if (loaded && !force) return; loaded = true; let r = null; try { r = await api(url('/api/calibrate')); msg = ''; } catch (e) { msg = e.message; } if (r) paint(r); }
    return { node, ensureLoaded() { load(false); }, hide() { node.hidden = true; loaded = false; heard.clear(); playingId = ''; resetPlay(); } };
  }
  // TELL US WHAT BROKE OR RATE THIS (v13, Beta): one of four choices, an optional note, and the person's press on Send. The words come from this computer's app. Nothing is sent without the press; a press the
  // browser did not make itself (isTrusted false) does nothing. The site decides what a note may hold: its refusal sentence is shown as it came. Nothing here is stored on the page or the computer.
  function feedbackView() {
    const node = el('div', { class: 'feedback-card', role: 'group', 'aria-label': 'Tell us what broke or rate this' });
    node.hidden = true;
    let v = null, loaded = false, open = false, choice = '', note = '', msg = '', busy = false;
    async function call(path, body) { try { const r = await api(path, body || {}); return r; } catch (e) { msg = e.message; return null; } }
    function hintFor() {
      if (note.length > v.note_max) return v.hint_long;
      if (/[^\s@]+@[^\s@]+/.test(note)) return v.hint_email;
      if (/[a-z]:[\\/]|\\|\/[\w.-]*\/|(^|\s)~?\/[\w.-]+|\.(mp4|mov|mkv|avi|webm|m4v|wmv|mpg|mpeg|flv|rmvb|mp3|wav|jpg|png|txt|json|py|exe)\b|\w+:\/\/|\bwww\./i.test(note)) return v.hint_place;
      return '';
    }
    async function openForm() { const r = await call('/api/feedback-open'); if (r) { open = true; msg = ''; } paint(); }
    async function closeForm() { await call('/api/feedback-close'); open = false; choice = ''; note = ''; msg = ''; paint(); }
    async function send() {
      if (busy || !choice) return;
      busy = true; msg = v.sending_label; paint();
      const r = await call('/api/feedback-send', { choice, note });
      busy = false;
      if (r) { msg = r.words || ''; if (r.sent) { open = false; choice = ''; note = ''; } }
      paint();
    }
    function paint() {
      if (!v || !v.available) { node.hidden = true; return; }
      node.hidden = false;
      const tag = el('span', { class: 'beta-tag' }, v.tag);
      if (!open) {
        const openBtn = el('button', { type: 'button', class: 'button secondary', onclick: ev => { if (!ev.isTrusted) return; openForm(); } }, v.open_label);
        node.replaceChildren(el('p', { class: 'note' }, tag, ' ', v.means), el('div', { class: 'actions' }, openBtn), el('p', { class: 'note', role: 'status' }, msg));
        return;
      }
      const radios = v.choices.map(c => el('label', { class: 'check' }, el('input', { type: 'radio', name: 'feedback-choice', value: c.key, checked: choice === c.key, disabled: busy, onchange: ev => { if (!ev.isTrusted) return; choice = c.key; paint(); } }), ' ' + c.label));
      const sendBtn = el('button', { type: 'button', class: 'button primary', disabled: !choice || busy || note.length > v.note_max, onclick: ev => { if (!ev.isTrusted) return; send(); } }, busy ? v.sending_label : v.send_label);
      const area = el('textarea', { id: 'feedback-note', maxlength: String(v.note_max), rows: '3', 'aria-describedby': 'feedback-counter', disabled: busy, oninput: ev => { note = ev.currentTarget.value; const cnt = $('feedback-counter'); if (cnt) cnt.textContent = note.length + ' of ' + v.note_max; const h = $('feedback-hint'); if (h) h.textContent = hintFor(); sendBtn.disabled = !choice || busy || note.length > v.note_max; } });
      area.value = note;
      const closeBtn = el('button', { type: 'button', class: 'button quiet', disabled: busy, onclick: ev => { if (!ev.isTrusted) return; closeForm(); } }, v.close_label);
      node.replaceChildren(el('h3', {}, v.heading, ' ', tag), el('p', { class: 'note' }, v.means),
        el('fieldset', {}, el('legend', {}, v.choices_label), ...radios),
        el('label', { for: 'feedback-note' }, v.note_label), area,
        el('p', { class: 'note', id: 'feedback-counter' }, note.length + ' of ' + v.note_max),
        el('p', { class: 'note' }, v.note_help), el('p', { class: 'note', id: 'feedback-hint', role: 'status' }, hintFor()),
        el('div', { class: 'actions' }, sendBtn, closeBtn), el('p', { class: 'note', role: 'status' }, msg));
    }
    async function load(force) { if (loaded && !force) return; loaded = true; let r = null; try { r = await api('/api/feedback'); } catch (e) { r = null; } v = r; paint(); }
    return { node, ensureLoaded() { load(false); }, hide() { node.hidden = true; loaded = false; v = null; open = false; choice = ''; note = ''; msg = ''; } };
  }
  // v15 (FACES 11-29): the Game night card's copy of the control above: the same words and rules, its own door (/api/gamenight-feedback...) and element names (gn-feedback-...). The part is never on the page.
  function gameNightFeedbackView() {
    const node = el('div', { class: 'feedback-card', role: 'group', 'aria-label': 'Tell us what broke or rate this' });
    node.hidden = true;
    let v = null, loaded = false, open = false, choice = '', note = '', msg = '', busy = false;
    async function call(path, body) { try { const r = await api(path, body || {}); return r; } catch (e) { msg = e.message; return null; } }
    function hintFor() {
      if (note.length > v.note_max) return v.hint_long;
      if (/[^\s@]+@[^\s@]+/.test(note)) return v.hint_email;
      if (/[a-z]:[\\/]|\\|\/[\w.-]*\/|(^|\s)~?\/[\w.-]+|\.(mp4|mov|mkv|avi|webm|m4v|wmv|mpg|mpeg|flv|rmvb|mp3|wav|jpg|png|txt|json|py|exe)\b|\w+:\/\/|\bwww\./i.test(note)) return v.hint_place;
      return '';
    }
    async function openForm() { const r = await call('/api/gamenight-feedback-open'); if (r) { open = true; msg = ''; } paint(); }
    async function closeForm() { await call('/api/gamenight-feedback-close'); open = false; choice = ''; note = ''; msg = ''; paint(); }
    async function send() {
      if (busy || !choice) return;
      busy = true; msg = v.sending_label; paint();
      const r = await call('/api/gamenight-feedback-send', { choice, note });
      busy = false;
      if (r) { msg = r.words || ''; if (r.sent) { open = false; choice = ''; note = ''; } }
      paint();
    }
    function paint() {
      if (!v || !v.available) { node.hidden = true; return; }
      node.hidden = false;
      const tag = el('span', { class: 'beta-tag' }, v.tag);
      if (!open) {
        const openBtn = el('button', { type: 'button', class: 'button secondary', onclick: ev => { if (!ev.isTrusted) return; openForm(); } }, v.open_label);
        node.replaceChildren(el('p', { class: 'note' }, tag, ' ', v.means), el('div', { class: 'actions' }, openBtn), el('p', { class: 'note', role: 'status' }, msg));
        return;
      }
      const radios = v.choices.map(c => el('label', { class: 'check' }, el('input', { type: 'radio', name: 'gn-feedback-choice', value: c.key, checked: choice === c.key, disabled: busy, onchange: ev => { if (!ev.isTrusted) return; choice = c.key; paint(); } }), ' ' + c.label));
      const sendBtn = el('button', { type: 'button', class: 'button primary', disabled: !choice || busy || note.length > v.note_max, onclick: ev => { if (!ev.isTrusted) return; send(); } }, busy ? v.sending_label : v.send_label);
      const area = el('textarea', { id: 'gn-feedback-note', maxlength: String(v.note_max), rows: '3', 'aria-describedby': 'gn-feedback-counter', disabled: busy, oninput: ev => { note = ev.currentTarget.value; const cnt = $('gn-feedback-counter'); if (cnt) cnt.textContent = note.length + ' of ' + v.note_max; const h = $('gn-feedback-hint'); if (h) h.textContent = hintFor(); sendBtn.disabled = !choice || busy || note.length > v.note_max; } });
      area.value = note;
      const closeBtn = el('button', { type: 'button', class: 'button quiet', disabled: busy, onclick: ev => { if (!ev.isTrusted) return; closeForm(); } }, v.close_label);
      node.replaceChildren(el('h3', {}, v.heading, ' ', tag), el('p', { class: 'note' }, v.means),
        el('fieldset', {}, el('legend', {}, v.choices_label), ...radios),
        el('label', { for: 'gn-feedback-note' }, v.note_label), area,
        el('p', { class: 'note', id: 'gn-feedback-counter' }, note.length + ' of ' + v.note_max),
        el('p', { class: 'note' }, v.note_help), el('p', { class: 'note', id: 'gn-feedback-hint', role: 'status' }, hintFor()),
        el('div', { class: 'actions' }, sendBtn, closeBtn), el('p', { class: 'note', role: 'status' }, msg));
    }
    async function load(force) { if (loaded && !force) return; loaded = true; let r = null; try { r = await api('/api/gamenight-feedback'); } catch (e) { r = null; } v = r; paint(); }
    return { node, ensureLoaded() { load(false); }, hide() { node.hidden = true; loaded = false; v = null; open = false; choice = ''; note = ''; msg = ''; } };
  }
  // A press held down on a card (FACES 12-06): the card is not drawn again until the press is over, so the button under the pointer is still there when it is let go (a click needs both halves on one button)
  let pressedIn = null;
  document.addEventListener('pointerdown', ev => { pressedIn = ev.target && ev.target.closest ? ev.target.closest('.runreq') : null; }, true);
  for (const k of ['pointerup', 'pointercancel']) document.addEventListener(k, () => { pressedIn = null; }, true);
  // Plan and Build on a request (FACES 11-27, gap G1): the person chooses a real folder for each folder NAME; the paths stay on this computer
  // A2: each request is ONE row (what it is, where it stands, its buttons); the folders, the switch, the notes, what was found and the matches card are behind Details, open in place.
  // `x.ui` (put there by the list, optional): { summary, extra: nodes for the details, open: () => bool, remember: bool => void }
  function runBlock(x) {
    const opts = x.ui || {};
    let open = !!(opts.open && opts.open());
    const box = el('div', { class: open ? 'runreq open' : 'runreq' });
    const runOpts = { summary: x.series ? seriesSum(x.series) : null };
    const msg = el('p', { class: 'note', role: 'status' });
    const top = el('div', {}), pv = progressView(), cal = calibrateView(x);
    box.replaceChildren(top, pv.node, cal.node);
    let timer = null, drawn = false, fails = 0, gen = 0, lastSig = '', autoGo = false;
    async function draw() {
      clearTimeout(timer);
      if (drawn && !box.isConnected) return;       // the list was redrawn: this block is gone, and it must not keep telling the app the page is open
      drawn = true;
      const my = ++gen;
      let r; try { r = await api('/api/request-run?project=' + encodeURIComponent(x.project_id)); if (fails) msg.textContent = ''; fails = 0; } catch (e) { if (my !== gen) return; msg.textContent = e.message; fails += 1; timer = setTimeout(draw, Math.min(60000, 2000 * Math.pow(2, Math.min(fails, 5)))); return; }      // one failed question does not end the asking: it is tried again after 4 s, 8 s ... at most a minute
      if (my !== gen) return;      // a newer question was asked meanwhile: only the newest answer is drawn, and only one chain of questions runs
      if (typeof pressedIn !== 'undefined' && pressedIn === box) { timer = setTimeout(draw, 250); return; }      // a press is held down on this card: draw after it is let go
      const run = r.run || {}, mine = run.project_id === x.project_id, st = mine ? run.state : 'none', busy = st === 'planning' || st === 'building', waiting = st === 'drafted';
      const refreshSaid = a => { if (a && a.refreshed && a.refreshed.length) msg.textContent = a.refreshed.map(f => f.note).join(' '); return a; };      // 12-07: a folder that changed since it was chosen says so, where this card shows its messages
      // FACES 12-06 (Hide details): the card is drawn again only when what it shows has changed (the moving progress is not part of that and is updated in place), so the buttons stay put between the page's questions
      const sig = JSON.stringify({ ...r, run: { ...run, progress: null }, st });
      if (sig !== lastSig) {
      lastSig = sig;
      const fk = typeof document !== 'undefined' && document.activeElement && top.contains(document.activeElement) ? document.activeElement.getAttribute('data-k') : null;      // the key a person is on stays on it after the card is drawn again
      const rows = (r.folders || []).map(f => el('li', {}, '\u201c' + f.name + '\u201d: ' + (f.chosen ? 'chosen on this computer ' : 'not chosen yet '),
        el('button', { type: 'button', class: 'button secondary small', onclick: async ev2 => { ev2.currentTarget.disabled = true; try { const a = await api('/api/request-folder', { project_id: x.project_id, name: f.name }); msg.textContent = a.chosen ? a.message : ''; } catch (e) { msg.textContent = e.message; } draw(); } }, f.chosen ? 'Choose again' : 'Choose where it is')));
      const plan = el('button', { type: 'button', 'data-k': 'plan', class: 'button ' + (waiting ? 'secondary' : 'primary'), disabled: busy, onclick: async () => {
        plan.disabled = true;
        // 12-04: Plan asks for the folders it still needs. One chooser per folder name that has no folder on this computer yet (a name chosen before for another request is already filled in); the person's own press opened it, and if a chooser is closed without a choice Plan stops there and says which name is missing
        const missing = (r.folders || []).filter(f => !f.chosen);
        for (const f of missing) {
          msg.textContent = 'Choose where \u201c' + f.name + '\u201d is on this computer.';
          let a; try { a = await api('/api/request-folder', { project_id: x.project_id, name: f.name }); } catch (e) { msg.textContent = e.message; draw(); return; }
          if (!a.chosen) { msg.textContent = 'Plan needs a folder for \u201c' + f.name + '\u201d. Press Plan again when you are ready to choose it.'; draw(); return; }
          msg.textContent = '';
        }
        pv.show(null, 'Looking through your videos on this computer...');
        try { await api('/api/request-plan', { project_id: x.project_id }).then(refreshSaid); } catch (e) { msg.textContent = e.message; }
        draw();
      } }, 'Plan');
      const build = el('button', { type: 'button', 'data-k': 'build', 'aria-describedby': st === 'planning' ? 'build-hint-' + x.project_id : null, class: 'button ' + (waiting ? 'primary' : 'secondary'), disabled: st !== 'drafted', onclick: async () => { build.disabled = true; pv.show(null, 'Building your film on this computer...'); try { await api('/api/request-build', { project_id: x.project_id }).then(refreshSaid); } catch (e) { msg.textContent = e.message; } draw(); } }, 'Build');
      const cancel = el('button', { type: 'button', 'data-k': 'cancel', class: 'button secondary', disabled: !(busy || waiting), onclick: async () => { try { await api('/api/request-cancel', {}); } catch (e) { msg.textContent = e.message; } draw(); } }, 'Cancel');
      const unsent = mine && run.reports_not_sent > 0 ? 'Ryagram could not be told how far this got (' + run.reports_not_sent + ' update' + (run.reports_not_sent > 1 ? 's' : '') + ' not sent). Your film is not affected.' : '';
      const said = mine ? (run.site_words || run.app_words || '') : '';      // the site's refusal of an update, as one of our own fixed sentences
      const words = (mine && run.words ? [run.words, run.next].filter(Boolean).join(' ') : '') + (said ? ' ' + said : (unsent ? ' ' + unsent : ''));
      // v10: how many places were found (after Plan), and the finished film's name with a button that shows it in the computer's own file window. Words and names come from this computer's app and are set as text only.
      const found = run.found && (st === 'drafted' || st === 'building' || st === 'built') ? run.found : null;       // st is 'none' for another request's run
      const foundBox = found ? el('div', { class: 'found-card', role: 'group', 'aria-label': 'What was found' }, el('p', {}, el('strong', {}, found.words)), found.shown ? el('p', { class: 'note' }, found.shown) : null) : null;
      const openBtn = el('button', { type: 'button', class: 'button primary', onclick: async () => { openBtn.disabled = true; try { await api('/api/request-open-folder', { project_id: x.project_id }); msg.textContent = 'Opened the folder.'; } catch (e) { msg.textContent = e.message; } openBtn.disabled = false; } }, 'Open the folder');
      const fp = filmPlayer(x.project_id);
      const playBtn = el('button', { type: 'button', class: 'button secondary', onclick: () => { playBtn.disabled = true; fp.open(true).then(() => { playBtn.disabled = false; }); } }, 'Ready player');
      const shareShut = run.series === true && run.hits_confirmed !== true;      // AUTOPILOT 12-13: a word counter Short is shared only once every hit is played and ticked heard
      const filmBox = st === 'built' && run.film ? el('div', { class: 'film-card', role: 'group', 'aria-label': 'Your finished film' }, el('p', { class: 'film-label' }, filmLabel(run)), el('p', { class: 'note' }, 'File: ', el('span', { class: 'film-name' }, run.film)), shareShut ? el('p', { class: 'note share-locked', role: 'status' }, 'Share opens when every clip in the hit list is played and ticked heard. The hit list is in the folder beside the film.') : null, el('div', { class: 'actions' }, openBtn, playBtn, shareShut ? null : window.ryagramShare ? window.ryagramShare.button({ name: run.film, source: { url: '/api/film-play?project=' + encodeURIComponent(x.project_id) + '&t=' + encodeURIComponent(T), headers: {} }, openFolder: () => api('/api/request-open-folder', { project_id: x.project_id }) }) : null), fp.node) : null;
      // v19: the second listen to quiet stretches: a checkbox (on unless the person switched it off; only when this engine has the option) and, while it is on, the one sentence that listening can take longer
      // AUTOPILOT 12-13: a series Short request: what it is, its two switches (title card, hook caption) and, for signature phrases, the pick. Set as text only; the choices stay on this computer
      const ser = r.series && r.series.available ? r.series : null;
      const serSet = k => async ev => { if (!ev.isTrusted) return; const bx = ev.currentTarget; bx.disabled = true; try { await api('/api/request-series', { project_id: x.project_id, [k]: bx.checked }); msg.textContent = ''; } catch (e) { msg.textContent = e.message; } draw(); };
      const serPick = ser && ser.signature ? ((ser.suggestions || []).length ? el('fieldset', { class: 'series-pick' }, el('legend', {}, 'Their signature phrases (after you pick another, press Plan again)'),
          ...ser.suggestions.map(g => el('label', { class: 'series-pick-row' }, el('input', { type: 'radio', name: 'pick-' + x.project_id, 'data-k': 'pick-' + g.n, value: String(g.n), checked: g.n === ser.pick, disabled: busy, onchange: async ev => { if (!ev.isTrusted) return; try { await api('/api/request-series', { project_id: x.project_id, pick: g.n }); msg.textContent = ''; } catch (e) { msg.textContent = e.message; } draw(); } }), ' ' + g.n + '. \u201c' + g.phrase + '\u201d: ' + g.count + ' times in ' + g.recordings + ' recordings')))
        : el('p', { class: 'note series-pick-note' }, 'Press Plan to find their signature phrases. The first one is used until you pick another.')) : null;
      // AUTOPILOT 12-14: a word counter with no container: Plan lists what the library supports (hits and seconds, tightest first); the person picks one, then Plan again. Nothing is made before that
      const boxes = ser && ser.container_open ? (ser.container_options || []) : [];
      const pickBox = spec => async ev => { if (!ev.isTrusted) return; try { await api('/api/request-series', { project_id: x.project_id, container: spec }); msg.textContent = ''; } catch (e) { msg.textContent = e.message; } draw(); };
      // AUTOPILOT 12-14: a speed run is offered on its own (one politician): the clips are timed, not dated, so it is never in the engine's list
      const speedRow = ser && ser.container_open && ser.speedrun_offer ? el('label', { class: 'series-container-row series-speedrun' }, el('input', { type: 'radio', name: 'box-' + x.project_id, 'data-k': 'box-speedrun:60', value: 'speedrun:60', checked: ser.container_choice === 'speedrun:60', disabled: busy, onchange: pickBox('speedrun:60') }),
          ' A speed run: as many as fit in under a minute, the fastest clean ones from all their footage (dates do not matter)') : null;
      const serBoxes = ser && ser.container_open ? el('div', { class: 'series-containers' }, (boxes.length || speedRow) ? el('fieldset', { class: 'series-container' }, el('legend', {}, 'What unifies the clips (pick one, then press Plan again)'),
          ...boxes.map(o => el('label', { class: 'series-container-row' + (o.enough ? '' : ' too-few') }, el('input', { type: 'radio', name: 'box-' + x.project_id, 'data-k': 'box-' + o.spec, value: o.spec, checked: o.spec === ser.container_choice, disabled: busy || !o.enough,
            onchange: pickBox(o.spec) }),
            ' ' + o.spec + ': ' + o.hits + ' hit' + (o.hits === 1 ? '' : 's') + ' in ' + o.recordings + ' recording' + (o.recordings === 1 ? '' : 's') + ', about ' + o.seconds + ' s' + (o.enough ? '' : ' (too few for a Short)') + ' \u2014 \u201c' + o.title + '\u201d')), speedRow) : null,
        boxes.length || ser.container_choice ? null : el('p', { class: 'note series-container-note' }, 'No container is picked yet. Press Plan to see what your library has (a year, a term, a campaign or one kind of event), with hits and seconds. Nothing is made until you pick one.')) : null;
      // AUTOPILOT 12-14: the context tail box (off by default); suggested for a generic phrase; locked off for a speed run
      const serTail = ser && ser.template === 'word-counter' && ser.context_tail_label ? el('div', { class: 'series-tail' },
        el('label', { class: 'logswitch' }, el('input', { type: 'checkbox', 'data-k': 'series-tail', checked: !!ser.context_tail, disabled: busy || !!ser.context_tail_locked, onchange: serSet('context_tail') }), ' ' + ser.context_tail_label),
        ser.context_tail_locked ? el('p', { class: 'note series-tail-note' }, 'A speed run is cut tight, so the context tail stays off.')
          : (ser.context_tail_suggested && !ser.context_tail ? el('p', { class: 'note series-tail-note' }, 'Suggested for this phrase: it says little on its own, so the end of each sentence shows what was said. Press Plan again after you tick it.') : null)) : null;
      const serBox = ser ? (ser.problem ? el('p', { class: 'note series-problem' }, 'This Short request could not be read: ' + ser.problem) : el('div', { class: 'series-box', role: 'group', 'aria-label': 'Your Short' },
        el('p', { class: 'note series-sum' }, seriesSum(ser)),
        ser.runs_here ? null : el('p', { class: 'note series-not-here' }, 'The app cannot make a ' + ser.name + ' Short from a request yet: only a word counter runs from here.'),
        el('label', { class: 'logswitch' }, el('input', { type: 'checkbox', 'data-k': 'series-title', checked: !!ser.title_card, disabled: busy || !!ser.title_locked, onchange: serSet('title_card') }), ' ' + ser.title_label),
        ser.title_locked ? el('p', { class: 'note' }, 'A narration line is spoken over the title card, so the title card stays on.') : null,
        el('label', { class: 'logswitch' }, el('input', { type: 'checkbox', 'data-k': 'series-hook', checked: !!ser.hook_caption, disabled: busy, onchange: serSet('hook_caption') }), ' ' + ser.hook_label),
        serTail, serPick, serBoxes)) : null;
      const hole = r.hole && r.hole.available && !ser ? r.hole : null;
      const holeBox = hole ? el('div', { class: 'hole-pass' }, el('label', { class: 'logswitch' }, el('input', { type: 'checkbox', checked: !!hole.on, disabled: busy, onchange: async ev => { if (!ev.isTrusted) return; const bx = ev.currentTarget; bx.disabled = true; try { await api('/api/request-hole-pass', { on: bx.checked }); msg.textContent = ''; } catch (e) { msg.textContent = e.message; } draw(); } }), ' ' + hole.label), hole.note ? el('p', { class: 'note hole-note' }, hole.note) : null) : null;
      const needs = (r.folders || []).some(f => !f.chosen);
      const stateWord = st === 'planning' ? 'Planning' : (st === 'building' ? 'Building' : (st === 'drafted' ? 'Ready to build' : (st === 'choose' ? 'Pick a container' : (st === 'built' ? 'Done' : (st === 'failed' || st === 'cancelled' ? 'Stopped' : (needs ? 'Needs folders' : 'Not started'))))));
      const summary = opts.summary || runOpts.summary || x.phrase || '';
      // FACES 12-06: what the card is doing, in words, so Planning is not read as Building. The phrase is shown only as quoted text (set as text, never as markup).
      const quoted = x.phrase ? '\u201c' + x.phrase + '\u201d' : '';
      const phaseWords = ser && st === 'planning' ? 'Planning: Ryagram is looking through your library on this computer for the clips. Nothing is made yet. You\'ll see how many it found, then press Build.'
        : ser && st === 'building' ? 'Building: Ryagram is making your Short on this computer now.'
        : st === 'planning' ? 'Planning: Ryagram is listening to your videos' + (quoted ? (x.search === 'words' ? ' to find the words ' : ' to find every ') + quoted : '') + ". Nothing is made yet. You'll see the moments it found, then press Build."
        : (st === 'building' ? 'Building: Ryagram is making your film on this computer now.' : '');
      const phaseBox = phaseWords ? el('p', { class: 'phase-says', role: 'status' }, phaseWords) : null;
      const hint = st === 'planning' ? el('p', { class: 'note build-hint', id: 'build-hint-' + x.project_id }, 'Build unlocks when the plan is ready.') : null;
      // the per-request switch (compilations only; a song request has its own card and no switch): off unless the person turned it on; kept on this computer
      const auto = r.auto && r.auto.available ? r.auto : null;
      const autoBox = auto ? el('input', { type: 'checkbox', id: 'auto-' + x.project_id, 'data-k': 'auto', checked: !!auto.on, onchange: async ev => { if (!ev.isTrusted) return; const bx = ev.currentTarget; try { await api('/api/request-auto-build', { project_id: x.project_id, on: bx.checked }); msg.textContent = ''; } catch (e) { msg.textContent = e.message; bx.checked = !bx.checked; } draw(); } }) : null;
      const autoSays = auto && auto.on ? (st === 'drafted' ? (run.auto_due === true ? '' : 'This plan is already ready, so press Build yourself.') : (st === 'building' || st === 'built' ? '' : auto.note)) : '';
      const autoRow = auto ? el('div', { class: 'auto-build' }, el('label', { class: 'logswitch', for: 'auto-' + x.project_id }, autoBox, ' ' + auto.label), autoSays ? el('p', { class: 'note auto-note', role: 'status' }, autoSays) : null) : null;
      const reviewNote = st === 'built' && run.auto_built === true ? el('p', { class: 'review-note', role: 'status' }, 'This film was built automatically. The matches it used are listed below, so you can check them now.') : null;
      const det = el('div', { class: 'req-details' }, (r.folders || []).length || !ser ? el('p', { class: 'note' }, 'Choose where each folder is. Ryagram only ever sees the name.') : null, el('ul', {}, ...rows), ...[holeBox].filter(Boolean), ...(opts.extra || []), ...(st === 'failed' || st === 'choose' ? [] : [el('p', { class: 'note' }, words)]), ...[foundBox].filter(Boolean));
      det.hidden = !open;
      const moreBtn = el('button', { type: 'button', 'data-k': 'more', class: 'button secondary small req-more', 'aria-expanded': open ? 'true' : 'false', onclick: () => { open = !open; det.hidden = !open; box.className = 'runreq' + (open ? ' open' : '') + (st === 'built' && run.auto_built === true ? ' review' : ''); moreBtn.textContent = open ? 'Hide details' : 'Details'; if (moreBtn.setAttribute) moreBtn.setAttribute('aria-expanded', open ? 'true' : 'false'); if (opts.remember) opts.remember(open); } }, open ? 'Hide details' : 'Details');
      const row = el('div', { class: 'req-row' }, el('span', { class: 'req-sum', title: summary }, summary), el('span', { class: 'req-state' }, stateWord), el('span', { class: 'req-btns' }, plan, build, cancel), moreBtn);
      top.replaceChildren(row, ...[serBox, phaseBox, hint, autoRow, reviewNote].filter(Boolean), ...(st === 'failed' || st === 'choose' ? [el('p', { class: 'note' }, words)] : []), ...[filmBox].filter(Boolean), msg, det);
      if (fk) { const nf = top.querySelector('[data-k="' + fk + '"]'); if (nf && !nf.disabled && nf.focus) nf.focus(); }
      }
      if (busy) pv.show(run.progress, st === 'planning' ? 'Looking through your videos on this computer...' : 'Building your film on this computer...'); else pv.hide();
      box.className = 'runreq' + (open ? ' open' : '') + (st === 'built' && run.auto_built === true ? ' review' : '');      // after an automatic Build the match list shows even with Details folded (the 'review' class)
      if (st === 'drafted' || st === 'building' || st === 'built') cal.ensureLoaded(); else cal.hide();      // v11: the person's own matches, once the draft exists
      if (st === 'drafted' && run.auto_due === true && !autoGo) {      // FACES 12-06: the switch was on when this plan became ready: the app asks for its ONE automatic Build (it counts them, and refuses a second)
        autoGo = true; pv.show(null, 'Building your film on this computer...');
        try { await api('/api/request-build', { project_id: x.project_id, auto: true }); } catch (e) { msg.textContent = e.message; }
        autoGo = false; draw(); return;
      }
      if (busy) timer = setTimeout(draw, 2000);
      else if (waiting) timer = setTimeout(draw, 10000);      // a plan waiting for Build is held open on Ryagram only while this page keeps asking
    }
    draw();
    return box;
  }
  // the live editor card (NEXT-CONNECT 142): the film's Ryagram project and the person's two switches; nothing is sent until one is on
  async function drawLive() {
    if (!$('live-card')) return;
    try {
      const s = await api('/api/live/sync');
      const reqs = (await api('/api/ai-requests').catch(() => ({}))).requests || [];
      const sel = $('live-project');
      const seen = new Set();
      sel.replaceChildren(el('option', { value: '' }, 'None'), ...reqs.filter(x => x.project_id && !seen.has(x.project_id) && seen.add(x.project_id)).map(x => el('option', { value: x.project_id }, x.title || x.phrase)));
      sel.value = s.project || '';
      $('live-mirror').checked = !!s.mirror; $('live-ai').checked = !!s.ai_visible; $('live-ai').disabled = !s.mirror;
      $('live-msg').textContent = s.message || (s.mirror && !s.project ? 'Choose the project first.' : (s.signed_in ? '' : 'Sign this computer in to Ryagram first (the Sign in card) to use this.'));
      if ($('live-link')) $('live-link').href = '/live?t=' + encodeURIComponent(T) + '&mode=compilation&project=' + (s.project ? encodeURIComponent(s.project) : 'local');
    } catch (e) { $('live-msg').textContent = e.message; }
  }
  async function saveLive() {
    try {
      await api('/api/live/sync', { project: $('live-project').value || null, mirror: $('live-mirror').checked, ai_visible: $('live-mirror').checked && $('live-ai').checked });
    } catch (e) { $('live-msg').textContent = e.message; }
    drawLive();
  }
  if ($('live-card')) { for (const id of ['live-project', 'live-mirror', 'live-ai']) $(id).addEventListener('change', saveLive); drawLive(); setInterval(drawLive, 30000); }
  // downloads your AI asked for (NEXT-CONNECT 152): every request waits for the person's press
  let dlErr = '';                                                  // the last refusal stays on screen until the person does something else
  const dlGB = n => n == null ? 'size not stated' : (n >= 1073741824 ? (n / 1073741824).toFixed(2) + ' GB' : (n / 1048576).toFixed(1) + ' MB');
  async function drawDownloads() {
    if (!$('dl-card')) return;
    let r; try { r = await api('/api/downloads'); } catch (e) { $('dl-msg').textContent = e.message; return; }
    $('dl-card').hidden = !r.on;
    if (!r.on) return;
    $('dl-folder-note').textContent = r.folder_set ? 'A folder is chosen.' : 'No folder chosen yet.';
    $('dl-msg').textContent = dlErr || r.message || '';
    $('dl-list').replaceChildren(...r.plans.map(p => {
      const li = el('li', { class: 'panel' });
      const head = el('p', {}, el('strong', {}, p.shown), p.punycode ? ' (written as ' + p.host + ')' : '', ' \u2014 ' + (p.label === 'official' ? 'an official website' : 'Ryagram has NOT checked this website'));
      li.append(head, el('p', {}, 'Your AI says: \u201c' + (p.why || '(no reason given)') + '\u201d'), el('p', { class: 'note' }, 'File: ' + (p.name || 'not looked up yet') + ' \u00b7 ' + dlGB(p.size) + (p.state === 'downloading' ? ' \u00b7 ' + p.progress + '%' : '') + ' \u00b7 ' + p.state + (p.note ? ' \u2014 ' + p.note : '')));
      if (p.state === 'waiting') {
        const anyway = el('input', { type: 'checkbox', id: 'dl-any-' + p.id });
        const act = async (what, body) => { dlErr = ''; try { await api('/api/downloads/' + what, Object.assign({ id: p.id }, body || {})); } catch (e) { dlErr = e.message; } drawDownloads(); };
        const row = el('div', { class: 'actions' }, el('button', { type: 'button', class: 'button secondary' }, 'Look up the size'), el('button', { type: 'button', class: 'button primary' }, 'Download'), el('button', { type: 'button', class: 'button secondary' }, 'No'));
        row.children[0].addEventListener('click', () => act('look')); row.children[1].addEventListener('click', () => act('approve', { use_anyway: anyway.checked })); row.children[2].addEventListener('click', () => act('decline'));
        li.append(row);
        if (p.label !== 'official') li.append(el('label', { class: 'logswitch', for: 'dl-any-' + p.id }, anyway, ' Use it anyway: I trust this website'));
      } else if (p.state === 'downloading' || p.state === 'unpacking') {
        const b = el('button', { type: 'button', class: 'button secondary' }, 'Cancel'); b.addEventListener('click', async () => { try { await api('/api/downloads/cancel', { id: p.id }); } catch (e) { /* shown next time */ } drawDownloads(); }); li.append(b);
      }
      return li;
    }));
  }
  if ($('dl-card')) {
    $('dl-folder').addEventListener('click', async () => { dlErr = ''; try { await api('/api/downloads/folder', {}); } catch (e) { dlErr = e.message; } drawDownloads(); });
    drawDownloads(); setInterval(drawDownloads, 4000);
  }
  async function drawBlur() {
    try {
      const b = await api('/api/edit/blur');
      $('blur-on').checked = !!b.on; $('blur-on').disabled = !b.available; $('blur-msg').textContent = b.message || '';
    } catch (e) { $('blur-msg').textContent = e.message; }
  }
  if ($('share-card')) {
    $('share-go').addEventListener('click', async () => {
      const btn = $('share-go'); btn.disabled = true; $('share-msg').textContent = 'Working' + String.fromCharCode(8230); $('share-notes').replaceChildren();
      try {
        const r = await api('/api/edit/share-recipe', {});
        $('share-msg').textContent = r.message; $('share-notes').replaceChildren(...(r.notes || []).map(n => el('li', {}, n)));
      } catch (e) { $('share-msg').textContent = e.message; } finally { btn.disabled = false; }
    });
    $('blur-on').addEventListener('change', async () => {
      try { const b = await api('/api/edit/blur', { on: $('blur-on').checked }); $('blur-on').checked = !!b.on; $('blur-msg').textContent = b.message || ''; }
      catch (e) { $('blur-msg').textContent = e.message; drawBlur(); }
    });
    drawBlur();
  }
  async function refreshRequests() { try { const r = await api('/api/ai-requests'); drawAiTile(r); drawRequests(r); } catch (e) { /* the card keeps what it had */ } }
  setInterval(refreshRequests, 60000);
  // FACES 12-09: My films: the Share button for the last film (its name only; the film is read from /film when the person opens the Share box and the browser can share a file)
  async function refreshFilmShare() {
    const box = $('film-share'); if (!box) return;
    try {
      const r = await api('/api/share-film');
      if (!r.film || !window.ryagramShare) { box.hidden = true; return; }
      box.hidden = false; $('film-share-name').textContent = 'Film: ' + r.film;
      $('film-share-body').replaceChildren(window.ryagramShare.button({ name: r.film, source: { url: '/film?t=' + encodeURIComponent(T), headers: {} }, openFolder: () => api('/api/open-folder', {}) }));
    } catch (e) { box.hidden = true; }
  }
  refreshFilmShare();
  async function refreshLinks() { try { drawLinks(await api('/api/links')); } catch (e) { /* the card keeps what it had */ } }
  $('links-go').addEventListener('click', async ev3 => {
    const b = ev3.currentTarget; b.disabled = true;
    try { drawLinks(await api('/api/links-upload', { title: $('links-title').value, rights: $('links-rights').checked })); } catch (e) { $('links-msg').textContent = e.message; b.disabled = false; }
  });
  api('/api/signin').then(r => { drawSignin(r); refreshNode(); refreshLinks(); refreshRequests(); }).catch(() => {});
  // GAMES 11-29: Game night from one video on this computer (tools/ryagram_gamenight.py). The page never gets the room's host key.
  let gnTimer = null;
  const GFB = gameNightFeedbackView();      // v15 (FACES 11-29): rate tonight / tell us what broke, after the night has ended; part games is fixed by the app
  if ($('gn-fb')) $('gn-fb').replaceChildren(GFB.node);
  function drawGameNight(v) {
    // GAMES 12-04, walk 5 G6 and G7: a phone on mobile data cannot reach the room at all, so the words are on this card; the first
    // night, the firewall box Windows shows names 'Python' (the room runs on the app's own Python). New words, waiting for the owner's yes.
    const GN_BEFORE_WIFI = 'Each phone must be on the same Wi-Fi as this computer. A phone on mobile data cannot join.';
    const GN_BEFORE_FIREWALL = 'The first time, Windows may ask whether to allow "Python" on networks: that is the Ryagram game room. Allow it on private networks, like your home Wi-Fi, so phones can join.';
    const GN_RUNNING_WIFI = 'If a phone cannot open the address, check that it is on this Wi-Fi and not on mobile data.';
    const body = $('gn-body'); if (!body) return;
    const msg = t => { $('gn-msg').textContent = t || ''; };
    const btn = (label, cls, fn) => el('button', { type: 'button', class: 'button ' + cls, onclick: async ev => { ev.currentTarget.disabled = true; try { drawGameNight(await fn()); } catch (e) { msg(e.message); refreshGameNight(); } } }, label);
    const kids = [];
    if (!v.ready) { kids.push(el('p', { class: 'note' }, v.why_not)); body.replaceChildren(...kids); GFB.hide(); return; }
    if (v.state === 'idle' || v.state === 'ended' || v.state === 'failed') {
      kids.push(el('p', {}, 'Play Guess the next line with real clips from ONE video on this computer. Its lines come from its subtitles (a track inside it, or a .srt with the same name beside it), or from your library\'s transcript of it (your library is only read). The clips play on the TV screen; phones on your home Wi-Fi join with the code, and the code is the only lock: anyone on your Wi-Fi who has it can join. Nothing is uploaded, and the clips are deleted when the night ends.'));
      kids.push(el('p', { class: 'note', id: 'gn-before' }, GN_BEFORE_WIFI + ' ' + GN_BEFORE_FIREWALL));      // GAMES 12-04 walk 5 G6, G7
      kids.push(btn('Pick a video and start', 'primary', async () => { const r = await api('/api/pick', { multiple: false }); if (!r.files || !r.files.length) { msg('No video picked.'); return api('/api/gamenight'); } msg('Starting the game night...'); return api('/api/gamenight-start', { video: r.files[0] }); }));
      if (v.watch_ready) {
        kids.push(el('p', {}, 'Or watch along with your own stream: play the episode in your streaming app on the TV, and this computer tells you when to pause and the phones guess the next line. Pick your own copy of the episode, or just its subtitle file (.srt or .vtt): only its lines are read (or your library\'s transcript of your copy).'));
        kids.push(btn('Watch along with your stream', 'secondary', async () => { const r = await api('/api/gamenight-pick', { mode: 'watch' }); if (!r.files || !r.files.length) { msg('No video picked.'); return api('/api/gamenight'); } msg('Starting the watch-along...'); return api('/api/gamenight-start', { video: r.files[0], mode: 'watch' }); }));
      }
    } else {
      kids.push(el('p', {}, el('strong', {}, v.video)));
      if (v.code) kids.push(el('p', {}, 'Room code ', el('strong', { id: 'gn-code' }, v.code), v.phone ? ' \u00b7 phones open ' : '', v.phone ? el('strong', { id: 'gn-phone' }, v.phone) : ''));
      if (v.phone) kids.push(el('p', { class: 'note', id: 'gn-wifi' }, GN_RUNNING_WIFI));      // GAMES 12-04 walk 5 G7
      if (v.state === 'starting') kids.push(el('p', { class: 'note' }, 'Getting the night ready: reading the video\'s lines and opening the room...'));
      if (v.has_tv && v.state === 'running') kids.push(btn(v.mode === 'watch' ? 'Open the host screen (on this computer)' : 'Open the TV screen', 'primary', () => api('/api/gamenight-open-tv', {}).then(() => api('/api/gamenight'))));
      if (v.state === 'starting' || v.state === 'running') kids.push(btn('End the night', 'secondary', () => api('/api/gamenight-end', {})));
    }
    if (v.left_before) kids.push(el('p', { class: 'note', id: 'gn-left-before' }, v.left_before));
    if (v.words) kids.push(el('p', { class: 'note', role: 'status' }, v.words));
    if (v.lines && v.lines.length) kids.push(el('details', { open: v.state === 'failed' }, el('summary', {}, 'What the game night says'), el('pre', { id: 'gn-lines' }, v.lines.join('\n'))));
    body.replaceChildren(...kids);
    if (v.ready && v.state === 'ended') GFB.ensureLoaded(); else GFB.hide();      // v15: asked for once, only while the card says the night has ended
    clearTimeout(gnTimer); if (['starting', 'running', 'ending'].includes(v.state)) gnTimer = setTimeout(refreshGameNight, 2000);
  }
  async function refreshGameNight() { try { drawGameNight(await api('/api/gamenight')); } catch (e) { /* the card keeps what it had */ } }
  refreshGameNight();
  let modelChoices = [], dlLast = { state: 'idle', can: false }, dlTimer = null;
  function drawDl(d) {
    dlLast = d;
    const c = modelChoices.find(x => x.name === $('model').value);
    const running = d.state === 'running';
    const show = d.can && c && (c.ready === false || running || d.state === 'failed');
    $('model-dl').hidden = !show; $('airq-model').hidden = !show;       // the request card shows the same download (Plan needs the model), so nobody has to open the hand-made section
    if (!show) return;
    const what = `This downloads the ${c.label} listening model once (about ${c.mb} MB) from ${d.host}. Nothing of yours is sent, and every file is checked before it is kept.`;
    $('model-dl-note').textContent = what; $('airq-model-note').textContent = 'Plan needs a listening model, and it is not on this computer yet. ' + what;
    for (const p of ['model-dl', 'airq-model']) { $(p + '-go').disabled = running; $(p + '-stop').hidden = !running; $(p + '-bar').hidden = !running; }
    let said = '';
    if (running) {
      const pct = d.total ? Math.round(100 * d.done / d.total) : 0;
      $('model-dl-bar').value = pct; $('airq-model-bar').value = pct;
      said = `${Math.round(d.done / 1048576)} of ${Math.round(d.total / 1048576)} MB`;
    } else { said = d.state === 'failed' || d.state === 'cancelled' ? d.message : ''; }
    $('model-dl-status').textContent = said; $('airq-model-status').textContent = said;
  }
  async function dlPoll(was) {
    clearTimeout(dlTimer);
    try {
      const d = await api('/api/model-download');
      if (was === 'running' && d.state === 'done') { say(d.message); await loadModels(); return; }
      drawDl(d);
      if (d.state === 'running') dlTimer = setTimeout(() => dlPoll('running'), 700);
    } catch (e) { /* the card keeps what it had */ }
  }
  async function startModelDl() {
    $('model-dl-go').disabled = true; $('airq-model-go').disabled = true;
    try { drawDl(await api('/api/model-download', { model: $('model').value })); dlPoll('running'); } catch (e) { $('model-dl-status').textContent = e.message; $('airq-model-status').textContent = e.message; $('model-dl-go').disabled = false; $('airq-model-go').disabled = false; }
  }
  async function stopModelDl() { try { await api('/api/model-cancel', {}); } catch (e) { /* the next poll shows the end */ } }
  $('model-dl-go').addEventListener('click', startModelDl); $('airq-model-go').addEventListener('click', startModelDl);
  $('model-dl-stop').addEventListener('click', stopModelDl); $('airq-model-stop').addEventListener('click', stopModelDl);
  $('airq-model-pick').addEventListener('click', () => { $('manual').open = true; $('model').scrollIntoView({ block: 'center' }); $('model').focus(); });
  async function loadModels() {
    try {
      const r = await api('/api/models');
      modelChoices = r.choices;
      $('model').replaceChildren(...r.choices.map(c => el('option', { value: c.name }, c.label + (c.ready === false ? ` \u2013 not downloaded yet (about ${c.mb} MB)` : c.ready ? ' \u2013 ready' : ` \u2013 about ${c.mb} MB, downloaded once`))));
      $('model').value = r.default; $('model-hint').textContent = r.hint;
      dlPoll();
    } catch (e) { /* the page still works; the server then uses its own default */ }
  }
  const WORDS_NOTE = $('words-note').textContent;
  let recipes = [], current = null, binds = {}, folderNotes = {}, planned = false, poll = null, lastState = '', lastWait = '', builtWords = '', eff = null, skippedNow = [], autoTried = false;
  const say = text => { $('job-status').textContent = ''; setTimeout(() => { $('job-status').textContent = text; }, 50); };      // the quiet status line a screen reader announces once
  const why = text => { $('why').textContent = text; };
  const refreshNotes = list => { const got = {}; for (const f of (Array.isArray(list) ? list : [])) if (f && typeof f.slot === 'string' && typeof f.note === 'string' && f.note) got[f.slot] = (got[f.slot] ? got[f.slot] + ' ' : '') + f.note; const ks = Object.keys(got); for (const k of ks) folderNotes[k] = got[k]; if (ks.length) drawSlots(); return ks.length; };      // 12-07: a chosen folder that changed since it was chosen says so under its slot
  const fresh = keep => { if (!keep) { eff = null; skippedNow = []; } planned = false; soundFor = ''; $('sound-out').replaceChildren(); $('build').disabled = true; why('Build turns on after a Plan says the files are ready.'); $('plan-out').replaceChildren(); };
  function drawSlots() {
    const box = $('slots'); box.replaceChildren();
    if (!current) return;
    for (const s of current.slots) {
      const files = binds[s.id] || [];
      const dropNote = el('p', { class: 'note drop-note' });
      const zone = el('div', { class: 'slot', role: 'group', 'aria-label': `${s.label}: you can drop a video file here` }, el('h3', {}, s.optional ? s.label + ' (optional)' : s.label), el('p', { class: 'note' }, (s.multiple ? 'One or more video files.' : 'One video file.') + (s.optional ? ' Optional: you can leave this empty.' : '') + ' Drag a video file here from a folder window, or press Choose a file.'), dropNote,
        files.length ? el('ul', {}, files.map(f => el('li', {}, f))) : el('p', { class: 'note' }, s.optional ? 'Nothing chosen: this one is skipped.' : 'No file chosen yet.'),
        folderNotes[s.id] ? el('p', { class: 'note', role: 'status' }, folderNotes[s.id]) : null,
        el('div', { class: 'row' }, el('button', { type: 'button', class: 'button secondary', 'aria-label': `Choose a file for ${s.label}`, onclick: async ev => {
          const btn = ev.currentTarget; btn.disabled = true;      // (currentTarget is gone after an await, so keep the button)
          try { const r = await api('/api/pick', { multiple: s.multiple }); if (r.files.length) { binds[s.id] = s.multiple ? (binds[s.id] || []).concat(r.files) : r.files.slice(0, 1); fresh(); drawSlots(); } }
          catch (e) { $('recipe-note').textContent = e.message; } finally { btn.disabled = false; }
        } }, files.length ? 'Add or change' : 'Choose a file\u2026'),
        s.multiple ? el('button', { type: 'button', class: 'button secondary', 'aria-label': `Choose a whole folder of videos for ${s.label}`, onclick: async ev => {
          const btn = ev.currentTarget; btn.disabled = true;
          try { const r = await api('/api/pick-folder', {}); if (r.folder) { binds[s.id] = (binds[s.id] || []).concat([r.folder]); folderNotes[s.id] = r.message; fresh(); drawSlots(); } else if (r.message) { folderNotes[s.id] = r.message; drawSlots(); } }
          catch (e) { $('recipe-note').textContent = e.message; } finally { btn.disabled = false; }
        } }, 'Choose a folder\u2026') : null,
        files.length ? el('button', { type: 'button', class: 'button secondary', 'aria-label': `Clear the files for ${s.label}`, onclick: () => { binds[s.id] = []; delete folderNotes[s.id]; fresh(); drawSlots(); ev('slot_cleared'); } }, 'Clear') : null));
      zone.append();
      wireDrop(zone, s, dropNote);
      box.append(zone);
    }
  }
  // A page is not told where a dropped file lives, only its name, size and time, so the server finds it on this computer (it reads folder listings only; nothing is opened or sent).
  function wireDrop(zone, s, note) {
    const stop = ev => { ev.preventDefault(); ev.stopPropagation(); };
    zone.addEventListener('dragenter', ev => { stop(ev); zone.classList.add('drop-over'); });
    zone.addEventListener('dragover', ev => { stop(ev); zone.classList.add('drop-over'); });
    zone.addEventListener('dragleave', ev => { stop(ev); zone.classList.remove('drop-over'); });
    zone.addEventListener('drop', async ev => {
      stop(ev); zone.classList.remove('drop-over');
      const dropped = [...(ev.dataTransfer && ev.dataTransfer.files ? ev.dataTransfer.files : [])];
      if (!dropped.length) { note.textContent = 'I did not receive a file. Drag a video file from a folder window.'; return; }
      note.textContent = 'Looking for the file on this computer\u2026';
      const got = [], problems = [], before = JSON.stringify(binds[s.id] || []), recipeThen = current;
      for (const f of (s.multiple ? dropped : dropped.slice(0, 1))) {
        try {
          const r = await api('/api/locate', { name: f.name, size: f.size, mtime_ms: f.lastModified });
          if (r.matches.length === 1) got.push(r.matches[0]);
          else if (r.matches.length > 1) { problems.push({ name: f.name, choices: r.matches }); }
          else problems.push({ name: f.name, none: true, timed_out: r.timed_out });
        } catch (e) { problems.push({ name: f.name, error: e.message }); }
      }
      const changed = recipeThen !== current || JSON.stringify(binds[s.id] || []) !== before;      // the person gave this slot a file another way while the search ran: a 'not found' answer is old news now
      if (changed) problems.length = 0;
      if (got.length) { binds[s.id] = s.multiple ? (binds[s.id] || []).concat(got) : got.slice(0, 1); fresh(); drawSlots(); say(`Added ${got.length} file${got.length === 1 ? '' : 's'} to ${s.label}.`); }
      const again = [...document.querySelectorAll('.slot')].find(z => z.getAttribute('aria-label').startsWith(s.label + ':'));
      const out = again ? again.querySelector('.drop-note') : note;
      const lines = [];
      for (const pr of problems) {
        if (pr.error) lines.push(el('p', {}, `${pr.name}: ${pr.error}`));
        else if (pr.none) lines.push(el('p', {}, `I could not find where ${pr.name} is on this computer${pr.timed_out ? ' in the time I had' : ''}. Press Choose a file instead.`));
        else lines.push(el('div', {}, el('p', {}, `More than one file looks like ${pr.name}. Which one?`), el('ul', {}, pr.choices.map(c => el('li', {}, el('button', { type: 'button', class: 'button secondary', onclick: () => { binds[s.id] = s.multiple ? (binds[s.id] || []).concat([c]) : [c]; fresh(); drawSlots(); } }, c))))));
      }
      out.replaceChildren(...lines);
      if (!lines.length) out.textContent = '';
    });
  }
  window.addEventListener('dragover', ev => ev.preventDefault());      // a file dropped outside a slot must not make the browser open it
  window.addEventListener('drop', ev => ev.preventDefault());
  function drawRecipe() {
    const r = recipes.find(x => x.file === $('recipe').value);
    current = r && r.ok ? r : null; binds = {}; fresh();
    $('recipe-note').textContent = !r ? '' : !r.ok ? `This recipe is refused: ${r.problem}` : '';
    $('words').value = current && current.has_find && current.op === 'words' ? current.find : ''; $('words').placeholder = current ? current.find : '';      // a recipe made of words runs on its own words (a shared recipe needs no retyping); an every-time recipe still asks for the person's own
    $('words').disabled = !current || !current.has_find;
    $('words-note').textContent = current && current.op === 'every' ? 'Type one word or a short phrase. The film shows EVERY time it is said in your videos, one after another.' : WORDS_NOTE;
    drawSlots();
  }
  $('recipe').addEventListener('change', () => { drawRecipe(); ev('recipe_changed', { recipe: $('recipe').value.replace(/\.json$/i, '') }); });
  $('model').addEventListener('change', () => { fresh(); drawDl(dlLast); ev('model_changed', { model: $('model').value }); });
  $('words').addEventListener('input', fresh);
  $('words').addEventListener('change', () => ev('words_edited', { chars: $('words').value.length }));
  // what the engine is asked: the words go along only when they differ from the recipe file's own
  window.RyagramMaker = { reqBody: () => (current ? reqBody() : null), needsWords: () => !!(current && current.has_find && !$('words').value.replace(/\s+/g, ' ').trim()) };      // BUILDER 12-18: the Auto-build card adds what is set up here
  const reqBody = () => { const w = $('words').value.replace(/\s+/g, ' ').trim(); const b = { recipe: current.file, binds, model: $('model').value }; if (w && w !== current.find) b.phrase = w; if (eff) { b.typed = b.phrase || current.find; b.phrase = eff; b.skipped = skippedNow; } return b; };
  $('use-paste').addEventListener('click', async () => {
    try {
      const r = await api('/api/paste', { text: $('paste').value });
      const unknown = Object.keys(r.binds).filter(k => !current || !current.slots.some(s => s.id === k));
      for (const [k, v] of Object.entries(r.binds)) if (current && current.slots.some(s => s.id === k)) binds[k] = v;
      fresh(); drawSlots();
      const notes = r.bad.concat(unknown.map(k => `${k} is not a slot of this recipe`));
      $('paste-note').textContent = notes.length ? 'Not used: ' + notes.join('; ') + '.' : 'Used. Check the slots above, then press Plan.';
    } catch (e) { $('paste-note').textContent = e.message; }
  });
  function summary(p) {
    return el('div', { class: 'panel' }, el('p', { class: 'ok' }, 'Your files are ready to use.'),
      el('dl', {}, el('dt', {}, 'Film it would write'), el('dd', {}, `${p.film_stamped} (in ${p.out_dir}; the date and time are added so an earlier film is never replaced)`), el('dt', {}, 'Words it will find'), el('dd', {}, p.find), el('dt', {}, 'Files'),
        el('dd', {}, p.slots.map(s => el('div', {}, `${s.label}: `, s.files.map(f => `${f.name} (${f.mb < 1 ? 'under 1 MB' : f.mb + ' MB'})`).join('; ')))), el('dt', {}, 'How carefully it listens'), el('dd', {}, p.model_label || p.model), el('dt', {}, 'How long the listening takes'), el('dd', {}, p.listen_words),
        el('dt', {}, 'Network'), el('dd', {}, p.network), el('dt', {}, 'Room on the work drive'), el('dd', {}, `${p.free_gb} GB free`)));
  }
  $('plan').addEventListener('click', () => runPlan(false));
  async function runPlan(auto) {
    if (!auto) { eff = null; skippedNow = []; autoTried = false; }
    if (!current) { $('plan-out').replaceChildren(el('p', { class: 'problems', role: 'alert' }, 'Choose a recipe first.')); return; }
    if (current.has_find && !$('words').value.replace(/\s+/g, ' ').trim()) { $('plan-out').replaceChildren(el('p', { class: 'problems', role: 'alert' }, 'Type a short phrase one of your videos really says.')); return; }
    const btn = $('plan'); btn.disabled = true;
    try {
      const body = reqBody();
      const c = await api('/api/check', body);
      refreshNotes(c.refreshed);
      if (!c.ok) { fresh(true); $('plan-out').replaceChildren(el('div', { class: 'panel' }, el('p', { role: 'alert' }, 'Not ready yet:'), el('ul', { class: 'problems' }, c.problems.map(x => el('li', {}, x))))); return; }
      fresh(true); $('job-out').replaceChildren(); lastWait = c.listen_words || '';
      $('plan-out').replaceChildren(summary(c), el('p', { class: 'note' }, 'Now the plan listens to your files and says what it would build. It writes no film. It keeps the words it hears, so Build does not listen again.'));
      await api('/api/plan', body); poll = setInterval(watch, 1200); watch();
    } catch (e) { $('plan-out').replaceChildren(el('p', { class: 'problems', role: 'alert' }, e.message)); }
    finally { if (!poll) btn.disabled = false; }
  }
  function drawSound(j) {
    const box = $('sound-out');
    if (!j || j.state === 'none') { box.replaceChildren(); return; }
    const parts = [];
    if (j.state === 'running') parts.push(el('p', { class: 'note' }, `Checking the sound of your files\u2026 ${j.checked || 0} of ${j.of || ''}`));
    if (j.warnings && j.warnings.length) parts.push(el('div', { class: 'warn', role: 'group', 'aria-label': 'Warnings about the sound of your files' }, el('strong', {}, 'Check this before you rely on the film:'), el('ul', {}, j.warnings.map(w => el('li', {}, w)))));
    else if (j.state === 'done') parts.push(el('p', { class: 'note' }, 'The sound of your files has no gaps that matter.'));
    box.replaceChildren(...parts);
  }
  let soundFor = '', soundPoll = null;
  async function checkSound(body) {
    const key = JSON.stringify(body);
    if (soundFor === key) return;
    soundFor = key;
    try {
      let j = await api('/api/sound', body); drawSound(j);
      if (j.state === 'running') {
        soundPoll = setInterval(async () => {
          try { j = await api('/api/sound'); drawSound(j); if (j.state !== 'running') { clearInterval(soundPoll); soundPoll = null; if (j.warnings.length) say(j.warnings.join(' ')); } } catch (e) { clearInterval(soundPoll); soundPoll = null; }
        }, 1500);
      } else if (j.warnings && j.warnings.length) say(j.warnings.join(' '));
    } catch (e) { $('sound-out').replaceChildren(el('p', { class: 'note' }, e.message)); }
  }
  let resultsFor = '';
  async function drawResults(j) {
    const box = $('results');
    if (!j || j.state !== 'built') { if (j && j.state === 'running') { resultsFor = ''; box.replaceChildren(); } return; }
    if (resultsFor === j.id) return;
    resultsFor = j.id;
    const qs = (await api('/api/questions')).questions;
    const note = el('p', { class: 'note', id: 'answers-note' });
    const areas = qs.map((q, i) => el('div', { class: 'question' }, el('label', { for: `q${i + 1}` }, `${i + 1}. ${q}`), el('textarea', { id: `q${i + 1}`, rows: '2' })));
    box.replaceChildren(el('div', { class: 'results' }, el('h2', { id: 'h-results' }, 'Your film'),
      el('video', { controls: true, preload: 'metadata', src: `${j.film_url}?t=${encodeURIComponent(T)}#t=0.1`, 'aria-label': 'The film that was just built' }),
      el('p', { class: 'note' }, 'It plays from the file on this computer. Nothing is uploaded.'),
      el('div', { class: 'row' }, el('button', { type: 'button', class: 'button secondary', 'aria-label': 'Open the folder that holds the film', onclick: async ev => {
        const btn = ev.currentTarget; btn.disabled = true;
        try { const r = await api('/api/open-folder', {}); note.textContent = `Opened ${r.folder}`; } catch (e) { note.textContent = e.message; } finally { btn.disabled = false; }
      } }, 'Open folder'), window.ryagramShare ? window.ryagramShare.button({ name: j.film, source: { url: j.film_url + '?t=' + encodeURIComponent(T), headers: {} }, openFolder: () => api('/api/open-folder', {}) }) : null),
      el('h3', {}, 'A few questions about your first run'),
      el('p', { class: 'note' }, 'A few words each is fine. Your answers are saved in a text file next to the film, on this computer. Nothing is sent.'),
      el('form', { id: 'answers-form', onsubmit: async ev => {
        ev.preventDefault();
        const btn = $('save-answers'); btn.disabled = true;
        try { const r = await api('/api/answers', { answers: areas.map(a => a.querySelector('textarea').value) }); note.textContent = `Saved in ${r.path}`; say(`Your answers are saved in ${r.path}`); } catch (e) { note.textContent = e.message; } finally { btn.disabled = false; }
      } }, areas, el('button', { id: 'save-answers', type: 'submit', class: 'button primary' }, 'Save my answers')), note));
  }
  function drawJob(j) {
    if (j.state === 'gaps' && j.skip_phrase && !autoTried) {              // never a dead end: plan again without the words nobody says
      autoTried = true; eff = j.skip_phrase; skippedNow = j.plan.gaps.slice();
      if (poll) { clearInterval(poll); poll = null; }
      say(`Nobody says ${skippedNow.join(', ')} in your videos, so I am planning the film without ${skippedNow.length === 1 ? 'it' : 'them'}.`);
      runPlan(true);
      return;
    }
    const running = j.state === 'running';
    const what = j.kind === 'plan' ? 'Listening to your files' : 'Building';
    const parts = [];
    const clock = n => `${Math.floor(n / 60)}:${String(n % 60).padStart(2, '0')}`;
    if (running && j.kind === 'plan' && j.progress && j.progress.of) {
      const g = j.progress;
      parts.push(el('p', {}, el('span', { class: 'spinner', 'aria-hidden': 'true' }), ` Listening to file ${Math.min(g.done + 1, g.of)} of ${g.of}${g.current ? ': ' + g.current : ''}\u2026 ${clock(j.seconds || 0)} so far` + (g.expect_s ? `, expected about ${Math.max(1, Math.round(g.expect_s / 60))} minute${Math.round(g.expect_s / 60) <= 1 ? '' : 's'} in all` : '') + '.'),
        el('progress', { max: '100', value: String(Math.round(100 * Math.min(g.done, g.of) / g.of)), 'aria-label': 'Files heard so far' }));
    }
    else if (running) parts.push(el('p', {}, el('span', { class: 'spinner', 'aria-hidden': 'true' }), ` ${what}\u2026 ${j.seconds || 0} s`));
    else if (j.words) parts.push(el('p', { class: ['built', 'planned'].includes(j.state) ? 'ok' : 'problems', role: ['built', 'planned'].includes(j.state) ? null : 'alert' }, j.words));
    if (j.state === 'planned' || j.state === 'gaps') {
      const a = j.plan;
      if (j.state === 'planned' && j.meaning_risk && j.meaning_risk.length) parts.unshift(el('p', { class: 'problems', role: 'alert', id: 'meaning-risk' }, `This changes what is said: ${j.meaning_risk.map(w => '\u201c' + w + '\u201d').join(', ')} ${j.meaning_risk.length === 1 ? 'is' : 'are'} missing from your videos, so the film will not say what you typed. Check your words above before you make the film.`));
      if (a.clips.length) parts.push(el('p', {}, `It would cut ${a.clips.length} clip${a.clips.length === 1 ? '' : 's'}, about ${a.seconds_estimate} s:`),
        el('ol', {}, a.clips.map(c => el('li', {}, `\u201c${c.words}\u201d from ${c.file_name}, ${(c.start_ms / 1000).toFixed(2)} to ${(c.end_ms / 1000).toFixed(2)} s`))));
      if (a.cut_off) parts.push(el('p', { class: 'warn', role: 'status', id: 'cut-off-note' }, `The words are said ${a.found} times. This film holds the first ${a.clips.length}; ${a.cut_off} more are not in it.`));
      if (a.gaps.length) parts.push(el('p', { class: 'problems', role: 'alert' }, `Nobody says these words in the videos you chose: ${a.gaps.join(', ')}. Try different words above, or add more videos.`));
      const miss = skippedNow.length ? skippedNow : (Array.isArray(a.skipped) ? a.skipped.map(x => typeof x === 'string' ? x : (x && x.word) || '').filter(Boolean) : []);
      if (j.state === 'planned' && miss.length) parts.push(el('p', { class: 'warn', role: 'status', id: 'skipped-note' }, `Left out, because nobody says ${miss.length === 1 ? 'it' : 'them'} in your videos: ${miss.join(', ')}. The film will be made without ${miss.length === 1 ? 'it' : 'them'}.`));
    }
    if (j.state === 'built' && j.meaning_risk && j.meaning_risk.length) parts.unshift(el('p', { class: 'problems', role: 'alert', id: 'meaning-risk-built' }, `This film does not say what you typed: ${j.meaning_risk.map(w => '\u201c' + w + '\u201d').join(', ')} had to be left out, which changes the meaning.`));
    if (j.state === 'built' && j.receipt && j.receipt.cut_off) parts.push(el('p', { class: 'warn', id: 'cut-off-built' }, `The words are said ${j.receipt.found} times. This film holds the first ${j.receipt.clips.length}; ${j.receipt.cut_off} more are not in it.`));
    if (j.state === 'built' && j.skipped && j.skipped.length) parts.push(el('p', { class: 'warn', id: 'skipped-built' }, `Left out, because nobody says ${j.skipped.length === 1 ? 'it' : 'them'} in your videos: ${j.skipped.join(', ')}. A note listing ${j.skipped.length === 1 ? 'it' : 'them'} is saved next to the film.`));
    if (j.state === 'built' && j.receipt && j.receipt.seconds < 5 && current && current.op !== 'every') parts.push(el('p', { class: 'note', id: 'short-film' }, `The film looks for the words \u201c${builtWords || current.find}\u201d and uses them once, so it is short (${j.receipt.seconds.toFixed(1)} s). For a longer film, type a longer sentence in the box above (or put it in the recipe).`));
    if (j.state === 'built') parts.push(el('p', {}, `Your film: ${j.path}`), j.receipt ? el('p', { class: 'note' }, `${j.receipt.clips.length} clip(s), ${j.receipt.seconds.toFixed(1)} s. Nothing went online (${j.receipt.network_attempts} connections). A list of where each word came from is saved beside the film.`) : null);
    if (j.next && !running) parts.push(el('p', {}, el('strong', {}, 'Next: '), j.next));
    if (j.state === 'stopped') parts.push(el('p', { class: 'note' }, 'Something stopped it. Press Plan again. If it stops again, copy the text above and send it to __SUPPORT__.'));
    if (j.lines && j.lines.length && (running || j.state === 'stopped')) parts.push(el('div', { class: 'log', role: 'log', 'aria-label': 'What it printed' }, j.lines.join('\n')));
    $('job-out').replaceChildren(...parts);
    planned = j.state === 'planned' || (j.state === 'built' && planned);
    $('cancel').hidden = !running; $('plan').disabled = running; $('build').disabled = running || !planned;
    why(running ? 'A job is running, so Plan and Build are off until it ends. You can cancel it.' : planned ? 'The plan is ready. Press Build.' : 'Build turns on after a Plan says the files are ready.');
    if (j.state === 'planned') checkSound(reqBody());
    drawResults(j);
    if (v2 && j.state === 'planned') v2.refresh();
    if (j.state !== lastState) {                                  // announce a change once, not every poll
      lastState = j.state;
      if (running) say(j.kind === 'plan' ? ('Listening to your files. ' + lastWait).trim() : 'Building the film.');
      else if (j.state === 'planned') say(`Plan ready: ${j.plan.clips.length} clip${j.plan.clips.length === 1 ? '' : 's'}, about ${j.plan.seconds_estimate} seconds. Build is now on.`);
      else if (j.state === 'gaps') say(`Nobody says these words in your videos: ${j.plan.gaps.join(', ')}. Try different words, or add more videos.`);
      else if (j.state === 'built') say(`The film is built: ${j.path}`);
      else if (j.words) say(j.words + (j.next ? ' ' + j.next : ''));
    }
    if (!running && poll) { clearInterval(poll); poll = null; }
  }
  async function watch() { try { drawJob(await api('/api/job')); } catch (e) { $('job-out').textContent = e.message; } }
  $('build').addEventListener('click', async () => {
    if (!planned || !current) return;
    try { const rb = reqBody(); builtWords = rb.phrase || current.find; const bo = await api('/api/build', rb); refreshNotes(bo.refreshed); poll = setInterval(watch, 1200); watch(); }
    catch (e) { $('job-out').replaceChildren(el('p', { class: 'problems', role: 'alert' }, e.message)); }
  });
  $('cancel').addEventListener('click', async () => { try { drawJob(await api('/api/cancel', {})); } catch (e) { $('job-out').textContent = e.message; } });
  function makeV2() {
    const fmtKb = b => b < 1e6 ? `${Math.max(1, Math.round(b / 1000))} KB` : `${(b / 1e6).toFixed(1)} MB`;
    const clock = n => `${Math.floor(n / 60)}:${String(Math.floor(n % 60)).padStart(2, '0')}`;
    let st = { images: [], rules: [], occurrences: [], warnings: [] };
    const put = r => { st = r; draw(); const bad = (r.refused || []).map(x => x.problem).join(' '); $('v2-refused').textContent = bad; };
    const rules = () => st.rules.map(({ phrase, image_id, seconds, mode, fade_s }) => ({ phrase, image_id, seconds, mode, fade_s }));
    async function saveRules(list) { try { $('v2-ruleerr').textContent = ''; put(await api('/api/overlays', { rules: list })); } catch (e) { $('v2-ruleerr').textContent = e.message; } }
    function draw() {
      $('v2-images').replaceChildren(...st.images.map(i => el('li', {}, `${i.name} (${i.width} x ${i.height} px, ${fmtKb(i.bytes)}) `,
        el('label', { class: 'v2-right' }, el('input', { type: 'checkbox', checked: i.rights, onchange: async ev => { try { put(await api('/api/image/rights', { id: i.id, ok: ev.currentTarget.checked })); } catch (e) { $('v2-refused').textContent = e.message; } } }), ' I have the right to use this picture'),
        el('button', { type: 'button', class: 'button secondary', 'aria-label': `Remove ${i.name}`, onclick: async () => { put(await api('/api/image/remove', { id: i.id })); } }, 'Remove'))));
      const sel = $('v2-image'), keep = sel.value;
      sel.replaceChildren(...st.images.map(i => el('option', { value: i.id }, i.name)));
      if (keep) sel.value = keep;
      const modeWords = { full: 'full frame', centre: 'in the centre', corner: 'in the corner', lower_third: 'in the lower third' };
      $('v2-rules').replaceChildren(...st.rules.map((r, k) => {
        const im = st.images.find(i => i.id === r.image_id), o = (st.occurrences[k] || {}).at_s || [];
        return el('li', {}, `Every time “${r.phrase}” is said, show ${im ? im.name : 'a picture'} for ${r.seconds} s, ${modeWords[r.mode]}, fading over ${r.fade_s} s. `,
          o.length ? `Found ${o.length} time${o.length === 1 ? '' : 's'} (about ${o.map(clock).join(', ')}; approximate). ` : '',
          el('button', { type: 'button', class: 'button secondary', 'aria-label': `Remove the rule for ${r.phrase}`, onclick: () => saveRules(rules().filter((_, j) => j !== k)) }, 'Remove'));
      }));
      $('v2-occ').replaceChildren(...st.warnings.map(w => el('p', { class: 'warn' }, w)));
    }
    $('v2-add').addEventListener('click', async ev => { const b = ev.currentTarget; b.disabled = true; try { put(await api('/api/image/pick', {})); } catch (e) { $('v2-refused').textContent = e.message; } finally { b.disabled = false; } });
    $('v2-rule').addEventListener('click', () => saveRules(rules().concat([{ phrase: $('v2-phrase').value, image_id: $('v2-image').value, seconds: Number($('v2-seconds').value), mode: $('v2-mode').value, fade_s: Number($('v2-fade').value) }])));
    const box = $('v2');
    box.addEventListener('dragover', ev => ev.preventDefault());
    box.addEventListener('drop', async ev => {
      ev.preventDefault(); ev.stopPropagation();
      for (const f of [...(ev.dataTransfer && ev.dataTransfer.files ? ev.dataTransfer.files : [])]) { try { put(await api('/api/image/locate', { name: f.name, size: f.size, mtime_ms: f.lastModified })); } catch (e) { $('v2-refused').textContent = e.message; } }
    });
    api('/api/overlays').then(put).catch(() => {});
    return { refresh: () => api('/api/overlays').then(put).catch(() => {}) };
  }
  const v2 = $('v2') ? makeV2() : null;
  async function loadRecipes(choose) {
    recipes = (await api('/api/recipes')).recipes.sort((a, b) => Number(b.ok) - Number(a.ok));      // the ones that work first, so the first choice is a usable one
    $('recipe').replaceChildren(...recipes.map(r => el('option', { value: r.file }, r.ok ? r.name : `${r.file} (refused)`)));
    if (choose && recipes.some(r => r.file === choose)) $('recipe').value = choose;
    if (!recipes.length) $('recipe-note').textContent = 'No recipe files (.json) were found in the recipes folder.';
  }
  $('recipe-import').addEventListener('click', async () => {
    const btn = $('recipe-import'); btn.disabled = true;
    try {
      const r = await api('/api/recipes/import', {});
      if (r.file) { await loadRecipes(r.file); drawRecipe(); $('recipe-note').textContent = r.message; ev('recipe_imported', {}); }
    } catch (e) { $('recipe-note').textContent = e.message; } finally { btn.disabled = false; }
  });
  (async () => {
    try {
      await loadModels();
      await loadRecipes();
      drawRecipe(); const j = await api('/api/job'); if (j.state === 'running') { poll = setInterval(watch, 1200); drawJob(j); }
    } catch (e) { $('recipe-note').textContent = e.message; }
  })();
})();
"""

CSP = "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; media-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
CSP_SONG_MODE = CSP.replace("media-src 'self'", "media-src 'self' blob:")      # the song board plays the sound of a line and its film from a blob: address: only a page with the song switch on allows it


# FACES 12-08: a browser that opens a refused or unknown address gets one small page in the app's look (same tokens as /maker.css); a fetch or an /api/ call keeps the JSON answer.
# Self-contained on purpose (the refused host or token may not be allowed to load /maker.css): its own content policy allows only its inline style. No path, no token, no engine text on it.
ERROR_PAGE_403 = "This page is not available."
ERROR_PAGE_404 = "That address is not found."
ERROR_PAGE_SAYS = ("No film has been built yet.", "This film is not on this computer. A film plays only on the computer that made it.")   # two fixed, plain sentences the app already says
ERROR_PAGE_CSP = "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
ERROR_PAGE_CSS = ("html{background:#14141a;color-scheme:dark}body{margin:0;min-height:100vh;display:grid;place-items:center;padding:24px;color:#f4f3ef;font:400 1rem/1.6 ui-sans-serif,system-ui,-apple-system,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif;"
                  "background:radial-gradient(1200px 600px at 20% -10%,rgba(255,138,61,.08),transparent 60%),#14141a}"
                  "main{max-width:32rem;padding:32px;border-radius:20px;border:1px solid rgba(255,255,255,.09);background:linear-gradient(180deg,rgba(255,255,255,.06),rgba(255,255,255,.02));box-shadow:0 8px 24px rgba(0,0,0,.35)}"
                  "p.name{margin:0 0 12px;font:600 1.6rem/1 Iowan Old Style,Palatino Linotype,Palatino,Georgia,serif;letter-spacing:-.01em}"
                  "h1{margin:0;font:800 clamp(1.5rem,4vw,2rem)/1.2 ui-sans-serif,system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;letter-spacing:-.03em;text-wrap:balance}")


def error_page_html(say: str) -> str:
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">'
            f'<title>Ryagram</title><style>{ERROR_PAGE_CSS}</style></head><body><main><p class="name">Ryagram</p><h1>{say}</h1></main></body></html>')


class Handler(BaseHTTPRequestHandler):
    server_version = "DesktopMaker"

    def log_message(self, *a):
        pass

    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").lower()
        return host in (f"127.0.0.1:{STATE['port']}", f"localhost:{STATE['port']}")

    _head = False                       # v17: a HEAD request to the film door: the same answer, no body

    def _send(self, code: int, body: bytes, ctype: str, csp: str | None = None, extra=()):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", csp or CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        if not self._head:
            self.wfile.write(body)

    def _send_file(self, code: int, f, ctype: str, csp: str | None = None):
        """One file in chunks with its Content-Length (the song film): the file is never read whole into memory."""
        with open(f, "rb") as fh:
            size = os.fstat(fh.fileno()).st_size
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(size))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", csp or CSP)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            if not self._head:
                (_song_mod() or _amv_mod()).copy_chunks(fh, self.wfile.write, size)

    def _wants_html(self) -> bool:
        """A browser navigation (the Accept header names text/html) to a page address, never an /api/ call and never a fetch (a fetch sends no text/html)."""
        return "text/html" in (self.headers.get("Accept") or "").lower() and not urlparse(self.path).path.startswith("/api/")

    def _json(self, code: int, obj):
        if code in (403, 404) and self._wants_html():
            err = obj.get("error") if isinstance(obj, dict) else None
            say = err if err in ERROR_PAGE_SAYS else (ERROR_PAGE_403 if code == 403 else ERROR_PAGE_404)
            self._send(code, error_page_html(say).encode("utf-8"), "text/html; charset=utf-8", csp=ERROR_PAGE_CSP)
            return
        self._send(code, json.dumps(obj).encode("utf-8"), "application/json; charset=utf-8")

    def _auth(self, *, query_ok=False) -> bool:
        if not self._host_ok():
            self._json(403, {"error": "This server answers only on 127.0.0.1."})
            return False
        tok = self.headers.get("X-Maker-Token") or ""
        if query_ok and not tok:
            tok = (parse_qs(urlparse(self.path).query).get("t") or [""])[0]
        if not secrets.compare_digest(tok, STATE["token"]):
            self._json(403, {"error": "Open the address the server printed when it started (it has the token in it)."})
            return False
        return True

    def do_GET(self):  # noqa: N802
        u = urlparse(self.path)
        path = u.path
        if path.startswith(("/api/edit", "/edit")) or path == "/api/image/file":
            me = _edit_mod()
            if me is None:
                self._json(404, {"error": "Not found."})
                return
            if me.get(path, u.query, self._send, self._json, self._auth, self._host_ok, self._send_ranged):
                return
        if path.startswith(("/api/live", "/live")):
            ml = _live_mod()
            if ml is None:
                self._json(404, {"error": "Not found."})
                return
            if ml.get(path, u.query, self._send, self._json, self._auth, self._host_ok):
                return
        if path.startswith(("/api/voicematch", "/voicematch")):
            mv = _vm_mod()
            if mv is None:
                self._json(404, {"error": "Not found."})
                return
            if mv.get(path, u.query, self._send, self._json, self._auth, self._host_ok):
                return
        if path.startswith(("/api/karaoke", "/karaoke")):
            mk = _kar_mod()
            if mk is None:
                self._json(404, {"error": "Not found."})
                return
            if mk.get(path, u.query, self._send, self._json, self._auth, self._host_ok):
                return
        if path.startswith(("/api/amv", "/amv")):
            ma = _amv_mod()
            if ma is None:
                self._json(404, {"error": "Not found."})
                return
            if path == "/amv":                                   # the address lands in the AMV mode of this page (the token, if it came in the address, goes along; a wrong one is refused, with no Location)
                if self._auth(query_ok=True):
                    t = (parse_qs(u.query).get("t") or [""])[0]
                    self._send(302, b"", "text/plain; charset=utf-8", extra=[("Location", "/" + ("?t=" + quote(t, safe="") if t else "") + AMV_MODE_HASH)])
                return
            if ma.get(path, u.query, self._send, self._json, self._auth, self._host_ok, self._send_file):
                return
        if path.startswith(("/api/song", "/song")):
            ms = _song_mod()
            if ms is None:
                self._json(404, {"error": "Not found."})
                return
            if path == "/song":                                  # FACES 12-07: the old song page is retired: the address lands in the song mode of this page (the token, if it came in the address, goes along; a wrong one is refused, with no Location)
                if self._auth(query_ok=True):
                    t = (parse_qs(u.query).get("t") or [""])[0]
                    self._send(302, b"", "text/plain; charset=utf-8", extra=[("Location", "/" + ("?t=" + quote(t, safe="") if t else "") + SONG_MODE_HASH)])
                return
            if ms.get(path, u.query, self._send, self._json, self._auth, self._host_ok, self._send_file):
                return
        if path == "/":
            if self._film_landing(u):
                return
            if self._auth(query_ok=True):
                act("page_opened")
                self._send(200, page_html().encode("utf-8"), "text/html; charset=utf-8", CSP_SONG_MODE if (STATE.get("song_on") or STATE.get("amv_on")) else None)
        elif path == "/api/log":
            if self._auth():
                a = STATE["activity"]
                self._json(200, {"on": a.enabled, "path": str(a.path)})
        elif path in SHARE_ASSETS:                                     # FACES 12-09: the Share box's own three files, by fixed name
            if self._host_ok():
                try:
                    body = (SHARE_DIR / SHARE_ASSETS[path][0]).read_bytes()
                except OSError:                                        # the folder is not there (a copy without it): the house 404, not a crash
                    self._json(404, {"error": "Not found."})
                else:
                    self._send(200, body, SHARE_ASSETS[path][1])
            else:
                self._json(403, {"error": "no"})
        elif path == "/api/share-film":
            if self._auth():
                self._json(200, share_film())
        elif path == "/maker.js":
            self._send(200, maker_js().encode("utf-8"), "text/javascript; charset=utf-8") if self._host_ok() else self._json(403, {"error": "no"})
        elif path == "/auto-build.js":
            self._send(200, BATCH.js().encode("utf-8"), "text/javascript; charset=utf-8") if self._host_ok() else self._json(403, {"error": "no"})
        elif path == "/api/batch":
            if self._auth():
                self._json(200, BATCH.view())
        elif path == "/own-transcript.js":
            self._send(200, OWNT.js().encode("utf-8"), "text/javascript; charset=utf-8") if self._host_ok() else self._json(403, {"error": "no"})
        elif path == "/api/own-transcripts":
            if self._auth():
                self._json(200, OWNT.state(STATE.get("engine"), STATE.get("work")))
        elif path == "/maker.css":
            self._send(200, CSS.encode("utf-8"), "text/css; charset=utf-8") if self._host_ok() else self._json(403, {"error": "no"})
        elif path == "/app-shell.css":
            self._send(200, _shell().css_text().encode("utf-8"), "text/css; charset=utf-8") if self._host_ok() else self._json(403, {"error": "no"})
        elif path in ("/favicon.ico", "/ryagram-mark.png"):            # walk 5 A1: the Ryagram mark (tools/ryagram_icon.py), the tab icon and the logo beside the name
            if self._host_ok():
                self._send(200, _icon_png(), "image/png")
            else:
                self._json(403, {"error": "no"})
        elif path == "/api/signin":
            if self._auth():
                self._json(200, signin_status())
        elif path == "/api/node":
            if self._auth():
                self._json(200, node_status())
        elif path == "/api/links":
            if self._auth():
                self._json(200, links_status())
        elif path == "/api/ai-requests":
            if self._auth():
                self._json(200, ai_requests_status())
        elif path == "/api/request-song":
            if self._auth():
                try:
                    self._json(200, request_song_status((parse_qs(urlparse(self.path).query).get("project") or [""])[0]))
                except Problem as e:
                    self._json(400, {"error": str(e)})
        elif path == "/api/request-run":
            if self._auth():
                try:
                    self._json(200, request_run_status((parse_qs(urlparse(self.path).query).get("project") or [""])[0]))
                except Problem as e:
                    self._json(400, {"error": str(e)})
        elif path == "/api/calibrate":
            if self._auth():
                try:
                    self._json(200, calibrate_view((parse_qs(urlparse(self.path).query).get("project") or [""])[0]))
                except Problem as e:
                    self._json(400, {"error": str(e)})
        elif path == "/api/gamenight":
            if self._auth():
                self._json(200, gamenight_view())
        elif path == "/api/gamenight-feedback":
            if self._auth():
                try:
                    self._json(200, gamenight_feedback_view())
                except Problem as e:
                    self._json(400, {"error": str(e)})
        elif path == "/api/feedback":
            if self._auth():
                try:
                    self._json(200, feedback_view())
                except Problem as e:
                    self._json(400, {"error": str(e)})
        elif path == "/api/calibrate-clip":
            if self._auth(query_ok=True):
                q = parse_qs(urlparse(self.path).query)
                try:
                    f = calibrate_clip((q.get("project") or [""])[0], (q.get("item") or [""])[0])
                except Problem as e:
                    self._json(404, {"error": str(e)})
                else:
                    self._send_ranged(f)
        elif path == "/api/calibrate-thumb":
            if self._auth(query_ok=True):
                q = parse_qs(urlparse(self.path).query)
                try:
                    f = calibrate_thumb((q.get("project") or [""])[0], (q.get("item") or [""])[0])
                    data = f.read_bytes()
                except (Problem, OSError) as e:
                    self._json(404, {"error": str(e) if isinstance(e, Problem) else "Not found."})
                else:
                    self.send_response(200)
                    self.send_header("Content-Type", "image/jpeg")
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(data)
        elif path == "/api/play-check":
            if self._auth():
                q = parse_qs(u.query)
                try:
                    if set(q) - {"project"}:
                        raise Problem("Bad request.")
                    self._json(200, play_check((q.get("project") or [""])[0]))
                except Problem as e:
                    self._json(400 if str(e) == "Bad request." else 404, {"error": str(e)})
        elif path == "/api/film-play":
            self._film_play()
        elif path == "/api/downloads":
            if self._auth():
                self._json(200, downloads_get())
        elif path == "/api/overlays":
            if not STATE.get("v2"):
                self._json(404, {"error": "Not found."})
            elif self._auth():
                self._json(200, overlays_view())
        elif path == "/api/model-download":
            if self._auth():
                self._json(200, model_dl_status())
        elif path == "/api/models":
            if self._auth():
                ch = model_choices()
                self._json(200, {"choices": ch, "default": default_model(ch), "hint": model_hint()})
        elif path == "/api/recipes":
            if self._auth():
                self._json(200, {"recipes": list_recipes(STATE["recipes"])})
        elif path == "/api/job":
            if self._auth():
                self._json(200, {"state": "none"} if BATCH.is_batch_job(STATE.get("job")) else job_status())      # a film from the Auto-build list is shown on its own card, not as the page's Plan
        elif path == "/api/sound":
            if self._auth():
                self._json(200, STATE.get("sound") or {"state": "none"})
        elif path == "/api/questions":
            if self._auth():
                self._json(200, {"questions": STATE["questions"]})
        elif path == "/film":
            self._film()
        else:
            self._json(404, {"error": "Not found."})

    def _film_play(self):
        """Play it here (v17). Query token, as the clip door has it (a video element cannot send a header). The address holds the request's id and the token, nothing else: no path, no file name. Every request finds
        the film again and checks it is inside the films folder, so a film that was deleted or moved is not served from any memory."""
        if not self._auth(query_ok=True):
            return
        q = parse_qs(urlparse(self.path).query)
        try:
            if set(q) - {"project", "t"} or len(q.get("project") or []) != 1:
                raise Problem("Bad request.")
            f = play_film_file(q["project"][0])
            f.stat()
        except Problem as e:
            self._json(400 if str(e) == "Bad request." else 404, {"error": str(e)})
        except OSError:
            self._json(404, {"error": PLAY_NOT_HERE})
        else:
            self._send_ranged(f)

    def do_HEAD(self):  # noqa: N802
        if urlparse(self.path).path == "/api/film-play":
            self._head = True
            self._film_play()
        else:
            self.send_error(501, "Unsupported method ('HEAD')")        # as before v17: nothing else answers HEAD

    def _film_landing(self, u) -> bool:
        """A link from the Ryagram site or an AI chat, /?film=<id>, has no token (the site cannot know it). Only that exact shape, only on 127.0.0.1's own address, and only for a well-formed id, gets an answer:
        a film this app can play gets a page that moves on to the app's own page with the token (a response another website cannot read: no CORS headers, same-origin only); anything else gets one sentence and no token.
        Both answers look alike from outside (200, a small page). It starts nothing and sends nothing."""
        q = parse_qs(u.query)
        if set(q) != {"film"} or len(q["film"]) != 1 or self.headers.get("X-Maker-Token") or not self._host_ok() or not PLAY_ID.match(q["film"][0]):
            return False
        try:
            play_film_file(q["film"][0])
            here = True
        except Problem:
            here = False
        head = '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Ryagram</title>'
        if here:
            go = "/?t=" + STATE["token"] + "&film=" + q["film"][0]
            html = head + '<meta http-equiv="refresh" content="0;url=' + go + '"></head><body><p>' + PLAY_OPENING_WORDS + '</p><p><a href="' + go + '">Open your film</a></p></body></html>'
        else:
            html = head + "</head><body><p>" + PLAY_NOT_HERE + "</p></body></html>"
        self._send(200, html.encode("utf-8"), "text/html; charset=utf-8", extra=(("Cross-Origin-Resource-Policy", "same-origin"), ("Cross-Origin-Opener-Policy", "same-origin")))
        return True

    def _film(self):
        """Play the last built film in the page: only that one file, with Range so the player can seek. The token is in the address because a video element cannot send a header."""
        if not self._auth(query_ok=True):
            return
        f = last_film()
        if not f:
            self._json(404, {"error": "No film has been built yet."})
            return
        self._send_ranged(f)

    def _send_ranged(self, f):
        """One file, with Range so a player can seek (the film, or the edit page's preview)."""
        size = f.stat().st_size
        start, end, code = 0, size - 1, 200
        m = re.match(r"bytes=([0-9]*)-([0-9]*)$", (self.headers.get("Range") or "").strip())
        if m and (m.group(1) or m.group(2)):
            if m.group(1):
                start = int(m.group(1))
                end = int(m.group(2)) if m.group(2) else size - 1
            else:
                start = max(0, size - int(m.group(2)))
            end = min(end, size - 1)
            if start > end:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            code = 206
        self.send_response(code)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if code == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.end_headers()
        if self._head:
            return
        with open(f, "rb") as fh:
            fh.seek(start)
            left = end - start + 1
            while left > 0:
                chunk = fh.read(min(65536, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)

    def do_POST(self):  # noqa: N802
        if not self._auth():
            return
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if urlparse(self.path).path == "/api/karaoke/sing/take":          # Karaoke: this computer's microphone recording, a raw body (not JSON); token checked above
                mk = _kar_mod()
                if mk is None:
                    self.close_connection = True
                    self._json(404, {"error": "Not found."})
                else:
                    mk.post_take(n, self.headers.get("Content-Type", ""), self.rfile, self._json, lambda: setattr(self, "close_connection", True))
                return
            if n > (600_000 if urlparse(self.path).path.startswith(("/api/song", "/api/edit")) else 200_000):
                raise Problem("That request is too large.")
            body = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(body, dict):
                raise Problem("Bad request.")
            path = urlparse(self.path).path
            if BATCH.post(path, body, self._json):      # BUILDER 12-18: Auto-build
                return
            if OWNT.post(path, body, self._json, STATE.get("engine"), STATE.get("work"), lambda: pick_files(False), DEFAULT_MODEL, act):      # BUILDER 12-15
                return
            if path.startswith("/api/edit") or (path in ("/api/image/pick", "/api/image/folder") and STATE.get("edit_on")):
                me = _edit_mod()
                if me is None:
                    self._json(404, {"error": "Not found."})
                    return
                if me.post(path, body, self._json):
                    return
            if path.startswith("/api/live"):
                ml = _live_mod()
                if ml is None:
                    self._json(404, {"error": "Not found."})
                    return
                if ml.post(path, body, self._json):
                    return
            if path.startswith("/api/voicematch"):
                mv = _vm_mod()
                if mv is None:
                    self._json(404, {"error": "Not found."})
                    return
                if mv.post(path, body, self._json):
                    return
            if path.startswith("/api/karaoke"):
                mk = _kar_mod()
                if mk is None:
                    self._json(404, {"error": "Not found."})
                    return
                if mk.post(path, body, self._json):
                    return
            if path.startswith("/api/amv"):
                ma = _amv_mod()
                if ma is None:
                    self._json(404, {"error": "Not found."})
                    return
                if ma.post(path, body, self._json):
                    return
            if path.startswith("/api/song"):
                ms = _song_mod()
                if ms is None:
                    self._json(404, {"error": "Not found."})
                    return
                if ms.post(path, body, self._json):
                    return
            if path == "/api/check":
                pc = precheck(body)
                pc.pop("args", None)
                act("check", ok=bool(pc["ok"]), problems=problem_kinds(pc["problems"]), files=int(pc["bind_count"]))
                self._json(200, pc)
            elif path == "/api/plan":
                self._json(200, start_job("plan", body))
            elif path == "/api/build":
                self._json(200, start_job("build", body))
            elif path == "/api/cancel":
                act("cancel_pressed")
                self._json(200, cancel_job())
            elif path == "/api/sound":
                self._json(200, start_soundcheck(body))
            elif path == "/api/open-folder":
                f = last_film()
                if not f:
                    raise Problem("Build a film first.")
                open_in_folder(f)
                act("folder_opened")
                self._json(200, {"folder": str(f.parent)})
            elif path == "/api/answers":
                saved = save_answers(body.get("answers"))
                given = [str(i) for i, x in enumerate(body.get("answers") or [], 1) if i <= 30 and str(x).strip()]
                act("answers_saved", answered=" ".join(given), count=len(given))
                self._json(200, {"path": saved})
            elif path.startswith("/api/image/") or path == "/api/overlays":
                if not STATE.get("v2"):
                    self._json(404, {"error": "Not found."})
                else:
                    self._json(200, v2_post(path, body))
            elif path.startswith("/api/downloads/"):
                self._json(200, downloads_post(path.rsplit("/", 1)[1], body))
            elif path == "/api/recipes/import":
                self._json(200, import_recipe())
            elif path == "/api/pick-folder":
                self._json(200, pick_folder_answer())
            elif path == "/api/pick":
                got = pick_files(bool(body.get("multiple")))
                remember_dirs(got)
                act("files_picked", multiple=bool(body.get("multiple")), count=len(got))
                self._json(200, {"files": got})
            elif path == "/api/locate":
                found = locate(body.get("name"), body.get("size"), body.get("mtime_ms"))
                act("file_dropped", result="many" if len(found["matches"]) > 1 else "found" if found["matches"] else "none", timed_out=bool(found["timed_out"]))
                self._json(200, found)
            elif path == "/api/paste":
                binds, bad = parse_pasted(body.get("text"))
                act("paste_used", lines=sum(len(v) for v in binds.values()), not_used=len(bad))
                self._json(200, {"binds": binds, "bad": bad})
            elif path == "/api/model-download":
                self._json(200, model_dl_start(str(body.get("model") or "")))
            elif path == "/api/model-cancel":
                self._json(200, model_dl_cancel())
            elif path == "/api/node-switch":
                self._json(200, node_switch(body.get("on") is True))
            elif path == "/api/links-upload":
                self._json(200, links_upload(body))
            elif path in ("/api/signin-start", "/api/signin-poll", "/api/signin-cancel", "/api/signin-check", "/api/signin-remove"):
                self._json(200, signin_do(path[len("/api/signin-"):]))
            elif path == "/api/log":
                STATE["activity"].set_enabled(bool(body.get("on")))
                self._json(200, {"on": STATE["activity"].enabled, "path": str(STATE["activity"].path)})
            elif path == "/api/ai-checklist":
                self._json(200, ai_checklist_tick(body))
            elif path == "/api/request-folder":
                self._json(200, request_folder_choose(body))
            elif path == "/api/request-plan":
                self._json(200, request_plan(body))
            elif path == "/api/request-build":
                self._json(200, request_build(body))
            elif path in ("/api/request-song-pick", "/api/request-song-rights", "/api/request-song-plan", "/api/request-song-build", "/api/request-song-cancel"):
                self._json(200, request_song_post(path[len("/api/request-song-"):], body))
            elif path == "/api/request-hole-pass":
                self._json(200, request_hole_pass(body))
            elif path == "/api/request-auto-build":
                self._json(200, request_auto_build(body))
            elif path == "/api/request-series":
                self._json(200, request_series(body))
            elif path == "/api/local-request-save":
                self._json(200, local_request_save(body))
            elif path == "/api/request-cancel":
                self._json(200, _runner().cancel())
            elif path == "/api/request-open-folder":
                self._json(200, request_open_folder(body))
            elif path == "/api/calibrate-answer":
                self._json(200, calibrate_answer(body))
            elif path == "/api/calibrate-optin":
                self._json(200, calibrate_optin(body))
            elif path == "/api/calibrate-pad":
                self._json(200, calibrate_pad(body))
            elif path == "/api/calibrate-send":
                self._json(200, calibrate_send(body))
            elif path == "/api/gamenight-start":
                self._json(200, gamenight_start(body))
            elif path == "/api/gamenight-pick":
                if set(body) != {"mode"} or body["mode"] not in ("night", "watch"):
                    raise Problem("Bad request.")
                self._json(200, {"files": _gn_call(_gn().pick, body["mode"])})
            elif path == "/api/gamenight-end":
                self._json(200, gamenight_end(body))
            elif path == "/api/gamenight-open-tv":
                self._json(200, gamenight_open_tv(body))
            elif path == "/api/gamenight-feedback-open":
                self._json(200, gamenight_feedback_open(body))
            elif path == "/api/gamenight-feedback-close":
                self._json(200, gamenight_feedback_close(body))
            elif path == "/api/gamenight-feedback-send":
                self._json(200, gamenight_feedback_send(body))
            elif path == "/api/feedback-open":
                self._json(200, feedback_open(body))
            elif path == "/api/feedback-close":
                self._json(200, feedback_close(body))
            elif path == "/api/feedback-send":
                self._json(200, feedback_send(body))
            elif path == "/api/event":
                name = CLIENT_EVENTS.get(str(body.get("name")))
                if not name:
                    raise Problem("Bad request.")
                extra = {}
                if name == "ui_recipe_changed":
                    extra["recipe"] = recipe_stem({"recipe": str(body.get("recipe", "")) + ".json"})
                elif name == "ui_model_changed":
                    extra["model"] = body.get("model")
                elif name == "ui_words_edited":
                    extra["chars"] = min(200, max(0, int(body.get("chars") or 0)))
                act(name, **extra)
                self._json(200, {"ok": True})
            else:
                self._json(404, {"error": "Not found."})
        except Problem as e:
            act("problem_shown", endpoint=urlparse(self.path).path.rpartition("/")[2])
            self._json(400, {"error": str(e)})
        except Exception as e:  # noqa: BLE001
            act("error_shown", endpoint=urlparse(self.path).path.rpartition("/")[2], exception=type(e).__name__)
            self._json(500, {"error": f"Unexpected: {type(e).__name__}: {str(e)[:200]}"})


QUESTIONS = [
    "Did the start program open the page without help? If not, what did the black window say?",
    "Which step was most confusing, and what did you expect to see instead?",
    "Did every sentence on the page make sense? Write down any word you did not understand.",
    "Did the model download work? How long did it take?",
    "Did the plan show what you expected it to find? What was missing or wrong?",
    "Did you trust the Plan before pressing Build? What would have made you trust it more?",
    "How long did Plan and Build take, and did that feel too slow, fine, or fast?",
    "Is the film what you wanted? What would you change first?",
    "Did anything make you worry about your videos or privacy? What?",
    "Would you use this again next week? What would stop you?",
]
NL = chr(10)
SEARCH_SECONDS = 12.0
SKIP_DIRS = {"$recycle.bin", "system volume information", "windows", "program files", "program files (x86)", "programdata", "appdata", "node_modules", "__pycache__"}


def _default_search_roots() -> list:
    return _plat().search_folders(Path.home())


def remember_dirs(paths) -> None:
    """The folders the person's files came from, newest first: a file dropped later is looked for there before anywhere else."""
    for pth in paths:
        d = str(Path(pth).parent)
        recent = STATE.setdefault("recent_dirs", [])
        if d in recent:
            recent.remove(d)
        recent.insert(0, d)
        del recent[20:]


def locate(name, size, mtime_ms, limit_s=None, exts=None) -> dict:
    """A browser page is never told where a dropped file lives (only its name, size and modified time), so find it: the folders the person's files came from first, then the usual places
    (Videos, Downloads, Desktop, Documents, or the --search folders). A match needs the same name, the same size in bytes and the same modified time (to 2 s). Only listings are read; no file is
    opened, copied or sent anywhere. Stops after SEARCH_SECONDS and says so."""
    base = Path(str(name or "")).name
    if Path(base).suffix.lower() not in (exts or STATE["E"].VIDEO_EXTS):
        raise Problem(f"{base or 'That'} is not a {'picture' if exts else 'video'} file this tool reads ({', '.join(exts or STATE['E'].VIDEO_EXTS)}).")
    try:
        size = int(size)
        mtime = float(mtime_ms) / 1000 if mtime_ms else None
    except (TypeError, ValueError):
        raise Problem("Bad request.") from None
    deadline = time.time() + (limit_s if limit_s is not None else SEARCH_SECONDS)
    found: list[str] = []
    timed_out = False

    def walk(root):
        nonlocal timed_out
        stack = [Path(root)]
        while stack:
            if time.time() >= deadline:
                timed_out = True
                return
            d = stack.pop()
            try:
                it = os.scandir(d)
            except OSError:
                continue
            with it:
                for e in it:
                    try:
                        if e.is_symlink() or (hasattr(e, "is_junction") and e.is_junction()):
                            continue                  # a link or a Windows junction can point to another drive or loop back: never followed
                        if e.is_dir(follow_symlinks=False):
                            if e.name.lower() not in SKIP_DIRS and not e.name.startswith("."):
                                stack.append(Path(e.path))
                        elif e.name.lower() == base.lower():
                            st = e.stat()
                            if st.st_size == size and (mtime is None or abs(st.st_mtime - mtime) <= 2):
                                full = str(Path(e.path).resolve())
                                if full not in found:
                                    found.append(full)
                    except OSError:
                        continue

    for group in (list(STATE.get("recent_dirs", [])), [str(r) for r in STATE.get("search_roots", [])]):
        for root in group:
            walk(root)
            if timed_out or len(found) >= 6:
                break
        if found or timed_out:
            break
    return {"matches": found[:6], "timed_out": timed_out}


GAP_WARN_MS = 500
# Measured on one PC with the base model, the v9-lean kit: 24 minutes of video took 145 s, and 67 minutes took 234 s (CONNECT's dress rehearsal). Those two points give about 90 s to start plus 2 s for each minute of video.
# (The first estimate, 6 s a minute from one earlier run of 66 minutes in 383 s, showed about 7 minutes for a plan that took under 4.) The other models are not measured.
# "small" (the Balanced choice) is ESTIMATED from the base numbers above and a measured ratio, not measured on real footage: on this PC (2026-10-20, synthetic speech, real engine) the same plan took
# 2.3x as long for 1 minute of video (37.8 s against 16.5 s) and 2.4x for 4 minutes (84.4 s against 34.6 s), with about 2.6x the time per minute. So: start 90 -> 190 s, per minute 2 -> 5 s.
# "tiny" and "medium" are not measured, and say so.
LISTEN_START_SECONDS = {"base": 90, "small": 190}
LISTEN_SECONDS_PER_MINUTE = {"base": 2, "small": 5}
SHORT_FILM_SECONDS = 5.0


def media_seconds(path: Path):
    """How long a video file is, in seconds (ffprobe, which comes with ffmpeg), or None when it cannot be read."""
    exe = shutil.which("ffprobe")
    if not exe:
        return None
    try:
        r = subprocess.run([exe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], capture_output=True, text=True, timeout=60)
        return float(r.stdout.strip().split()[0])
    except Exception:  # noqa: BLE001
        return None


def listen_expect_s(total_s, model: str):
    """Expected seconds to listen to total_s seconds of video, or None when the length or the model is not known."""
    per = LISTEN_SECONDS_PER_MINUTE.get(model)
    if total_s is None or per is None:
        return None
    return LISTEN_START_SECONDS[model] + total_s / 60 * per


def wait_words(total_s, model: str) -> str:
    """The expected wait to listen, in plain words, for a total length of video (None = a length could not be read)."""
    if total_s is None:
        return "I could not read how long the files are, so I cannot say how long the listening will take."
    per = LISTEN_SECONDS_PER_MINUTE.get(model)
    minutes = total_s / 60
    length = f"{minutes:.0f} minute{'' if round(minutes) == 1 else 's'}" if minutes >= 1 else "under a minute"
    if per is None:
        return f"{length} of video to listen to. How long that takes has not been measured for the \u201c{model_label(model)}\u201d choice; the \u201c{model_label('base')}\u201d choice takes about {LISTEN_START_SECONDS['base']} seconds to start and then about {LISTEN_SECONDS_PER_MINUTE['base']} seconds for each minute of video."
    secs = listen_expect_s(total_s, model)
    wait = "under a minute" if secs < 60 else f"about {round(secs / 60)} minute{'' if round(secs / 60) == 1 else 's'}"
    if total_s < 300:
        wait += ", often much less"
    return f"{length} of video to listen to: expect {wait} (about {LISTEN_START_SECONDS[model]} seconds to start, then about {per} seconds for each minute of video with the \u201c{model_label(model)}\u201d choice, measured on one computer; less if you have planned these files before)."


def load_questions(path) -> list[str]:
    """The questions the page asks after a build: FACES' ten by default, or one per line from a file (Ryan edits that list)."""
    if not path:
        return list(QUESTIONS)
    lines = [ln.strip() for ln in Path(path).read_text(encoding="utf-8").splitlines()]
    qs = [re.sub(r"^[0-9]+[.)]\s*", "", ln) for ln in lines if ln and not ln.startswith("#")]
    return qs[:30] or list(QUESTIONS)


def last_film():
    f = STATE.get("last_film")
    return Path(f) if f and Path(f).is_file() else None


def open_in_folder(path) -> None:
    """Show the film in the computer's own file window (only ever the last built film; the page sends no path)."""
    try:
        _plat().reveal(path)
    except OSError:
        raise Problem("This computer would not open the folder window. Your films are in the films folder you chose when you set Ryagram up.") from None


def film_inside(film, out_dir) -> Path:
    """The one film the Open-the-folder button may show: a real .mp4 file that sits inside THIS app's films folder (--out-dir), resolved the way the computer resolves it (so a '..' or a link that leads
    out of the folder is out). Anything else is refused in words; nothing is opened."""
    try:
        f, o = Path(film).resolve(strict=True), Path(out_dir).resolve(strict=True)
    except (OSError, RuntimeError, ValueError):
        raise Problem("That film is not on this computer any more.") from None
    if not f.is_file() or f.suffix.lower() != ".mp4" or not f.is_relative_to(o):
        raise Problem("Ryagram only shows the films it made, in its own films folder.")
    return f


def request_open_folder(body: dict) -> dict:
    """Show this request's finished film in the computer's own file window (the file window with the file selected). The page names only the request: the film is the one the app itself built, and it must be inside --out-dir."""
    if set(body) - {"project_id"}:
        raise Problem("Bad request.")                               # the page never names a path or a file
    r, pid = _runner(), _run_project(body)
    shown = film_inside(_run_call(r.film_to_show, pid), STATE["out"])
    s = str(shown)
    open_in_folder(s[4:] if s.startswith("\\\\?\\") and s[5:6] == ":" else s)          # an argument list, never a shell string (ryagram_platform.reveal_argv)
    act("folder_opened")
    return {"opened": True}


PLAY_NOT_HERE = "This film is not on this computer. A film plays only on the computer that made it."
PLAY_OK_WORDS = "This plays from this computer only. Nothing is sent anywhere."
PLAY_FAILED_WORDS = "Your computer could not play this film here. It is still in your films folder: use Open the folder."
PLAY_OPENING_WORDS = "Opening your film in Ryagram..."
PLAY_ID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


def play_film_file(project_id) -> Path:
    """The file the Play-it-here door may send for this request, or a Problem in one plain sentence. The page names only the request's id (the site's project id); the film is the one this app recorded when it built
    that request's film, and it must be a real .mp4 that resolves (links and '..' followed) to a place inside the films folder, checked again on every request."""
    if not isinstance(project_id, str) or not PLAY_ID.match(project_id):
        raise Problem("Bad request.")
    r = STATE.get("runner")
    if r is None:
        raise Problem(PLAY_NOT_HERE)
    try:
        rec = r.film_to_play(project_id)
    except _requests_mod().RunRefused:
        raise Problem(PLAY_NOT_HERE) from None
    return film_inside(rec, STATE["out"])


def play_check(project_id) -> dict:
    f = play_film_file(project_id)
    return {"playable": True, "name": f.name, "words": PLAY_OK_WORDS, "failed_words": PLAY_FAILED_WORDS}


def _calib():
    c = STATE.get("calib")
    if c is None:
        raise Problem("Sign this computer in to Ryagram first (the Sign in card).")
    return c


def _calib_src(pid: str) -> dict:
    src = _runner().calibration_source(pid)
    if not src:
        raise Problem("Press Plan on this request first, so the matches are listed.")
    return src


def _calib_call(fn, *a):
    """The matches list's plain refusals are shown as Problems."""
    try:
        return fn(*a)
    except _calibrate_mod().Refused as e:
        raise Problem(str(e)) from None


def calibrate_view(project_id: str) -> dict:
    """The person's own matches for this request: a row number, the phrase, their answer. No file name, no path, nothing about which row is a repeat or a pack clip."""
    pid = _run_project({"project_id": project_id})
    src = _runner().calibration_source(pid)
    if not src:
        return {"available": False}
    c = _calib()
    c.ensure(pid, src, src["have"])
    v = c.view(pid, src["sha"])
    if v.get("available") and _local_mod().is_local(pid):          # CONNECT 12-03 (walk 5 A6): a request written here has no opt-in and no Send, and no free render to earn
        v = {**v, "local": True, "opt_in": False, "can_send": False, "progress_words": f"Confirmed: {v['confirmed']}."}
    pv = _runner().pad_view(pid) if v.get("available") else None          # CONNECT 12-03: the two padding sliders (Start earlier, End later), only while the draft waits for Build
    if pv:
        v["pad"] = {**pv, "words": CALIBRATE_PAD_WORDS}
    return v


def calibrate_clip(project_id: str, item: str) -> Path:
    pid = _run_project({"project_id": project_id})
    src = _calib_src(pid)
    return _calib_call(_calib().clip, pid, src["sha"], item, src["have"], _runner().pad_choice(pid))


def calibrate_thumb(project_id: str, item: str) -> Path:
    """The one picture for a row's thumbnail (v21). It never marks the clip as fetched."""
    pid = _run_project({"project_id": project_id})
    src = _calib_src(pid)
    return _calib_call(_calib().thumb, pid, src["sha"], item, src["have"])


def calibrate_answer(body: dict) -> dict:
    """ONE answer for ONE row, from a press on the page. Only these three keys; the answer is 'confirm' or 'reject'; refused unless the clip was fetched here and has had time to play."""
    if set(body) != {"project_id", "item", "answer"} or not isinstance(body.get("item"), str):
        raise Problem("Bad request.")
    pid = _run_project(body)
    src = _calib_src(pid)
    _calib_call(_calib().answer, pid, src["sha"], body["item"], body["answer"])
    act("calibrate_answer")
    return calibrate_view(pid)


CALIBRATE_PAD_WORDS = {"title": "Clip padding for the whole film", "start": "Start earlier", "end": "End later", "unit": "s",
                       "hint": "Move a slider and the clip you are checking plays again with that padding. Build uses these numbers for every clip, and does not plan again.", "reset": "Back to the usual padding"}


def calibrate_pad(body: dict) -> dict:
    """CONNECT 12-03 (Ryan's walk 4 finding 3): the person's 'Start earlier' and 'End later' for ALL clips of this draft, in seconds from 0 to 3. Only these three keys. It is kept on this computer with the draft and used by
    the Check-each-match clip and by Build; a new Plan starts again from the usual padding."""
    if set(body) != {"project_id", "lead", "trail"}:
        raise Problem("Bad request.")
    pid = _run_project(body)
    try:
        _runner().set_pad(pid, body["lead"], body["trail"])
    except _requests_mod().RunRefused as e:
        raise Problem(str(e)) from None
    return calibrate_view(pid)


def calibrate_optin(body: dict) -> dict:
    if set(body) != {"project_id", "on"}:
        raise Problem("Bad request.")
    pid = _run_project(body)
    src = _calib_src(pid)
    _calib_call(_calib().set_opt_in, pid, src["sha"], body["on"])
    return calibrate_view(pid)


def calibrate_send(body: dict) -> dict:
    """The one send, on the person's press: closed counts only (ryagram_calibrate.check_report), and only with the opt-in ticked and every clip answered."""
    if set(body) != {"project_id"}:
        raise Problem("Bad request.")
    pid = _run_project(body)
    src = _calib_src(pid)
    res = _calib_call(_calib().send, pid, src["sha"])
    act("calibrate_sent" if res.get("sent") else "calibrate_send_failed")
    return {**res, "view": calibrate_view(pid)}


def _fb(key="feedback"):
    f = STATE.get(key)
    if f is None:
        raise Problem("Sign this computer in to Ryagram first (the Sign in card).")
    return f


def _fb_call(fn, *a):
    """The feedback form's plain refusals are shown as Problems."""
    try:
        return fn(*a)
    except _feedback_mod().Refused as e:
        raise Problem(str(e)) from None


def feedback_view() -> dict:
    """The words and the four closed choices of the Beta feedback control. Nothing about the person."""
    return _fb().view()


def feedback_open(body: dict) -> dict:
    """The person's press on 'Tell us what broke or rate this': the form is open (the speed bump counts from here). No keys."""
    if body:
        raise Problem("Bad request.")
    return _fb_call(_fb().open)


def feedback_close(body: dict) -> dict:
    if body:
        raise Problem("Bad request.")
    return _fb_call(_fb().close)


def feedback_send(body: dict) -> dict:
    """ONE report, on the person's press: only {choice, note}; the app adds the part and nothing else (ryagram_feedback.send_feedback); the site's own sentence comes back."""
    if set(body) != {"choice", "note"}:
        raise Problem("Bad request.")
    return _fb_call(_fb().send, body["choice"], body["note"])


# v15 (FACES 11-29): the Game night card's own four doors. Each takes exactly what the Compilations ones take (no part, no key), and reaches ONLY the form made with part games.
def gamenight_feedback_view() -> dict:
    return _fb("feedback_games").view()


def gamenight_feedback_open(body: dict) -> dict:
    if body:
        raise Problem("Bad request.")
    return _fb_call(_fb("feedback_games").open)


def gamenight_feedback_close(body: dict) -> dict:
    if body:
        raise Problem("Bad request.")
    return _fb_call(_fb("feedback_games").close)


def gamenight_feedback_send(body: dict) -> dict:
    """ONE report about the night, on the person's press: only {choice, note}; the app adds part games and nothing else."""
    if set(body) != {"choice", "note"}:
        raise Problem("Bad request.")
    return _fb_call(_fb("feedback_games").send, body["choice"], body["note"])


def save_answers(answers) -> str:
    """The answers go in a plain text file NEXT TO THE FILM, on this computer; nothing is sent anywhere. An earlier file is never overwritten."""
    film = last_film()
    if not film:
        raise Problem("Build a film first; the answers are saved next to it.")
    qs = STATE["questions"]
    if not isinstance(answers, list):
        raise Problem("Bad request.")
    target = film.parent / "my-answers.txt"
    if target.exists():
        target = film.parent / f"my-answers-{time.strftime('%Y%m%d-%H%M%S')}.txt"
    out = ["Desktop maker: my answers", f"Film: {film.name}", f"Written: {time.strftime('%Y-%m-%d %H:%M')}", ""]
    for i, q in enumerate(qs, 1):
        a = str(answers[i - 1] if i - 1 < len(answers) else "").strip()[:3000]
        out += [f"{i}. {q}", a or "(no answer)", ""]
    target.write_text(NL.join(out), encoding="utf-8")
    return str(target)


def _gap_fn():
    """WORKER's sound check (drift-fix): decode_gap_ms(path) -> milliseconds of sound a plain read would lose, or None. Absent in an older engine copy."""
    try:
        from ryagram.library import transcribe as tr  # noqa: PLC0415
        STATE["gap_warn_ms"] = int(getattr(tr, "GAP_WARN_MS", GAP_WARN_MS))      # the library's own threshold, so the maker and `library index` cannot drift apart
        return tr.decode_gap_ms
    except Exception:  # noqa: BLE001
        return None


def start_soundcheck(body: dict) -> dict:
    """After a READY plan: check the sound of each distinct chosen file in the background, so Plan is not slowed. Only files of the plan that was just made are checked."""
    with LOCK:
        if STATE.get("planned") != _plan_key(body):
            raise Problem("Press Plan for exactly these files first.")
        pc = precheck(body)
        if not pc["ok"]:
            raise Problem("Fix what is listed first: " + " ".join(pc["problems"][:3]))
        fn = STATE.get("gap_fn")
        if fn is None:
            STATE["sound"] = {"state": "unavailable", "warnings": ["This copy of the maker cannot check the sound of your files."], "checked": 0}
            return STATE["sound"]
        paths = []
        for items in STATE["E"].parse_binds(pc["args"]).values():
            for b in items:
                if b.path not in paths:
                    paths.append(b.path)
        job = {"state": "running", "warnings": [], "checked": 0, "of": len(paths)}
        STATE["sound"] = job
    act("sound_started", files=len(paths))
    threading.Thread(target=_soundcheck, args=(job, fn, paths), daemon=True).start()
    return job


def _soundcheck(job, fn, paths):
    for path in paths:
        try:
            ms = fn(path)
        except Exception:  # noqa: BLE001
            ms = None
        if ms is None:
            job["warnings"].append(f"Could not check the sound in {path.name}, so any missing parts would not be noticed.")
        elif ms >= STATE.get("gap_warn_ms", GAP_WARN_MS):
            # the same sentence `library index` prints (WORKER, phrasefind f06b907): with the fix in the engine, words ARE timed on the file's own clock, so they are right; what is missing cannot be found
            job["warnings"].append(f"{path.name} has about {ms / 1000:.1f} s of silence where its sound has gaps or starts late (the file is damaged or oddly made); its words are timed correctly, but nothing said in a gap can be found.")
        job["checked"] += 1
    job["state"] = "done"
    act("sound_done", checked=job["checked"], warnings=len(job["warnings"]))


class LocalServer(ThreadingHTTPServer):
    allow_reuse_address = False         # on Windows SO_REUSEADDR lets a second server share a port that is already in use; here a busy port must be an error so the next free one is taken


def _signin_mod():
    """tools/ryagram_signin.py sits beside this file; load it only when a site was given (r9)."""
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    import ryagram_signin
    return ryagram_signin


def _node_mod():
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    import ryagram_node
    return ryagram_node


def _links_mod():
    _tools_on_path()
    import ryagram_links
    return ryagram_links


def _requests_mod():
    _tools_on_path()
    import ryagram_requests
    return ryagram_requests


def _local_mod():
    _tools_on_path()
    import ryagram_local_requests
    return ryagram_local_requests


def _calibrate_mod():
    _tools_on_path()
    import ryagram_calibrate
    return ryagram_calibrate


def _icon_png() -> bytes:
    _tools_on_path()
    import ryagram_icon
    return ryagram_icon.png()


def _gamenight_mod():
    _tools_on_path()
    import ryagram_gamenight
    return ryagram_gamenight


def _gn():
    """GAMES 11-29: the one game night of this app (tools/ryagram_gamenight.py), made on first use; it is ended when the app closes."""
    g = STATE.get("gamenight")
    if g is None:
        import atexit
        note = Path(STATE["work"]) / "game-night-left.txt" if STATE.get("work") else None          # GEO 11-29: a folder left at app close is named next time
        g = STATE["gamenight"] = _gamenight_mod().GameNight(STATE.get("engine"), note_file=note)
        atexit.register(g.close)
    return g


def _gn_call(fn, *a):
    try:
        return fn(*a)
    except _gamenight_mod().Refused as e:
        raise Problem(str(e)) from None


def gamenight_view() -> dict:
    return _gn().view()


def gamenight_start(body: dict) -> dict:
    """The person's press on 'Pick a video and start': ONE path on this computer, from the app's own file picker."""
    if set(body) not in ({"video"}, {"video", "mode"}) or not isinstance(body["video"], str) or body.get("mode", "night") not in ("night", "watch"):
        raise Problem("Bad request.")
    act("gamenight_start")
    return _gn_call(_gn().start, body["video"], body.get("mode", "night"))


def gamenight_end(body: dict) -> dict:
    if body:
        raise Problem("Bad request.")
    act("gamenight_end")
    return _gn_call(_gn().end)


def gamenight_open_tv(body: dict) -> dict:
    if body:
        raise Problem("Bad request.")
    return _gn_call(_gn().open_tv)


def _feedback_mod():
    _tools_on_path()
    import ryagram_feedback
    return ryagram_feedback


def _checklist_roots() -> list:
    return [Path(x) for x in list(STATE.get("recent_dirs", [])) + [str(r) for r in STATE.get("search_roots", [])] if x]


def _checklist_ticks():
    _tools_on_path()
    import maker_checklist  # noqa: PLC0415
    return maker_checklist.Ticks(Path(STATE["work"]) / "ai-checklist.json")


def ai_requests_status() -> dict:
    """What the person's AI asked for (NEXT-CONNECT 131b): read-only, from the site, only when this computer is signed in. {"on": false} otherwise. It starts nothing and uploads nothing.
    A request's media checklist (NEXT-CONNECT 161) is counted here, on this computer, in the folders the maker already searches: nothing about it goes anywhere."""
    p = STATE.get("airq")
    if p is None:
        return {"on": False}
    r = p.status()
    if r.get("on") and any(x.get("checklist") for x in r.get("requests", [])):
        _tools_on_path()
        import maker_checklist  # noqa: PLC0415
        r = {**r, "requests": maker_checklist.decorate(r["requests"], _checklist_roots(), _checklist_ticks().get())}
    if r.get("on") and STATE.get("local") is not None:
        r = {**r, "local": STATE["local"].listing()}           # CONNECT 12-03 (walk 5 A6): what the person wrote here; a separate list, so the live card never offers one to the site
    return r


def _runner():
    r = STATE.get("runner")
    if r is None:
        raise Problem("Sign this computer in to Ryagram first (the Sign in card).")
    return r


def _run_call(fn, *a):
    """The run half of ryagram_requests: its plain refusals are shown as Problems."""
    try:
        return fn(*a)
    except _requests_mod().RunRefused as e:
        raise Problem(str(e)) from None


def _run_project(body: dict) -> str:
    pid = body.get("project_id")
    if not isinstance(pid, str) or not re.match(r"^[0-9a-f-]{36}$", pid, re.IGNORECASE):
        raise Problem("Bad request.")
    return pid


def _song_runner():
    r = STATE.get("songrunner")
    if r is None:
        raise Problem("Sign this computer in to Ryagram first (the Sign in card).")
    return r


def _song_call(fn, *a):
    """The song request half (ryagram_song_requests): its plain refusals are shown as Problems."""
    _tools_on_path()
    import ryagram_song_requests as _srq  # noqa: PLC0415
    try:
        return fn(*a)
    except _srq.SongRefused as e:
        raise Problem(str(e)) from None


def request_song_status(project_id: str) -> dict:
    """What the song card shows for one saved song request: the quoted line, the folders and song chosen here (names only, never a path), where the plan stands. Asking starts nothing."""
    if not isinstance(project_id, str) or not re.match(r"^[0-9a-f-]{36}$", project_id, re.IGNORECASE):
        raise Problem("Bad request.")
    return _song_runner().view(project_id)


def _song_may_start() -> None:
    """The same door as the other runs: nothing else running here, and room for it beside a site film on the graphics card."""
    job = STATE.get("job")
    if job and job["proc"].poll() is None:
        raise Problem("Something is already running here. Cancel it or wait for it to finish.")
    rr = STATE.get("runner")
    if rr is not None and rr.busy():
        raise Problem("A request from your AI is being worked on here. Cancel it or wait for it to finish.")
    room = clip_room_problem()
    if room:
        raise Problem(room)


def request_song_post(action: str, body: dict) -> dict:
    """The person's presses on the song card. pick: the file dialog for THEIR song; rights: their tick; plan: See the plan (no film); build: Build, for the plan they were shown; cancel."""
    r, pid = _song_runner(), _run_project(body)
    if action == "pick":
        return _song_call(r.choose_song, pid)
    if action == "rights":
        if set(body) != {"project_id", "ok"} or not isinstance(body["ok"], bool):
            raise Problem("Bad request.")
        return _song_call(r.set_rights, pid, body["ok"])
    if action == "cancel":
        return r.cancel()
    _song_may_start()
    if action == "plan":
        model = body.get("model") or default_model()
        problem = _request_model_problem(model)
        if problem:
            raise Problem(problem)
        refreshed = request_refreshed(pid)
        ans = _song_call(r.plan, pid, model)
        return {**ans, "refreshed": refreshed} if refreshed else ans
    if action == "build":
        refreshed = request_refreshed(pid)
        ans = _song_call(r.build, pid)
        return {**ans, "refreshed": refreshed} if refreshed else ans
    raise Problem("Bad request.")


def request_run_status(project_id: str) -> dict:
    """The folder names of a request with whether each has a folder chosen here (never the path), and how the run on this computer stands. Asking is also how the app knows the page is open."""
    r = _runner()
    r.touch()
    return {**r.listing(project_id), "run": r.status(), "hole": r.hole_pass_view(), "auto": r.auto_build_view(project_id), "series": r.series_view(project_id)}


def request_series(body: dict) -> dict:
    """AUTOPILOT 12-13: the person's choice on a series Short card: exactly project_id and ONE of title_card, hook_caption (a real yes or no), pick (1 to 5) or container (12-14: one of the
    containers the last Plan listed, or speedrun:60) or context_tail (12-14: a real yes or no). Kept in memory here; nothing is sent."""
    keys = set(body) - {"project_id"}
    if len(keys) != 1 or not keys <= {"title_card", "hook_caption", "pick", "container", "context_tail"}:
        raise Problem("Bad request.")
    k = keys.pop()
    return _run_call(_runner().set_series_choice, _run_project(body), k, body[k])


def local_request_save(body: dict) -> dict:
    """CONNECT 12-03 (walk 5 A6): the person's own request, written here: the words, the folder names and one switch (exactly those three keys). It is checked by the same limits the connector uses, and kept in one file
    on this computer; nothing is sent. The press that made it must be the person's own (the page checks isTrusted); this door takes only the closed body."""
    store = STATE.get("local")
    if store is None:
        raise Problem("Sign this computer in to Ryagram first (the Sign in card).")
    try:
        return store.save(body)
    except _local_mod().LocalRefused as e:
        raise Problem(str(e)) from None


def request_hole_pass(body: dict) -> dict:
    """v19: the person's yes or no to the second listen to quiet stretches (one key, a real boolean). It is kept in the app's own settings file and applies from the next Plan; nothing is sent anywhere."""
    if set(body) != {"on"} or not isinstance(body["on"], bool):
        raise Problem("Bad request.")
    return _run_call(_runner().set_hole_pass, body["on"])


def request_folder_choose(body: dict) -> dict:
    """The person picks the real folder for one folder NAME of a request. The name must be one the request holds; the path is kept in a file on this computer and goes nowhere."""
    r, pid = _runner(), _run_project(body)
    name = body.get("name")
    if name not in [f["name"] for f in r.listing(pid)["folders"]]:
        raise Problem("That folder is not in the request.")
    try:
        got = pick_folder_path()
    except FP.NothingChosen as e:
        raise Problem(str(e)) from None
    if not got:
        return {"chosen": False}
    info = folder_answer(got)                                   # the engine's own rule: an unreadable or empty folder is refused in its words
    r.folders.set(pid, name, got)
    act("files_picked", multiple=True, count=0)
    return {"chosen": True, "used": info["used"], "message": info["message"]}


def _request_may_start(r) -> None:
    """The same door as the maker's own Plan and Build (start_job): nothing else running here, and room for it beside a site film on the graphics card."""
    job = STATE.get("job")
    if job and job["proc"].poll() is None:
        raise Problem("Something is already running here. Cancel it or wait for it to finish.")
    if r.busy() or (STATE.get("songrunner") is not None and STATE["songrunner"].busy()):
        raise Problem("A request from your AI is being worked on here. Cancel it or wait for it to finish.")
    room = clip_room_problem()
    if room:
        raise Problem(room)


def _request_model_problem(model: str) -> str | None:
    """The listening model's precheck, as precheck() does it for the maker's own Plan: offered by the engine, on this computer, and the speech add-on installed."""
    if model not in offered_models():
        return "Pick one of the choices in the listening list on the page."
    mroot = os.environ.get("RYAGRAM_MODEL_DIR")
    if mroot and model not in models_present(mroot):
        return missing_model_sentence(model)
    if faster_whisper_missing():
        return 'The speech add-on is not installed on this PC. Type this in a PowerShell window, then press Plan again:  python -m pip install faster-whisper "av<19"'
    return None


def request_plan(body: dict) -> dict:
    r, pid = _runner(), _run_project(body)
    _request_may_start(r)
    model = body.get("model") or default_model()
    problem = _request_model_problem(model)
    if problem:
        raise Problem(problem)
    refreshed = request_refreshed(pid)
    ans = _run_call(r.plan, pid, model)
    return {**ans, "refreshed": refreshed} if refreshed else ans


def request_build(body: dict) -> dict:
    """The person's press of Build. With "auto": true it is the page's ONE automatic Build for a plan that was made while the switch "Build automatically when the plan is ready" was on (FACES 12-06):
    the runner decides whether this plan may be built by itself and uses the claim up first; everything else Build needs (nothing else running, room on the graphics card, the plan, the folders) is the same."""
    if set(body) - {"project_id", "auto"} or ("auto" in body and body["auto"] is not True):
        raise Problem("Bad request.")
    r, pid = _runner(), _run_project(body)
    if body.get("auto") is True:
        _run_call(r.auto_claim, pid)
    _request_may_start(r)
    refreshed = request_refreshed(pid)
    ans = _run_call(r.build, pid)
    return {**ans, "refreshed": refreshed} if refreshed else ans


def request_auto_build(body: dict) -> dict:
    """FACES 12-06: the person's yes or no to "Build automatically when the plan is ready" for ONE request (exactly project_id and a real boolean). Plain compilation requests only: a song request has no such
    switch and this door refuses it. It is kept in the app's own settings file on this computer; nothing is sent anywhere."""
    if set(body) != {"project_id", "on"} or not isinstance(body["on"], bool):
        raise Problem("Bad request.")
    return _run_call(_runner().set_auto_build, _run_project(body), body["on"])


def ai_checklist_tick(body: dict) -> dict:
    """The person ticks (or unticks) a checklist item by hand. Only the item's key and a yes or no are taken; the answer is the new state."""
    key, done = body.get("key"), body.get("done") is True
    if not _checklist_ticks().set(key, done):
        raise Problem("That tick could not be saved.")
    return {"key": key, "done": done}


def downloads_obj():
    """The download plans (NEXT-CONNECT 152), made on first use: only with --data, and only when this computer is signed in. None otherwise."""
    if not STATE.get("data_on") or STATE.get("signin") is None:
        return None
    if STATE.get("fetch") is None:
        _tools_on_path()
        import maker_fetch  # noqa: PLC0415
        saved = STATE["work"] / "data-folder.txt"
        folder = None
        try:
            t = saved.read_text(encoding="utf-8").strip()
            folder = Path(t) if t and Path(t).is_dir() else None
        except OSError:
            pass
        STATE["fetch"] = maker_fetch.DownloadPlans(STATE["signin"], data_dir=folder)
    return STATE["fetch"]


def downloads_get() -> dict:
    d = downloads_obj()
    return {"on": False} if d is None else d.refresh()


def downloads_post(action: str, body: dict) -> dict:
    d = downloads_obj()
    if d is None:
        raise Problem("This computer is not signed in, or downloads from your AI are not switched on.")
    import maker_fetch  # noqa: PLC0415
    try:
        if action == "folder":
            try:
                got = pick_folder_path()
            except FP.NothingChosen as e:
                raise Problem(str(e)) from None
            if got:
                d.set_folder(Path(got))
                (STATE["work"] / "data-folder.txt").write_text(str(got), encoding="utf-8")
            return d.view()
        pid = str(body.get("id") or "")
        if action == "look":
            return d.look(pid)
        if action == "approve":
            return d.approve(pid, use_anyway=bool(body.get("use_anyway")))
        if action == "decline":
            return d.decline(pid)
        if action == "cancel":
            return d.cancel(pid)
    except maker_fetch.FetchError as e:
        raise Problem(str(e)) from None
    raise Problem("Not found.")


def share_film() -> dict:
    """FACES 12-09: what the Share box on My films needs: the last film's NAME and size, never a path. The film itself is read from /film, as the player does."""
    f = last_film()
    if f is None:
        return {"film": None}
    try:
        return {"film": f.name, "size": f.stat().st_size}
    except OSError:
        return {"film": None}


def links_status() -> dict:
    """The private-link card (NEXT-CONNECT 120): {"on": false} unless the flag file in this app's folder says on, and unless sign-in exists."""
    p = STATE.get("links")
    if p is None:
        return {"on": False}
    f = last_film()
    return p.status(f.name if f else None)


def links_upload(body: dict) -> dict:
    p = STATE.get("links")
    if p is None:
        raise Problem("Private links are not turned on in this copy.")
    f = last_film()
    if f is None:
        raise Problem("Build a film first.")
    try:
        return p.start_upload(f.name, str(body.get("title") or ""), body.get("rights"))
    except _links_mod().LinksError as e:
        raise Problem(str(e)) from None


def node_status() -> dict:
    n = STATE.get("node")
    if n is None:
        return {"enabled": False}
    st = n.status()
    st["enabled"] = True
    return st


def node_switch(on: bool) -> dict:
    n = STATE.get("node")
    if n is None:
        raise Problem("Signing in is not turned on in this copy.")
    st = n.set_switch(bool(on))
    if on:
        n.start()
    else:
        n.stop()
    st = node_status()
    return st


def signin_status() -> dict:
    s = STATE.get("signin")
    if s is not None:
        return s.status()
    if STATE.get("signin_unavailable"):
        return {"enabled": True, "state": "unavailable", "message": STATE["signin_unavailable"]}
    return {"enabled": False}


def signin_do(what: str) -> dict:
    s = STATE.get("signin")
    if s is None:
        raise Problem(STATE.get("signin_unavailable") or "Signing in is not turned on in this copy.")
    mod = _signin_mod()
    try:
        return {"start": s.begin, "poll": s.poll, "cancel": s.cancel, "check": s.check, "remove": s.remove}[what]()
    except mod.SignInError as e:
        raise Problem(str(e)) from None


def make_server(engine: Path, recipes: Path, work: Path, out: Path, port: int = 8765, token: str | None = None, questions: Path | None = None, search: list | None = None, activity: bool = True, v2: bool = False,
                site: str | None = None, approval_hosts=(), signin_store=None, signin_transport=None, signin_clock=None, node_renderer=None, node_datasets=None, node_validate=None, node_engine_commit=None, node_cannot_render=""):
    STATE.update(engine=engine.resolve(), recipes=recipes.resolve(), work=work.resolve(), out=out.resolve(), token=token or secrets.token_urlsafe(24), port=port, job=None, planned=None)
    BATCH.setup(sys.modules[__name__])                  # BUILDER 12-18: the Auto-build list from the work folder (the tick always starts off)
    STATE["questions"] = load_questions(questions)
    STATE["search_roots"] = [Path(x) for x in search] if search else _default_search_roots()
    STATE["R"], STATE["E"] = load_engine(STATE["engine"])
    STATE["gap_warn_ms"] = GAP_WARN_MS
    STATE["recent_dirs"] = []
    STATE["gap_fn"] = _gap_fn()
    STATE["sound"] = None
    STATE["last_film"] = None
    STATE["attempts"] = {"plan": 0, "build": 0}
    STATE["v2"] = bool(v2)
    STATE["images"], STATE["rules"], STATE["last_plan"] = {}, [], None
    STATE["activity"] = ActivityLog(STATE["out"], enabled=activity and not (STATE["out"] / ACTIVITY_OFF_NAME).exists())
    STATE["signin"], STATE["signin_unavailable"] = None, ""
    if site:                                        # r9: sign in to a Ryagram account. Off (no card, no network) unless a site address is given.
        mod = _signin_mod()
        try:
            kw = {"transport": signin_transport} if signin_transport else {}
            if signin_clock:
                kw["clock"] = signin_clock
            STATE["signin"] = mod.SignIn(site, signin_store or mod.default_store(), STATE["work"], computer_name=platform.node(), approval_hosts=approval_hosts, log=lambda ev: act(ev), **kw)
        except mod.SignInError as e:
            STATE["signin_unavailable"] = str(e)
    STATE["links"] = None
    STATE["node"] = None
    STATE["airq"] = None
    STATE["local"] = None
    STATE["runner"] = None
    STATE["songrunner"] = None
    STATE["calib"] = None
    STATE["feedback"] = None
    STATE["feedback_games"] = None
    if STATE.get("signin") is not None:              # r9 M4: "this computer renders my site films". OFF until the person switches it on; no renderer yet = it takes no jobs.
        STATE["node"] = _node_mod().NodeLoop(STATE["signin"], STATE["work"], renderer=node_renderer, datasets=node_datasets, validate=node_validate, engine_commit=node_engine_commit,
                                                cannot_render_reason=node_cannot_render, log=lambda ev: act(ev))
    if STATE.get("signin") is not None:              # NEXT-CONNECT 120: a private link to a finished film. A card only if the flag file in this folder says on; nothing is sent unless the person presses the button.
        STATE["links"] = _links_mod().PrivateLinks(STATE["signin"], STATE["work"], films_dir=STATE["out"], log=lambda ev: act(ev))
        STATE["airq"] = _requests_mod().AiRequests(STATE["signin"])      # NEXT-CONNECT 131b: shows what the person's AI asked for; read-only, starts and uploads nothing
        STATE["local"] = _local_mod().LocalRequests(Path(STATE["work"]) / _local_mod().FILE_NAME)      # CONNECT 12-03 (walk 5 A6): the requests the person wrote here, kept in one file in the work folder; nothing about them is sent
        _rq = _requests_mod()                                            # FACES 11-27 (G1): Plan and Build on a request, here; reports only counts and a closed code, folders stay in a file on this computer
        STATE["runner"] = _rq.RequestRunner(STATE["airq"], STATE["signin"], _rq.FolderMap(Path(STATE["work"]) / "request-folders.json"), engine_dir=STATE["engine"], work_dir=STATE["work"], out_dir=STATE["out"],
                                            kill=lambda p: _plat().kill_tree(p), state_file=Path(STATE["work"]) / _rq.OPEN_NAME,
                                            settings=_rq.RequestSettings(Path(STATE["work"]) / _rq.SETTINGS_NAME), local=STATE["local"])
        _tools_on_path()
        import ryagram_song_requests as _srq  # noqa: PLC0415
        STATE["songrunner"] = _srq.SongRunner(STATE["airq"], STATE["runner"].folders, engine_dir=STATE["engine"], work_dir=STATE["work"], out_dir=STATE["out"], kill=lambda p: _plat().kill_tree(p))      # FACES 12-06: a SONG request, planned and built here; nothing about it is sent
        STATE["runner"].recover()                                        # a run an earlier session left open on the site (a plan never built) is closed as cancelled, off this thread
        STATE["feedback_games"] = _feedback_mod().Feedback(STATE["signin"], part="games")      # FACES 11-29 (v15): the Game night card's own form; part games is fixed HERE, the page never names one; its open press and 5 s gap are its own
        _cal = _calibrate_mod()                                          # FACES 11-28 (v11): the person's own matches, Confirm or Reject on each; answers stay in a file here until the person ticks the opt-in and presses Send
        STATE["calib"] = _cal.Calibrate(Path(STATE["work"]) / "calibrate-answers.json", Path(STATE["work"]) / "calibrate-clips", STATE["signin"], gold_dir=HERE.parent / "calibrate-pack")
        STATE["feedback"] = _feedback_mod().Feedback(STATE["signin"], part="compilations_app")      # FACES 11-29 (v13): the Beta feedback button; one report per press of Send, through the app's own sign-in. v15: this card's part is fixed HERE (the page never names one)
    srv = LocalServer(("127.0.0.1", port), Handler)
    STATE["port"] = srv.server_address[1]
    act("session_start", maker=MAKER_REVISION, python=f"{sys.version_info.major}.{sys.version_info.minor}", os=platform.system())
    return srv


def find_engine() -> Path | None:
    """The Ryagram folder this script sits in: tools/ inside it, or the script next to ryagram/ itself."""
    for d in (HERE.parent, HERE, HERE.parent.parent):
        if (d / "ryagram" / "local" / "engine.py").is_file():
            return d
    return None


def _node_auto_settings(allow_c: bool = False) -> str:
    """--node-auto: the settings file this app writes for itself, inside its own folder (tools/node_settings.py). Never raises: no file means the old answer, 'cannot make site films yet'."""
    try:
        _tools_on_path()
        import node_settings
        return str(node_settings.ensure(HERE.parent, python=sys.executable, allow_c_inside_app=allow_c))
    except Exception:                                  # noqa: BLE001
        return ""


def _gpu_room():
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    import gpu_room  # noqa: PLC0415
    return gpu_room


def _amv_running() -> bool:
    """The AMV maker is planning or making a film here (only with --amv)."""
    try:
        ma = _amv_mod()
        return bool(ma is not None and ma.S().get("busy"))
    except Exception:                                   # noqa: BLE001  no AMV maker here, or its state not set up yet
        return False


def clip_film_running() -> bool:
    """One of the person's own clip films is being planned or built here: the maker's job, or the song maker's run (NEXT-WORKER 76)."""
    job = STATE.get("job")
    if job and job["proc"].poll() is None:
        return True
    try:
        ms = _song_mod()
        proc = ms.S().get("proc") if ms is not None else None
    except Exception:                                   # noqa: BLE001  no song maker here, or its state not set up yet
        proc = None
    if proc is None and _amv_running():
        return True
    return proc is not None and proc.poll() is None


def clip_room_problem() -> str | None:
    """The plain sentence when a clip film may not start now: a site film is being made AND the graphics card has too little free memory
    for both (tools/gpu_room.py; a card that cannot be read does not block). None = it may start."""
    node = STATE.get("node")
    try:
        rendering = node is not None and node.status().get("phase") == "rendering"
    except Exception:                                   # noqa: BLE001  cannot tell: do not block the person's own film
        rendering = False
    gr = _gpu_room()
    return gr.room_problem("clip_film", rendering, gr.free_mb() if rendering else None)


def node_render_kwargs(settings_path, work: Path) -> dict:
    """The keyword arguments that give the node loop a real renderer, or ONLY the reason it has none (tools/ryagram_node_render.py). Never raises."""
    try:
        if str(HERE) not in sys.path:
            sys.path.insert(0, str(HERE))
        import ryagram_node_render as rr
        nr, problems = rr.make(settings_path, work, other_busy=clip_film_running)
    except Exception as e:                              # noqa: BLE001  the type only
        return {"node_cannot_render": "the film-making part could not start (" + type(e).__name__ + ")."}
    if nr is None:
        return {"node_cannot_render": " ".join(problems[:3])}
    return {"node_renderer": nr.renderer, "node_validate": nr.validate, "node_datasets": nr.datasets, "node_engine_commit": nr.engine_commit}


def bind_free_port(engine, recipes, work, out, first: int, questions=None, search=None, activity: bool = True, v2: bool = False, **signin):
    """Start on the asked port, or the next free one (up to 10 more), so a second start does not fail with an error screen."""
    last = None
    for port in range(first, first + 11) if first else (0,):
        try:
            return make_server(engine, recipes, work, out, port, questions=questions, search=search, activity=activity, v2=v2, **signin)
        except OSError as e:
            last = e
    raise SystemExit(f"Could not open a local port ({last}). Close any other Desktop maker window and try again.")


# ---------------------------------------------------------------------------------------------------- where the films and work files go (CONNECT 11-28, RENDERER's item 1)
#: The Windows setup lets the person choose a folder for their films and work files. The choice is written by the setup into RYAGRAM-SETTINGS.json (plain ASCII, non-ASCII letters as \uXXXX) and read HERE,
#: by the app itself: it never goes through the start file or a command line, so no folder name (an & or a ^ or a % or a ! in it, a quote, an accented letter) can split or reinterpret a line.
SETTINGS_SCHEMA = "ryagram.app-folders/0"
SETTINGS_NAME = "RYAGRAM-SETTINGS.json"
FOLDER_MAX_CHARS = 120          # the setup uses the same number: below the folder Ryagram keeps its own deep paths (plans, cut clips) and a film name, so a path never nears Windows' 260
FOLDER_BAD_CHARS = set('<>"|?*') | {chr(i) for i in range(32)}
PROGRAM_DIRS = ("python", "ffmpeg", "ryagram", "tools", "recipes", "docs", "models")      # the uninstaller removes these: a films folder must never sit inside one
FOLDER_FIX = " Run the Ryagram setup again and choose another folder for your films and work files."


def _utf16_len(s: str) -> int:
    return len(s.encode("utf-16-le", "surrogatepass")) // 2


def folder_problem(p, app_root: Path) -> str:
    """'' when p is a folder name Ryagram may use for its files, else the plain sentence saying why not. Looks at the name only; nothing is created."""
    if not isinstance(p, str) or not p.strip():
        return "No folder is named for your films and work files."
    body = p[2:] if re.match(r"^[A-Za-z]:", p) else p
    if any(c in FOLDER_BAD_CHARS for c in body) or (os.name == "nt" and ":" in body):
        return "The folder chosen for your films and work files has a character that Windows does not allow in a folder name."
    if _utf16_len(p) > FOLDER_MAX_CHARS + len("\\films"):          # FOLDER_MAX_CHARS is the folder the person picks; the films and work folders are one step below it
        return f"The folder chosen for your films and work files has too long a name (the most is {FOLDER_MAX_CHARS} letters in the folder you choose)."
    if os.name == "nt":
        if not re.match(r"^[A-Za-z]:[\\/]", p) or p.startswith(("\\\\", "//")):
            return "The folder chosen for your films and work files is not a full folder name on a drive inside this computer."
    elif not os.path.isabs(p):
        return "The folder chosen for your films and work files is not a full folder name."
    parts = re.split(r"[\\/]", p)
    if ".." in parts:
        return "The folder chosen for your films and work files may not use .. in its name."
    if os.name == "nt" and any(x and (x.endswith(".") or x.endswith(" ")) for x in parts):
        return "A folder name cannot end in a dot or a space, so Windows would make a different folder from the one chosen."
    try:
        here = Path(os.path.normpath(p))
        root = Path(os.path.normpath(str(app_root)))
        for d in PROGRAM_DIRS:
            prog = root / d
            if here == prog or prog in here.parents:
                return "The folder chosen for your films and work files is inside one of Ryagram's own program folders, which are removed when Ryagram is uninstalled."
    except (OSError, ValueError):
        return "The folder chosen for your films and work files cannot be used."
    return ""


def chosen_folders(settings: Path, work: Path, out: Path, app_root: Path) -> tuple:
    """(work, out): the folders the setup recorded, or the two given when there is no settings file (a portable folder). An unusable record STOPS the app with a plain sentence; it never falls back to some
    other folder (the person's films must not turn up somewhere they did not choose) and nothing is started."""
    settings = Path(settings)
    if not settings.is_file():
        return Path(work), Path(out)
    try:
        rec = json.loads(settings.read_text(encoding="utf-8"))
        ok = isinstance(rec, dict) and rec.get("schema") == SETTINGS_SCHEMA and isinstance(rec.get("films"), str) and isinstance(rec.get("work"), str)
    except (OSError, ValueError):
        ok = False
    if not ok:
        raise SystemExit("Ryagram cannot read where your films and work files should go (the file " + SETTINGS_NAME + " is damaged)." + FOLDER_FIX)
    for p in (rec["films"], rec["work"]):                           # every name is judged BEFORE any folder is made, so a refusal leaves nothing behind
        why = folder_problem(p, app_root)
        if why:
            raise SystemExit(why + FOLDER_FIX)
    f_, w_ = Path(os.path.normpath(rec["films"])), Path(os.path.normpath(rec["work"]))
    if f_ == w_ or f_ in w_.parents or w_ in f_.parents:
        raise SystemExit("The films folder and the work folder must be two different folders, neither inside the other." + FOLDER_FIX)
    got = []
    for what, d in (("films", f_), ("work", w_)):
        try:
            d.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryFile(dir=d):
                pass
        except OSError as e:
            raise SystemExit(f"Ryagram cannot save into the {what} folder you chose ({d}): {e.strerror or type(e).__name__}." + FOLDER_FIX) from None
        got.append(d)
    return got[1], got[0]


def _say(text: str) -> None:
    """print() that never fails on a letter the console cannot show (a folder name may hold any letter)"""
    enc = getattr(sys.stdout, "encoding", None) or "ascii"
    print(text.encode(enc, "replace").decode(enc), flush=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Desktop maker (internal prototype): ENGINE's local film build behind a one-page screen. Local only.")
    ap.add_argument("--engine", help="the Ryagram folder that has ryagram/local (default: the one this script sits in)")
    ap.add_argument("--recipes", help="a folder of recipe .json files (default: the recipes folder inside the Ryagram folder)")
    ap.add_argument("--work-dir", default=str(Path.home() / "Desktop maker" / "work"), help="where the index, cut clips and TEMP go (choose the drive with room)")
    ap.add_argument("--out-dir", default=str(Path.home() / "Desktop maker" / "films"), help="where the MP4 and its receipt go")
    ap.add_argument("--port", type=int, default=8765, help="0 picks any free port")
    ap.add_argument("--search", action="append", default=[], help="a folder to look in for a file you drop onto a slot (repeat for more; default: Videos, Downloads, Desktop and Documents)")
    ap.add_argument("--questions", help="a text file with one question for each line, asked after a build (default: the ten first-run questions)")
    ap.add_argument("--v2", action="store_true", help="TEST: show the pictures-and-rules section (images as inputs, the every-time-a-word-is-said rule); off by default")
    ap.add_argument("--song", action="store_true", help="TEST: serve the song page (a line sung to your music, words from your own videos); off by default")
    ap.add_argument("--voice-match", action="store_true", help="TEST (Beta, Ryan-only first): serve the Voice Match page (how alike two recordings sound; needs the voice model file); off by default")
    ap.add_argument("--karaoke-line", action="store_true", help="TEST (Beta, Ryan-only first): add the Voice Match game to Game night (a character clip, a player does the line on the phone, a score and replay; needs --karaoke and the voice model file); off by default")
    ap.add_argument("--karaoke", action="store_true", help="TEST (Beta, Ryan-only first): serve the Karaoke page (how close a sung recording was to a song's tune and timing); off by default")
    ap.add_argument("--karaoke-voicefx", action="store_true", help="TEST (Beta, Ryan-only first): add the voice effects control to the Karaoke page (tune, echo, reverb, chipmunk, deep; needs --karaoke and the effects engine file); off by default")
    ap.add_argument("--edit", action="store_true", help="TEST: serve the edit page (reorder, trim, slides, pictures, captions, text, then render); off by default")
    ap.add_argument("--live", action="store_true", help="TEST: serve the live editor page (the same editor as the website, offline, on your own videos); needs --edit; off by default")
    ap.add_argument("--data", action="store_true", help="TEST: accept download plans from your AI (each waits for your press; needs the computer signed in); off by default")
    ap.add_argument("--amv", action="store_true", help="TEST (Beta): the third mode, Make an AMV (cuts your own videos to your own music); off by default")
    ap.add_argument("--song-forge", action="store_true", help="TEST, with --song: build a word nobody says from the sounds of words your videos do say, when the alignment model is on this PC (it is never downloaded by the maker)")
    ap.add_argument("--no-activity-log", action="store_true", help="start with the local activity log turned off (the page also has a switch)")
    ap.add_argument("--open", action="store_true", help="open the page in this computer's browser once the server is ready")
    ap.add_argument("--support", default="", help="who a person contacts when something goes wrong (plain characters; default: the person or company that gave you this app)")
    ap.add_argument("--site", default=os.environ.get("RYAGRAM_SITE", ""), help="r9, off unless given: the Ryagram site's node address (https://...), to show the Sign in card")
    ap.add_argument("--node-config", default=os.environ.get("RYAGRAM_NODE_CONFIG", ""), help="r9, off unless given, needs --site: a worker-shaped settings file (see tools/ryagram_node_render.py) that lets THIS computer make the signed-in person's own site films; every film goes through the GPU lock; with anything missing the maker says what and takes no jobs")
    ap.add_argument("--node-auto", action="store_true", help="tester builds, needs --site: write the settings for making this person's own site films into the app's own folder at start (tools/node_settings.py) and use them as --node-config would; make() still decides, in words, whether this computer is ready")
    ap.add_argument("--node-allow-c", action="store_true", help="with --node-auto: let the app's OWN folder be on C: (a tester who has only C:); OFF unless a build made with Ryan's word passes it. Anything else on C: is still refused")
    ap.add_argument("--approval-host", action="append", default=[], help="a host the site may send you to, to approve this computer (repeat for more), for example ryagram.com")
    ap.add_argument("--settings", default="", help="the file the Windows setup wrote (RYAGRAM-SETTINGS.json): where the films and the work files go, as the person chose. When it exists it replaces --work-dir and --out-dir; the folder names are read here, never passed on a command line")
    a = ap.parse_args(argv)
    if a.support and not SUPPORT_OK.match(a.support):
        sys.exit("--support: use letters, digits, spaces and . , @ : / _ - only (it is shown on the page).")
    STATE["support"] = a.support or SUPPORT_DEFAULT
    engine = Path(a.engine) if a.engine else find_engine()
    if not engine:
        raise SystemExit("I cannot find the Ryagram folder (it has a folder named ryagram, with a folder named local inside it). Keep this tool inside it, or start with --engine <that folder>.")
    recipes = Path(a.recipes) if a.recipes else engine / "recipes"
    if not recipes.is_dir() or not list(recipes.glob("*.json")):
        raise SystemExit(f"There are no recipe files (.json) in {recipes}. Put a recipe there, or start with --recipes <a folder that has one>.")
    work_dir, out_dir = Path(a.work_dir), Path(a.out_dir)
    if a.settings:
        work_dir, out_dir = chosen_folders(Path(a.settings), work_dir, out_dir, engine)          # an unusable record stops here, in plain words, before anything is started
    try:
        if a.node_auto and a.site and not a.node_config:
            a.node_config = _node_auto_settings(a.node_allow_c)
        node_kw = node_render_kwargs(a.node_config, work_dir) if (a.node_config and a.site) else {}
        srv = bind_free_port(engine, recipes, work_dir, out_dir, a.port, Path(a.questions) if a.questions else None, a.search or None, activity=not a.no_activity_log, site=a.site or None, approval_hosts=a.approval_host, **node_kw, v2=a.v2 or os.environ.get("RYAGRAM_MAKER_V2") == "1")
    except ModuleNotFoundError as e:
        raise SystemExit(f"A part of Python that the maker needs is missing ({e.name}). Most likely the speech add-on is not installed. "
                         + ADDON_STEP)
    if a.song or os.environ.get("RYAGRAM_MAKER_SONG") == "1":
        STATE["song_on"] = True
        STATE["song_forge"] = bool(a.song_forge or os.environ.get("RYAGRAM_MAKER_SONG_FORGE") == "1")
        _tools_on_path()
        import maker_song  # noqa: PLC0415
        maker_song.attach(sys.modules[__name__])
    if a.amv or os.environ.get("RYAGRAM_MAKER_AMV") == "1":
        STATE["amv_on"] = True
        _tools_on_path()
        import maker_amv  # noqa: PLC0415
        maker_amv.attach(sys.modules[__name__])
    if a.voice_match or os.environ.get("RYAGRAM_MAKER_VOICEMATCH") == "1":
        STATE["vm_on"] = True
        _tools_on_path()
        import maker_voicematch  # noqa: PLC0415
        maker_voicematch.enable()
    if a.karaoke or os.environ.get("RYAGRAM_MAKER_KARAOKE") == "1":
        STATE["kar_on"] = True
        _tools_on_path()
        import maker_karaoke  # noqa: PLC0415
        maker_karaoke.enable()
        if a.karaoke_line or os.environ.get("RYAGRAM_MAKER_KARAOKE_LINE") == "1":     # GAMES 12-15: the Voice Match game, its own switch, default off; only counts while Karaoke is on
            STATE["line_on"] = True
            maker_karaoke.enable_line()
        if a.karaoke_voicefx or os.environ.get("RYAGRAM_MAKER_KARAOKE_VOICEFX") == "1":     # FACES 12-09: its own switch, default off; only counts while Karaoke is on
            maker_karaoke.enable_voicefx()
    if a.edit or os.environ.get("RYAGRAM_MAKER_EDIT") == "1":
        STATE["edit_on"] = True
        _tools_on_path()
        import maker_edit  # noqa: PLC0415
        maker_edit.attach(sys.modules[__name__])
    if a.data or os.environ.get("RYAGRAM_MAKER_DATA") == "1":
        STATE["data_on"] = True
    if a.live or os.environ.get("RYAGRAM_MAKER_LIVE") == "1":
        if not STATE.get("edit_on"):
            raise SystemExit("--live needs --edit (the live editor writes the same edit list the edit page builds from).")
        STATE["live_on"] = True
        _tools_on_path()
        import maker_live  # noqa: PLC0415
        maker_live.attach(sys.modules[__name__])
    url = f"http://127.0.0.1:{STATE['port']}/?t={STATE['token']}"
    print("Desktop maker is running on this computer only.", flush=True)
    print(f"Open  {url}", flush=True)
    _say(f"Your films are saved in: {STATE['out']}")
    _say(f"Work files (kept so the next film is quicker) are in: {STATE['work']}")
    mroot = os.environ.get("RYAGRAM_MODEL_DIR")
    if mroot:
        have = models_present(mroot)
        _say(f"Listening model folder: {mroot} ({'found: ' + ', '.join(model_label(m) for m in have) if have else 'no model there yet: use the Download button on the page'})")
    print("Leave this window open while you use it. Close it, or press Ctrl+C, to stop.", flush=True)
    print("If the page does not look right or a button does nothing, copy the address above into Microsoft Edge or Google Chrome.", flush=True)
    if a.open:
        import webbrowser
        threading.Timer(0.4, webbrowser.open, args=(url,)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        act("session_end")
    return 0


if __name__ == "__main__":
    sys.exit(main())
