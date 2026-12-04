"""NO PER-ACCOUNT CAP ON THE TRAINING REWARDS, ONE WEEKLY BUDGET (migrations/20261130000100_training_rewards_no_account_cap.sql, NOT APPLIED) on a local Postgres with every migration
and the 2B ledger. BUILDER 2026-11-30, Ryan 11-30 07:52 (proposals/RYAN-APPROVALS.md). Run from the repo root with TEMP/TMP on D::
<pgvenv>/Scripts/python -m unittest supabase/tests/test_training_no_account_cap_1130.py -v

What it proves, each with the opposite case beside it
  * checked matches: one account earns again and again in a day, past every old per-account number (the path's own and the ceiling's); with the change undone the same calls say day
  * the ONE weekly budget for everyone (free_render_ceiling.everyone_week_credits) still stops both paths; the paths' own weekly budget rows are no longer compared (0 does not stop,
    raising them does not help); raising the one budget opens it again
  * the guards stay: too few confirmed, a disagreeing repeat, a wrong known answer, a new account, once per request, and both off switches
  * calibrate rounds: calibrate_cap answers null whatever the old caps say; a round opens only while the one budget has room
  * live step 93 says PASS after and STOP before; the undo puts the five functions back with the EXACT text that defined them before; apply, undo, apply works
  * live step 94 says STOP while a known-answer bank is empty or small and PASS once both hold items
  * the file grants nothing private and ends with gate_apply
"""
import re
import sys
import unittest
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_calibrate_earn as cal  # noqa: E402
import test_compilations_for_everyone as comp  # noqa: E402
import test_match_labels_1128 as ml  # noqa: E402

OTHER, THIRD, RYAN = core.OTHER, comp.THIRD, cal.RYAN
MIG = core.ROOT / "migrations" / "20261130000100_training_rewards_no_account_cap.sql"
RB = core.ROOT / "rollbacks" / "20261130000100_training_rewards_no_account_cap_rollback.sql"
STEP93 = core.ROOT / "live-steps" / "93_training_no_account_cap_check.sql"
STEP94 = core.ROOT / "live-steps" / "94_training_switch_ready_check.sql"
C300 = core.ROOT / "migrations" / "20261129000300_free_render_ceiling.sql"
C400 = core.ROOT / "migrations" / "20261128000400_compilation_match_labels.sql"


def ceiling(t, **kw):
    for k, v in kw.items():
        t.d().execute(f"update ryagram_private.free_render_ceiling set {k} = %s where id", (v,))


