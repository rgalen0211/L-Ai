"""THE TRAINING REWARDS' REVIEW GUARD (migrations/20261204000200_training_review_guard.sql, NOT APPLIED) on a local Postgres with every migration and the 2B ledger. BUILDER 2026-12-04.
Run from the repo root with TEMP/TMP on D:: <pgvenv>/Scripts/python -m unittest supabase/tests/test_training_review_guard_1204.py -v

What it proves, each with the opposite case beside it
  * checked matches: within the daily share an award is paid at once (zero hold); past it the award is NOT paid, stays held and waits in public.training_reviews; another
    account is not held by the first one's pay; Ryan's pay lets the next release pay it; Ryan's decline cancels it (never paid) and gives its budget back
  * calibrate rounds: the same through calibrate_release_due (the hold over, the tick pays within the share, holds past it; pay then pays, decline reverses it)
  * a decision is once only, needs words, and only an admin can list or decide; no API role reads the table or calls the check
  * the migration refuses in words and changes nothing if a release loop is not the expected one; twice changes nothing; the rollback puts both loops back EXACTLY
  * live step 99 says PASS after and STOP (never an error) before
"""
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
MIG = core.ROOT / "migrations" / "20261204000200_training_review_guard.sql"
RB = core.ROOT / "rollbacks" / "20261204000200_training_review_guard_rollback.sql"
STEP = core.ROOT / "live-steps" / "99_training_review_guard_check.sql"
NOCAP = core.ROOT / "migrations" / "20261130000100_training_rewards_no_account_cap.sql"
ML_FN = "ryagram_private.match_labels_release_owner(uuid)"
CAL_FN = "ryagram_private.calibrate_release_owner(uuid)"
DECIDE = "select public.admin_training_review_decide(%s, %s, %s, %s)"
setUpModule = ml.setUpModule


def fdef(t, sig):
    return t.d().execute(f"select replace(pg_get_functiondef('{sig}'::regprocedure), chr(13), '')").fetchone()[0]


def share(t, everyone, percent):
    t.d().execute("update ryagram_private.free_render_ceiling set everyone_week_credits = %s where id", (everyone,))
    t.d().execute("update ryagram_private.training_review_rules set day_share_percent = %s where id", (percent,))


def no_inherited_tests(cls, *bases):
    for b in bases:
        for name in dir(b):
            if name.startswith("test") and name not in cls.__dict__:
                setattr(cls, name, None)          # the borrowed suite's own tests are its own lane, not this one
    return cls


