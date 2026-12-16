-- The data-film editor suite (RENDERER 12-15, Ryan's line): six more look keys, so the live editor's Look panel and the person's own AI (set_look) can change fades, transition speed,
-- title position, the map's Alaska and Hawaii insets and the perimeter glow. Each maps to a field the worker's story schema already has (ENGINE 64498080): the render clip's transition
-- {kind, seconds 0 to 3}, a title's fade 0 to 2 and align, the clip settings' state_insets, and state.perimeter_glow 0 to 1. Data only: rows in edit_look_keys, no function changes
-- (edit_op_problem reads the table; the 'bool' kind it already knows). stand_in stays true until the final-film look merge reads each key (the page says "preview only" for them).
-- PROPOSED NUMBER: CC1 assigns the real one. Rollback: supabase/rollbacks/20261213000400_film_control_look_keys_rollback.sql
begin;
insert into public.edit_look_keys (key, kind, choices, min_value, max_value, stand_in) values
  ('sequence.transition', 'enum', array['cut', 'crossfade', 'fade'], null, null, true),
  ('sequence.transition_seconds', 'number', null, 0, 3, true),
  ('title.fade', 'number', null, 0, 2, true),
  ('title.align', 'enum', array['center', 'left'], null, null, true),
  ('layout.insets', 'bool', null, null, null, true),
  ('state.perimeter_glow', 'number', null, 0, 1, true)
on conflict (key) do nothing;
select ryagram_private.gate_apply();                       -- every migration after the gate ends with this line (a test fails otherwise)
commit;
