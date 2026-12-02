"""Must-fail proof for supabase/tests/test_coming_soon_departments_1202.py: each mutant breaks ONE rule of the five Coming soon department rows (the migration, its rollback or its live check) in a scratch copy and the SQL tests must FAIL.
Run from the repo root with the pgserver venv and TEMP on D: (PYTHONPATH with the yaml shim for the venv):
    pgvenv/Scripts/python tests/coming_soon_departments_sql_mutants.py [--check-targets] [mutant name ...]
Reuses the runner of tests/waiting_sql_mutants.py (own temp per run, the pgserver folder deleted before the next mutant, CAUGHT only on an assertion failure, baseline first). ONE runner at a time in a tree.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import waiting_sql_mutants as W  # noqa: E402

M = "supabase/migrations/20261202000100_coming_soon_departments.sql"
R = "supabase/rollbacks/20261202000100_coming_soon_departments_rollback.sql"
C = "supabase/live-steps/95_coming_soon_departments_check.sql"
W.MIG = M
W.TEST = "supabase/tests/test_coming_soon_departments_1202.py"
W.SCRATCH = W.ROOT / ".mut_soonrows"
W.RUN_TMP = W.base.BASE_TEMP / f"soonrows-mut-{os.getpid()}"

MO = "('moments', 'Moments', 'soon', false, 80),"
GZ = "('geo_zoom', 'Geo Zoom', 'soon', false, 90),"
VD = "('visual_director', 'Visual Director', 'soon', false, 100),"
VM = "('voice_match', 'Voice Match', 'soon', false, 120)"
DEL = "delete from public.departments where id in ('moments', 'geo_zoom', 'visual_director', 'community', 'voice_match');"
W.MUTANTS[:] = [
    ("Moments is promoted: it would open, with nothing behind it", [(M, MO, "('moments', 'Moments', 'working', false, 80),")]),
    ("Voice Match sorts before the others, not last", [(M, VM, "('voice_match', 'Voice Match', 'soon', false, 5)")]),
    ("Visual Director needs the local-compute flag", [(M, VD, "('visual_director', 'Visual Director', 'soon', true, 100),")]),
    ("the Geo Zoom label is wrong", [(M, GZ, "('geo_zoom', 'Geo zoom', 'soon', false, 90),")]),
    ("Geo Zoom takes Perfect City's id", [(M, GZ, "('geo_intelligence', 'Geo Zoom', 'soon', false, 90),")]),
    ("one of the five rows is missing (Community)", [(M, "  ('community', 'Community', 'soon', false, 110),\n", "")]),
    ("a Forecasts row rides along", [(M, MO, "('forecasts', 'Forecasts', 'soon', false, 70),\n  " + MO)]),
    ("running the migration twice fails (no on-conflict)", [(M, "\n  on conflict (id) do nothing;", ";")]),
    ("the waiting-list gate line is not last", [(M, "select ryagram_private.gate_apply();", "select 1;")]),
    ("the migration also promotes another department", [(M, "select ryagram_private.gate_apply();", "update public.departments set status = 'working' where id = 'games';\nselect ryagram_private.gate_apply();")]),
    ("the migration also drops people's interest rows", [(M, "select ryagram_private.gate_apply();", "delete from public.department_interest;\nselect ryagram_private.gate_apply();")]),
    ("the rollback deletes every department", [(R, DEL, "delete from public.departments;")]),
    ("the rollback deletes nothing", [(R, DEL, "delete from public.departments where id = 'nothing';")]),
    ("the rollback leaves one row behind (voice_match)", [(R, ", 'voice_match');", ");")]),
    ("the rollback also deletes Studio", [(R, "('moments', ", "('studio', 'moments', ")]),
    ("the rollback also deletes another department's interest rows", [(R, DEL, DEL + "\ndelete from public.department_interest;")]),
    ("the live check does not look at the Moments label", [(C, "d.label = 'Moments' and ", "")]),
    ("the live check does not look at the Community sort", [(C, " and d.sort = 110 ", " ")]),
    ("the live check passes when the Voice Match row is missing", [(C, "where d.id = 'voice_match'), false)", "where d.id = 'voice_match'), true)")]),
    ("the live check does not look for a forecasts row", [(C, " and not exists (select 1 from public.departments d where d.id = 'forecasts')", "")]),
    ("the live check allows rows after the five", [(C, "from public.departments d where d.sort >= 70), false)", "from public.departments d where d.sort between 70 and 120), false)")]),
    ("the live check drops its last check", [(C, "union all select 'nothing is wired to send anything about departments (no trigger on the two tables)',\n       not exists (select 1 from pg_trigger t join pg_class c on c.oid = t.tgrelid where c.relname in ('departments', 'department_interest') and not t.tgisinternal);",
      ";")]),
]

if __name__ == "__main__":
    if "--check-targets" in sys.argv:
        b = W.targets_bad()
        print("targets ok" if not b else f"BAD TARGETS: {b}")
        sys.exit(1 if b else 0)
    sys.exit(W.run([a for a in sys.argv[1:] if not a.startswith("--")] or None))
