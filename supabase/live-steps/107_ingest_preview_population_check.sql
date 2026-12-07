-- UPLOADS: A PREVIEW OF THE FIRST ROWS, AND PER-PERSON RATES (BUILDER branch builder-ingest-rate-1206; WORKER 12-06 13:34). Ryan's yes.
-- ONE read-only SELECT (this file): it only asks the two upload checks about made-up examples written below; it reads no table and changes
-- nothing. Its FIRST row says PASS or STOP.
-- ORDER: (1) THIS file: before the change it says STOP, as expected. (2) ONCE: paste ALL of
--   supabase/migrations/20261206000400_ingest_preview_population.sql and Run. (3) THIS file again: the FIRST row must say PASS.
--   (4) Only then turn on the worker's report_preview switch, then the page (WORKER's order).
-- UNDO (only if CC1 asks): supabase/rollbacks/20261206000400_ingest_preview_population_rollback.sql (read its header first).
with ex as (
  select '{"format": "csv", "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "rows": 3,
           "columns": [{"index": 0, "header": "State", "kind": "place", "sample": ["Ohio"]},
                       {"index": 1, "header": "Year", "kind": "period", "sample": ["2020"]},
                       {"index": 2, "header": "Cases", "kind": "number", "sample": ["5"]},
                       {"index": 3, "header": "People", "kind": "number", "sample": ["100"]}],
           "guess": {"place_index": 0, "period_index": 1, "value_indexes": [2], "geography": "us_states", "cadence": "annual", "wide": false}}'::jsonb as r,
         '{"place_index": 0, "period_index": 1, "value_indexes": [2], "geography": "us_states", "cadence": "annual"}'::jsonb as m
), c as (
select 2 as n, 'a report with a preview of the first rows (each row as wide as the columns) is accepted' as check_name,
       coalesce((select ryagram_private.ingest_report_ok(r || '{"preview": [["Ohio", "2020", "5", "100"], ["Iowa", "2020", "3", "90"]]}'::jsonb) from ex), false) as ok
union all select 3, 'a preview row of the wrong width, or more than 5 rows, is still refused',
       coalesce((select not ryagram_private.ingest_report_ok(r || '{"preview": [["Ohio", "2020", "5"]]}'::jsonb)
                    and not ryagram_private.ingest_report_ok(r || jsonb_build_object('preview', (select jsonb_agg('["a","b","c","d"]'::jsonb) from generate_series(1, 6))))
                  from ex), false)
union all select 4, 'a mapping with a population column and per 1,000 people is accepted',
       coalesce((select ryagram_private.mapping_ok(m || '{"population_index": 3, "per": 1000}'::jsonb, r) is null from ex), false)
union all select 5, 'a population column that is also a value column is refused in the old one-use words',
       coalesce((select ryagram_private.mapping_ok(m || '{"population_index": 2}'::jsonb, r) = 'Each column can only be used for one thing.' from ex), false)
union all select 6, 'a report and a mapping without the new keys get exactly the old answers',
       coalesce((select ryagram_private.ingest_report_ok(r) and ryagram_private.mapping_ok(m, r) is null
                    and ryagram_private.mapping_ok(m || '{"surprise": 1}'::jsonb, r) = 'The mapping has something unexpected in it.' from ex), false)
)
select 1 as n, case when (select bool_and(ok) from c) then 'PASS: uploads can carry a preview and a population column' else 'STOP: a row below is false (before the change this is expected)' end as check_name,
       (select bool_and(ok) from c) as ok
union all select n, check_name, ok from c
order by n;
