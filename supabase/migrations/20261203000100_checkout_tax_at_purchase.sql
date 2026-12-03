-- CHECKOUT TAX AT PURCHASE: THE OHIO DEPARTMENT'S 12-03 CORRECTION (GEO 2026-12-03, on Ryan's note recorded in proposals/RYAN-APPROVALS.md and proposals/GEO-OHIO-TAX-SWITCH-1124.md, CURRENT section).
-- NOT APPLIED. Payments stay OFF; this ships only when Ryan opens buying, after his vendor's license and the lawyer packet. It sits on top of 20261123000900 (CONNECT) and changes its rule:
--   OLD (11-24): only a monthly plan was taxed at checkout; credit packs were to be taxed when the credits are used (that part was never built).
--   NEW (12-03): tax is due when credits are BOUGHT; only for use in business; sourced to where the customer uses the service; the checkout's business/personal question establishes the use, and a record of each answer is kept.
-- WHAT:
-- (1) public.tax_settings, one row: timing = 'at_purchase' (the only value allowed: there is no tax-at-use path anywhere), credits_taxable (true), subscriptions_taxable (NULL = the same as credits; Ryan: build assuming the $24 plan works
--     like credits, but keep it a separate setting until the Department confirms).
-- (2) public.checkout_tax_answers: ONE ROW PER CHECKOUT, written once and never changed: who, business or personal, the place of use given (country, state, Ohio county), the price, its mode, the rate used, the price and tax in cents, when.
--     A trigger refuses every UPDATE and DELETE (and TRUNCATE) for every role, the owner included; no API role can read or write the table at all.
-- (3) public.record_checkout_tax_answer(...): the service role's one way in. It checks the answer, decides the tax by the rule below, writes the row and returns its id (the order link Stripe's metadata carries) with the rate.
--     It also refreshes account_tax_profile with the same answer, ONLY to pre-fill the question next time; the record is the answers table.
--     THE RULE: Ohio tax only when use = business AND country = US AND state = OH AND the price's kind is taxable in tax_settings; the rate is the chosen COUNTY's (never a ZIP's).
--     A taxable answer whose county has no active rate with a Stripe id is REFUSED (code tax_not_ready, nothing written): nothing is ever sold untaxed by mistake.
--     tax_cents = round(price_cents * percent / 100), half away from zero: what an exclusive Stripe Tax Rate adds to one line.
-- (4) stripe_checkout_context goes back to its keys before 000900 (the plan-only tax keys are gone: stripe-checkout now reads the tax from (3)).
-- UNDO: rollbacks/20261203000100_checkout_tax_at_purchase_rollback.sql (puts 000900's context back; drops the function and both tables, so EXPORT the answers first with live step 72b).
begin;

create table public.tax_settings (
  id boolean primary key default true check (id),
  timing text not null default 'at_purchase' check (timing = 'at_purchase'),
  credits_taxable boolean not null default true,
  subscriptions_taxable boolean,                                          -- NULL = the same as credits_taxable (Ryan 12-03: its own setting)
  updated_at timestamptz not null default now()
);
insert into public.tax_settings (id) values (true);
alter table public.tax_settings enable row level security;
revoke all on public.tax_settings from anon, authenticated, service_role;

create table public.checkout_tax_answers (
  id bigint generated always as identity primary key,
  owner_id uuid not null references auth.users (id),                      -- no cascade: a tax record outlives a deleted account
  use text not null check (use in ('business', 'personal')),
  country text not null check (country ~ '^[A-Z]{2}$'),
  state text check (state ~ '^[A-Z]{2}$'),
  county text check (county = btrim(county) and county <> ''),
  price_code text not null check (price_code ~ '^(pack|sub)_[a-z]+$'),
  mode text not null check (mode in ('payment', 'subscription')),
  rate_code text,
  percent numeric(6, 4) check (percent >= 0 and percent <= 20),
  price_cents int check (price_cents >= 0),
  tax_cents int not null check (tax_cents >= 0),
  answered_at timestamptz not null default now(),
  check (country <> 'US' or state is not null),
  check (state is not distinct from 'OH' or county is null),
  check ((rate_code is null) = (percent is null)),
  check (rate_code is not null or tax_cents = 0)
);
alter table public.checkout_tax_answers enable row level security;
revoke all on public.checkout_tax_answers from anon, authenticated, service_role;

create function ryagram_private.checkout_tax_answers_frozen() returns trigger
language plpgsql set search_path = '' as $$
begin
  raise exception 'checkout_tax_answers is a record: a row is never changed or removed (export first, then use the migration rollback)' using errcode = '42501';
end $$;
create trigger checkout_tax_answers_no_update before update or delete on public.checkout_tax_answers for each row execute function ryagram_private.checkout_tax_answers_frozen();
create trigger checkout_tax_answers_no_truncate before truncate on public.checkout_tax_answers for each statement execute function ryagram_private.checkout_tax_answers_frozen();
revoke execute on function ryagram_private.checkout_tax_answers_frozen() from public, anon, authenticated, service_role;

-- Answers that do not pass come back as {ok: false, code, error} (nothing is written); a good one as {ok: true, answer_id, tax_rate_id, county, percent, tax_cents}.
create function public.record_checkout_tax_answer(p_owner uuid, p_price_code text, p_use text, p_country text, p_state text default null, p_county text default null) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  c text := upper(btrim(coalesce(p_country, ''))); s text := upper(btrim(coalesce(p_state, ''))); k text := btrim(coalesce(p_county, ''));
  v_mode text; v_cents int; v_taxable boolean; st public.tax_settings%rowtype;
  v_rate_code text; v_percent numeric; v_txr text; v_tax int := 0; v_id bigint;
  bad constant text := '{"ok": false}';
begin
  if p_owner is null or not exists (select 1 from auth.users where id = p_owner) then return bad::jsonb || '{"code": "owner_unknown", "error": "Sign in first."}'; end if;
  select sp.mode into v_mode from public.stripe_prices sp where sp.price_code = p_price_code and sp.active;
  if v_mode is null then return bad::jsonb || '{"code": "price_unknown", "error": "That isn''t on sale."}'; end if;
  if p_use is distinct from 'business' and p_use is distinct from 'personal' then return bad::jsonb || '{"code": "use_invalid", "error": "Choose business or personal use."}'; end if;
  if c !~ '^[A-Z]{2}$' then return bad::jsonb || '{"code": "country_invalid", "error": "Choose the country where you will use Ryagram."}'; end if;
  if c = 'US' then
    if s !~ '^[A-Z]{2}$' then return bad::jsonb || '{"code": "state_required", "error": "Choose the state where you will use Ryagram."}'; end if;
  else
    s := '';
  end if;
  if s = 'OH' and p_use = 'business' then                                 -- the county sets the rate: required, and spelled as the rate table spells it
    if k = '' then return bad::jsonb || '{"code": "county_required", "error": "Choose the Ohio county where you will use Ryagram."}'; end if;
    select o.county into k from public.ohio_county_rate o where lower(o.county) = lower(k);
    if not found then return bad::jsonb || '{"code": "county_unknown", "error": "We could not find that Ohio county."}'; end if;
  else
    k := '';                                                              -- personal use, or outside Ohio: never taxed here, so no county is kept
  end if;

  select * into st from public.tax_settings where id;
  if st.id is null or st.timing is distinct from 'at_purchase' then return bad::jsonb || '{"code": "tax_not_ready", "error": "Tax isn''t set up yet. Please try again later."}'; end if;
  v_taxable := case v_mode when 'payment' then st.credits_taxable else coalesce(st.subscriptions_taxable, st.credits_taxable) end;
  select cp.price_cents into v_cents from public.credit_prices cp
   where cp.code = p_price_code and cp.effective_from <= now() order by cp.effective_from desc limit 1;

  if v_taxable and p_use = 'business' and c = 'US' and s = 'OH' then
    select r.code, r.percent, r.stripe_tax_rate_id into v_rate_code, v_percent, v_txr
      from public.ohio_county_rate o join public.tax_rates r on r.code = o.rate_code
     where o.county = k and r.active;
    if v_txr is null or v_cents is null then                              -- no rate to give (or no price to tax): refuse, never sell untaxed
      return bad::jsonb || '{"code": "tax_not_ready", "error": "Tax for your area isn''t set up yet. Please try again later."}';
    end if;
    v_tax := round(v_cents * v_percent / 100)::int;
  else
    v_rate_code := null; v_percent := null; v_txr := null;
  end if;

  insert into public.checkout_tax_answers (owner_id, use, country, state, county, price_code, mode, rate_code, percent, price_cents, tax_cents)
    values (p_owner, p_use, c, nullif(s, ''), nullif(k, ''), p_price_code, v_mode, v_rate_code, v_percent, v_cents, v_tax)
    returning id into v_id;
  insert into public.account_tax_profile (owner_id, use, country, state, zip, county, answered_at)        -- the pre-fill only
    values (p_owner, p_use, c, nullif(s, ''), null, nullif(k, ''), now())
    on conflict (owner_id) do update set use = excluded.use, country = excluded.country, state = excluded.state,
      zip = case when excluded.state = 'OH' then public.account_tax_profile.zip end, county = excluded.county, answered_at = now();
  return jsonb_build_object('ok', true, 'answer_id', v_id, 'tax_rate_id', v_txr, 'county', nullif(k, ''), 'percent', v_percent, 'tax_cents', v_tax);
end $$;
revoke execute on function public.record_checkout_tax_answer(uuid, text, text, text, text, text) from public, anon, authenticated;
grant execute on function public.record_checkout_tax_answer(uuid, text, text, text, text, text) to service_role;

-- The checkout's context without the plan-only tax keys of 000900 (same guard as 000900: only where the phase-2b Stripe tables exist).
do $g$ begin
if to_regclass('public.stripe_settings') is not null and to_regclass('public.stripe_prices') is not null then
execute $f$
create or replace function public.stripe_checkout_context(p_owner uuid, p_price_code text)
returns jsonb
language sql stable security definer set search_path = '' as $body$
  select jsonb_build_object(
    'stripe_price_id', (select stripe_price_id from public.stripe_prices where price_code = p_price_code and active),
    'mode', (select mode from public.stripe_prices where price_code = p_price_code and active),
    'customer_id', (select customer_id from public.stripe_customers where owner_id = p_owner),
    'email', (select email from auth.users where id = p_owner),
    'has_plan', exists (select 1 from public.stripe_subscriptions where owner_id = p_owner
                          and status in ('incomplete', 'trialing', 'active', 'past_due', 'unpaid')),
    'live_ok', (select live_ok from public.stripe_settings where id),
    'buying_open', coalesce((select buying_open from public.stripe_settings where id), false),
    'is_admin', exists (select 1 from public.app_admins a where a.user_id = p_owner))
$body$;
$f$;
end if;
end $g$;

select ryagram_private.gate_apply();                       -- every migration after the gate ends with this line (a test fails otherwise)

commit;
