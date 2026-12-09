// The AMV board of the desktop maker (FACES 12-07, S1: "Make an AMV", Beta). Mounted inside the compilation page like the song board: ryagramAmvMount(root, host, { idPrefix, pollMs }).
// Steps: your music, your videos (a folder), the tick for the right to use them, Look first (the plan), Make it, Stop, the progress card, the film, Open the folder.
// The page never holds a path: the maker answers names, and the one path it shows is the finished film's. No innerHTML anywhere. Every id carries the prefix (amv-) so none collides with the page's own.
(function () {
  'use strict';
  const M = window.ryagramAmvModel, W = M.WORDS;

  // The maker's own host. The merged page hands it ITS token: apiHost({ token }).
  function apiHost(o) {
    o = o || {};
    const token = typeof o.token === 'string' ? o.token : (new URLSearchParams(location.search).get('t') || (function () { try { return sessionStorage.getItem('maker-token') || ''; } catch (e) { return ''; } }()));
    const call = async (path, body) => {
      const r = await fetch(path, { method: body === undefined ? 'GET' : 'POST', headers: { 'X-Maker-Token': token, 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) });
      const j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(j.error || W.notRunning);
      return j;
    };
    let lastFilm = null;
    return {
      name: 'maker',
      status: () => call('/api/amv/status'),
      pickSong: () => call('/api/amv/song', {}),
      pickFolder: () => call('/api/amv/folder', {}),
      rights: ok => call('/api/amv/rights', { ok: !!ok }),
      tempo: bpm => call('/api/amv/tempo', { bpm }),
      plan: () => call('/api/amv/plan', {}),
      build: planId => call('/api/amv/build', { plan_id: planId }),
      cancel: () => call('/api/amv/cancel', {}),
      openFolder: () => call('/api/amv/open-folder', {}),
      filmSource: () => ({ url: '/api/amv/film', headers: { 'X-Maker-Token': token } }),      // the Share box reads the film from the maker's own door when the browser can share a file
      async film() {                                                // fetched with the token in a header and played from a blob: address (no token in an address)
        const res = await fetch('/api/amv/film', { headers: { 'X-Maker-Token': token } });
        if (!res.ok) throw new Error(W.noPlay);
        if (lastFilm) URL.revokeObjectURL(lastFilm);
        lastFilm = URL.createObjectURL(await res.blob());
        return { url: lastFilm };
      },
    };
  }

  let PFX = 'amv-', host = null, POLL_MS = 800, mounted = null;
  const $ = id => document.getElementById(PFX + id);
  const ST = { st: null, timer: null, filmFor: null, openedNote: '' };

  function h(tag, attrs) {
    const el = document.createElement(tag);
    const plain = attrs && typeof attrs === 'object' && !(attrs instanceof Node) && !Array.isArray(attrs);
    if (plain) {
      for (const k of Object.keys(attrs)) {
        const v = attrs[k];
        if (v === false || v === null || v === undefined) continue;
        if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2), v);
        else if (k === 'checked' || k === 'disabled' || k === 'hidden') { if (v) el.setAttribute(k, ''); }
        else el.setAttribute(k, v === true ? '' : (k === 'id' || k === 'for' || k === 'aria-describedby') ? PFX + String(v) : String(v));
      }
    }
    for (let i = plain ? 2 : 1; i < arguments.length; i++) for (const k of [arguments[i]].flat(Infinity)) if (k !== null && k !== undefined && k !== false) el.append(k instanceof Node ? k : document.createTextNode(String(k)));
    return el;
  }
  // Appends children the way h() does: a null, undefined or false is skipped (the browser's own append() would write the WORD 'null' for a null).
  const put = (el, ...kids) => { for (const k of kids.flat(Infinity)) if (k !== null && k !== undefined && k !== false) el.append(k instanceof Node ? k : document.createTextNode(String(k))); return el; };
  const say = t => { const l = $('live'); if (l) l.textContent = t || ''; };
  const err = t => { const m = $('msg'); if (m) { m.textContent = t || ''; m.setAttribute('role', 'alert'); m.removeAttribute('data-kind'); } if (t) say(t); };
  const stopped = t => { const m = $('msg'); if (m) { m.textContent = t || ''; m.setAttribute('role', 'status'); m.setAttribute('data-kind', 'stopped'); } if (t) say(t); };   // a Stop is not a failure
  const setText = (id, t) => { const e = $(id); if (e) e.textContent = t; };

  function skeleton(root) {
    put(root, h('p', { class: 'vh', id: 'live', role: 'status', 'aria-live': 'polite' }), h('p', { id: 'msg', class: 'msg', role: 'alert' }),
      h('section', { class: 'panel', id: 's-music', 'aria-label': W.stepMusic }), h('section', { class: 'panel', id: 's-videos', 'aria-label': W.stepVideos }),
      h('section', { class: 'panel', id: 's-rights', 'aria-label': 'The right to use them' }), h('section', { class: 'panel', id: 's-tempo', 'aria-label': W.tempoLabel, hidden: true }), h('section', { class: 'panel', id: 's-plan', 'aria-label': W.planTitle, hidden: true }),
      h('section', { class: 'panel', id: 's-make', 'aria-label': 'Make it' }), h('section', { class: 'panel', id: 's-film', 'aria-label': W.filmTitle, hidden: true }),
      h('p', { class: 'note' }, W.local), M.SHOW_NOTICE ? h('p', { class: 'note', id: 'notice' }, M.NOTICE_DRAFT) : null);
  }
  async function act(fn) {                                          // one press: ask the maker, draw what it says, keep polling while it works
    err('');
    try { draw(await fn()); } catch (e) { err(e.message); await refresh(false); }
    schedule();
  }
  function build() {
    const music = $('s-music'), vids = $('s-videos'), rights = $('s-rights'), make = $('s-make'), tempo = $('s-tempo');
    put(music, h('h3', {}, W.stepMusic), h('div', { class: 'row' }, h('button', { type: 'button', id: 'pick-music', 'data-key': 'pick-music', onclick: e => { if (e && e.isTrusted === false) return; act(() => host.pickSong()); } }, W.pickMusic), h('span', { id: 'music-name' }, W.noMusic)));
    put(vids, h('h3', {}, W.stepVideos), h('div', { class: 'row' }, h('button', { type: 'button', id: 'pick-folder', 'data-key': 'pick-folder', onclick: e => { if (e && e.isTrusted === false) return; act(() => host.pickFolder()); } }, W.pickFolder), h('span', { id: 'folder-name' }, W.noFolder)));
    put(rights, h('label', { for: 'tick' }, h('input', { type: 'checkbox', id: 'tick', 'data-key': 'tick', onchange: e => { if (e && e.isTrusted === false) { e.target.checked = !!(ST.st && ST.st.rights); return; } act(() => host.rights(!!e.target.checked)); } }), W.rights));
    put(tempo, h('label', { for: 'tempo' }, W.tempoLabel, h('input', { type: 'number', id: 'tempo', 'data-key': 'tempo', min: '40', max: '250', step: 'any', inputmode: 'decimal', 'aria-describedby': 'tempo-hint', onchange: e => { if (e && e.isTrusted === false) return; const r = M.parseTempo(e.target.value); if (!r.ok) { err(W.tempoBad); return; } err(''); act(() => host.tempo(r.value)); } })),
      h('p', { id: 'tempo-hint', class: 'note' }));
    put(make, h('div', { class: 'make-bar' }, h('button', { type: 'button', id: 'look', 'data-key': 'look', onclick: e => { if (e && e.isTrusted === false) return; act(() => host.plan()); } }, W.look),
      h('button', { type: 'button', id: 'make', class: 'primary', 'data-key': 'make', onclick: e => { if (e && e.isTrusted === false) return; const p = ST.st && ST.st.plan; if (p) act(() => host.build(p.plan_id)); } }, W.make),
      h('button', { type: 'button', id: 'stop', 'data-key': 'stop', onclick: e => { if (e && e.isTrusted === false) return; act(() => host.cancel()); } }, W.stop)));
  }
  function drawTempo(st, c) {
    const box = $('s-tempo'), t = st.tempo || {}, inp = $('tempo');
    if (!box || !inp) return;
    box.hidden = !t.show;
    inp.disabled = !c.tempo;
    if (!(document.activeElement && document.activeElement === inp)) inp.value = typeof t.bpm === 'number' ? String(t.bpm) : '';       // never overwrite what is being typed
    setText('tempo-hint', (t.show ? (M.tempoGuess(t.hint) + ' ' + W.tempoHelp) : '').trim());
  }
  function drawPlan(st) {
    const box = $('s-plan');
    box.replaceChildren();
    if (!st.plan) { box.hidden = true; return; }
    box.hidden = false;
    const fx = M.effectsLine(st.plan);
    put(box, h('h3', {}, W.planTitle), h('p', { class: 'note' }, W.planHint), h('ul', { class: 'plan', id: 'plan-lines' }, M.planLines(st.plan).map(t => h('li', {}, t)), fx ? h('li', {}, fx) : null),
      (st.plan.warnings || []).length ? h('ul', { class: 'warns', id: 'plan-warns' }, st.plan.warnings.map(t => h('li', {}, t))) : null);
  }
  function drawFilm(st) {
    const box = $('s-film');
    if (st.state === 'building' || st.state === 'planning') {       // the progress card: the stage, the clip, a bar, and Stop beside it
      ST.filmFor = null; box.hidden = false; box.replaceChildren();
      const pr = st.progress, head = M.cardHeading(st), bar = h('progress', { 'aria-label': head }), pb = M.progressBar(pr), sn = M.stopNote(st);
      if (pb) { bar.setAttribute('max', String(pb.max)); bar.setAttribute('value', String(pb.value)); }       // no value = an indeterminate bar
      put(box, h('div', { id: 'progress', class: 'progress-card', role: 'group', 'aria-label': head }, h('strong', {}, head), bar, h('p', { id: 'progress-line', class: 'note' }, M.progressLine(pr)), sn ? h('p', { id: 'stop-note', class: 'note' }, sn) : null));
      return;
    }
    if (st.state === 'done' && st.film) {
      if (ST.filmFor === st.film) return;
      ST.filmFor = st.film; box.hidden = false; box.replaceChildren(); ST.openedNote = '';
      const v = h('video', { id: 'film', controls: true, preload: 'metadata', 'aria-label': 'Your finished film' }), note = h('span', { class: 'note', id: 'folder-note', role: 'status' });
      put(box, h('h3', {}, W.filmTitle), h('p', { id: 'film-msg' }, st.message || ''), st.path ? h('p', { id: 'film-path' }, W.filmPath, h('code', {}, st.path)) : null, v,
        h('div', { class: 'row' }, h('button', { type: 'button', id: 'open-folder', 'data-key': 'open-folder', onclick: async () => { try { await host.openFolder(); note.textContent = W.folderOpened; } catch (e) { note.textContent = e.message; } } }, W.openFolder),
          window.ryagramShare ? window.ryagramShare.button({ name: st.film, source: typeof host.filmSource === 'function' ? host.filmSource() : null, openFolder: () => host.openFolder() }) : null, note));
      const name = st.film;
      host.film().then(f => { if (ST.filmFor === name) v.src = f.url; }).catch(() => { v.remove(); put(box, h('p', { class: 'note', id: 'film-noplay' }, W.noPlay)); });
      return;
    }
    ST.filmFor = null; box.replaceChildren(); box.hidden = true;
  }
  function draw(st) {
    if (!st || typeof st !== 'object') return;
    ST.st = st;
    const c = M.can(st);
    setText('music-name', st.song ? 'Your music: ' + st.song : W.noMusic);
    setText('folder-name', st.folder ? 'Your folder: ' + st.folder : W.noFolder);
    const tick = $('tick'); if (tick) { tick.checked = !!st.rights; tick.disabled = !c.tick; }
    for (const [id, on] of [['pick-music', c.choose], ['pick-folder', c.choose], ['look', c.look], ['make', c.make], ['stop', c.stop]]) { const b = $(id); if (b) b.disabled = !on; }
    const lbl = $('pick-music'); if (lbl) lbl.textContent = st.song ? W.pickMusicAgain : W.pickMusic;
    const fl = $('pick-folder'); if (fl) fl.textContent = st.folder ? W.pickFolderAgain : W.pickFolder;
    drawTempo(st, c);
    drawPlan(st); drawFilm(st);
    if (st.message && st.state === 'failed') err(st.message); else if (st.state === 'cancelled') stopped(st.message); else if (st.state === 'done') say(st.message);
  }
  async function refresh(show) { try { const st = await host.status(); draw(st); } catch (e) { if (show !== false) err(e.message); } }
  function schedule() {
    if (ST.timer) { clearTimeout(ST.timer); ST.timer = null; }
    if (ST.st && ST.st.busy) ST.timer = setTimeout(async () => { ST.timer = null; await refresh(true); schedule(); }, POLL_MS);
  }
  async function start(hostIn, opts) {
    opts = opts || {};
    try {
      if (typeof opts.idPrefix === 'string') PFX = opts.idPrefix;
      if (typeof opts.pollMs === 'number') POLL_MS = opts.pollMs;
      if (opts.root) { opts.root.classList.add('amv-mount'); skeleton(opts.root); }
      host = hostIn || apiHost();
      build();
      draw({ state: 'idle', busy: false, song: null, folder: null, rights: false, plan: null });
      await refresh(true); schedule();
      window.ryagramAmv = { get state() { return ST.st; }, host, model: M };
      (opts.root || document.documentElement).setAttribute('data-ready', '1');
    } catch (e) { if (opts.root) put(opts.root, h('p', { class: 'msg', role: 'alert' }, W.notRunning)); }
  }
  window.ryagramAmvApiHost = apiHost;
  window.ryagramAmvMount = (root, hostIn, opts) => { if (!mounted) mounted = start(hostIn, Object.assign({}, opts, { root })); return mounted; };
}());
