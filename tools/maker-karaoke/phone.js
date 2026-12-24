(function () {
  'use strict';
  const $ = id => document.getElementById(id);
  let blob = null, stream = null, rec = null, chunks = [], actx = null, raf = 0, lock = null, stopping = false, beat = 0, joinedAs = '', meterOn = false, flatFrames = 0;
  const code = () => $('code').value.replace(/\s+/g, '').toUpperCase();      // a space typed or pasted with the code is dropped (karaoke walk 12-05)
  const W_NO_MIC = 'This phone page cannot use the microphone here. Open the address from the computer again, and if the phone says the page is not private, follow the steps shown on the computer.';
  const W_DENIED = 'The microphone is not allowed. In the phone\'s settings, let this browser use the microphone, then reload this page and press Start recording again.';
  const W_EARLY = 'The recording stopped early: the phone cut off the microphone. Keep this screen on until you press Stop, then record again.';
  const W_NOMETER = 'Level meter not available; your recording is still being made.';
  const W_SILENT = 'The microphone hears nothing yet. Sing or speak: if the bar still does not move, press Stop and check the phone\'s microphone settings.';
  const W_VIDEO = 'The phone offered a camera as well as the microphone. Nothing was recorded: Karaoke never uses the camera.';
  // the phone tells the computer what it is doing (joined, microphone allowed or blocked, recording, stopped, sent), so the computer never waits on a phone that is not recording
  function browserWord() {      // one fixed word, never the user-agent text itself
    const ua = navigator.userAgent || '', ios = /iPhone|iPad|iPod/.test(ua);
    if (ios) return /CriOS/.test(ua) ? 'chrome-ios' : /FxiOS/.test(ua) ? 'firefox-ios' : /EdgiOS/.test(ua) ? 'edge-ios' : 'safari-ios';
    if (/Android/.test(ua)) return /SamsungBrowser/.test(ua) ? 'samsung-android' : /Firefox/.test(ua) ? 'firefox-android' : /Chrome/.test(ua) ? 'chrome-android' : 'other';
    return 'other';
  }
  function report(s, extra) {
    const c = code(); if (c.length !== 6) return;
    try { fetch('/k/status', { method: 'POST', headers: { 'X-Ryagram-Code': c, 'Content-Type': 'application/json' }, body: JSON.stringify(Object.assign({ s, br: browserWord() }, extra || {})) }).catch(() => {}); } catch (e) { /* the status is best effort */ }
  }
  function blockedWords() {
    const ua = navigator.userAgent || '', ios = /iPhone|iPad|iPod/.test(ua), here = location.origin + location.pathname;
    const R = 'Reload this page first (the Reload button below), then press Start recording again: sometimes the first try right after the not-private screen is refused. If it is blocked again: ';
    if (ios && /CriOS/.test(ua)) return R + 'open Settings, then Chrome, then turn Microphone on. Then close Chrome completely, open this page again and press Start recording. Or open this page in Safari: ' + here;
    if (ios && /FxiOS/.test(ua)) return R + 'open Settings, then Firefox, then turn Microphone on. Then close Firefox completely, open this page again and press Start recording. Or open this page in Safari: ' + here;
    if (ios) return R + 'in Safari tap the aA button in the address bar, then Website Settings, then Microphone, then Allow. Then reload this page and press Start recording. If it is still blocked, open Settings, then Safari, then Microphone.';
    return R + W_DENIED;
  }
  function ready() { $('send').disabled = !(blob && code().length === 6); }
  function level() {
    // the level bar and the waveform are drawn from the audio only: they prove the microphone hears you before you sing a whole song into silence
    if (!actx || !actx.an) return;
    const a = actx.an, d = new Uint8Array(a.fftSize); a.getByteTimeDomainData(d);
    let m = 0, flat = true;
    for (let i = 0; i < d.length; i++) { if (d[i] !== 128) flat = false; m = Math.max(m, Math.abs(d[i] - 128) / 128); }
    $('level').value = Math.min(1, m * 2);
    drawWave(d);
    if (flat) { flatFrames++; if (flatFrames === 180) $('msg').textContent = W_SILENT; }      // about 3 s of exact silence: the bar is not moving, and the page says so
    else { if (flatFrames >= 180) $('msg').textContent = ''; flatFrames = 0; }
    raf = requestAnimationFrame(level);
  }
  function drawWave(d) {
    const cv = $('wave'), g = cv && cv.getContext ? cv.getContext('2d') : null; if (!g) return;
    const w = cv.width, h = cv.height; g.clearRect(0, 0, w, h); g.strokeStyle = '#ff8a3d'; g.lineWidth = 2; g.beginPath();
    for (let i = 0; i < d.length; i++) { const x = i * w / (d.length - 1), y = h / 2 + (d[i] - 128) / 128 * (h / 2); if (i) g.lineTo(x, y); else g.moveTo(x, y); }
    g.stroke();
  }
  function cleanup() {
    clearInterval(beat); beat = 0;
    if (lock) { try { lock.release(); } catch (e) { /* already released */ } lock = null; }
    cancelAnimationFrame(raf); raf = 0;
    if (stream) { stream.getTracks().forEach(t => t.stop()); stream = null; }
    if (actx) { try { actx.ctx.close(); } catch (e) { /* closing is best effort */ } actx = null; }
    $('level-row').hidden = true; $('level').value = 0; meterOn = false; flatFrames = 0;
  }
  if (!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder)) {
    $('rec').disabled = true; $('msg').textContent = W_NO_MIC;
  }
  function onCode() {
    ready();
    const c = code(); try { sessionStorage.setItem('ryagram-k-code', c); } catch (e) { /* the code just has to be typed again after a reload */ }
    if (c.length === 6 && c !== joinedAs) { joinedAs = c; report('joined'); if ($('rec').disabled) report('blocked', { why: 'nomic' }); }
  }
  $('code').addEventListener('input', onCode);
  try { const k = sessionStorage.getItem('ryagram-k-code'); if (k) { $('code').value = k; onCode(); } } catch (e) { /* no stored code */ }      // a reload keeps the code, so the walk is not retyped
  $('reload').addEventListener('click', ev => { if (ev.isTrusted) location.reload(); });
  $('rec').addEventListener('click', async ev => {
    if (!ev.isTrusted) return;
    if ($('rec').disabled) return;      // a second tap while the phone is still asking must not open a second microphone
    $('rec').disabled = true; $('reload-row').hidden = true;
    // the AudioContext is made and resumed INSIDE the tap: iOS starts one made later (after the Allow prompt) suspended, and a suspended one draws a flat bar all song
    let ctx = null;
    try { const C = window.AudioContext || window.webkitAudioContext; ctx = new C(); actx = { ctx, an: null }; if (ctx.resume) ctx.resume().catch(() => {}); } catch (e) { ctx = null; actx = null; }
    $('msg').textContent = ''; $('msg').className = ''; blob = null; $('chosen').textContent = ''; ready();
    try {
      // audio only: the camera is never asked for. The raw sound is asked for: noise suppression and auto gain can thin the count-in beeps that Score listens for.
      stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } });
    } catch (e) {
      cleanup(); $('rec').disabled = false;
      const denied = !!(e && e.name === 'NotAllowedError');
      report('blocked', { why: denied ? 'denied' : 'nomic' });
      $('msg').textContent = denied ? blockedWords() : W_NO_MIC; $('reload-row').hidden = !denied; return;
    }
    if (stream.getVideoTracks().length) { cleanup(); $('rec').disabled = false; report('blocked', { why: 'video' }); $('msg').textContent = W_VIDEO; return; }
    chunks = [];
    try { rec = new MediaRecorder(stream); } catch (e) { cleanup(); $('rec').disabled = false; $('msg').textContent = W_NO_MIC; return; }
    rec.ondataavailable = e => { if (e.data && e.data.size) chunks.push(e.data); };
    rec.onstop = () => {
      const type = (rec.mimeType || 'audio/mp4').split(';')[0];
      cleanup();
      blob = chunks.length ? new Blob(chunks, { type }) : null;
      $('chosen').textContent = blob ? 'Recording ready: about ' + Math.max(1, Math.round(blob.size / 100000) / 10) + ' MB.' : '';
      if (!blob) $('msg').textContent = 'Nothing was recorded. Press Start recording and try again.';
      const early = !!(blob && !stopping);
      if (early) $('msg').textContent = W_EARLY;      // the microphone was cut off before Stop was pressed (screen locked, a call, another app)
      report('stopped', early ? { why: 'early' } : {});
      stopping = false;
      $('rec').disabled = false; $('rec').hidden = false; $('stop').hidden = true; ready();
    };
    meterOn = false;
    try {
      if (!ctx) throw new Error('no audio context');
      const an = ctx.createAnalyser(); an.fftSize = 512;
      ctx.createMediaStreamSource(stream).connect(an);      // an analyser only: it is not connected to the speaker, so the phone does not play your voice back
      if (ctx.resume) await Promise.race([ctx.resume(), new Promise(r => setTimeout(r, 500))]);
      actx = { ctx, an };
      if (ctx.state === 'running') { meterOn = true; flatFrames = 0; $('level-row').hidden = false; level(); }
    } catch (e) { meterOn = false; }
    if (!meterOn) { $('level-row').hidden = true; $('msg').textContent = W_NOMETER; }      // a bar that cannot move is never shown as if it worked; the recording goes on
    stopping = false;
    stream.getAudioTracks().forEach(t => { t.onended = () => { if (rec && rec.state !== 'inactive') rec.stop(); }; });
    try { if (navigator.wakeLock) navigator.wakeLock.request('screen').then(l => { lock = l; }, () => { /* the screen may still lock: the page says to keep it on */ }); } catch (e) { /* same */ }
    rec.start();
    report('allowed'); report('recording', meterOn ? { lvl: 0 } : {});
    beat = setInterval(() => report('recording', meterOn ? { lvl: Math.round(Number($('level').value) * 100) / 100 } : {}), 1000);
    $('rec').hidden = true; $('stop').hidden = false;
  });
  $('stop').addEventListener('click', ev => { if (ev.isTrusted && rec && rec.state !== 'inactive') { stopping = true; rec.stop(); } });
  $('send').addEventListener('click', async ev => {
    if (!ev.isTrusted || !blob) return;
    const b = ev.currentTarget; b.disabled = true; $('msg').className = 'good'; $('msg').textContent = 'Sending...';
    try {
      const r = await fetch('/k/take', { method: 'POST', headers: { 'X-Ryagram-Code': code(), 'Content-Type': blob.type || 'audio/mp4' }, body: blob });
      let j = {}; try { j = await r.json(); } catch (e) { j = {}; }
      if (r.ok) report('sent');
      $('msg').className = r.ok ? 'good' : '';      // GAMES 12-24: good news is not in the colour of a fault
      $('msg').textContent = r.ok ? (j.words || 'Sent.') : (j.error || 'It did not send. Try again.');
    } catch (e) {
      $('msg').className = '';
      $('msg').textContent = 'It did not send: the phone could not reach the computer. Check both are on the same Wi-Fi, then try again.';
    }
    ready();
  });
})();
