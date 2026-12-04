-- UNDO of 20261129000100_beta_feedback.sql (BUILDER 2026-11-29): the shared Beta feedback table, its checker, its three calls and its two settings tables go; nothing else.
-- REFUSES while any feedback row exists, so nothing a person sent is lost by accident: read them first with admin_beta_feedback_list, then, only if Ryan says so,
-- delete them (delete from public.beta_feedback;) and run this again. After it, step 89 says STOP.
begin;

do $do$
declare n int;
begin
  if to_regclass('public.beta_feedback') is not null then
    select count(*) into n from public.beta_feedback;
    if n > 0 then
      raise exception 'There are % feedback rows: read them first, and remove them only on Ryan''s word; nothing was changed.', n;
    end if;
  end if;
end $do$;

drop function if exists public.admin_beta_feedback_list(text, int);
drop function if exists public.my_beta_feedback_list();
drop function if exists public.my_beta_feedback_add(text, text, text, text, text);
drop function if exists public.node_beta_feedback(text, text, text, text, text, text);
drop function if exists ryagram_private.beta_feedback_add(uuid, text, text, text, text, text);
drop function if exists ryagram_private.beta_note_problem(text, int);
drop table if exists public.beta_feedback;
drop table if exists ryagram_private.beta_parts;
drop table if exists ryagram_private.beta_feedback_rules;

select ryagram_private.gate_apply();
commit;
