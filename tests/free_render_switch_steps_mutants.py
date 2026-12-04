"""Must-fail proof for supabase/tests/test_free_render_switch_steps_1204.py: each mutant breaks ONE check or change of live steps 100 (free renders ON) and 101 (OFF)
in a scratch copy and the SQL tests must then FAIL. BUILDER 2026-12-04. Run from the repo root with the pgserver venv and TEMP on D:
    pgvenv/Scripts/python tests/free_render_switch_steps_mutants.py [--check-targets] [mutant name ...]
Reuses the runner of tests/waiting_sql_mutants.py (own temp per run, CAUGHT only on an assertion failure, baseline first). ONE runner at a time in a tree.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import waiting_sql_mutants as W  # noqa: E402

W.MIG = "supabase/live-steps/100_free_render_switch_ON.sql"
W.TEST = "supabase/tests/test_free_render_switch_steps_1204.py"
W.SCRATCH = W.ROOT / ".mut_free_render_switch_steps"
W.RUN_TMP = W.base.BASE_TEMP / f"free_render_switch_steps-mut-{os.getpid()}"
OFF = "supabase/live-steps/101_free_render_switch_OFF.sql"

W.MUTANTS[:] = [
    ('the file runs with the numbers left empty', "  if budget is null or per_earn is null then", "  if false then"),
    ('an empty pay alone goes in', "  if budget is null or per_earn is null then", "  if budget is null then"),
    ('a budget over 500 goes in', "  if budget not between 0 and 500 then", "  if budget not between 0 and 5000 then"),
    ('a negative budget goes in', "  if budget not between 0 and 500 then", "  if budget not between -10 and 500 then"),
    ('zero credits per report goes in', "  if per_earn not between 1 and 10 then", "  if per_earn not between 0 and 10 then"),
    ('eleven credits per report goes in', "  if per_earn not between 1 and 10 then", "  if per_earn not between 1 and 11 then"),
    ('the old per-account rule is not checked', "like '%lifetime_credits%' then", "like '%no such text%' then"),
    ('a small key is enough', "  if keys < 6 then", "  if keys < 1 then"),
    ('retired key rows count', "calibrate_pack_answers k where not k.retired;", "calibrate_pack_answers k;"),
    ('the guard is never required', "  if need_guard and (to_regprocedure", "  if false and (to_regprocedure"),
    ('need_guard false still requires it', "  if need_guard and (to_regprocedure", "  if (need_guard or true) and (to_regprocedure"),
    ('a guard-less loop passes when the function exists', "                     or pg_get_functiondef('ryagram_private.match_labels_release_owner(uuid)'::regprocedure) not like",
     "                     or false and pg_get_functiondef('ryagram_private.match_labels_release_owner(uuid)'::regprocedure) not like"),
    ('the budget is not set', "  update ryagram_private.free_render_ceiling set everyone_week_credits = budget where id;", "  null;"),
    ('the pay is not set', "set credits_per_earn = per_earn, enabled = true where id;", "set enabled = true where id;"),
    ('the switch is not turned on', "set credits_per_earn = per_earn, enabled = true where id;", "set credits_per_earn = per_earn where id;"),
    # not a mutant: 'a stop changes things first' is EQUIVALENT, the raise rolls back the whole DO block and its transaction
    ('OFF does not turn it off', [(OFF, "update ryagram_private.match_label_rules set enabled = false where id;", "update ryagram_private.match_label_rules set enabled = enabled where id;")]),
    ('OFF also cancels held awards', [(OFF, "update ryagram_private.match_label_rules set enabled = false where id;",
      "update ryagram_private.match_label_rules set enabled = false where id; insert into public.match_label_cancels (award_id, note) select a.id, 'off' from public.match_label_awards a;")]),
    ('OFF also zeroes the pay', [(OFF, "set enabled = false where id;", "set enabled = false, credits_per_earn = 1 where id;")]),
]

if __name__ == "__main__":
    if "--check-targets" in sys.argv:
        b = W.targets_bad()
        print("targets ok" if not b else f"BAD TARGETS: {b}")
        sys.exit(1 if b else 0)
    sys.exit(W.run([a for a in sys.argv[1:] if not a.startswith("--")] or None))
