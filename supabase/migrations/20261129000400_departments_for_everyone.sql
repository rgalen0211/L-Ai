-- THE TOP BAR FOR EVERY ACTIVE ACCOUNT, THE AI TOOLS STILL BY INVITE (BUILDER 2026-11-29, NOT APPLIED; Q690 option (b), RENDERER 18:00 "the cleaner shape").
-- FOUND 11-29 (MAILBOX 17:55, confirmed by CC1, CONNECT and RENDERER): the top bar (ryagram_private.departments_for, behind my_departments, connect_my_departments and
--   compilations_on) shows departments only to an account that may connect an AI (department_person_ok = connect_person_ok: an enabled connect_access invite, or Connect-an-AI
--   open to all, live step 36). So live step 82a alone left a stranger with an empty top bar and no Compilations.
-- THIS CHANGES ONE FUNCTION, department_person_ok: an ACTIVE account (not waiting) that is not a worker and not an administrator sees the departments; an AI invite is no longer
--   needed for the top bar. NOTHING ELSE CHANGES:
--   * each department still opens by its own lever: Compilations after 82a (or its per-account switch), Games after 82b, Geographic Intelligence after 82c; 82d, 82e, 82f close them
--   * Connect-an-AI is untouched: connect_person_ok, the connector, its tokens and its tools still need the invite or step 36
--   * the ADMIN RULE, stated on purpose: administrators are still left out of the top bar, as today (Ryan walks it on a test account); a worker never sees it
-- Ryan's choice (Q690): this, or paste step 36 together with 82a. Undo: rollbacks/20261129000400_departments_for_everyone_rollback.sql (exact). Check: live-steps/92_departments_for_everyone_check.sql.
-- Apply AFTER 20261027000100_departments.sql and 20261104000100_waiting_accounts.sql (account_active). No grant changes; no credits.
begin;

create or replace function ryagram_private.department_person_ok(p_owner uuid) returns boolean
language plpgsql stable set search_path = '' as $$
begin
  -- 20261129000400: every ACTIVE account that is not a worker and not an administrator (no AI invite needed for the top bar; the AI tools keep their own invite rule)
  return p_owner is not null
     and ryagram_private.account_active(p_owner)
     and not exists (select 1 from public.workers w where w.user_id = p_owner)
     and not exists (select 1 from public.app_admins a where a.user_id = p_owner);
end $$;
revoke all on function ryagram_private.department_person_ok(uuid) from public, anon, authenticated;

select ryagram_private.gate_apply();                       -- every migration after the gate ends with this line (a test fails otherwise)

commit;
