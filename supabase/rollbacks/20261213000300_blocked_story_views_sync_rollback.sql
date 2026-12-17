-- NOT APPLIED, and NOT a migration. The exact undo of migrations/20261213000300_blocked_story_views_sync.sql (GENERATED history: the sync brought the table to ENGINE's current list and taught
-- ryagram_private.blocked_view_in the token map_state). This puts the table back to what 20261123000300 seeded (ENGINE's v2 list) and the function back to its 20261123000300 form (a clip's own view is the pair;
-- a map_state row then blocks nothing). Run it BEFORE 20261123000300_blocked_story_views_rollback.sql if both are undone. CONNECT 12-15.
begin;

delete from ryagram_private.blocked_story_views;
insert into ryagram_private.blocked_story_views (dataset, view) values
  ('bps_county_permits', 'map'),
  ('bps_county_permits', 'bars'),
  ('bps_county_permits', 'paired'),
  ('bps_county_permits', 'panel'),
  ('bps_county_permits', 'shares'),
  ('bea_sainc1_state_income_index', 'bars'),
  ('bea_sainc1_state_income_index', 'paired'),
  ('bea_sainc1_state_income_index', 'panel'),
  ('bls_state_unemployment', 'bars'),
  ('bls_state_unemployment', 'paired'),
  ('bls_state_unemployment', 'panel'),
  ('bls_state_unemployment', 'shares'),
  ('cbp_county_grocery', 'map'),
  ('cbp_county_grocery', 'bars'),
  ('cbp_county_grocery', 'paired'),
  ('cbp_county_grocery', 'panel'),
  ('cbp_county_grocery', 'shares'),
  ('cbp_accommodation_food_share_state', 'bars'),
  ('cbp_accommodation_food_share_state', 'paired'),
  ('cbp_accommodation_food_share_state', 'panel'),
  ('cbp_admin_support_share_state', 'bars'),
  ('cbp_admin_support_share_state', 'paired'),
  ('cbp_admin_support_share_state', 'panel'),
  ('cbp_arts_share_state', 'map'),
  ('cbp_arts_share_state', 'bars'),
  ('cbp_arts_share_state', 'paired'),
  ('cbp_arts_share_state', 'panel'),
  ('cbp_arts_share_state', 'shares'),
  ('cbp_construction_share_state', 'bars'),
  ('cbp_construction_share_state', 'paired'),
  ('cbp_construction_share_state', 'panel'),
  ('cbp_finance_share_state', 'map'),
  ('cbp_finance_share_state', 'bars'),
  ('cbp_finance_share_state', 'paired'),
  ('cbp_finance_share_state', 'panel'),
  ('cbp_finance_share_state', 'shares'),
  ('cbp_management_share_state', 'bars'),
  ('cbp_management_share_state', 'paired'),
  ('cbp_management_share_state', 'panel'),
  ('cbp_mining_share_state', 'map'),
  ('cbp_mining_share_state', 'paired'),
  ('cbp_mining_share_state', 'panel'),
  ('cbp_mining_share_state', 'shares'),
  ('cbp_other_services_share_state', 'bars'),
  ('cbp_other_services_share_state', 'paired'),
  ('cbp_other_services_share_state', 'panel'),
  ('cbp_professional_share_state', 'bars'),
  ('cbp_professional_share_state', 'paired'),
  ('cbp_professional_share_state', 'panel'),
  ('cbp_retail_share_state', 'bars'),
  ('cbp_retail_share_state', 'paired'),
  ('cbp_retail_share_state', 'panel'),
  ('cbp_utilities_share_state', 'bars'),
  ('cbp_utilities_share_state', 'paired'),
  ('cbp_utilities_share_state', 'panel'),
  ('cbp_wholesale_share_state', 'bars'),
  ('cbp_wholesale_share_state', 'paired'),
  ('cbp_wholesale_share_state', 'panel');

create or replace function ryagram_private.blocked_view_in(p_story jsonb) returns text
language sql stable set search_path = '' as $$
  select (c ->> 'dataset') || ' ' || (c ->> 'view')
    from jsonb_array_elements(case when jsonb_typeof(p_story -> 'sequence' -> 'clips') = 'array'
                                   then p_story -> 'sequence' -> 'clips' else '[]'::jsonb end) c
    join ryagram_private.blocked_story_views b on b.dataset = c ->> 'dataset' and b.view = c ->> 'view'
   limit 1
$$;

commit;
