"""ONE script that takes ENGINE's catalog block list (the JSON {dataset id: [view, ...]}, e.g. proposals/ENGINE-CATALOG-BLOCK-LIST-1214-v3.json) and regenerates everything that is
built from it, so that when ENGINE sends v4 the whole change is one run:

    py -B tools/gen-block-list.py --list <ENGINE's block list file> [--engine-repo <an engine git checkout>] [--check]

What it writes (each only when it would change):
  tools/data/engine-catalog-block-list-1123.json         the ONE committed copy (the name is historic: every test and the catalog generator read this path). LF, no trailing newline.
  tools/data/engine-catalog-block-list.source.json       which ENGINE file the copy is (name, sha256 of its text with LF and no trailing newline, pair and dataset counts)
  supabase/functions/_shared/blocked_views.ts            what the connector's dataset_info subtracts from the views an AI may use
  assets/app-catalog.js                                  the MEASURED.blocked block (the app catalog's blocked map/bars/line films, with their plain reasons from tools/data/engine-catalog-block-reasons.json)
  supabase/migrations/20261215000100_blocked_story_views_sync.sql   (--migration PATH to name another) the database's blocked_story_views table brought to the list: insert what is new, delete what ENGINE cleared. Idempotent.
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
MIGRATION = ROOT / "supabase" / "migrations" / "20261215000100_blocked_story_views_sync.sql"
VIEWS = ("map", "bars", "line", "paired", "panel", "shares")          # the views ENGINE's list may name (gen-catalog.py BLOCK_VIEWS)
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


def pairs_of(data):
    return [(d, v) for d in data for v in data[d]]


def source_record(file_name, text, data):
    return {"file": file_name, "sha256": hashlib.sha256(lf_text(text).encode("utf-8")).hexdigest(), "datasets": len(data), "pairs": len(pairs_of(data)),
            "note": "sha256 of ENGINE's file text with LF and no trailing newline; tools/gen-block-list.py wrote the files built from it"}


# ----------------------------------------------------------------------------------------------------------------------------------------- the generated texts
def render_blocked_views(data, rec):
    lines = [f"// GENERATED by tools/gen-block-list.py from tools/data/engine-catalog-block-list-1123.json (ENGINE's {rec['file']}, sha256 {rec['sha256'][:12]}). Do not edit by hand: tests/block-list-generator.test.mjs and tests/connect-blocked-views.test.mjs fail on drift.",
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


def render_measured_blocked(data, rec):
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
    out = [f"      // GENERATED by tools/gen-block-list.py from ENGINE's {rec['file']} (sha256 {rec['sha256'][:12]}) and tools/data/engine-catalog-block-reasons.json; do not edit by hand."]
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


def render_migration(data, rec):
    rows = ",\n".join(f"    ('{d}', '{v}')" for d, v in pairs_of(data))
    return f"""-- BLOCKED STORY VIEWS, brought to ENGINE's list ({rec['file']}, sha256 {rec['sha256'][:12]}, {rec['datasets']} datasets, {rec['pairs']} pairs).
-- GENERATED by tools/gen-block-list.py; do not edit by hand (tests/block-list-generator.test.mjs fails on drift). Apply AFTER 20261123000300_blocked_story_views.sql.
-- ryagram_private.blocked_story_views is the server backstop that refuses a contact sheet or preview whose story uses a pair on the list (errcode PTVEW). 20261123000300 seeded it from ENGINE's v2 list;
-- this makes it equal to the current list: a pair ENGINE cleared is deleted, a pair it added is inserted, every other row is left as it is. Idempotent: running it twice changes nothing.
-- Undo: put the deleted pairs back with one insert (the pairs are in tools/data/engine-catalog-block-list-1123.json at the earlier commit).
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


def engine_free_targets(data, rec, raw_text):
    block, generic = render_measured_blocked(data, rec)
    app = splice_measured(APP_CATALOG.read_bytes().decode("utf-8"), block)
    return {
        COPY: lf_text(raw_text),
        SOURCE: json.dumps(rec, indent=1) + "\n",
        BLOCKED_TS: render_blocked_views(data, rec),
        APP_CATALOG: app,
        MIGRATION: render_migration(data, rec),
    }, generic


# ----------------------------------------------------------------------------------------------------------------------------------------- the catalog (needs the engine)
def run_catalog(engine_repo, scratch, list_file, setup, label):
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
           "--block-list", str(list_file), "--listing", str(sh / "listing_decisions.json"), "--out", str(work / "assets" / "app-catalog-data.js"), "--detail-out", str(work / "catalog_data.ts")]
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
        targets, generic = engine_free_targets(data, rec, raw)
        if generic:
            print("reasons: no plain reason yet for " + ", ".join(generic) + " (a generic one is written; add the real one to tools/data/engine-catalog-block-reasons.json)", file=sys.stderr)
        catalog = {}
        if a.engine_repo:
            scratch = Path(a.scratch) if a.scratch else Path(tempfile.mkdtemp(prefix="gen-block-list-"))
            scratch.mkdir(parents=True, exist_ok=True)
            if not a.no_baseline:
                base = run_catalog(Path(a.engine_repo), scratch, COPY, Path(a.setup) if a.setup else None, "baseline")
                bad = [str(p.relative_to(ROOT)) for p, t in base.items() if not same(p, t)]
                if bad:
                    raise Refused("the catalog does not regenerate byte for byte from the CURRENT list, so nothing was written (" + ", ".join(bad) + "): the engine export, the schema or the next list differs from what built the committed files")
            catalog = run_catalog(Path(a.engine_repo), scratch, list_file, Path(a.setup) if a.setup else None, "new")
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
        print(f"ok: {rec['file']}: {rec['datasets']} datasets, {rec['pairs']} pairs; {len(differ)} file(s) changed")
        return 0
    except Refused as e:
        print("REFUSED: " + str(e), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
