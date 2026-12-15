-- SERIES SHORTS AND AMV REQUESTS (CONNECT 2026-12-13; NOT APPLIED ANYWHERE, written for a local test and then, on Ryan's yes, the proof project; the NUMBER IS PROVISIONAL, CC1 confirms or renumbers).
-- The connector's set_series_short_request (L-Ai branch connect-series-shorts-1213) saves a request that carries one more part, "series" (a series Short or an AMV: the names AUTOPILOT's
-- autopilot-shorts-creator-1212 at cbfa249b reads). The request checker refuses any part it does not know, so without this file that save is refused in words.
-- HOW (the song-open way, 20261206000500): the live checker's text is read and three exact pieces are replaced, each of which must be there exactly once, else the file stops in words and
-- changes nothing: (1) 'series' joins the known parts; (2) right after the known-parts loop a request with a series part is judged by the new ryagram_private.series_request_problem (the
-- template, the looks, the hook, the word counter's politicians, dates and phrase or signature, the AMV's music folder); (3) the folders rule says 1 to 8, or 0 to 8 for a word counter only,
-- which uses the person's library and names no folder. Everything else in the checker (the path, link and file-name scans over the whole request, the size limit, the phrase, the folder names) is
-- untouched and still covers the series part. my_compilation_set and connect_set_compilation_request both call the checker, so both then save a series request.
-- NEEDS 20261127000300_compilations_for_everyone.sql (live); it patches whatever text the checker has, with or without 20261206000500_song_requests_open.sql.
-- NOT in this file: the report path. hits_confirmed (the word counter's "every hit heard") needs a column on compilation_runs and a parameter on node_compilation_report and the two get
-- functions: BUILDER's tables and functions, a separate change; until it exists the connector says "whether every hit is confirmed has not been reported yet".
-- 12-14 (Ryan's container rule, AUTOPILOT 4b16d850): the word counter part may also carry container (year:YYYY, term:ID, campaign:ID, events:SET, events:SET/YYYY, checked against AUTOPILOT's ids), and the rules around it
-- (term and campaign for one politician; no dates with a container unless signature; a date range with no container is at most a year; a custom hook holds the container's words) are checked here too.
-- This EDITS this same file (number 20261213000100): it is not applied anywhere yet, so there is no second file.
-- UNDO: rollbacks/20261213000100_series_requests_rollback.sql. CHECKS: supabase/tests/test_series_requests_1213.py.
begin;

create or replace function ryagram_private.series_request_problem(p jsonb) returns text
language plpgsql immutable set search_path = '' as $$
declare s jsonb := p -> 'series'; w jsonb; a jsonb; k text; e jsonb; tpl text; m text[]; d date; d_from date; d_to date; f text; cn text; ck text; cr text; must text; who text; tbl jsonb;
        msg constant text := 'A date is a year (2021), a month (2021-03) or a day (2021-03-06), between 1900 and 2099.';
begin
  if jsonb_typeof(s) is distinct from 'object' then
    return 'The series part of the request is not valid.';
  end if;
  -- the checker has already refused a path, a link or a file-name key anywhere in the request; here: one line of words each
  if exists (select 1 from jsonb_path_query(s, 'strict $.**') x where jsonb_typeof(x) = 'string' and (x #>> '{}') ~ '[[:cntrl:]]') then
    return 'Each part of a series request is one line of words, never the contents of a file.';
  end if;
  for k in select jsonb_object_keys(s) loop
    if k <> all (array['template', 'topic', 'hook', 'title_card', 'title_look', 'hook_caption', 'word_counter', 'amv']) then
      return 'The series part has a part Ryagram does not know: ' || left(k, 40) || '.';
    end if;
  end loop;
  tpl := s ->> 'template';
  if jsonb_typeof(s -> 'template') is distinct from 'string' or tpl <> all (array['cooking', 'history', 'history-counter', 'word-counter', 'amv']) then
    return 'Pick cooking, history, history-counter, word-counter or amv.';
  end if;
  if jsonb_typeof(s -> 'title_card') is distinct from 'boolean' or jsonb_typeof(s -> 'hook_caption') is distinct from 'boolean' then
    return 'The title card and the hook caption are each on or off.';
  end if;
  if s ? 'title_look' and (jsonb_typeof(s -> 'title_look') <> 'string' or (s ->> 'title_look') <> all (array['sunny', 'history', 'cooking', 'counter', 'science', 'plain'])) then
    return 'A title look is sunny, history, cooking, counter, science or plain.';
  end if;
  if s ? 'topic' and (jsonb_typeof(s -> 'topic') <> 'string' or char_length(btrim(s ->> 'topic')) not between 1 and 200) then
    return 'The topic is 1 to 200 characters.';
  end if;
  if s ? 'hook' and (jsonb_typeof(s -> 'hook') <> 'string' or char_length(btrim(s ->> 'hook')) not between 1 and 90) then
    return 'The hook is 1 to 90 characters.';
  end if;
  if (s ->> 'hook_caption')::boolean and not (s ? 'hook') and tpl not in ('word-counter', 'amv') then
    return 'A hook caption shows the hook: give the hook line too.';
  end if;
  if tpl = 'word-counter' then
    if not (s ? 'word_counter') then
      return 'A word counter needs its politician and a phrase.';
    end if;
    if s ? 'topic' or s ? 'title_look' or (case when jsonb_typeof(p -> 'folders') = 'array' then jsonb_array_length(p -> 'folders') else 0 end) <> 0 then
      return 'A word counter has no topic, no title look and no folders: it uses the person''s library.';
    end if;
  elsif s ? 'word_counter' then
    return 'Word counter fields go with the word counter only.';
  end if;
  if tpl = 'amv' then
    if not (s ? 'amv') then
      return 'An AMV needs its music folder.';
    end if;
    if s ? 'topic' or s ? 'title_look' or s ? 'hook' or (s ->> 'title_card')::boolean or (s ->> 'hook_caption')::boolean then
      return 'An AMV has no topic, title card, title look, hook or hook caption.';
    end if;
  else
    if s ? 'amv' then
      return 'AMV fields go with an AMV only.';
    end if;
    if tpl <> 'word-counter' and not (s ? 'topic') then
      return 'Give the topic: what the Short is about.';
    end if;
  end if;
  if s ? 'word_counter' then
    w := s -> 'word_counter';
    if jsonb_typeof(w) <> 'object' then
      return 'The word counter part is not valid.';
    end if;
    for k in select jsonb_object_keys(w) loop
      if k <> all (array['politician', 'container', 'date_from', 'date_to', 'phrase', 'signature', 'context_tail', 'add_narration']) then
        return 'The word counter has a part Ryagram does not know: ' || left(k, 40) || '.';
      end if;
    end loop;
    if jsonb_typeof(w -> 'politician') is distinct from 'array' or jsonb_array_length(w -> 'politician') not between 1 and 6 then
      return 'Name 1 to 6 politicians.';
    end if;
    for e in select x from jsonb_array_elements(w -> 'politician') x loop
      if jsonb_typeof(e) <> 'string' or char_length(btrim(e #>> '{}')) not between 1 and 80 then
        return 'A politician is named in 1 to 80 characters.';
      end if;
    end loop;
    if (select count(distinct lower(btrim(x #>> '{}'))) from jsonb_array_elements(w -> 'politician') x) <> jsonb_array_length(w -> 'politician') then
      return 'Each politician is named once.';
    end if;
    if jsonb_typeof(w -> 'signature') is distinct from 'boolean' then
      return 'Signature is true or false.';
    end if;
    if (w ? 'phrase') = (w ->> 'signature')::boolean then
      return 'Give either a phrase to count or signature true, not both and not neither.';
    end if;
    if w ? 'phrase' and (jsonb_typeof(w -> 'phrase') <> 'string' or char_length(btrim(w ->> 'phrase')) not between 1 and 100) then
      return 'The phrase is 1 to 100 characters.';
    end if;
    if (w ->> 'signature')::boolean and jsonb_array_length(w -> 'politician') <> 1 then
      return 'Signature phrases are found for one politician at a time.';
    end if;
    if w ? 'context_tail' and jsonb_typeof(w -> 'context_tail') is distinct from 'boolean' then
      return 'The context tail is on or off.';
    end if;
    if w ? 'add_narration' then
      if jsonb_typeof(w -> 'add_narration') <> 'string' or char_length(btrim(w ->> 'add_narration')) not between 1 and 300 then
        return 'The narration line is 1 to 300 characters.';
      end if;
      if not (s ->> 'title_card')::boolean then
        return 'A narration line is spoken over the title card, so the title card is on.';
      end if;
    end if;
    foreach k in array array['date_from', 'date_to'] loop
      if w ? k then
        if jsonb_typeof(w -> k) <> 'string' then
          return msg;
        end if;
        m := regexp_match(w ->> k, '^([0-9]{4})(?:-([0-9]{2})(?:-([0-9]{2}))?)?$');
        if m is null or m[1]::int not between 1900 and 2099 then
          return msg;
        end if;
        begin
          d := make_date(m[1]::int, coalesce(m[2]::int, 1), coalesce(m[3]::int, 1));
        exception when others then
          return msg;
        end;
        if k = 'date_from' then
          d_from := d;
        else
          d_to := (case when m[3] is not null then d when m[2] is not null then (d + interval '1 month' - interval '1 day')::date else make_date(m[1]::int, 12, 31) end);
        end if;
      end if;
    end loop;
    if d_from is not null and d_to is not null and d_from > d_to then
      return 'The date range ends before it starts.';
    end if;
    -- ONE container (AUTOPILOT 4b16d850, ryagram/local/word_counter.py): a named one, or a date range of at most a year, or none yet (the app lists what the library supports and makes nothing until the person picks)
    if w ? 'container' then
      cn := case when jsonb_typeof(w -> 'container') = 'string' then w ->> 'container' end;
      if cn is null or char_length(cn) > 40 or cn !~ '^(year:(19|20)[0-9]{2}|term:[a-z]+-[0-9]|campaign:[a-z]+-[0-9]{4}|events:[a-z-]+(/(19|20)[0-9]{2})?|speedrun:60)$' then
        return 'That is not a container. Write one of: year:2017, term:trump-1, campaign:trump-2020, events:weekly-address, events:rallies/2020, speedrun:60 (event sets: state-of-the-union, weekly-address, rallies, troops, press-conferences, debates, inaugural; a speed run is as many as fit in under a minute, from all their footage).';
      end if;
      ck := split_part(cn, ':', 1);
      cr := substr(cn, position(':' in cn) + 1);
      if ck = 'year' then
        must := cr;
      elsif ck = 'speedrun' then
        if jsonb_array_length(w -> 'politician') <> 1 then
          return 'A speed run is one politician.';
        end if;
        if w ? 'date_from' or w ? 'date_to' then
          return 'A speed run reads all their footage: leave date_from and date_to out.';
        end if;
        if (w ->> 'context_tail') = 'true' then
          return 'A speed run is cut tight: leave the context tail off.';
        end if;
        must := 'under a minute';
      elsif ck in ('term', 'campaign') then
        if jsonb_array_length(w -> 'politician') <> 1 then
          return 'A ' || ck || ' belongs to one politician: choose a year or an event set for more than one.';
        end if;
        tbl := case when ck = 'term' then '{"obama-1": "first term", "obama-2": "second term", "trump-1": "first term", "trump-2": "second term", "biden-1": "term"}'::jsonb
                    else '{"obama-2008": "2008 campaign", "obama-2012": "2012 campaign", "trump-2016": "2016 campaign", "trump-2020": "2020 campaign", "trump-2024": "2024 campaign", "biden-2020": "2020 campaign"}'::jsonb end;
        who := lower(coalesce((regexp_match(btrim(w -> 'politician' ->> 0), '([^[:space:]]+)$'))[1], ''));
        if not (tbl ? cr) or left(cr, char_length(who) + 1) <> who || '-' then
          return ck || ':' || cr || ' is not one of this politician''s ' || ck || 's.';
        end if;
        must := tbl ->> cr;
      else
        tbl := '{"state-of-the-union": "State of the Union addresses", "weekly-address": "Weekly Addresses", "rallies": "rallies", "troops": "speeches to the troops", "press-conferences": "press conferences", "debates": "debates", "inaugural": "inaugural addresses"}'::jsonb;
        if not (tbl ? split_part(cr, '/', 1)) then
          return '''' || left(split_part(cr, '/', 1), 30) || ''' is not an event set: choose one of state-of-the-union, weekly-address, rallies, troops, press-conferences, debates, inaugural.';
        end if;
        must := tbl ->> split_part(cr, '/', 1);
      end if;
      if (w ? 'date_from' or w ? 'date_to') and not (w ->> 'signature')::boolean then
        return 'A container sets the dates itself: leave date_from and date_to out. They are only allowed with signature true, where they choose the footage read for the phrases.';
      end if;
    elsif not (w ->> 'signature')::boolean and (w ? 'date_from' or w ? 'date_to') then
      if not (w ? 'date_from' and w ? 'date_to') then
        return 'A date range with no container needs both date_from and date_to, and is at most a year. Or choose a container.';
      end if;
      if d_to - d_from > 366 then
        return 'A date range is a container only when it is at most a year. For longer, choose a term or a campaign (term:..., campaign:...) or an event set (events:...).';
      end if;
      must := case when d_from = make_date(extract(year from d_from)::int, 1, 1) and d_to = make_date(extract(year from d_from)::int, 12, 31) then extract(year from d_from)::int::text
                   else (array['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'])[extract(month from d_from)::int] || ' ' || extract(day from d_from)::int || ', ' || extract(year from d_from)::int end;
    end if;
    if s ? 'hook' then
      if must is null then
        return 'A custom title must contain the container''s words, so choose the container first (container, or a date range of at most a year), or leave hook out.';
      end if;
      if position(lower(must) in lower(s ->> 'hook')) = 0 then
        return 'The title must name the container the clips come from: put ''' || must || ''' in it.';
      end if;
    end if;
  end if;
  if s ? 'amv' then
    a := s -> 'amv';
    if jsonb_typeof(a) <> 'object' then
      return 'The AMV part is not valid.';
    end if;
    for k in select jsonb_object_keys(a) loop
      if k <> all (array['music_folder', 'cut_to_beat']) then
        return 'The AMV part has a part Ryagram does not know: ' || left(k, 40) || '.';
      end if;
    end loop;
    f := case when jsonb_typeof(a -> 'music_folder') = 'string' then btrim(a ->> 'music_folder') end;
    if f is null or char_length(f) < 1 or char_length(a ->> 'music_folder') > 80 or f in ('.', '..') or f ~ '[\\/:*?"<>|[:cntrl:]]' then
      return 'The music folder is a NAME of 1 to 80 characters, never . or .., and without \ / : * ? " < > |.';
    end if;
    if jsonb_typeof(a -> 'cut_to_beat') is distinct from 'boolean' then
      return 'Cut to the beat is on or off.';
    end if;
    if exists (select 1 from jsonb_array_elements_text(p -> 'folders') x where btrim(x) = f) then
      return 'The music folder and the clip folders are different folders.';
    end if;
  end if;
  return null;
end $$;

revoke execute on function ryagram_private.series_request_problem(jsonb) from public, anon, authenticated, service_role;

do $do$
declare
  fn regprocedure := to_regprocedure('ryagram_private.compilation_request_problem(jsonb)');
  def text;
  old_a constant text := '''clip_labels'', ''note'', ''checklist'']) then';
  new_a constant text := '''clip_labels'', ''note'', ''checklist'', ''series'']) then';
  old_b constant text := '  end loop;' || chr(10) || '  if jsonb_typeof(p -> ''phrase'') is distinct from ''string''';
  new_b constant text := '  end loop;' || chr(10)
                         || '  -- SERIES REQUESTS (20261213000100): a series Short or an AMV part is judged by series_request_problem.' || chr(10)
                         || '  if p ? ''series'' and ryagram_private.series_request_problem(p) is not null then' || chr(10)
                         || '    return ryagram_private.series_request_problem(p);' || chr(10)
                         || '  end if;' || chr(10)
                         || '  if jsonb_typeof(p -> ''phrase'') is distinct from ''string''';
  old_c constant text := 'jsonb_array_length(p -> ''folders'') not between 1 and 8 then';
  new_c constant text := 'jsonb_array_length(p -> ''folders'') not between (case when p #>> ''{series,template}'' = ''word-counter'' then 0 else 1 end) and 8 then';
  n int;
begin
  if fn is null then
    raise exception 'Apply 20261127000300_compilations_for_everyone.sql first: the compilation request checker is not there. Nothing was changed.';
  end if;
  def := replace(pg_get_functiondef(fn), chr(13), '');
  if position(new_b in def) > 0 then
    raise exception 'The series request change is already in the checker. Nothing was changed.';
  end if;
  n := (length(def) - length(replace(def, old_a, ''))) / length(old_a);
  if n <> 1 then
    raise exception 'The compilation request checker does not hold its known-parts list exactly once (found %). Nothing was changed: send this sentence to CONNECT.', n;
  end if;
  n := (length(def) - length(replace(def, old_b, ''))) / length(old_b);
  if n <> 1 then
    raise exception 'The compilation request checker does not hold the end of its known-parts loop exactly once (found %). Nothing was changed: send this sentence to CONNECT.', n;
  end if;
  n := (length(def) - length(replace(def, old_c, ''))) / length(old_c);
  if n <> 1 then
    raise exception 'The compilation request checker does not hold its folders rule exactly once (found %). Nothing was changed: send this sentence to CONNECT.', n;
  end if;
  execute replace(replace(replace(def, old_a, new_a), old_b, new_b), old_c, new_c);
end $do$;

select ryagram_private.gate_apply();

commit;
