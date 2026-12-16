(function () {
  'use strict';
  /* Karaoke Sing: voice effects and autotune on the take (Beta, GAMES 12-15). Loaded by sing.js only when the app's view carries voicefx (both switches on).
     Every word comes from the app. The effect is made and kept on this computer; it is played on this page from a blob, never sent to the phone. */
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
  let F = null, takeName = null;
  function field(id, x) {            // one setting from the engine's own list: a number box with its range, or a choice list
    const wrap = el('p', { class: 'fx-field' });
    wrap.append(el('label', { for: id }, x.label), document.createTextNode(' '));
    if (x.kind === 'choice') {
      const sel = el('select', { id, 'data-name': x.name });
      x.choices.forEach(o => { const op = el('option', { value: o.id }, o.label); if (o.id === x.default) op.selected = true; sel.append(op); });
      wrap.append(sel);
    } else {
      wrap.append(el('input', { id, type: 'number', step: 'any', min: String(x.min), max: String(x.max), value: String(x.default), 'data-name': x.name, 'data-kind': 'number' }));
    }
    const hint = [x.note, x.means].filter(Boolean).join(' ');
    if (hint) wrap.append(el('span', { class: 'note' }, ' ' + hint));
    return wrap;
  }
  function drawSettings() {
    const e = F.effects.find(x => x.id === $('fx-effect').value), box = $('fx-settings');
    box.replaceChildren(...(e ? e.settings.map((x, i) => field('fx-set-' + i, x)) : []));
  }
  function source(which) { document.dispatchEvent(new CustomEvent('sing-fx-source', { detail: which })); }
  function build(v) {
    const box = el('section', { id: 'fx', class: 'panel', 'aria-labelledby': 'fx-title' });
    box.append(el('h2', { id: 'fx-title' }, '5. ' + v.title), el('p', { id: 'fx-intro', class: 'note' }, v.intro));
    if (!v.effects.length) {                 // the effects part is missing or too old: say so, draw no controls
      box.append(el('p', { id: 'fx-unavailable', class: 'msg', role: 'alert' }, v.unavailable || ''), el('p', { class: 'note' }, v.beta));
      return box;
    }
    const pick = el('p', { class: 'fx-field' });
    pick.append(el('label', { for: 'fx-effect' }, v.effect_label), document.createTextNode(' '));
    const sel = el('select', { id: 'fx-effect' });
    v.effects.forEach(o => sel.append(el('option', { value: o.id }, o.label)));
    pick.append(sel);
    box.append(pick, el('div', { id: 'fx-settings', class: 'fx-settings' }));
    const own = el('p', { class: 'fx-own' });
    own.append(el('input', { type: 'checkbox', id: 'fx-myvoice' }), document.createTextNode(' '), el('label', { for: 'fx-myvoice' }, v.my_voice_label));
    box.append(own);
    const goRow = el('p');
    goRow.append(el('button', { type: 'button', id: 'fx-go', class: 'button primary' }, v.button));
    box.append(goRow, el('p', { id: 'fx-msg', class: 'msg', role: 'alert' }), el('div', { id: 'fx-result', 'aria-live': 'polite', hidden: '' }));
    const play = el('fieldset', { id: 'fx-play', class: 'tone', hidden: '' });
    play.append(el('legend', {}, v.play_label));
    [['fx-play-take', 'take', v.play_original], ['fx-play-fx', 'fx', v.play_fx]].forEach(([id, val, words]) => {
      const lab = el('label'); const r = el('input', { type: 'radio', name: 'fx-play', id, value: val });
      lab.append(r, document.createTextNode(' ' + words)); play.append(lab);
      r.addEventListener('change', ev => { if (ev.isTrusted && r.checked) source(val); });
    });
    box.append(play, el('p', { class: 'note' }, v.beta));
    return box;
  }
  function update(v) {                       // each view of the page (it is polled while the phone room is open): only the state, never the person's choices
    const fx = v.voicefx; if (!fx || !$('fx-go')) return;
    $('fx-go').disabled = !v.has_take || fx.busy;
    $('fx-play').hidden = !fx.has_fx;
    if (!fx.has_fx) { $('fx-play-take').checked = true; $('fx-result').hidden = true; }
    const name = v.names.take || null;
    if (name !== takeName) { takeName = name; $('fx-myvoice').checked = false; }   // the tick belongs to one take: a new take starts unticked
  }
  async function go(ev) {
    if (!ev.isTrusted) return;
    const b = ev.currentTarget; b.disabled = true; $('fx-msg').textContent = ''; $('fx-result').hidden = true;
    const body = { effect: $('fx-effect').value, my_voice: $('fx-myvoice').checked === true };
    const set = {};
    $('fx-settings').querySelectorAll('[data-name]').forEach(c => {
      if (c.value === '') return;
      set[c.getAttribute('data-name')] = c.getAttribute('data-kind') === 'number' ? Number(c.value) : c.value;
    });
    body.settings = set;
    try {
      const r = await api('/api/karaoke/sing/voicefx', body), out = $('fx-result');
      out.replaceChildren(...r.result.words.map(w => el('p', {}, w))); out.hidden = false;
      update(r);
      $('fx-play-fx').checked = true; source('fx');          // a new effect: the play buttons now play it
    } catch (e) { $('fx-msg').textContent = e.message; }
    b.disabled = false;
  }
  document.addEventListener('sing-view', ev => update(ev.detail));
  api('/api/karaoke/sing').then(v => {
    if (!v.voicefx || $('fx')) return;
    F = v.voicefx;
    const beta = $('s-beta');
    beta.parentNode.insertBefore(build(F), beta);
    if (!F.effects.length) return;
    $('fx-effect').addEventListener('change', drawSettings); drawSettings();
    $('fx-go').addEventListener('click', go);
    takeName = v.names.take || null;
    update(v);
  }).catch(() => { /* the control simply stays away */ });
})();
