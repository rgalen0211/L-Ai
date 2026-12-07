"""Must-fail proof for supabase/tests/test_community_takedown_1206.py: each mutant breaks ONE rule of the Community copyright takedown path
(migration 20261206000600_community_takedown.sql, NOT APPLIED) in a scratch copy, and the SQL tests must then FAIL on an assertion.
BUILDER 2026-12-06 (CC2 16:56: "BUILDER's own fault scripts are not in the repo"). Run from the repo root with the pgserver venv and TEMP on D:
    pgvenv/Scripts/python tests/community_takedown_sql_mutants.py                    every mutant
    pgvenv/Scripts/python tests/community_takedown_sql_mutants.py --check-targets    fast, no database: every target text is in the migration exactly once
Reuses the runner of tests/waiting_sql_mutants.py (scratch copy of supabase/, own temp per run, the pgserver folder deleted before the next mutant, CAUGHT only on
an assertion failure, the unmutated copy must pass first). The tree itself is never edited. ONE runner at a time in a tree.
The report-button half has its own runner: tests/community_reports_sql_mutants.py.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import waiting_sql_mutants as W  # noqa: E402

W.MIG = "supabase/migrations/20261206000600_community_takedown.sql"
W.TEST = "supabase/tests/test_community_takedown_1206.py"
W.SCRATCH = W.ROOT / ".mut-community-takedown"
W.RUN_TMP = W.base.BASE_TEMP / f"community-takedown-mut-{os.getpid()}"

W.MUTANTS[:] = [
    # restore: the three refusals (CC2 16:33 planted the first; the court-action one is caught through the table's own check too)
    ('restore with no counter-notice', "  if c.counter_notice_on is null then\n    raise exception 'No counter-notice", "  if false then\n    raise exception 'No counter-notice"),
    ('restore ignores a reported court action', "  if c.court_action then\n    raise exception 'A court action was reported", "  if false then\n    raise exception 'A court action was reported"),
    ('restore before business day 10', '  if ryagram_private.community_today() < from_day then', '  if false then'),
    # take down
    ('take down while a counter-notice stands without a court action', '  if c.counter_notice_on is not null and not c.court_action then', '  if false then'),
    # the due list on its edges (CC2 16:33 missed the first before the edge test)
    ('the due list reads business day 14 as late', "when today <= f.by_day then 'restore_now'", "when today < f.by_day then 'restore_now'"),
    ('the due list reads business day 10 as waiting', "when today < f.from_day then 'waiting'", "when today <= f.from_day then 'waiting'"),
    # the owner count
    ('an owner at 3 is not flagged', 'o.n >= r.owner_threshold', 'o.n > r.owner_threshold'),
    ('a take-down on an incomplete notice is not counted', "where c.outcome = 'taken_down' group by c.owner_id", "where c.outcome = 'taken_down' and c.notice_complete group by c.owner_id"),
    # who may call
    ('a signed-out visitor may call the admin calls', '  to authenticated;', '  to authenticated, anon;'),
]

if __name__ == "__main__":
    if "--check-targets" in sys.argv:
        b = W.targets_bad()
        print("targets ok" if not b else f"BAD TARGETS: {b}")
        sys.exit(1 if b else 0)
    sys.exit(W.run([a for a in sys.argv[1:] if not a.startswith("--")] or None))
