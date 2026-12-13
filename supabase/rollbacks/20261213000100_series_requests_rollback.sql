-- UNDO of 20261213000100_series_requests.sql (CONNECT 2026-12-13): the three replaced pieces go back exactly as they were and the series checker goes. Nothing else.
-- It REFUSES while any saved compilation request carries a series part: those requests would be refused the next time they are saved, so read them first
-- (select project_id, owner_id from public.compilation_requests where request ? 'series'), and remove them only on Ryan's word.
begin;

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
    raise exception 'The compilation request checker is not there. Nothing was changed.';
  end if;
  select count(*) into n from public.compilation_requests r where r.request ? 'series';
  if n > 0 then
    raise exception 'There are % saved compilation requests with a series part: read them first, and remove them only on Ryan''s word. Nothing was changed.', n;
  end if;
  def := replace(pg_get_functiondef(fn), chr(13), '');
  n := (length(def) - length(replace(def, new_a, ''))) / length(new_a);
  if n <> 1 then
    raise exception 'The compilation request checker does not hold the series known-parts list exactly once (found %). Nothing was changed.', n;
  end if;
  n := (length(def) - length(replace(def, new_b, ''))) / length(new_b);
  if n <> 1 then
    raise exception 'The compilation request checker does not hold the series clause exactly once (found %). Nothing was changed.', n;
  end if;
  n := (length(def) - length(replace(def, new_c, ''))) / length(new_c);
  if n <> 1 then
    raise exception 'The compilation request checker does not hold the series folders rule exactly once (found %). Nothing was changed.', n;
  end if;
  execute replace(replace(replace(def, new_a, old_a), new_b, old_b), new_c, old_c);
end $do$;

drop function ryagram_private.series_request_problem(jsonb);

select ryagram_private.gate_apply();
commit;
