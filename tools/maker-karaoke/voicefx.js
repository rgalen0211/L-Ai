(function () {
  'use strict';
  /* Karaoke voice effects (Beta). Loaded by karaoke.js only when the app says the voice-effects switch is on; every word comes from the app. */
  const T = new URLSearchParams(location.search).get('t') || (function () { try { return sessionStorage.getItem('maker-token') || ''; } catch (e) { return ''; } }());
  const $ = id => document.getElementById(id);
  async function api(path, body) {
    const r = await fetch(path, { method: body === undefined ? 'GET' : 'POST', headers: { 'X-Maker-Token': T, 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) });
    let j = {}; try { j = await r.json(); } catch (e) { j = {}; }
    if (!r.ok) throw new Error(j.error || 'Something went wrong.');
    return j;
  }
  function el(tag, attrs, text) {
    const e = document.createElement(tag);
    Object.keys(attrs || {}).forEach(k => e.setAttribute(k, attrs[k]));
    if (text !== undefined) e.textContent = text;
    return e;
  }
  function pick(id, label, options, chosen) {
    const wrap = el('p', { class: 'kar-fx-field' });
    wrap.append(el('label', { for: id }, label), document.createTextNode(' '));
    const sel = el('select', { id });
    options.forEach(o => { const op = el('option', { value: o.id }, o.label); if (o.id === chosen) op.selected = true; sel.append(op); });
    wrap.append(sel);
    return wrap;
  }
  function build(v) {
    const box = el('section', { id: 'kar-fx', class: 'kar-fx', 'aria-label': v.title });
    box.append(el('h2', { id: 'kar-fx-title' }, v.title), el('p', { id: 'kar-fx-intro', class: 'note' }, v.intro));
    box.append(pick('kar-fx-effect', v.effect_label, v.effects, v.effects[0].id));
    const tune = el('div', { id: 'kar-fx-tune' });
    tune.append(pick('kar-fx-key', v.key_label, v.keys.map(k => ({ id: k, label: k })), v.default_key), pick('kar-fx-scale', v.scale_label, v.scales, v.default_scale));
    box.append(tune);
    const own = el('p', { class: 'kar-fx-own' });
    own.append(el('input', { type: 'checkbox', id: 'kar-fx-myvoice' }), el('label', { for: 'kar-fx-myvoice' }, v.my_voice_label));
    box.append(own);
    const goRow = el('p', { class: 'kar-go-row' });
    goRow.append(el('button', { type: 'button', id: 'kar-fx-go', class: 'button primary' }, v.button));
    box.append(goRow, el('p', { id: 'kar-fx-msg', class: 'msg', role: 'alert' }), el('div', { id: 'kar-fx-result', class: 'panel', 'aria-live': 'polite', hidden: '' }));
    box.append(el('p', { id: 'kar-fx-beta', class: 'note' }, v.beta));
    return box;
  }
  function untick() { const c = $('kar-fx-myvoice'); if (c) c.checked = false; }   // the tick belongs to one take: a newly chosen take starts unticked
  function sync() { $('kar-fx-tune').hidden = $('kar-fx-effect').value !== 'tune'; }
  async function go(ev) {
    if (!ev.isTrusted) return;
    const b = ev.currentTarget; b.disabled = true; $('kar-fx-msg').textContent = ''; $('kar-fx-result').hidden = true;
    const body = { effect: $('kar-fx-effect').value };
    body.my_voice = $('kar-fx-myvoice').checked === true;
    if (body.effect === 'tune') { body.key = $('kar-fx-key').value; body.scale = $('kar-fx-scale').value; }
    try {
      const r = (await api('/api/karaoke/voicefx', body)).result, out = $('kar-fx-result');
      out.replaceChildren(...r.words.map(w => el('p', {}, w))); out.hidden = false;
    } catch (e) { $('kar-fx-msg').textContent = e.message; }
    b.disabled = false;
  }
  api('/api/karaoke').then(v => {
    if (!v.voicefx || $('kar-fx')) return;
    const box = build(v.voicefx), notes = document.querySelector('.kar-notes');
    notes.parentNode.insertBefore(box, notes);
    $('kar-fx-effect').addEventListener('change', sync); sync();
    $('kar-fx-go').addEventListener('click', go);
    document.addEventListener('kar-take-chosen', untick);
  }).catch(() => { /* the control simply stays away */ });
})();
