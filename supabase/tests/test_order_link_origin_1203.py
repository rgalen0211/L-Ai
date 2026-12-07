"""THE DELIVERY LINK'S ORIGIN FROM A SETTINGS ROW (migrations/20261203000200_order_link_origin.sql) on a local Postgres, with every migration in place.

Run from the repo root with TEMP/TMP on D: (the storage rule):
    pgvenv/Scripts/python -m unittest supabase/tests/test_order_link_origin_1203.py -v

What this proves (Ryan's 09:3x order of 12-03, domain-move STEP 0, proposals/DOMAIN-MOVE-PLAN-1127.md section 2C; 12-06 under Ryan's 21:24 uselai.com shutdown: the default
is https://ryagram.com, so applying the migration alone moves the link): with the default the delivery link is https://ryagram.com/app/#/delivery/<id> and no text names uselai.com;
one update of the settings row moves it to another origin and back; the column refuses anything that is not a bare https origin (https://uselai.com still passes until the lapse); the new
order_status is the old one with ONE expression changed and nothing else (security definer, stable, empty search path, grants, owner); the rollback refuses while the origin is
not the default, then puts the old text back exactly and drops the column; the live check is all true after, false (never an error) before, and notices each wrong part.
"""
import re
import sys
import unittest
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_2b_credits as credits  # noqa: E402
import test_pipe1_orders as orders  # noqa: E402

MIG = core.ROOT / "migrations" / "20261203000200_order_link_origin.sql"
RB = core.ROOT / "rollbacks" / "20261203000200_order_link_origin_rollback.sql"
CHECK = core.ROOT / "live-steps" / "96_order_link_origin_check.sql"
OLD_FILE = core.ROOT / "migrations" / "20261017000600_pipe1_orders.sql"
OLD_EXPR = "'link', 'https://uselai.com/app/#/delivery/' || d.id) end);"
NEW_EXPR = "'link', coalesce((select st.site_origin from public.ops_settings st where st.id), 'https://ryagram.com') || '/app/#/delivery/' || d.id) end);"
DEFAULT = "https://ryagram.com"
OTHER = orders.OTHER
FN = "ryagram_private.order_status(uuid, uuid)"
COL = "ops_settings has the column site_origin, text, not null, default https://ryagram.com"
ROW = "the settings row says https://ryagram.com (delivery links go there; uselai.com is being shut down)"
FNROW = "order_status builds the link from site_origin, falls back to https://ryagram.com, and no longer names uselai.com"


def setUpModule():
    orders.setUpModule()


