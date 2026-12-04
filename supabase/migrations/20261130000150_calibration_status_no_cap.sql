-- THE CONNECTOR'S CALIBRATION STATUS UNDER "NO PER-ACCOUNT CAP" (CONNECT 2026-12-04, BUILDER's 09:00 ask; NOT APPLIED). After 20261130000100 there is no per-account daily limit on training rewards,
-- but public.connect_calibration_status (20261127001100) still told the AI 'daily_cap' = the old rules row's number and 'remaining_today' = what was left of it: both stale, both wrong.
-- WHAT CHANGES: those two keys are now JSON null ("no per-account limit"); every other key and the schema name stay exactly as they were (ryagram.calibration-status/0), so nothing that reads the keys breaks.
-- The rest of the function is as it was. Grants are unchanged (create or replace keeps them). No credits move, no table changes.
-- Apply AFTER 20261130000100_training_rewards_no_account_cap.sql. Undo: rollbacks/20261130000150_calibration_status_no_cap_rollback.sql (exact). Check: live-steps/95.
begin;

create or replace function public.connect_calibration_status(p_token_hash text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid := ryagram_private.connect_actor(p_token_hash, 'read'); r ryagram_private.calibrate_rules; tot int; today int;
begin
  if not ryagram_private.calibrate_switch_on(me) then
    raise exception 'Calibrate is not switched on for this account.' using errcode = '42501';
  end if;
  select * into r from ryagram_private.calibrate_rules where id;
  tot := greatest(coalesce((select sum(m.credits) from public.calibrate_credit_moves m where m.owner_id = me), 0), 0);
  today := least(greatest(coalesce((select sum(m.credits) from public.calibrate_credit_moves m where m.owner_id = me and m.created_at > now() - interval '24 hours'), 0), 0), tot);
  return jsonb_build_object('schema', 'ryagram.calibration-status/0',
    'open', ryagram_private.account_active(me), 'eligible', ryagram_private.calibrate_eligible(me) and not ryagram_private.calibrate_paused(me),
    'consent_given', ryagram_private.calibrate_consented(me),
    'tasks_per_round', r.round_size, 'daily_cap', null, 'earned_today', today,
    'remaining_today', null, 'earned_total', tot, 'page_path', '#/calibrate');
end $$;

select ryagram_private.gate_apply();                       -- every migration after the gate ends with this line (a test fails otherwise)

commit;
