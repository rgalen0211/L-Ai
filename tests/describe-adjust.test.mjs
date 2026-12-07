// Adjust the film (mockup 4, Ryan's yes 12-06 20:27) on the builder's Review: Pace and Top N write settings the engine already has, only where the film can use them.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const src = fs.readFileSync(new URL('../assets/app-builder.js', import.meta.url), 'utf8');
const win = {};
vm.runInNewContext(src, { window: win, setTimeout, clearTimeout });
const B = win.ryagramBuilder;

class El {
  constructor(tag, attrs, kids) {
    this.tag = tag; this.attrs = { ...(attrs || {}) }; this.on = {}; this.value = this.attrs.value ?? ''; this.textContent = '';
    this.kids = kids.flat(Infinity).filter(k => k !== null && k !== undefined && k !== false && k !== '');
  }
  addEventListener(n, f) { this.on[n] = f; }
  text() { return this.textContent + this.kids.map(k => (k instanceof El ? k.text() : String(k))).join(''); }
}
const h = (tag, attrs, ...kids) => new El(tag, attrs, kids);
const all = (el, f, out = []) => { if (el instanceof El) { if (f(el)) out.push(el); el.kids.forEach(k => all(k, f, out)); } return out; };
const byId = (el, id) => all(el, e => e.attrs.id === id)[0];

const storyOf = (view, extra = {}) => ({ schema: 1, sequence: { clips: [{ kind: 'title', id: 'open', seconds: 3 }, { kind: 'render', id: 'main', view, start: '2000', end: '2024', ...extra }] } });
const report = (start = '2000', end = '2024') => ({ window: { start, end } });
function mount(view, extra, rep = report()) {
  let text = JSON.stringify(storyOf(view, extra));
  const get = () => { try { return JSON.parse(text); } catch { return null; } };
  const el = B.adjustBlock(h, rep, get, st => { text = JSON.stringify(st); });
  return { el, story: () => JSON.parse(text), setText: t => { text = t; }, text: () => text };
}

test('adjust: a map film shows Pace with the film length, and says Top N and seconds per dot are not offered, in the mockup\'s words', () => {
  const m = mount('map');
  const t = m.el.text();
  assert.ok(t.includes('Only the controls this kind of film supports are shown.'));
  assert.ok(t.includes('Pace') && t.includes(' seconds per year '));
  assert.ok(t.includes('→ film about 25 seconds'), 'a 25-year film at the default 1 second a year');
  assert.ok(t.includes('Not offered for this film: Top N (only for bar races) and seconds per dot (not built yet).'));
  assert.equal(byId(m.el, 'bd-top'), undefined, 'no Top N on a map');
  assert.equal(byId(m.el, 'bd-pace').value, '1');
});

test('adjust: Pace writes the render clip\'s hold_seconds, kept in 0.25 steps from 0.25 to 5, and the length follows', () => {
  const m = mount('line');
  const pace = byId(m.el, 'bd-pace');
  pace.value = '2'; pace.on.change();
  assert.equal(m.story().sequence.clips[1].hold_seconds, 2);
  assert.equal(m.story().sequence.clips[0].hold_seconds, undefined, 'the title card is not touched');
  assert.ok(m.el.text().includes('→ film about 50 seconds'));
  pace.value = '9'; pace.on.change();
  assert.equal(m.story().sequence.clips[1].hold_seconds, 5);
  assert.equal(pace.value, '5');
  pace.value = '0.3'; pace.on.change();
  assert.equal(m.story().sequence.clips[1].hold_seconds, 0.25);
  pace.value = 'abc'; pace.on.change();
  assert.equal(m.story().sequence.clips[1].hold_seconds, 0.25, 'a non-number changes nothing');
});

test('adjust: a bar race shows Top N (settings.top_n, 3 to 20, other settings kept) and its default pace of 3 seconds', () => {
  const m = mount('bars', { settings: { top_n: 10, axis: 'fixed' } });
  assert.equal(byId(m.el, 'bd-pace').value, '3');
  assert.ok(m.el.text().includes('Not offered for this film: seconds per dot (not built yet).'));
  const top = byId(m.el, 'bd-top');
  assert.equal(top.value, '10');
  top.value = '15'; top.on.change();
  assert.deepEqual(m.story().sequence.clips[1].settings, { top_n: 15, axis: 'fixed' });
  top.value = '99'; top.on.change();
  assert.equal(m.story().sequence.clips[1].settings.top_n, 20);
  top.value = '1'; top.on.change();
  assert.equal(m.story().sequence.clips[1].settings.top_n, 3);
});

test('adjust: a hand edit in the Advanced story is kept; a story that is not valid JSON is left alone; monthly data has no Pace', () => {
  const m = mount('map');
  const st = m.story(); st.notes = 'my own note'; m.setText(JSON.stringify(st));
  const pace = byId(m.el, 'bd-pace');
  pace.value = '1.5'; pace.on.change();
  assert.equal(m.story().notes, 'my own note');
  assert.equal(m.story().sequence.clips[1].hold_seconds, 1.5);
  m.setText('{ broken');
  pace.value = '2'; pace.on.change();
  assert.equal(m.text(), '{ broken', 'never overwritten');
  const monthly = mount('line', {}, report('2019-01', '2022-12'));
  assert.equal(byId(monthly.el, 'bd-pace'), undefined, 'seconds per year is only for yearly data');
  assert.ok(monthly.el.text().includes('Only the controls this kind of film supports are shown.'));
  assert.equal(B.adjustBlock(h, report(), () => ({ sequence: { clips: [{ kind: 'title' }] } }), () => {}), null, 'no render clip: no block');
  assert.equal(B.yearsIn(report('2010', '2001')), 0);
});

test('adjust: on the Review, after the story is filled, never in the sample', () => {
  assert.match(src, /story\.value = JSON\.stringify\(compiled\.story, null, 2\);[^\n]*\r?\n\s+const r = compiled\.report;/);
  assert.match(src, /sample \? '' : adjustBlock\(h, r, \(\) => \{ try \{ return JSON\.parse\(story\.value\); \} catch \{ return null; \} \}, st => \{ story\.value = JSON\.stringify\(st, null, 2\); \}\) \|\| '',/);
});
