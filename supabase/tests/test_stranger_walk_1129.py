"""A STRANGER'S EMPTY ACCOUNT, END TO END, ON THE SERVER (BUILDER 2026-11-29; the "test that starts from a stranger's empty account" owed in BUILDER-RELEASE-ROWS-1127 row 1).
Every migration, the 2B ledger, then live step 82a (Compilations open for everyone) exactly as Ryan would paste it. Run from the repo root with TEMP/TMP on D::
<pgvenv>/Scripts/python -m unittest supabase/tests/test_stranger_walk_1129.py -v

The stranger: a brand-new auth user with NO invite row, NO per-account switch, NO tester flag, NOT an admin. What it proves:
  * FOUND 11-29, FOR RYAN: 82a ALONE DOES NOT OPEN COMPILATIONS TO A STRANGER. compilations_on follows the top bar (ryagram_private.departments_for), and the top bar shows
    departments only to an account that may connect an AI (connect_person_ok: an invite in connect_access, OR Connect-an-AI open to all, live step 36). So opening Compilations
    to strangers needs 82a AND 36 (or a change that splits the top bar from the AI invite); 36 alone, without 82a, does not open it either
  * before both, the stranger cannot sign a computer in for compilations, and the refusal is in words; after both it can
  * the stranger saves a request for their own project, the computer reports planning -> matching (with progress) -> building -> done, and the page reads the run and its id
  * the stranger sends Beta feedback about THAT run from the site and from the computer, and reads their own two rows; another person cannot read them or rate the run
  * the whole walk writes NO credit ledger row; 82d (close again) puts the stranger back where they started
"""
import json
import sys
import unittest
import uuid
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_compilations_for_everyone as comp  # noqa: E402

STRANGER = "88888888-8888-8888-8888-888888888888"
OTHER = core.OTHER
STEP_82A = core.ROOT / "live-steps" / "82a_open_compilations_for_everyone.sql"
STEP_82D = core.ROOT / "live-steps" / "82d_close_compilations_for_everyone.sql"
STEP_36 = core.ROOT / "live-steps" / "36_connect_open_ON.sql"          # Connect-an-AI open to every signed-up account
STEP_37 = core.ROOT / "live-steps" / "37_connect_open_OFF.sql"
setUpModule = comp.setUpModule


