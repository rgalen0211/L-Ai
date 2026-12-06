"""THE AI EDITOR'S CAP MESSAGE NAMES TODAY'S CONTACT ADDRESS (migrations/20261206000100_ai_turn_contact.sql, NOT APPLIED), on a local Postgres with
every migration. BUILDER 2026-12-06. Run from the repo root with TEMP/TMP on D::
    <pgvenv>/Scripts/python -m unittest supabase/tests/test_ai_turn_contact_1206.py -v

What it proves, each with the opposite case beside it
  * the per-film cap refuses with PT429 and the message names the address in tests/contact-address.json, not the old mailbox; with the change
    undone (the exact rollback) the same call names the old mailbox again
  * nothing else in the function moved: the switch (PT503), the daily limit (PT429, its own words) and an ordinary turn behave as before
  * live step 104 says PASS after and STOP before (rows 2 and 3 false, row 4 true); the undo restores 20261010000100's exact text; apply, undo, apply works
  * the file grants nothing and ends with gate_apply
"""
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402

RYAN = core.RYAN
MIG = core.ROOT / "migrations" / "20261206000100_ai_turn_contact.sql"
RB = core.ROOT / "rollbacks" / "20261206000100_ai_turn_contact_rollback.sql"
STEP = core.ROOT / "live-steps" / "104_ai_turn_contact_check.sql"
OPS = core.ROOT / "migrations" / "20261010000100_ops_readiness.sql"
CONTACT = json.loads((core.ROOT.parent / "tests" / "contact-address.json").read_text(encoding="utf-8"))["address"]
OLD = "ryagram" + chr(64) + "uselai.com"
CAP_SENTENCE = "The editor has done a lot of work on this film. Please continue by hand, or write to "


def setUpModule():
    core.setUpModule()


