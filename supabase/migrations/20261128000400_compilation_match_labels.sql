-- CALIBRATE FOR CREDITS, THE SERVER HALF OF RYAN'S 11-28 13:05 SHAPE: LABELS AND COUNTS ONLY, A CAPPED FREE-RENDER GRANT (BUILDER 2026-11-28, NOT APPLIED).
-- FACES' desktop app v11 (proposals/FACES-APP-V11-1128.md) lists the person's own matches after Plan; the person plays each one and presses Confirm or Reject. Their answers stay on the PC.
-- Only if they tick the (unticked) opt-in and press Send, the app sends ONE closed report per request through the computer's sign-in, ryagram.calibrate-report/0:
--   project_id, request_sha256, confirmed, rejected, total (their own clips), repeat_total and repeat_agree (clips shown twice: how many answers agreed), gold (up to 6 known-answer
--   pack clips: their pack id and the answer), opt_in (must be true). The server keeps those NUMBERS only, plus how many known-answer clips were answered right:
--   never a path, a file name, the phrase, a transcript, a time in a video, a clip, the film, or the pack answers themselves.
-- Enough confirmed clips in one report earn a free render: credits held for hold_hours, then added through grant_credits. Every number in ryagram_private.match_label_rules is a
--   PROPOSAL FOR RYAN'S YES; the whole thing is OFF until Ryan switches it on (enabled).
-- ONCE PER REQUEST: one report per account per request fingerprint, ever (a second build, a second project with the same request, a resend: never a second report or a second earn).
-- CAPS: per_day earns in 24 hours, per_week in 7 days, lifetime credits per account ever, weekly_budget credits for everyone together per week (Monday, UTC).
-- CHECKS the server makes itself: only the computer signed in as the person (node_actor), only a request this person's computer reported a build for, the counts add up and are no more than
--   the matches that request's builds reported, not faster than min_seconds_per_answer per answer since its first build started (the server clock), every repeat agreed, every known-answer
--   clip right (the key is server-side, ryagram_private.calibrate_pack_answers, EMPTY until the pack exists), and the account at least min_account_days old to earn.
-- WHAT THE SERVER CANNOT CHECK, said plainly: whether an answer about the person's OWN footage is TRUE (the server never sees it); a program driving a real browser looks like a person.
--   That is why the caps are small and the credits wait the hold first.
-- Calls: public.node_calibrate_answers(...) for the app (node_runner only), public.my_match_labels_get() for the site (the person, in the app session; a read).
--   Ryan's: ryagram_private.match_labels_release_due() (the tick that adds held credits once due) and ryagram_private.match_label_award_cancel(award, note) (stops a held award).
-- Apply AFTER 20261127000300_compilations_for_everyone.sql (compilation_runs, compilations_on) and phase-2b/credits_ledger.sql (grant_credits). No other table or function is changed.
-- Undo: rollbacks/20261128000400_compilation_match_labels_rollback.sql (refuses while any award is held). Check: live-steps/88_match_labels_check.sql.
begin;

