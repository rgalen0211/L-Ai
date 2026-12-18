// The new builder's "Upload your own data" (Ryan 12-15): the person's CSV is read HERE, in their browser, before anything is sent, so the page can say plainly what it found
// (places, years, values) and every problem, and build the column mapping the database and the worker accept (confirm_dataset_mapping; ryagram/worker/uploads.py mapping_problem).
// Nothing here guesses a number: a value that does not read as a number is said, and left blank. Places are US states (name, postal code or 2-digit FIPS) or US counties
// (a county name with its state, or a 5-digit FIPS code), the two shapes the database takes. The worker reads the file again on its own computer and matches every place to the map.
// Pure functions only (no page, no network): tests/builder-upload-read-1215.test.mjs.
(function () {
  'use strict';
  const MAX_COLS = 60;                       // the worker reads column indexes 0 to 59
  const MAX_VALUES = 8;
  // fips -> [postal, name]: the 50 states and DC, as ENGINE's viewfields.STATES
  const FIPS = { '01': ['AL', 'Alabama'], '02': ['AK', 'Alaska'], '04': ['AZ', 'Arizona'], '05': ['AR', 'Arkansas'], '06': ['CA', 'California'], '08': ['CO', 'Colorado'],
    '09': ['CT', 'Connecticut'], '10': ['DE', 'Delaware'], '11': ['DC', 'District of Columbia'], '12': ['FL', 'Florida'], '13': ['GA', 'Georgia'], '15': ['HI', 'Hawaii'],
    '16': ['ID', 'Idaho'], '17': ['IL', 'Illinois'], '18': ['IN', 'Indiana'], '19': ['IA', 'Iowa'], '20': ['KS', 'Kansas'], '21': ['KY', 'Kentucky'], '22': ['LA', 'Louisiana'],
    '23': ['ME', 'Maine'], '24': ['MD', 'Maryland'], '25': ['MA', 'Massachusetts'], '26': ['MI', 'Michigan'], '27': ['MN', 'Minnesota'], '28': ['MS', 'Mississippi'],
    '29': ['MO', 'Missouri'], '30': ['MT', 'Montana'], '31': ['NE', 'Nebraska'], '32': ['NV', 'Nevada'], '33': ['NH', 'New Hampshire'], '34': ['NJ', 'New Jersey'],
    '35': ['NM', 'New Mexico'], '36': ['NY', 'New York'], '37': ['NC', 'North Carolina'], '38': ['ND', 'North Dakota'], '39': ['OH', 'Ohio'], '40': ['OK', 'Oklahoma'],
    '41': ['OR', 'Oregon'], '42': ['PA', 'Pennsylvania'], '44': ['RI', 'Rhode Island'], '45': ['SC', 'South Carolina'], '46': ['SD', 'South Dakota'], '47': ['TN', 'Tennessee'],
    '48': ['TX', 'Texas'], '49': ['UT', 'Utah'], '50': ['VT', 'Vermont'], '51': ['VA', 'Virginia'], '53': ['WA', 'Washington'], '54': ['WV', 'West Virginia'],
    '55': ['WI', 'Wisconsin'], '56': ['WY', 'Wyoming'] };
  const BY_KEY = new Map();
  for (const [fips, [usps, name]] of Object.entries(FIPS)) { BY_KEY.set(usps.toLowerCase(), usps); BY_KEY.set(name.toLowerCase(), usps); BY_KEY.set(fips, usps); }
  BY_KEY.set('washington dc', 'DC'); BY_KEY.set('washington, d.c.', 'DC'); BY_KEY.set('d.c.', 'DC');
  const NAME = Object.fromEntries(Object.values(FIPS).map(([u, n]) => [u, n]));
  const STATE_FIPS = new Set(Object.keys(FIPS));
  const MISSING = /^(|na|n\/a|nan|null|none|-|--|\.\.|\.|\(d\)|\(na\)|\(x\)|x|\*)$/i;
  const COUNTY_WORD = /\b(county|parish|borough|census area|municipality|city and borough)\b/i;

  const clean = v => String(v == null ? '' : v).replace(/[\u0000-\u001f\u007f-\u009f\u200b-\u200f\u202a-\u202e\u2060\ufeff]/g, ' ').replace(/\s+/g, ' ').trim();
  const stateOf = v => { const k = clean(v).toLowerCase().replace(/\.$/, ''); return BY_KEY.get(k.length === 1 ? '0' + k : k) || ''; };
  const isYear = v => /^(1[6-9]|20|21)\d\d$/.test(v);
  const isMonth = v => /^(1[6-9]|20|21)\d\d-(0[1-9]|1[0-2])$/.test(v);
  const isCountyFips = v => /^\d{5}$/.test(v) && STATE_FIPS.has(v.slice(0, 2));
  // "1,234", "$1,234.5", "12%", "-3", "(4)" for a negative in accounting style; anything else is not a number
  function num(v) {
    let t = clean(v);
    if (MISSING.test(t)) return null;
    let neg = false;
    if (/^\(.*\)$/.test(t)) { neg = true; t = t.slice(1, -1); }
    t = t.replace(/^[$\u00a3\u20ac]/, '').replace(/%$/, '').replace(/,(?=\d{3}(\D|$))/g, '').trim();
    if (!/^[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?$/i.test(t)) return NaN;
    const n = Number(t);
    return Number.isFinite(n) ? (neg ? -n : n) : NaN;
  }

  // RFC 4180: quoted fields with commas, quotes ("") and line breaks; a byte-order mark and CRLF line ends are fine. The separator is the first line's commonest of , ; and tab.
  function parse(text) {
    const s = String(text || '').replace(/^\ufeff/, '');
    const first = s.slice(0, s.search(/\r?\n|$/));
    const count = ch => first.split(ch).length - 1;
    const sep = [',', '\t', ';'].reduce((best, ch) => (count(ch) > count(best) ? ch : best), ',');
    const rows = [];
    let row = [], cell = '', q = false;
    for (let i = 0; i < s.length; i++) {
      const c = s[i];
      if (q) {
        if (c === '"') { if (s[i + 1] === '"') { cell += '"'; i++; } else q = false; } else cell += c;
      } else if (c === '"' && cell === '') q = true;
      else if (c === sep) { row.push(cell); cell = ''; }
      else if (c === '\n' || c === '\r') { if (c === '\r' && s[i + 1] === '\n') i++; row.push(cell); rows.push(row); row = []; cell = ''; }
      else cell += c;
    }
    if (cell !== '' || row.length) { row.push(cell); rows.push(row); }
    return { sep, rows: rows.filter(r => r.some(x => clean(x) !== '')) };
  }

  const share = (vals, test) => { const got = vals.filter(v => v !== ''); return got.length ? got.filter(test).length / got.length : 0; };
  const listOf = (xs, n = 5) => { const u = [...new Set(xs)]; return u.slice(0, n).join(', ') + (u.length > n ? `, and ${u.length - n} more` : ''); };
  const rowsSaid = (rs, n = 5) => (rs.length === 1 ? `row ${rs[0]}` : `rows ${rs.slice(0, n).join(', ')}${rs.length > n ? ` and ${rs.length - n} more` : ''}`);
  const plural = (n, one, many) => `${n.toLocaleString('en-US')} ${n === 1 ? one : many}`;

  // read(text, opts) -> { ok, blockers[], problems[], found[], header[], mapping, numbers[], chosen, needState, geography, places, periods, table[[place, period, value]] }
  // opts.value: the column index of the number to show (one of `numbers`); opts.state: the postal code of the state, for county names with no state column.
  // opts.rows: rows already read (an Excel sheet, app-xlsx-read.js) in place of the text; their problems are said with the sheet's own row numbers.
  function read(text, opts = {}) {
    const out = { ok: false, blockers: [], problems: [], found: [], header: [], mapping: null, numbers: [], chosen: null, needState: false, geography: '', places: null, periods: null, table: [] };
    let rows, lines;
    if (Array.isArray(opts.rows)) {
      const kept = opts.rows.map((r, i) => [(Array.isArray(r) ? r : []).map(x => String(x == null ? '' : x)), i + 1]).filter(([r]) => r.some(x => clean(x) !== ''));
      rows = kept.map(x => x[0]); lines = kept.map(x => x[1]);
    } else { rows = parse(text).rows; lines = rows.map((r, i) => i + 1); }
    const lineOf = k => lines[k + 1];          // body row k, as the spreadsheet numbers it
    if (rows.length < 2) { out.blockers.push('This file has no rows of data under a header row. Ryagram needs a first row of column names, then one row for each place and year.'); return out; }
    const header = rows[0].map((h, i) => clean(h) || `Column ${i + 1}`);
    out.header = header;
    const body = rows.slice(1);
    const width = header.length;
    const col = i => body.map(r => clean(r[i]));
    const named = i => `\u201c${header[i]}\u201d`;
    const ragged = body.map((r, k) => (r.length > width && r.slice(width).some(x => clean(x) !== '') ? lineOf(k) : 0)).filter(Boolean);
    if (ragged.length) out.problems.push(`${plural(ragged.length, 'row has', 'rows have')} more cells than the header row (${rowsSaid(ragged)}). The extra cells are not read.`);

    // what each column looks like
    const kinds = header.map((h, i) => {
      const v = col(i);
      return { i, h, state: share(v, x => !!stateOf(x) && (!/^\d+$/.test(x) || /fips|state|code|geoid/i.test(h))), fips5: share(v, isCountyFips),
        county: share(v, x => COUNTY_WORD.test(x)) || (/county/i.test(h) && share(v, x => /[a-z]/i.test(x)) > 0.9 ? 0.9 : 0),
        year: share(v, isYear), month: share(v, isMonth), number: share(v, x => { const n = num(x); return n !== null && !Number.isNaN(n); }),
        text: share(v, x => /[a-z]/i.test(x)) };
    });
    const yearHeads = header.filter(isYear);
    const pick = (test, not = []) => kinds.find(k => !not.includes(k.i) && test(k));
    // the period: a column named like one (Year, Month, Date, Period) when at least 80% of it reads as years or months, else any column at 90%; a few bad cells are said, not fatal
    const timely = k => Math.max(k.year, k.month);
    let period = pick(k => timely(k) >= 0.8 && /year|yr|period|date|month|time|when/i.test(k.h)) || pick(k => timely(k) >= 0.9);
    if (!period && yearHeads.length >= 3) {
      out.blockers.push(`This file has its years across the columns (${listOf(yearHeads, 3)}). Ryagram needs one row for each place and year: a place column, a year column and a column of numbers. In a spreadsheet program you can reshape it (in Excel: Data, Get & Transform, Unpivot), save it as CSV and choose it again.`);
      return out;
    }
    if (!period) { out.blockers.push('No column of years was found. Ryagram needs a column of years like 2015, or of months like 2015-01.'); }
    const cadence = period && period.month > period.year ? 'monthly' : 'annual';
    const used = period ? [period.i] : [];
    // places: counties first (a 5-digit FIPS code, or a county name), then states
    let place = pick(k => k.fips5 >= 0.8, used) || pick(k => k.county >= 0.6 && k.text >= 0.8, used);
    let geography = place ? 'us_counties' : '';
    const stateCol = pick(k => k.state >= 0.8, [...used, ...(place ? [place.i] : [])]);
    if (!place && stateCol) { place = stateCol; geography = 'us_states'; }
    if (!place) {
      const words = pick(k => k.text >= 0.8, used);
      out.blockers.push(words
        ? `The places in ${named(words.i)} (${listOf(col(words.i).filter(Boolean), 3)}) are not US states or US counties. For now Ryagram makes films of US states (like Ohio or OH) and US counties (like Harris County, with a column of states).`
        : 'No column of places was found. Ryagram needs a column of US states (like Ohio or OH) or US counties (like Harris County, with a column of states).');
    }
    if (place) used.push(place.i);
    const stateIndex = geography === 'us_counties' && stateCol && stateCol.i !== place.i ? stateCol.i : null;
    if (stateIndex != null) used.push(stateIndex);
    // numbers: every other column that is mostly numbers, at most 8; the first is shown unless the person chooses another
    out.numbers = kinds.filter(k => !used.includes(k.i) && k.number >= 0.8 && k.i < MAX_COLS).map(k => k.i).slice(0, MAX_VALUES);
    if (!out.numbers.length) out.blockers.push('No column of numbers was found beside the places and years. Ryagram needs a column of numbers to colour the places by.');
    const value = out.numbers.includes(opts.value) ? opts.value : out.numbers[0];
    out.chosen = value == null ? null : value;
    if (used.some(i => i >= MAX_COLS)) out.blockers.push(`Ryagram reads the first ${MAX_COLS} columns. Move the place, year and number columns to the left and choose the file again.`);
    // a county code says its own state; a county name needs a state column, or the one state the person chooses
    const fixedState = geography === 'us_counties' && stateIndex == null
      ? (place.fips5 >= 0.8 ? (() => { const ss = [...new Set(col(place.i).filter(isCountyFips).map(v => FIPS[v.slice(0, 2)][0]))]; return ss.length === 1 ? ss[0] : ''; })() : (NAME[opts.state] ? opts.state : ''))
      : '';
    if (geography === 'us_counties' && stateIndex == null && !fixedState) {
      if (place.fips5 >= 0.8) out.blockers.push('These county codes are in more than one state. Add a column with each county\u2019s state (like OH) and choose the file again.');
      else { out.needState = true; out.blockers.push('County names need their state. Choose the state below, or add a column of states to the file.'); }
    }
    out.geography = geography;
    if (out.blockers.length) return out;

    // the rows: what is used, what is left out and why, row numbers as a spreadsheet shows them (the header is row 1)
    const blankRows = [], badNum = [], badPlace = [], badPeriod = [], dup = [], seen = new Set(), places = new Map(), periods = new Set();
    let lo = Infinity, hi = -Infinity;
    body.forEach((r, k) => {
      const at = lineOf(k), p = clean(r[place.i]), t = clean(r[period.i]), raw = clean(r[value]);
      const placeOk = geography === 'us_states' ? !!stateOf(p) : geography === 'us_counties' && place.fips5 >= 0.8 ? isCountyFips(p) : !!p && (stateIndex == null || !!stateOf(r[stateIndex]));
      if (!placeOk) { badPlace.push([at, p || '(empty)']); return; }
      if (!(cadence === 'monthly' ? isMonth(t) : isYear(t))) { badPeriod.push([at, t || '(empty)']); return; }
      const key = geography === 'us_states' ? stateOf(p) : stateIndex == null ? p.toLowerCase() : `${p.toLowerCase()}|${stateOf(r[stateIndex])}`;
      if (seen.has(`${key}|${t}`)) { dup.push(at); return; }
      seen.add(`${key}|${t}`);
      const n = num(raw);
      if (n === null) blankRows.push(at); else if (Number.isNaN(n)) { badNum.push([at, raw]); }
      else { lo = Math.min(lo, n); hi = Math.max(hi, n); }
      const shown = geography === 'us_states' ? NAME[stateOf(p)] : stateIndex == null ? p : `${p}, ${stateOf(r[stateIndex])}`;
      places.set(key, shown); periods.add(t);
      out.table.push([shown, t, n === null || Number.isNaN(n) ? '' : String(n)]);
    });
    if (!out.table.length) { out.blockers.push('None of the rows could be read as a place, a year and a number. Check the file against the example above.'); return out; }
    const ps = [...periods].sort();
    out.places = { count: places.size, kind: geography === 'us_states' ? 'states' : 'counties' };
    out.periods = { first: ps[0], last: ps[ps.length - 1], count: ps.length, cadence };

    const stateWord = geography === 'us_states' ? plural(places.size, 'US state', 'US states')
      : `${plural(places.size, 'US county', 'US counties')}${fixedState ? ` in ${NAME[fixedState]}` : ''}`;
    out.found.push(`Places: ${stateWord}, from the column ${named(place.i)}${stateIndex != null ? `, with their states from ${named(stateIndex)}` : ''}.`);
    out.found.push(cadence === 'monthly' ? `Months: ${ps[0]} to ${ps[ps.length - 1]}, ${plural(ps.length, 'month', 'months')}, from the column ${named(period.i)}.`
      : `Years: ${ps[0]} to ${ps[ps.length - 1]}, ${plural(ps.length, 'year', 'years')}, from the column ${named(period.i)}.`);
    out.found.push(Number.isFinite(lo) ? `Numbers: ${named(value)}, from ${lo.toLocaleString('en-US')} to ${hi.toLocaleString('en-US')}.` : `Numbers: ${named(value)}, with no number in any row.`);
    out.found.push(`Rows: ${plural(body.length, 'row', 'rows')} under the header, ${out.table.length.toLocaleString('en-US')} used.`);
    const others = out.numbers.filter(i => i !== value);
    if (others.length) out.found.push(`Other columns of numbers: ${others.map(named).join(', ')}. Choose below which one the film shows.`);

    if (badPlace.length) out.problems.push(`${plural(badPlace.length, 'row is', 'rows are')} left out because the place is not a US ${geography === 'us_states' ? 'state' : 'county with its state'}: ${listOf(badPlace.map(x => x[1]), 4)} (${rowsSaid(badPlace.map(x => x[0]))}).`);
    if (badPeriod.length) out.problems.push(`${plural(badPeriod.length, 'row is', 'rows are')} left out because the ${cadence === 'monthly' ? 'month' : 'year'} does not read as one: ${listOf(badPeriod.map(x => x[1]), 4)} (${rowsSaid(badPeriod.map(x => x[0]))}).`);
    if (dup.length) out.problems.push(`${plural(dup.length, 'row repeats', 'rows repeat')} a place and ${cadence === 'monthly' ? 'month' : 'year'} already in the file, so only the first is used (${rowsSaid(dup)}).`);
    if (badNum.length) out.problems.push(`${plural(badNum.length, 'row has', 'rows have')} something in ${named(value)} that is not a number: ${listOf(badNum.map(x => x[1]), 4)} (${rowsSaid(badNum.map(x => x[0]))}). The film shows no number there.`);
    if (blankRows.length) out.problems.push(`${plural(blankRows.length, 'row has', 'rows have')} no number in ${named(value)} (${rowsSaid(blankRows)}). The film shows no number there.`);
    const perPlace = new Map();
    for (const [p, t] of out.table) perPlace.set(p, (perPlace.get(p) || 0) + 1);
    const short = [...perPlace].filter(([, n]) => n < ps.length).map(([p]) => p);
    if (short.length) out.problems.push(`${plural(short.length, 'place does', 'places do')} not have every ${cadence === 'monthly' ? 'month' : 'year'}: ${listOf(short, 4)}. Those ${cadence === 'monthly' ? 'months' : 'years'} show no number for them.`);
    if (ps.length === 1) out.problems.push(`There is only one ${cadence === 'monthly' ? 'month' : 'year'}, so the film is a single picture that does not change.`);
    if (geography === 'us_counties') out.problems.push('County names are matched to the map when Ryagram reads your file. Any it cannot find are listed on the next screen, and show no colour.');

    const mapping = { place_index: place.i, period_index: period.i, value_indexes: [value], banded_index: value, geography, cadence, measure_names: { [String(value)]: header[value].slice(0, 80) } };
    if (stateIndex != null) mapping.state_index = stateIndex;
    else if (fixedState) mapping.state = fixedState;
    out.mapping = mapping;
    out.ok = true;
    return out;
  }

  // What the page read, as a CSV the person can keep: one row per place and period, the number as read (empty where there was none).
  function tableCsv(result, header = ['Place', 'Period', 'Value']) {
    const q = v => (/[",\r\n]/.test(v) ? `"${String(v).replace(/"/g, '""')}"` : String(v));
    return [header, ...(result && result.table || [])].map(r => r.map(q).join(',')).join('\r\n') + '\r\n';
  }

  window.ryagramCsvRead = { parse, read, num, stateOf, tableCsv, FIPS, MAX_COLS };
})();
