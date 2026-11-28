"""FREE RENDERS FOR LABELLED MATCHES, LABELS AND COUNTS ONLY (migrations/20261128000400_compilation_match_labels.sql, NOT APPLIED) on a local Postgres with every migration and the 2B ledger.
BUILDER 2026-11-28, Ryan's 13:05 order (calibrate for credits, server side: labels and counts only, a capped credit grant, migration plus rollback, not applied).
Run from the repo root with TEMP/TMP on D:: <pgvenv>/Scripts/python -m unittest supabase/tests/test_match_labels_1128.py -v

What it proves, each with the opposite case beside it
  * OFF by default: the app's call is refused in words and nothing is saved; on, a finished build's letters are kept with their counts and nothing else
  * EARNING: 20 decided labels (yes or no) on one build earn 1 credit, held 24 hours, then added once through grant_credits by Ryan's tick; 19 earn nothing (too_few);
    all-yes earns no more than a mix; a new account (under 7 days) saves its labels and earns nothing (account_new)
  * CAPS: one earn per build; 1 a day, 3 a week, 10 ever per account; 30 a week for everyone; a cancelled award gives its room back
  * REFUSED IN WORDS, NOTHING SAVED: the wrong words id, a letter outside c/r/u, an empty line, over 1000, a count that is not the build's matches, a build not finished, another person's build,
    a second time, faster than 2 seconds a label after the build ended, more than 7 days after it, compilations off for the account
  * RELEASE: held while the switch is off, added once when on; Ryan's cancel stops a held award, refuses an added one and a second cancel
  * APPEND-ONLY: labels and awards cannot be changed or deleted by hand; deleting the account takes them with it
  * GRANTS: only node_runner sends labels, only a signed-in person reads their own totals; the four tables and Ryan's two controls are closed to every API role
  * live step 88 says STOP before and PASS after; the rollback refuses while a free render is held, then removes everything; apply, undo, apply works
"""
import sys
import unittest
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_compilations_for_everyone as comp  # noqa: E402

OTHER, THIRD = core.OTHER, comp.THIRD
MIG = core.ROOT / "migrations" / "20261128000400_compilation_match_labels.sql"
RB = core.ROOT / "rollbacks" / "20261128000400_compilation_match_labels_rollback.sql"
STEP88 = core.ROOT / "live-steps" / "88_match_labels_check.sql"
WORDS = "match-labels-1"
MIX = "c" * 14 + "r" * 6 + "u" * 5          # 25 matches, 20 decided
setUpModule = comp.setUpModule


