"""ONE script that takes ENGINE's catalog block list (the JSON {dataset id: [view, ...]}, e.g. proposals/ENGINE-CATALOG-BLOCK-LIST-1214-v3.json) and regenerates everything that is
built from it, so that when ENGINE sends v4 the whole change is one run:

    py -B tools/gen-block-list.py --list <ENGINE's block list file> [--engine-repo <an engine git checkout>] [--check]

What it writes (each only when it would change):
  tools/data/engine-catalog-block-list-1123.json         the ONE committed copy (the name is historic: every test and the catalog generator read this path). LF, no trailing newline.
  tools/data/engine-catalog-block-list.source.json       which ENGINE file the copy is (name, sha256 of its text with LF and no trailing newline, pair and dataset counts)
  supabase/functions/_shared/blocked_views.ts            what the connector's dataset_info subtracts from the views an AI may use
  assets/app-catalog.js                                  the MEASURED.blocked block (the app catalog's blocked map/bars/line films, with their plain reasons from tools/data/engine-catalog-block-reasons.json)
  supabase/migrations/20261213000300_blocked_story_views_sync.sql   (--migration PATH to name another) the database's blocked_story_views table brought to the list: insert what is new, delete what ENGINE cleared. Idempotent.
and, when --engine-repo (or RYAGRAM_ENGINE_REPO) names an engine git checkout that has the catalog's engine commit:
  assets/app-catalog-data.js, supabase/functions/_shared/catalog_data.ts, supabase/catalog_sources_seed.sql   the map / bars / line offers of the catalog (tools/gen-catalog.py --block-list), from the SAME
  engine commit the catalog already pins (read from assets/app-catalog-data.js), with the vendored story schema (supabase/pipe1/story.schema.json, which must be the file catalog_data.ts pins) and
  the `next` list the catalog already carries (or --setup <WORKER-SETUP.ps1>). Before it writes anything it regenerates the catalog from the CURRENT committed list and requires the three files to come out
  byte for byte as committed (a stand-in for a missing input would show here), so only the block list can change them. Without --engine-repo the catalog files are left alone and said so.

    --check      writes nothing; exits 1 and names every file that is not what the list would make it
    --scratch D  where the engine export and the throwaway regeneration go (default: a folder under the temp folder); nothing is deleted.

The checks that need no engine (everything above except the three catalog files) are repeated by tests/block-list-generator.test.mjs on every run.
"""
import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COPY = ROOT / "tools" / "data" / "engine-catalog-block-list-1123.json"
SOURCE = ROOT / "tools" / "data" / "engine-catalog-block-list.source.json"
REASONS = ROOT / "tools" / "data" / "engine-catalog-block-reasons.json"
BLOCKED_TS = ROOT / "supabase" / "functions" / "_shared" / "blocked_views.ts"
APP_CATALOG = ROOT / "assets" / "app-catalog.js"
APP_DATA = ROOT / "assets" / "app-catalog-data.js"
CATALOG_TS = ROOT / "supabase" / "functions" / "_shared" / "catalog_data.ts"
SEED_SQL = ROOT / "supabase" / "catalog_sources_seed.sql"
PIPE1_SCHEMA = ROOT / "supabase" / "pipe1" / "story.schema.json"
MIGRATION = ROOT / "supabase" / "migrations" / "20261213000300_blocked_story_views_sync.sql"
OFFERS = ROOT / "tools" / "data" / "engine-catalog-offers.json"
CLASSES = ROOT / "tools" / "data" / "engine-county-offer-classes.json"
VIEWS = ("map", "bars", "line", "paired", "panel", "shares", "map_state")   # the views ENGINE's list may name (gen-catalog.py BLOCK_VIEWS); map_state (v4) = the U.S. map is offered but ONE state of it is not
CLASS_WORDS = ("clean", "window", "blocked")                              # ENGINE's county-map review: clean = passes in both windows, window = in one window only, blocked = in none
WINDOW_REASON = "the engine\u2019s checks pass it only for some time spans, so it is not offered yet"
OFFERS_NAME = "tools/data/engine-catalog-offers.json"
SITE_VIEWS = ("map", "bars", "line")                                    # the ones the app catalog can offer, so the only ones MEASURED.blocked holds
GENERIC_REASON = "the engine\u2019s own checks do not pass it yet, so it is not offered"


class Refused(Exception):
    pass


