"""The Wednesday live step GEO owns (LAUNCH-LIVE-STEPS section 00, step 3a), on a local Postgres with every migration. GEO 2026-11-23.

  * live-steps/52_join_daily_max_set.sql, run part by part as Ryan will: part 1 shows 200 and the flag; part 2 with Ryan's number
    sets it and join_reserve then answers 'full' past that number (and not before; a repeat of the same address takes no second place); part 3 shows the number; part 2 unchanged
    (the undo) puts 200 back and the next stranger is let in again. The file's part 2 as shipped changes nothing.
  * live-steps/58_wednesday_watch.sql (CC1 10:05): read-only; on a quiet database every row reads calm (0 waiting, none failed,
    each scheduled job's last run); then each row moves on its own planted case: 2 queued (the oldest 45 min), 3 sign-ups in the
    last hour of which 2 made 30 min ago and 1 of those not opened, a failed crash twice + an older failure outside the hour,
    2 different addresses (one of them twice) against a size of 10, a job that never ran and one inactive, a tester's own-computer
    job left out, a job claimed 15 min ago and never started, the enabled PC's last check-in, a 403 and an unanswered call. It changes nothing.
Run from the repo root:
    pgvenv/Scripts/python -m unittest supabase/tests/test_wed_live_steps.py -v
"""
import hashlib
import re
import sys
import unittest

import psycopg
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402

setUpModule = core.setUpModule
STEP52 = core.ROOT / "live-steps" / "52_join_daily_max_set.sql"
STEP58 = core.ROOT / "live-steps" / "58_wednesday_watch.sql"
STEP65 = core.ROOT / "live-steps" / "65_welcome_grant_watch.sql"
BUSY = "busiest caller in the last hour (tries from one address, the limit is 5 an hour)"
PACE = "sign-up pace (different addresses, last hour)"
ROW12 = "verified sign-ups in the last 24 hours that got NO welcome credits"
CRON_STANDIN = """
create schema if not exists cron;
create table if not exists cron.job (jobid serial primary key, jobname text unique, schedule text, command text, active boolean not null default true);
create table if not exists cron.job_run_details (jobid int, status text, start_time timestamptz not null default now());
create schema if not exists net;
create table if not exists net._http_response (id bigint primary key, status_code int, content text, created timestamptz not null default now());
"""


def parts():
    """the three statements, split on the file's own '-- PART n' headers, exactly as Ryan pastes them"""
    text = STEP52.read_text(encoding="utf-8")
    chunks = re.split(r"^-- PART \d.*$", text, flags=re.M)[1:]
    assert len(chunks) == 3, len(chunks)
    return [c.strip() for c in chunks]


