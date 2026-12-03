"""CHECKOUT TAX AT PURCHASE (migrations/20261203000100_checkout_tax_at_purchase.sql, NOT APPLIED), on top of CONNECT's 20261123000900, on a local Postgres.
GEO, 2026-12-03 (the Ohio Department's 12-03 correction, proposals/GEO-OHIO-TAX-SWITCH-1124.md CURRENT). Same setup as test_checkout_tax.py, with this migration after 000900. Run from the repo root with TEMP on D::
    pgvenv/Scripts/python -m unittest supabase/tests/test_checkout_tax_at_purchase.py -v

What it proves, each with the opposite case beside it
  * the settings row: one row, timing can only be 'at_purchase', credits taxed, subscriptions follow credits until set on their own (and each setting does what it says);
  * the rule: business + US + Ohio + a county with an active rate that has a Stripe id = that rate, on a PACK and on a PLAN; personal, or business elsewhere = no tax; the county is the person's choice, spelled as the table spells it;
  * every refusal comes back as {ok: false, code} and writes NOTHING: a bad use, country, state, a missing or unknown Ohio county, a price not on sale, an unknown person, and tax_not_ready (a county with no rate, a rate with no Stripe id, an inactive rate, no price);
  * the record: one row per answer, the tax in cents rounded half away from zero, from the CURRENT price; no role can change or remove a row, not even the database owner; no API role can read or write the table; only the service role can call the function;
  * the pre-fill (account_tax_profile) follows the latest answer; the checkout context lost 000900's plan-only tax keys and kept every other one;
  * live step 72b PART 3 exports the record read-only and without email; the rollback says to export first, drops the record and puts 000900's context back, and the migration can be applied again.
"""
import re
import sys
import unittest
from decimal import Decimal
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_2b_credits as ledger  # noqa: E402

ROOT = core.ROOT
M900 = ROOT / "migrations" / "20261123000900_checkout_tax_profile.sql"
MIG = ROOT / "migrations" / "20261203000100_checkout_tax_at_purchase.sql"
RB = ROOT / "rollbacks" / "20261203000100_checkout_tax_at_purchase_rollback.sql"
X72B = (ROOT / "live-steps" / "72b_checkout_tax_answers_export.sql").read_text(encoding="utf-8")
RYAN, OTHER = core.RYAN, core.OTHER
NOBODY = "00000000-0000-0000-0000-0000000000ff"
_server = None
_count = 0


def parts(text):
    return {int(m.group(1)): m.group(2) for m in re.finditer(r"-- PART (\d)[^\n]*\n(.*?)(?=\n-- PART \d|\Z)", text, re.S)}


def setUpModule():
    global _server
    _server = core.start_pg("ryagram-taxatbuy-")
    with psycopg.connect(_server.get_uri(), autocommit=True) as c:
        c.execute("drop database if exists tmplta")
        c.execute("create database tmplta")
    with psycopg.connect(_server.get_uri(database="tmplta"), autocommit=True) as c:
        c.execute((ROOT / "tests" / "supabase_stub.sql").read_text(encoding="utf-8"))
        for path in [p for p in core.MIGRATIONS if p.name not in (M900.name, MIG.name)]:
            c.execute(path.read_text(encoding="utf-8"))
        c.execute(ledger.LEDGER.read_text(encoding="utf-8"))
        c.execute((ROOT / "phase-2b" / "stripe_test_mode.sql").read_text(encoding="utf-8"))
        c.execute((ROOT / "phase-2b" / "stripe_refunds_disputes.sql").read_text(encoding="utf-8"))
        c.execute("alter default privileges in schema public grant all on tables to anon, authenticated, service_role")           # Supabase's own defaults, so a missing revoke is a real hole here too
        c.execute("alter default privileges in schema public grant execute on functions to anon, authenticated, service_role")
        c.execute(M900.read_text(encoding="utf-8"))
        c.execute(MIG.read_text(encoding="utf-8"))
        c.execute("insert into auth.users (id, email) values (%s,'ryan@x'),(%s,'other@x')", (RYAN, OTHER))
        c.execute("insert into public.stripe_prices (price_code, stripe_price_id, mode) values "
                  "('pack_starter', 'price_Starter1', 'payment'), ('pack_maker', 'price_Maker1', 'payment'), "
                  "('sub_creator', 'price_Creator1', 'subscription'), ('sub_pro', 'price_Pro1', 'subscription')")
        c.execute("insert into public.stripe_prices (price_code, stripe_price_id, mode, active) values ('pack_studio', 'price_Studio1', 'payment', false)")
        # a tiny Ohio: Franklin 7.5 (txr_OhioA1), Lorain (a rate with no Stripe id), Summit (an inactive rate), Warren 7.25 (txr_OhioD1), Cuyahoga (no rate row at all)
        c.execute("insert into public.tax_rates (code, percent, stripe_tax_rate_id, active) values ('oh_a', 7.5, 'txr_OhioA1', true), ('oh_b', 8.0, null, true), "
                  "('oh_c', 7.25, 'txr_OhioC1', false), ('oh_d', 7.25, 'txr_OhioD1', true)")
        c.execute("insert into public.ohio_county_rate (county, rate_code) values ('Franklin', 'oh_a'), ('Lorain', 'oh_b'), ('Summit', 'oh_c'), ('Warren', 'oh_d')")


