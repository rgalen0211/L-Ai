"""UPLOADS: A PREVIEW OF THE FIRST ROWS, AND PER-PERSON RATES (migrations/20261206000400_ingest_preview_population.sql, NOT APPLIED) on a
local Postgres with every migration. BUILDER 2026-12-06, WORKER's 12-06 13:34 and 13:35 ask.
    <pgvenv>/Scripts/python -m unittest supabase/tests/test_ingest_rate_1206.py -v

What it proves, each with the opposite case beside it
  * NOTHING OLD MOVES: the old functions (20261018000300, installed beside the new ones under other names) and the new ones give the same
    answer, or the same error, on every fixture of the upload tests and on 600 generated variations without the new keys
  * the worker may save a report with a preview (report_ingest), and the person may confirm a mapping with a population column and per;
    a preview that is not an array, has more than 5 rows, a row of the wrong width, a cell that is not a string or is over 40 characters,
    is refused; a population column that is not a whole number, is outside the file, or is also the place, period, state or a value is
    refused in words; per must be 100000, 1000 or 1 and needs population_index
  * a wide file: the preview and the population column are checked against the LONG columns
  * the largest report the reader can send (60 columns, 5 samples, 5 preview rows, every cell 40 characters) still fits the column's limit
  * live step 107 says STOP before and PASS after; the undo refuses while a saved dataset holds the new keys, then puts the old functions
    back byte for byte; apply, undo, apply works; the file ends with gate_apply
"""
import json
import random
import re
import sys
import unittest
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_uploads as T  # noqa: E402
import test_byod_wide_sql as W  # noqa: E402

RYAN = core.RYAN
MIG = core.ROOT / "migrations" / "20261206000400_ingest_preview_population.sql"
RB = core.ROOT / "rollbacks" / "20261206000400_ingest_preview_population_rollback.sql"
OLD = core.ROOT / "migrations" / "20261018000300_byod_wide_years.sql"
STEP = core.ROOT / "live-steps" / "107_ingest_preview_population_check.sql"
setUpModule = T.setUpModule
COLS4 = [("State", "place", ["Ohio"]), ("Year", "period", ["2020"]), ("Cases", "number", ["5"]), ("People", "number", ["100"])]
PREVIEW = [["Ohio", "2020", "5", "100"], ["Iowa", "2020", "3", "90"]]


def old_functions_sql():
    """20261018000300's two functions under the names ingest_report_ok_old and mapping_ok_old (the bodies untouched)."""
    t = OLD.read_text(encoding="utf-8").replace("\r\n", "\n")
    a = t.index("create or replace function ryagram_private.ingest_report_ok")
    b = t.index("revoke execute on function ryagram_private.ingest_report_ok", a)
    body = t[a:b]
    for name in ("ingest_report_ok", "mapping_ok"):
        body = body.replace(f"function ryagram_private.{name}(", f"function ryagram_private.{name}_old(", 1)
    return body


def variations(seed=1206, n=300):
    """Reports and mappings WITHOUT the new keys: the upload tests' fixtures, then random single and double changes to them."""
    reports = [T.report(), T.report(ext="xlsx", sheet="Sheet1", sheets=["Sheet1"]), W.wide_report(), W.wide_report(wide_groups=None),
               T.report(columns=COLS4), T.report(columns=COLS4, guess={"wide": True})]
    reports = [{k: v for k, v in r.items() if v is not None} for r in reports]
    maps = [T.MAPPING, W.MAPPING, dict(W.MAPPING, melt_wide=True), dict(W.MAPPING, melt_wide=True, wide_prefix="income"),
            dict(W.MAPPING, melt_wide=True, wide_prefix=""), dict(T.MAPPING, geography="us_counties", state="OH"),
            dict(T.MAPPING, geography="us_counties", state_index=3), dict(T.MAPPING, value_indexes=[2, 3])]
    odd = [None, True, False, 0, 1, 2, 3, 60, -1, 2.5, "2", "", "x" * 41, [], [0], [2, 3], {}, {"a": 1}, "us_states", "annual"]
    rkeys = ["format", "sha256", "rows", "columns", "guess", "periods", "unmatched", "sheet", "sheets", "wide_groups", "wide_chosen", "state_column_index", "other"]
    mkeys = ["place_index", "period_index", "value_indexes", "geography", "cadence", "state_index", "state", "measure_names",
             "banded_index", "melt_wide", "wide_prefix", "other"]
    rnd = random.Random(seed)
    rs, ms = list(reports), list(maps)
    for _ in range(n):
        r = json.loads(json.dumps(rnd.choice(reports)))
        for _ in range(rnd.choice((1, 2))):
            k = rnd.choice(rkeys)
            if rnd.random() < 0.25:
                r.pop(k, None)
            else:
                r[k] = rnd.choice(odd)
        rs.append(r)
        m = json.loads(json.dumps(rnd.choice(maps)))
        for _ in range(rnd.choice((1, 2))):
            k = rnd.choice(mkeys)
            if rnd.random() < 0.25:
                m.pop(k, None)
            else:
                m[k] = rnd.choice(odd)
        ms.append(m)
    return rs, ms


