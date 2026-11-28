-- FREE RENDERS FOR LABELLED MATCHES, LABELS AND COUNTS ONLY (BUILDER branch builder-match-labels-1128; Ryan's 11-28 13:05 order). Ryan's yes.
-- WHAT IT GIVES: the desktop app may send one closed counts-only report per request (confirmed, rejected, repeats, known-answer clips); enough confirmed clips earn a capped free render, held 24 hours first. OFF until Ryan switches it on.
-- ONE read-only SELECT (this file): changes nothing, never errors, prints no address. Its FIRST row says PASS or STOP.
-- ORDER: (1) THIS file: before the change it says STOP, as expected. (2) ONCE: paste ALL of supabase/migrations/20261128000400_compilation_match_labels.sql and Run (one transaction).
--   (3) THIS file again: the FIRST row must say PASS. The switch stays OFF (row 6) until Ryan says yes to the numbers and the words.
-- UNDO (only if CC1 asks): supabase/rollbacks/20261128000400_compilation_match_labels_rollback.sql (it refuses while a free render is still held).
with c as (
select 2 as n, 'the report table keeps numbers only (no path, name, phrase, time or clip column)' as check_name,
       coalesce((select array_agg(column_name::text order by column_name) from information_schema.columns where table_schema = 'public' and table_name = 'compilation_match_labels')
                = array['confirmed', 'gold_known', 'gold_right', 'gold_total', 'id', 'owner_id', 'project_id', 'rejected', 'repeat_agree', 'repeat_total', 'reported_at', 'request_sha256', 'total'], false) as ok
union all select 3, 'the labels, awards, releases and cancels are closed to every API role (read only through the two calls)',
       coalesce((select bool_and(not has_table_privilege(r, to_regclass(t), 'select') and not has_table_privilege(r, to_regclass(t), 'insert'))
                   from unnest(array['anon', 'authenticated', 'service_role']) r,
                        unnest(array['public.compilation_match_labels', 'public.match_label_awards', 'public.match_label_releases', 'public.match_label_cancels', 'ryagram_private.calibrate_pack_answers']) t), false)
union all select 4, 'only the computer (node_runner) can send labels; only a signed-in person can read their own totals',
       coalesce(has_function_privilege('node_runner', to_regprocedure('public.node_calibrate_answers(text,uuid,text,integer,integer,integer,integer,integer,jsonb)'), 'execute')
         and not has_function_privilege('authenticated', to_regprocedure('public.node_calibrate_answers(text,uuid,text,integer,integer,integer,integer,integer,jsonb)'), 'execute')
         and not has_function_privilege('anon', to_regprocedure('public.node_calibrate_answers(text,uuid,text,integer,integer,integer,integer,integer,jsonb)'), 'execute')
         and has_function_privilege('authenticated', to_regprocedure('public.my_match_labels_get()'), 'execute')
         and not has_function_privilege('anon', to_regprocedure('public.my_match_labels_get()'), 'execute'), false)
union all select 5, 'Ryan''s two controls (the release tick and the cancel) are closed to every API role',
       coalesce(not has_function_privilege('authenticated', to_regprocedure('ryagram_private.match_labels_release_due()'), 'execute')
         and not has_function_privilege('service_role', to_regprocedure('ryagram_private.match_labels_release_due()'), 'execute')
         and not has_function_privilege('authenticated', to_regprocedure('ryagram_private.match_label_award_cancel(bigint,text)'), 'execute')
         and not has_function_privilege('service_role', to_regprocedure('ryagram_private.match_label_award_cancel(bigint,text)'), 'execute'), false)
union all select 6, 'the numbers are the proposal and the switch starts OFF (1 free render per 10 confirmed clips in one report; 1 a day, 3 a week, 10 ever; 30 a week for everyone; held 24 h)',
       coalesce((select jsonb_object_agg(a.attname, pg_get_expr(d.adbin, d.adrelid)) from pg_attribute a join pg_attrdef d on d.adrelid = a.attrelid and d.adnum = a.attnum
                  where a.attrelid = to_regclass('ryagram_private.match_label_rules') and a.attname in ('enabled', 'confirms_per_earn', 'credits_per_earn', 'per_day', 'per_week',
                        'lifetime_credits', 'weekly_budget_credits', 'hold_hours', 'min_account_days', 'min_seconds_per_answer'))
                = '{"enabled": "false", "confirms_per_earn": "10", "credits_per_earn": "1", "per_day": "1", "per_week": "3", "lifetime_credits": "10",
                    "weekly_budget_credits": "30", "hold_hours": "24", "min_account_days": "7", "min_seconds_per_answer": "2.0"}'::jsonb, false)
)
select 1 as n, case when (select bool_and(ok) from c) then 'PASS: free renders for labelled matches are in, switched off' else 'STOP: a row below is false (before the change this is expected)' end as check_name,
       (select bool_and(ok) from c) as ok
union all select n, check_name, ok from c
order by n;
