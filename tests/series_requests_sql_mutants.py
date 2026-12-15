"""Must-fail proof for supabase/tests/test_series_requests_1213.py: each mutant breaks ONE rule of the series request check (migration 20261213000100_series_requests.sql: the speed run, the context tail, the year
limit 2099) in a scratch copy and the SQL tests must then FAIL. CONNECT 2026-12-14. Run from the repo root with the pgserver venv and TEMP on D:
    pgvenv/Scripts/python tests/series_requests_sql_mutants.py [--check-targets] [mutant name ...]
Reuses the runner of tests/waiting_sql_mutants.py (own temp per run, the pgserver folder deleted before the next mutant, CAUGHT only on an assertion failure, baseline first). ONE runner at a time in a tree.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import waiting_sql_mutants as W  # noqa: E402

W.MIG = "supabase/migrations/20261213000100_series_requests.sql"
W.TEST = "supabase/tests/test_series_requests_1213.py"
W.SCRATCH = W.ROOT / ".mut_series_requests"
W.RUN_TMP = W.base.BASE_TEMP / f"series_requests-mut-{os.getpid()}"

W.MUTANTS[:] = [
    ("the year 2100 is a date", "m[1]::int not between 1900 and 2099 then", "m[1]::int not between 1900 and 2100 then"),
    ("the date words say 2100", "between 1900 and 2099.';", "between 1900 and 2100.';"),
    ("the context tail is not a known part", "'signature', 'context_tail', 'add_narration']", "'signature', 'add_narration']"),
    ("the context tail may be any value", "if w ? 'context_tail' and jsonb_typeof(w -> 'context_tail') is distinct from 'boolean' then", "if false then"),
    ("speedrun:60 is not a container", "|speedrun:60)$' then", ")$' then"),
    ("a speed run is for several politicians", "return 'A speed run is one politician.';", "null;"),
    ("a speed run takes dates", "return 'A speed run reads all their footage: leave date_from and date_to out.';", "null;"),
    ("a speed run takes the context tail", "return 'A speed run is cut tight: leave the context tail off.';", "null;"),
    ("a speed run is not under a minute", "must := 'under a minute';", "must := 'in a minute';"),
]

if __name__ == "__main__":
    if "--check-targets" in sys.argv:
        b = W.targets_bad()
        print("targets ok" if not b else f"BAD TARGETS: {b}")
        sys.exit(1 if b else 0)
    sys.exit(W.run([a for a in sys.argv[1:] if not a.startswith("--")] or None))
