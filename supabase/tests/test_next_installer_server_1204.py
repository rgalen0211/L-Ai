"""THE NEXT INSTALLER'S THREE SERVER PIECES (migrations/20261204000100_next_installer_server.sql, NOT APPLIED) on a local Postgres with every migration and the 2B ledger. BUILDER 2026-12-04.
Run from the repo root with TEMP/TMP on D:: <pgvenv>/Scripts/python -m unittest supabase/tests/test_next_installer_server_1204.py -v

What it proves, each with the opposite case beside it
  * THE FOLDER IS OPTIONAL: the site saves a request that names no folder (the app asks on the computer); 8 folders are fine, 9 are refused in words; every folder-name rule still holds;
    a checklist item cannot name a folder the request does not list (so none, when there are none); songs are still refused, with or without folders
  * VOICE MATCH HAS ITS OWN SWITCH: voice_match reads on only for an account whose switches hold voiceMatch; the other three maps are unchanged; never for a worker; another department's switch does not open it
  * SONG MODE'S ACCOUNT LOCK: the app's /account call (node_account) says song_mode true only for an account whose switches hold songMode; false for everyone else, for a worker,
    and for an account with other switches; every other /account field is unchanged
  * the migration refuses in words, and changes nothing, when either function is not the one it expects; running it twice changes nothing
  * live step 98 says PASS after the migration and STOP (never an error) before it; the rollback puts both function texts back exactly and is safe to run twice
  * no API role can call either function
"""
import json
import sys
import unittest
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_compilations_for_everyone as cfe  # noqa: E402

RYAN, OTHER, WORKER, THIRD = core.RYAN, core.OTHER, core.WORKER, cfe.THIRD
MIG = core.ROOT / "migrations" / "20261204000100_next_installer_server.sql"
RB = core.ROOT / "rollbacks" / "20261204000100_next_installer_server_rollback.sql"
STEP = core.ROOT / "live-steps" / "98_next_installer_server_check.sql"
REQ = cfe.REQ
NO_FOLDER = {"schema": "ryagram.compilation-request/0", "phrase": "great news", "search": "every", "folders": [], "song": False, "clean_cuts": False, "rules": [], "texts": [], "note": ""}
PROBLEM = "ryagram_private.compilation_request_problem(jsonb)"
SWITCH = "ryagram_private.department_switch_on(uuid, text)"
ACCOUNT = "public.node_account(text)"
setUpModule = cfe.setUpModule


