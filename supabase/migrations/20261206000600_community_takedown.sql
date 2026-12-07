-- THE COMMUNITY TAKEDOWN PATH, SERVER HALF (BUILDER 2026-12-06, NOT APPLIED). Ryan 12-06 11:53: "a report button and a takedown path (your DMCA draft)".
-- The paper: proposals/BUILDER-DMCA-AGENT-AND-TAKEDOWN-1204.md section 3 (steps 3 to 7) and section 6 items 3, 4 and 6; counsel's list: addendum item 11a.
-- WHAT IT ADDS, for Ryan only (an admin in the app; nobody else, no grant on the tables):
--   * a COPYRIGHT CASE for one Community item (a recipe or a media item, by kind and id), tied to its copyright report when there is one (a notice by email
--     has none): the date the notice came, whether it holds every item the law asks for (yes or no, Ryan's reading), the date the person who shared it was
--     told, the date a counter-notice came, a court-action flag, and the outcome (held, restored, taken_down)
--   * HOLD (admin_community_copyright_hold): the item goes on the hidden list while the case is open. NOT FINAL: while a case is held, the report decision
--     (admin_community_item_decide) cannot show it again or take it down; only this case can.
--   * RECORD (admin_community_copyright_record): uploader_told, counter_notice or court_action, each with its date (today if none; never in the future,
--     never before the notice)
--   * RESTORE after a counter-notice (admin_community_copyright_restore): REFUSED before business day 10 after the counter-notice came, REFUSED when a court
--     action is reported, REFUSED with no counter-notice. It takes the item off the hidden list and closes its open reports as kept.
--   * TAKE DOWN (admin_community_copyright_take_down): final. Refused while a counter-notice is recorded and no court action is reported (then the law's path
--     is the restore). It keeps the item hidden as taken_down, closes its open reports as taken_down, and COUNTS against the owner when the owner is known.
--   * THE DUE LIST (admin_community_copyright_due): every held case with its restore-from day (business day 10) and restore-by day (business day 14), and a
--     state: no_counter_notice, waiting, restore_now, LATE (past day 14: Ryan acts that day), court_action
--   * THE OWNER COUNT (admin_community_copyright_owners): copyright take-downs per owner, and which owners are at the threshold (3). NOTHING CLOSES AN
--     ACCOUNT HERE: Ryan uses the existing account switches and deletion, by hand, after counsel's answer.
--   * an AUDIT ROW for every act: which case, who, what, when, an optional reason (at most 500 characters)
-- THE OWNER: no Community table in the database holds who shared an item yet (WEB's listing store), so the case takes the owner's account from Ryan when he
--   knows it, and a take-down with no owner is counted under "owner unknown". OPEN QUESTION (WEB, then counsel): where the owner comes from once listings live.
-- BUSINESS DAYS: Monday to Friday, in the time zone in the rules row (EST5EDT: U.S. Eastern with daylight time, as visit counting uses). HOLIDAYS ARE NOT COUNTED OUT: an OPEN QUESTION for counsel (do U.S.
--   federal holidays count, and whose time zone). Counting a holiday as a business day can only make the restore-from day EARLIER, so until counsel answers,
--   Ryan reads the due list's dates as the earliest possible.
-- EVERY NUMBER (10, 14, 3), EVERY STATE NAME AND EVERY SENTENCE IS A DRAFT FOR COUNSEL AND RYAN'S YES (the numbers are a row in ryagram_private, no code change).
-- NOT HERE: telling the owner (mail is off; an outbox line once it is on), the owner-facing "hidden because of a copyright notice" line (WEB's page), the
--   copyright notice page itself (the 12-04 paper, section 6 items 1 and 2), and any automatic account closing.
-- NEEDS 20261206000300_community_reports.sql applied FIRST (live step 106); applied before it, this file stops with that sentence and changes nothing.
-- AFTER-CHECK: supabase/live-steps/109_community_takedown_check.sql. UNDO: supabase/rollbacks/20261206000600_community_takedown_rollback.sql.
-- CHECKS: supabase/tests/test_community_takedown_1206.py (a local Postgres with every migration).

begin;

do $do$
begin
  if to_regclass('public.community_hidden') is null or to_regclass('public.community_reports') is null then
    raise exception 'Apply 20261206000300_community_reports.sql first: the Community report tables are not there yet. Nothing was changed.';
  end if;
end $do$;

-- ---------------------------------------------------------------------------------------------------- the numbers (drafts for counsel and Ryan's yes)
create table ryagram_private.community_takedown_rules (
  id boolean primary key default true check (id),
  restore_from_day int not null default 10 check (restore_from_day between 1 and 30),
  restore_by_day int not null default 14 check (restore_by_day between 1 and 30),
  owner_threshold int not null default 3 check (owner_threshold between 1 and 20),
  time_zone text not null default 'EST5EDT',
  check (restore_by_day >= restore_from_day)
);
insert into ryagram_private.community_takedown_rules default values;
revoke all on ryagram_private.community_takedown_rules from public, anon, authenticated, service_role;

-- the n-th business day (Monday to Friday) AFTER a date; holidays are NOT taken out (an open question for counsel, see the top)
create function ryagram_private.community_business_day(p_from date, p_n int) returns date
language sql immutable set search_path = '' as $$
  select d::date from generate_series(p_from + 1, p_from + p_n * 2 + 7, interval '1 day') d
   where extract(isodow from d) < 6 order by d offset greatest(p_n, 1) - 1 limit 1
$$;
revoke execute on function ryagram_private.community_business_day(date, int) from public, anon, authenticated, service_role;

create function ryagram_private.community_today() returns date
language sql stable set search_path = '' as $$
  select (now() at time zone (select r.time_zone from ryagram_private.community_takedown_rules r where r.id))::date
$$;
revoke execute on function ryagram_private.community_today() from public, anon, authenticated, service_role;

-- ---------------------------------------------------------------------------------------------------- the case and its audit
create table public.community_copyright_cases (
  id bigint generated always as identity primary key,
  item_kind text not null check (item_kind in ('recipe', 'media')),
  item_id text not null check (item_id ~ '^[A-Za-z0-9_-]{1,64}$'),
  report_id bigint unique references public.community_reports (id) on delete set null,
  owner_id uuid references auth.users (id) on delete set null,
  notice_on date not null,
  notice_complete boolean not null,
  uploader_told_on date,
  counter_notice_on date,
  court_action boolean not null default false,
  outcome text not null default 'held' check (outcome in ('held', 'restored', 'taken_down')),
  created_at timestamptz not null default now(),
  decided_at timestamptz,
  check ((outcome = 'held') = (decided_at is null)),
  check (uploader_told_on is null or uploader_told_on >= notice_on),
  check (counter_notice_on is null or counter_notice_on >= notice_on),
  check (outcome <> 'restored' or (counter_notice_on is not null and not court_action))
);
create unique index community_copyright_cases_one_held on public.community_copyright_cases (item_kind, item_id) where outcome = 'held';
create index community_copyright_cases_owner_idx on public.community_copyright_cases (owner_id) where outcome = 'taken_down';
alter table public.community_copyright_cases enable row level security;
revoke all on public.community_copyright_cases from public, anon, authenticated, service_role;

create table public.community_copyright_audit (
  id bigint generated always as identity primary key,
  case_id bigint not null references public.community_copyright_cases (id),
  actor_id uuid,
  action text not null check (action in ('hold', 'uploader_told', 'counter_notice', 'court_action', 'restore', 'take_down')),
  on_day date,
  why text check (why is null or char_length(why) between 1 and 500),
  at timestamptz not null default now()
);
create index community_copyright_audit_case_idx on public.community_copyright_audit (case_id, id);
alter table public.community_copyright_audit enable row level security;
revoke all on public.community_copyright_audit from public, anon, authenticated, service_role;

-- ---------------------------------------------------------------------------------------------------- a held item is decided only in its case
-- The report decision (20261206000300) shows an item again (delete) or takes it down (update). While a copyright case holds the item, both are refused here;
-- the case's own restore and take-down set a transaction-local flag first. The flag is set only inside those two admin calls (set_config is not an API call).
create function ryagram_private.community_hidden_case_guard() returns trigger
language plpgsql set search_path = '' as $$
begin
  if coalesce(current_setting('ryagram.community_copyright_case', true), '') <> 'on'
     and exists (select 1 from public.community_copyright_cases c where c.item_kind = old.item_kind and c.item_id = old.item_id and c.outcome = 'held') then
    raise exception 'This item is held on a copyright notice: decide it in its copyright case (restore after a counter-notice, or take down).' using errcode = '55000';
  end if;
  return case when tg_op = 'DELETE' then old else new end;
end $$;
revoke execute on function ryagram_private.community_hidden_case_guard() from public, anon, authenticated, service_role;
create trigger community_hidden_case_guard before update or delete on public.community_hidden
  for each row execute function ryagram_private.community_hidden_case_guard();

create function ryagram_private.community_case_why(p_why text) returns text
language plpgsql immutable set search_path = '' as $$
declare w text := nullif(btrim(coalesce(p_why, '')), '');
begin
  if w is not null and char_length(w) > 500 then
    raise exception 'The reason is at most 500 characters.' using errcode = '22023';
  end if;
  return w;
end $$;
revoke execute on function ryagram_private.community_case_why(text) from public, anon, authenticated, service_role;

-- the held case, locked, or the sentence
create function ryagram_private.community_held_case(p_case_id bigint) returns public.community_copyright_cases
language plpgsql set search_path = '' as $$
declare c public.community_copyright_cases;
begin
  select * into c from public.community_copyright_cases x where x.id = p_case_id for update;
  if not found then
    raise exception 'There is no copyright case with that number.' using errcode = '22023';
  end if;
  if c.outcome <> 'held' then
    raise exception 'That copyright case is already decided (%).', c.outcome using errcode = '55000';
  end if;
  return c;
end $$;
revoke execute on function ryagram_private.community_held_case(bigint) from public, anon, authenticated, service_role;

-- ---------------------------------------------------------------------------------------------------- Ryan's calls (an admin in the app)
create function public.admin_community_copyright_hold(p_item_kind text, p_item_id text, p_notice_on date, p_notice_complete boolean,
                                                      p_report_id bigint default null, p_owner_id uuid default null, p_why text default null) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid; w text; cid bigint;
begin
  me := ryagram_private.require_admin();
  if p_item_kind is null or p_item_kind not in ('recipe', 'media') or p_item_id is null or p_item_id !~ '^[A-Za-z0-9_-]{1,64}$' then
    raise exception 'That item is not in the form Community reads.' using errcode = '22023';
  end if;
  if p_notice_on is null or p_notice_on > ryagram_private.community_today() or p_notice_complete is null then
    raise exception 'Give the day the notice came (not in the future) and whether it holds every item the law asks for.' using errcode = '22023';
  end if;
  w := ryagram_private.community_case_why(p_why);
  if p_report_id is not null and not exists (select 1 from public.community_reports r where r.id = p_report_id and r.reason = 'copyright'
                                               and r.item_kind = p_item_kind and r.item_id = p_item_id) then
    raise exception 'That report is not a copyright report on this item.' using errcode = '22023';
  end if;
  if p_owner_id is not null and not exists (select 1 from auth.users u where u.id = p_owner_id) then
    raise exception 'There is no account with that id.' using errcode = '22023';
  end if;
  if exists (select 1 from public.community_hidden h where h.item_kind = p_item_kind and h.item_id = p_item_id and h.why = 'taken_down') then
    raise exception 'This item is already taken down.' using errcode = '55000';
  end if;
  if exists (select 1 from public.community_copyright_cases c where c.item_kind = p_item_kind and c.item_id = p_item_id and c.outcome = 'held') then
    raise exception 'This item already has an open copyright case.' using errcode = 'PT409';
  end if;
  if p_report_id is not null and exists (select 1 from public.community_copyright_cases c where c.report_id = p_report_id) then
    raise exception 'That report already has a copyright case.' using errcode = 'PT409';
  end if;
  insert into public.community_copyright_cases (item_kind, item_id, report_id, owner_id, notice_on, notice_complete)
    values (p_item_kind, p_item_id, p_report_id, p_owner_id, p_notice_on, p_notice_complete) returning id into cid;
  insert into public.community_hidden (item_kind, item_id, why) values (p_item_kind, p_item_id, 'report') on conflict (item_kind, item_id) do nothing;
  insert into public.community_copyright_audit (case_id, actor_id, action, on_day, why) values (cid, me, 'hold', p_notice_on, w);
  return jsonb_build_object('case', cid, 'outcome', 'held', 'hidden', true);
end $$;

create function public.admin_community_copyright_record(p_case_id bigint, p_what text, p_on date default null, p_why text default null) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid; c public.community_copyright_cases; d date; w text;
begin
  me := ryagram_private.require_admin();
  if p_what is null or p_what not in ('uploader_told', 'counter_notice', 'court_action') then
    raise exception 'Record uploader_told, counter_notice or court_action.' using errcode = '22023';
  end if;
  w := ryagram_private.community_case_why(p_why);
  c := ryagram_private.community_held_case(p_case_id);
  d := coalesce(p_on, ryagram_private.community_today());
  if d > ryagram_private.community_today() or d < c.notice_on then
    raise exception 'That day is not possible for this case: not in the future, and not before the notice came (%).', c.notice_on using errcode = '22023';
  end if;
  if (p_what = 'uploader_told' and c.uploader_told_on is not null) or (p_what = 'counter_notice' and c.counter_notice_on is not null)
     or (p_what = 'court_action' and c.court_action) then
    raise exception 'That is already recorded on this case.' using errcode = 'PT409';
  end if;
  update public.community_copyright_cases x set
    uploader_told_on = case when p_what = 'uploader_told' then d else x.uploader_told_on end,
    counter_notice_on = case when p_what = 'counter_notice' then d else x.counter_notice_on end,
    court_action = x.court_action or p_what = 'court_action'
   where x.id = c.id;
  insert into public.community_copyright_audit (case_id, actor_id, action, on_day, why) values (c.id, me, p_what, d, w);
  return jsonb_build_object('case', c.id, 'recorded', p_what, 'on', d);
end $$;

create function public.admin_community_copyright_restore(p_case_id bigint, p_why text default null) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid; c public.community_copyright_cases; r ryagram_private.community_takedown_rules; w text; from_day date; n int;
begin
  me := ryagram_private.require_admin();
  w := ryagram_private.community_case_why(p_why);
  c := ryagram_private.community_held_case(p_case_id);
  select * into r from ryagram_private.community_takedown_rules where id;
  if c.counter_notice_on is null then
    raise exception 'No counter-notice is recorded for this case: the item stays hidden.' using errcode = '55000';
  end if;
  if c.court_action then
    raise exception 'A court action was reported: the item stays hidden.' using errcode = '55000';
  end if;
  from_day := ryagram_private.community_business_day(c.counter_notice_on, r.restore_from_day);
  if ryagram_private.community_today() < from_day then
    raise exception 'The counter-notice came on %: the item can return from % (business day %).', c.counter_notice_on, from_day, r.restore_from_day
      using errcode = '55000';
  end if;
  perform set_config('ryagram.community_copyright_case', 'on', true);
  update public.community_copyright_cases x set outcome = 'restored', decided_at = now() where x.id = c.id;
  delete from public.community_hidden h where h.item_kind = c.item_kind and h.item_id = c.item_id;
  update public.community_reports x set status = 'kept', decided_at = now() where x.item_kind = c.item_kind and x.item_id = c.item_id and x.status = 'open';
  get diagnostics n = row_count;
  perform set_config('ryagram.community_copyright_case', '', true);
  insert into public.community_copyright_audit (case_id, actor_id, action, on_day, why) values (c.id, me, 'restore', ryagram_private.community_today(), w);
  return jsonb_build_object('case', c.id, 'outcome', 'restored', 'hidden', false, 'reports_closed', n);
end $$;

create function public.admin_community_copyright_take_down(p_case_id bigint, p_why text default null) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid; c public.community_copyright_cases; w text; n int;
begin
  me := ryagram_private.require_admin();
  w := ryagram_private.community_case_why(p_why);
  c := ryagram_private.community_held_case(p_case_id);
  if c.counter_notice_on is not null and not c.court_action then
    raise exception 'A counter-notice is recorded and no court action: the item returns from business day 10 (the restore), it is not taken down.'
      using errcode = '55000';
  end if;
  perform set_config('ryagram.community_copyright_case', 'on', true);
  update public.community_copyright_cases x set outcome = 'taken_down', decided_at = now() where x.id = c.id;
  insert into public.community_hidden (item_kind, item_id, why) values (c.item_kind, c.item_id, 'taken_down')
    on conflict (item_kind, item_id) do update set why = 'taken_down', since = now();
  update public.community_reports x set status = 'taken_down', decided_at = now() where x.item_kind = c.item_kind and x.item_id = c.item_id and x.status = 'open';
  get diagnostics n = row_count;
  perform set_config('ryagram.community_copyright_case', '', true);
  insert into public.community_copyright_audit (case_id, actor_id, action, on_day, why) values (c.id, me, 'take_down', ryagram_private.community_today(), w);
  return jsonb_build_object('case', c.id, 'outcome', 'taken_down', 'hidden', true, 'reports_closed', n, 'counted_for', c.owner_id);
end $$;

create function public.admin_community_copyright_due() returns jsonb
language plpgsql security definer set search_path = '' as $$
declare r ryagram_private.community_takedown_rules; today date;
begin
  perform ryagram_private.require_admin();
  select * into r from ryagram_private.community_takedown_rules where id;
  today := ryagram_private.community_today();
  return coalesce((select jsonb_agg(jsonb_build_object(
             'case', c.id, 'item_kind', c.item_kind, 'item_id', c.item_id, 'report_id', c.report_id, 'owner_id', c.owner_id, 'notice_on', c.notice_on,
             'notice_complete', c.notice_complete, 'uploader_told_on', c.uploader_told_on, 'counter_notice_on', c.counter_notice_on,
             'restore_from', f.from_day, 'restore_by', f.by_day,
             'state', case when c.court_action then 'court_action'
                           when c.counter_notice_on is null then 'no_counter_notice'
                           when today < f.from_day then 'waiting'
                           when today <= f.by_day then 'restore_now'
                           else 'late' end)
           order by f.by_day nulls last, c.id)
         from public.community_copyright_cases c
         cross join lateral (select ryagram_private.community_business_day(c.counter_notice_on, r.restore_from_day) as from_day,
                                    ryagram_private.community_business_day(c.counter_notice_on, r.restore_by_day) as by_day) f
        where c.outcome = 'held'), '[]'::jsonb);
end $$;

create function public.admin_community_copyright_owners() returns jsonb
language plpgsql security definer set search_path = '' as $$
declare r ryagram_private.community_takedown_rules;
begin
  perform ryagram_private.require_admin();
  select * into r from ryagram_private.community_takedown_rules where id;
  -- every final copyright take-down counts; how many came from a notice Ryan marked complete is shown beside it (OPEN QUESTION for counsel: does a take-down
  -- on an incomplete notice count toward the repeat-infringer rule?)
  return coalesce((select jsonb_agg(jsonb_build_object('owner_id', o.owner_id, 'taken_down', o.n, 'from_complete_notices', o.complete,
                                                       'threshold', r.owner_threshold, 'at_threshold', o.owner_id is not null and o.n >= r.owner_threshold)
                                    order by o.n desc, o.owner_id nulls last)
                     from (select c.owner_id, count(*)::int as n, (count(*) filter (where c.notice_complete))::int as complete
                             from public.community_copyright_cases c where c.outcome = 'taken_down' group by c.owner_id) o),
                  '[]'::jsonb);
end $$;

-- ---------------------------------------------------------------------------------------------------- grants: Ryan's calls only, never a visitor, the service role or a connected AI
revoke execute on function public.admin_community_copyright_hold(text, text, date, boolean, bigint, uuid, text),
  public.admin_community_copyright_record(bigint, text, date, text), public.admin_community_copyright_restore(bigint, text),
  public.admin_community_copyright_take_down(bigint, text), public.admin_community_copyright_due(), public.admin_community_copyright_owners()
  from public, anon, authenticated, service_role;
grant execute on function public.admin_community_copyright_hold(text, text, date, boolean, bigint, uuid, text),
  public.admin_community_copyright_record(bigint, text, date, text), public.admin_community_copyright_restore(bigint, text),
  public.admin_community_copyright_take_down(bigint, text), public.admin_community_copyright_due(), public.admin_community_copyright_owners()
  to authenticated;
do $$
begin
  if exists (select 1 from pg_roles where rolname = 'connect_runner') then
    revoke execute on function public.admin_community_copyright_hold(text, text, date, boolean, bigint, uuid, text),
      public.admin_community_copyright_record(bigint, text, date, text), public.admin_community_copyright_restore(bigint, text),
      public.admin_community_copyright_take_down(bigint, text), public.admin_community_copyright_due(), public.admin_community_copyright_owners()
      from connect_runner;
  end if;
end $$;

select ryagram_private.gate_apply();                       -- every migration after the gate ends with this line (a test fails otherwise)

commit;
