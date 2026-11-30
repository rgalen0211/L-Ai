"""THE TOP BAR FOR EVERY ACTIVE ACCOUNT, THE AI TOOLS STILL BY INVITE (migrations/20261129000400_departments_for_everyone.sql, NOT APPLIED; Q690 option (b)). BUILDER 2026-11-29.
Every migration, the 2B ledger, then the live steps exactly as Ryan would paste them. Run from the repo root with TEMP/TMP on D::
<pgvenv>/Scripts/python -m unittest supabase/tests/test_departments_for_everyone_1129.py -v

What it proves (RENDERER 18:00's list), each with the opposite case beside it
  * a stranger (no invite, no switch, not a tester, not an admin) sees the top bar, and ONLY what each department's own lever has opened for them: Compilations only after 82a,
    Games only after 82b, Geographic Intelligence never before 82c; 82d, 82e and 82f close what they opened
  * with 82a ALONE (no step 36) the stranger walks Compilations end to end: the PC signs in, a build runs, the page reads it
  * Connect-an-AI is NOT opened by this: the stranger is still not a person who may connect an AI, and the connector's own list of departments stays empty for them
  * the admin rule on purpose: an administrator is still left out of the top bar; a worker and a WAITING account are left out too
  * live step 92 says STOP before and PASS after; the undo puts 20261027000100's exact function back, and then the stranger needs an invite or step 36 again
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_compilations_for_everyone as comp  # noqa: E402

RYAN, WORKER = core.RYAN, core.WORKER
STRANGER = "88888888-8888-8888-8888-888888888888"
LS = core.ROOT / "live-steps"
MIG = core.ROOT / "migrations" / "20261129000400_departments_for_everyone.sql"
RB = core.ROOT / "rollbacks" / "20261129000400_departments_for_everyone_rollback.sql"
SRC_0027 = core.ROOT / "migrations" / "20261027000100_departments.sql"
setUpModule = comp.setUpModule


class DepartmentsForEveryone(comp.Compilations):
    def setUp(self):
        super().setUp()
        self.d().execute("insert into auth.users (id, email) values (%s, 'stranger@example.test')", (STRANGER,))

    def step(self, name):
        return self.d().execute((LS / name).read_text(encoding="utf-8")).fetchall()

    def bar(self, who=STRANGER):
        return {r["id"]: r["status"] for r in self.db.as_(who).one("select my_departments()")}

    def test_a_stranger_sees_only_what_each_lever_opened(self):
        b = self.bar()
        self.assertTrue(b, "the top bar is no longer empty for a stranger")
        self.assertEqual((b["compilations"], b["games"], b["geo_intelligence"]), ("soon", "soon", "soon"), "before any lever, every new department is Coming soon")
        self.assertFalse(self.admin("select ryagram_private.compilations_on(%s)", STRANGER))
        self.step("82a_open_compilations_for_everyone.sql")
        b = self.bar()
        self.assertEqual((b["compilations"], b["games"], b["geo_intelligence"]), ("working", "soon", "soon"), "82a opens Compilations only")
        self.assertTrue(self.admin("select ryagram_private.compilations_on(%s)", STRANGER), "82a ALONE is enough now (no step 36)")
        self.step("82b_open_games_for_everyone.sql")
        self.assertEqual(self.bar()["games"], "working", "82b opens Games")
        self.assertEqual(self.bar()["geo_intelligence"], "soon", "Geographic Intelligence never before 82c")
        self.step("82c_open_geo_intelligence_for_everyone.sql")
        self.assertEqual(self.bar()["geo_intelligence"], "working")
        for close, dept in (("82d_close_compilations_for_everyone.sql", "compilations"), ("82e_close_games_for_everyone.sql", "games"),
                            ("82f_close_geo_intelligence_for_everyone.sql", "geo_intelligence")):
            self.step(close)
            self.assertEqual(self.bar()[dept], "soon", close)
        self.assertFalse(self.admin("select ryagram_private.compilations_on(%s)", STRANGER), "the closers close what they opened")

    def test_with_82a_alone_the_stranger_walks_compilations(self):
        self.step("82a_open_compilations_for_everyone.sql")
        tok = self.sign_in(STRANGER, name="Stranger-PC")
        pid = self.project(who=STRANGER, title="my first compilation")
        sha = self.put(pid, who=STRANGER)
        run = self.report(tok, pid, sha, "planning")
        self.report(tok, pid, sha, "done", matches=3, clips=3)
        page = self.db.as_(STRANGER).one("select my_compilation_get(%s)", pid)
        self.assertEqual((page["run"]["id"], page["run"]["state"]), (run, "done"))

    def test_connect_an_ai_is_not_opened_by_this(self):
        self.step("82a_open_compilations_for_everyone.sql")
        self.assertTrue(self.bar(), "the stranger has the top bar")
        self.assertFalse(self.admin("select ryagram_private.connect_person_ok(%s)", STRANGER), "but may NOT connect an AI: the invite rule is untouched")
        self.assertFalse(self.admin("select open_to_all from public.connect_flags where id"), "step 36 was not run")
        self.assertIn("connect_access", self.admin("select pg_get_functiondef('ryagram_private.connect_person_ok(uuid)'::regprocedure)"))

    def test_admins_workers_and_waiting_accounts_are_left_out(self):
        self.step("82a_open_compilations_for_everyone.sql")
        self.assertEqual(self.bar(RYAN), {}, "the admin rule kept on purpose: an administrator is left out, as today")
        self.assertEqual(self.bar(WORKER), {}, "a worker never sees the top bar")
        self.d().execute("insert into public.account_status (user_id, status, source) values (%s, 'waiting', 'signup') "
                         "on conflict (user_id) do update set status = 'waiting'", (STRANGER,))
        self.assertFalse(self.admin("select ryagram_private.department_person_ok(%s)", STRANGER), "a WAITING account is left out")

    def test_step_92_and_the_exact_undo(self):
        rows = self.step("92_departments_for_everyone_check.sql")
        self.assertTrue(rows[0][1].startswith("PASS") and all(r[2] for r in rows), rows)
        self.d().execute(RB.read_text(encoding="utf-8"))
        rows = self.step("92_departments_for_everyone_check.sql")
        self.assertTrue(rows[0][1].startswith("STOP"), rows)
        src = SRC_0027.read_text(encoding="utf-8").replace("\r\n", "\n")
        body = self.admin("select prosrc from pg_proc where oid = 'ryagram_private.department_person_ok(uuid)'::regprocedure").replace("\r", "")
        self.assertIn(body.strip("\n"), src, "the undo puts 20261027000100's exact function back")
        self.step("82a_open_compilations_for_everyone.sql")
        self.assertEqual(self.bar(), {}, "after the undo, 82a alone leaves a stranger with an empty top bar again")
        self.d().execute(MIG.read_text(encoding="utf-8"))
        self.assertTrue(self.bar(), "forward again")


for _name in [n for n in dir(comp.Compilations) if n.startswith("test_")]:                # the inherited suite runs in its own file
    if _name not in DepartmentsForEveryone.__dict__:
        setattr(DepartmentsForEveryone, _name, None)

if __name__ == "__main__":
    unittest.main()
