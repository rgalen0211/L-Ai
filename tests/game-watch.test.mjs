// S1 watch-along on the web: assets/game-watch.js is a browser PORT of the engine's subtitle reader and watch planner (Ryagram ryagram/games/one_video.py and
// watch_along.py). These tests prove it gives EXACTLY the engine's answers: tests/fixtures/game-watch-golden.json holds the real Python cues, rounds, pause times,
// typed times and host views for MADE-UP subtitle files (written by tools/make-game-watch-golden.py). Plus the rules the page relies on, checked on the port itself.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const read = p => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const J = x => JSON.parse(JSON.stringify(x));
const WATCH_JS = process.env.GAME_WATCH_JS ? fs.readFileSync(process.env.GAME_WATCH_JS, 'utf8') : read('assets/game-watch.js');     // GAME_WATCH_JS: a scratch copy, for must-fail runs
const w = { TextEncoder, performance };
vm.runInNewContext(read('assets/game-score.js'), { window: w });
vm.runInNewContext(WATCH_JS, { window: w, TextEncoder, performance });
const W = w.ryagramGameWatch;
const golden = JSON.parse(read('tests/fixtures/game-watch-golden.json'));
const near = (a, b, tol) => Math.abs(a - b) <= tol;

test('the golden file is the engine\'s and plainly made up', () => {
  assert.match(golden.note, /MADE-UP/); assert.equal(golden.cases.length, 5); assert.ok(Object.isFrozen(W));
  for (const c of golden.cases) assert.ok(!/https?:|\.com/.test(c.text), 'no address in a made-up subtitle file');
});

test('cleaning a subtitle line: exactly the engine\'s parts (tags, sound notes, labels, songs, two speakers)', () => {
  for (const c of golden.clean) assert.deepEqual(J(W.cleanText(c.raw)), c.parts, JSON.stringify(c.raw));
});

test('every case: the cues are exactly the engine\'s (times, text, which breaks are timed)', () => {
  for (const c of golden.cases) assert.deepEqual(J(W.cuesFromSubtitles(c.text, c.shift_ms)), c.cues, c.name);
});

test('every case: the same candidate pairs and the same watch plan (pause times, answers, rarity, points, problems, what the phones see)', () => {
  for (const c of golden.cases) {
    const cues = W.cuesFromSubtitles(c.text, c.shift_ms);
    assert.equal(W.candidates(cues).length, c.candidates, c.name);
    const got = W.plan(cues, { rounds: c.rounds, seed: c.seed, file: 'Made Up S01E01' });
    assert.equal(got.length, c.plan.length, c.name);
    got.forEach((g, i) => {
      const e = c.plan[i], at = `${c.name} round ${i + 1}`;
      assert.equal(g.pause_at_ms, e.pause_at_ms, at); assert.equal(g.answer_at_ms, e.answer_at_ms, at);
      assert.deepEqual(J(g.round.answer.map(a => [a.word, a.norm])), e.answer.map(a => [a.word, a.norm]), at);
      g.round.answer.forEach((a, j) => assert.ok(near(a.rarity, e.answer[j].rarity, 1e-12), at));
      assert.ok(near(g.round.rarity, e.rarity, 1e-9), at); assert.ok(near(g.round.base_points, e.base_points, 1e-7), at);
      assert.equal(g.round.phrase_count, e.phrase_count, at); assert.deepEqual(J(g.round.problems), e.problems, at);
      const pub = { ...g.round.public }; delete pub.id;
      assert.deepEqual(J(pub), e.public, at);
    });
  }
});

test('a typed time: exactly the engine\'s milliseconds, or its refusal in words', () => {
  for (const c of golden.times) {
    if ('ms' in c) assert.equal(W.parseTime(c.text), c.ms, JSON.stringify(c.text));
    else assert.throws(() => W.parseTime(c.text), e => e.message === c.error, JSON.stringify(c.text));
  }
});

