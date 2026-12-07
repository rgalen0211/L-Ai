-- AFTER 20261206000700_city_population_shape.sql (the price shape of the cities population series, Q696): one SELECT, read-only. Every ok must be true.
-- (It reads public.credit_dataset_shapes, which phase 2b created long ago; if the SQL Editor says that relation does not exist, tell Claude: that is a finding.)
select 'census_city_population has exactly one row, shape standard' as check_name,
       (select count(*) from public.credit_dataset_shapes where dataset = 'census_city_population' and shape = 'standard') = 1 as ok
union all select 'the row is the one this step wrote (its note says Q696) and no other row says Q696',
       (select count(*) from public.credit_dataset_shapes where noted_by like 'Q696%') = 1
union all select 'the state income index is still priced (nothing existing was changed)',
       (select count(*) from public.credit_dataset_shapes where dataset = 'bea_sainc1_state_income_index' and shape = 'standard') = 1
union all select 'the earlier datasets are still priced',
       (select count(*) from public.credit_dataset_shapes where dataset <> 'census_city_population') >= 6;