class OrderLinkOrigin(unittest.TestCase):
    setUp = orders.Orders.setUp
    tearDown = orders.Orders.tearDown
    admin, grant = orders.Orders.admin, orders.Orders.grant
    make_ryan_admin, order, order_row, stage_job = orders.Orders.make_ryan_admin, orders.Orders.order, orders.Orders.order_row, orders.Orders.stage_job
    claim, work, work_through_preview, stages = orders.Orders.claim, orders.Orders.work, orders.Orders.work_through_preview, orders.Orders.stages

    # ---------------------------------------------------------------- helpers
    def sql(self, text, *args):
        return self.db.as_(None).c.execute(text, args or None)

    def delivered(self, key="origin-run-0001"):
        """One order the real way: held while waiting, Ryan approves, the worker delivers."""
        self.make_ryan_admin()
        self.grant(orders.GRANT, who=OTHER)
        oid = self.order(key)
        self.work_through_preview(oid)
        final = self.stage_job(oid, "final_render")
        queue = self.db.as_(orders.RYAN).all("select stage_id from admin_render_queue()")
        self.db.as_(orders.RYAN).one("select state from admin_render_decide(%s, true, 'ok')", queue[0][0])
        self.assertEqual(self.claim(), final)
        self.work(final, ["final_video", "thumbnail", "receipt"])
        self.assertEqual(self.order_row(oid), ("delivered", None))
        return oid

    def status(self, oid, who=OTHER):
        return self.db.as_(who).one("select render_order_status(%s)", oid)

    def fdef(self):
        return self.sql(f"select pg_get_functiondef('{FN}'::regprocedure)").fetchone()[0].replace("\r\n", "\n")   # the files are checked out with CRLF on this PC: compare texts, not line endings

    def fmeta(self):
        return self.sql(f"select p.prosecdef, p.provolatile, p.proconfig, p.proacl::text, pg_get_userbyid(p.proowner) from pg_proc p where p.oid = '{FN}'::regprocedure").fetchone()

    def has_column(self):
        return self.sql("select count(*) from information_schema.columns where table_schema = 'public' and table_name = 'ops_settings' and column_name = 'site_origin'").fetchone()[0] == 1

    def other_settings(self):
        return self.sql("select to_jsonb(s) - 'site_origin' from public.ops_settings s where s.id").fetchone()[0]

    def check(self):
        return self.sql(CHECK.read_text(encoding="utf-8")).fetchall()

    def old_body(self):
        """order_status's body as 20261017000600 wrote it (the text between its $$ marks)."""
        text = OLD_FILE.read_text(encoding="utf-8").replace("\r\n", "\n")
        m = re.search(r"create function ryagram_private\.order_status\(p_owner uuid, p_order uuid\) returns jsonb\n.*? as \$\$\n(.*?)\$\$;", text, re.S)
        self.assertIsNotNone(m)
        return m.group(1)

    # ---------------------------------------------------------------- the link
    def test_with_the_default_the_link_goes_to_ryagram_com(self):
        oid = self.delivered()
        st = self.status(oid)
        did = self.admin("select id from render_deliveries where order_id = %s", oid)
        self.assertEqual(st["delivery"]["link"], f"https://ryagram.com/app/#/delivery/{did}", "applying the migration alone moves the link (uselai.com is shut down)")
        self.assertEqual(self.sql("select site_origin from public.ops_settings where id").fetchone()[0], DEFAULT)
        self.assertEqual(self.sql("select column_default from information_schema.columns where table_schema = 'public' and table_name = 'ops_settings' and column_name = 'site_origin'").fetchone()[0],
                         "'https://ryagram.com'::text")
        self.assertNotIn("uselai", self.fdef(), "the function names uselai.com nowhere, not even as the fallback")
        self.assertNotIn("uselai", "\n".join(ln.split("--")[0] for ln in MIG.read_text(encoding="utf-8").splitlines()), "the migration's code names uselai.com nowhere")
        self.assertEqual(set(st), {"id", "state", "want", "source", "error_code", "created_at", "ended_at", "project_id", "version_id", "stages", "delivery"}, "the same keys as before")
        self.assertEqual(set(st["delivery"]), {"id", "label", "expires_at", "deleted", "link"})

    def test_one_update_moves_the_link_and_one_update_moves_it_back(self):
        oid = self.delivered()
        did = self.admin("select id from render_deliveries where order_id = %s", oid)
        self.sql("update public.ops_settings set site_origin = 'https://ryagram.example' where id")
        self.assertEqual(self.status(oid)["delivery"]["link"], f"https://ryagram.example/app/#/delivery/{did}")
        self.sql("update public.ops_settings set site_origin = 'https://www.ryagram.example' where id")
        self.assertEqual(self.status(oid)["delivery"]["link"], f"https://www.ryagram.example/app/#/delivery/{did}")
        self.sql("update public.ops_settings set site_origin = 'https://ryagram.com' where id")
        self.assertEqual(self.status(oid)["delivery"]["link"], f"https://ryagram.com/app/#/delivery/{did}")

    def test_an_order_with_no_delivery_still_says_null_and_someone_elses_order_is_still_not_found(self):
        self.grant(orders.GRANT, who=OTHER)
        oid = self.order("origin-run-0002")
        self.assertIsNone(self.status(oid)["delivery"])
        with self.assertRaises(psycopg.Error) as e:
            self.status(oid, who=orders.RYAN)
        self.assertIn("Order not found", str(e.exception))

    def test_the_column_refuses_anything_but_a_bare_https_origin(self):
        for bad in ("http://ryagram.example", "https://ryagram.example/", "https://ryagram.example/app", "https://Ryagram.example", "https://ryagram.example:443",
                    "https://ryagram", "", "https://", "javascript:alert(1)", "https://ryagram.example?x=1", "https://ryagram.example#x", "https://-ryagram.example",
                    "https://ryagram..example", " https://ryagram.example", "https://user@ryagram.example"):
            with self.subTest(value=bad), self.assertRaises(psycopg.errors.CheckViolation):
                self.sql("update public.ops_settings set site_origin = %s where id", bad)
        with self.assertRaises(psycopg.errors.NotNullViolation):
            self.sql("update public.ops_settings set site_origin = null where id")
        for good in ("https://uselai.com", "https://www.ryagram.co", "https://ryagram-app.example.org", "https://ryagram.com"):   # uselai.com: still a valid shape until the lapse (no step writes it)
            self.sql("update public.ops_settings set site_origin = %s where id", good)
            self.assertEqual(self.sql("select site_origin from public.ops_settings where id").fetchone()[0], good)

    # ---------------------------------------------------------------- the function is the old one with one expression changed
    def test_the_new_function_is_the_old_text_with_one_expression_changed(self):
        new_def = self.fdef()
        body = self.old_body()
        self.assertEqual(body.count(OLD_EXPR), 1)
        self.assertIn(body.replace(OLD_EXPR, NEW_EXPR), new_def.replace("\r\n", "\n"), "the whole old body, with only the link's expression changed")
        self.assertNotIn("'https://uselai.com/app/#/delivery/'", new_def)
        meta = self.fmeta()
        self.assertEqual(meta[:3], (True, "s", ['search_path=""']))

    def test_the_rollback_puts_the_old_text_back_exactly_and_drops_the_column(self):
        oid = self.delivered()
        did = self.admin("select id from render_deliveries where order_id = %s", oid)
        new_def, meta, others = self.fdef(), self.fmeta(), self.other_settings()
        self.sql(RB.read_text(encoding="utf-8"))
        old_def = self.fdef()
        self.assertIn(self.old_body(), old_def.replace("\r\n", "\n"), "the old body word for word")
        self.assertEqual(old_def.replace(OLD_EXPR, NEW_EXPR), new_def, "the two texts differ in that one expression only")
        self.assertEqual(self.fmeta(), meta, "the same security, volatility, search path, grants and owner")
        self.assertFalse(self.has_column())
        self.assertEqual(self.sql("select to_jsonb(s) from public.ops_settings s where s.id").fetchone()[0], others, "every other setting is untouched")
        self.assertEqual(self.status(oid)["delivery"]["link"], f"https://uselai.com/app/#/delivery/{did}", "after the undo the link is the old text's (uselai.com: only until the lapse)")
        self.sql(RB.read_text(encoding="utf-8"))                                                # a second undo: harmless
        self.sql(MIG.read_text(encoding="utf-8"))                                               # and forward again
        self.assertEqual(self.fdef(), new_def)
        self.assertEqual(self.fmeta(), meta)
        self.assertTrue(all(ok for _, ok in self.check()))

    def test_the_rollback_refuses_while_the_origin_is_not_the_default(self):
        for moved in ("https://ryagram.example", "https://uselai.com"):
            with self.subTest(moved):
                self.sql("update public.ops_settings set site_origin = %s where id", moved)
                with self.assertRaises(psycopg.Error) as e:
                    self.sql(RB.read_text(encoding="utf-8"))
                self.assertIn("site_origin is not https://ryagram.com: set it back first", str(e.exception))
                self.db.c.execute("rollback")                                                   # the undo's own begin left the session in a failed block: end it (as_ would first say reset role, which a failed block refuses)
                self.assertTrue(self.has_column(), "nothing was undone")
                self.assertIn("st.site_origin", self.fdef())
                self.assertEqual(self.sql("select site_origin from public.ops_settings where id").fetchone()[0], moved)
        self.sql("update public.ops_settings set site_origin = 'https://ryagram.com' where id")
        self.sql(RB.read_text(encoding="utf-8"))
        self.assertFalse(self.has_column())

    # ---------------------------------------------------------------- the migration file
    def test_the_migration_is_one_column_one_function_and_the_gate_line(self):
        sql = MIG.read_text(encoding="utf-8")
        code = "\n".join(ln.split("--")[0] for ln in sql.splitlines()).lower()
        self.assertEqual(code.count("alter table "), 1)
        self.assertEqual(code.count("add column "), 1)
        self.assertEqual(code.count("create or replace function "), 1)
        self.assertIn("create or replace function ryagram_private.order_status(p_owner uuid, p_order uuid) returns jsonb", code)
        for bad in ("grant ", "revoke ", "drop ", "update ", "delete ", "insert ", "trigger", "pg_net", "cron", "create table", "security invoker"):
            self.assertNotIn(bad, code, bad)
        lines = [ln.split("--")[0].strip() for ln in sql.splitlines() if ln.strip() and not ln.strip().startswith("--")]
        self.assertEqual(lines[-2:], ["select ryagram_private.gate_apply();", "commit;"])

    # ---------------------------------------------------------------- the live check
    def test_the_live_check_is_all_true_after_and_false_not_an_error_before(self):
        rows = self.check()
        self.assertEqual(len(rows), 7)
        self.assertTrue(all(ok for _, ok in rows), rows)
        self.sql(RB.read_text(encoding="utf-8"))
        rows = dict(self.check())
        self.assertFalse(rows[COL])
        self.assertFalse(rows[ROW])
        self.assertFalse(rows[FNROW])
        self.assertFalse(rows["the settings refuse a value that is not a bare https origin (the check constraint is there)"])
        self.assertTrue(rows["no API role can call order_status directly (only through render_order_status)"])
        self.assertTrue(rows["the ops_settings table is still closed to every API role"])

    def test_the_live_check_notices_a_row_or_default_on_uselai_and_a_grant(self):
        for wrong in ("https://uselai.com", "https://ryagram.example"):
            self.sql("update public.ops_settings set site_origin = %s where id", wrong)
            self.assertFalse(dict(self.check())[ROW], wrong)
        self.sql("update public.ops_settings set site_origin = 'https://ryagram.com' where id")
        for wrong in ("https://uselai.com", "https://ryagram.example"):
            self.sql(f"alter table public.ops_settings alter column site_origin set default '{wrong}'")
            self.assertFalse(dict(self.check())[COL], wrong)
        self.sql("alter table public.ops_settings alter column site_origin set default 'https://ryagram.com'")
        self.assertTrue(all(ok for _, ok in self.check()))
        self.sql(f"grant execute on function {FN} to authenticated")
        self.assertFalse(dict(self.check())["no API role can call order_status directly (only through render_order_status)"])
        self.sql(f"revoke execute on function {FN} from authenticated")
        self.sql("grant select on public.ops_settings to anon")
        self.assertFalse(dict(self.check())["the ops_settings table is still closed to every API role"])
        self.sql("revoke select on public.ops_settings from anon")
        self.assertTrue(all(ok for _, ok in self.check()))

    def test_the_live_check_notices_the_old_origin_still_written_in_beside_the_setting(self):
        rb = RB.read_text(encoding="utf-8")
        start = rb.index("create or replace function")
        fn = rb[start:rb.index("end $$;", start) + len("end $$;")]
        self.assertIn(OLD_EXPR, fn)
        self.sql(fn.replace("begin\n", "begin\n  -- st.site_origin (named, but the link below still writes the old origin in)\n", 1).replace("begin\r\n", "begin\r\n  -- st.site_origin (named, but the link below still writes the old origin in)\r\n", 1))
        self.assertIn("st.site_origin", self.fdef())
        self.assertFalse(dict(self.check())[FNROW])

    def test_the_live_check_notices_the_fallback_still_on_uselai(self):
        mig = MIG.read_text(encoding="utf-8")
        start = mig.index("create or replace function")
        fn = mig[start:mig.index("end $$;", start) + len("end $$;")]
        self.assertEqual(fn.count("where st.id), 'https://ryagram.com')"), 1)
        self.sql(fn.replace("where st.id), 'https://ryagram.com')", "where st.id), 'https://uselai.com')"))
        self.assertIn("'https://uselai.com')", self.fdef())
        self.assertFalse(dict(self.check())[FNROW])

    def test_the_settings_and_the_function_stay_closed_to_every_api_role(self):
        for role in ("anon", "authenticated", "service_role", "connect_runner"):
            self.assertFalse(self.sql("select has_table_privilege(%s, 'public.ops_settings', 'select, insert, update, delete')", role).fetchone()[0], role)
            self.assertFalse(self.sql(f"select has_function_privilege(%s, '{FN}'::regprocedure, 'execute')", role).fetchone()[0], role)


if __name__ == "__main__":
    unittest.main()
