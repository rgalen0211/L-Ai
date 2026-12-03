// The checkout question (WEB 12-03, the page half of the Ohio tax correction): a REQUIRED business-or-personal question before every pack and plan checkout.
// The words are compared with the paper Ryan answers (proposals/WEB-CHECKOUT-BUSINESS-QUESTION-WORDS-1203.md, a copy of its numbered lines is pinned here so a change of words is one edit in
// assets/app-credits.js plus the same line here); the request shape is the server's (supabase/functions/stripe-checkout/checkout.ts); the real data layer runs against the mock backend.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const read = p => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const { createFakeClient } = require('./fake-supabase.js');
const load = f => { const window = {}; vm.runInNewContext(read(`assets/${f}`), { window }); return window; };
const C = load('app-credits.js').ryagramCredits;
const lib = read('assets/app-library.js');
const plain = v => JSON.parse(JSON.stringify(v));

// The paper's 16 numbered words, verbatim (curly apostrophe as written).
const PAPER = ['Before you buy', 'Who is this purchase for?', 'My business', 'Me, for personal use', 'Where will you use Ryagram?', 'Country', 'State', 'ZIP code', 'County', 'Choose your county',
  'Continue to payment', 'Back', 'Please choose one to continue.', 'We keep a record of your answer with your purchase.', 'Couldn\u2019t save your answer just now. Try again.', 'Buying is not available just now. Try again later.'];

