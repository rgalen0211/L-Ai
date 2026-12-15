"""SONG REQUESTS ARE SAVED LIKE ANY OTHER (migrations/20261206000500_song_requests_open.sql, NOT APPLIED) on a local Postgres with every migration.
BUILDER 2026-12-06, CONNECT's 14:12 draft. The connector's door: test_song_open_connect_1206.py.
    <pgvenv>/Scripts/python -m unittest supabase/tests/test_song_open_1206.py -v

What it proves, each with the opposite case beside it
  * the person saves a song request from the site (song true, or mode song), and the row the app reads holds it; with the change undone the same
    request is refused with 'Songs are not open in compilations yet' and nothing is written
  * every other rule still holds for a song request: song 'yes', 1 or null, mode karaoke, a path in the phrase, an unknown part, no folders
  * the change is exactly one clause: the checker's text after it equals the text before with that clause swapped for the marker, and the undo puts
    it back byte for byte; apply, undo, apply works
  * applied to a checker that does not hold the clause exactly once, the file stops in words and changes nothing; the undo refuses while a saved
    request asks for a song, and while the marker is missing
  * live step 108 says STOP before and PASS after; live step 81 row 7 is true in both states; the file ends with gate_apply
"""
import json
import re
import sys
import unittest
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_compilations_for_everyone as comp  # noqa: E402

OTHER = core.OTHER
MIG = core.ROOT / "migrations" / "20261206000500_song_requests_open.sql"
RB = core.ROOT / "rollbacks" / "20261206000500_song_requests_open_rollback.sql"
OLD = core.ROOT / "migrations" / "20261127000300_compilations_for_everyone.sql"
STEP = core.ROOT / "live-steps" / "108_song_requests_open_check.sql"
STEP81 = core.ROOT / "live-steps" / "81_compilations_check.sql"
REQ = comp.REQ
CLAUSE = ("  if coalesce((p ->> 'song')::boolean, false) or (p ->> 'mode') = 'song' then\n"
          "    return 'Songs are not open in compilations yet: they are made in the song tools.';\n"
          "  end if;\n")
MARKER = "  -- SONGS ARE OPEN (20261206000500): a song request is saved like any other; the app's song flow plans it and the person approves the plan.\n"
setUpModule = comp.setUpModule


