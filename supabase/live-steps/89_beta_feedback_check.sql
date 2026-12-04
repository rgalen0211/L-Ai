-- THE SHARED BETA FEEDBACK TABLE (BUILDER branch builder-beta-feedback-1129; Ryan 11-27 23:44: every beta gets a "Tell us what broke / rate this result" button). Ryan's yes.
-- WHAT IT GIVES: a signed-in person may send one of four choices about a Beta part, optionally about one of their own builds or projects, with a short note; Ryan reads every row.
-- ONE read-only SELECT (this file): changes nothing, never errors, prints no address. Its FIRST row says PASS or STOP.
-- ORDER: (1) THIS file: before the change it says STOP, as expected. (2) ONCE: paste ALL of supabase/migrations/20261129000100_beta_feedback.sql and Run (one transaction).
--   (3) THIS file again: the FIRST row must say PASS. Then WEB's button can go live on Ryan's yes.
-- UNDO (only if CC1 asks): supabase/rollbacks/20261129000100_beta_feedback_rollback.sql. It refuses while any feedback row exists (RENDERER 14:30 b): the undo is exact only
--   until the first person sends feedback; after that Ryan decides first what happens to the rows (read them with admin_beta_feedback_list; delete them only on his word).
with c as (
select 2 as n, 'the feedback table holds a part, a subject id, one choice, a note and the time (no path, file, link or address column)' as check_name,
       coalesce((select array_agg(column_name::text order by column_name) from information_schema.columns where table_schema = 'public' and table_name = 'beta_feedback')
                = array['choice', 'created_at', 'id', 'note', 'owner_id', 'part', 'subject_id', 'subject_kind'], false) as ok
union all select 3, 'the table and its two settings tables are closed to every API role (read only through the calls)',
       coalesce((select bool_and(not has_table_privilege(r, to_regclass(t), 'select') and not has_table_privilege(r, to_regclass(t), 'insert'))
                   from unnest(array['anon', 'authenticated', 'service_role']) r,
                        unnest(array['public.beta_feedback', 'ryagram_private.beta_parts', 'ryagram_private.beta_feedback_rules']) t), false)
union all select 4, 'a signed-in person can send and read their own; a visitor and the service role cannot',
       coalesce(has_function_privilege('authenticated', to_regprocedure('public.my_beta_feedback_add(text,text,text,text,text)'), 'execute')
         and has_function_privilege('authenticated', to_regprocedure('public.my_beta_feedback_list()'), 'execute')
         and not has_function_privilege('anon', to_regprocedure('public.my_beta_feedback_add(text,text,text,text,text)'), 'execute')
         and not has_function_privilege('service_role', to_regprocedure('public.my_beta_feedback_add(text,text,text,text,text)'), 'execute'), false)
union all select 7, 'the desktop app''s door is the computer''s alone (node_runner), and the shared core is closed to every API role',
       coalesce(has_function_privilege('node_runner', to_regprocedure('public.node_beta_feedback(text,text,text,text,text,text)'), 'execute')
         and not has_function_privilege('authenticated', to_regprocedure('public.node_beta_feedback(text,text,text,text,text,text)'), 'execute')
         and not has_function_privilege('anon', to_regprocedure('public.node_beta_feedback(text,text,text,text,text,text)'), 'execute')
         and not has_function_privilege('authenticated', to_regprocedure('ryagram_private.beta_feedback_add(uuid,text,text,text,text,text)'), 'execute')
         and not has_function_privilege('service_role', to_regprocedure('ryagram_private.beta_feedback_add(uuid,text,text,text,text,text)'), 'execute'), false)
union all select 5, 'Ryan''s view refuses everyone but an admin inside (require_admin)',
       coalesce(replace(pg_get_functiondef(to_regprocedure('public.admin_beta_feedback_list(text,integer)')), chr(13), '') like '%perform ryagram_private.require_admin();%'
         and not has_function_privilege('anon', to_regprocedure('public.admin_beta_feedback_list(text,integer)'), 'execute'), false)
union all select 6, 'the proposals: 30 a day, a note of at most 300 characters',
       coalesce((select jsonb_object_agg(a.attname, pg_get_expr(d.adbin, d.adrelid)) from pg_attribute a join pg_attrdef d on d.adrelid = a.attrelid and d.adnum = a.attnum
                  where a.attrelid = to_regclass('ryagram_private.beta_feedback_rules') and a.attname in ('per_day', 'note_chars'))
                = '{"per_day": "30", "note_chars": "300"}'::jsonb, false)
)
select 1 as n, case when (select bool_and(ok) from c) then 'PASS: the shared Beta feedback table is in' else 'STOP: a row below is false (before the change this is expected)' end as check_name,
       (select bool_and(ok) from c) as ok
union all select n, check_name, ok from c
order by n;
