"""FREE RENDERS FOR CHECKED MATCHES, COUNTS ONLY (migrations/20261128000400_compilation_match_labels.sql, NOT APPLIED) on a local Postgres with every migration and the 2B ledger.
BUILDER 2026-11-28, Ryan's 13:05 order (calibrate for credits, server side: labels and counts only, a capped credit grant, migration plus rollback, not applied), taking FACES' v11 report
(ryagram.calibrate-report/0: confirmed, rejected, total, repeat_total, repeat_agree, gold) exactly. Run from the repo root with TEMP/TMP on D::
<pgvenv>/Scripts/python -m unittest supabase/tests/test_match_labels_1128.py -v

What it proves, each with the opposite case beside it
  * OFF by default: the app's call is refused in words and nothing is saved; on, a report's numbers are kept and nothing else (no path, name, phrase, time, clip, pack answer)
  * EARNING: 10 confirmed clips in one report earn 1 credit, held 24 hours, then added once by Ryan's tick through grant_credits; 9 earn nothing (too_few); a repeat that disagrees
    (repeats) or a known-answer clip answered wrong (known_answer) earns nothing; a pack id the server does not know, or a retired one, does not count; a new account earns nothing
  * ONCE PER REQUEST (RENDERER 17:30 must-fail): the same request again, from the same or another project, is answered ok with nothing new, never a second report or a second earn
  * CAPS: 1 a day, 3 a week, 10 ever per account; 30 a week for everyone; a cancelled award gives its room back
  * REFUSED IN WORDS, NOTHING SAVED: counts that do not add up or are out of range, a known-answer list that is not the closed shape, a request this computer never reported a build of,
    another person's request, more answers than matches, faster than 2 seconds an answer since the first build started, more than 7 days after it, compilations off for the account
  * RELEASE: held while the switch is off or compilations are closed for the person, added once when on; Ryan's cancel stops a held award, refuses an added one and a second cancel
  * APPEND-ONLY: reports and awards cannot be changed or deleted by hand; deleting the account takes them with it
  * GRANTS: only node_runner sends a report, only a signed-in person reads their own totals; the tables, the pack key and Ryan's two controls are closed to every API role
  * live step 88 says STOP before and PASS after; the rollback refuses while a free render is held, then removes everything; apply, undo, apply works
"""
import json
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
NOCAP_RB = core.ROOT / "rollbacks" / "20261130000100_training_rewards_no_account_cap_rollback.sql"   # undone in setUp (see there)
STEP88 = core.ROOT / "live-steps" / "88_match_labels_check.sql"
setUpModule = comp.setUpModule
GOOD = dict(confirmed=12, rejected=4, total=18, repeat_total=2, repeat_agree=2, gold=[])     # 18 own clips, 12 confirmed, 2 repeats agreed: earns


