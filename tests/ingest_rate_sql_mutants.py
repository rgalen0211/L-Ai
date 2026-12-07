"""Must-fail proof for supabase/tests/test_ingest_rate_1206.py: each mutant breaks ONE rule of the upload preview and per-person rates
(migration 20261206000400_ingest_preview_population.sql, NOT APPLIED) in a scratch copy, and the SQL tests must then FAIL on an assertion.
BUILDER 2026-12-06 (CC2 16:56: "BUILDER's own fault scripts are not in the repo"). Run from the repo root with the pgserver venv and TEMP on D:
    pgvenv/Scripts/python tests/ingest_rate_sql_mutants.py                    every mutant
    pgvenv/Scripts/python tests/ingest_rate_sql_mutants.py --check-targets    fast, no database: every target text is in the migration exactly once
Reuses the runner of tests/waiting_sql_mutants.py (scratch copy, own temp per run, CAUGHT only on an assertion failure, baseline first). The tree itself is never
edited. ONE runner at a time in a tree. The migration is written by tools/gen-ingest-preview-population-1206.py; the mutants act on the file it wrote.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import waiting_sql_mutants as W  # noqa: E402

W.MIG = "supabase/migrations/20261206000400_ingest_preview_population.sql"
W.TEST = "supabase/tests/test_ingest_rate_1206.py"
W.SCRATCH = W.ROOT / ".mut-ingest-rate"
W.RUN_TMP = W.base.BASE_TEMP / f"ingest-rate-mut-{os.getpid()}"

W.MUTANTS[:] = [
    ('a preview of 6 rows is accepted', "    if jsonb_array_length(r->'preview') > 5 then return false; end if;",
     "    if jsonb_array_length(r->'preview') > 6 then return false; end if;"),
    ('a preview row of the wrong width is accepted',
     "      if jsonb_array_length(p) <> jsonb_array_length(r->'columns') then return false; end if;\n",
     "      if jsonb_array_length(p) > jsonb_array_length(r->'columns') then return false; end if;\n"),
    ('a preview cell of 41 characters is accepted',
     "        if jsonb_typeof(s) <> 'string' or char_length(s #>> '{}') > 40 then return false; end if;",
     "        if jsonb_typeof(s) <> 'string' or char_length(s #>> '{}') > 41 then return false; end if;"),
    ('a preview cell that is a number is accepted',
     "        if jsonb_typeof(s) <> 'string' or char_length(s #>> '{}') > 40 then return false; end if;",
     "        if jsonb_typeof(s) not in ('string', 'number') or char_length(s #>> '{}') > 40 then return false; end if;"),
    ('the population column may be a three-digit index', "(m->>'population_index') !~ '^[0-9]{1,2}$' then",
     "(m->>'population_index') !~ '^[0-9]{1,3}$' then"),
    ('the population column is not added to the used columns', "    used := used || (m->>'population_index')::int;\n", "    null;\n"),
    ('per without a population column is accepted',
     "    if not (m ? 'population_index') then return 'Choose the population column first.'; end if;\n", ""),
    ('per 10 is accepted', "(m->>'per') not in ('100000', '1000', '1') then", "(m->>'per') not in ('100000', '1000', '10', '1') then"),
    ('the report size limit stays at 32,768 bytes', 'pg_column_size(ingest_report) <= 65536));', 'pg_column_size(ingest_report) <= 32768));'),
]

if __name__ == "__main__":
    if "--check-targets" in sys.argv:
        b = W.targets_bad()
        print("targets ok" if not b else f"BAD TARGETS: {b}")
        sys.exit(1 if b else 0)
    sys.exit(W.run([a for a in sys.argv[1:] if not a.startswith("--")] or None))
