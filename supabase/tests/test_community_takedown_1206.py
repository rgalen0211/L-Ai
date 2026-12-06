"""THE COMMUNITY TAKEDOWN PATH, SERVER HALF (migrations/20261206000600_community_takedown.sql, NOT APPLIED) on a local Postgres with every migration.
BUILDER 2026-12-06, from proposals/BUILDER-DMCA-AGENT-AND-TAKEDOWN-1204.md section 6 items 3, 4 and 6 (Ryan 12-06 11:53). Every number is a DRAFT for counsel.
Run from the repo root with TEMP/TMP on D:: <pgvenv>/Scripts/python -m unittest supabase/tests/test_community_takedown_1206.py -v

What it proves, each with the opposite case beside it
  * business days are Monday to Friday: Friday + 10 is the Friday two weeks on; a weekend day is skipped; holidays are NOT taken out (an open question)
  * a hold puts the item on the hidden list and is NOT final: the report decision can neither show it again nor take it down while the case is held;
    after the case is decided it can again
  * restore: refused with no counter-notice, refused before business day 10 (on day 9), refused when a court action is reported; allowed on day 10;
    it shows the item again and closes the open reports as kept
  * take down: final; refused while a counter-notice stands without a court action; allowed with no counter-notice, or with a court action; it counts
    against the owner; a restored case does not count; an unknown owner is counted under null and never reaches the threshold
  * the owner list says at_threshold at 3 take-downs and not at 2
  * the due list: no_counter_notice, waiting, restore_now, late (past day 14), court_action
  * every act writes exactly one audit row naming who, what and the day
  * refused in words: a bad item, a future notice, a report that is not a copyright report on this item, a second open case, a day before the notice
  * every call needs an admin; the tables and rules are closed to every API role; step 109 says STOP before and PASS after; the undo refuses while a case
    exists, then removes everything and leaves the report button working; apply, undo, apply; before the report button the file stops in words
"""
import datetime as dt
import re
import sys
import unittest
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_compilations_for_everyone as comp  # noqa: E402

RYAN, OTHER, THIRD = core.RYAN, core.OTHER, comp.THIRD
MIG = core.ROOT / "migrations" / "20261206000600_community_takedown.sql"
RB = core.ROOT / "rollbacks" / "20261206000600_community_takedown_rollback.sql"
RB_REPORTS = core.ROOT / "rollbacks" / "20261206000300_community_reports_rollback.sql"
MIG_REPORTS = core.ROOT / "migrations" / "20261206000300_community_reports.sql"
STEP = core.ROOT / "live-steps" / "109_community_takedown_check.sql"
setUpModule = comp.setUpModule


def bd(day, n):
    """The n-th Monday-to-Friday day after day: the test's own count, beside the SQL one."""
    while n:
        day += dt.timedelta(days=1)
        if day.isoweekday() < 6:
            n -= 1
    return day


