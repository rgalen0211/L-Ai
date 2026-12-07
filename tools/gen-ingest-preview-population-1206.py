"""Generate 20261206000400_ingest_preview_population.sql and its rollback from 20261018000300_byod_wide_years.sql (BUILDER 2026-12-06).
Each replacement must hit exactly once, so the rest of both functions stays byte for byte the same."""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
old = (ROOT / "supabase/migrations/20261018000300_byod_wide_years.sql").read_text(encoding="utf-8").replace("\r\n", "\n")
start = old.index("create or replace function ryagram_private.ingest_report_ok")
end = old.index("  from public, anon, authenticated;", start) + len("  from public, anon, authenticated;")
body = old[start:end] + "\n"

REPL = [
    # ingest_report_ok: one more allowed key
    ("        'wide_groups', 'wide_chosen')) then\n    return false;",
     "        'wide_groups', 'wide_chosen', 'preview')) then\n    return false;"),
    # ingest_report_ok: the preview's own shape, before the final return
    ("    if not exists (select 1 from jsonb_array_elements(r->'wide_groups') wg where wg->>'prefix' = r->>'wide_chosen') then return false; end if;\n  end if;\n  return true;",
     "    if not exists (select 1 from jsonb_array_elements(r->'wide_groups') wg where wg->>'prefix' = r->>'wide_chosen') then return false; end if;\n  end if;\n"
     "  -- THE FIRST ROWS AS THE PERSON WILL CONFIRM THEM (WORKER 12-06 13:34, GAMES' page): at most 5 rows, each exactly as wide as columns\n"
     "  -- (the LONG columns for a wide file), each cell a string of at most 40 characters, like the samples. Nothing else.\n"
     "  if r ? 'preview' then\n"
     "    if coalesce(jsonb_typeof(r->'preview'), '') <> 'array' then return false; end if;\n"
     "    if jsonb_array_length(r->'preview') > 5 then return false; end if;\n"
     "    for p in select * from jsonb_array_elements(r->'preview') loop\n"
     "      if jsonb_typeof(p) <> 'array' then return false; end if;\n"
     "      if jsonb_array_length(p) <> jsonb_array_length(r->'columns') then return false; end if;\n"
     "      for s in select * from jsonb_array_elements(p) loop\n"
     "        if jsonb_typeof(s) <> 'string' or char_length(s #>> '{}') > 40 then return false; end if;\n"
     "      end loop;\n"
     "    end loop;\n"
     "  end if;\n"
     "  return true;"),
    ("  s jsonb;\n  g jsonb;\nbegin", "  s jsonb;\n  g jsonb;\n  p jsonb;\nbegin"),
    # mapping_ok: two more allowed keys
    ("        'melt_wide', 'wide_prefix')) then\n    return 'The mapping has something unexpected in it.';",
     "        'melt_wide', 'wide_prefix', 'population_index', 'per')) then\n    return 'The mapping has something unexpected in it.';"),
    # mapping_ok: the population column joins the used columns (so range and one-use reuse the old sentences); per only with it
    ("    used := used || (m->>'state_index')::int;\n  end if;\n",
     "    used := used || (m->>'state_index')::int;\n  end if;\n"
     "  -- PER-PERSON RATES (WORKER 12-06 13:34): an optional population column, used for nothing else, and per 100,000, 1,000 or 1 person\n"
     "  -- (absent = 100,000). Without population_index the mapping is checked exactly as before.\n"
     "  if m ? 'population_index' then\n"
     "    if coalesce(jsonb_typeof(m->'population_index'), '') <> 'number' or (m->>'population_index') !~ '^[0-9]{1,2}$' then\n"
     "      return 'The population column isn''t a column.';\n"
     "    end if;\n"
     "    used := used || (m->>'population_index')::int;\n"
     "  end if;\n"
     "  if m ? 'per' then\n"
     "    if not (m ? 'population_index') then return 'Choose the population column first.'; end if;\n"
     "    if coalesce(jsonb_typeof(m->'per'), '') <> 'number' or (m->>'per') not in ('100000', '1000', '1') then\n"
     "      return 'Choose per 100,000 people, per 1,000 people or per person.';\n"
     "    end if;\n"
     "  end if;\n"),
]
new = body
for a, b in REPL:
    n = new.count(a)
    if n != 1:
        sys.exit(f"replacement hit {n} times: {a[:70]!r}")
    new = new.replace(a, b)

