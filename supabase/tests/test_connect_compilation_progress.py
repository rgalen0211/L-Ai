"""THE THREE PROGRESS COUNTS IN THE AI'S COMPILATION READ (migrations/20261128000200_connect_compilation_progress.sql, NOT APPLIED) on a local Postgres with EVERY migration through 20261128000200,
BUILDER's 20261127000300 and 20261128000100 included (a SCRATCH combination tree: CONNECT's branch connect-progress-1127 plus a clean merge of builder-compilation-progress-1127). CONNECT 2026-11-28.
Run from supabase/tests with the SQL venv and TEMP/TMP on D::
    <pgvenv>/Scripts/python -B -m unittest test_connect_compilation_progress -v

What it proves, through the real connector role path (connect_runner, a token hash, the OAuth dance borrowed from test_connect.py), for an account with the compilations switch on:
  * (a) before BUILDER's numbers are written (the deployed 8-argument report) the three are null and the call does not error; with BUILDER's columns not there at all (his undo applied) the three are still null and nothing errors
  * (b) a planning / matching / building run written by BUILDER's 11-argument node_compilation_report with step_done 2, step_total 3, percent 45 comes back as exactly 2, 3, 45 (whole numbers, not text) in `run`
  * (c) after done, failed, cancelled the three are null (and null even for a done row that still holds numbers, with BUILDER's table check removed)
  * (d) values written straight into the table that are out of range or the wrong type (percent 101, step_done above step_total, step_done without step_total, negatives, fractions, text) come back null, never clamped, never text
  * (e) signature, security definer, empty search_path, owner, volatility and grants are the same as 20261127000400 made them (the connector login only)
  * (f) the rollback restores the exact 20261127000400 body (pg_get_functiondef compared byte for byte against a database built from that file's own text) and the three keys disappear
  * (g) live step 86: all 9 rows PASS after the migration; the columns row is false before BUILDER's migration; the function rows are false (never an error) before this migration
  * (h) the migration applied twice is safe and leaves the same function
"""
import json
import re
import sys
import unittest
import uuid
from decimal import Decimal
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_compilation_requests as tcr  # noqa: E402
import test_connect as tc  # noqa: E402
from test_connect import ALICE, BOB, h, setUpModule  # noqa: E402,F401  (setUpModule is what unittest calls)

MIG = core.ROOT / "migrations" / "20261128000200_connect_compilation_progress.sql"
RB = core.ROOT / "rollbacks" / "20261128000200_connect_compilation_progress_rollback.sql"
STEP86 = core.ROOT / "live-steps" / "86_connect_compilation_progress_check.sql"
MIG400 = core.ROOT / "migrations" / "20261127000400_connect_compilation_status.sql"
RB_BUILDER = core.ROOT / "rollbacks" / "20261128000100_compilation_progress_rollback.sql"   # BUILDER's undo of the three columns
REQ = {"schema": "ryagram.compilation-request/0", "phrase": "invented phrase", "search": "every", "mode": "phrase", "folders": ["Invented Folder"], "note": "short ones first"}
CLOSED = "Compilations are not open for this account yet."
TEN = {"id", "state", "matches", "clips", "film_seconds", "error_code", "started_at", "updated_at", "ended_at", "current"}
THREE = ("step_done", "step_total", "percent")
GET = "select connect_compilation_get(%s, %s)"
SIG = "public.connect_compilation_get(text, uuid)"


