// WEB 12-06 (Ryan 17:39): the home page's film tiles play a short muted loop while on screen, a click or tap pauses or plays,
// there are no player controls, reduced motion starts paused, and each film has a "Watch the full film" link.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const html = fs.readFileSync(path.join(root, 'ryagram', 'index.html'), 'utf8').replace(/\r\n/g, '\n');
const code = fs.readFileSync(path.join(root, 'assets', 'ryagram-tile-loops.js'), 'utf8');

function fakeVideo(name) {
  const l = {};
  return {
    paused: true, plays: 0, pauses: 0, controls: true, attrs: { autoplay: '', controls: '', 'data-name': name }, l, kids: [],
    play() { this.plays++; this.paused = false; (l.play || []).forEach(f => f()); return Promise.resolve(); },
    pause() { this.pauses++; this.paused = true; (l.pause || []).forEach(f => f()); },
    removeAttribute(n) { delete this.attrs[n]; },
    getAttribute(n) { return this.attrs[n] ?? null; },
    addEventListener(e, f) { (l[e] ||= []).push(f); },
    parentNode: { appendChild(b) { this.kids.push(b); }, kids: [] }
  };
}
function run({ reduced = false, observer = true, videos = [fakeVideo('A'), fakeVideo('B')] } = {}) {
  let cb = null; const observed = [];
  const buttons = [];
  vm.runInNewContext(code, {
    document: {
      querySelectorAll: sel => (assert.equal(sel, 'video.rg-tile-loop'), videos),
      createElement: () => { const b = { attrs: {}, l: {}, setAttribute(n, v) { this.attrs[n] = v; }, addEventListener(e, f) { this.l[e] = f; } }; buttons.push(b); return b; }
    },
    matchMedia: () => ({ matches: reduced }),
    ...(observer ? { IntersectionObserver: function (fn) { cb = fn; this.observe = t => observed.push(t); } } : {})
  });
  return { videos, buttons, observed, fire: e => cb(e) };
}

test('markup: the lead tile is the cities race loop (the full film is not uploaded yet, so no link to it), no controls, no autoplay attribute, no title card file', () => {
  const tile = html.match(/<article class="rg-tile" id="d-data-films">[\s\S]*?<\/article>/)[0];
  assert.match(tile, /<div class="rg-loop-wrap"><video class="rg-loop rg-tile-loop" muted loop playsinline preload="none" poster="\/assets\/ryagram-loop-cities\.jpg"/);
  assert.match(tile, /<source src="\/assets\/ryagram-loop-cities\.mp4" type="video\/mp4">/);
  assert.doesNotMatch(tile, /youtu|Watch the full film/);   // no link to a film that is not uploaded yet (Ryan decides the YouTube version)
  assert.doesNotMatch(tile, /\sautoplay|\scontrols/);
  assert.match(html, /<script src="\/assets\/ryagram-tile-loops\.js\?v=20261206tl1" defer><\/script>/);
  for (const v of html.matchAll(/<video class="rg-loop rg-tile-loop"[^>]*>/g)) assert.doesNotMatch(v[0], /\sautoplay|\scontrols/);
  assert.ok([...html.matchAll(/<video class="rg-loop rg-tile-loop"/g)].length >= 3, 'lead tile plus the two film cards');
});

test('a tile starts when it is on screen, pauses when it leaves, and gets one button laid over it', () => {
  const r = run();
  assert.equal(r.buttons.length, 2);
  for (const v of r.videos) assert.deepEqual([v.attrs.autoplay, v.attrs.controls, v.controls], [undefined, undefined, false]);
  r.fire([{ target: r.videos[0], isIntersecting: true }]);
  assert.equal(r.videos[0].plays, 1);
  r.fire([{ target: r.videos[0], isIntersecting: false }]);
  assert.equal(r.videos[0].paused, true);
});

test('a click pauses, a second click plays, and a paused tile stays paused when it scrolls back in', () => {
  const r = run();
  r.fire([{ target: r.videos[0], isIntersecting: true }]);
  assert.equal(r.buttons[0].attrs['aria-label'], 'Pause: A');
  r.buttons[0].l.click();
  assert.equal(r.videos[0].paused, true);
  assert.equal(r.buttons[0].attrs['aria-label'], 'Play: A');
  r.fire([{ target: r.videos[0], isIntersecting: false }]);
  r.fire([{ target: r.videos[0], isIntersecting: true }]);
  assert.equal(r.videos[0].paused, true, 'the visitor paused it');
  r.buttons[0].l.click();
  assert.equal(r.videos[0].paused, false);
  assert.equal(r.buttons[0].attrs['aria-label'], 'Pause: A');
});

test('a tile the visitor paused and then played again is not held: it pauses when it leaves and starts again when it comes back (GAMES 12-07 fault runner)', () => {
  const r = run();
  r.fire([{ target: r.videos[0], isIntersecting: true }]);
  r.buttons[0].l.click();
  r.buttons[0].l.click();
  assert.equal(r.videos[0].paused, false);
  r.fire([{ target: r.videos[0], isIntersecting: false }]);
  assert.equal(r.videos[0].paused, true);
  r.fire([{ target: r.videos[0], isIntersecting: true }]);
  assert.equal(r.videos[0].paused, false, 'played again by the visitor, so it is not held any more');
});

test('reduced motion: nothing starts on its own, the poster shows, and the button still plays it', () => {
  const r = run({ reduced: true });
  for (const v of r.videos) assert.equal(v.plays, 0);
  assert.equal(r.buttons[1].attrs['aria-label'], 'Play: B');
  r.buttons[1].l.click();
  assert.equal(r.videos[1].plays, 1);
  // GAMES' nit 12-06: a tile the visitor started stops when it leaves the screen, and does not restart by itself when it returns
  assert.equal(r.observed.length, 2);
  r.fire([{ target: r.videos[1], isIntersecting: false }]);
  assert.equal(r.videos[1].paused, true);
  r.fire([{ target: r.videos[1], isIntersecting: true }]);
  assert.equal(r.videos[1].paused, true);
});

test('without IntersectionObserver the tiles play; a refused play never throws', () => {
  const r = run({ observer: false });
  assert.deepEqual(r.videos.map(v => v.plays), [1, 1]);
  const bad = fakeVideo('X'); bad.play = () => { throw new Error('refused'); };
  assert.doesNotThrow(() => run({ observer: false, videos: [bad] }));
});

test('MUST-FAIL: a tile video with controls or autoplay, or a script that resumes a visitor-paused tile, is caught', () => {
  assert.ok(/\sautoplay|\scontrols/.test('<video class="rg-loop rg-tile-loop" muted loop controls>'));
  const broken = code.replace('!reduced && !s.held', '!reduced');
  assert.notEqual(broken, code);
  let cb; const v = fakeVideo('A'); const b = [];
  vm.runInNewContext(broken, { document: { querySelectorAll: () => [v], createElement: () => { const x = { l: {}, setAttribute() {}, addEventListener(e, f) { this.l[e] = f; } }; b.push(x); return x; } }, matchMedia: () => ({ matches: false }), IntersectionObserver: function (fn) { cb = fn; this.observe = () => {}; } });
  cb([{ target: v, isIntersecting: true }]); b[0].l.click(); cb([{ target: v, isIntersecting: false }]); cb([{ target: v, isIntersecting: true }]);
  assert.equal(v.paused, false, 'the broken script resumes a paused tile, which the real test above forbids');
});
