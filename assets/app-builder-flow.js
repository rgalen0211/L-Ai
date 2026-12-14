// PROTOTYPE (GEO 12-14, Ryan's rulings of the same day): the new data-film builder, three screens, replacing the 7-step tutorial wizard (app-builder.js) as the way in.
//   1  #/make          What is your film about? Topic and limits (place, years), with "Upload your own data" right beside it. A small "Try a sample" link. No ready-made films.
//   2  #/make/sources  Data that fits, split Free and Paid, each with its source and licence. Ryagram hosts no data library: these are sources, not a shelf of files.
//   3  #/make/edit     Straight into the live editor (app-editor.js, NOT forked) with a recommended view the person can change, and the film's mechanics above it:
//                      years, pace, 1 dot = N, place level; colours are the editor's own Look panel. The first picture (the contact sheet) is free.
// The tutorial is a one-time overlay for a new person: dismissible, remembered, never shown again on its own.
// REUSED, not copied: the topic matcher (app-describe.js match/levelOf/placeFit), the guided-builder function (catalog, describe, compile), the app's own project,
// story and contact-sheet calls, the existing sample walk (#/build/sample), "Use my own data" (#/own-data), and the live editor itself.
// MOCKED here (listed in proposals/GEO-BUILDER-FLOW-PROTOTYPE-1214.md): the Paid column, 1 dot = N, the place-level switch and the globe/world/single-state views
// do not reach the engine yet; the page says so next to each.
// OFF unless the config switch builderFlow is true, or mock mode on this computer with ?flow in the address.
(function () {
  'use strict';
  const TOUR_KEY = 'ryagram.flow.tourSeen';
  const VIEWS = [
    ['globe', 'Globe', 'The whole world on a globe you can turn.'],
    ['world', 'World map', 'Countries on a flat world map.'],
    ['us', 'US map', 'The United States, state by state or county by county.'],
    ['state', 'One state', 'A single state, county by county.'],
    ['line', 'Lines', 'The top places as lines over time. Works for any data.']
  ];
  const LEVEL_WORDS = { country: 'Country', state: 'State', county: 'County', city: 'City' };
  const PLACES = [['world', 'The world'], ['country', 'The whole US'], ['state', 'One state'], ['county', 'Counties in a state']];
  const PACE = { min: 0.25, max: 5, step: 0.25, start: 1 };

  const flagOn = () => window.ryagramConfig?.builderFlow === true || (!!window.ryagramMock && /[?&]flow(&|$)/.test(location.search || ''));

  // "#/make", "#/make/sources?q=..", "#/make/edit?ds=..": the page and its query, or null for any other address.
  function parse(hash) {
    const m = /^#\/make(?:\/(sources|edit))?(?:\?(.*))?$/.exec(String(hash || ''));
    if (!m) return null;
    const q = new URLSearchParams(m[2] || '');
    const year = v => (/^\d{4}$/.test(v || '') ? v : '');
    const place = PLACES.some(([id]) => id === q.get('place')) ? q.get('place') : 'country';
    return { page: m[1] || 'start', text: String(q.get('q') || '').slice(0, 300), place, from: year(q.get('from')), to: year(q.get('to')), ds: String(q.get('ds') || '').slice(0, 80) };
  }
  function href(page, a) {
    const q = new URLSearchParams();
    if (a.text) q.set('q', a.text);
    if (a.place && a.place !== 'country') q.set('place', a.place);
    if (a.from) q.set('from', a.from);
    if (a.to) q.set('to', a.to);
    if (a.ds) q.set('ds', a.ds);
    const s = q.toString();
    return `#/make${page === 'start' ? '' : '/' + page}${s ? '?' + s : ''}`;
  }

  // Which views can show this data, and which one Ryagram recommends. PROTOTYPE RULE: the shared recommender is CONNECT's view_recommend.ts (L-Ai branch at 7810deec,
  // not on main yet); this mirrors its walk in four lines so the screen can be judged. The person may pick any view the data can be drawn on; the pick is always shown.
  function views(d, ask) {
    const level = window.ryagramDescribe ? window.ryagramDescribe.levelOf(d && d.geography) : '';
    const can = { globe: level === 'country', world: level === 'country', us: level === 'state' || level === 'county', state: level === 'county', line: true };
    let best = 'line', why = 'Lines work for any data.';
    if (level === 'country') { best = 'world'; why = 'This data is by country, so a world map shows all of it.'; }
    if (level === 'state') { best = 'us'; why = 'This data is by state, so a US map shows every state.'; }
    if (level === 'county') {
      best = ask && (ask.place === 'state' || ask.place === 'county') ? 'state' : 'us';
      why = best === 'state' ? 'You asked about one state, and this data is by county.' : 'This data is by county, so a US map shows every county.';
    }
    return { level, can, best, why };
  }
  const levelsUpTo = level => (['county', 'state', 'country'].includes(level) ? ['county', 'state', 'country'].slice(['county', 'state', 'country'].indexOf(level)) : []);

  function create({ h, data, busy, showError }) {
    let catalog = null;
    const getCatalog = async () => (catalog || (catalog = ((await data.builderCatalog()) || {}).datasets || []));
    const describe = window.ryagramDescribe;
    const sourceLine = d => h('p', { class: 'bf-src' }, h('span', {}, 'Source: '), d.publisher || 'not given',
      /^https?:\/\/[^\s<>"']{1,290}$/i.test(String(d.url || '')) ? [' (', h('a', { href: d.url, target: '_blank', rel: 'noopener noreferrer' }, new URL(d.url).hostname), ')'] : null);
    const licenceLine = d => h('p', { class: 'bf-src' }, h('span', {}, 'Licence: '), d.licence_short || 'not given');
    const steps = n => h('ol', { class: 'bf-steps', 'aria-label': 'Three screens' },
      ['Your question', 'Data that fits', 'Your film'].map((w, i) => h('li', { class: i + 1 === n ? 'on' : i + 1 < n ? 'done' : '', 'aria-current': i + 1 === n ? 'step' : null }, `${i + 1}. ${w}`)));

    // ---- the one-time tour: an overlay on the first screen for someone who has never closed it. Closing it (button, x, Esc or the backdrop) remembers it for good.
    function tour() {
      let seen = false;
      try { seen = !!window.localStorage.getItem(TOUR_KEY); } catch { seen = false; }
      if (seen) return null;
      let box = null;
      const close = () => { try { window.localStorage.setItem(TOUR_KEY, String(Date.now())); } catch { /* blocked storage: closes for this page only */ } box.remove(); document.removeEventListener('keydown', onKey); };
      const onKey = e => { if (e.key === 'Escape') close(); };
      document.addEventListener('keydown', onKey);
      box = h('div', { class: 'bf-tour', role: 'dialog', 'aria-modal': 'true', 'aria-labelledby': 'bf-tour-h', onclick: e => { if (e.target === box) close(); } },
        h('div', { class: 'bf-tour-card' },
          h('button', { class: 'bf-x', type: 'button', 'aria-label': 'Close the tour', onclick: close }, '×'),
          h('h2', { id: 'bf-tour-h' }, 'How Ryagram makes a film'),
          h('ol', {},
            h('li', {}, h('strong', {}, 'Ask. '), 'Say what your film is about, and where and when. Or upload your own spreadsheet.'),
            h('li', {}, h('strong', {}, 'Pick the data. '), 'Ryagram suggests sources, free and paid, each with who publishes it and its licence.'),
            h('li', {}, h('strong', {}, 'Shape it live. '), 'You land in the editor with a recommended view. Change the view, years, pace and colours there. Your first picture is free.')),
          h('p', { class: 'form-note' }, 'This shows once. Help is always in the menu.'),
          h('button', { class: 'button primary', type: 'button', id: 'bf-tour-ok', onclick: close }, 'Got it')));
      setTimeout(() => { const b = document.getElementById('bf-tour-ok'); if (b) b.focus(); }, 0);
      return box;
    }

    // ---- screen 1: the question
    function startView(a, ownDataHref) {
      const text = h('input', { id: 'bf-q', type: 'text', maxlength: '300', value: a.text, placeholder: 'e.g. new homes built in each county since 2000', 'aria-describedby': 'bf-q-note', autocomplete: 'off' });
      const place = h('select', { id: 'bf-place' }, PLACES.map(([id, w]) => h('option', { value: id, selected: id === a.place }, w)));
      const from = h('input', { id: 'bf-from', type: 'text', inputmode: 'numeric', maxlength: '4', value: a.from, placeholder: 'any', 'aria-label': 'From year' });
      const to = h('input', { id: 'bf-to', type: 'text', inputmode: 'numeric', maxlength: '4', value: a.to, placeholder: 'any', 'aria-label': 'To year' });
      const note = h('p', { class: 'form-note app-error', role: 'alert', hidden: true });
      const form = h('form', { class: 'bf-ask', onsubmit: e => {
        e.preventDefault();
        const ask = { text: text.value.trim(), place: place.value, from: from.value.trim(), to: to.value.trim() };
        if (!ask.text) { note.textContent = 'Say in a few words what your film is about.'; note.hidden = false; text.focus(); return; }
        if ((ask.from && !/^\d{4}$/.test(ask.from)) || (ask.to && !/^\d{4}$/.test(ask.to))) { note.textContent = 'Years are four digits, like 1990. Leave them empty for any years.'; note.hidden = false; return; }
        location.hash = href('sources', ask);
      } },
        h('label', { for: 'bf-q' }, 'What is your film about?'),
        text,
        h('p', { class: 'form-note', id: 'bf-q-note' }, 'Plain words are fine. Ryagram finds data that fits and says what it does not cover.'),
        h('div', { class: 'bf-limits' },
          h('div', {}, h('label', { for: 'bf-place' }, 'Where'), place),
          h('div', {}, h('span', { class: 'bf-lab' }, 'When'), h('div', { class: 'bf-years' }, from, h('span', {}, 'to'), to))),
        note,
        h('button', { class: 'button primary', type: 'submit', id: 'bf-find' }, 'Find data'));
      const own = h('aside', { class: 'bf-own', 'aria-labelledby': 'bf-own-h' },
        h('h2', { id: 'bf-own-h' }, 'Have your own data?'),
        h('p', {}, 'A spreadsheet of places and years (CSV or Excel) becomes a film the same way.'),
        ownDataHref ? h('a', { class: 'button secondary', id: 'bf-upload', href: ownDataHref }, 'Upload your own data')
          : [h('button', { class: 'button secondary', id: 'bf-upload', type: 'button', disabled: true }, 'Upload your own data'), h('p', { class: 'form-note' }, 'Uploads are not open yet.')]);
      return [steps(1), h('h1', { tabindex: '-1' }, 'Make a data film'),
        h('div', { class: 'bf-grid' }, h('section', { class: 'bf-card bf-main' }, form), own),
        h('p', { class: 'bf-sample' }, 'Just looking? ', h('a', { href: '#/build/sample', id: 'bf-sample' }, 'Try a sample'), ' (makes nothing).'),
        tour()];
    }

    // ---- screen 2: data that fits, Free and Paid
    async function sourcesView(a) {
      const list = await getCatalog();
      const found = describe ? describe.match(list, { text: a.text, place: a.place === 'world' ? 'country' : a.place, from: a.from, to: a.to }) : { matches: [], closest: [] };
      const card = (d, notes, fits) => h('li', { class: 'bf-card bf-ds' },
        h('h3', {}, d.title),
        h('p', { class: 'meta' }, [d.geography, d.period ? `${d.period.from} to ${d.period.to || 'now'}${d.period.cadence === 'monthly' ? ', monthly' : ''}` : ''].filter(Boolean).join(' · ')),
        sourceLine(d), licenceLine(d),
        notes && notes.length ? h('ul', { class: 'bf-notes' }, notes.map(n => h('li', {}, n))) : null,
        h('a', { class: fits ? 'button primary' : 'button secondary', href: href('edit', { ...a, ds: d.id }), 'data-use': d.id }, 'Use this data'));
      const free = found.matches.length ? found.matches.map(x => card(x.dataset, x.notCovered, x.fits))
        : found.closest.map(x => card(x.dataset, [x.note], false));
      return [steps(2), h('p', {}, h('a', { class: 'back', href: href('start', a) }, '← Change your question')),
        h('h1', { tabindex: '-1' }, 'Data that fits'),
        h('p', { class: 'form-intro' }, `For “${a.text}”`, a.place !== 'country' ? `, ${PLACES.find(([id]) => id === a.place)[1].toLowerCase()}` : '', a.from || a.to ? `, ${a.from || 'any'} to ${a.to || 'now'}` : '', '.'),
        h('div', { class: 'bf-split' },
          h('section', { 'aria-labelledby': 'bf-free-h' },
            h('h2', { id: 'bf-free-h' }, 'Free ', h('span', { class: 'bf-pill' }, `${free.length}`)),
            free.length ? h('ul', { class: 'bf-list' }, free) : h('p', { class: 'form-note', role: 'status' }, 'No free source fits yet. Try other words, or upload your own data.'),
            !found.matches.length && found.closest.length ? h('p', { class: 'form-note' }, 'Nothing matched your words. These are the closest, and they are not the same thing.') : null),
          h('section', { 'aria-labelledby': 'bf-paid-h' },
            h('h2', { id: 'bf-paid-h' }, 'Paid ', h('span', { class: 'bf-pill bf-mock' }, 'mock')),
            h('ul', { class: 'bf-list' }, h('li', { class: 'bf-card bf-ds bf-mockcard' },
              h('h3', {}, 'Example paid source'),
              h('p', { class: 'meta' }, 'PROTOTYPE: no paid source is listed yet.'),
              h('p', { class: 'bf-src' }, h('span', {}, 'Source: '), 'the publisher, with a link'),
              h('p', { class: 'bf-src' }, h('span', {}, 'Licence: '), 'what you may do with it, and the price'),
              h('button', { class: 'button secondary', type: 'button', disabled: true }, 'Not available'))))),
        h('p', { class: 'form-note' }, 'Ryagram does not keep a library of data. It reads each source from its publisher when your film is made.')];
    }

    // ---- screen 3: the live editor, with the film's view and mechanics above it
    async function editView(a, onStop, editor) {
      const list = await getCatalog();
      const d = list.find(x => x.id === a.ds);
      if (!d) return [steps(3), h('h1', { tabindex: '-1' }, 'That data is not available'), h('a', { class: 'button primary', href: href('sources', a) }, 'Back to data that fits')];
      const v = views(d, a);
      const monthly = d.period && d.period.cadence === 'monthly';
      const yr = s => String(s || '').slice(0, 4);
      const s = { view: v.best, from: a.from || yr(d.period && d.period.from), to: a.to || yr(d.period && d.period.to) || '', pace: PACE.start, dot: '', level: v.level };
      const summary = h('p', { class: 'bf-summary', role: 'status', id: 'bf-summary' });
      const paint = () => {
        const vw = VIEWS.find(([id]) => id === s.view);
        summary.textContent = `Your film: ${vw[1]}, ${s.from || 'first year'} to ${s.to || 'latest'}, ${s.pace} s per year${s.dot ? `, 1 dot = ${Number(s.dot).toLocaleString('en-US')}` : ''}${s.level ? `, by ${LEVEL_WORDS[s.level].toLowerCase()}` : ''}.`;
        for (const b of viewRow.querySelectorAll('button')) b.setAttribute('aria-pressed', String(b.dataset.view === s.view));
        viewNote.textContent = s.view === v.best ? `Recommended: ${v.why}` : `You chose ${vw[1]}. Ryagram recommends ${VIEWS.find(([id]) => id === v.best)[1]}: ${v.why}`;
      };
      const viewRow = h('div', { class: 'bf-views', role: 'group', 'aria-label': 'View' }, VIEWS.map(([id, w, tip]) => h('button', {
        type: 'button', class: 'bf-view', 'data-view': id, title: tip, disabled: !v.can[id], 'aria-pressed': 'false',
        onclick: () => { s.view = id; paint(); } }, w, id === v.best ? h('span', { class: 'bf-rec' }, 'recommended') : null, !v.can[id] ? h('span', { class: 'bf-cant' }, 'cannot show this data') : null)));
      const viewNote = h('p', { class: 'form-note', id: 'bf-view-note' });
      const num = (id, label, val, attrs, on) => h('div', { class: 'bf-field' }, h('label', { for: id }, label), h('input', { id, type: 'text', inputmode: 'decimal', value: val, ...attrs, onchange: e => { on(e.target); paint(); } }));
      const levels = levelsUpTo(v.level);
      const mech = h('section', { class: 'bf-card bf-mech', 'aria-labelledby': 'bf-mech-h' },
        h('h2', { id: 'bf-mech-h' }, 'Your film'),
        viewRow, viewNote,
        h('div', { class: 'bf-fields' },
          num('bf-y1', 'From year', s.from, { maxlength: '4' }, t => { if (/^\d{4}$/.test(t.value)) s.from = t.value; else t.value = s.from; }),
          num('bf-y2', 'To year', s.to, { maxlength: '4', placeholder: 'latest' }, t => { if (/^\d{4}$/.test(t.value) || !t.value) s.to = t.value; else t.value = s.to; }),
          num('bf-pace', 'Seconds per year', String(s.pace), {}, t => { const n = Math.min(PACE.max, Math.max(PACE.min, Math.round(Number(t.value) / PACE.step) * PACE.step)); if (Number.isFinite(n)) s.pace = n; t.value = String(s.pace); }),
          num('bf-dot', '1 dot =', '', { placeholder: 'off', 'aria-describedby': 'bf-dot-note' }, t => { const n = Math.round(Number(t.value.replace(/,/g, ''))); s.dot = n > 0 ? String(n) : ''; t.value = s.dot; }),
          h('div', { class: 'bf-field' }, h('label', { for: 'bf-level' }, 'Place level'),
            h('select', { id: 'bf-level', disabled: levels.length < 2, onchange: e => { s.level = e.target.value; paint(); } }, (levels.length ? levels : ['']).map(l => h('option', { value: l, selected: l === s.level }, l ? LEVEL_WORDS[l] : 'One level only'))))),
        h('p', { class: 'form-note', id: 'bf-dot-note' }, 'PROTOTYPE: 1 dot = N, the place level and the globe, world and one-state views are shown here but not sent to the engine yet. Years, pace and the view type are.'),
        h('p', { class: 'form-note' }, 'Colours are in the Look panel of the editor below.'),
        summary);
      const out = h('p', { class: 'form-note app-error', role: 'alert', hidden: true });
      const make = h('button', { class: 'button primary', type: 'button', id: 'bf-first' }, 'Make my first picture (free)');
      make.addEventListener('click', async () => {
        out.hidden = true;
        const yearOf = (y, end) => (!y ? undefined : monthly ? `${y}-${end ? '12' : '01'}` : y);
        const req = { dataset: d.id, film_type: s.view === 'line' ? 'line' : 'map', title: a.text ? a.text.charAt(0).toUpperCase() + a.text.slice(1) : d.title };
        const years = {}; if (yearOf(s.from)) years.start = yearOf(s.from); if (yearOf(s.to, true)) years.end = yearOf(s.to, true);
        if (Object.keys(years).length) req.years = years;
        await busy(make, 'Making…', async () => {
          try {
            const compiled = await data.builderCompile(req);
            const story = compiled.story;
            const clip = (story.sequence && story.sequence.clips || []).find(c => c && c.kind === 'render');
            if (clip) clip.hold_seconds = s.pace;
            const made = await data.createProject(req.title);
            await data.saveStory(made.version.id, story);
            await data.submitJob(made.version.id, 'contact_sheet', {}, null);
            location.hash = `#/v/${made.version.id}`;
          } catch (err) {
            const said = err && Array.isArray(err.errors) && err.errors.length ? err.errors.join(' ') : null;
            if (said) { out.textContent = said; out.hidden = false; } else showError(out, err);
          }
        });
      });
      paint();
      const ed = editor ? editor(onStop) : h('p', { class: 'form-note', role: 'status' }, 'The live editor is not switched on for this account, so only the film settings show here.');
      return [steps(3), h('p', {}, h('a', { class: 'back', href: href('sources', a) }, '← Other data')),
        h('div', { class: 'bf-head' }, h('div', {}, h('h1', { tabindex: '-1' }, d.title), sourceLine(d), licenceLine(d)), h('div', { class: 'bf-go' }, make, h('p', { class: 'form-note' }, 'A contact sheet of still frames. Free, about 5 minutes.'), out)),
        mech, h('div', { class: 'bf-editor' }, ed)];
    }

    async function view(m, onStop, opts = {}) {
      if (m.page === 'sources') return sourcesView(m);
      if (m.page === 'edit') return editView(m, onStop, opts.editor || null);
      return startView(m, opts.ownDataHref || null);
    }
    return { view };
  }

  window.ryagramBuilderFlow = { flagOn, parse, href, views, create, TOUR_KEY };
})();
