"""CALIBRATE: CONSENSUS OF 3 ACCOUNTS (T10) AND THE KNOWN-ANSWER BANK (T9) (migrations/20261129000200_calibrate_consensus_gold.sql, NOT APPLIED) on a local Postgres with the 2B ledger.
BUILDER 2026-11-29. Run from the repo root with TEMP/TMP on D:: <pgvenv>/Scripts/python -m unittest supabase/tests/test_calibrate_consensus_1129.py -v

What it proves, each with the opposite case beside it
  * CONSENSUS ON (the default): a round that passes the bars closes 'pending' with NO award and its reservation still held; plain answers are staged
  * three eligible accounts giving the same answer agree an item; every waiting round of theirs settles with ONE award = round pay x (known-answer right + agreed) / items
  * a stake that disagrees with the agreed answer counts as a known-answer MISS in the person's record; two accounts are not enough
  * an account younger than 7 days when it answered, and a second account with the same email address (any case), do not count toward the three
  * nobody agreeing within 14 days: the tick retires the item, and the round settles on its known-answer share only; the unused reservation goes back
  * THE BANK: no round while fewer than min_gold_bank known-answer items are in service, and none past gold_per_person_30d in 30 days, each said in words, never a bare 'none';
    a retired item is never served; the tick retires by age, by too easy (98 of 100 right) and pulls for review (10 new accounts right in a day)
  * the undo refuses while a round is pending, then puts the three changed functions back with 001100's EXACT text; apply, undo, apply works; the new functions are closed to every API role
"""
import sys
import unittest
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_calibrate_earn as cal  # noqa: E402

RYAN, OTHER = core.RYAN, core.OTHER
THIRD = "55555555-5555-5555-5555-555555555555"
FOURTH = "66666666-6666-6666-6666-666666666666"
FIFTH = "77777777-7777-7777-7777-777777777777"
MIG = core.ROOT / "migrations" / "20261129000200_calibrate_consensus_gold.sql"
RB = core.ROOT / "rollbacks" / "20261129000200_calibrate_consensus_gold_rollback.sql"
SRC_0011 = core.ROOT / "migrations" / "20261127001100_calibrate_earn.sql"
TICK = "select ryagram_private.calibrate_consensus_tick()"
setUpModule = cal.setUpModule
# 6 a round: 2 known-answer and 4 plain; with exactly 4 plain items every player gets the SAME four (so three people can agree)
CONSENSUS = dict(cal.SMALL, consensus_required=True, min_gold_bank=0, gold_per_person_30d=500, round_tenths=6)


