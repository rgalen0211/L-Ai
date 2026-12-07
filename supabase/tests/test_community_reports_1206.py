"""THE COMMUNITY REPORT BUTTON, SERVER HALF (migrations/20261206000300_community_reports.sql, NOT APPLIED) on a local Postgres with every migration. BUILDER 2026-12-06.
Run from the repo root with TEMP/TMP on D:: <pgvenv>/Scripts/python -m unittest supabase/tests/test_community_reports_1206.py -v

What it proves, each with the opposite case beside it
  * a person reports a recipe or a media item; the row keeps exactly that and the cleaned note; the answer's "next" is the page check's own (checkReport in
    assets/community-rules.js): the urgent three hide_now, copyright review_and_copyright_page, the rest review
  * the urgent three put the item on the hidden list at once; copyright and the rest do not
  * anyone, signed out too, reads the hidden list: kinds and ids only, nothing about who reported or why
  * REFUSED IN WORDS, NOTHING SAVED: another kind, an id that is a path or a link, another reason, a note over 500 characters or naming a file, a link or an
    email address, the same person twice on one item, more than 20 a day, a visitor, a worker, a connected AI's token
  * Ryan's view and decision need an admin; keep shows the item again and closes every open report on it; take_down keeps it hidden
  * the tables and the rules are closed to every API role; live step 106 says STOP before and PASS after; the undo refuses while a report exists, then
    removes everything; apply, undo, apply works; before the Beta feedback note checker exists, the file stops with its own sentence and changes nothing
"""
import re
import sys
import unittest
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_compilations_for_everyone as comp  # noqa: E402

RYAN, OTHER, THIRD, WORKER = core.RYAN, core.OTHER, comp.THIRD, core.WORKER
MIG = core.ROOT / "migrations" / "20261206000300_community_reports.sql"
RB = core.ROOT / "rollbacks" / "20261206000300_community_reports_rollback.sql"
STEP = core.ROOT / "live-steps" / "106_community_reports_check.sql"
RB_TAKEDOWN = core.ROOT / "rollbacks" / "20261206000600_community_takedown_rollback.sql"   # a later migration on top of this one
REASONS = ["copyright", "private_person", "sexual_real_person", "minor", "impersonation", "harassment", "other"]
NEXT = {"copyright": "review_and_copyright_page", "sexual_real_person": "hide_now", "minor": "hide_now", "impersonation": "hide_now",
        "private_person": "review", "harassment": "review", "other": "review"}
setUpModule = comp.setUpModule


