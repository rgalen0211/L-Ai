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
  let VIEW = null;
  function field(id, x) {           // one setting, drawn from the engine's own list: a number box with its range and starting value, or a choice list
    const wrap = el('p', { class: 'kar-fx-field' });
    wrap.append(el('label', { for: id }, x.label), document.createTextNode(' '));
    if (x.kind === 'choice') {
      const sel = el('select', { id, 'data-name': x.name });
      x.choices.forEach(o => { const op = el('option', { value: o.id }, o.label); if (o.id === x.default) op.selected = true; sel.append(op); });
      wrap.append(sel);
    } else {
      wrap.append(el('input', { id, type: 'number', step: 'any', min: String(x.min), max: String(x.max), value: String(x.default), 'data-name': x.name, 'data-kind': 'number' }));
    }
    const hint = [x.note, x.means].filter(Boolean).join(' ');
    if (hint) wrap.append(el('span', { id: id + '-hint', class: 'kar-fx-hint note' }, hint));
    return wrap;
  }
  function drawSettings() {        // the settings of the chosen effect, drawn again each time the effect changes
    const e = VIEW.effects.find(x => x.id === $('kar-fx-effect').value), box = $('kar-fx-settings');
    box.replaceChildren();
    if (!e) return;
    box.append(...e.settings.map((x, i) => field('kar-fx-set-' + i, x)));
    box.hidden = e.settings.length === 0;
  }
  function build(v) {
    const box = el('section', { id: 'kar-fx', class: 'kar-fx', 'aria-label': v.title });
    box.append(el('h2', { id: 'kar-fx-title' }, v.title), el('p', { id: 'kar-fx-intro', class: 'note' }, v.intro));
    box.append(pick('kar-fx-effect', v.effect_label, v.effects, v.effects[0].id));
    box.append(el('div', { id: 'kar-fx-settings', class: 'kar-fx-settings', 'aria-label': v.settings_label }));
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
  async function go(ev) {
    if (!ev.isTrusted) return;
    const b = ev.currentTarget; b.disabled = true; $('kar-fx-msg').textContent = ''; $('kar-fx-result').hidden = true;
    const body = { effect: $('kar-fx-effect').value };
    body.my_voice = $('kar-fx-myvoice').checked === true;
    const set = {};                  // what the person set for THIS effect; a box left empty is not sent (the starting value is used)
    $('kar-fx-settings').querySelectorAll('[data-name]').forEach(c => {
      if (c.value === '') return;
      set[c.getAttribute('data-name')] = c.getAttribute('data-kind') === 'number' ? Number(c.value) : c.value;
    });
    body.settings = set;
    try {
      const r = (await api('/api/karaoke/voicefx', body)).result, out = $('kar-fx-result');
      out.replaceChildren(...r.words.map(w => el('p', {}, w))); out.hidden = false;
    } catch (e) { $('kar-fx-msg').textContent = e.message; }
    b.disabled = false;
  }
  api('/api/karaoke').then(v => {
    if (!v.voicefx || $('kar-fx')) return;
    VIEW = v.voicefx;
    const notes = document.querySelector('.kar-notes');
    if (!VIEW.effects.length) {      // the effects part is missing or too old: say so, draw no controls
      const msg = el('section', { id: 'kar-fx', class: 'kar-fx' });
      msg.append(el('h2', { id: 'kar-fx-title' }, VIEW.title), el('p', { id: 'kar-fx-unavailable', class: 'msg', role: 'alert' }, VIEW.unavailable || ''), el('p', { id: 'kar-fx-beta', class: 'note' }, VIEW.beta));
      notes.parentNode.insertBefore(msg, notes);
      return;
    }
    notes.parentNode.insertBefore(build(VIEW), notes);
    $('kar-fx-effect').addEventListener('change', drawSettings); drawSettings();
    $('kar-fx-go').addEventListener('click', go);
    document.addEventListener('kar-take-chosen', untick);
  }).catch(() => { /* the control simply stays away */ });
})();
