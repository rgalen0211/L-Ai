"""Must-fail proof for supabase/tests/test_community_reports_1206.py: each mutant breaks ONE rule of the Community report button
(migration 20261206000300_community_reports.sql, NOT APPLIED) in a scratch copy, and the SQL tests must then FAIL on an assertion.
BUILDER 2026-12-06 (CC2 16:56: "BUILDER's own fault scripts are not in the repo"). Run from the repo root with the pgserver venv and TEMP on D:
    pgvenv/Scripts/python tests/community_reports_sql_mutants.py                    every mutant
    pgvenv/Scripts/python tests/community_reports_sql_mutants.py --check-targets    fast, no database: every target text is in the migration exactly once
Reuses the runner of tests/waiting_sql_mutants.py (scratch copy, own temp per run, CAUGHT only on an assertion failure, baseline first). The tree itself is never
edited. ONE runner at a time in a tree. The takedown half has its own runner: tests/community_takedown_sql_mutants.py.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import waiting_sql_mutants as W  # noqa: E402

W.MIG = "supabase/migrations/20261206000300_community_reports.sql"
W.TEST = "supabase/tests/test_community_reports_1206.py"
W.SCRATCH = W.ROOT / ".mut-community-reports"
W.RUN_TMP = W.base.BASE_TEMP / f"community-reports-mut-{os.getpid()}"

W.MUTANTS[:] = [
    ('the daily report cap off by one (21 a day)', '  if n >= r.per_day then', '  if n > r.per_day then'),
    ('a report about a child does not hide the item at once',
     "  nxt := case when p_reason in ('sexual_real_person', 'minor', 'impersonation') then 'hide_now'",
     "  nxt := case when p_reason in ('sexual_real_person', 'impersonation') then 'hide_now'"),
    ('the public hidden list says why an item is hidden',
     "jsonb_build_object('kind', h.item_kind, 'id', h.item_id)", "jsonb_build_object('kind', h.item_kind, 'id', h.item_id, 'why', h.why)"),
    ("a signed-out visitor may read Ryan's report list",
     'grant execute on function public.community_hidden_list() to anon, authenticated;',
     'grant execute on function public.community_hidden_list(), public.admin_community_reports_list(text, int) to anon, authenticated;'),
]

if __name__ == "__main__":
    if "--check-targets" in sys.argv:
        b = W.targets_bad()
        print("targets ok" if not b else f"BAD TARGETS: {b}")
        sys.exit(1 if b else 0)
    sys.exit(W.run([a for a in sys.argv[1:] if not a.startswith("--")] or None))
