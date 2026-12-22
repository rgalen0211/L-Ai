-- UNDO of 20261221000100_community_posts.sql (DRAFT by CC1 2026-12-21 for BUILDER). Refuses while a person (not the seed) has a profile or a post: undoing
-- would delete their work. Then: close posting (admin_community_posting_set(false)) or hide posts instead. The seed's own posts and profile go with the tables.
begin;

do $do$
begin
  if to_regclass('public.community_posts') is not null
     and (exists (select 1 from public.community_posts where seed_key is null) or exists (select 1 from public.community_profiles where not official)) then
    raise exception 'People have made Community profiles or posts: undoing would delete them. Close posting or hide posts instead. Nothing was changed.';
  end if;
  if exists (select 1 from pg_roles where rolname = 'connect_runner')                 -- the connector's two public reads
     and to_regprocedure('public.community_feed(text,timestamptz,int)') is not null and to_regprocedure('public.community_profile(text)') is not null then
    revoke execute on function public.community_feed(text, timestamptz, int), public.community_profile(text) from connect_runner;
  end if;
end $do$;

drop function if exists public.admin_community_seed(jsonb);
drop function if exists public.admin_community_blocked_name(text, boolean);
drop function if exists public.admin_community_posting_set(boolean);
drop function if exists public.admin_community_post_set(text, text, text);
drop function if exists public.admin_community_posts(text, int);
drop function if exists public.community_recipe(text);
drop function if exists public.community_profile(text);
drop function if exists public.community_feed(text, timestamptz, int);
drop function if exists public.my_community_posts();
drop function if exists public.my_community_post_withdraw(text);
drop function if exists public.my_community_post_film(uuid, text, text);
drop function if exists public.my_community_post_recipe(jsonb, boolean);
drop function if exists public.my_community_profile_set(text, text, text);
drop function if exists ryagram_private.community_post_gate(uuid);
drop function if exists ryagram_private.community_card(public.community_posts);
drop function if exists ryagram_private.community_visible(public.community_posts);
drop function if exists ryagram_private.community_poster();
drop function if exists ryagram_private.community_listing_check(jsonb);
drop function if exists ryagram_private.community_card_check(text, text, int);
drop function if exists ryagram_private.community_strings(jsonb, text);
drop function if exists ryagram_private.community_fold(text);
drop function if exists ryagram_private.community_text_check(text, text, boolean);
drop table if exists public.community_posts;
drop table if exists public.community_profiles;
drop table if exists ryagram_private.community_blocked_names;
drop table if exists ryagram_private.community_post_rules;

commit;