class IngestRate(T.Uploads):
    confirm = W.WideSql.confirm
    with_report = W.WideSql.with_report

    def call(self, sql, *args):
        """(True, answer) or (False, the error's class), never leaving the connection in a failed state."""
        try:
            return True, self.db.as_(None).one(sql, *args)
        except psycopg.Error as e:                                                 # autocommit: nothing is left open
            return False, type(e).__name__

    def rep_ok(self, r):
        return self.db.as_(None).one("select ryagram_private.ingest_report_ok(%s::jsonb)", json.dumps(r))

    def map_says(self, m, r):
        return self.db.as_(None).one("select ryagram_private.mapping_ok(%s::jsonb, %s::jsonb)", json.dumps(m), json.dumps(r))

    def step(self):
        return self.db.as_(None).c.execute(STEP.read_text(encoding="utf-8")).fetchall()

    # ------------------------------------------------------------------ nothing old moves
    def test_old_and_new_give_the_same_answer_on_everything_without_the_new_keys(self):
        self.db.as_(None).c.execute(old_functions_sql())
        rs, ms = variations()
        self.assertGreater(len(rs), 300)
        for i, r in enumerate(rs):
            a = self.call("select ryagram_private.ingest_report_ok(%s::jsonb)", json.dumps(r))
            b = self.call("select ryagram_private.ingest_report_ok_old(%s::jsonb)", json.dumps(r))
            self.assertEqual(a, b, ("report", i, r))
        seen = set()
        for i, m in enumerate(ms):
            for r in rs[:6]:
                a = self.call("select ryagram_private.mapping_ok(%s::jsonb, %s::jsonb)", json.dumps(m), json.dumps(r))
                b = self.call("select ryagram_private.mapping_ok_old(%s::jsonb, %s::jsonb)", json.dumps(m), json.dumps(r))
                self.assertEqual(a, b, ("mapping", i, m, r))
                seen.add(a)
        self.assertGreater(len(seen), 8, "the variations reach many different answers, not one refusal over and over")

    # ------------------------------------------------------------------ the preview
    def test_the_worker_saves_a_report_with_a_preview_and_the_shape_is_closed(self):
        good = T.report(columns=COLS4, preview=PREVIEW)
        self.assertTrue(self.rep_ok(good))
        self.assertTrue(self.rep_ok(T.report(columns=COLS4, preview=[])), "an empty preview (no rows read) is allowed")
        ds = self.with_report(good)
        self.assertEqual(self.admin("select ingest_report->'preview' from datasets where id = %s", ds), PREVIEW)
        bad = {
            "not an array": "Ohio",
            "six rows": [PREVIEW[0]] * 6,
            "a row too short": [PREVIEW[0][:3]],
            "a row too long": [PREVIEW[0] + ["x"]],
            "a row that is an object": [{"a": "b"}],
            "a number cell": [["Ohio", "2020", 5, "100"]],
            "a null cell": [["Ohio", "2020", None, "100"]],
            "a 41-character cell": [["Ohio", "2020", "5", "x" * 41]],
        }
        for name, p in bad.items():
            with self.subTest(name):
                self.assertFalse(self.rep_ok(T.report(columns=COLS4, preview=p)), name)
        self.assertTrue(self.rep_ok(T.report(columns=COLS4, preview=[["Ohio", "2020", "5", "x" * 40]])), "40 is allowed")
        self.uploaded()
        w = self.db.as_(core.WORKER)                                                     # as_() switches the one connection: the person's upload first
        claimed = w.one("select * from claim_next_ingest()")
        with self.assertRaises(psycopg.Error):
            w.one("select report_ingest(%s, %s::jsonb) is null", claimed[0], json.dumps(T.report(columns=COLS4, preview=bad["six rows"])))

    def test_a_wide_files_preview_is_as_wide_as_its_long_columns(self):
        self.assertTrue(self.rep_ok(W.wide_report(preview=[["Alabama", "2019", "100"]])))
        self.assertFalse(self.rep_ok(W.wide_report(preview=[["Alabama", "100", "110", "120"]])), "the file's own wide row is not the long form")

    def test_the_largest_report_the_reader_can_send_still_fits(self):
        cols = [(f"Column number {i:02d} " + "h" * 60, "number", ["9" * 40] * 5) for i in range(60)]
        big = T.report(columns=[(h[:80], k, s) for h, k, s in cols], preview=[["7" * 40] * 60 for _ in range(5)],
                       unmatched={"count": 20, "names": ["n" * 40] * 20})
        big["guess"] = {"place_index": 0, "period_index": 1, "value_indexes": [2], "geography": "us_states", "cadence": "annual", "wide": False}
        self.assertTrue(self.rep_ok(big))
        size = self.admin("select pg_column_size(%s::jsonb)", json.dumps(big))                # the check on a new row measures the value as sent
        self.assertGreater(size, 32768, "this report needs the new limit (the old one would refuse the worker's save)")
        self.assertLessEqual(size, 65536, size)
        ds = self.with_report(big)                                                          # the worker's save goes through
        self.assertEqual(self.admin("select jsonb_array_length(ingest_report->'preview') from datasets where id = %s", ds), 5)

    # ------------------------------------------------------------------ per-person rates
    def test_a_person_confirms_a_population_column_and_per(self):
        r = T.report(columns=COLS4)
        for per in (100000, 1000, 1):
            self.assertIsNone(self.map_says(dict(T.MAPPING, population_index=3, per=per), r), per)
        self.assertIsNone(self.map_says(dict(T.MAPPING, population_index=3), r), "per may be left out (100,000)")
        ds = self.with_report(r)
        self.assertTrue(self.confirm(ds, dict(T.MAPPING, population_index=3, per=1000)))
        self.assertEqual(self.admin("select mapping->>'population_index' || '/' || (mapping->>'per') from datasets where id = %s", ds), "3/1000")

    def test_a_bad_population_column_or_per_is_refused_in_words(self):
        r = T.report(columns=COLS4)
        cases = {
            "The population column isn't a column.": [dict(T.MAPPING, population_index=v) for v in ("3", 3.5, -1, None, [3], True, 100)],
            "One of the chosen columns isn't in the file.": [dict(T.MAPPING, population_index=4), dict(T.MAPPING, population_index=59)],
            "Each column can only be used for one thing.": [dict(T.MAPPING, population_index=i) for i in (0, 1, 2)]
                                                           + [dict(T.MAPPING, geography="us_counties", state_index=3, population_index=3)],
            "Choose the population column first.": [dict(T.MAPPING, per=1000)],
            "Choose per 100,000 people, per 1,000 people or per person.": [dict(T.MAPPING, population_index=3, per=v) for v in (10, 0, "1000", 1000.5, None, -1000)],
        }
        for words, maps in cases.items():
            for m in maps:
                with self.subTest(m=m):
                    self.assertEqual(self.map_says(m, r), words)
        ds = self.with_report(r)
        with self.assertRaisesRegex(psycopg.Error, "Choose per 100,000 people"):
            self.confirm(ds, dict(T.MAPPING, population_index=3, per=10))
        self.assertIsNone(self.admin("select mapping from datasets where id = %s", ds), "nothing was saved")

    def test_a_wide_files_population_column_is_a_long_column(self):
        cols = W.LONG_COLS + [("People", "number", ["9", "8"])]
        r = W.wide_report(columns=[{"index": i, "header": h, "kind": k, "sample": s} for i, (h, k, s) in enumerate(cols)])
        self.assertIsNone(self.map_says(dict(W.MAPPING, melt_wide=True, population_index=3), r))
        self.assertEqual(self.map_says(dict(W.MAPPING, melt_wide=True, population_index=4), r), "One of the chosen columns isn't in the file.")

    # ------------------------------------------------------------------ step 107, the undo, the file
    def test_step_107_and_the_undo(self):
        rows = self.step()
        self.assertTrue(rows[0][1].startswith("PASS") and all(r[2] for r in rows), rows)
        ds = self.with_report(T.report(columns=COLS4, preview=PREVIEW))
        with self.assertRaises(psycopg.Error) as cm:
            self.db.as_(None).c.execute(RB.read_text(encoding="utf-8"))
        self.assertEqual(cm.exception.diag.message_primary,
                         "There are 1 datasets saved with a preview or a population column: the old checks would refuse them. Nothing was changed.")
        self.db.c.execute("rollback")
        self.assertTrue(self.rep_ok(T.report(columns=COLS4, preview=PREVIEW)), "nothing was changed")
        self.admin("update datasets set ingest_report = ingest_report - 'preview' where id = %s returning 1", ds)
        self.db.as_(None).c.execute(RB.read_text(encoding="utf-8"))
        rows = self.step()
        self.assertTrue(rows[0][1].startswith("STOP"), rows)
        self.assertEqual({r[0]: r[2] for r in rows[1:]}, {2: False, 3: True, 4: False, 5: False, 6: True}, rows)
        self.assertIn("32768", self.admin("select pg_get_constraintdef(oid) from pg_constraint where conname = 'datasets_ingest_report_check'"))
        self.db.as_(None).c.execute(old_functions_sql())
        for name in ("ingest_report_ok", "mapping_ok"):
            self.assertEqual(self.admin("select (select prosrc from pg_proc where proname = %s) = (select prosrc from pg_proc where proname = %s)", name, name + "_old"),
                             True, f"the undo put {name} back byte for byte")
        self.db.as_(None).c.execute(MIG.read_text(encoding="utf-8"))
        self.assertTrue(self.step()[0][1].startswith("PASS"), "forward again")

    def test_step_107_sees_a_wrong_preview_width_rule(self):
        """MUST-FAIL for the after-check: a new function that lets a preview row of any width through makes row 3 false."""
        t = MIG.read_text(encoding="utf-8")
        loose = t.replace("      if jsonb_array_length(p) <> jsonb_array_length(r->'columns') then return false; end if;\n", "")
        self.assertNotEqual(loose, t)
        self.db.as_(None).c.execute(loose)
        rows = self.step()
        self.assertEqual((rows[0][1][:4], {r[0]: r[2] for r in rows[1:]}), ("STOP", {2: True, 3: False, 4: True, 5: True, 6: True}))

    def test_the_file_ends_with_gate_apply_and_changes_only_the_two_functions(self):
        t = MIG.read_text(encoding="utf-8")
        self.assertTrue(re.search(r"select ryagram_private\.gate_apply\(\);[^\n]*\n\ncommit;\n$", t))
        code = re.sub(r"(?m)--.*$", "", t)
        self.assertEqual(sorted(re.findall(r"create or replace function (\S+)\(", code)), ["ryagram_private.ingest_report_ok", "ryagram_private.mapping_ok"])
        self.assertEqual(re.findall(r"(?i)\balter table[^;]*;", code), [
            "alter table public.datasets drop constraint datasets_ingest_report_check;",
            "alter table public.datasets add constraint datasets_ingest_report_check\n  check (ingest_report is null or (jsonb_typeof(ingest_report) = 'object' "
            "and pg_column_size(ingest_report) <= 65536));"], "only the size limit moves")
        code = re.sub(r"(?is)alter table public\.datasets.*?;", "", code)
        self.assertNotRegex(code, r"(?i)\bgrant\b|\bcreate\s+table\b|\balter\b|\bdrop\b|\binsert\b|\bupdate\b|\bdelete\b")
        old = OLD.read_text(encoding="utf-8")
        self.assertIn("pg_column_size(ingest_report) <= 32768", (core.ROOT / "migrations" / "20261004000200_uploads_schema.sql").read_text(encoding="utf-8"),
                      "the undo's 32,768 is the original")
        self.assertIn("pg_column_size(ingest_report) <= 32768));", RB.read_text(encoding="utf-8"))
        self.assertTrue(old)

    def test_the_undo_refuses_while_a_saved_report_is_over_the_old_limit(self):
        cols = [((f"Column {i:02d} " + "h" * 80)[:80], "number", ["9" * 40] * 5) for i in range(60)]
        ds = self.with_report(T.report(columns=cols, unmatched={"count": 20, "names": ["n" * 40] * 20},
                                       preview=[["7" * 40] * 60 for _ in range(5)]))
        self.admin("update datasets set ingest_report = jsonb_set(ingest_report - 'preview', '{columns,0,header}', "
                   "to_jsonb((select string_agg(md5(g::text), '') from generate_series(1, 1200) g))) where id = %s returning 1", ds)
        # big even when stored compressed (hex that does not repeat), and without the new keys: only the size rule can refuse
        self.assertGreater(self.admin("select pg_column_size(ingest_report) from datasets where id = %s", ds), 32768)
        with self.assertRaises(psycopg.Error) as cm:
            self.db.as_(None).c.execute(RB.read_text(encoding="utf-8"))
        self.assertEqual(cm.exception.diag.message_primary, "There are 1 datasets whose report is over the old 32,768-byte limit. Nothing was changed.")
        self.db.c.execute("rollback")
        self.assertIn("65536", self.admin("select pg_get_constraintdef(oid) from pg_constraint where conname = 'datasets_ingest_report_check'"))


if __name__ == "__main__":
    unittest.main()
