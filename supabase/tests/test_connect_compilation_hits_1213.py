"""HITS CONFIRMED through the connector's read (migrations/20261213000200, NOT APPLIED; connect_compilation_get) on a local disposable Postgres. BUILDER 2026-12-13.
A real AI token and the real function, with CONNECT's own helpers from test_connect_compilation_progress. Run: <pgvenv>/Scripts/python -m unittest supabase/tests/test_connect_compilation_hits_1213.py -v
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_compilation_requests as tcr  # noqa: E402
import test_connect_compilation_progress as tcp  # noqa: E402
from test_connect import setUpModule  # noqa: E402,F401  (setUpModule is what unittest calls)


class ConnectorHits(core.Base):
    setUp = tcr.CompilationRequests.setUp           # NOT CONNECT's setUp: that one undoes this file to test 000200 as written
    runner, app, register, connect, fails = (tcp.ConnectCompilationProgress.runner, tcp.ConnectCompilationProgress.app, tcp.ConnectCompilationProgress.register,
                                             tcp.ConnectCompilationProgress.connect, tcp.ConnectCompilationProgress.fails)
    admin, project_for, save = tcr.CompilationRequests.admin, tcr.CompilationRequests.project_for, tcr.CompilationRequests.save
    open_accounts, run_sql, switch_on, node_runner, node_token, world, rep, get = (tcp.ConnectCompilationProgress.open_accounts, tcp.ConnectCompilationProgress.run_sql,
        tcp.ConnectCompilationProgress.switch_on, tcp.ConnectCompilationProgress.node_runner, tcp.ConnectCompilationProgress.node_token,
        tcp.ConnectCompilationProgress.world, tcp.ConnectCompilationProgress.rep, tcp.ConnectCompilationProgress.get)

    def rep12(self, tok, pid, sha, state, hits, **kw):
        return self.node_runner().one("select node_compilation_report(%s::text, %s::uuid, %s::text, %s::text, %s::int, %s::int, %s::numeric, %s::text, %s::int, %s::int, %s::int, %s::boolean)",
                                      tcp.h(tok), pid, sha, state, kw.get("matches"), kw.get("clips"), kw.get("film_seconds"), kw.get("error"), None, None, None, hits)

    def test_done_with_a_yes_reaches_the_connector_and_running_says_null(self):
        a, p, sha, tok = self.world()
        self.rep(tok, p, sha, "planning")
        run = self.get(a, p)["run"]
        self.assertIn("hits_confirmed", run)
        self.assertIsNone(run["hits_confirmed"], "running: the key is there and null")
        self.rep12(tok, p, sha, "done", True, matches=17, clips=17, film_seconds=40)
        run = self.get(a, p)["run"]
        self.assertEqual((run["state"], run["hits_confirmed"], run["matches"]), ("done", True, 17))

    def test_false_stays_false_not_null(self):
        a, p, sha, tok = self.world()
        self.rep(tok, p, sha, "planning")
        self.rep12(tok, p, sha, "done", False, clips=1)
        self.assertIs(self.get(a, p)["run"]["hits_confirmed"], False)

    def test_a_done_run_never_reported_says_null(self):
        a, p, sha, tok = self.world()
        self.rep(tok, p, sha, "planning")
        self.rep(tok, p, sha, "done", clips=1)
        self.assertIsNone(self.get(a, p)["run"]["hits_confirmed"])

    def test_a_forged_value_on_a_row_is_never_passed_on(self):
        a, p, sha, tok = self.world()
        self.rep(tok, p, sha, "planning")
        self.rep12(tok, p, sha, "done", True, clips=1)
        self.run_sql("alter table public.compilation_runs drop constraint compilation_runs_hits_only_done")
        self.run_sql("update public.compilation_runs set state = 'building', hits_confirmed = true where project_id = %s", p)
        self.assertIsNone(self.get(a, p)["run"]["hits_confirmed"], "a yes on a run that is not done is never shown")
        self.run_sql("alter table public.compilation_runs alter column hits_confirmed type text using 'yes'")
        self.run_sql("update public.compilation_runs set state = 'done' where project_id = %s", p)
        self.assertIsNone(self.get(a, p)["run"]["hits_confirmed"], "text is not a yes")


if __name__ == "__main__":
    unittest.main()
