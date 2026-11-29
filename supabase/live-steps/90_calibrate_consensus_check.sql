-- CALIBRATE: CONSENSUS OF 3 ACCOUNTS AND THE KNOWN-ANSWER BANK (BUILDER branch builder-calibrate-1127, migration 20261129000200). Ryan's yes, and only AFTER step 84 says PASS.
-- ONE read-only SELECT (this file): changes nothing, never errors, prints no address. Its FIRST row says PASS or STOP.
-- ORDER: (1) step 84 PASS. (2) THIS file: before the change it says STOP, as expected. (3) ONCE: paste ALL of supabase/migrations/20261129000200_calibrate_consensus_gold.sql and Run.
--   (4) THIS file again: the FIRST row must say PASS. The calibrate switch (ops_settings.calibrate_enabled) stays OFF until Ryan's own yes.
-- UNDO (only if CC1 asks): supabase/rollbacks/20261129000200_calibrate_consensus_gold_rollback.sql (it refuses while a round waits for consensus).
with c as (
select 2 as n, 'the stakes table exists and is closed to every API role' as check_name,
       coalesce(to_regclass('ryagram_private.calibrate_stakes') is not null
         and (select bool_and(not has_table_privilege(r, to_regclass('ryagram_private.calibrate_stakes'), 'select')) from unnest(array['anon', 'authenticated', 'service_role']) r), false) as ok
union all select 3, 'a round closes as pending and settles later (the close stakes plain answers; the settle makes the one award)',
       coalesce(replace(pg_get_functiondef(to_regprocedure('ryagram_private.calibrate_round_close(uuid,boolean)')), chr(13), '') like '%insert into ryagram_private.calibrate_stakes%'
         and to_regprocedure('ryagram_private.calibrate_settle(uuid)') is not null, false)
union all select 4, 'consensus waits for the window to close, decides by majority, and compares people by a normalised address',
       coalesce(replace(pg_get_functiondef(to_regprocedure('ryagram_private.calibrate_consensus_check(uuid)')), chr(13), '') like '%r.consensus_margin * g.next_people%'
         and replace(pg_get_functiondef(to_regprocedure('ryagram_private.calibrate_consensus_check(uuid)')), chr(13), '') like '%calibrate_person_key%'
         and to_regprocedure('ryagram_private.calibrate_person_key(text)') is not null, false)
union all select 5, 'round_get serves known-answer items in service only, and says in words when there is nothing new',
       coalesce(replace(pg_get_functiondef(to_regprocedure('public.my_calibration_round_get()')), chr(13), '') like '%i.gold_retired_at is null%'
         and replace(pg_get_functiondef(to_regprocedure('public.my_calibration_round_get()')), chr(13), '') like '%No new tasks for you right now; check back in a few days.%', false)
union all select 6, 'the three new functions are closed to every API role (Ryan''s tick only)',
       coalesce((select bool_and(not has_function_privilege(r, to_regprocedure(f), 'execute'))
                   from unnest(array['anon', 'authenticated', 'service_role']) r,
                        unnest(array['ryagram_private.calibrate_consensus_check(uuid)', 'ryagram_private.calibrate_settle(uuid)', 'ryagram_private.calibrate_consensus_tick()',
                                     'ryagram_private.calibrate_person_key(text)']) f), false)
union all select 8, 'reads stay reads: neither the round read nor the earned read releases an award (Ryan''s tick does)',
       coalesce(replace(pg_get_functiondef(to_regprocedure('public.my_calibration_round_get()')), chr(13), '') not like '%perform ryagram_private.calibrate_release_owner(me);%'
         and replace(pg_get_functiondef(to_regprocedure('public.my_calibration_earned_get()')), chr(13), '') not like '%perform ryagram_private.calibrate_release_owner(me);%'
         and replace(pg_get_functiondef(to_regprocedure('ryagram_private.calibrate_consensus_tick()')), chr(13), '') like '%calibrate_round_close(o, true)%', false)
union all select 7, 'the proposals: consensus ON, 3 accounts, 14 days, 20 known-answer items a person in 30 days, a bank of at least 100',
       coalesce((select jsonb_object_agg(a.attname, pg_get_expr(d.adbin, d.adrelid)) from pg_attribute a join pg_attrdef d on d.adrelid = a.attrelid and d.adnum = a.attnum
                  where a.attrelid = to_regclass('ryagram_private.calibrate_rules')
                    and a.attname in ('consensus_required', 'consensus_accounts', 'consensus_days', 'gold_per_person_30d', 'min_gold_bank'))
                = '{"consensus_required": "true", "consensus_accounts": "3", "consensus_days": "14", "gold_per_person_30d": "20", "min_gold_bank": "100"}'::jsonb, false)
)
select 1 as n, case when (select bool_and(ok) from c) then 'PASS: calibrate consensus and the known-answer bank are in' else 'STOP: a row below is false (before the change this is expected)' end as check_name,
       (select bool_and(ok) from c) as ok
union all select n, check_name, ok from c
order by n;
