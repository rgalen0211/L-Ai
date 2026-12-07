// A slow song never stops the page (WORKER 12-07, from a walk where a word held over a long note stopped the whole build; ENGINE's half is
// Ryagram engine-heldnote-1207). The engine slows a short clip only to max_stretch and holds the last picture for the rest of the note:
// held_s (0 to 600 s) and held_note per word, stretch_limit_note once per plan. The page keeps them, shows held_note on the word and the
// limit sentence once in the summary, turns an OLDER engine's over-long stretch into a hold instead of refusing it, and still refuses a hold
// that is not a number, negative or over 600 s. Every word here is invented by the fixture; no song and no lyric is in this file.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const read = p => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');
const M = require('../tools/maker-song/song-model.js');

const win = { ryagramSongModel: M };
vm.runInNewContext(read('tools/maker-song/fixture.js'), { window: win, sessionStorage: { getItem: () => null, setItem() {} } });
const host = win.ryagramSongFixtureHost;
const raw = JSON.parse(JSON.stringify((await host.build({ lines: M.parseLyrics(host.practiceLyrics), track: { file_name: 'my-song.mp3', seconds: 40 }, guide: null })).plan));
const clone = o => JSON.parse(JSON.stringify(o));
const refuses = (fn, re) => assert.throws(fn, e => e instanceof M.SongError && re.test(e.message), String(re));
const BAD_HOLD = /holds its last picture for a time that is not valid/;
// the first said word (not a gap) and the first gap, by place in the raw plan
const place = pred => { for (let n = 0; n < raw.lines.length; n++) for (let i = 0; i < raw.lines[n].words.length; i++) if (pred(raw.lines[n].words[i])) return { n, i }; return null; };
const said = place(w => w.status === 'whole');
const gap = place(w => w.status === 'gap');
const wordOf = (plan, at) => plan.lines[at.n].words[at.i];
// a plan whose said word has a 1.5 s note from a 0.2 s clip, with the word's fields set from `extra` and the plan's from `top`
function planWith(extra = {}, top = {}) {
  const p = clone(raw), w = wordOf(p, said);
  w.end_s = w.beat_s + 1.5;
  w.src_e = w.src_s + 0.2;
  w.stretch = 3;
  Object.assign(w, extra);
  Object.assign(p, top);
  return p;
}
const NOTE = 'zorp: held 0.9 s';
const LIMIT = 'An invented limit sentence for this test.';

test("a held note passes: the hold and the engine's note are kept, shown on the word and in the summary", () => {
  const plan = M.normalize(planWith({ held_s: 0.9, held_note: NOTE }, { max_stretch: 3, stretch_limit_note: LIMIT }));
  const w = wordOf(plan, said);
  assert.equal(w.held_s, 0.9);
  assert.equal(w.held_note, NOTE);
  assert.equal(plan.max_stretch, 3);
  assert.equal(plan.stretch_limit_note, LIMIT);
  assert.ok(M.flags(plan, plan.lines[said.n], said.i).includes(NOTE));
  const s = M.summarize(plan);
  assert.equal(s.held, 1);
  const lines = s.say.filter(t => t.includes('sung longer than the clip'));
  assert.equal(lines.length, 1);
  assert.ok(lines[0].includes(NOTE) && lines[0].includes(LIMIT), lines[0]);
  assert.equal(s.say.join(' ').split(LIMIT).length - 1, 1, 'the limit sentence is said once');
});

test("without the engine's words the page says it in its own", () => {
  const plan = M.normalize(planWith({ held_s: 0.8 }));
  const w = wordOf(plan, said);
  assert.equal(w.held_note, null);
  assert.ok(M.flags(plan, plan.lines[said.n], said.i).some(t => t.startsWith('Held 0.8 s on its last picture')));
  const line = M.summarize(plan).say.find(t => t.includes('sung longer than the clip'));
  assert.ok(line.includes(`${w.w}: held 0.8 s`) && /slowed only so far/.test(line), line);
});

test('saving and opening a held plan gives the same bytes', () => {
  const plan = M.normalize(planWith({ held_s: 0.9, held_note: NOTE }, { max_stretch: 3, stretch_limit_note: LIMIT }));
  assert.equal(M.stringify(M.parse(M.stringify(plan))), M.stringify(plan));
  assert.equal(wordOf(M.parse(M.stringify(plan)), said).held_note, NOTE);
});

