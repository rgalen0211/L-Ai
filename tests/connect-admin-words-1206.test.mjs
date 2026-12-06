// An administrator account who follows a consent link is told the TRUE reason (CONNECT 2026-12-06).
// What happened: Ryan, signed in as his administrator account on ryagram.com, reconnected ChatGPT and read "Connecting an AI is not open to your account yet. To ask for it, write to hello@ryagram.com."
// An administrator account can never be connected (connect_person_ok, since 10-18), and that line is wrong for it: there is nobody to ask. The consent view already had the server's own sentence for it
// ("Administrator accounts cannot be connected to an AI assistant."), but the gate on the route (app-library.js: connectAllowed) answers first with the generic line, so the sentence was never reached.
// Now the gate's "no" asks the server for its reason once, for this request: the administrator sentence is shown (with one line on what to do); every other answer and every error keeps the plain line.
// Runs the real app-connect.js against a tiny page; talks to nothing. Must-fails: tests/connect_admin_words_mutants.mjs.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const SRC = fs.readFileSync(new URL('../assets/app-connect.js', import.meta.url), 'utf8');
const win = {};
vm.runInNewContext(SRC, { window: win, URL, setTimeout, clearTimeout });
const C = win.ryagramConnect;
const GOOD = '00000000-0000-4000-8000-0000000000aa';
const ADMIN = 'Administrator accounts cannot be connected to an AI assistant.';
const NOT_ENABLED = 'This Ryagram account is not enabled for AI assistants yet (invite-only for now).';

const h = (tag, attrs = {}, ...kids) => ({ tag, attrs, kids: kids.flat().filter((k) => k != null && k !== false), listeners: {}, disabled: false, addEventListener(n, f) { (this.listeners[n] ||= []).push(f); } });
const text = (n) => (typeof n === 'string' ? n : n.kids.map(text).join(' '));
const all = (n) => (typeof n === 'string' ? [] : [n, ...n.kids.flatMap(all)]);
async function view(check, requestId = GOOD) {
  const calls = [];
  const data = {
    connectConsentCheck: async (id) => { calls.push(['check', id]); if (check instanceof Error) throw check; return check; },
    connectConsentDecide: async () => { calls.push(['DECIDE']); throw new Error('the page must never decide from here'); },
  };
  const nodes = await C.create({ h, data }).inviteOnlyView(requestId);
  return { nodes, calls, shown: nodes.map(text).join(' | '), els: nodes.flatMap(all) };
}

test('an administrator is told the true sentence and what to do, and is not told to write to us', async () => {
  const v = await view({ allowed: false, invited: false, reason: ADMIN });
  assert.ok(v.shown.includes(ADMIN), v.shown);
  assert.ok(v.shown.includes('Sign in with a regular account to connect an AI.'), v.shown);
  assert.ok(!/not open to your account|write to hello@/i.test(v.shown), v.shown);
  assert.equal(JSON.stringify(v.calls), JSON.stringify([['check', GOOD]]));                                                           // one question, for this request
});

test('every other reason keeps the plain line, which says where to write', async () => {
  for (const check of [{ allowed: false, invited: false, reason: NOT_ENABLED }, { allowed: false, invited: false, reason: 'This sign-in request has expired. Start again from your assistant.' },
                       { allowed: false, invited: false }, { allowed: false, invited: false, reason: 'Not an administrator sentence: Administrator accounts cannot be connected' }, null, {}, { reason: 42 }]) {
    const v = await view(check);
    assert.ok(v.shown.includes('Connecting an AI is not open to your account yet. To ask for it, write to hello@ryagram.com.'), JSON.stringify(check) + ' -> ' + v.shown);
    assert.ok(!v.shown.includes('Sign in with a regular account'), JSON.stringify(check));
  }
});

test('an error from the server, or no request id, keeps the plain line (and no request id asks nothing)', async () => {
  const e = await view(new Error('network down'));
  assert.ok(e.shown.includes('not open to your account yet'), e.shown);
  const n = await view({ allowed: false, invited: false, reason: ADMIN }, null);
  assert.ok(n.shown.includes('not open to your account yet') && !n.shown.includes('Administrator'), n.shown);
  assert.equal(n.calls.length, 0);
});

test('the view never decides, and offers no button and no address except the way back', async () => {
  for (const check of [{ allowed: false, invited: false, reason: ADMIN }, { allowed: false, invited: false, reason: NOT_ENABLED }]) {
    const v = await view(check);
    assert.ok(!v.calls.some((c) => c[0] === 'DECIDE'));
    assert.deepEqual(v.els.filter((x) => x.tag === 'button' || x.tag === 'input' || x.tag === 'form').length, 0);
    assert.equal(JSON.stringify(v.els.filter((x) => x.attrs.href).map((x) => x.attrs.href)), '["#/"]');
    const h1 = v.els.filter((x) => x.tag === 'h1'); assert.equal(h1.length, 1); assert.equal(text(h1[0]), 'Connect an AI');
  }
});

test('the route hands the request id to the view (the gate\'s "no" is the only caller)', () => {
  const lib = fs.readFileSync(new URL('../assets/app-library.js', import.meta.url), 'utf8').replace(/\r\n/g, '\n');
  assert.ok(lib.includes(': await connectUi().inviteOnlyView(window.ryagramConnect.requestFromHash(hash));'));
  assert.equal([...lib.matchAll(/inviteOnlyView\(/g)].length, 1);
  assert.match(fs.readFileSync(new URL('../supabase/migrations/20261018000100_connect_ai.sql', import.meta.url), 'utf8'), /why := 'Administrator accounts cannot be connected to an AI assistant\.';/);   // the consent check still says it, as the reason the page shows
});

test('with a signed-in session the view says WHICH account was refused, as text, with the same switch button as the consent page; the button only signs out', async () => {
  const signOuts = [];
  win.ryagramApp = { client: { auth: { getSession: async () => ({ data: { session: { user: { email: '<b>x</b>@example.test' } } } }), signOut: async () => { signOuts.push(1); } } } };
  try {
    for (const check of [{ allowed: false, invited: false, reason: ADMIN }, { allowed: false, invited: false, reason: NOT_ENABLED }]) {
      const v = await view(check);
      const strong = v.els.filter((x) => x.tag === 'strong' && x.attrs['data-key'] === 'consent-email');
      assert.equal(strong.length, 1); assert.equal(strong[0].kids.length, 1); assert.equal(strong[0].kids[0], '<b>x</b>@example.test');     // the email is one text node, never markup
      assert.ok(v.shown.includes('You are signed in as'), v.shown);
      const buttons = v.els.filter((x) => x.tag === 'button');
      assert.equal(buttons.length, 1); assert.equal(text(buttons[0]), 'Not you? Switch account'); assert.equal(buttons[0].attrs['data-key'], 'consent-switch');
      const before = signOuts.length; await buttons[0].listeners.click[0]();
      assert.equal(signOuts.length, before + 1, 'pressing it signs out, once');
      assert.ok(!v.calls.some((c) => c[0] === 'DECIDE'), 'and decides nothing');
    }
  } finally { delete win.ryagramApp; }
});
