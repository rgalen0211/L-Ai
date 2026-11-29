-- THE EXACT UNDO of migrations/20261129000400_departments_for_everyone.sql (BUILDER 2026-11-29). NOT a migration. The top bar goes back to the AI-invite rule of
-- 20261027000100_departments.sql, with that file's exact function text. After it, step 92 says STOP and a stranger again needs an invite or step 36 for the top bar.
begin;

create or replace function ryagram_private.department_person_ok(p_owner uuid) returns boolean
language plpgsql stable set search_path = '' as $$
begin
  return p_owner is not null and ryagram_private.connect_person_ok(p_owner);
end $$;
revoke all on function ryagram_private.department_person_ok(uuid) from public, anon, authenticated;

select ryagram_private.gate_apply();
commit;
