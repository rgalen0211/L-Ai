-- UNDO of live-steps/102: order delivery links say https://uselai.com again (BUILDER 2026-12-04). Safe at any minute, and twice. Nothing is deleted.
-- Undo SITE_URL on the functions in the same window, so every link says the same address.
-- If the column is missing, or the value is something other than https://ryagram.com or https://uselai.com, it stops with one 'STOP:' sentence and changes nothing.
begin;

do $do$
declare now_origin text;
begin
  if not exists (select 1 from information_schema.columns where table_schema = 'public' and table_name = 'ops_settings' and column_name = 'site_origin') then
    raise exception 'STOP: the settings row has no site_origin (live step 96 is not in; nothing to undo). Nothing was changed.';
  end if;
  select s.site_origin into now_origin from public.ops_settings s where s.id;
  if now_origin is null or now_origin not in ('https://uselai.com', 'https://ryagram.com') then
    raise exception 'STOP: the delivery-link origin is %, which is neither https://ryagram.com nor https://uselai.com; ask BUILDER. Nothing was changed.', coalesce(now_origin, 'missing');
  end if;
  update public.ops_settings set site_origin = 'https://uselai.com' where id;
end $do$;

commit;

-- What it says now (read it: https://uselai.com):
select s.site_origin as delivery_links_start_with from public.ops_settings s where s.id;