test('no hold, a hold of 0, and an old plan without the fields all read as nothing held (no flag, no sentence, no note)', () => {
  for (const held_s of [undefined, null, 0]) {
    const plan = M.normalize(planWith({ held_s, held_note: NOTE }));
    const w = wordOf(plan, said);
    assert.equal(w.held_s, null);
    assert.equal(w.held_note, null, 'a note without a hold is not kept');
    assert.ok(!M.flags(plan, plan.lines[said.n], said.i).some(t => t.startsWith('Held') || t === NOTE));
    assert.equal(M.summarize(plan).held, 0);
    assert.ok(!M.summarize(plan).say.some(t => t.includes('sung longer')));
  }
});

test('a hold of 600 s passes', () => {
  assert.equal(wordOf(M.normalize(planWith({ held_s: 600 })), said).held_s, 600);
});

test('MUST-FAIL: a hold over 600 s, negative, or not a number is refused in plain words', () => {
  for (const held_s of [600.5, -0.1, '0.8', Infinity, true]) refuses(() => M.normalize(planWith({ held_s })), BAD_HOLD);
});

test('note texts of the wrong kind are dropped, never a stop', () => {
  const plan = M.normalize(planWith({ held_s: 0.9, held_note: 7 }, { stretch_limit_note: 'x'.repeat(401), max_stretch: 'three' }));
  assert.equal(wordOf(plan, said).held_note, null);
  assert.equal(plan.stretch_limit_note, undefined);
  assert.equal(plan.max_stretch, undefined);
  assert.equal(wordOf(M.normalize(planWith({ held_s: 0.9, held_note: 'y'.repeat(201) })), said).held_note, null);
});

test('an OLDER engine plan with a stretch over 20 is shown as held, never refused', () => {
  const plan = M.normalize(planWith({ stretch: 22 }));
  const w = wordOf(plan, said);
  assert.equal(w.stretch, M.STRETCH_HIGH, 'slowed to the limit (3 when the plan names none)');
  assert.equal(w.held_s, 0.9, 'and the rest of the 1.5 s note held: 1.5 - 0.2 x 3');
  assert.ok(M.summarize(plan).say.some(t => t.includes(`${w.w}: held 0.9 s`)));
  const four = wordOf(M.normalize(planWith({ stretch: 22 }, { max_stretch: 4 })), said);
  assert.equal(four.stretch, 4);
  assert.equal(four.held_s, 0.7, "the plan's own limit is used when it names one");
  assert.equal(wordOf(M.normalize(planWith({ stretch: 20 })), said).stretch, 20, 'a stretch of 20 is kept as it is');
});

test('MUST-FAIL: a stretch of 0, below 0, or not a number is still refused', () => {
  for (const stretch of [0, -1, 'x']) refuses(() => M.normalize(planWith({ stretch })), /has a stretch that is not valid/);
});

test('a gap never carries a hold', () => {
  assert.ok(gap, 'the fixture has a gap to test');
  const p = clone(raw);
  Object.assign(wordOf(p, gap), { held_s: 0.5, held_note: NOTE });
  const w = wordOf(M.normalize(p), gap);
  assert.equal(w.held_s, null);
  assert.equal(w.held_note, null);
});

test('another take keeps its own hold and note, a swap brings them in, and the old take keeps the old ones', () => {
  const p = planWith({ held_s: 0.9, held_note: NOTE });
  const w = wordOf(p, said);
  assert.ok(Array.isArray(w.alternatives) && w.alternatives.length, 'the fixture word has another take');
  Object.assign(w.alternatives[0], { held_s: 0.3, held_note: 'zorp: held 0.3 s' });
  const plan = M.normalize(p);
  const alt = wordOf(plan, said).alternatives[0];
  assert.equal(alt.held_s, 0.3);
  assert.equal(alt.held_note, 'zorp: held 0.3 s');
  const after = M.ops.swap(plan, said.n + 1, said.i, alt.id);
  const nw = wordOf(after, said), old = nw.alternatives[nw.alternatives.length - 1];
  assert.equal(nw.held_s, 0.3);
  assert.equal(nw.held_note, 'zorp: held 0.3 s');
  assert.equal(old.held_s, 0.9);
  assert.equal(old.held_note, NOTE);
  const bad = planWith({ held_s: 0.9 });
  wordOf(bad, said).alternatives[0].held_s = -2;
  refuses(() => M.normalize(bad), /Another take .* holds its last picture for a time that is not valid/);
});

test("the word view says the hold, in the engine's words when it gave them", () => {
  const src = read('tools/maker-song/song.js');
  assert.ok(src.includes("h('dt', {}, 'Held')") && src.includes('w.held_note || `The last picture is held ${w.held_s.toFixed(1)} s to fill the rest of the note`'));
});
