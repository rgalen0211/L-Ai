"""Must-fail proof for supabase/tests/test_compilations_for_everyone.py: each mutant breaks ONE rule of compilations for every user (migration 20261127000300_compilations_for_everyone.sql) in a scratch copy and the SQL tests must then FAIL.
BUILDER 2026-11-27 (FACES 08:51: a committed runner, so a reviewer can rerun the planted faults). Run from the repo root with the pgserver venv and TEMP on D:
    pgvenv/Scripts/python tests/compilations_sql_mutants.py [--check-targets] [mutant name ...]
Reuses the runner of tests/waiting_sql_mutants.py (own temp per run, the pgserver folder deleted before the next mutant, CAUGHT only on an assertion failure, baseline first). ONE runner at a time in a tree.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import waiting_sql_mutants as W  # noqa: E402

W.MIG = "supabase/migrations/20261127000300_compilations_for_everyone.sql"
W.TEST = "supabase/tests/test_compilations_for_everyone.py"
W.SCRATCH = W.ROOT / ".mut_compilations"
W.RUN_TMP = W.base.BASE_TEMP / f"compilations-mut-{os.getpid()}"

W.MUTANTS[:] = [
    ('the switch always on', "     and exists (select 1 from ryagram_private.departments_for(p_person) x where x.id = 'compilations' and x.status = 'working')", '     and true'),
    ('a worker counts as a person', '     and not exists (select 1 from public.workers w where w.user_id = p_person)', '     and true'),
    ('an uninvited account or an admin is on (the bar ignored)', "     and exists (select 1 from ryagram_private.departments_for(p_person) x where x.id = 'compilations' and x.status = 'working')", "     and (ryagram_private.department_switch_on(p_person, 'compilations') or exists (select 1 from public.departments d where d.id = 'compilations' and d.status = 'working'))"),
    ('a padded phrase past 200 accepted', "(char_length(btrim(p ->> 'phrase')) < 1 or char_length(p ->> 'phrase') > 200) then", "char_length(btrim(p ->> 'phrase')) not between 1 and 200 then"),
    ('a 7-digit checklist count slips through', "coalesce((case when (e ->> 'count') ~ '^[0-9]{1,6}$' then (e ->> 'count')::int end), 0) not between 1 and 20)", "(case when (e ->> 'count') ~ '^[0-9]{1,6}$' then (e ->> 'count')::int end) not between 1 and 20)"),
    ('a file key in the request let through', '  if t ~* \'"([a-z_]*path[a-z_]*|urls?', '  if false and t ~* \'"([a-z_]*path[a-z_]*|urls?'),
    ('a path or link value let through', "  if v ~* '(", "  if false and v ~* '("),
    ('two builds at once', "    raise exception 'Another compilation is still being made on your computer. Let it finish or cancel it first.' using errcode = '55000';", '    null;'),
    ('an old request may report', 'where r.project_id = p_project and r.owner_id = me and p.owner_id = me and r.request_sha256 = p_request_sha256) then', 'where r.project_id = p_project and r.owner_id = me and p.owner_id = me) then'),
    ('device_decide not widened', "or ryagram_private.compilations_on(me)) then';", "or false) then';"),
    ('the AI not told a compilations account may have the app', "        nw constant text := 'or exists (select 1 from public.app_admins a where a.user_id = me) or ryagram_private.compilations_on(me));';", "        nw constant text := 'or exists (select 1 from public.app_admins a where a.user_id = me));';"),
    ('the desktop app not given to a compilations account', "or ryagram_private.compilations_on(p_owner)) then';", "or false) then';"),
    ('3000 builds a day', '    if started >= 30 then', '    if started >= 3000 then'),
    ('invisible characters are not removed first', "  v := regexp_replace(v, '[", "  v := v || regexp_replace('', '["),
    ('a folder name may hold a hidden character', r'''or f ~ '[\\/:*?"<>|[:cntrl:]\u0080-\u009f''', r'''or f ~ '[\\/:*?"<>|[:cntrl:]]' or false and f ~ '[\u0080-\u009f'''),
    ('nine folders accepted', "jsonb_array_length(p -> 'folders') not between 1 and 8 then", "jsonb_array_length(p -> 'folders') not between 1 and 10 then"),
    ('a silent build still reads as running', "and now() - updated_at > interval '2 hours';", "and now() - updated_at > interval '2000 hours';"),
    ('a heartbeat does not keep a build alive', "error_code = case when p_state = 'failed' then p_error_code else null end, updated_at = now(),", "error_code = case when p_state = 'failed' then p_error_code else null end, updated_at = case when p_state = run.state then updated_at else now() end,"),
    ('a folder problem uses up the 30 a day', "    select count(*) filter (where not (state = 'failed' and matches is null and clips is null and error_code in (", "    select count(*) filter (where true or (state = 'failed' and matches is null and clips is null and error_code in ("),
    ('a build that matched, then reported a folder failure, escapes the 30 a day', "state = 'failed' and matches is null and clips is null and error_code in (", "state = 'failed' and error_code in ("),
    ('no outer cap on runs a day', '    if started_any >= 200 then', '    if started_any >= 20000 then'),
    ('a silent build is never closed as stale', "and updated_at < now() - interval '2 hours';", "and updated_at < now() - interval '2000 hours';"),
    # 46f9b462 (20261206000500) takes the song refusal out on purpose, so that clause is no longer a rule to fault (CC2 12-07 09:57: the old fault
    # made 000500 stop, an error, not a catch). The rule that stays is that a song is true or false only.
    ('a song that is not true or false accepted', "  if (p ? 'song' and jsonb_typeof(p -> 'song') <> 'boolean') or (p ? 'clean_cuts'", "  if (false) or (p ? 'clean_cuts'"),
    ('the closed list of reasons removed', '  if p_error_code is not null and p_error_code <> all (codes) then', '  if false then'),
    ('a new build may start at matching', "    if p_state <> 'planning' then", '    if false then'),
    ('a run may move backwards', "  if array_position(array['planning', 'matching', 'building'], p_state) < array_position(array['planning', 'matching', 'building'], run.state) then", '  if false then'),
]

# BUILDER 12-03 (test_mutant_blind_guard on live main): 20261128000100_compilation_progress.sql defines node_compilation_report and
# my_compilation_get AGAIN, so a fault planted in 0300's copy never runs. These twelve plant in that LAST definition instead (each text occurs once there).
PROGRESS = "supabase/migrations/20261128000100_compilation_progress.sql"
IN_PROGRESS = {
    'two builds at once', 'an old request may report', 'a silent build still reads as running', 'a heartbeat does not keep a build alive',
    'a folder problem uses up the 30 a day', 'a build that matched, then reported a folder failure, escapes the 30 a day',
    'a silent build is never closed as stale', 'the closed list of reasons removed', 'a run may move backwards',
    '3000 builds a day', 'no outer cap on runs a day', 'a new build may start at matching',  # the run itself found these three (MISSED), the guard did not
}
W.MUTANTS[:] = [(m[0], [(PROGRESS, m[1], m[2])]) if m[0] in IN_PROGRESS else m for m in W.MUTANTS]

if __name__ == "__main__":
    if "--check-targets" in sys.argv:
        b = W.targets_bad()
        print("targets ok" if not b else f"BAD TARGETS: {b}")
        sys.exit(1 if b else 0)
    sys.exit(W.run([a for a in sys.argv[1:] if not a.startswith("--")] or None))
