// GAMES 11-29 (S1 watch-along, P0 on the web; Ryan 11-28 "start S1 now"): the browser port of Ryagram's ryagram/games/one_video.py (the subtitle reader and the
// rounds cut at subtitle line breaks) and ryagram/games/watch_along.py (the watch rules, the clock, the host view). The host plays the episode in their own
// streaming app on the TV; the host page holds the episode's subtitle file IN MEMORY ONLY (read from the person's own PC with a file picker: never uploaded,
// never stored), counts down to each pause, and deals the round to the phones. tests/game-watch.test.mjs proves this file gives exactly the engine's rounds
// (tests/fixtures/game-watch-golden.json, written by tools/make-game-watch-golden.py from the real engine over MADE-UP subtitle files).
// Rules kept from the engine: a pause is between two subtitle lines with at least 1.2 s of quiet before the answer, never at a two-speaker subtitle's untimed inner
// break, no round in the first or last 2 minutes, rounds at least 2.5 minutes apart, in time order; the host view carries only the pause time and the countdown.
(function () {
  const STOP_MARGIN_MS = 250, MAX_BREAK_MS = 2500, JOIN_MS = 1200, MIN_HEARD_WORDS = 3, MIN_ANSWER_WORDS = 2, MAX_ANSWER_WORDS = 8, MIN_CUES = 6;
  const PAUSE_WINDOW_MS = 1200, EDGE_MS = 120000, SPACING_MS = 150000, PAUSE_LEAD_MS = 150, WARN_MS = 5000;
  const RESYNC_NOTE_MS = 1000, DEAL_EARLY_MS = 10000;          // GEO 11-29: Deal is refused more than 10 s before the next pause          // a Set while playing that moves the clock this much or more says how far off it was
  // guess_line.py's own numbers
  const STOP_TAIL_MS = 120, LEAD_IN_MS = 800, MIN_HEARD = 3, STOCK_COUNT = 10, MIN_RARITY = 0.4;
  const NOTE = '\u266a';
  const SENTENCE_END = /[.?!]['")\]]*$/;
  const PY_SPACE = /[\s\x1c-\x1f\x85]+/;          // Python's str.split() also splits on these
  const Score = () => window.ryagramGameScore;
  const words = t => String(t).split(PY_SPACE).filter(Boolean);
  const len = s => [...String(s)].length;           // Python counts code points

  // ---------------------------------------------------------------- subtitle files
  const TIME = /(?:(\d+):)?(\d{1,2}):(\d{2})[,.](\d{1,3})/;
  const ms = m => ((Number(m[1] || 0) * 60 + Number(m[2])) * 60 + Number(m[3])) * 1000 + Number((m[4] + '00').slice(0, 3));
  function parseSubtitles(text) {
    text = String(text).replace(/^\ufeff+/, '').replace(/\r\n/g, '\n').replace(/\r/g, '\n');
    const out = [];
    for (const block of text.split(/\n\s*\n/)) {
      const lines = block.split('\n').filter(l => l.trim());
      for (let i = 0; i < lines.length; i++) {
        const ln = lines[i];
        const at = ln.indexOf('-->');
        if (at >= 0) {
          const ma = TIME.exec(ln.slice(0, at)), mb = TIME.exec(ln.slice(at + 3));
          if (ma && mb) {
            const s = ms(ma), e = ms(mb), body = lines.slice(i + 1).join('\n');
            if (e > s && body.trim()) out.push({ start_ms: s, end_ms: e, text: body });
          }
          break;
        }
      }
    }
    return out.map((c, i) => [c, i]).sort((a, b) => a[0].start_ms - b[0].start_ms || a[0].end_ms - b[0].end_ms || a[1] - b[1]).map(x => x[0]);
  }
  const stripChars = (s, chars) => { let a = 0, b = s.length; while (a < b && chars.includes(s[a])) a++; while (b > a && chars.includes(s[b - 1])) b--; return s.slice(a, b); };
  function cleanText(raw) {
    raw = String(raw);
    if (raw.includes(NOTE) || raw.trim().startsWith('#')) return [];
    let t = raw.replace(/\{[^}]*\}/g, '').replace(/<[^>]*>/g, '').split('\\N').join('\n').split('\\n').join('\n');
    t = t.replace(/\[[^\]]*\]|\([^)]*\)/g, ' ');
    const parts = []; let cur = [];
    for (const ln of t.split('\n')) {
      let s = ln.trim();
      if (!s) continue;
      if (s.startsWith('-') && cur.length) { parts.push(cur.join(' ')); cur = []; }
      s = s.replace(/^-+/, '').trim();
      s = s.replace(/^[A-Z][A-Z0-9 .'\-]{0,24}:\s*/, '');
      if (s) cur.push(s);
    }
    if (cur.length) parts.push(cur.join(' '));
    return parts.map(p => stripChars(p.replace(/\s+/g, ' ').trim(), ' -')).filter(p => /[A-Za-z0-9]/.test(p));
  }
  function cuesFromSubtitles(text, shiftMs) {
    shiftMs = shiftMs || 0;
    const out = [];
    for (const c of parseSubtitles(text)) {
      const parts = cleanText(c.text);
      if (!parts.length) continue;
      const s = c.start_ms + shiftMs, e = c.end_ms + shiftMs;
      if (e <= 0) continue;
      const total = parts.reduce((n, p) => n + len(p), 0);
      let at = s;
      parts.forEach((p, i) => {
        const end = i === parts.length - 1 ? e : at + Math.trunc((e - s) * len(p) / total);
        out.push({ start_ms: Math.max(0, at), end_ms: end, text: p, timed_start: i === 0, timed_end: i === parts.length - 1 });
        at = end;
      });
    }
    return out;
  }
  function cueWords(cue) {
    const norm = Score().normalizeWord;
    const ws = words(cue.text).filter(w => norm(w));
    if (!ws.length) return [];
    const total = ws.reduce((n, w) => n + len(w) + 1, 0), span = cue.end_ms - cue.start_ms;
    const out = []; let at = 0;
    for (const w of ws) {
      const n = len(w) + 1;
      out.push({ word: w, norm: norm(w), start_ms: cue.start_ms + Math.trunc(span * at / total), end_ms: cue.start_ms + Math.trunc(span * (at + n) / total) });
      at += n;
    }
    out[out.length - 1].end_ms = cue.end_ms;
    return out;
  }

  // ---------------------------------------------------------------- rarity and phrases (guess_line.py Frequencies, PhraseIndex)
  function frequencies(all) {
    const count = new Map();
    for (const w of all) count.set(w.norm, (count.get(w.norm) || 0) + 1);
    const total = all.length;
    return norm => {
      if (total < 2) return 1.0;
      const c = Math.max(1, count.get(norm) || 1);
      return Math.max(0, Math.min(1, Math.log(total / c) / Math.log(total)));
    };
  }
  function phraseIndex(all) {
    const seq = all.map(w => w.norm), at = new Map();
    seq.forEach((w, i) => { if (!at.has(w)) at.set(w, []); at.get(w).push(i); });
    return norms => (at.get(norms[0]) || []).filter(i => norms.every((n, j) => seq[i + j] === n)).length;
  }
  const round4 = x => { const r = Math.round(x * 1e4) / 1e4; return Number(r.toFixed(4)); };

  // ---------------------------------------------------------------- rounds at subtitle line breaks (one_video.candidates, round_of)
  function candidates(cues) {
    const out = [];
    for (let i = 0; i < cues.length - 1; i++) {
      const a = cues[i], b = cues[i + 1];
      if (!(a.timed_end && b.timed_start)) continue;
      const gap = b.start_ms - a.end_ms;
      if (gap > MAX_BREAK_MS || b.start_ms - STOP_MARGIN_MS <= a.start_ms + 300) continue;
      const nAns = words(b.text).length;
      if (!(MIN_ANSWER_WORDS <= nAns && nAns <= MAX_ANSWER_WORDS) || b.text.includes('[')) continue;
      let heard = [a];
      if (words(a.text).length < MIN_HEARD_WORDS && i > 0 && a.start_ms - cues[i - 1].end_ms <= JOIN_MS) heard = [cues[i - 1], a];
      if (heard.reduce((n, c) => n + words(c.text).length, 0) < MIN_HEARD_WORDS) continue;
      out.push([heard, b]);
    }
    return out;
  }
  function roundOf(heard, answer, file, rarity, count, id) {
    const hw = [].concat(...heard.map(cueWords)), aw = cueWords(answer);
    const last = hw[hw.length - 1], nxt = aw[0];
    let stop = Math.min(last.end_ms + STOP_TAIL_MS, nxt.start_ms - 10);
    stop = Math.max(stop, last.end_ms);
    stop = Math.min(stop, Math.min(...aw.map(w => w.start_ms)));
    stop = Math.trunc(Math.max(last.start_ms + 1, Math.min(stop, answer.start_ms - STOP_MARGIN_MS)));
    const ans = aw.map(w => ({ word: w.word, norm: w.norm, rarity: round4(rarity(w.norm)) }));
    const meanRarity = ans.reduce((n, a) => n + a.rarity, 0) / ans.length;
    const phraseCount = count(ans.map(a => a.norm));
    const problems = [];
    if (phraseCount >= STOCK_COUNT) problems.push(`a stock phrase (the answer is said ${phraseCount} times in the library)`);
    if (meanRarity < MIN_RARITY) problems.push('only everyday words');
    const heardNorms = new Set(hw.map(w => w.norm));
    if (ans.every(a => heardNorms.has(a.norm))) problems.push('only repeats what was already heard');
    if (hw.length < MIN_HEARD) problems.push('too little to go on');
    const round = {
      answer: ans, rarity: meanRarity, phrase_count: phraseCount, problems,
      public: { id, file, clip_start_ms: Math.max(0, hw[0].start_ms - LEAD_IN_MS), stop_ms: stop, heard_text: hw.map(w => w.word).join(' '), words_left: ans.length,
                difficulty: phraseCount <= 1 ? 'one of a kind' : `said ${phraseCount} times` },
    };
    round.base_points = 40.0 + 40.0 * round.rarity + 20.0 * Math.min(ans.length, 10) / 10.0;
    return round;
  }

  // ---------------------------------------------------------------- the watch plan (watch_along.plan)
  function tie(seed, atMs) {
    let h = 0x811C9DC5;
    for (const b of new TextEncoder().encode(`${seed}|${Math.trunc(atMs)}`)) h = Math.imul(h ^ b, 0x01000193) >>> 0;
    return h >>> 0;
  }
  function plan(cues, opts) {
    const rounds = opts.rounds, seed = opts.seed, file = opts.file || '';
    const endMs = Math.trunc(opts.end_ms || (cues.length ? Math.max(...cues.map(c => c.end_ms)) : 0));
    const pairs = candidates(cues).filter(([heard, ans]) => ans.start_ms - heard[heard.length - 1].end_ms >= PAUSE_WINDOW_MS
      && !(ans.start_ms < EDGE_MS || ans.end_ms > endMs - EDGE_MS));
    if (!pairs.length) throw new Error(`No pause fits a watch-along in these subtitles: a round needs a heard line, then at least ${(PAUSE_WINDOW_MS / 1000).toFixed(1)} s of quiet before a short answer line, and none in the first or last two minutes.`);
    const all = [].concat(...cues.map(cueWords));
    const rarity = frequencies(all), count = phraseIndex(all);
    const built = pairs.map(([heard, ans], k) => ({ bad: 0, tie: tie(seed, ans.start_ms), heardEnd: heard[heard.length - 1].end_ms, ansStart: ans.start_ms,
      round: roundOf(heard, ans, file, rarity, count, `w${tie(seed + '#id', ans.start_ms).toString(16).padStart(8, '0')}`), k }));
    built.forEach(b => { b.bad = b.round.problems.length; });
    built.sort((a, b) => a.bad - b.bad || a.tie - b.tie || a.k - b.k);
    const picked = [], said = new Set();
    for (const b of built) {
      if (picked.length >= rounds) break;
      const key = b.round.answer.map(a => a.norm).join('\u0000');
      if (said.has(key) || picked.some(p => Math.abs(b.ansStart - p.answer_at_ms) < SPACING_MS)) continue;
      picked.push({ round: b.round, pause_at_ms: Math.trunc(Math.min(b.heardEnd + PAUSE_LEAD_MS, b.ansStart - Math.floor(PAUSE_WINDOW_MS / 2))), answer_at_ms: Math.trunc(b.ansStart) });
      said.add(key);
    }
    return picked.sort((a, b) => a.pause_at_ms - b.pause_at_ms);
  }

  // ---------------------------------------------------------------- the clock and the host view (watch_along.WatchClock, view)
  class WatchError extends Error {}
  function parseTime(text) {
    const s = String(text == null ? '' : text).trim();
    const bad = () => new WatchError(`'${s.slice(0, 20)}' is not a time. Type the time your TV shows, like 12:30 or 1:02:03.`);
    const parts = s.split(':');
    if (!s || parts.length > 3 || parts.some(p => p.trim() === '')) throw bad();
    if (!parts.every((p, i) => i === parts.length - 1 ? /^\s*(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)\s*$/.test(p) : /^\s*[0-9]+\s*$/.test(p))) throw bad();          // digits only, as the engine
    const sec = Number(parts[parts.length - 1]), mins = parts.length >= 2 ? Number(parts[parts.length - 2]) : 0, hours = parts.length === 3 ? Number(parts[0]) : 0;
    if ((parts.length >= 2 && sec >= 60) || (parts.length === 3 && mins >= 60)) throw bad();
    return Math.round(((hours * 60 + mins) * 60 + sec) * 1000);
  }
  function showTime(t) {
    const s = Math.floor(Math.max(0, Math.trunc(t)) / 1000), h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60, sec = s % 60;
    const two = n => String(n).padStart(2, '0');
    return h ? `${h}:${two(m)}:${two(sec)}` : `${m}:${two(sec)}`;
  }
  class WatchClock {          // no speed is ever guessed (GEO 11-29): a Set while playing re-syncs to the TV and says how far off it was
    constructor(now) { this.now = now || (() => performance.now() / 1000); this.known = false; this.running = false; this.rate = 1.0; this._tv = 0; this._wall = 0; this.note = ''; }
    tvMs() { if (!this.known) return 0; if (!this.running) return Math.trunc(this._tv); return Math.trunc(this._tv + (this.now() - this._wall) * 1000); }
    setTime(tvMs) {
      tvMs = Math.trunc(tvMs);
      if (tvMs < 0) throw new WatchError('A time on the TV is never below 0:00.');
      this.note = '';
      if (this.running) {
        const off = tvMs - this.tvMs();
        if (Math.abs(off) >= RESYNC_NOTE_MS) this.note = `The clock was ${(Math.abs(off) / 1000).toFixed(1)} s ${off > 0 ? 'behind' : 'ahead of'} the TV. It now follows the TV.`;
      }
      this._tv = tvMs; this._wall = this.now(); this.known = true;
    }
    playing() {
      if (!this.known) throw new WatchError('Type the time your TV shows first (pause the TV, read the time, type it).');
      if (!this.running) { this._wall = this.now(); this.running = true; }
    }
    paused() { if (this.running) { this._tv = this.tvMs(); this.running = false; } }
  }
  function view(clock, upcoming) {
    const tv = clock.tvMs();
    const out = { known: clock.known, running: clock.running, tv: showTime(tv), tv_ms: tv, rate: Math.round(clock.rate * 1e4) / 1e4, note: clock.note, left: upcoming.length };
    const nxt = upcoming.find(([, a]) => a > tv), missed = upcoming.filter(([, a]) => a <= tv).length;
    out.missed = missed;
    if (!nxt) return Object.assign(out, { state: 'done', say: missed ? "The rest of this episode's rounds have gone by." : 'No more rounds in this episode.' });
    const [p] = nxt;
    Object.assign(out, { pause_at: showTime(p), pause_at_ms: p });
    if (!clock.known) Object.assign(out, { state: 'unset', say: 'Pause the TV, type the time it shows, press Set, then press Playing as you press play.' });
    else if (!clock.running) Object.assign(out, { state: 'paused', say: `Paused at ${showTime(tv)}. Press Playing as you press play on the TV. Next pause at ${showTime(p)}.` });
    else if (tv < p - WARN_MS) Object.assign(out, { state: 'waiting', wait_s: Math.trunc((p - tv) / 1000), say: `Next pause at ${showTime(p)}, in ${showTime(p - tv)}.` });
    else if (tv < p) { const n = Math.max(1, Math.trunc((p - tv + 999) / 1000)); Object.assign(out, { state: 'soon', wait_s: n, say: `Pause in ${n}...` }); }
    else Object.assign(out, { state: 'now', say: 'Pause the TV NOW, then press Deal the round.' });
    return out;
  }
  function tooEarly(tv, pauseAt) {
    if (tv >= pauseAt - DEAL_EARLY_MS) return null;
    return `Not yet: the next pause is at ${showTime(pauseAt)}, in ${showTime(pauseAt - tv)}. Deal the round when this screen says Pause the TV NOW.`;
  }
  // ---------------------------------------------------------------- Find by words (Ryagram ryagram/games/watch_sync.py): the host pauses the TV and types the last
  // words they heard; the spot is found in the episode's subtitle words. Nothing is sent: the words are matched in this page.
  const SYNC = { MIN_WORDS: 4, MAX_WORDS: 40, MIN_SCORE: 0.6, MIN_MARGIN: 0.2, SEPARATE_MS: 20000, REACTION_MS: 1000 };
  const S_MATCH = 2.0, S_NEAR = 1.4, S_CLOSE = 1.0, S_MISS = -1.0, S_GAP = -1.0;
  function oneLetter(a, b) {
    if (a === b || Math.abs(len(a) - len(b)) > 1) return false;
    const x = [...a], y = [...b];
    if (x.length === y.length) { let d = 0; for (let i = 0; i < x.length; i++) if (x[i] !== y[i]) d++; return d === 1; }
    const [s, t] = x.length < y.length ? [x, y] : [y, x];
    for (let i = 0; i < t.length; i++) if (t.slice(0, i).concat(t.slice(i + 1)).join('') === s.join('')) return true;
    return false;
  }
  function simWord(h, t, keys) {
    if (h === t) return S_MATCH;
    const kh = keys(h), kt = keys(t);
    if (kh.some(k => kt.includes(k))) return S_NEAR;
    if (Math.min(len(h), len(t)) >= 4 && oneLetter(h, t)) return S_CLOSE;
    return S_MISS;
  }
  function timeline(cues) { return [].concat(...cues.map(cueWords)); }
  function typedWords(text) { const norm = Score().normalizeWord; return words(String(text == null ? '' : text)).map(norm).filter(Boolean); }
  function match(text, cues, opts) {
    opts = opts || {};
    let heard = typedWords(text);
    if (heard.length < SYNC.MIN_WORDS) return { ok: false, why: `Type at least ${SYNC.MIN_WORDS} words you just heard (you typed ${heard.length}).` };
    heard = heard.slice(-SYNC.MAX_WORDS);
    const T = opts.words || timeline(cues);
    if (!T.length) return { ok: false, why: "This episode has no subtitle words to match." };
    const kc = new Map(), keys = w => { if (!kc.has(w)) kc.set(w, Score().looseKeys(w)); return kc.get(w); };
    const n = heard.length, m = T.length, norms = T.map(w => w.norm), memo = new Map();
    let prev = new Array(m + 1).fill(0);
    for (let i = 1; i <= n; i++) {
      const cur = new Array(m + 1).fill(0); cur[0] = prev[0] + S_GAP;
      const h = heard[i - 1];
      let row = memo.get(h);
      if (!row) { const sims = new Map(); row = norms.map(t => { if (!sims.has(t)) sims.set(t, simWord(h, t, keys)); return sims.get(t); }); memo.set(h, row); }
      for (let j = 1; j <= m; j++) {
        const a = prev[j - 1] + row[j - 1], b = prev[j] + S_GAP, c = cur[j - 1] + S_GAP;
        cur[j] = a >= b && a >= c ? a : (b >= c ? b : c);
      }
      prev = cur;
    }
    let top = -Infinity; for (let j = 1; j <= m; j++) if (prev[j] > top) top = prev[j];
    const ties = []; for (let j = 1; j <= m; j++) if (prev[j] >= top - 1e-9) ties.push(j);
    const hint = opts.hint_ms;
    let best = ties[ties.length - 1];
    if (hint != null) { best = ties[0]; for (const j of ties) if (Math.abs(T[j - 1].end_ms - hint) < Math.abs(T[best - 1].end_ms - hint)) best = j; }
    const most = S_MATCH * n, score = prev[best] / most, at = T[best - 1].end_ms;
    let other = null; for (let j = 1; j <= m; j++) if (Math.abs(T[j - 1].end_ms - at) >= SYNC.SEPARATE_MS && (other === null || prev[j] > other)) other = prev[j];
    other = (other === null ? 0 : other) / most;          // as the engine: the best spot elsewhere, even when it scores below zero
    if (score < SYNC.MIN_SCORE) return { ok: false, why: "Those words are not in this episode's subtitles (or not close enough). Type the last words you heard, as they were said." };
    if (score - other < SYNC.MIN_MARGIN) return { ok: false, why: 'Those words are said more than once in this episode. Type a few more words, or type the time the TV shows.' };
    const nxt = best < m ? T[best].start_ms : null;
    const tv = nxt == null ? at + SYNC.REACTION_MS : Math.max(at, Math.min(at + SYNC.REACTION_MS, nxt));
    return { ok: true, tv_ms: Math.trunc(tv), words_end_ms: Math.trunc(at), score: Math.round(score * 1000) / 1000, margin: Math.round((score - other) * 1000) / 1000 };
  }

  function fromFile(text, opts) {
    const cues = cuesFromSubtitles(text, opts && opts.shift_ms);
    if (cues.length < MIN_CUES) throw new WatchError(`This subtitle file has only ${cues.length} spoken line(s). Pick another subtitle file (.srt or .vtt).`);
    return plan(cues, opts);
  }

  window.ryagramGameWatch = Object.freeze({ parseSubtitles, cleanText, cuesFromSubtitles, cueWords, candidates, plan, tie, parseTime, showTime, WatchClock, WatchError, view, fromFile, tooEarly, match, timeline, typedWords, SYNC,
    PAUSE_WINDOW_MS, EDGE_MS, SPACING_MS });
})();