-- ---------------------------------------------------------------------------------------------------- the numbers (proposals for Ryan's yes) and the master switch
create table ryagram_private.match_label_rules (
  id boolean primary key default true check (id),
  enabled boolean not null default false,                                                          -- Ryan's switch: off = nothing saved, nothing earned, nothing released
  confirms_per_earn int not null default 10 check (confirms_per_earn between 1 and 200),           -- confirmed own clips in ONE report to earn (FACES' CONFIRMS_NEEDED)
  credits_per_earn int not null default 1 check (credits_per_earn between 1 and 10),               -- one free render
  per_day int not null default 1 check (per_day between 0 and 50),                                 -- earns in any 24 hours
  per_week int not null default 3 check (per_week between 0 and 100),                              -- earns in any 7 days
  lifetime_credits int not null default 10 check (lifetime_credits between 0 and 1000),            -- per account, ever
  weekly_budget_credits int not null default 30 check (weekly_budget_credits between 0 and 500),   -- everyone together, per week
  hold_hours int not null default 24 check (hold_hours between 0 and 720),
  min_account_days int not null default 7 check (min_account_days between 0 and 365),
  min_seconds_per_answer numeric(4,1) not null default 2.0 check (min_seconds_per_answer between 0 and 60),
  report_days int not null default 7 check (report_days between 1 and 60)                          -- a request can be reported up to this many days after its first build started
);
insert into ryagram_private.match_label_rules default values;
revoke all on ryagram_private.match_label_rules from public, anon, authenticated, service_role;

-- The known-answer key for the public-domain pack (FACES' calibrate-pack; the pack does not exist yet, so this starts EMPTY). Never sent to anyone.
create table ryagram_private.calibrate_pack_answers (
  gold_id text primary key check (gold_id ~ '^pd-[0-9]{3}$'),
  answer text not null check (answer in ('confirm', 'reject')),
  retired boolean not null default false
);
revoke all on ryagram_private.calibrate_pack_answers from public, anon, authenticated, service_role;

-- ---------------------------------------------------------------------------------------------------- the reports: numbers only
create table public.compilation_match_labels (
  id bigint generated always as identity primary key,
  owner_id uuid not null references auth.users (id) on delete cascade,
  project_id uuid not null references public.projects (id) on delete cascade,
  request_sha256 text not null check (request_sha256 ~ '^[0-9a-f]{64}$'),
  confirmed int not null check (confirmed between 0 and 200),
  rejected int not null check (rejected between 0 and 200),
  total int not null check (total between 0 and 200),
  repeat_total int not null check (repeat_total between 0 and 200),
  repeat_agree int not null check (repeat_agree between 0 and 200),
  gold_total int not null check (gold_total between 0 and 6),                   -- known-answer clips answered
  gold_known int not null check (gold_known between 0 and 6),                   -- of them, in the server's key (not retired)
  gold_right int not null check (gold_right between 0 and 6),                   -- of those, answered right
  reported_at timestamptz not null default now(),
  unique (owner_id, request_sha256),                                            -- ONCE per account per request, ever
  check (confirmed + rejected <= total and repeat_agree <= repeat_total and gold_right <= gold_known and gold_known <= gold_total)
);

-- The earn ledger, APPEND-ONLY: an award (held until release_at), at most one release (with the credits ledger row) or one cancel.
create table public.match_label_awards (
  id bigint generated always as identity primary key,
  owner_id uuid not null references auth.users (id) on delete cascade,
  report_id bigint not null unique references public.compilation_match_labels (id) on delete cascade,   -- at most one earn per report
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
    return old;                                                                   -- an account or project deleted: its rows go with it (the foreign keys cascade)
  end if;
  raise exception 'Free-render reports and awards are append-only: cancel an award instead.' using errcode = '55000';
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

-- awards that count toward the caps: every award not cancelled (held or added) created after p_since; p_credits true: their credits, false: how many
create function ryagram_private.match_label_counted(p_owner uuid, p_since timestamptz, p_credits boolean) returns int
language sql stable security definer set search_path = '' as $$
  select coalesce(case when p_credits then sum(a.credits) else count(*) end, 0)::int from public.match_label_awards a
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
    lid := public.grant_credits(p_owner, 'grant', a.credits, 'Free render: checked the matches of a compilation', 'match-labels');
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
-- Returns {ok, already, credits_held, credits_added, release_at, not_earned}. not_earned says in one word why nothing was earned
-- (too_few, repeats, known_answer, account_new, day, week, lifetime, budget, already_sent) or is null. A report of the SAME request again is ok (already, nothing new):
-- the app may resend after a lost answer. Every refusal is in words and saves nothing.
create function public.node_calibrate_answers(p_access_hash text, p_project uuid, p_request_sha256 text, p_confirmed int, p_rejected int, p_total int,
                                              p_repeat_total int, p_repeat_agree int, p_gold jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid := ryagram_private.node_actor(p_access_hash); r ryagram_private.match_label_rules; first_start timestamptz; most int; g_total int; g_known int; g_right int;
        lid bigint; why text; wk date := (date_trunc('week', now() at time zone 'utc'))::date; used int; aid bigint; rel timestamptz; answers int;
begin
  select * into r from ryagram_private.match_label_rules where id;
  if not r.enabled then
    raise exception 'Checking matches for free renders is not open yet. Nothing was saved.' using errcode = '42501';
  end if;
  if not ryagram_private.compilations_on(me) then
    raise exception 'Compilations are not open for this account yet.' using errcode = '42501';
  end if;
  perform ryagram_private.node_user_hit(me, 'calibrate_answers', 30, 3600);
  if p_project is null or p_request_sha256 is null or p_request_sha256 !~ '^[0-9a-f]{64}$'
     or p_confirmed is null or p_rejected is null or p_total is null or p_repeat_total is null or p_repeat_agree is null
     or least(p_confirmed, p_rejected, p_total, p_repeat_total, p_repeat_agree) < 0 or greatest(p_confirmed, p_rejected, p_total, p_repeat_total, p_repeat_agree) > 200
     or p_confirmed + p_rejected > p_total or p_repeat_agree > p_repeat_total then
    raise exception 'The answers are whole numbers from 0 to 200 that add up. Nothing was saved.' using errcode = '22023';
  end if;
  if p_gold is null or jsonb_typeof(p_gold) <> 'array' or jsonb_array_length(p_gold) > 6
     or exists (select 1 from jsonb_array_elements(p_gold) e
                 where jsonb_typeof(e) <> 'object' or (select array_agg(k order by k) from jsonb_object_keys(e) k) is distinct from array['answer', 'gold_id']
                    or coalesce(e ->> 'gold_id', '') !~ '^pd-[0-9]{3}$' or coalesce(e ->> 'answer', '') not in ('confirm', 'reject'))
     or (select count(distinct e ->> 'gold_id') from jsonb_array_elements(p_gold) e) <> jsonb_array_length(p_gold) then
    raise exception 'The known-answer list holds at most 6 pack clips, each once, each confirm or reject. Nothing was saved.' using errcode = '22023';
  end if;
  perform ryagram_private.lock_owner(me);
  if exists (select 1 from public.compilation_match_labels x where x.owner_id = me and x.request_sha256 = p_request_sha256) then
    return jsonb_build_object('ok', true, 'already', true, 'credits_held', 0, 'credits_added', 0, 'release_at', null, 'not_earned', 'already_sent');
  end if;
  select min(c.started_at), max(c.matches) into first_start, most from public.compilation_runs c
   where c.owner_id = me and c.project_id = p_project and c.request_sha256 = p_request_sha256;
  if first_start is null then
    raise exception 'This computer has not reported a build of that request, so its answers cannot be taken.' using errcode = 'PT404';
  end if;
  if most is not null and p_total > most then
    raise exception 'There are more answers than the matches this request found. Nothing was saved.' using errcode = '22023';
  end if;
  if first_start < now() - make_interval(days => r.report_days) then
    raise exception 'That request was built more than % days ago, so its answers can no longer be taken.', r.report_days using errcode = '22023';
  end if;
  answers := p_confirmed + p_rejected + p_repeat_total + jsonb_array_length(p_gold);
  if extract(epoch from now() - first_start) < answers * r.min_seconds_per_answer then
    raise exception 'Those answers came faster than a person can play the clips. Nothing was saved.' using errcode = '22023';
  end if;
  select count(*), count(k.gold_id), count(k.gold_id) filter (where k.answer = e ->> 'answer')
    into g_total, g_known, g_right
    from jsonb_array_elements(p_gold) e left join ryagram_private.calibrate_pack_answers k on k.gold_id = e ->> 'gold_id' and not k.retired;
  insert into public.compilation_match_labels (owner_id, project_id, request_sha256, confirmed, rejected, total, repeat_total, repeat_agree, gold_total, gold_known, gold_right)
    values (me, p_project, p_request_sha256, p_confirmed, p_rejected, p_total, p_repeat_total, p_repeat_agree, g_total, g_known, g_right) returning id into lid;
  if p_confirmed < r.confirms_per_earn then
    why := 'too_few';
  elsif p_repeat_agree < p_repeat_total then
    why := 'repeats';
  elsif g_right < g_known then
    why := 'known_answer';
  elsif exists (select 1 from auth.users u where u.id = me and u.created_at > now() - make_interval(days => r.min_account_days)) then
    why := 'account_new';
  elsif ryagram_private.match_label_counted(me, '-infinity', true) + r.credits_per_earn > r.lifetime_credits then
    why := 'lifetime';
  elsif ryagram_private.match_label_counted(me, now() - interval '7 days', false) >= r.per_week then
    why := 'week';
  elsif ryagram_private.match_label_counted(me, now() - interval '24 hours', false) >= r.per_day then
    why := 'day';
  else
    insert into ryagram_private.match_label_budget (week_start) values (wk) on conflict (week_start) do nothing;
    select used_credits into used from ryagram_private.match_label_budget where week_start = wk for update;   -- the budget lock
    if used + r.credits_per_earn > r.weekly_budget_credits then
      why := 'budget';
    else
      update ryagram_private.match_label_budget set used_credits = used + r.credits_per_earn where week_start = wk;
      rel := now() + make_interval(hours => r.hold_hours);
      insert into public.match_label_awards (owner_id, report_id, credits, budget_week, release_at)
        values (me, lid, r.credits_per_earn, wk, rel) returning id into aid;
    end if;
  end if;
  perform ryagram_private.match_labels_release_owner(me);                       -- anything of theirs already due (a zero hold adds this one at once)
  return jsonb_build_object('ok', true, 'already', false,
                            'credits_held', case when aid is not null and not exists (select 1 from public.match_label_releases x where x.award_id = aid) then r.credits_per_earn else 0 end,
                            'credits_added', case when aid is not null and exists (select 1 from public.match_label_releases x where x.award_id = aid) then r.credits_per_earn else 0 end,
                            'release_at', rel, 'not_earned', why);
end $$;

-- ---------------------------------------------------------------------------------------------------- the site's read (the person, in the app session; a read only, it changes nothing)
create function public.my_match_labels_get() returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid := ryagram_private.require_app_session(); r ryagram_private.match_label_rules;
begin
  select * into r from ryagram_private.match_label_rules where id;
  return jsonb_build_object(
    'open', r.enabled and ryagram_private.compilations_on(me),
    'confirms_per_earn', r.confirms_per_earn, 'credits_per_earn', r.credits_per_earn,
    'reports', (select count(*) from public.compilation_match_labels x where x.owner_id = me),
    'confirmed', coalesce((select sum(x.confirmed) from public.compilation_match_labels x where x.owner_id = me), 0),
    'credits_held', coalesce((select sum(a.credits) from public.match_label_awards a where a.owner_id = me
                                and not exists (select 1 from public.match_label_releases x where x.award_id = a.id)
                                and not exists (select 1 from public.match_label_cancels c where c.award_id = a.id)), 0),
    'credits_added', coalesce((select sum(a.credits) from public.match_label_awards a join public.match_label_releases x on x.award_id = a.id where a.owner_id = me), 0),
    'next_release_at', (select min(a.release_at) from public.match_label_awards a where a.owner_id = me
                          and not exists (select 1 from public.match_label_releases x where x.award_id = a.id)
                          and not exists (select 1 from public.match_label_cancels c where c.award_id = a.id)),
    'lifetime_left', greatest(r.lifetime_credits - ryagram_private.match_label_counted(me, '-infinity', true), 0));
end $$;

-- ---------------------------------------------------------------------------------------------------- grants
revoke execute on function ryagram_private.match_labels_append_only(), ryagram_private.match_labels_on(), ryagram_private.match_label_counted(uuid, timestamptz, boolean),
  ryagram_private.match_labels_release_owner(uuid), ryagram_private.match_labels_release_due(), ryagram_private.match_label_award_cancel(bigint, text)
  from public, anon, authenticated, service_role;
revoke execute on function public.node_calibrate_answers(text, uuid, text, int, int, int, int, int, jsonb), public.my_match_labels_get() from public, anon, authenticated, service_role;
grant execute on function public.node_calibrate_answers(text, uuid, text, int, int, int, int, int, jsonb) to node_runner;
grant execute on function public.my_match_labels_get() to authenticated;

select ryagram_private.gate_apply();                       -- every migration after the gate ends with this line (a test fails otherwise)

commit;
