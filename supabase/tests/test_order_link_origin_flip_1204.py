"""LIVE STEPS 102 (a read-only check that order delivery links are on https://ryagram.com) and 103 (RETIRED: it used to set them back to https://uselai.com),
on a local Postgres with every migration and step 96's migration. BUILDER 2026-12-04; 12-06 under Ryan's 21:24 decision that uselai.com is shut down at its
next renewal: migration 20261203000200's default is https://ryagram.com, so applying it moves the links and no step writes the value any more.
Run from the repo root with TEMP/TMP on D::
    pgvenv/Scripts/python -m unittest supabase/tests/test_order_link_origin_flip_1204.py -v

What it proves, each with the opposite case beside it
  * right after the migration 102 answers https://ryagram.com, a delivered order's link is on https://ryagram.com, and 102 changes nothing; twice is fine
  * with https://uselai.com (or anything else) in the row, 102 stops with one 'STOP:' sentence that names the value, and the value stays as it was
  * without step 96 (the column), 102 stops and changes nothing
  * 103 always stops with 'STOP: live step 103 is retired' and changes nothing: on ryagram.com, on uselai.com, on another value, without the column
  * both files carry no address and no secret, and neither has a single write statement
"""
import re
import sys
import unittest
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_order_link_origin_1203 as o  # noqa: E402

CHECK102 = core.ROOT / "live-steps" / "102_order_link_origin_to_ryagram.sql"
RETIRED103 = core.ROOT / "live-steps" / "103_order_link_origin_back_to_uselai.sql"
setUpModule = o.setUpModule


class OriginCheck(o.OrderLinkOrigin):
    def run_file(self, path):
        cur = self.sql(path.read_text(encoding="utf-8"))
        rows = None
        while True:                                                         # several statements: the read at the end is the last result with rows
            if cur.description is not None:
                rows = cur.fetchall()
            if not cur.nextset():
                return rows

    def origin(self):
        return self.sql("select site_origin from public.ops_settings where id").fetchone()[0]

    def row(self):
        return self.sql("select to_jsonb(s) from public.ops_settings s where s.id").fetchone()[0]

    def stops(self, path, word):
        with self.assertRaises(psycopg.Error) as cm:
            self.run_file(path)
        self.db.c.execute("rollback")                                       # end any failed block the error left
        msg = cm.exception.diag.message_primary
        self.assertTrue(msg.startswith("STOP:"), msg)
        self.assertIn(word, msg)
        return msg

    def test_102_confirms_ryagram_right_after_the_migration_and_changes_nothing(self):
        oid = self.delivered()
        did = self.admin("select id from render_deliveries where order_id = %s", oid)
        before = self.row()
        self.assertEqual(before["site_origin"], "https://ryagram.com", "the migration's default alone put the links on ryagram.com")
        for _ in range(2):
            self.assertEqual(self.run_file(CHECK102), [("https://ryagram.com",)])
            self.assertEqual(self.status(oid)["delivery"]["link"], f"https://ryagram.com/app/#/delivery/{did}")
            self.assertEqual(self.row(), before, "102 changes no setting at all")

    def test_102_stops_on_uselai_or_any_other_value_names_it_and_leaves_it(self):
        for wrong in ("https://uselai.com", "https://other.example"):
            with self.subTest(wrong):
                self.sql("update public.ops_settings set site_origin = %s where id", wrong)
                before = self.row()
                self.assertIn(wrong, self.stops(CHECK102, "not https://ryagram.com"))
                self.assertEqual(self.origin(), wrong, "102 never writes the value")
                self.assertEqual(self.row(), before)

    def test_without_step_96_102_stops_and_changes_nothing(self):
        self.sql(o.RB.read_text(encoding="utf-8"))
        self.assertFalse(self.has_column())
        self.stops(CHECK102, "live step 96")
        self.assertFalse(self.has_column(), "nothing was added")

    def test_103_is_retired_it_always_stops_and_changes_nothing(self):
        oid = self.delivered()
        did = self.admin("select id from render_deliveries where order_id = %s", oid)
        for value in ("https://ryagram.com", "https://uselai.com", "https://other.example"):
            with self.subTest(value):
                self.sql("update public.ops_settings set site_origin = %s where id", value)
                before = self.row()
                self.stops(RETIRED103, "live step 103 is retired")
                self.assertEqual(self.row(), before, "103 changes nothing")
        self.sql("update public.ops_settings set site_origin = 'https://ryagram.com' where id")
        self.stops(RETIRED103, "live step 103 is retired")
        self.assertEqual(self.status(oid)["delivery"]["link"], f"https://ryagram.com/app/#/delivery/{did}", "the links stay on ryagram.com")
        self.sql(o.RB.read_text(encoding="utf-8"))
        self.stops(RETIRED103, "live step 103 is retired")
        self.assertFalse(self.has_column(), "nothing was added")

    def test_the_files_hold_no_address_or_secret_and_write_nothing(self):
        for p in (CHECK102, RETIRED103):
            t = p.read_text(encoding="utf-8")
            self.assertNotIn("@", t, p.name)
            self.assertIsNone(re.search(r"(?i)(sk_live|service_role_key|password|secret\s*=)", t), p.name)
            code = "\n".join(l for l in t.splitlines() if not l.lstrip().startswith("--"))
            self.assertEqual(len(re.findall(r"(?i)\b(update|insert|delete|alter|drop|create|grant|revoke|truncate|commit)\b", code)), 0, p.name)
            self.assertNotIn("uselai", code.split("raise exception")[0], p.name + ": no code (only a STOP sentence) names uselai")


for _n in [n for n in dir(o.OrderLinkOrigin) if n.startswith("test")]:   # borrow the helpers, not the 1203 suite's own tests (they run in their own file)
    setattr(OriginCheck, _n, None)


if __name__ == "__main__":
    unittest.main()
