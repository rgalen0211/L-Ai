// The song screens of the desktop maker (NEXT-WEB 121): paste the words, choose the music, see every word placed on its beat with who says it, hear any line, swap a clip from the other takes,
// and see plainly which words are built from sounds or are a stated gap. The engine side is CONNECT 111; this page draws the plan it returns (song-model.js) and sends the person's choices back.
// One host object (docs/maker-song-host-contract.md): pickTrack / pickGuide / build / hear / load / save / render / back. ?fixture uses a made-up build with no maker. No innerHTML anywhere.
(function () {
  'use strict';
  const M = window.ryagramSongModel;

  // The maker's own host. The merged page (the compilation page, song mode) hands it ITS token and its own way back: apiHost({ token, back }); the song page on its own reads the token the same way maker.js does.
  function apiHost(o) {
    o = o || {};
    const token = typeof o.token === 'string' ? o.token : (new URLSearchParams(location.search).get('t') || (function () { try { return sessionStorage.getItem('maker-token') || ''; } catch (e) { return ''; } }()));
    if (typeof o.token !== 'string') { try { sessionStorage.setItem('maker-token', token); } catch (e) { /* works without it */ } }
    const call = async (path, body) => {
      const r = await fetch(path, { method: body === undefined ? 'GET' : 'POST', headers: { 'X-Maker-Token': token, 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) });
      const j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(j.error || 'The maker did not answer. Is it still open?');
      return j;
    };
    let lastSound = null, lastFilm = null;
    return {
      name: 'maker',
      practiceLyrics: null,
      async pickTrack() { return call('/api/song/track', {}); },
      async pickGuide() { return call('/api/song/guide', {}); },
      async pickVideos() { return call('/api/song/videos', {}); },
      async pickFolder() { return call('/api/song/folder', {}); },
      async build(req) { return call('/api/song/build', req); },
      async hear(req) {                                             // the token travels in a header, never in an address; the sound is played from a blob: address
        const r = await call('/api/song/hear', req);
        if (r && typeof r.why === 'string' && r.why) return { why: r.why };
        if (!r || !r.url) return null;
        const res = await fetch(r.url, { headers: { 'X-Maker-Token': token } });
        if (!res.ok) throw new Error('The maker could not give the sound.');
        if (lastSound) URL.revokeObjectURL(lastSound);
        lastSound = URL.createObjectURL(await res.blob());
        return { url: lastSound };
      },
      async load() { return (await call('/api/song')).plan; },
      async save(text) { return call('/api/song', { plan: JSON.parse(text) }); },
      async render(plan) { return call('/api/song/render', { plan }); },
      async film() {                                                // the film is fetched with the token in a header and played from a blob: address, as the sound is (no token in an address)
        const res = await fetch('/api/song/film', { headers: { 'X-Maker-Token': token } });
        if (!res.ok) throw new Error('The maker could not give the film.');
        if (lastFilm) URL.revokeObjectURL(lastFilm);
        lastFilm = URL.createObjectURL(await res.blob());
        return { url: lastFilm };
      },
      filmSource: () => ({ url: '/api/song/film', headers: { 'X-Maker-Token': token } }),      // the Share box reads the film from the maker's own door when the browser can share a file
      async openFolder() { return call('/api/open-folder', {}); },    // the maker's own route: it shows the last film it made, the page names no path
      back() { if (typeof o.back === 'function') return o.back(); location.href = '/?t=' + encodeURIComponent(token); return true; },
    };
  }
  let host = null;
  const loadScript = src => new Promise((ok, no) => { const el = document.createElement('script'); el.src = src; el.onload = ok; el.onerror = () => no(new Error('The practice build could not be loaded.')); document.head.append(el); });

  const S = { lyrics: '', speedCap: '', forge: true, withoutId: null, videos: [], folders: [], track: null, guide: null, plan: null, sel: null, msg: '', building: false, rendering: false, dirty: false, heard: [], audio: null };
  // The ids of this board carry a prefix when it is mounted inside the compilation page (PFX = 'song-': that page has its own build, cancel, words, plan), and none on its own page.
  let PFX = '';
  const $ = id => document.getElementById(PFX + id);
  const mm = M.mmss;

  function h(tag, attrs) {
    const el = document.createElement(tag);
    const plain = attrs && typeof attrs === 'object' && !(attrs instanceof Node) && !Array.isArray(attrs);
    if (plain) {
      for (const k of Object.keys(attrs)) {
        const v = attrs[k];
        if (v === false || v === null || v === undefined) continue;
        if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2), v);
        else if (k === 'value') el.value = v;
        else if (k === 'checked' || k === 'disabled' || k === 'hidden' || k === 'selected') { if (v) el.setAttribute(k, ''); }
        else el.setAttribute(k, v === true ? '' : (k === 'id' || k === 'for' || k === 'aria-describedby') ? PFX + String(v) : String(v));
      }
    }
    for (let i = plain ? 2 : 1; i < arguments.length; i++) for (const k of [arguments[i]].flat(Infinity)) if (k !== null && k !== undefined && k !== false) el.append(k instanceof Node ? k : document.createTextNode(String(k)));
    return el;
  }
  // Appends children the way h() does: a null, undefined or false is skipped (the browser's own append() would write the WORD 'null' for a null: the song page showed it twice, found 2026-10-26).
  // Every append on this page goes through here; tests/maker-song-null.test.mjs fails if a raw .append( comes back.
  const put = (el, ...kids) => { for (const k of kids.flat(Infinity)) if (k !== null && k !== undefined && k !== false) el.append(k instanceof Node ? k : document.createTextNode(String(k))); return el; };
  const PRACTICE_SOUND_WORDS = 'This is only a practice sound, not the real clip.';
  const NO_SOUND_WORDS = 'There is no sound for that here. Nothing was played.';
  // The one flow (FACES 12-07, the owner's walk): Plan my song, look at every word, Make my film. New words, for the owner's yes.
  const PLAN_BTN = 'Plan my song', PLAN_BUSY = 'Planning...', PLAN_AGAIN = 'Plan again', MAKE_BTN = 'Make my film';
  const PLANNING_SAY = 'Planning. This can take a few minutes for a long song.';
  const PLANNED_SAY = 'Your song is planned. Look at each line, then press Make my film.';
  const PLAN_TITLE = 'Planning your song', PLAN_STAGES = ['Looking up each of your words in your videos on this computer'];
  const MAKE_TITLE = 'Making your film', MAKE_STAGES = ['Saving your plan', 'Making the film on this computer. This can take several minutes for a long song.'];
  const FILM_TITLE = 'Your film', FILM_PATH_LABEL = 'Your film is saved here: ', OPEN_FOLDER_BTN = 'Open the folder', FOLDER_OPENED_WORDS = 'Opened the folder.';
  const FILM_NOPLAY_WORDS = 'The film could not be played here. It is saved at the place named above: use Open the folder.';
  const say = t => { const n = $('live'); if (n) n.textContent = t; };
  const err = t => { S.msg = t; const n = $('msg'); if (n) n.textContent = t; };

  // ---- hearing: the maker's audio for a line or a word, or (practice build) a tone for each word so the timing can be heard ----
  function stopAudio() { if (S.audio) { try { S.audio.close(); } catch (e) { /* already closed */ } S.audio = null; } const a = $('player'); if (a) a.pause(); }
  async function hear(req) {
    stopAudio();
    try {
      const r = await host.hear(req);
      if (r && r.url) { const a = $('player'); a.src = r.url; await a.play(); err(''); say('Playing.'); return; }
      if (r && typeof r.why === 'string' && r.why) { err(r.why); return; }      // the maker says why it cannot: that sentence is shown and nothing else is played
    } catch (e) { err(e.message); return; }
    if (host.practiceSound !== true) { err(NO_SOUND_WORDS); return; }          // only a page told it has no real sound (the practice build) may play tones
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) { err('This browser cannot play the practice sound.'); return; }
    say(PRACTICE_SOUND_WORDS);
    const ctx = new Ctx(); S.audio = ctx;
    const line = S.plan.lines[req.n - 1], words = req.kind === 'word' ? [line.words[req.i]] : line.words, t0 = words[0].beat_s;
    let count = 0;
    for (const w of words) {
      if (w.status === 'gap' || w.quiet) continue;
      const k = S.plan.cast.findIndex(c => c.id === w.speaker_id), o = ctx.createOscillator(), g = ctx.createGain();
      o.frequency.value = 220 * Math.pow(2, Math.max(0, k) / 4); o.connect(g); g.connect(ctx.destination);
      const at = ctx.currentTime + 0.05 + (w.beat_s - t0), len = Math.min(0.4, w.end_s - w.beat_s);
      g.gain.setValueAtTime(0.0001, at); g.gain.exponentialRampToValueAtTime(0.2, at + 0.02); g.gain.exponentialRampToValueAtTime(0.0001, at + len);
      o.start(at); o.stop(at + len + 0.05); count++;
    }
    S.heard.push({ kind: req.kind, n: req.n, i: req.i === undefined ? null : req.i, tones: count });
    say(PRACTICE_SOUND_WORDS + (count ? ' Playing a tone for each word that has a voice.' : ' There is nothing to play there.'));
  }

  // ---- the three steps ----
  function drawWords() {
    const box = $('s-words'); box.replaceChildren();
    const ta = h('textarea', { id: 'lyrics', rows: '7', 'aria-label': 'Your words, one line of the song per line', maxlength: '20000', 'data-key': 'lyrics', oninput: ev => { S.lyrics = ev.target.value; countNote(); } });
    ta.value = S.lyrics;
    put(box, h('h2', {}, '1. Your words'), h('p', { class: 'note' }, 'Paste or type the words of your song, one line of the song per line. Nothing is uploaded: the maker looks the words up in your own videos.'), ta,
      h('p', { id: 'count', class: 'note' }), host.practiceLyrics ? h('button', { type: 'button', 'data-key': 'practice', onclick: () => { S.lyrics = host.practiceLyrics; ta.value = S.lyrics; countNote(); } }, 'Use the practice words') : null);
    countNote();
  }
  function countNote() {
    const n = $('count'); if (!n) return;
    try { const l = M.parseLyrics(S.lyrics); n.textContent = `${l.length} line${l.length === 1 ? '' : 's'}, ${l.reduce((a, x) => a + M.wordsOf(x).length, 0)} words.`; } catch (e) { n.textContent = ''; }
  }
  function drawVideos() {
    const box = $('s-videos'); box.replaceChildren();
    const ul = h('ul', { class: 'list', 'aria-label': 'The folders and videos your words are found in' });
    S.folders.forEach(f => put(ul, h('li', {}, h('span', {}, h('strong', {}, f.name), ' ', M.folderNote(f)), h('button', { type: 'button', 'aria-label': `Take the folder ${f.name} out`, onclick: () => { S.folders = S.folders.filter(x => x.name !== f.name); S.videos = S.videos.filter(v => v.folder !== f.name); err(''); drawVideos(); say(`The folder ${f.name} was taken out.`); } }, 'Take out folder'))));
    S.videos.filter(v => !v.folder).forEach(v => put(ul, h('li', {}, h('span', {}, v.file_name), h('button', { type: 'button', 'aria-label': `Take ${v.file_name} out`, onclick: () => { S.videos = S.videos.filter(x => x.file_name !== v.file_name); err(''); drawVideos(); say(`${v.file_name} taken out.`); } }, 'Take out'))));
    const add = (r, folder) => { const have = new Set(S.videos.map(v => v.file_name)); S.videos = M.normalizeVideos(S.videos.concat(r.videos.filter(v => !have.has(v.file_name.replace(/\\/g, '/'))).map(v => folder ? { file_name: v.file_name, folder: folder.name } : { file_name: v.file_name }))); };
    put(box, h('h2', {}, '2. Your videos'), h('p', { class: 'note' }, 'Choose the videos, or whole folders of them, that the words are looked up in. The maker finds each word of your song being said in them, and nothing leaves this computer.'),
      S.videos.length ? ul : h('p', { class: 'note' }, 'No videos chosen yet.'),
      h('div', { class: 'row' },
        h('button', { type: 'button', id: 'pick-videos', 'data-key': 'pick-videos', onclick: async () => { try { const r = await host.pickVideos(); if (r && r.videos) { add(r, null); err(''); drawVideos(); say(`${S.videos.length} video${S.videos.length === 1 ? '' : 's'} chosen.`); } } catch (e) { err(e.message); } } }, S.videos.length ? 'Add more videos' : 'Choose your videos'),
        h('button', { type: 'button', id: 'pick-folder', 'data-key': 'pick-folder', onclick: async () => { try { const r = await host.pickFolder(); if (r && r.folder) { const f = M.normalizeFolder(r.folder); S.folders = S.folders.filter(x => x.name !== f.name).concat([f]); S.videos = S.videos.filter(v => v.folder !== f.name); add(r, f); err(''); drawVideos(); say(M.folderNote(f)); } } catch (e) { err(e.message); } } }, 'Choose a folder of videos')));
  }
  function drawMusic() {
    const box = $('s-music'); box.replaceChildren();
    put(box, h('h2', {}, '3. Your music'),
      h('p', { class: 'note' }, 'Choose the music the words will be sung over. If it has the singing in it, the maker finds each word’s beat from it. If you have a separate track of just the singing, add it too.'),
      h('div', { class: 'row' },
        h('button', { type: 'button', id: 'pick-track', 'data-key': 'pick-track', onclick: async () => { try { const r = await host.pickTrack(); if (r && r.track) { S.track = r.track; err(''); drawMusic(); say(`${r.track.file_name} chosen.`); } } catch (e) { err(e.message); } } }, S.track ? 'Choose a different track' : 'Choose your music'),
        S.track ? h('span', {}, `${S.track.file_name} (${mm(S.track.seconds)})`) : h('span', { class: 'note' }, 'No music chosen yet.')),
      h('div', { class: 'row' },
        h('button', { type: 'button', id: 'pick-guide', 'data-key': 'pick-guide', onclick: async () => { try { const r = await host.pickGuide(); if (r && r.guide) { S.guide = r.guide; err(''); drawMusic(); say(`${r.guide.file_name} chosen as the singing.`); } } catch (e) { err(e.message); } } }, S.guide ? 'Choose a different singing track' : 'Add a track of just the singing (optional)'),
        S.guide ? h('span', {}, S.guide.file_name) : null),
      h('div', { class: 'row' }, h('label', { for: 'speed-cap' }, 'Most a word may be sped up (1 to 6, blank for no limit) '),
        h('input', { type: 'number', id: 'speed-cap', 'data-key': 'speed-cap', min: '1', max: '6', step: '0.05', inputmode: 'decimal', value: S.speedCap, 'aria-describedby': 'speed-cap-note',
          oninput: e => { S.speedCap = e.target.value; } }),
        h('span', { class: 'note', id: 'speed-cap-note' }, 'A word said slowly in your videos is sped up to land on its beat. A limit makes the maker pick another take of that word when one needs less speeding up.')),
      h('p', {}, h('button', { type: 'button', id: 'build', class: 'primary', 'data-key': 'build', disabled: S.building || S.rendering, onclick: () => { S.forge = true; S.withoutId = null; build(); } }, S.building ? PLAN_BUSY : PLAN_BTN)));
  }
  async function build() {
    if (S.rendering) { err('A render is already running. Wait for it to finish.'); return; }
    let lines;
    try { lines = M.parseLyrics(S.lyrics); } catch (e) { err(e.message); return; }
    try { M.normalizeVideos(S.videos); } catch (e) { err(e.message); return; }
    if (!S.track) { err('Choose your music first.'); return; }
    try { M.speedCapField(S.speedCap); } catch (e) { err(e.message); return; }
    err(''); S.building = true; drawMusic(); drawStatus(); say(PLANNING_SAY); showProgress(PLAN_TITLE, PLAN_STAGES);
    try {
      const r = await host.build(Object.assign({ lines, videos: S.videos.map(v => ({ file_name: v.file_name })), folders: S.folders.map(f => ({ name: f.name })), track: S.track, guide: S.guide, forge: S.forge }, S.forge === false && S.withoutId ? { plan_id: S.withoutId } : {}, M.speedCapField(S.speedCap)));
      const noted = M.applyRefreshed(S, r.refreshed);                // a chosen folder that changed since it was chosen: its new count and sentence are shown with the folder
      S.plan = M.normalize(r.plan); S.heardVideos = Array.isArray(r.heard) ? r.heard.filter(x => x && typeof x.name === 'string' && typeof x.note === 'string') : []; S.sel = null; S.dirty = true; say((noted.length ? noted.join(' ') + ' ' : '') + PLANNED_SAY);
    } catch (e) { const t = e instanceof M.SongError ? e.message : (e.message || 'The build did not finish.'); err(t); showFailure(t); }
    S.building = false; if (!S.failed) clearFilm(); draw();
  }

  // ---- the board: summary, one lane of words per line, the detail of the chosen word ----
  function drawBoard() {
    const box = $('s-board'); box.replaceChildren();
    if (!S.plan) { box.hidden = true; return; }
    box.hidden = false;
    const sum = M.summarize(S.plan);
    put(box, h('h2', {}, '4. Your song, word by word'),
      h('ul', { class: 'sum', id: 'sum', 'aria-label': 'What the build found' }, sum.say.map(t => h('li', {}, t))),
      (S.heardVideos || []).length ? h('ul', { class: 'note', id: 'heard-videos', 'aria-label': 'Videos already heard' }, S.heardVideos.map(x => h('li', {}, x.name + ': ' + x.note))) : null,
      sum.built ? h('div', { class: 'row' }, h('button', { type: 'button', id: 'no-forge', 'data-key': 'no-forge', onclick: () => { S.forge = false; S.withoutId = S.plan.without_forged_plan_id || null; build(); } }, 'Make it without the words built from sounds'),
        h('span', { class: 'note' }, 'The film is then made with those beats quiet.')) : null,
      h('p', { class: 'note' }, 'Each box is a word on its beat. Press one to see who says it, where it comes from, and the other takes you can swap in. The preview and the film can differ a little: the render is the real thing.'));
    S.plan.lines.forEach(line => put(box, drawLine(line)));
    put(box, h('div', { class: 'make-bar', id: 'make-bar' },
      h('button', { type: 'button', id: 'render-bottom', class: 'primary big', 'data-key': 'render-bottom', disabled: S.rendering, onclick: render }, MAKE_BTN),
      h('button', { type: 'button', id: 'plan-again', 'data-key': 'plan-again', disabled: S.building || S.rendering, onclick: () => { S.forge = true; S.withoutId = null; build(); } }, PLAN_AGAIN)));
    drawDetail();
  }
  function chipLabel(line, i) {
    const w = line.words[i];
    return `Line ${line.n}, word ${i + 1}: ${w.w}. Beat ${mm(w.beat_s)}. ${w.status === 'gap' || w.quiet ? M.statusText(w) : `${M.speakerLabel(S.plan, w.speaker_id)}. ${M.statusText(w)}`}.${M.flags(S.plan, line, i).length ? ' Needs a look.' : ''} Press for details.`;
  }
  function drawLine(line) {
    const lane = h('div', { class: 'lane', role: 'group', 'aria-label': `Line ${line.n} on its beats` });
    line.words.forEach((w, i) => {
      const fl = M.flags(S.plan, line, i), sel = S.sel && S.sel.n === line.n && S.sel.i === i;
      const chip = h('button', { type: 'button', class: `chip st-${w.quiet ? 'quiet' : w.status}${fl.length ? ' flag' : ''}`, 'data-key': `chip-${line.n}-${i}`, 'data-n': line.n, 'data-i': i, 'aria-pressed': String(!!sel), 'aria-label': chipLabel(line, i),
        onclick: () => { S.sel = { n: line.n, i }; drawBoard(); const c = document.querySelector(`[data-key="chip-${line.n}-${i}"]`); if (c) c.focus(); say(`${w.w} chosen.`); } },
        h('span', { class: 'ct' }, mm(w.beat_s)), h('span', { class: 'cw' }, w.w),
        h('span', { class: 'cs' }, w.quiet ? 'quiet' : w.status === 'gap' ? 'gap' : M.speakerLabel(S.plan, w.speaker_id)),
        w.status === 'syllables' || w.status === 'phonemes' ? h('span', { class: 'cb' }, 'built from sounds') : null, fl.length ? h('span', { class: 'cf' }, 'check') : null);
      chip.style.minWidth = Math.max(86, Math.round((w.end_s - w.beat_s) * 150)) + 'px';
      put(lane, chip);
    });
    return h('section', { class: 'line', 'aria-label': `Line ${line.n}` }, h('div', { class: 'row' }, h('h3', {}, `Line ${line.n}: ${line.text}`),
      h('button', { type: 'button', 'data-key': `hear-line-${line.n}`, 'aria-label': `Hear line ${line.n}`, onclick: () => hear({ kind: 'line', n: line.n }) }, 'Hear this line')), lane,
      S.sel && S.sel.n === line.n ? h('div', { id: 'detail', class: 'detail', role: 'region', 'aria-label': 'The chosen word', 'aria-live': 'polite' }) : null);
  }
  function drawDetail() {
    const d = $('detail'); if (!d) return; d.replaceChildren();
    if (!S.sel) return;
    const line = S.plan.lines[S.sel.n - 1], w = line.words[S.sel.i], who = w.status === 'gap' || w.quiet ? null : M.speakerLabel(S.plan, w.speaker_id);
    put(d, h('h3', {}, `"${w.w}"${who ? `, said by ${who}` : ''}`));
    const facts = h('dl', { class: 'facts' }, h('dt', {}, 'Beat'), h('dd', {}, `${mm(w.beat_s)} to ${mm(w.end_s)} in your music`), h('dt', {}, 'What it is'), h('dd', {}, M.statusText(w)));
    if (w.status !== 'gap' && !w.quiet) {
      put(facts, h('dt', {}, 'Comes from'), h('dd', {}, `${w.file_name}, ${w.src_s.toFixed(1)} s to ${w.src_e.toFixed(1)} s`),
        h('dt', {}, 'Length'), h('dd', {}, w.stretch === 1 ? 'Used at its own length' : `Stretched or squeezed ${w.stretch.toFixed(1)} times to fit the beat`),
        ...(w.held_s ? [h('dt', {}, 'Held'), h('dd', {}, w.held_note || `The last picture is held ${w.held_s.toFixed(1)} s to fill the rest of the note`)] : []),
        h('dt', {}, 'On the beat'), h('dd', {}, w.offset_ms === null ? (w.offset_joined ? 'Runs on from the word before, so it was not measured: its sound starts before its own beat' : 'Not measured yet: the render reports how close each word lands') : Math.abs(w.offset_ms) <= M.OFF_BEAT_MS ? `Lands on the beat (${Math.abs(w.offset_ms)} ms ${w.offset_ms > 0 ? 'after' : 'before'})` : `Lands ${Math.abs(w.offset_ms)} ms ${w.offset_ms > 0 ? 'after' : 'before'} the beat`));
    }
    put(d, facts);
    const fl = M.flags(S.plan, line, S.sel.i);
    if (fl.length) put(d, h('ul', { class: 'warns', id: 'flags' }, fl.map(t => h('li', {}, t))));
    put(d, h('div', { class: 'row' }, w.status !== 'gap' && !w.quiet ? h('button', { type: 'button', 'data-key': 'hear-word', onclick: () => hear({ kind: 'word', n: S.sel.n, i: S.sel.i }) }, 'Hear this word') : null,
      h('button', { type: 'button', 'data-key': 'hear-line-d', onclick: () => hear({ kind: 'line', n: S.sel.n }) }, 'Hear this line')));
    if (w.status === 'gap') {
      put(d, h('p', {}, w.quiet ? 'This beat is left quiet.' : 'Nobody in the videos you chose says this word, and it cannot be built from sounds. The film leaves this beat quiet unless you change the words.'),
        h('div', { class: 'row' }, h('button', { type: 'button', 'data-key': 'quiet', onclick: () => change(() => M.ops.quiet(S.plan, S.sel.n, S.sel.i, !w.quiet), w.quiet ? 'Beat put back as a gap.' : 'Beat left quiet.') }, w.quiet ? 'Put it back as a gap' : 'Leave this beat quiet')),
        h('p', { class: 'note' }, 'To use a different word, change the words in step 1 and press Plan again.'));
    }
    if (w.alternatives.length) {
      const ul = h('ul', { class: 'list', 'aria-label': 'Other takes of this word' });
      w.alternatives.forEach(a => put(ul, h('li', {}, h('span', {}, `${M.speakerLabel(S.plan, a.speaker_id)}, ${a.file_name}, ${a.src_s.toFixed(1)} s${a.stretch === 1 ? '' : ` (${a.stretch.toFixed(1)} times its length)`}`),
        h('button', { type: 'button', 'aria-label': `Hear this other take, ${M.speakerLabel(S.plan, a.speaker_id)}`, onclick: () => hear({ kind: 'alt', n: S.sel.n, i: S.sel.i, id: a.id }) }, 'Hear it'),
        h('button', { type: 'button', class: 'primary', 'data-key': 'use-' + a.id, 'aria-label': `Use this other take, ${M.speakerLabel(S.plan, a.speaker_id)}`, onclick: () => change(() => M.ops.swap(S.plan, S.sel.n, S.sel.i, a.id), 'Swapped in the other take.') }, 'Use this one'))));
      put(d, h('h4', {}, 'Other takes of this word'), ul);
    } else if (w.status !== 'gap') put(d, h('p', { class: 'note' }, 'No other take of this word was found in your videos.'));
  }
  function change(fn, said) {
    try { S.plan = fn(); S.dirty = true; err(''); if (!S.rendering) clearFilm(); say(said); drawBoard(); drawStatus(); const k = S.sel && document.querySelector(`[data-key="chip-${S.sel.n}-${S.sel.i}"]`); if (k) k.focus(); } catch (e) { if (e instanceof M.SongError) { err(e.message); } else throw e; }
  }

  // ---- the top bar ----
  function drawStatus() { const sv = $('save'); if (sv) { sv.textContent = S.dirty ? 'Save my song' : 'Saved'; sv.disabled = !S.plan; } for (const id of ['render', 'render-bottom']) { const r = $(id); if (r) r.disabled = !S.plan || S.rendering; } for (const id of ['build', 'plan-again']) { const pb = $(id); if (pb) pb.disabled = S.building || S.rendering; } }
  async function save() { try { await host.save(M.stringify(S.plan)); S.dirty = false; err(''); say('Your song is saved.'); } catch (e) { err(e.message); } drawStatus(); }
  async function render() {
    if (S.rendering) { err('A render is already running. Wait for it to finish.'); return; }
    S.rendering = true; drawStatus(); say('Starting the render.'); showProgress(MAKE_TITLE, MAKE_STAGES);
    let done = null;
    try { await host.save(M.stringify(S.plan)); S.dirty = false; stageAt(1); const r = await host.render(S.plan); say(r.message || 'The render has started.'); done = r || {}; } catch (e) { err(e.message); showFailure(e.message); }
    S.rendering = false; drawStatus();
    if (done) await showFilm(done);
  }
  // ---- the progress card and the finished film, in their own panel under the plan (the render answers when it is done: nothing here knows a percent, so none is drawn; the clock is the page's own)
  let tick = null;
  const clockText = s => Math.floor(s / 60) + ':' + String(Math.floor(s % 60)).padStart(2, '0');
  function stopTick() { if (tick) { clearInterval(tick); tick = null; } }
  function clearFilm() { stopTick(); S.film = null; S.failed = false; const b = $('s-film'); if (b) { b.replaceChildren(); b.hidden = true; } }
  function showProgress(title, stages) {
    const box = $('s-film'); if (!box) return;
    clearFilm(); box.hidden = false;
    const t0 = Date.now(), clock = h('span', { id: 'clock', class: 'note', role: 'timer', 'aria-label': 'Time so far' }, '0:00');
    tick = setInterval(() => { clock.textContent = clockText((Date.now() - t0) / 1000); }, 1000);
    put(box, h('div', { id: 'progress', class: 'progress-card', role: 'group', 'aria-label': title }, h('div', { class: 'row' }, h('strong', {}, title), clock), h('progress', { 'aria-label': title }), h('ol', { class: 'stages' }, stages.map(s => h('li', {}, s)))));
    stageAt(0);
    try { box.scrollIntoView({ block: 'nearest' }); } catch (e) { /* no scrolling here */ }
  }
  function stageAt(k) { document.querySelectorAll('#' + PFX + 'progress li').forEach((li, j) => { li.className = j < k ? 'done' : j === k ? 'now' : ''; if (j === k) li.setAttribute('aria-current', 'step'); else li.removeAttribute('aria-current'); }); }
  function showFailure(text) {
    const box = $('s-film'); if (!box) return;
    clearFilm(); box.hidden = false; S.failed = true; put(box, h('p', { class: 'msg', id: 'film-failed' }, text));
  }
  async function showFilm(r) {
    const box = $('s-film'); if (!box) return;
    clearFilm(); box.hidden = false;
    const path = typeof r.path === 'string' ? r.path : '', made = typeof r.film === 'string' && r.film;
    S.film = { name: made || null, path };
    put(box, h('h2', {}, FILM_TITLE), h('p', { id: 'film-msg' }, r.message || ''), path ? h('p', { id: 'film-path' }, FILM_PATH_LABEL, h('code', {}, path)) : null);
    if (!made) return;
    const v = h('video', { id: 'film', controls: true, preload: 'metadata', 'aria-label': 'Your finished film' }), note = h('span', { class: 'note', id: 'folder-note', role: 'status' });
    put(box, v, h('div', { class: 'row' }, typeof host.openFolder === 'function' ? h('button', { type: 'button', id: 'open-folder', 'data-key': 'open-folder', onclick: async () => { try { await host.openFolder(); note.textContent = FOLDER_OPENED_WORDS; } catch (e) { note.textContent = e.message; } } }, OPEN_FOLDER_BTN) : null,
      window.ryagramShare ? window.ryagramShare.button({ name: made, source: typeof host.filmSource === 'function' ? host.filmSource() : null, openFolder: typeof host.openFolder === 'function' ? () => host.openFolder() : null }) : null, note));
    try { if (typeof host.film !== 'function') throw new Error('no film'); const f = await host.film(); if (S.film && S.film.name === made) v.src = f.url; } catch (e) { v.remove(); put(box, h('p', { class: 'note', id: 'film-noplay' }, FILM_NOPLAY_WORDS)); }
  }
  function draw() { drawWords(); drawVideos(); drawMusic(); drawBoard(); drawStatus(); }

  // The empty board a mount builds for itself inside another page (the song page on its own has the same nodes in song.html).
  function skeleton(root) {
    put(root, h('header', { class: 'top', id: 'top' }), h('p', { class: 'vh', id: 'live', role: 'status', 'aria-live': 'polite' }), h('p', { id: 'msg', class: 'msg', role: 'alert' }),
      h('section', { class: 'panel', id: 's-words', 'aria-label': 'Your words' }), h('section', { class: 'panel', id: 's-videos', 'aria-label': 'Your videos' }), h('section', { class: 'panel', id: 's-music', 'aria-label': 'Your music' }),
      h('section', { class: 'panel', id: 's-board', 'aria-label': 'Your song, word by word', hidden: true }), h('section', { class: 'panel', id: 's-film', 'aria-label': 'Your film', hidden: true }),
      h('audio', { id: 'player', preload: 'none' }), h('p', { class: 'note' }, 'Nothing here is uploaded. The words and the music stay on this computer, and only the render makes anything.'));
  }

  // start(): on its own page it takes the host itself (?fixture: the practice build; else the maker's). Mounted (opts.root) it takes the host the page gives, builds its own nodes in the root and prefixes every id.
  async function start(hostIn, opts) {
    opts = opts || {};
    try {
      if (typeof opts.idPrefix === 'string') PFX = opts.idPrefix;
      if (opts.root) { opts.root.classList.add('song-mount'); skeleton(opts.root); }
      if (hostIn) host = hostIn;
      else if (new URLSearchParams(location.search).has('fixture')) { await loadScript('fixture.js'); host = window.ryagramSongFixtureHost; } else host = apiHost();
      const top = $('top');
      put(top, opts.heading === false ? null : h('h1', {}, 'Make a song'), h('div', { class: 'row' },
        opts.noBack ? null : h('button', { id: 'back', type: 'button', onclick: () => { if (!host.back()) say('This is the practice build: there is no plan to go back to.'); } }, 'Back to Plan'),
        h('button', { id: 'save', type: 'button', onclick: save }, 'Save my song'), h('button', { id: 'render', type: 'button', class: 'primary', onclick: render }, MAKE_BTN)));
      let prior = null; try { prior = await host.load(); } catch (e) { put(top, h('p', { class: 'msg', role: 'alert' }, e.message)); return; }
      if (prior) { S.plan = M.normalize(prior); S.track = S.plan.track; S.guide = S.plan.guide; S.lyrics = S.plan.lines.map(l => l.text).join('\n'); S.videos = [...new Set(S.plan.lines.flatMap(l => l.words.filter(w => w.file_name).map(w => w.file_name)))].map(n => ({ file_name: n })); }
      draw();
      window.ryagramSong = { get plan() { return S.plan; }, get state() { return S; }, model: M, host, saveText: () => M.stringify(S.plan) };
      (opts.root || document.documentElement).setAttribute('data-ready', '1');
    } catch (e) { put($('top'), h('p', { class: 'msg', role: 'alert' }, e instanceof M.SongError ? e.message : 'The song page could not open: ' + e.message)); }
  }
  // The two ways in: ryagramSongMount(root, host, { idPrefix, heading, noBack }) for the compilation page, and the song page on its own (it has the nodes ready).
  let mounted = null;
  window.ryagramSongApiHost = apiHost;
  window.ryagramSongMount = (root, hostIn, opts) => { if (!mounted) mounted = start(hostIn, Object.assign({}, opts, { root })); return mounted; };
  if (document.getElementById('top') && document.getElementById('s-words')) start();
}());
