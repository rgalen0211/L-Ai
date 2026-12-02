// "Share your film" for DATA FILMS (WEB 12-02, Ryan's order; branch web-share-film-1202): Copy link, Download the video, and a ready caption with a Copy button.
// Used by the public film page (assets/film.js), the app's Public page panel (assets/app-library.js) and the Share row in My films (assets/app-films.js).
// Every visible sentence is WORDS below, FOR RYAN'S YES, numbered in docs/share-your-film-words-1202.md (a test compares the two). All DOM goes in as text (createElement/textContent), never as HTML.
// The only network read is the film's PUBLIC page JSON (the same URL the public film page reads); nothing is written anywhere. Compilations never get a share row (see isCompilation).
(function () {
  const WORDS = {
    heading: 'Share your film',
    share: 'Share',
    copyLink: 'Copy link',
    download: 'Download the video',
    copyCaption: 'Copy caption',
    copied: 'Copied',
    caption: 'Caption',
    dataLine: 'Data: ',
    fallback: 'Select the text and copy it.',
    publishFirst: 'Publish a public page to share it',
    noVideo: 'This film’s video is no longer stored.',
    loadError: 'Couldn’t load the film’s page just now. Try again.'
  };
  const SLUG = /^[A-Za-z0-9_-]{22}$/;                         // the same rule as the public film page
  const LOCAL_PATH = /^\/(?!\/)[A-Za-z0-9._\/-]+$/;           // a same-site file: only for mock checks (opts.local)
  const cfg = () => (typeof window !== 'undefined' ? window.ryagramConfig : undefined);

  const httpsUrl = u => { try { const x = new URL(u); return x.protocol === 'https:' ? x.href : null; } catch { return null; } };
  const videoHref = (page, local) => {
    const u = page && page.video_url;
    if (typeof u !== 'string') return null;
    return httpsUrl(u) || (local && LOCAL_PATH.test(u) ? u : null);
  };
  const oneLine = s => String(s).replace(/\s+/g, ' ').trim();

  // The source names a film's public page lists (summary.datasets[].sources[].name), each once, in order. Nothing is invented: none listed = none returned.
  function sourceNames(page) {
    const out = [];
    const ds = page && page.summary && Array.isArray(page.summary.datasets) ? page.summary.datasets : [];
    for (const d of ds) for (const s of (d && Array.isArray(d.sources) ? d.sources : [])) {
      const n = s && typeof s.name === 'string' ? oneLine(s.name) : '';
      if (n && !out.includes(n)) out.push(n);
    }
    return out;
  }

  // Line 1 the title; line 2 one line on what it shows (the subhead when it differs from the title, else the headline when it differs, else nothing);
  // line 3 'Data: <sources>' when the page lists any; the last line the film's page link.
  function captionFor(page, url) {
    const s = (page && page.summary) || {};
    const title = oneLine((page && page.title) || s.headline || '');
    const lines = [];
    if (title) lines.push(title);
    const shows = [s.subhead, s.headline].map(x => (typeof x === 'string' ? oneLine(x) : '')).find(x => x && x !== title);
    if (shows) lines.push(shows);
    const names = sourceNames(page);
    if (names.length) lines.push(WORDS.dataLine + names.join(', '));
    if (url) lines.push(url);
    return lines.join('\n');
  }

  // The film's own page address. mock = the local sample data page.
  function pageUrl(slug, mock) { return mock ? `${location.origin}/film/?mock&s=${slug}` : `${location.origin}/film/?s=${slug}`; }

  // The public JSON of a published film, read lazily. Only a slug the film page itself accepts is requested. window.ryagramMockPublicPage is defined by the local mock only.
  async function fetchPage(slug, opts) {
    if (!SLUG.test(String(slug || ''))) throw new Error('bad slug');
    if (typeof window !== 'undefined' && typeof window.ryagramMockPublicPage === 'function') return window.ryagramMockPublicPage(slug);
    const base = (opts && opts.base) || (cfg() && cfg().supabaseUrl);
    if (!base) throw new Error('not configured');
    const doFetch = (opts && opts.fetch) || fetch;
    const res = await doFetch(`${base}/functions/v1/film-page?s=${slug}`);
    if (!res.ok) throw new Error(`status ${res.status}`);
    return res.json();
  }

  // The default copier. Rejects when the browser will not copy.
  const defaultCopy = text => navigator.clipboard.writeText(text);

  // A button that copies text() and says Copied for about two seconds. When copying fails, onFail() runs (it selects the text and shows the fallback sentence).
  function copyButton(h, label, text, copy, onFail, cls) {
    const btn = h('button', { class: cls || 'button secondary small', type: 'button' }, label);
    let timer = null;
    btn.addEventListener('click', async () => {
      let value;
      try { value = await text(); } catch { return; }
      if (value == null) return;
      try { await copy(value); btn.textContent = WORDS.copied; clearTimeout(timer); timer = setTimeout(() => { btn.textContent = label; }, 2000); }
      catch { onFail(value); }
    });
    return btn;
  }

  function downloadAnchor(h, href) {
    return h('a', { class: 'button secondary small', href, download: '', target: '_blank', rel: 'noopener' }, WORDS.download);
  }

  // The block: heading, [Copy link] (primary), [Download the video] (only when the film has a stored video; otherwise the unavailable line), the caption and [Copy caption].
  // opts: { h, page, url, copy, local, noLink } noLink = leave out Copy link (the app's panel already has its own).
  function make(opts) {
    const { h, page, url } = opts, copy = opts.copy || defaultCopy;
    const note = h('p', { class: 'film-share-note', role: 'status' });
    const urlBox = opts.noLink ? null : h('input', { class: 'film-share-link', type: 'text', readonly: true, value: url, 'aria-label': WORDS.copyLink });
    const box = h('textarea', { class: 'film-share-caption', readonly: true, rows: '5', id: 'film-share-caption', 'aria-label': WORDS.caption });
    const caption = captionFor(page, url);
    box.value = caption;
    const failOn = el => () => { note.textContent = WORDS.fallback; el.focus(); el.select(); };
    const href = videoHref(page, opts.local);
    const row = [
      urlBox ? copyButton(h, WORDS.copyLink, () => url, copy, failOn(urlBox), 'button primary small') : null,
      href ? downloadAnchor(h, href) : h('span', { class: 'film-share-novideo' }, WORDS.noVideo)
    ];
    return h('section', { class: 'film-share', 'aria-labelledby': 'film-share-h' },
      h('h2', { id: 'film-share-h' }, WORDS.heading),
      h('div', { class: 'film-share-actions' }, row),
      urlBox,
      h('label', { for: 'film-share-caption' }, WORDS.caption), box,
      h('div', { class: 'film-share-actions' }, copyButton(h, WORDS.copyCaption, () => caption, copy, failOn(box))),
      note);
  }

  // The Share row in My films: Copy link right away (the address is the slug), Download the video and Copy caption read the public page JSON the first time they are used (and keep it).
  // opts: { h, slug, mock, copy, fetchPage, local }
  function rowShare(opts) {
    const { h, slug } = opts, copy = opts.copy || defaultCopy, load = opts.fetchPage || fetchPage;
    const url = pageUrl(slug, opts.mock);
    const note = h('p', { class: 'film-share-note', role: 'status' });
    const box = h('textarea', { class: 'film-share-caption', readonly: true, rows: '4', hidden: true, 'aria-label': WORDS.caption });
    let page = null;
    const get = async () => {
      if (page) return page;
      try { page = await load(slug); note.textContent = ''; return page; } catch { note.textContent = WORDS.loadError; return null; }
    };
    const showText = value => () => { box.hidden = false; box.value = value; note.textContent = WORDS.fallback; box.focus(); box.select(); };
    const linkBtn = copyButton(h, WORDS.copyLink, () => url, copy, showText(url), 'button primary small');
    const capBtn = copyButton(h, WORDS.copyCaption, async () => { const p = await get(); return p ? captionFor(p, url) : null; }, copy, value => showText(value)());
    const dl = h('button', { class: 'button secondary small', type: 'button' }, WORDS.download);
    dl.addEventListener('click', async () => {
      const p = await get(); if (!p) return;
      const href = videoHref(p, opts.local);
      if (!href) { note.textContent = WORDS.noVideo; return; }
      const a = downloadAnchor(h, href); a.hidden = true; dl.after(a); a.click(); a.remove();
    });
    return h('div', { class: 'film-share-row' }, h('span', { class: 'film-share-label' }, WORDS.share), linkBtn, dl, capBtn, note, box);
  }

  // A film is a compilation (never shared from here) when its project has a compilation request. compilationIds = a Set of project ids from data.myFilmPages().
  const isCompilation = (film, compilationIds) => !!(film && film.project && compilationIds && compilationIds.has(film.project.id));

  // For My films: the slug to share when this row is a finished DATA film with a published public page, else null.
  function shareSlugFor(row, film, info) {
    if (!row || row.status !== 'ready' || !info || !info.pages || isCompilation(film, info.compilationIds)) return null;
    const v = film && film.version;
    const p = v && info.pages.get(v.id);
    return p && SLUG.test(p.slug) ? p.slug : null;
  }

  const api = { WORDS, SLUG, sourceNames, captionFor, pageUrl, fetchPage, make, rowShare, isCompilation, shareSlugFor, videoHref };
  if (typeof window !== 'undefined') window.ryagramFilmShare = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