test('the clock and the host view: step by step exactly the engine\'s (Set, Playing, Paused, the speed correction, a wild time, the countdown, a missed round)', () => {
  let t = 1000.0;
  const c = new W.WatchClock(() => t);
  for (const s of golden.clock.steps) {
    const [what, n] = s.step;
    if (what === 'set') c.setTime(n); else if (what === 'playing') c.playing(); else if (what === 'paused') c.paused(); else if (what === 'wait') t += n;
    const v = W.view(c, golden.clock.upcoming), e = { ...s.view };
    const note = e.note; delete e.note;
    const got = { ...v }; delete got.note;
    assert.deepEqual(J(got), e, JSON.stringify(s.step));
    assert.equal(v.note.replace('this device', 'this PC'), note, JSON.stringify(s.step));   // the one word that differs: the page runs on a laptop or a phone
  }
});

test('the tie order is the engine\'s FNV-1a, for ASCII and accented seeds', () => {
  for (const c of golden.ties) assert.equal(W.tie(c.seed, c.at), c.tie);
});

test('MUST-FAIL: the host view never carries a line or when the answer comes, in any state', () => {
  const keys = new Set(['known', 'running', 'tv', 'tv_ms', 'rate', 'note', 'left', 'missed', 'state', 'say', 'pause_at', 'pause_at_ms', 'wait_s']);
  for (const s of golden.clock.steps) for (const k of Object.keys(s.view)) assert.ok(keys.has(k), k);
  let t = 0; const c = new W.WatchClock(() => t); c.setTime(150000); c.playing();
  for (const k of Object.keys(W.view(c, [[200000, 201500]]))) assert.ok(keys.has(k), k);
});

test('MUST-FAIL: the plan keeps the watch rules on its own (quiet before each answer, edges, spacing, time order)', () => {
  for (const c of golden.cases) {
    const cues = W.cuesFromSubtitles(c.text, c.shift_ms), end = Math.max(...cues.map(x => x.end_ms));
    const pl = W.plan(cues, { rounds: c.rounds, seed: c.seed });
    pl.forEach((p, i) => {
      assert.ok(p.answer_at_ms - p.pause_at_ms >= W.PAUSE_WINDOW_MS / 2, c.name);
      assert.ok(p.answer_at_ms >= W.EDGE_MS && p.answer_at_ms <= end - W.EDGE_MS, c.name);
      if (i) { assert.ok(p.pause_at_ms > pl[i - 1].pause_at_ms, c.name); assert.ok(p.answer_at_ms - pl[i - 1].answer_at_ms >= W.SPACING_MS, c.name); }
    });
  }
});

test('Find by words: exactly the engine answer for every typed line (the spot, the TV time a second after, the refusals in its words, the chant and the clock hint)', () => {
  const cues = W.cuesFromSubtitles(golden.sync.text), words = W.timeline(cues);
  assert.ok(golden.sync.cases.length >= 18);
  for (const c of golden.sync.cases) {
    const got = W.match(c.text, cues, { words, hint_ms: c.hint_ms });
    const at = JSON.stringify(c.text) + ' hint ' + c.hint_ms, e = c.got;
    assert.equal(got.ok, e.ok, at);
    if (e.ok) {
      assert.equal(got.tv_ms, e.tv_ms, at); assert.equal(got.words_end_ms, e.words_end_ms, at);
      assert.ok(near(got.score, e.score, 1.01e-3) && near(got.margin, e.margin, 1.01e-3), at);
    } else assert.equal(got.why, e.why, at);
  }
});

test('MUST-FAIL: Find is refused for a phrase said more than once and for words not in the episode (never a guess), and needs 4 words', () => {
  const kinds = golden.sync.cases.filter(c => !c.got.ok).map(c => c.got.why.split(' ')[0] + ' ' + c.got.why.split(' ')[1]);
  for (const k of ['Those words', 'Type at']) assert.ok(kinds.includes(k), k);
  assert.ok(golden.sync.cases.some(c => /said more than once/.test(c.got.why || '')) && golden.sync.cases.some(c => /not in this episode/.test(c.got.why || '')));
});

test('a file with too few lines is refused in words', () => {
  assert.throws(() => W.fromFile('1\n00:00:01,000 --> 00:00:02,000\nOne line.\n', { rounds: 5, seed: 's' }), /only 1 spoken line/);
});