# ----------------------------------------------------------------------------------------------------------------------------------------- the list
def lf_text(raw):
    """The file's text with LF and no trailing newline (ENGINE's convention for the hash)."""
    return raw.replace("\r\n", "\n").rstrip("\n")


def read_list_text(text, where):
    try:
        data = json.loads(text)
    except ValueError as e:
        raise Refused(f"{where}: not JSON ({e})")
    if not isinstance(data, dict) or not data:
        raise Refused(f"{where}: the block list must be a non-empty object of dataset id -> list of views")
    for k, vs in data.items():
        if not re.fullmatch(r"[a-z0-9_]{1,80}", k):
            raise Refused(f"{where}: {k!r} is not a dataset id")
        if not isinstance(vs, list) or not vs or not all(isinstance(v, str) for v in vs) or len(set(vs)) != len(vs):
            raise Refused(f"{where}: {k}: expected a non-empty list of different views, got {vs!r}")
        for v in vs:
            if v not in VIEWS:
                raise Refused(f"{where}: {k}: {v!r} is not one of {', '.join(VIEWS)}")
    return data


def read_review_text(text, where):
    """ENGINE's county-map review (proposals/ENGINE-COUNTY-MAP-REVIEW-*.md): the table `| dataset | map | state | us3 | usfull | fl3 | flfull |` -> {dataset: {"map": class, "state": class}}."""
    out = {}
    for line in text.replace("\r\n", "\n").split("\n"):
        m = re.match(r"^\| ([a-z0-9_]+) \| ([a-z]+) \| ([a-z]+) \|", line)
        if not m or m.group(1) == "dataset":
            continue
        if m.group(2) not in CLASS_WORDS or m.group(3) not in CLASS_WORDS:
            raise Refused(f"{where}: {m.group(1)}: the map and state classes must be one of {', '.join(CLASS_WORDS)}, got {m.group(2)!r} and {m.group(3)!r}")
        if m.group(1) in out:
            raise Refused(f"{where}: {m.group(1)} is in the table twice")
        out[m.group(1)] = {"map": m.group(2), "state": m.group(3)}
    if not out:
        raise Refused(f"{where}: no rows of the table `| dataset | map | state | ...` were found")
    return out


def classes_record(file_name, text, data):
    return {"source": {"file": file_name, "sha256": hashlib.sha256(lf_text(text).encode("utf-8")).hexdigest(),
                       "note": "sha256 of ENGINE's review text with LF and no trailing newline; the table is read by tools/gen-block-list.py (--review)"},
            "datasets": data}


def check_classes(data, classes):
    """The block list and the review are ENGINE's two statements about the same films. They may differ (the list can carry an older, stricter line: v4 still blocks the cbp_county_grocery map that the
    review calls window-dependent); the offers take the stricter of the two, so a difference is never an error, but every one is listed (a note on stderr) for ENGINE to settle."""
    notes = []
    for d, c in sorted(classes.items()):
        have = data.get(d, [])
        if c["map"] == "blocked" and "map" not in have:
            notes.append(f"{d}: the review blocks the map but the block list does not name it (the offers block it, the database does not)")
        if c["map"] != "blocked" and "map" in have:
            notes.append(f"{d}: the block list blocks the map but the review says it is {c['map']} (blocked in the offers and the database)")
        if c["map"] != "blocked" and c["state"] == "blocked" and "map_state" not in have:
            notes.append(f"{d}: the review blocks one state but the block list does not name map_state (the offers block it, the database does not)")
        if c["state"] != "blocked" and "map_state" in have:
            notes.append(f"{d}: the block list names map_state but the review says one state is {c['state']} (blocked in the offers and the database)")
    for d, vs in sorted(data.items()):
        if "map_state" in vs and d not in classes:
            notes.append(f"{d}: map_state is on the block list but the review does not list the dataset")
    return notes


def offers_list(data, classes, mode="list"):
    """What the catalog, the app and the connector OFFER: ENGINE's list, plus (Ryan 12-15) map only where ENGINE passed it cleanly (both windows) and one state only where it passed cleanly too.
    A map that passes in one window only is left out of the offers (it stays off the database backstop, which refuses only what fails in every window). Datasets the review does not list are as ENGINE's list says."""
    out = {d: list(vs) for d, vs in data.items()}
    for d in sorted(classes if mode == "clean" else {}):
        c = classes[d]
        if c["map"] != "clean":
            if "map" not in out.setdefault(d, []):
                out[d].append("map")
        elif c["state"] != "clean" and "map_state" not in out.setdefault(d, []):
            out[d].append("map_state")
        if d in out and not out[d]:
            del out[d]
    return out


