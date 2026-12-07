-- SONG REQUESTS ARE SAVED LIKE ANY OTHER (BUILDER 2026-12-06, NOT APPLIED; CONNECT's draft of 14:12, for Ryan's 13:40 song-flow call as CONNECT relays it).
-- Since 11-27 ("songs are internal-only") ryagram_private.compilation_request_problem refuses song true or mode song with 'Songs are not open in
-- compilations yet'. Ryan's call hands a web AI's song request to the app's song flow (CONNECT's song-plan-request / song-build-request: the person's
-- OWN song file, a plan first, nothing built until the person approves that plan). So this file takes that ONE clause out and leaves a marker comment
-- in its place. Every other rule stays: the thirteen known parts, a phrase, 1 to 8 folder NAMES, no file, path or link, every limit; a song is still
-- true or false only, and the mode still phrase or song.
-- APPLY ONLY on Ryan's own yes that reverses the 11-27 rule (it is not recorded in RYAN-APPROVALS.md as of 14:2x; CC1 records it first).
-- HOW: read from the LIVE function text (the way 20261127000300 changes device_decide), line ends made plain first; if the clause is not there
-- exactly once, the file STOPS in words and changes nothing. create or replace keeps the function's owner and grants.
-- my_compilation_set (the site) and connect_set_compilation_request (the connector) both call the checker, so both then save a song request.
-- NEEDS 20261127000300_compilations_for_everyone.sql (live). AFTER-CHECK: live-steps/108_song_requests_open_check.sql; live step 81 row 7 now
-- accepts either state. UNDO: rollbacks/20261206000500_song_requests_open_rollback.sql. CHECKS: supabase/tests/test_song_open_1206.py.
begin;

do $do$
declare
  fn regprocedure := to_regprocedure('ryagram_private.compilation_request_problem(jsonb)');
  def text;
  clause constant text := '  if coalesce((p ->> ''song'')::boolean, false) or (p ->> ''mode'') = ''song'' then' || chr(10)
                          || '    return ''Songs are not open in compilations yet: they are made in the song tools.'';' || chr(10)
                          || '  end if;' || chr(10);
  marker constant text := '  -- SONGS ARE OPEN (20261206000500): a song request is saved like any other; the app''s song flow plans it and the person approves the plan.' || chr(10);
  n int;
begin
  if fn is null then
    raise exception 'Apply 20261127000300_compilations_for_everyone.sql first: the compilation request checker is not there. Nothing was changed.';
  end if;
  def := replace(pg_get_functiondef(fn), chr(13), '');
  n := (length(def) - length(replace(def, clause, ''))) / length(clause);
  if n <> 1 then
    raise exception 'The compilation request checker does not hold the song refusal exactly once (found %). Nothing was changed: send this sentence to BUILDER.', n;
  end if;
  execute replace(def, clause, marker);
end $do$;

select ryagram_private.gate_apply();                       -- every migration after the gate ends with this line (a test fails otherwise)

commit;