class MatchLabels(comp.Compilations):
    def ex(self, sql, *args):
        self.d().execute(sql, args)

    def rules(self, **kw):
        for k, v in kw.items():
            self.ex(f"update ryagram_private.match_label_rules set {k} = %s where id", v)

    def on(self, who=OTHER, days=30):
        self.rules(enabled=True)
        self.switch_on(who)
        self.ex("update auth.users set created_at = now() - make_interval(days => %s) where id = %s", days, who)

    def build(self, token, matches=25, ago="10 minutes", who=OTHER):
        """A finished build of `matches` matches that ended `ago` before now; returns its run id."""
        pid = self.project(who)
        sha = self.put(pid, who=who)
        rid = self.report(token, pid, sha, "planning")
        self.report(token, pid, sha, "done", matches=matches, clips=matches)
        self.ex("update public.compilation_runs set ended_at = now() - %s::interval where id = %s", ago, rid)
        return rid

    def send(self, token, run, labels, words=WORDS):
        return self.runner().one("select node_compilation_labels(%s::text, %s::bigint, %s::text, %s::text)", comp.h(token), run, words, labels)

    def mine(self, who=OTHER):
        return self.db.as_(who).one("select my_match_labels_get()")

    def count_of(self, table):
        return self.admin(f"select count(*) from {table}")

    def saved(self):
        return (self.count_of("public.compilation_match_labels"), self.count_of("public.match_label_awards"), self.count_of("public.match_label_releases"), self.ledger_rows())

    def tick(self):
        return self.admin("select ryagram_private.match_labels_release_due()")

    def age_awards(self):
        """Move every held award's release time into the past (the table is append-only, so the test lifts its trigger for this one update)."""
        self.ex("alter table public.match_label_awards disable trigger match_label_awards_append_only")
        self.ex("update public.match_label_awards set release_at = now() - interval '1 minute'")
        self.ex("alter table public.match_label_awards enable trigger match_label_awards_append_only")

    # ------------------------------------------------------------------ off, then the shape
    def test_off_by_default_refused_in_words_and_nothing_saved(self):
        self.switch_on(OTHER)
        tok = self.sign_in(OTHER)
        run = self.build(tok)
        before = self.saved()
        self.assertEqual(self.refused(self.send, tok, run, MIX, code="42501"), "Labelling matches for free renders is not open yet. Nothing was saved.")
        self.assertEqual(self.saved(), before)
        self.assertIs(self.mine()["open"], False)
        self.rules(enabled=True)
        self.assertIs(self.mine()["open"], True)

    def test_the_labels_table_holds_letters_and_counts_only(self):
        cols = {r[0] for r in self.d().execute("select column_name from information_schema.columns where table_schema = 'public' and table_name = 'compilation_match_labels'").fetchall()}
        self.assertEqual(cols, {"run_id", "owner_id", "words_id", "labels", "confirmed", "rejected", "unsure", "labelled_at"})
        for t in ("match_label_awards", "match_label_releases", "match_label_cancels"):
            names = {r[0] for r in self.d().execute("select column_name from information_schema.columns where table_schema = 'public' and table_name = %s", (t,)).fetchall()}
            self.assertFalse(names & {"path", "file", "phrase", "transcript", "clip", "media", "url"}, t)

    # ------------------------------------------------------------------ earning
    def test_twenty_decided_labels_earn_one_held_credit_added_once_after_the_hold(self):
        self.on()
        tok = self.sign_in(OTHER)
        run = self.build(tok)
        ledger = self.ledger_rows()
        out = self.send(tok, run, MIX)
        self.assertEqual({k: out[k] for k in ("saved", "confirmed", "rejected", "unsure", "credits_held", "credits_added", "not_earned")},
                         {"saved": True, "confirmed": 14, "rejected": 6, "unsure": 5, "credits_held": 1, "credits_added": 0, "not_earned": None})
        self.assertIsNotNone(out["release_at"])
        self.assertEqual(self.admin("select labels from public.compilation_match_labels where run_id = %s", run), MIX)
        m = self.mine()
        self.assertEqual((m["builds_labelled"], m["labels"], m["credits_held"], m["credits_added"], m["lifetime_left"]), (1, 25, 1, 0, 9))
        self.assertEqual(self.tick(), 0, "still held")
        self.assertEqual(self.ledger_rows(), ledger, "nothing added during the hold")
        self.age_awards()
        self.assertEqual(self.tick(), 1)
        self.assertEqual(self.ledger_rows(), ledger + 1)
        self.assertEqual(self.admin("select (amount, entry::text, pool::text, reason) from public.credit_ledger order by id desc limit 1"),
                         ("1", "grant", "granted", "Free render: labelled the matches of a compilation"))
        self.assertEqual(self.tick(), 0, "added once, never twice")
        self.assertEqual(self.ledger_rows(), ledger + 1)
        m = self.mine()
        self.assertEqual((m["credits_held"], m["credits_added"], m["next_release_at"]), (0, 1, None))

    def test_a_zero_hold_adds_the_credit_in_the_same_call(self):
        self.on()
        self.rules(hold_hours=0)
        tok = self.sign_in(OTHER)
        ledger = self.ledger_rows()
        out = self.send(tok, self.build(tok), MIX)
        self.assertEqual((out["credits_held"], out["credits_added"]), (0, 1))
        self.assertEqual(self.ledger_rows(), ledger + 1)

    def test_nineteen_decided_earn_nothing_and_all_yes_earns_no_more_than_a_mix(self):
        self.on()
        self.rules(per_day=10, per_week=10)
        tok = self.sign_in(OTHER)
        out = self.send(tok, self.build(tok), "c" * 10 + "r" * 9 + "u" * 6)
        self.assertEqual((out["saved"], out["credits_held"], out["not_earned"]), (True, 0, "too_few"))
        self.assertEqual(self.count_of("public.match_label_awards"), 0)
        out = self.send(tok, self.build(tok, matches=200, ago="1 hour"), "c" * 200)
        self.assertEqual((out["credits_held"], out["not_earned"]), (1, None), "200 yeses on one build: still one earn")
        out = self.send(tok, self.build(tok, matches=20, ago="1 hour"), "r" * 20)
        self.assertEqual((out["credits_held"], out["not_earned"]), (1, None), "no counts as much as yes")

    def test_a_new_account_saves_its_labels_and_earns_nothing(self):
        self.on(days=3)
        tok = self.sign_in(OTHER)
        out = self.send(tok, self.build(tok), MIX)
        self.assertEqual((out["saved"], out["credits_held"], out["not_earned"]), (True, 0, "account_new"))
        self.assertEqual(self.count_of("public.compilation_match_labels"), 1)
        self.assertEqual(self.count_of("public.match_label_awards"), 0)

    # ------------------------------------------------------------------ caps
    def test_one_a_day_three_a_week(self):
        self.on()
        tok = self.sign_in(OTHER)
        self.assertIsNone(self.send(tok, self.build(tok), MIX)["not_earned"])
        self.assertEqual(self.send(tok, self.build(tok), MIX)["not_earned"], "day")
        self.ex("alter table public.match_label_awards disable trigger match_label_awards_append_only")
        self.ex("update public.match_label_awards set created_at = now() - interval '25 hours'")
        self.ex("alter table public.match_label_awards enable trigger match_label_awards_append_only")
        self.assertIsNone(self.send(tok, self.build(tok), MIX)["not_earned"], "a day later: open again")
        self.rules(per_day=10)
        self.assertIsNone(self.send(tok, self.build(tok), MIX)["not_earned"])
        self.assertEqual(self.send(tok, self.build(tok), MIX)["not_earned"], "week", "the fourth in 7 days")

    def test_the_lifetime_cap_and_the_everyone_budget(self):
        self.on()
        self.rules(per_day=50, per_week=100, lifetime_credits=2)
        tok = self.sign_in(OTHER)
        self.send(tok, self.build(tok), MIX)
        self.send(tok, self.build(tok), MIX)
        self.assertEqual(self.send(tok, self.build(tok), MIX)["not_earned"], "lifetime")
        self.assertEqual(self.mine()["lifetime_left"], 0)
        # the budget: everyone together; a second person meets it
        self.rules(weekly_budget_credits=3)
        self.on(THIRD)
        tok3 = self.sign_in(THIRD)
        self.assertIsNone(self.send(tok3, self.build(tok3, who=THIRD), MIX)["not_earned"])
        self.assertEqual(self.send(tok3, self.build(tok3, who=THIRD), MIX)["not_earned"], "budget")
        aid = self.admin("select max(id) from public.match_label_awards where owner_id = %s", THIRD)
        self.admin("select ryagram_private.match_label_award_cancel(%s, 'test: room back')", aid)
        self.assertIsNone(self.send(tok3, self.build(tok3, who=THIRD), MIX)["not_earned"], "a cancelled award gives its room back")

    # ------------------------------------------------------------------ refusals
    def test_every_refusal_is_in_words_and_saves_nothing(self):
        self.on()
        tok = self.sign_in(OTHER)
        run = self.build(tok)
        before = self.saved()
        cases = [
            ((run, MIX, "match-labels-2"), "22023", "The app showed words that are not the current ones about how labels are used. Update the app; nothing was saved."),
            ((run, MIX[:-1] + "x"), "22023", "The labels are one letter per match: c (yes), r (no) or u (can't tell), at most 1000. Nothing was saved."),
            ((run, ""), "22023", "The labels are one letter per match: c (yes), r (no) or u (can't tell), at most 1000. Nothing was saved."),
            ((run, "C" * 25), "22023", "The labels are one letter per match: c (yes), r (no) or u (can't tell), at most 1000. Nothing was saved."),
            ((run, "c" * 1001), "22023", "The labels are one letter per match: c (yes), r (no) or u (can't tell), at most 1000. Nothing was saved."),
            ((run, MIX + "c"), "22023", "There must be one label for each of the 25 matches this build reported. Nothing was saved."),
            ((run, MIX[:-1]), "22023", "There must be one label for each of the 25 matches this build reported. Nothing was saved."),
        ]
        for args, code, words in cases:
            self.assertEqual(self.refused(self.send, tok, *args, code=code), words, args[1:])
        # another person's finished build
        self.on(THIRD)
        tok3 = self.sign_in(THIRD)
        run3 = self.build(tok3, who=THIRD)
        self.assertEqual(self.refused(self.send, tok, run3, MIX, code="PT404"), "That build is not one of yours.")
        # a build still running
        pid = self.project()
        sha = self.put(pid)
        live = self.report(tok, pid, sha, "planning")
        self.assertEqual(self.refused(self.send, tok, live, MIX, code="22023"), "Only a finished build can be labelled.")
        self.report(tok, pid, sha, "cancelled")
        self.assertEqual(self.refused(self.send, tok, live, MIX, code="22023"), "Only a finished build can be labelled.", "a cancelled one neither")
        # too fast: 25 labels need 50 seconds after the build ended
        fast = self.build(tok, ago="30 seconds")
        self.assertEqual(self.refused(self.send, tok, fast, MIX, code="22023"),
                         "Those labels came faster than a person can watch the matches. Watch each one, then send them again; nothing was saved.")
        # too old
        old = self.build(tok, ago="8 days")
        self.assertEqual(self.refused(self.send, tok, old, MIX, code="22023"), "That build ended more than 7 days ago, so it can no longer be labelled.")
        self.assertEqual(self.saved()[:3], before[:3], "nothing saved by any refusal")
        # once per build
        self.send(tok, run, MIX)
        self.assertEqual(self.refused(self.send, tok, run, MIX, code="22023"), "That build was already labelled.")
        # compilations off for the account
        self.ex("update public.account_settings set switches_on = '{}' where owner_id = %s", OTHER)
        self.assertEqual(self.refused(self.send, tok, self.build(tok3, who=THIRD), MIX, code="42501"), "Compilations are not open for this account yet.")

    def test_slow_enough_is_accepted_at_the_edge(self):
        self.on()
        tok = self.sign_in(OTHER)
        self.assertTrue(self.send(tok, self.build(tok, ago="51 seconds"), MIX)["saved"], "25 labels after 51 seconds: a person's pace")

    # ------------------------------------------------------------------ release and cancel
    def test_the_switch_off_holds_release_and_on_adds_it_once(self):
        self.on()
        tok = self.sign_in(OTHER)
        self.send(tok, self.build(tok), MIX)
        self.age_awards()
        ledger = self.ledger_rows()
        self.rules(enabled=False)
        self.assertEqual(self.tick(), 0)
        self.assertEqual(self.ledger_rows(), ledger)
        self.rules(enabled=True)
        self.ex("update public.account_settings set switches_on = '{}' where owner_id = %s", OTHER)
        self.assertEqual(self.tick(), 0, "held while compilations are closed for the person")
        self.switch_on(OTHER)
        self.assertEqual(self.tick(), 1)
        self.assertEqual(self.tick(), 0)
        self.assertEqual(self.ledger_rows(), ledger + 1)

    def test_ryans_cancel(self):
        self.on()
        tok = self.sign_in(OTHER)
        self.send(tok, self.build(tok), MIX)
        aid = self.admin("select max(id) from public.match_label_awards")
        cancel = lambda note: self.admin("select ryagram_private.match_label_award_cancel(%s, %s)", aid, note)  # noqa: E731
        self.assertEqual(self.refused(cancel, " x ", code="22023"), "Say why it is being cancelled, in a few words.")
        self.db.c.execute("rollback")
        self.assertEqual(cancel("abuse report")["credits"], 1)
        self.assertEqual(self.admin("select used_credits from ryagram_private.match_label_budget"), 0, "its room goes back")
        self.assertEqual(self.refused(cancel, "again", code="22023"), "That award was already cancelled.")
        self.db.c.execute("rollback")
        self.age_awards()
        self.assertEqual(self.tick(), 0, "a cancelled award is never added")
        self.assertEqual(self.mine()["credits_held"], 0)
        # an added one is not taken back here
        self.ex("update public.compilation_runs set ended_at = now() - interval '1 hour'")
        self.rules(per_day=5, hold_hours=0)
        self.send(tok, self.build(tok), MIX)
        added = self.admin("select max(id) from public.match_label_awards")
        self.assertEqual(self.refused(lambda: self.admin("select ryagram_private.match_label_award_cancel(%s, 'too late')", added), code="22023"),
                         "That free render was already added to the account; take it back through the credits ledger, not here.")
        self.db.c.execute("rollback")

    # ------------------------------------------------------------------ append-only and account deletion
    def test_append_only_by_hand_and_the_account_deletion_takes_them(self):
        self.on()
        tok = self.sign_in(OTHER)
        self.send(tok, self.build(tok), MIX)
        for sql in ("update public.compilation_match_labels set labels = 'c'", "delete from public.compilation_match_labels",
                    "update public.match_label_awards set credits = 5", "delete from public.match_label_awards"):
            with self.assertRaises(psycopg.Error) as cm:
                self.ex(sql)
            self.assertEqual(cm.exception.sqlstate, "55000", sql)
            self.db.c.execute("rollback")
        self.ex("delete from auth.users where id = %s", OTHER)
        self.assertEqual((self.count_of("public.compilation_match_labels"), self.count_of("public.match_label_awards")), (0, 0))

    # ------------------------------------------------------------------ grants
    def test_who_can_call_what(self):
        fn = "public.node_compilation_labels(text,bigint,text,text)"
        self.assertTrue(self.admin("select has_function_privilege('node_runner', %s, 'execute')", fn))
        for role in ("authenticated", "anon", "service_role"):
            self.assertFalse(self.admin("select has_function_privilege(%s, %s, 'execute')", role, fn), role)
        self.assertTrue(self.admin("select has_function_privilege('authenticated', 'public.my_match_labels_get()', 'execute')"))
        for role in ("anon", "service_role", "node_runner"):
            self.assertFalse(self.admin("select has_function_privilege(%s, 'public.my_match_labels_get()', 'execute')", role), role)
        for f in ("ryagram_private.match_labels_release_due()", "ryagram_private.match_label_award_cancel(bigint,text)", "ryagram_private.match_labels_release_owner(uuid)"):
            for role in ("authenticated", "anon", "service_role", "node_runner"):
                self.assertFalse(self.admin("select has_function_privilege(%s, %s, 'execute')", role, f), (role, f))
        for t in ("public.compilation_match_labels", "public.match_label_awards", "public.match_label_releases", "public.match_label_cancels"):
            for role in ("authenticated", "anon", "service_role"):
                self.assertFalse(self.admin("select has_table_privilege(%s, %s, 'select') or has_table_privilege(%s, %s, 'insert')", role, t, role, t), (role, t))
        self.on()
        with self.assertRaises(psycopg.Error):
            self.db.as_(OTHER).one("select count(*) from public.compilation_match_labels")
        self.db.c.execute("rollback")

    # ------------------------------------------------------------------ live step 88 and the rollback
    def step(self):
        return self.d().execute(STEP88.read_text(encoding="utf-8")).fetchall()

    def test_step_88_pass_after_stop_before_and_the_rollback(self):
        rows = self.step()
        self.assertTrue(rows[0][1].startswith("PASS") and all(r[2] for r in rows), rows)
        # refused while held
        self.on()
        tok = self.sign_in(OTHER)
        self.send(tok, self.build(tok), MIX)
        with self.assertRaises(psycopg.Error) as cm:
            self.d().execute(RB.read_text(encoding="utf-8"))
        self.assertIn("Free renders are still held (1 of them)", str(cm.exception))
        self.db.c.execute("rollback")
        self.assertTrue(self.step()[0][1].startswith("PASS"), "nothing was changed")
        aid = self.admin("select max(id) from public.match_label_awards")
        self.admin("select ryagram_private.match_label_award_cancel(%s, 'before the undo')", aid)
        ledger = self.ledger_rows()
        self.d().execute(RB.read_text(encoding="utf-8"))
        rows = self.step()
        self.assertTrue(rows[0][1].startswith("STOP"), rows)
        self.assertEqual([r[2] for r in rows[1:]], [False] * (len(rows) - 1), rows)
        for name in ("public.compilation_match_labels", "public.match_label_awards", "ryagram_private.match_label_rules", "ryagram_private.match_label_budget"):
            self.assertIsNone(self.admin("select to_regclass(%s)::text", name), name)
        self.assertEqual(self.admin("select count(*) from pg_proc where proname like 'match_label%%' or proname = 'node_compilation_labels' or proname = 'my_match_labels_get'"), 0)
        self.assertEqual(self.ledger_rows(), ledger, "the credits ledger is untouched")
        self.assertTrue(self.admin("select to_regclass('public.compilation_runs') is not null"), "the builds stay")
        self.d().execute(MIG.read_text(encoding="utf-8"))
        self.assertTrue(self.step()[0][1].startswith("PASS"), "forward again")

    def test_the_rollback_is_a_no_op_twice_and_keeps_added_credits(self):
        self.on()
        self.rules(hold_hours=0)
        tok = self.sign_in(OTHER)
        self.send(tok, self.build(tok), MIX)
        ledger = self.ledger_rows()
        self.d().execute(RB.read_text(encoding="utf-8"))
        self.d().execute(RB.read_text(encoding="utf-8"))
        self.assertEqual(self.ledger_rows(), ledger, "an added free render stays in the ledger")


if __name__ == "__main__":
    unittest.main()
