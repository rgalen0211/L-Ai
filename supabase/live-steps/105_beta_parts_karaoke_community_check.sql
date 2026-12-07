-- KARAOKE AND COMMUNITY CAN TAKE BETA FEEDBACK (BUILDER branch builder-beta-parts-1206, migration 20261206000200). Ryan's yes first.
-- ONE read-only SELECT (this file): changes nothing. Its FIRST row says PASS or STOP.
-- ORDER: step 89 must already say PASS (the Beta feedback table is in). If THIS file stops with 'relation "ryagram_private.beta_parts" does not exist',
-- step 89 has not been done yet: do step 89 first, nothing is wrong. Then (1) THIS file says STOP, as expected. (2) ONCE: paste ALL of
-- supabase/migrations/20261206000200_beta_parts_karaoke_community.sql and Run. (3) THIS file again: PASS.
-- UNDO (only if CC1 asks): supabase/rollbacks/20261206000200_beta_parts_karaoke_community_rollback.sql (exact).
with p as (
select id, label, open from ryagram_private.beta_parts
), c as (
select 2 as n, 'Karaoke is a part, open, labelled Karaoke' as check_name,
       coalesce((select open and label = 'Karaoke' from p where id = 'karaoke'), false) as ok
union all select 3, 'Community is a part, open, labelled Community',
       coalesce((select open and label = 'Community' from p where id = 'community'), false)
union all select 4, 'the nine first parts are all still there',
       (select count(*) = 9 from p where id in ('compilations', 'compilations_app', 'games', 'geo_intelligence', 'editor', 'amv_maker', 'calibrate', 'data_films', 'zoom_map'))
)
select 1 as n, case when (select bool_and(ok) from c) then 'PASS: Karaoke and Community can take Beta feedback' else 'STOP: a row below is false (before the change this is expected)' end as check_name,
       (select bool_and(ok) from c) as ok
union all select n, check_name, ok from c
order by n;
