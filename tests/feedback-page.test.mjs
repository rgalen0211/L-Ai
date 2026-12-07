// The one-page Beta feedback form (assets/app-feedback-page.js, GAMES 12-06): one closed question, then WEB's own control (assets/beta-feedback.js) for that part.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const read = p => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');

class El {
  constructor(tag, attrs, kids) { this.tag = tag; this.attrs = { ...(attrs || {}) }; this.kids = []; this.hidden = 'hidden' in this.attrs; this.value = this.attrs.value ?? ''; this.disabled = false; this.append(...(kids || [])); }
  append(...xs) { for (const x of xs.flat(Infinity)) if (x != null && x !== false) this.kids.push(x); }
  replaceChildren(...xs) { this.kids = []; this.append(...xs); }
  addEventListener(n, f) { (this.on ||= {})[n] = f; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  get classList() { return { toggle: () => {} }; }
  set textContent(t) { this.kids = [String(t)]; }
  get textContent() { return this.text(); }
  walk(f) { f(this); for (const k of this.kids) if (k instanceof El) k.walk(f); }
  all(f) { const out = []; this.walk(e => { if (f(e)) out.push(e); }); return out; }
  text() { return this.kids.map(k => (k instanceof El ? k.text() : String(k))).join(''); }
}
const h = (tag, attrs, ...kids) => new El(tag, attrs, kids);
const flat = out => out.flat(Infinity).filter(e => e instanceof El);
const allOf = (out, f) => flat(out).flatMap(e => e.all(f));
const plain = x => JSON.parse(JSON.stringify(x));

function load({ mock = true, switchOn = false } = {}) {
  const w = {};
  if (mock) w.ryagramMock = true;
  w.ryagramSwitches = { featureOn: k => k === 'betaFeedback' && switchOn };
  const ctx = { window: w, setTimeout, clearTimeout };
  vm.runInNewContext(read('assets/beta-feedback.js'), ctx);
  vm.runInNewContext(read('assets/app-feedback-page.js'), ctx);
  return w;
}
const sent = [];
const data = { addBetaFeedback: async args => { sent.push(args); return { left_today: 29 }; } };

test('THE PARTS: the control\'s own list, each named with the server\'s own label (the migration\'s beta_parts rows), nothing else', () => {
  const w = load();
  // EVERY migration's beta_parts rows, in file order (BUILDER 12:24 adds karaoke and community in a later one): a server part the page cannot name turns this red.
  const dir = new URL('../supabase/migrations/', import.meta.url);
  const rows = {};
  for (const f of fs.readdirSync(dir).filter(f => f.endsWith('.sql')).sort()) {
    const sql = fs.readFileSync(new URL(f, dir), 'utf8');
    for (const part of sql.split(/insert into ryagram_private\.beta_parts\b/i).slice(1)) for (const m of part.split(';')[0].matchAll(/\('([a-z_]+)', '([^']+)'/g)) rows[m[1]] = m[2];
  }
  assert.ok(Object.keys(rows).length >= 9, 'the migrations were read');
  assert.deepEqual(plain(w.ryagramFeedbackPage.LABELS), rows, 'the page\'s names are the server\'s, word for word, and it names every server part');
  assert.deepEqual(plain(w.ryagramFeedbackPage.parts()), plain(w.ryagramBetaFeedback.PARTS.filter(p => p in rows)), 'every server part the control knows is offered, in its order');
});

test('THE SWITCH: off (not mock, switch off) = no parts, no account link, and the router does not take #/feedback; on by the switch = shown', () => {
  const off = load({ mock: false, switchOn: false });
  assert.equal(off.ryagramFeedbackPage.on(), false);
  assert.deepEqual(plain(off.ryagramFeedbackPage.parts()), []);
  assert.equal(off.ryagramFeedbackPage.accountLink(h), null);
  const onSwitch = load({ mock: false, switchOn: true });
  assert.equal(onSwitch.ryagramFeedbackPage.on(), true);
  const link = onSwitch.ryagramFeedbackPage.accountLink(h);
  assert.equal(link.all(e => e.tag === 'a')[0].attrs.href, '#/feedback');
  const lib = read('assets/app-library.js');
  assert.ok(lib.includes("else if (window.ryagramFeedbackPage && window.ryagramFeedbackPage.on() && hash === window.ryagramFeedbackPage.HASH) { window.ryagramBetaFeedback.init({ h, data }); view = window.ryagramFeedbackPage.view({ h }); }"), 'the route is behind on(), and init runs before the control mounts');
  assert.ok(lib.includes('if (window.ryagramFeedbackPage) { const fb = window.ryagramFeedbackPage.accountLink(h); if (fb) sections.push(fb); }'), 'the account page adds the link only when there is one');
});

test('THE PAGE: one closed question; choosing a part mounts the control for that part with no subject; no part, or a part not on the list, shows only the prompt', () => {
  const w = load();
  w.ryagramBetaFeedback.init({ h, data });
  const out = w.ryagramFeedbackPage.view({ h });
  const pick = allOf(out, e => e.tag === 'select')[0];
  assert.deepEqual(plain(pick.all(e => e.tag === 'option').map(o => o.attrs.value)), ['', ...plain(w.ryagramBetaFeedback.PARTS)]);
  const holder = allOf(out, e => 'data-feedback-holder' in e.attrs)[0];
  assert.equal(holder.all(e => e.attrs.class === 'bfb').length, 0, 'nothing to send before a part is chosen');
  pick.value = 'data_films'; pick.on.change();
  const control = holder.all(e => e.attrs.class === 'bfb');
  assert.equal(control.length, 1);
  assert.equal(control[0].attrs['data-bfb-part'], 'data_films');
  pick.value = 'games'; pick.on.change();
  assert.equal(holder.all(e => e.attrs.class === 'bfb').length, 1, 'one control at a time');
  assert.equal(holder.all(e => e.attrs.class === 'bfb')[0].attrs['data-bfb-part'], 'games');
  for (const bad of ['', 'bowling', 'constructor', 'GAMES']) {
    pick.value = bad; pick.on.change();
    assert.equal(holder.all(e => e.attrs.class === 'bfb').length, 0, `"${bad}" mounts nothing`);
    assert.match(holder.text(), /Choose a part above/);
  }
});

test('THE PAGE OWN GUARD: with a control that knows a part the server does not name, that part is neither offered nor mounted, even when typed', () => {
  const w = { ryagramMock: true };
  const mounted = [];
  w.ryagramBetaFeedback = { PARTS: ['games', 'bowling'], enabled: () => true, mount: o => { mounted.push(o.part); return h('section', { class: 'bfb', 'data-bfb-part': o.part }); } };
  vm.runInNewContext(read('assets/app-feedback-page.js'), { window: w });
  assert.deepEqual(plain(w.ryagramFeedbackPage.parts()), ['games'], 'a part with no server label is left out, not shown by its id');
  const out = w.ryagramFeedbackPage.view({ h });
  const pick = allOf(out, e => e.tag === 'select')[0];
  pick.value = 'bowling'; pick.on.change();
  pick.value = 'games'; pick.on.change();
  assert.deepEqual(mounted, ['games']);
});

test('SENDING goes through the control unchanged: the chosen part, no subject, the choice and the note; its own refusals still stop a link or an email before any call', async () => {
  sent.length = 0;
  const w = load();
  w.ryagramBetaFeedback.init({ h, data });
  const out = w.ryagramFeedbackPage.view({ h });
  const pick = allOf(out, e => e.tag === 'select')[0];
  pick.value = 'zoom_map'; pick.on.change();
  const holder = allOf(out, e => 'data-feedback-holder' in e.attrs)[0];
  const note = holder.all(e => e.tag === 'textarea')[0];
  const send = holder.all(e => e.attrs.class === 'bfb-send')[0];
  holder.all(e => e.attrs['data-choice'] === 'broke')[0].on.click();
  note.value = 'see www.example.com'; await send.on.click();
  note.value = 'mail me at a@b.co'; await send.on.click();
  assert.equal(sent.length, 0, 'a link and an email are refused by the control before any call');
  note.value = 'The map froze on the second zoom.'; await send.on.click();
  assert.deepEqual(plain(sent), [{ p_part: 'zoom_map', p_subject_kind: 'none', p_subject_id: null, p_choice: 'broke', p_note: 'The map froze on the second zoom.' }]);
});

test('LOADING: the control loads before this page, and this page before the library; the control itself is unchanged by this branch', () => {
  const html = read('app/index.html');
  const at = s => html.indexOf(s);
  assert.ok(at('/assets/beta-feedback.js?v=') > 0 && at('/assets/beta-feedback.js?v=') < at('/assets/app-feedback-page.js?v=') && at('/assets/app-feedback-page.js?v=') < at('/assets/app-library.js?v='));
  assert.match(html, /\/assets\/beta-feedback\.js\?v=20261206kc1/, "the control's stamp moves with its two new parts (karaoke, community)");
});

test('WORDS: plain ASCII apart from the arrow; no "you are", no exclamation marks; no credits promised', () => {
  const w = load();
  const src = read('assets/app-feedback-page.js');
  assert.doesNotMatch(src.replace(/←/g, ''), /[^\x00-\x7f]/);
  const words = Object.values(w.ryagramFeedbackPage.WORDS).join(' ');
  assert.doesNotMatch(words, /you are|!|credit/i);
});
