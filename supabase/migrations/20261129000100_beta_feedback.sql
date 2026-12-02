-- ONE SHARED "TELL US WHAT BROKE / RATE THIS RESULT" TABLE FOR EVERY BETA (BUILDER 2026-11-29, NOT APPLIED). Ryan 11-27 23:44: every beta gets a "Beta" label and this button.
-- RELEASE-READINESS-1127, "the two gates", 2: the one server piece every BETA row needs (WEB does the label, the button and the "What Beta means" line; Ryan says yes to the words).
-- WHAT A PERSON SENDS, in the app session (never a connected AI, never a worker): which Beta part (a closed list Ryan can extend), what they are rating (nothing, one of THEIR OWN compilation
--   builds, one of THEIR OWN projects, or a game room code), one of four closed choices (it worked, the result is wrong, it broke, it was too slow), and an optional note of at most 300
--   characters: hidden characters are removed, and a note that names a file, a path, a link or an email address is refused in words (nothing is saved).
-- TWO DOORS, ONE CORE (ryagram_private.beta_feedback_add): the site (my_beta_feedback_add, the app session) and the desktop app's own Beta button (node_beta_feedback, the computer's
--   sign-in, node_runner only, POST /node/beta-feedback). The same checks, the same 30 a day, the same rows.
-- THE WORDS (RENDERER 14:30 a): the note is refused for a path, a link or an email, but not for a phone number or a name, so the page says, FOR RYAN'S YES,
--   "Ryan reads these notes. Leave out phone numbers, names and anything private."
-- WHO READS IT: the person, their own rows only (my_beta_feedback_list); Ryan, every row through admin_beta_feedback_list (require_admin: an admin in the app). Nobody else; no grant on the table.
-- LIMITS: 30 a day per account. No credits, nothing paid: calibrate may later read these rows as one more signal, never paid on their own.
-- Every word, the four choices, the 300 and the 30 are PROPOSALS FOR RYAN'S YES (the numbers and the part list are rows in ryagram_private tables, no code change).
-- Apply AFTER 20261127000300_compilations_for_everyone.sql (compilation_runs) and 20261104000100_waiting_accounts.sql (require_active; this file ends with gate_apply()).
-- Undo: rollbacks/20261129000100_beta_feedback_rollback.sql (refuses while any feedback row exists, so nothing a person sent is lost by accident). Check: live-steps/89_beta_feedback_check.sql.
begin;

