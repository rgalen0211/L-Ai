-- Credit shape for the cities population series (BUILDER, 2026-12-07; GAMES 12-07 07:50 gap, Q696 'Then vs now' cities start).
--
-- credit_quote refuses a final film from a dataset with no public.credit_dataset_shapes row ("its shape isn't recorded yet").
-- census_city_population had none. The engine's DatasetSpec sets no shape for it, so it takes the default 'areas'
-- (Ryagram main ryagram/maprace/datasets/__init__.py line 211; ENGINE confirmed 12-07 07:53), which is 'standard' by the
-- 2026-09-28 rule, the same as the state income index (20261027000700) and the five in 20261017000800.
-- phase-2b/credits_ledger.sql now seeds it too; this file is for a database where that file was applied before (live).
-- It does nothing if the table does not exist yet. Safe to run more than once. Checked by
-- supabase/tests/test_dataset_shapes.py. Applying it live is Ryan's step, with Q696.

do $$
begin
  if to_regclass('public.credit_dataset_shapes') is not null then
    insert into public.credit_dataset_shapes (dataset, shape, noted_by) values
      ('census_city_population', 'standard', 'Q696 2026-12-07: DatasetSpec.shape areas')
    on conflict (dataset) do nothing;
  end if;
end $$;
