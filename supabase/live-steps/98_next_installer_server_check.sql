-- THE NEXT INSTALLER'S SERVER PIECES (BUILDER branch builder-next-installer-server-1204; Ryan 12-04 09:0x; ENGINE S4). Ryan's yes. Ship it with the next installer, not before.
-- WHAT IT GIVES: (1) a compilation request may name no folder (the app then asks on the computer); still at most 8. (2) Voice Match can be switched on for ONE account (switch voiceMatch). (3) the app's /account call tells song_mode (switch songMode).
-- ONE read-only SELECT (this file): changes nothing, never errors, prints no address. Its FIRST row says PASS or STOP.
-- ORDER: (1) THIS file: before the change it says STOP (rows 2, 3 and 6 false), as expected. (2) ONCE: paste ALL of supabase/migrations/20261204000100_next_installer_server.sql and Run.
--   If it says 'is not the one this change expects', STOP: nothing was changed (one transaction); send the sentence to CC1 and BUILDER. (3) THIS file again: the FIRST row must say PASS.
-- UNDO (only if CC1 asks): supabase/rollbacks/20261204000100_next_installer_server_rollback.sql.
with c as (
select 2 as n, 'a request may name no folder, and 9 folders are still refused' as check_name,
       coalesce(ryagram_private.compilation_request_problem('{"schema": "ryagram.compilation-request/0", "phrase": "check", "folders": []}'::jsonb) is null
         and ryagram_private.compilation_request_problem('{"schema": "ryagram.compilation-request/0", "phrase": "check", "folders": ["a","b","c","d","e","f","g","h","i"]}'::jsonb) = 'Name at most 8 folders.'
         and ryagram_private.compilation_request_problem('{"schema": "ryagram.compilation-request/0", "phrase": "check", "folders": ["a"]}'::jsonb) is null, false) as ok
union all select 3, 'voice_match maps to the account switch voiceMatch; the other three switches are unchanged',
       coalesce(replace(pg_get_functiondef('ryagram_private.department_switch_on(uuid,text)'::regprocedure), chr(13), '')
                like '%when ''compilations'' then ''compilations'' when ''games'' then ''games'' when ''geo_intelligence'' then ''perfectCity'' when ''voice_match'' then ''voiceMatch'' end%', false)
union all select 4, 'no API role can call either function',
       coalesce(not has_function_privilege('authenticated', 'ryagram_private.compilation_request_problem(jsonb)'::regprocedure, 'execute')
         and not has_function_privilege('anon', 'ryagram_private.compilation_request_problem(jsonb)'::regprocedure, 'execute')
         and not has_function_privilege('service_role', 'ryagram_private.compilation_request_problem(jsonb)'::regprocedure, 'execute')
         and not has_function_privilege('authenticated', 'ryagram_private.department_switch_on(uuid,text)'::regprocedure, 'execute')
         and not has_function_privilege('anon', 'ryagram_private.department_switch_on(uuid,text)'::regprocedure, 'execute')
         and not has_function_privilege('service_role', 'ryagram_private.department_switch_on(uuid,text)'::regprocedure, 'execute'), false)
union all select 5, 'songs are still refused', coalesce(ryagram_private.compilation_request_problem('{"schema": "ryagram.compilation-request/0", "phrase": "check", "folders": ["a"], "song": true}'::jsonb) like 'Songs are not open%', false)
union all select 6, 'the app''s /account call tells song_mode from the songMode switch, never for a worker',
       coalesce(replace(pg_get_functiondef('public.node_account(text)'::regprocedure), chr(13), '')
                like '%''song_mode'', coalesce((select ''songMode'' = any (s.switches_on) from public.account_settings s where s.owner_id = me), false) and not exists (select 1 from public.workers w where w.user_id = me),%', false)
)
select 1 as n, case when (select bool_and(ok) from c) then 'PASS: the folder is optional, Voice Match has its own switch and the app can read song_mode' else 'STOP: a row below is false (before the change this is expected)' end as check_name,
       (select bool_and(ok) from c) as ok
union all select n, check_name, ok from c
order by n;
