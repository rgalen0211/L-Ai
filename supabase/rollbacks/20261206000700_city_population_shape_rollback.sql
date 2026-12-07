-- The exact undo of migrations/20261206000700_city_population_shape.sql. NOT a migration: nothing applies it by itself.
-- It removes the one price-shape row that migration added for census_city_population, and only that row (noted_by starts with 'Q696'). credit_quote then refuses that dataset again, as before.
begin;
do $$
begin
  if to_regclass('public.credit_dataset_shapes') is not null then
    delete from public.credit_dataset_shapes where dataset = 'census_city_population' and noted_by like 'Q696%';
  end if;
end $$;
commit;
