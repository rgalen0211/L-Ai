(function () {
  'use strict';
  const $ = id => document.getElementById(id);
  let file = null;
  const code = () => $('code').value.replace(/\s+/g, '').toUpperCase();      // a space typed or pasted with the code is dropped (karaoke walk 12-05)
  function ready() { $('send').disabled = !(file && code().length === 6); }
  $('code').addEventListener('input', ready);
  $('take').addEventListener('change', () => {
    file = $('take').files && $('take').files[0] ? $('take').files[0] : null;
    $('chosen').textContent = file ? 'Recording ready: about ' + Math.max(1, Math.round(file.size / 100000) / 10) + ' MB.' : '';
    $('msg').textContent = '';
    ready();
  });
  $('send').addEventListener('click', async ev => {
    if (!ev.isTrusted || !file) return;
    const b = ev.currentTarget; b.disabled = true; $('msg').textContent = 'Sending...';
    try {
      const r = await fetch('/k/take', { method: 'POST', headers: { 'X-Ryagram-Code': code(), 'Content-Type': file.type || 'audio/mp4' }, body: file });
      let j = {}; try { j = await r.json(); } catch (e) { j = {}; }
      $('msg').textContent = r.ok ? (j.words || 'Sent.') : (j.error || 'It did not send. Try again.');
    } catch (e) {
      $('msg').textContent = 'It did not send: the phone could not reach the computer. Check both are on the same Wi-Fi, then try again.';
    }
    ready();
  });
})();
