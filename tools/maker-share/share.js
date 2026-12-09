// The Share box (FACES 12-09): a Share button on every finished film. ONE dialog for the whole page, built with createElement and textContent (no markup is ever parsed from a string), opened by a person's own press.
// Nothing is uploaded by Ryagram. The person posts the film themselves: a platform button opens that platform's own public page in a new tab (rel noopener noreferrer) and puts the caption on the clipboard;
// 'Share this video' hands the film to the computer's own share sheet, which the person confirms. The only request this page makes is to its OWN maker, for the film, and only when the browser can share a file.
// The words are GAMES' (share-model.js WORDS). API: window.ryagramShare.button({ name, desc, source: { url, headers }, openFolder: async fn }) -> a button node; window.ryagramShare.open(sameOptions).
(function () {
  'use strict';
  const M = window.ryagramShareModel, W = M.WORDS;
  let dlg = null, ctl = null, noteTimer = null;

  const h = (tag, attrs, ...kids) => {
    const el = document.createElement(tag);
    for (const k of Object.keys(attrs || {})) {
      const v = attrs[k];
      if (v === false || v === null || v === undefined) continue;
      if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2), v); else el.setAttribute(k, v === true ? '' : String(v));
    }
    for (const k of kids.flat(Infinity)) if (k !== null && k !== undefined && k !== false) el.append(k instanceof Node ? k : document.createTextNode(String(k)));
    return el;
  };
  const person = e => !(e && e.isTrusted === false);       // a press a script made does nothing

  async function copyText(text, area) {
    try { if (M.canCopy(navigator)) { await navigator.clipboard.writeText(text); return true; } } catch (e) { /* fall through to the old way */ }
    try { area.focus(); area.select(); return document.execCommand('copy') === true; } catch (e) { return false; }
  }

  // The film for the share sheet: read from the maker's own door (same origin), refused above the size guard BEFORE the body is read when the maker says how big it is.
  async function readFilm(source, name, signal) {
    const res = await fetch(source.url, { headers: source.headers || {}, signal });
    if (!res.ok) throw new Error(W.noRead);
    const len = Number(res.headers.get('content-length'));
    if (isFinite(len) && len > 0 && !M.sizeOk(len)) { try { await res.body.cancel(); } catch (e) { /* nothing to cancel */ } const e = new Error(W.tooBig); e.big = true; throw e; }
    const blob = await res.blob();
    if (blob.size === 0) throw new Error(W.noRead);      // an empty film is not shared
    if (!M.sizeOk(blob.size)) { const e = new Error(W.tooBig); e.big = true; throw e; }
    return new File([blob], (M.titleFromName(name).replace(/[^A-Za-z0-9 ._()-]/g, '').trim() || 'film') + '.mp4', { type: 'video/mp4' });
  }

  function note(d, text, hold) {                                   // a short note in place of the hint line; the hint comes back after 4 seconds (hold = keep it)
    const st = d.querySelector('.share-status');
    st.textContent = text;
    if (noteTimer) { clearTimeout(noteTimer); noteTimer = null; }
    if (!hold) noteTimer = setTimeout(() => { st.textContent = W.rowHint; noteTimer = null; }, 4000);
  }
  function setMode(d, mode) {                                      // 'sheet' = Share this video, 'folder' = Open the folder, 'none' = no button
    const b = d.querySelector('#share-sheet'), hint = d.querySelector('#share-hint');
    b.hidden = mode === 'none'; hint.hidden = mode === 'none';
    b.setAttribute('data-mode', mode);
    b.textContent = mode === 'folder' ? W.openFolder : W.shareVideo;
    hint.textContent = mode === 'folder' ? W.folderHint : W.shareHint;
  }

  function build() {
    const status = h('p', { class: 'share-status', role: 'status', 'aria-live': 'polite' }, W.rowHint);
    const area = h('textarea', { class: 'share-caption', id: 'share-caption', rows: '4', maxlength: '600', 'aria-label': W.caption });
    const shareBtn = h('button', { type: 'button', class: 'share-btn share-primary', id: 'share-sheet' }, W.shareVideo);
    const hint = h('p', { class: 'share-note', id: 'share-hint' }, W.shareHint);
    const links = h('div', { class: 'share-links', id: 'share-links' });
    const tick = h('input', { type: 'checkbox', id: 'share-made', class: 'share-check' });
    const copyBtn = h('button', { type: 'button', class: 'share-btn', id: 'share-copy' }, W.copy);
    const closeBtn = h('button', { type: 'button', class: 'share-btn', id: 'share-close' }, W.close);
    const d = h('dialog', { class: 'share-dialog', id: 'share-dialog', 'aria-labelledby': 'share-title' },
      h('h2', { id: 'share-title', class: 'share-h' }, W.heading),
      h('div', { class: 'share-row' }, shareBtn), hint,
      h('p', { class: 'share-note' }, W.postOn), links, status,
      h('label', { class: 'share-label', for: 'share-caption' }, W.caption), area,
      h('label', { class: 'share-tick', for: 'share-made' }, tick, W.madeWithTick),
      h('div', { class: 'share-row' }, copyBtn, closeBtn),
      h('p', { class: 'share-legal', id: 'share-legal' }, W.legal));    // LEGAL: counsel list (GAMES' words), under the buttons on every Share box
    for (const id of M.PLATFORMS) {
      const first = M.platformUrl(id, { text: '', title: '' });
      const a = h('a', { class: 'share-btn share-platform', 'data-platform': id, href: first.href, rel: first.newTab ? 'noopener noreferrer' : false, target: first.newTab ? '_blank' : false }, M.PLATFORM_NAMES[id]);
      a.addEventListener('click', async e => {
        if (!person(e)) { e.preventDefault(); return; }
        const text = area.value, p = M.platformUrl(id, { text, title: M.oneLine(text.split('\n')[0]) });
        if (p.href) a.setAttribute('href', p.href);                             // the address carries the caption only where the platform takes it (x, whatsapp, email): set before the browser follows the link
        const ok = await copyText(text, area);
        const place = M.PLATFORM_NAMES[id];
        if (!ok) note(d, W.copyFail, true);
        else if (p.failed) note(d, W.urlFail, true);
        else note(d, (id === 'email' ? W.copiedNoteEmail : W.copiedNote.replace('{PLACE}', place)) + ((id === 'tiktok' || id === 'instagram') ? ' ' + W.phoneApp.replace('{PLACE}', place) : ''));
      });
      links.append(a);
    }
    tick.addEventListener('change', e => {                          // the tick adds or takes away the last line, 'Made with Ryagram' (off unless the person ticks it)
      if (!person(e)) { tick.checked = false; return; }
      const line = W.madeWithLine, lines = area.value.split('\n');
      if (tick.checked) { if (lines[lines.length - 1] !== line) area.value = (area.value.replace(/\s+$/, '') + '\n' + line); }
      else if (lines[lines.length - 1] === line) { lines.pop(); area.value = lines.join('\n').replace(/\s+$/, ''); }
    });
    copyBtn.addEventListener('click', async e => { if (!person(e)) return; const ok = await copyText(area.value, area); if (ok) { copyBtn.textContent = W.copied; setTimeout(() => { copyBtn.textContent = W.copy; }, 2000); } else note(d, W.copyFail, true); });
    closeBtn.addEventListener('click', e => { if (person(e)) d.close(); });
    d.addEventListener('close', () => { if (noteTimer) { clearTimeout(noteTimer); noteTimer = null; } if (ctl) { try { ctl.abort.abort(); } catch (e) { /* done already */ } ctl.file = null; const back = ctl.back; ctl = null; if (back && back.focus) back.focus(); } });
    shareBtn.addEventListener('click', async e => {
      if (!person(e) || !ctl) return;
      if (shareBtn.getAttribute('data-mode') === 'folder') {
        if (typeof ctl.opts.openFolder !== 'function') return;
        try { await ctl.opts.openFolder(); note(d, W.folderOpened); } catch (x) { note(d, x && x.message ? x.message : W.noRead, true); }
        return;
      }
      if (!ctl.file) return;
      const file = ctl.file, t = M.oneLine(area.value.split('\n')[0]);
      try { if (navigator.canShare({ files: [file] })) await navigator.share({ files: [file], title: t, text: area.value }); }
      catch (x) { if (!x || x.name !== 'AbortError') note(d, W.noRead, true); }      // a closed sheet (AbortError) is not a failure
    });
    document.body.append(d);
    return d;
  }

  function open(opts, back) {
    opts = opts || {};
    if (!dlg) dlg = build();
    const d = dlg, shareBtn = d.querySelector('#share-sheet'), area = d.querySelector('#share-caption');
    if (ctl) { try { ctl.abort.abort(); } catch (e) { /* done */ } }
    const abort = new AbortController();
    ctl = { opts, abort, file: null, back: back || null };
    d.querySelector('#share-made').checked = false;
    area.value = M.captionFor(opts.name, opts.desc, false).text;
    note(d, W.rowHint, true);
    const folder = typeof opts.openFolder === 'function';
    const sheet = !!opts.source && !!opts.source.url && M.canShareFiles(navigator, File);
    setMode(d, sheet ? 'sheet' : (folder ? 'folder' : 'none'));
    shareBtn.disabled = sheet;
    if (!d.open) d.showModal();
    // The share sheet needs a fresh press, so the film is read as soon as the box opens and the button is enabled when it is ready (a long read would use up the press that opened the box).
    if (sheet) {
      note(d, W.preparing, true);
      readFilm(opts.source, opts.name, abort.signal).then(f => { if (ctl && ctl.abort === abort) { ctl.file = f; shareBtn.disabled = false; note(d, W.rowHint, true); } },
        e => { if (e && e.name === 'AbortError') return; if (ctl && ctl.abort === abort) { setMode(d, folder ? 'folder' : 'none'); shareBtn.disabled = false; note(d, e && e.message ? e.message : W.noRead, true); } });
    }
    d.querySelector('.share-platform').focus();
    return d;
  }

  function button(opts) {
    const b = h('button', { type: 'button', class: 'share-btn share-open', 'data-key': 'share' }, W.share);
    b.addEventListener('click', e => { if (person(e)) open(opts, b); });
    return b;
  }
  window.ryagramShare = { button, open, model: M };
}());