class CommunityTakedown(comp.Compilations):
    # ------------------------------------------------------------------ helpers
    def today(self):
        return self.admin("select ryagram_private.community_today()")

    def call(self, sql, *args, who=RYAN):
        return self.db.as_(who).one(sql, *args)

    def hold(self, item="media-1", notice=None, complete=True, report=None, owner=OTHER, kind="media", who=RYAN):
        notice = notice or self.today() - dt.timedelta(days=60)
        return self.call("select admin_community_copyright_hold(%s, %s, %s, %s, %s, %s, null)", kind, item, notice, complete, report, owner, who=who)

    def record(self, case, what, on=None, who=RYAN):
        return self.call("select admin_community_copyright_record(%s, %s, %s, null)", case, what, on, who=who)

    def restore(self, case, who=RYAN):
        return self.call("select admin_community_copyright_restore(%s, null)", case, who=who)

    def take_down(self, case, who=RYAN):
        return self.call("select admin_community_copyright_take_down(%s, null)", case, who=who)

    def hidden(self):
        return self.db.as_("anon").one("select community_hidden_list()")

    def owners(self):
        return self.call("select admin_community_copyright_owners()")

    def due(self):
        return {r["case"]: r for r in self.call("select admin_community_copyright_due()")}

    def audit(self, case):
        return self.d().execute("select actor_id::text, action, on_day from public.community_copyright_audit where case_id = %s order by id", (case,)).fetchall()

    def creport(self, item="media-1", reason="copyright", who=THIRD, kind="media"):
        return self.db.as_(who).one("select my_community_report_add(%s, %s, %s, null)", kind, item, reason)["id"]

    def counter_on_day(self, n):
        """A counter-notice day C for which today is at or past business day n after C, and before business day n + 1."""
        t, c = self.today(), self.today()
        while not (bd(c, n) <= t < bd(c, n + 1)):
            c -= dt.timedelta(days=1)
        return c

    def step(self):
        return self.d().execute(STEP.read_text(encoding="utf-8")).fetchall()

    # ------------------------------------------------------------------ business days
    def test_business_days_are_monday_to_friday_and_holidays_are_not_taken_out(self):
        cases = [("2026-12-04", 10, "2026-12-18"), ("2026-12-04", 1, "2026-12-07"), ("2026-12-05", 1, "2026-12-07"), ("2026-12-07", 14, "2026-12-25"),
                 ("2026-12-30", 1, "2026-12-31"), ("2026-12-31", 1, "2027-01-01")]                    # Christmas and New Year's Day COUNT (open question)
        for start, n, want in cases:
            self.assertEqual(str(self.admin("select ryagram_private.community_business_day(%s::date, %s)", start, n)), want, (start, n))
            self.assertEqual(str(bd(dt.date.fromisoformat(start), n)), want, "the test's own count agrees")
        for i in range(40):
            d = dt.date(2026, 11, 1) + dt.timedelta(days=i)
            self.assertEqual(self.admin("select ryagram_private.community_business_day(%s::date, 10)", d), bd(d, 10), d)

    # ------------------------------------------------------------------ hold: hidden, not final
    def test_a_hold_hides_the_item_and_the_report_decision_cannot_undo_or_finish_it(self):
        rid = self.creport()
        self.assertEqual(self.hidden(), [], "a copyright report alone hides nothing")
        out = self.hold(report=rid)
        self.assertEqual((out["outcome"], out["hidden"]), ("held", True))
        self.assertEqual(self.hidden(), [{"kind": "media", "id": "media-1"}])
        for decision in ("keep", "take_down"):
            msg = self.refused(self.call, "select admin_community_item_decide('media', 'media-1', %s)", decision, code="55000")
            self.assertEqual(msg, "This item is held on a copyright notice: decide it in its copyright case (restore after a counter-notice, or take down).")
        self.assertEqual(self.hidden(), [{"kind": "media", "id": "media-1"}], "still hidden")
        self.assertEqual(self.admin("select status from public.community_reports where id = %s", rid), "open", "and the report still open")
        self.assertEqual(self.admin("select why from public.community_hidden where item_id = 'media-1'"), "report", "held, not taken down")
        # the opposite case: an item with no case is decided by the report decision as before
        self.creport(item="media-2", reason="minor")
        self.assertFalse(self.call("select admin_community_item_decide('media', 'media-2', 'keep')")["hidden"])
        # and once the case is decided, the report decision works on the item again
        self.record(out["case"], "counter_notice", self.counter_on_day(10))
        self.restore(out["case"])
        self.creport(item="media-1", reason="minor", who=OTHER)
        self.assertTrue(self.call("select admin_community_item_decide('media', 'media-1', 'take_down')")["hidden"])

    # ------------------------------------------------------------------ restore
    def test_restore_needs_a_counter_notice_and_business_day_ten(self):
        case = self.hold()["case"]
        self.assertEqual(self.refused(self.restore, case, code="55000"), "No counter-notice is recorded for this case: the item stays hidden.")
        c9 = self.counter_on_day(9)
        self.record(case, "counter_notice", c9)
        msg = self.refused(self.restore, case, code="55000")
        self.assertEqual(msg, f"The counter-notice came on {c9}: the item can return from {bd(c9, 10)} (business day 10).")
        self.assertEqual(self.hidden(), [{"kind": "media", "id": "media-1"}], "day 9: still hidden")
        # the opposite case: a counter-notice on day 10
        case2 = self.hold(item="media-2")["case"]
        rid = self.creport(item="media-2")
        self.record(case2, "counter_notice", self.counter_on_day(10))
        out = self.restore(case2)
        self.assertEqual((out["outcome"], out["hidden"], out["reports_closed"]), ("restored", False, 1))
        self.assertEqual(self.hidden(), [{"kind": "media", "id": "media-1"}], "only the day-10 item is shown again")
        self.assertEqual(self.admin("select status from public.community_reports where id = %s", rid), "kept")
        self.assertEqual(self.refused(self.restore, case2, code="55000"), "That copyright case is already decided (restored).")

    def test_restore_is_refused_when_a_court_action_is_reported(self):
        case = self.hold()["case"]
        self.record(case, "counter_notice", self.counter_on_day(30))
        self.record(case, "court_action")
        self.assertEqual(self.refused(self.restore, case, code="55000"), "A court action was reported: the item stays hidden.")
        self.assertEqual(self.due()[case]["state"], "court_action")
        # the opposite case: the same day-30 counter-notice without a court action restores
        case2 = self.hold(item="media-2")["case"]
        self.record(case2, "counter_notice", self.counter_on_day(30))
        self.assertEqual(self.restore(case2)["outcome"], "restored")

    # ------------------------------------------------------------------ take down and the owner count
    def test_take_down_is_final_counts_and_is_refused_while_a_counter_notice_stands(self):
        case = self.hold()["case"]
        self.record(case, "counter_notice", self.counter_on_day(3))
        self.assertEqual(self.refused(self.take_down, case, code="55000"),
                         "A counter-notice is recorded and no court action: the item returns from business day 10 (the restore), it is not taken down.")
        self.record(case, "court_action")
        out = self.take_down(case)
        self.assertEqual((out["outcome"], out["hidden"], out["counted_for"]), ("taken_down", True, OTHER))
        self.assertEqual(self.admin("select why from public.community_hidden where item_id = 'media-1'"), "taken_down")
        self.assertEqual(self.refused(self.hold, code="55000"), "This item is already taken down.")
        self.assertEqual(self.refused(self.restore, case, code="55000"), "That copyright case is already decided (taken_down).")
        # with no counter-notice at all: taken down too, on an incomplete notice, and that counts
        self.take_down(self.hold(item="media-2", complete=False)["case"])
        self.assertEqual(self.owners(), [{"owner_id": OTHER, "taken_down": 2, "from_complete_notices": 1, "threshold": 3, "at_threshold": False}])

    def test_the_owner_list_reaches_the_threshold_at_three_and_restores_do_not_count(self):
        for i in range(2):
            self.take_down(self.hold(item=f"t{i}")["case"])
        restored = self.hold(item="r0")["case"]
        self.record(restored, "counter_notice", self.counter_on_day(12))
        self.restore(restored)
        self.take_down(self.hold(item="x0", owner=THIRD)["case"])
        self.take_down(self.hold(item="u0", owner=None)["case"])
        self.assertEqual({o["owner_id"]: (o["taken_down"], o["at_threshold"]) for o in self.owners()}, {OTHER: (2, False), THIRD: (1, False), None: (1, False)})
        self.take_down(self.hold(item="t2")["case"])
        self.assertEqual(self.owners()[0], {"owner_id": OTHER, "taken_down": 3, "from_complete_notices": 3, "threshold": 3, "at_threshold": True})
        for i in range(3):
            self.take_down(self.hold(item=f"u{i + 1}", owner=None)["case"])
        self.assertEqual([(o["owner_id"], o["at_threshold"]) for o in self.owners() if o["owner_id"] is None], [(None, False)], "owner unknown never reaches it")
        self.assertEqual(self.admin("select count(*) from auth.users where id = %s", OTHER), 1, "nothing closed the account")

    # ------------------------------------------------------------------ the due list and the audit
    def test_the_due_list_states_and_dates(self):
        none = self.hold(item="a")["case"]
        waiting = self.hold(item="b")["case"]
        self.record(waiting, "counter_notice", self.counter_on_day(2))
        now = self.hold(item="c")["case"]
        self.record(now, "counter_notice", self.counter_on_day(13))
        late = self.hold(item="d")["case"]
        c15 = self.counter_on_day(15)
        self.record(late, "counter_notice", c15)
        due = self.due()
        self.assertEqual({k: v["state"] for k, v in due.items()}, {none: "no_counter_notice", waiting: "waiting", now: "restore_now", late: "late"})
        self.assertEqual((due[late]["restore_from"], due[late]["restore_by"]), (str(bd(c15, 10)), str(bd(c15, 14))))
        self.assertIsNone(due[none]["restore_from"])
        self.restore(late)
        self.assertNotIn(late, self.due(), "a decided case leaves the list")

    def test_the_due_list_edges_day_9_10_14_and_15(self):
        """CC2 16:33: the window's edges. Today is pinned to a Wednesday (in this test database only) so that 'today is exactly business day n'
        exists whatever day the test runs on; each counter-notice day C is found so that business day n after C is that Wednesday."""
        t = dt.date(2026, 11, 18)
        self.assertEqual(t.isoweekday(), 3)
        self.d().execute("create or replace function ryagram_private.community_today() returns date language sql stable set search_path = '' as $f$ select date '2026-11-18' $f$")
        self.assertEqual(self.today(), t)

        def counter_for(n):
            c = t
            while bd(c, n) != t:
                c -= dt.timedelta(days=1)
            return c

        want = {9: "waiting", 10: "restore_now", 14: "restore_now", 15: "late"}
        cases = {}
        for n in want:
            case = self.hold(item=f"e{n}")["case"]
            self.record(case, "counter_notice", counter_for(n))
            cases[case] = n
        due = self.due()
        self.assertEqual({n: due[case]["state"] for case, n in cases.items()}, want)
        by14 = next(case for case, n in cases.items() if n == 14)
        self.assertEqual(due[by14]["restore_by"], str(t), "day 14 is the restore-by day itself, still restore_now")
        by10 = next(case for case, n in cases.items() if n == 10)
        self.assertEqual(due[by10]["restore_from"], str(t), "day 10 is the restore-from day itself")
        # the restore call on the same edges: day 9 refused, day 10 allowed
        by9 = next(case for case, n in cases.items() if n == 9)
        self.refused(self.restore, by9, code="55000")
        self.assertEqual(self.restore(by10)["outcome"], "restored")

    def test_every_act_writes_one_audit_row(self):
        case = self.hold()["case"]
        c = self.counter_on_day(11)
        self.record(case, "uploader_told", c)
        self.record(case, "counter_notice", c)
        self.restore(case)
        t, n = self.today(), self.today() - dt.timedelta(days=60)
        self.assertEqual(self.audit(case), [(RYAN, "hold", n), (RYAN, "uploader_told", c), (RYAN, "counter_notice", c), (RYAN, "restore", t)])
        self.assertEqual(self.refused(self.record, case, "court_action", code="55000"), "That copyright case is already decided (restored).")
        self.assertEqual(len(self.audit(case)), 4, "a refused act writes nothing")

    # ------------------------------------------------------------------ refused in words
    def test_bad_calls_are_refused_in_words_and_change_nothing(self):
        t = self.today()
        self.assertEqual(self.refused(self.hold, kind="film", code="22023"), "That item is not in the form Community reads.")
        self.assertEqual(self.refused(self.hold, item="C:/x", code="22023"), "That item is not in the form Community reads.")
        self.assertEqual(self.refused(self.hold, notice=t + dt.timedelta(days=1), code="22023"),
                         "Give the day the notice came (not in the future) and whether it holds every item the law asks for.")
        other_reason = self.creport(reason="other")
        self.assertEqual(self.refused(self.hold, report=other_reason, code="22023"), "That report is not a copyright report on this item.")
        on_other_item = self.creport(item="media-9")
        self.assertEqual(self.refused(self.hold, report=on_other_item, code="22023"), "That report is not a copyright report on this item.")
        self.assertEqual(self.refused(self.hold, owner="99999999-9999-9999-9999-999999999999", code="22023"), "There is no account with that id.")
        self.assertEqual(self.admin("select count(*) from public.community_copyright_cases"), 0, "nothing saved")
        case = self.hold(notice=t - dt.timedelta(days=5))["case"]
        self.assertEqual(self.refused(self.hold, code="PT409"), "This item already has an open copyright case.")
        self.assertEqual(self.refused(self.record, case, "counter_notice", t - dt.timedelta(days=6), code="22023"),
                         f"That day is not possible for this case: not in the future, and not before the notice came ({t - dt.timedelta(days=5)}).")
        self.assertEqual(self.refused(self.record, case, "counter_notice", t + dt.timedelta(days=1), code="22023")[:31], "That day is not possible for th")
        self.assertEqual(self.refused(self.record, case, "restored", code="22023"), "Record uploader_told, counter_notice or court_action.")
        self.record(case, "uploader_told")
        self.assertEqual(self.refused(self.record, case, "uploader_told", code="PT409"), "That is already recorded on this case.")
        self.assertEqual(self.refused(self.restore, 987654, code="22023"), "There is no copyright case with that number.")
        self.assertEqual(self.refused(self.call, "select admin_community_copyright_restore(%s, %s)", case, "x" * 501, code="22023"), "The reason is at most 500 characters.")

    # ------------------------------------------------------------------ who may call; closed tables; step 109; the undo
    def test_every_call_needs_an_admin_and_the_tables_are_closed(self):
        case = self.hold()["case"]
        calls = [lambda: self.hold(item="z", who=OTHER), lambda: self.record(case, "uploader_told", who=OTHER), lambda: self.restore(case, who=OTHER),
                 lambda: self.take_down(case, who=OTHER), lambda: self.call("select admin_community_copyright_due()", who=OTHER),
                 lambda: self.call("select admin_community_copyright_owners()", who=OTHER)]
        for c in calls:
            self.assertEqual(self.refused(c, code="42501"), "Only an admin can do this.")
        with self.assertRaises(psycopg.Error):
            self.db.as_("anon").one("select admin_community_copyright_due()")
        for t in ("public.community_copyright_cases", "public.community_copyright_audit", "ryagram_private.community_takedown_rules"):
            for role in ("anon", "authenticated", "service_role"):
                self.assertFalse(self.admin("select has_table_privilege(%s, %s, 'select') or has_table_privilege(%s, %s, 'insert')", role, t, role, t), (role, t))
        self.assertEqual(len(self.audit(case)), 1, "the refused calls wrote nothing")

    def test_step_109_pass_after_stop_before_and_the_undo(self):
        rows = self.step()
        self.assertTrue(rows[0][1].startswith("PASS") and all(r[2] for r in rows), rows)
        case = self.hold()["case"]
        with self.assertRaises(psycopg.Error) as cm:
            self.d().execute(RB.read_text(encoding="utf-8"))
        self.db.c.execute("rollback")
        self.assertEqual(cm.exception.diag.message_primary, "There are 1 copyright cases and 1 audit rows: read them first, and remove them only on Ryan's word. Nothing was changed.")
        self.assertEqual(self.admin("select count(*) from public.community_copyright_cases where id = %s", case), 1)
        self.d().execute("delete from public.community_copyright_audit; delete from public.community_copyright_cases; delete from public.community_hidden")
        self.d().execute(RB.read_text(encoding="utf-8"))
        rows = self.step()
        self.assertTrue(rows[0][1].startswith("STOP"), rows)
        self.assertEqual([r[2] for r in rows[1:]], [False] * (len(rows) - 1), rows)
        self.assertEqual(self.admin("select count(*) from pg_proc where proname like '%%community_copyright%%' or proname in "
                                    "('community_business_day', 'community_today', 'community_hidden_case_guard', 'community_held_case', 'community_case_why')"), 0)
        self.assertEqual(self.admin("select count(*) from pg_trigger where tgname = 'community_hidden_case_guard'"), 0)
        # the report button works as before
        self.creport(item="m", reason="minor")
        self.assertFalse(self.call("select admin_community_item_decide('media', 'm', 'keep')")["hidden"])
        self.d().execute(RB.read_text(encoding="utf-8"))
        self.d().execute(MIG.read_text(encoding="utf-8"))
        self.assertTrue(self.step()[0][1].startswith("PASS"), "forward again")

    def test_step_109_sees_a_visitor_door_a_guard_off_and_a_changed_number(self):
        """MUST-FAIL for the after-check."""
        self.d().execute("grant execute on function public.admin_community_copyright_due() to anon")
        self.assertEqual({r[0]: r[2] for r in self.step()}[5], False)
        self.d().execute("revoke execute on function public.admin_community_copyright_due() from anon")
        self.d().execute("alter table public.community_hidden disable trigger community_hidden_case_guard")
        self.assertEqual({r[0]: r[2] for r in self.step()}[6], False)
        self.d().execute("alter table public.community_hidden enable trigger community_hidden_case_guard")
        self.d().execute("alter table ryagram_private.community_takedown_rules alter column restore_from_day set default 9")
        rows = self.step()
        self.assertEqual((rows[0][1][:4], {r[0]: r[2] for r in rows[1:]}), ("STOP", {2: True, 3: True, 4: True, 5: True, 6: True, 7: False}))

    def test_before_the_report_button_the_file_stops_and_changes_nothing(self):
        self.d().execute(RB.read_text(encoding="utf-8"))
        self.d().execute(RB_REPORTS.read_text(encoding="utf-8"))
        with self.assertRaises(psycopg.Error) as err:
            self.d().execute(MIG.read_text(encoding="utf-8"))
        self.db.c.execute("rollback")
        self.assertEqual(err.exception.diag.message_primary,
                         "Apply 20261206000300_community_reports.sql first: the Community report tables are not there yet. Nothing was changed.")
        self.assertIsNone(self.admin("select to_regclass('public.community_copyright_cases')::text"), "nothing was changed")
        self.d().execute(MIG_REPORTS.read_text(encoding="utf-8"))
        self.d().execute(MIG.read_text(encoding="utf-8"))
        self.assertTrue(self.step()[0][1].startswith("PASS"))

    def test_the_file_ends_with_gate_apply(self):
        t = MIG.read_text(encoding="utf-8")
        self.assertTrue(re.search(r"select ryagram_private\.gate_apply\(\);[^\n]*\n\ncommit;\n$", t), "gate_apply is the last statement")


if __name__ == "__main__":
    unittest.main()