def pairs_of(data):
    return [(d, v) for d in data for v in data[d]]


def source_record(file_name, text, data):
    return {"file": file_name, "sha256": hashlib.sha256(lf_text(text).encode("utf-8")).hexdigest(), "datasets": len(data), "pairs": len(pairs_of(data)),
            "note": "sha256 of ENGINE's file text with LF and no trailing newline; tools/gen-block-list.py wrote the files built from it"}


# ----------------------------------------------------------------------------------------------------------------------------------------- the generated texts
def render_blocked_views(data, rec, crec=None):
    lines = [f"// GENERATED by tools/gen-block-list.py from tools/data/engine-catalog-offers.json (ENGINE's {rec['file']}, sha256 {rec['sha256'][:12]}, plus its county-map review {crec['source']['file']}, sha256 {crec['source']['sha256'][:12]}: map and one state only where ENGINE passed them in both windows). Do not edit by hand: tests/block-list-generator.test.mjs and tests/connect-blocked-views.test.mjs fail on drift.",
             "// The dataset+view pairs the engine is known to fail. dataset_info subtracts them from the views an AI is told it may use; a line view works for every dataset.",
             "export const BLOCKED_VIEWS: Record<string, string[]> = {"]
    for k in sorted(data):
        lines.append(f"  {json.dumps(k)}: {json.dumps(sorted(data[k]))},")
    lines.append("};")
    return "\n".join(lines) + "\n"


def read_reasons():
    doc = json.loads(REASONS.read_text(encoding="utf-8"))
    return doc["reasons"], set(doc["_not_from_engine"])


def js_str(s):
    if "'" in s or "\\" in s:
        raise Refused("a reason holds a quote or a backslash: " + s)
    return "'" + "".join(c if ord(c) < 127 else "\\u%04x" % ord(c) for c in s) + "'"


def render_measured_blocked(data, rec, classes=None):
    """The text between `blocked: {` and its closing brace in assets/app-catalog.js: ENGINE's map/bars/line pairs and the earlier blocks that are not on ENGINE's list, each with its plain reason; the
    order is the reasons file's, then any pair that has no reason yet (generic reason, said on stderr)."""
    reasons, earlier = read_reasons()
    want = {}                                                            # dataset -> [views]
    for d, v in pairs_of(data):
        if v in SITE_VIEWS:
            want.setdefault(d, []).append(v)
    for p in earlier:
        d, v = p.split("/")
        want.setdefault(d, []).append(v)
    out = [f"      // GENERATED by tools/gen-block-list.py from ENGINE's {rec['file']} (sha256 {rec['sha256'][:12]}), its county-map review and tools/data/engine-catalog-block-reasons.json; do not edit by hand."]
    seen = set()
    generic = []
    order = list(reasons) + [d for d in sorted(want) if d not in reasons]
    for d in order:
        if d not in want:
            continue
        mine = want[d]
        first = [v for v in reasons.get(d, {}) if v in mine]
        rest = [v for v in sorted(set(mine)) if v not in first]
        cells = []
        for v in first + rest:
            if (d, v) in seen:
                continue
            seen.add((d, v))
            why = reasons.get(d, {}).get(v)
            if why is None and v == "map" and (classes or {}).get(d, {}).get("map") == "window":
                why = WINDOW_REASON
            if why is None:
                why = GENERIC_REASON
                generic.append(f"{d}/{v}")
            cells.append(f"{v}: {js_str(why)}")
        out.append(f"      {d}: {{ {', '.join(cells)} }},")
    out[-1] = out[-1].rstrip(",")
    return "\n".join(out), generic


def splice_measured(app_text, block):
    nl = "\r\n" if "\r\n" in app_text else "\n"
    t = app_text.replace("\r\n", "\n")
    a = "    blocked: {\n"
    i = t.index(a) + len(a)
    j = t.index("\n    }\n  };", i)
    return (t[:i] + block + t[j:]).replace("\n", nl)


