-- ROLLBACK of 20261203000100_checkout_tax_at_purchase.sql (GEO 2026-12-03). EXPORT FIRST: live step 72b PART 3 saves every checkout tax answer; this file DROPS that record.
-- Puts back exactly what 20261123000900 left: its stripe_checkout_context (copied byte for byte from that file, the same guard), and removes the settings row, the answers table, its guard trigger and the recording function.
-- account_tax_profile and the rate tables are 000900's and stay (their own rollback removes them).
begin;

drop function if exists public.record_checkout_tax_answer(uuid, text, text, text, text, text);
drop table if exists public.checkout_tax_answers;                  -- its two triggers go with it (a dropped table runs no row trigger)
drop function if exists ryagram_private.checkout_tax_answers_frozen();
drop table if exists public.tax_settings;

-- 000900's context, as that migration defines it:
do $g$ begin
if to_regclass('public.stripe_settings') is not null and to_regclass('public.stripe_prices') is not null then
execute $f$
create or replace function public.stripe_checkout_context(p_owner uuid, p_price_code text)
returns jsonb
language plpgsql stable security definer set search_path = '' as $body$
declare prof public.account_tax_profile%rowtype; v_mode text; v_county text; v_rate text; v_unknown boolean := false;
begin
  select * into prof from public.account_tax_profile where owner_id = p_owner;
  select s.mode into v_mode from public.stripe_prices s where s.price_code = p_price_code and s.active;
  if found and prof.owner_id is not null and v_mode = 'subscription' and prof.use = 'business' and prof.country = 'US' and prof.state = 'OH' then
    v_county := prof.county;                                  -- the customer's own county, as they chose it (never worked out from the ZIP)
    if v_county is not null then
      select r.stripe_tax_rate_id into v_rate from public.ohio_county_rate c join public.tax_rates r on r.code = c.rate_code
       where c.county = v_county and r.active;
    end if;
    v_unknown := v_rate is null;                              -- a business plan in Ohio with no rate to give is NEVER sold untaxed
  end if;
  return jsonb_build_object(
    'stripe_price_id', (select stripe_price_id from public.stripe_prices where price_code = p_price_code and active),
    'mode', (select mode from public.stripe_prices where price_code = p_price_code and active),
    'customer_id', (select customer_id from public.stripe_customers where owner_id = p_owner),
    'email', (select email from auth.users where id = p_owner),
    'has_plan', exists (select 1 from public.stripe_subscriptions where owner_id = p_owner
                          and status in ('incomplete', 'trialing', 'active', 'past_due', 'unpaid')),
    'live_ok', (select live_ok from public.stripe_settings where id),
    'buying_open', coalesce((select buying_open from public.stripe_settings where id), false),
    'is_admin', exists (select 1 from public.app_admins a where a.user_id = p_owner),
    'tax_profile', case when prof.owner_id is null then null else jsonb_build_object('use', prof.use, 'country', prof.country, 'state', prof.state, 'zip', prof.zip, 'county', prof.county) end,
    'tax_rate_id', v_rate,
    'tax_county', v_county,
    'tax_unknown', v_unknown);
end $body$;
$f$;
end if;
end $g$;

select ryagram_private.gate_apply();

commit;