class TaxAtPurchase(unittest.TestCase):
    def setUp(self):
        global _count
        _count += 1
        self.name = f"ta{_count}"
        with psycopg.connect(_server.get_uri(), autocommit=True) as c:
            c.execute(f"create database {self.name} template tmplta")
        self.db = core.Db(_server.get_uri(database=self.name))

    def tearDown(self):
        self.db.c.close()

    def admin(self, sql, *args):
        return self.db.as_(None).one(sql, *args)

    def run_sql(self, sql, *args):
        return self.db.as_(None).c.execute(sql, args or None)

    def rec(self, code, use, country="US", state="OH", county="Franklin", who=RYAN):
        return self.db.as_("service").one("select public.record_checkout_tax_answer(%s, %s, %s, %s, %s, %s)", who, code, use, country, state, county)

    def rows(self):
        return self.admin("select count(*) from public.checkout_tax_answers")

    def ctx(self, code, who=RYAN):
        return self.db.as_("service").one("select public.stripe_checkout_context(%s, %s)", who, code)

    # ---- the settings row
    def test_the_settings_row_is_one_row_and_timing_can_only_be_at_purchase(self):
        self.assertEqual(self.run_sql("select timing, credits_taxable, subscriptions_taxable from public.tax_settings").fetchall(), [("at_purchase", True, None)])
        for bad in ("update public.tax_settings set timing = 'at_use'", "update public.tax_settings set timing = null", "insert into public.tax_settings (id) values (false)",
                    "insert into public.tax_settings (id) values (true)"):
            with self.assertRaises(psycopg.Error, msg=bad):
                self.run_sql(bad)

        for who in ("anon", RYAN, "service"):
            with self.assertRaises(psycopg.Error, msg=who):
                self.db.as_(who).one("select count(*) from public.tax_settings")

    # ---- the rule
    def test_business_in_ohio_is_taxed_at_purchase_on_a_pack_and_on_a_plan(self):
        for code, cents in (("pack_starter", 1200), ("sub_creator", 2400)):
            r = self.rec(code, "business")
            self.assertEqual({k: r[k] for k in ("ok", "tax_rate_id", "county", "tax_cents")}, {"ok": True, "tax_rate_id": "txr_OhioA1", "county": "Franklin", "tax_cents": round(cents * 0.075)}, code)
            self.assertEqual(Decimal(str(r["percent"])), Decimal("7.5"))
            row = self.admin("select owner_id::text, use, country, state, county, price_code, mode, rate_code, percent, price_cents, tax_cents from public.checkout_tax_answers where id = %s", r["answer_id"])
            self.assertEqual(row, (RYAN, "business", "US", "OH", "Franklin", code, "payment" if code.startswith("pack") else "subscription", "oh_a", Decimal("7.5000"), cents, round(cents * 0.075)))
        self.assertEqual(self.rows(), 2, "one row per answer")

    def test_personal_use_or_business_elsewhere_is_recorded_and_never_taxed(self):
        for args in (("personal", "US", "OH", "Franklin"), ("personal", "US", "OH", None), ("business", "US", "TX", "Franklin"), ("business", "CA", "ON", "Franklin"), ("personal", "gb", None, None)):
            for code in ("pack_starter", "sub_pro"):
                r = self.rec(code, *args)
                self.assertEqual((r["ok"], r["tax_rate_id"], r["county"], r["tax_cents"], r["percent"]), (True, None, None, 0, None), (code, args))
                row = self.admin("select country, state, county, rate_code, tax_cents from public.checkout_tax_answers where id = %s", r["answer_id"])
                self.assertEqual(row[2:], (None, None, 0), "no county or rate is kept when none was used")
                if args[1].upper() != "US":
                    self.assertEqual(row[:2], (args[1].upper(), None), "outside the US no state is kept")
        self.assertEqual(self.rows(), 10)

    def test_the_county_is_the_person_s_choice_spelled_as_the_table_spells_it(self):
        r = self.rec("pack_starter", "business", state=" oh ", county="  wArReN ")
        self.assertEqual((r["county"], r["tax_rate_id"]), ("Warren", "txr_OhioD1"))
        self.assertEqual(self.admin("select state, county from public.checkout_tax_answers where id = %s", r["answer_id"]), ("OH", "Warren"))

    def test_every_refusal_has_its_code_and_writes_nothing(self):
        cases = [("use_invalid", ("pack_starter", "neither")), ("use_invalid", ("pack_starter", None)),
                 ("country_invalid", ("pack_starter", "business", "usa")), ("country_invalid", ("pack_starter", "business", None)),
                 ("state_required", ("pack_starter", "business", "US", "")), ("state_required", ("pack_starter", "business", "US", "Ohio")),
                 ("county_required", ("pack_starter", "business", "US", "OH", None)), ("county_required", ("sub_creator", "business", "US", "OH", "   ")),
                 ("county_unknown", ("pack_starter", "business", "US", "OH", "Atlantis")), ("county_unknown", ("pack_starter", "business", "US", "OH", "Cuyahoga")),
                 ("price_unknown", ("pack_nothing", "personal")), ("price_unknown", ("pack_studio", "personal")),
                 ("tax_not_ready", ("pack_starter", "business", "US", "OH", "Lorain")), ("tax_not_ready", ("sub_creator", "business", "US", "OH", "Summit"))]
        for code, args in cases:
            r = self.rec(*args)
            self.assertEqual((r["ok"], r["code"]), (False, code), args)
            self.assertTrue(r["error"], args)
            self.assertNotIn("answer_id", r)
        r = self.rec("pack_starter", "personal", who=NOBODY)
        self.assertEqual((r["ok"], r["code"]), (False, "owner_unknown"))
        self.assertEqual(self.rows(), 0, "a refusal never leaves a row")
        self.assertIsNone(self.admin("select owner_id from public.account_tax_profile limit 1"), "nor a pre-fill")

    def test_a_rate_removed_after_the_fact_or_a_missing_price_is_tax_not_ready_never_untaxed(self):
        self.assertTrue(self.rec("pack_starter", "business")["ok"])
        self.run_sql("delete from public.ohio_county_rate where county = 'Franklin'")
        self.assertEqual(self.rec("pack_starter", "business")["code"], "county_unknown", "the county is no longer one the table knows")
        self.run_sql("insert into public.ohio_county_rate (county, rate_code) values ('Franklin', 'oh_a')")
        self.run_sql("update public.tax_rates set stripe_tax_rate_id = null where code = 'oh_a'")
        self.assertEqual(self.rec("sub_creator", "business")["code"], "tax_not_ready")
        self.run_sql("update public.tax_rates set stripe_tax_rate_id = 'txr_OhioA1' where code = 'oh_a'")
        self.run_sql("delete from public.credit_prices where code = 'pack_maker'")
        self.assertEqual(self.rec("pack_maker", "business")["code"], "tax_not_ready", "no price to tax: refused, not sold untaxed")
        self.assertEqual(self.rec("pack_maker", "personal")["tax_cents"], 0, "an untaxed sale does not need the price")
        self.assertEqual(self.rows(), 2)

    def test_the_tax_is_rounded_half_away_from_zero_on_the_current_price(self):
        self.run_sql("insert into public.credit_prices (price_version, code, credits, price_cents, monthly, effective_from) values "
                     "('2026-11', 'pack_starter', 10, 1000, false, now() - interval '1 day'), ('2099-01', 'pack_starter', 10, 99999, false, '2099-01-01')")
        r = self.rec("pack_starter", "business", county="Warren")             # 1000 x 7.25% = 72.5 -> 73
        self.assertEqual((r["tax_cents"], self.admin("select price_cents from public.checkout_tax_answers where id = %s", r["answer_id"])), (73, 1000),
                         "the price in force today, never a future one; .5 of a cent goes up")

    def test_subscriptions_are_their_own_setting_and_follow_credits_until_set(self):
        self.run_sql("update public.tax_settings set subscriptions_taxable = false")
        self.assertIsNone(self.rec("sub_creator", "business")["tax_rate_id"], "plans off: a business plan in Ohio is not taxed")
        self.assertEqual(self.rec("pack_starter", "business")["tax_rate_id"], "txr_OhioA1", "packs still are")
        self.run_sql("update public.tax_settings set subscriptions_taxable = null, credits_taxable = false")
        self.assertIsNone(self.rec("sub_creator", "business")["tax_rate_id"], "NULL follows credits: both off")
        self.assertIsNone(self.rec("pack_starter", "business")["tax_rate_id"])
        self.run_sql("update public.tax_settings set subscriptions_taxable = true")
        self.assertEqual(self.rec("sub_creator", "business")["tax_rate_id"], "txr_OhioA1", "plans on by themselves")
        self.assertIsNone(self.rec("pack_starter", "business")["tax_rate_id"])
        self.run_sql("update public.tax_settings set subscriptions_taxable = false, credits_taxable = false")
        self.assertEqual(self.rec("sub_creator", "business", county="Lorain")["tax_cents"], 0, "nothing taxable: a county with no rate does not matter")

    # ---- the record
    def test_no_one_can_change_or_remove_a_row_not_even_the_owner(self):
        r = self.rec("pack_starter", "business")
        for sql in ("update public.checkout_tax_answers set tax_cents = 0", "update public.checkout_tax_answers set use = 'personal' where id = %s" % r["answer_id"],
                    "delete from public.checkout_tax_answers", "truncate public.checkout_tax_answers"):
            with self.assertRaises(psycopg.Error, msg=sql) as cm:
                self.run_sql(sql)
            self.assertIn("never changed or removed", str(cm.exception), sql)
        self.assertEqual(self.admin("select tax_cents from public.checkout_tax_answers where id = %s", r["answer_id"]), 90)
        for who in ("anon", RYAN, "service"):
            for sql in ("select count(*) from public.checkout_tax_answers",
                        "insert into public.checkout_tax_answers (owner_id, use, country, price_code, mode, tax_cents) values ('%s', 'personal', 'GB', 'pack_starter', 'payment', 0) returning 1" % RYAN):
                with self.assertRaises(psycopg.Error, msg=f"{who}: {sql[:40]}"):
                    self.db.as_(who).one(sql)
        for who in ("anon", RYAN, OTHER):
            with self.assertRaises(psycopg.Error, msg=who):
                self.db.as_(who).one("select public.record_checkout_tax_answer(%s, 'pack_starter', 'personal', 'GB', null, null)", RYAN)
        self.assertEqual(self.rows(), 1)

    def test_the_pre_fill_follows_the_latest_answer(self):
        self.rec("pack_starter", "business")
        self.assertEqual(self.admin("select use, state, county from public.account_tax_profile where owner_id = %s", RYAN), ("business", "OH", "Franklin"))
        self.rec("sub_pro", "personal", state="TX", county="Franklin")
        self.assertEqual(self.admin("select use, state, county, zip from public.account_tax_profile where owner_id = %s", RYAN), ("personal", "TX", None, None))
        self.assertEqual(self.rows(), 2, "the record keeps both answers; the pre-fill keeps the latest")
        self.assertEqual(self.db.as_(RYAN).one("select public.my_tax_profile()")["state"], "TX")

    def test_the_context_lost_the_plan_only_tax_keys_and_kept_every_other_one(self):
        self.rec("sub_creator", "business")
        c = self.ctx("sub_creator")
        self.assertEqual(set(c), {"stripe_price_id", "mode", "customer_id", "email", "has_plan", "live_ok", "buying_open", "is_admin"})
        self.assertEqual((c["stripe_price_id"], c["mode"]), ("price_Creator1", "subscription"))

    # ---- the export and the undo
    def test_step_72b_part_3_exports_the_record_read_only_and_without_any_email(self):
        p = parts(X72B)
        self.assertIn(3, p, "72b has a PART 3 for the record")
        self.assertFalse(re.search(r"\b(insert|update|delete|drop|alter|create|truncate|grant)\b", re.sub(r"--[^\n]*", "", X72B), re.I), "read-only")
        self.assertEqual(self.run_sql(p[3]).fetchall(), [])
        self.rec("pack_starter", "business")
        self.rec("sub_pro", "personal", state="TX", who=OTHER)
        rows = self.run_sql(p[3]).fetchall()
        self.assertEqual(len(rows), 2)
        self.assertEqual({str(r[1]) for r in rows}, {RYAN, OTHER})
        self.assertNotIn("email", re.sub(r"--[^\n]*", "", X72B).lower(), "no email column")
        self.assertTrue(any(isinstance(v, str) and v == "Franklin" for r in rows for v in r))
        cur = self.run_sql(p[3])
        cols = [d.name for d in cur.description]
        self.assertEqual(cols, ["answer_id", "owner_id", "use", "country", "state", "county", "price_code", "mode", "rate_code", "percent", "price_cents", "tax_cents", "answered_at"],
                         "every field of the record is exported, the tax amount and the order link included")
        got = {str(r[1]): r for r in cur.fetchall()}
        self.assertEqual((got[RYAN][cols.index("tax_cents")], got[OTHER][cols.index("tax_cents")]), (90, 0))

    def test_the_rollback_says_export_first_puts_000900_back_and_the_migration_runs_again(self):
        self.rec("pack_starter", "business")
        rb = RB.read_text(encoding="utf-8")
        self.assertIn("72b", rb.splitlines()[0], "the rollback's first line says to export first")
        self.run_sql(rb)
        for name in ("public.checkout_tax_answers", "public.tax_settings"):
            self.assertIsNone(self.admin("select to_regclass(%s)", name), name)
        self.assertIsNone(self.admin("select to_regprocedure('public.record_checkout_tax_answer(uuid,text,text,text,text,text)')"))
        self.assertIsNone(self.admin("select to_regprocedure('ryagram_private.checkout_tax_answers_frozen()')"))
        self.assertIsNotNone(self.admin("select to_regclass('public.account_tax_profile')"), "000900's own tables stay")
        keys = set(self.ctx("sub_creator"))
        self.assertTrue({"tax_profile", "tax_rate_id", "tax_county", "tax_unknown"} <= keys, "000900's context is back")
        self.assertEqual(self.ctx("sub_creator")["tax_rate_id"], "txr_OhioA1", "and its plan-only rule with it")
        self.run_sql(MIG.read_text(encoding="utf-8"))                                  # an undo followed by the migration again must work
        self.assertEqual(set(self.ctx("sub_creator")), {"stripe_price_id", "mode", "customer_id", "email", "has_plan", "live_ok", "buying_open", "is_admin"})
        self.assertEqual(self.rows(), 0)
        self.assertTrue(self.rec("pack_starter", "business")["ok"])

    def test_the_rollback_copies_000900_s_context_byte_for_byte(self):
        block = lambda s: re.search(r"\ndo \$g\$ begin\n.*?\nend \$g\$;\n", s.replace("\r\n", "\n"), re.S).group(0)
        self.assertEqual(block(RB.read_text(encoding="utf-8")), block(M900.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
