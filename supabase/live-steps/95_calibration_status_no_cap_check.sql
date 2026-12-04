-- THE CONNECTOR'S CALIBRATION STATUS UNDER NO PER-ACCOUNT CAP (CONNECT, migration 20261130000150). Ryan's yes, AFTER step 93 says PASS.
-- ONE read-only SELECT (this file): changes nothing, never errors, prints no address. Its FIRST row says PASS or STOP.
-- ORDER: (1) THIS file says STOP before, as expected. (2) ONCE: paste ALL of supabase/migrations/20261130000150_calibration_status_no_cap.sql and Run. (3) THIS file again: PASS.
-- UNDO (only if CC1 asks): supabase/rollbacks/20261130000150_calibration_status_no_cap_rollback.sql (exact; moves no credits).
with f as (
select replace(pg_get_functiondef(to_regprocedure('public.connect_calibration_status(text)')), chr(13), '') as def
), c as (
select 2 as n, 'the status says there is no daily limit: daily_cap and remaining_today are null' as check_name,
       coalesce((select def like '%''daily_cap'', null%' and def like '%''remaining_today'', null%' from f), false) as ok
union all select 3, 'it no longer reads the old per-account number (daily_cap_tenths) or counts rounds against it',
       coalesce((select def not like '%daily_cap_tenths%' and def not like '%reserved_tenths%' from f), false)
union all select 4, 'it still carries the schema name and the other keys (open, eligible, consent_given, tasks_per_round, earned_today, earned_total, page_path)',
       coalesce((select def like '%ryagram.calibration-status/0%' and def like '%''open''%' and def like '%''eligible''%' and def like '%''consent_given''%' and def like '%''tasks_per_round''%'
                        and def like '%''earned_today''%' and def like '%''earned_total''%' and def like '%''page_path''%' from f), false)
union all select 5, 'it is still closed to every role but the connector''s runner (no anon, authenticated or service_role)',
       coalesce((select bool_and(not has_function_privilege(r, to_regprocedure('public.connect_calibration_status(text)'), 'execute')) from unnest(array['anon', 'authenticated', 'service_role']) r), false)
)
select 1 as n, case when (select bool_and(ok) from c) then 'PASS: the connector status reports no per-account daily limit' else 'STOP: a row below is false (before the change this is expected)' end as check_name,
       (select bool_and(ok) from c) as ok
union all select n, check_name, ok from c
order by n;
