-- THE DRAFT'S LOOK IN THE FINAL FILM: the exact undo of migrations/20261218000100_draft_look_in_final_film.sql. NOT a migration (it lives outside migrations/).
-- It puts ryagram_private.submit_job_for back exactly as 20261123000300 left it (queue cap and blocked views stay), drops the look functions and the table of
-- applied looks, and puts the six film-control rows back to stand_in. A version whose story already carries a look keeps it (the story is the person's film).
begin;

create or replace function ryagram_private.submit_job_for(
  p_owner uuid,
  p_version_id uuid,
  p_job_type public.job_type,
  p_params jsonb default '{}'::jsonb,
  p_sheet_job_id uuid default null,
  p_preview_job_id uuid default null,
  p_state public.job_state default 'queued',
  p_stage_id uuid default null)
returns public.jobs
language plpgsql security definer set search_path = '' as $$
declare
  j public.jobs;
  own boolean := p_stage_id is null and p_job_type in ('contact_sheet', 'preview');            -- a person's own new sheet or preview
begin
  if own then
    perform ryagram_private.queue_cap_check(p_owner);                                            -- QUEUE CAP (20261123000200)
  end if;
  j := ryagram_private.submit_job_for_base(p_owner, p_version_id, p_job_type, p_params, p_sheet_job_id, p_preview_job_id,
                                           p_state, p_stage_id);
  if own then
    perform ryagram_private.blocked_view_check(j.story);                                         -- BLOCKED VIEWS (20261123000300): rolls the insert back
  end if;
  return j;
end $$;

drop function ryagram_private.apply_draft_look(uuid, public.job_type);
drop table ryagram_private.film_look_applied;
drop function ryagram_private.story_with_look(jsonb, jsonb);
drop function ryagram_private.film_jset(jsonb, text[], jsonb);
update public.edit_look_keys set stand_in = true
  where key in ('sequence.transition', 'sequence.transition_seconds', 'title.fade', 'title.align', 'layout.insets', 'state.perimeter_glow');
commit;