class OptionalFolderVoiceSwitch(unittest.TestCase):
    setUp = cfe.Compilations.setUp
    tearDown = cfe.Compilations.tearDown
    admin = cfe.Compilations.admin
    d = cfe.Compilations.d
    switch_on = cfe.Compilations.switch_on
    project = cfe.Compilations.project
    put = cfe.Compilations.put
    refused = cfe.Compilations.refused
    runner = cfe.Compilations.runner
    sign_in = cfe.Compilations.sign_in

    def fdef(self, sig):
        return self.admin(f"select replace(pg_get_functiondef('{sig}'::regprocedure), chr(13), '')")

    def problem(self, req):
        return self.admin("select ryagram_private.compilation_request_problem(%s::jsonb)", json.dumps(req))

    def switches(self, who, names):
        self.d().execute("insert into public.account_settings (owner_id, switches_on) values (%s, %s) on conflict (owner_id) do update set switches_on = excluded.switches_on", (who, names))

    def on(self, who, dept):
        return self.admin("select ryagram_private.department_switch_on(%s, %s)", who, dept)

    def run_file(self, path):
        self.d().execute(path.read_text(encoding="utf-8"))

    def check(self):
        return self.d().execute(STEP.read_text(encoding="utf-8")).fetchall()

    # ------------------------------------------------------------------ the folder is optional
    def test_the_site_saves_a_request_that_names_no_folder_and_the_app_reads_it(self):
        self.switch_on(OTHER)
        pid = self.project()
        sha = self.put(pid, NO_FOLDER)
        self.assertRegex(sha, r"^[0-9a-f]{64}$")
        self.assertEqual(self.admin("select request -> 'folders' from compilation_requests where project_id = %s", pid), [], "saved as it was sent: no folder")
        self.assertRegex(self.put(pid, dict(REQ, folders=["Holiday 2025"])), r"^[0-9a-f]{64}$", "a named folder is still fine")

    def test_eight_folders_are_fine_and_nine_are_refused_in_words(self):
        self.assertIsNone(self.problem(dict(REQ, folders=[f"f{i}" for i in range(8)])))
        self.assertEqual(self.problem(dict(REQ, folders=[f"f{i}" for i in range(9)])), "Name at most 8 folders.")
        self.assertEqual(self.problem(dict(REQ, folders=[f"f{i}" for i in range(30)])), "Name at most 8 folders.")
        self.assertIsNone(self.problem(dict(REQ, folders=[])))

    def test_folders_must_still_be_a_list_of_names(self):
        for folders in ([".."], ["Q3/Q4"], ["A:B"], ["x" * 81], [7], [""], ["  "]):
            with self.subTest(folders=folders):
                self.assertTrue(self.problem(dict(REQ, folders=folders)).startswith("A folder is a NAME"))
        for folders in ("Holiday", {"a": 1}, None):
            with self.subTest(folders=folders):
                self.assertEqual(self.problem(dict(REQ, folders=folders)), "Name at most 8 folders.", "not a list: refused, as before")
        self.assertEqual(self.problem({k: v for k, v in REQ.items() if k != "folders"}), "Name at most 8 folders.", "the part itself is still required: send [] for none")

    def test_a_request_with_no_folder_has_no_checklist(self):
        """Every checklist item must name one of the request's folders (20261127000300), so a request with no folder cannot carry a checklist: unchanged on purpose (said to CONNECT and WEB)."""
        for item in ({"what": "w", "folder": "Holiday 2025"}, {"what": "the launch, wide"}):
            with self.subTest(item=item):
                self.assertTrue(self.problem(dict(NO_FOLDER, checklist=[item])).startswith("A checklist item names a folder that is not"))
        self.assertIsNone(self.problem(dict(NO_FOLDER, checklist=[])), "an empty checklist is fine")
        self.assertIsNone(self.problem(dict(REQ, checklist=[{"what": "w", "folder": "Holiday 2025"}])), "with a folder, as before")

    def test_songs_are_still_refused_with_or_without_folders(self):
        for req in (dict(NO_FOLDER, song=True), dict(NO_FOLDER, mode="song"), dict(REQ, song=True)):
            with self.subTest(req=req.get("folders")):
                self.assertTrue(self.problem(req).startswith("Songs are not open"))

    def test_a_path_in_the_request_is_still_refused_with_no_folder(self):
        self.assertTrue(self.problem(dict(NO_FOLDER, note="see C:\\Users\\me\\clips")).startswith("A compilation request holds folder names"))

    # ------------------------------------------------------------------ voice match has its own switch
    def test_voice_match_reads_on_only_for_an_account_with_the_voicematch_switch(self):
        self.assertFalse(self.on(OTHER, "voice_match"), "off by default")
        self.switches(OTHER, ["compilations", "games", "perfectCity"])
        self.assertFalse(self.on(OTHER, "voice_match"), "another department's switch does not open it")
        self.switches(OTHER, ["voiceMatch"])
        self.assertTrue(self.on(OTHER, "voice_match"))
        self.assertFalse(self.on(THIRD, "voice_match"), "only that account")
        for dept in ("compilations", "games", "geo_intelligence"):
            self.assertFalse(self.on(OTHER, dept), "voiceMatch opens nothing else")
        self.assertFalse(self.on(OTHER, "voiceMatch"), "the department id is voice_match, not the switch name")

    def test_the_top_bar_shows_voice_match_working_for_that_account_once_the_department_row_exists(self):
        """voice_match has NO public.departments row today (the page owns it: PAGE_ONLY in assets/app-departments.js), so the switch alone shows nothing. Adding the row is NOT in this change:
        it would make the page offer the sign-up button to every invited account (app-departments.js line 294). With a row, the switch works like the other three."""
        self.switches(OTHER, ["voiceMatch"])
        self.assertIsNone(self.admin("select x.status from ryagram_private.departments_for(%s) x where x.id = 'voice_match'", OTHER), "no row: nothing on the bar")
        self.d().execute("insert into public.departments (id, label, status, needs_local_compute, sort) values ('voice_match', 'Voice Match', 'soon', false, 120)")
        self.assertEqual(self.admin("select x.status from ryagram_private.departments_for(%s) x where x.id = 'voice_match'", OTHER), "working")
        self.assertEqual(self.admin("select x.status from ryagram_private.departments_for(%s) x where x.id = 'voice_match'", THIRD), "soon")

    def test_the_other_three_maps_are_unchanged(self):
        self.switches(OTHER, ["compilations", "games", "perfectCity"])
        for dept in ("compilations", "games", "geo_intelligence"):
            self.assertTrue(self.on(OTHER, dept))
        self.assertFalse(self.on(OTHER, "studio"))

    def test_never_for_a_worker_or_nobody(self):
        self.switches(WORKER, ["voiceMatch"])
        self.assertFalse(self.on(WORKER, "voice_match"))
        self.assertFalse(self.admin("select coalesce(ryagram_private.department_switch_on(null, 'voice_match'), false)"))

    # ------------------------------------------------------------------ song mode's account lock
    def local(self, *who):
        for w in who:                                # the app signs in only for an account set to render on its own computer
            self.d().execute("insert into public.account_settings (owner_id, local_compute) values (%s, true) on conflict (owner_id) do update set local_compute = true", (w,))

    def account(self, token):
        return self.runner().one("select node_account(%s)", cfe.h(token))["account"]

    def test_the_app_reads_song_mode_true_only_for_an_account_with_the_songmode_switch(self):
        self.local(OTHER, THIRD)
        a, b = self.sign_in(OTHER, "A"), self.sign_in(THIRD, "B")
        self.assertIs(self.account(a)["song_mode"], False, "off by default")
        self.switches(OTHER, ["compilations", "voiceMatch", "perfectCity"])
        self.assertIs(self.account(a)["song_mode"], False, "other switches do not open it")
        self.switches(OTHER, ["songMode"])
        self.assertIs(self.account(a)["song_mode"], True)
        self.assertIs(self.account(b)["song_mode"], False, "only that account")
        self.switches(OTHER, [])
        self.assertIs(self.account(a)["song_mode"], False, "switched off again: false at once")

    def test_every_other_account_field_is_unchanged(self):
        self.local(OTHER)
        a = self.sign_in(OTHER, "Desk-PC")
        acc = self.account(a)
        self.assertEqual(sorted(acc), ["approved_until", "computer_name", "email", "local_compute", "song_mode"])
        self.assertEqual(acc["computer_name"], "Desk-PC")
        self.run_file(RB)
        self.assertEqual(sorted(self.account(a)), ["approved_until", "computer_name", "email", "local_compute"], "the undo takes the field away again")
        self.assertEqual({k: v for k, v in acc.items() if k != "song_mode"}, self.account(a))

    def test_never_song_mode_for_a_worker(self):
        self.switches(WORKER, ["songMode"])
        self.local(WORKER)
        try:
            t = self.sign_in(WORKER, "W")
        except psycopg.Error:
            return   # a worker cannot sign a computer in at all: nothing to read
        self.assertIs(self.account(t)["song_mode"], False)

    # ------------------------------------------------------------------ the migration, its check and its undo
    def test_no_api_role_can_call_either_function(self):
        self.run_file(RB)
        self.run_file(MIG)      # the grants the MIGRATION leaves: the template's 2B ledger file revokes every ryagram_private function after all migrations, which would hide a grant here
        for sig in (PROBLEM, SWITCH):
            for role in ("anon", "authenticated", "service_role"):
                with self.subTest(sig=sig, role=role):
                    self.assertFalse(self.admin(f"select has_function_privilege('{role}', '{sig}'::regprocedure, 'execute')"))

    def test_live_step_98_passes_after_and_says_stop_never_an_error_before(self):
        rows = self.check()
        self.assertEqual(rows[0][0], 1)
        self.assertTrue(rows[0][2], rows)
        self.assertTrue(rows[0][1].startswith("PASS"))
        self.assertEqual([r[0] for r in rows], [1, 2, 3, 4, 5, 6])
        self.run_file(RB)
        rows = self.check()
        self.assertTrue(rows[0][1].startswith("STOP"))
        self.assertEqual({r[0]: r[2] for r in rows}, {1: False, 2: False, 3: False, 4: True, 5: True, 6: False}, "before the change rows 2, 3 and 6 are false")

    def test_the_rollback_puts_both_texts_back_exactly_and_is_safe_twice(self):
        after = (self.fdef(PROBLEM), self.fdef(SWITCH), self.fdef(ACCOUNT))
        self.run_file(RB)
        before = (self.fdef(PROBLEM), self.fdef(SWITCH), self.fdef(ACCOUNT))
        self.assertIn("not between 1 and 8 then", before[0])
        self.assertIn("return 'Name 1 to 8 folders.';", before[0])
        self.assertNotIn("voiceMatch", before[1])
        self.assertNotIn("song_mode", before[2])
        self.assertEqual(self.problem(dict(REQ, folders=[])), "Name 1 to 8 folders.", "after the undo a folder is needed again")
        self.run_file(RB)
        self.assertEqual((self.fdef(PROBLEM), self.fdef(SWITCH), self.fdef(ACCOUNT)), before, "a second undo changes nothing")
        self.run_file(MIG)
        self.assertEqual((self.fdef(PROBLEM), self.fdef(SWITCH), self.fdef(ACCOUNT)), after, "the migration again gives exactly the same texts")
        self.run_file(MIG)
        self.assertEqual((self.fdef(PROBLEM), self.fdef(SWITCH), self.fdef(ACCOUNT)), after, "running it twice changes nothing")
        self.run_file(RB)
        self.assertEqual((self.fdef(PROBLEM), self.fdef(SWITCH), self.fdef(ACCOUNT)), before)

    def test_the_rollback_texts_equal_the_files_that_made_them(self):
        """The undo's old clauses are the exact lines of 20261127000300 and 20261127000250 (so the undo is the live text, not a near copy)."""
        self.run_file(RB)
        src300 = (core.ROOT / "migrations" / "20261127000300_compilations_for_everyone.sql").read_text(encoding="utf-8").replace("\r\n", "\n")
        src250 = (core.ROOT / "migrations" / "20261127000250_department_switches.sql").read_text(encoding="utf-8").replace("\r\n", "\n")
        line = "jsonb_array_length(p -> 'folders') not between 1 and 8 then   -- 8: the engine's own limit (FACES 11-27)\n    return 'Name 1 to 8 folders.';"
        self.assertIn(line, src300)
        self.assertIn(line, self.fdef(PROBLEM))
        self.assertIn("when 'geo_intelligence' then 'perfectCity' end)", src250)
        self.assertIn("when 'geo_intelligence' then 'perfectCity' end)", self.fdef(SWITCH))
        src_r9 = (core.ROOT / "migrations" / "20261021000100_r9_render_node.sql").read_text(encoding="utf-8").replace("\r\n", "\n")
        o3 = "'local_compute', coalesce((select s.local_compute from public.account_settings s where s.owner_id = me), false),\n    'approved_until'"
        self.assertIn(o3, src_r9)
        self.assertIn(o3, self.fdef(ACCOUNT))

    def test_the_migration_refuses_and_changes_nothing_when_a_function_is_not_the_expected_one(self):
        self.run_file(RB)
        drifted = self.fdef(PROBLEM).replace("not between 1 and 8 then", "not between 1 and 9 then")
        self.d().execute(drifted)
        before = (self.fdef(PROBLEM), self.fdef(SWITCH), self.fdef(ACCOUNT))
        with self.assertRaises(psycopg.Error) as cm:
            self.run_file(MIG)                       # the whole file, as pasted live: one transaction
        self.db.c.execute("rollback")              # the failed paste leaves its transaction open: end it as the editor would
        self.assertIn("compilation_request_problem is not the one this change expects", cm.exception.diag.message_primary)
        self.assertEqual((self.fdef(PROBLEM), self.fdef(SWITCH), self.fdef(ACCOUNT)), before, "nothing changed, the switch map included")

    def test_the_migration_refuses_when_the_account_call_is_not_the_expected_one(self):
        self.run_file(RB)
        self.d().execute(self.fdef(ACCOUNT).replace("'local_compute', coalesce(", "'local_compute', coalesce(false and "))
        before = (self.fdef(PROBLEM), self.fdef(SWITCH), self.fdef(ACCOUNT))
        with self.assertRaises(psycopg.Error) as cm:
            self.run_file(MIG)                       # the whole file, as pasted live: one transaction
        self.db.c.execute("rollback")              # the failed paste leaves its transaction open: end it as the editor would
        self.assertIn("node_account is not the one this change expects", cm.exception.diag.message_primary)
        self.assertEqual((self.fdef(PROBLEM), self.fdef(SWITCH), self.fdef(ACCOUNT)), before, "nothing changed, the other two included")

    def test_the_migration_refuses_when_the_switch_map_is_not_the_expected_one(self):
        self.run_file(RB)
        self.d().execute(self.fdef(SWITCH).replace("then 'perfectCity' end", "then 'perfectCity' else null end"))
        before = (self.fdef(PROBLEM), self.fdef(SWITCH), self.fdef(ACCOUNT))
        with self.assertRaises(psycopg.Error) as cm:
            self.run_file(MIG)                       # the whole file, as pasted live: one transaction
        self.db.c.execute("rollback")              # the failed paste leaves its transaction open: end it as the editor would
        self.assertIn("department_switch_on is not the one this change expects", cm.exception.diag.message_primary)
        self.assertEqual((self.fdef(PROBLEM), self.fdef(SWITCH), self.fdef(ACCOUNT)), before)


if __name__ == "__main__":
    unittest.main()
