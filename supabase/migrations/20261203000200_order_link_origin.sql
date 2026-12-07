-- THE DELIVERY LINK'S ORIGIN COMES FROM A SETTINGS ROW (BUILDER, 2026-12-03; Ryan's 09:3x order: domain-move STEP 0 prep, proposals/DOMAIN-MOVE-PLAN-1127.md section 2C).
-- NOT APPLIED: a LIVE STEP Ryan takes (checklist C2 of proposals/BUILDER-USELAI-BREAKDOWN-AUDIT-1206.md).
-- 12-06 (BUILDER, under Ryan's 21:24 decision: uselai.com is SHUT DOWN at its next renewal; the site already runs on https://ryagram.com): the default is now 'https://ryagram.com'.
--       So APPLYING THIS MOVES EVERY ORDER'S DELIVERY LINK to https://ryagram.com/app/#/delivery/<id> by itself (the settings row gets the default as the column is added).
--       Apply it only while https://ryagram.com/app/ serves. No separate flip step: live step 102 is now a read-only check, step 103 (back to uselai.com) is retired.
-- WHAT: ops_settings gets ONE new column, site_origin, default 'https://ryagram.com' (a bare https origin: no path, no trailing slash, no port, lower case; the check refuses anything else).
--       The check is a shape rule, not a list of sites: https://uselai.com still passes it until the lapse (Ryan's step D), so nothing written earlier breaks; no step writes it.
--       ryagram_private.order_status() is redefined with exactly its old text except one expression: the link's origin is read from that column instead of being written in
--       (with https://ryagram.com as the fallback if the settings row were ever missing).
-- A LATER MOVE: update public.ops_settings set site_origin = 'https://NEW' where id;   it changes every delivery link at once.
-- Nothing else: no new table, no grant (ops_settings stays closed to every API role, order_status keeps its grants), no trigger, nothing that sends anything.
-- Safe to run twice? No: the column add would fail the second time (like every column add here); the live check says whether it is in. Needs 20261017000600_pipe1_orders.sql and 20261010000100_ops_readiness.sql.
-- Check: supabase/live-steps/96_order_link_origin_check.sql. Undo: supabase/rollbacks/20261203000200_order_link_origin_rollback.sql.

begin;
alter table public.ops_settings add column site_origin text not null default 'https://ryagram.com'
  check (site_origin ~ '^https://[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$');

create or replace function ryagram_private.order_status(p_owner uuid, p_order uuid) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare
  o public.render_orders;
  d public.render_deliveries;
begin
  select * into o from public.render_orders where id = p_order and owner_id = p_owner;
  if not found then
    raise exception 'Order not found.' using errcode = 'PT404';
  end if;
  select * into d from public.render_deliveries where order_id = o.id;
  return jsonb_build_object(
    'id', o.id, 'state', o.state, 'want', o.want, 'source', o.source, 'error_code', o.error_code,
    'created_at', o.created_at, 'ended_at', o.ended_at, 'project_id', o.project_id, 'version_id', o.version_id,
    'stages', coalesce((select jsonb_agg(jsonb_build_object('stage', s.stage, 'state', s.state, 'credits_quoted', s.credits_quoted,
                                                           'error_code', s.error_code, 'job_id', s.job_id) order by s.stage)
                         from public.render_stages s where s.order_id = o.id), '[]'::jsonb),
    'delivery', case when d.id is null then null else jsonb_build_object(
      'id', d.id, 'label', d.label, 'expires_at', d.expires_at, 'deleted', d.deleted_at is not null,
      'link', coalesce((select st.site_origin from public.ops_settings st where st.id), 'https://ryagram.com') || '/app/#/delivery/' || d.id) end);
end $$;

select ryagram_private.gate_apply();                       -- like every migration after the waiting list: the line is always last
commit;