def render_migration(data, rec):   # `data` is ENGINE's own list: the database refuses what fails in every window, never a window-dependent map
    rows = ",\n".join(f"    ('{d}', '{v}')" for d, v in pairs_of(data))
    return f"""-- BLOCKED STORY VIEWS, brought to ENGINE's list ({rec['file']}, sha256 {rec['sha256'][:12]}, {rec['datasets']} datasets, {rec['pairs']} pairs).
-- GENERATED by tools/gen-block-list.py; do not edit by hand (tests/block-list-generator.test.mjs fails on drift). Apply AFTER 20261123000300_blocked_story_views.sql.
-- ryagram_private.blocked_story_views is the server backstop that refuses a contact sheet or preview whose story uses a pair on the list (errcode PTVEW). 20261123000300 seeded it from ENGINE's v2 list;
-- this makes it equal to the current list: a pair ENGINE cleared is deleted, a pair it added is inserted, every other row is left as it is. Idempotent: running it twice changes nothing.
-- Undo: supabase/rollbacks/20261213000300_blocked_story_views_sync_rollback.sql (NOT a migration): puts the v2 seed rows and the 20261123000300 form of blocked_view_in back.
begin;

with l(dataset, view) as (
  values
{rows}
), gone as (
  delete from ryagram_private.blocked_story_views b
   where not exists (select 1 from l where l.dataset = b.dataset and l.view = b.view)
  returning 1
)
insert into ryagram_private.blocked_story_views (dataset, view, reason)
select dataset, view, 'engine checks fail or fall back to a failing view ({rec['file'].rsplit('.', 1)[0]})' from l
on conflict (dataset, view) do nothing;

-- ENGINE's v4 names a pair token map_state: the U.S. map is offered for the dataset but ONE state of it is not (a map clip with settings.extent.state). The check below reads it: the pair
-- (dataset, 'map_state') blocks a story clip of that dataset that is a map with a state in its extent. Everything else is as 20261123000300 had it (a clip's own view is the pair).
create or replace function ryagram_private.blocked_view_in(p_story jsonb) returns text
language sql stable set search_path = '' as $$
  select (c ->> 'dataset') || ' ' || b.view
    from jsonb_array_elements(case when jsonb_typeof(p_story -> 'sequence' -> 'clips') = 'array'
                                   then p_story -> 'sequence' -> 'clips' else '[]'::jsonb end) c
    join ryagram_private.blocked_story_views b on b.dataset = c ->> 'dataset'
     and (b.view = c ->> 'view'
          or (b.view = 'map_state' and c ->> 'view' = 'map' and coalesce(c #>> '{{settings,extent,state}}', '') <> ''))
   limit 1
$$;

select ryagram_private.gate_apply();                       -- every migration after the waiting-accounts file ends with it (tests/waiting-gate.test.mjs)

commit;
"""


# ----------------------------------------------------------------------------------------------------------------------------------------- files
def like(path, text):
    """The text in the line endings the file already has (a new file gets LF)."""
    if path.exists() and b"\r\n" in path.read_bytes():
        return text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8")
    return text.replace("\r\n", "\n").encode("utf-8")


def same(path, text):
    return path.exists() and path.read_bytes().replace(b"\r\n", b"\n") == text.replace("\r\n", "\n").encode("utf-8")


def engine_free_targets(data, rec, raw_text, classes, crec, mode="list"):
    offers = offers_list(data, classes, mode)
    block, generic = render_measured_blocked(offers, rec, classes)
    app = splice_measured(APP_CATALOG.read_bytes().decode("utf-8"), block)
    return {
        COPY: lf_text(raw_text),
        SOURCE: json.dumps(rec, indent=1) + "\n",
        CLASSES: json.dumps(crec, indent=1) + "\n",
        OFFERS: json.dumps(offers, indent=1) + "\n",
        BLOCKED_TS: render_blocked_views(offers, rec, crec),
        APP_CATALOG: app,
        MIGRATION: render_migration(data, rec),
    }, generic, offers


