-- THE AI EDITOR'S CAP MESSAGE NAMES TODAY'S CONTACT ADDRESS (BUILDER 2026-12-06, NOT APPLIED). WEB 12-06 00:07 left it for BUILDER/CONNECT; Ryan 08:07: do not idle.
-- public.ai_reserve_turn's per-film cap message still told a customer to write to the OLD mailbox on uselai.com, which is being retired (CONNECT 12-04).
-- The site's contact test (tests/contact-address-1204.test.mjs) skips supabase/, so it never saw it. WHAT CHANGES: this redefines the function BYTE FOR BYTE as
-- 20261010000100_ops_readiness.sql left it, except that one sentence, which now names the constant in tests/contact-address.json. create or replace keeps the
-- owner and every grant. No table, no data, no other function. CHECKS: tests/db-contact-address-1206.test.mjs (the latest definition of every function names
-- no house address but the constant) and supabase/tests/test_ai_turn_contact_1206.py (the real message, on a local Postgres).
-- The sentence is customer-facing: FOR RYAN'S YES. AFTER-CHECK: supabase/live-steps/104_ai_turn_contact_check.sql. UNDO: supabase/rollbacks/20261206000100_ai_turn_contact_rollback.sql.

begin;

create or replace function public.ai_reserve_turn(p_owner uuid, p_session uuid) returns uuid
language plpgsql security definer set search_path = '' as $$
declare ctl public.control; s public.ai_sessions; turn uuid; b jsonb;
begin
  perform pg_advisory_xact_lock(hashtextextended(p_owner::text, 42));
  select * into ctl from public.control where id;
  if not ctl.ai_enabled then
    raise exception 'The AI editor is switched off.' using errcode = 'PT503';
  end if;
  b := ryagram_private.ai_budget();
  perform ryagram_private.ai_budget_alerts();
  if b->>'state' = 'paused' then
    raise exception 'The editor is paused to keep costs in check. It will be back soon. The rest of Ryagram works as usual.' using errcode = 'PT503';
  end if;
  select * into s from public.ai_sessions where id = p_session and owner_id = p_owner;
  if not found then
    raise exception 'Session not found.' using errcode = 'PT404';
  end if;
  if ryagram_private.ai_project_spent(s.project_id) >= ctl.ai_project_cap_usd then
    raise exception 'The editor has done a lot of work on this film. Please continue by hand, or write to hello@ryagram.com.' using errcode = 'PT429';
  end if;
  if (select count(*) from public.ai_turns
      where owner_id = p_owner and created_at > now() - interval '24 hours') >= ctl.ai_turns_per_day then
    raise exception 'You have reached today''s limit for the editor. It resets over the next 24 hours.'
      using errcode = 'PT429';
  end if;
  insert into public.ai_turns (owner_id, session_id, project_id) values (p_owner, s.id, s.project_id)
    returning id into turn;
  return turn;
end $$;

select ryagram_private.gate_apply();                       -- every migration after the gate ends with this line (a test fails otherwise)

commit;