class NoCapMatches(ml.MatchLabels):
    def setUp(self):
        super().setUp()                                                                    # MatchLabels undoes 20261130000100 (its suite pins the caps): put it back
        self.d().execute(MIG.read_text(encoding="utf-8"))
        ceiling(self, lifetime_credits=10, week_credits=3, day_credits=1, everyone_week_credits=30)   # the old proposals, now read by nothing per account
        self.rules(per_day=1, per_week=3, lifetime_credits=2, weekly_budget_credits=30)            # the path's own old numbers, low on purpose

    def earn(self, tok, who=OTHER):
        return self.good(tok, *self.build(tok, who=who))["not_earned"]

    def test_one_account_earns_past_every_old_per_account_number(self):
        self.on()
        tok = self.sign_in(OTHER)
        got = [self.earn(tok) for _ in range(5)]
        self.assertEqual(got, [None] * 5, "5 earns in one day: past 1 a day, 3 a week, 2 ever (the path's) and 1 a day, 3 a week (the ceiling's)")
        self.assertEqual(self.admin("select count(*) from public.match_label_awards where owner_id = %s", OTHER), 5)
        self.assertIsNone(self.mine()["lifetime_left"], "the read says there is no lifetime limit")
        self.d().execute(RB.read_text(encoding="utf-8"))                                  # the control: the change undone, the same account is stopped at once
        self.assertEqual(self.earn(tok), "week", "the ceiling's 3 a week answers first")
        self.assertEqual(self.mine()["lifetime_left"], 0, "and the path's own 2 ever is read again")

    def test_the_one_weekly_budget_stops_everyone_and_only_it_counts(self):
        self.on()
        self.on(THIRD)
        ceiling(self, everyone_week_credits=3)
        self.rules(weekly_budget_credits=0)                                                # the path's own budget is not compared any more: 0 stops nothing
        tok, tok3 = self.sign_in(OTHER), self.sign_in(THIRD)
        self.assertEqual([self.earn(tok), self.earn(tok), self.earn(tok3, THIRD)], [None, None, None])
        self.assertEqual(self.earn(tok3, THIRD), "budget", "everyone together: 2 + 1 = 3 of 3")
        self.assertEqual(self.earn(tok), "budget")
        self.rules(weekly_budget_credits=500)
        self.assertEqual(self.earn(tok), "budget", "raising the path's own row does not help: there is ONE budget")
        ceiling(self, everyone_week_credits=4)
        self.assertIsNone(self.earn(tok3, THIRD), "raising the one budget opens it")
        aid = self.admin("select max(id) from public.match_label_awards where owner_id = %s", THIRD)
        self.admin("select ryagram_private.match_label_award_cancel(%s, 'test: room back')", aid)
        self.assertIsNone(self.earn(tok, OTHER), "a cancelled award gives its room back")

    def test_the_guards_stay(self):
        self.on()
        tok = self.sign_in(OTHER)
        self.assertEqual(self.good(tok, *self.build(tok), confirmed=9, rejected=7)["not_earned"], "too_few")
        self.assertEqual(self.good(tok, *self.build(tok), repeat_agree=1)["not_earned"], "repeats")
        self.ex("insert into ryagram_private.calibrate_pack_answers (gold_id, answer) values ('pd-001', 'confirm')")
        self.assertEqual(self.good(tok, *self.build(tok), gold=[{"gold_id": "pd-001", "answer": "reject"}])["not_earned"], "known_answer")
        self.assertIsNone(self.good(tok, *self.build(tok), gold=[{"gold_id": "pd-001", "answer": "confirm"}])["not_earned"], "the control: the right known answer earns")
        pid, sha = self.build(tok)
        self.assertIsNone(self.good(tok, pid, sha)["not_earned"])
        self.assertEqual(self.good(tok, pid, sha)["not_earned"], "already_sent", "once per request")
        self.on(THIRD, days=2)
        tok3 = self.sign_in(THIRD)
        self.assertEqual(self.earn(tok3, THIRD), "account_new")
        self.rules(enabled=False)
        with self.assertRaises(psycopg.Error) as e:
            self.earn(tok)
        self.assertEqual(e.exception.sqlstate, "42501", "the off switch still refuses, saving nothing")


class NoCapCalibrate(cal.CalibrateEarn):
    def setUp(self):
        super().setUp()                                                                    # CalibrateEarn undoes 20261130000100: put it back
        self.d().execute(MIG.read_text(encoding="utf-8"))

    def cap(self, who):
        return self.d().execute("select ryagram_private.calibrate_cap(%s)", (who,)).fetchone()[0]

    def test_rounds_have_no_per_account_cap(self):
        self.items(gold=80)
        self.small(round_tenths=10, rounds_per_day=1, daily_cap_tenths=10, weekly_cap_tenths=10, lifetime_cap_tenths=10)
        ceiling(self, lifetime_credits=1, week_credits=1, day_credits=1, everyone_week_credits=500)
        self.ready(RYAN)
        for k in range(3):
            rid, _ = self.play(RYAN)
            self.assertEqual(self.result(rid), ("held", 10), f"round {k + 1}: paid, past 1 round a day and 1 credit ever")
        self.assertIsNone(self.cap(RYAN))
        self.d().execute(RB.read_text(encoding="utf-8"))                                  # the control: undone, the same account is capped
        self.assertEqual(self.cap(RYAN), "lifetime")
        r = self.one(RYAN, cal.ROUND)
        self.assertEqual(r["state"], "cap_reached", r)

    def test_a_round_opens_only_while_the_one_budget_has_room(self):
        self.items(gold=80)
        self.small(round_tenths=10, weekly_budget_credits=0)                                 # the path's own budget: not compared any more
        ceiling(self, everyone_week_credits=1)
        self.ready(RYAN)
        self.ready(cal.OTHER)
        self.start(RYAN)                                                                    # reserves the one credit of the one budget
        self.assertEqual(self.one(cal.OTHER, cal.ROUND)["state"], "budget_used", "the reservation holds the one budget")
        ceiling(self, everyone_week_credits=2)
        self.start(cal.OTHER)
        self.master(False)
        self.refused(cal.OTHER, cal.ROUND, code="42501")                                    # the master off switch: no round at all


