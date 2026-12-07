"""Must-fail proof for supabase/tests/test_ai_turn_contact_1206.py: each mutant breaks ONE rule of the AI editor's turn reservation as migration
20261206000100_ai_turn_contact.sql writes it (NOT APPLIED), in a scratch copy; the SQL test must then FAIL on an assertion. BUILDER 2026-12-07 (CC2 09:57: no SQL fault runner for 000100).
Reuses the runner of tests/waiting_sql_mutants.py (scratch copy, own temp per run, CAUGHT only on an assertion failure, baseline first). The tree itself is never
edited. ONE runner at a time in a tree. Run from the repo root with the pgserver venv and TEMP on D:
    pgvenv/Scripts/python Ryagram-scratch/BUILDER/wt-lai-aiturn/tests/ai_turn_contact_sql_mutants.py                    every mutant
    pgvenv/Scripts/python Ryagram-scratch/BUILDER/wt-lai-aiturn/tests/ai_turn_contact_sql_mutants.py --check-targets    fast, no database: every target text is in the migration exactly once
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import waiting_sql_mutants as W  # noqa: E402

W.MIG = "supabase/migrations/20261206000100_ai_turn_contact.sql"
W.TEST = "supabase/tests/test_ai_turn_contact_1206.py"
W.SCRATCH = W.ROOT / ".mut-ai-turn-contact"
W.RUN_TMP = W.base.BASE_TEMP / f"ai-turn-contact-mut-{os.getpid()}"

# The SQL test reads tests/contact-address.json (the repo root's tests/), but the shared harness copies only supabase/ into its scratch and
# leaves tests/ empty, so the unmutated test could not find it (CC2 12-07 10:19: BASELINE FAILED). Copy it in after the harness copies
# supabase/, without changing the shared harness for every other runner.
import shutil  # noqa: E402
import types  # noqa: E402


def _copytree_and_contact(src, dst, **kw):
    out = shutil.copytree(src, dst, **kw)
    (W.SCRATCH / "tests").mkdir(parents=True, exist_ok=True)
    shutil.copy2(W.ROOT / "tests" / "contact-address.json", W.SCRATCH / "tests" / "contact-address.json")
    return out


W.shutil = types.SimpleNamespace(rmtree=shutil.rmtree, copytree=_copytree_and_contact)

W.MUTANTS[:] = [
    ("the cap message names a wrong address", "or write to hello@ryagram.com.'",
     "or write to hello@ryagram.co.'"),
    ("the switch-off check removed", "  if not ctl.ai_enabled then",
     "  if false then"),
    ("the project cap ignored", ">= ctl.ai_project_cap_usd then",
     ">= ctl.ai_project_cap_usd * 1000 then"),
    ("the daily limit ignored", ">= ctl.ai_turns_per_day then",
     ">= ctl.ai_turns_per_day * 1000 then"),
    ("gate_apply dropped", "select ryagram_private.gate_apply();",
     "select 1;"),
]

if __name__ == "__main__":
    if "--check-targets" in sys.argv:
        b = W.targets_bad()
        print("targets ok" if not b else f"BAD TARGETS: {b}")
        sys.exit(1 if b else 0)
    sys.exit(W.run([a for a in sys.argv[1:] if not a.startswith("--")] or None))
