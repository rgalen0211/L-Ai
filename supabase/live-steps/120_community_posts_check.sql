-- AFTER-CHECK for 20261221000100_community_posts.sql (read-only). One row, one column: took = true after the file, false before it or after its undo.
-- Also says whether posting is open (it must be false until Ryan opens it after the DMCA agent is registered).
select case when to_regclass('public.community_posts') is null or to_regclass('public.community_profiles') is null
              or to_regprocedure('public.admin_community_seed(jsonb)') is null or to_regprocedure('public.community_feed(text,timestamp with time zone,integer)') is null
              or to_regprocedure('public.my_community_post_recipe(jsonb,boolean)') is null then false
            else has_function_privilege('anon', 'public.community_feed(text,timestamp with time zone,integer)', 'execute')
             and not has_function_privilege('anon', 'public.my_community_post_recipe(jsonb,boolean)', 'execute')
             and has_function_privilege('authenticated', 'public.my_community_post_recipe(jsonb,boolean)', 'execute')
             and not has_table_privilege('anon', 'public.community_posts', 'select')
             and not has_table_privilege('authenticated', 'public.community_posts', 'select')
             and (select c.relrowsecurity from pg_class c where c.oid = to_regclass('public.community_posts'))
             and (select count(*) from pg_proc p join pg_namespace n on n.oid = p.pronamespace
                   where n.nspname = 'public' and p.proname in ('my_community_profile_set', 'my_community_post_recipe', 'my_community_post_film', 'my_community_post_withdraw',
                         'my_community_posts', 'community_feed', 'community_profile', 'community_recipe', 'admin_community_posts', 'admin_community_post_set',
                         'admin_community_posting_set', 'admin_community_blocked_name', 'admin_community_seed')) = 13
       end as took;
