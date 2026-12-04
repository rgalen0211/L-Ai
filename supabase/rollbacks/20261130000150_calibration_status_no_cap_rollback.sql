-- THE EXACT UNDO of migrations/20261130000150_calibration_status_no_cap.sql (CONNECT 2026-12-04). NOT a migration. The function comes back with the text that defined it in 20261127001100
-- (daily_cap and remaining_today read from the old rules row again). No credits move.
begin;

create or replace function public.connect_calibration_status(p_token_hash text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid := ryagram_private.connect_actor(p_token_hash, 'read'); r ryagram_private.calibrate_rules; cap_c int; used int; tot int; today int;
begin
  if not ryagram_private.calibrate_switch_on(me) then
    raise exception 'Calibrate is not switched on for this account.' using errcode = '42501';
  end if;
  select * into r from ryagram_private.calibrate_rules where id;
  cap_c := r.daily_cap_tenths / 10;
  used := coalesce((select sum(o.reserved_tenths) from public.calibrate_rounds o where o.owner_id = me and o.result is distinct from 'expired' and o.started_at > now() - interval '24 hours'), 0);
  tot := greatest(coalesce((select sum(m.credits) from public.calibrate_credit_moves m where m.owner_id = me), 0), 0);
  today := least(greatest(coalesce((select sum(m.credits) from public.calibrate_credit_moves m where m.owner_id = me and m.created_at > now() - interval '24 hours'), 0), 0), tot);
  return jsonb_build_object('schema', 'ryagram.calibration-status/0',
    'open', ryagram_private.account_active(me), 'eligible', ryagram_private.calibrate_eligible(me) and not ryagram_private.calibrate_paused(me),
    'consent_given', ryagram_private.calibrate_consented(me),
    'tasks_per_round', r.round_size, 'daily_cap', cap_c, 'earned_today', today,
    'remaining_today', greatest(cap_c - (used + 9) / 10, 0), 'earned_total', tot, 'page_path', '#/calibrate');
end $$;

select ryagram_private.gate_apply();
commit;
