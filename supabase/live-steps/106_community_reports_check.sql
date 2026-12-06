-- THE COMMUNITY REPORT BUTTON, SERVER HALF (BUILDER branch builder-community-report-1206; Ryan 12-06 11:53: "a report button and a takedown path"). Ryan's yes.
-- WHAT IT GIVES: a signed-in person may report a Community recipe or media item for one of seven reasons; the urgent three hide it at once; Ryan reads every
-- report and decides keep or take down; anyone can read which items are hidden (ids only).
-- ONE read-only SELECT (this file): changes nothing, prints no address. Its FIRST row says PASS or STOP.
-- ORDER: step 89 (the Beta feedback table) FIRST. Then (1) THIS file: before the change it says STOP, as expected. (2) ONCE: paste ALL of
--   supabase/migrations/20261206000300_community_reports.sql and Run (one transaction). (3) THIS file again: the FIRST row must say PASS.
-- UNDO (only if CC1 asks): supabase/rollbacks/20261206000300_community_reports_rollback.sql. It refuses while any report row exists.
-- Undoing step 89 while this is in would leave the report call without its note checker: undo this one first.
with c as (
select 2 as n, 'the report table holds a reporter, an item kind and id, a reason, a note, the next step, a status and two times (no path, file, link or address column)' as check_name,
       coalesce((select array_agg(column_name::text order by column_name) from information_schema.columns where table_schema = 'public' and table_name = 'community_reports')
                = array['created_at', 'decided_at', 'id', 'item_id', 'item_kind', 'next', 'note', 'reason', 'reporter_id', 'status'], false) as ok
union all select 3, 'the hidden list holds an item kind and id, why and since: nothing about who reported',
       coalesce((select array_agg(column_name::text order by column_name) from information_schema.columns where table_schema = 'public' and table_name = 'community_hidden')
                = array['item_id', 'item_kind', 'since', 'why'], false)
union all select 4, 'the two tables and the rules are closed to every API role (read only through the calls)',
       coalesce((select bool_and(not has_table_privilege(r, to_regclass(t), 'select') and not has_table_privilege(r, to_regclass(t), 'insert'))
                   from unnest(array['anon', 'authenticated', 'service_role']) r,
                        unnest(array['public.community_reports', 'public.community_hidden', 'ryagram_private.community_report_rules']) t), false)
union all select 5, 'a signed-in person can report; a visitor and the service role cannot; anyone can read the hidden list',
       coalesce(has_function_privilege('authenticated', to_regprocedure('public.my_community_report_add(text,text,text,text)'), 'execute')
         and not has_function_privilege('anon', to_regprocedure('public.my_community_report_add(text,text,text,text)'), 'execute')
         and not has_function_privilege('service_role', to_regprocedure('public.my_community_report_add(text,text,text,text)'), 'execute')
         and has_function_privilege('anon', to_regprocedure('public.community_hidden_list()'), 'execute')
         and has_function_privilege('authenticated', to_regprocedure('public.community_hidden_list()'), 'execute'), false)
union all select 6, 'Ryan''s view and decision refuse everyone but an admin inside (require_admin), and a visitor cannot call them',
       coalesce(replace(pg_get_functiondef(to_regprocedure('public.admin_community_reports_list(text,integer)')), chr(13), '') like '%perform ryagram_private.require_admin();%'
         and replace(pg_get_functiondef(to_regprocedure('public.admin_community_item_decide(text,text,text)')), chr(13), '') like '%perform ryagram_private.require_admin();%'
         and not has_function_privilege('anon', to_regprocedure('public.admin_community_reports_list(text,integer)'), 'execute')
         and not has_function_privilege('anon', to_regprocedure('public.admin_community_item_decide(text,text,text)'), 'execute'), false)
union all select 7, 'the proposals: 20 reports a day, a note of at most 500 characters',
       coalesce((select jsonb_object_agg(a.attname, pg_get_expr(d.adbin, d.adrelid)) from pg_attribute a join pg_attrdef d on d.adrelid = a.attrelid and d.adnum = a.attnum
                  where a.attrelid = to_regclass('ryagram_private.community_report_rules') and a.attname in ('per_day', 'note_chars'))
                = '{"per_day": "20", "note_chars": "500"}'::jsonb, false)
)
select 1 as n, case when (select bool_and(ok) from c) then 'PASS: the Community report button can land' else 'STOP: a row below is false (before the change this is expected)' end as check_name,
       (select bool_and(ok) from c) as ok
union all select n, check_name, ok from c
order by n;
