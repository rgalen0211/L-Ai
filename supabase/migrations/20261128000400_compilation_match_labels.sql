-- CALIBRATE FOR CREDITS, THE SERVER HALF OF RYAN'S 11-28 13:05 SHAPE: LABELS AND COUNTS ONLY, A CAPPED FREE-RENDER GRANT (BUILDER 2026-11-28, NOT APPLIED).
-- After a compilation is built on the person's own PC, the desktop app shows its matches and the person says, for each one, yes (the right words), no, or can't tell.
-- The app sends ONE line of letters for that build, c (yes), r (no) or u (can't tell), one letter per match in the order the build reported them, and the id of the consent words it showed.
-- The server keeps the letters and their counts, nothing else: never a path, a file name, a phrase, a transcript, a time in a video, a clip or the film.
-- Enough decided labels on one build (yes AND no both count, so saying yes to everything never earns more) earn a free render: credits held for hold_hours, then added
-- through grant_credits. Every number in ryagram_private.match_label_rules is a PROPOSAL FOR RYAN'S YES; the whole thing is OFF until Ryan switches it on (enabled).
-- CAPS: at most one earn per build, per_day per 24 hours, per_week per 7 days, lifetime per account ever, and weekly_budget credits for everyone together per week (Monday, UTC).
-- CHECKS the server can make itself: only the computer signed in as the person (node_actor), only a FINISHED build of theirs (state done), the number of letters equals the matches that
--   build reported, once per build, within 7 days of it ending, and not faster than min_seconds_per_label per letter after it ended (the server clock). Account at least min_account_days old to earn.
-- WHAT THE SERVER CANNOT CHECK, said plainly: whether a label is TRUE (the server never sees the footage). That is why the caps are small and the credits wait the hold first.
-- Calls: public.node_compilation_labels(p_access_hash, p_run, p_words_id, p_labels) for the app (node_runner only), public.my_match_labels_get() for the site (the person, in the app session).
--   Ryan's: ryagram_private.match_labels_release_due() (the tick that adds held credits once due) and ryagram_private.match_label_award_cancel(award, note) (stops a held award).
-- Apply AFTER 20261127000300_compilations_for_everyone.sql (compilation_runs, compilations_on) and phase-2b/credits_ledger.sql (grant_credits). No other table or function is changed.
-- Undo: rollbacks/20261128000400_compilation_match_labels_rollback.sql (refuses while any award is held). Check: live-steps/88_match_labels_check.sql.
begin;

-- ---------------------------------------------------------------------------------------------------- the numbers (proposals for Ryan's yes) and the master switch
create table ryagram_private.match_label_rules (
  id boolean primary key default true check (id),
  enabled boolean not null default false,                                                          -- Ryan's switch: off = nothing saved, nothing earned, nothing released
  words_id text not null default 'match-labels-1' check (words_id ~ '^match-labels-[0-9]{1,4}$'),  -- the consent words the app must have shown (FACES/WEB word them, FOR RYAN'S YES)
  labels_per_earn int not null default 20 check (labels_per_earn between 1 and 1000),              -- decided labels (yes or no) on ONE build to earn
  credits_per_earn int not null default 1 check (credits_per_earn between 1 and 10),               -- one free render
  per_day int not null default 1 check (per_day between 0 and 50),                                 -- earns in any 24 hours
  per_week int not null default 3 check (per_week between 0 and 100),                              -- earns in any 7 days
  lifetime_credits int not null default 10 check (lifetime_credits between 0 and 1000),            -- per account, ever
  weekly_budget_credits int not null default 30 check (weekly_budget_credits between 0 and 500),   -- everyone together, per week
  hold_hours int not null default 24 check (hold_hours between 0 and 720),
  min_account_days int not null default 7 check (min_account_days between 0 and 365),
  min_seconds_per_label numeric(4,1) not null default 2.0 check (min_seconds_per_label between 0 and 60),
  label_days int not null default 7 check (label_days between 1 and 60)                            -- a build can be labelled up to this many days after it ended
);
insert into ryagram_private.match_label_rules default values;
revoke all on ryagram_private.match_label_rules from public, anon, authenticated, service_role;

-- ---------------------------------------------------------------------------------------------------- the labels: letters and counts, nothing else
create table public.compilation_match_labels (
  run_id bigint primary key references public.compilation_runs (id) on delete cascade,              -- once per build
  owner_id uuid not null references auth.users (id) on delete cascade,
  words_id text not null check (words_id ~ '^match-labels-[0-9]{1,4}$'),
  labels text not null check (labels ~ '^[cru]+$' and char_length(labels) <= 1000),                                        -- c yes, r no, u can't tell; one per match, in the build's order
  confirmed int generated always as (char_length(labels) - char_length(replace(labels, 'c', ''))) stored,
  rejected int generated always as (char_length(labels) - char_length(replace(labels, 'r', ''))) stored,
  unsure int generated always as (char_length(labels) - char_length(replace(labels, 'u', ''))) stored,
  labelled_at timestamptz not null default now()
);
create index compilation_match_labels_owner_idx on public.compilation_match_labels (owner_id, labelled_at);

-- The earn ledger, APPEND-ONLY: an award (held until release_at), at most one release (with the credits ledger row) or one cancel.
create table public.match_label_awards (
  id bigint generated always as identity primary key,
  owner_id uuid not null references auth.users (id) on delete cascade,
  run_id bigint not null unique references public.compilation_match_labels (run_id) on delete cascade,   -- at most one earn per build
  credits int not null check (credits between 1 and 10),
  budget_week date not null,
  release_at timestamptz not null,
  created_at timestamptz not null default now()
);
create index match_label_awards_owner_idx on public.match_label_awards (owner_id, created_at);
create table public.match_label_releases (
  award_id bigint primary key references public.match_label_awards (id) on delete cascade,
  owner_id uuid not null,
  ledger_id bigint not null unique,
  released_at timestamptz not null default now()
);
create table public.match_label_cancels (
  award_id bigint primary key references public.match_label_awards (id) on delete cascade,
  note text not null check (char_length(note) between 3 and 200),
  cancelled_at timestamptz not null default now()
);
create table ryagram_private.match_label_budget (
  week_start date primary key,
  used_credits int not null default 0 check (used_credits >= 0)
);
revoke all on ryagram_private.match_label_budget from public, anon, authenticated, service_role;

create function ryagram_private.match_labels_append_only() returns trigger
language plpgsql set search_path = '' as $$
begin
  if tg_op = 'DELETE' and pg_trigger_depth() > 1 then
    return old;                                                                   -- an account or build deleted: its rows go with it (the foreign keys cascade)
  end if;
  raise exception 'Free-render labels and awards are append-only: cancel an award instead.' using errcode = '55000';
end $$;
create trigger compilation_match_labels_append_only before update or delete on public.compilation_match_labels for each row execute function ryagram_private.match_labels_append_only();
create trigger match_label_awards_append_only before update or delete on public.match_label_awards for each row execute function ryagram_private.match_labels_append_only();
create trigger match_label_releases_append_only before update or delete on public.match_label_releases for each row execute function ryagram_private.match_labels_append_only();
create trigger match_label_cancels_append_only before update or delete on public.match_label_cancels for each row execute function ryagram_private.match_labels_append_only();

-- RLS on and NO grant to any API role: the calls below are the only way in.
alter table public.compilation_match_labels enable row level security;
alter table public.match_label_awards enable row level security;
alter table public.match_label_releases enable row level security;
alter table public.match_label_cancels enable row level security;
revoke all on public.compilation_match_labels, public.match_label_awards, public.match_label_releases, public.match_label_cancels from public, anon, authenticated, service_role;

-- ---------------------------------------------------------------------------------------------------- helpers
create function ryagram_private.match_labels_on() returns boolean
language sql stable security definer set search_path = '' as $$
  select coalesce((select r.enabled from ryagram_private.match_label_rules r where r.id), false)
$$;

-- credits that count toward the caps: every award not cancelled (held or added), inside p_since
create function ryagram_private.match_label_counted(p_owner uuid, p_since timestamptz) returns int
language sql stable security definer set search_path = '' as $$
  select coalesce(sum(a.credits), 0)::int from public.match_label_awards a
   where a.owner_id = p_owner and a.created_at > p_since
     and not exists (select 1 from public.match_label_cancels c where c.award_id = a.id)
$$;

-- Adds every due award of one person. Held (not added, not cancelled) while the switch is off or compilations are closed for them.
create function ryagram_private.match_labels_release_owner(p_owner uuid) returns int
language plpgsql security definer set search_path = '' as $$
declare a record; lid bigint; given int := 0;
begin
  if not ryagram_private.match_labels_on() or not ryagram_private.compilations_on(p_owner) then
    return 0;
  end if;
  perform ryagram_private.lock_owner(p_owner);
  for a in select w.id, w.credits from public.match_label_awards w
            where w.owner_id = p_owner and w.release_at <= now()
              and not exists (select 1 from public.match_label_releases x where x.award_id = w.id)
              and not exists (select 1 from public.match_label_cancels c where c.award_id = w.id)
            order by w.id loop
    lid := public.grant_credits(p_owner, 'grant', a.credits, 'Free render: labelled the matches of a compilation', 'match-labels');
    if lid is null then
      raise exception 'The credits ledger did not take the free render, so nothing was given.' using errcode = '55000';
    end if;
    insert into public.match_label_releases (award_id, owner_id, ledger_id) values (a.id, p_owner, lid);
    given := given + a.credits;
  end loop;
  return given;
end $$;

-- Ryan's tick (the dashboard or a scheduled job): adds every due award. The switch off stops every release at once.
create function ryagram_private.match_labels_release_due() returns int
language plpgsql security definer set search_path = '' as $$
declare o uuid; n int := 0;
begin
  if not ryagram_private.match_labels_on() then
    return 0;
  end if;
  for o in select distinct w.owner_id from public.match_label_awards w
            where w.release_at <= now()
              and not exists (select 1 from public.match_label_releases x where x.award_id = w.id)
              and not exists (select 1 from public.match_label_cancels c where c.award_id = w.id) loop
    n := n + ryagram_private.match_labels_release_owner(o);
  end loop;
  return n;
end $$;

-- Ryan's stop for a HELD award (an abuse report, a mistake). Its credits go back to the week's budget. An award already added is not taken back here: that is the credits ledger's own adjust.
create function ryagram_private.match_label_award_cancel(p_award bigint, p_note text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare w public.match_label_awards; note text := btrim(p_note, E' \t\r\n');
begin
  if p_note is null or char_length(note) not between 3 and 200 then
    raise exception 'Say why it is being cancelled, in a few words.' using errcode = '22023';
  end if;
  select * into w from public.match_label_awards where id = p_award;
  if w.id is null then
    raise exception 'No free-render award with that number.' using errcode = 'PT404';
  end if;
  perform ryagram_private.lock_owner(w.owner_id);
  if exists (select 1 from public.match_label_cancels c where c.award_id = p_award) then
    raise exception 'That award was already cancelled.' using errcode = '22023';
  end if;
  if exists (select 1 from public.match_label_releases x where x.award_id = p_award) then
    raise exception 'That free render was already added to the account; take it back through the credits ledger, not here.' using errcode = '22023';
  end if;
  insert into public.match_label_cancels (award_id, note) values (p_award, note);
  update ryagram_private.match_label_budget set used_credits = greatest(used_credits - w.credits, 0) where week_start = w.budget_week;
  return jsonb_build_object('cancelled', p_award, 'credits', w.credits);
end $$;

-- ---------------------------------------------------------------------------------------------------- the app's one call (through the node function, the computer's token)
-- Returns {saved, confirmed, rejected, unsure, credits_held, release_at, not_earned}. not_earned says in one word why nothing was earned
-- (too_few, account_new, day, week, lifetime, budget) or is null. Every refusal is in words and saves nothing.
create function public.node_compilation_labels(p_access_hash text, p_run bigint, p_words_id text, p_labels text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid := ryagram_private.node_actor(p_access_hash); r ryagram_private.match_label_rules; run public.compilation_runs; l public.compilation_match_labels;
        decided int; why text; wk date := (date_trunc('week', now() at time zone 'utc'))::date; used int; aid bigint; rel timestamptz;
begin
  select * into r from ryagram_private.match_label_rules where id;
  if not r.enabled then
    raise exception 'Labelling matches for free renders is not open yet. Nothing was saved.' using errcode = '42501';
  end if;
  if not ryagram_private.compilations_on(me) then
    raise exception 'Compilations are not open for this account yet.' using errcode = '42501';
  end if;
  perform ryagram_private.node_user_hit(me, 'compilation_labels', 60, 3600);
  if p_words_id is null or p_words_id <> r.words_id then
    raise exception 'The app showed words that are not the current ones about how labels are used. Update the app; nothing was saved.' using errcode = '22023';
  end if;
  if p_labels is null or p_labels !~ '^[cru]+$' or char_length(p_labels) > 1000 then
    raise exception 'The labels are one letter per match: c (yes), r (no) or u (can''t tell), at most 1000. Nothing was saved.' using errcode = '22023';
  end if;
  perform ryagram_private.lock_owner(me);
  select * into run from public.compilation_runs where id = p_run and owner_id = me;
  if run.id is null then
    raise exception 'That build is not one of yours.' using errcode = 'PT404';
  end if;
  if run.state <> 'done' or run.ended_at is null then
    raise exception 'Only a finished build can be labelled.' using errcode = '22023';
  end if;
  if run.matches is null or char_length(p_labels) <> run.matches then
    raise exception 'There must be one label for each of the % matches this build reported. Nothing was saved.', coalesce(run.matches, 0) using errcode = '22023';
  end if;
  if run.ended_at < now() - make_interval(days => r.label_days) then
    raise exception 'That build ended more than % days ago, so it can no longer be labelled.', r.label_days using errcode = '22023';
  end if;
  if exists (select 1 from public.compilation_match_labels x where x.run_id = p_run) then
    raise exception 'That build was already labelled.' using errcode = '22023';
  end if;
  if extract(epoch from now() - run.ended_at) < char_length(p_labels) * r.min_seconds_per_label then
    raise exception 'Those labels came faster than a person can watch the matches. Watch each one, then send them again; nothing was saved.' using errcode = '22023';
  end if;
  insert into public.compilation_match_labels (run_id, owner_id, words_id, labels) values (p_run, me, p_words_id, p_labels) returning * into l;
  decided := l.confirmed + l.rejected;
  if decided < r.labels_per_earn then
    why := 'too_few';
  elsif exists (select 1 from auth.users u where u.id = me and u.created_at > now() - make_interval(days => r.min_account_days)) then
    why := 'account_new';
  elsif ryagram_private.match_label_counted(me, '-infinity') + r.credits_per_earn > r.lifetime_credits then
    why := 'lifetime';
  elsif (select count(*) from public.match_label_awards a where a.owner_id = me and a.created_at > now() - interval '7 days'
            and not exists (select 1 from public.match_label_cancels c where c.award_id = a.id)) >= r.per_week then
    why := 'week';
  elsif (select count(*) from public.match_label_awards a where a.owner_id = me and a.created_at > now() - interval '24 hours'
            and not exists (select 1 from public.match_label_cancels c where c.award_id = a.id)) >= r.per_day then
    why := 'day';
  else
    insert into ryagram_private.match_label_budget (week_start) values (wk) on conflict (week_start) do nothing;
    select used_credits into used from ryagram_private.match_label_budget where week_start = wk for update;   -- the budget lock
    if used + r.credits_per_earn > r.weekly_budget_credits then
      why := 'budget';
    else
      update ryagram_private.match_label_budget set used_credits = used + r.credits_per_earn where week_start = wk;
      rel := now() + make_interval(hours => r.hold_hours);
      insert into public.match_label_awards (owner_id, run_id, credits, budget_week, release_at)
        values (me, p_run, r.credits_per_earn, wk, rel) returning id into aid;
    end if;
  end if;
  perform ryagram_private.match_labels_release_owner(me);                       -- anything of theirs already due (a zero hold adds this one at once)
  return jsonb_build_object('saved', true, 'confirmed', l.confirmed, 'rejected', l.rejected, 'unsure', l.unsure,
                            'credits_held', case when aid is not null and not exists (select 1 from public.match_label_releases x where x.award_id = aid) then r.credits_per_earn else 0 end,
                            'credits_added', case when aid is not null and exists (select 1 from public.match_label_releases x where x.award_id = aid) then r.credits_per_earn else 0 end,
                            'release_at', case when aid is not null then rel end, 'not_earned', why);
end $$;

-- ---------------------------------------------------------------------------------------------------- the site's read (the person, in the app session; a read only, it changes nothing)
create function public.my_match_labels_get() returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid := ryagram_private.require_app_session(); r ryagram_private.match_label_rules; life int;
begin
  select * into r from ryagram_private.match_label_rules where id;
  life := ryagram_private.match_label_counted(me, '-infinity');
  return jsonb_build_object(
    'open', r.enabled and ryagram_private.compilations_on(me),
    'words_id', r.words_id, 'labels_per_earn', r.labels_per_earn, 'credits_per_earn', r.credits_per_earn,
    'builds_labelled', (select count(*) from public.compilation_match_labels x where x.owner_id = me),
    'labels', coalesce((select sum(char_length(x.labels)) from public.compilation_match_labels x where x.owner_id = me), 0),
    'credits_held', coalesce((select sum(a.credits) from public.match_label_awards a where a.owner_id = me
                                and not exists (select 1 from public.match_label_releases x where x.award_id = a.id)
                                and not exists (select 1 from public.match_label_cancels c where c.award_id = a.id)), 0),
    'credits_added', coalesce((select sum(a.credits) from public.match_label_awards a join public.match_label_releases x on x.award_id = a.id where a.owner_id = me), 0),
    'next_release_at', (select min(a.release_at) from public.match_label_awards a where a.owner_id = me
                          and not exists (select 1 from public.match_label_releases x where x.award_id = a.id)
                          and not exists (select 1 from public.match_label_cancels c where c.award_id = a.id)),
    'lifetime_left', greatest(r.lifetime_credits - life, 0));
end $$;

-- ---------------------------------------------------------------------------------------------------- grants
revoke execute on function ryagram_private.match_labels_append_only(), ryagram_private.match_labels_on(), ryagram_private.match_label_counted(uuid, timestamptz),
  ryagram_private.match_labels_release_owner(uuid), ryagram_private.match_labels_release_due(), ryagram_private.match_label_award_cancel(bigint, text)
  from public, anon, authenticated, service_role;
revoke execute on function public.node_compilation_labels(text, bigint, text, text), public.my_match_labels_get() from public, anon, authenticated, service_role;
grant execute on function public.node_compilation_labels(text, bigint, text, text) to node_runner;
grant execute on function public.my_match_labels_get() to authenticated;

select ryagram_private.gate_apply();                       -- every migration after the gate ends with this line (a test fails otherwise)

commit;