class MatchLabels(comp.Compilations):
    def setUp(self):
        super().setUp()
        if self.d().execute("select to_regclass('ryagram_private.free_render_ceiling') is not null").fetchone()[0]:   # 20261129000300: lift the one ceiling; its own suite tests it
            self.d().execute("update ryagram_private.free_render_ceiling set lifetime_credits = 1000, week_credits = 100, day_credits = 50, everyone_week_credits = 500")
        if NOCAP_RB.exists() and (core.ROOT / "migrations" / "20261130000100_training_rewards_no_account_cap.sql").exists():   # 20261130000100 lifts every per-account cap: this suite pins
            self.d().execute(NOCAP_RB.read_text(encoding="utf-8"))                                                                  # the caps, so it runs on the text before it (its own suite: the new rule)

    def ex(self, sql, *args):
        self.d().execute(sql, args)

    def rules(self, **kw):
        for k, v in kw.items():
            self.ex(f"update ryagram_private.match_label_rules set {k} = %s where id", v)

    def on(self, who=OTHER, days=30):
        self.rules(enabled=True)
        self.switch_on(who)
        self.ex("update auth.users set created_at = now() - make_interval(days => %s) where id = %s", days, who)

    def build(self, token, matches=25, ago="10 minutes", who=OTHER, phrase=None, pid=None):
        """A finished build of a request (its own phrase, so its own fingerprint) that started `ago` before now; returns (project id, request sha)."""
        self.k = getattr(self, "k", 0) + 1
        pid = pid or self.project(who)
        sha = self.put(pid, req={**comp.REQ, "phrase": phrase or f"great news {self.k}"}, who=who)
        rid = self.report(token, pid, sha, "planning")
        self.report(token, pid, sha, "done", matches=matches, clips=matches)
        self.ex("update public.compilation_runs set started_at = now() - %s::interval where id = %s", ago, rid)
        return pid, sha

    def send(self, token, pid, sha, confirmed, rejected, total, repeat_total, repeat_agree, gold):
        return self.runner().one("select node_calibrate_answers(%s::text, %s::uuid, %s::text, %s::int, %s::int, %s::int, %s::int, %s::int, %s::jsonb)",
                                 comp.h(token), pid, sha, confirmed, rejected, total, repeat_total, repeat_agree, json.dumps(gold) if gold is not None else None)

    def good(self, token, pid, sha, **kw):
        return self.send(token, pid, sha, **{**GOOD, **kw})

    def mine(self, who=OTHER):
        return self.db.as_(who).one("select my_match_labels_get()")

    def count_of(self, table):
        return self.admin(f"select count(*) from {table}")

    def saved(self):
        return (self.count_of("public.compilation_match_labels"), self.count_of("public.match_label_awards"), self.count_of("public.match_label_releases"), self.ledger_rows())

    def tick(self):
        return self.admin("select ryagram_private.match_labels_release_due()")

    def shift_awards(self, column, value):
        """The awards are append-only, so the test lifts its trigger for this one update (moving a time into the past)."""
        self.ex("alter table public.match_label_awards disable trigger match_label_awards_append_only")
        self.ex(f"update public.match_label_awards set {column} = {value}")
        self.ex("alter table public.match_label_awards enable trigger match_label_awards_append_only")

    # ------------------------------------------------------------------ off, then the shape
    def test_off_by_default_refused_in_words_and_nothing_saved(self):
        self.switch_on(OTHER)
        tok = self.sign_in(OTHER)
        pid, sha = self.build(tok)
        before = self.saved()
        self.assertEqual(self.refused(self.good, tok, pid, sha, code="42501"), "Checking matches for free renders is not open yet. Nothing was saved.")
        self.assertEqual(self.saved(), before)
        self.assertIs(self.mine()["open"], False)
        self.rules(enabled=True)
        self.assertIs(self.mine()["open"], True)

    def test_the_report_table_holds_numbers_only(self):
        cols = {r[0] for r in self.d().execute("select column_name from information_schema.columns where table_schema = 'public' and table_name = 'compilation_match_labels'").fetchall()}
        self.assertEqual(cols, {"id", "owner_id", "project_id", "request_sha256", "confirmed", "rejected", "total", "repeat_total", "repeat_agree", "gold_total", "gold_known", "gold_right", "reported_at"})
        types = {r[0] for r in self.d().execute("select data_type from information_schema.columns where table_schema = 'public' and table_name = 'compilation_match_labels' "
                                                "and column_name not in ('id', 'owner_id', 'project_id', 'request_sha256', 'reported_at')").fetchall()}
        self.assertEqual(types, {"integer"}, "every answer column is a count")
        for t in ("match_label_awards", "match_label_releases", "match_label_cancels"):
            names = {r[0] for r in self.d().execute("select column_name from information_schema.columns where table_schema = 'public' and table_name = %s", (t,)).fetchall()}
            self.assertFalse(names & {"path", "file", "phrase", "transcript", "clip", "media", "url", "answer", "gold_id"}, t)

    # ------------------------------------------------------------------ earning
    def test_ten_confirmed_earn_one_held_credit_added_once_after_the_hold(self):
        self.on()
        tok = self.sign_in(OTHER)
        pid, sha = self.build(tok)
        ledger = self.ledger_rows()
        out = self.good(tok, pid, sha, confirmed=10, rejected=6)
        self.assertEqual({k: out[k] for k in ("ok", "already", "credits_held", "credits_added", "not_earned")},
                         {"ok": True, "already": False, "credits_held": 1, "credits_added": 0, "not_earned": None})
        self.assertIsNotNone(out["release_at"])
        self.assertEqual(self.d().execute("select confirmed, rejected, total, repeat_total, repeat_agree, gold_total, gold_known, gold_right from public.compilation_match_labels").fetchone(),
                         (10, 6, 18, 2, 2, 0, 0, 0))
        m = self.mine()
        self.assertEqual((m["reports"], m["confirmed"], m["credits_held"], m["credits_added"], m["lifetime_left"]), (1, 10, 1, 0, 9))
        self.assertEqual(self.tick(), 0, "still held")
        self.assertEqual(self.ledger_rows(), ledger, "nothing added during the hold")
        self.shift_awards("release_at", "now() - interval '1 minute'")
        self.assertEqual(self.tick(), 1)
        self.assertEqual(self.ledger_rows(), ledger + 1)
        self.assertEqual(self.d().execute("select amount, entry::text, pool::text, reason from public.credit_ledger order by id desc limit 1").fetchone(),
                         (1, "grant", "granted", "Free render: checked the matches of a compilation"))
        self.assertEqual(self.tick(), 0, "added once, never twice")
        self.assertEqual(self.ledger_rows(), ledger + 1)
        m = self.mine()
        self.assertEqual((m["credits_held"], m["credits_added"], m["next_release_at"]), (0, 1, None))

    def test_a_zero_hold_adds_the_credit_in_the_same_call(self):
        self.on()
        self.rules(hold_hours=0)
        tok = self.sign_in(OTHER)
        ledger = self.ledger_rows()
        out = self.good(tok, *self.build(tok))
        self.assertEqual((out["credits_held"], out["credits_added"]), (0, 1))
        self.assertEqual(self.ledger_rows(), ledger + 1)

    def test_too_few_a_disagreeing_repeat_and_a_wrong_known_answer_earn_nothing(self):
        self.on()
        self.rules(per_day=20, per_week=20)
        tok = self.sign_in(OTHER)
        self.assertEqual(self.good(tok, *self.build(tok), confirmed=9, rejected=9)["not_earned"], "too_few")
        self.assertEqual(self.good(tok, *self.build(tok), repeat_agree=1)["not_earned"], "repeats")
        self.ex("insert into ryagram_private.calibrate_pack_answers (gold_id, answer) values ('pd-001', 'reject'), ('pd-002', 'confirm'), ('pd-003', 'reject')")
        self.ex("update ryagram_private.calibrate_pack_answers set retired = true where gold_id = 'pd-003'")
        wrong = [{"gold_id": "pd-001", "answer": "confirm"}, {"gold_id": "pd-002", "answer": "confirm"}]
        self.assertEqual(self.good(tok, *self.build(tok), gold=wrong)["not_earned"], "known_answer")
        self.assertEqual(self.d().execute("select gold_total, gold_known, gold_right from public.compilation_match_labels order by id desc limit 1").fetchone(), (2, 2, 1))
        right = [{"gold_id": "pd-001", "answer": "reject"}, {"gold_id": "pd-002", "answer": "confirm"}, {"gold_id": "pd-999", "answer": "confirm"}, {"gold_id": "pd-003", "answer": "confirm"}]
        self.assertIsNone(self.good(tok, *self.build(tok), gold=right)["not_earned"], "an unknown or retired pack id does not count against the person")
        self.assertEqual(self.d().execute("select gold_total, gold_known, gold_right from public.compilation_match_labels order by id desc limit 1").fetchone(), (4, 2, 2))
        self.assertEqual(self.count_of("public.match_label_awards"), 1, "only the last one earned")

    def test_a_new_account_saves_its_report_and_earns_nothing(self):
        self.on(days=3)
        tok = self.sign_in(OTHER)
        out = self.good(tok, *self.build(tok))
        self.assertEqual((out["ok"], out["credits_held"], out["not_earned"]), (True, 0, "account_new"))
        self.assertEqual((self.count_of("public.compilation_match_labels"), self.count_of("public.match_label_awards")), (1, 0))

    # ------------------------------------------------------------------ once per request (RENDERER 17:30)
    def test_must_fail_one_account_cannot_earn_twice_from_the_same_request(self):
        self.on()
        self.rules(per_day=20, per_week=20, hold_hours=0)
        tok = self.sign_in(OTHER)
        pid, sha = self.build(tok, phrase="the same words")
        self.assertEqual(self.good(tok, pid, sha)["credits_added"], 1)
        before = self.saved()
        again = self.good(tok, pid, sha)
        self.assertEqual(again, {"ok": True, "already": True, "credits_held": 0, "credits_added": 0, "release_at": None, "not_earned": "already_sent"})
        rebuilt = self.build(tok, phrase="the same words", pid=pid)                     # a second build of the same request
        self.assertEqual(rebuilt, (pid, sha))
        self.assertEqual(self.good(tok, pid, sha, confirmed=14, rejected=0)["already"], True)
        pid2, sha2 = self.build(tok, phrase="the same words")                            # the same request copied into another project
        self.assertEqual(sha2, sha)
        self.assertEqual(self.good(tok, pid2, sha2)["already"], True)
        self.assertEqual(self.saved(), before, "no second report, no second earn, no second ledger row")
        self.assertEqual(self.good(tok, *self.build(tok, phrase="other words"))["credits_added"], 1, "a different request earns")
        with self.assertRaises(psycopg.errors.UniqueViolation):                         # the table itself refuses a second row for the same request
            self.ex("insert into public.compilation_match_labels (owner_id, project_id, request_sha256, confirmed, rejected, total, repeat_total, repeat_agree, gold_total, gold_known, gold_right) "
                    "values (%s, %s, %s, 10, 0, 10, 0, 0, 0, 0, 0)", OTHER, pid2, sha)

    # ------------------------------------------------------------------ caps
    def test_one_a_day_three_a_week(self):
        self.on()
        tok = self.sign_in(OTHER)
        self.assertIsNone(self.good(tok, *self.build(tok))["not_earned"])
        self.assertEqual(self.good(tok, *self.build(tok))["not_earned"], "day")
        self.shift_awards("created_at", "now() - interval '25 hours'")
        self.assertIsNone(self.good(tok, *self.build(tok))["not_earned"], "a day later: open again")
        self.rules(per_day=10)
        self.assertIsNone(self.good(tok, *self.build(tok))["not_earned"])
        self.assertEqual(self.good(tok, *self.build(tok))["not_earned"], "week", "the fourth in 7 days")

    def test_the_lifetime_cap_and_the_everyone_budget(self):
        self.on()
        self.rules(per_day=50, per_week=100, lifetime_credits=2)
        tok = self.sign_in(OTHER)
        self.good(tok, *self.build(tok))
        self.good(tok, *self.build(tok))
        self.assertEqual(self.good(tok, *self.build(tok))["not_earned"], "lifetime")
        self.assertEqual(self.mine()["lifetime_left"], 0)
        self.rules(weekly_budget_credits=3)
        self.on(THIRD)
        tok3 = self.sign_in(THIRD)
        self.assertIsNone(self.good(tok3, *self.build(tok3, who=THIRD))["not_earned"])
        self.assertEqual(self.good(tok3, *self.build(tok3, who=THIRD))["not_earned"], "budget", "everyone together: 2 + 1 = 3")
        aid = self.admin("select max(id) from public.match_label_awards where owner_id = %s", THIRD)
        self.admin("select ryagram_private.match_label_award_cancel(%s, 'test: room back')", aid)
        self.assertIsNone(self.good(tok3, *self.build(tok3, who=THIRD))["not_earned"], "a cancelled award gives its room back")

    # ------------------------------------------------------------------ refusals
    def test_every_refusal_is_in_words_and_saves_nothing(self):
        self.on()
        tok = self.sign_in(OTHER)
        pid, sha = self.build(tok)
        before = self.saved()
        counts = "The answers are whole numbers from 0 to 200 that add up. Nothing was saved."
        for kw in (dict(confirmed=15, rejected=4), dict(repeat_agree=3), dict(confirmed=-1), dict(total=201), dict(repeat_total=201, repeat_agree=0), dict(confirmed=None)):
            self.assertEqual(self.refused(self.good, tok, pid, sha, code="22023", **kw), counts, kw)
        goldw = "The known-answer list holds at most 6 pack clips, each once, each confirm or reject. Nothing was saved."
        for g in ([{"gold_id": f"pd-00{i}", "answer": "confirm"} for i in range(7)], [{"gold_id": "pd-001", "answer": "confirm"}] * 2, [{"gold_id": "x-001", "answer": "confirm"}],
                  [{"gold_id": "pd-001", "answer": "yes"}], [{"gold_id": "pd-001", "answer": "confirm", "file": "a.mp4"}], [{"gold_id": "pd-001"}], {"gold_id": "pd-001"}, ["pd-001"], None):
            self.assertEqual(self.refused(self.good, tok, pid, sha, code="22023", gold=g), goldw, g)
        never = "This computer has not reported a build of that request, so its answers cannot be taken."
        self.assertEqual(self.refused(self.good, tok, pid, "b" * 64, code="PT404"), never)
        self.on(THIRD)
        tok3 = self.sign_in(THIRD)
        pid3, sha3 = self.build(tok3, who=THIRD)
        self.assertEqual(self.refused(self.good, tok, pid3, sha3, code="PT404"), never, "another person's request")
        self.assertEqual(self.refused(self.good, tok, pid, sha, code="22023", total=26, confirmed=20, rejected=6),
                         "There are more answers than the matches this request found. Nothing was saved.")
        fast = self.build(tok, ago="30 seconds")                                       # 12 + 4 + 2 = 18 answers need 36 seconds
        self.assertEqual(self.refused(self.good, tok, *fast, code="22023"), "Those answers came faster than a person can play the clips. Nothing was saved.")
        old = self.build(tok, ago="8 days")
        self.assertEqual(self.refused(self.good, tok, *old, code="22023"), "That request was built more than 7 days ago, so its answers can no longer be taken.")
        self.assertEqual(self.saved()[:3], before[:3], "nothing saved by any refusal")
        self.ex("update public.account_settings set switches_on = '{}' where owner_id = %s", OTHER)
        self.assertEqual(self.refused(self.good, tok, pid, sha, code="42501"), "Compilations are not open for this account yet.")

    def test_slow_enough_is_accepted_at_the_edge(self):
        self.on()
        tok = self.sign_in(OTHER)
        self.assertTrue(self.good(tok, *self.build(tok, ago="40 seconds"))["ok"], "18 answers after 40 seconds: a person's pace")

    def test_a_plan_with_no_match_count_yet_is_still_taken(self):
        self.on()
        tok = self.sign_in(OTHER)
        pid = self.project()
        sha = self.put(pid, req={**comp.REQ, "phrase": "planned only"})
        rid = self.report(tok, pid, sha, "planning")
        self.ex("update public.compilation_runs set started_at = now() - interval '5 minutes' where id = %s", rid)
        self.assertTrue(self.good(tok, pid, sha)["ok"], "the card shows after Plan, before any build ends")

    # ------------------------------------------------------------------ release and cancel
    def test_the_switch_off_holds_release_and_on_adds_it_once(self):
        self.on()
        tok = self.sign_in(OTHER)
        self.good(tok, *self.build(tok))
        self.shift_awards("release_at", "now() - interval '1 minute'")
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
        self.good(tok, *self.build(tok))
        aid = self.admin("select max(id) from public.match_label_awards")
        cancel = lambda note: self.admin("select ryagram_private.match_label_award_cancel(%s, %s)", aid, note)  # noqa: E731
        self.assertEqual(self.refused(cancel, " x ", code="22023"), "Say why it is being cancelled, in a few words.")
        self.assertEqual(cancel("abuse report")["credits"], 1)
        self.assertEqual(self.admin("select used_credits from ryagram_private.match_label_budget"), 0, "its room goes back")
        self.assertEqual(self.refused(cancel, "again", code="22023"), "That award was already cancelled.")
        self.shift_awards("release_at", "now() - interval '1 minute'")
        self.assertEqual(self.tick(), 0, "a cancelled award is never added")
        self.assertEqual(self.mine()["credits_held"], 0)
        self.rules(per_day=5, hold_hours=0)
        self.good(tok, *self.build(tok))
        added = self.admin("select max(id) from public.match_label_awards")
        self.assertEqual(self.refused(lambda: self.admin("select ryagram_private.match_label_award_cancel(%s, 'too late')", added), code="22023"),
                         "That free render was already added to the account; take it back through the credits ledger, not here.")

    # ------------------------------------------------------------------ append-only and account deletion
    def test_append_only_by_hand_and_the_account_deletion_takes_them(self):
        self.on()
        tok = self.sign_in(OTHER)
        self.good(tok, *self.build(tok))
        for sql in ("update public.compilation_match_labels set confirmed = 99", "delete from public.compilation_match_labels",
                    "update public.match_label_awards set credits = 5", "delete from public.match_label_awards"):
            with self.assertRaises(psycopg.Error) as cm:
                self.ex(sql)
            self.assertEqual(cm.exception.sqlstate, "55000", sql)
        self.ex("delete from auth.users where id = %s", OTHER)
        self.assertEqual((self.count_of("public.compilation_match_labels"), self.count_of("public.match_label_awards")), (0, 0))

    # ------------------------------------------------------------------ grants
    def test_who_can_call_what(self):
        fn = "public.node_calibrate_answers(text,uuid,text,integer,integer,integer,integer,integer,jsonb)"
        self.assertTrue(self.admin("select has_function_privilege('node_runner', %s, 'execute')", fn))
        for role in ("authenticated", "anon", "service_role"):
            self.assertFalse(self.admin("select has_function_privilege(%s, %s, 'execute')", role, fn), role)
        self.assertTrue(self.admin("select has_function_privilege('authenticated', 'public.my_match_labels_get()', 'execute')"))
        for role in ("anon", "service_role", "node_runner"):
            self.assertFalse(self.admin("select has_function_privilege(%s, 'public.my_match_labels_get()', 'execute')", role), role)
        for f in ("ryagram_private.match_labels_release_due()", "ryagram_private.match_label_award_cancel(bigint,text)", "ryagram_private.match_labels_release_owner(uuid)"):
            for role in ("authenticated", "anon", "service_role", "node_runner"):
                self.assertFalse(self.admin("select has_function_privilege(%s, %s, 'execute')", role, f), (role, f))
        for t in ("public.compilation_match_labels", "public.match_label_awards", "public.match_label_releases", "public.match_label_cancels", "ryagram_private.calibrate_pack_answers"):
            for role in ("authenticated", "anon", "service_role"):
                self.assertFalse(self.admin("select has_table_privilege(%s, %s, 'select') or has_table_privilege(%s, %s, 'insert')", role, t, role, t), (role, t))
        self.on()
        with self.assertRaises(psycopg.Error):
            self.db.as_(OTHER).one("select count(*) from public.compilation_match_labels")

    # ------------------------------------------------------------------ live step 88 and the rollback
    def step(self):
        return self.d().execute(STEP88.read_text(encoding="utf-8")).fetchall()

    def test_step_88_pass_after_stop_before_and_the_rollback(self):
        rows = self.step()
        self.assertTrue(rows[0][1].startswith("PASS") and all(r[2] for r in rows), rows)
        self.on()
        tok = self.sign_in(OTHER)
        self.good(tok, *self.build(tok))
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
        for name in ("public.compilation_match_labels", "public.match_label_awards", "ryagram_private.match_label_rules", "ryagram_private.match_label_budget", "ryagram_private.calibrate_pack_answers"):
            self.assertIsNone(self.admin("select to_regclass(%s)::text", name), name)
        self.assertEqual(self.admin("select count(*) from pg_proc where proname like 'match_label%%' or proname = 'node_calibrate_answers' or proname = 'my_match_labels_get'"), 0)
        self.assertEqual(self.ledger_rows(), ledger, "the credits ledger is untouched")
        self.assertTrue(self.admin("select to_regclass('public.compilation_runs') is not null"), "the builds stay")
        self.d().execute(MIG.read_text(encoding="utf-8"))
        self.assertTrue(self.step()[0][1].startswith("PASS"), "forward again")

    def test_the_rollback_twice_keeps_added_credits(self):
        self.on()
        self.rules(hold_hours=0)
        tok = self.sign_in(OTHER)
        self.good(tok, *self.build(tok))
        ledger = self.ledger_rows()
        self.d().execute(RB.read_text(encoding="utf-8"))
        self.d().execute(RB.read_text(encoding="utf-8"))
        self.assertEqual(self.ledger_rows(), ledger, "an added free render stays in the ledger")


if __name__ == "__main__":
    unittest.main()
