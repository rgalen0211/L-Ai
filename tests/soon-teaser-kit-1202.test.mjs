// The shared Coming soon teaser kit (WEB 12-02): the loop, reduced motion, hidden-tab pause, leave-the-page stop and listener cleanup are tested here once, with a small fake page, so a scene file only draws.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const read = p => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const src = read('assets/soon-teaser-kit.js');

class Node {
  constructor(tag) { this.tagName = tag; this.className = ''; this.children = []; this.attrs = {}; this.textContent = ''; this.isConnected = false; this.offsetWidth = 1; this.classes = new Set(); this.classList = { add: c => this.classes.add(c), remove: c => this.classes.delete(c) }; }
  appendChild(c) { this.children.push(c); c.parent = this; return c; }
  setAttribute(k, v) { this.attrs[k] = String(v); } getAttribute(k) { return this.attrs[k] ?? null; } removeAttribute(k) { delete this.attrs[k]; }
  attach() { this.isConnected = true; return this; } detach() { this.isConnected = false; }
}
function world({ reduce = false, hidden = false, hash = '#/d/zz' } = {}) {
  const listeners = { document: {}, window: {}, media: {} }, timers = new Map(); let nextId = 1, calls = { set: 0, clear: 0 };
  const add = (bag, ev, fn) => { (bag[ev] ||= new Set()).add(fn); }, del = (bag, ev, fn) => bag[ev]?.delete(fn);
  const document = { hidden, createElement: t => new Node(t), createElementNS: (ns, t) => new Node(t), addEventListener: (e, f) => add(listeners.document, e, f), removeEventListener: (e, f) => del(listeners.document, e, f) };
  const media = { matches: reduce, addEventListener: (e, f) => add(listeners.media, e, f), removeEventListener: (e, f) => del(listeners.media, e, f) };
  const window = { matchMedia: () => media, addEventListener: (e, f) => add(listeners.window, e, f), removeEventListener: (e, f) => del(listeners.window, e, f) };
  const location = { hash };
  const setT = (fn, ms) => { calls.set++; const id = nextId++; timers.set(id, { fn, ms }); return id; }, clearT = id => { calls.clear++; timers.delete(id); };
  const ctx = { window, document, location, setTimeout: setT, clearTimeout: clearT };
  vm.runInNewContext(src, ctx);
  const emit = (bag, ev) => [...(bag[ev] || [])].forEach(f => f());
  return {
    kit: window.ryagramSoonKit, document, location, media, listeners, timers, calls,
    fire() { assert.ok(timers.size <= 1, `one timer at a time, found ${timers.size}`); const [[id, t]] = [...timers]; timers.delete(id); t.fn(); return t.ms; },
    docEmit: ev => emit(listeners.document, ev), winEmit: ev => emit(listeners.window, ev), mediaEmit: () => emit(listeners.media, 'change'),
    count: () => Object.values(listeners).reduce((n, bag) => n + Object.values(bag).reduce((m, s) => m + s.size, 0), 0)
  };
}
function scene(log) {
  let root;
  const cfg = w => ({ id: 'zz', hashId: 'zz', label: 'Label line', regionLabel: 'Region words', description: 'Hidden words', total: 1000,
    build: h => { root = h.el('div', 'scene'); return { root, reset: () => log.push('reset'), still: () => log.push('still'), steps: [{ ms: 0, run: () => log.push('a') }, { ms: 300, run: () => log.push('b') }, { ms: 700, run: () => log.push('c') }] }; } });
  return { cfg, root: () => root };
}

test('the section is the region with the hidden description and the label; the scene is aria-hidden', () => {
  const w = world(), log = [], sc = scene(log), sec = w.kit.make(sc.cfg());
  assert.equal(sec.getAttribute('aria-label'), 'Region words'); assert.equal(sc.root().getAttribute('aria-hidden'), 'true');
  assert.deepEqual(sec.children.map(c => [c.className, c.textContent]), [['scene', ''], ['sk-sr', 'Hidden words'], ['sk-label', 'Label line']]);
});

test('steps run in order with their gaps, one timer at a time, and the loop restarts with reset', () => {
  const w = world(), log = [], sc = scene(log), sec = w.kit.make(sc.cfg()); sec.attach();
  w.fire();                                 // the first look: start
  assert.deepEqual(log, ['reset']);
  const gaps = []; for (let i = 0; i < 3; i++) gaps.push(w.fire());
  assert.deepEqual(log, ['reset', 'a', 'b', 'c']);
  assert.deepEqual(gaps, [80, 300, 400]);                      // 80 before the first step, then the gaps to 300 and 700
  assert.equal(w.fire(), 300);                                 // the 300 left until the total of 1000, then the loop starts again
  assert.deepEqual(log, ['reset', 'a', 'b', 'c', 'reset']);
  w.fire(); assert.deepEqual(log.slice(-2), ['reset', 'a'], 'loops');
  w.fire();
  assert.equal(w.timers.size, 1);
});

