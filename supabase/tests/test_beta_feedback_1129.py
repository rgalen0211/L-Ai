"""THE SHARED BETA FEEDBACK TABLE (migrations/20261129000100_beta_feedback.sql, NOT APPLIED) on a local Postgres with every migration and the 2B ledger. BUILDER 2026-11-29.
Run from the repo root with TEMP/TMP on D:: <pgvenv>/Scripts/python -m unittest supabase/tests/test_beta_feedback_1129.py -v

What it proves, each with the opposite case beside it
  * A PERSON sends one of four choices about an open Beta part, about nothing, their OWN compilation build, their OWN project or a game room code; the row keeps exactly that and the cleaned note
  * REFUSED IN WORDS, NOTHING SAVED: a closed or unknown part, another choice, a subject that does not fit its kind, another person's build or project, a note over 300 characters, a note naming
    a file, a folder, a link or an email address (also when hidden characters are put inside it), a visitor, a worker, a connected AI's token
  * hidden characters are removed from a note; a note of only spaces is no note
  * 30 a day per account (another account is not counted); the person reads only their own rows; Ryan's view needs an admin and shows every row with counts per part and choice
  * the table and its settings are closed to every API role; no credits are written
  * live step 89 says STOP before and PASS after; the rollback refuses while a row exists, then removes everything; apply, undo, apply works
"""
import sys
import unittest
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_compilations_for_everyone as comp  # noqa: E402

RYAN, OTHER, THIRD, WORKER = core.RYAN, core.OTHER, comp.THIRD, core.WORKER
MIG = core.ROOT / "migrations" / "20261129000100_beta_feedback.sql"
RB = core.ROOT / "rollbacks" / "20261129000100_beta_feedback_rollback.sql"
STEP89 = core.ROOT / "live-steps" / "89_beta_feedback_check.sql"
setUpModule = comp.setUpModule
ZW = "\u200b"


