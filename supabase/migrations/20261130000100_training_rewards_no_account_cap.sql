-- NO PER-ACCOUNT CAP ON THE TRAINING REWARDS, ONE WEEKLY BUDGET (BUILDER 2026-11-30, NOT APPLIED). Ryan 11-30 07:52 (proposals/RYAN-APPROVALS.md, verbatim):
--   "CALIBRATE / CHECKED-MATCH rewards (helping train the software): NO per-account cap: 10 confirmed clips = 1 free render, unlimited, until Ryan decides there is enough data and
--   turns it off. Keep the anti-cheat guards (known-answer bank, 3-account consensus, rejected work earns nothing) and keep ONE global weekly budget for these rewards as a safety
--   valve that only Ryan can raise, plus an off switch."
-- WHAT CHANGES: every per-account limit on earning goes from both paths: calibrate rounds (ever, any 7 days, any 24 hours, rounds a day: calibrate_cap now answers null) and checked
--   matches (ever, week, day), and the ceiling's own per-account checks (free_render_room). ONE weekly budget is left for both paths together: free_render_ceiling.everyone_week_credits
--   (30 to start, FOR RYAN'S NUMBER, Q691), in ryagram_private, so only the dashboard can change it. The two paths' own weekly budget rows still count but are no longer compared.
-- KEPT: the off switches (ops_settings.calibrate_enabled, match_label_rules.enabled: both OFF), the known-answer bank and its per-person rule, the 3-account agreement, rejected and
--   wrong-known-answer work earns nothing, repeats must agree, one report per request, the 7-day account age, the seconds-per-answer floor, the hold, the request rate limit.
-- NOT READ ANY MORE: free_render_ceiling.lifetime_credits, week_credits, day_credits; calibrate_rules daily/weekly/lifetime caps, rounds_per_day, weekly_budget_credits;
--   match_label_rules per_day, per_week, lifetime_credits, weekly_budget_credits. They stay (the undo needs them); Q691 asks Ryan what, if anything, the per-account numbers bound.
-- Apply AFTER 20261129000300_free_render_ceiling.sql. Undo: rollbacks/20261130000100_training_rewards_no_account_cap_rollback.sql (exact). Check: live-steps/93. Before EITHER
--   switch is turned on: live-steps/94 (STOP while the known-answer bank is empty). No grant changes; no credits moved.
begin;

-- ---------------------------------------------------------------------------------------------------- the functions (their current text, patched; the undo puts them back exactly)
create or replace function ryagram_private.free_render_room(p_owner uuid, p_tenths int) returns text
language plpgsql security definer set search_path = '' as $$
declare c ryagram_private.free_render_ceiling; wk timestamptz := date_trunc('week', now() at time zone 'utc') at time zone 'utc';
begin
  perform pg_advisory_xact_lock(hashtextextended('ryagram:free-render-ceiling', 0));
  select * into c from ryagram_private.free_render_ceiling where id;
  -- 20261130000100 (Ryan 11-30 07:52): NO per-account cap on the training rewards; only the ONE weekly budget for everyone below
  if ryagram_private.free_render_used(null, wk) + p_tenths > c.everyone_week_credits * 10 then return 'budget'; end if;
  return null;
end $$;

create or replace function ryagram_private.calibrate_cap(p_owner uuid) returns text
language plpgsql stable security definer set search_path = '' as $$
begin
  return null;      -- 20261130000100 (Ryan 11-30 07:52): NO per-account cap on calibrate rounds (ever, week, day, rounds a day); the ONE weekly budget is checked when a round opens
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
  if ryagram_private.free_render_room(me, r.round_tenths) = 'budget' then   -- 20261130000100: the ONE weekly budget (this row still counts what rounds reserve)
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

create or replace function public.node_calibrate_answers(p_access_hash text, p_project uuid, p_request_sha256 text, p_confirmed int, p_rejected int, p_total int,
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
  elsif ryagram_private.free_render_room(me, r.credits_per_earn * 10) is not null then   -- 20261130000100: the ONE weekly budget, no per-account cap
    why := ryagram_private.free_render_room(me, r.credits_per_earn * 10);
  else
    insert into ryagram_private.match_label_budget (week_start) values (wk) on conflict (week_start) do nothing;
    select used_credits into used from ryagram_private.match_label_budget where week_start = wk for update;   -- a count only since 20261130000100 (the ONE budget is above)
    update ryagram_private.match_label_budget set used_credits = used + r.credits_per_earn where week_start = wk;
    rel := now() + make_interval(hours => r.hold_hours);
    insert into public.match_label_awards (owner_id, report_id, credits, budget_week, release_at)
      values (me, lid, r.credits_per_earn, wk, rel) returning id into aid;
  end if;
  perform ryagram_private.match_labels_release_owner(me);                       -- anything of theirs already due (a zero hold adds this one at once)
  return jsonb_build_object('ok', true, 'already', false,
                            'credits_held', case when aid is not null and not exists (select 1 from public.match_label_releases x where x.award_id = aid) then r.credits_per_earn else 0 end,
                            'credits_added', case when aid is not null and exists (select 1 from public.match_label_releases x where x.award_id = aid) then r.credits_per_earn else 0 end,
                            'release_at', rel, 'not_earned', why);
end $$;

create or replace function public.my_match_labels_get() returns jsonb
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
    'lifetime_left', null);                                                       -- 20261130000100: there is no lifetime limit per account any more
end $$;

-- ---------------------------------------------------------------------------------------------------- grants (as before)
revoke execute on function ryagram_private.free_render_room(uuid, int) from public, anon, authenticated, service_role;
revoke execute on function ryagram_private.calibrate_cap(uuid) from public, anon, authenticated, service_role;
revoke execute on function public.my_calibration_round_get() from public, anon, service_role;
grant execute on function public.my_calibration_round_get() to authenticated;
revoke execute on function public.node_calibrate_answers(text, uuid, text, int, int, int, int, int, jsonb) from public, anon, authenticated, service_role;
grant execute on function public.node_calibrate_answers(text, uuid, text, int, int, int, int, int, jsonb) to node_runner;
revoke execute on function public.my_match_labels_get() from public, anon, service_role;
grant execute on function public.my_match_labels_get() to authenticated;
do $$
begin
  if exists (select 1 from pg_roles where rolname = 'connect_runner') then
    revoke execute on function public.my_calibration_round_get() from connect_runner;
  end if;
end $$;

select ryagram_private.gate_apply();                       -- every migration after the gate ends with this line (a test fails otherwise)

commit;
