-- COMMUNITY VERSION 1: POSTS AND PROFILES, SERVER HALF (DRAFT by CC1 2026-12-21 for BUILDER; NOT APPLIED). Ryan 12-21: "signed-in users can post a film or
-- recipe they made to Community (public only), each user has a simple profile page listing their posts, posts go through the existing report/takedown and an
-- admin hide; no channels, comments, likes or following yet. Seed it with Ryagram's own films, recipes and my Shorts."
-- WHAT A PERSON CAN POST (signed in to Ryagram in the app or on the site; never a connected AI, never a worker; only once POSTING IS OPEN):
--   * a FILM: a finished film of theirs whose public film page is published (film_pages, made by the film-page function). Only films made from Ryagram's own
--     catalogue data: a film made from data the person uploaded is refused in v1 (its rights are the person's word only).
--   * a RECIPE: a Community listing (assets/community-rules.js checkListing: schema, title, summary, licence CC0-1.0 or CC-BY-4.0, the 1206a declaration, no
--     preview in v1, the recipe itself, at most 64 KB). The page checks first; THIS FILE CHECKS AGAIN (a page check alone is never the gate). A refused listing
--     saves nothing. A listing with a softer sign (a quoted title, a trademark sign, a show word, a run of capitalised names) or one the page itself sent to a
--     person waits for Ryan's review before anyone sees it. Everything else is public at once.
--   * Ryagram's own videos (YouTube) are posted only by an admin: the seed (Ryagram's data films) and Ryan's Shorts, from the admin screen.
-- EVERY POST IS PUBLIC, on the feed and on its owner's profile page (handle, display name, an optional short bio). Nothing private, no channels, no comments.
-- WHAT HIDES A POST: the owner withdraws it; Ryan hides it (admin_community_post_set); or it is on the hidden list of 20261206000300 (an urgent report, a
--   take-down, a held copyright case of 20261206000600). A post is reported and taken down by its id ('p' + 22 characters) with item kind 'recipe' for a
--   recipe and 'media' for a film or a video, so the report and takedown calls of 114 and 117 need no change. The copyright case's owner is the post's owner.
-- POSTING IS CLOSED until Ryan opens it (admin_community_posting_set(true)) AFTER the DMCA agent is registered. Reading, profiles and the admin seed work
--   while it is closed.
-- FILM SIZE CAP (Ryan 12-21: "cap film size (720p, short) and watch usage"): a film is posted only when its final video is known to be at most 1080 on its
--   shorter side (Ryan 12-21 later: 1080, so vertical 1080x1920 posts), at most 120 seconds and at most 50 MB (numbers in the rules row; a film whose picture size or length is not recorded
--   is held to the 50 MB alone; whatever is recorded is held to the full cap).
-- EVERY SENTENCE, THE NUMBERS (10 posts a day, 3..80 title, 300 summary, 200 bio, 1080 / 120 s / 50 MB) AND THE RESERVED HANDLES ARE DRAFTS, PENDING LEGAL REVIEW AND RYAN'S YES.
-- NEEDS 20261206000300 and 20261206000600 applied FIRST (live steps 114 and 117); applied before them, this file stops with that sentence and changes nothing.
-- AFTER-CHECK: supabase/live-steps/120_community_posts_check.sql. UNDO: supabase/rollbacks/20261221000100_community_posts_rollback.sql.
begin;

do $do$
begin
  if to_regclass('public.community_hidden') is null or to_regclass('public.community_copyright_cases') is null
     or to_regprocedure('ryagram_private.beta_note_problem(text,integer)') is null or to_regclass('public.film_pages') is null then
    raise exception 'Apply 20261206000300_community_reports.sql and 20261206000600_community_takedown.sql first. Nothing was changed.';
  end if;
end $do$;

