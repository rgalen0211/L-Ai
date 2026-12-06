-- TWO MORE BETA FEEDBACK PARTS: KARAOKE AND COMMUNITY (BUILDER 2026-12-06, NOT APPLIED). GAMES' one-page feedback form (games-feedback-page-1206) can only offer
-- parts the server knows, and Thursday's Beta adds Karaoke and Community. WHAT CHANGES: two rows in ryagram_private.beta_parts, open, with the labels the
-- page shows. Nothing else: no table, no function, no grant. NEEDS 20261129000100_beta_feedback.sql applied FIRST (it makes the table); applied before it,
-- this file stops with that sentence and changes nothing. The two labels are customer-facing: FOR RYAN'S YES.
-- AFTER-CHECK: supabase/live-steps/105_beta_parts_karaoke_community_check.sql. UNDO: supabase/rollbacks/20261206000200_beta_parts_karaoke_community_rollback.sql.
-- CHECKS: supabase/tests/test_beta_parts_1206.py (a local Postgres with every migration).

begin;

do $do$
begin
  if to_regclass('ryagram_private.beta_parts') is null then
    raise exception 'Apply 20261129000100_beta_feedback.sql first: the Beta feedback parts table is not there yet. Nothing was changed.';
  end if;
end $do$;

insert into ryagram_private.beta_parts (id, label) values
  ('karaoke', 'Karaoke'), ('community', 'Community');

select ryagram_private.gate_apply();                       -- every migration after the gate ends with this line (a test fails otherwise)

commit;