-- ---------------------------------------------------------------------------------------------------- the numbers and the closed lists (proposals for Ryan's yes)
create table ryagram_private.beta_feedback_rules (
  id boolean primary key default true check (id),
  per_day int not null default 30 check (per_day between 1 and 500),
  note_chars int not null default 300 check (note_chars between 0 and 2000)
);
insert into ryagram_private.beta_feedback_rules default values;

create table ryagram_private.beta_parts (
  id text primary key check (id ~ '^[a-z][a-z0-9_]{1,39}$'),
  label text not null check (char_length(label) between 1 and 60),
  open boolean not null default true                                                 -- Ryan closes a part's button without dropping its rows
);
insert into ryagram_private.beta_parts (id, label) values
  ('compilations', 'Compilations'), ('compilations_app', 'The desktop app'), ('games', 'Games'), ('geo_intelligence', 'Geographic Intelligence'),
  ('editor', 'The live editor'), ('amv_maker', 'The AMV maker'), ('calibrate', 'Help tune Ryagram'), ('data_films', 'Data films'), ('zoom_map', 'The zoom map');   -- zoom_map: GEO 14:34
revoke all on ryagram_private.beta_feedback_rules, ryagram_private.beta_parts from public, anon, authenticated, service_role;

-- ---------------------------------------------------------------------------------------------------- the rows
create table public.beta_feedback (
  id bigint generated always as identity primary key,
  owner_id uuid not null references auth.users (id) on delete cascade,
  part text not null references ryagram_private.beta_parts (id),
  subject_kind text not null check (subject_kind in ('none', 'compilation_run', 'project', 'game_room', 'geo_spot', 'map_view')),
  subject_id text check (subject_id is null or subject_id ~ '^[A-Za-z0-9_-]{1,64}$'),   -- an id only: never a path, a name or a link
  choice text not null check (choice in ('worked', 'wrong_result', 'broke', 'too_slow')),
  note text check (note is null or char_length(note) between 1 and 2000),
  created_at timestamptz not null default now(),
  check ((subject_kind = 'none') = (subject_id is null))
);
create index beta_feedback_owner_idx on public.beta_feedback (owner_id, created_at);
create index beta_feedback_part_idx on public.beta_feedback (part, created_at);
alter table public.beta_feedback enable row level security;
revoke all on public.beta_feedback from public, anon, authenticated, service_role;

-- ---------------------------------------------------------------------------------------------------- the note checker
-- null = fine (and returns the cleaned note through p_clean); else the sentence to show. The path and link rule is the compilations request's own (20261127000300), plus an email address.
create function ryagram_private.beta_note_problem(p_note text, p_max int, out p_clean text, out p_problem text)
language plpgsql immutable set search_path = '' as $$
begin
  p_clean := null; p_problem := null;
  if p_note is null then
    return;
  end if;
  p_clean := regexp_replace(p_note, '[\u0001-\u0008\u000b\u000c\u000e-\u001f\u007f\u0080-\u009f\u00ad\u200b-\u200f\u2028-\u202e\u2060-\u206f\ufe00-\ufe0f\ufeff\ufff9-\ufffb\U000e0000-\U000e007f\U000e0100-\U000e01ef]', '', 'g');
  p_clean := btrim(p_clean, E' \t\r\n');
  if p_clean = '' then
    p_clean := null;
    return;
  end if;
  if char_length(p_clean) > p_max then
    p_problem := 'The note is at most ' || p_max || ' characters.';
  elsif p_clean ~* '([a-z]:[\\/]|\\\\[a-z0-9]|(^|[^a-z0-9._-])/(users|home|mnt|volumes|private|tmp|var|media|etc|srv|opt|root)/|[a-z][a-z0-9+.-]*://|www\.|%2f|%5c|%3a|(^|\s)~[a-z0-9_]*[/\\]|%[a-z_]+%|\$home\y|[\uff0f\uff3c\u2215\uff1a])' then
    p_problem := 'Leave out file names, folders and links: say what happened in your own words.';
  elsif p_clean ~* '[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}' then
    p_problem := 'Leave out email addresses: we already know which account sent this.';
  end if;
end $$;

-- ---------------------------------------------------------------------------------------------------- the one core (the site's call and the desktop app's call both end here)
create function ryagram_private.beta_feedback_add(me uuid, p_part text, p_subject_kind text, p_subject_id text, p_choice text, p_note text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare r ryagram_private.beta_feedback_rules; n int; note text; why text; fid bigint;
begin
  if me is null then
    raise exception 'Sign in to Ryagram first.' using errcode = '42501';
  end if;
  select * into r from ryagram_private.beta_feedback_rules where id;
  if p_part is null or not exists (select 1 from ryagram_private.beta_parts b where b.id = p_part and b.open) then
    raise exception 'That part of Ryagram is not taking feedback.' using errcode = '22023';
  end if;
  if p_choice is null or p_choice not in ('worked', 'wrong_result', 'broke', 'too_slow') then
    raise exception 'Pick one: it worked, the result is wrong, it broke, or it was too slow.' using errcode = '22023';
  end if;
  if p_subject_kind is null or p_subject_kind not in ('none', 'compilation_run', 'project', 'game_room', 'geo_spot', 'map_view') or ((p_subject_kind = 'none') <> (p_subject_id is null)) then
    raise exception 'That is not something feedback can be about.' using errcode = '22023';
  end if;
  if p_subject_kind = 'compilation_run' and (p_subject_id !~ '^[0-9]{1,18}$'
       or not exists (select 1 from public.compilation_runs c where c.id = p_subject_id::bigint and c.owner_id = me)) then
    raise exception 'That build is not one of yours.' using errcode = 'PT404';
  end if;
  if p_subject_kind = 'project' and (p_subject_id !~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
       or not exists (select 1 from public.projects p where p.id = p_subject_id::uuid and p.owner_id = me)) then
    raise exception 'That project is not one of yours.' using errcode = 'PT404';
  end if;
  if p_subject_kind = 'game_room' and p_subject_id !~ '^[A-Z0-9]{4,8}$' then
    raise exception 'That is not a game room code.' using errcode = '22023';
  end if;
  -- GEO 14:34: a place on the Perfect City map, an id the PAGE builds (county-kind-lat-lon at 3 decimals, about 110 m: where, never a home address), e.g. montgomery_oh-chicken-39759-n84192
  if p_subject_kind = 'geo_spot' and p_subject_id !~ '^[a-z0-9_]{1,40}-[a-z_]{1,30}-n?[0-9]{1,6}-n?[0-9]{1,6}$' then
    raise exception 'That is not a place on the map.' using errcode = '22023';
  end if;
  -- and a view of the zoom map: state fips-county fips-year, e.g. 39-39113-2024
  if p_subject_kind = 'map_view' and p_subject_id !~ '^[0-9]{2}-[0-9]{5}-[0-9]{4}$' then
    raise exception 'That is not a map view.' using errcode = '22023';
  end if;
  select c.p_clean, c.p_problem into note, why from ryagram_private.beta_note_problem(p_note, r.note_chars) c;
  if why is not null then
    raise exception '%', why using errcode = '22023';
  end if;
  perform ryagram_private.lock_owner(me);
  select count(*) into n from public.beta_feedback f where f.owner_id = me and f.created_at > now() - interval '24 hours';
  if n >= r.per_day then
    raise exception 'You have sent % notes today. Thank you: try again tomorrow.', r.per_day using errcode = 'PT429';
  end if;
  insert into public.beta_feedback (owner_id, part, subject_kind, subject_id, choice, note)
    values (me, p_part, p_subject_kind, p_subject_id, p_choice, note) returning id into fid;
  return jsonb_build_object('saved', true, 'id', fid, 'left_today', r.per_day - n - 1);
end $$;

-- ---------------------------------------------------------------------------------------------------- the person's calls
-- the site: the person in Ryagram (a connected AI's token and a worker are refused)
create function public.my_beta_feedback_add(p_part text, p_subject_kind text, p_subject_id text, p_choice text, p_note text default null) returns jsonb
language plpgsql security definer set search_path = '' as $$
begin
  perform ryagram_private.require_active();
  if exists (select 1 from public.workers w where w.user_id = auth.uid()) then
    raise exception 'A worker account is not a person.' using errcode = '42501';
  end if;
  return ryagram_private.beta_feedback_add(ryagram_private.require_app_session(), p_part, p_subject_kind, p_subject_id, p_choice, p_note);
end $$;

-- the desktop app's own Beta button: the computer signed in as the person (node_actor refuses a worker); node_runner only
create function public.node_beta_feedback(p_access_hash text, p_part text, p_subject_kind text, p_subject_id text, p_choice text, p_note text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid := ryagram_private.node_actor(p_access_hash);
begin
  perform ryagram_private.node_user_hit(me, 'beta_feedback', 30, 3600);
  return ryagram_private.beta_feedback_add(me, p_part, p_subject_kind, p_subject_id, p_choice, p_note);
end $$;

-- the person's own rows, newest first (at most 50)
create function public.my_beta_feedback_list() returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid;
begin
  perform ryagram_private.require_active();
  me := ryagram_private.require_app_session();
  return coalesce((select jsonb_agg(jsonb_build_object('id', f.id, 'part', f.part, 'subject_kind', f.subject_kind, 'subject_id', f.subject_id, 'choice', f.choice,
                                                       'note', f.note, 'at', f.created_at) order by f.id desc)
                     from (select * from public.beta_feedback x where x.owner_id = me order by x.id desc limit 50) f), '[]'::jsonb);
end $$;

-- ---------------------------------------------------------------------------------------------------- Ryan's view (an admin in the app)
create function public.admin_beta_feedback_list(p_part text default null, p_limit int default 100) returns jsonb
language plpgsql security definer set search_path = '' as $$
begin
  perform ryagram_private.require_admin();
  return jsonb_build_object(
    'counts', coalesce((select jsonb_object_agg(k.part || ':' || k.choice, k.n) from (select f.part, f.choice, count(*) as n from public.beta_feedback f
                                                                                       where p_part is null or f.part = p_part group by f.part, f.choice) k), '{}'::jsonb),
    'rows', coalesce((select jsonb_agg(jsonb_build_object('id', f.id, 'owner_id', f.owner_id, 'part', f.part, 'subject_kind', f.subject_kind, 'subject_id', f.subject_id,
                                                          'choice', f.choice, 'note', f.note, 'at', f.created_at) order by f.id desc)
                        from (select * from public.beta_feedback x where p_part is null or x.part = p_part order by x.id desc limit least(greatest(coalesce(p_limit, 100), 1), 500)) f), '[]'::jsonb));
end $$;

-- ---------------------------------------------------------------------------------------------------- grants
revoke execute on function ryagram_private.beta_note_problem(text, int), ryagram_private.beta_feedback_add(uuid, text, text, text, text, text) from public, anon, authenticated, service_role;
revoke execute on function public.node_beta_feedback(text, text, text, text, text, text) from public, anon, authenticated, service_role;
grant execute on function public.node_beta_feedback(text, text, text, text, text, text) to node_runner;
revoke execute on function public.my_beta_feedback_add(text, text, text, text, text), public.my_beta_feedback_list(), public.admin_beta_feedback_list(text, int)
  from public, anon, authenticated, service_role;
grant execute on function public.my_beta_feedback_add(text, text, text, text, text), public.my_beta_feedback_list(), public.admin_beta_feedback_list(text, int) to authenticated;
do $$
begin
  if exists (select 1 from pg_roles where rolname = 'connect_runner') then        -- a connected AI never sends or reads feedback
    revoke execute on function public.my_beta_feedback_add(text, text, text, text, text), public.my_beta_feedback_list(), public.admin_beta_feedback_list(text, int) from connect_runner;
  end if;
end $$;

select ryagram_private.gate_apply();                       -- every migration after the gate ends with this line (a test fails otherwise)

commit;
