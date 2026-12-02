-- AFTER 20261202000100_coming_soon_departments.sql (the five Coming soon rows): one SELECT, read-only, changes nothing. Every ok must be true.
-- Run it on the same project right after the migration. Before the migration the five row checks answer false, never an error. Every column is named.
select 'moments: label Moments, status soon, no local-compute need, sort 80' as check_name,
       coalesce((select d.label = 'Moments' and d.status = 'soon' and d.needs_local_compute = false and d.sort = 80 from public.departments d where d.id = 'moments'), false) as ok
union all select 'geo_zoom: label Geo Zoom, status soon, no local-compute need, sort 90',
       coalesce((select d.label = 'Geo Zoom' and d.status = 'soon' and d.needs_local_compute = false and d.sort = 90 from public.departments d where d.id = 'geo_zoom'), false)
union all select 'visual_director: label Visual Director, status soon, no local-compute need, sort 100',
       coalesce((select d.label = 'Visual Director' and d.status = 'soon' and d.needs_local_compute = false and d.sort = 100 from public.departments d where d.id = 'visual_director'), false)
union all select 'community: label Community, status soon, no local-compute need, sort 110',
       coalesce((select d.label = 'Community' and d.status = 'soon' and d.needs_local_compute = false and d.sort = 110 from public.departments d where d.id = 'community'), false)
union all select 'voice_match: label Voice Match, status soon, no local-compute need, sort 120',
       coalesce((select d.label = 'Voice Match' and d.status = 'soon' and d.needs_local_compute = false and d.sort = 120 from public.departments d where d.id = 'voice_match'), false)
union all select 'the five come last in the order, in the site''s order, and nothing else sorts at 70 or above',
       coalesce((select array_agg(d.id order by d.sort, d.id) = array['moments', 'geo_zoom', 'visual_director', 'community', 'voice_match'] from public.departments d where d.sort >= 70), false)
union all select 'Perfect City keeps its own row: geo_intelligence is still there, and no row is named forecasts',
       exists (select 1 from public.departments d where d.id = 'geo_intelligence') and not exists (select 1 from public.departments d where d.id = 'forecasts')
union all select 'the five departments from the first departments migration are all still there',
       (select count(*) = 5 from public.departments d where d.id in ('data_films', 'compilations', 'geo_intelligence', 'games', 'animation_studio'))
union all select 'the departments table is still closed to every API role',
       not (has_table_privilege('anon', 'public.departments', 'select, insert, update, delete') or has_table_privilege('authenticated', 'public.departments', 'select, insert, update, delete')
            or has_table_privilege('service_role', 'public.departments', 'select, insert, update, delete') or has_table_privilege('connect_runner', 'public.departments', 'select, insert, update, delete'))
union all select 'nothing is wired to send anything about departments (no trigger on the two tables)',
       not exists (select 1 from pg_trigger t join pg_class c on c.oid = t.tgrelid where c.relname in ('departments', 'department_interest') and not t.tgisinternal);
