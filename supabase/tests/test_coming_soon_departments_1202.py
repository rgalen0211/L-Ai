"""THE FIVE COMING SOON DEPARTMENT ROWS (migrations/20261202000100_coming_soon_departments.sql) on a local Postgres, with every migration in place.

Run from the repo root with TEMP/TMP on D: (the storage rule):
    pgvenv/Scripts/python -m unittest supabase/tests/test_coming_soon_departments_1202.py -v

What this proves (Ryan's yes, 2026-12-02 17:5x; the database rows are a LIVE step he takes): the migration adds exactly FIVE rows, moments, geo_zoom, visual_director, community and voice_match, each with
its label, status soon, no local-compute need, after Studio in the site's order; the six departments that were there are untouched; the site's my_departments() and the connector's twin list them last as
'soon' for an invited account and nobody else; 'Tell me when it's ready' works for each and nothing is sent; running the migration twice changes nothing; the live check is all true (and answers false,
never an error, before the rows) and notices each wrong field of each row; the rollback removes exactly those five rows (and the interest rows that cascade with them) and nothing else.
"""
import sys
import unittest
import uuid
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_film_card_requests as fc  # noqa: E402

setUpModule = core.setUpModule
ALICE, BOB = (str(uuid.UUID(int=i)) for i in (611, 612))
MIG = core.ROOT / "migrations" / "20261202000100_coming_soon_departments.sql"
RB = core.ROOT / "rollbacks" / "20261202000100_coming_soon_departments_rollback.sql"
CHECK = core.ROOT / "live-steps" / "95_coming_soon_departments_check.sql"
SIX = ["data_films", "compilations", "geo_intelligence", "games", "animation_studio", "studio"]
ROWS = [("moments", "Moments", "soon", False, 80), ("geo_zoom", "Geo Zoom", "soon", False, 90), ("visual_director", "Visual Director", "soon", False, 100),
        ("community", "Community", "soon", False, 110), ("voice_match", "Voice Match", "soon", False, 120)]
FIVE = [r[0] for r in ROWS]
# The site's own order (assets/app-departments.js ORDER on WEB's Coming soon stack, web-soon-fixup-1202 aa43d954), Forecasts left out: Ryan named five ids, and Forecasts stays page-only.
SITE_ORDER = ["data_films", "compilations", "geo_intelligence", "games", "animation_studio", "studio", "forecasts", "moments", "geo_zoom", "visual_director", "community", "voice_match"]


