-- THE FIVE COMING SOON DEPARTMENT ROWS: the exact undo of migrations/20261202000100_coming_soon_departments.sql. NOT a migration: it lives outside migrations/ so nothing applies it by accident.
-- It deletes those five rows and nothing else. People's "Tell me when it's ready" rows for these five go with them (department_interest.department is a cascading reference); no other department's rows are touched.
-- The site then hides the five sign-up buttons again (each page stays in the Coming soon menu with no button). Running it twice is harmless.

begin;
delete from public.departments where id in ('moments', 'geo_zoom', 'visual_director', 'community', 'voice_match');
commit;
