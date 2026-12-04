"""LIVE STEPS 100 (free renders for checked matches ON, with Ryan's two Q691 numbers) and 101 (OFF), on a local Postgres with every migration and the 2B ledger. BUILDER 2026-12-04.
Run from the repo root with TEMP/TMP on D:: <pgvenv>/Scripts/python -m unittest supabase/tests/test_free_render_switch_steps_1204.py -v

What it proves, each with the opposite case beside it
  * with every condition met, step 100 sets the two numbers and turns the switch on, and a good report then earns and pays; calibrate rounds stay off
  * each STOP: an empty or small known-answer key, a missing review guard (when need_guard is true; with false it goes on), the old per-account rule, a number out of range:
    each stops with one 'STOP:' sentence and changes NOTHING (the switch, the budget, the pay)
  * running step 100 twice is fine; step 101 turns it off at once, keeps earned awards held (not paid, not cancelled), keeps the numbers, and is safe twice; on again pays them
  * both files carry no address and no secret, and 101 is one statement plus its read
"""
import re
import sys
import unittest
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_training_review_guard_1204 as g  # noqa: E402

OTHER = core.OTHER
ON = core.ROOT / "live-steps" / "100_free_render_switch_ON.sql"
OFF = core.ROOT / "live-steps" / "101_free_render_switch_OFF.sql"
setUpModule = g.setUpModule


