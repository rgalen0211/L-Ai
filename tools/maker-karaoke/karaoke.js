(function () {
  'use strict';
  const T = new URLSearchParams(location.search).get('t') || (function () { try { return sessionStorage.getItem('maker-token') || ''; } catch (e) { return ''; } }());
  try { sessionStorage.setItem('maker-token', T); } catch (e) { /* works without it */ }
  const $ = id => document.getElementById(id);
  const KINDS = ['take', 'lrc', 'target'];
  async function api(path, body) {
    const r = await fetch(path, { method: body === undefined ? 'GET' : 'POST', headers: { 'X-Maker-Token': T, 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) });
    let j = {}; try { j = await r.json(); } catch (e) { j = {}; }
    if (!r.ok) throw new Error(j.error || 'Something went wrong.');
    return j;
  }
  function line(text, cls) { const p = document.createElement('p'); if (cls) p.className = cls; p.textContent = text; return p; }
  function paint(v) {
    $('kar-title').textContent = v.title; $('kar-intro').textContent = v.intro; $('kar-rights').textContent = v.rights; $('kar-beta').textContent = v.beta;
    KINDS.forEach(k => { $('kar-' + k + '-label').textContent = v.labels[k]; $('kar-' + k + '-name').textContent = v.names[k] || v.none_chosen; $('kar-' + k + '-btn').textContent = v.names[k] ? 'Change' : 'Choose a file'; });
    const scorable = !!(v.names.take && v.names.lrc && v.names.target);   // walk 3 note 1
    $('kar-go').disabled = !scorable || v.busy; $('kar-go').textContent = scorable ? 'Score' : (v.names.take ? 'Choose the files first' : 'Sing first');
    $('kar-back').href = '/?t=' + encodeURIComponent(T);
    $('kar-sing').href = '/karaoke/sing?t=' + encodeURIComponent(T);
    if (v.voicefx && !$('kar-fx-js')) { const s = document.createElement('script'); s.id = 'kar-fx-js'; s.src = '/karaoke-voicefx.js'; document.body.appendChild(s); }   // Beta voice effects: only when the app says its switch is on
  }
  function showResult(res) {
    const box = $('kar-result'); box.replaceChildren(line(res.pitch_words, 'kar-head'), line(res.timing_words, 'kar-head'), line(res.sure_words));
    if (res.key_words) box.append(line(res.key_words));
    box.append(line(res.best_words));
    if (res.retry_words) box.append(line(res.retry_words));
    res.lines.forEach(l => box.append(line(l.words, 'kar-line')));
    box.append(line(res.caveat, 'note'), line(res.beta, 'note')); box.hidden = false;
  }
  async function choose(which, btn) {
    btn.disabled = true; $('kar-msg').textContent = ''; $('kar-result').hidden = true;
    try { paint(await api('/api/karaoke/choose', { which })); } catch (e) { $('kar-msg').textContent = e.message; }
    if (which === 'take') document.dispatchEvent(new Event('kar-take-chosen'));   // the voice-effects tick starts again for a newly chosen take
    btn.disabled = false;
  }
  KINDS.forEach(k => $('kar-' + k + '-btn').addEventListener('click', ev => { if (!ev.isTrusted) return; choose(k, ev.currentTarget); }));
  $('kar-go').addEventListener('click', async ev => {
    if (!ev.isTrusted) return;
    const b = ev.currentTarget; b.disabled = true; $('kar-msg').textContent = ''; $('kar-result').hidden = true;
    try { const r = await api('/api/karaoke/score', {}); paint(r); showResult(r.result); } catch (e) { $('kar-msg').textContent = e.message; }
    b.disabled = false;
  });
  api('/api/karaoke').then(paint).catch(e => { $('kar-msg').textContent = e.message; });
})();
