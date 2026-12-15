// The guided builder: "Make a film step by step" (#/build). A person picks a dataset, a measure, the years, a film type, a look and a title, reads the source and licence,
// and gets a free contact sheet. Seven steps, one at a time; the raw story is behind "Advanced".
//
// The rules are the ENGINE's. This page does NOT validate datasets, coverage, measures or stories itself: it asks the guided-builder function (ENGINE's compileFilm, which checks
// the story against the worker's own schema) and shows every reason it gives, each pointing back at the step it is about. What this file decides is only wording and order.
// The dataset list is the function's: only entries a person may be shown (listable by RULINGS 2026-10-17, usable on the installed worker), each with its source and licence.
// Everything from the server goes in as text nodes, never as HTML.
//
// A TUTORIAL (NEXT-BUILDER 38; Ryan: the guided builder is for testing and tutorial only): the page says so, each step carries one tip, and "Try a sample" (#/build/sample)
// walks the same seven steps on the bundled sample (assets/app-builder-sample.js, a recording of the function's answers for one ready-made film). The sample makes nothing:
// no project, no story, no job; its review shows the recorded check, and only for the sample's own choices.
(() => {
  const STEPS = [['dataset', 'Dataset'], ['measure', 'Measure'], ['years', 'Years'], ['type', 'Film type'], ['look', 'Look'], ['title', 'Title'], ['review', 'Review']];
  const TYPE_WORDS = {
    map: ['Map', 'Shades each place by its value, year by year.'],
    bars: ['Bar race', 'Ranks the top places as bars that move as the years pass.'],
    line: ['Lines', 'Draws the top places as lines over time.'],
    paired: ['Paired', 'Shows two measures of the same places together.']
  };
  // Ready-made starts (NEXT-WEB 132 G3/G4): one click fills dataset, years, film type and title and lands on the Review (Back still works). Each is a view that has been
  // rendered before (app-templates.js): health as a map, housing and work as lines (housing was a map until 2026-11-23: the engine's checks stop that map, see MEASURED.blocked in app-catalog.js). A start is offered only when its dataset is in the catalog the function returned.
  // Income is not here: no income dataset is listable yet (proposals/WEB-GUIDED-FIRST-FILM-GAPS.md, G4).
  // The three job starts (BUILDER 11-25): each (dataset, view) passed the engine's own sheet checks as the site builds it (proposals/ENGINE-CATALOG-SHEET-CHECKS-1123.md, Passing),
  // none is on the block list, the years are the dataset's own window (app-templates.js DATASETS), and each costs 8 credits or less (a map 8, a line 6), so the welcome credits cover it.
  const READY_MADE = [
    { id: 'housing', label: 'Housing', blurb: 'New homes permitted per 1,000 residents: the top counties as lines, 1990 to 2024.', dataset: 'bps_county_permits', film_type: 'line', title: 'New homes permitted per 1,000 residents, by county', start: '1990', end: '2024' },
    { id: 'health', label: 'Health', blurb: 'Adult obesity, state by state, 2011 to 2023.', dataset: 'state_obesity_fastfood', film_type: 'map', title: 'Adult obesity by state', start: '2011', end: '2023' },
    { id: 'work', label: 'Work', blurb: 'Unemployment, state by state, 2019 to 2022.', dataset: 'bls_state_unemployment', film_type: 'line', title: 'State unemployment rate, 2019 to 2022', start: '2019-01', end: '2022-12' },
    { id: 'health-care-jobs', label: 'Health care jobs', blurb: 'Private health care and social assistance as a share of jobs, state by state, 1998 to 2023.', dataset: 'cbp_health_care_share_state', film_type: 'map', title: 'Which states depend most on private health care & social assistance?', start: '1998', end: '2023' },
    { id: 'factory-jobs', label: 'Factory jobs', blurb: 'Manufacturing as a share of jobs: the top states as lines, 1998 to 2023.', dataset: 'cbp_manufacturing_share_state', film_type: 'line', title: 'Which states depend most on manufacturing?', start: '1998', end: '2023' },
    { id: 'food-jobs', label: 'Restaurant and hotel jobs', blurb: 'Accommodation and food services as a share of jobs: the top states as lines, 1998 to 2023.', dataset: 'cbp_accommodation_food_share_state', film_type: 'line', title: 'Which states depend most on accommodation & food services?', start: '1998', end: '2023' }
  ];
  const readyMade = catalog => READY_MADE.filter(r => (catalog || []).some(d => d.id === r.dataset));
  const FILE_NOTE = 'The contact sheet is a grid of still frames to check the film. It takes about 5 minutes once started and is free; you decide what to do after you have seen it.';
  // One tip per step, for the tutorial: what the step decides and what it never changes.
  const TIPS = {
    dataset: 'Tip: every dataset shows its source and licence before you use it. A ready-made start fills in every step for you.',
    measure: 'Tip: a measure is the number the film shows. “Let the film choose” uses the dataset’s main one.',
    years: 'Tip: leave both boxes empty to use the years the dataset is best at. A method change inside your years is listed here.',
    type: 'Tip: the same data can be a map, a bar race or lines. Only the types this dataset supports are offered.',
    look: 'Tip: a look changes colours and pacing only, never the numbers.',
    title: 'Tip: the title follows your choices until you type your own.',
    review: 'Tip: this is Ryagram’s own check of exactly what you chose. A problem that belongs to an earlier step has a “Fix it” button that takes you there.'
  };
  const HEADING = 'Tutorial: make a film step by step';
  const describeOn = () => !!(window.ryagramDescribe && window.ryagramDescribe.enabled());      // the ONE start screen's switch (app-describe.js; describeFilm)
  const SAMPLE_NOTE = 'This is the sample: it walks every step on bundled sample data and makes nothing. No project, no story and no picture are made.';
  const SAMPLE_ONLY = 'The sample can only check its own ready-made choices. Use “Start the sample again” to put them back, or choose a dataset yourself.';

  // The data the sample walk-through reads: the bundled recording instead of the function. It answers only what was recorded, and refuses any other request in words.
  // A refusal carries `sampleChanges` (what differs from the recording, in words), so the review can say so calmly instead of reporting a problem (NEXT-BUILDER 47).
  function sampleData(rec) {
    const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
    return {
      builderCatalog: async () => ({ datasets: rec ? [rec.entry] : [] }),
      builderDescribe: async id => { if (!rec || id !== rec.dataset.id) throw new Error('That dataset is not in the sample.'); return { dataset: JSON.parse(JSON.stringify(rec.dataset)) }; },
      builderCompile: async request => { if (!rec || !same(request, rec.request)) { const e = new Error(SAMPLE_ONLY); e.errors = [SAMPLE_ONLY]; e.sampleChanges = rec ? sampleChanges(request, rec.request) : []; throw e; } return { story: JSON.parse(JSON.stringify(rec.story)), report: JSON.parse(JSON.stringify(rec.report)) }; },
      listLooks: async () => []
    };
  }
  // What a request changed from the sample's recorded one, in the words the steps use ("the film type (Bar race; the sample’s is Map)"), in step order.
  function sampleChanges(req, recorded) {
    const a = req || {}, b = recorded || {};
    const yrs = r => (r.years ? `${r.years.start || '…'} to ${r.years.end || '…'}` : 'the data’s own years');
    const out = [];
    if (a.dataset !== b.dataset) out.push('the dataset');
    if ((a.measure || '') !== (b.measure || '')) out.push('the measure');
    if (JSON.stringify(a.years || null) !== JSON.stringify(b.years || null)) out.push(`the years (${yrs(a)}; the sample’s are ${yrs(b)})`);
    if (a.film_type !== b.film_type) out.push(`the film type (${a.film_type ? typeWords(a.film_type)[0] : 'none chosen'}; the sample’s is ${typeWords(b.film_type)[0]})`);
    if (JSON.stringify(a.look || null) !== JSON.stringify(b.look || null)) out.push('the look');
    if ((a.title || '') !== (b.title || '')) out.push(`the title (the sample’s is “${b.title || ''}”)`);
    if ((a.subtitle || '') !== (b.subtitle || '')) out.push('the subtitle');
    return out;
  }
  // An engine sentence as a person reads it: its leading field name ("years.start: ...") in the step's own words ("From year: ..."). stepOf still reads the raw sentence.
  const FIELD_WORDS = { dataset: 'Dataset', measure: 'Measure', years: 'Years', 'years.start': 'From year', 'years.end': 'To year', film_type: 'Film type', places: 'Places', look: 'Look', title: 'Title', subtitle: 'Subtitle' };
  const plainError = e => String(e).replace(/^([a-z_]+(?:\.[a-z_]+)?):\s*/, (all, key) => (FIELD_WORDS[key] ? `${FIELD_WORDS[key]}: ` : FIELD_WORDS[key.split('.')[0]] ? `${FIELD_WORDS[key.split('.')[0]]}: ` : all));
  const listWords = xs => (xs.length < 2 ? xs.join('') : `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}`);
  // The step a "Fix it" button goes to, or -1 when the problem is the review's own (a button that would only reload this page is not offered).
  const fixStep = error => (stepOf(error) === 'review' ? -1 : STEPS.findIndex(([id]) => id === stepOf(error)));

  // ---------------------------------------------------------------- pure helpers (tested in node)
  const typeWords = id => TYPE_WORDS[id] || [id, ''];
  const periodWord = p => (p ? `${p.from} to ${p.to || 'now'}${p.cadence === 'monthly' ? ', monthly' : ''}` : '');
  // A link from the catalog is shown only as a plain http(s) address: a bad registry entry can never become a javascript: or data: link.
  const webLink = u => (/^https?:\/\/[^\s<>"']{1,290}$/i.test(String(u == null ? '' : u)) ? String(u) : '');
  const sourceLine = d => `Source: ${d.publisher}${webLink(d.url) ? ` (${webLink(d.url)})` : ''}. Licence: ${d.licence_short}.`;

  // The step an engine sentence is about ("years.start: ..." -> years). Anything else belongs to the review.
  function stepOf(error) {
    const m = /^([a-z_]+)/.exec(String(error));
    return { dataset: 'dataset', measure: 'measure', years: 'years', film_type: 'type', places: 'type', look: 'look', title: 'title', subtitle: 'title' }[m && m[1]] || 'review';
  }
  function groupErrors(errors) {
    const by = {};
    for (const e of errors || []) (by[stepOf(e)] = by[stepOf(e)] || []).push(e);
    return by;
  }

  // The request for ENGINE's compileFilm from what the person chose. Years are sent only when they changed the defaults; a blank subtitle or measure is left out.
  function requestFrom(s) {
    const r = { dataset: s.dataset, film_type: s.type, title: String(s.title || '').trim() };
    if (s.subtitle && s.subtitle.trim()) r.subtitle = s.subtitle.trim();
    if (s.measure) r.measure = s.measure;
    const years = {};
    if (s.start && s.start.trim()) years.start = s.start.trim();
    if (s.end && s.end.trim()) years.end = s.end.trim();
    if (Object.keys(years).length) r.years = years;
    if (s.look) r.look = s.look;
    return r;
  }
  // Light format check only, so a typo does not cost a round trip; coverage and everything else is the engine's to say.
  function yearsShape(d, start, end) {
    const monthly = d && d.period && d.period.cadence === 'monthly';
    const ok = v => !v || (monthly ? /^[0-9]{4}(-(0[1-9]|1[0-2]))?$/.test(v.trim()) : /^[0-9]{4}$/.test(v.trim()));
    if (ok(start) && ok(end)) return null;
    return monthly ? 'Use a year like 2019 or a month like 2019-06.' : 'Use a four-digit year, like 2019.';
  }
  function suggestTitle(d, measureId, start, end) {
    const m = d && measureId ? d.measures.find(x => x.id === measureId) : null;
    const w = d ? [start || d.window[0], end || d.window[1]] : [];
    return d ? `${m ? m.label : d.title}, ${w[0]} to ${w[1]}`.slice(0, 160) : '';
  }
  const filterDatasets = (list, text) => {
    const words = String(text || '').toLowerCase().split(/\s+/).filter(Boolean);
    return list.filter(d => words.every(w => `${d.title} ${d.topic} ${d.publisher} ${d.geography}`.toLowerCase().includes(w)));
  };

  // Adjust the film (mockup 4, Ryan's yes 12-06 20:27): only the controls this kind of film supports, each writing a setting the engine already has
  // (ENGINE-DATAFILM-MECHANICS-1206 section 1): Pace = the render clip's hold_seconds (seconds per period), shown only for yearly data; Top N = settings.top_n, bar races only.
  // It reads and rewrites the story in the Advanced box, so a hand edit there is kept; a story that is not valid JSON is left alone. "1 dot = N" waits for the first
  // dot-map film (the builder's maps are filled maps). The film length is the years times the pace, as on the mockup.
  const PACE = { min: 0.25, max: 5, step: 0.25 }, TOP = { min: 3, max: 20 };
  const yearsIn = r => { const a = String(r && r.window && r.window.start || ''), b = String(r && r.window && r.window.end || ''); return /^\d{4}$/.test(a) && /^\d{4}$/.test(b) && +b >= +a ? +b - +a + 1 : 0; };
  const mainClip = st => (st && st.sequence && Array.isArray(st.sequence.clips) ? st.sequence.clips : []).find(c => c && c.kind === 'render') || null;
  const clampTo = (v, lo, hi, step) => { const n = Number(v); if (!Number.isFinite(n)) return null; const c = Math.min(hi, Math.max(lo, n)); return step ? Math.round(c / step) * step : Math.round(c); };
  function adjustBlock(h, report, getStory, setStory) {
    const first = mainClip(getStory());
    if (!first) return null;
    const bars = first.view === 'bars', years = yearsIn(report);
    const change = edit => { const st = getStory(), c = mainClip(st); if (!c) return; edit(c); setStory(st); };
    const rows = [], notOffered = [];
    if (years) {
      const pace = h('input', { id: 'bd-pace', type: 'number', min: String(PACE.min), max: String(PACE.max), step: String(PACE.step), inputmode: 'decimal', 'aria-label': 'Pace, seconds per year',
        value: String(Number(first.hold_seconds) > 0 ? first.hold_seconds : (bars ? 3 : 1)) });
      const length = h('span', { class: 'meta', 'data-film-length': '' });
      const say = v => { length.textContent = `→ film about ${Math.max(1, Math.round(years * v))} seconds`; };
      say(Number(pace.value));
      pace.addEventListener('change', () => { const v = clampTo(pace.value, PACE.min, PACE.max, PACE.step); if (v === null) return; pace.value = String(v); change(c => { c.hold_seconds = v; }); say(v); });
      rows.push(h('p', { class: 'builder-adjust-row' }, h('label', { for: 'bd-pace' }, h('strong', {}, 'Pace')), ' ', pace, ' seconds per year ', length));
    }
    if (bars) {
      const top = h('input', { id: 'bd-top', type: 'number', min: String(TOP.min), max: String(TOP.max), step: '1', inputmode: 'numeric', 'aria-label': 'Top N',
        value: String(first.settings && Number(first.settings.top_n) > 0 ? first.settings.top_n : 10) });
      top.addEventListener('change', () => { const v = clampTo(top.value, TOP.min, TOP.max, 0); if (v === null) return; top.value = String(v); change(c => { c.settings = { ...(c.settings || {}), top_n: v }; }); });
      rows.push(h('p', { class: 'builder-adjust-row' }, h('label', { for: 'bd-top' }, h('strong', {}, 'Top N')), ' ', top));
    } else notOffered.push('Top N (only for bar races)');
    notOffered.push('seconds per dot (not built yet)');
    return h('section', { class: 'builder-adjust', 'data-adjust': '' }, h('p', { class: 'form-note' }, 'Only the controls this kind of film supports are shown.'), rows,
      h('p', { class: 'form-note', 'data-not-offered': '' }, `Not offered for this film: ${notOffered.join(' and ')}.`));
  }

  // ---------------------------------------------------------------- the screens
  function create(ctx) {
    const { h, data, busy, showError, errorLine } = ctx;

    // opts.sample: the tutorial's sample walk-through (#/build/sample): every read goes to the bundled recording, and nothing is ever made.
    // opts.type / opts.q: from the intake (#/build?type=map&q=county): a film type to start from and a search word, both from a closed list (null or nothing for a plain visit).
    async function builderView(onStop, opts) {
      opts = opts || {};
      const preset = opts;
      const sample = !!opts.sample;
      const rec = sample ? window.ryagramBuilderSample : null;
      const src = sample ? sampleData(rec) : data;
      let catalog, myLooks = [];
      const error = errorLine();
      try { catalog = (await src.builderCatalog()).datasets; } catch (err) { return [h('a', { href: '#/', class: 'back' }, '← All projects'), h('h1', { tabindex: '-1' }, HEADING), h('p', { class: 'app-error', role: 'alert' }, err.message)]; }
      try { myLooks = await src.listLooks(); } catch { myLooks = []; }                         // the look step offers the person's own looks when they have any
      const s = { step: 0, dataset: null, d: null, measure: '', start: '', end: '', type: '', look: null, lookName: '', title: '', subtitle: '', titleEdited: false, built: null, problems: {} };
      // The sample starts with its recorded choices filled in, on the first step, so the person walks every step and sees what each one is.
      async function sampleChoices() {
        const r = rec.request;
        s.dataset = r.dataset; s.d = (await src.builderDescribe(r.dataset)).dataset; s.measure = r.measure || ''; s.type = r.film_type;
        s.start = (r.years && r.years.start) || ''; s.end = (r.years && r.years.end) || ''; s.title = r.title; s.titleEdited = true; s.subtitle = r.subtitle || ''; s.look = null; s.lookName = '';
      }
      if (sample) { try { await sampleChoices(); } catch (err) { return [h('a', { href: '#/build', class: 'back' }, '← The tutorial'), h('h1', { tabindex: '-1' }, HEADING), h('p', { class: 'app-error', role: 'alert' }, err.message)]; } }
      const root = h('div', { class: 'builder' });
      let compiled = null;                           // { story, report } from ENGINE's compileFilm, for the review

      // opts.from: from "Describe your film" (#/describe, app-describe.js, GAMES 12-06): { start, note, back } fills every step from one start and opens on the Review; Back still walks the steps.
      let from = !sample && opts.from && opts.from.start ? opts.from : null;
      // The ONE start screen (Ryan 12-06 13:00; app-describe.js startScreen): when the describeFilm switch is on, the first step is "Describe your film" with the
      // catalog results under it, instead of the two old screens. opts.ready (#/build/ready, reached from the tutorial) keeps the old ready-made screen.
      const describeStart = !sample && !opts.ready && !from && describeOn();
      let startScr = null;
      if (from) { try { await applyStart(from.start); s.step = STEPS.length - 1; } catch (err) { return [h('a', { href: from.back || '#/describe', class: 'back' }, '← Back to data'), h('h1', { tabindex: '-1' }, HEADING), h('p', { class: 'app-error', role: 'alert' }, err.message)]; } }

      const stepName = () => STEPS[s.step][0];
      function progress() {
        return h('ol', { class: 'builder-steps', 'aria-label': 'Steps' }, STEPS.map(([id, label], i) => h('li', { class: i === s.step ? 'is-current' : i < s.step ? 'is-done' : '', ...(i === s.step ? { 'aria-current': 'step' } : {}) }, label)));
      }
      function nav(next, { label = 'Next', disabled = false } = {}) {
        return h('div', { class: 'actions-row builder-nav' }, s.step > 0 ? h('button', { class: 'button secondary', type: 'button', onclick: () => go(s.step - 1) }, 'Back') : null,
          next ? h('button', { class: 'button primary', type: 'button', disabled, onclick: next }, label) : null);
      }
      function go(i) { s.step = Math.max(0, Math.min(STEPS.length - 1, i)); error.hidden = true; draw(); root.querySelector('h2')?.focus(); }
      function problems(step) {
        const list = (s.problems[step] || []);
        return list.length ? h('ul', { class: 'builder-problems', role: 'alert' }, list.map(p => h('li', {}, plainError(p)))) : null;
      }
      // The source and licence, shown as soon as there is a dataset and before anything is made.
      // fold = true: the Measure and Years steps keep it one tap away (a closed fold) so those steps stay short; the dataset step and the Review show it open (Ryan 11-20: no long pages)
      function sourceBox(fold = false) {
        if (!s.d) return null;
        const d = s.d;
        if (fold) return h('aside', { class: 'builder-source builder-source-fold' }, h('details', {}, h('summary', {}, 'Source and licence'), h('p', {}, `Source: ${d.publisher}.`, webLink(d.url) ? [' ', h('a', { href: webLink(d.url), rel: 'noopener noreferrer', target: '_blank' }, 'The data’s page')] : null),
          h('p', {}, `Licence: ${d.licence_short}.`), h('details', {}, h('summary', {}, 'Read the full licence'), h('p', {}, d.licence))));
        return h('aside', { class: 'builder-source' }, h('h3', {}, 'Source and licence'), h('p', {}, `Source: ${d.publisher}.`, webLink(d.url) ? [' ', h('a', { href: webLink(d.url), rel: 'noopener noreferrer', target: '_blank' }, 'The data’s page')] : null),
          h('p', {}, `Licence: ${d.licence_short}.`), h('details', {}, h('summary', {}, 'Read the full licence'), h('p', {}, d.licence)));
      }

      // One click to the Review: describe the dataset, set everything the start knows, and jump. A film type the dataset does not offer falls back to its first.
      async function applyStart(r) {
        const d = (await src.builderDescribe(r.dataset)).dataset;
        s.dataset = r.dataset; s.d = d; compiled = null; s.measure = '';
        s.type = d.film_types.includes(r.film_type) ? r.film_type : d.film_types[0];
        s.start = r.start; s.end = r.end; s.title = r.title; s.titleEdited = true; s.subtitle = '';
      }
      async function useStart(r, button) {
        error.hidden = true; button.disabled = true;
        try { await applyStart(r); go(6); } catch (err) { button.disabled = false; showError(error, err); }
      }

      function describeStep() {
        startScr = startScr || window.ryagramDescribe.startScreen({ h, catalog, heading: false, ownDataHref: opts.ownDataHref || null, aiInvited: !!opts.aiInvited, initial: opts.ask || null,
          onUse: async (d, a) => {
            error.hidden = true;
            try { const f = window.ryagramDescribe.startFor(d, a); await applyStart(f.start); from = { ...f, back: null }; go(STEPS.length - 1); } catch (err) { showError(error, err); }
          } });
        return [startScr.el];
      }
      function stepDataset() {
        if (describeStart) return describeStep();
        const filter = h('input', { id: 'bd-filter', type: 'search', autocomplete: 'off', placeholder: 'Search by topic or name', 'aria-label': 'Search datasets', value: preset.q || '' });
        const list = h('div', { class: 'builder-list', role: 'radiogroup', 'aria-label': 'Datasets' });
        function drawList() {
          const shown = filterDatasets(catalog, filter.value);
          list.replaceChildren(...(shown.length ? shown.map(d => h('label', { class: `builder-card${s.dataset === d.id ? ' is-chosen' : ''}` },
            h('input', { type: 'radio', name: 'bd-dataset', value: d.id, ...(s.dataset === d.id ? { checked: true } : {}), onchange: () => choose(d.id) }),
            h('strong', {}, d.title), h('span', { class: 'meta' }, `${d.topic} · ${d.geography} · ${periodWord(d.period)}`),
            h('span', { class: 'meta' }, `Source: ${d.publisher} · Licence: ${d.licence_short}`))) : [h('p', { class: 'form-note' }, 'Nothing matches that.')]));
        }
        async function choose(id) {
          error.hidden = true;
          s.dataset = id; s.d = null; compiled = null;
          s.measure = ''; s.start = ''; s.end = ''; s.type = ''; if (!s.titleEdited) s.title = '';
          drawList(); nextBtn.disabled = true;
          try { s.d = (await src.builderDescribe(id)).dataset; } catch (err) { showError(error, err); return; }
          nextBtn.disabled = false;
          sourceHolder.replaceChildren(sourceBox());
        }
        filter.addEventListener('input', drawList);
        const nextBtn = h('button', { class: 'button primary', type: 'button', disabled: !s.d, onclick: () => go(1) }, 'Next');
        const sourceHolder = h('div', {}, sourceBox());
        drawList();
        const starts = readyMade(catalog);
        const ready = starts.length ? h('section', { class: 'builder-ready', 'aria-labelledby': 'bd-ready-title' }, h('h2', { id: 'bd-ready-title', tabindex: '-1' }, 'Start from a ready-made film'),
          h('p', { class: 'form-note' }, sample ? 'One click puts the sample’s own choices back and takes you to the last step.'
            : 'One click and you are at the last step. You can go back and change anything. The first picture is free.'),
          h('div', { class: 'builder-list' }, starts.map(r => { const b = h('button', { type: 'button', class: 'builder-start', 'data-start': r.id }, h('strong', {}, r.label), h('span', { class: 'meta' }, r.blurb)); b.addEventListener('click', () => useStart(r, b)); return b; }))) : null;
        const trySample = sample ? null : h('p', { class: 'form-note builder-sample-link' }, h('a', { href: '#/build/sample' }, 'Try a sample first'), ': it walks every step on bundled sample data and makes nothing.');
        const dataEl = h('div', {}, h('h2', { tabindex: '-1' }, 'Which data?'), h('p', { class: 'form-note' }, sample
          ? 'The sample has one dataset. Outside the sample you choose from the whole list; every dataset shows where it comes from and what its licence allows.'
          : (starts.length ? 'Or choose your own. ' : '') + 'Every dataset shows where it comes from and what its licence allows. Pick one to read more.'),
          filter, h('div', { class: 'scroll-panel dataset-scroll' }, list), sourceHolder);
        const nav = h('div', { class: 'actions-row builder-nav' }, nextBtn);
        // two sections to flip between (Ryan 11-20: no long pages): the ready-made films, and choosing a dataset
        if (starts.length && window.ryagramFlip) {
          const flip = window.ryagramFlip.create({ h, label: 'Choose your data', address: false, initial: s.dataset ? 'own' : 'ready', sections: [
            { id: 'ready', label: 'Ready-made films', el: h('div', {}, trySample, ready) },
            { id: 'own', label: 'Choose a dataset', el: dataEl }] });      // not 'Your own data': that is the upload panel's name, and this tab picks a public dataset (BUILDER 11-23)
          return [flip.el, nav];
        }
        return [trySample, ready, dataEl, nav];
      }

      function stepMeasure() {
        const d = s.d;
        const options = [['', 'Let the film choose', `The dataset’s main measure: ${(d.measures.find(m => m.selectable) || d.measures[0]).label}.`],
                         ...d.measures.filter(m => m.selectable).map(m => [m.id, m.label, m.unit ? `Shown in ${m.unit}.` : ''])];
        return [h('h2', { tabindex: '-1' }, 'What do you want to show?'), h('div', { class: 'builder-list', role: 'radiogroup', 'aria-label': 'Measure' }, options.map(([id, label, note]) => h('label', { class: `builder-card${s.measure === id ? ' is-chosen' : ''}` },
          h('input', { type: 'radio', name: 'bd-measure', value: id, ...(s.measure === id ? { checked: true } : {}), onchange: () => { s.measure = id; compiled = null; draw(); } }), h('strong', {}, label), h('span', { class: 'meta' }, note)))),
          problems('measure'), sourceBox(true), nav(() => go(2))];
      }

      function stepYears() {
        const d = s.d;
        const start = h('input', { id: 'bd-start', type: 'text', inputmode: 'numeric', autocomplete: 'off', maxlength: '7', value: s.start, placeholder: d.window[0] });
        const end = h('input', { id: 'bd-end', type: 'text', inputmode: 'numeric', autocomplete: 'off', maxlength: '7', value: s.end, placeholder: d.window[1] });
        const note = h('p', { class: 'form-note app-error', role: 'alert', hidden: true });
        start.addEventListener('input', () => { s.start = start.value; compiled = null; });
        end.addEventListener('input', () => { s.end = end.value; compiled = null; });
        const crossing = d.methodology_breaks.length ? h('div', { class: 'builder-breaks' }, h('h3', {}, 'Worth knowing about these years'),
          h('ul', {}, d.methodology_breaks.map(b => h('li', {}, `${b.period}: ${b.what} ${b.effect}`)))) : null;
        return [h('h2', { tabindex: '-1' }, 'Which years?'),
          h('p', { class: 'form-note' }, `This data covers ${periodWord(d.period)}. Leave a box empty to use ${d.window[0]} to ${d.window[1]}.`),
          h('div', { class: 'builder-years' }, h('label', { for: 'bd-start' }, 'From'), start, h('label', { for: 'bd-end' }, 'To'), end), note, problems('years'), crossing, sourceBox(true),
          nav(() => { const p = yearsShape(d, start.value, end.value); if (p) { note.textContent = p; note.hidden = false; return; } s.start = start.value; s.end = end.value; go(3); })];
      }

      function stepType() {
        const d = s.d;
        const types = d.film_types;
        if (!types.includes(s.type)) s.type = '';
        if (!s.type && preset.type && types.includes(preset.type)) s.type = preset.type;
        // The view rule (Ryan 12-09): the person may pick ANY view; Ryagram recommends one from the data and pre-selects it (a choice the person already made, or a preset, always wins).
        const VR = window.ryagramViewRecommend, rec = VR && VR.forBuilder ? VR.forBuilder(d) : null;
        if (!s.type && rec && types.includes(rec.type)) s.type = rec.type;
        return [h('h2', { tabindex: '-1' }, 'What kind of film?'), h('p', { class: 'builder-view-label', id: 'bd-view-label' }, VR ? VR.WORDS.label : 'Film type'), h('div', { class: 'builder-list', role: 'radiogroup', 'aria-labelledby': 'bd-view-label' }, types.map(id => {
          const [label, note] = typeWords(id);
          return h('label', { class: `builder-card${s.type === id ? ' is-chosen' : ''}` }, h('input', { type: 'radio', name: 'bd-type', value: id, ...(s.type === id ? { checked: true } : {}),
            onchange: () => { s.type = id; compiled = null; draw(); } }), h('span', { class: 'builder-title' }, h('strong', {}, label), rec && rec.type === id ? h('span', { class: 'builder-tag builder-tag-recommended' }, VR.WORDS.tag) : null), h('span', { class: 'meta' }, note),
            id === 'map' && d.continuous_colour ? h('span', { class: 'meta' }, `Drawn in continuous colour, because these areas are too small to hatch.`) : null);
        }).concat(rec ? rec.soon.map(v => h('label', { class: 'builder-card is-soon', 'aria-disabled': 'true' }, h('input', { type: 'radio', name: 'bd-type-soon', value: v.id, disabled: true }), h('span', { class: 'builder-title' }, h('strong', {}, v.label.charAt(0).toUpperCase() + v.label.slice(1)), h('span', { class: 'builder-tag builder-tag-soon' }, VR.WORDS.soon)))) : [])), rec ? h('p', { class: 'form-note builder-view-line' }, rec.line) : null, d.missing_is_ambiguous ? h('p', { class: 'form-note' }, 'In this source a missing value does not say whether it is zero or withheld; the film says so.') : null,
          problems('type'), nav(() => go(4), { disabled: !s.type })];
      }

      function stepLook() {
        const options = [[null, 'The film’s own look', 'Dark page, the engine’s standard colours.'], ...myLooks.map(l => [l, l.title || l.name, l.is_default ? 'Your default look.' : `Based on ${l.based_on || 'your own settings'}.`])];
        if (myLooks.length && !s.lookChosen) { const def = myLooks.find(l => l.is_default); if (def) { s.look = def.spec; s.lookName = def.name; } s.lookChosen = true; }
        return [h('h2', { tabindex: '-1' }, 'Which look?'), h('p', { class: 'form-note' }, 'A look changes colours, theme and pacing. It never changes the data, the scale or the checks.'),
          h('div', { class: 'builder-list', role: 'radiogroup', 'aria-label': 'Look' }, options.map(([l, label, note]) => h('label', { class: `builder-card${(l ? s.lookName === l.name : !s.look) ? ' is-chosen' : ''}` },
            h('input', { type: 'radio', name: 'bd-look', value: l ? l.name : '', ...((l ? s.lookName === l.name : !s.look) ? { checked: true } : {}), onchange: () => { s.look = l ? l.spec : null; s.lookName = l ? l.name : ''; compiled = null; draw(); } }),
            h('strong', {}, label), h('span', { class: 'meta' }, note)))),
          myLooks.length ? null : h('p', { class: 'form-note' }, 'You can make your own looks later under Your look.'), problems('look'), nav(() => go(5))];
      }

      function stepTitle() {
        const d = s.d;
        if (!s.titleEdited) s.title = suggestTitle(d, s.measure, s.start, s.end);        // follows the choices until the person types their own
        const title = h('input', { id: 'bd-title', type: 'text', maxlength: '160', autocomplete: 'off', value: s.title, required: true });
        const sub = h('input', { id: 'bd-subtitle', type: 'text', maxlength: '320', autocomplete: 'off', value: s.subtitle, placeholder: 'Optional' });
        const note = h('p', { class: 'form-note app-error', role: 'alert', hidden: true });
        title.addEventListener('input', () => { s.title = title.value; s.titleEdited = true; compiled = null; });
        sub.addEventListener('input', () => { s.subtitle = sub.value; compiled = null; });
        return [h('h2', { tabindex: '-1' }, 'What is it called?'), h('label', { for: 'bd-title' }, 'Title'), title, h('label', { for: 'bd-subtitle' }, 'Subtitle'), sub, note, problems('title'),
          nav(() => { if (!title.value.trim()) { note.textContent = 'Give the film a title.'; note.hidden = false; return; } s.title = title.value; s.subtitle = sub.value; go(6); })];
      }

      // The review: ENGINE's compile of exactly this request, every reason shown if it refuses, the source and licence, the story behind Advanced.
      function stepReview() {
        const out = h('div', { class: 'builder-review' }, h('p', { class: 'form-note' }, 'Checking this film…'));
        const make = h('button', { class: 'button primary', type: 'button', disabled: true }, 'Make the film and a free contact sheet');
        const story = h('textarea', { id: 'bd-story', rows: '16', spellcheck: 'false', 'aria-label': 'The story (advanced)' });
        const storyNote = h('p', { class: 'form-note app-error', role: 'alert', hidden: true });
        async function check() {
          try {
            compiled = await src.builderCompile(requestFrom(s));
            s.problems = {};
            story.value = JSON.stringify(compiled.story, null, 2);      // first: the adjust block reads it
            const r = compiled.report;
            out.replaceChildren(
              h('dl', { class: 'builder-summary' }, [['Data', r.dataset.title], ['Measure', r.measure ? `${r.measure.label}${r.measure.unit ? ` (${r.measure.unit})` : ''}` : 'the film’s own choice'], ['Years', `${r.window.start} to ${r.window.end}`],
                ['Film type', typeWords(r.film_type)[0]], ['Look', r.look.applied ? (s.lookName || 'your look') : 'the film’s own'], ['Title', s.title.trim()]].flatMap(([k, v]) => [h('dt', {}, k), h('dd', {}, v)])),
              sample ? '' : adjustBlock(h, r, () => { try { return JSON.parse(story.value); } catch { return null; } }, st => { story.value = JSON.stringify(st, null, 2); }) || '',
              ...r.warnings.map(w => h('p', { class: 'form-note builder-warning' }, w)),
              r.method_notes.length ? h('details', {}, h('summary', {}, 'Method notes from the source'), h('ul', {}, r.method_notes.map(n => h('li', {}, n)))) : '',
              sample ? '' : h('p', { class: 'form-note' }, FILE_NOTE));
            make.disabled = false;
          } catch (err) {
            compiled = null;
            const errs = err.errors || [err.message];
            // The sample refuses anything but its recorded choices. That is not a problem with the person's film, so it is said calmly, with what they changed and no "Fix it".
            if (sample && Array.isArray(err.sampleChanges)) {
              s.problems = {};
              out.replaceChildren(h('div', { class: 'builder-sample-changed', role: 'status' },
                h('p', { class: 'form-note' }, `The sample has a recorded check only for its own choices, and you changed ${listWords(err.sampleChanges) || 'a choice'}. `,
                  'Nothing is wrong with your choice: with a dataset you choose, Ryagram checks whatever you pick.'),
                h('p', { class: 'form-note' }, 'Use “Start the sample again” below to put the sample’s choices back.')));
              return;
            }
            s.problems = groupErrors(errs);
            out.replaceChildren(h('div', { role: 'alert' }, h('p', { class: 'app-error' }, 'This film can’t be made yet:'),
              h('ul', { class: 'builder-problems' }, errs.map(e => h('li', {}, plainError(e), fixStep(e) < 0 ? null : [' ', h('button', { class: 'link-button', type: 'button', onclick: () => go(fixStep(e)) }, 'Fix it')])))));
          }
        }
        // The sample makes nothing: in place of the Make button, the way back to its own choices and the way to real data.
        if (sample && window.ryagramTutorialCard) window.ryagramTutorialCard.set('done');      // reaching the sample's last step finishes the tutorial: the welcome card stops showing
        const again = sample ? h('button', { class: 'button secondary', type: 'button', onclick: async () => { await sampleChoices(); compiled = null; s.problems = {}; go(0); } }, 'Start the sample again') : null;
        let madeId = null;                                                  // the project a refused Make already created (BUILDER 11-23)
        if (sample) make.hidden = true;
        if (!sample) make.addEventListener('click', async () => {
          let finalStory;
          try { finalStory = JSON.parse(story.value); if (!finalStory || typeof finalStory !== 'object' || Array.isArray(finalStory)) throw new Error('not an object'); }
          catch { storyNote.textContent = 'The story is not valid JSON. Put it back or fix it.'; storyNote.hidden = false; return; }
          storyNote.hidden = true; error.hidden = true;
          await busy(make, 'Making…', async () => {
            let made = null;
            try {
              made = await data.createProject(s.title.trim());
              await data.saveStory(made.version.id, finalStory);
              await data.submitJob(made.version.id, 'contact_sheet', {}, null);
              location.hash = `#/v/${made.version.id}`;
            } catch (err) {
              showError(error, err);
              if (made) {                                                                                  // the project exists
                if (/^This film is not available yet\./.test(String(err && err.message || ''))) {
                  // a blocked film (20261123000300): its own page would be refused again every time, so the way on is another film type here (GAMES 11:27)
                  error.append(' ', h('button', { class: 'button secondary small', type: 'button', onclick: () => go(STEPS.findIndex(([id]) => id === 'type')) }, 'Choose another film type'));
                } else if (/^You have \d+ films? waiting\./.test(String(err && err.message || ''))) {
                  // the 2-films-waiting cap (20261123000200): the sheet cannot be made NOW either, so no promise that it can (FACES 13:03, GAMES 13:03)
                  error.append(' Your film is saved. ', h('a', { href: `#/v/${made.version.id}` }, 'Open the film'), '; when one of your waiting films is done, make its contact sheet there.');
                } else {
                  error.append(' ', h('a', { href: `#/v/${made.version.id}` }, 'Open the film'), ' and make its contact sheet there.');      // the person can carry on there
                }
                madeId = made.version.id;
              }
            }
          });
          // A second press would make ANOTHER project (BUILDER 11-23: with the 2-films-waiting cap this is a normal path): once the project exists, Make stays hidden.
          if (madeId) make.hidden = true;
        });
        check();
        return [h('h2', { tabindex: '-1' }, 'Review'), from && from.note ? h('p', { class: 'form-note builder-from-note', 'data-from-note': '' }, from.note) : null, out, sourceBox(),
          h('details', { class: 'builder-advanced' }, h('summary', {}, 'Advanced: the story'), h('p', { class: 'form-note' }, 'This is the exact story that will be saved. You can edit it; Ryagram’s checks still run on every render.'), story, storyNote),
          sample ? h('p', { class: 'form-note builder-sample-note' }, SAMPLE_NOTE, ' ', h('a', { href: '#/build' }, 'Try it with a dataset you choose'),
            describeOn() ? [' · ', h('a', { href: '#/build/ready', 'data-ready-link': '' }, 'Ready-made films')] : null) : null,      // the ready-made films live in the tutorial only once the start screen is on
          h('div', { class: 'actions-row builder-nav' }, h('button', { class: 'button secondary', type: 'button', onclick: () => go(5) }, 'Back'), sample ? again : make)];
      }

      function draw() {
        const body = { dataset: stepDataset, measure: stepMeasure, years: stepYears, type: stepType, look: stepLook, title: stepTitle, review: stepReview }[stepName()]();
        root.replaceChildren(progress(), h('p', { class: 'form-note builder-tip' }, describeStart && stepName() === 'dataset' ? TIPS.dataset.split('. ')[0] + '.' : TIPS[stepName()]), ...body.flat().filter(x => x != null && x !== false), error);
      }
      draw();
      return [h('a', { href: sample ? '#/build' : from ? (from.back || '#/describe') : '#/', class: 'back' }, sample ? '← The tutorial' : from ? '← Back to data' : '← All projects'), h('h1', { tabindex: '-1' }, sample ? `${HEADING}: the sample` : describeStart ? 'Describe your film' : HEADING),
        describeStart ? null : h('p', { class: 'form-intro' }, sample ? SAMPLE_NOTE : 'This tutorial is for learning and testing. Choose the data, the years and the kind of film. You see where the data comes from before anything is made, and the first picture is free.'), root];
    }

    return { builderView };
  }

  window.ryagramBuilder = { webLink, create, adjustBlock, yearsIn, STEPS, TIPS, HEADING, SAMPLE_NOTE, sampleData, sampleChanges, listWords, fixStep, plainError, READY_MADE, readyMade, TYPE_WORDS, typeWords, periodWord, sourceLine, stepOf, groupErrors, requestFrom, yearsShape, suggestTitle, filterDatasets };
})();