class BetaFeedback(comp.Compilations):
    def add(self, part="compilations", kind="none", sid=None, choice="broke", note=None, who=OTHER):
        return self.db.as_(who).one("select my_beta_feedback_add(%s, %s, %s, %s, %s)", part, kind, sid, choice, note)

    def mine(self, who=OTHER):
        return self.db.as_(who).one("select my_beta_feedback_list()")

    def rows(self):
        return self.admin("select count(*) from public.beta_feedback")

    def a_run(self, who=OTHER):
        self.switch_on(who)
        tok = self.sign_in(who)
        pid = self.project(who)
        sha = self.put(pid, who=who)
        return self.report(tok, pid, sha, "planning"), pid

    # ------------------------------------------------------------------ what is kept
    def test_a_person_sends_feedback_and_exactly_that_is_kept(self):
        ledger = self.ledger_rows()
        out = self.add(note="  The second clip started a word too late.  ")
        self.assertEqual((out["saved"], out["left_today"]), (True, 29))
        row = self.d().execute("select owner_id::text, part, subject_kind, subject_id, choice, note from public.beta_feedback where id = %s", (out["id"],)).fetchone()
        self.assertEqual(row, (OTHER, "compilations", "none", None, "broke", "The second clip started a word too late."))
        run, pid = self.a_run()
        self.assertTrue(self.add(kind="compilation_run", sid=str(run), choice="wrong_result")["saved"])
        self.assertTrue(self.add(part="editor", kind="project", sid=str(pid), choice="worked")["saved"])
        self.assertTrue(self.add(part="games", kind="game_room", sid="AB12", choice="too_slow")["saved"])
        self.assertTrue(self.add(part="geo_intelligence", kind="geo_spot", sid="montgomery_oh-chicken-39759-n84192", choice="wrong_result")["saved"], "GEO 14:34")
        self.assertTrue(self.add(part="zoom_map", kind="map_view", sid="39-39113-2024", choice="broke")["saved"])
        self.assertEqual(self.rows(), 6)
        self.assertEqual(self.ledger_rows(), ledger, "no credits, nothing paid")
        cols = {r[0] for r in self.d().execute("select column_name from information_schema.columns where table_schema = 'public' and table_name = 'beta_feedback'").fetchall()}
        self.assertEqual(cols, {"id", "owner_id", "part", "subject_kind", "subject_id", "choice", "note", "created_at"})

    def test_hidden_characters_go_and_a_blank_note_is_no_note(self):
        out = self.add(note="It froze" + ZW + " on the last" + "\u00ad" + " step.")
        self.assertEqual(self.admin("select note from public.beta_feedback where id = %s", out["id"]), "It froze on the last step.")
        out = self.add(note="  " + ZW + "  ")
        self.assertIsNone(self.admin("select note from public.beta_feedback where id = %s", out["id"]))

    # ------------------------------------------------------------------ refusals
    def test_every_refusal_is_in_words_and_saves_nothing(self):
        run3, pid3 = self.a_run(THIRD)
        cases = [
            (dict(part="no_such_part"), "22023", "That part of Ryagram is not taking feedback."),
            (dict(part=None), "22023", "That part of Ryagram is not taking feedback."),
            (dict(choice="great"), "22023", "Pick one: it worked, the result is wrong, it broke, or it was too slow."),
            (dict(choice=None), "22023", "Pick one: it worked, the result is wrong, it broke, or it was too slow."),
            (dict(kind="film"), "22023", "That is not something feedback can be about."),
            (dict(kind="none", sid="12"), "22023", "That is not something feedback can be about."),
            (dict(kind="project", sid=None), "22023", "That is not something feedback can be about."),
            (dict(kind="compilation_run", sid=str(run3)), "PT404", "That build is not one of yours."),
            (dict(kind="compilation_run", sid="12x"), "PT404", "That build is not one of yours."),
            (dict(kind="project", sid=str(pid3)), "PT404", "That project is not one of yours."),
            (dict(kind="project", sid="not-a-uuid"), "PT404", "That project is not one of yours."),
            (dict(kind="game_room", sid="ab12"), "22023", "That is not a game room code."),
            (dict(kind="geo_spot", sid="Montgomery-chicken-39759-n84192"), "22023", "That is not a place on the map."),
            (dict(kind="geo_spot", sid="montgomery_oh-39759-n84192"), "22023", "That is not a place on the map."),
            (dict(kind="map_view", sid="39-391-2024"), "22023", "That is not a map view."),
            (dict(kind="map_view", sid="39-39113-24"), "22023", "That is not a map view."),
            (dict(note="x" * 301), "22023", "The note is at most 300 characters."),
        ]
        for note in ("It broke on C:\\Clips\\holiday.mp4", "see /home/sam/videos", "it is at https://example.test/x", "www.example.test has it",
                     "the folder %USERPROFILE% one", "C:" + ZW + "\\Clips\\a.mp4", "\\\\server\\share\\a"):
            cases.append((dict(note=note), "22023", "Leave out file names, folders and links: say what happened in your own words."))
        for note in ("write to sam@example.test please", "sam" + ZW + "@example.test"):
            cases.append((dict(note=note), "22023", "Leave out email addresses: we already know which account sent this."))
        for kw, code, words in cases:
            self.assertEqual(self.refused(self.add, code=code, **kw), words, kw)
        self.assertEqual(self.rows(), 0, "nothing saved by any refusal")
        self.assertTrue(self.add(note="x" * 300)["saved"], "300 is the edge")
        self.d().execute("update ryagram_private.beta_parts set open = false where id = 'games'")
        self.assertEqual(self.refused(self.add, part="games", code="22023"), "That part of Ryagram is not taking feedback.", "a closed part")

    def test_a_visitor_a_worker_and_a_connected_ai_cannot_send(self):
        with self.assertRaises(psycopg.Error):
            self.db.as_("anon").one("select my_beta_feedback_add('compilations', 'none', null, 'broke', null)")
        self.assertEqual(self.refused(self.add, who=WORKER, code="42501"), "A worker account is not a person.")
        d = self.db.as_(OTHER)                                                          # a connected AI's token carries a client_id (test_2a_core's own way)
        d.c.execute("select set_config('request.jwt.claims', %s, false)", ('{"sub": "%s", "role": "authenticated", "client_id": "x"}' % OTHER,))
        with self.assertRaises(psycopg.Error):
            d.one("select my_beta_feedback_add('compilations', 'none', null, 'broke', null)")
        d.c.execute("select set_config('request.jwt.claims', '', false)")
        self.assertEqual(self.rows(), 0)

    # ------------------------------------------------------------------ limits and reads
    def test_thirty_a_day_per_account(self):
        self.d().execute("insert into public.beta_feedback (owner_id, part, subject_kind, choice) select %s, 'compilations', 'none', 'worked' from generate_series(1, 29)", (OTHER,))
        self.assertEqual(self.add()["left_today"], 0)
        self.assertEqual(self.refused(self.add, code="PT429"), "You have sent 30 notes today. Thank you: try again tomorrow.")
        self.assertTrue(self.add(who=THIRD)["saved"], "another account is not counted")
        self.d().execute("update public.beta_feedback set created_at = now() - interval '25 hours'")
        self.assertTrue(self.add()["saved"], "a day later")

    def test_the_person_reads_only_their_own_and_ryan_reads_every_row(self):
        self.add(note="mine one")
        self.add(choice="worked")
        self.add(who=THIRD, part="games", choice="too_slow", note="theirs")
        mine = self.mine()
        self.assertEqual([r["choice"] for r in mine], ["worked", "broke"], "newest first, own rows only")
        self.assertEqual(set(mine[0]), {"id", "part", "subject_kind", "subject_id", "choice", "note", "at"}, "no owner id in the person's own list")
        self.assertEqual([r["note"] for r in self.mine(THIRD)], ["theirs"])
        self.assertEqual(self.refused(lambda: self.db.as_(OTHER).one("select admin_beta_feedback_list()"), code="42501"), "Only an admin can do this.")
        view = self.db.as_(RYAN).one("select admin_beta_feedback_list()")
        self.assertEqual(len(view["rows"]), 3)
        self.assertEqual(view["counts"], {"compilations:broke": 1, "compilations:worked": 1, "games:too_slow": 1})
        self.assertEqual(len(self.db.as_(RYAN).one("select admin_beta_feedback_list('games')")["rows"]), 1)
        self.assertEqual(len(self.db.as_(RYAN).one("select admin_beta_feedback_list(null, 1)")["rows"]), 1)
        with self.assertRaises(psycopg.Error):
            self.db.as_(OTHER).one("select count(*) from public.beta_feedback")

    def test_the_tables_and_the_checker_are_closed_to_every_api_role(self):
        for t in ("public.beta_feedback", "ryagram_private.beta_parts", "ryagram_private.beta_feedback_rules"):
            for role in ("anon", "authenticated", "service_role"):
                self.assertFalse(self.admin("select has_table_privilege(%s, %s, 'select') or has_table_privilege(%s, %s, 'insert')", role, t, role, t), (role, t))
        for role in ("anon", "authenticated", "service_role"):
            self.assertFalse(self.admin("select has_function_privilege(%s, 'ryagram_private.beta_note_problem(text,integer)', 'execute')", role), role)
        for fn in ("public.my_beta_feedback_add(text,text,text,text,text)", "public.my_beta_feedback_list()", "public.admin_beta_feedback_list(text,integer)"):
            self.assertTrue(self.admin("select has_function_privilege('authenticated', %s, 'execute')", fn), fn)
            for role in ("anon", "service_role"):
                self.assertFalse(self.admin("select has_function_privilege(%s, %s, 'execute')", role, fn), (role, fn))

    def test_the_desktop_apps_door_uses_the_same_core_through_the_computers_token(self):
        self.switch_on(OTHER)
        tok = self.sign_in(OTHER)
        send = lambda *a: self.runner().one("select node_beta_feedback(%s, %s, %s, %s, %s, %s)", comp.h(tok), *a)  # noqa: E731
        out = send("compilations_app", "none", None, "too_slow", "The bar sat at 90 for a long time.")
        self.assertEqual((out["saved"], out["left_today"]), (True, 29))
        self.assertEqual(self.d().execute("select owner_id::text, part, choice from public.beta_feedback").fetchone(), (OTHER, "compilations_app", "too_slow"))
        run3, _ = self.a_run(THIRD)
        self.assertEqual(self.refused(send, "compilations", "compilation_run", str(run3), "broke", None, code="PT404"), "That build is not one of yours.")
        self.assertEqual(self.refused(send, "compilations", "none", None, "broke", "see D:\\Clips\\a.mp4", code="22023"),
                         "Leave out file names, folders and links: say what happened in your own words.")
        self.assertEqual(self.refused(lambda: self.runner().one("select node_beta_feedback(%s, 'compilations', 'none', null, 'broke', null)", "0" * 64), code="PT401"),
                         "Sign this computer in to Ryagram first.")
        self.assertEqual(self.mine()[0]["choice"], "too_slow", "the site lists what the app sent")
        for role in ("authenticated", "anon", "service_role"):
            self.assertFalse(self.admin("select has_function_privilege(%s, 'public.node_beta_feedback(text,text,text,text,text,text)', 'execute')", role), role)
        self.assertTrue(self.admin("select has_function_privilege('node_runner', 'public.node_beta_feedback(text,text,text,text,text,text)', 'execute')"))
        self.assertFalse(self.admin("select has_function_privilege('node_runner', 'ryagram_private.beta_feedback_add(uuid,text,text,text,text,text)', 'execute')"))

    def test_deleting_the_account_takes_its_rows(self):
        self.add()
        self.d().execute("delete from auth.users where id = %s", (OTHER,))
        self.assertEqual(self.rows(), 0)

    # ------------------------------------------------------------------ live step 89 and the rollback
    def step(self):
        return self.d().execute(STEP89.read_text(encoding="utf-8")).fetchall()

    def test_step_89_pass_after_stop_before_and_the_rollback(self):
        rows = self.step()
        self.assertTrue(rows[0][1].startswith("PASS") and all(r[2] for r in rows), rows)
        self.add()
        with self.assertRaises(psycopg.Error) as cm:
            self.d().execute(RB.read_text(encoding="utf-8"))
        self.assertIn("There are 1 feedback rows", str(cm.exception))
        self.db.c.execute("rollback")
        self.assertEqual(self.rows(), 1, "nothing was changed")
        self.d().execute("delete from public.beta_feedback")
        self.d().execute(RB.read_text(encoding="utf-8"))
        rows = self.step()
        self.assertTrue(rows[0][1].startswith("STOP"), rows)
        self.assertEqual([r[2] for r in rows[1:]], [False] * (len(rows) - 1), rows)
        for name in ("public.beta_feedback", "ryagram_private.beta_parts", "ryagram_private.beta_feedback_rules"):
            self.assertIsNone(self.admin("select to_regclass(%s)::text", name), name)
        self.assertEqual(self.admin("select count(*) from pg_proc where proname like '%%beta_feedback%%' or proname = 'beta_note_problem'"), 0)
        self.d().execute(RB.read_text(encoding="utf-8"))
        self.d().execute(MIG.read_text(encoding="utf-8"))
        self.assertTrue(self.step()[0][1].startswith("PASS"), "forward again")


if __name__ == "__main__":
    unittest.main()
