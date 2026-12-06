-- THE COMMUNITY REPORT BUTTON, SERVER HALF (BUILDER 2026-12-06, NOT APPLIED). Ryan 12-06 11:53: "a report button and a takedown path". The page check is
-- checkReport in assets/community-rules.js (L-Ai builder-community-rules-1206); this file is the place a report lands, with the SAME seven reasons and the SAME
-- next steps, because a page check alone is never the gate.
-- WHAT A PERSON SENDS, signed in to Ryagram (never a connected AI, never a worker): which Community item (a recipe or a media item, by its id: an id only, never a
--   path, a name or a link), one of seven reasons, and an optional note of at most 500 characters (the Beta feedback note checker: hidden characters removed,
--   a path, a link or an email address refused in words). No name, address or contact is collected. One report per person per item; 20 a day.
-- WHAT HAPPENS: sexual content of a real person, a child, or impersonation (the URGENT three) puts the item on the hidden list AT ONCE, while a person looks;
--   copyright and the rest wait for a person. A copyright report also sends the person to the copyright notice page (the DMCA draft), because a legal notice
--   must carry what the law asks for: the answer's "next" says which.
-- WHO READS WHAT: anyone, signed out too, reads the hidden list through community_hidden_list() (item kinds and ids only: nothing about who reported or why),
--   so WEB's read-only page can drop a hidden card. Ryan, an admin in the app, reads the reports (admin_community_reports_list) and decides per item
--   (admin_community_item_decide: keep = shown again; take_down = stays hidden). Nobody else; no grant on the tables.
-- NOT HERE (after Beta, counsel first): the takendown fingerprint list for uploaded files (uploads are closed in code), telling the person who shared it,
--   counter-notices and the repeat-infringer rule (BUILDER-LAWYER-REVIEW-ADDENDUM-1206 item 11).
-- Every word, the seven reasons, the 500 and the 20 are PROPOSALS FOR RYAN'S YES (the numbers are a row in ryagram_private, no code change). Signed-out visitors
--   cannot report: the page shows them the copyright notice page and "sign in to report" (FOR RYAN'S YES).
-- NEEDS 20261129000100_beta_feedback.sql applied FIRST (the note checker); applied before it, this file stops with that sentence and changes nothing.
-- AFTER-CHECK: supabase/live-steps/106_community_reports_check.sql. UNDO: supabase/rollbacks/20261206000300_community_reports_rollback.sql.
-- CHECKS: supabase/tests/test_community_reports_1206.py (a local Postgres with every migration).

begin;

do $do$
begin
  if to_regprocedure('ryagram_private.beta_note_problem(text,integer)') is null then
    raise exception 'Apply 20261129000100_beta_feedback.sql first: the note checker is not there yet. Nothing was changed.';
  end if;
end $do$;

-- ---------------------------------------------------------------------------------------------------- the numbers (proposals for Ryan's yes)
create table ryagram_private.community_report_rules (
  id boolean primary key default true check (id),
  per_day int not null default 20 check (per_day between 1 and 500),
  note_chars int not null default 500 check (note_chars between 0 and 2000)
);
insert into ryagram_private.community_report_rules default values;
revoke all on ryagram_private.community_report_rules from public, anon, authenticated, service_role;

-- ---------------------------------------------------------------------------------------------------- the reports and the hidden list
create table public.community_reports (
  id bigint generated always as identity primary key,
  reporter_id uuid not null references auth.users (id) on delete cascade,
  item_kind text not null check (item_kind in ('recipe', 'media')),
  item_id text not null check (item_id ~ '^[A-Za-z0-9_-]{1,64}$'),
  reason text not null check (reason in ('copyright', 'private_person', 'sexual_real_person', 'minor', 'impersonation', 'harassment', 'other')),
  note text check (note is null or char_length(note) between 1 and 2000),
  next text not null check (next in ('hide_now', 'review', 'review_and_copyright_page')),
  status text not null default 'open' check (status in ('open', 'kept', 'taken_down')),
  created_at timestamptz not null default now(),
  decided_at timestamptz,
  check ((status = 'open') = (decided_at is null)),
  unique (reporter_id, item_kind, item_id)
);
create index community_reports_item_idx on public.community_reports (item_kind, item_id);
create index community_reports_open_idx on public.community_reports (status, created_at);
alter table public.community_reports enable row level security;
revoke all on public.community_reports from public, anon, authenticated, service_role;

create table public.community_hidden (
  item_kind text not null check (item_kind in ('recipe', 'media')),
  item_id text not null check (item_id ~ '^[A-Za-z0-9_-]{1,64}$'),
  why text not null check (why in ('report', 'taken_down')),
  since timestamptz not null default now(),
  primary key (item_kind, item_id)
);
alter table public.community_hidden enable row level security;
revoke all on public.community_hidden from public, anon, authenticated, service_role;

-- ---------------------------------------------------------------------------------------------------- the person's call
create function public.my_community_report_add(p_item_kind text, p_item_id text, p_reason text, p_note text default null) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid; r ryagram_private.community_report_rules; n int; note text; why text; nxt text; rid bigint;
begin
  perform ryagram_private.require_active();
  if exists (select 1 from public.workers w where w.user_id = auth.uid()) then
    raise exception 'A worker account is not a person.' using errcode = '42501';
  end if;
  me := ryagram_private.require_app_session();
  select * into r from ryagram_private.community_report_rules where id;
  if p_item_kind is null or p_item_kind not in ('recipe', 'media') or p_item_id is null or p_item_id !~ '^[A-Za-z0-9_-]{1,64}$' then
    raise exception 'That report is not in the form Community reads.' using errcode = '22023';
  end if;
  if p_reason is null or p_reason not in ('copyright', 'private_person', 'sexual_real_person', 'minor', 'impersonation', 'harassment', 'other') then
    raise exception 'Pick why you are reporting this.' using errcode = '22023';
  end if;
  select c.p_clean, c.p_problem into note, why from ryagram_private.beta_note_problem(p_note, r.note_chars) c;
  if why is not null then
    raise exception '%', why using errcode = '22023';
  end if;
  perform ryagram_private.lock_owner(me);
  if exists (select 1 from public.community_reports c where c.reporter_id = me and c.item_kind = p_item_kind and c.item_id = p_item_id) then
    raise exception 'You have already reported this. A person will look at it.' using errcode = 'PT409';
  end if;
  select count(*) into n from public.community_reports c where c.reporter_id = me and c.created_at > now() - interval '24 hours';
  if n >= r.per_day then
    raise exception 'You have sent % reports today. Thank you: try again tomorrow.', r.per_day using errcode = 'PT429';
  end if;
  nxt := case when p_reason in ('sexual_real_person', 'minor', 'impersonation') then 'hide_now'
              when p_reason = 'copyright' then 'review_and_copyright_page' else 'review' end;
  insert into public.community_reports (reporter_id, item_kind, item_id, reason, note, next)
    values (me, p_item_kind, p_item_id, p_reason, note, nxt) returning id into rid;
  if nxt = 'hide_now' then
    insert into public.community_hidden (item_kind, item_id, why) values (p_item_kind, p_item_id, 'report') on conflict (item_kind, item_id) do nothing;
  end if;
  return jsonb_build_object('saved', true, 'id', rid, 'next', nxt, 'hidden', nxt = 'hide_now');
end $$;

-- ---------------------------------------------------------------------------------------------------- the page's read (signed out too): ids only
-- plpgsql on purpose: gate_apply wraps a SQL function a signed-in person can run and takes it from visitors. A signed-in person passes the waiting gate like
-- every other call (the literal line below is what gate_apply looks for); a visitor has no account to check.
create function public.community_hidden_list() returns jsonb
language plpgsql stable security definer set search_path = '' as $$
begin
  if auth.uid() is not null then
    perform ryagram_private.require_active();
  end if;
  return coalesce((select jsonb_agg(jsonb_build_object('kind', h.item_kind, 'id', h.item_id) order by h.item_kind, h.item_id) from public.community_hidden h), '[]'::jsonb);
end $$;

-- ---------------------------------------------------------------------------------------------------- Ryan's view and decision (an admin in the app)
create function public.admin_community_reports_list(p_status text default 'open', p_limit int default 100) returns jsonb
language plpgsql security definer set search_path = '' as $$
begin
  perform ryagram_private.require_admin();
  return coalesce((select jsonb_agg(jsonb_build_object('id', c.id, 'reporter_id', c.reporter_id, 'item_kind', c.item_kind, 'item_id', c.item_id, 'reason', c.reason,
                                                       'note', c.note, 'next', c.next, 'status', c.status, 'at', c.created_at, 'decided_at', c.decided_at,
                                                       'hidden', exists (select 1 from public.community_hidden h where h.item_kind = c.item_kind and h.item_id = c.item_id))
                                    order by c.id desc)
                     from (select * from public.community_reports x where p_status is null or x.status = p_status
                           order by x.id desc limit least(greatest(coalesce(p_limit, 100), 1), 500)) c), '[]'::jsonb);
end $$;

-- keep: every open report on the item is closed as kept and the item is shown again; take_down: closed as taken down and the item stays hidden
create function public.admin_community_item_decide(p_item_kind text, p_item_id text, p_decision text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare n int;
begin
  perform ryagram_private.require_admin();
  if p_decision is null or p_decision not in ('keep', 'take_down') then
    raise exception 'Decide keep or take_down.' using errcode = '22023';
  end if;
  if p_item_kind is null or p_item_kind not in ('recipe', 'media') or p_item_id is null or p_item_id !~ '^[A-Za-z0-9_-]{1,64}$' then
    raise exception 'That report is not in the form Community reads.' using errcode = '22023';
  end if;
  update public.community_reports c set status = case p_decision when 'keep' then 'kept' else 'taken_down' end, decided_at = now()
    where c.item_kind = p_item_kind and c.item_id = p_item_id and c.status = 'open';
  get diagnostics n = row_count;
  if p_decision = 'keep' then
    delete from public.community_hidden h where h.item_kind = p_item_kind and h.item_id = p_item_id;
  else
    insert into public.community_hidden (item_kind, item_id, why) values (p_item_kind, p_item_id, 'taken_down')
      on conflict (item_kind, item_id) do update set why = 'taken_down', since = now();
  end if;
  return jsonb_build_object('decided', p_decision, 'reports_closed', n,
                            'hidden', exists (select 1 from public.community_hidden h where h.item_kind = p_item_kind and h.item_id = p_item_id));
end $$;

-- ---------------------------------------------------------------------------------------------------- grants
revoke execute on function public.my_community_report_add(text, text, text, text), public.community_hidden_list(),
  public.admin_community_reports_list(text, int), public.admin_community_item_decide(text, text, text) from public, anon, authenticated, service_role;
grant execute on function public.my_community_report_add(text, text, text, text), public.admin_community_reports_list(text, int),
  public.admin_community_item_decide(text, text, text) to authenticated;
grant execute on function public.community_hidden_list() to anon, authenticated;
do $$
begin
  if exists (select 1 from pg_roles where rolname = 'connect_runner') then        -- a connected AI never reports or decides
    revoke execute on function public.my_community_report_add(text, text, text, text), public.admin_community_reports_list(text, int),
      public.admin_community_item_decide(text, text, text) from connect_runner;
  end if;
end $$;

select ryagram_private.gate_apply();                       -- every migration after the gate ends with this line (a test fails otherwise)

commit;
