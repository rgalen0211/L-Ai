(function () {
  'use strict';
  const $ = id => document.getElementById(id);
  let blob = null, stream = null, rec = null, chunks = [], actx = null, raf = 0;
  const code = () => $('code').value.replace(/\s+/g, '').toUpperCase();      // a space typed or pasted with the code is dropped (karaoke walk 12-05)
  const W_NO_MIC = 'This phone page cannot use the microphone here. Open the address from the computer again, and if the phone says the page is not private, follow the steps shown on the computer.';
  const W_DENIED = 'The microphone is not allowed. In the phone\'s settings, let this browser use the microphone, then reload this page and press Start recording again.';
  const W_VIDEO = 'The phone offered a camera as well as the microphone. Nothing was recorded: Karaoke never uses the camera.';
  function ready() { $('send').disabled = !(blob && code().length === 6); }
  function level() {
    // the level bar is drawn from the audio only: it proves the microphone hears you before you sing a whole song into silence
    if (!actx) return;
    const a = actx.an, d = new Uint8Array(a.fftSize); a.getByteTimeDomainData(d);
    let m = 0; for (let i = 0; i < d.length; i++) m = Math.max(m, Math.abs(d[i] - 128) / 128);
    $('level').value = Math.min(1, m * 2);
    raf = requestAnimationFrame(level);
  }
  function cleanup() {
    cancelAnimationFrame(raf); raf = 0;
    if (stream) { stream.getTracks().forEach(t => t.stop()); stream = null; }
    if (actx) { try { actx.ctx.close(); } catch (e) { /* closing is best effort */ } actx = null; }
    $('level-row').hidden = true; $('level').value = 0;
  }
  if (!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder)) {
    $('rec').disabled = true; $('msg').textContent = W_NO_MIC;
  }
  $('code').addEventListener('input', ready);
  $('rec').addEventListener('click', async ev => {
    if (!ev.isTrusted) return;
    $('msg').textContent = ''; blob = null; $('chosen').textContent = ''; ready();
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });      // audio only: the camera is never asked for
    } catch (e) {
      $('msg').textContent = (e && e.name === 'NotAllowedError') ? W_DENIED : W_NO_MIC; return;
    }
    if (stream.getVideoTracks().length) { cleanup(); $('msg').textContent = W_VIDEO; return; }
    chunks = [];
    try { rec = new MediaRecorder(stream); } catch (e) { cleanup(); $('msg').textContent = W_NO_MIC; return; }
    rec.ondataavailable = e => { if (e.data && e.data.size) chunks.push(e.data); };
    rec.onstop = () => {
      const type = (rec.mimeType || 'audio/mp4').split(';')[0];
      cleanup();
      blob = chunks.length ? new Blob(chunks, { type }) : null;
      $('chosen').textContent = blob ? 'Recording ready: about ' + Math.max(1, Math.round(blob.size / 100000) / 10) + ' MB.' : '';
      if (!blob) $('msg').textContent = 'Nothing was recorded. Press Start recording and try again.';
      $('rec').hidden = false; $('stop').hidden = true; ready();
    };
    try {
      const C = window.AudioContext || window.webkitAudioContext;
      const ctx = new C(), an = ctx.createAnalyser(); an.fftSize = 512;
      ctx.createMediaStreamSource(stream).connect(an);      // an analyser only: it is not connected to the speaker, so the phone does not play your voice back
      actx = { ctx, an }; $('level-row').hidden = false; level();
    } catch (e) { actx = null; }      // no level bar is not a reason to stop recording
    rec.start();
    $('rec').hidden = true; $('stop').hidden = false;
  });
  $('stop').addEventListener('click', ev => { if (ev.isTrusted && rec && rec.state !== 'inactive') rec.stop(); });
  $('send').addEventListener('click', async ev => {
    if (!ev.isTrusted || !blob) return;
    const b = ev.currentTarget; b.disabled = true; $('msg').textContent = 'Sending...';
    try {
      const r = await fetch('/k/take', { method: 'POST', headers: { 'X-Ryagram-Code': code(), 'Content-Type': blob.type || 'audio/mp4' }, body: blob });
      let j = {}; try { j = await r.json(); } catch (e) { j = {}; }
      $('msg').textContent = r.ok ? (j.words || 'Sent.') : (j.error || 'It did not send. Try again.');
    } catch (e) {
      $('msg').textContent = 'It did not send: the phone could not reach the computer. Check both are on the same Wi-Fi, then try again.';
    }
    ready();
  });
})();
