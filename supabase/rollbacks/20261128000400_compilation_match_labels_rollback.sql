-- UNDO of 20261128000400_compilation_match_labels.sql (BUILDER 2026-11-28): the free-render match reports go, every table and function it made, nothing else.
-- REFUSES while any award is HELD (not yet added, not cancelled): run ryagram_private.match_labels_release_due() once their hold is over, or cancel each with
-- ryagram_private.match_label_award_cancel(id, 'why'), then run this again. Credits already added stay in the credits ledger (their rows say "Free render: ...").
-- The reports (numbers only) and the empty pack key go with the tables. After it, step 88 says STOP.
begin;

do $do$
declare n int;
begin
  if to_regclass('public.match_label_awards') is not null then
    select count(*) into n from public.match_label_awards a
     where not exists (select 1 from public.match_label_releases x where x.award_id = a.id)
       and not exists (select 1 from public.match_label_cancels c where c.award_id = a.id);
    if n > 0 then
      raise exception 'Free renders are still held (% of them): add them once due or cancel them first; nothing was changed.', n;
    end if;
  end if;
end $do$;

drop function if exists public.node_calibrate_answers(text, uuid, text, int, int, int, int, int, jsonb);
drop function if exists public.my_match_labels_get();
drop function if exists ryagram_private.match_label_award_cancel(bigint, text);
drop function if exists ryagram_private.match_labels_release_due();
drop function if exists ryagram_private.match_labels_release_owner(uuid);
drop function if exists ryagram_private.match_label_counted(uuid, timestamptz, boolean);
drop function if exists ryagram_private.match_labels_on();
drop table if exists public.match_label_cancels;
drop table if exists public.match_label_releases;
drop table if exists public.match_label_awards;
drop table if exists public.compilation_match_labels;
drop table if exists ryagram_private.match_label_budget;
drop table if exists ryagram_private.match_label_rules;
drop table if exists ryagram_private.calibrate_pack_answers;
drop function if exists ryagram_private.match_labels_append_only();

select ryagram_private.gate_apply();
commit;
