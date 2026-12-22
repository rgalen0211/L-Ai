"""Must-fail proof for supabase/tests/test_community_posts_1221.py: each mutant breaks ONE rule of Community version 1's posts (migration
20261221000100_community_posts.sql and its undo, NOT APPLIED) in a scratch copy, and the SQL tests must then FAIL on an assertion.
BUILDER 2026-12-21 (CC1 paste, Community v1, item 1c). Run from the repo root with the pgserver venv and TEMP on D::
    pgvenv/Scripts/python tests/community_posts_sql_mutants.py                    every mutant
    pgvenv/Scripts/python tests/community_posts_sql_mutants.py --check-targets    fast, no database: every target text is in its file exactly once
Reuses the runner of tests/waiting_sql_mutants.py (scratch copy of supabase/, own temp per run, the pgserver folder deleted before the next mutant, CAUGHT only on
an assertion failure, the unmutated copy must pass first). The tree itself is never edited. ONE runner at a time in a tree.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import waiting_sql_mutants as W  # noqa: E402

W.MIG = "supabase/migrations/20261221000100_community_posts.sql"
UNDO = "supabase/rollbacks/20261221000100_community_posts_rollback.sql"
W.TEST = "supabase/tests/test_community_posts_1221.py"
W.SCRATCH = W.ROOT / ".mut-community-posts"
W.RUN_TMP = W.base.BASE_TEMP / f"community-posts-mut-{os.getpid()}"
os.environ["COMMUNITY_REPO_ROOT"] = str(W.ROOT)          # the seed file and the node half of the parity test are read from the tree (the scratch holds supabase/ only)

W.MUTANTS[:] = [
    ('the feed shows a waiting post', "  select p.status = 'public'\n", "  select p.status in ('public', 'waiting_review')\n"),
    ('the hidden list is not filtered',
     "     and not exists (select 1 from public.community_hidden h where h.item_kind = p.item_kind and h.item_id = p.id)\n     and", "     and true\n     and"),
    ('the posting switch is ignored', '  if not r.posts_open and not ryagram_private.is_app_admin() then', '  if false then'),
    ('a film from data the person uploaded is allowed', '  if f.uploaded_data then', '  if false then'),
    ('missing dimensions skip the bytes check', '  if a.bytes > r.film_max_mb::bigint * 1000000\n',
     '  if (a.width is not null and a.height is not null and a.duration_s is not null and a.bytes > r.film_max_mb::bigint * 1000000)\n'),
    ('blocked names are skipped', [
        (W.MIG, "ryagram_private.community_fold(b.name) <> '' and (' ' || ryagram_private.community_fold(t) || ' ')", "false and (' ' || ryagram_private.community_fold(t) || ' ')"),
        (W.MIG, "ryagram_private.community_fold(b.name) <> '' and (' ' || ryagram_private.community_fold(s.val) || ' ')", "false and (' ' || ryagram_private.community_fold(s.val) || ' ')")]),
    ('connect_runner can post', [
        (W.MIG, 'public.admin_community_blocked_name(text, boolean), public.admin_community_seed(jsonb) to authenticated;',
         'public.admin_community_blocked_name(text, boolean), public.admin_community_seed(jsonb) to authenticated, connect_runner;'),
        (W.MIG, "  if exists (select 1 from pg_roles where rolname = 'connect_runner') then        -- a connected AI", "  if false then        -- a connected AI")]),
    ('the connect_runner grant on the two public reads is missing',
     "    grant execute on function public.community_feed(text, timestamptz, int), public.community_profile(text) to connect_runner;\n", "    null;\n"),
    ("the undo deletes people's posts", [
        (UNDO, "     and (exists (select 1 from public.community_posts where seed_key is null) or exists (select 1 from public.community_profiles where not official)) then",
         "     and false then")]),
]

if __name__ == "__main__":
    if "--check-targets" in sys.argv:
        b = W.targets_bad()
        print("targets ok" if not b else f"BAD TARGETS: {b}")
        sys.exit(1 if b else 0)
    sys.exit(W.run([a for a in sys.argv[1:] if not a.startswith("--")] or None))