# ----------------------------------------------------------------------------------------------------------------------------------------- the catalog (needs the engine)
def run_catalog(engine_repo, scratch, list_file, setup, label, list_name=None):
    """Regenerate the three catalog files into scratch/<label> from `list_file`; returns {path in the repo: text}."""
    head = APP_DATA.read_text(encoding="utf-8")
    m = re.search(r'"engine": "([0-9a-f]{12})"', head)
    if not m:
        raise Refused("assets/app-catalog-data.js has no engine commit")
    commit = m.group(1)
    tree = scratch / f"engine-{commit}"
    if not (tree / "ryagram").is_dir():
        tar = subprocess.run(["git", "-C", str(engine_repo), "archive", "--format=tar", commit, "ryagram"], capture_output=True)
        if tar.returncode != 0:
            raise Refused(f"the engine checkout {engine_repo} does not have commit {commit}: " + tar.stderr.decode("utf-8", "replace")[:200])
        tree.mkdir(parents=True, exist_ok=True)
        with tarfile.open(fileobj=io.BytesIO(tar.stdout)) as t:
            t.extractall(tree, filter="data")
    pin = re.search(r'STORY_SCHEMA_SHA256 = "([0-9a-f]{64})"', CATALOG_TS.read_text(encoding="utf-8")).group(1)
    schema = PIPE1_SCHEMA.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(schema).hexdigest() != pin:
        raise Refused("supabase/pipe1/story.schema.json is not the story schema catalog_data.ts pins (sha256 " + pin[:12] + "): re-vendor them together first")
    (tree / "ryagram" / "worker").mkdir(parents=True, exist_ok=True)
    (tree / "ryagram" / "worker" / "story.schema.json").write_bytes(schema)
    work = scratch / label
    for d in ("tools", "assets", "supabase"):
        (work / d).mkdir(parents=True, exist_ok=True)
    (work / "tools" / "gen-catalog.py").write_bytes((ROOT / "tools" / "gen-catalog.py").read_bytes())
    (work / "assets" / "app-templates.js").write_bytes((ROOT / "assets" / "app-templates.js").read_bytes())
    if setup is None:
        nxt = json.loads(head[head.index("window.ryagramCatalogData = ") + len("window.ryagramCatalogData = "):].rstrip().rstrip(";"))["next"]
        for k, v in nxt.items():
            if "'" in v:
                raise Refused("a note in the catalog's next list holds a quote: pass --setup <WORKER-SETUP.ps1>")
        setup = scratch / "setup-from-committed-next.ps1"
        setup.write_text("$UpdateCandidates = [ordered]" + chr(64) + "{\n" + "".join(f"    '{k}' = '{v}'\n" for k, v in nxt.items()) + "}\n", encoding="utf-8", newline="\n")
    sh = ROOT / "supabase" / "functions" / "_shared"
    cmd = [sys.executable, "-B", str(work / "tools" / "gen-catalog.py"), "--engine", str(tree), "--commit", commit, "--setup", str(setup), "--allowlist", str(sh / "worker_allowlist.txt"),
           "--motion", str(sh / "motion_record.txt"), "--motion-baseline", str(sh / "motion_baseline.txt"), "--motion-skip-ok", str(sh / "motion_skip_named.txt"),
           "--block-list", str(list_file), *(["--block-list-name", list_name] if list_name else []), "--ignore-unknown-block", "--listing", str(sh / "listing_decisions.json"), "--out", str(work / "assets" / "app-catalog-data.js"), "--detail-out", str(work / "catalog_data.ts")]
    r = subprocess.run(cmd, capture_output=True, text=True, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    if r.returncode != 0:
        raise Refused("tools/gen-catalog.py refused: " + (r.stderr or r.stdout).strip()[-600:])
    lf = lambda p: p.read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
    return {APP_DATA: lf(work / "assets" / "app-catalog-data.js"), CATALOG_TS: lf(work / "catalog_data.ts"), SEED_SQL: lf(work / "supabase" / "catalog_sources_seed.sql")}


# ----------------------------------------------------------------------------------------------------------------------------------------- main
def main(argv=None):
    global MIGRATION
    ap =argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--list", help="ENGINE's block list file (JSON). Without it the committed copy is used (a drift check or a regeneration of what is built from it).")
    ap.add_argument("--county-offer", choices=("clean", "list"), default="list", help="list (default, Ryan 12-15 evening): offer every county map and one state that ENGINE's list does not block (window-dependent ones too: the render preflight stops a bad window); clean (his earlier reading): offer them only where ENGINE passed them in both windows")
    ap.add_argument("--review", help="ENGINE's county-map review (the .md with the table of clean / window / blocked per dataset). Without it the committed classes (tools/data/engine-county-offer-classes.json) are used.")
    ap.add_argument("--engine-repo", default=os.environ.get("RYAGRAM_ENGINE_REPO", ""), help="an engine git checkout that has the catalog's engine commit; without it the three catalog files are left alone")
    ap.add_argument("--setup", default="", help="WORKER-SETUP.ps1 (default: the next list the catalog already carries)")
    ap.add_argument("--scratch", default="", help="folder for the engine export and the throwaway regeneration (nothing there is deleted)")
    ap.add_argument("--migration", default="", help="where the database sync migration goes (default: " + str(MIGRATION.relative_to(ROOT)).replace("\\", "/") + ")")
    ap.add_argument("--check", action="store_true", help="write nothing; exit 1 and name every file that differs")
    ap.add_argument("--no-baseline", action="store_true", help="skip the proof that the catalog regenerates byte for byte from the CURRENT list (only for a deliberate change of the engine commit)")
    a = ap.parse_args(argv)
    if a.migration:
        MIGRATION = Path(a.migration).resolve()
    try:
        if a.list:
            raw = Path(a.list).read_bytes().decode("utf-8")
            data = read_list_text(raw, a.list)
            rec = source_record(Path(a.list).name, raw, data)
            list_file = Path(a.list)
        else:
            raw = COPY.read_bytes().decode("utf-8")
            data = read_list_text(raw, str(COPY))
            rec = json.loads(SOURCE.read_text(encoding="utf-8"))
            list_file = COPY
        if a.review:
            rtext = Path(a.review).read_bytes().decode("utf-8")
            classes = read_review_text(rtext, a.review)
            crec = classes_record(Path(a.review).name, rtext, classes)
        else:
            crec = json.loads(CLASSES.read_text(encoding="utf-8"))
            classes = crec["datasets"]
        for note in check_classes(data, classes):
            print("note: " + note, file=sys.stderr)
        targets, generic, offers = engine_free_targets(data, rec, raw, classes, crec, a.county_offer)
        if generic:
            print("reasons: no plain reason yet for " + ", ".join(generic) + " (a generic one is written; add the real one to tools/data/engine-catalog-block-reasons.json)", file=sys.stderr)
        catalog = {}
        if a.engine_repo:
            scratch = Path(a.scratch) if a.scratch else Path(tempfile.mkdtemp(prefix="gen-block-list-"))
            scratch.mkdir(parents=True, exist_ok=True)
            offers_file = scratch / "new-offers.json"
            offers_file.write_text(targets[OFFERS], encoding="utf-8", newline="\n")
            if not a.no_baseline:
                if OFFERS.exists():
                    base = run_catalog(Path(a.engine_repo), scratch, OFFERS, Path(a.setup) if a.setup else None, "baseline", OFFERS_NAME)
                else:                                                      # before the offers file existed the catalog was built from the copy of ENGINE's list
                    base = run_catalog(Path(a.engine_repo), scratch, COPY, Path(a.setup) if a.setup else None, "baseline")
                bad = [str(p.relative_to(ROOT)) for p, t in base.items() if not same(p, t)]
                if bad:
                    raise Refused("the catalog does not regenerate byte for byte from the CURRENT list, so nothing was written (" + ", ".join(bad) + "): the engine export, the schema or the next list differs from what built the committed files")
            catalog = run_catalog(Path(a.engine_repo), scratch, offers_file, Path(a.setup) if a.setup else None, "new", OFFERS_NAME)
        else:
            print("catalog: no --engine-repo, so assets/app-catalog-data.js, catalog_data.ts and catalog_sources_seed.sql are not regenerated or checked here", file=sys.stderr)
        everything = {**targets, **catalog}
        differ = [p for p, t in everything.items() if not same(p, t)]
        if a.check:
            for p in differ:
                print("DIFFERS: " + str(p.relative_to(ROOT)).replace("\\", "/"))
            print("check: " + ("clean" if not differ else f"{len(differ)} file(s) differ"))
            return 1 if differ else 0
        for p in differ:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(like(p, everything[p]))
            print("wrote " + str(p.relative_to(ROOT)).replace("\\", "/"))
        print(f"ok: {rec['file']}: {rec['datasets']} datasets, {rec['pairs']} pairs; offers: {len(offers)} datasets, {sum(len(v) for v in offers.values())} pairs; {len(differ)} file(s) changed")
        return 0
    except Refused as e:
        print("REFUSED: " + str(e), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
