"""Must-fail proof for supabase/tests/test_training_review_guard_1204.py: each mutant breaks ONE rule of migration 20261204000200_training_review_guard.sql (the review guard on the
training rewards) in a scratch copy and the SQL tests must then FAIL. BUILDER 2026-12-04. Run from the repo root with the pgserver venv and TEMP on D:
    pgvenv/Scripts/python tests/training_review_guard_sql_mutants.py [--check-targets] [mutant name ...]
Reuses the runner of tests/waiting_sql_mutants.py (own temp per run, the pgserver folder deleted before the next mutant, CAUGHT only on an assertion failure, baseline first). ONE runner at a time in a tree.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import waiting_sql_mutants as W  # noqa: E402

W.MIG = "supabase/migrations/20261204000200_training_review_guard.sql"
W.TEST = "supabase/tests/test_training_review_guard_1204.py"
W.SCRATCH = W.ROOT / ".mut_training_review_guard"
W.RUN_TMP = W.base.BASE_TEMP / f"training_review_guard-mut-{os.getpid()}"

W.MUTANTS[:] = [
    ('the guard never holds', "  if paid + p_tenths <= coalesce(limit_tenths, 0) then", "  if true then"),
    ('the share is ten times bigger', "(c.everyone_week_credits * 10 * r.day_share_percent) / 100", "(c.everyone_week_credits * 10 * r.day_share_percent) / 10"),
    ('checked-match pay is not counted', "where x.owner_id = p_owner and x.released_at > now() - interval '24 hours'), 0)", "where x.owner_id = p_owner and false), 0)"),
    ('the review row is not written', "  insert into public.training_reviews (path, award_id, owner_id, tenths, paid_day_tenths) values (p_path, p_award, p_owner, p_tenths, paid);\n  return true;",
     "  return true;"),
    ('a pay decision does not let it through', "    return d is distinct from 'pay';", "    return true;"),
    # not a mutant: 'a decline lets it through' (return d is null) is EQUIVALENT, a declined award is already cancelled by the decision, so no release loop selects it
    ('decline does not cancel a checked match', "      insert into public.match_label_cancels (award_id, note) values (p_award, 'declined at review: ' || left(btrim(p_note), 170)) on conflict (award_id) do nothing;",
     "      null;"),
    ('decline does not reverse a calibrate award', "        select w.owner_id, w.round_id, 'reversal', -w.tenths, w.id, 'declined at review: ' || left(btrim(p_note), 170) from public.calibrate_awards w\n         where w.id = p_award",
     "        select w.owner_id, w.round_id, 'reversal', -w.tenths, w.id, 'declined at review: ' || left(btrim(p_note), 170) from public.calibrate_awards w\n         where false and w.id = p_award"),
    ('a decision may be changed', "  if v.decision is not null then\n    raise exception 'That award was already decided.'", "  if false then\n    raise exception 'That award was already decided.'"),
    ('anyone may decide', "declare me uuid := ryagram_private.require_admin(); v public.training_reviews;", "declare me uuid := auth.uid(); v public.training_reviews;"),
    ('the checked-match loop is not guarded', "    execute replace(def, o1, n1);", "    null;"),
    ('the calibrate loop is not guarded', "    execute replace(def, o2, n2);", "    null;"),
    ('a drifted loop is changed anyway', "(length(def) - length(replace(def, o1, ''))) / length(o1) <> 1 then", "false then"),
    ('a take-back lowers the day below 0', "where m.owner_id = p_owner and m.created_at > now() - interval '24 hours'), 0), 0));", "where m.owner_id = p_owner and m.created_at > now() - interval '24 hours'), 0), -1000));"),
    ('the undo carries on past an unexpected guard', [("supabase/rollbacks/20261204000200_training_review_guard_rollback.sql",
      "  elsif position('training_review_holds' in def) > 0 then\n    raise exception 'match_labels_release_owner calls",
      "  elsif false then\n    raise exception 'match_labels_release_owner calls")]),
    ('a CR LF checkout is not compared like with like', "  o1 := replace(o1, chr(13), ''); n1 := replace(n1, chr(13), '');", "  null;"),
    ('an API role may call the guard', "revoke execute on function ryagram_private.training_review_holds(text, bigint, uuid, int), ryagram_private.match_labels_release_owner(uuid)",
     "grant execute on function ryagram_private.training_review_holds(text, bigint, uuid, int) to authenticated; revoke execute on function ryagram_private.match_labels_release_owner(uuid)"),
]

if __name__ == "__main__":
    if "--check-targets" in sys.argv:
        b = W.targets_bad()
        print("targets ok" if not b else f"BAD TARGETS: {b}")
        sys.exit(1 if b else 0)
    sys.exit(W.run([a for a in sys.argv[1:] if not a.startswith("--")] or None))