-- ---------------------------------------------------------------------------------------------------- the numbers and the switch (drafts for Ryan's yes)
create table ryagram_private.community_post_rules (
  id boolean primary key default true check (id),
  posts_open boolean not null default false,
  per_day int not null default 10 check (per_day between 1 and 100),
  film_max_side int not null default 1080 check (film_max_side between 240 and 2160),           -- the film's shorter side: 1080 allows 1920x1080 and vertical 1080x1920 (Ryan 12-21)
  film_max_seconds int not null default 120 check (film_max_seconds between 10 and 1800),
  film_max_mb int not null default 50 check (film_max_mb between 1 and 500)
);
insert into ryagram_private.community_post_rules default values;
revoke all on ryagram_private.community_post_rules from public, anon, authenticated, service_role;

-- names a listing may not carry (the same list as community-rules/blocked-names.json, empty at the start; Ryan adds a name when a review finds one)
create table ryagram_private.community_blocked_names (
  name text primary key check (char_length(btrim(name)) between 1 and 120)
);
revoke all on ryagram_private.community_blocked_names from public, anon, authenticated, service_role;

-- ---------------------------------------------------------------------------------------------------- profiles and posts
create table public.community_profiles (
  owner_id uuid primary key references auth.users (id) on delete cascade,
  handle text not null unique check (handle ~ '^[a-z0-9][a-z0-9-]{2,29}$'),
  display_name text not null check (char_length(display_name) between 1 and 40),
  bio text check (bio is null or char_length(bio) between 1 and 200),
  official boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
alter table public.community_profiles enable row level security;
revoke all on public.community_profiles from public, anon, authenticated, service_role;

create table public.community_posts (
  id text primary key default ('p' || translate(rtrim(encode(uuid_send(gen_random_uuid()), 'base64'), '='), '+/', '-_')) check (id ~ '^p[A-Za-z0-9_-]{22}$'),
  owner_id uuid not null references auth.users (id) on delete cascade,
  kind text not null check (kind in ('film', 'recipe', 'video')),
  item_kind text generated always as (case when kind = 'recipe' then 'recipe' else 'media' end) stored,
  title text not null check (char_length(btrim(title)) between 3 and 80),
  summary text check (summary is null or char_length(summary) <= 300),
  version_id uuid unique references public.versions (id) on delete cascade,
  listing jsonb check (listing is null or (jsonb_typeof(listing) = 'object' and octet_length(listing::text) <= 70000)),
  licence text check (licence is null or licence in ('CC0-1.0', 'CC-BY-4.0')),
  youtube_id text check (youtube_id is null or youtube_id ~ '^[A-Za-z0-9_-]{11}$'),
  credit text check (credit is null or char_length(credit) between 3 and 200),
  status text not null check (status in ('public', 'waiting_review', 'hidden_by_admin', 'withdrawn')),
  review jsonb not null default '[]'::jsonb check (jsonb_typeof(review) = 'array'),
  seed_key text unique check (seed_key is null or seed_key ~ '^(recipe|video):[A-Za-z0-9_-]{1,64}$'),
  created_at timestamptz not null default now(),
  status_at timestamptz not null default now(),
  status_by uuid references auth.users (id) on delete set null,
  status_why text check (status_why is null or char_length(status_why) between 1 and 500),
  check ((kind = 'film') = (version_id is not null)),
  check ((kind = 'recipe') = (listing is not null and licence is not null)),
  check ((kind = 'video') = (youtube_id is not null))
);
create index community_posts_feed_idx on public.community_posts (status, created_at desc);
create index community_posts_owner_idx on public.community_posts (owner_id, created_at desc);
alter table public.community_posts enable row level security;
revoke all on public.community_posts from public, anon, authenticated, service_role;

-- ---------------------------------------------------------------------------------------------------- the checks (ported from assets/community-rules.js)
-- One string: { problems: [{field, rule}], review: [{field, rule}] }. Rule names are the page's WORDS keys, so the page shows its own sentence.
create function ryagram_private.community_text_check(p_where text, p_text text, p_scan_caps boolean) returns jsonb
language plpgsql immutable set search_path = '' as $$
declare pr jsonb := '[]'; rv jsonb := '[]'; low text := lower(p_text); ext text; pat text[]; hit boolean;
begin
  if p_text ~ '[\x01-\x1f\x7f-\x9f\u00ad\u061c\u115f\u1160\u180e\u200b-\u200f\u2028-\u202e\u2060-\u2064\u2066-\u206f\u3164\ufe00-\ufe0f\ufeff\uffa0\ufff9-\ufffb]' then
    return jsonb_build_object('problems', jsonb_build_array(jsonb_build_object('field', p_where, 'rule', 'invisible')), 'review', '[]'::jsonb);
  end if;
  foreach ext in array array['mp4','mkv','mov','avi','webm','m4v','mpg','mpeg','wmv','flv','mp3','wav','flac','m4a','aac','ogg','srt','vtt','lrc','jpg','jpeg',
                             'png','gif','webp','heic','ass','ssa'] loop
    if low ~ ('\.' || ext || '($|[^[:alnum:]_])') then
      pr := pr || jsonb_build_object('field', p_where, 'rule', 'media');
      exit;
    end if;
  end loop;
  if p_text ~* '\ydata:[a-z]+/[[:alnum:]_.+-]+[;,]' then pr := pr || jsonb_build_object('field', p_where, 'rule', 'data_uri'); end if;
  if p_text ~ '[A-Za-z0-9+/]{120,}={0,2}' then pr := pr || jsonb_build_object('field', p_where, 'rule', 'base64'); end if;
  hit := false;
  foreach pat slice 1 in array array[
      array['\yhttps?://|\ywww\.', 'web', 'i'],
      array['[[:alnum:]_.+-]+@[[:alnum:]_-]+\.[[:alnum:]_.-]+', 'email', ''],
      array['\yfile:', 'path', 'i'],
      array['[A-Za-z]:[\\/]', 'path', ''],
      array['\\', 'path', ''],
      array['(^|\s)(/[A-Za-z0-9._-]+){2,}', 'path', ''],
      array['(^|[\\/])\.\.($|[\\/])', 'path', ''],
      array['\ys\d{1,2}\s?e\d{1,3}\y', 'episode', 'i'],
      array['\y(season|series)\s*\d+\y|\yepisode\s*\d+\y|\yep\.?\s*\d{1,3}\y', 'episode', 'i']] loop
    if not hit and ((pat[3] = 'i' and p_text ~* pat[1]) or (pat[3] = '' and p_text ~ pat[1])) then
      pr := pr || jsonb_build_object('field', p_where, 'rule', pat[2]);
      hit := true;
    end if;
  end loop;
  if p_text ~ '["\u201c\u201d\u00ab\u00bb][^"\u201c\u201d\u00ab\u00bb]{2,}["\u201c\u201d\u00ab\u00bb]|(^|\s)''[^'']*\s[^'']*''(\s|$|[.,;:!?])' then
    rv := rv || jsonb_build_object('field', p_where, 'rule', 'review_quote');
  end if;
  if p_text ~* '[\u00a9\u00ae\u2122\u2120]|\((c|r|tm)\)' then rv := rv || jsonb_build_object('field', p_where, 'rule', 'review_mark'); end if;
  if p_text ~* '\y(season|seasons|series|episode|episodes|official|trailer|soundtrack|studios?|pictures|entertainment|franchise|sequel|prequel|spin-?off|fandom|fan[- ]?made|cast of)\y' then
    rv := rv || jsonb_build_object('field', p_where, 'rule', 'review_word');
  end if;
  if p_scan_caps and p_text ~ '(^|[^.!?:]\s)([A-Z][a-z''\u2019]+)(\s+[A-Z][a-z''\u2019]+)+' then
    rv := rv || jsonb_build_object('field', p_where, 'rule', 'review_names');
  end if;
  return jsonb_build_object('problems', pr, 'review', rv);
end $$;

create function ryagram_private.community_fold(p text) returns text
language sql immutable set search_path = '' as $$
  select btrim(regexp_replace(regexp_replace(lower(normalize(coalesce(p, ''), NFKC)), '[''\u2019`]', '', 'g'), '[^[:alnum:]]+', ' ', 'g'))
$$;

-- every string of a recipe, keys included, with the page's field names (recipe.find.text, recipe.slots[0].label)
create function ryagram_private.community_strings(p_node jsonb, p_where text) returns table (field text, val text)
language plpgsql immutable set search_path = '' as $$
declare k text; v jsonb; i int;
begin
  if jsonb_typeof(p_node) = 'string' then
    field := p_where; val := p_node #>> '{}'; return next;
  elsif jsonb_typeof(p_node) = 'array' then
    for i in 0 .. jsonb_array_length(p_node) - 1 loop
      return query select * from ryagram_private.community_strings(p_node -> i, p_where || '[' || i || ']');
    end loop;
  elsif jsonb_typeof(p_node) = 'object' then
    for k, v in select e.key, e.value from jsonb_each(p_node) e loop
      field := p_where || '.' || k; val := k; return next;
      return query select * from ryagram_private.community_strings(v, p_where || '.' || k);
    end loop;
  end if;
end $$;

-- text the page shows (a title and a summary): the string checks and the blocked names
create function ryagram_private.community_card_check(p_title text, p_summary text, p_title_max int) returns jsonb
language plpgsql stable set search_path = '' as $$
declare pr jsonb := '[]'; rv jsonb := '[]'; r jsonb; f text; t text; scan boolean;
begin
  if p_title is null or char_length(btrim(p_title)) < 3 or char_length(p_title) > p_title_max then pr := pr || '{"field": "title", "rule": "title"}'; end if;
  if p_summary is not null and char_length(p_summary) > 300 then pr := pr || '{"field": "summary", "rule": "summary"}'; end if;
  foreach f in array array['title', 'summary'] loop
    t := case f when 'title' then p_title else p_summary end;
    continue when t is null;
    r := ryagram_private.community_text_check(f, t, f = 'summary');
    pr := pr || (r -> 'problems'); rv := rv || (r -> 'review');
    if exists (select 1 from ryagram_private.community_blocked_names b
                where ryagram_private.community_fold(b.name) <> '' and (' ' || ryagram_private.community_fold(t) || ' ') like ('% ' || ryagram_private.community_fold(b.name) || ' %')) then
      pr := pr || jsonb_build_object('field', f, 'rule', 'blocked');
    end if;
  end loop;
  return jsonb_build_object('problems', pr, 'review', rv);
end $$;

-- the whole listing, as checkListing answers it: { status: refused | needs_review | ready_for_review, problems, review }
create function ryagram_private.community_listing_check(p_listing jsonb) returns jsonb
language plpgsql stable set search_path = '' as $$
declare pr jsonb := '[]'; rv jsonb := '[]'; r jsonb; s record; k text; lic jsonb; rec jsonb; phrase boolean; lastk text; pv jsonb;
begin
  if p_listing is null or jsonb_typeof(p_listing) <> 'object' or p_listing ->> 'schema' is distinct from 'ryagram.community-listing/0' then
    return jsonb_build_object('status', 'refused', 'problems', '[{"field": "schema", "rule": "shape"}]'::jsonb, 'review', '[]'::jsonb);
  end if;
  for k in select jsonb_object_keys(p_listing) loop
    if k <> all (array['schema', 'title', 'summary', 'licence', 'preview', 'recipe']) then pr := pr || jsonb_build_object('field', 'listing.' || k, 'rule', 'unknown_key'); end if;
  end loop;
  if jsonb_typeof(p_listing -> 'title') is distinct from 'string' or char_length(btrim(p_listing ->> 'title')) < 3 or char_length(p_listing ->> 'title') > 60 then
    pr := pr || '{"field": "title", "rule": "title"}';
  end if;
  if jsonb_typeof(p_listing -> 'summary') is distinct from 'string' or char_length(btrim(p_listing ->> 'summary')) < 10 or char_length(p_listing ->> 'summary') > 300 then
    pr := pr || '{"field": "summary", "rule": "summary"}';
  end if;
  lic := p_listing -> 'licence';
  if jsonb_typeof(lic) is distinct from 'object' then
    pr := pr || '{"field": "licence", "rule": "licence"}';
  else
    for k in select jsonb_object_keys(lic) loop
      if k <> all (array['id', 'declared', 'words']) then pr := pr || jsonb_build_object('field', 'licence.' || k, 'rule', 'unknown_key'); end if;
    end loop;
    if coalesce(lic ->> 'id', '') <> all (array['CC0-1.0', 'CC-BY-4.0']) then pr := pr || '{"field": "licence.id", "rule": "licence"}'; end if;
    if lic -> 'declared' is distinct from 'true'::jsonb then pr := pr || '{"field": "licence.declared", "rule": "declared"}';
    elsif lic -> 'words' is distinct from '"1206a"'::jsonb then pr := pr || '{"field": "licence.words", "rule": "declaration_old"}';
    end if;
  end if;
  -- v1: no preview footage on a person's post. The same answer and rule names as checkListing with an EMPTY source list (BUILDER 12-21, parity test
  -- in supabase/tests/test_community_posts_1221.py): a missing or unknown kind is preview_kind; any other preview names no accepted source.
  pv := p_listing -> 'preview';
  if pv is distinct from 'null'::jsonb then
    if jsonb_typeof(pv) is distinct from 'object' or coalesce(pv ->> 'kind', '') <> all (array['public_domain', 'ryagram_sample']) then
      pr := pr || '{"field": "preview.kind", "rule": "preview_kind"}';
    else
      for k in select jsonb_object_keys(pv) loop
        if k <> all (array['kind', 'source_id', 'credit', 'file']) then pr := pr || jsonb_build_object('field', 'preview.' || k, 'rule', 'unknown_key'); end if;
      end loop;
      pr := pr || '{"field": "preview.source_id", "rule": "preview_source"}';
      if pv ? 'file' and (jsonb_typeof(pv -> 'file') is distinct from 'string' or (pv ->> 'file') !~ '^[a-z0-9][a-z0-9-]{0,62}\.(png|webp|jpg|mp4|webm)$') then
        pr := pr || '{"field": "preview.file", "rule": "preview_file"}';
      end if;
    end if;
  end if;
  rec := p_listing -> 'recipe';
  if jsonb_typeof(rec) is distinct from 'object' or coalesce(rec ->> 'schema', '') <> all (array['ryagram.recipe/0', 'ryagram.recipe/1'])
     or jsonb_typeof(rec -> 'name') is distinct from 'string' or jsonb_typeof(rec -> 'slots') is distinct from 'array' then
    pr := pr || '{"field": "recipe", "rule": "recipe_shape"}';
  else
    if octet_length(rec::text) > 65536 then pr := pr || '{"field": "recipe", "rule": "recipe_big"}'; end if;
    if rec ? 'song' or rec ? 'lines' or rec ? 'lyrics' then pr := pr || '{"field": "recipe.song", "rule": "song"}'; end if;
  end if;
  r := ryagram_private.community_card_check(p_listing ->> 'title', p_listing ->> 'summary', 60);
  pr := pr || coalesce((select jsonb_agg(x) from jsonb_array_elements(r -> 'problems') x where x ->> 'rule' not in ('title', 'summary')), '[]');
  rv := rv || (r -> 'review');
  if jsonb_typeof(rec) = 'object' then
    for s in select * from ryagram_private.community_strings(rec, 'recipe') loop
      lastk := regexp_replace(regexp_replace(s.field, '\[\d+\]$', ''), '^.*\.', '');
      phrase := lastk in ('text', 'phrase');
      if not phrase and char_length(s.val) > 200 then pr := pr || jsonb_build_object('field', s.field, 'rule', 'long_text'); end if;
      if phrase and (char_length(s.val) > 80 or coalesce(array_length(regexp_split_to_array(btrim(s.val), '\s+'), 1), 0) > 10) then
        pr := pr || jsonb_build_object('field', s.field, 'rule', 'phrase_long');
      end if;
      r := ryagram_private.community_text_check(s.field, s.val, phrase);
      pr := pr || (r -> 'problems'); rv := rv || (r -> 'review');
      if exists (select 1 from ryagram_private.community_blocked_names b
                  where ryagram_private.community_fold(b.name) <> '' and (' ' || ryagram_private.community_fold(s.val) || ' ') like ('% ' || ryagram_private.community_fold(b.name) || ' %')) then
        pr := pr || jsonb_build_object('field', s.field, 'rule', 'blocked');
      end if;
    end loop;
  end if;
  return jsonb_build_object('status', case when jsonb_array_length(pr) > 0 then 'refused' when jsonb_array_length(rv) > 0 then 'needs_review' else 'ready_for_review' end,
                            'problems', pr, 'review', rv);
end $$;

-- ---------------------------------------------------------------------------------------------------- who may post, and what the public sees
create function ryagram_private.community_poster() returns uuid
language plpgsql stable security definer set search_path = '' as $$
declare me uuid;
begin
  me := ryagram_private.require_app_session();                              -- signed in, never a connected AI
  if exists (select 1 from public.workers w where w.user_id = me) then
    raise exception 'A worker account is not a person.' using errcode = '42501';
  end if;
  return me;
end $$;

create function ryagram_private.community_visible(p public.community_posts) returns boolean
language sql stable security definer set search_path = '' as $$
  select p.status = 'public'
     and not exists (select 1 from public.community_hidden h where h.item_kind = p.item_kind and h.item_id = p.id)
     and exists (select 1 from public.community_profiles pr where pr.owner_id = p.owner_id)
     and (p.kind <> 'film' or exists (select 1 from public.film_pages fp where fp.version_id = p.version_id and fp.published))
$$;

create function ryagram_private.community_card(p public.community_posts) returns jsonb
language sql stable security definer set search_path = '' as $$
  select jsonb_build_object('id', p.id, 'kind', p.kind, 'item_kind', p.item_kind, 'title', p.title, 'summary', p.summary, 'licence', p.licence,
                            'youtube_id', p.youtube_id, 'credit', p.credit, 'at', p.created_at,
                            'film_slug', (select fp.slug from public.film_pages fp where fp.version_id = p.version_id and fp.published),
                            'handle', pr.handle, 'display_name', pr.display_name, 'official', pr.official)
    from public.community_profiles pr where pr.owner_id = p.owner_id
$$;

-- ---------------------------------------------------------------------------------------------------- the person's calls
create function public.my_community_profile_set(p_handle text, p_display_name text, p_bio text default null) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid; h text := lower(btrim(coalesce(p_handle, ''))); v_name text; v_bio text; why text; off boolean;
begin
  perform ryagram_private.require_active();
  me := ryagram_private.community_poster();
  off := coalesce((select official from public.community_profiles where owner_id = me), false);
  if h !~ '^[a-z0-9][a-z0-9-]{2,29}$' then
    raise exception 'A handle is 3 to 30 lowercase letters, digits or dashes, starting with a letter or a digit.' using errcode = '22023';
  end if;
  if not off and h in ('ryagram', 'admin', 'support', 'help', 'official', 'community', 'report', 'copyright', 'staff', 'team', 'moderator', 'mod') then
    raise exception 'That handle is kept for Ryagram. Pick another.' using errcode = '22023';
  end if;
  select c.p_clean, c.p_problem into v_name, why from ryagram_private.beta_note_problem(p_display_name, 40) c;
  if why is not null or v_name is null then
    raise exception '%', coalesce(why, 'Pick a name to show, 1 to 40 characters.') using errcode = '22023';
  end if;
  select c.p_clean, c.p_problem into v_bio, why from ryagram_private.beta_note_problem(p_bio, 200) c;
  if why is not null then
    raise exception '%', why using errcode = '22023';
  end if;
  if exists (select 1 from public.community_profiles where handle = h and owner_id <> me) then
    raise exception 'That handle is taken. Pick another.' using errcode = 'PT409';
  end if;
  insert into public.community_profiles as cp (owner_id, handle, display_name, bio) values (me, h, v_name, v_bio)
    on conflict (owner_id) do update set handle = excluded.handle, display_name = excluded.display_name, bio = excluded.bio, updated_at = now();
  return (select jsonb_build_object('handle', x.handle, 'display_name', x.display_name, 'bio', x.bio, 'official', x.official) from public.community_profiles x where x.owner_id = me);
end $$;

-- the common gate for a new post: posting open (or an admin), a profile, and the day's limit
create function ryagram_private.community_post_gate(p_me uuid) returns void
language plpgsql stable security definer set search_path = '' as $$
declare r ryagram_private.community_post_rules; n int;
begin
  select * into r from ryagram_private.community_post_rules where id;
  if not r.posts_open and not ryagram_private.is_app_admin() then
    raise exception 'Posting to Community is not open yet.' using errcode = '42501';
  end if;
  if not exists (select 1 from public.community_profiles where owner_id = p_me) then
    raise exception 'Make your Community profile first: pick a handle and a name to show.' using errcode = '22023';
  end if;
  select count(*) into n from public.community_posts p where p.owner_id = p_me and p.created_at > now() - interval '24 hours';
  if n >= r.per_day and not ryagram_private.is_app_admin() then
    raise exception 'You have posted % times today. Try again tomorrow.', r.per_day using errcode = 'PT429';
  end if;
end $$;

create function public.my_community_post_recipe(p_listing jsonb, p_page_says_review boolean default false) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid; chk jsonb; st text; pid text;
begin
  perform ryagram_private.require_active();
  me := ryagram_private.community_poster();
  perform ryagram_private.community_post_gate(me);
  chk := ryagram_private.community_listing_check(p_listing);
  if chk ->> 'status' = 'refused' then
    raise exception 'This recipe cannot be posted as it is. The page shows what to change.' using errcode = '22023', detail = (chk -> 'problems')::text;
  end if;
  st := case when chk ->> 'status' = 'needs_review' or coalesce(p_page_says_review, false) then 'waiting_review' else 'public' end;
  insert into public.community_posts (owner_id, kind, title, summary, listing, licence, status, review)
    values (me, 'recipe', btrim(p_listing ->> 'title'), btrim(p_listing ->> 'summary'), p_listing, p_listing #>> '{licence,id}', st, chk -> 'review')
    returning id into pid;
  return jsonb_build_object('id', pid, 'status', st, 'review', chk -> 'review');
end $$;

create function public.my_community_post_film(p_version uuid, p_title text default null, p_summary text default null) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid; fp public.film_pages; f record; t text; s text; chk jsonb; st text; old public.community_posts; pid text; a public.artifacts; r ryagram_private.community_post_rules;
begin
  perform ryagram_private.require_active();
  me := ryagram_private.community_poster();
  select * into fp from public.film_pages where version_id = p_version and owner_id = me and published;
  if not found then
    raise exception 'Publish the film''s public page first, then post it.' using errcode = '22023';
  end if;
  select * into f from ryagram_private.final_film(me, p_version);
  if f.uploaded_data then
    raise exception 'A film made from data you uploaded cannot be posted to Community yet. Films made from Ryagram''s own data can.' using errcode = '42501';
  end if;
  select * into r from ryagram_private.community_post_rules where id;
  select * into a from public.artifacts x where x.storage_path = f.video_path and x.deleted_at is null;
  if a.id is null then
    raise exception 'This film''s video file is not there, so it cannot be posted.' using errcode = '42501';
  end if;
  -- Ryan 12-21: the worker does not record width, height or duration_s yet, so a film without them is held to the file size alone (bytes is NOT NULL);
  -- whatever IS recorded is held to the full cap. Follow-up after the release: the worker records all three.
  if a.bytes > r.film_max_mb::bigint * 1000000
     or (a.width is not null and a.height is not null and least(a.width, a.height) > r.film_max_side)
     or (a.duration_s is not null and a.duration_s > r.film_max_seconds) then
    raise exception 'Community takes films up to %p, % seconds and % MB. Make a shorter or smaller version of this film to post it.',
      r.film_max_side, r.film_max_seconds, r.film_max_mb using errcode = '22023';
  end if;
  select * into old from public.community_posts where version_id = p_version;
  if found and old.status <> 'withdrawn' then
    raise exception 'This film is already posted.' using errcode = 'PT409';
  end if;
  if found and exists (select 1 from public.community_hidden h where h.item_kind = 'media' and h.item_id = old.id) then
    raise exception 'This film was hidden after a report, so it cannot be posted again.' using errcode = '42501';
  end if;
  perform ryagram_private.community_post_gate(me);
  t := btrim(coalesce(nullif(btrim(p_title), ''), fp.title)); s := nullif(btrim(p_summary), '');
  chk := ryagram_private.community_card_check(t, s, 80);
  if jsonb_array_length(chk -> 'problems') > 0 then
    raise exception 'This post cannot be shared as it is. The page shows what to change.' using errcode = '22023', detail = (chk -> 'problems')::text;
  end if;
  st := case when jsonb_array_length(chk -> 'review') > 0 then 'waiting_review' else 'public' end;
  if old.id is not null then
    update public.community_posts set title = t, summary = s, status = st, review = chk -> 'review', created_at = now(), status_at = now(), status_by = me, status_why = null
      where id = old.id returning id into pid;
  else
    insert into public.community_posts (owner_id, kind, title, summary, version_id, status, review)
      values (me, 'film', t, s, p_version, st, chk -> 'review') returning id into pid;
  end if;
  return jsonb_build_object('id', pid, 'status', st, 'review', chk -> 'review');
end $$;

create function public.my_community_post_withdraw(p_id text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid;
begin
  perform ryagram_private.require_active();
  me := ryagram_private.community_poster();
  update public.community_posts set status = 'withdrawn', status_at = now(), status_by = me, status_why = null
    where id = p_id and owner_id = me and status in ('public', 'waiting_review');
  if not found then
    raise exception 'No post of yours to take down with that id.' using errcode = 'PT404';
  end if;
  return jsonb_build_object('id', p_id, 'status', 'withdrawn');
end $$;

create function public.my_community_posts() returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare me uuid;
begin
  perform ryagram_private.require_active();
  me := ryagram_private.community_poster();
  return jsonb_build_object(
    'profile', (select jsonb_build_object('handle', handle, 'display_name', display_name, 'bio', bio, 'official', official) from public.community_profiles where owner_id = me),
    'posting_open', (select posts_open from ryagram_private.community_post_rules where id),
    'posts', coalesce((select jsonb_agg(jsonb_build_object('id', p.id, 'kind', p.kind, 'title', p.title, 'status', p.status, 'at', p.created_at,
                                                           'hidden', exists (select 1 from public.community_hidden h where h.item_kind = p.item_kind and h.item_id = p.id))
                                        order by p.created_at desc) from public.community_posts p where p.owner_id = me), '[]'::jsonb));
end $$;

-- ---------------------------------------------------------------------------------------------------- the public reads (signed out too)
-- plpgsql on purpose, as community_hidden_list(): a signed-in person passes the waiting gate (the literal line below), a visitor has no account to check.
create function public.community_feed(p_kind text default null, p_before timestamptz default null, p_limit int default 30) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
begin
  if auth.uid() is not null then
    perform ryagram_private.require_active();
  end if;
  return coalesce((select jsonb_agg(ryagram_private.community_card(s.x) order by (s.x).created_at desc, (s.x).id)
                     from (select x from public.community_posts x
                            where (p_kind is null or x.kind = p_kind) and (p_before is null or x.created_at < p_before) and ryagram_private.community_visible(x)
                            order by x.created_at desc, x.id limit least(greatest(coalesce(p_limit, 30), 1), 100)) s), '[]'::jsonb);
end $$;

create function public.community_profile(p_handle text) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare pr public.community_profiles;
begin
  if auth.uid() is not null then
    perform ryagram_private.require_active();
  end if;
  select * into pr from public.community_profiles where handle = lower(btrim(coalesce(p_handle, '')));
  if not found then
    return null;
  end if;
  return jsonb_build_object('handle', pr.handle, 'display_name', pr.display_name, 'bio', pr.bio, 'official', pr.official, 'since', pr.created_at,
    'posts', coalesce((select jsonb_agg(ryagram_private.community_card(p) order by p.created_at desc, p.id)
                         from public.community_posts p where p.owner_id = pr.owner_id and ryagram_private.community_visible(p)), '[]'::jsonb));
end $$;

-- the recipe file of a public recipe post ("Use this recipe"), or null
create function public.community_recipe(p_id text) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
begin
  if auth.uid() is not null then
    perform ryagram_private.require_active();
  end if;
  return (select p.listing -> 'recipe' from public.community_posts p where p.id = p_id and p.kind = 'recipe' and ryagram_private.community_visible(p));
end $$;

-- ---------------------------------------------------------------------------------------------------- Ryan's calls (an admin in the app)
create function public.admin_community_posts(p_status text default null, p_limit int default 200) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
begin
  perform ryagram_private.require_admin();
  return coalesce((select jsonb_agg(jsonb_build_object('id', p.id, 'kind', p.kind, 'item_kind', p.item_kind, 'owner_id', p.owner_id, 'handle', pr.handle,
                                                       'title', p.title, 'summary', p.summary, 'status', p.status, 'review', p.review, 'at', p.created_at,
                                                       'status_at', p.status_at, 'status_why', p.status_why, 'youtube_id', p.youtube_id, 'seed', p.seed_key is not null,
                                                       'hidden', exists (select 1 from public.community_hidden h where h.item_kind = p.item_kind and h.item_id = p.id))
                                    order by (p.status = 'waiting_review') desc, p.created_at desc)      -- waiting first, also under the limit (BUILDER 12-21)
                     from (select * from public.community_posts x where p_status is null or x.status = p_status
                           order by (x.status = 'waiting_review') desc, x.created_at desc limit least(greatest(coalesce(p_limit, 200), 1), 500)) p
                     left join public.community_profiles pr on pr.owner_id = p.owner_id), '[]'::jsonb);
end $$;

-- public: approve a post that waits for review, or show a post Ryan hid; hidden_by_admin: hide it (any time)
create function public.admin_community_post_set(p_id text, p_status text, p_why text default null) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid; p public.community_posts; w text; why text;
begin
  me := ryagram_private.require_admin();
  if p_status is null or p_status not in ('public', 'hidden_by_admin') then
    raise exception 'Decide public or hidden_by_admin.' using errcode = '22023';
  end if;
  select c.p_clean, c.p_problem into w, why from ryagram_private.beta_note_problem(p_why, 500) c;
  if why is not null then
    raise exception '%', why using errcode = '22023';
  end if;
  select * into p from public.community_posts where id = p_id for update;
  if not found then
    raise exception 'No post with that id.' using errcode = 'PT404';
  end if;
  if p.status = 'withdrawn' then
    raise exception 'Its owner took this post down; only they can post it again.' using errcode = '42501';
  end if;
  if p_status = 'public' and exists (select 1 from public.community_hidden h where h.item_kind = p.item_kind and h.item_id = p.id) then
    raise exception 'This post is hidden by a report or a copyright case: decide it there.' using errcode = '42501';
  end if;
  update public.community_posts set status = p_status, status_at = now(), status_by = me, status_why = w where id = p_id;
  return jsonb_build_object('id', p_id, 'status', p_status);
end $$;

create function public.admin_community_posting_set(p_open boolean) returns jsonb
language plpgsql security definer set search_path = '' as $$
begin
  perform ryagram_private.require_admin();
  if p_open is null then
    raise exception 'Say open (true) or closed (false).' using errcode = '22023';
  end if;
  update ryagram_private.community_post_rules set posts_open = p_open where id;
  return jsonb_build_object('posting_open', p_open);
end $$;

create function public.admin_community_blocked_name(p_name text, p_add boolean) returns jsonb
language plpgsql security definer set search_path = '' as $$
begin
  perform ryagram_private.require_admin();
  if p_name is null or char_length(btrim(p_name)) not between 1 and 120 or p_add is null then
    raise exception 'Give a name of 1 to 120 characters, and add (true) or remove (false).' using errcode = '22023';
  end if;
  if p_add then
    insert into ryagram_private.community_blocked_names (name) values (btrim(p_name)) on conflict do nothing;
  else
    delete from ryagram_private.community_blocked_names where name = btrim(p_name);
  end if;
  return jsonb_build_object('names', (select count(*) from ryagram_private.community_blocked_names));
end $$;

-- THE SEED (Ryan, from the admin screen; run again safely: an item already seeded is skipped). p_items: [{ "kind": "recipe", "key": "<id>", "listing": {...} } |
--   { "kind": "video", "key": "<youtube id>", "title", "summary", "credit" }]. The caller's account gets the official profile 'ryagram' when it has no profile.
--   A seed recipe passes the same listing check: a refused one stops the whole seed with nothing saved; one that needs review waits like any other.
create function public.admin_community_seed(p_items jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare me uuid; it jsonb; chk jsonb; st text; key text; added int := 0; skipped int := 0; waiting int := 0; r jsonb;
begin
  me := ryagram_private.require_admin();
  if jsonb_typeof(p_items) is distinct from 'array' or jsonb_array_length(p_items) not between 1 and 200 then
    raise exception 'The seed is a list of 1 to 200 items.' using errcode = '22023';
  end if;
  insert into public.community_profiles (owner_id, handle, display_name, bio, official)
    values (me, 'ryagram', 'Ryagram', 'Films and recipes made by Ryagram.', true) on conflict (owner_id) do nothing;
  for it in select * from jsonb_array_elements(p_items) loop
    key := (it ->> 'kind') || ':' || coalesce(it ->> 'key', '');
    if key !~ '^(recipe|video):[A-Za-z0-9_-]{1,64}$' then
      raise exception 'A seed item needs kind recipe or video and a plain key: %', key using errcode = '22023';
    end if;
    if it ->> 'kind' = 'video' and (it ->> 'key') !~ '^[A-Za-z0-9_-]{11}$' then        -- BUILDER 12-21: a sentence, not the table's check
      raise exception 'Seed video % needs the 11-character YouTube id as its key.', key using errcode = '22023';
    end if;
    if exists (select 1 from public.community_posts where seed_key = key) then
      skipped := skipped + 1;
      continue;
    end if;
    if it ->> 'kind' = 'recipe' then
      chk := ryagram_private.community_listing_check(it -> 'listing');
      if chk ->> 'status' = 'refused' then
        raise exception 'Seed recipe % is refused by the listing check. Nothing was seeded.', key using errcode = '22023', detail = (chk -> 'problems')::text;
      end if;
      st := case when chk ->> 'status' = 'needs_review' then 'waiting_review' else 'public' end;
      -- clock_timestamp, not now(): one seed is one transaction, and equal times would let the feed's "Load more" (p_before) skip posts (BUILDER 12-21)
      insert into public.community_posts (owner_id, kind, title, summary, listing, licence, status, review, seed_key, created_at, status_at)
        values (me, 'recipe', btrim(it #>> '{listing,title}'), btrim(it #>> '{listing,summary}'), it -> 'listing', it #>> '{listing,licence,id}', st, chk -> 'review', key,
                clock_timestamp(), clock_timestamp());
    else
      r := ryagram_private.community_card_check(it ->> 'title', nullif(btrim(it ->> 'summary'), ''), 80);
      if jsonb_array_length(r -> 'problems') > 0 then
        raise exception 'Seed video % is refused by the card check. Nothing was seeded.', key using errcode = '22023', detail = (r -> 'problems')::text;
      end if;
      st := 'public';                                                       -- Ryagram's own video: Ryan is the reviewer
      insert into public.community_posts (owner_id, kind, title, summary, youtube_id, credit, status, review, seed_key, created_at, status_at)
        values (me, 'video', btrim(it ->> 'title'), nullif(btrim(it ->> 'summary'), ''), it ->> 'key', nullif(btrim(it ->> 'credit'), ''), st, r -> 'review', key,
                clock_timestamp(), clock_timestamp());
    end if;
    added := added + 1;
    waiting := waiting + (st = 'waiting_review')::int;
  end loop;
  return jsonb_build_object('added', added, 'skipped', skipped, 'waiting_review', waiting);
end $$;

-- ---------------------------------------------------------------------------------------------------- grants
revoke execute on function ryagram_private.community_text_check(text, text, boolean), ryagram_private.community_fold(text),
  ryagram_private.community_strings(jsonb, text), ryagram_private.community_card_check(text, text, int), ryagram_private.community_listing_check(jsonb),
  ryagram_private.community_poster(), ryagram_private.community_visible(public.community_posts), ryagram_private.community_card(public.community_posts),
  ryagram_private.community_post_gate(uuid) from public, anon, authenticated, service_role;
revoke execute on function public.my_community_profile_set(text, text, text), public.my_community_post_recipe(jsonb, boolean),
  public.my_community_post_film(uuid, text, text), public.my_community_post_withdraw(text), public.my_community_posts(),
  public.community_feed(text, timestamptz, int), public.community_profile(text), public.community_recipe(text),
  public.admin_community_posts(text, int), public.admin_community_post_set(text, text, text), public.admin_community_posting_set(boolean),
  public.admin_community_blocked_name(text, boolean), public.admin_community_seed(jsonb) from public, anon, authenticated, service_role;
grant execute on function public.my_community_profile_set(text, text, text), public.my_community_post_recipe(jsonb, boolean),
  public.my_community_post_film(uuid, text, text), public.my_community_post_withdraw(text), public.my_community_posts(),
  public.admin_community_posts(text, int), public.admin_community_post_set(text, text, text), public.admin_community_posting_set(boolean),
  public.admin_community_blocked_name(text, boolean), public.admin_community_seed(jsonb) to authenticated;
grant execute on function public.community_feed(text, timestamptz, int), public.community_profile(text), public.community_recipe(text) to anon, authenticated;
do $$
begin
  if exists (select 1 from pg_roles where rolname = 'connect_runner') then        -- a connected AI never posts or decides
    revoke execute on function public.my_community_profile_set(text, text, text), public.my_community_post_recipe(jsonb, boolean),
      public.my_community_post_film(uuid, text, text), public.my_community_post_withdraw(text), public.my_community_posts(),
      public.admin_community_posts(text, int), public.admin_community_post_set(text, text, text), public.admin_community_posting_set(boolean),
      public.admin_community_blocked_name(text, boolean), public.admin_community_seed(jsonb) from connect_runner;
  end if;
end $$;
do $$
begin
  if exists (select 1 from pg_roles where rolname = 'connect_runner') then        -- ... but it reads the public feed and a public profile, as any visitor does (Ryan 12-21): these two only
    grant execute on function public.community_feed(text, timestamptz, int), public.community_profile(text) to connect_runner;
  end if;
end $$;

select ryagram_private.gate_apply();                       -- every migration after the gate ends with this line (a test fails otherwise)

commit;
