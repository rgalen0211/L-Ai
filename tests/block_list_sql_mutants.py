"""Must-fail proof for the database sync migration that tools/gen-block-list.py writes (supabase/migrations/20261213000300_blocked_story_views_sync.sql) as seen by
supabase/tests/test_queue_cap_blocked_views.py (the blocked_story_views table must equal ENGINE's list once every migration has run): each mutant breaks ONE part of the migration in a scratch copy
and that SQL test must then FAIL on an assertion (an error or a timeout is not a catch). CONNECT 2026-12-15. Run from the repo root with the pgserver venv and TEMP on D:
    pgvenv/Scripts/python tests/block_list_sql_mutants.py [--check-targets]
Its own small runner (tests/waiting_sql_mutants.py refuses a test that starts two servers, and this one starts two, one after the other). One disposable server at a time, started and deleted by the test
itself; this runner stops at once if a postgres process or a pgserver folder is left behind. ONE runner at a time in a tree.
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIG = "supabase/migrations/20261213000300_blocked_story_views_sync.sql"
SCRATCH = ROOT / ".mut_block_list_sql"
RUN_TMP = Path(os.environ.get("TEMP", str(ROOT))) / f"block_list_sql-mut-{os.getpid()}"

DEL = "where not exists (select 1 from l where l.dataset = b.dataset and l.view = b.view)"
MUTANTS = [
    ("a pair ENGINE cleared stays in the table", DEL, "where false"),
    ("the delete matches the dataset only", "l.dataset = b.dataset and l.view = b.view)", "l.dataset = b.dataset)"),
    ("the delete takes every row", DEL, "where true"),
    ("a pair ENGINE added (v4 county maps) is never inserted", "from l\non conflict (dataset, view) do nothing;", "from l where false\non conflict (dataset, view) do nothing;"),
    ("one state is never matched", "\n          or (b.view = 'map_state' and c ->> 'view' = 'map' and coalesce(c #>> '{settings,extent,state}', '') <> ''))", ")"),
    ("every map is a one-state map", " and coalesce(c #>> '{settings,extent,state}', '') <> ''", ""),
    ("map_state blocks any view of the dataset", "b.view = 'map_state' and c ->> 'view' = 'map' and", "b.view = 'map_state' and"),
]


def text(rel):
    return (ROOT / rel).read_text(encoding="utf-8").replace("\r\n", "\n")


def targets_bad():
    t = text(MIG)
    return [n for n, old, new in MUTANTS if t.count(old) != 1 or old == new]


def pg_left():
    out = subprocess.run(["tasklist"], capture_output=True, text=True).stdout.lower() if os.name == "nt" else ""
    return len(re.findall(r"^postgres", out, re.M))


def one_run(label, edit=None):
    shutil.rmtree(SCRATCH, ignore_errors=True)
    (SCRATCH / "tools").mkdir(parents=True)
    shutil.copytree(ROOT / "supabase", SCRATCH / "supabase")
    shutil.copytree(ROOT / "tools" / "data", SCRATCH / "tools" / "data")
    if edit:
        p = SCRATCH / MIG
        t = p.read_text(encoding="utf-8").replace("\r\n", "\n")
        assert t.count(edit[0]) == 1, label
        p.write_text(t.replace(edit[0], edit[1]), encoding="utf-8")
    RUN_TMP.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, TEMP=str(RUN_TMP), TMP=str(RUN_TMP), TMPDIR=str(RUN_TMP), PYTHONDONTWRITEBYTECODE="1")
    proc = subprocess.Popen([sys.executable, "-u", "-B", "-m", "unittest", "supabase/tests/test_queue_cap_blocked_views.py"], cwd=SCRATCH, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        out, _ = proc.communicate(timeout=1500)
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
        out, _ = proc.communicate()
        out += "\nTIMEOUT\n"
    shutil.rmtree(SCRATCH, ignore_errors=True)
    left = [p.name for p in RUN_TMP.glob("ryagram-*")]
    if left or pg_left():
        raise SystemExit(f"HARNESS STOPPED after {label}: left behind {left} / {pg_left()} postgres process(es)")
    if not re.search(r"^Ran (\d+) tests?", out, re.M) or "TIMEOUT" in out:
        return "ran badly", out
    if proc.returncode == 0:
        return "survived", out
    failed = re.search(r"FAILED \((.*)\)", out)
    f = re.search(r"failures=(\d+)", failed.group(1)) if failed else None
    return ("caught" if f and int(f.group(1)) > 0 else "errored"), out


def main():
    if "--check-targets" in sys.argv:
        b = targets_bad()
        print("targets ok" if not b else f"BAD TARGETS: {b}")
        return 1 if b else 0
    if targets_bad():
        print(f"BAD TARGETS: {targets_bad()}")
        return 2
    missed = 0
    try:
        v, out = one_run("baseline")
        print(f"baseline (unmutated): {v}", flush=True)
        if v != "survived":
            print(out[-1500:])
            return 2
        for name, old, new in MUTANTS:
            v, out = one_run(name, (old, new))
            print(f"{'caught ' if v == 'caught' else v.upper() + ' '} {name}", flush=True)
            missed += v != "caught"
    finally:
        shutil.rmtree(RUN_TMP, ignore_errors=True)
        shutil.rmtree(SCRATCH, ignore_errors=True)
    print(f"{missed} mutant(s) not caught" if missed else f"all {len(MUTANTS)} mutants caught")
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
