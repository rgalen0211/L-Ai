-- THE DRAFT'S LOOK REACHES THE FINAL FILM (RENDERER 12-18, Ryan's line after CC1's 12-17 18:35 look-keys check).
--
-- Until now nothing carried a draft's look (edit_drafts, mode 'data', state.look) into the story a job renders: the live editor and the person's AI could set the
-- fifteen look keys, the preview drawer showed some of them, and the worker rendered the saved story without any of them. This migration closes that for the three
-- jobs a film is made from (contact sheet, preview, final render), on the ONE path every one of them takes: ryagram_private.submit_job_for (the website's buttons, the
-- AI connector's make_contact_sheet / make_preview, and an order advancing inside the worker's report call all arrive there). The desktop render is the same path: the
-- Ryagram app on the person's computer is a render node that runs the job's story, so a story that carries the look is rendered with it there too.
--
-- HOW (nothing is guessed, nothing is added that the person did not set):
--   * ryagram_private.story_with_look(story, look): PURE. Each look key writes the one story field the worker's schema has for it (ryagram/worker/schema.py, ENGINE 64498080):
--       network.color / base_color / context_color -> sequence.style_overrides.network.*     state.fill, state.outline_width, state.perimeter_glow -> ...style_overrides.state.*
--       page.background -> ...style_overrides.page.background     choropleth.low / high -> ...style_overrides.choropleth.*     sequence.theme -> sequence.theme
--       sequence.transition (+ _seconds) -> every clip's transition {kind, seconds}   (seconds alone keeps the clip's own kind, else crossfade)
--       title.fade / title.align -> every title clip     layout.insets -> every map render clip's settings.state_insets
--     A key the person did not set (or took back) writes nothing and removes nothing the film already had.
--   * ryagram_private.film_look_applied: the version's story BEFORE the look was put in (base) and the sha of what was written, so taking a look setting back (unset, undo)
--     puts the film's own value back, and a story the AI or the person replaced meanwhile (set_story) is the new base and is never overwritten with an old one.
--   * ryagram_private.apply_draft_look(version, job type): called by submit_job_for just before the job is made. A version that can still be edited gets the merged story
--     (the job then snapshots it and hashes it as it always did). A final render never changes the story: if the look differs from the one the preview was made with, it is
--     refused in plain words and the person makes a new sheet and preview, so the final film is always the one they were shown. A finished version is left as saved.
-- The stand_in flag on the six film-control rows turns false here: each key now reaches the film.
-- Undo: supabase/rollbacks/20261218000100_draft_look_in_final_film_rollback.sql (puts 20261123000300's submit_job_for back; the stand_in flags go back to true).
-- NUMBER: provisional (RENDERER 12-18); CC1 assigns the final one in the register.
begin;

-- Set a value at a path, making the objects on the way (jsonb_set alone only makes the last one).
create function ryagram_private.film_jset(t jsonb, p text[], v jsonb) returns jsonb
language plpgsql immutable set search_path = '' as $$
declare i int;
begin
  for i in 1 .. coalesce(array_length(p, 1), 1) - 1 loop
    if jsonb_typeof(t #> p[1:i]) is distinct from 'object' then
      t := jsonb_set(t, p[1:i], '{}'::jsonb, true);
    end if;
  end loop;
  return jsonb_set(t, p, v, true);
end $$;

create function ryagram_private.story_with_look(p_story jsonb, p_look jsonb) returns jsonb
language plpgsql immutable set search_path = '' as $$
declare
  s jsonb := p_story;
  r text;
  clips jsonb;
  c jsonb;
  i int;
  n int;
  kind text;
begin
  if jsonb_typeof(p_look) is distinct from 'object' or jsonb_typeof(p_story) is distinct from 'object'
     or jsonb_typeof(p_story -> 'sequence') is distinct from 'object' then
    return p_story;
  end if;
  foreach r in array array[
    'network.color=sequence/style_overrides/network/color',
    'network.base_color=sequence/style_overrides/network/base_color',
    'network.context_color=sequence/style_overrides/network/context_color',
    'state.fill=sequence/style_overrides/state/fill',
    'page.background=sequence/style_overrides/page/background',
    'choropleth.low=sequence/style_overrides/choropleth/low',
    'choropleth.high=sequence/style_overrides/choropleth/high',
    'state.outline_width=sequence/style_overrides/state/outline_width',
    'state.perimeter_glow=sequence/style_overrides/state/perimeter_glow',
    'sequence.theme=sequence/theme'] loop
    if p_look ? split_part(r, '=', 1) then
      s := ryagram_private.film_jset(s, string_to_array(split_part(r, '=', 2), '/'), p_look -> split_part(r, '=', 1));
    end if;
  end loop;

  clips := s -> 'sequence' -> 'clips';
  if jsonb_typeof(clips) = 'array' then
    n := jsonb_array_length(clips);
    for i in 0 .. n - 1 loop
      c := clips -> i;
      if jsonb_typeof(c) <> 'object' then
        continue;
      end if;
      if p_look ? 'sequence.transition' or p_look ? 'sequence.transition_seconds' then
        kind := coalesce(p_look ->> 'sequence.transition', c #>> '{transition,kind}', 'crossfade');
        c := jsonb_set(c, '{transition}', jsonb_build_object('kind', kind), true);
        if p_look ? 'sequence.transition_seconds' then
          c := jsonb_set(c, '{transition,seconds}', p_look -> 'sequence.transition_seconds', true);
        elsif (clips -> i) #> '{transition,seconds}' is not null then
          c := jsonb_set(c, '{transition,seconds}', (clips -> i) #> '{transition,seconds}', true);
        end if;
      end if;
      if c ->> 'kind' = 'title' then
        if p_look ? 'title.fade' then c := jsonb_set(c, '{fade}', p_look -> 'title.fade', true); end if;
        if p_look ? 'title.align' then c := jsonb_set(c, '{align}', p_look -> 'title.align', true); end if;
      end if;
      if c ->> 'kind' = 'render' and c ->> 'view' = 'map' and p_look ? 'layout.insets' then
        c := ryagram_private.film_jset(c, array['settings', 'state_insets'], p_look -> 'layout.insets');
      end if;
      clips := jsonb_set(clips, array[i::text], c, false);
    end loop;
    s := jsonb_set(s, '{sequence,clips}', clips, false);
  end if;
  return s;
end $$;

create table ryagram_private.film_look_applied (
  version_id uuid primary key references public.versions (id) on delete cascade,
  base jsonb not null,
  applied_sha text not null
);
revoke all on ryagram_private.film_look_applied from public, anon, authenticated, service_role;

create function ryagram_private.apply_draft_look(p_version uuid, p_job_type public.job_type) returns void
language plpgsql security definer set search_path = '' as $$
declare
  v public.versions;
  look jsonb;
  la ryagram_private.film_look_applied;
  base jsonb;
  merged jsonb;
  cur_sha text;
  new_sha text;
begin
  if p_job_type not in ('contact_sheet', 'preview', 'final_render') then
    return;
  end if;
  select * into v from public.versions where id = p_version for update;
  if not found then
    return;                                                       -- submit_job_for's own checks say so in words
  end if;
  select coalesce(d.state -> 'look', '{}'::jsonb) into look from public.edit_drafts d where d.project_id = v.project_id and d.mode = 'data';
  look := coalesce(look, '{}'::jsonb);
  select * into la from ryagram_private.film_look_applied where version_id = v.id;
  cur_sha := encode(sha256(convert_to(v.story_spec::text, 'UTF8')), 'hex');
  base := case when la.version_id is not null and la.applied_sha = cur_sha then la.base else v.story_spec end;
  merged := ryagram_private.story_with_look(base, look);
  if merged is not distinct from v.story_spec then
    return;
  end if;
  if v.state not in ('draft', 'sampling', 'previewing', 'editorial_action_required', 'ready_to_render') then
    return;                                                       -- a finished film is left as it was made
  end if;
  if p_job_type = 'final_render' then
    raise exception 'The look changed after the preview was made, so the preview no longer shows this film. Make a new contact sheet and preview, then render the final film.'
      using errcode = '22023';
  end if;
  new_sha := encode(sha256(convert_to(merged::text, 'UTF8')), 'hex');
  update public.versions set story_spec = merged where id = v.id;
  insert into ryagram_private.film_look_applied (version_id, base, applied_sha) values (v.id, base, new_sha)
    on conflict (version_id) do update set base = excluded.base, applied_sha = excluded.applied_sha;
end $$;

-- submit_job_for: 20261123000300's wrapper, plus the look (marked). Same revokes (create or replace keeps them).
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
  perform ryagram_private.apply_draft_look(p_version_id, p_job_type);                           -- THE DRAFT'S LOOK (20261218000100): before the base snapshots the story
  j := ryagram_private.submit_job_for_base(p_owner, p_version_id, p_job_type, p_params, p_sheet_job_id, p_preview_job_id,
                                           p_state, p_stage_id);
  if own then
    perform ryagram_private.blocked_view_check(j.story);                                         -- BLOCKED VIEWS (20261123000300): rolls the insert back
  end if;
  return j;
end $$;

update public.edit_look_keys set stand_in = false
  where key in ('sequence.transition', 'sequence.transition_seconds', 'title.fade', 'title.align', 'layout.insets', 'state.perimeter_glow');

revoke execute on function
  ryagram_private.film_jset(jsonb, text[], jsonb),
  ryagram_private.story_with_look(jsonb, jsonb),
  ryagram_private.apply_draft_look(uuid, public.job_type)
  from public, anon, authenticated, service_role;

select ryagram_private.gate_apply();                       -- every migration after the gate ends with this line (a test fails otherwise)
commit;
