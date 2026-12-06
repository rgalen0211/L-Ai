-- UNDO of 20261206000600_community_takedown.sql (BUILDER 2026-12-06): the copyright cases, their audit, the rules row, the hidden-list guard and the six calls
-- go; the report button (20261206000300) stays exactly as it was. REFUSES while any copyright case or audit row exists, so no notice, counter-notice or
-- decision is lost by accident: read them first with admin_community_copyright_due and admin_community_copyright_owners, then, only if Ryan says so (and
-- counsel says how long they must be kept), delete them (delete from public.community_copyright_audit; delete from public.community_copyright_cases;) and run
-- this again. After it, step 109 says STOP.
begin;

do $do$
declare n int; a int;
begin
  if to_regclass('public.community_copyright_cases') is not null then
    select count(*) into n from public.community_copyright_cases;
    select count(*) into a from public.community_copyright_audit;
    if n > 0 or a > 0 then
      raise exception 'There are % copyright cases and % audit rows: read them first, and remove them only on Ryan''s word. Nothing was changed.', n, a;
    end if;
  end if;
end $do$;

drop function if exists public.admin_community_copyright_owners();
drop function if exists public.admin_community_copyright_due();
drop function if exists public.admin_community_copyright_take_down(bigint, text);
drop function if exists public.admin_community_copyright_restore(bigint, text);
drop function if exists public.admin_community_copyright_record(bigint, text, date, text);
drop function if exists public.admin_community_copyright_hold(text, text, date, boolean, bigint, uuid, text);
drop trigger if exists community_hidden_case_guard on public.community_hidden;
drop function if exists ryagram_private.community_hidden_case_guard();
drop function if exists ryagram_private.community_held_case(bigint);
drop function if exists ryagram_private.community_case_why(text);
drop table if exists public.community_copyright_audit;
drop table if exists public.community_copyright_cases;
drop function if exists ryagram_private.community_today();
drop function if exists ryagram_private.community_business_day(date, int);
drop table if exists ryagram_private.community_takedown_rules;

select ryagram_private.gate_apply();
commit;
