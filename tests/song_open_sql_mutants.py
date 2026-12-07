"""Must-fail proof for supabase/tests/test_song_open_1206.py: each mutant breaks ONE rule of migration 20261206000500_song_requests_open.sql (NOT APPLIED)
in a scratch copy; the SQL test must then FAIL on an assertion. BUILDER 2026-12-07 (CC2 09:57: no SQL fault runner for 000500).
Reuses the runner of tests/waiting_sql_mutants.py (scratch copy, own temp per run, CAUGHT only on an assertion failure, baseline first). The tree itself is never
edited. ONE runner at a time in a tree. Run from the repo root with the pgserver venv and TEMP on D:
    pgvenv/Scripts/python Ryagram-scratch/BUILDER/wt-lai-song/tests/song_open_sql_mutants.py                    every mutant
    pgvenv/Scripts/python Ryagram-scratch/BUILDER/wt-lai-song/tests/song_open_sql_mutants.py --check-targets    fast, no database: every target text is in the migration exactly once
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import waiting_sql_mutants as W  # noqa: E402

W.MIG = "supabase/migrations/20261206000500_song_requests_open.sql"
W.TEST = "supabase/tests/test_song_open_1206.py"
W.SCRATCH = W.ROOT / ".mut-song-open"
W.RUN_TMP = W.base.BASE_TEMP / f"song-open-mut-{os.getpid()}"

W.MUTANTS[:] = [
    ("the song refusal is not taken out", "  execute replace(def, clause, marker);",
     "  execute def;"),
    ("the exactly-once guard is off", "  if n <> 1 then",
     "  if n < 0 then"),
    ("Windows line ends are not made plain first", "  def := replace(pg_get_functiondef(fn), chr(13), '');",
     "  def := pg_get_functiondef(fn);"),
    ("gate_apply dropped", "select ryagram_private.gate_apply();",
     "select 1;"),
]

if __name__ == "__main__":
    if "--check-targets" in sys.argv:
        b = W.targets_bad()
        print("targets ok" if not b else f"BAD TARGETS: {b}")
        sys.exit(1 if b else 0)
    sys.exit(W.run([a for a in sys.argv[1:] if not a.startswith("--")] or None))
