-- THE FIVE COMING SOON DEPARTMENT ROWS (BUILDER, 2026-12-02; Ryan's yes 17:5x: "build the department-rows migration (moments, geo_zoom, visual_director, community, voice_match)").
-- NOT APPLIED: a LIVE STEP Ryan takes (it adds five rows to the live departments table). It ADDS FIVE ROWS and changes nothing else (it ends with the gate line every migration ends with): no function, no table, no grant, no trigger, nothing that sends anything.
-- The rows, each status 'soon', no local-compute need, after Studio (sort 60) in the site's own order (assets/app-departments.js ORDER; 70 is left for Forecasts, which Ryan did not name):
--   moments 'Moments' 80, geo_zoom 'Geo Zoom' 90 (NOT geo_intelligence, which is Perfect City), visual_director 'Visual Director' 100, community 'Community' 110, voice_match 'Voice Match' 120.
-- What it switches: the site holds the WORDS and shows each page in the Coming soon menu already (PAGE_ONLY); the "Be first to try it" button shows only once the server names the id, so this file is what makes the five
-- buttons appear for the people who see departments. It never makes a top-bar tab (the site keeps page-owned ids in the menu). The connector's home panel shows only ids it has words for, so it shows nothing new.
-- Safe to run twice: each insert does nothing when the row is there. Needs 20261027000100_departments.sql. Check: supabase/live-steps/95_coming_soon_departments_check.sql. Undo: supabase/rollbacks/20261202000100_coming_soon_departments_rollback.sql.

begin;
insert into public.departments (id, label, status, needs_local_compute, sort) values
  ('moments', 'Moments', 'soon', false, 80),
  ('geo_zoom', 'Geo Zoom', 'soon', false, 90),
  ('visual_director', 'Visual Director', 'soon', false, 100),
  ('community', 'Community', 'soon', false, 110),
  ('voice_match', 'Voice Match', 'soon', false, 120)
  on conflict (id) do nothing;

select ryagram_private.gate_apply();                       -- like every migration after the waiting list (nothing here is a function or a table, so the gate has nothing to close; the rule is that the line is always last)
commit;