class WedLiveSteps(core.Base):
    def d(self):
        return self.db.as_(None).c

    def join(self, mail, ip):
        return self.db.as_("service").one("select public.join_reserve(%s, %s)", mail, ip)

    def test_GEO_52_sets_the_size_and_the_undo_puts_200_back(self):
        p1, p2, p3 = parts()
        self.assertIn("= 200;", p2, "the shipped part 2 is the undo: it sets the default")
        self.assertTrue(p1.lstrip().lower().startswith("select") and p3.lstrip().lower().startswith("select"), "parts 1 and 3 are read-only")
        self.assertEqual(self.d().execute(p1).fetchall(), [(200, False)], "BEFORE: the default, sign-up still closed")
        self.d().execute(p2)                                                     # unchanged = no change
        self.assertEqual(self.d().execute(p3).fetchall(), [(200,)])
        self.assertEqual(self.d().execute("select join_open, waiting_accounts from public.ops_settings").fetchall(), [(False, False)], "part 2 touches nothing but the size: it never opens sign-up or moves the waiting switch")
        self.d().execute("update public.ops_settings set join_open = true")     # live step 47
        self.d().execute(p2.replace("= 200;", "= 2;"))                          # Ryan types his number
        self.assertEqual(self.d().execute(p3).fetchall(), [(2,)], "AFTER shows his number")
        self.assertEqual(self.join("a@example.com", "ipA"), {"ok": True})
        self.assertEqual(self.join("a@example.com", "ipA2"), {"ok": True}, "the same person pressing Send again takes no second place (people, not tries)")
        self.assertEqual(self.join("b@example.com", "ipB"), {"ok": True})
        self.assertEqual(self.join("c@example.com", "ipC"), {"ok": False, "reason": "full"}, "the 3rd try with a size of 2")
        self.assertEqual(self.join("b@example.com", "ipB2"), {"ok": True}, "a person who already holds a place is let through on a full day (their email went missing)")
        self.d().execute(p2)                                                     # the undo
        self.assertEqual(self.d().execute(p3).fetchall(), [(200,)])
        self.assertEqual(self.join("c@example.com", "ipC"), {"ok": True}, "after the undo the next stranger is let in")


    def watch(self):
        return {r[0]: (r[1], r[2]) for r in self.d().execute(STEP58.read_text(encoding="utf-8")).fetchall()}

    def watch65(self):
        rows = self.d().execute(STEP65.read_text(encoding="utf-8")).fetchall()
        self.assertEqual(len(rows), 1, "step 65 is one row")
        self.assertEqual(rows[0][0], ROW12)
        return rows[0][1]

    def job(self, pid, vid, state, minutes_ago, code=None, run_on="house", claimed_minutes_ago=None):
        return self.d().execute(
            "insert into public.jobs (owner_id, project_id, version_id, job_type, story, story_sha256, state, created_at, queued_at, ended_at, error_code, run_on, claimed_at)"
            " values (%s, %s, %s, 'contact_sheet', '{}'::jsonb, repeat('a', 64), %s, now() - make_interval(mins => %s), now() - interval '1 minute',"
            " case when %s in ('failed', 'editorial_action_required', 'complete') then now() - make_interval(mins => %s) end, %s, %s,"
            " case when %s::int is null then null else now() - make_interval(mins => %s::int) end) returning id",
            (core.RYAN, pid, vid, state, minutes_ago, state, minutes_ago, code, run_on, claimed_minutes_ago, claimed_minutes_ago)).fetchone()[0]

    def test_GEO_58_the_wednesday_watch_reads_each_signal_and_changes_nothing(self):
        self.d().execute(CRON_STANDIN)
        self.d().execute("update auth.users set created_at = now() - interval '2 days'")   # the template's four test users are not new sign-ups
        self.d().execute("insert into cron.job (jobname, schedule, command) values ('ops-tick', '* * * * *', 'x'), ('purge-partial-uploads', '30 * * * *', 'x')")
        self.d().execute("insert into cron.job (jobname, schedule, command, active) values ('cost-sync', '0 * * * *', 'x', false)")
        tick = self.d().execute("select jobid from cron.job where jobname = 'ops-tick'").fetchone()[0]
        self.d().execute("insert into cron.job_run_details (jobid, status, start_time) values (%s, 'failed', now() - interval '5 minutes'), (%s, 'succeeded', now() - interval '1 minute')", (tick, tick))
        self.d().execute("insert into net._http_response (id, status_code, created) values (1, 200, now() - interval '2 minutes'), (2, 500, now() - interval '3 hours')")
        before = self.d().execute("select (select count(*) from public.jobs), (select count(*) from auth.users), (select count(*) from public.join_attempts)").fetchone()
        w = self.watch()
        self.assertEqual(list(w)[:10], ["jobs waiting now for the render PC", "jobs claimed by the render PC but not started after 10 minutes", "render PC last checked in",
                                       "sign-ups in the last hour", "sign-ups not opened 20 minutes after (made 20 to 60 min ago)",
                                       "failed or needs-decision jobs in the last hour, by code", "sign-up size used (different addresses, last 24 hours)",
                                       "sign-up pace (different addresses, last hour)", BUSY,
                                       "scheduled calls answered with an error in the last hour"], "the ten rows, in order (CONNECT 12-08: the two hourly rows sit next to row 7)")
        self.assertEqual(w["jobs waiting now for the render PC"][0], "0 waiting; oldest made 0 min ago")
        self.assertEqual(w["jobs claimed by the render PC but not started after 10 minutes"][0], "0")
        self.assertEqual(w["render PC last checked in"][0], "never")
        self.assertEqual(w["sign-ups in the last hour"][0], "0")
        self.assertEqual(w["sign-ups not opened 20 minutes after (made 20 to 60 min ago)"][0], "0 of 0")
        self.assertEqual(w["failed or needs-decision jobs in the last hour, by code"][0], "none")
        self.assertEqual(w["sign-up size used (different addresses, last 24 hours)"][0], "0 of 200")
        self.assertEqual(w[PACE][0], "0 in the last hour (the daily size is 200)")
        self.assertEqual(w[BUSY][0], "no tries")
        self.assertEqual(w["scheduled calls answered with an error in the last hour"][0], "0 of 1", "the 3-hour-old 500 is outside the hour")
        self.assertEqual(w["scheduled job ops-tick"][0], "succeeded 1 min ago", "the LAST run, not an older failed one")
        self.assertEqual(w["scheduled job purge-partial-uploads"][0], "never ran")
        self.assertTrue(w["scheduled job cost-sync"][0].endswith("(NOT ACTIVE)"))
        self.assertEqual(w["full films waiting for YOUR approval (#/admin/renders)"][0], "0 waiting; oldest made 0 min ago")
        self.assertEqual(w["account deletions waiting for YOU to close by hand"][0], "0 waiting; oldest asked 0 h ago")
        self.assertNotIn(ROW12, w, "row 12 lives in step 65 now (CC1 17:48)")
        self.assertTrue(self.watch65().startswith("0 (welcome setting now "))
        # plant one case per row
        pid = self.d().execute("insert into public.projects (owner_id, title) values (%s, 'w') returning id", (core.RYAN,)).fetchone()[0]
        vid = self.d().execute("insert into public.versions (project_id, owner_id, number) values (%s, %s, 1) returning id", (pid, core.RYAN)).fetchone()[0]
        self.job(pid, vid, "queued", 45)                                         # made 45 min ago, requeued 1 min ago: the wait counts from creation
        self.job(pid, vid, "queued", 5)
        self.d().execute("insert into public.account_settings (owner_id, local_compute) values (%s, true) on conflict (owner_id) do update set local_compute = true", (core.RYAN,))
        self.job(pid, vid, "queued", 300)                                       # a tester's own computer (the insert trigger sets owner_local): not the render PC's queue
        self.d().execute("update public.account_settings set local_compute = false where owner_id = %s", (core.RYAN,))
        self.assertEqual(self.d().execute("select count(*) from public.jobs where run_on = 'owner_local'").fetchone()[0], 1, "the laptop job really is owner_local")
        self.job(pid, vid, "claimed", 20, claimed_minutes_ago=15)                # claimed 15 min ago, never started
        self.job(pid, vid, "claimed", 20, claimed_minutes_ago=3)                 # claimed just now: fine
        self.job(pid, vid, "failed", 10, "crash")
        self.job(pid, vid, "failed", 20, "crash")
        self.job(pid, vid, "editorial_action_required", 30, None)
        self.job(pid, vid, "failed", 90, "limit_exceeded")                      # outside the hour
        ladder = self.job(pid, vid, "complete", 10)                              # not a failure (and the ladder for the full films below)
        self.d().execute("insert into public.jobs (owner_id, project_id, version_id, job_type, story, story_sha256, state, created_at, sheet_job_id, preview_job_id, approved_by, approved_at) values (%s, %s, %s, 'final_render', '{}'::jsonb, repeat('a', 64), 'awaiting_approval', now() - interval '25 minutes', %s, %s, %s, now())", (core.RYAN, pid, vid, ladder, ladder, core.RYAN))
        self.d().execute("insert into public.jobs (owner_id, project_id, version_id, job_type, story, story_sha256, state, created_at, ended_at, sheet_job_id, preview_job_id, approved_by, approved_at) values (%s, %s, %s, 'final_render', '{}'::jsonb, repeat('a', 64), 'complete', now() - interval '90 minutes', now() - interval '60 minutes', %s, %s, %s, now())", (core.RYAN, pid, vid, ladder, ladder, core.RYAN))
        self.d().execute("update public.workers set last_seen_at = now() - interval '7 minutes' where name = 'ryan-pc'")
        self.d().execute("update public.workers set last_seen_at = now() - interval '1 minute', enabled = false where name = 'spare'")   # a disabled PC does not count
        self.d().execute("insert into auth.users (id, email, created_at, email_confirmed_at) values"
                         " (gen_random_uuid(), 'n1@x', now() - interval '30 minutes', null),"
                         " (gen_random_uuid(), 'n2@x', now() - interval '30 minutes', now() - interval '25 minutes'),"
                         " (gen_random_uuid(), 'n3@x', now() - interval '5 minutes', null),"
                         " (gen_random_uuid(), 'old@x', now() - interval '3 hours', null)")
        self.d().execute("insert into public.join_attempts (ip_hash, email_hash) values ('i1', repeat('1', 64)), ('i2', repeat('1', 64)), ('i3', repeat('2', 64))")
        self.d().execute("insert into public.join_attempts (ip_hash, email_hash, at) values ('i4', repeat('3', 64), now() - interval '25 hours')")
        self.d().execute("update public.ops_settings set join_daily_max = 10")
        self.d().execute("insert into public.account_deletion_requests (owner_id, email, reason, requested_at) values (%s, 'n1@x', 'credit history', now() - interval '3 hours')", (self.d().execute("select id from auth.users where email = 'n1@x'").fetchone()[0],))
        self.d().execute("insert into net._http_response (id, status_code, created) values (3, 403, now() - interval '10 minutes'), (4, null, now() - interval '20 minutes')")
        w = self.watch()
        self.assertEqual(w["jobs waiting now for the render PC"][0], "2 waiting; oldest made 45 min ago", "from creation, not the requeue; the tester's laptop job left out")
        self.assertEqual(w["jobs claimed by the render PC but not started after 10 minutes"][0], "1")
        self.assertEqual(w["render PC last checked in"][0], "7 min ago", "the enabled PC only")
        self.assertEqual(w["sign-ups in the last hour"][0], "3")
        self.assertEqual(w["sign-ups not opened 20 minutes after (made 20 to 60 min ago)"][0], "1 of 2", "the 5-minute-old one is too young to count, the 3-hour-old one too old")
        self.assertEqual(w["failed or needs-decision jobs in the last hour, by code"][0], "crash x2, no_code x1", "the 90-minute-old failure and the complete job are not counted")
        self.assertEqual(w["sign-up size used (different addresses, last 24 hours)"][0], "2 of 10", "one address twice counts once; 25 hours ago does not count")
        self.assertEqual(w[PACE][0], "2 in the last hour (the daily size is 10)", "the 25-hour-old try is outside the hour; size is Ryan's number")
        self.assertEqual(w[BUSY][0], "1 of 5", "three callers, one try each: the busiest has 1; the 25-hour-old one does not count")
        self.d().execute("insert into public.join_attempts (ip_hash, email_hash) select 'unknown', repeat('1', 64) from generate_series(1, 4)")   # four tries from callers with no address (same address, so the size row does not move)
        w2 = self.watch()
        self.assertEqual(w2[BUSY][0], "4 of 5 (this is the UNKNOWN bucket: callers with no address share it)", "the shared unknown bucket is named")
        self.assertEqual(w2[PACE][0], "2 in the last hour (the daily size is 10)", "same two addresses")
        self.d().execute("delete from public.join_attempts where ip_hash = 'unknown'")
        UNKNOWN_HASH = "8ce314fe280f230656ab074f8ee6e1fe93e34fcb1bf78877195163727c361862"   # what join.ts really stores for a caller with no address: sha256 of 'ryagram-join:unknown' (CC2 13:18)
        self.assertEqual(hashlib.sha256(b"ryagram-join:unknown").hexdigest(), UNKNOWN_HASH)
        self.d().execute("insert into public.join_attempts (ip_hash, email_hash) select %s, repeat('1', 64) from generate_series(1, 3)", (UNKNOWN_HASH,))
        self.assertEqual(self.watch()[BUSY][0], "3 of 5 (this is the UNKNOWN bucket: callers with no address share it)", "the REAL stored value for a caller with no address is named")
        self.d().execute("delete from public.join_attempts where ip_hash = %s", (UNKNOWN_HASH,))
        self.d().execute("insert into public.join_attempts (ip_hash, email_hash, at) values ('i5', repeat('4', 64), now() - interval '90 minutes')")   # a new address 90 minutes ago: inside the day, outside the hour
        self.assertEqual(self.watch()[PACE][0], "2 in the last hour (the daily size is 10)", "an address first seen 90 minutes ago is not in the hour")
        self.d().execute("delete from public.join_attempts where ip_hash = 'i5'")
        self.assertEqual(w["scheduled calls answered with an error in the last hour"][0], "2 of 3", "a 403 and a call with no answer, in the hour")
        self.assertEqual(w["full films waiting for YOUR approval (#/admin/renders)"][0], "1 waiting; oldest made 25 min ago", "the waiting full film counts; a complete one and the queued previews do not")
        self.assertEqual(w["account deletions waiting for YOU to close by hand"][0], "1 waiting; oldest asked 3 h ago", "one open request")
        # row 12: this test database has no credit ledger, so no verification gets a welcome record: plant one record to prove both sides
        self.d().execute("update auth.users set email_confirmed_at = now() - interval '10 minutes' where email in ('n1@x', 'n3@x')")
        self.d().execute("update auth.users set email_confirmed_at = now() - interval '30 hours' where email = 'old@x'")
        self.d().execute("update auth.users set raw_user_meta_data = '{\"adult_source\": \"invite\"}'::jsonb where email = 'n2@x'")
        self.d().execute("insert into ryagram_private.welcome_credit_grants (email_hash) values (encode(sha256(convert_to('ryagram-welcome:n1@x', 'UTF8')), 'hex'))")
        w = self.watch()
        self.assertTrue(self.watch65().startswith("1 ("), self.watch65())   # n3 only: n1 has its record, n2 is an invite account, old@x is past 24 h
        self.assertEqual(self.d().execute("select (select count(*) from public.jobs), (select count(*) from auth.users), (select count(*) from public.join_attempts)").fetchone(),
                         (before[0] + 12, before[1] + 4, before[2] + 4), "the watch itself wrote nothing")
        for step in (STEP58, STEP65):
            code = "\n".join(line for line in step.read_text(encoding="utf-8").lower().splitlines() if not line.lstrip().startswith("--"))
            code = re.sub(r"'(?:[^']|'')*'", "''", code)                   # the SQL itself: no comments, no quoted words (advice text says 'grant')
            for verb in ("insert ", "update ", "delete ", "alter ", "drop ", "truncate ", "grant "):
                self.assertNotIn(verb, code, step.name + " read-only: " + verb)
        self.assertNotIn("welcome_credit_grants", STEP58.read_text(encoding="utf-8"), "step 58 never names the table the welcome undo drops")
        # the welcome-credits undo drops the grants table: step 58 still answers every row, step 65 errors (the paper says skip it then)
        self.d().execute("drop table ryagram_private.welcome_credit_grants")
        w = self.watch()
        self.assertEqual(w["account deletions waiting for YOU to close by hand"][0], "1 waiting; oldest asked 3 h ago", "step 58 still runs with the grants table ABSENT")
        self.assertEqual(w["jobs waiting now for the render PC"][0], "2 waiting; oldest made 45 min ago")
        with self.assertRaises(psycopg.errors.UndefinedTable):
            self.watch65()
        self.d().execute("alter table public.ops_settings drop column join_daily_max")   # before Tuesday's migration the column is not there yet
        self.assertEqual(self.watch()["sign-up size used (different addresses, last 24 hours)"][0], "2 of 200 (no setting)", "no error before the column exists")
        self.assertEqual(self.watch()[PACE][0], "2 in the last hour (the daily size is 200)", "the hourly rows also read before the column exists")


if __name__ == "__main__":
    unittest.main()
