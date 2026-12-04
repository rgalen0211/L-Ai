"""ONE CEILING FOR EVERY FREE-RENDER PATH (migrations/20261129000300_free_render_ceiling.sql, NOT APPLIED) on a local Postgres with every migration and the 2B ledger. BUILDER 2026-11-29.
RENDERER 15:32: "Ryan should see ONE ceiling for free renders, not two". Run from the repo root with TEMP/TMP on D::
<pgvenv>/Scripts/python -m unittest supabase/tests/test_free_render_ceiling_1129.py -v

What it proves, each with the opposite case beside it
  * a credit from ONE path counts against the OTHER: a calibrate award fills the day, so checked matches earn nothing that day (day), and the other way round (calibrate_cap says day)
  * the lifetime and the 7-day limits count both paths together; everyone's awards count toward the shared weekly budget (budget); a cancelled or reversed award does not count;
    a calibrate round still open or waiting for consensus counts (it may still pay)
  * every grant_credits with a free-render reason sits in a file whose awards ask the ceiling (a new path that skips it fails here)
  * live step 91 says STOP before and PASS after; the undo puts the three functions back with the EXACT text that defined them before; apply, undo, apply works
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
import test_match_labels_1128 as ml  # noqa: E402
import test_2b_credits as credits  # noqa: E402

OTHER, THIRD = core.OTHER, comp.THIRD
MIG = core.ROOT / "migrations" / "20261129000300_free_render_ceiling.sql"
RB = core.ROOT / "rollbacks" / "20261129000300_free_render_ceiling_rollback.sql"
STEP91 = core.ROOT / "live-steps" / "91_free_render_ceiling_check.sql"
setUpModule = comp.setUpModule


class Ceiling(ml.MatchLabels):
    def setUp(self):
        super().setUp()                                                                   # MatchLabels lifts the ceiling for its own suite: put the proposals back
        self.ceiling(lifetime_credits=10, week_credits=3, day_credits=1, everyone_week_credits=30)
        self.rules(per_day=20, per_week=20, lifetime_credits=100, weekly_budget_credits=500)   # the checked-match path's own inner limits out of the way

    def ceiling(self, **kw):
        for k, v in kw.items():
            self.ex(f"update ryagram_private.free_render_ceiling set {k} = %s where id", v)

    def cal_award(self, who, tenths, ago="1 hour"):
        """A calibrate award, as the dashboard (the calibrate path's own suites prove how one is made)."""
        return self.admin("insert into public.calibrate_awards (owner_id, round_id, kind, tenths, release_at, created_at) "
                          "values (%s, gen_random_uuid(), 'award', %s, now(), now() - %s::interval) returning id", who, tenths, ago)

    def room(self, who, tenths=10):
        return self.admin("select ryagram_private.free_render_room(%s, %s)", who, tenths)

    def cap(self, who):
        return self.admin("select ryagram_private.calibrate_cap(%s)", who)

    def earn_labels(self, tok):
        return self.good(tok, *self.build(tok))

    # ------------------------------------------------------------------ the two paths count together
    def test_a_calibrate_award_fills_the_day_for_checked_matches(self):
        self.on()
        tok = self.sign_in(OTHER)
        self.cal_award(OTHER, 10)
        self.assertEqual(self.earn_labels(tok)["not_earned"], "day", "1 credit from calibrate today: the day is full for every path")
        self.ceiling(day_credits=2)
        self.assertIsNone(self.earn_labels(tok)["not_earned"], "the control: with room for 2 a day the checked match earns")

    def test_a_checked_match_award_fills_the_day_for_calibrate(self):
        self.on()
        tok = self.sign_in(OTHER)
        self.assertIsNone(self.cap(OTHER), "before: calibrate has room")
        self.assertIsNone(self.earn_labels(tok)["not_earned"])
        self.assertEqual(self.cap(OTHER), "day", "1 credit from checked matches today: calibrate's cap says day")
        self.ceiling(day_credits=50, week_credits=1)
        self.assertEqual(self.cap(OTHER), "week")
        self.ceiling(week_credits=50, lifetime_credits=1)
        self.assertEqual(self.cap(OTHER), "lifetime")

    def test_lifetime_and_week_count_both_paths(self):
        self.on()
        self.ceiling(day_credits=50, week_credits=50, lifetime_credits=2)
        tok = self.sign_in(OTHER)
        self.cal_award(OTHER, 10, ago="30 days")
        self.assertIsNone(self.earn_labels(tok)["not_earned"], "1 + 1 = 2: still room")
        self.assertEqual(self.earn_labels(tok)["not_earned"], "lifetime", "a third credit from any path passes 2 ever")
        self.assertEqual(self.cap(OTHER), "lifetime")
        self.ceiling(lifetime_credits=50, week_credits=1)
        self.assertEqual(self.room(OTHER), "week", "the checked match this week fills a 1-a-week ceiling; the 30-day-old calibrate award does not count in it")

    def test_everyone_together_share_the_weekly_budget(self):
        self.on()
        self.on(THIRD)
        self.ceiling(day_credits=50, week_credits=50, lifetime_credits=50, everyone_week_credits=2)
        self.cal_award(THIRD, 10, ago="1 minute")
        tok = self.sign_in(OTHER)
        self.assertIsNone(self.earn_labels(tok)["not_earned"], "1 (another person's calibrate) + 1 = 2")
        self.assertEqual(self.earn_labels(tok)["not_earned"], "budget", "everyone's awards together fill the week")
        self.assertEqual(self.room(THIRD), "budget", "and calibrate's round check sees the same budget")

    def test_cancelled_and_reversed_do_not_count_open_rounds_do(self):
        self.on()
        tok = self.sign_in(OTHER)
        aid = self.cal_award(OTHER, 10)
        self.assertEqual(self.room(OTHER), "day")
        self.admin("insert into public.calibrate_awards (owner_id, round_id, kind, tenths, reverses, note) select owner_id, round_id, 'reversal', -tenths, id, 'test reversal' "
                   "from public.calibrate_awards where id = %s returning id", aid)
        self.assertIsNone(self.room(OTHER), "a reversed calibrate award gives its room back")
        self.earn_labels(tok)
        self.assertEqual(self.room(OTHER), "day")
        mid = self.admin("select max(id) from public.match_label_awards")
        self.admin("select ryagram_private.match_label_award_cancel(%s, 'test cancel')", mid)
        self.assertIsNone(self.room(OTHER), "a cancelled checked-match award gives its room back")
        self.ex("insert into public.calibrate_rounds (owner_id, expires_at, items_total, budget_week, reserved_tenths) values (%s, now() + interval '20 minutes', 6, current_date, 10)", OTHER)
        self.assertEqual(self.room(OTHER), "day", "an open calibrate round's reservation counts: it may still pay")
        self.ex("update public.calibrate_rounds set expires_at = now() - interval '1 minute'")
        self.assertIsNone(self.room(OTHER), "a round that ran out does not")
        self.ex("update public.calibrate_rounds set finished_at = now(), tenths = 0, result = 'pending'")
        self.assertEqual(self.room(OTHER), "day", "a round waiting for consensus counts")

    def test_one_shared_lock_makes_awards_from_every_path_take_turns(self):
        """RENDERER 16:21 LOW: connection A asks the ceiling inside an open transaction (as an award does); connection B asking it too must WAIT for A, so it cannot
        see the same room. B gives up after a short lock_timeout, which is the proof it was waiting; once A ends, B gets its answer at once."""
        uri = credits._server.get_uri(database=self.name)
        with psycopg.connect(uri) as a, psycopg.connect(uri) as b:
            a.execute("select ryagram_private.free_render_room(%s, 10)", (OTHER,)).fetchone()          # A holds the shared lock until it commits
            b.execute("set lock_timeout = '300ms'")
            with self.assertRaises(psycopg.errors.LockNotAvailable):
                b.execute("select ryagram_private.free_render_room(%s, 10)", (THIRD,)).fetchone()
            b.rollback()
            self.assertEqual(b.execute("select count(*) from ryagram_private.free_render_ceiling").fetchone()[0], 1, "a plain read on B is not blocked")
            b.rollback()
            a.commit()
            b.execute("set lock_timeout = '300ms'")
            self.assertIsNone(b.execute("select ryagram_private.free_render_room(%s, 10)", (THIRD,)).fetchone()[0], "after A commits, B gets its answer")
            b.commit()

    # ------------------------------------------------------------------ every paying path goes through the ceiling
    def test_every_free_render_grant_sits_in_a_file_gated_by_the_ceiling(self):
        gated = {"20261127001100_calibrate_earn.sql", "20261128000400_compilation_match_labels.sql", "20261204000200_training_review_guard.sql"}   # their awards ask free_render_room (calibrate_cap, round_get, node_calibrate_answers)
        found = set()
        for f in sorted((core.ROOT / "migrations").glob("*.sql")):
            t = f.read_text(encoding="utf-8")
            if re.search(r"grant_credits\([^;]*'(Calibrate|Free render)", t):
                found.add(f.name)
        self.assertTrue(found, "the scan found the paying files")
        self.assertLessEqual(found, gated, f"a free-render grant outside the gated files: {sorted(found - gated)}")
        defs = {sig: self.admin("select pg_get_functiondef(%s::regprocedure)", sig) for sig in
                ("ryagram_private.calibrate_cap(uuid)", "public.my_calibration_round_get()", "public.node_calibrate_answers(text,uuid,text,integer,integer,integer,integer,integer,jsonb)")}
        for sig, d in defs.items():
            self.assertIn("free_render_room", d, sig)
        # the harness applies the 2B ledger after the migrations and that file revokes every private function, which would hide a grant this file made: the FILE grants nothing private
        self.assertNotRegex(MIG.read_text(encoding="utf-8"), r"(?im)^\s*grant\s+execute\s+on\s+function\s+ryagram_private\.", "the ceiling file grants no private function")
        for role in ("anon", "authenticated", "service_role"):
            self.assertFalse(self.admin("select has_function_privilege(%s, %s, %s)", role, "ryagram_private.free_render_room(uuid,integer)", "execute"), role)

    # ------------------------------------------------------------------ live step 91 and the exact undo
    def test_step_91_and_the_exact_undo(self):
        step = STEP91.read_text(encoding="utf-8")
        rows = self.d().execute(step).fetchall()
        self.assertTrue(rows[0][1].startswith("PASS") and all(r[2] for r in rows), rows)
        self.d().execute(RB.read_text(encoding="utf-8"))
        rows = self.d().execute(step).fetchall()
        self.assertTrue(rows[0][1].startswith("STOP"), rows)
        self.assertEqual([r[2] for r in rows[1:]], [False] * (len(rows) - 1), rows)
        texts = {"20261127001100_calibrate_earn.sql": "ryagram_private.calibrate_cap(uuid)", "20261129000200_calibrate_consensus_gold.sql": "public.my_calibration_round_get()",
                 "20261128000400_compilation_match_labels.sql": "public.node_calibrate_answers(text,uuid,text,integer,integer,integer,integer,integer,jsonb)"}
        for fname, sig in texts.items():
            src = (core.ROOT / "migrations" / fname).read_text(encoding="utf-8").replace("\r\n", "\n")
            body = self.admin("select prosrc from pg_proc where oid = %s::regprocedure", sig).replace("\r", "")
            self.assertIn(body.strip("\n"), src, f"{sig} is back with {fname}'s exact text")
        self.assertIsNone(self.admin("select to_regclass('ryagram_private.free_render_ceiling')::text"))
        self.d().execute(MIG.read_text(encoding="utf-8"))
        self.assertTrue(self.d().execute(step).fetchone()[1].startswith("PASS"), "forward again")


for _name in [n for n in dir(ml.MatchLabels) if n.startswith("test_")]:                   # the inherited suites run in their own files
    if _name not in Ceiling.__dict__:
        setattr(Ceiling, _name, None)

if __name__ == "__main__":
    unittest.main()
