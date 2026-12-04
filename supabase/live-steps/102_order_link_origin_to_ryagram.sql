-- DOMAIN MOVE: ORDER DELIVERY LINKS MOVE TO https://ryagram.com (BUILDER 2026-12-04). LAUNCH ONLY, WITH RYAN'S YES.
-- WHEN: in the SAME step as SITE_URL=https://ryagram.com on the functions (CC1 15:33: the plan's step 4 flip), and ONLY after https://ryagram.com/app/ serves.
-- Needs: live step 96 in (migration 20261203000200_order_link_origin.sql). It changes ONE value: ops_settings.site_origin. Nothing else.
-- If the column is missing, or the value is something other than today's https://uselai.com or https://ryagram.com, it stops with one sentence that starts
-- with 'STOP:' and NOTHING is changed. Running it twice is fine.
-- UNDO at any minute: live-steps/103_order_link_origin_back_to_uselai.sql (delivery links say https://uselai.com again; nothing is deleted).
begin;

do $do$
declare now_origin text;
begin
  if not exists (select 1 from information_schema.columns where table_schema = 'public' and table_name = 'ops_settings' and column_name = 'site_origin') then
    raise exception 'STOP: the settings row has no site_origin yet (live step 96 first). Nothing was changed.';
  end if;
  select s.site_origin into now_origin from public.ops_settings s where s.id;
  if now_origin is null then
    raise exception 'STOP: there is no settings row. Nothing was changed.';
  end if;
  if now_origin not in ('https://uselai.com', 'https://ryagram.com') then
    raise exception 'STOP: the delivery-link origin is %, which is neither https://uselai.com nor https://ryagram.com; ask BUILDER. Nothing was changed.', now_origin;
  end if;
  update public.ops_settings set site_origin = 'https://ryagram.com' where id;
end $do$;

commit;

-- What it says now (read it: https://ryagram.com):
select s.site_origin as delivery_links_start_with from public.ops_settings s where s.id;
