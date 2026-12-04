-- THE EXACT UNDO of migrations/20261129000200_calibrate_consensus_gold.sql (BUILDER 2026-11-29). NOT a migration. After it, the state is 20261127001100's own.
-- REFUSES while any round is PENDING (closed, waiting for consensus): those are people waiting to hear. Settle them first (ryagram_private.calibrate_consensus_tick(), or set
-- consensus_days so they settle) and run this again. The three changed functions come back with 001100's exact text; the stakes, the new item and rules columns go.
begin;

do $do$
begin
  if exists (select 1 from public.calibrate_rounds where result = 'pending') then
    raise exception 'Some calibrate rounds are still waiting for consensus: settle them first; nothing was changed.';
  end if;
end $do$;

drop function if exists ryagram_private.calibrate_consensus_tick();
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
  perform ryagram_private.calibrate_release_owner(me);
  perform pg_advisory_xact_lock(hashtextextended('calibrate:' || me::text, 0));          -- two calls at once never both open a round
  for o in select id from public.calibrate_rounds where owner_id = me and finished_at is null and expires_at <= now() loop
    perform ryagram_private.calibrate_round_close(o.id, true);                           -- ran out of time: earns nothing, its reservation goes back
  end loop;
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
                      where i.is_gold and i.status = 'cleared' and i.source_kind in ('public_domain', 'licensed')
                        and (select bool_and(k.positional_labels[c.n::int] is not null or k.labels ? c.ch) from unnest(i.choices) with ordinality c(ch, n))
                        and not exists (select 1 from ryagram_private.calibrate_round_items x where x.owner_id = me and x.item_id = i.id)
                      order by random() limit r.gold_per_round);
  plain_ids := array(select i.id from ryagram_private.calibrate_items i join ryagram_private.calibrate_task_kinds k on k.kind = i.task_kind
                      where not i.is_gold and i.status = 'cleared' and (i.source_kind <> 'own_app' or i.owner_id = me)
                        and (select bool_and(k.positional_labels[c.n::int] is not null or k.labels ? c.ch) from unnest(i.choices) with ordinality c(ch, n))
                        and not exists (select 1 from ryagram_private.calibrate_round_items x where x.owner_id = me and x.item_id = i.id)
                      order by random() limit r.round_size - r.gold_per_round);
  if cardinality(gold_ids) < r.gold_per_round or cardinality(plain_ids) < r.round_size - r.gold_per_round then
    return jsonb_build_object('state', 'none', 'round', null, 'gate', null, 'cap', no_cap);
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
  perform ryagram_private.calibrate_release_owner(me);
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

drop function if exists ryagram_private.calibrate_settle(uuid);
drop function if exists ryagram_private.calibrate_consensus_check(uuid);
drop function if exists ryagram_private.calibrate_person_key(text);
drop table if exists ryagram_private.calibrate_stakes;
alter table public.calibrate_rounds drop constraint calibrate_rounds_result_check;
alter table public.calibrate_rounds add constraint calibrate_rounds_result_check check (result in ('held', 'gold_too_low', 'too_fast', 'nothing_paid', 'expired'));
alter table ryagram_private.calibrate_items
  drop constraint calibrate_items_consensus_check, drop constraint calibrate_items_gold_retired_check,
  drop column first_staked_at, drop column consensus_state, drop column consensus_answer, drop column consensus_at,
  drop column gold_service_from, drop column gold_retired_at, drop column gold_retired_why;
alter table ryagram_private.calibrate_rules
  drop column consensus_required, drop column consensus_accounts, drop column consensus_days, drop column consensus_margin, drop column gold_per_person_30d, drop column min_gold_bank,
  drop column gold_service_days, drop column gold_retire_pct, drop column gold_retire_min_answers, drop column review_new_accounts;
revoke execute on function ryagram_private.calibrate_round_close(uuid, boolean) from public, anon, authenticated, service_role;
revoke execute on function public.my_calibration_round_get(), public.my_calibration_earned_get() from public, anon, service_role;
grant execute on function public.my_calibration_round_get(), public.my_calibration_earned_get() to authenticated;
do $$
begin
  if exists (select 1 from pg_roles where rolname = 'connect_runner') then
    revoke execute on function public.my_calibration_round_get(), public.my_calibration_earned_get() from connect_runner;
  end if;
end $$;

select ryagram_private.gate_apply();
commit;
