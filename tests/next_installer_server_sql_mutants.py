"""Must-fail proof for supabase/tests/test_next_installer_server_1204.py: each mutant breaks ONE rule of migration 20261204000100_next_installer_server.sql (the optional folder, the voiceMatch switch,
the app's song_mode field) in a scratch copy and the SQL tests must then FAIL. BUILDER 2026-12-04. Run from the repo root with the pgserver venv and TEMP on D:
    pgvenv/Scripts/python tests/next_installer_server_sql_mutants.py [--check-targets] [mutant name ...]
Reuses the runner of tests/waiting_sql_mutants.py (own temp per run, the pgserver folder deleted before the next mutant, CAUGHT only on an assertion failure, baseline first). ONE runner at a time in a tree.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import waiting_sql_mutants as W  # noqa: E402

W.MIG = "supabase/migrations/20261204000100_next_installer_server.sql"
W.TEST = "supabase/tests/test_next_installer_server_1204.py"
W.SCRATCH = W.ROOT / ".mut_next_installer_server"
W.RUN_TMP = W.base.BASE_TEMP / f"next_installer_server-mut-{os.getpid()}"

W.MUTANTS[:] = [
    ('no limit on folders', "jsonb_array_length(p -> ''folders'') > 8 then", "jsonb_array_length(p -> ''folders'') > 80 then"),
    ('nine folders allowed', "jsonb_array_length(p -> ''folders'') > 8 then", "jsonb_array_length(p -> ''folders'') > 9 then"),
    ('the folder part is not changed', "    execute replace(def, o1, n1);", "    null;"),
    ('Voice Match reads the wrong switch name', "when ''voice_match'' then ''voiceMatch'' end';", "when ''voice_match'' then ''voicematch'' end';"),
    ('Voice Match reads the Games switch', "when ''voice_match'' then ''voiceMatch'' end';", "when ''voice_match'' then ''games'' end';"),
    ('the switch map is not changed', "    execute replace(def, o2, n2);", "    null;"),
    ('song_mode is always true', "''song_mode'', coalesce((select ''songMode'' = any (s.switches_on)", "''song_mode'', true or coalesce((select ''songMode'' = any (s.switches_on)"),
    ('song_mode reads any switch', "''song_mode'', coalesce((select ''songMode'' = any (s.switches_on)", "''song_mode'', coalesce((select cardinality(s.switches_on) > 0"),
    ('song_mode for a worker too', "false) and not exists (select 1 from public.workers w where w.user_id = me),   -- BUILDER", "false) and true,   -- BUILDER"),
    ('the account call is not changed', "    execute replace(def, o3, n3);", "    null;"),
    ('a drifted request check is changed anyway', "(length(def) - length(replace(def, o1, ''))) / length(o1) <> 1 then", "false then"),
    ('an API role may call the request check', "revoke execute on function ryagram_private.compilation_request_problem(jsonb), ryagram_private.department_switch_on(uuid, text) from public, anon, authenticated, service_role;",
     "revoke execute on function ryagram_private.department_switch_on(uuid, text) from public, anon, authenticated, service_role; grant execute on function ryagram_private.compilation_request_problem(jsonb) to authenticated;"),
    ('the service role may call the switch map', "revoke execute on function ryagram_private.compilation_request_problem(jsonb), ryagram_private.department_switch_on(uuid, text) from public, anon, authenticated, service_role;",
     "revoke execute on function ryagram_private.compilation_request_problem(jsonb), ryagram_private.department_switch_on(uuid, text) from public, anon, authenticated; grant execute on function ryagram_private.department_switch_on(uuid, text) to service_role;"),
]

if __name__ == "__main__":
    if "--check-targets" in sys.argv:
        b = W.targets_bad()
        print("targets ok" if not b else f"BAD TARGETS: {b}")
        sys.exit(1 if b else 0)
    sys.exit(W.run([a for a in sys.argv[1:] if not a.startswith("--")] or None))
