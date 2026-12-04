-- THE TRAINING REWARDS' REVIEW GUARD (BUILDER 2026-12-04; RENDERER's 11-30 suggestion, Q691 question 3, FOR RYAN'S YES). NOT APPLIED: live step 99.
-- WHY: the training rewards have ONE weekly budget for everyone and no per-account cap (Ryan 11-30 07:52), so one busy account could use the whole week in a few hours.
-- WHAT: when a held award is due, the release first looks at what that account was PAID by both training paths (checked matches and calibrate rounds) in the last 24 hours.
--   If this award would take it past its daily share of the weekly budget (ryagram_private.training_review_rules.day_share_percent, 20 to start: 6 credits of 30), the award
--   is NOT paid: it stays held and one row goes into public.training_reviews for Ryan. Ryan then pays it (admin_training_review_decide(..., true, ...)) and the next release
--   pays it, or declines it (false): the award is cancelled through each path's own cancel (a match_label_cancels row, or a calibrate reversal row), never paid, and the
--   budget it held is free again. Nothing is refused to the person and no new message is shown: a held award looks like any held award.
-- NOT CHANGED: the off switches (both OFF), the one weekly budget, the known-answer bank, the 3-account agreement, the hold, every other rule. No per-account cap comes back:
--   past the share an award waits for a person, it is not dropped.
-- HOW: one new rules row, one new table, one check function, two admin calls, and ONE clause added to each release loop (match_labels_release_owner from 20261128000400,
--   calibrate_release_owner from 20261127001100), read from the LIVE text and refused in words (nothing changed) if that clause is not there exactly once.
-- Apply AFTER: 20261128000400, 20261127001100, 20261129000300 and 20261130000100 (all on main). Undo: supabase/rollbacks/20261204000200_training_review_guard_rollback.sql.
begin;

