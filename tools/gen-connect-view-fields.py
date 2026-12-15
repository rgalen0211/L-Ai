"""Writes supabase/functions/connect-core/view_fields_data.ts: ENGINE's own answers (ryagram/maprace/viewfields.py) for every dataset the connector's catalog records name
(supabase/functions/_shared/dataset-info.json), so the connector can offer a view, a place level and "1 dot = N", and refuse the ones the engine refuses, in the engine's own plain
sentences (Ryan 12-14; ENGINE's paper proposals/ENGINE-VIEW-FIELDS-1214.md). Nothing here decides anything: every ok, every sentence and every clip field is the engine's, asked once per dataset.

    py -B tools/gen-connect-view-fields.py --engine <Ryagram worktree> --commit <sha> --scratch <folder>          writes the file
    py -B tools/gen-connect-view-fields.py --engine <...> --commit <sha> --scratch <folder> --check              exits 1 if the engine's answers differ from the committed file

The engine is read from a COMMIT (git archive of its ryagram folder into <folder>/engine-<sha>, reused when it is already there), never the working tree: another session may be editing it, and the same
commit gives the same file on any machine. Nothing is ever deleted by this tool.

The shape of each dataset's entry is the SHAPE GEO's builder carries (geo-builder-flow-1214, supabase/functions/_shared/view_fields_data.ts: views, levels, dots, limits, states), so the two can be
joined later; it has four extra keys that the connector needs to ASK THE ENGINE'S QUESTIONS ITSELF for any state or level, with no engine here:
  geography                 the engine's geography id (the word "map" means the world map for country data and the US map for the rest)
  views.state.none_why      the answer when no state is named; views.state.other_why the answer for any other state than the one a Texas-only dataset can show
  levels.support            the engine's level_support answer for each level (GEO's levels.choices is the same answer cut down to "can this data draw it"); levels.refusals the engine's place_levels refusals
GRID: the header holds a digest of the engine's answers over a fixed grid (every dataset in the file, every view, every level, several states, several dot numbers, several story-field values). The test
(tests/connect-view-fields.test.mjs) asks the connector's own TypeScript the same questions and must get the same digest, so the TypeScript can never drift from the engine's Python unseen.
"""
import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "supabase", "functions", "connect-core", "view_fields_data.ts")
INFO = os.path.join(ROOT, "supabase", "functions", "_shared", "dataset-info.json")

VIEWS = ("globe", "world", "us", "state", "lines")
GRID_LEVELS = (None, "state", "county", "city")
GRID_STATES = (None, "FL", "TX", "ZZ", "fl")
GRID_DOTS = (None, 1, 20000, 1000000, 1000001, 0, -3, 2.5, "5", True)
GRID_EXTENTS = ({"state": "FL"}, {"state": "fl"}, {"state": "Florida"}, {"state": "ZZ"}, {"state": 5}, {"state": None}, "FL", {"state": "FL", "x": 1}, {}, ["FL"])
GRID_LEVEL_RAWS = ("state", "County", " city ", "town", 5, None, True)


def answers(vf, dsid):
    spec = vf._spec(dsid)
    views = {}
    for view in ("globe", "world", "us", "lines"):
        a = vf.view_support(dsid, view)
        views[view] = {"ok": bool(a["ok"]), "why": a["why"], "clip": a["clip"]}
    none = vf.view_support(dsid, "state")
    one = vf.view_support(dsid, "state", state="FL")
    only = ""
    other = ""
    if not one["ok"]:
        tx = vf.view_support(dsid, "state", state="TX")
        if tx["ok"]:
            other = one["why"]
            one, only = tx, "TX"
    views["state"] = {"ok": bool(one["ok"]), "why": one["why"], "clip": None if not one["ok"] else {"kind": "render", "view": "map"}, "only_state": only,
                      "none_why": none["why"], "other_why": other}
    lv = vf.place_levels(dsid)
    levels = {"have": lv["levels"], "drawn": lv["drawn_levels"], "why": lv["why"], "state_version": lv["state_version"], "refusals": lv["refusals"], "choices": {}, "support": {}}
    for level in vf.LEVELS:
        s = vf.level_support(dsid, level)
        levels["support"][level] = {"ok": bool(s["ok"]), "dataset": s["dataset"], "why": s["why"]}
        # a level is offered only when the SAME data draws it on a map: another dataset's figures (a state version) or city figures with no shapes are said, not drawn here
        drawn = bool(s["ok"]) and s["dataset"] == dsid and level in lv["drawn_levels"]
        why = s["why"]
        if s["ok"] and s["dataset"] != dsid:
            why = f"The {level} figures are a separate set of data from this one, so ask for that data to draw them."
        elif s["ok"] and level not in lv["drawn_levels"]:
            why = "City figures have no city shapes on the map, so they can be shown as bars or lines." if level == "city" else why
        levels["choices"][level] = {"ok": drawn, "why": why}
    d = vf.dot_support(dsid)
    dots = {"ok": bool(d["ok"]), "why": d["why"], "counted": d.get("counted", "")}
    return {"geography": str(getattr(spec, "geography_id", "")), "views": views, "levels": levels, "dots": dots}


