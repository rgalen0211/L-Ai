(function () {
  'use strict';
  // GAMES 12-15: the Voice Match game (Game night). The character clip and the phone's recording play on this computer only; nothing is sent anywhere else.
  const T = new URLSearchParams(location.search).get('t') || (function () { try { return sessionStorage.getItem('maker-token') || ''; } catch (e) { return ''; } }());
  try { sessionStorage.setItem('maker-token', T); } catch (e) { /* works without it */ }
  const $ = id => document.getElementById(id);
  let V = null, poll = null, audio = null, playing = 0, lastTake = null;
  // PHONE-STATE-START (the same words as the Sing page)
  function phoneView(live) {
    const r = { text: '', level: null };
    if (!live) { r.text = 'Waiting for the phone to join. On the phone, open the address and type the code.'; return r; }
    const s = live.s, quiet = typeof live.age_s === 'number' && live.age_s > 5;
    if (s === 'recording') {
      if (quiet) { r.text = 'The phone has gone quiet. It may have locked, a call may have come in, or the page was closed. Look at the phone.'; return r; }
      if (typeof live.lvl === 'number' && isFinite(live.lvl)) { r.text = 'Phone recording'; r.level = Math.max(0, Math.min(1, live.lvl)); }
      else r.text = 'Phone recording (its level meter is not available, the recording is still being made)';
      return r;
    }
    if (s === 'blocked') { r.text = 'The phone\'s microphone is blocked: see the phone.'; return r; }
    if (s === 'stopped') { r.text = live.why === 'early' ? 'The phone\'s recording stopped early: the phone cut off the microphone. Look at the phone.' : 'The phone stopped recording.'; return r; }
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
  function say(t) { $('msg').textContent = t || ''; }
  function stopPlay() {
    playing += 1;
    if (audio) { try { audio.pause(); } catch (e) { /* already stopped */ } if (audio.src) URL.revokeObjectURL(audio.src); audio = null; }
    $('b-stop').hidden = true;
  }
  async function playOne(which, n) {
    const r = await fetch('/api/karaoke/line/audio-' + which, { headers: { 'X-Maker-Token': T } });
    if (!r.ok) { let j = {}; try { j = await r.json(); } catch (e) { j = {}; } throw new Error(j.error || 'It could not be played.'); }
    const blob = await r.blob();
    if (n !== playing) return;
    audio = new Audio(URL.createObjectURL(blob));
    await new Promise((resolve, reject) => { audio.onended = resolve; audio.onerror = () => reject(new Error('This browser could not play it.')); audio.play().catch(reject); });
    if (audio && audio.src) URL.revokeObjectURL(audio.src);
    audio = null;
  }
  async function play(list) {
    stopPlay();
    const n = playing;
    say(''); $('b-stop').hidden = false;
    try { for (const w of list) { if (n !== playing) return; await playOne(w, n); } } catch (e) { if (n === playing) say(e.message); }
    if (n === playing) $('b-stop').hidden = true;
  }
  function paint(v) {
    V = v;
    $('l-title').textContent = v.title; $('l-intro').textContent = v.intro; $('l-rights').textContent = v.rights; $('l-stays').textContent = v.stays; $('l-beta').textContent = v.beta;
    $('l-clip-label').textContent = v.clip_label; $('l-clip').textContent = v.clip || v.none_chosen; $('l-clip-tip').textContent = v.clip_tip;
    $('b-clip').textContent = v.clip ? 'Change the clip' : 'Choose a clip';
    const ph = v.phone, open = !!(ph && ph.state !== 'closed');
    $('phone').hidden = !open; $('b-phone').hidden = open; $('b-phone-off').hidden = !open;
    if (open) {
      const pv = phoneView(ph.phone_live);
      $('p-addr').textContent = ph.address || ''; $('p-code').textContent = ph.code || '';
      $('p-qr').hidden = $('p-qr-line').hidden = !ph.qr;
      if (ph.qr && $('p-qr').getAttribute('src') !== ph.qr) $('p-qr').setAttribute('src', ph.qr);
      $('p-state').textContent = ph.state === 'received' ? 'The line arrived from the phone. Press Score.' : pv.text;
      $('p-level-row').hidden = pv.level === null; if (pv.level !== null) $('p-level').value = pv.level;
    }
    const takeKey = v.has_take ? (ph && ph.received_mb) : null;
    if (takeKey !== lastTake) { if (lastTake !== null) stopPlay(); lastTake = takeKey; }
    $('b-play-clip').disabled = !v.clip; $('b-play-mine').disabled = !v.has_take; $('b-play-both').disabled = !(v.clip && v.has_take);
    $('b-score').disabled = !!v.busy || !(v.clip && v.has_take); $('b-done').disabled = !v.has_take;
    const r = v.result;
    $('l-result').hidden = !r;
    if (r) {
      $('r-score').textContent = r.score_words; $('r-band').textContent = r.band_words; $('r-sure').textContent = r.sure_words;
      $('r-pitch').textContent = r.pitch_words || ''; $('r-weak').textContent = r.weak_words || ''; $('r-caveat').textContent = r.caveat;
      $('r-tone').hidden = !r.tone_words; $('r-tone').textContent = r.tone_words || '';
    }
    if (open && !poll) poll = setInterval(() => api('/api/karaoke/line').then(paint).catch(() => {}), 1000);
    if (!open && poll) { clearInterval(poll); poll = null; }
  }
  // the tone is the host's choice on this computer, kept in this browser only; Kind sends nothing extra
  const TONE_KEY = 'ryagram-karaoke-tone';
  const tone = () => ($('tone-roast').checked ? 'roast' : 'kind');
  $('tone-kind').checked = true;
  try { if (localStorage.getItem(TONE_KEY) === 'roast') { $('tone-roast').checked = true; $('tone-kind').checked = false; } } catch (e) { /* the default is Kind */ }
  ['tone-kind', 'tone-roast'].forEach(id => $(id).addEventListener('change', () => { try { localStorage.setItem(TONE_KEY, tone()); } catch (e) { /* not kept */ } }));
  function wire(id, fn) { $(id).addEventListener('click', ev => { if (!ev.isTrusted) return; fn(ev.currentTarget); }); }
  async function act(btn, path, body) { btn.disabled = true; say(''); try { const v = await api(path, body); paint(v); if (v.msg) say(v.msg); } catch (e) { say(e.message); btn.disabled = false; } }
  wire('b-clip', b => { stopPlay(); act(b, '/api/karaoke/line/clip', {}).then(() => { b.disabled = false; }); });
  wire('b-phone', b => act(b, '/api/karaoke/line/phone', { open: true }).then(() => { b.disabled = false; }));
  wire('b-phone-off', b => { stopPlay(); act(b, '/api/karaoke/line/phone', { open: false }).then(() => { b.disabled = false; }); });
  wire('b-score', b => { say('Working out the score...'); act(b, '/api/karaoke/line/score', tone() === 'roast' ? { tone: 'roast' } : {}); });
  wire('b-done', b => { stopPlay(); act(b, '/api/karaoke/line/done', {}); });
  wire('b-play-clip', () => play(['clip']));
  wire('b-play-mine', () => play(['mine']));
  wire('b-play-both', () => play(['clip', 'mine']));
  wire('b-stop', () => stopPlay());
  $('l-back').href = '/?t=' + encodeURIComponent(T);
  api('/api/karaoke/line').then(paint).catch(e => say(e.message));
}());
