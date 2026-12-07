-- AFTER 20261203000200_order_link_origin.sql (the delivery link's origin from a settings row): one SELECT, read-only, changes nothing. Every ok must be true.
-- Run it on the same project right after the migration. Before the migration the column checks answer false, never an error. Every column is named.
-- It reads only the catalog and the settings row: no order, no delivery and no person's data.
select 'ops_settings has the column site_origin, text, not null, default https://ryagram.com' as check_name,
       coalesce((select c.data_type = 'text' and c.is_nullable = 'NO' and c.column_default = '''https://ryagram.com''::text'
                 from information_schema.columns c where c.table_schema = 'public' and c.table_name = 'ops_settings' and c.column_name = 'site_origin'), false) as ok
union all select 'the settings row says https://ryagram.com (delivery links go there; uselai.com is being shut down)',
       coalesce((select to_jsonb(s) ->> 'site_origin' = 'https://ryagram.com' from public.ops_settings s where s.id), false)
union all select 'order_status builds the link from site_origin, falls back to https://ryagram.com, and no longer names uselai.com',
       coalesce((select position('st.site_origin' in pg_get_functiondef(p.oid)) > 0 and position('''https://uselai.com/app/#/delivery/''' in pg_get_functiondef(p.oid)) = 0
                        and position('''https://ryagram.com'') || ''/app/#/delivery/''' in pg_get_functiondef(p.oid)) > 0 and position('uselai' in pg_get_functiondef(p.oid)) = 0
                 from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'ryagram_private' and p.proname = 'order_status'), false)
union all select 'order_status is still one function, security definer, stable, with an empty search_path',
       coalesce((select count(*) = 1 and bool_and(p.prosecdef) and bool_and(p.provolatile = 's') and bool_and(p.proconfig = array['search_path=""'])
                 from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'ryagram_private' and p.proname = 'order_status'), false)
union all select 'no API role can call order_status directly (only through render_order_status)',
       not exists (select 1 from pg_proc p join pg_namespace n on n.oid = p.pronamespace, unnest(array['anon', 'authenticated', 'service_role', 'connect_runner']) r(role)
                   where n.nspname = 'ryagram_private' and p.proname = 'order_status' and has_function_privilege(r.role, p.oid, 'execute'))
union all select 'the ops_settings table is still closed to every API role',
       not (has_table_privilege('anon', 'public.ops_settings', 'select, insert, update, delete') or has_table_privilege('authenticated', 'public.ops_settings', 'select, insert, update, delete')
            or has_table_privilege('service_role', 'public.ops_settings', 'select, insert, update, delete') or has_table_privilege('connect_runner', 'public.ops_settings', 'select, insert, update, delete'))
union all select 'the settings refuse a value that is not a bare https origin (the check constraint is there)',
       exists (select 1 from pg_constraint k join pg_class c on c.oid = k.conrelid where c.relname = 'ops_settings' and k.contype = 'c' and pg_get_constraintdef(k.oid) like '%site_origin%https%');
