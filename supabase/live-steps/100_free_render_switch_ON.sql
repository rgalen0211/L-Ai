-- TURN ON THE FREE RENDERS FOR CHECKED MATCHES (BUILDER 2026-12-04, the coordinator's backlog item 3; Ryan 11-30 07:52: 10 confirmed clips = 1 free render). LAUNCH ONLY, WITH RYAN'S YES.
-- It does three things in ONE transaction, or nothing at all: (1) sets YOUR two Q691 numbers (proposals/BUILDER-Q691-OPTIONS-1204.md), (2) checks everything the switch needs,
-- (3) turns the switch ryagram_private.match_label_rules.enabled ON. If a check fails it stops with one sentence that starts with 'STOP:' and NOTHING is changed.
-- BEFORE YOU RUN IT: type your two numbers on the two lines marked YOUR NUMBER below (they ship EMPTY, so the file stops until you do) (the weekly budget for everyone together, 0 to 500; the credits one good report pays, 1 to 10).
--   And say whether the review guard (live step 99, Q691 question 3) must be in first: need_guard true (BUILDER's suggestion) or false.
-- Calibrate rounds are a DIFFERENT switch (ops_settings.calibrate_enabled) and stay OFF: this file does not touch them.
-- UNDO at any minute: live-steps/101_free_render_switch_OFF.sql (the switch goes off at once; awards already earned stay held until it is on again; nothing is deleted).
begin;

do $do$
declare
  budget    constant int := null;      -- YOUR NUMBER: free credits a week for EVERYONE together (Q691 question 1; 10, 30 or 100; 0 to 500). BUILDER suggests 30
  per_earn  constant int := null;      -- YOUR NUMBER: credits one good report pays (Q691 question 2; 1, 3 or 6; 1 to 10). BUILDER suggests 1
  need_guard constant boolean := true; -- Q691 question 3: true = the review guard (live step 99) must already be in
  keys int;
begin
  if budget is null or per_earn is null then
    raise exception 'STOP: type your two numbers on the lines marked YOUR NUMBER first (they ship empty on purpose). Nothing was changed.';
  end if;
  if budget not between 0 and 500 then
    raise exception 'STOP: the weekly budget must be a whole number from 0 to 500. Nothing was changed.';
  end if;
  if per_earn not between 1 and 10 then
    raise exception 'STOP: the credits per good report must be a whole number from 1 to 10. Nothing was changed.';
  end if;
  if to_regclass('ryagram_private.match_label_rules') is null or to_regclass('ryagram_private.free_render_ceiling') is null then
    raise exception 'STOP: the free-render tables are not there yet (live steps 88 and 91 first). Nothing was changed.';
  end if;
  if pg_get_functiondef('ryagram_private.free_render_room(uuid, int)'::regprocedure) like '%lifetime_credits%' then
    raise exception 'STOP: the one-weekly-budget rule (live step 93, Ryan 11-30: no per-account cap) is not in yet. Nothing was changed.';
  end if;
  select count(*) into keys from ryagram_private.calibrate_pack_answers k where not k.retired;
  if keys < 6 then
    raise exception 'STOP: the known-answer key holds % clips in service; it needs at least 6 (live step 94, row 2). Nothing was changed.', keys;
  end if;
  if need_guard and (to_regprocedure('ryagram_private.training_review_holds(text, bigint, uuid, int)') is null
                     or pg_get_functiondef('ryagram_private.match_labels_release_owner(uuid)'::regprocedure) not like '%training_review_holds(''match_labels''%') then
    raise exception 'STOP: the review guard (live step 99) is not in, and need_guard says it must be. Nothing was changed.';
  end if;
  update ryagram_private.free_render_ceiling set everyone_week_credits = budget where id;
  update ryagram_private.match_label_rules set credits_per_earn = per_earn, enabled = true where id;
end $do$;

commit;

-- What is set now (read it: switch ON, your two numbers):
select r.enabled as free_renders_on, c.everyone_week_credits as weekly_budget_everyone, r.credits_per_earn, r.confirms_per_earn as confirmed_clips_per_earn,
       (select o.calibrate_enabled from public.ops_settings o limit 1) as calibrate_rounds_on_stays_false
  from ryagram_private.match_label_rules r, ryagram_private.free_render_ceiling c where r.id and c.id;
