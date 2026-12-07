"""Must-fail proof for supabase/tests/test_order_link_origin_flip_1204.py: each mutant breaks ONE rule of live step 102 (now a read-only check that delivery links
are on https://ryagram.com) or of the retired step 103 (it must always STOP) in a scratch copy, and the SQL tests must then FAIL. BUILDER 2026-12-04, re-aimed 12-06
(uselai.com shutdown, Ryan 21:24). Run from the repo root with the pgserver venv and TEMP on D:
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
RETIRED = "supabase/live-steps/103_order_link_origin_back_to_uselai.sql"

STEP96 = "  if not exists (select 1 from information_schema.columns where table_schema = 'public' and table_name = 'ops_settings' and column_name = 'site_origin') then\n    raise exception 'STOP: the settings row has no site_origin yet"
VALUE_IF = "  if now_origin <> 'https://ryagram.com' then\n"
STOP103 = "  raise exception 'STOP: live step 103 is retired (uselai.com is being shut down, Ryan 12-06). Delivery links stay on https://ryagram.com. Nothing was changed.';"

W.MUTANTS[:] = [
    ('102 writes the value after its checks', "  end if;\nend $do$;", "  end if;\n  update public.ops_settings set site_origin = 'https://ryagram.com' where id;\nend $do$;"),
    ('102 repairs uselai.com by writing instead of stopping', VALUE_IF + "    raise exception 'STOP: the delivery-link origin is %, not https://ryagram.com; ask BUILDER. Nothing was changed.', now_origin;",
     "  if now_origin = 'https://uselai.com' then\n    update public.ops_settings set site_origin = 'https://ryagram.com' where id;\n  elsif now_origin <> 'https://ryagram.com' then\n    raise exception 'STOP: the delivery-link origin is %, not https://ryagram.com; ask BUILDER. Nothing was changed.', now_origin;"),
    ('102 still accepts uselai.com', VALUE_IF, "  if now_origin not in ('https://ryagram.com', 'https://uselai.com') then\n"),
    ('102 stops on the right value', VALUE_IF, "  if now_origin = 'https://ryagram.com' then\n"),
    ('102 does not look for step 96', STEP96, "  if false then\n    raise exception 'STOP: the settings row has no site_origin yet"),
    ('103 writes uselai.com again (the old undo)', [(RETIRED, STOP103, "  update public.ops_settings set site_origin = 'https://uselai.com' where id;")]),
    ('103 no longer stops', [(RETIRED, STOP103, "  null;")]),
    ('103 stops without saying it is retired', [(RETIRED, STOP103, STOP103.replace("live step 103 is retired", "live step 103 is paused"))]),
]

if __name__ == "__main__":
    if "--check-targets" in sys.argv:
        b = W.targets_bad()
        print("targets ok" if not b else f"BAD TARGETS: {b}")
        sys.exit(1 if b else 0)
    sys.exit(W.run([a for a in sys.argv[1:] if not a.startswith("--")] or None))