class AiTurnContact(core.Base):
    def setUp(self):
        super().setUp()
        d = self.db.as_(RYAN)
        self.pid = d.one("insert into projects (title) values ('p') returning id")
        self.vid = d.one("select id from create_version(%s)", self.pid)

    def svc(self, sql, *args):
        return self.db.as_("service").one(sql, *args)

    def switch(self, on=True, **caps):
        sets = ", ".join([f"ai_enabled = {'true' if on else 'false'}"] + [f"{k} = {v}" for k, v in caps.items()])
        self.db.as_(None).one(f"update control set {sets} returning 1")

    def run_file(self, path):
        self.db.as_(None).c.execute(path.read_text(encoding="utf-8"))

    def refused(self):
        s = self.svc("select id from ai_session_for(%s, %s)", RYAN, self.vid)
        with self.assertRaises(core.psycopg.Error) as err:
            self.svc("select ai_reserve_turn(%s, %s)", RYAN, s)
        return err.exception.sqlstate, err.exception.diag.message_primary

    def test_the_cap_message_names_the_contact_constant_and_the_undo_brings_the_old_one_back(self):
        self.switch(True)                                                                  # the cap must stay above 0 (a check constraint): spend a little first
        s = self.svc("select id from ai_session_for(%s, %s)", RYAN, self.vid)
        t = self.svc("select ai_reserve_turn(%s, %s)", RYAN, s)
        usage = {"model": "claude-haiku-4-5", "message_id": "msg_1", "input_tokens": 1000, "output_tokens": 200, "cache_read_input_tokens": 0,
                 "cache_creation_input_tokens": 0, "tool_calls": 0, "stop_reason": "end_turn", "latency_ms": 1, "tool_log": []}
        self.assertGreater(float(self.svc("select ai_record_usage(%s, %s::jsonb)", t, json.dumps(usage))), 0.001)
        self.switch(True, ai_project_cap_usd=0.001)                                        # spent (0.002) >= cap: the per-film cap answers
        code, msg = self.refused()
        self.assertEqual((code, msg), ("PT429", CAP_SENTENCE + CONTACT + "."))
        self.assertNotIn(OLD, msg)
        self.run_file(RB)                                                                  # the control: the change undone
        self.assertEqual(self.refused(), ("PT429", CAP_SENTENCE + OLD + "."), "the rollback is the old text")
        self.run_file(MIG)
        self.assertEqual(self.refused(), ("PT429", CAP_SENTENCE + CONTACT + "."), "forward again")

    def test_nothing_else_in_the_function_moved(self):
        code, msg = self.refused()                                                         # switched off by default
        self.assertEqual((code, msg), ("PT503", "The AI editor is switched off."))
        self.switch(True, ai_turns_per_day=1)
        s = self.svc("select id from ai_session_for(%s, %s)", RYAN, self.vid)
        self.assertIsNotNone(self.svc("select ai_reserve_turn(%s, %s)", RYAN, s), "an ordinary turn is reserved")
        code, msg = self.refused()
        self.assertEqual((code, msg), ("PT429", "You have reached today's limit for the editor. It resets over the next 24 hours."))

    def test_step_104_and_the_exact_undo(self):
        step = STEP.read_text(encoding="utf-8")
        rows = self.db.as_(None).c.execute(step).fetchall()
        self.assertTrue(rows[0][1].startswith("PASS") and all(r[2] for r in rows), rows)
        self.run_file(RB)
        rows = self.db.as_(None).c.execute(step).fetchall()
        self.assertTrue(rows[0][1].startswith("STOP"), rows)
        self.assertEqual({r[0]: r[2] for r in rows[1:]}, {2: False, 3: False, 4: True}, "the two address rows read false; the rest-of-the-function row stays true")
        src = OPS.read_text(encoding="utf-8").replace("\r\n", "\n")
        body = self.db.as_(None).one("select prosrc from pg_proc where oid = 'public.ai_reserve_turn(uuid,uuid)'::regprocedure").replace("\r", "").strip("\n")
        self.assertIn(body, src, "the undo puts back 20261010000100's exact text")
        self.run_file(MIG)
        self.assertTrue(self.db.as_(None).c.execute(step).fetchall()[0][1].startswith("PASS"), "forward again")

    def test_step_104_sees_the_old_address_on_its_own(self):
        """MUST-FAIL for the after-check: the new sentence kept but the old mailbox added elsewhere in the function makes row 2 false."""
        planted = MIG.read_text(encoding="utf-8").replace("'The AI editor is switched off.'", "'The AI editor is switched off. Ask " + OLD + ".'", 1)
        self.assertNotEqual(planted, MIG.read_text(encoding="utf-8"))
        self.db.as_(None).c.execute(planted)
        rows = self.db.as_(None).c.execute(STEP.read_text(encoding="utf-8")).fetchall()
        self.assertEqual((rows[0][1][:4], {r[0]: r[2] for r in rows[1:]}), ("STOP", {2: False, 3: True, 4: True}))

    def test_the_file_grants_nothing_and_ends_with_gate_apply(self):
        t = MIG.read_text(encoding="utf-8")
        code = re.sub(r"(?m)--.*$", "", t)                                                 # the statements only, not the comments
        self.assertNotRegex(code, r"(?i)\bgrant\b", "the file grants nothing (create or replace keeps the grants)")
        outside = re.sub(r"(?s)\$\$.*?\$\$", "", code)                                     # the function's own body (it reserves a turn) is not the file's own statements
        self.assertNotRegex(outside, r"(?i)\bcreate\s+(table|index)|\balter\s+table|\binsert\s+into|\bupdate\s+public\.", "no table, no data")
        self.assertEqual(len(re.findall(r"(?i)create or replace function", code)), 1, "one function only")
        self.assertTrue(re.search(r"select ryagram_private\.gate_apply\(\);[^\n]*\n\ncommit;\n$", t), "gate_apply is the last statement")


if __name__ == "__main__":
    unittest.main()