create table ryagram_private.training_review_rules (
  id boolean primary key default true check (id),
  day_share_percent int not null default 20 check (day_share_percent between 1 and 100)   -- of free_render_ceiling.everyone_week_credits, per account per 24 hours (FOR RYAN'S NUMBER)
);
insert into ryagram_private.training_review_rules default values;
revoke all on ryagram_private.training_review_rules from public, anon, authenticated, service_role;

create table public.training_reviews (
  path text not null check (path in ('match_labels', 'calibrate')),
  award_id bigint not null,
  owner_id uuid not null references auth.users (id) on delete cascade,
  tenths int not null check (tenths > 0),                 -- what the award would pay, in tenths of a credit
  paid_day_tenths int not null check (paid_day_tenths >= 0),   -- what the account had been paid in the 24 hours before, when it was held
  flagged_at timestamptz not null default now(),
  decision text check (decision in ('pay', 'decline')),
  decided_by uuid,
  decided_note text check (decided_note is null or char_length(decided_note) between 3 and 200),
  decided_at timestamptz,
  primary key (path, award_id),
  check ((decision is null) = (decided_at is null) and (decision is null) = (decided_by is null))
);
alter table public.training_reviews enable row level security;     -- no policy and no grant: only the two admin calls below read or change it
revoke all on public.training_reviews from public, anon, authenticated, service_role;

-- True when this award must wait for Ryan. Writes the review row the first time. A 'pay' decision lets it through; a 'decline' never does (it is cancelled at the decision).
create function ryagram_private.training_review_holds(p_path text, p_award bigint, p_owner uuid, p_tenths int) returns boolean
language plpgsql security definer set search_path = '' as $$
declare d text; found boolean; limit_tenths int; paid int;
begin
  select true, v.decision into found, d from public.training_reviews v where v.path = p_path and v.award_id = p_award;
  if found then
    return d is distinct from 'pay';
  end if;
  select (c.everyone_week_credits * 10 * r.day_share_percent) / 100 into limit_tenths
    from ryagram_private.free_render_ceiling c, ryagram_private.training_review_rules r where c.id and r.id;
  paid := 10 * (greatest(coalesce((select sum(w.credits) from public.match_label_releases x join public.match_label_awards w on w.id = x.award_id
                                     where x.owner_id = p_owner and x.released_at > now() - interval '24 hours'), 0), 0)
              + greatest(coalesce((select sum(m.credits) from public.calibrate_credit_moves m
                                     where m.owner_id = p_owner and m.created_at > now() - interval '24 hours'), 0), 0));   -- a taken-back award (a negative move) never goes below 0 (review 12-04)
  if paid + p_tenths <= coalesce(limit_tenths, 0) then
    return false;
  end if;
  insert into public.training_reviews (path, award_id, owner_id, tenths, paid_day_tenths) values (p_path, p_award, p_owner, p_tenths, paid);
  return true;
end $$;

-- Ryan's list: what waits, oldest first (the account by its masked address).
create function public.admin_training_review_list() returns table (path text, award_id bigint, account text, credits numeric, paid_in_24h numeric, flagged_at timestamptz, decision text)
language plpgsql stable security definer set search_path = '' as $$
begin
  perform ryagram_private.require_admin();
  return query select v.path, v.award_id, ryagram_private.masked_email(v.owner_id), v.tenths / 10.0, v.paid_day_tenths / 10.0, v.flagged_at, v.decision
                 from public.training_reviews v order by (v.decision is not null), v.flagged_at, v.award_id;
end $$;

-- Ryan's decision on ONE held award: pay (the next release pays it) or decline (cancelled now, never paid). Once only.
create function public.admin_training_review_decide(p_path text, p_award bigint, p_pay boolean, p_note text) returns text
language plpgsql security definer set search_path = '' as $$
declare me uuid := ryagram_private.require_admin(); v public.training_reviews;
begin
  if p_pay is null then
    raise exception 'Say pay or decline.' using errcode = '22023';
  end if;
  if p_note is null or char_length(btrim(p_note)) not between 3 and 200 then
    raise exception 'Say why, in a few words.' using errcode = '22023';
  end if;
  select * into v from public.training_reviews r where r.path = p_path and r.award_id = p_award for update;
  if v.award_id is null then
    raise exception 'No award with that number waits for a review.' using errcode = 'PT404';
  end if;
  if v.decision is not null then
    raise exception 'That award was already decided.' using errcode = '22023';
  end if;
  perform ryagram_private.lock_owner(v.owner_id);
  if not p_pay then
    if p_path = 'match_labels' then
      insert into public.match_label_cancels (award_id, note) values (p_award, 'declined at review: ' || left(btrim(p_note), 170)) on conflict (award_id) do nothing;
    else
      insert into public.calibrate_awards (owner_id, round_id, kind, tenths, reverses, note)
        select w.owner_id, w.round_id, 'reversal', -w.tenths, w.id, 'declined at review: ' || left(btrim(p_note), 170) from public.calibrate_awards w
         where w.id = p_award and w.kind = 'award'
           and not exists (select 1 from public.calibrate_releases x where x.award_id = w.id)
           and not exists (select 1 from public.calibrate_awards z where z.reverses = w.id);
    end if;
  end if;
  update public.training_reviews set decision = case when p_pay then 'pay' else 'decline' end, decided_by = me, decided_note = btrim(p_note), decided_at = now()
   where path = p_path and award_id = p_award;
  return case when p_pay then 'pay' else 'decline' end;
end $$;

-- ONE clause into each release loop (the live text; refused in words if the clause differs)
do $do$
declare def text;
        o1 text := '            order by w.id loop
    lid := public.grant_credits(p_owner, ''grant'', a.credits, ''Free render: checked the matches of a compilation'', ''match-labels'');';
        n1 text := '            order by w.id loop
    continue when ryagram_private.training_review_holds(''match_labels'', a.id, p_owner, a.credits * 10);   -- 20261204000200: past the daily share it waits for Ryan
    lid := public.grant_credits(p_owner, ''grant'', a.credits, ''Free render: checked the matches of a compilation'', ''match-labels'');';
begin
  o1 := replace(o1, chr(13), ''); n1 := replace(n1, chr(13), '');      -- a Windows checkout of this file has CR LF lines: compare like with like
  def := replace(pg_get_functiondef('ryagram_private.match_labels_release_owner(uuid)'::regprocedure), chr(13), '');
  if position('training_review_holds' in def) > 0 then
    raise notice 'match_labels_release_owner already has the review guard, left alone.';
  elsif (length(def) - length(replace(def, o1, ''))) / length(o1) <> 1 then
    raise exception 'match_labels_release_owner is not the one this change expects (its release loop differs from the repository); nothing was changed. Send this sentence to BUILDER.';
  else
    execute replace(def, o1, n1);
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
  o2 := replace(o2, chr(13), ''); n2 := replace(n2, chr(13), '');
  def := replace(pg_get_functiondef('ryagram_private.calibrate_release_owner(uuid)'::regprocedure), chr(13), '');
  if position('training_review_holds' in def) > 0 then
    raise notice 'calibrate_release_owner already has the review guard, left alone.';
  elsif (length(def) - length(replace(def, o2, ''))) / length(o2) <> 1 then
    raise exception 'calibrate_release_owner is not the one this change expects (its release loop differs from the repository); nothing was changed. Send this sentence to BUILDER.';
  else
    execute replace(def, o2, n2);
  end if;
end $do$;

revoke execute on function ryagram_private.training_review_holds(text, bigint, uuid, int), ryagram_private.match_labels_release_owner(uuid), ryagram_private.calibrate_release_owner(uuid)
  from public, anon, authenticated, service_role;
revoke all on function public.admin_training_review_list(), public.admin_training_review_decide(text, bigint, boolean, text) from public, anon, authenticated, service_role;
grant execute on function public.admin_training_review_list(), public.admin_training_review_decide(text, bigint, boolean, text) to authenticated;   -- each checks require_admin first

select ryagram_private.gate_apply();                       -- every migration after the gate ends with this line (a test fails otherwise)

commit;