class SongOpen(comp.Compilations):
    def text(self):
        return self.admin("select replace(pg_get_functiondef('ryagram_private.compilation_request_problem(jsonb)'::regprocedure), chr(13), '')")

    def problem(self, req):
        return self.admin("select ryagram_private.compilation_request_problem(%s::jsonb)", json.dumps(req))

    def run_file(self, path, text=None):
        self.d().execute(text if text is not None else path.read_text(encoding="utf-8"))

    def step(self, path=STEP):
        return self.d().execute(path.read_text(encoding="utf-8")).fetchall()

    def saved(self, pid):
        return self.admin("select request from compilation_requests where project_id = %s", pid)

    # ------------------------------------------------------------------ the person's song request
    def test_a_song_request_is_saved_and_the_undo_refuses_it_again(self):
        self.switch_on(OTHER)
        pid = self.project()
        for req in (dict(REQ, song=True), dict(REQ, mode="song"), dict(REQ, song=True, mode="song", clean_cuts=True)):
            self.assertRegex(self.put(pid, req), r"^[0-9a-f]{64}$", req)
            self.assertEqual(self.saved(pid), req, "the row the app reads holds the song request as sent")
        self.assertRegex(self.put(pid, dict(REQ, song=False)), r"^[0-9a-f]{64}$", "a plain request still saves")
        self.run_file(RB)
        for req in (dict(REQ, song=True), dict(REQ, mode="song")):
            self.assertEqual(self.refused(self.put, pid, req, code="22023"), "Songs are not open in compilations yet: they are made in the song tools.")
        self.assertEqual(self.saved(pid), dict(REQ, song=False), "nothing was written")
        self.run_file(MIG)
        self.assertRegex(self.put(pid, dict(REQ, song=True)), r"^[0-9a-f]{64}$", "forward again")

    def test_every_other_rule_still_holds_for_a_song_request(self):
        song = dict(REQ, song=True)
        cases = {
            "That compilation request is not valid.": [dict(REQ, song="yes"), dict(REQ, song=1), dict(REQ, song=None), dict(REQ, mode="karaoke"), dict(song, mode=7)],
            "A compilation request holds folder names and a phrase only, never a file, a path or a link.": [dict(song, phrase="from C:/Users/x/a.mp4"), dict(song, file="a.mp3")],
            "That compilation request has a part Ryagram does not know: colour.": [dict(song, colour="red")],
            "Name 1 to 8 folders.": [dict(song, folders=[])],
            "Give the words to look for, at most 200 characters.": [dict(song, phrase="")],
        }
        for words, reqs in cases.items():
            for req in reqs:
                with self.subTest(req=req):
                    self.assertEqual(self.problem(req), words)

    # ------------------------------------------------------------------ exactly one clause
    def test_the_change_is_exactly_one_clause_and_the_undo_restores_it_byte_for_byte(self):
        after = self.text()
        self.assertEqual(after.count(MARKER), 1)
        self.assertNotIn("Songs are not open", after)
        self.run_file(RB)
        before = self.text()
        self.assertEqual(before.count(CLAUSE), 1)
        self.assertEqual(before.replace(CLAUSE, MARKER), after, "the only difference is the clause and the marker")
        old = OLD.read_text(encoding="utf-8").replace("\r\n", "\n")
        body = old[old.index("create function ryagram_private.compilation_request_problem"):]
        body = body[body.index("$$") + 2:body.index("end $$;")]
        # 20261213000100 (series requests, CONNECT) also edits the checker, in three exact pieces: take them out before comparing with 000300's own text
        before = (before.replace("'checklist', 'series']) then", "'checklist']) then")
                  .replace("  -- SERIES REQUESTS (20261213000100): a series Short or an AMV part is judged by series_request_problem.\n  if p ? 'series' and ryagram_private.series_request_problem(p) is not null then\n    return ryagram_private.series_request_problem(p);\n  end if;\n", "")
                  .replace("not between (case when p #>> '{series,template}' = 'word-counter' then 0 else 1 end) and 8 then", "not between 1 and 8 then"))
        self.assertIn(body.strip("\n"), before, "after the undo the checker is 20261127000300's own text")
        for role in ("anon", "authenticated", "service_role"):                         # create or replace kept the checker closed to every API role
            self.assertFalse(self.admin("select has_function_privilege(%s, 'ryagram_private.compilation_request_problem(jsonb)', 'execute')", role), role)
        self.run_file(MIG)
        self.assertEqual(self.text(), after, "apply, undo, apply")

    def test_the_file_stops_on_a_checker_it_does_not_expect_and_the_undo_refuses_too(self):
        self.run_file(RB)
        before = self.text()
        # a checker whose clause was changed by hand: the file must stop and change nothing
        self.d().execute(before.replace("they are made in the song tools.", "they are made elsewhere."))
        changed = self.text()
        with self.assertRaises(psycopg.Error) as cm:
            self.run_file(MIG)
        self.db.c.execute("rollback")
        self.assertEqual(cm.exception.diag.message_primary,
                         "The compilation request checker does not hold the song refusal exactly once (found 0). Nothing was changed: send this sentence to BUILDER.")
        self.assertEqual(self.text(), changed, "nothing was changed")
        self.d().execute(before)
        self.run_file(MIG)
        # the undo, while a saved request asks for a song
        self.switch_on(OTHER)
        pid = self.project()
        self.put(pid, dict(REQ, mode="song"))
        with self.assertRaises(psycopg.Error) as cm:
            self.run_file(RB)
        self.db.c.execute("rollback")
        self.assertEqual(cm.exception.diag.message_primary,
                         "There are 1 saved compilation requests that ask for a song: read them first, and remove them only on Ryan's word. Nothing was changed.")
        self.assertIn(MARKER, self.text())
        self.d().execute("delete from compilation_requests")
        # the undo, on a checker without the marker
        self.d().execute(self.text().replace(MARKER, ""))
        with self.assertRaises(psycopg.Error) as cm:
            self.run_file(RB)
        self.db.c.execute("rollback")
        self.assertIn("does not hold the songs-are-open marker exactly once (found 0)", cm.exception.diag.message_primary)

    def test_a_checker_stored_with_windows_line_ends_is_read_the_same(self):
        self.run_file(RB)
        crlf = self.text().replace("\n", "\r\n")
        self.d().execute(crlf)
        self.assertIn("\r", self.admin("select pg_get_functiondef('ryagram_private.compilation_request_problem(jsonb)'::regprocedure)"))
        self.run_file(MIG)
        self.assertIsNone(self.problem(dict(REQ, song=True)))

    # ------------------------------------------------------------------ the live steps, the file
    def test_step_108_stop_before_pass_after_and_step_81_row_7_in_both(self):
        rows = self.step()
        self.assertTrue(rows[0][1].startswith("PASS") and all(r[2] for r in rows), rows)
        self.assertTrue({r[0]: r[2] for r in self.step(STEP81)}[7], "step 81 row 7 after")
        self.run_file(RB)
        rows = self.step()
        self.assertEqual((rows[0][1][:4], {r[0]: r[2] for r in rows[1:]}), ("STOP", {2: False, 3: False, 4: True}))
        self.assertTrue({r[0]: r[2] for r in self.step(STEP81)}[7], "step 81 row 7 before")

    def test_step_108_sees_a_checker_that_lets_a_path_through(self):
        """MUST-FAIL for the after-check: a checker whose path rule is gone makes row 4 false."""
        t = self.text()
        loose = t.replace("    return 'A compilation request holds folder names and a phrase only, never a file, a path or a link.';\n  end if;\n  -- THE REQUEST",
                          "    null;\n  end if;\n  -- THE REQUEST", 1)
        self.assertNotEqual(loose, t)
        self.d().execute(loose)
        rows = self.step()
        self.assertEqual((rows[0][1][:4], {r[0]: r[2] for r in rows[1:]}), ("STOP", {2: True, 3: True, 4: False}))

    def test_the_file_ends_with_gate_apply_and_grants_nothing(self):
        t = MIG.read_text(encoding="utf-8")
        self.assertTrue(re.search(r"select ryagram_private\.gate_apply\(\);[^\n]*\n\ncommit;\n$", t))
        code = re.sub(r"(?m)--.*$", "", t)
        self.assertNotRegex(code, r"(?i)\bgrant\b|\brevoke\b|\bcreate\s+(table|function)\b|\balter\b|\bdrop\b|\binsert\b|\bupdate\b|\bdelete\b")


if __name__ == "__main__":
    unittest.main()
