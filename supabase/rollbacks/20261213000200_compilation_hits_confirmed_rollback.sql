-- UNDO of 20261213000200_compilation_hits_confirmed.sql (BUILDER 2026-12-13): puts my_compilation_get back exactly as 20261128000100 wrote it and connect_compilation_get
-- exactly as 20261128000200 wrote it, drops the 12-argument report and the column (with its check). The 11- and 8-argument reports were never touched.
begin;

drop function public.node_compilation_report(text, uuid, text, text, int, int, numeric, text, int, int, int, boolean);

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
                                                  'step_done', c.step_done, 'step_total', c.step_total, 'percent', c.percent)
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
              || '''progress'', jsonb_build_object(''step_done'', to_jsonb(c) -> ''step_done'', ''step_total'', to_jsonb(c) -> ''step_total'', ''percent'', to_jsonb(c) -> ''percent'')) '
              || 'from public.compilation_runs c where c.project_id = $1 and c.owner_id = $2 order by c.started_at desc nulls last, c.id desc limit 1'
        into run using p_project, me, req_sha;
    exception when undefined_column or undefined_function then
      run := null;                                                  -- a table with other column names: no report is shown, the after-check says why
    end;
  end if;
  if run is not null then
    prog := run -> 'progress';
    run := run - 'progress';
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
  end if;
  return jsonb_build_object('request', req_json, 'sha256', req_sha, 'updated_at', req_at, 'run', run);
end $$;

revoke execute on function public.connect_compilation_get(text, uuid) from public, anon, authenticated, service_role;
grant execute on function public.connect_compilation_get(text, uuid) to connect_runner;

alter table public.compilation_runs drop constraint compilation_runs_hits_only_done, drop column hits_confirmed;

select ryagram_private.gate_apply();
commit;
