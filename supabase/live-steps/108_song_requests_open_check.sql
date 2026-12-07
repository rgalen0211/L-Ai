-- SONG REQUESTS ARE SAVED LIKE ANY OTHER (BUILDER branch builder-song-open-1206; Ryan's 13:40 song-flow call, as CONNECT relays it). Ryan's yes.
-- ONE read-only SELECT (this file): it reads the checker's text and asks the checker about made-up requests written below; it reads no table and
-- changes nothing. Its FIRST row says PASS or STOP.
-- ORDER: (1) THIS file: before the change it says STOP, as expected. (2) ONCE: paste ALL of supabase/migrations/20261206000500_song_requests_open.sql and
--   Run. If it says 'does not hold the song refusal exactly once', STOP: nothing was changed; send the sentence to BUILDER. (3) THIS file again: the FIRST
--   row must say PASS. Live step 81 row 7 says true before and after.
-- UNDO (only if CC1 asks): supabase/rollbacks/20261206000500_song_requests_open_rollback.sql (it refuses while a saved request asks for a song).
with req as (
  select '{"schema": "ryagram.compilation-request/0", "phrase": "an invented phrase", "folders": ["Invented Folder"]}'::jsonb as r
), c as (
select 2 as n, 'the checker no longer holds the song refusal, and holds the marker that says songs are open' as check_name,
       coalesce(pg_get_functiondef(to_regprocedure('ryagram_private.compilation_request_problem(jsonb)')) not like '%Songs are not open in compilations yet%'
         and pg_get_functiondef(to_regprocedure('ryagram_private.compilation_request_problem(jsonb)')) like '%SONGS ARE OPEN (20261206000500)%', false) as ok
union all select 3, 'a song request (song true, or mode song) passes the checker',
       coalesce((select ryagram_private.compilation_request_problem(r || '{"song": true}'::jsonb) is null
                    and ryagram_private.compilation_request_problem(r || '{"mode": "song"}'::jsonb) is null from req), false)
union all select 4, 'every other rule still holds: a song that is not true or false, another mode, a path, an unknown part',
       coalesce((select ryagram_private.compilation_request_problem(r || '{"song": "yes"}'::jsonb) = 'That compilation request is not valid.'
                    and ryagram_private.compilation_request_problem(r || '{"mode": "karaoke"}'::jsonb) = 'That compilation request is not valid.'
                    and ryagram_private.compilation_request_problem(r || '{"song": true, "phrase": "see C:/Users/x"}'::jsonb) like 'A compilation request holds folder names and a phrase only%'
                    and ryagram_private.compilation_request_problem(r || '{"colour": "red"}'::jsonb) like 'That compilation request has a part Ryagram does not know%' from req), false)
)
select 1 as n, case when (select bool_and(ok) from c) then 'PASS: song requests are saved like any other' else 'STOP: a row below is false (before the change this is expected)' end as check_name,
       (select bool_and(ok) from c) as ok
union all select n, check_name, ok from c
order by n;