class ConnectCompilationProgress(core.Base):
    def setUp(self):
        tcr.CompilationRequests.setUp(self)
        # BUILDER 12-13: 20261213000200 (hits_confirmed) replaces connect_compilation_get after this file; this suite proves 000200 as written, so that later file is undone first
        if self.admin("select exists (select 1 from information_schema.columns where table_schema = 'public' and table_name = 'compilation_runs' and column_name = 'hits_confirmed')"):
            self.db.c.execute("reset role")
            self.db.c.execute((core.ROOT / "rollbacks" / "20261213000200_compilation_hits_confirmed_rollback.sql").read_text(encoding="utf-8"))
    runner = tc.Connect.runner
    app = tc.Connect.app
    register = tc.Connect.register
    connect = tc.Connect.connect
    fails = tc.Connect.fails
    admin = tcr.CompilationRequests.admin
    project_for = tcr.CompilationRequests.project_for
    save = tcr.CompilationRequests.save

    def open_accounts(self):                 # nobody starts as an invited tester: the one gate here is BUILDER's compilations switch (the combination has his function)
        pass

    # ------------------------------------------------------------------------------------------------------------ helpers
    def run_sql(self, sql, *args):
        self.db.c.execute("reset role")
        self.db.c.execute(sql, args or None)

    def switch_on(self, who):
        self.run_sql("insert into public.account_settings (owner_id, switches_on) values (%s, '{compilations}') "
                     "on conflict (owner_id) do update set switches_on = array_append(public.account_settings.switches_on, 'compilations')", who)

    def node_runner(self):
        self.db.c.execute("reset role")
        self.db.c.execute("select set_config('request.jwt.claim.sub', '', false), set_config('request.jwt.claims', '', false)")
        self.db.c.execute("set role node_runner")
        return self.db

    def node_token(self, who):
        self.counter += 1
        code, user_code, token = f"dev{self.counter}-{uuid.uuid4().hex}", "ABCD-EF" + "23456789"[self.counter % 8] + "H", f"tok{self.counter}-{uuid.uuid4().hex}"
        self.node_runner().one("select node_device_begin(%s, %s, %s)", h(code), user_code, "PC")
        self.db.as_(who).one("select device_decide(%s, true)", user_code)
        self.node_runner().one("select node_device_exchange(%s, %s)", h(code), h(token))
        return token

    def world(self):
        """Alice with the compilations switch on: her AI token, a project with a saved request, its hash, and her computer's token."""
        self.switch_on(ALICE)
        _, a, _ = self.connect(ALICE)
        p = self.project_for(a)
        sha = self.save(a, p, REQ)
        return a, p, sha, self.node_token(ALICE)

    def rep(self, tok, pid, sha, state, sd=None, st=None, pc=None, **kw):
        """BUILDER's 11-argument report."""
        return self.node_runner().one("select node_compilation_report(%s::text, %s::uuid, %s::text, %s::text, %s::int, %s::int, %s::numeric, %s::text, %s::int, %s::int, %s::int)",
                                      h(tok), pid, sha, state, kw.get("matches"), kw.get("clips"), kw.get("film_seconds"), kw.get("error"), sd, st, pc)

    def rep8(self, tok, pid, sha, state):
        """The 8-argument report the node function deployed on 11-27 sends."""
        return self.node_runner().one("select node_compilation_report(%s::text, %s::uuid, %s::text, %s::text)", h(tok), pid, sha, state)

    def get(self, a, p):
        return self.runner().one(GET, h(a), p)

    def three(self, run):
        return tuple(run[k] for k in THREE)

    def assert_shape(self, run):
        self.assertEqual(set(run) - {"hits_confirmed"}, TEN | set(THREE), "the ten fields BUILDER's report has plus the three keys, always present (BUILDER 12-13: plus hits_confirmed once 20261213000200 is in)")

    def insert_run(self, who, p, sha, state, **cols):
        names = ["owner_id", "project_id", "request_sha256", "state", *cols]
        self.run_sql("insert into public.compilation_runs (%s) values (%s)" % (", ".join(names), ", ".join(["%s"] * len(names))), who, p, sha, state, *cols.values())

    def drop_checks(self):
        """Remove BUILDER's four table checks so a test can write what the table would never hold (to prove the READER does not trust the table)."""
        self.run_sql("alter table public.compilation_runs drop constraint compilation_runs_step_total_range, drop constraint compilation_runs_step_done_range, "
                     "drop constraint compilation_runs_percent_range, drop constraint compilation_runs_progress_only_running")

    def meta(self):
        return self.admin("select row(pg_get_function_arguments(p.oid), pg_get_function_result(p.oid), p.prosecdef, p.proconfig::text, pg_get_userbyid(p.proowner), p.proacl::text, p.provolatile, p.prolang, p.proargnames::text) "
                          "from pg_proc p where p.oid = %s::regprocedure", SIG)

    def defn(self):
        return self.admin("select pg_get_functiondef(%s::regprocedure)", SIG)

    # ------------------------------------------------------------------------------------------------------------ the combination itself
    def test_the_combination_has_builders_columns_and_his_11_argument_report(self):
        self.assertEqual(self.admin("select count(*) from information_schema.columns where table_schema = 'public' and table_name = 'compilation_runs' and column_name in ('step_done', 'step_total', 'percent')"), 3)
        self.assertIsNotNone(self.admin("select to_regprocedure('public.node_compilation_report(text,uuid,text,text,int,int,numeric,text,int,int,int)')"))
        self.assertIsNotNone(self.admin("select to_regprocedure('ryagram_private.compilations_on(uuid)')"))

    # ------------------------------------------------------------------------------------------------------------ (a) before the numbers are written
    def test_a_no_run_and_no_numbers_yet_answer_null_without_an_error(self):
        a, p, sha, tok = self.world()
        self.assertEqual(self.get(a, p)["run"], None, "a saved request and no run")
        self.rep8(tok, p, sha, "planning")                                           # the deployed node: no numbers
        run = self.get(a, p)["run"]
        self.assertEqual(run["state"], "planning")
        self.assert_shape(run)
        self.assertEqual(self.three(run), (None, None, None))
        self.assertIs(run["current"], True)

    def test_a_with_builders_columns_not_there_at_all_the_three_are_null_and_nothing_errors(self):
        a, p, sha, tok = self.world()
        self.rep8(tok, p, sha, "planning")
        self.run_sql(RB_BUILDER.read_text(encoding="utf-8"))                          # BUILDER's undo: the three columns are gone
        self.assertEqual(self.admin("select count(*) from information_schema.columns where table_schema = 'public' and table_name = 'compilation_runs' and column_name in ('step_done', 'step_total', 'percent')"), 0)
        run = self.get(a, p)["run"]
        self.assertIsNotNone(run, "the report is still shown: a missing column is a null, not 'no report'")
        self.assertEqual(run["state"], "planning")
        self.assert_shape(run)
        self.assertEqual(self.three(run), (None, None, None))
        self.assertEqual(self.get(a, p)["sha256"], sha)

    # ------------------------------------------------------------------------------------------------------------ (b) running states
    def test_b_a_running_build_comes_back_with_exactly_the_numbers_the_report_wrote_in_all_three_states(self):
        a, p, sha, tok = self.world()
        for state in ("planning", "matching", "building"):
            self.rep(tok, p, sha, state, 2, 3, 45)
            run = self.get(a, p)["run"]
            self.assertEqual(run["state"], state)
            self.assert_shape(run)
            self.assertEqual(self.three(run), (2, 3, 45), state)
            for k in THREE:
                self.assertIs(type(run[k]), int, "%s is a whole number, not text or a float (%s)" % (k, state))
        run = self.runner().one(GET, h(a), p)["run"]
        self.assertEqual(self.admin("select (step_done, step_total, percent)::text from public.compilation_runs order by id desc limit 1"), "(2,3,45)")
        self.rep(tok, p, sha, "building", 3, 4, 80)                                    # a heartbeat with newer numbers
        self.assertEqual(self.three(self.get(a, p)["run"]), (3, 4, 80))
        self.rep(tok, p, sha, "building", None, None, 90)                              # BUILDER: one set, percent alone replaces all three
        self.assertEqual(self.three(self.get(a, p)["run"]), (None, None, 90))
        self.assertEqual(self.admin("select count(*) from public.compilation_runs"), 1, "one run all along")

    def test_b_the_top_and_bottom_of_each_range_come_back_as_written(self):
        a, p, sha, tok = self.world()
        self.rep(tok, p, sha, "planning", 0, 0, 0)
        self.assertEqual(self.three(self.get(a, p)["run"]), (0, 0, 0))
        self.rep(tok, p, sha, "planning", 1000, 1000, 100)
        self.assertEqual(self.three(self.get(a, p)["run"]), (1000, 1000, 100))

    # ------------------------------------------------------------------------------------------------------------ (c) end states
    def test_c_done_failed_and_cancelled_show_none_and_a_new_build_shows_its_own(self):
        a, p, sha, tok = self.world()
        for end, kw in (("done", {"clips": 4}), ("failed", {"error": "crash"}), ("cancelled", {})):
            self.rep(tok, p, sha, "planning", 2, 3, 45)
            self.assertEqual(self.three(self.get(a, p)["run"]), (2, 3, 45), "before " + end)
            self.rep(tok, p, sha, end, **kw)
            run = self.get(a, p)["run"]
            self.assertEqual(run["state"], end)
            self.assert_shape(run)
            self.assertEqual(self.three(run), (None, None, None), end)
        self.assertEqual(self.admin("select count(*) from public.compilation_runs"), 3)

    def test_c_an_end_state_row_that_still_holds_numbers_shows_none_and_so_does_a_state_the_function_does_not_know(self):
        a, p, sha, tok = self.world()
        self.drop_checks()                                                             # the table's own check would refuse this row: remove it to prove the READER does not rely on it
        self.run_sql("alter table public.compilation_runs drop constraint compilation_runs_state_check")   # and the state list, for the states the function does not know
        for state in ("done", "failed", "cancelled", "stale", "paused"):
            self.run_sql("delete from public.compilation_runs")
            self.insert_run(ALICE, p, sha, state, step_done=2, step_total=3, percent=45)
            run = self.get(a, p)["run"]
            self.assertEqual(run["state"], state)
            self.assert_shape(run)
            self.assertEqual(self.three(run), (None, None, None), state)
        self.run_sql("delete from public.compilation_runs")
        self.insert_run(ALICE, p, sha, "matching", step_done=2, step_total=3, percent=45)
        self.assertEqual(self.three(self.get(a, p)["run"]), (2, 3, 45), "the control: the same numbers on a running row are shown")

    # ------------------------------------------------------------------------------------------------------------ (d) hostile values written into the row
    def hostile(self, cases, state="matching"):
        a, p, sha, tok = self.world()
        self.insert_run(ALICE, p, sha, state)
        for given, expected in cases:
            self.run_sql("update public.compilation_runs set step_done = %s, step_total = %s, percent = %s", *given)
            run = self.get(a, p)["run"]
            self.assert_shape(run)
            self.assertEqual(self.three(run), expected, "written %r" % (given,))
            for k in THREE:
                self.assertTrue(run[k] is None or type(run[k]) is int, "%s is null or a whole number, never text (written %r, got %r)" % (k, given, run[k]))

    def test_d_numbers_out_of_range_or_not_whole_come_back_null_never_clamped(self):
        D = Decimal
        self.run_sql("alter table public.compilation_runs drop constraint compilation_runs_step_total_range, drop constraint compilation_runs_step_done_range, "
                     "drop constraint compilation_runs_percent_range, drop constraint compilation_runs_progress_only_running")
        self.run_sql("alter table public.compilation_runs alter column step_done type numeric, alter column step_total type numeric, alter column percent type numeric")
        self.hostile([
            ((D(2), D(3), D(45)), (2, 3, 45)),                                         # the control
            ((D(0), D(0), D(0)), (0, 0, 0)),
            ((D(1000), D(1000), D(100)), (1000, 1000, 100)),
            ((D(2), D(3), D(101)), (2, 3, None)),                                      # percent 101: null, not 100
            ((D(2), D(3), D(100000)), (2, 3, None)),
            ((D(2), D(3), D(-1)), (2, 3, None)),
            ((D(4), D(3), D(45)), (None, 3, 45)),                                      # step_done above step_total: null, not 3
            ((D(2), None, D(45)), (None, None, 45)),                                   # step_done without step_total
            ((D(-1), D(3), D(45)), (None, 3, 45)),
            ((D(2), D(-3), D(45)), (None, None, 45)),
            ((D(2), D(1001), D(45)), (None, None, 45)),                                # step_total over 1000: null, not 1000
            ((D(10000), D(10000), D(45)), (None, None, 45)),
            ((D("2.5"), D(3), D(45)), (None, 3, 45)),                                  # fractions
            ((D(2), D("3.5"), D(45)), (None, None, 45)),
            ((D(2), D(3), D("45.5")), (2, 3, None)),
            ((D("100.0"), D("100.0"), D("45.0")), (None, None, None)),                 # a whole value written as numeric with a trailing .0 is not a plain whole number: null (strict; a real int column never holds this)
            ((None, None, None), (None, None, None)),
        ])

    def test_d_text_in_the_columns_comes_back_null_never_text(self):
        self.run_sql("alter table public.compilation_runs drop constraint compilation_runs_step_total_range, drop constraint compilation_runs_step_done_range, "
                     "drop constraint compilation_runs_percent_range, drop constraint compilation_runs_progress_only_running")
        self.run_sql("alter table public.compilation_runs alter column step_done type text, alter column step_total type text, alter column percent type text")
        self.hostile([
            (("2", "3", "45"), (None, None, None)),                                    # text that looks like a number is still text: null
            (("two", "three", "forty"), (None, None, None)),
            (("C:/secret/film.mp4", "/etc/passwd", "holiday.mp4"), (None, None, None)),
            (("", "", ""), (None, None, None)),
            (("2", "3", None), (None, None, None)),
            ((None, None, "45"), (None, None, None)),
            (("1e2", "1e3", "1e1"), (None, None, None)),
            (("true", "true", "true"), (None, None, None)),
        ])

    def test_d_hostile_values_on_every_running_state_and_the_control_on_the_real_columns(self):
        # one world, three states: the same hostile row under each running state is null; the real int columns hold only legal values, so the hostile row is the text one
        a, p, sha, tok = self.world()
        self.drop_checks()
        self.run_sql("alter table public.compilation_runs alter column step_done type text, alter column step_total type text, alter column percent type text")
        for state in ("planning", "matching", "building"):
            self.run_sql("delete from public.compilation_runs")
            self.insert_run(ALICE, p, sha, state, step_done="2", step_total="3", percent="45")
            self.assertEqual(self.three(self.get(a, p)["run"]), (None, None, None), state)

    # ------------------------------------------------------------------------------------------------------------ the gate and the owner are unchanged
    def test_the_gate_and_the_owner_rules_still_hold_with_numbers_present(self):
        a, p, sha, tok = self.world()
        self.rep(tok, p, sha, "planning", 2, 3, 45)
        _, b, _ = self.connect(BOB)                                                    # Bob: no switch
        pb = self.project_for(b)
        err = self.fails(GET, h(b), pb, code="42501")
        self.assertIn(CLOSED, str(err))
        self.switch_on(BOB)
        self.assertIsNone(self.get(b, p), "someone else's project looks absent, numbers or not")
        self.assertEqual(self.get(b, pb), {"request": None, "sha256": None, "updated_at": None, "run": None})
        self.assertEqual(self.three(self.get(a, p)["run"]), (2, 3, 45))
        self.insert_run(BOB, p, sha, "building", step_done=1, step_total=2, percent=50)   # a row filed under another owner is never shown
        self.assertEqual(self.get(a, p)["run"]["state"], "planning")
        self.fails(GET, "0" * 64, p)                                                   # an invalid token is refused

    # ------------------------------------------------------------------------------------------------------------ (e) signature, definer, search path, grants
    def test_e_signature_security_definer_search_path_and_grants_are_those_of_000400(self):
        self.assertEqual(self.admin("select pg_get_function_arguments(%s::regprocedure)", SIG), "p_token_hash text, p_project uuid")
        self.assertEqual(self.admin("select pg_get_function_result(%s::regprocedure)", SIG), "jsonb")
        self.assertTrue(self.admin("select prosecdef from pg_proc where oid = %s::regprocedure", SIG))
        self.assertEqual(self.admin("select proconfig::text from pg_proc where oid = %s::regprocedure", SIG), '{"search_path=\\"\\""}')
        self.assertTrue(self.admin("select has_function_privilege('connect_runner', %s, 'execute')", SIG))
        for role in ("authenticated", "anon", "service_role", "node_runner"):
            self.assertFalse(self.admin("select has_function_privilege(%s, %s, 'execute')", role, SIG), role)
        self.assertFalse(self.admin("select exists (select 1 from pg_proc p, aclexplode(coalesce(p.proacl, acldefault('f', p.proowner))) x where p.oid = %s::regprocedure and x.grantee = 0 and x.privilege_type = 'EXECUTE')", SIG), "not the public")
        self.assertEqual(self.admin("select count(*) from pg_proc where proname = 'connect_compilation_get'"), 1, "one function, no second overload")
        for who in (ALICE, "anon"):
            with self.assertRaises(psycopg.Error, msg=who):
                self.db.as_(who).one("select public.connect_compilation_get(%s, %s)", "0" * 64, "00000000-0000-4000-8000-000000000009")
        # and the whole metadata (arguments, result, definer, config, owner, grants, volatility, language, argument names) is the same after the rollback puts 000400 back
        new = self.meta()
        self.run_sql(RB.read_text(encoding="utf-8"))
        self.assertEqual(self.meta(), new, "000400's function has exactly the same signature, definer, search path, owner, grants and volatility")

    # ------------------------------------------------------------------------------------------------------------ (f) the rollback
    def reference_000400(self):
        """The function exactly as 20261127000400's OWN text makes it: drop the function and run that file's create statement and its revoke/grant lines."""
        sql = MIG400.read_text(encoding="utf-8").replace("\r\n", "\n")
        create = re.search(r"create function public\.connect_compilation_get.*?end \$\$;", sql, re.S).group(0)
        grants = re.findall(r"^(?:revoke|grant) execute on function public\.connect_compilation_get\(text, uuid\)[^;]*;", sql, re.M)
        self.assertEqual(len(grants), 2)
        self.run_sql("drop function " + SIG)
        self.run_sql(create)
        for g in grants:
            self.run_sql(g)
        return create

    def test_f_the_rollback_restores_the_exact_000400_function_and_the_three_keys_disappear(self):
        a, p, sha, tok = self.world()
        self.rep(tok, p, sha, "planning")
        self.rep(tok, p, sha, "matching", 2, 3, 45)
        new_def, new_meta = self.defn(), self.meta()
        self.assertEqual(self.three(self.get(a, p)["run"]), (2, 3, 45))
        self.run_sql(RB.read_text(encoding="utf-8"))
        rb_def, rb_meta = self.defn(), self.meta()
        self.assertNotEqual(rb_def, new_def, "the rollback changed something")
        run = self.get(a, p)["run"]
        self.assertEqual(set(run), TEN, "the three keys are gone")
        self.assertEqual(run["state"], "matching")
        create = self.reference_000400()                                               # a database built from 000400's own text
        ref_def, ref_meta = self.defn(), self.meta()
        self.assertEqual(rb_def, ref_def, "pg_get_functiondef after the rollback equals pg_get_functiondef of 000400's own create statement, byte for byte")
        self.assertEqual(rb_meta, ref_meta, "and its grants, definer, config, owner")
        body = lambda t: re.search(r"create (?:or replace )?function public\.connect_compilation_get.*?end \$\$;", t.replace("\r\n", "\n"), re.S).group(0).replace("create or replace function", "create function")
        self.assertEqual(body(RB.read_text(encoding="utf-8")), create, "the rollback's text is 000400's text (create or replace aside)")
        # now the migration puts it back, from the 000400 state
        self.run_sql(MIG.read_text(encoding="utf-8"))
        self.assertEqual(self.defn(), new_def, "000400 then 000200 gives the same function as the template did")
        self.assertEqual(self.meta(), new_meta)
        self.assertEqual(self.three(self.get(a, p)["run"]), (2, 3, 45))

    def test_f_the_rollback_twice_is_harmless(self):
        a, p, sha, tok = self.world()
        self.run_sql(RB.read_text(encoding="utf-8"))
        first = self.defn()
        self.run_sql(RB.read_text(encoding="utf-8"))
        self.assertEqual(self.defn(), first)

    # ------------------------------------------------------------------------------------------------------------ (g) live step 86
    def step(self, path=STEP86):
        return self.db.as_(None).c.execute(path.read_text(encoding="utf-8")).fetchall()

    def test_g_step_86_has_nine_rows_all_true_after_the_migration(self):
        rows = self.step()
        self.assertEqual(len(rows), 9)
        self.assertTrue(all(ok for _, ok in rows), [(n[:60], ok) for n, ok in rows if not ok])
        self.assertTrue(all(ok is True for _, ok in rows), "true, not null")

    def test_g_before_builders_migration_only_the_columns_row_is_false(self):
        self.run_sql(RB_BUILDER.read_text(encoding="utf-8"))
        rows = self.step()
        self.assertEqual(len(rows), 9)
        self.assertEqual([i for i, (_, ok) in enumerate(rows, 1) if not ok], [2], rows)
        self.assertIn("BUILDER", rows[1][0])

    def test_g_before_this_migration_the_function_rows_are_false_and_nothing_errors(self):
        self.run_sql(RB.read_text(encoding="utf-8"))
        rows = self.step()
        self.assertEqual(len(rows), 9)
        false = [i for i, (_, ok) in enumerate(rows, 1) if not ok]
        self.assertEqual(false, [6, 7, 8], (false, rows))                              # the three rows that read the new function text; the signature, gate, definer and grant rows are 000400's and stay true
        self.run_sql(MIG.read_text(encoding="utf-8"))
        self.assertTrue(all(ok for _, ok in self.step()))

    def test_g_step_86_is_read_only(self):
        a, p, sha, tok = self.world()
        self.rep(tok, p, sha, "planning", 2, 3, 45)
        before = self.admin("select (select count(*) from public.compilation_runs) || '/' || (select count(*) from public.compilation_requests) || '/' || (select md5(string_agg(prosrc, '') ) from pg_proc where pronamespace in ('public'::regnamespace, 'ryagram_private'::regnamespace))")
        self.step()
        self.assertEqual(self.admin("select (select count(*) from public.compilation_runs) || '/' || (select count(*) from public.compilation_requests) || '/' || (select md5(string_agg(prosrc, '') ) from pg_proc where pronamespace in ('public'::regnamespace, 'ryagram_private'::regnamespace))"), before)

    # ------------------------------------------------------------------------------------------------------------ (h) applied twice
    def test_h_the_migration_applied_twice_is_safe_and_leaves_the_same_function(self):
        a, p, sha, tok = self.world()
        self.rep(tok, p, sha, "planning")
        self.rep(tok, p, sha, "building", 2, 3, 45)
        d0, m0 = self.defn(), self.meta()
        n0 = self.admin("select count(*) from pg_proc where proname = 'connect_compilation_get'")
        self.run_sql(MIG.read_text(encoding="utf-8"))                                  # the second application (the template already applied it once)
        self.run_sql(MIG.read_text(encoding="utf-8"))                                  # and a third
        self.assertEqual(self.defn(), d0)
        self.assertEqual(self.meta(), m0)
        self.assertEqual(self.admin("select count(*) from pg_proc where proname = 'connect_compilation_get'"), n0)
        self.assertEqual(self.three(self.get(a, p)["run"]), (2, 3, 45))
        self.assertTrue(all(ok for _, ok in self.step()))
        self.assertEqual(self.admin("select count(*) from public.compilation_runs"), 1, "applying it touched no row")


if __name__ == "__main__":
    unittest.main()
