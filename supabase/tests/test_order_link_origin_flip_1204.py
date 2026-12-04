"""LIVE STEPS 102 (order delivery links move to https://ryagram.com) and 103 (back to https://uselai.com), on a local Postgres with every migration and step 96's migration.
BUILDER 2026-12-04, the domain move's flip of the one value order_status reads (CC1 15:33: together with SITE_URL on the functions). Run from the repo root with TEMP/TMP on D::
    pgvenv/Scripts/python -m unittest supabase/tests/test_order_link_origin_flip_1204.py -v

What it proves, each with the opposite case beside it
  * 102 moves a delivered order's link to https://ryagram.com and changes no other setting; twice is fine; 103 brings it back exactly; twice is fine
  * without step 96 (the column), both stop with one 'STOP:' sentence and change nothing
  * with an unexpected value in the row, both stop, name the value, and leave it as it was
  * both files carry no address and no secret, and each changes exactly one value with one update
"""
import re
import sys
import unittest
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_order_link_origin_1203 as o  # noqa: E402

TO = core.ROOT / "live-steps" / "102_order_link_origin_to_ryagram.sql"
BACK = core.ROOT / "live-steps" / "103_order_link_origin_back_to_uselai.sql"
setUpModule = o.setUpModule


class OriginFlip(o.OrderLinkOrigin):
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

    def stops(self, path, word):
        with self.assertRaises(psycopg.Error) as cm:
            self.run_file(path)
        self.db.c.execute("rollback")                                       # the file's own begin left the session in a failed block
        msg = cm.exception.diag.message_primary
        self.assertTrue(msg.startswith("STOP:"), msg)
        self.assertIn(word, msg)
        return msg

    def test_102_moves_the_link_to_ryagram_and_103_brings_it_back_each_safe_twice(self):
        oid = self.delivered()
        did = self.admin("select id from render_deliveries where order_id = %s", oid)
        before = self.other_settings()
        for _ in range(2):
            self.assertEqual(self.run_file(TO), [("https://ryagram.com",)])
            self.assertEqual(self.status(oid)["delivery"]["link"], f"https://ryagram.com/app/#/delivery/{did}")
            self.assertEqual(self.other_settings(), before, "no other setting moves")
        for _ in range(2):
            self.assertEqual(self.run_file(BACK), [("https://uselai.com",)])
            self.assertEqual(self.status(oid)["delivery"]["link"], f"https://uselai.com/app/#/delivery/{did}")
            self.assertEqual(self.other_settings(), before)

    def test_without_step_96_both_stop_and_change_nothing(self):
        self.sql(o.RB.read_text(encoding="utf-8"))
        self.assertFalse(self.has_column())
        self.stops(TO, "live step 96")
        self.stops(BACK, "live step 96")
        self.assertFalse(self.has_column(), "nothing was added")

    def test_an_unexpected_value_stops_both_names_it_and_stays(self):
        self.sql("update public.ops_settings set site_origin = 'https://other.example' where id")
        for p in (TO, BACK):
            with self.subTest(p.name):
                self.assertIn("https://other.example", self.stops(p, "neither"))
                self.assertEqual(self.origin(), "https://other.example", "nothing was changed")

    def test_the_files_hold_no_address_or_secret_and_change_one_value(self):
        for p in (TO, BACK):
            t = p.read_text(encoding="utf-8")
            self.assertNotIn("@", t, p.name)
            self.assertIsNone(re.search(r"(?i)(sk_live|service_role_key|password|secret\s*=)", t), p.name)
            code = "\n".join(l for l in t.splitlines() if not l.lstrip().startswith("--"))
            self.assertEqual(len(re.findall(r"(?i)\bupdate\s", code)), 1, p.name)
            self.assertEqual(len(re.findall(r"(?i)\b(insert|delete|alter|drop|create|grant|truncate)\b", code)), 0, p.name)


for _n in [n for n in dir(o.OrderLinkOrigin) if n.startswith("test")]:   # borrow the helpers, not the 1203 suite's own tests (they run in their own file)
    setattr(OriginFlip, _n, None)


if __name__ == "__main__":
    unittest.main()
