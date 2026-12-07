-- THE COMMUNITY TAKEDOWN PATH, SERVER HALF (BUILDER branch builder-community-takedown-1206; Ryan 12-06 11:53: "a takedown path (your DMCA draft)"). Ryan's yes,
-- and counsel's answers on addendum item 11a first (the numbers 10, 14 and 3, holidays, the time zone).
-- WHAT IT GIVES: Ryan holds a Community item on a copyright notice (not final), records when the person who shared it was told, a counter-notice and a court
-- action, restores the item from business day 10 after a counter-notice (never with a court action), or takes it down (final, counted against the owner);
-- a due list flags day 14; every act leaves an audit row. Nothing closes an account.
-- ONE read-only SELECT (this file): changes nothing, prints no address. Its FIRST row says PASS or STOP.
-- ORDER: step 106 (the report button) FIRST. Then (1) THIS file: before the change it says STOP, as expected. (2) ONCE: paste ALL of
--   supabase/migrations/20261206000600_community_takedown.sql and Run (one transaction). (3) THIS file again: the FIRST row must say PASS.
-- UNDO (only if CC1 asks): supabase/rollbacks/20261206000600_community_takedown_rollback.sql. It refuses while any case or audit row exists.
-- Undoing step 106 while this is in would fail on the case table's link to the reports: undo this one first.
with c as (
select 2 as n, 'the case table holds an item, its report, its owner, the notice, told, counter-notice and court-action facts, the outcome and two times' as check_name,
       coalesce((select array_agg(column_name::text order by column_name) from information_schema.columns where table_schema = 'public' and table_name = 'community_copyright_cases')
                = array['counter_notice_on', 'court_action', 'created_at', 'decided_at', 'id', 'item_id', 'item_kind', 'notice_complete', 'notice_on', 'outcome',
                        'owner_id', 'report_id', 'uploader_told_on'], false) as ok
union all select 3, 'the audit holds which case, who, what, which day, why and when',
       coalesce((select array_agg(column_name::text order by column_name) from information_schema.columns where table_schema = 'public' and table_name = 'community_copyright_audit')
                = array['action', 'actor_id', 'at', 'case_id', 'id', 'on_day', 'why'], false)
union all select 4, 'the case, the audit and the rules are closed to every API role',
       coalesce((select bool_and(not has_table_privilege(r, to_regclass(t), 'select') and not has_table_privilege(r, to_regclass(t), 'insert'))
                   from unnest(array['anon', 'authenticated', 'service_role']) r,
                        unnest(array['public.community_copyright_cases', 'public.community_copyright_audit', 'ryagram_private.community_takedown_rules']) t), false)
union all select 5, 'the six calls refuse everyone but an admin inside (require_admin); a visitor and the service role cannot call them',
       coalesce((select bool_and(replace(pg_get_functiondef(to_regprocedure(f)), chr(13), '') ~ 'ryagram_private\.require_admin\(\);'
                                 and has_function_privilege('authenticated', to_regprocedure(f), 'execute')
                                 and not has_function_privilege('anon', to_regprocedure(f), 'execute')
                                 and not has_function_privilege('service_role', to_regprocedure(f), 'execute'))
                   from unnest(array['public.admin_community_copyright_hold(text,text,date,boolean,bigint,uuid,text)',
                                     'public.admin_community_copyright_record(bigint,text,date,text)', 'public.admin_community_copyright_restore(bigint,text)',
                                     'public.admin_community_copyright_take_down(bigint,text)', 'public.admin_community_copyright_due()',
                                     'public.admin_community_copyright_owners()']) f), false)
union all select 6, 'a held item cannot be shown again or taken down by the report decision (the guard on the hidden list is on)',
       coalesce((select tgenabled = 'O' from pg_trigger where tgname = 'community_hidden_case_guard' and tgrelid = to_regclass('public.community_hidden')), false)
union all select 7, 'the drafts: restore from business day 10, by business day 14, owner threshold 3, U.S. Eastern time (EST5EDT); business days skip Saturday and Sunday',
       coalesce((select jsonb_object_agg(a.attname, pg_get_expr(d.adbin, d.adrelid)) from pg_attribute a join pg_attrdef d on d.adrelid = a.attrelid and d.adnum = a.attnum
                  where a.attrelid = to_regclass('ryagram_private.community_takedown_rules') and a.attname in ('restore_from_day', 'restore_by_day', 'owner_threshold', 'time_zone'))
                = '{"restore_from_day": "10", "restore_by_day": "14", "owner_threshold": "3", "time_zone": "''EST5EDT''::text"}'::jsonb
         and position('extract(isodow from d) < 6' in (select p.prosrc from pg_proc p where p.oid = to_regprocedure('ryagram_private.community_business_day(date,integer)'))) > 0,
                false)                                                     -- read as text, so this file still runs (and says STOP) before the change
)
select 1 as n, case when (select bool_and(ok) from c) then 'PASS: the Community takedown path can land' else 'STOP: a row below is false (before the change this is expected)' end as check_name,
       (select bool_and(ok) from c) as ok
union all select n, check_name, ok from c
order by n;
