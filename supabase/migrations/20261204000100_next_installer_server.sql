-- THE NEXT INSTALLER'S THREE SERVER PIECES (BUILDER 2026-12-04; Ryan 09:0x "any server pieces the next-installer work needs"). NOT APPLIED: Ryan's yes, live step 98.
-- (1) THE FOLDER FIELD IS OPTIONAL: a compilation request may name NO folder (folders: []); the Ryagram app then asks for the folder on the person's own computer when it plans,
--     and reports folder_not_chosen exactly as today if none is picked. Still at most 8 folder NAMES (the engine's limit) and every name keeps all its rules.
--     ryagram_private.compilation_request_problem (BUILDER's 20261127000300) changes ONE clause: "not between 1 and 8" becomes "> 8", and the 9-or-more answer says "Name at most 8 folders."
--     (the page's own words for the same limit, assets/app-compilations.js). Read from the LIVE text, one clause replaced; refused in words if that clause is not there exactly once.
-- (2) VOICE MATCH HAS ITS OWN PER-ACCOUNT SWITCH: ryagram_private.department_switch_on (BUILDER's 20261127000250) maps the department voice_match to the account switch voiceMatch,
--     so Voice Match reads 'working' in the top bar for an account Ryan switches on (admin_account_switch_set, as for compilations, games and perfectCity) and stays Coming soon for everyone else.
--     Same one-clause method. Nothing else changes: no table, no column, no grant, no new function.
--     voice_match has NO public.departments row today (the page owns it, PAGE_ONLY), so until a row is added this map reads nothing. The row is NOT added here: the page would then
--     offer the sign-up button to every invited account. That row is GAMES', WEB's and Ryan's call.
-- (3) SONG MODE'S ACCOUNT LOCK (ENGINE S4 lock 2, 09:03): public.node_account (the app's /account call, 20261021000100) also tells song_mode: true only when the account's switches hold songMode
--     (set by admin_account_switch_set, OFF for everyone) and it is not a worker. The app fails CLOSED on anything but true. Same one-clause method; the node router must pass the field through
--     (supabase/functions/node-core/router.ts, the /account reply: CONNECT's line), and until it does the app never sees it, so this part alone changes nothing a person sees.
-- NOT HERE: song REQUESTS stay refused by compilation_request_problem (songs are made in the song tools); remembered folder names stay on the person's PC (FACES A3, nothing sent).
-- Apply AFTER: 20261021000100_r9_render_node.sql, 20261127000250_department_switches.sql and 20261127000300_compilations_for_everyone.sql (both live). Undo: supabase/rollbacks/20261204000100_next_installer_server_rollback.sql.
begin;

do $do$
declare def text;
        o1 constant text := 'jsonb_array_length(p -> ''folders'') not between 1 and 8 then   -- 8: the engine''s own limit (FACES 11-27)
    return ''Name 1 to 8 folders.'';';
        n1 constant text := 'jsonb_array_length(p -> ''folders'') > 8 then   -- 0 to 8: none means the app asks on the person''s computer (BUILDER 12-04); 8: the engine''s own limit (FACES 11-27)
    return ''Name at most 8 folders.'';';
begin
  def := replace(pg_get_functiondef('ryagram_private.compilation_request_problem(jsonb)'::regprocedure), chr(13), '');
  if position('none means the app asks' in def) > 0 then
    raise notice 'compilation_request_problem already lets a request name no folder, left alone.';
  elsif (length(def) - length(replace(def, o1, ''))) / length(o1) <> 1 then
    raise exception 'compilation_request_problem is not the one this change expects (its folder rule differs from the repository); nothing was changed. Send this sentence to BUILDER.';
  else
    execute replace(def, o1, n1);
  end if;
end $do$;

do $do$
declare def text;
        o2 constant text := 'when ''geo_intelligence'' then ''perfectCity'' end';
        n2 constant text := 'when ''geo_intelligence'' then ''perfectCity'' when ''voice_match'' then ''voiceMatch'' end';
begin
  def := replace(pg_get_functiondef('ryagram_private.department_switch_on(uuid, text)'::regprocedure), chr(13), '');
  if position('voiceMatch' in def) > 0 then
    raise notice 'department_switch_on already knows voiceMatch, left alone.';
  elsif (length(def) - length(replace(def, o2, ''))) / length(o2) <> 1 then
    raise exception 'department_switch_on is not the one this change expects (its switch list differs from the repository); nothing was changed. Send this sentence to BUILDER.';
  else
    execute replace(def, o2, n2);
  end if;
end $do$;

do $do$
declare def text;
        o3 constant text := '''local_compute'', coalesce((select s.local_compute from public.account_settings s where s.owner_id = me), false),';
        n3 constant text := '''local_compute'', coalesce((select s.local_compute from public.account_settings s where s.owner_id = me), false),
    ''song_mode'', coalesce((select ''songMode'' = any (s.switches_on) from public.account_settings s where s.owner_id = me), false) and not exists (select 1 from public.workers w where w.user_id = me),   -- BUILDER 12-04: ENGINE''s lock 2';
begin
  def := replace(pg_get_functiondef('public.node_account(text)'::regprocedure), chr(13), '');
  if position('song_mode' in def) > 0 then
    raise notice 'node_account already tells song_mode, left alone.';
  elsif (length(def) - length(replace(def, o3, ''))) / length(o3) <> 1 then
    raise exception 'node_account is not the one this change expects (its account fields differ from the repository); nothing was changed. Send this sentence to BUILDER.';
  else
    execute replace(def, o3, n3);
  end if;
end $do$;

revoke execute on function ryagram_private.compilation_request_problem(jsonb), ryagram_private.department_switch_on(uuid, text) from public, anon, authenticated, service_role;

select ryagram_private.gate_apply();                       -- every migration after the gate ends with this line (a test fails otherwise)

commit;
