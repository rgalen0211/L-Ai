-- UNDO of 20261206000300_community_reports.sql (BUILDER 2026-12-06): the report table, the hidden list, the rules row and the four calls go; nothing else.
-- REFUSES while any report row exists, so nothing a person reported is lost by accident: read them first with admin_community_reports_list, then, only if
-- Ryan says so, delete them (delete from public.community_reports;) and run this again. After it, step 106 says STOP.
begin;

do $do$
declare n int;
begin
  if to_regclass('public.community_reports') is not null then
    select count(*) into n from public.community_reports;
    if n > 0 then
      raise exception 'There are % Community reports: read them first, and remove them only on Ryan''s word. Nothing was changed.', n;
    end if;
  end if;
end $do$;

drop function if exists public.admin_community_item_decide(text, text, text);
drop function if exists public.admin_community_reports_list(text, int);
drop function if exists public.community_hidden_list();
drop function if exists public.my_community_report_add(text, text, text, text);
drop table if exists public.community_hidden;
drop table if exists public.community_reports;
drop table if exists ryagram_private.community_report_rules;

select ryagram_private.gate_apply();
commit;
