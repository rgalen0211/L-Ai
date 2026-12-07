(function () {
  'use strict';
  const T = new URLSearchParams(location.search).get('t') || (function () { try { return sessionStorage.getItem('maker-token') || ''; } catch (e) { return ''; } }());
  try { sessionStorage.setItem('maker-token', T); } catch (e) { /* works without it */ }
  const $ = id => document.getElementById(id);
  async function api(path, body) {
    const r = await fetch(path, { method: body === undefined ? 'GET' : 'POST', headers: { 'X-Maker-Token': T, 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) });
    let j = {}; try { j = await r.json(); } catch (e) { j = {}; }
    if (!r.ok) throw new Error(j.error || 'Something went wrong.');
    return j;
  }
  function line(text, cls) { const p = document.createElement('p'); if (cls) p.className = cls; p.textContent = text; return p; }
  function paint(v) {
    $('vm-title').textContent = v.title; $('vm-intro').textContent = v.intro; $('vm-rights').textContent = v.rights; $('vm-beta').textContent = v.beta;
    $('vm-mine-label').textContent = v.mine_label; $('vm-ref-label').textContent = v.ref_label;
    $('vm-mine-name').textContent = v.mine || v.none_chosen; $('vm-ref-name').textContent = v.ref || v.none_chosen;
    $('vm-go').disabled = !(v.mine && v.ref) || v.busy;
    $('vm-back').href = '/?t=' + encodeURIComponent(T);
  }
  function showResult(res) {
    const box = $('vm-result'); box.replaceChildren(line(res.band_words, 'vm-band'), line(res.sure_words));
    if (res.pitch_words) box.append(line(res.pitch_words));
    if (res.weak_words) box.append(line(res.weak_words));
    box.append(line(res.caveat, 'note'), line(res.beta, 'note')); box.hidden = false;
  }
  async function choose(which, btn) {
    btn.disabled = true; $('vm-msg').textContent = ''; $('vm-result').hidden = true;
    try { paint(await api('/api/voicematch/choose', { which })); } catch (e) { $('vm-msg').textContent = e.message; }
    btn.disabled = false;
  }
  $('vm-mine-btn').addEventListener('click', ev => { if (!ev.isTrusted) return; choose('mine', ev.currentTarget); });
  $('vm-ref-btn').addEventListener('click', ev => { if (!ev.isTrusted) return; choose('ref', ev.currentTarget); });
  $('vm-go').addEventListener('click', async ev => {
    if (!ev.isTrusted) return;
    const b = ev.currentTarget; b.disabled = true; $('vm-msg').textContent = ''; $('vm-result').hidden = true;
    try { const r = await api('/api/voicematch/compare', {}); paint(r); showResult(r.result); } catch (e) { $('vm-msg').textContent = e.message; }
    b.disabled = false;
  });
  api('/api/voicematch').then(paint).catch(e => { $('vm-msg').textContent = e.message; });
})();
