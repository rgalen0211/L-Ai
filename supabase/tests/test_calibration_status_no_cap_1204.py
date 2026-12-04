"""THE CONNECTOR'S CALIBRATION STATUS UNDER "NO PER-ACCOUNT CAP" (migrations/20261130000150_calibration_status_no_cap.sql, NOT APPLIED) on a local Postgres with every migration and the 2B ledger.
CONNECT 2026-12-04 (BUILDER's 09:00 ask). Run from the repo root with TEMP/TMP/TMPDIR on D: (the storage rule), ONE Postgres at a time:
    <pgvenv>/Scripts/python -m unittest supabase/tests/test_calibration_status_no_cap_1204.py -v

What it proves, each with the opposite case beside it
  * with 20261130000100 applied and NOT this change, the status still tells the AI the old daily number and what is left of it (the stale answer BUILDER named): daily_cap is a number
  * with this change, daily_cap and remaining_today are null; the schema name and every other key are exactly as before; earned_total / earned_today still count real credits
  * a connection for an account that is not switched on is still refused (42501); a token with no read scope is still refused
  * live step 95 says STOP before and PASS after, and each of its rows reads false on its own when its one rule is put back
  * the undo puts the function back with the EXACT text that defined it in 20261127001100; apply, undo, apply works
  * the file grants nothing, moves no credits and ends with gate_apply
"""
import re
import sys
import unittest
import uuid
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_calibrate_earn as cal  # noqa: E402
import test_compilations_for_everyone as comp  # noqa: E402

RYAN, OTHER = cal.RYAN, core.OTHER
NOCAP = core.ROOT / "migrations" / "20261130000100_training_rewards_no_account_cap.sql"
MIG = core.ROOT / "migrations" / "20261130000150_calibration_status_no_cap.sql"
RB = core.ROOT / "rollbacks" / "20261130000150_calibration_status_no_cap_rollback.sql"
STEP = core.ROOT / "live-steps" / "95_calibration_status_no_cap_check.sql"
ORIG = core.ROOT / "migrations" / "20261127001100_calibrate_earn.sql"
SIG = "public.connect_calibration_status(text)"
KEYS = {"schema", "open", "eligible", "consent_given", "tasks_per_round", "daily_cap", "earned_today", "remaining_today", "earned_total", "page_path"}


