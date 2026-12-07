-- THE AI EDITOR'S CAP MESSAGE (BUILDER branch builder-ai-turn-contact-1206, migration 20261206000100). Ryan's yes first.
-- ONE read-only SELECT (this file): changes nothing, never errors, prints no address. Its FIRST row says PASS or STOP.
-- ORDER: (1) THIS file says STOP before, as expected. (2) ONCE: paste ALL of supabase/migrations/20261206000100_ai_turn_contact.sql and Run. (3) THIS file again: PASS.
-- UNDO (only if CC1 asks): supabase/rollbacks/20261206000100_ai_turn_contact_rollback.sql (exact).
with f as (
select replace(coalesce(pg_get_functiondef(to_regprocedure('public.ai_reserve_turn(uuid,uuid)')), ''), chr(13), '') as def
), c as (
select 2 as n, 'the cap message no longer names the old mailbox on uselai.com' as check_name,
       coalesce((select def <> '' and def not like '%@uselai.com%' from f), false) as ok
union all select 3, 'the cap message names today''s contact address (the one on ryagram.com)',
       coalesce((select def like '%The editor has done a lot of work on this film. Please continue by hand, or write to hello' || chr(64) || 'ryagram.com.%' from f), false)
union all select 4, 'the rest of the function is unchanged (the switch, the pause, the daily limit and the advisory lock are all still there)',
       coalesce((select def like '%The AI editor is switched off.%' and def like '%The editor is paused to keep costs in check.%'
                        and def like '%today''''s limit for the editor%' and def like '%pg_advisory_xact_lock%' from f), false)
)
select 1 as n, case when (select bool_and(ok) from c) then 'PASS: the editor''s cap message names today''s contact address' else 'STOP: a row below is false (before the change this is expected)' end as check_name,
       (select bool_and(ok) from c) as ok
union all select n, check_name, ok from c
order by n;
