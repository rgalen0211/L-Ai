-- CALIBRATE: CONSENSUS OF 3 ACCOUNTS (T10) AND THE KNOWN-ANSWER BANK WITH ROTATION (T9) (BUILDER 2026-11-29, NOT APPLIED). On top of 20261127001100_calibrate_earn.sql.
-- Designed in proposals/BUILDER-CALIBRATE-EARN-RULES-1127.md revision 3 ("designed, to build before the switch opens to anyone", RENDERER 13:14 hold). Every number is FOR RYAN'S YES.
-- CONSENSUS (consensus_required, default ON): a plain answer earns nothing on its own. A round that passes the known-answer and pace bars STAKES each plain answer and closes as 'pending'.
--   An item is decided only when its window, consensus_days (14) from its first stake, has CLOSED (RENDERER 15:40 b: the majority, not the first three): the winning answer needs
--   at least consensus_accounts (3) eligible people AND at least consensus_margin (2) times the next answer's people. Eligible: the account was at least min_account_days old when it
--   answered, is not paused, and the PEOPLE differ by a normalised address (RENDERER 15:40 a: lower case, the +tag dropped, Gmail dots dropped, googlemail = gmail; compared as a hash,
--   never stored). Agreed stakes count as right. A stake that disagrees is NOT a known-answer miss (plain items have no real gold behind them), so a clique cannot mark honest people.
--   An item with no clear majority when its window closes is RETIRED and pays nobody.
--   A round SETTLES when every stake is decided (or 14 days pass): pay = round pay x (known-answer items right + agreed items) / items, never above the reservation; ONE award per round
--   (held hold_hours as before); the unused reservation goes back to the week's budget then. This is simpler than revision 3's "gold share at close, the rest later": one award, later.
-- KNOWN-ANSWER BANK (T9): an item in service at most gold_service_days (30); retired when gold_retire_pct (98) percent of at least gold_retire_min_answers (50) answers are right (too
--   easy, or its answer is out); pulled for REVIEW when review_new_accounts (10) accounts younger than 14 days answer it right in one day. A person sees at most gold_per_person_30d (20)
--   known-answer items in 30 days, from their own random draw; no round opens while fewer than min_gold_bank (100) are in service; then round_get says, in words,
--   "No new tasks for you right now; check back in a few days." (RENDERER's LOW: never a bare 'none').
-- Consequence, said plainly: a round with plain answers settles about 14 days after it closes (the hold then follows), never sooner.
-- READS STAY READS (RENDERER's design LOW): my_calibration_round_get and my_calibration_earned_get release nothing and close nothing; Ryan's tick (calibrate_consensus_tick,
--   once a minute) closes timed-out rounds, settles, rotates the bank and releases what is due. A timed-out round is simply not served meanwhile.
-- NOT BUILT, said plainly: a shared FIRST PAYMENT between accounts (no payment fingerprint is stored to compare); disposable-domain checks (T2); per-answer too_fast refusals.
-- Ryan's tick: ryagram_private.calibrate_consensus_tick() (retires items past 14 days, settles rounds, rotates the bank, then runs calibrate_release_due). No grant to any API role.
-- Apply AFTER 20261127001100_calibrate_earn.sql. Undo: rollbacks/20261129000200_calibrate_consensus_gold_rollback.sql (refuses while any round is pending). Credits: none moved here.
begin;

-- ---------------------------------------------------------------------------------------------------- the numbers (proposals for Ryan's yes)
alter table ryagram_private.calibrate_rules
  add column consensus_required boolean not null default true,
  add column consensus_accounts int not null default 3 check (consensus_accounts between 2 and 20),
  add column consensus_days int not null default 14 check (consensus_days between 1 and 90),
  add column consensus_margin int not null default 2 check (consensus_margin between 1 and 10),
  add column gold_per_person_30d int not null default 20 check (gold_per_person_30d between 1 and 500),
  add column min_gold_bank int not null default 100 check (min_gold_bank between 0 and 100000),
  add column gold_service_days int not null default 30 check (gold_service_days between 1 and 365),
  add column gold_retire_pct int not null default 98 check (gold_retire_pct between 50 and 100),
  add column gold_retire_min_answers int not null default 50 check (gold_retire_min_answers between 1 and 100000),
  add column review_new_accounts int not null default 10 check (review_new_accounts between 1 and 10000);

-- ---------------------------------------------------------------------------------------------------- the items: consensus and rotation
alter table ryagram_private.calibrate_items
  add column first_staked_at timestamptz,
  add column consensus_state text not null default 'open' check (consensus_state in ('open', 'agreed', 'retired')),
  add column consensus_answer text,
  add column consensus_at timestamptz,
  add column gold_service_from timestamptz not null default now(),
  add column gold_retired_at timestamptz,
  add column gold_retired_why text check (gold_retired_why in ('age', 'too_easy', 'review')),
  add constraint calibrate_items_consensus_check check ((consensus_state = 'agreed') = (consensus_answer is not null) and (consensus_state = 'open') = (consensus_at is null)),
  add constraint calibrate_items_gold_retired_check check ((gold_retired_at is null) = (gold_retired_why is null) and (gold_retired_at is null or is_gold));

alter table public.calibrate_rounds drop constraint calibrate_rounds_result_check;
alter table public.calibrate_rounds add constraint calibrate_rounds_result_check check (result in ('held', 'gold_too_low', 'too_fast', 'nothing_paid', 'expired', 'pending'));

-- One stake per plain answer that waits for consensus.
create table ryagram_private.calibrate_stakes (
  round_id uuid not null references public.calibrate_rounds (id) on delete cascade,
  owner_id uuid not null,
  item_id uuid not null references ryagram_private.calibrate_items (id),
  answer text not null,
  state text not null default 'pending' check (state in ('pending', 'agreed', 'disagreed', 'retired')),
  created_at timestamptz not null default now(),
  primary key (round_id, item_id)
);
create index calibrate_stakes_item_idx on ryagram_private.calibrate_stakes (item_id, state);
revoke all on ryagram_private.calibrate_stakes from public, anon, authenticated, service_role;

-- ---------------------------------------------------------------------------------------------------- consensus
-- One person, one key (RENDERER 15:40 a): lower case, the +tag dropped, and for Gmail the dots dropped and googlemail.com made gmail.com. Only its hash is ever compared.
create function ryagram_private.calibrate_person_key(p_email text) returns text
language plpgsql immutable set search_path = '' as $$
declare e text := lower(btrim(coalesce(p_email, ''))); loc text; dom text;
begin
  if position('@' in e) = 0 then
    return md5(e);
  end if;
  loc := split_part(e, '@', 1); dom := split_part(e, '@', 2);
  loc := split_part(loc, '+', 1);
  if dom in ('gmail.com', 'googlemail.com') then
    dom := 'gmail.com'; loc := replace(loc, '.', '');
  end if;
  return md5(loc || '@' || dom);
end $$;

-- Decides ONE item if consensus_accounts eligible accounts agree on an answer inside consensus_days of its first stake. Returns the agreed answer or null.
create function ryagram_private.calibrate_consensus_check(p_item uuid) returns text
language plpgsql security definer set search_path = '' as $$
declare r ryagram_private.calibrate_rules; it ryagram_private.calibrate_items; win text;
begin
  select * into r from ryagram_private.calibrate_rules where id;
  select * into it from ryagram_private.calibrate_items where id = p_item for update;
  if it.id is null or it.is_gold then
    return null;
  end if;
  if it.consensus_state = 'agreed' then                                                       -- a stake made after the item was agreed is judged at once
    update ryagram_private.calibrate_stakes set state = case when answer = it.consensus_answer then 'agreed' else 'disagreed' end where item_id = p_item and state = 'pending';
    return it.consensus_answer;
  end if;
  if it.consensus_state = 'retired' then                                                      -- and one on a retired item pays nobody
    update ryagram_private.calibrate_stakes set state = 'retired' where item_id = p_item and state = 'pending';
    return null;
  end if;
  if now() < it.first_staked_at + make_interval(days => r.consensus_days) then
    return null;                                                                              -- RENDERER 15:40 b: decided only when the window has closed
  end if;
  select g.answer into win from (
    select h.answer, h.people, h.addresses, coalesce(lead(h.people) over (order by h.people desc, h.answer), 0) as next_people from (
    select st.answer, count(distinct st.owner_id) as people, count(distinct ryagram_private.calibrate_person_key(coalesce(u.email, st.owner_id::text))) as addresses
      from ryagram_private.calibrate_stakes st join auth.users u on u.id = st.owner_id
     where st.item_id = p_item and st.state = 'pending'
       and st.created_at <= it.first_staked_at + make_interval(days => r.consensus_days)
       and u.created_at <= st.created_at - make_interval(days => r.min_account_days)        -- old enough WHEN it answered
       and not ryagram_private.calibrate_paused(st.owner_id)
     group by st.answer) h) g
   where g.people >= r.consensus_accounts and g.addresses >= r.consensus_accounts and g.people >= r.consensus_margin * g.next_people
   order by g.people desc, g.answer limit 1;
  if win is null then
    return null;
  end if;
  update ryagram_private.calibrate_items set consensus_state = 'agreed', consensus_answer = win, consensus_at = now() where id = p_item;
  update ryagram_private.calibrate_stakes set state = case when answer = win then 'agreed' else 'disagreed' end where item_id = p_item and state = 'pending';
  perform ryagram_private.calibrate_settle(x.round_id) from (select distinct st.round_id from ryagram_private.calibrate_stakes st where st.item_id = p_item) x;   -- every round it decides
  return win;
end $$;

-- Settles ONE pending round once none of its stakes is pending, or consensus_days after it closed (what is still pending then is retired for it). One award, held as before.
create function ryagram_private.calibrate_settle(p_round uuid) returns boolean
language plpgsql security definer set search_path = '' as $$
declare r ryagram_private.calibrate_rules; o public.calibrate_rounds; g_ok int; agreed int; pay int := 0;
begin
  select * into r from ryagram_private.calibrate_rules where id;
  select * into o from public.calibrate_rounds where id = p_round for update;
  if o.id is null or o.result is distinct from 'pending' then
    return false;
  end if;
  if exists (select 1 from ryagram_private.calibrate_stakes st where st.round_id = p_round and st.state = 'pending') then
    if o.finished_at > now() - make_interval(days => r.consensus_days) then
      return false;                                                                             -- still waiting for agreement
    end if;
    update ryagram_private.calibrate_stakes set state = 'retired' where round_id = p_round and state = 'pending';
  end if;
  perform ryagram_private.lock_owner(o.owner_id);
  select count(*) into g_ok from public.calibrate_answers a join ryagram_private.calibrate_items i on i.id = a.item_id
   where a.round_id = p_round and i.is_gold and a.answer = i.gold_answer;
  select count(*) into agreed from ryagram_private.calibrate_stakes st where st.round_id = p_round and st.state = 'agreed';
  pay := least((r.round_tenths * (g_ok + agreed)) / o.items_total, o.reserved_tenths);
  if pay > 0 then
    insert into public.calibrate_awards (owner_id, round_id, kind, tenths, release_at)
      values (o.owner_id, p_round, 'award', pay, now() + make_interval(hours => r.hold_hours));
  end if;
  update ryagram_private.calibrate_budget set used_tenths = greatest(used_tenths - (o.reserved_tenths - pay), 0) where week_start = o.budget_week;
  update public.calibrate_rounds set tenths = pay, result = case when pay > 0 then 'held' else 'nothing_paid' end where id = p_round;
  return true;
end $$;

-- ---------------------------------------------------------------------------------------------------- Ryan's tick
-- Retires items nobody agreed on in time, settles every round that can settle, rotates the known-answer bank, then releases what is due. Returns the counts.
create function ryagram_private.calibrate_consensus_tick() returns jsonb
language plpgsql security definer set search_path = '' as $$
declare r ryagram_private.calibrate_rules; n_ret int; n_set int := 0; n_age int; n_easy int; n_rev int; o uuid; given int; n_exp int := 0;
begin
  select * into r from ryagram_private.calibrate_rules where id;
  for o in select id from public.calibrate_rounds where finished_at is null and expires_at <= now() order by started_at loop   -- reads stay reads: timed-out rounds close here
    perform ryagram_private.calibrate_round_close(o, true);
    n_exp := n_exp + 1;
  end loop;
  perform ryagram_private.calibrate_consensus_check(i.id) from ryagram_private.calibrate_items i     -- the windows that closed: decide by majority first
   where not i.is_gold and i.consensus_state = 'open' and i.first_staked_at <= now() - make_interval(days => r.consensus_days);
  with x as (update ryagram_private.calibrate_items set consensus_state = 'retired', consensus_at = now()
              where not is_gold and consensus_state = 'open' and first_staked_at <= now() - make_interval(days => r.consensus_days) returning id)
  select count(*) into n_ret from x;
  update ryagram_private.calibrate_stakes st set state = 'retired'
   where st.state = 'pending' and exists (select 1 from ryagram_private.calibrate_items i where i.id = st.item_id and i.consensus_state = 'retired');
  for o in select id from public.calibrate_rounds where result = 'pending' order by finished_at loop
    if ryagram_private.calibrate_settle(o) then n_set := n_set + 1; end if;
  end loop;
  with x as (update ryagram_private.calibrate_items set gold_retired_at = now(), gold_retired_why = 'age'
              where is_gold and gold_retired_at is null and gold_service_from < now() - make_interval(days => r.gold_service_days) returning id)
  select count(*) into n_age from x;
  with s as (select a.item_id, count(*) as n, count(*) filter (where a.answer = i.gold_answer) as ok
               from public.calibrate_answers a join ryagram_private.calibrate_items i on i.id = a.item_id
              where i.is_gold and i.gold_retired_at is null group by a.item_id),
       x as (update ryagram_private.calibrate_items i set gold_retired_at = now(), gold_retired_why = 'too_easy'
               from s where s.item_id = i.id and s.n >= r.gold_retire_min_answers and s.ok * 100 >= r.gold_retire_pct * s.n returning i.id)
  select count(*) into n_easy from x;
  with s as (select a.item_id, count(distinct a.owner_id) as n
               from public.calibrate_answers a join ryagram_private.calibrate_items i on i.id = a.item_id join auth.users u on u.id = a.owner_id
              where i.is_gold and i.gold_retired_at is null and a.answer = i.gold_answer and a.answered_at > now() - interval '24 hours'
                and u.created_at > a.answered_at - interval '14 days' group by a.item_id),
       x as (update ryagram_private.calibrate_items i set gold_retired_at = now(), gold_retired_why = 'review'
               from s where s.item_id = i.id and s.n >= r.review_new_accounts returning i.id)
  select count(*) into n_rev from x;
  given := ryagram_private.calibrate_release_due();
  return jsonb_build_object('rounds_expired', n_exp, 'items_retired', n_ret, 'rounds_settled', n_set, 'gold_retired_age', n_age, 'gold_retired_too_easy', n_easy, 'gold_pulled_for_review', n_rev,
                            'credits_released', given);
end $$;

-- ---------------------------------------------------------------------------------------------------- the three functions this file changes (their 001100 text, patched; the undo puts them back exactly)
create or replace function ryagram_private.calibrate_round_close(p_round uuid, p_expired boolean) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare r ryagram_private.calibrate_rules; o public.calibrate_rounds; g_round int; fast int; paid_ok int; pay int := 0; res text;
begin
  select * into r from ryagram_private.calibrate_rules where id;
  select * into o from public.calibrate_rounds where id = p_round for update;
  if o.id is null then
    raise exception 'task_unknown: no such round.' using errcode = 'PT404';
  end if;
  if o.finished_at is not null then
    return jsonb_build_object('done', true);                               -- a repeat: the same answer, nothing new
  end if;
  perform ryagram_private.lock_owner(o.owner_id);
  if p_expired then
    res := 'expired';
  else
    with t as (
      select a.answer, i.is_gold, i.gold_answer, i.source_kind, k.min_seconds,
             extract(epoch from a.answered_at - coalesce(lag(a.answered_at) over (order by a.answered_at, a.id), o.started_at)) as gap
        from public.calibrate_answers a join ryagram_private.calibrate_items i on i.id = a.item_id
        join ryagram_private.calibrate_task_kinds k on k.kind = i.task_kind
       where a.round_id = p_round)
    select count(*) filter (where is_gold and answer = gold_answer),
           count(*) filter (where answer <> 'skip' and gap < min_seconds),
           count(*) filter (where source_kind <> 'own_app' and answer <> 'skip' and gap >= min_seconds and (not is_gold or answer = gold_answer))
      into g_round, fast, paid_ok from t;
    if g_round < r.gold_round_min or not ryagram_private.calibrate_gold_ok(o.owner_id, p_round) then
      res := 'gold_too_low';                                                -- a strike (calibrate_paused counts these)
    elsif fast > r.max_fast then
      res := 'too_fast';
    elsif r.consensus_required then
      -- 20261129000200 (T10): a plain answer earns nothing on its own. It is STAKED and waits for 3 accounts to agree; the round settles when every stake is decided
      insert into ryagram_private.calibrate_stakes (round_id, owner_id, item_id, answer)
        select p_round, o.owner_id, t2.item_id, t2.answer from (
          select a.item_id, a.answer, i.is_gold, i.source_kind, k.min_seconds,
                 extract(epoch from a.answered_at - coalesce(lag(a.answered_at) over (order by a.answered_at, a.id), o.started_at)) as gap
            from public.calibrate_answers a join ryagram_private.calibrate_items i on i.id = a.item_id
            join ryagram_private.calibrate_task_kinds k on k.kind = i.task_kind
           where a.round_id = p_round) t2
         where not t2.is_gold and t2.source_kind <> 'own_app' and t2.answer <> 'skip' and t2.gap >= t2.min_seconds;
      update ryagram_private.calibrate_items i set first_staked_at = coalesce(i.first_staked_at, now())
        where i.id in (select st.item_id from ryagram_private.calibrate_stakes st where st.round_id = p_round);
      update public.calibrate_rounds set finished_at = now(), tenths = 0, result = 'pending' where id = p_round;
      perform ryagram_private.calibrate_consensus_check(st.item_id) from ryagram_private.calibrate_stakes st where st.round_id = p_round;
      perform ryagram_private.calibrate_settle(p_round);
      return jsonb_build_object('done', true);
    else
      pay := least((r.round_tenths * paid_ok) / o.items_total, o.reserved_tenths);
      res := case when pay > 0 then 'held' else 'nothing_paid' end;
    end if;
  end if;
  if pay > 0 then
    insert into public.calibrate_awards (owner_id, round_id, kind, tenths, release_at)
      values (o.owner_id, p_round, 'award', pay, now() + make_interval(hours => r.hold_hours));
  end if;
  update ryagram_private.calibrate_budget set used_tenths = greatest(used_tenths - (o.reserved_tenths - pay), 0) where week_start = o.budget_week;   -- the unused reservation goes back
  update public.calibrate_rounds set finished_at = now(), tenths = pay, result = res where id = p_round;
  return jsonb_build_object('done', true);
end $$;

create or replace function public.my_calibration_round_get() returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid; r ryagram_private.calibrate_rules; o record; rid uuid; cap text; wk date := (date_trunc('week', now() at time zone 'utc'))::date; used int;
        gold_ids uuid[]; plain_ids uuid[]; no_cap constant jsonb := '{"reached": false, "period": null}';
begin
  perform ryagram_private.require_active();
  me := ryagram_private.calibrate_person();
  select * into r from ryagram_private.calibrate_rules where id;
  if not ryagram_private.calibrate_consented(me) then
    return jsonb_build_object('state', 'not_consented', 'round', null, 'gate', null, 'cap', no_cap);
  end if;
  if ryagram_private.calibrate_gate(me) is not null then
    return jsonb_build_object('state', 'gate', 'round', null, 'gate', ryagram_private.calibrate_gate(me), 'cap', no_cap);
  end if;
  -- 20261129000200: reads stay reads: no release here (Ryan's tick does it)
  perform pg_advisory_xact_lock(hashtextextended('calibrate:' || me::text, 0));          -- two calls at once never both open a round
  -- 20261129000200: a timed-out round is closed by Ryan's tick (calibrate_consensus_tick), never by this read; it is simply not served
  select id into rid from public.calibrate_rounds where owner_id = me and finished_at is null and expires_at > now();
  if rid is not null then
    return jsonb_build_object('state', 'ready', 'round', ryagram_private.calibrate_round_json(rid), 'gate', null, 'cap', no_cap);
  end if;
  if ryagram_private.calibrate_paused(me) then
    return jsonb_build_object('state', 'paused', 'round', null, 'gate', null, 'cap', no_cap);
  end if;
  cap := ryagram_private.calibrate_cap(me);
  if cap is not null then
    return jsonb_build_object('state', 'cap_reached', 'round', null, 'gate', null,
                              'cap', jsonb_build_object('reached', true, 'period', case when cap in ('day', 'week') then cap end));
  end if;
  insert into ryagram_private.calibrate_budget (week_start) values (wk) on conflict (week_start) do nothing;
  select used_tenths into used from ryagram_private.calibrate_budget where week_start = wk for update;   -- the budget lock
  if used + r.round_tenths > r.weekly_budget_credits * 10 then
    return jsonb_build_object('state', 'budget_used', 'round', null, 'gate', null, 'cap', no_cap);       -- no round, so no award can be made
  end if;
  -- the SERVER picks: cleared items only; gold from the site's own pack (never own footage); every choice must have a label (no item words leak through a label)
  gold_ids := array(select i.id from ryagram_private.calibrate_items i join ryagram_private.calibrate_task_kinds k on k.kind = i.task_kind
                      where i.is_gold and i.status = 'cleared' and i.source_kind in ('public_domain', 'licensed') and i.gold_retired_at is null
                        and (select bool_and(k.positional_labels[c.n::int] is not null or k.labels ? c.ch) from unnest(i.choices) with ordinality c(ch, n))
                        and not exists (select 1 from ryagram_private.calibrate_round_items x where x.owner_id = me and x.item_id = i.id)
                      order by random() limit r.gold_per_round);
  plain_ids := array(select i.id from ryagram_private.calibrate_items i join ryagram_private.calibrate_task_kinds k on k.kind = i.task_kind
                      where not i.is_gold and i.status = 'cleared' and (i.source_kind <> 'own_app' or i.owner_id = me)
                        and (select bool_and(k.positional_labels[c.n::int] is not null or k.labels ? c.ch) from unnest(i.choices) with ordinality c(ch, n))
                        and not exists (select 1 from ryagram_private.calibrate_round_items x where x.owner_id = me and x.item_id = i.id)
                      order by random() limit r.round_size - r.gold_per_round);
  if cardinality(gold_ids) < r.gold_per_round or cardinality(plain_ids) < r.round_size - r.gold_per_round
     or (select count(*) from ryagram_private.calibrate_items i where i.is_gold and i.status = 'cleared' and i.gold_retired_at is null) < r.min_gold_bank
     or (select count(*) from ryagram_private.calibrate_round_items x join ryagram_private.calibrate_items i on i.id = x.item_id
          join public.calibrate_rounds ro on ro.id = x.round_id
          where x.owner_id = me and i.is_gold and ro.started_at > now() - interval '30 days') + r.gold_per_round > r.gold_per_person_30d then
    -- 20261129000200 (T9, RENDERER's LOW): plain words, never a bare 'none'
    return jsonb_build_object('state', 'none', 'round', null, 'gate', null, 'cap', no_cap, 'message', 'No new tasks for you right now; check back in a few days.');
  end if;
  update ryagram_private.calibrate_budget set used_tenths = used + r.round_tenths where week_start = wk;   -- reserved now; the unused part goes back at close
  insert into public.calibrate_rounds (owner_id, expires_at, items_total, budget_week, reserved_tenths)
    values (me, now() + make_interval(mins => r.round_minutes), r.round_size, wk, r.round_tenths) returning id into rid;
  insert into ryagram_private.calibrate_round_items (round_id, item_id, owner_id, position, token_expires_at, choice_order, media_handle, option_handles)
    select rid, i.id, me, row_number() over (order by random()),
           least(now() + make_interval(mins => r.token_minutes), now() + make_interval(mins => r.round_minutes)),
           case when k.shuffle then array(select ch from unnest(i.choices) ch order by random()) else i.choices end,
           case when i.media_ref is null then null else replace(gen_random_uuid()::text, '-', '') || replace(gen_random_uuid()::text, '-', '') end,
           null
      from unnest(gold_ids || plain_ids) as u(id)
      join ryagram_private.calibrate_items i on i.id = u.id
      join ryagram_private.calibrate_task_kinds k on k.kind = i.task_kind;
  -- per-option handles follow this round's shuffled order (so handle 1 always plays the choice served as 'a')
  update ryagram_private.calibrate_round_items x
     set option_handles = array(select replace(gen_random_uuid()::text, '-', '') || replace(gen_random_uuid()::text, '-', '') from unnest(x.choice_order))
    from ryagram_private.calibrate_items i where i.id = x.item_id and x.round_id = rid and i.option_media is not null;
  insert into ryagram_private.calibrate_media_handles (handle, round_id, owner_id, media_ref, expires_at)
    select x.media_handle, rid, me, i.media_ref, now() + make_interval(mins => r.round_minutes)
      from ryagram_private.calibrate_round_items x join ryagram_private.calibrate_items i on i.id = x.item_id
     where x.round_id = rid and x.media_handle is not null
    union all
    select x.option_handles[c.n::int], rid, me, i.option_media[array_position(i.choices, c.ch)], now() + make_interval(mins => r.round_minutes)
      from ryagram_private.calibrate_round_items x join ryagram_private.calibrate_items i on i.id = x.item_id,
           unnest(x.choice_order) with ordinality c(ch, n)
     where x.round_id = rid and x.option_handles is not null;
  return jsonb_build_object('state', 'ready', 'round', ryagram_private.calibrate_round_json(rid), 'gate', null, 'cap', no_cap);
end $$;

create or replace function public.my_calibration_earned_get() returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid; r ryagram_private.calibrate_rules;
begin
  perform ryagram_private.require_active();
  me := ryagram_private.calibrate_person();
  select * into r from ryagram_private.calibrate_rules where id;
  -- 20261129000200: a read changes nothing; Ryan's tick releases what is due (calibrate_consensus_tick)
  return jsonb_build_object(
    'round', null, 'pending', null,
    'today', coalesce((select sum(m.credits) from public.calibrate_credit_moves m where m.owner_id = me and m.created_at > now() - interval '24 hours'), 0),
    'week', coalesce((select sum(m.credits) from public.calibrate_credit_moves m where m.owner_id = me and m.created_at > now() - interval '7 days'), 0),
    'total', greatest(coalesce((select sum(m.credits) from public.calibrate_credit_moves m where m.owner_id = me), 0), 0),
    'ledger', coalesce((select jsonb_agg(jsonb_build_object('id', l.id::text, 'at', l.at, 'task_type', null, 'credits', l.credits, 'undone', l.undone) order by l.at desc)
                          from (select o.id, o.finished_at as at,
                                       coalesce((select w.tenths from public.calibrate_awards w join public.calibrate_releases x on x.award_id = w.id
                                                  where w.round_id = o.id and w.kind = 'award'), 0) / 10.0 as credits,
                                       exists (select 1 from public.calibrate_awards v where v.round_id = o.id and v.kind = 'reversal') as undone
                                  from public.calibrate_rounds o
                                 where o.owner_id = me and o.finished_at is not null and o.result <> 'expired'
                                   and o.finished_at <= now() - make_interval(hours => r.hold_hours)
                                   and not exists (select 1 from public.calibrate_awards w where w.round_id = o.id and w.kind = 'award'      -- still held: not shown yet
                                                    and not exists (select 1 from public.calibrate_releases x where x.award_id = w.id)
                                                    and not exists (select 1 from public.calibrate_awards v where v.reverses = w.id))
                                 order by o.finished_at desc limit 20) l), '[]'::jsonb));
end $$;

-- ---------------------------------------------------------------------------------------------------- grants
revoke execute on function ryagram_private.calibrate_consensus_check(uuid), ryagram_private.calibrate_settle(uuid), ryagram_private.calibrate_consensus_tick(),
  ryagram_private.calibrate_person_key(text) from public, anon, authenticated, service_role;
revoke execute on function ryagram_private.calibrate_round_close(uuid, boolean) from public, anon, authenticated, service_role;
revoke execute on function public.my_calibration_round_get(), public.my_calibration_earned_get() from public, anon, service_role;
grant execute on function public.my_calibration_round_get(), public.my_calibration_earned_get() to authenticated;
do $$
begin
  if exists (select 1 from pg_roles where rolname = 'connect_runner') then
    revoke execute on function public.my_calibration_round_get(), public.my_calibration_earned_get() from connect_runner;
  end if;
end $$;

select ryagram_private.gate_apply();                       -- every migration after the gate ends with this line (a test fails otherwise)

commit;