class GuardMatches(ml.MatchLabels):
    def setUp(self):
        super().setUp()                                                       # MatchLabels pins the older caps: put 20261130000100 back, the live rule
        self.d().execute(NOCAP.read_text(encoding="utf-8"))
        self.rules(hold_hours=0)
        share(self, 10, 10)                                                    # 10 credits a week for everyone, 10 % a day each: 1 credit a day an account

    def earn(self, tok, who=OTHER):
        return self.good(tok, *self.build(tok, who=who))["not_earned"]

    def granted(self, who):
        return self.admin("select coalesce(sum(amount), 0) from public.credit_ledger where owner_id = %s and pool = 'granted'", who)

    def waiting(self, who=OTHER):
        return self.admin("select count(*) from public.training_reviews where owner_id = %s and decision is null", who)

    def last_award(self, who=OTHER):
        return self.admin("select max(id) from public.match_label_awards where owner_id = %s", who)

    def test_within_the_share_it_pays_past_it_it_waits_for_ryan(self):
        self.on()
        tok = self.sign_in(OTHER)
        self.assertIsNone(self.earn(tok))
        self.assertEqual((self.granted(OTHER), self.waiting()), (1, 0), "1 credit of a 1-credit share: paid at once")
        self.assertIsNone(self.earn(tok), "the person sees the same answer: earned, held")
        self.assertEqual((self.granted(OTHER), self.waiting()), (1, 1), "the second is held for a review, not paid")
        row = self.admin("select path, tenths, paid_day_tenths from public.training_reviews where owner_id = %s", OTHER)
        self.assertEqual(tuple(row), ("match_labels", 10, 10))
        self.admin("select ryagram_private.match_labels_release_due()")
        self.assertEqual(self.granted(OTHER), 1, "a tick does not pay it either")

    def test_another_account_is_not_held_by_the_first_ones_pay(self):
        self.on()
        self.on(THIRD)
        tok, tok3 = self.sign_in(OTHER), self.sign_in(THIRD)
        self.earn(tok)
        self.earn(tok)
        self.assertIsNone(self.earn(tok3, THIRD))
        self.assertEqual((self.granted(THIRD), self.waiting(THIRD)), (1, 0))

    def test_a_bigger_share_pays_what_a_smaller_one_holds(self):
        share(self, 10, 30)                                                    # 3 credits a day
        self.on()
        tok = self.sign_in(OTHER)
        for _ in range(3):
            self.earn(tok)
        self.assertEqual((self.granted(OTHER), self.waiting()), (3, 0))
        self.earn(tok)
        self.assertEqual((self.granted(OTHER), self.waiting()), (3, 1))

    def test_ryans_pay_lets_the_next_release_pay_it(self):
        self.on()
        tok = self.sign_in(OTHER)
        self.earn(tok)
        self.earn(tok)
        aid = self.last_award()
        self.assertEqual(self.db.as_(RYAN).one(DECIDE, "match_labels", aid, True, "looked at it: real work"), "pay")
        self.admin("select ryagram_private.match_labels_release_due()")
        self.assertEqual(self.granted(OTHER), 2)
        self.assertEqual(self.admin("select count(*) from public.match_label_releases where award_id = %s", aid), 1)
        self.admin("select ryagram_private.match_labels_release_due()")
        self.assertEqual(self.granted(OTHER), 2, "paid once")

    def test_ryans_decline_cancels_it_never_paid_and_its_budget_comes_back(self):
        share(self, 2, 50)                                                     # 2 a week for everyone, 1 a day each
        self.on()
        self.on(THIRD)
        tok, tok3 = self.sign_in(OTHER), self.sign_in(THIRD)
        self.earn(tok)
        self.earn(tok)                                                         # held: the week's 2 are now both reserved
        self.assertEqual(self.earn(tok3, THIRD), "budget", "a held award still holds its share of the week")
        aid = self.last_award()
        self.assertEqual(self.db.as_(RYAN).one(DECIDE, "match_labels", aid, False, "the same clip ten times"), "decline")
        self.assertEqual(self.admin("select count(*) from public.match_label_cancels where award_id = %s and note like 'declined at review%%'", aid), 1, "cancelled at the decision")
        self.admin("select ryagram_private.match_labels_release_due()")
        self.assertEqual(self.granted(OTHER), 1, "never paid")
        self.assertIsNone(self.earn(tok3, THIRD), "its budget is free again")

    def test_a_decision_is_once_only_needs_words_and_only_an_admin_decides(self):
        self.on()
        tok = self.sign_in(OTHER)
        self.earn(tok)
        self.earn(tok)
        aid = self.last_award()
        for who in (OTHER, "anon", "service"):
            with self.subTest(who=who), self.assertRaises(psycopg.Error):
                self.db.as_(who).one(DECIDE, "match_labels", aid, True, "give it to me")
        with self.assertRaises(psycopg.Error):
            self.db.as_(OTHER).one("select count(*) from public.admin_training_review_list()")
        with self.assertRaises(psycopg.Error) as cm:
            self.db.as_(RYAN).one(DECIDE, "match_labels", aid, True, "")
        self.assertEqual(cm.exception.diag.message_primary, "Say why, in a few words.")
        with self.assertRaises(psycopg.Error) as cm:
            self.db.as_(RYAN).one(DECIDE, "match_labels", aid + 999, True, "not there")
        self.assertEqual(cm.exception.diag.message_primary, "No award with that number waits for a review.")
        self.db.as_(RYAN).one(DECIDE, "match_labels", aid, True, "fine")
        with self.assertRaises(psycopg.Error) as cm:
            self.db.as_(RYAN).one(DECIDE, "match_labels", aid, False, "changed my mind")
        self.assertEqual(cm.exception.diag.message_primary, "That award was already decided.")
        rows = self.db.as_(RYAN).c.execute("select path, award_id, account, credits, decision from public.admin_training_review_list()").fetchall()
        self.assertEqual([(r[0], r[1], r[4]) for r in rows], [("match_labels", aid, "pay")])
        self.assertIn("***", rows[0][2], "a masked address")

    def test_no_api_role_reads_the_table_or_calls_the_check(self):
        for role in ("anon", "authenticated", "service_role"):
            with self.subTest(role=role):
                self.assertFalse(self.admin(f"select has_table_privilege('{role}', 'public.training_reviews', 'select')"))
                self.assertFalse(self.admin(f"select has_function_privilege('{role}', 'ryagram_private.training_review_holds(text, bigint, uuid, int)'::regprocedure, 'execute')"))
        self.d().execute(RB.read_text(encoding="utf-8"))
        self.d().execute(MIG.read_text(encoding="utf-8"))                       # the grants the MIGRATION leaves (the template's ledger file revokes private functions after all migrations)
        for role in ("anon", "authenticated", "service_role"):
            for sig in ("ryagram_private.training_review_holds(text, bigint, uuid, int)", ML_FN, CAL_FN):
                with self.subTest(role=role, sig=sig):
                    self.assertFalse(self.admin(f"select has_function_privilege('{role}', '{sig}'::regprocedure, 'execute')"))
        self.assertTrue(self.admin("select has_function_privilege('authenticated', 'public.admin_training_review_decide(text, bigint, boolean, text)'::regprocedure, 'execute')"))
        self.assertFalse(self.admin("select has_function_privilege('anon', 'public.admin_training_review_decide(text, bigint, boolean, text)'::regprocedure, 'execute')"))

    # ------------------------------------------------------------------ the file, its check and its undo
    def test_the_rollback_puts_both_loops_back_exactly_and_twice_is_safe(self):
        after = (fdef(self, ML_FN), fdef(self, CAL_FN))
        self.d().execute(RB.read_text(encoding="utf-8"))
        before = (fdef(self, ML_FN), fdef(self, CAL_FN))
        self.assertNotIn("training_review_holds", before[0] + before[1])
        src400 = (core.ROOT / "migrations" / "20261128000400_compilation_match_labels.sql").read_text(encoding="utf-8").replace("\r\n", "\n")
        src1100 = (core.ROOT / "migrations" / "20261127001100_calibrate_earn.sql").read_text(encoding="utf-8").replace("\r\n", "\n")
        body = lambda d: d[d.index("$function$") + len("$function$"):d.rindex("$function$")]
        self.assertIn(body(before[0]).strip("\n"), src400, "the undo gives back the exact body 20261128000400 wrote")
        self.assertIn(body(before[1]).strip("\n"), src1100, "and the one 20261127001100 wrote")
        self.assertIsNone(self.admin("select to_regclass('public.training_reviews')"))
        self.d().execute(RB.read_text(encoding="utf-8"))
        self.assertEqual((fdef(self, ML_FN), fdef(self, CAL_FN)), before)
        self.d().execute(MIG.read_text(encoding="utf-8"))
        self.assertEqual((fdef(self, ML_FN), fdef(self, CAL_FN)), after)
        self.d().execute(MIG.read_text(encoding="utf-8").replace("create table", "create table if not exists").replace("insert into ryagram_private.training_review_rules default values;", "")
                         .replace("create function", "create or replace function"))
        self.assertEqual((fdef(self, ML_FN), fdef(self, CAL_FN)), after, "the loops are not changed twice")

    def test_a_windows_checkout_with_cr_lf_lines_applies_and_undoes_the_same(self):
        after = (fdef(self, ML_FN), fdef(self, CAL_FN))
        crlf = lambda p: p.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\n", "\r\n")
        try:
            self.d().execute(crlf(RB))
        except psycopg.Error as e:
            self.fail(f"the CR LF undo refused: {e}")
        self.assertNotIn("training_review_holds", fdef(self, ML_FN) + fdef(self, CAL_FN), "the CR LF undo found its clauses")
        try:
            self.d().execute(crlf(MIG))
        except psycopg.Error as e:
            self.fail(f"the CR LF change refused: {e}")
        self.assertEqual((fdef(self, ML_FN), fdef(self, CAL_FN)), after, "the CR LF change found its clauses and wrote the same text")

    def test_the_undo_refuses_rather_than_leave_a_loop_calling_a_dropped_guard(self):
        self.d().execute(fdef(self, ML_FN).replace("a.credits * 10);   -- 20261204000200", "a.credits * 10 + 0);   -- 20261204000200"))
        with self.assertRaises(psycopg.Error) as cm:
            self.d().execute(RB.read_text(encoding="utf-8"))
        self.db.c.execute("rollback")
        self.assertIn("calls the review guard in a way this undo does not expect", cm.exception.diag.message_primary)
        self.assertIsNotNone(self.admin("select to_regprocedure('ryagram_private.training_review_holds(text, bigint, uuid, int)')"), "the guard is still there")

    def test_live_step_99_passes_after_and_says_stop_never_an_error_before(self):
        rows = self.d().execute(STEP.read_text(encoding="utf-8")).fetchall()
        self.assertTrue(rows[0][1].startswith("PASS") and all(r[2] for r in rows), rows)
        self.d().execute(RB.read_text(encoding="utf-8"))
        rows = self.d().execute(STEP.read_text(encoding="utf-8")).fetchall()
        self.assertTrue(rows[0][1].startswith("STOP"), rows)

    def test_the_migration_refuses_and_changes_nothing_when_a_loop_is_not_the_expected_one(self):
        for sig, old, new, word in ((ML_FN, "'Free render: checked the matches of a compilation'", "'Free render: checked matches'", "match_labels_release_owner"),
                                    (CAL_FN, "insert into public.calibrate_releases (award_id, owner_id) values (a.id, p_owner);",
                                     "insert into public.calibrate_releases (owner_id, award_id) values (p_owner, a.id);", "calibrate_release_owner")):
            with self.subTest(fn=word):
                self.d().execute(RB.read_text(encoding="utf-8"))
                self.d().execute(fdef(self, sig).replace(old, new))
                before = (fdef(self, ML_FN), fdef(self, CAL_FN))
                with self.assertRaises(psycopg.Error) as cm:
                    self.d().execute(MIG.read_text(encoding="utf-8"))
                self.db.c.execute("rollback")
                self.assertIn(f"{word} is not the one this change expects", cm.exception.diag.message_primary)
                self.assertEqual((fdef(self, ML_FN), fdef(self, CAL_FN)), before)
                self.assertIsNone(self.admin("select to_regclass('public.training_reviews')"), "one transaction: no table either")
                self.d().execute(fdef(self, sig).replace(new, old))


