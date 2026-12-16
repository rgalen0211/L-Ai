(function () {
  'use strict';
  const T = new URLSearchParams(location.search).get('t') || (function () { try { return sessionStorage.getItem('maker-token') || ''; } catch (e) { return ''; } }());
  try { sessionStorage.setItem('maker-token', T); } catch (e) { /* works without it */ }
  const $ = id => document.getElementById(id);
  let fxLoaded = false;
  let V = null, poll = null, run = null, audio = null, guideNotes = [], mic = null;
  const W_MIC_DENIED = 'This computer\'s microphone is blocked for this page. Allow the microphone in the browser (the icon at the left of the address bar), then press Start again.';
  const W_MIC_NONE = 'This computer has no microphone this page can use. Plug one in, or use your phone.';
  const W_MIC_ON = 'Recording on this computer. Press Stop the words when you are done.';
  const W_MIC_SENDING = 'Saving the recording...';
  const W_MIC_SENT = 'Recorded. Press Score.';
  // this computer's microphone (karaoke walk notes 12-06): audio only, and the browser's echo cancelling OFF so the count-in is heard in the take
  const MIC_ASK = { audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false }, video: false };
  async function sendMic(blob) {
    say(W_MIC_SENDING);
    try {
      const r = await fetch('/api/karaoke/sing/take', { method: 'POST', headers: { 'X-Maker-Token': T, 'Content-Type': blob.type || 'audio/webm' }, body: blob });
      let j = {}; try { j = await r.json(); } catch (e) { j = {}; }
      if (!r.ok) throw new Error(j.error || 'Something went wrong.');
      paint(j); say(W_MIC_SENT);
    } catch (e) { say(e.message); }
  }
  async function micStart() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || !window.MediaRecorder) { say(W_MIC_NONE); return; }
    let stream;
    try { stream = await navigator.mediaDevices.getUserMedia(MIC_ASK); } catch (e) { say(e && (e.name === 'NotAllowedError' || e.name === 'SecurityError') ? W_MIC_DENIED : W_MIC_NONE); return; }
    if (!stream.getAudioTracks().length || stream.getVideoTracks().length) { stream.getTracks().forEach(t => t.stop()); say(W_MIC_NONE); return; }
    const chunks = [], rec = new MediaRecorder(stream);
    rec.ondataavailable = ev => { if (ev.data && ev.data.size) chunks.push(ev.data); };
    rec.onstop = () => { stream.getTracks().forEach(t => t.stop()); mic = null; sendMic(new Blob(chunks, { type: rec.mimeType || 'audio/webm' })); };
    mic = rec; rec.start(1000); say(W_MIC_ON);
    start();                                   // the count-in is scheduled after the recorder has started, so it is inside the take
  }
  // PHONE-STATE-BEGIN
  // What the phone says about itself (from the room: {s, lvl, why, age_s}) turned into words, a level, and whether Start may be pressed. Pure: the page test runs it in node.
  function phoneView(live) {
    const WHY = 'Start waits until the phone says it is recording.';
    const r = { text: '', level: null, canStart: false, why: WHY, alert: false };
    if (!live) { r.text = 'Waiting for the phone to join. On the phone, open the address and type the code.'; return r; }
    const s = live.s, quiet = typeof live.age_s === 'number' && live.age_s > 5;
    if (s === 'recording') {
      if (quiet) { r.text = 'The phone has gone quiet. It may have locked, a call may have come in, or the page was closed. Look at the phone.'; r.alert = true; r.why = 'Start waits: the phone has gone quiet.'; return r; }
      r.canStart = true; r.why = '';
      if (typeof live.lvl === 'number' && isFinite(live.lvl)) { r.text = 'Phone recording'; r.level = Math.max(0, Math.min(1, live.lvl)); }
      else r.text = 'Phone recording (its level meter is not available, the recording is still being made)';      // never a flat bar shown as if it worked
      return r;
    }
    if (s === 'blocked') {
      const NAME = { 'chrome-ios': 'Chrome', 'safari-ios': 'Safari', 'firefox-ios': 'Firefox', 'edge-ios': 'Edge', 'chrome-android': 'Chrome', 'samsung-android': 'Samsung Internet', 'firefox-android': 'Firefox' }, nm = NAME[live.br];
      r.text = nm ? 'The phone\'s microphone is blocked: allow the microphone for ' + nm + ' on the phone, then reload.' : 'The phone\'s microphone is blocked: see the phone.';      // the browser is named when the phone said which one it is
      r.alert = true; r.why = 'Start waits: the phone\'s microphone is blocked.'; return r;
    }
    if (s === 'stopped') {
      if (live.why === 'early') { r.text = 'The phone\'s recording stopped early: the phone cut off the microphone. Look at the phone.'; r.alert = true; }
      else r.text = 'The phone stopped recording.';
      return r;
    }
    if (s === 'sent') { r.text = 'The phone sent its recording.'; return r; }
    r.text = s === 'allowed' ? 'The phone\'s microphone is allowed. Press Start recording on the phone.' : 'Phone joined. Press Start recording on the phone.';
    return r;
  }
  // PHONE-STATE-END
  async function api(path, body) {
    const r = await fetch(path, { method: body === undefined ? 'GET' : 'POST', headers: { 'X-Maker-Token': T, 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) });
    let j = {}; try { j = await r.json(); } catch (e) { j = {}; }
    if (!r.ok) throw new Error(j.error || 'Something went wrong.');
    return j;
  }
  // play the take on this computer (karaoke Beta list 12-06 item 2): fetched with the app's key, played from a blob, never kept by the page
  // GAMES 12-15: the same buttons play the take as sung or the voice-effect copy of it (sing-fx.js chooses which; that script is loaded only while the voice-effects switch is on)
  let takeUrl = null, takeAudio = null, stopAt = null, tlBar = null, playSrc = 'take';
  const PLAY_URL = { take: '/api/karaoke/sing/take-audio', fx: '/api/karaoke/sing/fx-audio' };
  document.addEventListener('sing-fx-source', ev => { playSrc = ev.detail === 'fx' ? 'fx' : 'take'; forgetTake(); });
  async function playTake(from, to) {
    try {
      if (!takeUrl) {
        const r = await fetch(PLAY_URL[playSrc], { headers: { 'X-Maker-Token': T } });
        if (!r.ok) { let j = {}; try { j = await r.json(); } catch (e) { j = {}; } throw new Error(j.error || 'Something went wrong.'); }
        takeUrl = URL.createObjectURL(await r.blob());
      }
      if (!takeAudio) { takeAudio = new Audio(); takeAudio.addEventListener('timeupdate', () => { if (tlBar) tlBar.moveHead(takeAudio.currentTime); if (stopAt !== null && takeAudio.currentTime >= stopAt) { takeAudio.pause(); stopAt = null; } }); }
      if (takeAudio.src !== takeUrl) takeAudio.src = takeUrl;
      stopAt = to; takeAudio.currentTime = from || 0; await takeAudio.play();
    } catch (e) { say(e && e.message ? e.message : 'This recording could not be played here.'); }
  }
  function forgetTake() { if (takeAudio) takeAudio.pause(); if (takeUrl) URL.revokeObjectURL(takeUrl); takeUrl = null; stopAt = null; }
  function p(text, cls) { const e = document.createElement('p'); if (cls) e.className = cls; e.textContent = text; return e; }
  function say(t) { $('msg').textContent = t || ''; }
  function paint(v) {
    V = v;
    $('s-title').textContent = v.title; $('s-intro').textContent = v.intro; $('s-spotify').textContent = v.spotify; $('s-rights').textContent = v.rights; $('s-beta').textContent = v.beta;
    $('n-lrc').textContent = v.names.lrc || v.none_chosen; $('b-lrc').textContent = v.names.lrc ? 'Change' : 'Choose a file';      // walk 3 note 2: the same control on both rows
    $('n-target').textContent = v.names.target || v.none_chosen; $('x-target').hidden = !v.names.target; $('b-target').textContent = v.names.target ? 'Change' : 'Choose a file';
    $('n-take').textContent = v.names.take ? ('Chosen: ' + v.names.take) : '';
    const ph = v.phone, open = !!(ph && ph.state !== 'closed');
    const pv = open ? phoneView(ph.phone_live) : null;
    $('phone').hidden = !open; $('b-phone').hidden = open; $('b-phone-off').hidden = !open;
    if (open) {
      $('p-addr').textContent = ph.address; $('p-code').textContent = ph.code;
      $('p-qr').hidden = $('p-qr-line').hidden = !ph.qr;
      if (ph.qr && $('p-qr').getAttribute('src') !== ph.qr) $('p-qr').setAttribute('src', ph.qr);
      $('p-state').textContent = ph.state === 'received' ? ('A recording arrived from the phone (about ' + ph.received_mb + ' MB). Press Score.') : pv.text;
      $('p-level-row').hidden = pv.level === null; if (pv.level !== null) $('p-level').value = pv.level;
      if (run && pv.alert) say(pv.text);      // a phone that goes quiet mid-song is said at once, not at the end
    }
    $('guide-row').hidden = !v.guide; $('guide-words').textContent = v.guide_words; if (!v.guide) $('guide').checked = false;
    const pt = v.part;                                                   // walk 4 (a): part of the song
    $('x-part').hidden = !pt; $('part-note').hidden = !pt; $('part-note').textContent = pt ? pt.note : '';
    if (pt && document.activeElement !== $('part-from') && document.activeElement !== $('part-to')) { $('part-from').value = pt.from; $('part-to').value = pt.to; }
    $('b-part').disabled = !v.names.lrc;
    $('b-start').disabled = !v.lines.length || (open && !pv.canStart);
    $('start-why').textContent = (open && v.lines.length && !pv.canStart) ? pv.why : '';
    const scorable = !!(v.names.lrc && v.has_take);                    // walk 3 note 1: nothing to score yet reads as such, not as a ready button
    $('b-score').disabled = !scorable || v.busy; $('b-score').textContent = scorable ? 'Score' : 'Sing first';
    $('b-done').hidden = !v.has_take;
    if (!v.has_take) forgetTake();
    if (playSrc === 'fx' && !(v.voicefx && v.voicefx.has_fx)) { playSrc = 'take'; forgetTake(); }    // the effect went with its take: play the take as sung
    if (v.voicefx && !fxLoaded) { fxLoaded = true; const sc = document.createElement('script'); sc.src = 'sing-fx.js'; document.body.append(sc); }
    document.dispatchEvent(new CustomEvent('sing-view', { detail: v }));
    $('back').href = '/karaoke?t=' + encodeURIComponent(T);
    if (open && !poll) poll = setInterval(() => api('/api/karaoke/sing').then(paint).catch(() => {}), 1000);      // the phone's state is shown live while the room is open
    if (!open && poll) { clearInterval(poll); poll = null; }
  }
  function beep(ctx, at, hz, len) {
    const o = ctx.createOscillator(), g = ctx.createGain();
    o.type = 'sine'; o.frequency.value = hz;
    g.gain.setValueAtTime(0, at); g.gain.linearRampToValueAtTime(0.5, at + 0.01); g.gain.setValueAtTime(0.5, at + len - 0.02); g.gain.linearRampToValueAtTime(0, at + len);
    o.connect(g); g.connect(ctx.destination); o.start(at); o.stop(at + len + 0.02);
  }
  function stopGuide() { guideNotes.forEach(o => { try { o.stop(); } catch (e) { /* already stopped */ } }); guideNotes = []; }
  // the guide (walk item 4): the tune's notes, quietly, on this computer only, from Go; off unless the person ticks it; the score never sees it
  function playGuide(ctx, go) {
    stopGuide();
    if (!V.guide || !$('guide').checked) return;
    const vol = V.guide_gain;
    V.guide.forEach(n => {
      const at = go + n[0], len = n[1] - n[0];
      if (len <= 0.02) return;
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.type = 'triangle'; o.frequency.value = 440 * Math.pow(2, (n[2] - 69) / 12);
      g.gain.setValueAtTime(0, at); g.gain.linearRampToValueAtTime(vol, at + 0.02); g.gain.setValueAtTime(vol, at + len - 0.03); g.gain.linearRampToValueAtTime(0, at + len);
      o.connect(g); g.connect(ctx.destination); o.start(at); o.stop(at + len + 0.02); guideNotes.push(o);
    });
  }
  function stopWords() {
    stopGuide();
    if (mic && mic.state !== 'inactive') mic.stop();
    if (run) { cancelAnimationFrame(run); run = null; }
    $('b-stop').hidden = true; $('b-start').hidden = false; $('stage').hidden = true;
  }
  function start() {
    const c = V.count, lines = V.lines;
    const Ctx = window.AudioContext || window.webkitAudioContext;
    audio = audio || new Ctx();
    const t0 = audio.currentTime + 0.3, go = t0 + c.beeps;
    for (let b = 0; b < c.beeps; b++) beep(audio, t0 + b, c.count_hz, c.beep_s);
    beep(audio, go, c.go_hz, c.beep_s);
    playGuide(audio, go);
    // the colour wipe (karaoke walk 12-05 item 3): one span per timed word when the file has <mm:ss.xx> word tags, else one span wiped smoothly over the line's time
    const parts = lines.map(l => {
      const ws = l.words && l.words.length ? l.words : [{ t: l.t, w: l.text }];
      return ws.map((w, i) => ({ t: w.t, end: i + 1 < ws.length ? ws[i + 1].t : l.end, w: w.w }));
    });
    const ol = $('words'); ol.replaceChildren(...parts.map(ps => {
      const li = document.createElement('li');
      ps.forEach(pt => { const s = document.createElement('span'); s.className = 'wipe'; s.textContent = pt.w; li.append(s); });
      return li;
    }));
    const paint = (k, now) => {
      if (k < 0 || !ol.children[k]) return;
      Array.from(ol.children[k].children).forEach((s, i) => {
        const pt = parts[k][i], span = Math.max(0.05, pt.end - pt.t);
        s.style.setProperty('--p', (Math.min(1, Math.max(0, (now - pt.t) / span)) * 100).toFixed(1) + '%');
      });
    };
    $('stage').hidden = false; $('b-start').hidden = true; $('b-stop').hidden = false;
    let cur = -1;
    const tick = () => {
      const now = audio.currentTime - go;
      $('count').textContent = now < 0 ? String(Math.ceil(-now)) : (now < 1.2 ? 'Go' : '');
      let k = -1; for (let i = 0; i < lines.length; i++) { if (lines[i].t <= now) k = i; }
      if (k !== cur) {
        cur = k;
        Array.from(ol.children).forEach((li, i) => { li.className = i === k ? 'now' : (i === k + 1 ? 'next' : (i < k ? 'done' : '')); });
        if (k >= 0 && ol.children[k]) ol.children[k].scrollIntoView({ block: 'center', behavior: 'smooth' });
      }
      paint(cur, now);
      const last = lines.length ? lines[lines.length - 1].t + 8 : 0;
      if (now > last) { stopWords(); return; }
      run = requestAnimationFrame(tick);
    };
    run = requestAnimationFrame(tick);
  }
  // the game-night tone (Kind or Roast and hype) is kept in this browser only; Kind sends nothing extra, so the plain result is exactly what it was
  const TONE_KEY = 'ryagram-karaoke-tone';
  const tone = () => ($('tone-roast').checked ? 'roast' : 'kind');
  $('tone-kind').checked = true;      // Kind is the default
  try { if (localStorage.getItem(TONE_KEY) === 'roast') { $('tone-roast').checked = true; $('tone-kind').checked = false; } } catch (e) { /* the default is Kind */ }
  ['tone-kind', 'tone-roast'].forEach(id => $(id).addEventListener('change', () => { try { localStorage.setItem(TONE_KEY, tone()); } catch (e) { /* not kept: still works this time */ } }));
  // TIMELINE-BEGIN
  // ONE bar for the whole take (Beta list 12-06): a segment per scored line, in the take's own time, the best line in orange, a line that could not be heard dim; pressing a segment plays that line.
  // Built from result.play = {best, total_s, lines: [{from_s, to_s, heard, best}]}; pure DOM building (no HTML strings), so the page test runs it in node.
  function timelineBar(r, play, onPlay, mk) {
    const total = Math.max(Number(play.total_s) || 0, 0.1), pct = s => Math.max(0, Math.min(100, s / total * 100));
    const wrap = mk('div'); wrap.className = 'tl'; wrap.id = 'timeline';
    wrap.setAttribute('role', 'group'); wrap.setAttribute('aria-label', 'The whole take, line by line. Press a part to hear it.');
    const track = mk('div'); track.className = 'tl-track';
    play.lines.forEach((ln, i) => {
      const seg = mk('button'); seg.type = 'button';
      seg.className = 'tl-seg' + (ln.heard ? '' : ' unheard') + (ln.best ? ' best' : '');
      const left = pct(ln.from_s), width = Math.max(0.6, pct(ln.to_s) - left);
      seg.style.setProperty('left', left.toFixed(2) + '%'); seg.style.setProperty('width', width.toFixed(2) + '%');
      const words = r.lines && r.lines[i] ? r.lines[i].words : '';
      seg.setAttribute('aria-label', words); seg.title = words;
      seg.addEventListener('click', ev => { if (ev.isTrusted) onPlay(ln.from_s, ln.to_s); });
      track.append(seg);
    });
    const head = mk('div'); head.className = 'tl-head'; head.id = 'tl-head'; head.style.setProperty('left', '0%'); track.append(head);
    wrap.append(track);
    wrap.moveHead = t => head.style.setProperty('left', pct(t).toFixed(2) + '%');
    return wrap;
  }
  // TIMELINE-END
  function showResult(r) {
    const box = $('result');
    box.replaceChildren(...(r.tone_open ? [p(r.tone_open, 'tone-line')] : []), p(r.timing_words, 'head'), p(r.pitch_words, 'head'), p(r.go_words, 'note'));
    if (r.bleed_words) box.append(p(r.bleed_words, 'note'));
    if (r.steady_words) box.append(p(r.steady_words));
    if (r.vibrato_words) box.append(p(r.vibrato_words));
    if (r.best_words) {
      const bp = p(r.best_words);
      if (r.play && r.play.best) { const b = document.createElement('button'); b.type = 'button'; b.className = 'link'; b.id = 'b-play-best'; b.textContent = 'Play my best line'; b.addEventListener('click', ev => { if (ev.isTrusted) playTake(r.play.best.from_s, r.play.best.to_s); }); bp.append(' ', b); }
      box.append(bp);
    }
    if (r.play && r.play.lines && r.play.lines.length && r.play.total_s) {
      tlBar = timelineBar(r, r.play, (from, to) => playTake(from, to), t => document.createElement(t)); box.append(tlBar);
      box.append(p('Orange is your best line. A dim part could not be heard clearly.', 'note'));
    } else tlBar = null;
    { const b = document.createElement('button'); b.type = 'button'; b.className = 'button secondary'; b.id = 'b-play-take'; b.textContent = 'Play my whole take'; b.addEventListener('click', ev => { if (ev.isTrusted) playTake(0, null); }); box.append(p('', 'play-row')); box.lastChild.append(b); }
    const h = document.createElement('h3'); h.textContent = 'Tips'; box.append(h);
    const ul = document.createElement('ul'); r.tips.forEach(t => { const li = document.createElement('li'); li.textContent = t; ul.append(li); }); box.append(ul);
    const h2 = document.createElement('h3'); h2.textContent = 'Line by line'; box.append(h2);
    r.lines.forEach(l => { box.append(p(l.words, 'line')); if (l.tone_words) box.append(p(l.tone_words, 'tone-line')); });
    if (r.tone_close) box.append(p(r.tone_close, 'tone-line'));
    box.append(p(r.caveat, 'note'), p(r.beta, 'note'));
    box.hidden = false; $('nudge-row').hidden = false;
  }
  async function score(nudge) {
    forgetTake();                              // a new score may be of a new take
    say(''); $('b-score').disabled = true; $('b-rescore').disabled = true;
    try { const r = await api('/api/karaoke/sing/score', tone() === 'roast' ? { nudge_s: nudge, tone: 'roast' } : { nudge_s: nudge }); paint(r); showResult(r.result); } catch (e) { say(e.message); }
    $('b-rescore').disabled = false; if (V) paint(V);
  }
  function wire(id, fn) { $(id).addEventListener('click', ev => { if (!ev.isTrusted) return; fn(ev.currentTarget); }); }
  async function act(btn, path, body) { btn.disabled = true; say(''); try { const v = await api(path, body); paint(v); if (v.msg) say(v.msg); } catch (e) { say(e.message); } btn.disabled = false; }
  wire('b-lrc', b => act(b, '/api/karaoke/sing/choose', { which: 'lrc' }));
  wire('b-target', b => act(b, '/api/karaoke/sing/choose', { which: 'target' }));
  wire('x-target', b => act(b, '/api/karaoke/sing/clear', { which: 'target' }));
  wire('b-part', b => act(b, '/api/karaoke/sing/part', { from: $('part-from').value.trim(), to: $('part-to').value.trim() }));
  wire('x-part', b => { $('part-from').value = ''; $('part-to').value = ''; act(b, '/api/karaoke/sing/part', { from: '', to: '' }); });
  wire('b-phone', b => act(b, '/api/karaoke/sing/phone', { open: true }));
  wire('b-phone-off', b => act(b, '/api/karaoke/sing/phone', { open: false }));
  wire('b-start', () => ($('use-mic').checked ? micStart() : start()));
  wire('b-stop', () => stopWords());
  wire('b-score', () => { $('nudge').value = '0'; $('nudge-v').textContent = 'on time'; score(0); });
  wire('b-rescore', () => score(parseFloat($('nudge').value) || 0));
  wire('b-done', b => { $('result').hidden = true; $('nudge-row').hidden = true; act(b, '/api/karaoke/sing/done', {}); });
  $('nudge').addEventListener('input', () => {
    const n = parseFloat($('nudge').value) || 0;
    $('nudge-v').textContent = n === 0 ? 'on time' : (Math.abs(n).toFixed(1) + ' seconds ' + (n > 0 ? 'late' : 'early'));
  });
  api('/api/karaoke/sing').then(paint).catch(e => say(e.message));
})();
