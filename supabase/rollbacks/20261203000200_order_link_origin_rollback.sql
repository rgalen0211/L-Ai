-- THE DELIVERY LINK'S ORIGIN FROM A SETTINGS ROW: the exact undo of migrations/20261203000200_order_link_origin.sql. NOT a migration: it lives outside migrations/ so nothing applies it by accident.
-- It puts ryagram_private.order_status() back to its old text (the origin written in as https://uselai.com) and drops the site_origin column. Nothing else.
-- REFUSES while site_origin is not the migration's default https://ryagram.com: if someone changed the value by hand, put it back first, so no one's links change by surprise.
-- WARNING (12-06, uselai.com is shut down at its next renewal): the old text sends delivery links to https://uselai.com again. That works only while uselai.com
-- still forwards to ryagram.com. After the lapse do NOT run this: fix forward with a new migration instead (ask BUILDER).

begin;
do $$
begin
  if exists (select 1 from information_schema.columns where table_schema = 'public' and table_name = 'ops_settings' and column_name = 'site_origin')
     and exists (select 1 from public.ops_settings s where s.id and to_jsonb(s) ->> 'site_origin' is distinct from 'https://ryagram.com') then   -- read through to_jsonb, so a second undo (column gone) still plans
    raise exception 'site_origin is not https://ryagram.com: set it back first, then run this undo.';
  end if;
end $$;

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
      'link', 'https://uselai.com/app/#/delivery/' || d.id) end);
end $$;

alter table public.ops_settings drop column if exists site_origin;
commit;
