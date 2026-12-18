"""Writes supabase/functions/_shared/view_fields_data.ts: ENGINE's own answers (ryagram/maprace/viewfields.py) for every dataset a person may be shown, so the new builder's
screen 3 can grey out a view, a place level or "1 dot = N" with the engine's plain sentence, and put the engine's exact clip fields in the story (Ryan 12-14; ENGINE's paper
proposals/ENGINE-VIEW-FIELDS-1214.md). Nothing here decides anything: every ok, every sentence and every clip field is the engine's, asked once per dataset,
and once for each shape an uploaded spreadsheet can have (US states, US counties: "uploads", Ryan 12-15).

    py -I -B tools/gen-view-fields.py --engine <Ryagram worktree with ryagram/maprace/viewfields.py>          writes the file
    py -I -B tools/gen-view-fields.py --engine <...> --check                                                exits 1 if the engine's answers differ from the committed file (the header's engine head is not compared)

SERVER ONLY, like catalog_data.ts: the guided-builder function's describe answer carries one dataset's entry; the list itself never goes under assets/.
The ids are the listable catalog's (node runs guided-builder's catalogFor on catalog_data.ts). The one-state view is asked for Florida (or Texas, for Texas-only data):
the answer for another state is the same rule with that state's name, which the page fills in from the engine's own list of states.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "supabase", "functions", "_shared", "view_fields_data.ts")
IDS_JS = (
    "const { CATALOG } = await import(process.argv[1] + '/supabase/functions/_shared/catalog_data.ts');"
    "const { catalogFor } = await import(process.argv[1] + '/supabase/functions/guided-builder/builder.ts');"
    "console.log(JSON.stringify(catalogFor(CATALOG).map(d => d.id)));"
)


def listed_ids():
    url = "file:///" + ROOT.replace("\\", "/")
    r = subprocess.run(["node", "--input-type=module", "-e", IDS_JS, url], capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
    if r.returncode != 0:
        sys.exit("could not list the catalog: " + r.stderr[-400:])
    return json.loads(r.stdout.strip().splitlines()[-1])


def answers(vf, dsid):
    views = {}
    for view in ("globe", "world", "us", "lines"):
        a = vf.view_support(dsid, view)
        views[view] = {"ok": bool(a["ok"]), "why": a["why"], "clip": a["clip"]}
    one = vf.view_support(dsid, "state", state="FL")
    only = ""
    if not one["ok"]:
        tx = vf.view_support(dsid, "state", state="TX")
        if tx["ok"]:
            one, only = tx, "TX"
    views["state"] = {"ok": bool(one["ok"]), "why": one["why"], "clip": None if not one["ok"] else {"kind": "render", "view": "map"}, "only_state": only}
    lv = vf.place_levels(dsid)
    levels = {"have": lv["levels"], "drawn": lv["drawn_levels"], "why": lv["why"], "state_version": lv["state_version"], "choices": {}}
    for level in vf.LEVELS:
        s = vf.level_support(dsid, level)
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
    return {"views": views, "levels": levels, "dots": dots}


# The two shapes the database accepts for an uploaded spreadsheet (confirm_dataset_mapping: us_states, us_counties). The engine is asked about each exactly as the worker
# will hand it over: the worker's own manifest for a confirmed upload (ryagram/worker/uploads.py build_manifest, one banded value, no counted figure) made into the
# engine's dataset by its own ingest reader (ryagram/maprace/datasets/ingested _spec). So the new builder offers an upload only the views the engine will draw for it.
UPLOAD_SHAPES = ("us_states", "us_counties")
UPLOAD_REF = "u_" + "0" * 24


def upload_answers(vf):
    from pathlib import Path
    from ryagram.worker import uploads as up  # noqa: E402  the worker's own manifest
    from ryagram.maprace.datasets import ingested  # noqa: E402  the engine's own reader of it
    out = {}
    real = vf._spec
    try:
        for geo in UPLOAD_SHAPES:
            mapping = {"place_index": 0, "period_index": 1, "value_indexes": [2], "geography": geo, "cadence": "annual", "measure_names": {"2": "Value"}}
            spec = ingested._spec(up.build_manifest(UPLOAD_REF, mapping, Path("upload.tsv"), 1, "2026-01-01", up.UPLOAD_LABEL))
            vf._spec = lambda i, _s=spec: _s if i == UPLOAD_REF else real(i)
            out[geo] = answers(vf, UPLOAD_REF)
    finally:
        vf._spec = real
    return out


def build(engine):
    sys.path.insert(0, engine)
    from ryagram.maprace import viewfields as vf  # noqa: E402  ENGINE's own module, read from its worktree
    src = os.path.join(engine, "ryagram", "maprace", "viewfields.py")
    sha = hashlib.sha256(open(src, "rb").read().replace(b"\r\n", b"\n")).hexdigest()
    head = subprocess.run(["git", "-C", engine, "rev-parse", "--short=8", "HEAD"], capture_output=True, text=True).stdout.strip() or "unknown"
    data = {dsid: answers(vf, dsid) for dsid in listed_ids()}
    states = [[usps, name] for _fips, (usps, name) in sorted(vf.STATES.items(), key=lambda kv: kv[1][1])]
    limits = {"dot_value_max": vf.DOT_VALUE_MAX}
    uploads = upload_answers(vf)
    body = json.dumps({"datasets": data, "uploads": uploads, "states": states, "limits": limits}, indent=1, sort_keys=True, ensure_ascii=True)
    return ("// GENERATED by tools/gen-view-fields.py, do not edit. ENGINE's own answers (ryagram/maprace/viewfields.py) for each listable dataset.\n"
            f"// Engine head {head}, viewfields.py sha256 {sha} (LF). Paper: Ryagram-logs/proposals/ENGINE-VIEW-FIELDS-1214.md.\n"
            "// SERVER ONLY: never copy this under assets/. The guided-builder function's describe answer carries one dataset's entry.\n"
            f"export const VIEW_FIELDS: any = {body};\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    text = build(os.path.abspath(a.engine))
    if a.check:
        # the answers, not the header: a new engine head or a changed comment in viewfields.py that leaves every answer the same is not drift
        have = open(OUT, encoding="utf-8").read().replace("\r\n", "\n") if os.path.exists(OUT) else ""
        body = lambda t: t[t.find("export const VIEW_FIELDS"):]
        same = bool(have) and body(have) == body(text)
        if not same:
            print("view_fields_data.ts differs from the engine's answers: run tools/gen-view-fields.py --engine <worktree> and review the diff", file=sys.stderr)
        sys.exit(0 if same else 1)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("wrote", os.path.relpath(OUT, ROOT), len(text), "bytes")


if __name__ == "__main__":
    main()