test('WORDS: the 16 words equal the paper, numbered 1 to 16, and are the only place the question words live', () => {
  assert.deepEqual(Object.keys(C.CHECKOUT_QUESTION_WORDS).map(Number), PAPER.map((_, i) => i + 1));
  PAPER.forEach((w, i) => assert.equal(C.CHECKOUT_QUESTION_WORDS[i + 1], w, `word ${i + 1}`));
  for (const w of PAPER) assert.equal(lib.includes(`'${w}'`), false, `the library does not type "${w}" itself`);
  const paper = 'C:/Users/Ryan/Ryagram-logs/proposals/WEB-CHECKOUT-BUSINESS-QUESTION-WORDS-1203.md';
  if (fs.existsSync(paper)) {                                                                   // present on Ryan's PC only: the numbered lines of the paper itself
    const lines = fs.readFileSync(paper, 'utf8').split(/\r?\n## /).find(s => s.startsWith('Words')).split(/\r?\n/).map(l => /^(\d+)\. (.+)$/.exec(l)).filter(Boolean).map(m => [Number(m[1]), m[2]]).filter(([n]) => n >= 1 && n <= 16);
    assert.deepEqual(lines.map(l => l[1]), PAPER);
  }
});

test('ANSWER: nothing is answered -> nothing to send; US needs a state; an Ohio business needs a county; the shape is the server\u2019s', () => {
  assert.deepEqual(plain(C.checkoutAnswer({})), { missing: ['use', 'country'] });
  assert.deepEqual(plain(C.checkoutAnswer(null)), { missing: ['use', 'country'] });
  assert.deepEqual(plain(C.checkoutAnswer({ country: 'US', state: 'OH', county: 'Franklin' })), { missing: ['use'] });
  assert.deepEqual(plain(C.checkoutAnswer({ use: 'business' })), { missing: ['country'] });
  assert.deepEqual(plain(C.checkoutAnswer({ use: 'business', country: 'US' })), { missing: ['state'] });
  assert.deepEqual(plain(C.checkoutAnswer({ use: 'business', country: 'US', state: 'OH' })), { missing: ['county'] });
  assert.deepEqual(plain(C.checkoutAnswer({ use: 'business', country: 'US', state: 'OH', county: '  ' })), { missing: ['county'] });
  assert.deepEqual(plain(C.checkoutAnswer({ use: 'maybe', country: 'US', state: 'TX' })), { missing: ['use'] });
  assert.deepEqual(plain(C.checkoutAnswer({ use: 'business', country: 'US', state: 'OH', county: 'Franklin' })), { answer: { use: 'business', country: 'US', state: 'OH', county: 'Franklin' } });
  assert.deepEqual(plain(C.checkoutAnswer({ use: 'business', country: 'us', state: 'tx', county: 'Franklin' })), { answer: { use: 'business', country: 'US', state: 'TX' } }, 'county only for Ohio');
  assert.deepEqual(plain(C.checkoutAnswer({ use: 'business', country: 'CA', state: 'OH', county: 'Franklin' })), { answer: { use: 'business', country: 'CA' } }, 'state only for the US');
});

test('ANSWER: personal NEVER sends a county, even from Ohio with a county filled in; Ohio personal needs no county', () => {
  assert.deepEqual(plain(C.checkoutAnswer({ use: 'personal', country: 'US', state: 'OH', county: 'Franklin' })), { answer: { use: 'personal', country: 'US', state: 'OH' } });
  assert.deepEqual(plain(C.checkoutAnswer({ use: 'personal', country: 'US', state: 'OH' })), { answer: { use: 'personal', country: 'US', state: 'OH' } });
});

test('CHOICES: Ohio has its 88 counties as the rate table spells them; the US comes first in the countries; states are two-letter', () => {
  assert.equal(C.OHIO_COUNTIES.length, 88);
  assert.equal(new Set(C.OHIO_COUNTIES).size, 88);
  const seed = read('supabase/live-steps/73_ohio_county_rates_load.sql');
  const rate = [...seed.matchAll(/\["([A-Za-z. ]+)","\d+\.\d+"\]/g)].map(m => m[1]);
  assert.deepEqual([...C.OHIO_COUNTIES].sort(), rate.sort(), 'the same names as the rate table\u2019s seed');
  const countries = C.countryChoices();
  assert.deepEqual(plain(countries[0]), ['US', 'United States']);
  assert.ok(countries.length > 9 && countries.every(([c, n]) => /^[A-Z]{2}$/.test(c) && n));
  assert.ok(countries.some(([c]) => c === 'CA'));
  assert.ok(C.US_STATES.every(([c]) => /^[A-Z]{2}$/.test(c)) && C.US_STATES.some(([c]) => c === 'OH'));
});

test('ERRORS: the server\u2019s fixable codes read word 15 (or the sentence after a colon); tax_not_ready reads word 16; anything else is not ours', () => {
  const W = C.CHECKOUT_QUESTION_WORDS;
  for (const code of ['tax_answer_missing', 'use_invalid', 'country_invalid', 'state_required', 'county_required', 'county_unknown']) {
    assert.equal(C.checkoutErrorText(Object.assign(new Error('Choose the Ohio county where you will use Ryagram.'), { code })), W[15], code);
    assert.equal(C.checkoutErrorText(Object.assign(new Error('county_unknown: We could not find that Ohio county.'), { code })), 'We could not find that Ohio county.', `${code} with a colon sentence`);
  }
  assert.equal(C.checkoutErrorText(Object.assign(new Error('Tax isn\u2019t set up yet. Please try again later.'), { code: 'tax_not_ready' })), W[16]);
  assert.equal(C.checkoutErrorText(new Error('You already have a plan.')), null);
  assert.equal(C.checkoutErrorText(Object.assign(new Error('x'), { code: 'something_else' })), null);
  assert.equal(C.checkoutErrorText(null), null);
});

// The real data layer against the mock backend.
function dataWith(seed = { credits: 5 }) {
  const win = {}; vm.runInNewContext(read('assets/app-data.js'), { window: win });
  const client = createFakeClient(seed);
  return { data: win.ryagramData(client), client };
}
const refusal = async p => { try { await p; } catch (e) { return e; } return null; };

test('REQUEST: startCheckout posts { action, price_code, tax_answer } and the mock refuses a missing answer the way the server does', async () => {
  const { data, client } = dataWith();
  const sent = [];
  const real = client.functions.invoke.bind(client.functions);
  client.functions.invoke = (name, opts) => { sent.push({ name, body: opts.body }); return real(name, opts); };
  const answer = { use: 'business', country: 'US', state: 'OH', county: 'Franklin' };
  const url = await data.startCheckout('pack_starter', answer);
  assert.match(url, /^#\/credits/);
  assert.deepEqual(plain(sent), [{ name: 'stripe-checkout', body: { action: 'checkout', price_code: 'pack_starter', tax_answer: answer } }]);
  const e = await refusal(data.startCheckout('pack_starter'));
  assert.ok(e, 'no answer: refused');
  assert.equal(e.code, 'tax_answer_missing');
  assert.ok(e.message.length > 10);
  const e2 = await refusal(data.startCheckout('pack_starter', { use: 'business', country: 'US', state: 'OH' }));
  assert.equal(e2.code, 'county_required');
  const e3 = await refusal(data.startCheckout('pack_starter', { use: 'personal', country: 'US' }));
  assert.equal(e3.code, 'state_required');
  assert.equal(client.log.filter(l => l.checkout).length, 1, 'only the answered checkout got through');
  assert.equal(await data.startCheckout('pack_starter', { use: 'personal', country: 'CA' }), '#/credits?paid=pack_starter');
});

test('REQUEST: the Stripe-only URL check is still there, and a refusal body keeps its code', async () => {
  const win = {}; vm.runInNewContext(read('assets/app-data.js'), { window: win });
  const mk = res => win.ryagramData({ functions: { invoke: async () => res } });
  const e = await refusal(mk({ data: { url: 'https://evil.example/pay' }, error: null }).startCheckout('pack_starter', { use: 'personal', country: 'CA' }));
  assert.equal(e.message, 'Couldn\u2019t start the checkout.');
  const body = { error: 'Tax isn\u2019t set up yet. Please try again later.', code: 'tax_not_ready' };
  const f = await refusal(mk({ data: null, error: { message: 'x', context: { json: async () => body } } }).startCheckout('pack_starter', { use: 'personal', country: 'CA' }));
  assert.equal(f.code, 'tax_not_ready');
  assert.equal(f.message, body.error);
  const g = await refusal(mk({ data: null, error: { message: 'x', context: { json: async () => { throw new Error('not json'); } } } }).startCheckout('pack_starter', { use: 'personal', country: 'CA' }));
  assert.equal(g.message, 'Couldn\u2019t start the checkout.');
  assert.equal(g.code, undefined);
});

test('PRE-FILL: taxProfile and countiesForZip read the RPCs and never throw when they are missing or fail', async () => {
  const { data } = dataWith();
  assert.equal(await data.taxProfile(), null);
  assert.deepEqual(plain(await data.countiesForZip('43001')), ['Franklin', 'Licking']);
  assert.deepEqual(plain(await data.countiesForZip('00000')), []);
  const win = {}; vm.runInNewContext(read('assets/app-data.js'), { window: win });
  const down = win.ryagramData({ rpc: async () => { throw new Error('offline'); } });
  assert.equal(await down.taxProfile(), null);
  assert.deepEqual(plain(await down.countiesForZip('43215')), []);
  const notLive = win.ryagramData({ rpc: async () => ({ data: null, error: { message: 'Could not find the function public.my_tax_profile' } }) });
  assert.equal(await notLive.taxProfile(), null);
  assert.deepEqual(plain(await notLive.countiesForZip('43215')), []);
  const saved = { use: 'business', country: 'US', state: 'OH', zip: '43215', county: 'Franklin' };
  assert.deepEqual(plain(await win.ryagramData({ rpc: async () => ({ data: saved, error: null }) }).taxProfile()), saved);
});

test('PAGE: every Buy/Subscribe opens the question (one checkout call, after the answer); nothing is pre-selected; Manage plan is untouched', () => {
  assert.equal(lib.split('startCheckout(').length, 2, 'one checkout call in the whole library');
  const ask = lib.indexOf('function askQuestion(');
  assert.ok(ask > lib.indexOf('const offerItem') && lib.indexOf('startCheckout(') > ask, 'the checkout call is inside the question step');
  assert.match(lib, /onclick: event => askQuestion\(p, event\.currentTarget\)/, 'Buy and Subscribe both open the question');
  const body = lib.slice(ask, lib.indexOf('// --- #/p/<id>'));
  assert.ok(body.indexOf('C.checkoutAnswer(current())') < body.indexOf('startCheckout('), 'the answer is checked first');
  assert.match(body, /if \(got\.missing\) \{[\s\S]*?return;\s*\/\/ nothing is sent/, 'unanswered: word 13 and return, no request');
  assert.doesNotMatch(body, /checked: true|selected: true/, "nothing is pre-checked in the markup");
  assert.match(body, /if \(!profile \|\| touched \|\| !form\.isConnected\) return;/, 'a saved answer only pre-fills, and not over what the person has started');
  assert.match(body, /event\.key === 'Escape'/);
  assert.match(body, /if \(returnFocus\) trigger\.focus\(\)/, 'closing returns focus to the button that opened it');
  assert.match(body, /title\.focus\(\)/, 'opening moves focus into the step');
  assert.match(body, /busy\(go1, 'Opening Stripe…'/);
  assert.match(lib, /onclick: event => go\(event\.currentTarget, 'Opening…', \(\) => data\.openBillingPortal\(\)\) \}, 'Manage plan'\)/, 'Manage plan is as it was: no question');
  assert.match(lib, /!open \? null : h\('button'/, 'still behind the buying switch');
});

test('STAMPS: the changed scripts and sheet carry the new stamp', () => {
  const html = read('app/index.html');
  for (const f of ['app-data.js', 'app-credits.js', 'app-library.js', 'app.css']) assert.match(html, new RegExp(`${f.replace('.', '\\.')}\\?v=20261203cq1`), f);
});
