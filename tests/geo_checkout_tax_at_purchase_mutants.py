"""Must-fail proof for the 12-03 checkout tax (migration 20261203000100 and its rollback, live step 72b PART 3): each mutant breaks ONE thing in a scratch copy and
supabase/tests/test_checkout_tax_at_purchase.py must then FAIL. A baseline run on the unbroken copy must PASS first, and every mutant's text must occur EXACTLY once.
GEO 2026-12-03. One runner at a time, alone (it starts a Postgres per run: post START and STOPPED, one local Postgres at a time). Run from the repo root with TEMP on D: and the pgvenv python:
    pgvenv/Scripts/python tests/geo_checkout_tax_at_purchase_mutants.py
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRATCH = Path(os.environ.get("TEMP", ".")) / "mut-taxatbuy"
M = "supabase/migrations/20261203000100_checkout_tax_at_purchase.sql"
RB = "supabase/rollbacks/20261203000100_checkout_tax_at_purchase_rollback.sql"
X = "supabase/live-steps/72b_checkout_tax_answers_export.sql"

MUTANTS = [
    ("personal use is taxed", M, "if v_taxable and p_use = 'business' and c = 'US' and s = 'OH' then", "if v_taxable and c = 'US' and s = 'OH' then"),
    ("business outside Ohio is taxed", M, "if v_taxable and p_use = 'business' and c = 'US' and s = 'OH' then", "if v_taxable and p_use = 'business' and c = 'US' then"),
    ("a credit pack is not taxed at purchase", M, "when 'payment' then st.credits_taxable", "when 'payment' then false"),
    ("plans ignore their own setting", M, "else coalesce(st.subscriptions_taxable, st.credits_taxable) end", "else st.credits_taxable end"),
    ("plans do not follow credits when their setting is empty", M, "else coalesce(st.subscriptions_taxable, st.credits_taxable) end", "else coalesce(st.subscriptions_taxable, true) end"),
    ("an inactive rate is used", M, "     where o.county = k and r.active;", "     where o.county = k;"),
    ("a taxable answer with no rate is sold untaxed", M, "    if v_txr is null or v_cents is null then", "    if false then"),
    ("the tax is truncated, not rounded", M, "v_tax := round(v_cents * v_percent / 100)::int;", "v_tax := trunc(v_cents * v_percent / 100)::int;"),
    ("a future price is used", M, "where cp.code = p_price_code and cp.effective_from <= now() order by", "where cp.code = p_price_code order by"),
    ("an Ohio business answer needs no county", M, "    if k = '' then return bad::jsonb || '{\"code\": \"county_required\", \"error\": \"Choose the Ohio county where you will use Ryagram.\"}'; end if;\n", ""),
    ("an unknown county is accepted", M, "    if not found then return bad::jsonb || '{\"code\": \"county_unknown\", \"error\": \"We could not find that Ohio county.\"}'; end if;\n", ""),
    ("a price not on sale is recorded", M, "  if v_mode is null then return bad::jsonb", "  if false then return bad::jsonb"),
    ("an unknown person is recorded", M, "if p_owner is null or not exists (select 1 from auth.users where id = p_owner) then", "if p_owner is null then"),
    ("a row can be changed", M, "before update or delete on public.checkout_tax_answers", "before delete on public.checkout_tax_answers"),
    ("the record can be emptied with truncate", M, "create trigger checkout_tax_answers_no_truncate before truncate on public.checkout_tax_answers for each statement execute function ryagram_private.checkout_tax_answers_frozen();\n", ""),
    ("the record is open to the service role", M, "revoke all on public.checkout_tax_answers from anon, authenticated, service_role;", "revoke all on public.checkout_tax_answers from anon, authenticated;"),
    ("a signed-in person may call the recording function", M, "revoke execute on function public.record_checkout_tax_answer(uuid, text, text, text, text, text) from public, anon, authenticated;", "revoke execute on function public.record_checkout_tax_answer(uuid, text, text, text, text, text) from public, anon;"),
    ("the settings row may hold another timing", M, "check (timing = 'at_purchase')", "check (timing in ('at_purchase', 'at_use'))"),
    ("the settings table is open to the API", M, "revoke all on public.tax_settings from anon, authenticated, service_role;", ""),
    ("the pre-fill keeps the first answer", M, "    on conflict (owner_id) do update set use = excluded.use, country = excluded.country, state = excluded.state,\n      zip = case when excluded.state = 'OH' then public.account_tax_profile.zip end, county = excluded.county, answered_at = now();", "    on conflict (owner_id) do nothing;"),
    ("the context keeps 000900's plan-only tax keys", M, "if to_regclass('public.stripe_settings') is not null and to_regclass('public.stripe_prices') is not null then", "if false then"),
    ("the rollback leaves the record behind", RB, "drop table if exists public.checkout_tax_answers;", ""),
    ("the rollback does not put 000900's context back", RB, "if to_regclass('public.stripe_settings') is not null and to_regclass('public.stripe_prices') is not null then", "if false then"),
    ("72b PART 3 leaves out the tax amount", X, "rate_code, percent, price_cents, tax_cents, answered_at\n  from public.checkout_tax_answers", "rate_code, percent, price_cents, answered_at\n  from public.checkout_tax_answers"),
]


def fresh():
    shutil.rmtree(SCRATCH, ignore_errors=True)
    shutil.copytree(ROOT / "supabase", SCRATCH / "supabase", ignore=shutil.ignore_patterns("__pycache__"))


def run():
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, "-B", "-m", "unittest", "supabase/tests/test_checkout_tax_at_purchase.py"], cwd=SCRATCH, capture_output=True, text=True, env=env, timeout=900)
    return r.returncode, (r.stdout + r.stderr)[-600:]


fresh()
rc, tail = run()
if rc:
    print("BASELINE FAILS (nothing proved)\n" + tail)
    shutil.rmtree(SCRATCH, ignore_errors=True)
    sys.exit(2)
print("baseline passes", flush=True)
missed = 0
for name, rel, old, new in MUTANTS:
    fresh()
    p = SCRATCH / rel
    t = p.read_text(encoding="utf-8").replace("\r\n", "\n")
    n = t.count(old)
    if n != 1:
        print(f"BROKEN MUTANT (text found {n} times, need 1): {name}", flush=True)
        missed += 1
        continue
    p.write_text(t.replace(old, new), encoding="utf-8")
    rc, _ = run()
    print(("caught  " if rc else "MISSED  ") + name, flush=True)
    missed += 0 if rc else 1
shutil.rmtree(SCRATCH, ignore_errors=True)
print(f"{missed} mutant(s) not caught" if missed else f"all {len(MUTANTS)} mutants caught")
sys.exit(1 if missed else 0)
