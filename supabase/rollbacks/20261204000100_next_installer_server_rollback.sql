-- UNDO of 20261204000100_next_installer_server.sql (BUILDER 2026-12-04). Only if CC1 asks.
-- Puts back the three clauses exactly as 20261127000300, 20261127000250 and 20261021000100 wrote them: a request must name 1 to 8 folders again, and voice_match maps to no account switch, and node_account no longer tells song_mode.
-- Saved requests that name no folder stay saved (nothing is deleted); saving one again then needs a folder. Accounts that have voiceMatch in their switches keep the word, it simply reads nothing.
-- Safe to run twice (each part is skipped when its clause is already the old one).
begin;

do $do$
declare def text;
        o1 constant text := 'jsonb_array_length(p -> ''folders'') not between 1 and 8 then   -- 8: the engine''s own limit (FACES 11-27)
    return ''Name 1 to 8 folders.'';';
        n1 constant text := 'jsonb_array_length(p -> ''folders'') > 8 then   -- 0 to 8: none means the app asks on the person''s computer (BUILDER 12-04); 8: the engine''s own limit (FACES 11-27)
    return ''Name at most 8 folders.'';';
begin
  def := replace(pg_get_functiondef('ryagram_private.compilation_request_problem(jsonb)'::regprocedure), chr(13), '');
  if position(n1 in def) > 0 then
    execute replace(def, n1, o1);
  else
    raise notice 'compilation_request_problem already asks for 1 to 8 folders, left alone.';
  end if;
end $do$;

do $do$
declare def text;
        o2 constant text := 'when ''geo_intelligence'' then ''perfectCity'' end';
        n2 constant text := 'when ''geo_intelligence'' then ''perfectCity'' when ''voice_match'' then ''voiceMatch'' end';
begin
  def := replace(pg_get_functiondef('ryagram_private.department_switch_on(uuid, text)'::regprocedure), chr(13), '');
  if position(n2 in def) > 0 then
    execute replace(def, n2, o2);
  else
    raise notice 'department_switch_on already has no voiceMatch, left alone.';
  end if;
end $do$;

do $do$
declare def text;
        o3 constant text := '''local_compute'', coalesce((select s.local_compute from public.account_settings s where s.owner_id = me), false),';
        n3 constant text := '''local_compute'', coalesce((select s.local_compute from public.account_settings s where s.owner_id = me), false),
    ''song_mode'', coalesce((select ''songMode'' = any (s.switches_on) from public.account_settings s where s.owner_id = me), false) and not exists (select 1 from public.workers w where w.user_id = me),   -- BUILDER 12-04: ENGINE''s lock 2';
begin
  def := replace(pg_get_functiondef('public.node_account(text)'::regprocedure), chr(13), '');
  if position(n3 in def) > 0 then
    execute replace(def, n3, o3);
  else
    raise notice 'node_account already has no song_mode, left alone.';
  end if;
end $do$;

revoke execute on function ryagram_private.compilation_request_problem(jsonb), ryagram_private.department_switch_on(uuid, text) from public, anon, authenticated, service_role;

select ryagram_private.gate_apply();                       -- same closing line as the migration

commit;
