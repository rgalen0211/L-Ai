"""Must-fail proof for supabase/tests/test_beta_parts_1206.py: each mutant breaks ONE rule of migration 20261206000200_beta_parts_karaoke_community.sql
(NOT APPLIED) in a scratch copy; the SQL test must then FAIL on an assertion. BUILDER 2026-12-07 (CC2 09:57: no SQL fault runner for 000200).
Reuses the runner of tests/waiting_sql_mutants.py (scratch copy, own temp per run, CAUGHT only on an assertion failure, baseline first). The tree itself is never
edited. ONE runner at a time in a tree. Run from the repo root with the pgserver venv and TEMP on D:
    pgvenv/Scripts/python Ryagram-scratch/BUILDER/wt-lai-parts/tests/beta_parts_sql_mutants.py                    every mutant
    pgvenv/Scripts/python Ryagram-scratch/BUILDER/wt-lai-parts/tests/beta_parts_sql_mutants.py --check-targets    fast, no database: every target text is in the migration exactly once
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import waiting_sql_mutants as W  # noqa: E402

W.MIG = "supabase/migrations/20261206000200_beta_parts_karaoke_community.sql"
W.TEST = "supabase/tests/test_beta_parts_1206.py"
W.SCRATCH = W.ROOT / ".mut-beta-parts"
W.RUN_TMP = W.base.BASE_TEMP / f"beta-parts-mut-{os.getpid()}"

W.MUTANTS[:] = [
    ("the karaoke label is not the page's word", "('karaoke', 'Karaoke')",
     "('karaoke', 'karaoke')"),
    ("the community label is not the page's word", "('community', 'Community')",
     "('community', 'Communities')"),
    ("the missing-table guard is off", "  if to_regclass('ryagram_private.beta_parts') is null then",
     "  if false then"),
]

if __name__ == "__main__":
    if "--check-targets" in sys.argv:
        b = W.targets_bad()
        print("targets ok" if not b else f"BAD TARGETS: {b}")
        sys.exit(1 if b else 0)
    sys.exit(W.run([a for a in sys.argv[1:] if not a.startswith("--")] or None))
