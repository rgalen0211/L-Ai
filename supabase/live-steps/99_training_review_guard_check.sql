-- THE TRAINING REWARDS' REVIEW GUARD (BUILDER branch builder-review-guard-1204; Q691 question 3, RENDERER 11-30). Ryan's yes. Run it BEFORE either training switch goes on.
-- WHAT IT GIVES: past a daily share of the one weekly budget (20 % to start), an account's training award waits for Ryan's review instead of paying out.
-- ONE read-only SELECT (this file): changes nothing, never errors, prints no address. Its FIRST row says PASS or STOP.
-- ORDER: (1) THIS file: before the change it says STOP, as expected. (2) ONCE: paste ALL of supabase/migrations/20261204000200_training_review_guard.sql and Run.
--   If it says 'is not the one this change expects', STOP: nothing was changed (one transaction); send the sentence to CC1 and BUILDER. (3) THIS file again: the FIRST row must say PASS.
-- UNDO (only if CC1 asks): supabase/rollbacks/20261204000200_training_review_guard_rollback.sql.
with c as (
select 2 as n, 'the review table and its rules row exist (share 1 to 100 percent)' as check_name,
       coalesce(to_regclass('public.training_reviews') is not null
         and (select count(*) = 1 from pg_class t join pg_namespace s on s.oid = t.relnamespace where s.nspname = 'ryagram_private' and t.relname = 'training_review_rules'), false) as ok
union all select 3, 'the checked-matches release asks the guard before it pays',
       coalesce(pg_get_functiondef('ryagram_private.match_labels_release_owner(uuid)'::regprocedure) like '%continue when ryagram_private.training_review_holds(''match_labels''%', false)
union all select 4, 'the calibrate release asks the guard before it pays',
       coalesce(pg_get_functiondef('ryagram_private.calibrate_release_owner(uuid)'::regprocedure) like '%continue when ryagram_private.training_review_holds(''calibrate''%', false)
union all select 5, 'no API role reads the reviews or calls the guard; the two admin calls are for signed-in admins only',
       coalesce(to_regclass('public.training_reviews') is not null
         and not has_table_privilege('authenticated', 'public.training_reviews', 'select') and not has_table_privilege('anon', 'public.training_reviews', 'select')
         and to_regprocedure('ryagram_private.training_review_holds(text, bigint, uuid, int)') is not null
         and not has_function_privilege('authenticated', to_regprocedure('ryagram_private.training_review_holds(text, bigint, uuid, int)'), 'execute')
         and not has_function_privilege('service_role', to_regprocedure('ryagram_private.training_review_holds(text, bigint, uuid, int)'), 'execute')
         and to_regprocedure('public.admin_training_review_decide(text, bigint, boolean, text)') is not null
         and not has_function_privilege('anon', to_regprocedure('public.admin_training_review_decide(text, bigint, boolean, text)'), 'execute'), false)
union all select 6, 'both training switches are still OFF (the guard goes in first)',
       coalesce(not (select calibrate_enabled from public.ops_settings limit 1) and not (select enabled from ryagram_private.match_label_rules limit 1), false)
)
select 1 as n, case when (select bool_and(ok) from c) then 'PASS: the review guard is in and both switches are off' else 'STOP: a row below is false (before the change this is expected)' end as check_name,
       (select bool_and(ok) from c) as ok
union all select n, check_name, ok from c
order by n;