test('reduced motion: one still, no step timers, no loop, and a change back to motion starts the loop', () => {
  const w = world({ reduce: true }), log = [], sc = scene(log), sec = w.kit.make(sc.cfg()); sec.attach();
  w.fire();
  assert.deepEqual(log, ['reset', 'still']); assert.equal(sc.root().getAttribute('data-still'), '1'); assert.equal(w.timers.size, 0);
  w.media.matches = false; w.mediaEmit();
  assert.equal(sc.root().getAttribute('data-still'), null); assert.equal(w.timers.size, 1);
});

test('hidden tab pauses the loop and showing it again restarts it', () => {
  const w = world(), log = [], sc = scene(log), sec = w.kit.make(sc.cfg()); sec.attach();
  w.fire(); w.fire(); assert.equal(w.timers.size, 1);
  w.document.hidden = true; w.docEmit('visibilitychange'); assert.equal(w.timers.size, 0);
  w.document.hidden = false; w.docEmit('visibilitychange'); assert.equal(w.timers.size, 1);
  assert.equal(log.filter(x => x === 'reset').length, 2);
  w.document.hidden = true; w.docEmit('visibilitychange'); assert.equal(w.timers.size, 0);
});

test('leaving the page by the hash stops the loop and removes every listener', () => {
  const w = world(), log = [], sc = scene(log), sec = w.kit.make(sc.cfg()); sec.attach();
  w.fire(); w.fire(); assert.ok(w.count() >= 3);
  w.location.hash = '#/d/other'; w.winEmit('hashchange');
  assert.equal(w.timers.size, 0); assert.equal(w.count(), 0);
});

test('an element removed from the page stops at its next timer; a hash that is not the page stops it too; one never put on the page stops at its first look', () => {
  let w = world(), log = [], sec = w.kit.make(scene(log).cfg()); sec.attach();
  w.fire(); w.fire(); sec.detach(); w.fire(); assert.equal(w.timers.size, 0); assert.equal(w.count(), 0);
  w = world(); log = []; sec = w.kit.make(scene(log).cfg()); w.fire(); assert.equal(w.timers.size, 0); assert.equal(w.count(), 0); assert.deepEqual(log, []);
  w = world({ hash: '#/d/other' }); log = []; sec = w.kit.make(scene(log).cfg()); sec.attach(); w.fire(); assert.equal(w.count(), 0); assert.deepEqual(log, []);
});

test('after it stops nothing runs again: no step, no timer, even if a stale event comes', () => {
  const w = world(), log = [], sec = w.kit.make(scene(log).cfg()); sec.attach(); w.fire(); w.fire();
  w.location.hash = '#/d/other'; w.winEmit('hashchange'); const n = log.length;
  w.document.hidden = false; w.docEmit('visibilitychange'); w.mediaEmit(); assert.equal(w.timers.size, 0); assert.equal(log.length, n);
});

test('the registry hands out a teaser by id and nothing for an unknown id (or an inherited name)', () => {
  const w = world(); let made = 0; w.kit.register('x', () => { made++; return 'S'; });
  assert.equal(w.kit.teaser('x'), 'S'); assert.equal(made, 1); assert.equal(w.kit.teaser('y'), null); assert.equal(w.kit.teaser('constructor'), null); assert.equal(w.kit.teaser('__proto__'), null);
});

test('the source: no setInterval, no animation frame, no network, no innerHTML, and it is small', () => {
  const code = src.split(String.fromCharCode(10)).filter(l => !l.startsWith('//')).join(' ');
  assert.doesNotMatch(code, /setInterval|requestAnimationFrame|fetch\s*\(|XMLHttpRequest|WebSocket|sendBeacon|import\(|eval\(|new Function|innerHTML|\.style\.|setAttribute\('style'/);
  assert.doesNotMatch(code, /https?:\/\/(?!www\.w3\.org\/2000\/svg)/);
  const n = ['assets/soon-teaser-kit.js', 'assets/soon-teaser-kit.css'].reduce((t, f) => t + fs.statSync(new URL(`../${f}`, import.meta.url)).size, 0);
  assert.ok(n < 6000, `kit is ${n} bytes`);
  assert.match(src, /document\.hidden\) halt\(\)/); assert.match(src, /clearTimeout\(timer\)/);
  for (const ev of ['visibilitychange', 'hashchange']) { assert.match(src, new RegExp(`addEventListener\\('${ev}'`)); assert.match(src, new RegExp(`removeEventListener\\('${ev}'`)); }
  assert.match(read('assets/soon-teaser-kit.css'), /prefers-reduced-motion:reduce/);
});