class CommunityReports(comp.Compilations):
    def add(self, item="recipe-one", reason="other", note=None, kind="recipe", who=OTHER):
        return self.db.as_(who).one("select my_community_report_add(%s, %s, %s, %s)", kind, item, reason, note)

    def hidden(self, who="anon"):
        return self.db.as_(who).one("select community_hidden_list()")

    def rows(self):
        return self.admin("select count(*) from public.community_reports")

    def decide(self, item, decision, kind="recipe", who=RYAN):
        return self.db.as_(who).one("select admin_community_item_decide(%s, %s, %s)", kind, item, decision)

    def undo_takedown(self):
        """20261206000600 (the copyright takedown path) sits on these tables when applied: undo it first, the way the undo order goes on live (109, then 106)."""
        if self.admin("select to_regclass('public.community_copyright_cases') is not null"):
            self.d().execute(RB_TAKEDOWN.read_text(encoding="utf-8"))

    def step(self, text=None):
        return self.d().execute(text if text is not None else STEP.read_text(encoding="utf-8")).fetchall()

    # ------------------------------------------------------------------ what is kept, and what happens next
    def test_every_reason_gives_the_page_checks_next_step_and_only_the_urgent_three_hide(self):
        for i, reason in enumerate(REASONS):
            out = self.add(item=f"item-{i}", reason=reason)
            self.assertEqual((out["saved"], out["next"], out["hidden"]), (True, NEXT[reason], NEXT[reason] == "hide_now"), reason)
        want = sorted(f"item-{i}" for i, r in enumerate(REASONS) if NEXT[r] == "hide_now")
        self.assertEqual(self.hidden(), [{"kind": "recipe", "id": i} for i in want])
        self.assertEqual(self.rows(), 7)

    def test_the_row_keeps_exactly_what_was_sent_and_the_note_is_cleaned(self):
        out = self.add(item="Media_7", kind="media", reason="private_person", note="  My neighbour\u200b is in the second shot.  ")
        row = self.d().execute("select reporter_id::text, item_kind, item_id, reason, note, next, status, decided_at from public.community_reports where id = %s",
                               (out["id"],)).fetchone()
        self.assertEqual(row, (OTHER, "media", "Media_7", "private_person", "My neighbour is in the second shot.", "review", "open", None))
        self.assertIsNone(self.admin("select note from public.community_reports where id = %s", self.add(item="b", note="   ")["id"]), "only spaces is no note")

    def test_the_hidden_list_says_nothing_about_who_or_why(self):
        self.add(reason="minor", note="A child is shown.")
        for who in ("anon", OTHER, THIRD):
            self.assertEqual(self.hidden(who), [{"kind": "recipe", "id": "recipe-one"}], who)
        self.assertNotIn(OTHER, str(self.hidden()))
        self.assertNotIn("minor", str(self.hidden()))
        self.d().execute("insert into public.account_status (user_id, status, source) values (%s, 'waiting', 'signup') on conflict (user_id) do update set status = 'waiting'", (THIRD,))
        self.assertIn("waiting list", self.refused(self.hidden, THIRD, code="42501"), "a WAITING account meets the gate like every other call")
        self.assertEqual(self.hidden("anon"), [{"kind": "recipe", "id": "recipe-one"}], "a visitor still reads it")
        self.assertIn("waiting list", self.refused(self.add, item="other-item", who=THIRD, code="42501"), "and a waiting account cannot report")
        self.assertTrue(self.admin("select prosrc like '%%perform ryagram_private.require_active();%%' from pg_proc where proname = 'community_hidden_list'"),
                        "gate_apply leaves it alone only while this line is there")

    # ------------------------------------------------------------------ refused in words, nothing saved
    def test_bad_items_reasons_and_notes_are_refused_in_words(self):
        shape = "That report is not in the form Community reads."
        for kind, item in (("film", "a"), ("recipe", "C:/Users/x"), ("recipe", "https://x.y"), ("recipe", "a b"), ("recipe", ""), ("recipe", "x" * 65), ("recipe", None)):
            self.assertEqual(self.refused(self.add, item=item, kind=kind, code="22023"), shape, (kind, item))
        for reason in ("spam", "", None, "Copyright"):
            self.assertEqual(self.refused(self.add, reason=reason, code="22023"), "Pick why you are reporting this.", reason)
        self.assertEqual(self.refused(self.add, note="x" * 501, code="22023"), "The note is at most 500 characters.")
        self.assertTrue(self.add(item="ok-500", note="x" * 500)["saved"], "500 is allowed")
        self.assertEqual(self.refused(self.add, note="see https://ex.am/ple", code="22023"), "Leave out file names, folders and links: say what happened in your own words.")
        self.assertEqual(self.refused(self.add, note="it is in C:\\Users\\me", code="22023"), "Leave out file names, folders and links: say what happened in your own words.")
        self.assertEqual(self.refused(self.add, note="write to me at a.b" + chr(64) + "c.org", code="22023"),
                         "Leave out email addresses: we already know which account sent this.")
        self.assertEqual(self.rows(), 1)
        self.assertEqual(self.hidden(), [])

    def test_one_report_per_person_per_item_and_twenty_a_day(self):
        self.assertTrue(self.add(reason="copyright")["saved"])
        self.assertEqual(self.refused(self.add, reason="minor", code="PT409"), "You have already reported this. A person will look at it.")
        self.assertEqual(self.hidden(), [], "the refused second report hid nothing")
        self.assertTrue(self.add(who=THIRD)["saved"], "another person may report the same item")
        self.assertTrue(self.add(kind="media")["saved"], "the same id as a media item is another item")
        self.d().execute("insert into public.community_reports (reporter_id, item_kind, item_id, reason, next) "
                         "select %s, 'recipe', 'bulk-' || g, 'other', 'review' from generate_series(1, 17) g", (OTHER,))
        self.assertTrue(self.add(item="twentieth")["saved"])
        self.assertEqual(self.refused(self.add, item="twenty-first", code="PT429"), "You have sent 20 reports today. Thank you: try again tomorrow.")
        self.assertTrue(self.add(item="twenty-first", who=THIRD)["saved"], "another account is not counted")
        self.d().execute("update public.community_reports set created_at = now() - interval '25 hours'")
        self.assertTrue(self.add(item="twenty-first")["saved"], "a day later")

    def test_a_visitor_a_worker_and_a_connected_ai_cannot_report(self):
        with self.assertRaises(psycopg.Error):
            self.db.as_("anon").one("select my_community_report_add('recipe', 'a', 'minor', null)")
        self.assertEqual(self.refused(self.add, who=WORKER, code="42501"), "A worker account is not a person.")
        d = self.db.as_(OTHER)                                                          # a connected AI's token carries a client_id (test_2a_core's own way)
        d.c.execute("select set_config('request.jwt.claims', %s, false)", ('{"sub": "%s", "role": "authenticated", "client_id": "x"}' % OTHER,))
        with self.assertRaises(psycopg.Error):
            d.one("select my_community_report_add('recipe', 'a', 'minor', null)")
        d.c.execute("select set_config('request.jwt.claims', '', false)")
        self.assertEqual((self.rows(), self.hidden()), (0, []))
        self.d().execute("delete from auth.users where id = %s", (OTHER,))

    # ------------------------------------------------------------------ Ryan's view and decision
    def test_ryans_view_and_decision_need_an_admin(self):
        self.add(reason="impersonation")
        self.add(reason="copyright", who=THIRD)
        for call in (lambda: self.db.as_(OTHER).one("select admin_community_reports_list()"), lambda: self.decide("recipe-one", "keep", who=OTHER)):
            self.assertEqual(self.refused(call, code="42501"), "Only an admin can do this.")
        with self.assertRaises(psycopg.Error):
            self.db.as_("anon").one("select admin_community_reports_list()")
        view = self.db.as_(RYAN).one("select admin_community_reports_list()")
        self.assertEqual([(r["reason"], r["status"], r["hidden"]) for r in view], [("copyright", "open", True), ("impersonation", "open", True)])
        self.assertEqual(self.hidden(), [{"kind": "recipe", "id": "recipe-one"}], "the admin calls changed nothing")

    def test_keep_shows_the_item_again_and_take_down_keeps_it_hidden(self):
        self.add(reason="minor")
        self.add(reason="other", who=THIRD)
        self.add(item="two", reason="sexual_real_person")
        self.assertEqual(self.refused(self.decide, "recipe-one", "delete", code="22023"), "Decide keep or take_down.")
        out = self.decide("recipe-one", "keep")
        self.assertEqual(out, {"decided": "keep", "reports_closed": 2, "hidden": False})
        self.assertEqual(self.hidden(), [{"kind": "recipe", "id": "two"}], "only the kept item is shown again")
        self.assertEqual(self.admin("select count(*) from public.community_reports where status = 'kept' and decided_at is not null"), 2)
        self.assertEqual(self.decide("two", "take_down"), {"decided": "take_down", "reports_closed": 1, "hidden": True})
        self.assertEqual(self.admin("select why from public.community_hidden where item_id = 'two'"), "taken_down")
        self.assertEqual(self.decide("three", "take_down")["hidden"], True, "an item can be taken down on a copyright notice with no report")
        self.assertEqual(len(self.db.as_(RYAN).one("select admin_community_reports_list('open')")), 0)
        self.assertEqual(len(self.db.as_(RYAN).one("select admin_community_reports_list(null)")), 3)

    # ------------------------------------------------------------------ closed to the API roles; step 106; the undo; the order
    def test_the_tables_and_rules_are_closed_and_the_calls_go_to_the_right_roles(self):
        for t in ("public.community_reports", "public.community_hidden", "ryagram_private.community_report_rules"):
            for role in ("anon", "authenticated", "service_role"):
                self.assertFalse(self.admin("select has_table_privilege(%s, %s, 'select') or has_table_privilege(%s, %s, 'insert')", role, t, role, t), (role, t))
        for fn in ("public.my_community_report_add(text,text,text,text)", "public.admin_community_reports_list(text,integer)", "public.admin_community_item_decide(text,text,text)"):
            self.assertTrue(self.admin("select has_function_privilege('authenticated', %s, 'execute')", fn), fn)
            for role in ("anon", "service_role"):
                self.assertFalse(self.admin("select has_function_privilege(%s, %s, 'execute')", role, fn), (role, fn))
        for role in ("anon", "authenticated"):
            self.assertTrue(self.admin("select has_function_privilege(%s, 'public.community_hidden_list()', 'execute')", role), role)
        self.assertEqual(self.ledger_rows(), 0, "no credits are written")

    def test_step_106_pass_after_stop_before_and_the_undo(self):
        rows = self.step()
        self.assertTrue(rows[0][1].startswith("PASS") and all(r[2] for r in rows), rows)
        self.add(reason="minor")
        with self.assertRaises(psycopg.Error) as cm:
            self.d().execute(RB.read_text(encoding="utf-8"))
        self.assertEqual(cm.exception.diag.message_primary, "There are 1 Community reports: read them first, and remove them only on Ryan's word. Nothing was changed.")
        self.db.c.execute("rollback")
        self.assertEqual((self.rows(), len(self.hidden())), (1, 1), "nothing was changed")
        self.d().execute("delete from public.community_reports")
        self.undo_takedown()
        self.d().execute(RB.read_text(encoding="utf-8"))
        rows = self.step()
        self.assertTrue(rows[0][1].startswith("STOP"), rows)
        self.assertEqual([r[2] for r in rows[1:]], [False] * (len(rows) - 1), rows)
        for name in ("public.community_reports", "public.community_hidden", "ryagram_private.community_report_rules"):
            self.assertIsNone(self.admin("select to_regclass(%s)::text", name), name)
        self.assertEqual(self.admin("select count(*) from pg_proc where proname like '%%community_report%%' or proname in ('community_hidden_list', 'admin_community_item_decide')"), 0)
        self.d().execute(RB.read_text(encoding="utf-8"))
        self.d().execute(MIG.read_text(encoding="utf-8"))
        self.assertTrue(self.step()[0][1].startswith("PASS"), "forward again")

    def test_step_106_sees_a_visitor_door_and_a_changed_number(self):
        """MUST-FAIL for the after-check: a report door opened to visitors, a hidden list closed to them, and a changed number each make a row false."""
        self.d().execute("grant execute on function public.my_community_report_add(text,text,text,text) to anon")
        self.assertEqual({r[0]: r[2] for r in self.step()}[5], False)
        self.d().execute("revoke execute on function public.my_community_report_add(text,text,text,text) from anon")
        self.d().execute("revoke execute on function public.community_hidden_list() from anon")
        self.assertEqual({r[0]: r[2] for r in self.step()}[5], False)
        self.d().execute("grant execute on function public.community_hidden_list() to anon")
        self.d().execute("alter table ryagram_private.community_report_rules alter column per_day set default 50")
        rows = self.step()
        self.assertEqual((rows[0][1][:4], {r[0]: r[2] for r in rows[1:]}), ("STOP", {2: True, 3: True, 4: True, 5: True, 6: True, 7: False}))

    def test_before_the_note_checker_the_file_stops_and_changes_nothing(self):
        """The real checker exists here (every migration is applied), so the guard is pointed at a name that is not there: the same code path as before step 89."""
        self.d().execute("delete from public.community_reports")
        self.undo_takedown()
        self.d().execute(RB.read_text(encoding="utf-8"))
        text = MIG.read_text(encoding="utf-8")
        missing = text.replace("to_regprocedure('ryagram_private.beta_note_problem(text,integer)')", "to_regprocedure('ryagram_private.no_such_checker(text,integer)')")
        self.assertNotEqual(missing, text)
        with self.assertRaises(psycopg.Error) as err:
            self.d().execute(missing)
        self.db.c.execute("rollback")
        self.assertEqual(err.exception.diag.message_primary, "Apply 20261129000100_beta_feedback.sql first: the note checker is not there yet. Nothing was changed.")
        self.assertIsNone(self.admin("select to_regclass('public.community_reports')::text"), "nothing was changed")

    def test_the_file_ends_with_gate_apply_and_matches_the_page_checks_lists(self):
        t = MIG.read_text(encoding="utf-8")
        self.assertTrue(re.search(r"select ryagram_private\.gate_apply\(\);[^\n]*\n\ncommit;\n$", t), "gate_apply is the last statement")
        js = (core.ROOT.parent / "assets" / "community-rules.js")
        if js.exists():                                                                  # on a branch with the page check: the same seven reasons and the same urgent three
            src = js.read_text(encoding="utf-8")
            self.assertEqual(re.search(r"REPORT_REASONS = \[([^\]]*)\]", src).group(1).replace("'", "").replace(" ", "").split(","), REASONS)
            self.assertEqual(sorted(re.search(r"URGENT = \[([^\]]*)\]", src).group(1).replace("'", "").replace(" ", "").split(",")),
                             sorted(k for k, v in NEXT.items() if v == "hide_now"))


if __name__ == "__main__":
    unittest.main()
