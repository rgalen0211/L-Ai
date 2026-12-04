-- ONE CEILING FOR EVERY FREE-RENDER PATH (BUILDER branch builder-free-ceiling-1129, migration 20261129000300). Ryan's yes, AFTER steps 84, 88 and 90 say PASS.
-- ONE read-only SELECT (this file): changes nothing, never errors, prints no address. Its FIRST row says PASS or STOP.
-- ORDER: (1) THIS file says STOP before, as expected. (2) ONCE: paste ALL of supabase/migrations/20261129000300_free_render_ceiling.sql and Run. (3) THIS file again: PASS.
-- UNDO (only if CC1 asks): supabase/rollbacks/20261129000300_free_render_ceiling_rollback.sql (exact; moves no credits).
with c as (
select 2 as n, 'the one ceiling row exists and is closed to every API role' as check_name,
       coalesce(to_regclass('ryagram_private.free_render_ceiling') is not null
         and (select bool_and(not has_table_privilege(r, to_regclass('ryagram_private.free_render_ceiling'), 'select')) from unnest(array['anon', 'authenticated', 'service_role']) r), false) as ok
union all select 3, 'both paths ask the ceiling before an award (calibrate_cap, the round budget, node_calibrate_answers)',
       coalesce(replace(pg_get_functiondef(to_regprocedure('ryagram_private.calibrate_cap(uuid)')), chr(13), '') like '%free_render_room%'
         and replace(pg_get_functiondef(to_regprocedure('public.my_calibration_round_get()')), chr(13), '') like '%free_render_room%'
         and replace(pg_get_functiondef(to_regprocedure('public.node_calibrate_answers(text,uuid,text,integer,integer,integer,integer,integer,jsonb)')), chr(13), '') like '%free_render_room%', false)
union all select 6, 'awards from every path take turns: the room check takes one shared lock (RENDERER 16:21 LOW)',
       coalesce(replace(pg_get_functiondef(to_regprocedure('ryagram_private.free_render_room(uuid,integer)')), chr(13), '') like '%pg_advisory_xact_lock(hashtextextended(''ryagram:free-render-ceiling'', 0))%', false)
union all select 4, 'the two ceiling functions are closed to every API role',
       coalesce((select bool_and(not has_function_privilege(r, to_regprocedure(f), 'execute'))
                   from unnest(array['anon', 'authenticated', 'service_role']) r,
                        unnest(array['ryagram_private.free_render_used(uuid,timestamp with time zone)', 'ryagram_private.free_render_room(uuid,integer)']) f), false)
union all select 5, 'the proposals: 10 credits ever, 3 a week, 1 a day per account, 30 a week for everyone, every path together',
       coalesce((select jsonb_object_agg(a.attname, pg_get_expr(d.adbin, d.adrelid)) from pg_attribute a join pg_attrdef d on d.adrelid = a.attrelid and d.adnum = a.attnum
                  where a.attrelid = to_regclass('ryagram_private.free_render_ceiling') and a.attname in ('lifetime_credits', 'week_credits', 'day_credits', 'everyone_week_credits'))
                = '{"lifetime_credits": "10", "week_credits": "3", "day_credits": "1", "everyone_week_credits": "30"}'::jsonb, false)
)
select 1 as n, case when (select bool_and(ok) from c) then 'PASS: one ceiling over every free-render path' else 'STOP: a row below is false (before the change this is expected)' end as check_name,
       (select bool_and(ok) from c) as ok
union all select n, check_name, ok from c
order by n;
