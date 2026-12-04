-- UNDO of 20261204000200_training_review_guard.sql (BUILDER 2026-12-04). Only if CC1 asks.
-- Takes the one clause out of each release loop (their texts exactly as 20261128000400 and 20261127001100 wrote them), then drops the two admin calls, the check, the
-- review table and its rules row. Awards that were waiting for a review are simply held awards again: the next release pays them as before. Declined awards stay
-- cancelled (their cancel rows belong to each path's own tables). Safe to run twice.
begin;

do $do$
declare def text;
        o1 text := '            order by w.id loop
    lid := public.grant_credits(p_owner, ''grant'', a.credits, ''Free render: checked the matches of a compilation'', ''match-labels'');';
        n1 text := '            order by w.id loop
    continue when ryagram_private.training_review_holds(''match_labels'', a.id, p_owner, a.credits * 10);   -- 20261204000200: past the daily share it waits for Ryan
    lid := public.grant_credits(p_owner, ''grant'', a.credits, ''Free render: checked the matches of a compilation'', ''match-labels'');';
begin
  if to_regprocedure('ryagram_private.match_labels_release_owner(uuid)') is null then return; end if;
  o1 := replace(o1, chr(13), ''); n1 := replace(n1, chr(13), '');
  def := replace(pg_get_functiondef('ryagram_private.match_labels_release_owner(uuid)'::regprocedure), chr(13), '');
  if position(n1 in def) > 0 then
    execute replace(def, n1, o1);
  elsif position('training_review_holds' in def) > 0 then
    raise exception 'match_labels_release_owner calls the review guard in a way this undo does not expect; nothing was changed. Send this sentence to BUILDER.';
  else
    raise notice 'match_labels_release_owner has no review guard, left alone.';
  end if;
end $do$;

do $do$
declare def text;
        o2 text := '            order by w.id loop
    insert into public.calibrate_releases (award_id, owner_id) values (a.id, p_owner);';
        n2 text := '            order by w.id loop
    continue when ryagram_private.training_review_holds(''calibrate'', a.id, p_owner, a.tenths);   -- 20261204000200: past the daily share it waits for Ryan
    insert into public.calibrate_releases (award_id, owner_id) values (a.id, p_owner);';
begin
  if to_regprocedure('ryagram_private.calibrate_release_owner(uuid)') is null then return; end if;
  o2 := replace(o2, chr(13), ''); n2 := replace(n2, chr(13), '');
  def := replace(pg_get_functiondef('ryagram_private.calibrate_release_owner(uuid)'::regprocedure), chr(13), '');
  if position(n2 in def) > 0 then
    execute replace(def, n2, o2);
  elsif position('training_review_holds' in def) > 0 then
    raise exception 'calibrate_release_owner calls the review guard in a way this undo does not expect; nothing was changed. Send this sentence to BUILDER.';
  else
    raise notice 'calibrate_release_owner has no review guard, left alone.';
  end if;
end $do$;

revoke execute on function ryagram_private.match_labels_release_owner(uuid), ryagram_private.calibrate_release_owner(uuid) from public, anon, authenticated, service_role;
drop function if exists public.admin_training_review_decide(text, bigint, boolean, text);
drop function if exists public.admin_training_review_list();
drop function if exists ryagram_private.training_review_holds(text, bigint, uuid, int);
drop table if exists public.training_reviews;
drop table if exists ryagram_private.training_review_rules;

select ryagram_private.gate_apply();                       -- same closing line as the migration

commit;
