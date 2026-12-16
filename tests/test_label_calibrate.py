"""Calibrate for free renders, the labelling side (FACES 12-15): switch off by default; rounds mix clips to label with check clips of known answer; a round counts only when enough checks are right and every clip was
played; labels are staged and enter AUTOPILOT's calibration set only when enough different checked people agree; credit is counted with no per-account cap. Plain Python, no network, no browser, no real footage:
every clip name, speaker and phrase below is invented.

    py -I -B tests/test_label_calibrate.py          (exit 0 = every check passed)
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import ryagram_label_calibrate as L  # noqa: E402

FAILS = []
ON = {L.SWITCH_ENV: "1"}


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  <- " + str(detail)[:300].encode("ascii", "backslashreplace").decode()))
    if not ok:
        FAILS.append(name)


def refused(fn, *a, **k):
    try:
        fn(*a, **k)
    except L.LabelError as e:
        return str(e)
    except Exception as e:  # noqa: BLE001  a crash is a failed check, never a pass
        return "CRASH " + repr(e)
    return None


def todo_rows(n, kind=None, start=0):
    out = []
    for i in range(start, start + n):
        r = {"label": None, "phrase": "invented phrase", "speaker": "Invented Speaker", "id": f"rec{i:04d}@{1000 + i}", "file": f"f{i}.mp4", "date": "2018-05-04", "said_at_s": 1.0 + i,
             "turn_score": 0.6, "why_not_used": "invented", "clip": f"clips/t{i:04d}.mp4", "len_s": 4.0}
        if kind:
            r["kind"] = kind
        out.append(r)
    return out


def bank_rows(n_heard=6, n_wrong=6):
    b = [{"id": f"gold-h{i}", "phrase": "invented phrase", "speaker": "Invented Speaker", "clip": f"clips/gh{i}.mp4", "len_s": 4.0, "answer": "heard"} for i in range(n_heard)]
    b += [{"id": f"gold-w{i}", "phrase": "invented phrase", "speaker": "Other Voice", "clip": f"clips/gw{i}.mp4", "len_s": 4.0, "answer": "wrong"} for i in range(n_wrong)]
    return b


def answer(rnd, label="heard", checks_right=True, played=9.0):
    ticks, pl = {}, {}
    for i in rnd["items"]:
        ticks[i["token"]] = (i["_answer"] if checks_right else ("wrong" if i["_answer"] == "heard" else "heard")) if i["_check"] else label
        pl[i["token"]] = played
    return ticks, pl


def run(tmp):
    tmp = Path(tmp)
    todo_p, staged_p, set_p, disp_p, led_p = (tmp / n for n in ("todo.jsonl", "staged.jsonl", "set.jsonl", "disputed.jsonl", "ledger.json"))
    L._write_jsonl(todo_p, todo_rows(40))
    todo = lambda: L._read_jsonl(todo_p)  # noqa: E731
    bank = bank_rows()

    # ---- (1) the switch is off by default: nothing runs, one plain sentence
    led = L.new_ledger()
    check("L1 off by default: enabled() is False with no setting", L.enabled({}) is False and L.enabled({L.SWITCH_ENV: "0"}) is False and L.enabled({L.SWITCH_ENV: "true"}) is False, None)
    check("L1 a round is refused while the switch is off, in the house sentence", refused(L.make_round, todo(), bank, led, seed=1, env={}) == L.W_OFF, None)
    r0 = L.make_round(todo(), bank, led, seed=1, env=ON)
    t0, p0 = answer(r0)
    check("L1 scoring a round is refused while the switch is off, and writes nothing", refused(L.score_round, r0, t0, p0, led, todo_p, staged_p, set_p, disp_p, env={}) == L.W_OFF
          and not staged_p.exists() and not set_p.exists(), None)

    # ---- (2) the bank of check clips
    check("L2 a bank with only Correct answers is refused (ticking everything Correct would pass)", refused(L.make_round, todo(), bank_rows(8, 0), led, seed=1, env=ON) == L.W_NO_BANK, None)
    check("L2 a bank with only Wrong answers is refused", refused(L.make_round, todo(), bank_rows(0, 8), led, seed=1, env=ON) == L.W_NO_BANK, None)
    check("L2 a bank that is too small is refused", refused(L.make_round, todo(), bank_rows(2, 2), led, seed=1, env=ON) == L.W_NO_BANK, None)
    check("L2 a bank with an answer that is neither is refused", refused(L.make_round, todo(), bank + [{"id": "x", "clip": "c", "answer": "maybe"}], led, seed=1, env=ON) == L.W_NO_BANK, None)
    check("L2 nothing waiting to be labelled: a plain sentence", refused(L.make_round, [], bank, led, seed=1, env=ON) == L.W_NOTHING, None)

    # ---- (3) the round
    rnd = L.make_round(todo(), bank, led, seed=2, env=ON)
    items = rnd["items"]
    chk = [i for i in items if i["_check"]]
    check("L3 a round has the set number of clips and check clips", len(items) == L.ROUND_ITEMS and len(chk) == L.ROUND_CHECKS, (len(items), len(chk)))
    check("L3 the checks include both a known Correct and a known Wrong", {i["_answer"] for i in chk} == {"heard", "wrong"}, None)
    pv = L.public_view(rnd)
    flat = json.dumps(pv)
    check("L3 the page's view holds only a token, a number, a clip and a question for each clip", all(set(i) == {"token", "n", "clip", "prompt"} for i in pv["items"]), pv["items"][0])
    check("L3 the page's view names no answer and no check (the words and the gold ids are absent)", "answer" not in flat and "_check" not in flat and "gold" not in flat and "heard" not in flat, flat[:200])
    check("L3 the tokens are all different", len({i["token"] for i in items}) == len(items), None)
    check("L3 the check clips are not sitting together at the front or the back (the order is mixed)", len({tuple(i["_check"] for i in L.make_round(todo(), bank, L.new_ledger(), seed=s, env=ON)["items"]) for s in range(10)}) > 3, None)

    # ---- (4) a round that checks out counts; a round that does not, does not
    t, p = answer(rnd)
    res = L.score_round(rnd, t, p, led, todo_p, staged_p, set_p, disp_p, env=ON)
    n_new = L.ROUND_ITEMS - L.ROUND_CHECKS
    check("L4 a round with every check right counts and adds one label per clip to label", res["ok"] and res["labels_added"] == n_new and led["labels"] == n_new, res)
    check("L4 check clips earn nothing and are never staged", all(not s["key"].startswith("gold") for s in L._read_jsonl(staged_p)) and len(L._read_jsonl(staged_p)) == n_new, None)
    led2 = L.new_ledger()
    rb = L.make_round(todo(), bank, led2, seed=3, env=ON)
    tb, pb = answer(rb, checks_right=False)
    before = len(L._read_jsonl(staged_p))
    res = L.score_round(rb, tb, pb, led2, todo_p, staged_p, set_p, disp_p, env=ON)
    check("L4 a round whose checks are wrong earns nothing, stages nothing and says why", (not res["ok"]) and res["labels_added"] == 0 and led2["labels"] == 0 and len(L._read_jsonl(staged_p)) == before
          and res["words"] == L.W_FAILED, res)
    rc = L.make_round(todo(), bank, L.new_ledger(), seed=4, env=ON)
    for lab in ("heard", "wrong"):
        tc, pc = {i["token"]: lab for i in rc["items"]}, {i["token"]: 9.0 for i in rc["items"]}
        lc = L.new_ledger()
        res = L.score_round(rc, tc, pc, lc, todo_p, staged_p, set_p, disp_p, env=ON)
        check(f"L4 ticking every clip '{lab}' without hearing them fails the checks (the bank holds both answers)", not res["ok"] and lc["labels"] == 0, res)

    # ---- (5) the speed bump and the full tick list
    rd = L.make_round(todo(), bank, L.new_ledger(), seed=5, env=ON)
    td, pd = answer(rd)
    ld = L.new_ledger()
    slow = dict(pd)
    slow[rd["items"][0]["token"]] = 0.2
    res = L.score_round(rd, td, slow, ld, todo_p, staged_p, set_p, disp_p, env=ON)
    check("L5 a clip ticked before it was played long enough sinks the round", (not res["ok"]) and res["why"] == "too_fast" and res["words"] == L.W_TOO_FAST and ld["labels"] == 0, res)
    check("L5 a missing tick is refused with a sentence", "Every clip needs" in (refused(L.score_round, rd, {k: v for k, v in list(td.items())[1:]}, pd, ld, todo_p, staged_p, set_p, disp_p, env=ON) or ""), None)
    check("L5 a tick that is neither Correct nor Wrong is refused", "Every clip needs" in (refused(L.score_round, rd, dict(td, **{rd["items"][0]["token"]: "maybe"}), pd, ld, todo_p, staged_p, set_p, disp_p, env=ON) or ""), None)
    check("L5 a tick for a token this round never had is refused", "Every clip needs" in (refused(L.score_round, rd, dict(td, zzz="heard"), pd, ld, todo_p, staged_p, set_p, disp_p, env=ON) or ""), None)
    short = L.make_round([dict(r, len_s=1.0) for r in todo()], bank, L.new_ledger(), seed=6, env=ON)
    ts, ps = answer(short, played=0.85)
    res = L.score_round(short, ts, ps, L.new_ledger(), todo_p, staged_p, set_p, disp_p, env=ON)
    check("L5 a clip shorter than the speed bump needs only most of its own length (0.85 s of a 1 s clip passes, the check clips being 4 s fail it)", (not res["ok"]) and res["why"] == "too_fast", res)

    # ---- (6) strikes and the pause
    L._write_jsonl(todo_p, todo_rows(400))                  # plenty waiting, so these sections do not depend on how many clips earlier rounds settled
    base = 10_000.0
    ls = L.new_ledger()
    for k in range(L.STRIKES_TO_PAUSE):
        rs = L.make_round(todo(), bank, ls, seed=10 + k, now=base + k, env=ON)
        tt, pp = answer(rs, checks_right=False)
        L.score_round(rs, tt, pp, ls, todo_p, staged_p, set_p, disp_p, now=base + k, env=ON)
    check("L6 three failed rounds pause the person and a new round says so", refused(L.make_round, todo(), bank, ls, seed=20, now=base + 100, env=ON) == L.W_PAUSED, ls)
    check("L6 the pause ends", refused(L.make_round, todo(), bank, ls, seed=21, now=base + L.PAUSE_S + 100, env=ON) is None, None)
    lp = L.new_ledger()
    for k, ok in enumerate((False, True, True, False, True, True, False, True)):
        rs = L.make_round(todo(), bank, lp, seed=30 + k, now=base + k, env=ON)
        tt, pp = answer(rs, checks_right=ok)
        L.score_round(rs, tt, pp, lp, todo_p, staged_p, set_p, disp_p, now=base + k, env=ON)
    check("L6 failures spread out among passes (fewer than the pause count inside the window) do not pause", lp["paused_until"] == 0, lp)

    # ---- (7) check clips are not shown again until the bank is used up
    L._write_jsonl(todo_p, todo_rows(400))
    lg = L.new_ledger()
    first = L.make_round(todo(), bank, lg, seed=40, env=ON)
    tg, pg = answer(first)
    L.score_round(first, tg, pg, lg, todo_p, staged_p, set_p, disp_p, env=ON)
    second = L.make_round(todo(), bank, lg, seed=41, env=ON)
    a = {i["_row"]["id"] for i in first["items"] if i["_check"]}
    b = {i["_row"]["id"] for i in second["items"] if i["_check"]}
    check("L7 the second round's check clips are all new to this person", not (a & b), (a, b))
    tg, pg = answer(second)
    L.score_round(second, tg, pg, lg, todo_p, staged_p, set_p, disp_p, env=ON)
    third = L.make_round(todo(), bank, lg, seed=42, env=ON)
    check("L7 when the bank is used up it starts over and still has both answers", {i["_answer"] for i in third["items"] if i["_check"]} == {"heard", "wrong"}, None)
    mine = {k for r in lg["rounds"] for k in r["keys"]}
    check("L7 a clip this person already labelled is not offered to them again", not mine & {L._key(i["_row"]) for i in third["items"] if not i["_check"]}, None)

    # ---- (8) many rounds: no per-account cap, the count keeps rising
    for f in (todo_p, staged_p, set_p, disp_p):
        if f.exists():
            f.unlink()
    L._write_jsonl(todo_p, todo_rows(400))
    lm = L.new_ledger()
    for k in range(40):
        rm = L.make_round(todo(), bank, lm, seed=100 + k, now=20_000.0 + k, env=ON)
        tm, pm = answer(rm)
        res = L.score_round(rm, tm, pm, lm, todo_p, staged_p, set_p, disp_p, now=20_000.0 + k, env=ON)
        if not res["ok"]:
            break
    check("L8 forty passing rounds add 320 labels and 32 free renders with no stop on the way", lm["labels"] == 40 * n_new and L.progress(lm)["free_renders"] == 32 and lm["paused_until"] == 0, lm["labels"])
    check("L8 the progress words are numbers only: labels, free renders, labels to the next", L.progress({"labels": 13}) == {"labels": 13, "free_renders": 1, "next_in": 7}, None)

    # ---- (9) the set: agreement of different checked people, a dispute, the format
    for f in (todo_p, staged_p, set_p, disp_p):
        if f.exists():
            f.unlink()
    rows = todo_rows(8)
    L._write_jsonl(todo_p, rows)
    pa, pb2 = L.new_ledger(), L.new_ledger()
    ra = L.make_round(todo(), bank, pa, seed=50, env=ON)
    ta, pla = answer(ra, "heard")
    res_a = L.score_round(ra, ta, pla, pa, todo_p, staged_p, set_p, disp_p, env=ON)
    check("L9 one checked person alone does not put anything in the set", res_a["into_set"] == 0 and not set_p.exists() and len(todo()) == 8, res_a)
    rb2 = L.make_round(todo(), bank, pb2, seed=51, env=ON)
    tb2, plb2 = answer(rb2, "heard")
    res_b = L.score_round(rb2, tb2, plb2, pb2, todo_p, staged_p, set_p, disp_p, env=ON)
    got = L._read_jsonl(set_p)
    check("L9 a second different checked person who agrees moves the clips into the set as correct", res_b["into_set"] == 8 and len(got) == 8 and all(g["label"] == "correct" for g in got) and todo() == [], res_b)
    check("L9 a set row keeps AUTOPILOT's fields and drops the page-only ones", all(set(["label", "labelled_by", "phrase", "speaker", "id", "file", "date", "said_at_s", "turn_score"]) <= set(g) and "clip" not in g
          and "len_s" not in g for g in got), got[0])
    L._write_jsonl(todo_p, todo_rows(8, start=100))
    for f in (staged_p, set_p, disp_p):
        if f.exists():
            f.unlink()
    pc1, pc2 = L.new_ledger(), L.new_ledger()
    r1 = L.make_round(todo(), bank, pc1, seed=60, env=ON)
    t1, p1 = answer(r1, "heard")
    L.score_round(r1, t1, p1, pc1, todo_p, staged_p, set_p, disp_p, env=ON)
    r2 = L.make_round(todo(), bank, pc2, seed=61, env=ON)
    t2, p2 = answer(r2, "wrong")
    res = L.score_round(r2, t2, p2, pc2, todo_p, staged_p, set_p, disp_p, env=ON)
    d = L._read_jsonl(disp_p)
    check("L9 two checked people who disagree send the clip to the disputed file, not the set", res["disputed"] == 8 and len(d) == 8 and not set_p.exists() and todo() == [], res)
    check("L9 a disputed row says who voted what, by anonymous id", all(set(x["votes"].values()) == {"heard", "wrong"} and all(k.startswith("p-") for k in x["votes"]) for x in d), d[0])
    L._write_jsonl(todo_p, todo_rows(8, start=200))
    for f in (staged_p, set_p, disp_p):
        if f.exists():
            f.unlink()
    pf, pg2 = L.new_ledger(), L.new_ledger()
    rf = L.make_round(todo(), bank, pf, seed=70, env=ON)
    tf, plf = answer(rf, "wrong", checks_right=False)
    L.score_round(rf, tf, plf, pf, todo_p, staged_p, set_p, disp_p, env=ON)
    check("L9 a failed round stages no vote at all", not staged_p.exists() or L._read_jsonl(staged_p) == [], None)
    check("L9 the person's own ledger file keeps the count after a restart", (lambda: (L.save_ledger(led_p, pa), L.load_ledger(led_p)["labels"] == pa["labels"])[1])(), None)

    # ---- (10) a speaker-only question
    L._write_jsonl(todo_p, todo_rows(8, kind="speaker", start=300))
    for f in (staged_p, set_p, disp_p):
        if f.exists():
            f.unlink()
    q1, q2 = L.new_ledger(), L.new_ledger()
    for lg2, sd in ((q1, 80), (q2, 81)):
        rq = L.make_round(todo(), bank, lg2, seed=sd, env=ON)
        tq, pq = answer(rq, "heard")
        res = L.score_round(rq, tq, pq, lg2, todo_p, staged_p, set_p, disp_p, env=ON)
    got = L._read_jsonl(set_p)
    check("L10 a speaker-only clip is asked as 'Is this <speaker>?' and enters the set as speaker_label, its phrase label left null", got and all(g.get("speaker_label") == "correct" and g.get("label") is None for g in got)
          and L.prompt_of(todo_rows(1, kind="speaker")[0]) == "Is this Invented Speaker?", got[:1])
    check("L10 a clip of any other kind is refused", refused(L.kind_of, {"kind": "mood"}) is not None, None)

    # ---- (11) the page
    rp = L.make_round(todo_rows(20, start=400), bank, L.new_ledger(), seed=90, env=ON)
    pg_path = L.write_page(rp, tmp / "page")
    src = pg_path.read_text(encoding="utf-8")
    check("L11 the page has a Correct and a Wrong for every clip and no Mark all", src.count("value=heard") == L.ROUND_ITEMS and src.count("value=wrong") == L.ROUND_ITEMS and "Mark all" not in src, None)
    check("L11 the page holds no answer of a check clip and no word 'gold' or 'check'", "gold" not in src and "_answer" not in src and "check clip" not in src.lower(), None)
    check("L11 the page says there is no limit and how many labels make a free render", "no limit" in src and f"{L.LABELS_PER_RENDER} labels make one" in src, None)
    check("L11 the page is ASCII", all(ord(c) < 128 for c in src), None)
    check("L11 the ticks stay off until the clip was played (the radio buttons start disabled) and Save needs every tick", src.count(" disabled>") >= L.ROUND_ITEMS * 2 and "disabled=(n<t)" in src, None)
    check("L11 the page writes no markup from a string (no innerHTML)", "innerHTML" not in src, None)
    q = re.findall(r'src="([^"]+)"', src)
    check("L11 every clip address is a plain relative path", all(not s.startswith(("http", "/", "file")) for s in q) and len(q) == L.ROUND_ITEMS, q[:3])


def main():
    with tempfile.TemporaryDirectory() as tmp:
        run(tmp)
    if FAILS:
        print("FAILED: " + ", ".join(FAILS))
        return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