HEAD = """-- UPLOADS: A PREVIEW OF THE FIRST ROWS, AND PER-PERSON RATES (BUILDER 2026-12-06, NOT APPLIED; WORKER's 12-06 13:34 and 13:35 ask, GAMES' page).
-- WHAT CHANGES, and only this (the two functions are copied from 20261018000300_byod_wide_years.sql, the latest, with three additions;
-- and the report column's size limit goes from 32,768 to 65,536 bytes so the largest report with a preview fits: see the end of the file):
--   ingest_report_ok  also accepts 'preview': at most 5 rows, each a list exactly as long as 'columns', each cell a string of at most
--                     40 characters (like the samples);
--   mapping_ok        also accepts 'population_index' (a column of the file used for nothing else: not the place, the period, the state or
--                     a value) and 'per' (100000, 1000 or 1; only with population_index; absent = 100000).
-- Every report and mapping without the new keys gets EXACTLY the same answer as today (supabase/tests/test_ingest_rate_1206.py compares
-- the old and the new functions on every fixture and on generated variations). confirm_dataset_mapping and everything else are unchanged.
-- LIVE ORDER (WORKER): THIS migration first, then the worker's report_preview switch, then the page. Before it, a report with a preview is
-- refused by ingest_report_ok (uploads would fail), which is why the worker's switch is OFF by default.
-- AFTER-CHECK: supabase/live-steps/107_ingest_preview_population_check.sql. UNDO: supabase/rollbacks/20261206000400_ingest_preview_population_rollback.sql
-- (puts back 20261018000300's two functions byte for byte; a report or mapping already saved with the new keys would then fail its check:
-- read the undo's header first). CHECKS: supabase/tests/test_ingest_rate_1206.py (a local Postgres with every migration).
begin;

"""
SIZE = """
-- ROOM FOR THE PREVIEW (BUILDER's measure, 12-06): the reader's largest report today (60 columns, 5 samples of 40 characters) is 24,128
-- bytes; with a 5-row preview of 40-character cells it is 37,388, over this column's 32,768 limit, so the worker's save would fail. The
-- limit becomes 65,536 (the same check, one number changed). Existing rows all pass it.
alter table public.datasets drop constraint datasets_ingest_report_check;
alter table public.datasets add constraint datasets_ingest_report_check
  check (ingest_report is null or (jsonb_typeof(ingest_report) = 'object' and pg_column_size(ingest_report) <= 65536));
"""
RB_SIZE = """
alter table public.datasets drop constraint datasets_ingest_report_check;
alter table public.datasets add constraint datasets_ingest_report_check
  check (ingest_report is null or (jsonb_typeof(ingest_report) = 'object' and pg_column_size(ingest_report) <= 32768));
"""
TAIL = "\nselect ryagram_private.gate_apply();                       -- every migration after the gate ends with this line (a test fails otherwise)\n\ncommit;\n"
RB_HEAD = """-- UNDO of 20261206000400_ingest_preview_population.sql (BUILDER 2026-12-06): puts back ingest_report_ok and mapping_ok exactly as
-- 20261018000300_byod_wide_years.sql made them (copied byte for byte by the generator; a test compares), and the report column's size
-- limit back to 32,768 (it refuses while a saved report is bigger). Nothing else.
-- BEFORE running it: turn the worker's report_preview switch OFF and take the population choice off the page, or new uploads with a preview
-- fail again. It REFUSES while any saved dataset report holds 'preview' or any saved mapping holds 'population_index' or 'per'.
begin;

do $do$
declare n int;
begin
  select count(*) into n from public.datasets d where d.ingest_report ? 'preview' or d.mapping ? 'population_index' or d.mapping ? 'per';
  if n > 0 then
    raise exception 'There are % datasets saved with a preview or a population column: the old checks would refuse them. Nothing was changed.', n;
  end if;
  select count(*) into n from public.datasets d where pg_column_size(d.ingest_report) > 32768;
  if n > 0 then
    raise exception 'There are % datasets whose report is over the old 32,768-byte limit. Nothing was changed.', n;
  end if;
end $do$;

"""
(ROOT / "supabase/migrations/20261206000400_ingest_preview_population.sql").write_text(HEAD + new + SIZE + TAIL, encoding="utf-8", newline="\n")
(ROOT / "supabase/rollbacks/20261206000400_ingest_preview_population_rollback.sql").write_text(RB_HEAD + body + RB_SIZE + TAIL, encoding="utf-8", newline="\n")
print("ok", len(body), len(new))
