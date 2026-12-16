"""Calibrate for free renders, the labelling side (FACES 12-15, Ryan's line): a person plays short clips and ticks Correct or Wrong; every label that passes the checks earns progress toward a free render, and the
checked labels go into the calibration set AUTOPILOT started (tools-side format: one json row per clip, `label` correct or wrong, `labelled_by`).

SWITCH: OFF. Every call below that does anything refuses with one plain sentence unless the switch is on (RYAGRAM_CALIBRATE_LABELS=1 in the app's environment: the ONE adapter point is `enabled()`).
What this module does, in plain words:
  * A round is a mix of clips to label and a few CHECK clips whose answer is already known (from Ryan's own ears). The page never says which is which. The answers of a round count only when the person got
    enough of the check clips right; a round that fails earns nothing and counts as a strike. A bank of check clips with only one kind of answer is refused (ticking everything Correct would pass).
  * A tick is taken only after the clip was played for long enough (a speed bump, not proof of a person: a program that drives a browser looks the same).
  * A check clip is not shown again to the same person until the bank has been used up (so the answers cannot be learned).
  * One label from one person is staged. It goes into the calibration set only when AGREE_NEEDED different people, each of whose rounds passed, gave the same label. Two different labels from checked people send the
    clip to a `disputed` file for Ryan's ear and it stays out of the set.
  * Credit: every label of a passing round counts toward a free render (LABELS_PER_RENDER of them). There is NO cap per account for now (Ryan 12-15). The app only keeps and SHOWS the count; the site decides what
    it awards.
Every number marked PLACEHOLDER is for Ryan's yes; none of this is live.
"""
from __future__ import annotations

import hashlib
import html
import json
import math
import os
import random
import time
from pathlib import Path

SWITCH_ENV = "RYAGRAM_CALIBRATE_LABELS"
SCHEMA_LEDGER = "ryagram.label-ledger/0"
ROUND_ITEMS = 12                  # PLACEHOLDER: clips in a round, check clips included
ROUND_CHECKS = 4                  # PLACEHOLDER: how many of them are check clips
CHECK_PASS = 0.75                 # PLACEHOLDER: the share of the check clips that must be right
MIN_LISTEN_S = 1.5                # PLACEHOLDER: a tick is refused sooner than this much play (or 80 percent of a shorter clip)
LISTEN_FRACTION = 0.8
LABELS_PER_RENDER = 10            # PLACEHOLDER: checked labels that make one free render (the site decides what it awards)
AGREE_NEEDED = 2                  # PLACEHOLDER: different checked people who must give a clip the same label before it enters the set
STRIKES_TO_PAUSE = 3              # PLACEHOLDER: failed rounds among the last STRIKE_WINDOW
STRIKE_WINDOW = 5
PAUSE_S = 7 * 24 * 3600           # PLACEHOLDER
ANSWERS = ("heard", "wrong")      # the page's two ticks: Correct, Wrong (the words AUTOPILOT's page already uses)
KINDS = ("both", "speaker")       # both: the named speaker says the phrase; speaker: it is the named speaker (any words)

W_OFF = "Helping label clips is switched off."
W_PAUSED = "Labelling is paused for a while because too many rounds had wrong check answers. It opens again later."
W_NO_BANK = "There are not enough check clips yet: the bank needs known Correct and known Wrong clips."
W_NOTHING = "There are no clips waiting to be labelled right now."
W_FAILED = "Some of the clips with a known answer were not right, so none of this round counts."
W_TOO_FAST = "A clip was ticked before it had been played, so none of this round counts."
W_COUNTED = "This round counts."


class LabelError(Exception):
    """A refusal in one plain sentence."""


def enabled(env=None) -> bool:
    return (env if env is not None else os.environ).get(SWITCH_ENV) == "1"


def _need_on(env=None):
    if not enabled(env):
        raise LabelError(W_OFF)


def _read_jsonl(p) -> list:
    p = Path(p)
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def _write_jsonl(p, rows):
    Path(p).write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def _key(r) -> str:
    return r["id"] + "|" + r["phrase"]


