-- NOT APPLIED, and NOT a migration. The exact undo of migrations/20261215000100_film_control_look_keys.sql: removes the six film-control look keys.
-- A draft that already holds one of them keeps the value in its look, but every later change with that key is refused ("is not a look setting the editor has"); unset_look of it is refused too,
-- so BEFORE running this, ask the person's drafts to put those keys back (undo or unset_look) or accept that those six values stay in old drafts until the draft is replaced. RENDERER 12-15.
begin;
delete from public.edit_look_keys where key in ('sequence.transition', 'sequence.transition_seconds', 'title.fade', 'title.align', 'layout.insets', 'state.perimeter_glow');
commit;