class ComingSoonDepartments(core.Base):
    runner = fc.FilmCards.runner
    app = fc.FilmCards.app
    connect = fc.FilmCards.connect
    owner = fc.FilmCards.owner

    def setUp(self):
        super().setUp()
        rb_b = core.ROOT / "rollbacks" / "20261129000400_departments_for_everyone_rollback.sql"   # on the (b) train: pins the top bar BEFORE 20261129000400 (Q690 option (b)), as the Studio suite does; absent on main
        if rb_b.exists() and "connect_person_ok" not in self.db.as_(None).one("select pg_get_functiondef('ryagram_private.department_person_ok(uuid)'::regprocedure)"):
            self.db.as_(None).c.execute(rb_b.read_text(encoding="utf-8"))
        self.counter = 0
        d = self.db.as_(None).c
        d.execute("insert into auth.users (id, email) values (%s,'alice@x'),(%s,'bob@x')", (ALICE, BOB))
        d.execute("insert into public.connect_access (user_id) values (%s)", (ALICE,))          # Bob is NOT invited
        d.execute("insert into public.connect_redirect_allowlist (redirect_uri, kind, label) values (%s, 'exact', 'claude')", (fc.URI,))
        self.a = self.connect(ALICE)

    def rows(self):
        return self.owner("select id, label, status, needs_local_compute, sort from public.departments order by sort, id").fetchall()

    def check(self):
        return self.owner(CHECK.read_text(encoding="utf-8")).fetchall()

    def test_the_five_rows_are_soon_no_local_compute_and_last_in_the_sites_order(self):
        rows = self.rows()
        self.assertEqual([r[0] for r in rows], SIX + FIVE)
        self.assertEqual(rows[-5:], ROWS)
        self.assertEqual([i for i in SITE_ORDER if i in FIVE], FIVE, "the sort numbers follow the site's own order")
        self.assertEqual([r[0] for r in rows if r[2] == "working"], ["data_films"], "nothing was promoted")
        self.assertNotIn("geo_intelligence", FIVE)

    def test_the_six_that_were_there_are_untouched(self):
        self.assertEqual(self.rows()[:6], [("data_films", "Data films", "working", False, 10), ("compilations", "Compilations", "soon", True, 20),
                                           ("geo_intelligence", "Geographic Intelligence", "soon", False, 30), ("games", "Games", "soon", False, 40),
                                           ("animation_studio", "Animation Studio", "soon", False, 50), ("studio", "Studio", "soon", False, 60)])

    def test_the_site_and_the_connector_list_them_last_as_soon_for_an_invited_account_and_nobody_else(self):
        site = self.app(ALICE).one("select public.my_departments()")
        self.assertEqual(site[-5:], [{"id": i, "label": l, "status": "soon"} for i, l, *_ in ROWS])
        self.assertEqual(self.runner().one("select public.connect_my_departments(%s)", self.a), site, "the twin answers exactly what the site answers")
        self.assertEqual(self.app(BOB).one("select public.my_departments()"), [], "an account that is not invited sees nothing, these five included")
        self.assertEqual(self.app(None).one("select public.my_departments()"), [])

    def test_tell_me_when_its_ready_works_for_each_and_sends_nothing(self):
        for i in FIVE:
            self.app(ALICE).one("select public.register_department_interest(%s)", i)
            self.app(ALICE).one("select public.register_department_interest(%s)", i)              # idempotent
        self.assertEqual(sorted(d["department"] for d in self.app(ALICE).one("select public.my_department_interests()")), sorted(FIVE))
        self.assertEqual(self.owner("select count(*) from public.department_interest where department = any(%s)", FIVE).fetchone()[0], 5)
        self.assertEqual(self.owner("select count(*) from pg_trigger t join pg_class c on c.oid = t.tgrelid where c.relname in ('departments', 'department_interest') and not t.tgisinternal").fetchone()[0], 0,
                         "no trigger: nothing is sent")
        with self.assertRaises(psycopg.Error):
            self.app(BOB).one("select public.register_department_interest('moments')")           # not invited

    def test_the_migration_is_one_idempotent_insert_and_nothing_else(self):
        sql = MIG.read_text(encoding="utf-8")
        code = "\n".join(ln.split("--")[0] for ln in sql.splitlines()).lower()
        self.assertEqual(code.count("insert into public.departments"), 1)
        self.assertEqual(code.count("('"), 5, "five rows and no more")
        self.assertIn("on conflict (id) do nothing", code)
        lines = [ln.split("--")[0].strip() for ln in sql.splitlines() if ln.strip() and not ln.strip().startswith("--")]
        self.assertEqual(lines[-2:], ["select ryagram_private.gate_apply();", "commit;"], "like every migration after the waiting list")
        for bad in ("create ", "alter ", "drop ", "update ", "delete ", "grant ", "revoke ", "pg_net", "cron", "trigger", "'working'", "forecasts", "geo_intelligence"):
            self.assertNotIn(bad, code, bad)
        before = self.rows()
        self.owner(sql)
        self.owner(sql)
        self.assertEqual(self.rows(), before)

    def test_the_live_check_is_all_true_and_false_not_an_error_before_the_rows(self):
        rows = self.check()
        self.assertEqual(len(rows), 10)
        self.assertTrue(all(ok for _, ok in rows), rows)
        self.owner(RB.read_text(encoding="utf-8"))                                               # before the migration: answers false, never an error
        rows = self.check()
        self.assertEqual([ok for _, ok in rows[:6]], [False] * 6, "each row check, and the order check, is false when the rows are not there")
        self.assertTrue(all(ok for _, ok in rows[6:]), "the checks of what was already there stay true")

    def test_the_live_check_notices_each_wrong_field_of_each_row(self):
        for n, (i, *_rest) in enumerate(ROWS):
            for field, value in (("label", "'Wrong'"), ("status", "'working'"), ("needs_local_compute", "true"), ("sort", "5")):
                self.owner("update public.departments set %s = %s where id = '%s'" % (field, value, i))
                rows = self.check()
                self.assertFalse(rows[n][1], "the %s check misses a wrong %s" % (i, field))
                self.owner("delete from public.departments where id = '%s'" % i)
                self.owner(MIG.read_text(encoding="utf-8"))                                   # back to the right row for the next field
        self.assertTrue(all(ok for _, ok in self.check()))

    def test_the_live_check_notices_a_forecasts_row_a_missing_old_row_and_a_row_after_the_five(self):
        self.owner("insert into public.departments (id, label, status, needs_local_compute, sort) values ('forecasts', 'Forecasts', 'soon', false, 70)")
        rows = dict(self.check())
        self.assertFalse(rows["Perfect City keeps its own row: geo_intelligence is still there, and no row is named forecasts"])
        self.assertFalse(rows["the five come last in the order, in the site's order, and nothing else sorts at 70 or above"])
        self.owner("delete from public.departments where id = 'forecasts'")
        self.owner("insert into public.departments (id, label, status, needs_local_compute, sort) values ('later_one', 'Later', 'soon', false, 130)")
        self.assertFalse(dict(self.check())["the five come last in the order, in the site's order, and nothing else sorts at 70 or above"])
        self.owner("delete from public.departments where id = 'later_one'")
        self.owner("delete from public.departments where id = 'games'")
        self.assertFalse(dict(self.check())["the five departments from the first departments migration are all still there"])

    def test_the_rollback_removes_exactly_those_rows_and_their_interest_rows(self):
        self.app(ALICE).one("select public.register_department_interest('moments')")
        self.app(ALICE).one("select public.register_department_interest('voice_match')")
        self.app(ALICE).one("select public.register_department_interest('studio')")
        self.app(ALICE).one("select public.register_department_interest('games')")
        self.owner(RB.read_text(encoding="utf-8"))
        self.assertEqual([r[0] for r in self.rows()], SIX)
        self.assertEqual(sorted(d["department"] for d in self.app(ALICE).one("select public.my_department_interests()")), ["games", "studio"], "other departments' interest is kept")
        self.owner(RB.read_text(encoding="utf-8"))                                               # a second undo: nothing to do, no error
        self.owner(MIG.read_text(encoding="utf-8"))                                              # and the migration puts them back
        self.assertEqual([r[0] for r in self.rows()], SIX + FIVE)
        self.assertTrue(all(ok for _, ok in self.check()))

    def test_the_table_stays_closed_to_every_api_role(self):
        for role in ("anon", "authenticated", "service_role", "connect_runner"):
            self.assertFalse(self.owner("select has_table_privilege(%s, 'public.departments', 'select, insert, update, delete')", role).fetchone()[0], role)


if __name__ == "__main__":
    unittest.main()