def kind_of(r) -> str:
    k = r.get("kind") or "both"
    if k not in KINDS:
        raise LabelError(f"A clip has a kind that is not one of {', '.join(KINDS)}.")
    return k


def prompt_of(r) -> str:
    who, ph = r.get("speaker") or "the speaker", r.get("phrase") or ""
    return f"Is this {who}?" if kind_of(r) == "speaker" else f"Is this {who} saying \u201c{ph}\u201d?"


# --------------------------------------------------------------------------------------------------- the ledger (one file per person on this computer)
def new_ledger() -> dict:
    return {"schema": SCHEMA_LEDGER, "person": "p-" + hashlib.sha256(os.urandom(16)).hexdigest()[:12], "labels": 0, "rounds": [], "checks_seen": [], "paused_until": 0}


def load_ledger(path) -> dict:
    p = Path(path)
    if p.exists():
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("schema") == SCHEMA_LEDGER:
            return d
    return new_ledger()


def save_ledger(path, led):
    Path(path).write_text(json.dumps(led, indent=1), encoding="utf-8")


def progress(led) -> dict:
    n = int(led.get("labels", 0))
    return {"labels": n, "free_renders": n // LABELS_PER_RENDER, "next_in": LABELS_PER_RENDER - n % LABELS_PER_RENDER}


# --------------------------------------------------------------------------------------------------- the bank of check clips
def check_bank_ok(bank) -> bool:
    ans = {b.get("answer") for b in bank}
    return "heard" in ans and "wrong" in ans and all(b.get("answer") in ANSWERS for b in bank) and len(bank) >= ROUND_CHECKS * 2


def make_round(todo, bank, led, *, seed=None, now=None, env=None) -> dict:
    """A round: ROUND_ITEMS clips, ROUND_CHECKS of them check clips, in an order the page cannot read. Returns the round (with the answers of the checks kept in `_answers`, never put on the page)."""
    _need_on(env)
    now = time.time() if now is None else now
    if now < led.get("paused_until", 0):
        raise LabelError(W_PAUSED)
    if not check_bank_ok(bank):
        raise LabelError(W_NO_BANK)
    mine = {k for r in led.get("rounds", []) for k in r.get("keys", [])}
    waiting = [r for r in todo if r.get("label") is None and _key(r) not in mine and r.get("clip")]
    if not waiting:
        raise LabelError(W_NOTHING)
    rng = random.Random(seed)
    seen = set(led.get("checks_seen", []))
    fresh = [b for b in bank if b["id"] not in seen]
    if len({b["answer"] for b in fresh}) < 2 or len(fresh) < ROUND_CHECKS:
        seen = set()                                      # the bank is used up: start it over
        fresh = list(bank)
    heard = [b for b in fresh if b["answer"] == "heard"]
    wrong = [b for b in fresh if b["answer"] == "wrong"]
    rng.shuffle(heard)
    rng.shuffle(wrong)
    picks = []
    while len(picks) < ROUND_CHECKS and (heard or wrong):
        for pool in ((wrong, heard) if len(picks) % 2 else (heard, wrong)):
            if pool and len(picks) < ROUND_CHECKS:
                picks.append(pool.pop())
    rng.shuffle(waiting)
    items = [dict(w, _check=False) for w in waiting[:ROUND_ITEMS - len(picks)]] + [dict(b, _check=True) for b in picks]
    rng.shuffle(items)
    out = []
    for n, it in enumerate(items, 1):
        tok = hashlib.sha256((str(seed) + str(n) + it["id"] + it.get("phrase", "")).encode()).hexdigest()[:10]
        out.append({"token": tok, "n": n, "clip": it["clip"], "prompt": prompt_of(it), "len_s": float(it.get("len_s") or 0), "_check": it["_check"], "_row": it,
                    "_answer": it.get("answer")})
    return {"person": led["person"], "items": out, "seen_checks": sorted(seen | {b["id"] for b in picks}), "started": now}


def public_view(rnd) -> dict:
    """What the page may know: a token, a clip and a prompt for each. Never which is a check, never an answer."""
    return {"items": [{k: i[k] for k in ("token", "n", "clip", "prompt")} for i in rnd["items"]], "labels_per_render": LABELS_PER_RENDER}


# --------------------------------------------------------------------------------------------------- scoring a round
def score_round(rnd, ticks: dict, played: dict, led, todo_path, staged_path, set_path, disputed_path, *, now=None, env=None) -> dict:
    """ticks: token -> heard/wrong. played: token -> seconds of play the page measured. Every clip must be ticked and played long enough, or nothing counts. A pass moves the labels toward the set."""
    _need_on(env)
    now = time.time() if now is None else now
    items = rnd["items"]
    if set(ticks) != {i["token"] for i in items} or any(v not in ANSWERS for v in ticks.values()):
        raise LabelError("Every clip needs a Correct or a Wrong tick before the round can be sent.")
    for i in items:
        need = MIN_LISTEN_S if not i["len_s"] else min(MIN_LISTEN_S, i["len_s"] * LISTEN_FRACTION)
        if float(played.get(i["token"], 0) or 0) < need:
            return _fail(rnd, led, now, W_TOO_FAST, "too_fast")
    checks = [i for i in items if i["_check"]]
    right = sum(1 for i in checks if ticks[i["token"]] == i["_answer"])
    if right < math.ceil(CHECK_PASS * len(checks)):
        return _fail(rnd, led, now, W_FAILED, "check_failed", right=right, of=len(checks))
    keys = [_key(i["_row"]) for i in items if not i["_check"]]
    staged = _read_jsonl(staged_path)
    for i in items:
        if i["_check"]:
            continue
        staged.append({"key": _key(i["_row"]), "person": rnd["person"], "answer": ticks[i["token"]], "kind": kind_of(i["_row"])})
    _write_jsonl(staged_path, staged)
    led["labels"] = int(led.get("labels", 0)) + len(keys)
    led["checks_seen"] = rnd["seen_checks"]
    led.setdefault("rounds", []).append({"at": now, "ok": True, "keys": keys})
    moved = settle(todo_path, staged_path, set_path, disputed_path)
    return {"ok": True, "words": W_COUNTED, "labels_added": len(keys), "progress": progress(led), "check_right": right, "check_of": len(checks), **moved}


def _fail(rnd, led, now, words, why, **kw):
    led.setdefault("rounds", []).append({"at": now, "ok": False, "keys": []})
    led["checks_seen"] = rnd["seen_checks"]
    recent = led["rounds"][-STRIKE_WINDOW:]
    if sum(1 for r in recent if not r["ok"]) >= STRIKES_TO_PAUSE:
        led["paused_until"] = now + PAUSE_S
    return {"ok": False, "words": words, "why": why, "labels_added": 0, "progress": progress(led), **kw}


def settle(todo_path, staged_path, set_path, disputed_path, *, agree_needed=None) -> dict:
    """Move clips whose checked labels agree into the set (labelled_by says how many people), send disagreements to the disputed file, leave the rest waiting."""
    need = AGREE_NEEDED if agree_needed is None else agree_needed
    todo, staged = _read_jsonl(todo_path), _read_jsonl(staged_path)
    have = _read_jsonl(set_path)
    in_set = {_key(r) for r in have}
    by = {}
    for s in staged:
        by.setdefault(s["key"], {})[s["person"]] = s
    added, disputed, keep = [], [], []
    for r in todo:
        k = _key(r)
        votes = by.get(k, {})
        if k in in_set:
            continue
        answers = {v["answer"] for v in votes.values()}
        if len(answers) > 1:
            disputed.append({**r, "votes": {p: v["answer"] for p, v in votes.items()}})
            continue
        if len(votes) >= need and len(answers) == 1:
            a = answers.pop()
            lab = "correct" if a == "heard" else "wrong"
            row = {k2: v for k2, v in r.items() if k2 not in ("clip", "len_s")}
            if kind_of(r) == "speaker":
                row["speaker_label"] = lab
            else:
                row["label"] = lab
            row["labelled_by"] = f"{len(votes)} checked people (free-render labelling)"
            added.append(row)
            continue
        keep.append(r)
    if added:
        _write_jsonl(set_path, have + added)
    if disputed:
        _write_jsonl(disputed_path, _read_jsonl(disputed_path) + disputed)
    _write_jsonl(todo_path, keep)
    return {"into_set": len(added), "disputed": len(disputed), "waiting": len(keep)}


# --------------------------------------------------------------------------------------------------- the page
def write_page(rnd, folder, *, name="label-round") -> Path:
    """`folder/labels.html`: each clip played and ticked Correct or Wrong, in the style of AUTOPILOT's calibration page. No Mark all. Save sends `<name>.ticks.json` with the ticks and the seconds each clip was played."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    pv = public_view(rnd)
    trs = []
    for it in pv["items"]:
        n = it["n"]
        trs.append(f"<tr data-id=\"{html.escape(it['token'])}\"><td>{n}</td><td>{html.escape(it['prompt'])}</td>"
                   f"<td><video src=\"{html.escape(it['clip'])}\" controls preload=\"none\" width=\"240\"></video></td>"
                   f"<td><label><input type=radio name=\"c{n}\" value=heard disabled> Correct</label><br>"
                   f"<label><input type=radio name=\"c{n}\" value=wrong disabled> Wrong</label></td></tr>")
    page = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Help label clips</title>
<style>body{{font-family:sans-serif;margin:24px;max-width:900px}}table{{border-collapse:collapse}}td,th{{border:1px solid #ccc;padding:6px;vertical-align:top}}
#bar{{position:sticky;top:0;background:#fff;padding:8px 0}}</style></head><body>
<h2>Help label clips</h2>
<p>Play each clip, then tick <b>Correct</b> when it is what the question says, or <b>Wrong</b> when it is not. Some clips have a known answer, so tick what you hear.
Every clip you label in a round that checks out counts toward a free render ({pv['labels_per_render']} labels make one). There is no limit on how many you can do.</p>
<div id="bar"><button id="save" disabled>Save ticks</button> <span id="left"></span></div>
<table><tr><th>#</th><th>Question</th><th>Play</th><th>Tick</th></tr>
{''.join(trs)}</table>
<script>
var st={{}},pl={{}};
function upd(){{var n=0,t=0;document.querySelectorAll("tr[data-id]").forEach(function(r){{t++;if(st[r.dataset.id])n++;}});
document.getElementById("left").textContent=n+" of "+t+" ticked";document.getElementById("save").disabled=(n<t);}}
document.querySelectorAll("tr[data-id]").forEach(function(r){{var id=r.dataset.id,v=r.querySelector("video"),ins=r.querySelectorAll("input"),last=null;
v.addEventListener("timeupdate",function(){{if(!v.paused){{var t=v.currentTime;if(last!==null&&t>last&&t-last<1)pl[id]=(pl[id]||0)+(t-last);last=t;
if(pl[id]>=1.5||v.ended)ins.forEach(function(i){{i.disabled=false;}});}}}});
v.addEventListener("ended",function(){{ins.forEach(function(i){{i.disabled=false;}});}});
v.addEventListener("seeked",function(){{last=null;}});
ins.forEach(function(i){{i.onchange=function(){{st[id]=i.value;upd();}};}});}});upd();
document.getElementById("save").onclick=function(){{var a=document.createElement("a");
a.href=URL.createObjectURL(new Blob([JSON.stringify({{page:{json.dumps(name)},ticks:st,played:pl}},null,1)],{{type:"application/json"}}));
a.download={json.dumps(name + ".ticks.json")};a.click();}};
</script></body></html>"""
    (folder / "labels.html").write_text(page.encode("ascii", "xmlcharrefreplace").decode("ascii"), encoding="utf-8")   # curly quotes and any other non-ASCII become references
    return folder / "labels.html"
