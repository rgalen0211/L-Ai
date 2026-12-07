-- UNDO of 20261206000500_song_requests_open.sql (BUILDER 2026-12-06): puts the song refusal back exactly where the marker is, byte for byte as
-- 20261127000300 wrote it. Nothing else. After it, live step 108 says STOP and step 81 row 7 still says true.
-- It REFUSES while any saved compilation request asks for a song (song true or mode song): those people's requests would be refused the next time
-- they are saved, so read them first (select project_id, owner_id from public.compilation_requests where ...), and remove them only on Ryan's word.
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
    raise exception 'The compilation request checker is not there. Nothing was changed.';
  end if;
  select count(*) into n from public.compilation_requests r
   where jsonb_typeof(r.request -> 'song') = 'boolean' and (r.request ->> 'song')::boolean or r.request ->> 'mode' = 'song';
  if n > 0 then
    raise exception 'There are % saved compilation requests that ask for a song: read them first, and remove them only on Ryan''s word. Nothing was changed.', n;
  end if;
  def := replace(pg_get_functiondef(fn), chr(13), '');
  n := (length(def) - length(replace(def, marker, ''))) / length(marker);
  if n <> 1 then
    raise exception 'The compilation request checker does not hold the songs-are-open marker exactly once (found %). Nothing was changed.', n;
  end if;
  execute replace(def, marker, clause);
end $do$;

select ryagram_private.gate_apply();
commit;
