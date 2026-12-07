-- ORDER DELIVERY LINKS ARE ON https://ryagram.com: A READ-ONLY CHECK (BUILDER 2026-12-04; 12-06 under Ryan's 21:24 decision that uselai.com is shut down at its next renewal).
-- It CHANGES NOTHING: no update, no begin/commit. Run it right after live step 96 (migration 20261203000200_order_link_origin.sql), whose default is now
-- https://ryagram.com, so the migration itself moved the links; this step only confirms it in one line. (Until 12-06 this step wrote the value; it no longer has to.)
-- If the column is missing, or the value is anything other than https://ryagram.com (https://uselai.com included), it stops with one sentence that starts
-- with 'STOP:' and NOTHING is changed: then ask BUILDER, do not set it by hand. Running it twice is fine.
-- There is no undo step: live step 103 (back to uselai.com) is retired, because uselai.com is going away.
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
  if now_origin <> 'https://ryagram.com' then
    raise exception 'STOP: the delivery-link origin is %, not https://ryagram.com; ask BUILDER. Nothing was changed.', now_origin;
  end if;
end $do$;

-- What it says (read it: https://ryagram.com):
select s.site_origin as delivery_links_start_with from public.ops_settings s where s.id;