no_inherited_tests(GuardMatches, ml.MatchLabels)


class GuardCalibrate(cal.CalibrateEarn):
    def setUp(self):
        super().setUp()
        self.d().execute(NOCAP.read_text(encoding="utf-8"))
        self.d().execute("insert into public.app_admins (user_id, note) values (%s, 'test') on conflict do nothing", (RYAN,))

    def round_award(self, percent):
        self.items()
        self.small(round_tenths=10, hold_hours=24)
        share(self, 10, percent)
        self.ready(RYAN)
        rid, _ = self.play(RYAN)
        self.assertEqual(self.result(rid)[0], "held")
        self.due(rid)
        return rid

    def test_a_round_within_the_share_is_paid_at_the_tick(self):
        self.round_award(100)                                                  # 10 credits a day: a 1-credit round pays
        self.d().execute(cal.TICK)
        self.assertEqual(self.granted(RYAN), 1)
        self.assertEqual(self.d().execute("select count(*) from public.training_reviews").fetchone()[0], 0)

    def test_past_the_share_the_round_waits_then_pay_pays_it(self):
        rid = self.round_award(5)                                              # half a credit a day: a 1-credit round waits
        self.d().execute(cal.TICK)
        self.assertEqual(self.granted(RYAN), 0)
        aid = self.award_of(rid)
        self.assertEqual(self.d().execute("select path, tenths from public.training_reviews where award_id = %s", (aid,)).fetchone(), ("calibrate", 10))
        self.assertEqual(self.db.as_(RYAN).one(DECIDE, "calibrate", aid, True, "a real round"), "pay")
        self.d().execute(cal.TICK)
        self.assertEqual(self.granted(RYAN), 1)

    def test_a_taken_back_award_never_makes_the_day_negative(self):
        rid = self.round_award(100)
        self.d().execute(cal.TICK)
        aid = self.award_of(rid)
        self.d().execute("insert into public.calibrate_credit_moves (owner_id, award_id, credits, ledger_id) values (%s, %s, -3, -424242)", (RYAN, aid))   # a take-back bigger than the pay
        share(self, 10, 1)                                                     # 1 tenth a day: any award is past it
        self.assertTrue(self.d().execute("select ryagram_private.training_review_holds('calibrate', 987654, %s, 5)", (RYAN,)).fetchone()[0], "held, not crashed")
        self.assertEqual(self.d().execute("select paid_day_tenths from public.training_reviews where award_id = 987654").fetchone()[0], 0, "the day counts 0, never below")
        share(self, 10, 100)
        self.assertFalse(self.d().execute("select ryagram_private.training_review_holds('calibrate', 987655, %s, 10)", (RYAN,)).fetchone()[0],
                         "10 credits a day: the take-back gives no extra room, and the 1 paid still counts as 0 here, not -2")

    def test_past_the_share_decline_reverses_it_and_it_is_never_paid(self):
        rid = self.round_award(5)
        self.d().execute(cal.TICK)
        aid = self.award_of(rid)
        self.assertEqual(self.db.as_(RYAN).one(DECIDE, "calibrate", aid, False, "answers too fast"), "decline")
        self.assertEqual(self.d().execute("select count(*) from public.calibrate_awards where reverses = %s and note like 'declined at review%%'", (aid,)).fetchone()[0], 1,
                         "reversed at the decision")
        self.d().execute(cal.TICK)
        self.assertEqual(self.granted(RYAN), 0)


no_inherited_tests(GuardCalibrate, cal.CalibrateEarn)


if __name__ == "__main__":
    unittest.main()