class StrangerWalk(comp.Compilations):
    def setUp(self):
        super().setUp()
        self.d().execute("insert into auth.users (id, email) values (%s, 'stranger@example.test')", (STRANGER,))
        rb = core.ROOT / "rollbacks" / "20261129000400_departments_for_everyone_rollback.sql"   # this walk proves the world BEFORE 20261129000400 (option (b)): undo it first
        if rb.exists() and "connect_person_ok" not in self.admin("select pg_get_functiondef('ryagram_private.department_person_ok(uuid)'::regprocedure)"):
            self.d().execute(rb.read_text(encoding="utf-8"))
        # the stranger has NO connect_access invite, NO account_settings switch, NO local_compute tester flag and is not in app_admins

    def open_for_everyone(self):
        return self.d().execute(STEP_82A.read_text(encoding="utf-8")).fetchall()

    def test_a_stranger_walks_compilations_from_an_empty_account(self):
        ledger = self.ledger_rows()
        facts = self.d().execute("select (select count(*) from public.connect_access where user_id = %s), (select count(*) from public.account_settings where owner_id = %s), "
                                 "(select count(*) from public.app_admins where user_id = %s)", (STRANGER, STRANGER, STRANGER)).fetchone()
        self.assertEqual(facts, (0, 0, 0), "a true stranger: no invite, no switch, not an admin")
        # before 82a: no computer sign-in for compilations
        self.n += 1
        code, user_code = f"dev{self.n}-{uuid.uuid4().hex}", "ABCD-EF" + "23456789"[self.n % 8] + "H"
        self.runner().one("select node_device_begin(%s, %s, %s)", comp.h(code), user_code, "Stranger-PC")
        with self.assertRaises(psycopg.Error) as cm:
            self.db.as_(STRANGER).one("select device_decide(%s, true)", user_code)
        self.assertTrue(cm.exception.diag.message_primary, "refused in words")
        before_words = cm.exception.diag.message_primary
        # Ryan pastes 82a ALONE: still off for a stranger (the finding)
        self.open_for_everyone()
        self.assertFalse(self.admin("select ryagram_private.compilations_on(%s)", STRANGER),
                         "FOUND: after 82a alone a stranger still has no Compilations (the top bar needs an AI invite or step 36)")
        self.assertEqual(self.db.as_(STRANGER).one("select my_departments()"), [], "the stranger's top bar is empty")
        # 36 alone (82d undoes 82a first) does not open it either
        self.d().execute(STEP_82D.read_text(encoding="utf-8"))
        self.d().execute(STEP_36.read_text(encoding="utf-8"))
        self.assertFalse(self.admin("select ryagram_private.compilations_on(%s)", STRANGER), "36 alone shows the bar, but Compilations stays Coming soon")
        # 82a AND 36: open
        self.open_for_everyone()
        self.assertTrue(self.admin("select ryagram_private.compilations_on(%s)", STRANGER),
                        "after 82a AND 36, compilations are on for an account with no invite and no switch")
        tok = self.sign_in(STRANGER, name="Stranger-PC")
        pid = self.project(who=STRANGER, title="my first compilation")
        sha = self.put(pid, who=STRANGER)
        run = self.report(tok, pid, sha, "planning")
        self.assertEqual(self.runner().one("select node_compilation_report(%s::text, %s::uuid, %s::text, %s::text, %s::int, %s::int, %s::numeric, %s::text, %s::int, %s::int, %s::int)",
                                           comp.h(tok), pid, sha, "matching", None, None, None, None, 2, 5, 40), run)
        self.report(tok, pid, sha, "building", matches=6)
        self.report(tok, pid, sha, "done", matches=6, clips=6, film_seconds=41.5)
        page = self.db.as_(STRANGER).one("select my_compilation_get(%s)", pid)
        self.assertEqual((page["run"]["id"], page["run"]["state"], page["run"]["clips"]), (run, "done", 6), "the page reads the run and its id")
        # Beta feedback about that run, from the site and from the computer
        site = self.db.as_(STRANGER).one("select my_beta_feedback_add('compilations', 'compilation_run', %s, 'worked', 'The film came out well.')", str(run))
        app = self.runner().one("select node_beta_feedback(%s, 'compilations_app', 'none', null, 'too_slow', null)", comp.h(tok))
        self.assertEqual((site["saved"], app["saved"]), (True, True))
        mine = self.db.as_(STRANGER).one("select my_beta_feedback_list()")
        self.assertEqual(sorted(r["part"] for r in mine), ["compilations", "compilations_app"])
        self.assertEqual(self.db.as_(OTHER).one("select my_beta_feedback_list()"), [], "another person reads none of them")
        with self.assertRaises(psycopg.Error) as cm2:
            self.db.as_(OTHER).one("select my_beta_feedback_add('compilations', 'compilation_run', %s, 'broke', null)", str(run))
        self.assertEqual(cm2.exception.diag.message_primary, "That build is not one of yours.")
        self.assertEqual(self.ledger_rows(), ledger, "the whole walk writes no credit ledger row")
        # 82d closes it again (36 can stay on for Connect-an-AI): a new computer sign-in is refused as before
        self.d().execute(STEP_82D.read_text(encoding="utf-8"))
        self.assertFalse(self.admin("select ryagram_private.compilations_on(%s)", STRANGER), "82d puts the stranger back where they started")
        self.n += 1
        code2, user_code2 = f"dev{self.n}-{uuid.uuid4().hex}", "ABCD-EF" + "23456789"[self.n % 8] + "J"
        self.runner().one("select node_device_begin(%s, %s, %s)", comp.h(code2), user_code2, "Stranger-PC-2")
        with self.assertRaises(psycopg.Error) as cm3:
            self.db.as_(STRANGER).one("select device_decide(%s, true)", user_code2)
        self.assertEqual(cm3.exception.diag.message_primary, before_words, "the same words as before 82a")


for _name in [n for n in dir(comp.Compilations) if n.startswith("test_")]:                # the inherited suite runs in its own file
    if _name not in StrangerWalk.__dict__:
        setattr(StrangerWalk, _name, None)

if __name__ == "__main__":
    unittest.main()
