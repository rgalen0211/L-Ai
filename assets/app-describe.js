// "Describe your film": the manual front door for data films (Ryan 12-06 12:41; paper proposals/GAMES-DESCRIBE-YOUR-FILM-1206.md).
// A person types what the film is about, picks a place and years; this file matches that against the catalog the guided-builder
// function returns and says, for every match, WHY it matched and what it does NOT cover. It never picks a weaker match for the person,
// and when nothing matches it says so plainly, with the closest datasets labelled as not the same thing. The screens come later; this
// part is pure functions so every rule is tested on its own.
// OFF until Ryan says yes to the words: enabled() reads the account switch 'describeFilm', which nothing sets yet.
(function () {
  'use strict';

  // Words that do not carry the topic.
  const STOP = new Set(('a an and the of in on at by for to from with per my our your every each all any over time since until ' +
    'show me film map race top how much many what where when year years county counties state states country city cities u s us ' +
    'united america american recorded history dot dots second seconds').split(' '));

  // Plain words a person types, mapped to the words the catalog uses. Small on purpose: each line is a claim that the two mean the
  // same thing, so a line is added only when it is true (ENGINE 12-06: "murder" is "homicide").
  const SYNONYMS = {
    murder: ['homicide', 'death'], murders: ['homicide', 'death'], killing: ['homicide', 'death'], killings: ['homicide', 'death'],
    homes: ['housing', 'permit'], home: ['housing', 'permit'], houses: ['housing', 'permit'], house: ['housing', 'permit'], building: ['housing', 'permit'], built: ['housing', 'permit'],
    jobs: ['unemployment', 'work', 'employment'], job: ['unemployment', 'work', 'employment'], jobless: ['unemployment'],
    pay: ['income'], wages: ['income'], earnings: ['income'], money: ['income'], rich: ['income'],
    fat: ['obesity'], weight: ['obesity'], restaurants: ['fast', 'food'], burgers: ['fast', 'food'],
    people: ['population'], residents: ['population'], grew: ['population'], growth: ['population'],
  };

  const stem = w => (w.length > 4 && w.endsWith('ies')) ? w.slice(0, -3) + 'y' : (w.length > 3 && w.endsWith('s') && !w.endsWith('ss')) ? w.slice(0, -1) : w;
  function words(text) {
    return String(text || '').toLowerCase().split(/[^a-z0-9]+/).filter(w => w && !STOP.has(w) && !/^\d+$/.test(w));
  }
  // The person's topic words, each with the catalog words it may stand for.
  function topicTerms(text) {
    return [...new Set(words(text))].map(w => ({ word: w, any: [...new Set([stem(w), ...(SYNONYMS[w] || []).map(stem)])] }));
  }

  // Place levels, smallest last. A dataset has ONE level (ENGINE 12-06), read from its geography label.
  const LEVELS = ['country', 'state', 'county', 'city'];
  function levelOf(geo) {
    const g = String(geo || '').toLowerCase();
    if (/county|counties/.test(g)) return 'county';
    if (/city|cities|place/.test(g)) return 'city';
    if (/state/.test(g)) return 'state';
    if (/countr|world|nation/.test(g)) return 'country';
    return '';
  }
  // The place the person picked: 'country' (whole country), 'state' (one state), 'county' (counties in a state), 'city'.
  // Returns what this dataset can and cannot do for it, in plain sentences.
  function placeFit(d, place) {
    const lv = levelOf(d.geography);
    if (!place || place === 'country') return { ok: true, notes: [] };
    if (!lv) return { ok: false, notes: ['We cannot tell which places this data covers.'] };
    if (LEVELS.indexOf(lv) < LEVELS.indexOf(place)) return { ok: false, notes: [`This data is by ${lv === 'country' ? 'country' : lv === 'state' ? 'state' : lv}, not by ${place === 'county' ? 'county' : place}.`] };
    return { ok: true, notes: [] };
  }

  const yearOf = p => { const m = /^(\d{4})/.exec(String(p || '')); return m ? +m[1] : null; };
  // The person's years against the data's own first and last year. Never quietly changed: every clip is a sentence.
  function yearFit(d, from, to) {
    const a = yearOf(d.period && d.period.from), b = yearOf(d.period && d.period.to);
    const notes = []; let ok = true;
    const f = from ? +from : null, t = to ? +to : null;
    if (f && b && f > b) { ok = false; notes.push(`This data ends in ${b}, before your first year.`); }
    if (t && a && t < a) { ok = false; notes.push(`This data starts in ${a}, after your last year.`); }
    if (ok && f && a && f < a) notes.push(`Starts in ${a}, after your first year.`);
    if (ok && t && b && t > b) notes.push(`Ends in ${b}, before your last year.`);
    return { ok, notes, from: a, to: b };
  }

  // Match the description against the catalog. Returns { matches, closest, terms }:
  //  matches: datasets that share a topic word with the description (with why, and what they do not cover), best first;
  //  closest: when nothing matches, up to 3 datasets that fit the place and years, labelled as NOT the same thing.
  // A match that does not fit the place or years is still shown, with the reason, never hidden and never swapped.
  function match(catalog, ask) {
    ask = withTextYears(ask);
    ask = ask || {};
    const terms = topicTerms(ask.text);
    const list = Array.isArray(catalog) ? catalog : [];
    const scored = [];
    for (const d of list) {
      const hay = new Set(words(`${d.title} ${d.topic}`).map(stem));
      const hits = terms.filter(t => t.any.some(w => hay.has(w)));
      if (!hits.length) continue;
      const place = placeFit(d, ask.place), years = yearFit(d, ask.from, ask.to);
      scored.push({ dataset: d, matched: hits.map(t => t.word), fits: place.ok && years.ok, notCovered: [...place.notes, ...years.notes], score: hits.length });
    }
    scored.sort((x, y) => (y.fits - x.fits) || (y.score - x.score) || String(x.dataset.title).localeCompare(String(y.dataset.title)));
    let closest = [];
    if (!scored.length) {
      closest = list.filter(d => placeFit(d, ask.place).ok && yearFit(d, ask.from, ask.to).ok).slice(0, 3)
        .map(d => ({ dataset: d, note: 'It is not the same thing.' }));
    }
    return { matches: scored, closest, terms: terms.map(t => t.word) };
  }

  // What the description asks of the film itself, read from the text, so the page can say plainly what is and is not built.
  // ENGINE 12-06: dots (1 dot = N), years and seconds per YEAR exist; seconds per DOT does not.
  function asks(text) {
    const t = String(text || '').toLowerCase();
    const out = {};
    const dot = /1\s*dot\s*=\s*([\d,]+)/.exec(t); if (dot) out.dotValue = +dot[1].replace(/,/g, '');
    const perDot = /([\d.]+)\s*s(?:ec(?:ond)?s?)?\s*(?:per|a|each)\s*dot/.exec(t); if (perDot) out.secondsPerDot = +perDot[1];
    const perYear = /([\d.]+)\s*s(?:ec(?:ond)?s?)?\s*(?:per|a|each)\s*year/.exec(t); if (perYear) out.secondsPerYear = +perYear[1];
    if (/all (recorded )?(u\.?s\.? )?history|all time|ever recorded/.test(t)) out.allHistory = true;
    if (/time of (death|day)|hour|exact time/.test(t)) out.timeOfDay = true;
    return out;
  }

  // The honest answers to those asks, as sentences (proposed words; Ryan's yes before they show).
  function askNotes(a, d) {
    const notes = [];
    const y = d ? yearFit(d) : null;
    if (a.secondsPerDot) notes.push({ ask: `${a.secondsPerDot} s per dot`, answer: 'Seconds per dot is not built yet. We offer seconds per year.' });
    if (a.allHistory) notes.push({ ask: 'All of history', answer: y && y.from ? `This data starts in ${y.from}.` : 'We start at the first year the data has, and say so.' });
    if (a.timeOfDay) notes.push({ ask: 'Time of day', answer: d && d.period && d.period.cadence ? `This data is ${d.period.cadence}, not by time of day.` : 'Public data like this is by year or month, not by time of day.' });
    return notes;
  }

  // The account's switch list (the same helper Compilations and Games use); nothing turns 'describeFilm' on yet. The local mock site shows it, for the page checks.
  const enabled = () => !!window.ryagramMock || !!(window.ryagramSwitches && window.ryagramSwitches.featureOn('describeFilm') === true);

  // ------------------------------------------------------------------ the addresses
  // #/describe (the form, maybe filled in), #/describe/results?..., #/describe/use?...&ds=<id>. Everything in the address is checked
  // against a closed list or a shape: the text is cut to 300 characters and only ever shown as text.
  const HASH = '#/describe';
  const PLACES = [['world', 'The world (3D globe), coming soon'], ['country', 'Whole country'], ['state', 'One state'], ['county', 'Counties in a state'], ['city', 'A city (not yet)']];      // the globe: Ryan 12-06 20:27, greyed until ENGINE's globe can make a data film
  const OFF_PLACES = ['world', 'city'];      // shown, never chosen (not from a click, not from the address)
  const STATES = ['Alabama', 'Alaska', 'Arizona', 'Arkansas', 'California', 'Colorado', 'Connecticut', 'Delaware', 'District of Columbia', 'Florida', 'Georgia',
    'Hawaii', 'Idaho', 'Illinois', 'Indiana', 'Iowa', 'Kansas', 'Kentucky', 'Louisiana', 'Maine', 'Maryland', 'Massachusetts', 'Michigan', 'Minnesota',
    'Mississippi', 'Missouri', 'Montana', 'Nebraska', 'Nevada', 'New Hampshire', 'New Jersey', 'New Mexico', 'New York', 'North Carolina', 'North Dakota',
    'Ohio', 'Oklahoma', 'Oregon', 'Pennsylvania', 'Rhode Island', 'South Carolina', 'South Dakota', 'Tennessee', 'Texas', 'Utah', 'Vermont', 'Virginia',
    'Washington', 'West Virginia', 'Wisconsin', 'Wyoming'];
  const okYear = v => (/^\d{4}$/.test(String(v || '')) && +v >= 1600 && +v <= 2100) ? String(v) : '';
  // Years written in the description count when the year boxes are empty (mockup 2: "since 2000" reads as 2000 to the data's last year).
  // A range first ("1990 to 2010", "1990-2010", "between 1990 and 2010"), then "since/from/after 2000", then "until/through/to/before 2015". A box the person filled always wins.
  function textYears(text) {
    const t = String(text || '').toLowerCase(), Y = '(1[6-9]\\d\\d|20\\d\\d|2100)';
    let m = new RegExp(`(?:between\\s+)?\\b${Y}\\s*(?:-|to|and|through|until)\\s*${Y}\\b`).exec(t);
    if (m) return +m[1] <= +m[2] ? { from: okYear(m[1]), to: okYear(m[2]) } : { from: '', to: '' };      // a backwards range is not guessed
    const out = { from: '', to: '' };
    m = new RegExp(`\\b(since|from|after|starting(?: in)?)\\s+${Y}\\b`).exec(t); if (m) out.from = okYear(m[1] === 'after' ? +m[2] + 1 : m[2]);      // "after 2000" is 2001 on (CC2 21:0x)
    m = new RegExp(`\\b(until|till|through|to|before|up to)\\s+${Y}\\b`).exec(t);
    if (m) { const to = okYear(m[1] === 'before' ? +m[2] - 1 : m[2]); if (to && (!out.from || +to >= +out.from)) out.to = to; }      // "before 2015" is up to 2014
    return out;
  }
  const withTextYears = a => { if (!a || (a.from && a.to)) return a; const t = textYears(a.text); return { ...a, from: a.from || t.from, to: a.to || t.to }; };
  function parse(hash) {
    const m = /^#\/describe(?:\/(results|use))?(?:\?(.*))?$/.exec(String(hash || ''));
    if (!m) return null;
    const q = new URLSearchParams(m[2] || '');
    const place = PLACES.some(([k]) => k === q.get('place') && !OFF_PLACES.includes(k)) ? q.get('place') : 'country';
    const state = place !== 'country' && STATES.includes(q.get('state')) ? q.get('state') : '';
    const ds = /^[a-z0-9_]{1,64}$/.test(q.get('ds') || '') ? q.get('ds') : '';
    const page = m[1] === 'use' ? (ds ? 'use' : 'form') : (m[1] || 'form');
    return { page, text: String(q.get('q') || '').slice(0, 300), place, state, from: okYear(q.get('from')), to: okYear(q.get('to')), ds };
  }
  function href(page, a, ds) {
    const q = new URLSearchParams();
    if (a.text) q.set('q', a.text);
    if (a.place && a.place !== 'country') q.set('place', a.place);
    if (a.state) q.set('state', a.state);
    if (a.from) q.set('from', a.from);
    if (a.to) q.set('to', a.to);
    if (ds) q.set('ds', ds);
    const s = q.toString();
    return `${HASH}${page === 'form' ? '' : `/${page}`}${s ? `?${s}` : ''}`;
  }
  const placeWords = a => a.place === 'state' ? (a.state || 'One state') : a.place === 'county' ? `Counties in ${a.state || 'a state'}` : 'Whole country';
  const yearWords = a0 => { const a = withTextYears(a0); return a.from || a.to ? `${a.from || 'the first year'} to ${a.to || 'the last year'}` : 'every year'; };
  const coverage = d => { const y = yearFit(d); return y.from ? `${y.from} to ${y.to || 'now'}` : ''; };

  // What the builder is handed for "Use this data": the dataset, the person's years kept inside the data's own (each clip said in the note), and
  // the dataset's title. The builder then opens on its Review (the same hook the ready-made starts use) and every step is one Back away.
  function startFor(d, a) {
    a = withTextYears(a);
    const y = yearFit(d, a.from, a.to);
    const start = a.from && y.from && +a.from < y.from ? String(y.from) : (a.from && (!y.to || +a.from <= y.to) ? a.from : '');
    const end = a.to && y.to && +a.to > y.to ? String(y.to) : (a.to && (!y.from || +a.to >= y.from) ? a.to : '');
    const said = y.notes.length ? ` ${y.notes.join(' ')}` : '';
    const where = a.place !== 'country' ? ` You picked ${placeWords(a)}: the map still shows the whole country (a map of one place is not built yet).` : '';
    return { start: { dataset: d.id, film_type: '', start, end, title: d.title }, note: `From your description: "${a.text}".${said}${where}`, back: href('results', a) };
  }

  // ------------------------------------------------------------------ the screens
  function create(ctx) {
    const { h, data } = ctx;
    const aiInvited = ctx.aiInvited || (async () => false);
    const asked = a => h('p', { class: 'form-note describe-asked' }, 'You asked for: ', h('i', {}, a.text || '(nothing typed)'), ` · ${placeWords(a)} · ${yearWords(a)}`);
    const back = a => h('a', { href: href('form', a), class: 'back' }, '← Change my description');

    function formView(a) {
      a = a || parse(HASH);
      const text = h('textarea', { id: 'dsc-text', rows: '3', maxlength: '300', placeholder: 'e.g. new homes built in my county since 2000', 'aria-describedby': 'dsc-text-h' });
      text.value = a.text || '';
      const inputs = PLACES.map(([k]) => h('input', { type: 'radio', name: 'dsc-place', value: k, ...(k === a.place ? { checked: true } : {}), ...(OFF_PLACES.includes(k) ? { disabled: true } : {}), onchange: () => { state.hidden = k === 'country'; } }));
      const radios = PLACES.map(([k, label], i) => h('label', { class: `describe-place${OFF_PLACES.includes(k) ? ' is-off' : ''}` }, inputs[i], ' ', label));
      const state = h('select', { id: 'dsc-state', 'aria-label': 'Which state' }, h('option', { value: '' }, 'Which state?'), STATES.map(s => h('option', { value: s, ...(s === a.state ? { selected: true } : {}) }, s)));
      state.hidden = a.place === 'country';
      const from = h('input', { id: 'dsc-from', type: 'number', min: '1600', max: '2100', inputmode: 'numeric', 'aria-label': 'From year', value: a.from || '' });
      const to = h('input', { id: 'dsc-to', type: 'number', min: '1600', max: '2100', inputmode: 'numeric', 'aria-label': 'To year', value: a.to || '' });
      const find = h('button', { class: 'button primary', type: 'submit', id: 'dsc-find' }, 'Find data');
      const ai = h('span', {});
      aiInvited().then(ok => { if (ok) ai.replaceChildren(h('a', { class: 'button secondary', href: '#/start' }, 'Ask your AI')); }).catch(() => {});
      const form = h('form', { class: 'describe-form', onsubmit: ev => {
        ev.preventDefault();
        const picked = (inputs.find(i => i.checked && !i.disabled) || {}).value || 'country';
        location.hash = href('results', { text: String(text.value || '').trim().slice(0, 300), place: picked, state: picked === 'country' ? '' : state.value, from: okYear(from.value), to: okYear(to.value) });
      } },
        h('label', { class: 'describe-q', for: 'dsc-text' }, h('span', { id: 'dsc-text-h' }, 'What is your film about?'), text),
        h('fieldset', { class: 'describe-where' }, h('legend', {}, 'Where?'), radios, state, h('p', { class: 'form-note' }, 'The same state and county list See your county uses.')),
        h('fieldset', { class: 'describe-when' }, h('legend', {}, 'When?'), h('span', {}, 'From '), from, h('span', {}, ' to '), to, h('p', { class: 'form-note' }, 'Leave blank for every year the data has.')),
        h('div', { class: 'actions-row' }, find, ai, h('a', { href: '#/build', class: 'describe-learn' }, 'Learn how (tutorial)')));
      return [h('h1', { tabindex: '-1' }, 'Describe your film'), h('p', { class: 'form-intro' }, 'Say what you want to see. We look for real public data that fits and show you where it comes from.'), form];
    }

    async function resultsView(a) {
      let catalog;
      try { catalog = (await data.builderCatalog()).datasets || []; }
      catch (err) {      // the library page's own plain-words error line when it is passed in; a fixed sentence otherwise (never a server phrase)
        if (ctx.errorLine && ctx.showError) { const e = ctx.errorLine(); ctx.showError(e, err); return [back(a), h('h1', { tabindex: '-1' }, 'Data that fits'), e]; }
        return [back(a), h('h1', { tabindex: '-1' }, 'Data that fits'), h('p', { class: 'app-error', role: 'alert' }, 'The list of data could not be loaded. Try again in a moment.')];
      }
      const r = match(catalog, a);
      const ai = await aiInvited().catch(() => false);
      const aiLink = ai ? h('a', { href: '#/start', class: 'describe-ai button primary' }, 'Ask your AI to find this data') : null;      // the main way on when nothing matches
      const aiPlain = ai ? h('a', { href: '#/start', class: 'describe-ai' }, 'Ask your AI to find this data') : null;               // a quiet link under real matches
      const card = (d, extra, button) => h('div', { class: 'builder-card describe-match', 'data-ds': d.id },
        h('strong', {}, d.title), h('span', { class: 'meta' }, [d.geography, coverage(d)].filter(Boolean).join(' · ')),
        h('span', { class: 'meta' }, `Source: ${d.publisher} · Licence: ${d.licence_short}`), extra, button);
      const ask = asks(a.text);
      const notes = askNotes(ask, null);
      const askTable = notes.length ? h('table', { class: 'describe-asks' }, h('thead', {}, h('tr', {}, h('th', {}, 'You asked'), h('th', {}, 'What we would offer'))),
        h('tbody', {}, notes.map(n => h('tr', {}, h('td', {}, n.ask), h('td', {}, n.answer))))) : null;
      if (r.matches.length) {
        return [back(a), asked(a), h('h1', { tabindex: '-1' }, 'Data that fits'), h('div', { class: 'builder-list' }, r.matches.map(m => card(m.dataset, [
          h('span', { class: 'describe-why' }, 'Matched on: ', h('i', {}, m.matched.join(', ')), '.'),
          m.notCovered.length ? h('ul', { class: 'describe-gaps' }, m.notCovered.map(n => h('li', {}, n))) : null],
          h('a', { class: `button ${m.fits ? 'primary' : 'secondary'}`, href: href('use', a, m.dataset.id), 'data-use': m.dataset.id }, 'Use this data')))),
          askTable, h('p', { class: 'form-note' }, 'Not what you meant? ', aiPlain ? [aiPlain, ' · '] : null, h('a', { href: '#/build' }, 'See every dataset'))];
      }
      return [back(a), asked(a), h('h1', { tabindex: '-1', class: 'describe-none' }, "Ryagram doesn't have this data yet."), askTable,
        h('section', { class: 'describe-closest', 'aria-labelledby': 'dsc-closest-h' }, h('h2', { id: 'dsc-closest-h' }, 'Closest we have'),
          r.closest.length ? h('div', { class: 'builder-list' }, r.closest.map(c => card(c.dataset, h('span', { class: 'describe-why' }, c.note), h('a', { class: 'button secondary', href: href('use', a, c.dataset.id), 'data-use': c.dataset.id }, 'Use this data'))))
            : h('p', { class: 'form-note' }, 'Nothing that fits your place and years.')),
        aiLink ? h('section', { class: 'describe-ai-box' }, h('h2', {}, 'Ask your AI to find this data'), h('p', { class: 'form-note' }, 'Your AI can ask which source you mean, find the download page, and bring it in for you to check. It cannot add what the source does not have.'), aiLink) : null,
        h('p', { class: 'form-note' }, h('a', { href: '#/build' }, 'See every dataset'))];
    }

    // "Use this data": the builder's options for the dataset the person chose (a dataset no longer in the catalog is said, never swapped).
    async function useOpts(a) {
      const catalog = (await data.builderCatalog()).datasets || [];
      const d = catalog.find(x => x.id === a.ds);
      if (!d) throw new Error('That dataset is not in the list any more. Go back and pick another.');
      return { from: startFor(d, a) };
    }

    return { formView, resultsView, useOpts };
  }

  // ------------------------------------------------------------------ the ONE start screen (Ryan 12-06 13:00)
  // The builder's first step when the switch is on: "Describe your film" with the catalog results under it, live as the person types
  // (every dataset when the box is empty), "Use my own data" beside it, and for a new person a welcome card for the tutorial.
  // It replaces BOTH old screens ("Ready-made films" and "Choose a dataset"); the ready-made films live in the tutorial only.
  // The welcome card: shown until the tutorial is finished or "Not now" is pressed, then only a small "Tutorial" link. Kept in the browser's
  // own storage, PER ACCOUNT (ryagram.tutorialCard:<user id>): a second account on the same computer is new here and sees the card; a storage that cannot
  // be read counts as "not seen", never as an error. Nobody signed in: nothing is read or kept. (Across computers needs a server field: BUILDER's call.)
  const CARD_KEY = 'ryagram.tutorialCard';
  const cardKey = () => { const id = window.ryagramApp && typeof window.ryagramApp.userId === 'string' ? window.ryagramApp.userId : ''; return /^[A-Za-z0-9_-]{1,64}$/.test(id) ? `${CARD_KEY}:${id}` : ''; };
  const store = () => { try { return window.localStorage || null; } catch { return null; } };
  const cardState = () => { const s = store(), k = cardKey(); try { const v = s && k && s.getItem(k); return v === 'done' || v === 'dismissed' ? v : ''; } catch { return ''; } };
  const setCard = v => { const s = store(), k = cardKey(); try { if (s && k && (v === 'done' || v === 'dismissed')) s.setItem(k, v); } catch { /* nothing kept: the card shows again next time */ } };
  const TUTORIAL_HREF = '#/build/sample';

  // ctx: { h, catalog, onUse(dataset, ask) -> Promise, ownDataHref (null: the button says it is not open), aiInvited: bool, initial: ask }
  function startScreen(ctx) {
    const { h } = ctx;
    const list = Array.isArray(ctx.catalog) ? ctx.catalog : [];
    const a = { text: '', place: 'country', state: '', from: '', to: '', ...(ctx.initial || {}) };
    const results = h('div', { class: 'describe-results', 'aria-live': 'polite' });
    const small = h('a', { class: 'describe-tutorial-link', href: TUTORIAL_HREF, 'data-tutorial-link': '' }, 'Tutorial');
    const card = cardState() ? null : h('aside', { class: 'describe-welcome', 'data-welcome': '' },
      h('p', {}, h('strong', {}, 'New here?'), ' Take the 2-minute tutorial.'),
      h('div', { class: 'actions-row' }, h('a', { class: 'button secondary', href: TUTORIAL_HREF, 'data-welcome-start': '' }, 'Start the tutorial'),
        h('button', { class: 'button quiet', type: 'button', 'data-welcome-dismiss': '', onclick: () => { setCard('dismissed'); card.hidden = true; small.hidden = false; } }, 'Not now')));
    small.hidden = !!card;

    const text = h('input', { id: 'dsc-text', type: 'search', autocomplete: 'off', maxlength: '300', placeholder: 'e.g. new homes built in my county since 2000', 'aria-label': 'What is your film about?', value: a.text });
    const state = h('select', { id: 'dsc-state', 'aria-label': 'Which state', onchange: () => { a.state = state.value; draw(); } }, h('option', { value: '' }, 'Which state?'), STATES.map(s => h('option', { value: s, ...(s === a.state ? { selected: true } : {}) }, s)));
    state.hidden = a.place === 'country';
    const inputs = PLACES.map(([k]) => h('input', { type: 'radio', name: 'dsc-place', value: k, ...(k === a.place ? { checked: true } : {}), ...(OFF_PLACES.includes(k) ? { disabled: true } : {}), onchange: () => { a.place = k; state.hidden = k === 'country'; if (k === 'country') a.state = ''; draw(); } }));
    const from = h('input', { id: 'dsc-from', type: 'number', min: '1600', max: '2100', inputmode: 'numeric', 'aria-label': 'From year', value: a.from });
    const to = h('input', { id: 'dsc-to', type: 'number', min: '1600', max: '2100', inputmode: 'numeric', 'aria-label': 'To year', value: a.to });
    text.addEventListener('input', () => { a.text = String(text.value || '').slice(0, 300); draw(); });
    from.addEventListener('input', () => { a.from = okYear(from.value); draw(); });
    to.addEventListener('input', () => { a.to = okYear(to.value); draw(); });
    const own = ctx.ownDataHref
      ? h('a', { class: 'button secondary describe-own', href: ctx.ownDataHref, 'data-own-data': '' }, 'Use my own data', h('span', { class: 'meta' }, 'choose a file: CSV or Excel'))
      : h('span', { class: 'describe-own is-off', 'data-own-data': 'off' }, h('strong', {}, 'Use my own data'), h('span', { class: 'meta' }, 'Not open yet on this site.'));

    const useBtn = (d, main) => { const b = h('button', { type: 'button', class: `button ${main ? 'primary' : 'secondary'}`, 'data-use': d.id }, 'Use this data');
      b.addEventListener('click', async () => { b.disabled = true; try { await ctx.onUse(d, { ...a }); } finally { b.disabled = false; } }); return b; };
    const cardFor = (d, extra, main) => h('div', { class: 'builder-card describe-match', 'data-ds': d.id },
      h('strong', {}, d.title), h('span', { class: 'meta' }, [d.geography, coverage(d)].filter(Boolean).join(' · ')),
      h('span', { class: 'meta' }, `Source: ${d.publisher} · Licence: ${d.licence_short}`), extra, useBtn(d, main));
    const gaps = notes => notes.length ? h('ul', { class: 'describe-gaps' }, notes.map(n => h('li', {}, n))) : null;

    function draw() {
      if (!a.text.trim()) {      // nothing typed: every dataset, each with what it does not cover for the place and years picked; none is the main button
        results.replaceChildren(h('h2', {}, 'Data that fits'), h('div', { class: 'builder-list describe-list' }, list.map(d => {
          const ay = withTextYears(a), p = placeFit(d, a.place), y = yearFit(d, ay.from, ay.to);
          return cardFor(d, gaps([...p.notes, ...y.notes]), false);
        })));
        return;
      }
      const r = match(list, a);
      const notes = askNotes(asks(a.text), null);
      const askTable = notes.length ? h('table', { class: 'describe-asks' }, h('thead', {}, h('tr', {}, h('th', {}, 'You asked'), h('th', {}, 'What we would offer'))),
        h('tbody', {}, notes.map(n => h('tr', {}, h('td', {}, n.ask), h('td', {}, n.answer))))) : null;
      if (r.matches.length) {
        results.replaceChildren(...[h('h2', {}, 'Data that fits'), h('div', { class: 'builder-list describe-list' }, r.matches.map(m => cardFor(m.dataset,
          [h('span', { class: 'describe-why' }, 'Matched on: ', h('i', {}, m.matched.join(', ')), '.'), gaps(m.notCovered)], m.fits))), askTable].filter(Boolean));      // a real DOM prints "null" for a null child
        return;
      }
      results.replaceChildren(...[h('p', { class: 'describe-none', role: 'status' }, "Ryagram doesn't have this data yet."), askTable,
        h('h2', {}, 'Closest we have'), r.closest.length ? h('div', { class: 'builder-list describe-list' }, r.closest.map(c => cardFor(c.dataset, h('span', { class: 'describe-why' }, c.note), false)))
          : h('p', { class: 'form-note' }, 'Nothing that fits your place and years.'),
        ctx.aiInvited && h('p', { class: 'form-note' }, h('a', { class: 'button primary describe-ai', href: '#/start' }, 'Ask your AI to find this data'))].filter(Boolean));
    }
    draw();
    const el = h('div', { class: 'describe-start' }, card,
      h('div', { class: 'describe-head' }, ctx.heading === false ? null : h('h2', { tabindex: '-1' }, 'Describe your film'), small),
      h('div', { class: 'describe-top' },
        h('div', { class: 'describe-fields' }, text,
          h('fieldset', { class: 'describe-where' }, h('legend', {}, 'Where?'), PLACES.map(([k, label], i) => h('label', { class: `describe-place${OFF_PLACES.includes(k) ? ' is-off' : ''}` }, inputs[i], ' ', label)), state),
          h('fieldset', { class: 'describe-when' }, h('legend', {}, 'When?'), h('span', {}, 'From '), from, h('span', {}, ' to '), to)),
        h('div', { class: 'describe-side' }, own)),
      results);
    return { el, ask: a, redraw: draw };
  }

  window.ryagramTutorialCard = { state: cardState, set: setCard, KEY: CARD_KEY, key: cardKey, HREF: TUTORIAL_HREF };

  window.ryagramDescribe = { enabled, match, asks, textYears, withTextYears, askNotes, topicTerms, levelOf, placeFit, yearFit, SYNONYMS, STOP, LEVELS, HASH, PLACES, STATES, parse, href, startFor, create, startScreen, CARD_KEY, TUTORIAL_HREF };
})();
