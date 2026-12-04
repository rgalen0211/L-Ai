"""Must-fail proof for supabase/tests/test_order_link_origin_flip_1204.py: each mutant breaks ONE check or change of live steps 102 (delivery links to https://ryagram.com)
and 103 (back) in a scratch copy and the SQL tests must then FAIL. BUILDER 2026-12-04. Run from the repo root with the pgserver venv and TEMP on D:
    pgvenv/Scripts/python tests/order_link_origin_flip_mutants.py [--check-targets] [mutant name ...]
Reuses the runner of tests/waiting_sql_mutants.py (own temp per run, CAUGHT only on an assertion failure, baseline first). ONE runner at a time in a tree.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import waiting_sql_mutants as W  # noqa: E402

W.MIG = "supabase/live-steps/102_order_link_origin_to_ryagram.sql"
W.TEST = "supabase/tests/test_order_link_origin_flip_1204.py"
W.SCRATCH = W.ROOT / ".mut_order_link_origin_flip"
W.RUN_TMP = W.base.BASE_TEMP / f"order_link_origin_flip-mut-{os.getpid()}"
BACK = "supabase/live-steps/103_order_link_origin_back_to_uselai.sql"

W.MUTANTS[:] = [
    ('102 writes the wrong address', "  update public.ops_settings set site_origin = 'https://ryagram.com' where id;", "  update public.ops_settings set site_origin = 'https://www.ryagram.com' where id;"),
    ('102 does not write at all', "  update public.ops_settings set site_origin = 'https://ryagram.com' where id;", "  null;"),
    ('102 also moves another setting', "  update public.ops_settings set site_origin = 'https://ryagram.com' where id;",
     "  update public.ops_settings set site_origin = 'https://ryagram.com', calibrate_enabled = true where id;"),
    ('102 does not look for step 96', "  if not exists (select 1 from information_schema.columns where table_schema = 'public' and table_name = 'ops_settings' and column_name = 'site_origin') then\n    raise exception 'STOP: the settings row has no site_origin yet",
     "  if false then\n    raise exception 'STOP: the settings row has no site_origin yet"),
    ('102 overwrites an unexpected value', "  if now_origin not in ('https://uselai.com', 'https://ryagram.com') then", "  if false then"),
    ('103 does not write back', [(BACK, "  update public.ops_settings set site_origin = 'https://uselai.com' where id;", "  null;")]),
    ('103 does not look for step 96', [(BACK, "  if not exists (select 1 from information_schema.columns where table_schema = 'public' and table_name = 'ops_settings' and column_name = 'site_origin') then\n    raise exception 'STOP: the settings row has no site_origin (live step 96",
      "  if false then\n    raise exception 'STOP: the settings row has no site_origin (live step 96")]),
    ('103 overwrites an unexpected value', [(BACK, "  if now_origin is null or now_origin not in ('https://uselai.com', 'https://ryagram.com') then", "  if now_origin is null then")]),
]

if __name__ == "__main__":
    if "--check-targets" in sys.argv:
        b = W.targets_bad()
        print("targets ok" if not b else f"BAD TARGETS: {b}")
        sys.exit(1 if b else 0)
    sys.exit(W.run([a for a in sys.argv[1:] if not a.startswith("--")] or None))
