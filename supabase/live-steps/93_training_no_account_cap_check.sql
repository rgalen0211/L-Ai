-- NO PER-ACCOUNT CAP ON THE TRAINING REWARDS (BUILDER branch builder-training-nocap-1130, migration 20261130000100). Ryan's yes, AFTER step 91 says PASS.
-- ONE read-only SELECT (this file): changes nothing, never errors, prints no address. Its FIRST row says PASS or STOP.
-- ORDER: (1) THIS file says STOP before, as expected. (2) ONCE: paste ALL of supabase/migrations/20261130000100_training_rewards_no_account_cap.sql and Run. (3) THIS file again: PASS.
-- UNDO (only if CC1 asks): supabase/rollbacks/20261130000100_training_rewards_no_account_cap_rollback.sql (exact; moves no credits).
with f as (
select replace(pg_get_functiondef(to_regprocedure('ryagram_private.free_render_room(uuid,integer)')), chr(13), '') as room,
       replace(pg_get_functiondef(to_regprocedure('ryagram_private.calibrate_cap(uuid)')), chr(13), '') as cap,
       replace(pg_get_functiondef(to_regprocedure('public.my_calibration_round_get()')), chr(13), '') as round_get,
       replace(pg_get_functiondef(to_regprocedure('public.node_calibrate_answers(text,uuid,text,integer,integer,integer,integer,integer,jsonb)')), chr(13), '') as answers
), c as (
select 2 as n, 'the ceiling checks no per-account limit, only the one weekly budget' as check_name,
       coalesce((select room not like '%lifetime_credits%' and room not like '%week_credits * 10 then return ''week''%' and room not like '%day_credits%'
                        and room like '%everyone_week_credits%' from f), false) as ok
union all select 3, 'calibrate rounds have no per-account cap (calibrate_cap answers null)',
       coalesce((select cap like '%return null;%' and cap not like '%lifetime_cap_tenths%' and cap not like '%rounds_per_day%' from f), false)
union all select 4, 'a round opens only while the one weekly budget has room (the path''s own budget is not compared)',
       coalesce((select round_get like '%free_render_room(me, r.round_tenths) = ''budget''%' and round_get not like '%r.weekly_budget_credits%' from f), false)
union all select 5, 'checked matches have no per-account cap and no second budget; the guards stay (repeats, known answers, account age)',
       coalesce((select answers not like '%r.lifetime_credits%' and answers not like '%r.per_week%' and answers not like '%r.per_day%' and answers not like '%r.weekly_budget_credits%'
                        and answers like '%free_render_room%' and answers like '%why := ''repeats''%' and answers like '%why := ''known_answer''%' and answers like '%why := ''account_new''%' from f), false)
union all select 6, 'the one weekly budget row is closed to every API role (only the dashboard changes it)',
       coalesce((select bool_and(not has_table_privilege(r, to_regclass('ryagram_private.free_render_ceiling'), 'select,update')) from unnest(array['anon', 'authenticated', 'service_role']) r), false)
)
select 1 as n, case when (select bool_and(ok) from c) then 'PASS: no per-account cap on training rewards; one weekly budget' else 'STOP: a row below is false (before the change this is expected)' end as check_name,
       (select bool_and(ok) from c) as ok
union all select n, check_name, ok from c
order by n;