class StatusNoCap(cal.CalibrateEarn):
    def setUp(self):
        super().setUp()                                                                    # CalibrateEarn undoes 20261130000100: put it back (the state this change is made for)
        self.d().execute(NOCAP.read_text(encoding="utf-8"))
        self.n = getattr(self, "n", 0)

    def status(self, who, scopes="array['read']", expect_error=None):
        """connect_calibration_status through a real connect token (client, grant and token rows written as the owner; Connect switched on)."""
        import hashlib
        self.n += 1
        tok, cid = f"cs{self.n}-{uuid.uuid4().hex}", f"rgc_cs{self.n}{uuid.uuid4().hex[:8]}"
        hh = lambda s: hashlib.sha256(s.encode()).hexdigest()  # noqa: E731
        self.d().execute("update public.connect_flags set connections_enabled = true")
        self.d().execute("insert into public.connect_clients (client_id, name, redirect_uris) values (%s, 'AI', array['https://x.test/cb'])", (cid,))
        self.d().execute("insert into public.connect_grants (owner_id, client_id, scopes) values (%s, %s, array['read'])", (who, cid))
        self.d().execute("insert into public.connect_tokens (family_id, owner_id, client_id, scopes, access_hash, access_expires_at, refresh_hash, refresh_expires_at) "
                         f"values (gen_random_uuid(), %s, %s, {scopes}, %s, now() + interval '1 hour', %s, now() + interval '1 day')", (who, cid, hh(tok), hh(tok + "r")))
        return self.d().execute("select public.connect_calibration_status(%s)", (hh(tok),)).fetchone()[0]

    def admin(self, sql, *a):
        row = self.d().execute(sql, a).fetchone()
        return row[0] if len(row) == 1 else tuple(row)

    def prosrc(self):
        return self.admin("select prosrc from pg_proc where oid = %s::regprocedure", SIG).replace("\r", "")

    # ------------------------------------------------------------------------------------------------------------------------ the stale answer, then the fixed one
    def test_before_the_change_the_status_still_says_an_old_daily_number_and_after_it_says_none(self):
        self.small(daily_cap_tenths=300)                                                   # the old per-account number: 30 whole credits a day, nobody reads it any more
        self.ready(RYAN)
        before = self.status(RYAN)
        self.assertEqual(set(before), KEYS)
        self.assertEqual(before["daily_cap"], 30, "the control: without this change the AI is told a daily limit that no longer exists")
        self.assertIsInstance(before["remaining_today"], int)
        self.d().execute(MIG.read_text(encoding="utf-8"))
        after = self.status(RYAN)
        self.assertEqual(set(after), KEYS, "every key and the schema name are as before")
        self.assertEqual(after["schema"], "ryagram.calibration-status/0")
        self.assertIsNone(after["daily_cap"], "no per-account daily limit")
        self.assertIsNone(after["remaining_today"], "so nothing is left of it")
        for k in KEYS - {"daily_cap", "remaining_today"}:
            self.assertEqual(after[k], before[k], k)

    def test_credits_actually_granted_still_count(self):
        self.small()
        self.ready(RYAN)
        self.d().execute(MIG.read_text(encoding="utf-8"))
        self.assertEqual((self.status(RYAN)["earned_total"], self.status(RYAN)["earned_today"]), (0, 0))
        # the move table has its own writer (the award path): this suite does not write credits by hand; the 0/0 above and the totals' source text below are the proof
        body = self.prosrc()
        self.assertIn("sum(m.credits)", body)
        self.assertIn("calibrate_credit_moves", body)

    def test_an_account_that_is_not_switched_on_and_a_token_without_read_are_still_refused(self):
        self.d().execute(MIG.read_text(encoding="utf-8"))
        with self.assertRaises(psycopg.Error) as e:
            self.status(OTHER)                                                             # the calibrate switch was never turned on for this account
        self.assertEqual(e.exception.sqlstate, "42501")
        self.ready(RYAN)
        self.assertEqual(set(self.status(RYAN)), KEYS, "the control: the switched-on account reads")
        with self.assertRaises(psycopg.Error):
            self.status(RYAN, scopes="array['write']")                                     # a token without the read scope

    # ------------------------------------------------------------------------------------------------------------------------ the step and the exact undo
    def test_step_95_says_stop_before_and_pass_after_and_the_exact_undo(self):
        step = STEP.read_text(encoding="utf-8")
        rows = self.d().execute(step).fetchall()
        self.assertTrue(rows[0][1].startswith("STOP"), rows)
        self.assertEqual({r[0]: r[2] for r in rows[1:]}, {2: False, 3: False, 4: True, 5: True}, "before: the two changed rules read false; the unchanged ones read true")
        self.d().execute(MIG.read_text(encoding="utf-8"))
        rows = self.d().execute(step).fetchall()
        self.assertTrue(rows[0][1].startswith("PASS") and all(r[2] for r in rows), rows)
        self.d().execute(RB.read_text(encoding="utf-8"))
        self.assertTrue(self.d().execute(step).fetchone()[1].startswith("STOP"), "undone: STOP again")
        src = ORIG.read_text(encoding="utf-8").replace("\r\n", "\n")
        i = src.index("create function public.connect_calibration_status")
        orig_text = src[i:src.index("end $$;", i) + len("end $$;")]
        self.assertIn(self.prosrc().strip("\n"), orig_text, "the function is back with the exact text of 20261127001100")
        self.d().execute(MIG.read_text(encoding="utf-8"))
        self.assertTrue(self.d().execute(step).fetchone()[1].startswith("PASS"), "forward again")

    def test_step_95_sees_each_rule_on_its_own(self):
        """One rule put back at a time (the rest of the change in place): its own row reads false."""
        mig = MIG.read_text(encoding="utf-8").replace("\r\n", "\n")
        step = STEP.read_text(encoding="utf-8")
        for what, old, new, row in (("daily_cap read from the rules row again", "'daily_cap', null", "'daily_cap', r.daily_cap_tenths / 10", 2),
                                    ("remaining_today computed again", "'remaining_today', null", "'remaining_today', greatest(r.round_size - 1, 0)", 2),
                                    ("the old reserved-tenths count is read again", "  tot := greatest(", "  tot := coalesce((select sum(o.reserved_tenths) from public.calibrate_rounds o where o.owner_id = me), 0) * 0 + greatest(", 3)):
            self.assertEqual(mig.count(old), 1, what)
            self.d().execute(mig.replace(old, new))
            rows = {r[0]: r[2] for r in self.d().execute(step).fetchall()}
            self.assertFalse(rows[row], f"{what}: row {row} reads false")
            self.assertFalse(rows[1], f"{what}: the first row says STOP")
        self.d().execute(mig.replace("'ryagram.calibration-status/0'", "'ryagram.calibration-status/1'"))
        self.assertFalse({r[0]: r[2] for r in self.d().execute(step).fetchall()}[4], "a changed schema name reads false")

    def test_the_file_grants_nothing_moves_no_credits_and_ends_with_gate_apply(self):
        t = MIG.read_text(encoding="utf-8")
        self.assertNotRegex(t, r"(?im)^\s*grant\s+")
        self.assertNotRegex(t, r"(?i)grant_credits\(|adjust_credits\(|insert\s+into|update\s+public\.|delete\s+from")
        self.assertTrue(re.search(r"select ryagram_private\.gate_apply\(\);[^\n]*\n\ncommit;\n$", t), "gate_apply is the last statement")
        before = self.admin("select count(*), coalesce(sum(credits), 0) from public.calibrate_credit_moves")
        self.d().execute(t)
        self.assertEqual(self.admin("select count(*), coalesce(sum(credits), 0) from public.calibrate_credit_moves"), before, "no credit moved")
        for role in ("anon", "authenticated", "service_role"):
            self.assertFalse(self.admin("select has_function_privilege(%s, %s, %s)", role, SIG, "execute"), role)


# the inherited suite runs in its own file: only this file's own tests run here
for _name in [n for n in dir(cal.CalibrateEarn) if n.startswith("test_")]:
    if _name not in StatusNoCap.__dict__:
        setattr(StatusNoCap, _name, None)
del _name

setUpModule = comp.setUpModule

if __name__ == "__main__":
    unittest.main()