def canon(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def grid_digest(vf, ids):
    """One digest of the engine's answers over the fixed grid; the connector's TypeScript must produce the same."""
    h = hashlib.sha256()
    n = 0
    for dsid in ids:
        for view in VIEWS:
            for level in GRID_LEVELS:
                for state in GRID_STATES:
                    a = vf.view_support(dsid, view, level=level, state=state)
                    h.update(canon([dsid, "view", view, level, state, bool(a["ok"]), a["why"], a["clip"]]).encode("utf-8"))
                    n += 1
        for dot in GRID_DOTS:
            a = vf.dot_support(dsid, dot)
            h.update(canon([dsid, "dots", dot, bool(a["ok"]), a["why"], a.get("dot_value"), a.get("counted", "")]).encode("utf-8"))
            n += 1
        for lvl in GRID_LEVEL_RAWS:
            a = vf.level_support(dsid, lvl)
            h.update(canon([dsid, "level", lvl, bool(a["ok"]), a["why"], a["dataset"]]).encode("utf-8"))
            n += 1
        a = vf.place_levels(dsid)
        h.update(canon([dsid, "places", a["levels"], a["drawn_levels"], a["state_version"], a["why"], a["refusals"]]).encode("utf-8"))
        n += 1
    for raw in GRID_EXTENTS:
        try:
            r = ["ok", vf.check_extent(raw)]
        except vf.ViewFieldError as exc:
            r = ["no", str(exc)]
        h.update(canon(["extent", raw, r]).encode("utf-8"))
        n += 1
    for raw in GRID_LEVEL_RAWS:
        try:
            r = ["ok", vf.check_level(raw)]
        except vf.ViewFieldError as exc:
            r = ["no", str(exc)]
        h.update(canon(["check_level", raw, r]).encode("utf-8"))
        n += 1
    for raw in GRID_DOTS:
        try:
            r = ["ok", vf.check_dot_value(raw)]
        except vf.ViewFieldError as exc:
            r = ["no", str(exc)]
        h.update(canon(["check_dot", raw, r]).encode("utf-8"))
        n += 1
    return h.hexdigest(), n


def unpack(engine, commit, scratch):
    """The engine's ryagram folder as it is at `commit`, in <scratch>/engine-<sha8>; returns (folder, sha8)."""
    sha8 = subprocess.run(["git", "-C", engine, "rev-parse", "--short=8", commit], capture_output=True, text=True).stdout.strip()
    if not sha8:
        sys.exit("no such commit in the engine worktree: " + commit)
    dest = os.path.join(scratch, "engine-" + sha8)
    if not os.path.exists(os.path.join(dest, "ryagram", "maprace", "viewfields.py")):
        r = subprocess.run(["git", "-C", engine, "archive", commit, "ryagram"], capture_output=True)
        if r.returncode != 0:
            sys.exit("git archive failed: " + r.stderr.decode("utf-8", "replace")[-300:])
        os.makedirs(dest, exist_ok=True)
        with tarfile.open(fileobj=io.BytesIO(r.stdout)) as tf:
            tf.extractall(dest, filter="data")
    return dest, sha8


def build(engine, commit, scratch):
    folder, head = unpack(engine, commit, scratch)
    sys.path.insert(0, folder)
    from ryagram.maprace import viewfields as vf  # noqa: E402  ENGINE's own module, read from its commit
    src = os.path.join(folder, "ryagram", "maprace", "viewfields.py")
    sha = hashlib.sha256(open(src, "rb").read().replace(b"\r\n", b"\n")).hexdigest()
    wanted = sorted(d["id"] for d in json.load(open(INFO, encoding="utf-8"))["datasets"])
    ids = [i for i in wanted if vf.place_levels(i)["ok"]]
    unknown = [i for i in wanted if i not in ids]
    data = {dsid: answers(vf, dsid) for dsid in ids}
    states = [[usps, name] for _fips, (usps, name) in sorted(vf.STATES.items(), key=lambda kv: kv[1][1])]
    limits = {"dot_value_max": vf.DOT_VALUE_MAX, "dots_total_max": vf.DOTS_TOTAL_MAX}
    digest, n = grid_digest(vf, ids)
    body = json.dumps({"datasets": data, "states": states, "limits": limits}, indent=1, sort_keys=True, ensure_ascii=True)
    return ("// GENERATED by tools/gen-connect-view-fields.py, do not edit. ENGINE's own answers (ryagram/maprace/viewfields.py) for each dataset the connector's records name.\n"
            f"// Engine head {head}, viewfields.py sha256 {sha} (LF). Paper: Ryagram-logs/proposals/ENGINE-VIEW-FIELDS-1214.md.\n"
            f"// Grid digest {digest} over {n} answers (tests/connect-view-fields.test.mjs asks the TypeScript the same questions and must get it). Datasets the engine does not know at that head: {len(unknown)}.\n"
            "export const VIEW_FIELDS: any = " + body + ";\n"
            f"export const VIEW_FIELDS_UNKNOWN: string[] = {json.dumps(unknown)};\n"), unknown


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    text, unknown = build(os.path.abspath(a.engine), a.commit, os.path.abspath(a.scratch))
    if a.check:
        # the answers, not the header: a new engine head or a changed comment in viewfields.py that leaves every answer the same is not drift
        have = open(OUT, encoding="utf-8").read().replace("\r\n", "\n") if os.path.exists(OUT) else ""
        body = lambda t: t[t.find("export const VIEW_FIELDS"):]
        same = bool(have) and body(have) == body(text)
        if not same:
            print("view_fields_data.ts differs from the engine's answers: run tools/gen-connect-view-fields.py --engine <worktree> and review the diff", file=sys.stderr)
        sys.exit(0 if same else 1)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("wrote", os.path.relpath(OUT, ROOT), len(text), "bytes;", "unknown to the engine:", len(unknown))


if __name__ == "__main__":
    main()
