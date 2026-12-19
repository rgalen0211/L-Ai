// PROTOTYPE (GEO 12-14, Ryan's rulings of the same day): the new data-film builder, three screens, replacing the 7-step tutorial wizard (app-builder.js) as the way in.
//   1  #/make          What is your film about? Topic and limits (place, years), with "Upload your own data" right beside it. A small "Try a sample" link. No ready-made films.
//   2  #/make/sources  Data that fits, split Free and Paid, each with its source and licence. Ryagram hosts no data library: these are sources, not a shelf of files.
//   3  #/make/edit     Straight into the live editor (app-editor.js, NOT forked) with a recommended view the person can change, and the film's mechanics above it:
//                      years, pace, 1 dot = N, place level; colours are the editor's own Look panel. The first picture (the contact sheet) is free.
// The tutorial is a one-time overlay for a new person: dismissible, remembered, never shown again on its own.
// REUSED, not copied: the topic matcher (app-describe.js match/levelOf/placeFit), the guided-builder function (catalog, describe, compile), the app's own project,
// story and contact-sheet calls, the existing sample walk (#/build/sample), "Use my own data" (#/own-data), and the live editor itself.
// Round 2 (Ryan 12-14, second list): the Free column is the guided-builder function's "sources" answer (the person's topic against the real catalog, on the server); Paid is a
// "coming soon" note with no prices; screen 3 makes a DRAFT film of the chosen data (compile, project, story; no job, no credit) and opens the live editor on it, the same editor
// as #/editor/data/<project>; the tour is remembered on the ACCOUNT (Auth user_metadata), not the browser.
// Round 4 (Ryan 12-14, ENGINE's paper proposals/ENGINE-VIEW-FIELDS-1214.md): views, place level and 1 dot = N are ENGINE's story fields (settings.extent, settings.level,
// settings.dot_value, view globe/map/line, settings.state_insets), put in the story by storyNow(); every greyed-out choice shows ENGINE's own sentence (viewfields.py).
// Upload your own data (Ryan 12-15): #/make/upload reads the person's CSV in the browser (app-csv-read.js), says what it found and every problem, offers only the views ENGINE draws
// for an upload of that shape AND Ryagram offers for uploads (the guided-builder function's upload_views), then sends the file to the person's own private slot (the existing
// startUpload / confirmMapping path, with the trust label ticked) and opens screen 3 on it: #/make/edit?up=<dataset>. The data can always be downloaded back, before and after.
// Excel (Ryan 12-18): an .xlsx is read here too (app-xlsx-read.js, no library), first sheet by default or the sheet the person picks, through the same reader, report,
// refusals and views; the chosen sheet is sent as a CSV of exactly what was read, so the worker reads the same table and no other sheet leaves the computer.
// Sample film (Ryan 12-18): a new account (one that never had a project, archived ones included) gets ONE ready-made draft film of public housing data in My films to play with:
// county building permits per 1,000 residents (bps_county_permits, the one housing dataset in the listable catalog), made exactly as screen 3 makes a draft (the function's compile,
// ENGINE's clip fields, no job, no credit). My films marks it Sample, opens it on screen 3 (#/make/edit?ds=..&film=<project>: the view picker, the film's settings and the live
// editor with its Look panel) and can delete it (archive, as Archive project does); it never comes back. It is a film the person makes, not one already on YouTube.
// OFF unless the config switch builderFlow is true, or mock mode on this computer with ?flow in the address.
(function () {
  'use strict';
  const TOUR_KEY = 'ryagram.flow.tourSeen';             // the old per-browser key: read once so someone who closed the tour before is not shown it again
  const TOUR_NOTE = 'builder_tour';                       // the account's note (data.noteSeen / markNoteSeen)
  const DRAFTS = 'ryagram.flow.drafts';                  // this tab's draft films, by dataset, so going back and forth does not make a new film each time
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
  // The page's side of CONNECT's VIEW_FIELDS_ON_WORKER (supabase/functions/connect-core/view_fields.ts): true once the drawing machine (the worker) runs an engine that takes
  // the globe view and the new clip fields (ENGINE 64498080). The config key viewFieldsOnWorker is MISSING today, so it is off and the globe keeps its coming-soon words;
  // flip both together when WORKER's update has them. Read like every page switch: true for everyone, or 'account' for the people an admin names. Mock: ?viewfields.
  const viewFieldsOnWorker = () => !!(window.ryagramSwitches && window.ryagramSwitches.featureOn('viewFieldsOnWorker') === true)
    || (!!window.ryagramMock && /[?&]viewfields(&|$)/.test(location.search || ''));
  const GLOBE_SOON = 'The 3D globe is coming soon. It is not available yet.';

  // "#/make", "#/make/sources?q=..", "#/make/edit?ds=..": the page and its query, or null for any other address.
  const UUID = /^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$/;
  const VIEW_IDS = ['globe', 'world', 'us', 'state', 'line'];
  function parse(hash) {
    const m = /^#\/make(?:\/(sources|edit|upload))?(?:\?(.*))?$/.exec(String(hash || ''));
    if (!m) return null;
    const q = new URLSearchParams(m[2] || '');
    const year = v => (/^\d{4}$/.test(v || '') ? v : '');
    const place = PLACES.some(([id]) => id === q.get('place')) ? q.get('place') : 'country';
    return { page: m[1] || 'start', text: String(q.get('q') || '').slice(0, 300), place, from: year(q.get('from')), to: year(q.get('to')), ds: String(q.get('ds') || '').slice(0, 80),
      up: UUID.test(q.get('up') || '') ? q.get('up') : '', view: VIEW_IDS.includes(q.get('view')) ? q.get('view') : '', film: UUID.test(q.get('film') || '') ? q.get('film') : '' };
  }
  function href(page, a) {
    const q = new URLSearchParams();
    if (a.text) q.set('q', a.text);
    if (a.place && a.place !== 'country') q.set('place', a.place);
    if (a.from) q.set('from', a.from);
    if (a.to) q.set('to', a.to);
    if (a.ds) q.set('ds', a.ds);
    if (a.up) q.set('up', a.up);
    if (a.view) q.set('view', a.view);
    if (a.film) q.set('film', a.film);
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
    // Remembered on the ACCOUNT (Ryan 12-14): a person who closed it on one computer is not shown it on another. The account is asked first; the page shows nothing until it answers.
    const accountNotes = typeof data.noteSeen === 'function' && typeof data.markNoteSeen === 'function';
    async function tourSeen() {
      if (accountNotes) return data.noteSeen(TOUR_NOTE);
      try { return !!window.localStorage.getItem(TOUR_KEY); } catch { return false; }
    }
    function tour() {
      let box = null;
      const close = () => {
        if (accountNotes) data.markNoteSeen(TOUR_NOTE).catch(() => { /* not saved: it may show once more on another visit; nothing else depends on it */ });
        else { try { window.localStorage.setItem(TOUR_KEY, String(Date.now())); } catch { /* blocked storage: closes for this page only */ } }
        box.remove(); document.removeEventListener('keydown', onKey);
      };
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
          h('p', { class: 'form-note' }, 'This shows once for your account. Help is always in the menu.'),
          h('button', { class: 'button primary', type: 'button', id: 'bf-tour-ok', onclick: close }, 'Got it')));
      setTimeout(() => { const b = document.getElementById('bf-tour-ok'); if (b) b.focus(); }, 0);
      return box;
    }

    // ---- screen 1: the question
    async function startView(a, ownDataHref) {
      const showTour = !(await tourSeen());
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
        showTour ? tour() : null];
    }

    // ---- "Upload your own data" (Ryan 12-15): read in the browser first, then the existing private upload path
    const offers = {};
    const uploadOffer = async geo => offers[geo] || (offers[geo] = await data.builderUploadViews(geo).then(r => uploadVf(r)));
    function saveBlob(blob, name) {
      const url = URL.createObjectURL(blob);
      const link = h('a', { href: url, download: name });
      document.body.append(link); link.click(); link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 60000);
    }
    // The worker reads the file on its own computer; the page waits for its report (or its plain refusal), up to two minutes.
    async function waitRead(id, wait = ms => new Promise(r => setTimeout(r, ms))) {
      for (let i = 0; i < 80; i++) {
        const ds = ((await data.listUploads()) || []).find(x => x.id === id);
        const c = window.ryagramUploads.chip(ds, ds && ds.ingest);
        if (c.key === 'failed') throw new Error(c.detail);
        if (ds && ds.ingest_report) return ds;
        await wait(1500);
      }
      throw new Error('Ryagram is still reading your file. It is saved: open it later from your films, or try again in a minute.');
    }
    async function uploadView(a) {
      const U = window.ryagramUploads, R = window.ryagramCsvRead, X = window.ryagramXlsxRead;
      const input = h('input', { id: 'bf-file', type: 'file', accept: '.csv,.tsv,.xlsx,text/csv,text/tab-separated-values,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'aria-describedby': 'bf-file-note' });
      const box = h('div', { id: 'bf-read' });
      // book: an Excel workbook read here (app-xlsx-read.js); rows: the chosen sheet's rows, read exactly as a CSV's rows are
      const st = { file: null, text: '', value: undefined, state: '', view: '', acked: false, book: null, sheet: '', rows: null };
      const bad = t => box.replaceChildren(h('ul', { class: 'bf-notes bf-bad', id: 'bf-blockers' }, h('li', {}, t)));
      const bookProblem = err => (X && err instanceof X.BookError ? err.message : 'That workbook could not be opened. In Excel, save it as Excel Workbook (.xlsx) or CSV and choose it again.');
      async function pickSheet(name) {
        st.sheet = name; st.value = undefined; st.state = ''; st.view = ''; st.acked = false;
        try { st.rows = await st.book.rows(name); } catch (err) { return bad(bookProblem(err)); }
        await show();
      }
      const ex = U.EXAMPLE;
      const example = h('table', { class: 'bf-example' }, h('thead', {}, h('tr', {}, ex.head.map(c => h('th', { scope: 'col' }, c)))), h('tbody', {}, ex.rows.map(r => h('tr', {}, r.map(c => h('td', {}, c))))));
      const list = (id, items, cls) => h('ul', { class: `bf-notes ${cls || ''}`.trim(), id }, items.map(t => h('li', {}, t)));
      async function show() {
        const got = R.read(st.text, { value: st.value, state: st.state, rows: st.book ? st.rows : undefined });
        const parts = [h('h2', { id: 'bf-found-h' }, 'What we found in ', h('span', { class: 'bf-file' }, st.file.name))];
        const sheets = st.book ? st.book.sheets.length : 0;
        if (st.book) {
          parts.push(h('p', { class: 'form-note', id: 'bf-sheet-note' }, sheets > 1 ? `Reading the sheet \u201c${st.sheet}\u201d, one of ${sheets} sheets in this workbook.` : `Reading the sheet \u201c${st.sheet}\u201d.`));
          if (sheets > 1) {
            parts.push(h('div', { class: 'bf-field' }, h('label', { for: 'bf-sheet' }, 'Which sheet has your table'),
              h('select', { id: 'bf-sheet', onchange: e => pickSheet(e.target.value) }, st.book.sheets.map(x => h('option', { value: x.name, selected: x.name === st.sheet }, x.name)))));
          }
        }
        if (got.found.length) parts.push(list('bf-found', got.found));
        if (got.numbers.length > 1) {
          parts.push(h('div', { class: 'bf-field' }, h('label', { for: 'bf-value' }, 'The number your film shows'),
            h('select', { id: 'bf-value', onchange: e => { st.value = Number(e.target.value); show(); } }, got.numbers.map(i => h('option', { value: String(i), selected: i === got.chosen }, got.header[i])))));
        }
        if (got.needState) {
          parts.push(h('div', { class: 'bf-field' }, h('label', { for: 'bf-upstate' }, 'Which state are these counties in?'),
            h('select', { id: 'bf-upstate', onchange: e => { st.state = e.target.value; show(); } }, h('option', { value: '' }, 'Choose a state'),
              Object.values(R.FIPS).sort((x, y) => x[1].localeCompare(y[1])).map(([c, n]) => h('option', { value: c, selected: c === st.state }, n)))));
        }
        if (got.blockers.length) {
          parts.push(h('h3', { class: 'bf-sub' }, 'What needs fixing first'), list('bf-blockers', got.blockers, 'bf-bad'));
          parts.push(h('p', { class: 'form-note' }, !st.book ? 'Fix the file, save it as CSV and choose it again. Nothing has been sent anywhere.'
            : sheets > 1 ? 'Choose another sheet above, or fix the workbook and choose it again. Nothing has been sent anywhere.' : 'Fix the workbook and choose it again. Nothing has been sent anywhere.'));
          box.replaceChildren(...parts);
          return;
        }
        parts.push(h('h3', { class: 'bf-sub' }, 'Problems'), got.problems.length ? list('bf-problems', got.problems) : h('p', { class: 'form-note', id: 'bf-problems' }, 'No problems found.'));
        let offer;
        try { offer = await uploadOffer(got.geography); } catch (err) { const o = h('p', { class: 'app-error', role: 'alert' }); showError(o, err); box.replaceChildren(...parts, o); return; }
        const { can, whyNot } = viewChoices({ film_types: offer.film_types }, offer.view_fields, {}, viewFieldsOnWorker());
        const best = got.geography === 'us_counties' && a.place === 'state' && can.state ? 'state' : can.us ? 'us' : VIEW_IDS.find(id => can[id]) || 'line';
        if (!can[st.view]) st.view = best;
        const viewRow = h('div', { class: 'bf-views', role: 'group', 'aria-label': 'View' }, VIEWS.map(([id, w, tip]) => h('button', {
          type: 'button', class: 'bf-view', 'data-view': id, title: can[id] ? tip : whyNot[id], disabled: !can[id], 'aria-pressed': String(st.view === id),
          onclick: () => { st.view = id; for (const b of viewRow.querySelectorAll('button')) b.setAttribute('aria-pressed', String(b.dataset.view === id)); } },
          w, id === best ? h('span', { class: 'bf-rec' }, 'recommended') : null, !can[id] ? h('span', { class: 'bf-cant' }, id === 'globe' && !viewFieldsOnWorker() ? 'coming soon' : 'not for this data') : null)));
        const byWhy = new Map(); for (const [id, w] of VIEWS) if (!can[id]) byWhy.set(whyNot[id], [...(byWhy.get(whyNot[id]) || []), w]);
        parts.push(h('h3', { class: 'bf-sub' }, 'Views for your data'), viewRow,
          h('p', { class: 'form-note' }, 'You can change the view, years and pace in the editor too.'),
          byWhy.size ? h('ul', { class: 'bf-notes bf-whynot', id: 'bf-up-why-not', 'aria-label': 'Why some views are greyed out' }, [...byWhy].map(([why, ws]) => h('li', {}, h('strong', {}, `${ws.join(', ')}: `), why))) : null);
        const tick = h('input', { type: 'checkbox', id: 'bf-ack', checked: st.acked, onchange: e => { st.acked = e.target.checked; } });
        parts.push(h('div', { class: 'bf-trust', id: 'bf-trust' }, h('p', {}, h('strong', {}, U.TRUST_LABEL)), h('p', { class: 'form-note' }, U.TRUST_WARNING),
          h('label', { class: 'choice', for: 'bf-ack' }, tick, ' ', U.TRUST_ACK)));
        const base = st.file.name.replace(/\.[A-Za-z0-9]{1,5}$/, '') || 'my data';
        parts.push(h('div', { class: 'bf-dl', id: 'bf-dl' },
          h('button', { class: 'button secondary small', type: 'button', id: 'bf-dl-read', onclick: () => saveBlob(new Blob([R.tableCsv(got, ['Place', got.periods.cadence === 'monthly' ? 'Month' : 'Year', got.header[got.chosen]])], { type: 'text/csv' }), `${base} (as Ryagram read it).csv`) }, 'Download what Ryagram read (CSV)'),
          h('button', { class: 'button secondary small', type: 'button', id: 'bf-dl-file', onclick: () => saveBlob(st.file, st.file.name) }, 'Download your file')));
        if (st.book) parts.push(h('p', { class: 'form-note', id: 'bf-sheet-sent' }, 'When you open the editor, Ryagram keeps this sheet, as read above, as a CSV file in your private space. Your workbook itself is not sent.'));
        const out = h('p', { class: 'form-note app-error', role: 'alert', hidden: true });
        const status = h('p', { class: 'form-note', role: 'status', id: 'bf-up-status' });
        const go = h('button', { class: 'button primary', type: 'button', id: 'bf-up-go' }, 'Open in the editor');
        go.addEventListener('click', async () => {
          out.hidden = true;
          if (!st.acked) { out.textContent = U.trustProblem(false); out.hidden = false; tick.focus(); return; }
          await busy(go, 'Opening\u2026', async () => {
            try {
              // a workbook is sent as its chosen sheet, written out as a CSV: the worker reads the table this page read, and no other sheet leaves the computer
              const send = st.book ? new File([X.csvOf(st.rows)], `${base}${sheets > 1 ? ` - ${st.sheet.replace(/[\\/:*?"<>|]+/g, ' ').trim()}` : ''}.csv`, { type: 'text/csv' }) : st.file;
              const ck = U.checkFile(send);
              if (!ck.ok) throw new Error(ck.problem);
              status.textContent = 'Saving your file to your own private space\u2026';
              const id = await data.startUpload(send, { label: ck.label, ext: ck.ext, contentType: U.MIME[ck.ext] });
              status.textContent = 'Ryagram is reading your file\u2026';
              const ds = await waitRead(id);
              const cols = Array.isArray(ds.ingest_report.columns) ? ds.ingest_report.columns.length : 0;
              if (cols !== got.header.length) throw new Error(`Ryagram read ${cols} columns in this file, and this page read ${got.header.length}. Save it again as CSV and choose it again.`);
              await data.confirmMapping(id, U.clean(got.mapping), st.acked === true);
              status.textContent = '';
              location.hash = href('edit', { ...a, ds: '', up: id, view: st.view });
            } catch (err) { status.textContent = ''; if (err && err.message) { out.textContent = String(err.message).slice(0, 300); out.hidden = false; } else showError(out, err); }
          });
        });
        parts.push(h('div', { class: 'bf-go' }, go, status, out));
        box.replaceChildren(...parts);
      }
      input.addEventListener('change', async () => {
        st.file = (input.files && input.files[0]) || null; st.value = undefined; st.state = ''; st.view = ''; st.acked = false; st.book = null; st.sheet = ''; st.rows = null; st.text = '';
        if (!st.file) { box.replaceChildren(); return; }
        const ck = U.checkFile(st.file);
        if (!ck.ok) return bad(ck.problem);
        if (ck.ext === 'xlsx') {
          const file = st.file;
          let book, rows;
          try { book = await X.open(new Uint8Array(await file.arrayBuffer())); rows = await book.rows(book.first); } catch (err) { if (st.file === file) bad(bookProblem(err)); return; }
          if (st.file !== file) return;              // another file was chosen while this one was read
          st.book = book; st.sheet = book.first; st.rows = rows;
          return show();
        }
        if (!['csv', 'tsv'].includes(ck.ext)) return bad('This page reads CSV and Excel (.xlsx) files. In your spreadsheet program, choose Save As, then Excel Workbook (.xlsx) or CSV, and choose that file here.');
        try { st.text = await st.file.text(); } catch { return bad('That file could not be opened. Choose it again.'); }
        await show();
      });
      return [steps(1), h('p', {}, h('a', { class: 'back', href: href('start', a) }, '\u2190 Back to your question')),
        h('h1', { tabindex: '-1' }, 'Upload your own data'),
        h('section', { class: 'bf-card' },
          h('label', { for: 'bf-file' }, 'Choose a CSV or Excel file'), input,
          h('p', { class: 'form-note', id: 'bf-file-note' }, 'One row for each place and year: a column of US states or counties, a column of years and a column of numbers, like this. A CSV file or an Excel workbook (.xlsx), up to 10 MB. In a workbook you choose the sheet.'),
          example,
          h('p', { class: 'form-note' }, 'Your file is read here in your browser first. Nothing is sent until you choose Open in the editor; then it goes to your own private space, which only you can see. You can download it back at any time.'),
          box)];
    }

    // ---- screen 2: data that fits, Free and Paid. Free is the function's "sources" answer: the person's topic against the real catalog, on the server. A function that does not
    // know "sources" yet (an older deploy) is answered the old way, the page's own matcher on the catalog, which gives the same list (tests/topic-match-parity.test.mjs).
    async function lookup(a) {
      const ask = { text: a.text, place: a.place, from: a.from, to: a.to };
      try { return await data.builderSources(ask); } catch (err) { if (!/unknown action/i.test(String(err && err.message))) throw err; }
      const list = await getCatalog();
      const found = describe ? describe.match(list, { ...ask, place: a.place === 'world' ? 'country' : a.place }) : { matches: [], closest: [] };
      return { free: found.matches.map(m => ({ ...m.dataset, matched: m.matched, fits: m.fits, not_covered: m.notCovered })), closest: found.closest.map(c => ({ ...c.dataset, note: c.note })), more: 0, paid: { listed: 0, note: 'Paid sources are coming soon.' } };
    }
    async function sourcesView(a) {
      let got;
      try { got = await lookup(a); } catch (err) {
        const out = h('p', { class: 'app-error', role: 'alert' }); showError(out, err);
        return [steps(2), h('p', {}, h('a', { class: 'back', href: href('start', a) }, '\u2190 Change your question')), h('h1', { tabindex: '-1' }, 'Data that fits'), out];
      }
      const period = d => (d.period ? `${String(d.period.from).slice(0, 4)} to ${d.period.to ? String(d.period.to).slice(0, 4) : 'now'}${d.period.cadence === 'monthly' ? ', monthly' : ''}` : '');
      const card = (d, notes, fits) => h('li', { class: 'bf-card bf-ds' },
        h('h3', {}, d.title),
        h('p', { class: 'meta' }, [typeof d.geography === 'string' ? d.geography : d.geography && d.geography.label, period(d)].filter(Boolean).join(' \u00b7 ')),
        sourceLine(d), licenceLine(d),
        notes && notes.length ? h('ul', { class: 'bf-notes' }, notes.map(n => h('li', {}, n))) : null,
        h('a', { class: fits ? 'button primary' : 'button secondary', href: href('edit', { ...a, ds: d.id }), 'data-use': d.id }, 'Use this data'));
      const free = (got.free || []).length ? got.free.map(d => card(d, d.not_covered, d.fits)) : (got.closest || []).map(d => card(d, [d.note], false));
      return [steps(2), h('p', {}, h('a', { class: 'back', href: href('start', a) }, '\u2190 Change your question')),
        h('h1', { tabindex: '-1' }, 'Data that fits'),
        h('p', { class: 'form-intro' }, `For \u201c${a.text}\u201d`, a.place !== 'country' ? `, ${PLACES.find(([id]) => id === a.place)[1].toLowerCase()}` : '', a.from || a.to ? `, ${a.from || 'any'} to ${a.to || 'now'}` : '', '.'),
        h('div', { class: 'bf-split' },
          h('section', { 'aria-labelledby': 'bf-free-h' },
            h('h2', { id: 'bf-free-h' }, 'Free ', h('span', { class: 'bf-pill' }, `${free.length}`)),
            free.length ? h('ul', { class: 'bf-list', id: 'bf-free' }, free) : h('p', { class: 'form-note', role: 'status' }, 'No free source fits yet. Try other words, or upload your own data.'),
            !(got.free || []).length && (got.closest || []).length ? h('p', { class: 'form-note' }, 'Nothing matched your words. These are the closest, and they are not the same thing.') : null,
            got.more > 0 ? h('p', { class: 'form-note' }, `${got.more} more match${got.more === 1 ? 'es' : ''} your words. Add a word to narrow the list.`) : null),
          h('section', { 'aria-labelledby': 'bf-paid-h', class: 'bf-paid' },
            h('h2', { id: 'bf-paid-h' }, 'Paid'),
            h('p', { class: 'form-note', id: 'bf-paid-note' }, (got.paid && got.paid.note) || 'Paid sources are coming soon.'),
            h('p', { class: 'form-note' }, 'Each will show who sells it and its licence before you choose it.'))),
        h('p', { class: 'form-note' }, 'Ryagram does not keep a library of data. It reads each source from its publisher when your film is made.')];
    }

    // ---- screen 3: the live editor, with the film's view and mechanics above it
    async function editView(a, onStop, editor) {
      let d = null, vf = null, src = null;
      if (a.up) {
        // the person's own upload: their dataset row (their own, by the owner policy), Ryagram's offer for that shape and ENGINE's answers; the story is the BYOD starter (buildFor) on the ref
        try {
          const row = ((await data.listUploads()) || []).find(x => x.id === a.up);
          if (row && row.status === 'approved' && row.mapping) {
            const offer = await uploadOffer(row.geography);
            const per = (row.ingest_report && row.ingest_report.periods) || {};
            d = { id: `up:${row.id}`, title: String(row.filename_label || row.name || '').replace(/\.(csv|tsv)$/i, '') || 'Your data', geography: row.geography === 'us_counties' ? 'US counties' : 'US states',
              period: { from: per.first || '', to: per.last || '', cadence: row.mapping.cadence }, film_types: offer.film_types, publisher: 'You (your own file)', licence_short: window.ryagramUploads.TRUST_LABEL };
            vf = offer.view_fields;
            src = { row, ref: '', per };
          }
        } catch { d = null; }
        if (!d) return [steps(3), h('h1', { tabindex: '-1' }, 'That data is not available'), h('p', { class: 'form-note' }, 'It may have been deleted, or it is not ready yet.'), h('a', { class: 'button primary', href: href('upload', { ...a, up: '' }) }, 'Upload your data again')];
      } else {
        try { const got = a.ds ? await data.builderDescribe(a.ds) : null; d = got && got.dataset; vf = (got && got.view_fields) || null; } catch { d = null; }
      }
      // a film already in My films (the sample, Ryan 12-18): the editor opens on it instead of a new draft, while it is this person's own and not deleted
      let film = null;
      if (a.film && d) { try { const p = await data.getProject(a.film); if (p && p.project && !p.project.archived_at && p.versions && p.versions.length) film = p; } catch { film = null; } }
      if (a.film && !film) return [steps(3), h('h1', { tabindex: '-1' }, 'That film is not available'), h('p', { class: 'form-note' }, 'It may have been deleted.'), h('a', { class: 'button primary', href: '#/films' }, 'Back to My films')];
      const sample = !!film && isSample(film.project);
      if (!d) return [steps(3), h('h1', { tabindex: '-1' }, 'That data is not available'), h('a', { class: 'button primary', href: href('sources', a) }, 'Back to data that fits')];
      d = { ...d, geography: typeof d.geography === 'string' ? d.geography : (d.geography && d.geography.label) || '' };
      // ENGINE's answers (views, place levels, dots: ryagram/maprace/viewfields.py, asked once per dataset by tools/gen-view-fields.py and carried by the describe answer). Every ok, every
      // greyed-out sentence and every clip field below is the engine's. A dataset the engine was not asked about keeps the page's own view rule and sends no new field.
      const EKEY = CLIP_EKEY;                                                    // the page's view ids to ENGINE's view words (one list, beside clipFields)
      const rule = views(d, a);
      const globeOn = viewFieldsOnWorker();
      const { can, whyNot, mapOffered, catalogWhy } = viewChoices(d, vf, rule.can, globeOn);
      const onlyState = vf && vf.views && vf.views.state && vf.views.state.only_state || '';
      const best = can[rule.best] ? rule.best : (['us', 'world', 'state', 'line', 'globe'].find(id => can[id]) || 'line');
      const bestWhy = best === rule.best ? rule.why : 'This is the first view Ryagram can make of this data.';
      const startView = a.view && can[a.view] ? a.view : best;                 // the view the person picked on the upload screen
      const LV = ['state', 'county', 'city'];
      // a place level and dots are drawn on a map only: when Ryagram offers this data on no map, they are greyed out with that reason
      const lvOk = l => mapOffered && !!(vf && vf.levels && vf.levels.choices && vf.levels.choices[l] && vf.levels.choices[l].ok);
      const lvWhy = l => (!mapOffered ? catalogWhy : vf && vf.levels && vf.levels.choices && vf.levels.choices[l] ? vf.levels.choices[l].why : '');
      const dotsOk = mapOffered && !!(vf && vf.dots && vf.dots.ok);
      const DOT_MAX = (vf && vf.limits && vf.limits.dot_value_max) || 1000000;   // ENGINE's settings.dot_value: a whole number from 1 to 1,000,000
      const STATES = (vf && vf.states) || [];
      const monthly = d.period && d.period.cadence === 'monthly';
      const yr = x => String(x || '').slice(0, 4);
      const s = { view: startView, from: a.from || yr(d.period && d.period.from), to: a.to || yr(d.period && d.period.to) || '', pace: PACE.start, dot: '', level: LV.find(lvOk) || '', state: onlyState };
      const MAPS = CLIP_MAPS;                                                    // the views that draw a map of areas, where dots and a place level apply
      const stateName = code => (STATES.find(([c]) => c === code) || [code, code])[1];
      let clearOut = () => {};                                                  // the first-picture message goes once the person changes a choice
      const summary = h('p', { class: 'bf-summary', role: 'status', id: 'bf-summary' });
      const viewNote = h('p', { class: 'form-note', id: 'bf-view-note' });
      const whyList = h('ul', { class: 'bf-notes bf-whynot', id: 'bf-why-not', 'aria-label': 'Why some choices are greyed out' });
      const paint = () => {
        const vw = VIEWS.find(([id]) => id === s.view);
        const where = s.view === 'state' ? (s.state ? stateName(s.state) : 'one state (not chosen yet)') : vw[1];
        const levelOn = MAPS.includes(s.view) && s.level;
        const dotOnNow = dotsOk && MAPS.includes(s.view) && s.dot;
        summary.textContent = `Your film: ${where}, ${s.from || 'first year'} to ${s.to || 'latest'}, ${s.pace} s per year${dotOnNow ? `, 1 dot = ${Number(s.dot).toLocaleString('en-US')}` : ''}${levelOn ? `, by ${LEVEL_WORDS[s.level].toLowerCase()}` : ''}.`;
        for (const b of viewRow.querySelectorAll('button')) b.setAttribute('aria-pressed', String(b.dataset.view === s.view));
        for (const b of levelRow.querySelectorAll('button')) b.setAttribute('aria-pressed', String(b.dataset.level === s.level));
        const eWhy = vf && vf.views && vf.views[EKEY[s.view]] && vf.views[EKEY[s.view]].ok ? vf.views[EKEY[s.view]].why : '';
        const said = s.view === 'state' ? (s.state ? `The counties of ${stateName(s.state)}, filling the picture.` : 'Choose the state to show.') : eWhy;
        viewNote.textContent = (s.view === best ? `Recommended: ${bestWhy}` : `You chose ${vw[1]}. Ryagram recommends ${VIEWS.find(([id]) => id === best)[1]}: ${bestWhy}`) + (said ? ` ${said}` : '');
        stateBox.hidden = s.view !== 'state';
        dotBox.disabled = !(dotsOk && MAPS.includes(s.view));
        dotNote.textContent = !dotsOk ? (!mapOffered ? catalogWhy : vf && vf.dots ? vf.dots.why : 'The engine has not been asked about dots for this data.')
          : MAPS.includes(s.view) ? `${vf.dots.why} Type a whole number from 1 to ${DOT_MAX.toLocaleString('en-US')}, or leave it empty for no dots.` : 'Dots are drawn on the US map, one state or the world map, not on this view.';
      };
      const viewRow = h('div', { class: 'bf-views', role: 'group', 'aria-label': 'View' }, VIEWS.map(([id, w, tip]) => h('button', {
        type: 'button', class: 'bf-view', 'data-view': id, title: can[id] ? tip : whyNot[id], disabled: !can[id], 'aria-pressed': 'false',
        onclick: () => { s.view = id; clearOut(); paint(); } }, w, id === best ? h('span', { class: 'bf-rec' }, 'recommended') : null, !can[id] ? h('span', { class: 'bf-cant' }, id === 'globe' && !globeOn ? 'coming soon' : 'not for this data') : null)));
      const levelRow = h('div', { class: 'bf-views bf-levels', role: 'group', 'aria-label': 'Place level' }, LV.map(l => h('button', {
        type: 'button', class: 'bf-view', 'data-level': l, title: lvOk(l) ? '' : lvWhy(l), disabled: !lvOk(l), 'aria-pressed': 'false',
        onclick: () => { s.level = l; paint(); } }, LEVEL_WORDS[l], !lvOk(l) ? h('span', { class: 'bf-cant' }, 'not in this data') : null)));
      const num = (id, label, val, attrs, on) => h('div', { class: 'bf-field' }, h('label', { for: id }, label), h('input', { id, type: 'text', inputmode: 'decimal', value: val, ...attrs, onchange: e => { on(e.target); paint(); } }));
      const stateSel = h('select', { id: 'bf-stateof', disabled: !!onlyState, onchange: e => { s.state = e.target.value; clearOut(); paint(); } },
        onlyState ? [] : h('option', { value: '', selected: !s.state }, 'Choose a state'), STATES.filter(([c]) => !onlyState || c === onlyState).map(([c, n]) => h('option', { value: c, selected: c === s.state }, n)));
      const stateBox = h('div', { class: 'bf-field', id: 'bf-state-field' }, h('label', { for: 'bf-stateof' }, 'Which state'), stateSel);
      const dotField = num('bf-dot', '1 dot =', '', { placeholder: 'no dots', 'aria-describedby': 'bf-dot-note' }, t => { const n = Number(String(t.value).replace(/,/g, '')); s.dot = Number.isInteger(n) && n >= 1 && n <= DOT_MAX ? String(n) : ''; t.value = s.dot; });
      const dotBox = dotField.querySelector('input');
      const dotNote = h('p', { class: 'form-note', id: 'bf-dot-note' });
      // ENGINE's plain answers for every greyed-out choice, said once under the panel (a disabled button cannot be hovered on a phone)
      const greyed = [...VIEWS.filter(([id]) => !can[id]).map(([id, w]) => [w, whyNot[id]]), ...LV.filter(l => vf && !lvOk(l)).map(l => [`${LEVEL_WORDS[l]} level`, lvWhy(l)]), ...(vf && !dotsOk ? [['1 dot = N', mapOffered ? vf.dots.why : catalogWhy]] : [])];
      const byWhy = new Map(); for (const [w, why] of greyed) byWhy.set(why, [...(byWhy.get(why) || []), w]);   // one line per reason: choices greyed out for the same reason share it
      whyList.replaceChildren(...[...byWhy].map(([why, ws]) => h('li', {}, h('strong', {}, `${ws.join(', ')}: `), why)));
      const mech = h('section', { class: 'bf-card bf-mech', 'aria-labelledby': 'bf-mech-h' },
        h('h2', { id: 'bf-mech-h' }, 'Your film'),
        viewRow, viewNote,
        h('div', { class: 'bf-fields' },
          stateBox,
          num('bf-y1', 'From year', s.from, { maxlength: '4' }, t => { if (/^\d{4}$/.test(t.value)) s.from = t.value; else t.value = s.from; }),
          num('bf-y2', 'To year', s.to, { maxlength: '4', placeholder: 'latest' }, t => { if (/^\d{4}$/.test(t.value) || !t.value) s.to = t.value; else t.value = s.to; }),
          num('bf-pace', 'Seconds per year', String(s.pace), {}, t => { const n = Math.min(PACE.max, Math.max(PACE.min, Math.round(Number(t.value) / PACE.step) * PACE.step)); if (Number.isFinite(n)) s.pace = n; t.value = String(s.pace); }),
          dotField),
        dotNote,
        h('h3', { class: 'bf-sub' }, 'Place level'), levelRow,
        vf ? h('p', { class: 'form-note', id: 'bf-level-note' }, vf.levels.why) : h('p', { class: 'form-note', id: 'bf-level-note' }, 'The engine has not been asked about this data yet, so the view is a map or lines and nothing else is sent.'),
        greyed.length ? [h('h3', { class: 'bf-sub' }, 'Why some choices are greyed out'), whyList] : null,
        globeOn ? null : h('p', { class: 'form-note', id: 'bf-wait-note' }, 'The 3D globe is coming soon. One state, the place level and 1 dot = N are new story fields: they are saved with your film, and the drawing machine takes them once it is updated.'),
        h('p', { class: 'form-note' }, 'Colours are in the Look panel of the editor below.'),
        summary);
      const out = h('p', { class: 'form-note app-error', role: 'alert', hidden: true });
      const make = h('button', { class: 'button primary', type: 'button', id: 'bf-first' }, 'Make my first picture (free)');
      clearOut = () => { out.hidden = true; };
      const yearOf = (y, end) => (!y ? undefined : monthly ? `${y}-${end ? '12' : '01'}` : y);
      const title = a.text ? a.text.charAt(0).toUpperCase() + a.text.slice(1) : d.title;
      // The film as the person has set it: the app's compile (a map or lines), then ENGINE's clip fields for the view, the place level and 1 dot = N, exactly as its paper
      // (ENGINE-VIEW-FIELDS-1214) and its viewfields.view_support answer give them: globe = view "globe"; world = view "map"; US = settings.state_insets; one state =
      // settings.extent {state}; lines = view "line"; settings.level; settings.dot_value. A choice the engine said no to is never sent; a one-state film with no state is refused in words.
      // draft: the editor's draft film is made before a state is chosen, so it is drawn as the US map until the first picture sends the person's own choice.
      async function storyNow(draft = false) {
        const view = draft && s.view === 'state' && !s.state ? 'us' : s.view;
        if (view === 'state' && !s.state) throw Object.assign(new Error('Choose the state to show.'), { errors: ['Choose the state to show.'] });
        const req = { dataset: d.id, film_type: view === 'line' ? 'line' : 'map', title };
        const years = {}; if (yearOf(s.from)) years.start = yearOf(s.from); if (yearOf(s.to, true)) years.end = yearOf(s.to, true);
        if (Object.keys(years).length) req.years = years;
        const story = src ? uploadStory(req) : (await data.builderCompile(req)).story;
        return clipFields(story, { view, state: s.state, level: s.level, dot: s.dot, pace: s.pace }, vf);
      }
      // An upload's story: the BYOD starter (app-templates buildFor, a title and one clip) on the dataset's ref, which the database gives when the upload is attached to the film.
      function uploadStory(req) {
        if (!/^u_[0-9a-f]{24}$/.test(src.ref)) throw new Error('Your data is not attached to this film yet. Go back and open it again.');
        return window.ryagramTemplates.buildFor({ id: src.ref, label: d.title, start: (req.years && req.years.start) || String(src.per.first || ''), end: (req.years && req.years.end) || String(src.per.last || ''),
          view: req.film_type, note: 'Started from your own data. Edit the headline, the years (start and end) or the view, then make a contact sheet.' }, req.title);
      }
      // The draft film of this data, made once per tab and dataset: the editor below opens on it, and the first picture is made from it. No job, no credit.
      const drafts = () => { try { return JSON.parse(window.sessionStorage.getItem(DRAFTS) || '{}') || {}; } catch { return {}; } };
      async function draftFilm() {
        if (film) {
          // the film from My films: its newest version, or a copy of it when that one already has a picture (a version with a job keeps its story)
          const last = film.versions[film.versions.length - 1];
          const v = !window.ryagramJobs || window.ryagramJobs.versionTakesJobs(last.state) ? last : await data.createVersion(film.project.id, last.id);
          const got = { project: film.project.id, version: v.id };
          try { window.sessionStorage.setItem(DRAFTS, JSON.stringify({ ...drafts(), [d.id]: got })); } catch { /* not kept */ }
          return got;
        }
        const had = drafts()[d.id];
        if (had && /^[0-9a-fA-F-]{36}$/.test(had.project || '') && /^[0-9a-fA-F-]{36}$/.test(had.version || '') && (!src || /^u_[0-9a-f]{24}$/.test(had.ref || ''))) {
          // only while that film still exists on this account (it may have been deleted, or the tab kept it from another sign-in): otherwise a new draft is made
          try { const v = await data.getVersion(had.version); if (v && (v.version || v).id === had.version) { if (src) src.ref = had.ref; return had; } } catch { /* gone: make a new one */ }
        }
        let story = src ? null : await storyNow(true);
        const made = await data.createProject(title);
        if (src) { src.ref = await data.attachUpload(made.version.id, src.row.id); story = await storyNow(true); }      // the database checks the upload is this person's and confirmed
        await data.saveStory(made.version.id, story);
        const got = { project: made.project.id, version: made.version.id, ...(src ? { ref: src.ref } : {}) };
        try { window.sessionStorage.setItem(DRAFTS, JSON.stringify({ ...drafts(), [d.id]: got })); } catch { /* not kept: going back makes another draft */ }
        return got;
      }
      make.addEventListener('click', async () => {
        out.hidden = true;
        await busy(make, 'Making\u2026', async () => {
          try {
            const early = src ? await draftFilm() : null;                     // an upload's story needs its ref, which the draft carries
            const story = await storyNow();
            const film = early || await draftFilm();
            await data.saveStory(film.version, story);
            await data.submitJob(film.version, 'contact_sheet', {}, null);
            location.hash = `#/v/${film.version}`;
          } catch (err) {
            const said = err && Array.isArray(err.errors) && err.errors.length ? err.errors.join(' ') : null;
            if (said) { out.textContent = said; out.hidden = false; } else showError(out, err);
          }
        });
      });
      paint();
      const edBox = h('div', { class: 'bf-editor', id: 'bf-editor' });
      if (editor) {
        edBox.append(h('p', { class: 'form-note', role: 'status' }, 'Opening the editor on your draft film of this data\u2026'));
        draftFilm().then(film => {
          edBox.replaceChildren(h('p', { class: 'form-note', id: 'bf-draft-note' }, sample ? SAMPLE.editorNote : 'Your draft film of this data. It is saved in My films; nothing is made until you ask for a picture.'), editor(onStop, film.project));
        }).catch(err => { const o = h('p', { class: 'app-error', role: 'alert' }); showError(o, err); edBox.replaceChildren(o); });
      } else {
        edBox.append(h('p', { class: 'form-note', role: 'status' }, 'The live editor is not switched on for this account, so only the film settings show here.'));
      }
      // an upload: its trust label, and the person's own copy of the file at any time (NEXT-WEB 153's Download my data: the file as received and a receipt)
      const um = src && src.row.ingest_report && src.row.ingest_report.unmatched;      // the worker's own list of places it could not find on the map (at most 20 names)
      const umNames = um && Array.isArray(um.names) ? um.names.map(n => window.ryagramUploads.text(n)).filter(Boolean) : [];
      const upBits = src ? [h('p', { class: 'form-note', id: 'bf-up-trust' }, window.ryagramUploads.TRUST_WARNING),
        um && Number(um.count) > 0 ? h('p', { class: 'form-note app-error', id: 'bf-up-unmatched', role: 'status' },
          `Ryagram could not find ${Number(um.count).toLocaleString('en-US')} of your places on the map${umNames.length ? `: ${umNames.join(', ')}${Number(um.count) > umNames.length ? ', and more' : ''}` : ''}. They show no colour. Fix the names in your file and upload it again to include them.`) : null,
        window.ryagramDownloadData && data.downloadParts ? h('p', { id: 'bf-up-dl' }, window.ryagramDownloadData.create({ h, data }).button(src.row)) : null] : null;
      return [steps(3), h('p', {}, src ? h('a', { class: 'back', href: href('upload', { ...a, up: '', view: '' }) }, '← Upload other data') : film ? h('a', { class: 'back', href: '#/films' }, '← My films') : h('a', { class: 'back', href: href('sources', a) }, '← Other data')),
        h('div', { class: 'bf-head' }, h('div', {}, sample ? h('p', { class: 'bf-sample', id: 'bf-sample' }, h('strong', {}, 'Sample film. '), SAMPLE.note) : null, h('h1', { tabindex: '-1' }, d.title), sourceLine(d), licenceLine(d), upBits), h('div', { class: 'bf-go' }, make, h('p', { class: 'form-note' }, 'A contact sheet of still frames. Free, about 5 minutes.'), out)),
        mech, edBox];
    }

    async function view(m, onStop, opts = {}) {
      if (m.page === 'sources') return sourcesView(m);
      if (m.page === 'edit') return editView(m, onStop, opts.editor || null);
      if (m.page === 'upload') return opts.ownDataHref ? uploadView(m) : startView({ ...m, page: 'start' }, null);      // uploads off: screen 1, whose button says so
      return startView(m, opts.ownDataHref || null);
    }
    return { view };
  }

  // ENGINE's clip fields on a compiled story (one function, so a test can build every story the page sends and run the worker's own check on it:
  // tests/builder-flow-worker-stories.test.mjs). choice = { view: globe|world|us|state|line, state, level, dot, pace }; vf = the describe answer's view_fields.
  // A view, level or dot the engine said no to is never written; the clip keeps what the compile made.
  // Which views screen 3 offers for one dataset: ENGINE must be able to draw it (view_fields) AND Ryagram's own catalog must offer that kind of film
  // (film_types: a map for the globe, world, US and one-state views; a line for lines), because the compile refuses any other. The reason shown for a
  // greyed-out view is ENGINE's sentence when the engine said no, else the catalog's. A dataset the engine was not asked about keeps the page's rule (ruleCan).
  const FILM_WORDS = { map: 'a map', bars: 'bars', line: 'lines', paired: 'a paired chart' };
  // globeOn: the page's viewFieldsOnWorker(). While it is false the globe is never offered: it keeps the coming-soon words whatever the engine answers.
  function viewChoices(d, vf, ruleCan = {}, globeOn = false) {
    const offered = Array.isArray(d && d.film_types) ? d.film_types : null;
    const say = offered && offered.length ? offered.map(t => FILM_WORDS[t] || t) : [];
    const list = say.length > 1 ? `${say.slice(0, -1).join(', ')} and ${say[say.length - 1]}` : say[0] || '';
    const mapOffered = !offered || offered.includes('map');
    const lineOffered = !offered || offered.includes('line');
    const catalogWhy = `Ryagram offers this data as ${list} for now, not on a map.`;
    const can = {}, whyNot = {};
    for (const id of ['globe', 'world', 'us', 'state', 'line']) {
      const ans = vf && vf.views && vf.views[CLIP_EKEY[id]];
      const engineOk = ans ? !!ans.ok : !!ruleCan[id];
      const catalogOk = id === 'line' ? lineOffered : mapOffered;
      const soon = id === 'globe' && !globeOn;
      can[id] = engineOk && catalogOk && !soon;
      whyNot[id] = can[id] ? '' : soon ? GLOBE_SOON : !engineOk ? (ans ? ans.why : 'This view cannot show this data.') : id === 'line' ? `Ryagram offers this data as ${list} for now, not as lines.` : catalogWhy;
    }
    return { can, whyNot, mapOffered, catalogWhy };
  }

  // Ryagram's offer for an upload (the function's upload_views answer). Dots: the worker hands an upload to the engine as ONE coloured figure with no counted figure
  // beside it (ryagram/worker/uploads.py build_manifest, counted_index None), so no upload draws dots. ENGINE's own sentence for that case says "a rate or an index",
  // which would be wrong about a file of counts, so the page says the reason that is true for every upload (flagged to ENGINE in the paper).
  const UPLOAD_DOTS = 'Dots are not drawn for uploaded data yet: Ryagram colours each place by your number, and an upload has no second, counted figure to draw as dots.';
  function uploadVf(r) {
    const vf = r && r.view_fields ? JSON.parse(JSON.stringify(r.view_fields)) : null;
    if (vf) vf.dots = { ok: false, why: UPLOAD_DOTS, counted: '' };
    return { film_types: (r && Array.isArray(r.film_types)) ? r.film_types : [], view_fields: vf };
  }

  const CLIP_MAPS = ['us', 'state', 'world'];
  const CLIP_EKEY = { globe: 'globe', world: 'world', us: 'us', state: 'state', line: 'lines' };
  function clipFields(story, choice, vf) {
    const clip = (story && story.sequence && story.sequence.clips || []).find(c => c && c.kind === 'render');
    if (!clip) return story;
    if (choice.pace) clip.hold_seconds = choice.pace;
    const ans = vf && vf.views && vf.views[CLIP_EKEY[choice.view]];
    if (!ans || !ans.ok) return story;
    const lvOk = l => !!(vf.levels && vf.levels.choices && vf.levels.choices[l] && vf.levels.choices[l].ok);
    const map = CLIP_MAPS.includes(choice.view);
    if (ans.clip && ans.clip.view) clip.view = ans.clip.view;
    const set = { ...(clip.settings || {}), ...((ans.clip && ans.clip.settings) || {}) };
    if (choice.view === 'state') set.extent = { state: choice.state };
    if (map && choice.level && lvOk(choice.level)) set.level = choice.level;
    if (map && vf.dots && vf.dots.ok && choice.dot) set.dot_value = Number(choice.dot);
    if (Object.keys(set).length) clip.settings = set;
    return story;
  }

  // ---- the sample film (Ryan 12-18). One per account, ever: made only when the account never had a project (archived ones included) and has not had the sample before
  // (an account note, so a second tab or a later sign-in never makes another). Made as screen 3 makes a draft: the function's compile and ENGINE's clip fields for the
  // view the catalog AND the engine allow (lines, for this data); no job, no credit. Any failure leaves no sample and the page as it was.
  const SAMPLE = Object.freeze({
    dataset: 'bps_county_permits', view: 'line', key: 'sample_film',
    title: 'Sample film: new homes permitted per 1,000 residents, by county',
    note: 'Ryagram made this one for you to play with, from public housing data. Change the view, the years, the pace and the colours, and make its first picture for free. You can delete it from My films; it does not come back.',
    editorNote: 'Your sample film. It is saved in My films; nothing is made until you ask for a picture.',
    myFilms: 'A sample film of public housing data to play with. Delete it whenever you like.',
    confirm: 'Delete the sample film? It leaves My films and does not come back. Your own films are not touched.'
  });
  const isSample = p => !!p && p.title === SAMPLE.title;
  const sampleHref = projectId => href('edit', { ds: SAMPLE.dataset, film: projectId });
  let sampleBusy = null;
  function ensureSample(data) {
    if (!sampleBusy) sampleBusy = (async () => {
      if (!data || typeof data.everHadProject !== 'function' || typeof data.noteSeen !== 'function') return null;
      if (await data.noteSeen(SAMPLE.key)) return null;
      if (await data.everHadProject()) return null;
      const got = await data.builderDescribe(SAMPLE.dataset);
      const d = got && got.dataset, vf = (got && got.view_fields) || null;
      if (!d) return null;
      const { can } = viewChoices(d, vf, {}, false);
      const view = can[SAMPLE.view] ? SAMPLE.view : ['us', 'line'].find(v => can[v]);
      if (!view) return null;
      const level = ['county', 'state'].find(l => vf && vf.levels && vf.levels.choices && vf.levels.choices[l] && vf.levels.choices[l].ok) || '';
      const compiled = await data.builderCompile({ dataset: d.id, film_type: view === 'line' ? 'line' : 'map', title: SAMPLE.title });
      const story = clipFields(compiled.story, { view, state: '', level: view === 'line' ? '' : level, dot: '', pace: PACE.start }, vf);
      const made = await data.createProject(SAMPLE.title);
      await data.saveStory(made.version.id, story);
      try { await data.markNoteSeen(SAMPLE.key); } catch { /* the project itself already stops a second one */ }
      return made;
    })().finally(() => { sampleBusy = null; });
    return sampleBusy;
  }

  window.ryagramBuilderFlow = { flagOn, parse, href, views, create, TOUR_KEY, clipFields, viewChoices, viewFieldsOnWorker, GLOBE_SOON, uploadVf, UPLOAD_DOTS, SAMPLE, isSample, sampleHref, ensureSample };
})();