class SwitchSteps(g.GuardMatches):
    def setUp(self):
        super().setUp()
        self.rules(enabled=False)
        g.share(self, 30, 100)                                            # the guard far away: these tests are about the switch

    def keys(self, n):
        self.ex("delete from ryagram_private.calibrate_pack_answers")
        for i in range(n):
            self.ex("insert into ryagram_private.calibrate_pack_answers (gold_id, answer) values (%s, %s)", f"pd-{i + 1:03d}", "confirm" if i % 2 else "reject")

    def state(self):
        return tuple(self.d().execute("select r.enabled, c.everyone_week_credits, r.credits_per_earn from ryagram_private.match_label_rules r, ryagram_private.free_render_ceiling c "
                                      "where r.id and c.id").fetchone())

    def run_on(self, text=None):
        cur = self.d().execute(text if text is not None else ON.read_text(encoding="utf-8"))
        rows = None
        while True:                                                         # several statements: the read at the end is the last result with rows
            if cur.description is not None:
                rows = cur.fetchall()
            if not cur.nextset():
                return rows

    def numbers(self, budget="30", per_earn="1", guard="true"):
        t = ON.read_text(encoding="utf-8")
        assert t.count("budget    constant int := null;") == 1 and t.count("per_earn  constant int := null;") == 1, "the number lines moved"
        t = t.replace("budget    constant int := null;", f"budget    constant int := {budget};").replace("per_earn  constant int := null;", f"per_earn  constant int := {per_earn};")
        return t.replace("need_guard constant boolean := true;", f"need_guard constant boolean := {guard};")

    def stops(self, text, word):
        before = self.state()
        with self.assertRaises(psycopg.Error) as cm:
            self.run_on(text)
        self.db.c.execute("rollback")
        msg = cm.exception.diag.message_primary
        self.assertTrue(msg.startswith("STOP:"), msg)
        self.assertIn(word, msg)
        self.assertEqual(self.state(), before, "nothing changed")
        return msg

    def test_with_everything_ready_it_sets_the_numbers_turns_on_and_a_report_pays(self):
        self.keys(6)
        self.switch_on(OTHER)
        rows = self.run_on(self.numbers(budget="100", per_earn="3"))
        self.assertEqual(rows[0][:3], (True, 100, 3))
        self.assertIs(rows[0][4], False, "calibrate rounds stay off")
        self.assertEqual(self.state(), (True, 100, 3))
        self.ex("update auth.users set created_at = now() - interval '30 days' where id = %s", OTHER)
        tok = self.sign_in(OTHER)
        self.assertIsNone(self.earn(tok))
        self.assertEqual(self.granted(OTHER), 3, "one good report pays the 3 typed in")

    def test_the_file_as_shipped_stops_until_ryan_types_both_numbers(self):
        self.keys(6)
        self.stops(None, "type your two numbers")
        self.stops(self.numbers(budget="null"), "type your two numbers")
        self.stops(self.numbers(per_earn="null"), "type your two numbers")
        self.run_on(self.numbers())
        self.assertEqual(self.state(), (True, 30, 1), "typed: it goes on")

    def test_a_small_or_empty_key_stops_and_changes_nothing(self):
        for n in (0, 5):
            with self.subTest(keys=n):
                self.keys(n)
                self.assertIn(f"holds {n} clips", self.stops(self.numbers(), "known-answer key"))
        self.keys(6)
        self.ex("update ryagram_private.calibrate_pack_answers set retired = true where gold_id = 'pd-001'")
        self.stops(self.numbers(), "known-answer key")

    def test_numbers_out_of_range_stop(self):
        self.keys(6)
        self.stops(self.numbers(budget="501"), "weekly budget")
        self.stops(self.numbers(budget="-1"), "weekly budget")
        self.stops(self.numbers(per_earn="0"), "credits per good report")
        self.stops(self.numbers(per_earn="11"), "credits per good report")
        self.run_on(self.numbers(budget="0", per_earn="10"))
        self.assertEqual(self.state(), (True, 0, 10), "the edges are allowed")

    def test_a_missing_guard_stops_when_need_guard_is_true_and_not_when_false(self):
        self.keys(6)
        self.d().execute(g.RB.read_text(encoding="utf-8"))
        self.stops(self.numbers(), "review guard")
        try:
            self.run_on(self.numbers(guard="false"))
        except psycopg.Error as e:
            self.db.c.execute("rollback")
            self.fail(f"need_guard false must go on without the guard: {e}")
        self.assertEqual(self.state()[0], True)

    def test_a_loop_without_the_guard_stops_even_when_the_guard_function_is_there(self):
        self.keys(6)
        self.d().execute(r"""do $x$ declare d text := pg_get_functiondef('ryagram_private.match_labels_release_owner(uuid)'::regprocedure); begin
          execute regexp_replace(d, '\n *continue when ryagram_private\.training_review_holds\(''match_labels''[^\n]*', '', 'g'); end $x$""")
        n = self.d().execute("select count(*) from pg_proc where proname = 'training_review_holds'").fetchone()[0]
        self.assertEqual(n, 1, "the guard function is still there")
        self.assertNotIn("training_review_holds", self.d().execute("select pg_get_functiondef('ryagram_private.match_labels_release_owner(uuid)'::regprocedure)").fetchone()[0])
        self.stops(self.numbers(), "review guard")

    def test_the_old_per_account_rule_stops(self):
        self.keys(6)
        rb =core.ROOT / "rollbacks" / "20261130000100_training_rewards_no_account_cap_rollback.sql"
        self.d().execute(rb.read_text(encoding="utf-8"))
        self.stops(self.numbers(), "one-weekly-budget rule")

    def test_twice_is_fine_and_off_holds_earned_awards_keeps_numbers_and_on_again_pays(self):
        self.keys(6)
        self.switch_on(OTHER)
        self.ex("update auth.users set created_at = now() - interval '30 days' where id = %s", OTHER)
        self.rules(hold_hours=24)
        self.run_on(self.numbers(budget="50", per_earn="2"))
        self.run_on(self.numbers(budget="50", per_earn="2"))
        self.assertEqual(self.state(), (True, 50, 2))
        tok = self.sign_in(OTHER)
        self.assertIsNone(self.earn(tok))
        self.assertEqual(self.granted(OTHER), 0, "held for 24 hours")
        for _ in range(2):
            self.assertEqual(self.run_on(OFF.read_text(encoding="utf-8")), [(False,)])
        self.assertEqual(self.state(), (False, 50, 2), "the numbers stay")
        self.ex("alter table public.match_label_awards disable trigger match_label_awards_append_only")   # append-only: lifted for this one time move, as test_match_labels_1128 does
        self.ex("update public.match_label_awards set release_at = now() - interval '1 second' where owner_id = %s", OTHER)
        self.ex("alter table public.match_label_awards enable trigger match_label_awards_append_only")
        self.admin("select ryagram_private.match_labels_release_due()")
        self.assertEqual(self.granted(OTHER), 0, "off: a due award is not paid")
        self.assertEqual(self.admin("select count(*) from public.match_label_cancels"), 0, "and not cancelled")
        self.run_on(self.numbers(budget="50", per_earn="2"))
        self.admin("select ryagram_private.match_labels_release_due()")
        self.assertEqual(self.granted(OTHER), 2, "on again: the held award is paid")

    def test_the_files_hold_no_address_or_secret_and_off_is_one_statement(self):
        for p in (ON, OFF):
            t = p.read_text(encoding="utf-8")
            self.assertNotIn("@", t, p.name)
            self.assertIsNone(re.search(r"(?i)(sk_live|service_role_key|password|secret\s*=)", t), p.name)
        code = "\n".join(l for l in OFF.read_text(encoding="utf-8").splitlines() if not l.lstrip().startswith("--"))
        self.assertEqual(code.count(";"), 2, "one update and its read")


g.no_inherited_tests(SwitchSteps, g.GuardMatches)


if __name__ == "__main__":
    unittest.main()
