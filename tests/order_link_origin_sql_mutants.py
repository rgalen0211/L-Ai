"""Must-fail proof for supabase/tests/test_order_link_origin_1203.py: each mutant breaks ONE rule of the delivery link's origin (the migration, its rollback or its live check) in a scratch copy and the SQL tests must FAIL.
Run from the repo root with the pgserver venv and TEMP on D: (PYTHONPATH with the yaml shim for the venv):
    pgvenv/Scripts/python tests/order_link_origin_sql_mutants.py [--check-targets] [mutant name ...]
Reuses the runner of tests/waiting_sql_mutants.py (own temp per run, the pgserver folder deleted before the next mutant, CAUGHT only on an assertion failure, baseline first). ONE runner at a time in a tree.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import waiting_sql_mutants as W  # noqa: E402

M = "supabase/migrations/20261203000200_order_link_origin.sql"
R = "supabase/rollbacks/20261203000200_order_link_origin_rollback.sql"
C = "supabase/live-steps/96_order_link_origin_check.sql"
W.MIG = M
W.TEST = "supabase/tests/test_order_link_origin_1203.py"
W.SCRATCH = W.ROOT / ".mut_origin"
W.RUN_TMP = W.base.BASE_TEMP / f"origin-mut-{os.getpid()}"

NEW_LINK = "'link', coalesce((select st.site_origin from public.ops_settings st where st.id), 'https://ryagram.com') || '/app/#/delivery/' || d.id) end);"
OLD_LINK = "'link', 'https://uselai.com/app/#/delivery/' || d.id) end);"
CHECK_RE = "check (site_origin ~ '^https://[a-z0-9]([a-z0-9-]*[a-z0-9])?(\\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$');"
GUARD = "     and exists (select 1 from public.ops_settings s where s.id and to_jsonb(s) ->> 'site_origin' is distinct from 'https://ryagram.com') then"
W.MUTANTS[:] = [
    ("the default is not https://ryagram.com", [(M, "site_origin text not null default 'https://ryagram.com'", "site_origin text not null default 'https://ryagram.example'")]),
    ("the default is back on uselai.com (12-06: the shut-down site)", [(M, "site_origin text not null default 'https://ryagram.com'", "site_origin text not null default 'https://uselai.com'")]),
    ("the fallback is still uselai.com", [(M, "where st.id), 'https://ryagram.com') || '/app/#/delivery/'", "where st.id), 'https://uselai.com') || '/app/#/delivery/'")]),
    ("the link keeps the old origin written in (the setting is ignored)", [(M, NEW_LINK, OLD_LINK)]),
    ("the link drops the /app/ path", [(M, "|| '/app/#/delivery/' || d.id) end);", "|| '/#/delivery/' || d.id) end);")]),
    ("the link loses the hash and so the page route", [(M, "|| '/app/#/delivery/' || d.id) end);", "|| '/app/delivery/' || d.id) end);")]),
    ("the column allows a trailing slash", [(M, CHECK_RE, "check (site_origin ~ '^https://[a-z0-9]([a-z0-9-]*[a-z0-9])?(\\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+/?$');")]),
    ("the column allows plain http", [(M, CHECK_RE, "check (site_origin ~ '^https?://[a-z0-9]([a-z0-9-]*[a-z0-9])?(\\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$');")]),
    ("the column has no check at all", [(M, "\n  " + CHECK_RE, ";")]),
    ("the column may be null", [(M, "site_origin text not null default", "site_origin text default")]),
    ("order_status loses security definer", [(M, "language plpgsql stable security definer set search_path = '' as $$\ndeclare\n  o public.render_orders;\n  d public.render_deliveries;\nbegin\n  select * into o from public.render_orders where id = p_order and owner_id = p_owner;",
      "language plpgsql stable security invoker set search_path = '' as $$\ndeclare\n  o public.render_orders;\n  d public.render_deliveries;\nbegin\n  select * into o from public.render_orders where id = p_order and owner_id = p_owner;")]),
    ("order_status stops checking the owner", [(M, "  select * into o from public.render_orders where id = p_order and owner_id = p_owner;\n  if not found then\n    raise exception 'Order not found.' using errcode = 'PT404';\n  end if;\n  select * into d from public.render_deliveries where order_id = o.id;\n  return jsonb_build_object(\n    'id', o.id, 'state', o.state, 'want', o.want, 'source', o.source, 'error_code', o.error_code,\n    'created_at', o.created_at, 'ended_at', o.ended_at, 'project_id', o.project_id, 'version_id', o.version_id,\n    'stages', coalesce((select jsonb_agg(jsonb_build_object('stage', s.stage, 'state', s.state, 'credits_quoted', s.credits_quoted,\n                                                           'error_code', s.error_code, 'job_id', s.job_id) order by s.stage)\n                         from public.render_stages s where s.order_id = o.id), '[]'::jsonb),\n    'delivery', case when d.id is null then null else jsonb_build_object(\n      'id', d.id, 'label', d.label, 'expires_at', d.expires_at, 'deleted', d.deleted_at is not null,\n      " + NEW_LINK,
      "  select * into o from public.render_orders where id = p_order;\n  if not found then\n    raise exception 'Order not found.' using errcode = 'PT404';\n  end if;\n  select * into d from public.render_deliveries where order_id = o.id;\n  return jsonb_build_object(\n    'id', o.id, 'state', o.state, 'want', o.want, 'source', o.source, 'error_code', o.error_code,\n    'created_at', o.created_at, 'ended_at', o.ended_at, 'project_id', o.project_id, 'version_id', o.version_id,\n    'stages', coalesce((select jsonb_agg(jsonb_build_object('stage', s.stage, 'state', s.state, 'credits_quoted', s.credits_quoted,\n                                                           'error_code', s.error_code, 'job_id', s.job_id) order by s.stage)\n                         from public.render_stages s where s.order_id = o.id), '[]'::jsonb),\n    'delivery', case when d.id is null then null else jsonb_build_object(\n      'id', d.id, 'label', d.label, 'expires_at', d.expires_at, 'deleted', d.deleted_at is not null,\n      " + NEW_LINK)]),
    ("order_status grows an extra key", [(M, "'id', d.id, 'label', d.label, 'expires_at', d.expires_at, 'deleted', d.deleted_at is not null,\n      " + NEW_LINK,
      "'id', d.id, 'label', d.label, 'expires_at', d.expires_at, 'deleted', d.deleted_at is not null, 'origin', 'x',\n      " + NEW_LINK)]),
    ("the migration grants the function to the site's role", [(M, "select ryagram_private.gate_apply();", "grant execute on function ryagram_private.order_status(uuid, uuid) to authenticated;\nselect ryagram_private.gate_apply();")]),
    ("the migration opens the settings to the site's role", [(M, "select ryagram_private.gate_apply();", "grant select on public.ops_settings to authenticated;\nselect ryagram_private.gate_apply();")]),
    ("the gate line is not last", [(M, "select ryagram_private.gate_apply();", "select 1;")]),
    ("the rollback does not refuse while the origin is not the default", [(R, GUARD, "     and false then")]),
    ("the rollback's guard still expects uselai.com", [(R, GUARD, GUARD.replace("https://ryagram.com", "https://uselai.com"))]),
    ("the rollback leaves the column", [(R, "alter table public.ops_settings drop column if exists site_origin;", "select 1;")]),
    ("the rollback keeps the new function text", [(R, OLD_LINK, NEW_LINK.replace("st.site_origin", "'https://uselai.com'::text").replace("from public.ops_settings st where st.id", ""))]),
    ("the rollback's old text has a different origin", [(R, OLD_LINK, "'link', 'https://www.uselai.com/app/#/delivery/' || d.id) end);")]),
    ("the rollback drops the whole settings row's other column too", [(R, "alter table public.ops_settings drop column if exists site_origin;", "alter table public.ops_settings drop column if exists site_origin;\nalter table public.ops_settings drop column if exists welcome_credits;")]),
    ("the live check does not look at the default", [(C, " and c.column_default = '''https://ryagram.com''::text'", "")]),
    ("the live check does not look at the row's value", [(C, "to_jsonb(s) ->> 'site_origin' = 'https://ryagram.com'", "true")]),
    ("the live check also takes uselai.com in the row", [(C, "to_jsonb(s) ->> 'site_origin' = 'https://ryagram.com'", "to_jsonb(s) ->> 'site_origin' in ('https://ryagram.com', 'https://uselai.com')")]),
    ("the live check does not look at the fallback", [(C, "\n                        and position('''https://ryagram.com'') || ''/app/#/delivery/''' in pg_get_functiondef(p.oid)) > 0 and position('uselai' in pg_get_functiondef(p.oid)) = 0", "")]),
    ("the live check does not look at grants on the function", [(C, " and has_function_privilege(r.role, p.oid, 'execute'))", " and false)")]),
    # 12-06: the old-origin clause alone is now covered twice (the fallback and the no-uselai clauses also see the old text), so removing it alone is no fault;
    # the real fault is a check that looks at nothing but the setting's name.
    ("the live check looks only for the setting's name, at no origin text", [(C, " and position('''https://uselai.com/app/#/delivery/''' in pg_get_functiondef(p.oid)) = 0\n                        and position('''https://ryagram.com'') || ''/app/#/delivery/''' in pg_get_functiondef(p.oid)) > 0 and position('uselai' in pg_get_functiondef(p.oid)) = 0", "")]),
    ("the live check passes when the column is missing", [(C, "and c.column_name = 'site_origin'), false) as ok", "and c.column_name = 'site_origin'), true) as ok")]),
]

if __name__ == "__main__":
    if "--check-targets" in sys.argv:
        b = W.targets_bad()
        print("targets ok" if not b else f"BAD TARGETS: {b}")
        sys.exit(1 if b else 0)
    sys.exit(W.run([a for a in sys.argv[1:] if not a.startswith("--")] or None))
