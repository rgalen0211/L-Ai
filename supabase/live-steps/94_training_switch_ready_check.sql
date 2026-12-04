-- BEFORE EITHER TRAINING SWITCH IS TURNED ON (BUILDER 2026-11-30, RENDERER 11-30 08:00 point 2). With no per-account cap, the known-answer bank is the guard that catches wrong answers.
-- Run this BEFORE turning on ops_settings.calibrate_enabled or match_label_rules.enabled. ONE read-only SELECT: changes nothing, never errors, prints no address.
-- Its FIRST row says PASS or STOP. STOP = leave the switch OFF. Rows 2 and 3 can be read on their own: row 2 is for checked matches, row 3 for calibrate rounds.
with c as (
select 2 as n, 'checked matches: the known-answer key holds at least 6 pack clips in service (a report carries up to 6)' as check_name,
       coalesce((select count(*) >= 6 from ryagram_private.calibrate_pack_answers k where not k.retired), false) as ok
union all select 3, 'calibrate rounds: the known-answer bank holds at least its minimum in service (calibrate_rules.min_gold_bank)',
       coalesce((select count(*) >= (select r.min_gold_bank from ryagram_private.calibrate_rules r where r.id)
                   from ryagram_private.calibrate_items i where i.is_gold and i.status = 'cleared' and i.gold_retired_at is null), false)
)
select 1 as n, case when (select bool_and(ok) from c) then 'PASS: both known-answer banks hold items' else 'STOP: a known-answer bank is empty or too small; leave the switch OFF' end as check_name,
       (select bool_and(ok) from c) as ok
union all select n, check_name, ok from c
order by n;
