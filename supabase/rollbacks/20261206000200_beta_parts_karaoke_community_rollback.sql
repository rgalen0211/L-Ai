-- UNDO of 20261206000200_beta_parts_karaoke_community.sql (BUILDER 2026-12-06): the two parts go; nothing else.
-- REFUSES while any feedback row names either part, so nothing a person sent is lost by accident: read them first with admin_beta_feedback_list. To stop
-- new feedback without losing any, close the part instead: update ryagram_private.beta_parts set open = false where id in ('karaoke', 'community');
-- After this undo, step 105 says STOP.
begin;

do $do$
declare n int;
begin
  if to_regclass('public.beta_feedback') is not null then
    select count(*) into n from public.beta_feedback where part in ('karaoke', 'community');
    if n > 0 then
      raise exception 'There are % feedback rows about Karaoke or Community: read them first; close the part instead of removing it. Nothing was changed.', n;
    end if;
  end if;
end $do$;

delete from ryagram_private.beta_parts where id in ('karaoke', 'community');

select ryagram_private.gate_apply();
commit;