class NoCapSteps(NoCapMatches):
    def test_step_93_and_the_exact_undo(self):
        step = STEP93.read_text(encoding="utf-8")
        rows = self.d().execute(step).fetchall()
        self.assertTrue(rows[0][1].startswith("PASS") and all(r[2] for r in rows), rows)
        self.d().execute(RB.read_text(encoding="utf-8"))
        rows = self.d().execute(step).fetchall()
        self.assertTrue(rows[0][1].startswith("STOP"), rows)
        self.assertEqual({r[0]: r[2] for r in rows[1:]}, {2: False, 3: False, 4: False, 5: False, 6: True}, "every changed rule reads false; the closed row stays closed")
        texts = {C300: ["ryagram_private.free_render_room(uuid,integer)", "ryagram_private.calibrate_cap(uuid)", "public.my_calibration_round_get()",
                        "public.node_calibrate_answers(text,uuid,text,integer,integer,integer,integer,integer,jsonb)"],
                 C400: ["public.my_match_labels_get()"]}
        for f, sigs in texts.items():
            src = f.read_text(encoding="utf-8").replace("\r\n", "\n")
            for sig in sigs:
                body = self.admin("select prosrc from pg_proc where oid = %s::regprocedure", sig).replace("\r", "").strip("\n")
                if body not in src:                                                        # gate_apply puts its one line first in a page call; the rest is the file's text exactly
                    body = body.replace("  perform ryagram_private.require_active();\n", "", 1)
                self.assertIn(body, src, f"{sig} is back with {f.name}'s exact text")
        self.d().execute(MIG.read_text(encoding="utf-8"))
        self.assertTrue(self.d().execute(step).fetchone()[1].startswith("PASS"), "forward again")

    def test_step_93_sees_each_per_account_limit_on_its_own(self):
        """One limit put back at a time (the rest of the change in place): its own row reads false. A row that checks several things must see each one."""
        mig = MIG.read_text(encoding="utf-8").replace("\r\n", "\n")
        step = STEP93.read_text(encoding="utf-8")

        def fn(head):
            i = mig.index(head)
            return mig[i:mig.index("\nend $$;\n", i) + len("\nend $$;\n")]
        room = fn("create or replace function ryagram_private.free_render_room(")
        answers = fn("create or replace function public.node_calibrate_answers(")
        room_mark = "  -- 20261130000100 (Ryan 11-30 07:52): NO per-account cap on the training rewards; only the ONE weekly budget for everyone below\n"
        ans_mark = "  elsif ryagram_private.free_render_room(me, r.credits_per_earn * 10) is not null then"
        backs = [
            (2, room, room_mark, "  if ryagram_private.free_render_used(p_owner, '-infinity') + p_tenths > c.lifetime_credits * 10 then return 'lifetime'; end if;\n"),
            (2, room, room_mark, "  if ryagram_private.free_render_used(p_owner, now() - interval '7 days') + p_tenths > c.week_credits * 10 then return 'week'; end if;\n"),
            (2, room, room_mark, "  if ryagram_private.free_render_used(p_owner, now() - interval '24 hours') + p_tenths > c.day_credits * 10 then return 'day'; end if;\n"),
            (5, answers, ans_mark, "  elsif ryagram_private.match_label_counted(me, '-infinity', true) + r.credits_per_earn > r.lifetime_credits then\n    why := 'lifetime';\n"),
            (5, answers, ans_mark, "  elsif ryagram_private.match_label_counted(me, now() - interval '7 days', false) >= r.per_week then\n    why := 'week';\n"),
            (5, answers, ans_mark, "  elsif ryagram_private.match_label_counted(me, now() - interval '24 hours', false) >= r.per_day then\n    why := 'day';\n"),
        ]
        for row, text, mark, line in backs:
            self.assertEqual(text.count(mark), 1, mark)
            self.d().execute(text.replace(mark, line + mark if row == 5 else mark + line))
            got = {r[0]: r[2] for r in self.d().execute(step).fetchall()}
            self.assertFalse(got[row], f"row {row} must see: {line.strip()[:70]}")
            self.assertFalse(got[1], "and the first row says STOP")
            self.d().execute(text)                                                         # the change again
            self.assertTrue(self.d().execute(step).fetchone()[2], "back to PASS")

    def test_step_94_stops_while_a_known_answer_bank_is_empty(self):
        step = STEP94.read_text(encoding="utf-8")
        rows = self.d().execute(step).fetchall()
        self.assertTrue(rows[0][1].startswith("STOP"), rows)
        self.assertEqual([r[2] for r in rows[1:]], [False, False], "both banks start empty (the pack key starts empty; no calibrate items)")
        for k in range(1, 6):
            self.ex("insert into ryagram_private.calibrate_pack_answers (gold_id, answer) values (%s, 'confirm')", f"pd-{k:03d}")
        self.ex("insert into ryagram_private.calibrate_pack_answers (gold_id, answer, retired) values ('pd-099', 'confirm', true)")
        self.assertFalse(self.d().execute(step).fetchall()[1][2], "5 in service and 1 retired is not enough")
        self.ex("insert into ryagram_private.calibrate_pack_answers (gold_id, answer) values ('pd-006', 'confirm')")
        rows = self.d().execute(step).fetchall()
        self.assertEqual([r[2] for r in rows[1:]], [True, False], "checked matches ready; calibrate's bank still empty")
        self.ex("update ryagram_private.calibrate_rules set min_gold_bank = 3")
        for g in range(3):
            self.ex("insert into ryagram_private.calibrate_items (task_kind, source_kind, licence_note, status, media_ref, choices, is_gold, gold_answer) "
                    "values ('is_phrase', 'public_domain', 'test clip, public domain', 'cleared', %s, '{yes,no}', true, 'yes')", f"pack-{g}")
        rows = self.d().execute(step).fetchall()
        self.assertTrue(rows[0][1].startswith("PASS") and all(r[2] for r in rows), rows)

    def test_the_file_grants_nothing_private_and_ends_with_gate_apply(self):
        t = MIG.read_text(encoding="utf-8")
        self.assertNotRegex(t, r"(?im)^\s*grant\s+execute\s+on\s+function\s+ryagram_private\.", "the file grants no private function")
        self.assertNotRegex(t, r"(?i)grant_credits\(", "the file pays nothing itself")
        self.assertTrue(re.search(r"select ryagram_private\.gate_apply\(\);[^\n]*\n\ncommit;\n$", t), "gate_apply is the last statement")
        for role in ("anon", "authenticated", "service_role"):
            self.assertFalse(self.admin("select has_function_privilege(%s, %s, %s)", role, "ryagram_private.free_render_room(uuid,integer)", "execute"), role)
            self.assertFalse(self.admin("select has_function_privilege(%s, %s, %s)", role, "ryagram_private.calibrate_cap(uuid)", "execute"), role)


# the inherited suites run in their own files: only this file's own tests run here
for _cls, _base in ((NoCapMatches, ml.MatchLabels), (NoCapCalibrate, cal.CalibrateEarn), (NoCapSteps, ml.MatchLabels)):
    for _name in [n for n in dir(_base) if n.startswith("test_")]:
        if _name not in _cls.__dict__:
            setattr(_cls, _name, None)
for _name in [n for n in NoCapMatches.__dict__ if n.startswith("test_")]:
    setattr(NoCapSteps, _name, None)
del _cls, _base, _name                                                                     # a TestCase class left in the module's names would be collected and run again

setUpModule = comp.setUpModule

if __name__ == "__main__":
    unittest.main()
