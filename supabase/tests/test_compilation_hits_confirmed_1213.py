"""HITS CONFIRMED (migrations/20261213000200_compilation_hits_confirmed.sql, NOT APPLIED) on a local disposable Postgres with every migration. BUILDER 2026-12-13.
Run from the repo root with TEMP/TMP on D:: <pgvenv>/Scripts/python -m unittest supabase/tests/test_compilation_hits_confirmed_1213.py -v

What it proves, each with the opposite case beside it
  * the 12-argument report with done keeps a real true or false on that run; the page (my_compilation_get) and the connector (connect_compilation_get) read it back
  * not sent (the 8- and 11-argument reports, or null) leaves it null; both reads then say null, and the key is always there
  * any state but done with a yes or no is refused in words and changes nothing; the table itself refuses a yes or no on a run that is not done, whoever writes it
  * the new form is the node login's only; the rollback puts both reads back exactly as 20261128000100 and 000200 wrote them and drops the form and the column; apply, undo, apply works
"""
import sys
import unittest
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_compilations_for_everyone as comp  # noqa: E402

OTHER = core.OTHER
MIG = core.ROOT / "migrations" / "20261213000200_compilation_hits_confirmed.sql"
RB = core.ROOT / "rollbacks" / "20261213000200_compilation_hits_confirmed_rollback.sql"
setUpModule = comp.setUpModule


class Hits(comp.Compilations):
    def go(self):
        self.switch_on(OTHER)
        tok = self.sign_in(OTHER)
        pid = self.project()
        sha = self.put(pid)
        return tok, pid, sha

    def rep12(self, token, pid, sha, state, hits, **kw):
        return self.runner().one("select node_compilation_report(%s::text, %s::uuid, %s::text, %s::text, %s::int, %s::int, %s::numeric, %s::text, %s::int, %s::int, %s::int, %s::boolean)",
                                 comp.h(token), pid, sha, state, kw.get("matches"), kw.get("clips"), kw.get("film_seconds"), kw.get("error"), None, None, None, hits)

    def col(self, run_id):
        return self.admin("select hits_confirmed from public.compilation_runs where id = %s", run_id)

    def page(self, pid):
        return self.db.as_(OTHER).one("select my_compilation_get(%s)", pid)["run"]

    def test_the_column_is_one_nullable_boolean(self):
        r = self.d().execute("select data_type, is_nullable from information_schema.columns where table_schema = 'public' and table_name = 'compilation_runs' and column_name = 'hits_confirmed'").fetchone()
        self.assertEqual(r, ("boolean", "YES"))

    def test_done_with_a_yes_or_no_is_kept_and_read_back_by_the_page(self):
        for yes in (True, False):
            tok, pid, sha = self.go()
            rid = self.report(tok, pid, sha, "planning")
            self.assertEqual(self.rep12(tok, pid, sha, "done", yes, matches=17, clips=17, film_seconds=40), rid)
            self.assertIs(self.col(rid), yes)
            run = self.page(pid)
            self.assertEqual((run["state"], run["hits_confirmed"], run["clips"]), ("done", yes, 17))
            self.tearDown(); self.setUp()

    def test_not_sent_leaves_it_null_and_the_key_is_there(self):
        tok, pid, sha = self.go()
        rid = self.report(tok, pid, sha, "planning")
        self.report(tok, pid, sha, "done", clips=2)
        self.assertIsNone(self.col(rid))
        run = self.page(pid)
        self.assertIn("hits_confirmed", run)
        self.assertIsNone(run["hits_confirmed"])
        tok2, pid2, sha2 = tok, self.project(title="q"), None
        sha2 = self.put(pid2)
        rid2 = self.report(tok2, pid2, sha2, "planning")
        self.assertEqual(self.rep12(tok2, pid2, sha2, "done", None, clips=1), rid2, "the 12-argument form with null is a plain done")
        self.assertIsNone(self.col(rid2))

    def test_any_state_but_done_is_refused_in_words_and_changes_nothing(self):
        tok, pid, sha = self.go()
        rid = self.report(tok, pid, sha, "planning")
        for state, err in (("planning", None), ("matching", None), ("building", None), ("failed", "crash"), ("cancelled", None)):
            with self.assertRaises(psycopg.Error) as cm:
                self.rep12(tok, pid, sha, state, True, error=err)
            self.assertEqual(cm.exception.sqlstate, "22023", state)
            self.assertEqual(cm.exception.diag.message_primary, "Whether every hit is confirmed is only sent with done.")
            self.db.c.execute("rollback") if self.db.c.info.transaction_status == psycopg.pq.TransactionStatus.INERROR else None
        self.assertEqual(self.admin("select state from public.compilation_runs where id = %s", rid), "planning", "nothing moved")
        self.assertIsNone(self.col(rid))

    def test_the_table_refuses_a_yes_or_no_on_a_run_that_is_not_done(self):
        tok, pid, sha = self.go()
        rid = self.report(tok, pid, sha, "planning")
        with self.assertRaises(psycopg.errors.CheckViolation):
            self.d().execute("update public.compilation_runs set hits_confirmed = true where id = %s", (rid,))

    def test_the_new_form_is_the_node_login_only(self):
        sig = "public.node_compilation_report(text, uuid, text, text, int, int, numeric, text, int, int, int, boolean)"
        for role, can in (("node_runner", True), ("anon", False), ("authenticated", False), ("service_role", False)):
            self.assertEqual(self.admin("select has_function_privilege(%s, %s, 'execute')", role, sig), can, role)

    def test_the_rollback_puts_both_reads_back_as_they_were_and_apply_undo_apply_works(self):
        sigs = ("public.my_compilation_get(uuid)", "public.connect_compilation_get(text, uuid)")
        src = lambda: tuple(self.admin("select prosrc from pg_proc where oid = to_regprocedure(%s)", s) for s in sigs)
        self.d().execute(RB.read_text(encoding="utf-8"))
        before = src()                                  # the two reads as 20261128000100 and 000200 left them (after the gate, like every file)
        self.assertTrue(all("hits" not in b for b in before), "no hits in the reads without this file")
        self.assertIsNone(self.admin("select to_regprocedure('public.node_compilation_report(text, uuid, text, text, int, int, numeric, text, int, int, int, boolean)')"))
        self.assertFalse(self.admin("select exists (select 1 from information_schema.columns where table_schema = 'public' and table_name = 'compilation_runs' and column_name = 'hits_confirmed')"))
        self.assertTrue(self.admin("select to_regprocedure('public.node_compilation_report(text, uuid, text, text, int, int, numeric, text, int, int, int)') is not null"), "the 11-argument form is untouched")
        self.d().execute(MIG.read_text(encoding="utf-8"))
        self.assertTrue(all("hits_confirmed" in a for a in src()), "applied: both reads name it")
        self.d().execute(RB.read_text(encoding="utf-8"))
        self.assertEqual(src(), before, "undo puts both reads back exactly")
        self.d().execute(MIG.read_text(encoding="utf-8"))
        self.assertTrue(self.admin("select to_regprocedure('public.node_compilation_report(text, uuid, text, text, int, int, numeric, text, int, int, int, boolean)') is not null"))


if __name__ == "__main__":
    unittest.main()
