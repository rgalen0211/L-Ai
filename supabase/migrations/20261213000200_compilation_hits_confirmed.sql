-- HITS CONFIRMED, ONE YES OR NO ON A WORD COUNTER'S DONE REPORT (BUILDER 2026-12-13, Ryan's ask; NOT APPLIED; provisional number, CC1 assigns the real one).
-- Matches CONNECT 3e3c1969 (connect-core/tools.ts reads run.hits_confirmed, a real true or false, and says "has not been reported yet" until this exists)
-- and AUTOPILOT autopilot-series-app-1213 (tools/ryagram_requests.py REPORT_KEYS gains hits_confirmed: sent ONLY by a word counter run, ONLY with done, a real true or false).
-- WHAT CHANGES
--   (1) public.compilation_runs gains hits_confirmed boolean (null = not reported); a table check keeps it null unless the run is done
--   (2) public.node_compilation_report gains a 12-argument form (the 11 plus p_hits_confirmed boolean): given only with done, else refused in words (22023); it runs the 11-argument
--       report unchanged and then sets the column on that same run, in the same transaction. The 11- and 8-argument forms are NOT touched, so every app that sends no
--       hits_confirmed works exactly as before, before and after this file
--   (3) public.my_compilation_get's run gains hits_confirmed (the page)
--   (4) public.connect_compilation_get's run gains hits_confirmed (the connector): only a real true or false on a done run, null otherwise, the key always present;
--       read as a key of the row's own jsonb, so this function is harmless if (1) were missing
-- Nothing else: no new grant beyond the new form's (node_runner only), no credit, no word, no name, no path.
-- NEEDS 20261127000300, 20261128000100 and 20261128000200 (the functions it replaces). Independent of CONNECT's 20261213000100_series_requests (the request checker).
-- NOTE: live step 85 (20261128000100's check) counts exactly 15 columns on compilation_runs, so after this file it says STOP on row 2; that is expected (16 with hits_confirmed).
-- DEPLOY ORDER: this file, then node (router.ts takes hits_confirmed and calls the 12-argument form only when it is given), then connect (already reads it).
-- Undo: rollbacks/20261213000200_compilation_hits_confirmed_rollback.sql. Check: supabase/tests/test_compilation_hits_confirmed_1213.py (local disposable Postgres only).
begin;

alter table public.compilation_runs
  add column hits_confirmed boolean,
  add constraint compilation_runs_hits_only_done check (hits_confirmed is null or state = 'done');

create function public.node_compilation_report(p_access_hash text, p_project uuid, p_request_sha256 text, p_state text,
                                               p_matches int, p_clips int, p_film_seconds numeric, p_error_code text,
                                               p_step_done int, p_step_total int, p_percent int, p_hits_confirmed boolean)
returns bigint
language plpgsql security definer set search_path = '' as $$
declare rid bigint;
begin
  if p_hits_confirmed is not null and p_state is distinct from 'done' then
    raise exception 'Whether every hit is confirmed is only sent with done.' using errcode = '22023';
  end if;
  rid := public.node_compilation_report(p_access_hash, p_project, p_request_sha256, p_state, p_matches, p_clips, p_film_seconds, p_error_code, p_step_done, p_step_total, p_percent);
  if p_hits_confirmed is not null then
    update public.compilation_runs set hits_confirmed = p_hits_confirmed where id = rid;
  end if;
  return rid;
end $$;
revoke execute on function public.node_compilation_report(text, uuid, text, text, int, int, numeric, text, int, int, int, boolean) from public, anon, authenticated, service_role;
grant execute on function public.node_compilation_report(text, uuid, text, text, int, int, numeric, text, int, int, int, boolean) to node_runner;

create or replace function public.my_compilation_get(p_project uuid) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid := ryagram_private.require_app_session();
begin
  if not ryagram_private.compilations_on(me) then
    raise exception 'Compilations are not open for this account yet.' using errcode = '42501';
  end if;
  perform pg_advisory_xact_lock(hashtextextended('compilation:' || me::text, 0));
  update public.compilation_runs set state = 'failed', error_code = 'stale', ended_at = now(), updated_at = now(), step_done = null, step_total = null, percent = null
   where owner_id = me and state in ('planning', 'matching', 'building') and now() - updated_at > interval '2 hours';
  return (select jsonb_build_object('request', r.request, 'sha256', r.request_sha256, 'updated_at', r.updated_at,
                 'run', (select jsonb_build_object('id', c.id, 'state', c.state, 'matches', c.matches, 'clips', c.clips, 'film_seconds', c.film_seconds,
                                                  'error_code', c.error_code, 'started_at', c.started_at, 'updated_at', c.updated_at, 'ended_at', c.ended_at,
                                                  'current', c.request_sha256 = r.request_sha256,
                                                  'step_done', c.step_done, 'step_total', c.step_total, 'percent', c.percent,
                                                  'hits_confirmed', c.hits_confirmed)
                           from public.compilation_runs c where c.owner_id = me and c.project_id = r.project_id order by c.id desc limit 1))
            from public.compilation_requests r join public.projects p on p.id = r.project_id
           where r.project_id = p_project and r.owner_id = me and p.owner_id = me);
end $$;

create or replace function public.connect_compilation_get(p_token_hash text, p_project uuid) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  me uuid := ryagram_private.connect_actor(p_token_hash, 'read');
  req_json jsonb; req_sha text; req_at timestamptz;
  run jsonb := null;
  prog jsonb; sd_text text; st_text text; pc_text text;
  sd int := null; st int := null; pc int := null;
  hits jsonb;
begin
  if not ryagram_private.connect_compilations_open(me) then
    raise exception 'Compilations are not open for this account yet.' using errcode = '42501';
  end if;
  if not exists (select 1 from public.projects p where p.id = p_project and p.owner_id = me) then
    return null;                                                    -- not the person's project: the tool answers "not found"
  end if;
  select r.request, r.request_sha256, r.updated_at into req_json, req_sha, req_at
    from public.compilation_requests r where r.project_id = p_project and r.owner_id = me;
  if req_json is null then
    return jsonb_build_object('request', null, 'sha256', null, 'updated_at', null, 'run', null);
  end if;
  if to_regclass('public.compilation_runs') is not null then
    begin
      -- the three progress values are read as keys of the row's own jsonb (to_jsonb(c) -> 'name'): a column that does not exist yet (BUILDER's 20261128000100 not applied) is a null, not an error
      execute 'select jsonb_build_object(''id'', c.id, ''state'', c.state, ''matches'', c.matches, ''clips'', c.clips, ''film_seconds'', c.film_seconds, ''error_code'', c.error_code, '
              || '''started_at'', c.started_at, ''updated_at'', c.updated_at, ''ended_at'', c.ended_at, ''current'', c.request_sha256 = $3, '
              || '''progress'', jsonb_build_object(''step_done'', to_jsonb(c) -> ''step_done'', ''step_total'', to_jsonb(c) -> ''step_total'', ''percent'', to_jsonb(c) -> ''percent''), ''hits'', to_jsonb(c) -> ''hits_confirmed'') '
              || 'from public.compilation_runs c where c.project_id = $1 and c.owner_id = $2 order by c.started_at desc nulls last, c.id desc limit 1'
        into run using p_project, me, req_sha;
    exception when undefined_column or undefined_function then
      run := null;                                                  -- a table with other column names: no report is shown, the after-check says why
    end;
  end if;
  if run is not null then
    prog := run -> 'progress';
    hits := run -> 'hits';
    run := run - 'progress' - 'hits';
    if run ->> 'state' in ('planning', 'matching', 'building') then      -- only while it runs; any other state shows none
      -- only a JSON NUMBER written as a plain whole number counts (so text, a name, a path, 2.5 and -3 are all null); then the ranges
      st_text := case when jsonb_typeof(prog -> 'step_total') = 'number' then prog ->> 'step_total' end;
      if (case when st_text ~ '^[0-9]{1,4}$' then st_text::int <= 1000 else false end) then st := st_text::int; end if;       -- CASE, not AND: the cast must never run on text that is not a whole number
      sd_text := case when jsonb_typeof(prog -> 'step_done') = 'number' then prog ->> 'step_done' end;
      if (case when st is not null and sd_text ~ '^[0-9]{1,4}$' then sd_text::int <= st else false end) then sd := sd_text::int; end if;       -- step_done only together with a valid step_total, never above it
      pc_text := case when jsonb_typeof(prog -> 'percent') = 'number' then prog ->> 'percent' end;
      if (case when pc_text ~ '^[0-9]{1,3}$' then pc_text::int <= 100 else false end) then pc := pc_text::int; end if;
    end if;
    run := run || jsonb_build_object('step_done', sd, 'step_total', st, 'percent', pc);
    -- hits_confirmed (BUILDER 12-13): the word counter's yes or no, ONLY a real JSON true or false and ONLY on a done run; anything else is null. The key is always present.
    run := run || jsonb_build_object('hits_confirmed', case when run ->> 'state' = 'done' and jsonb_typeof(hits) = 'boolean' then hits end);
  end if;
  return jsonb_build_object('request', req_json, 'sha256', req_sha, 'updated_at', req_at, 'run', run);
end $$;

revoke execute on function public.connect_compilation_get(text, uuid) from public, anon, authenticated, service_role;
grant execute on function public.connect_compilation_get(text, uuid) to connect_runner;

select ryagram_private.gate_apply();
commit;
