-- THE TOP BAR FOR EVERY ACTIVE ACCOUNT (BUILDER branch builder-dept-open-1129, migration 20261129000400; Q690 option (b)). Ryan's yes.
-- ONE read-only SELECT (this file): changes nothing, never errors, prints no address. Its FIRST row says PASS or STOP.
-- ORDER: (1) THIS file says STOP before, as expected. (2) ONCE: paste ALL of supabase/migrations/20261129000400_departments_for_everyone.sql and Run. (3) THIS file again: PASS.
--   (4) Then each department still opens by its own lever (82a Compilations, 82b Games, 82c Geographic Intelligence). Connect-an-AI is NOT opened by this.
-- UNDO (only if CC1 asks): supabase/rollbacks/20261129000400_departments_for_everyone_rollback.sql (exact).
with c as (
select 2 as n, 'the top bar no longer needs an AI invite (department_person_ok does not call connect_person_ok)' as check_name,
       coalesce(replace(pg_get_functiondef(to_regprocedure('ryagram_private.department_person_ok(uuid)')), chr(13), '') not like '%connect_person_ok%'
         and replace(pg_get_functiondef(to_regprocedure('ryagram_private.department_person_ok(uuid)')), chr(13), '') like '%account_active(p_owner)%', false) as ok
union all select 3, 'workers and administrators are still left out of the top bar',
       coalesce(replace(pg_get_functiondef(to_regprocedure('ryagram_private.department_person_ok(uuid)')), chr(13), '') like '%public.workers%'
         and replace(pg_get_functiondef(to_regprocedure('ryagram_private.department_person_ok(uuid)')), chr(13), '') like '%public.app_admins%', false)
union all select 4, 'Connect-an-AI still needs its invite or step 36 (connect_person_ok reads connect_access)',
       coalesce(replace(pg_get_functiondef(to_regprocedure('ryagram_private.connect_person_ok(uuid)')), chr(13), '') like '%connect_access%', false)
union all select 5, 'the rule is closed to every API role',
       coalesce(not has_function_privilege('anon', to_regprocedure('ryagram_private.department_person_ok(uuid)'), 'execute')
         and not has_function_privilege('authenticated', to_regprocedure('ryagram_private.department_person_ok(uuid)'), 'execute'), false)
)
select 1 as n, case when (select bool_and(ok) from c) then 'PASS: the top bar is for every active account; the AI tools keep their invite' else 'STOP: a row below is false (before the change this is expected)' end as check_name,
       (select bool_and(ok) from c) as ok
union all select n, check_name, ok from c
order by n;
