"""KARAOKE AND COMMUNITY CAN TAKE BETA FEEDBACK (migrations/20261206000200_beta_parts_karaoke_community.sql, NOT APPLIED), on a local Postgres with every
migration. BUILDER 2026-12-06. Run from the repo root with TEMP/TMP on D::
    <pgvenv>/Scripts/python -m unittest supabase/tests/test_beta_parts_1206.py -v

What it proves, each with the opposite case beside it
  * a person sends feedback about Karaoke and about Community (the same call GAMES' feedback page and WEB's control use); with the change undone, the
    same call is refused in the server's own words
  * live step 105 says PASS after and STOP before (rows 3 and 4 false, row 5 true); apply, undo, apply works; the nine first parts never move
  * the undo REFUSES while a Karaoke or Community row exists, and changes nothing
  * applied before the feedback table exists, the file stops with its own sentence and changes nothing; step 105 then stops with 'does not exist' (its header says: do step 89 first)
  * the file grants nothing, adds no table or function, and ends with gate_apply
"""
import re
import sys
import unittest
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_compilations_for_everyone as comp  # noqa: E402

OTHER = core.OTHER
MIG = core.ROOT / "migrations" / "20261206000200_beta_parts_karaoke_community.sql"
RB = core.ROOT / "rollbacks" / "20261206000200_beta_parts_karaoke_community_rollback.sql"
STEP = core.ROOT / "live-steps" / "105_beta_parts_karaoke_community_check.sql"
FIRST_NINE = {"compilations", "compilations_app", "games", "geo_intelligence", "editor", "amv_maker", "calibrate", "data_films", "zoom_map"}
CLOSED = "That part of Ryagram is not taking feedback."
setUpModule = comp.setUpModule


class BetaParts(comp.Compilations):
    def add(self, part, who=OTHER):
        return self.db.as_(who).one("select my_beta_feedback_add(%s, 'none', null, 'worked', null)", part)

    def run_file(self, path, text=None):
        self.d().execute(text if text is not None else path.read_text(encoding="utf-8"))

    def step(self, text=None):
        return self.d().execute(text if text is not None else STEP.read_text(encoding="utf-8")).fetchall()

    def parts(self):
        return {r[0]: (r[1], r[2]) for r in self.d().execute("select id, label, open from ryagram_private.beta_parts").fetchall()}

    def test_a_person_sends_feedback_about_karaoke_and_community_and_the_undo_closes_them_again(self):
        p = self.parts()
        self.assertEqual((p["karaoke"], p["community"]), (("Karaoke", True), ("Community", True)))
        self.assertTrue(self.add("karaoke")["saved"])
        self.assertTrue(self.add("community")["saved"])
        self.d().execute("delete from public.beta_feedback")                       # the undo refuses while rows exist (its own test below)
        self.run_file(RB)
        self.assertEqual(set(self.parts()), FIRST_NINE, "the undo removes exactly the two")
        for part in ("karaoke", "community"):
            self.assertEqual(self.refused(self.add, part, code="22023"), CLOSED, part)
        self.assertTrue(self.add("games")["saved"], "the first nine are untouched")
        self.run_file(MIG)
        self.assertTrue(self.add("karaoke")["saved"], "forward again")

    def test_step_105_pass_after_stop_before_and_apply_undo_apply(self):
        rows = self.step()
        self.assertTrue(rows[0][1].startswith("PASS") and all(r[2] for r in rows), rows)
        self.run_file(RB)
        rows = self.step()
        self.assertTrue(rows[0][1].startswith("STOP"), rows)
        self.assertEqual({r[0]: r[2] for r in rows[1:]}, {2: False, 3: False, 4: True})
        self.run_file(MIG)
        self.assertTrue(self.step()[0][1].startswith("PASS"), "forward again")

    def test_step_105_sees_a_closed_part_and_a_wrong_label(self):
        """MUST-FAIL for the after-check: a closed Karaoke and a renamed Community each make their row false."""
        self.d().execute("update ryagram_private.beta_parts set open = false where id = 'karaoke'")
        self.d().execute("update ryagram_private.beta_parts set label = 'Our community' where id = 'community'")
        rows = self.step()
        self.assertEqual((rows[0][1][:4], {r[0]: r[2] for r in rows[1:]}), ("STOP", {2: False, 3: False, 4: True}))
        self.d().execute("delete from ryagram_private.beta_parts where id = 'zoom_map'")
        self.assertFalse({r[0]: r[2] for r in self.step()[1:]}[4], "a first part gone is seen too")

    def test_the_undo_refuses_while_a_karaoke_or_community_row_exists(self):
        self.assertTrue(self.add("community")["saved"])
        with self.assertRaises(psycopg.Error) as err:
            self.run_file(RB)
        self.assertIn("There are 1 feedback rows about Karaoke or Community", err.exception.diag.message_primary)
        self.db.c.execute("rollback")                                                # the file opened a transaction that the error left aborted
        self.assertIn("community", self.parts(), "nothing was changed")

    def test_before_the_feedback_table_the_file_stops_and_the_step_says_the_table_is_missing(self):
        """The real table exists here (every migration is applied), so both are pointed at a name that is not there: the same code path as before step 89."""
        missing = MIG.read_text(encoding="utf-8").replace("to_regclass('ryagram_private.beta_parts')", "to_regclass('ryagram_private.no_such_parts')")
        self.assertNotEqual(missing, MIG.read_text(encoding="utf-8"))
        before = self.parts()
        with self.assertRaises(psycopg.Error) as err:
            self.run_file(MIG, missing)
        self.db.c.execute("rollback")
        self.assertEqual(err.exception.diag.message_primary,
                         "Apply 20261129000100_beta_feedback.sql first: the Beta feedback parts table is not there yet. Nothing was changed.")
        self.assertEqual(self.parts(), before, "nothing was changed")
        with self.assertRaises(psycopg.Error) as err:                                  # the step, before step 89: it says the table is missing, in Postgres' words
            self.step(STEP.read_text(encoding="utf-8").replace("ryagram_private.beta_parts", "ryagram_private.no_such_parts"))
        self.assertEqual(err.exception.diag.message_primary, 'relation "ryagram_private.no_such_parts" does not exist')
        self.db.c.execute("rollback")

    def test_the_file_grants_nothing_and_ends_with_gate_apply(self):
        t = MIG.read_text(encoding="utf-8")
        code = re.sub(r"(?m)--.*$", "", t)
        self.assertNotRegex(code, r"(?i)\bgrant\b|\bcreate\s+(or\s+replace\s+)?(table|function|index|view)\b|\balter\b|\bdrop\b|\bupdate\b|\bdelete\b")
        self.assertEqual(len(re.findall(r"(?i)\binsert\s+into\b", code)), 1, "one insert only")
        self.assertTrue(re.search(r"select ryagram_private\.gate_apply\(\);[^\n]*\n\ncommit;\n$", t), "gate_apply is the last statement")


if __name__ == "__main__":
    unittest.main()