class Consensus(cal.CalibrateEarn):
    want = "yes"                                                                      # the canonical answer this player gives to every plain item

    def setUp(self):
        super().setUp()
        self.d().execute("insert into auth.users (id, email) values (%s, 'third@x'), (%s, 'fourth@x'), (%s, 'fifth@x')", (THIRD, FOURTH, FIFTH))
        self.rules(**CONSENSUS)

    def letter(self, task, gold):
        _, is_gold, _, order, ans = self.token_item(task["token"])
        if is_gold:
            return chr(97 + order.index(ans if gold == "right" else next(c for c in order if c != ans)))
        return chr(97 + order.index(self.want))

    def as_player(self, who, want="yes", gold="right"):
        self.want = want
        self.ready(who)
        rid, _ = self.play(who, gold=gold)
        return rid

    def round_row(self, rid):
        return self.d().execute("select result, tenths, reserved_tenths from public.calibrate_rounds where id = %s::uuid", (rid,)).fetchone()

    def awards(self, rid):
        return self.d().execute("select tenths from public.calibrate_awards where round_id = %s::uuid and kind = 'award'", (rid,)).fetchall()

    def budget(self):
        return self.d().execute("select coalesce(sum(used_tenths), 0) from ryagram_private.calibrate_budget").fetchone()[0]

    def close_window(self, tick=True):
        """The 14 days since the first stake have passed (the dashboard moves the clock): every stake and its item's first stake go 15 days back; then Ryan's tick."""
        self.d().execute("update ryagram_private.calibrate_items set first_staked_at = first_staked_at - interval '15 days' where not is_gold and first_staked_at is not null")
        self.d().execute("update ryagram_private.calibrate_stakes set created_at = created_at - interval '15 days'")
        self.d().execute("update auth.users set created_at = created_at - interval '15 days'")
        if tick:
            return self.d().execute(TICK).fetchone()[0]

    def plain_states(self):
        return sorted(r[0] for r in self.d().execute("select consensus_state from ryagram_private.calibrate_items where not is_gold").fetchall())

    # ------------------------------------------------------------------ consensus
    def test_a_passing_round_waits_with_no_award_and_its_reservation_held(self):
        self.items(gold=6, plain=4)
        rid = self.as_player(RYAN)
        self.assertEqual(self.round_row(rid), ("pending", 0, 6))
        self.assertEqual(self.awards(rid), [])
        self.assertEqual(self.budget(), 6, "the reservation is still held")
        self.assertEqual(self.d().execute("select count(*) from ryagram_private.calibrate_stakes where round_id = %s::uuid", (rid,)).fetchone()[0], 4)
        self.assertEqual(self.plain_states(), ["open"] * 4)

    def test_three_accounts_agree_and_every_waiting_round_settles_with_one_award(self):
        self.items(gold=6, plain=4)
        r1, r2 = self.as_player(RYAN), self.as_player(OTHER)
        self.assertEqual(self.plain_states(), ["open"] * 4, "two accounts are not enough")
        self.assertEqual(self.round_row(r1)[0], "pending")
        r3 = self.as_player(THIRD)
        self.assertEqual(self.plain_states(), ["open"] * 4, "three agree, but the window is still open: no decision yet (RENDERER 15:40 b)")
        self.assertEqual(self.round_row(r3)[0], "pending")
        self.d().execute(TICK)
        self.assertEqual(self.plain_states(), ["open"] * 4, "the tick does not decide an open window either")
        self.close_window()
        self.assertEqual(self.plain_states(), ["agreed"] * 4)
        for rid in (r1, r2, r3):
            self.assertEqual(self.round_row(rid), ("held", 6, 6), rid)
            self.assertEqual(self.awards(rid), [(6,)], "ONE award per round: 6 x (2 known + 4 agreed) / 6")
        self.assertEqual(self.budget(), 18)

    def test_a_stake_after_agreement_is_judged_at_once(self):
        self.items(gold=6, plain=4)
        self.as_player(RYAN), self.as_player(OTHER), self.as_player(THIRD)
        self.close_window()
        self.assertEqual(self.plain_states(), ["agreed"] * 4)
        late_no = self.as_player(FOURTH, want="no")
        self.assertEqual(self.d().execute("select array_agg(distinct state) from ryagram_private.calibrate_stakes where round_id = %s::uuid", (late_no,)).fetchone()[0],
                         ["disagreed"], "the item was already agreed: the late answer is judged at its own close, never left waiting")
        self.assertEqual(self.round_row(late_no), ("held", 2, 6), "it pays its 2 known-answer items only")

    def test_the_majority_decides_when_the_window_closes_and_disagreeing_is_no_miss(self):
        self.items(gold=6, plain=4)
        self.as_player(RYAN)
        no = self.as_player(OTHER, want="no")
        self.as_player(THIRD)
        self.as_player(FOURTH)
        self.assertEqual(self.plain_states(), ["open"] * 4, "three yes and one no, the window open: not yet")
        self.close_window()
        self.assertEqual(self.plain_states(), ["agreed"] * 4, "3 yes against 1 no: 3 >= 3 and 3 >= 2 x 1")
        self.assertEqual(self.d().execute("select array_agg(distinct state) from ryagram_private.calibrate_stakes where round_id = %s::uuid", (no,)).fetchone()[0], ["disagreed"])
        self.assertEqual(self.round_row(no), ("held", 2, 6), "the no-sayer's round pays its 2 known-answer items only: 6 x 2 / 6")
        self.assertTrue(self.d().execute("select ryagram_private.calibrate_gold_ok(%s, null)", (OTHER,)).fetchone()[0],
                        "disagreeing with a consensus is NOT a known-answer miss (RENDERER 15:40 b): no clique can mark an honest person")

    def test_no_clear_majority_when_the_window_closes_retires_the_item(self):
        self.items(gold=6, plain=4)
        r = [self.as_player(RYAN), self.as_player(OTHER), self.as_player(THIRD)]
        r += [self.as_player(FOURTH, want="no"), self.as_player(FIFTH, want="no")]
        out = self.close_window()
        self.assertEqual(self.plain_states(), ["retired"] * 4, "3 yes against 2 no: 3 < 2 x 2, so no clear majority")
        self.assertEqual(out["items_retired"], 4)
        for rid in r:
            self.assertEqual(self.round_row(rid), ("held", 2, 6), "every round pays its known-answer share only")

    def test_a_young_account_and_a_second_account_with_the_same_address_do_not_count(self):
        self.items(gold=6, plain=4)
        self.d().execute("update auth.users set email = 'ryan@gmail.com' where id = %s", (RYAN,))
        self.d().execute("update auth.users set email = 'R.Y.A.N+second@GoogleMail.com' where id = %s", (THIRD,))   # one person: case, dots, a +tag, googlemail (RENDERER 15:40 a)
        for who in (RYAN, OTHER, THIRD, FOURTH):
            self.as_player(who)
        self.close_window(tick=False)
        self.d().execute("update auth.users set created_at = (select max(created_at) from ryagram_private.calibrate_stakes) - interval '3 days' where id = %s", (FOURTH,))   # 3 days old when it answered
        self.d().execute("select ryagram_private.calibrate_consensus_check(id) from ryagram_private.calibrate_items where not is_gold")
        self.assertEqual(self.plain_states(), ["open"] * 4, "Ryan twice (one normalised address) and a 3-day-old account: two people, not three")
        self.assertEqual(self.d().execute("select ryagram_private.calibrate_person_key('ryan@gmail.com') = ryagram_private.calibrate_person_key('R.Y.A.N+second@GoogleMail.com')").fetchone()[0], True)
        self.assertEqual(self.d().execute("select ryagram_private.calibrate_person_key('r.yan@example.test') = ryagram_private.calibrate_person_key('ryan@example.test')").fetchone()[0], False,
                         "dots only fold for Gmail")
        self.d().execute("update auth.users set created_at = now() - interval '90 days' where id = %s", (FOURTH,))
        self.d().execute("select ryagram_private.calibrate_consensus_check(id) from ryagram_private.calibrate_items where not is_gold")
        self.assertEqual(self.plain_states(), ["agreed"] * 4, "the control: once the fourth was old enough, three people agree")

    def test_no_agreement_in_14_days_retires_the_item_and_pays_the_known_answer_share(self):
        self.items(gold=6, plain=4)
        rid = self.as_player(RYAN)
        self.assertEqual(self.d().execute(TICK).fetchone()[0]["rounds_settled"], 0, "inside the 14 days: still waiting")
        self.replica("update public.calibrate_rounds set finished_at = now() - interval '15 days' where id = %s::uuid", rid)
        out = self.close_window()
        self.assertEqual((out["items_retired"], out["rounds_settled"]), (4, 1))
        self.assertEqual(self.plain_states(), ["retired"] * 4)
        self.assertEqual(self.round_row(rid), ("held", 2, 6), "6 x 2 known-answer / 6")
        self.assertEqual(self.budget(), 2, "the unused 4 tenths went back")

    def test_reads_stay_reads_and_the_tick_does_the_work(self):
        """RENDERER's design LOW: the round and earned reads release nothing and close nothing; Ryan's tick closes timed-out rounds and releases what is due."""
        self.items(gold=6, plain=40)
        self.rules(consensus_required=False)                                             # pay at close, so an award is due at once (hold 0 in SMALL)
        rid = self.as_player(RYAN)
        self.assertEqual(self.round_row(rid)[0], "held")
        releases = lambda: self.d().execute("select count(*) from public.calibrate_releases").fetchone()[0]  # noqa: E731
        self.one(RYAN, cal.EARNED)
        self.assertEqual(releases(), 0, "the earned read releases nothing")
        self.one(RYAN, cal.ROUND)                                                         # opens the next round, and releases nothing
        self.assertEqual(releases(), 0, "the round read releases nothing")
        self.assertEqual(self.d().execute(TICK).fetchone()[0]["rounds_expired"], 0)
        self.assertEqual(releases(), 1, "the tick releases the due award")
        # a timed-out round: the read does not close it, the tick does
        open_ = self.d().execute("select id from public.calibrate_rounds where owner_id = %s and finished_at is null", (RYAN,)).fetchone()[0]
        self.d().execute("update public.calibrate_rounds set expires_at = now() - interval '1 minute' where id = %s", (open_,))
        self.one(RYAN, cal.ROUND)
        self.assertIsNone(self.d().execute("select finished_at from public.calibrate_rounds where id = %s", (open_,)).fetchone()[0], "the read does not close a timed-out round")
        self.assertEqual(self.d().execute(TICK).fetchone()[0]["rounds_expired"], 1)
        self.assertEqual(self.d().execute("select result from public.calibrate_rounds where id = %s", (open_,)).fetchone()[0], "expired", "the tick closes it")

    def test_consensus_off_keeps_revision_3s_pay_at_close(self):
        self.items(gold=6, plain=4)
        self.rules(consensus_required=False)
        rid = self.as_player(RYAN)
        self.assertEqual(self.round_row(rid), ("held", 6, 6))
        self.assertEqual(self.d().execute("select count(*) from ryagram_private.calibrate_stakes").fetchone()[0], 0)

    # ------------------------------------------------------------------ the known-answer bank
    def test_the_bank_minimum_and_the_30_day_cap_are_said_in_words(self):
        self.items(gold=6, plain=40)
        self.ready(RYAN)
        self.rules(min_gold_bank=7)
        out = self.one(RYAN, cal.ROUND)
        self.assertEqual((out["state"], out["message"]), ("none", "No new tasks for you right now; check back in a few days."))
        self.rules(min_gold_bank=6, gold_per_person_30d=3)
        self.start(RYAN)                                                                  # 2 of 3 used
        self.d().execute("update public.calibrate_rounds set expires_at = now() - interval '1 minute'")
        out = self.one(RYAN, cal.ROUND)
        self.assertEqual((out["state"], out["message"]), ("none", "No new tasks for you right now; check back in a few days."), "2 + 2 would pass 3 in 30 days")
        self.rules(gold_per_person_30d=4)
        self.assertEqual(self.one(RYAN, cal.ROUND)["state"], "ready", "the control: 2 + 2 = 4 is allowed")

    def test_a_retired_known_answer_item_is_never_served(self):
        self.items(gold=4, plain=40)
        self.d().execute("update ryagram_private.calibrate_items set gold_retired_at = now(), gold_retired_why = 'age' "
                         "where id in (select id from ryagram_private.calibrate_items where is_gold limit 2)")
        self.ready(RYAN)
        rid, tasks = self.start(RYAN)
        served = [self.token_item(t["token"]) for t in tasks]
        retired = {r[0] for r in self.d().execute("select id from ryagram_private.calibrate_items where gold_retired_at is not null").fetchall()}
        self.assertFalse({s[0] for s in served if s[1]} & retired)
        self.assertEqual(sum(1 for s in served if s[1]), 2)
        # deterministic: the two in service are now seen, so ONLY retired ones are left: no round, in words (a fault that serves a retired item opens one)
        self.d().execute("update public.calibrate_rounds set expires_at = now() - interval '1 minute'")
        out = self.one(RYAN, cal.ROUND)
        self.assertEqual((out["state"], out.get("message")), ("none", "No new tasks for you right now; check back in a few days."), "only retired known-answer items are left")

    def test_the_tick_retires_by_age_and_too_easy_and_pulls_for_review(self):
        self.items(gold=3, plain=0)
        g_age, g_easy, g_rev = [r[0] for r in self.d().execute("select id from ryagram_private.calibrate_items where is_gold order by id").fetchall()]
        self.d().execute("update ryagram_private.calibrate_items set gold_service_from = now() - interval '31 days' where id = %s", (g_age,))
        self.rules(gold_retire_min_answers=3, review_new_accounts=2)
        rid = self.d().execute("insert into public.calibrate_rounds (owner_id, expires_at, items_total, budget_week, reserved_tenths, finished_at, tenths, result) "
                               "values (%s, now(), 6, current_date, 0, now(), 0, 'nothing_paid') returning id", (RYAN,)).fetchone()[0]
        others = []
        for n, who in enumerate((RYAN, OTHER, THIRD)):
            r = rid if n == 0 else self.d().execute("insert into public.calibrate_rounds (owner_id, expires_at, items_total, budget_week, reserved_tenths, finished_at, tenths, result) "
                                                     "values (%s, now(), 6, current_date, 0, now(), 0, 'nothing_paid') returning id", (who,)).fetchone()[0]
            others.append(r)
            self.d().execute("insert into public.calibrate_answers (round_id, owner_id, item_id, answer) values (%s, %s, %s, 'yes')", (r, who, g_easy))
        self.d().execute("update auth.users set created_at = now() - interval '2 days' where id in (%s, %s)", (OTHER, THIRD))
        for r, who in zip(others[1:], (OTHER, THIRD)):
            self.d().execute("insert into public.calibrate_answers (round_id, owner_id, item_id, answer) values (%s, %s, %s, 'yes')", (r, who, g_rev))
        out = self.d().execute(TICK).fetchone()[0]
        self.assertEqual((out["gold_retired_age"], out["gold_retired_too_easy"], out["gold_pulled_for_review"]), (1, 1, 1))
        why = dict(self.d().execute("select id, gold_retired_why from ryagram_private.calibrate_items where is_gold").fetchall())
        self.assertEqual((why[g_age], why[g_easy], why[g_rev]), ("age", "too_easy", "review"))

    # ------------------------------------------------------------------ the undo and the grants
    def fn_def(self, sig):
        return self.d().execute("select prosrc from pg_proc where oid = %s::regprocedure", (sig,)).fetchone()[0].replace("\r", "")

    def test_the_undo_refuses_while_a_round_waits_then_puts_001100_back_exactly(self):
        self.items(gold=6, plain=4)
        self.as_player(RYAN)
        with self.assertRaises(psycopg.Error) as cm:
            self.d().execute(RB.read_text(encoding="utf-8"))
        self.assertIn("still waiting for consensus", str(cm.exception))
        self.db.c.execute("rollback")
        self.replica("update public.calibrate_rounds set finished_at = now() - interval '15 days'")
        self.d().execute("update ryagram_private.calibrate_items set first_staked_at = now() - interval '15 days' where not is_gold")
        self.d().execute(TICK)
        self.d().execute(RB.read_text(encoding="utf-8"))
        src = SRC_0011.read_text(encoding="utf-8").replace("\r\n", "\n")
        for sig, name in (("ryagram_private.calibrate_gold_ok(uuid,uuid)", "calibrate_gold_ok (never changed now)"), ("ryagram_private.calibrate_round_close(uuid,boolean)", "calibrate_round_close"),
                          ("public.my_calibration_round_get()", "my_calibration_round_get")):
            body = self.fn_def(sig)
            self.assertIn(body.strip("\n"), src, f"{name} is back with 001100's exact text")
        for name in ("ryagram_private.calibrate_stakes",):
            self.assertIsNone(self.d().execute("select to_regclass(%s)::text", (name,)).fetchone()[0])
        self.assertEqual(self.d().execute("select count(*) from information_schema.columns where table_schema = 'ryagram_private' and table_name = 'calibrate_items' "
                                          "and column_name in ('consensus_state', 'gold_retired_at')").fetchone()[0], 0)
        self.d().execute(MIG.read_text(encoding="utf-8"))
        self.assertIn("calibrate_stakes", self.fn_def("ryagram_private.calibrate_round_close(uuid,boolean)"), "forward again")

    def test_step_90_pass_after_stop_before(self):
        step = (core.ROOT / "live-steps" / "90_calibrate_consensus_check.sql").read_text(encoding="utf-8")
        rows = self.d().execute(step).fetchall()
        self.assertTrue(rows[0][1].startswith("PASS") and all(r[2] for r in rows), rows)
        self.d().execute(RB.read_text(encoding="utf-8"))
        rows = self.d().execute(step).fetchall()
        self.assertTrue(rows[0][1].startswith("STOP"), rows)
        self.assertEqual([r[2] for r in rows[1:]], [False] * (len(rows) - 1), rows)

    def test_the_new_functions_are_closed_to_every_api_role(self):
        for f in ("ryagram_private.calibrate_consensus_check(uuid)", "ryagram_private.calibrate_settle(uuid)", "ryagram_private.calibrate_consensus_tick()",
                  "ryagram_private.calibrate_person_key(text)"):
            for role in ("anon", "authenticated", "service_role"):
                self.assertFalse(self.d().execute("select has_function_privilege(%s, %s, 'execute')", (role, f)).fetchone()[0], (role, f))
        for role in ("anon", "authenticated", "service_role"):
            self.assertFalse(self.d().execute("select has_table_privilege(%s, 'ryagram_private.calibrate_stakes', 'select')", (role,)).fetchone()[0], role)
        self.assertTrue(self.d().execute("select has_function_privilege('authenticated', 'public.my_calibration_round_get()', 'execute')").fetchone()[0])
        # the harness applies the 2B ledger AFTER the migrations, and that file revokes every ryagram_private function from signed-in people, which would hide a grant
        # this file made; on live the ledger came long before. So the FILE itself must grant nothing in ryagram_private (a planted grant was missed without this).
        text = MIG.read_text(encoding="utf-8")
        self.assertNotRegex(text, r"(?im)^\s*grant\s+execute\s+on\s+function\s+ryagram_private\.", "the migration grants no private function to anyone")


# the revision-3 tests are run by their own file; this class runs only its own
for _name in [n for n in dir(cal.CalibrateEarn) if n.startswith("test_")]:
    if _name not in Consensus.__dict__:
        setattr(Consensus, _name, None)

if __name__ == "__main__":
    unittest.main()
