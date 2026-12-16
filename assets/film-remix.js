// "See your county" on a public film page (NEXT-WEB 131, growth plan #1). A viewer of a film made from PUBLIC data picks a state and county and sees a local version
// right here, free, in the browser, with no account; the normal "make the final film" path (sign-in, credits) comes after. Off until ryagramConfig.seeYourCounty is true.
//
// The privacy gate is in eligible(): a film made from a customer's own uploaded data NEVER gets the button, whatever else the page says. A remix carries only the film's
// public reference and the chosen place (buildSpec, a whitelist); it never reads the source film's values. The places file is a fixed public file next to the page
// (/film/remix/<places>.json, the page names it, the code builds the address), same origin only. Every value goes in as text, never as HTML.
(() => {
  const REF = /^[a-z0-9-]{1,40}$/;
  const FIPS2 = /^\d{2}$/, FIPS3 = /^\d{3}$/;

  // true only for a film made from public data, on a page that says it can be remixed, with the flag on
  function eligible(page, cfg) {
    try {
      if (!cfg || cfg.seeYourCounty !== true) return false;
      if (!page || typeof page !== 'object') return false;
      const s = page.summary || {};
      if (s.uploaded_data !== false) return false;                          // missing or true: not public. Only an explicit false passes
      const r = page.remix;
      if (!r || r.version !== 1 || r.public !== true || r.kind !== 'county') return false;
      if (!REF.test(r.film_ref || '') || !REF.test(r.places || '')) return false;
      return true;
    } catch { return false; }
  }

  // The whole of a remix request: the film's public reference and the chosen place. Built from named fields only, so nothing else on the page can ride along.
  function buildSpec(page, place) {
    const r = (page && page.remix) || {};
    if (!REF.test(r.film_ref || '') || !place || !FIPS2.test(place.state_fips || '') || !FIPS3.test(place.county_fips || '')) return null;
    return { v: 1, film_ref: r.film_ref, state_fips: place.state_fips, county_fips: place.county_fips };
  }

  // The preview in the page: the chosen county's public series drawn as bars growing with the years. A stand-in for the engine's scene bundle (contract: a bundle per place).
  function frame(ctx, w, h, data, years, i) {
    ctx.fillStyle = '#14141a'; ctx.fillRect(0, 0, w, h);
    const max = Math.max(1, ...data), pad = 28, bw = (w - pad * 2) / data.length;
    ctx.fillStyle = '#3ec8a8';
    for (let k = 0; k <= i; k++) { const bh = (data[k] / max) * (h - pad * 2 - 24); ctx.fillRect(pad + k * bw + 1, h - pad - bh, Math.max(1, bw - 2), bh); }
    ctx.fillStyle = '#f2f2ee'; ctx.font = '600 20px system-ui,sans-serif'; ctx.textAlign = 'left'; ctx.fillText(String(years[i]), pad, 30);
    ctx.textAlign = 'right'; ctx.fillText(String(data[i]), w - pad, 30);
  }

  // ---- REAL PUBLIC DATA, ONE STATE AT A TIME (GEO 12-06, Ryan's 11:50 line; Ryagram tools/county_pack.py builds the files) -----------------------------------
  // A places file with per_state: true lists the states only; picking one loads /film/remix/<places>/<xx>.json (the county series AND outlines for that state),
  // so a phone never loads 3,000 counties. A year the source does not publish is null: drawn as a gap, never 0, never filled. Numbers say their label (Observed)
  // and the source line is on the page, in text, under the picture.
  const STATE_FILE = /^[a-z]{2}\.json$/, AREA = /^\d{5}$/;
  const isCount = v => v === null || (typeof v === 'number' && isFinite(v) && v >= 0);

  function stateUrl(places, file) {
    return REF.test(places || '') && STATE_FILE.test(file || '') ? `/film/remix/${places}/${file}` : null;
  }

  // a state file the page will draw from: the named fields, series of the right length, counts or gaps only, every lit member has an outline
  function packOk(pack, years) {
    try {
      if (!pack || !Array.isArray(pack.areas) || !pack.shapes || typeof pack.shapes !== 'object' || !Array.isArray(years)) return false;
      if (!Array.isArray(pack.state_pop) || pack.state_pop.length !== years.length || !pack.state_pop.every(isCount)) return false;
      return pack.areas.every(a => AREA.test(a.id || '') && typeof a.name === 'string' && Array.isArray(a.pop) && a.pop.length === years.length && a.pop.every(isCount)
        && Array.isArray(a.members) && a.members.length > 0 && a.members.every(m => Array.isArray(pack.shapes[m])));
    } catch { return false; }
  }

  // the chosen place as the page draws it: a county area, or the whole state ('000')
  function placeOf(pack, countyFips) {
    if (countyFips === '000') return { id: `${pack.state}000`, name: pack.name, members: Object.keys(pack.shapes), pop: pack.state_pop, whole: true };
    return pack.areas.find(a => a.id === `${pack.state}${countyFips}`) || null;
  }

  const shortName = n => String(n).replace(/,\s*[A-Z]{2}$/, '');
  const num = v => (v === null || v === undefined ? 'not published' : Math.round(v).toLocaleString('en-US'));

  // the words under the picture: first and last published year, the label, never a number the file does not hold
  function lineFor(place, years, measure, label) {
    const pub = place.pop.map((v, i) => [years[i], v]).filter(([, v]) => v !== null);
    if (!pub.length) return `${place.name}: no published ${measure.label.toLowerCase()} figure.`;
    const [y0, v0] = pub[0], [y1, v1] = pub[pub.length - 1];
    const shared = !place.whole && place.members.length > 1 ? ' The source publishes one figure for this whole area, so all of it is lit.' : '';
    return `${place.name}: ${measure.label.toLowerCase()} ${num(v1)} ${measure.unit} in ${y1}, ${num(v0)} in ${y0} (${label}).${shared}`;
  }

  // the picture: the state's outlines with the chosen place lit, and its line growing year by year to index i (a null year leaves a gap)
  function countyFrame(ctx, w, h, pack, place, years, i, measure) {
    const tall = h > w, f = tall ? 2 : 1;                                       // a phone shows the tall picture at about half size: twice the type
    ctx.fillStyle = '#14141a'; ctx.fillRect(0, 0, w, h);
    const mapBox = tall ? [24, 170, w - 48, h * 0.5 - 190] : [24, 64, w * 0.46 - 24, h - 96];
    const chartBox = tall ? [200, h * 0.5 + 40, w - 230, h * 0.5 - 130] : [w * 0.5 + 110, 72, w * 0.5 - 142, h - 136];
    const lit = new Set(place.members), fix = pack.usps === 'AK' ? (x => (x > 0 ? x - 360 : x)) : (x => x);
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    for (const rings of Object.values(pack.shapes)) for (const r of rings) for (const [x, y] of r) { const X = fix(x); x0 = Math.min(x0, X); x1 = Math.max(x1, X); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
    const k = Math.cos(((y0 + y1) / 2) * Math.PI / 180), s = Math.min(mapBox[2] / Math.max(1e-6, (x1 - x0) * k), mapBox[3] / Math.max(1e-6, y1 - y0));
    const ox = mapBox[0] + (mapBox[2] - (x1 - x0) * k * s) / 2, oy = mapBox[1] + (mapBox[3] - (y1 - y0) * s) / 2;
    const P = ([x, y]) => [ox + (fix(x) - x0) * k * s, oy + (y1 - y) * s];
    for (const pass of [false, true]) for (const [f, rings] of Object.entries(pack.shapes)) {
      if (lit.has(f) !== pass) continue;
      ctx.beginPath();
      for (const r of rings) r.forEach((pt, j) => { const [X, Y] = P(pt); if (j) ctx.lineTo(X, Y); else ctx.moveTo(X, Y); });
      ctx.fillStyle = pass ? '#f28c28' : '#2e2e38'; ctx.fill(); ctx.strokeStyle = pass ? '#ffd9b0' : '#14141a'; ctx.lineWidth = 1; ctx.stroke();
    }
    const vals = place.pop.filter(v => v !== null), max = Math.max(1, ...vals), min = Math.min(...vals, max), lo = Math.max(0, min - (max - min) * 0.1);
    const [cx, cy, cw, ch] = chartBox, X = j => cx + (j / Math.max(1, years.length - 1)) * cw, Y = v => cy + ch - ((v - lo) / Math.max(1, max - lo)) * ch;
    ctx.strokeStyle = '#55555f'; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(cx, cy + ch); ctx.lineTo(cx + cw, cy + ch); ctx.stroke();
    ctx.strokeStyle = '#f28c28'; ctx.lineWidth = 3; ctx.beginPath();
    let pen = false;
    for (let j = 0; j <= i; j++) { const v = place.pop[j]; if (v === null) { pen = false; continue; } if (pen) ctx.lineTo(X(j), Y(v)); else ctx.moveTo(X(j), Y(v)); pen = true; }
    ctx.stroke();
    ctx.fillStyle = '#b8b8c0'; ctx.font = `400 ${18 * f}px system-ui,sans-serif`; ctx.textAlign = 'left';
    ctx.fillText(String(years[0]), cx, cy + ch + 24 * f); ctx.textAlign = 'right'; ctx.fillText(String(years[years.length - 1]), cx + cw, cy + ch + 24 * f);
    ctx.textAlign = 'right'; ctx.fillText(num(max), cx - 8, cy + 6 * f); ctx.fillText(num(lo), cx - 8, cy + ch);       // the scale, said: the line does not start at zero
    const value = `${years[i]}: ${num(place.pop[i])}`;
    ctx.fillStyle = '#f2f2ee'; ctx.textAlign = 'left';
    ctx.font = `700 ${26 * f}px system-ui,sans-serif`;
    const room = tall ? w - 48 : w - 72 - ctx.measureText(value).width;                // a long name (Prince William, Manassas + Manassas Park) shrinks to fit, never overlaps
    let size = 26 * f;
    while (size > 12 && ctx.measureText(shortName(place.name)).width > room) { size -= 2; ctx.font = `700 ${size}px system-ui,sans-serif`; }
    ctx.fillText(shortName(place.name), 24, 40 * f);
    ctx.font = `700 ${26 * f}px system-ui,sans-serif`;
    if (tall) ctx.fillText(value, 24, 40 * f + 34 * f); else { ctx.textAlign = 'right'; ctx.fillText(value, w - 24, 40 * f); }
    ctx.fillStyle = '#b8b8c0'; ctx.font = `400 ${16 * f}px system-ui,sans-serif`; ctx.textAlign = 'right';
    ctx.fillText(`${measure.label} (${measure.unit})`, w - 24, tall ? h * 0.5 + 8 : 60 + 0);
  }

  // ---- GEO ZOOM MODE 1, COMPARE (GEO 12-15, Ryan's line): the chosen county beside its state and the nation, from the film's OWN files, in the browser -----------
  // No new data and nothing off this site: the county and state figures are the state file's own (the film's label, e.g. Observed); the nation is the sum of the
  // state figures of EVERY state file the film's places index lists (Calculated), and a year any state leaves out has no nation figure (never a partial sum).
  // The total is named by what it covers (e.g. "The 50 states and DC"), never "United States". The words are new: DRAFT FOR RYAN'S YES (CMP below).
  // Behind its own switch zoomCompare, exactly true only (a film page has no account, so 'account' means off); local checks only: ?zoomcompare on localhost (film.js).
  const CMP = {
    open: 'Compare with the state and the nation',
    stop: 'Stop comparing',
    loading: n => `Adding up the ${n} state figures from this film's own files.`,
    heading: (county, st) => `Compare: ${county}, ${st}`,
    year: 'Year',
    share: 'Share of the state',
    change: (a, b) => `Change, ${a} to ${b}`,
    nation: (n, dc) => `The ${n} states${dc ? ' and DC' : ''}`,
    notIn: 'Puerto Rico and the other territories are not in this film\'s files, so they are not in this total.',
    method: label => `The county and state figures are the source's own (${label}). The nation is the state figures added up, and the share and the change are worked out from them (Calculated).`,
    noFigure: 'no figure',
    failed: 'The state figures could not all be loaded just now, so there is no comparison. Try again in a minute.',
    chart: y => `Change since ${y}, percent`,
    on: (county, st, nation) => `Comparing ${county}, ${st} with the state and ${nation.charAt(0).toLowerCase()}${nation.slice(1)}.`,
  };
  const compareOn = cfg => !!cfg && cfg.zoomCompare === true;

  // the nation, year by year: the sum of every state's own figure, or null for a year any state leaves out (or a state file that is missing)
  function nationSeries(packs, n) {
    return Array.from({ length: n }, (_, i) => (packs.length && packs.every(p => p && Array.isArray(p.state_pop) && typeof p.state_pop[i] === 'number')
      ? packs.reduce((a, p) => a + p.state_pop[i], 0) : null));
  }
  const nationName = states => CMP.nation(states.filter(s => s.state !== '11').length, states.some(s => s.state === '11'));
  // the rows the table shows: the first year, every year ending in 0, and the last year (56 rows would not fit a phone)
  const tableYears = years => years.map((y, i) => [y, i]).filter(([y, i]) => i === 0 || i === years.length - 1 || y % 10 === 0).map(([, i]) => i);
  const pct = (a, b) => `${b >= a ? '+' : ''}${(100 * (b - a) / a).toFixed(1)}%`;
  const shareOf = (part, whole) => (typeof part === 'number' && typeof whole === 'number' && whole > 0 ? `${(100 * part / whole).toFixed(1)}%` : CMP.noFigure);
  // the change is said between the first and the last year where the county, the state and the nation ALL have a figure, so the three are over the same years
  function commonSpan(series) {
    const ok = i => series.every(v => typeof v[i] === 'number' && v[i] > 0);
    let a = -1, b = -1;
    for (let i = 0; i < series[0].length; i++) if (ok(i)) { if (a < 0) a = i; b = i; }
    return a < 0 || a === b ? null : [a, b];
  }
  function compareRows(place, statePop, nation, years) {
    const rows = tableYears(years).map(i => ({ year: years[i], county: place.pop[i], state: statePop[i], nation: nation[i], share: shareOf(place.pop[i], statePop[i]) }));
    const span = commonSpan([place.pop, statePop, nation]);
    const change = span && { from: years[span[0]], to: years[span[1]], county: pct(place.pop[span[0]], place.pop[span[1]]), state: pct(statePop[span[0]], statePop[span[1]]), nation: pct(nation[span[0]], nation[span[1]]) };
    return { rows, change, span };
  }

  // the picture, re-centred: the map zooms in on the county (its neighbours around it for context), and the chart puts the county, the state and the nation on ONE
  // scale, the change since the first common year in percent, growing year by year to index i
  const CMP_COLOURS = ['#f28c28', '#8fb6ea', '#d8d8de'];
  function compareFrame(ctx, w, h, pack, place, years, lines, names, span, i) {
    const tall = h > w, f = tall ? 2 : 1;
    ctx.fillStyle = '#14141a'; ctx.fillRect(0, 0, w, h);
    const mapBox = tall ? [24, 120, w - 48, h * 0.45 - 130] : [24, 64, w * 0.42 - 24, h - 96];
    const chartBox = tall ? [150, h * 0.45 + 190, w - 180, h * 0.55 - 280] : [w * 0.5 + 90, 150, w * 0.5 - 120, h - 190];
    const lit = new Set(place.members), fix = pack.usps === 'AK' ? (x => (x > 0 ? x - 360 : x)) : (x => x);
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    for (const m of place.members) for (const r of pack.shapes[m] || []) for (const [x, y] of r) { const X = fix(x); x0 = Math.min(x0, X); x1 = Math.max(x1, X); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
    const cxm = (x0 + x1) / 2, cym = (y0 + y1) / 2, half = Math.max(x1 - x0, y1 - y0, 0.05) * 1.6;      // the county about a third of the box: its neighbours show around it
    x0 = cxm - half; x1 = cxm + half; y0 = cym - half; y1 = cym + half;
    const k = Math.cos(cym * Math.PI / 180), s = Math.min(mapBox[2] / Math.max(1e-6, (x1 - x0) * k), mapBox[3] / Math.max(1e-6, y1 - y0));
    const ox = mapBox[0] + (mapBox[2] - (x1 - x0) * k * s) / 2, oy = mapBox[1] + (mapBox[3] - (y1 - y0) * s) / 2;
    const P = ([x, y]) => [ox + (fix(x) - x0) * k * s, oy + (y1 - y) * s];
    ctx.save(); ctx.beginPath(); ctx.rect(mapBox[0], mapBox[1], mapBox[2], mapBox[3]); ctx.clip();
    for (const pass of [false, true]) for (const [id, rings] of Object.entries(pack.shapes)) {
      if (lit.has(id) !== pass) continue;
      ctx.beginPath();
      for (const r of rings) r.forEach((pt, j) => { const [X, Y] = P(pt); if (j) ctx.lineTo(X, Y); else ctx.moveTo(X, Y); });
      ctx.fillStyle = pass ? '#f28c28' : '#2e2e38'; ctx.fill(); ctx.strokeStyle = pass ? '#ffd9b0' : '#14141a'; ctx.lineWidth = 1; ctx.stroke();
    }
    ctx.restore();
    ctx.fillStyle = '#f2f2ee'; ctx.textAlign = 'left'; ctx.font = `700 ${24 * f}px system-ui,sans-serif`;
    let size = 24 * f; const head = CMP.heading(shortName(place.name), pack.name);
    while (size > 12 && ctx.measureText(head).width > w - 48) { size -= 2; ctx.font = `700 ${size}px system-ui,sans-serif`; }
    ctx.fillText(head, 24, 40 * f);
    if (!span) return;
    const [a, b] = span, idx = lines.map(v => v.map((x, j) => (j >= a && j <= b && typeof x === 'number' ? 100 * (x - v[a]) / v[a] : null)));
    const all = idx.flat().filter(v => v !== null), hi = Math.max(0, ...all), lo = Math.min(0, ...all), room = Math.max(1, hi - lo);
    const [cx, cy, cw, ch] = chartBox, X = j => cx + ((j - a) / Math.max(1, b - a)) * cw, Y = v => cy + ch - ((v - lo) / room) * ch;
    ctx.strokeStyle = '#55555f'; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(cx, Y(0)); ctx.lineTo(cx + cw, Y(0)); ctx.stroke();     // 0%: no change
    idx.forEach((v, n) => {
      ctx.strokeStyle = CMP_COLOURS[n]; ctx.lineWidth = n ? 2 : 3; ctx.beginPath();
      let pen = false;
      for (let j = a; j <= Math.min(i, b); j++) { if (v[j] === null) { pen = false; continue; } if (pen) ctx.lineTo(X(j), Y(v[j])); else ctx.moveTo(X(j), Y(v[j])); pen = true; }
      ctx.stroke();
    });
    ctx.font = `400 ${16 * f}px system-ui,sans-serif`; ctx.fillStyle = '#b8b8c0';
    ctx.textAlign = 'left'; ctx.fillText(String(years[a]), cx, cy + ch + 24 * f);
    ctx.textAlign = 'right'; ctx.fillText(String(years[b]), cx + cw, cy + ch + 24 * f);
    const said = v => `${v >= 0 ? '+' : ''}${Math.round(v)}%`;
    if (hi > 0) ctx.fillText(said(hi), cx - 8, cy + 6 * f); if (lo < 0) ctx.fillText(said(lo), cx - 8, cy + ch); ctx.fillText('0%', cx - 8, Y(0) + 6 * f);      // 0% is said once, never twice on one line
    ctx.textAlign = 'left'; ctx.fillText(CMP.chart(years[a]), cx, cy - 84 * f);
    names.forEach((nm, n) => {                                                        // the key: one row per line, its colour and its whole name (shrunk to fit, never cut)
      const ly = cy - (60 - 20 * n) * f;
      ctx.fillStyle = CMP_COLOURS[n]; ctx.fillRect(cx, ly - 8 * f, 16 * f, 4 * f);
      ctx.fillStyle = '#f2f2ee';
      let sz = 14 * f; ctx.font = `400 ${sz}px system-ui,sans-serif`;
      while (sz > 9 && ctx.measureText(nm).width > cw - 24 * f) { sz -= 1; ctx.font = `400 ${sz}px system-ui,sans-serif`; }
      ctx.fillText(nm, cx + 22 * f, ly);
    });
  }

  function section(page, deps) {
    const { h, cta, funnel, fetchJson } = deps;
    const cmpOn = deps.compare === true;
    const state = { opened: false, places: null, shown: null, cmp: false, packs: null };
    const err = h('p', { class: 'film-remix-error', role: 'alert', hidden: true });
    const stateSel = h('select', { id: 'remix-state', 'aria-label': 'Your state', disabled: true }, h('option', { value: '' }, 'Choose your state'));
    const countySel = h('select', { id: 'remix-county', 'aria-label': 'Your county', disabled: true }, h('option', { value: '' }, 'Choose your county'));
    const go = h('button', { type: 'button', class: 'button primary', id: 'remix-go', disabled: true }, 'See it');
    const canvas = h('canvas', { id: 'remix-canvas', width: '960', height: '400', 'aria-hidden': 'true', hidden: true });
    const live = h('p', { class: 'film-meta', id: 'remix-live', role: 'status' });
    const src = h('p', { class: 'film-meta', id: 'remix-source', hidden: true });                  // per-state data: the source line, in text, under the picture
    const left = h('p', { class: 'film-meta', id: 'remix-left', hidden: true });                   // per-state data: places the source publishes that are not listed, and why
    const cmpBtn = h('button', { type: 'button', class: 'button secondary', id: 'remix-compare', 'aria-expanded': 'false', hidden: true }, CMP.open);
    const cmpBox = h('div', { class: 'film-remix-compare', id: 'remix-compare-box', hidden: true });
    const final = h('div', { class: 'film-remix-final', hidden: true },
      h('p', {}, 'Like it? Make the full film for your county. That needs an account and uses credits.'),
      h('a', { class: 'button primary', id: 'remix-final', href: cta }, 'Make the final film'));
    const picker = h('div', { class: 'film-remix-picker', hidden: true },
      h('label', {}, 'State ', stateSel), h('label', {}, 'County ', countySel), left, go, err, canvas, live, src, cmpOn ? cmpBtn : null, cmpOn ? cmpBox : null, final);      // switch off: the page is as before
    const open = h('button', { type: 'button', class: 'button secondary', id: 'remix-open', 'aria-expanded': 'false' }, 'See this for your county?');
    const fail = text => { err.textContent = text; err.hidden = false; };
    const endCompare = () => { state.cmp = false; cmpBox.hidden = true; cmpBox.replaceChildren(); cmpBtn.textContent = CMP.open; cmpBtn.setAttribute('aria-expanded', 'false'); };
    // one animation at a time: a new pick, or compare on or off, stops the old one
    const animate = (n, draw) => {
      const still = typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
      const run = state.run = {};
      let i = still ? n - 1 : 0;
      const tick = () => { if (state.run !== run) return; draw(i); if (i < n - 1) { i++; setTimeout(tick, 70); } };
      tick();
    };
    // every state file the index lists, each checked like the one the viewer picked; null if any fails (then there is no nation total)
    async function allPacks() {
      if (state.packs) return state.packs;
      const list = state.places.states, years = state.places.years;
      try {
        const packs = await Promise.all(list.map(async e => {
          if (state.pack && state.pack.state === e.state) return state.pack;
          const url = stateUrl(page.remix.places, e.file);
          const p = url && await fetchJson(url);
          if (!p || !packOk(p, years) || p.state !== e.state) throw new Error('shape');
          return p;
        }));
        state.packs = packs;
        return packs;
      } catch { return null; }
    }

    open.addEventListener('click', async () => {
      picker.hidden = !picker.hidden; open.setAttribute('aria-expanded', String(!picker.hidden));
      if (state.opened || picker.hidden) return;
      state.opened = true;
      if (funnel) funnel.filmEvent('remix_click');
      try {
        const data = await fetchJson(`/film/remix/${page.remix.places}.json`);
        if (!data || !Array.isArray(data.states)) throw new Error('shape');
        state.places = data;
        if (data.per_state === true) {
          if (!Array.isArray(data.years) || !data.measure || typeof data.label !== 'string' || typeof data.source_line !== 'string') throw new Error('shape');
          for (const s of data.states) if (FIPS2.test(s.state || '') && STATE_FILE.test(s.file || '') && s.name) stateSel.append(h('option', { value: s.state }, s.name));
        } else
        for (const s of data.states) if (FIPS2.test(s.fips || '') && s.name) stateSel.append(h('option', { value: s.fips }, s.name));
        stateSel.disabled = false;
      } catch { fail('The list of places could not be loaded just now. Try again in a minute.'); }
    });
    stateSel.addEventListener('change', async () => {
      countySel.replaceChildren(h('option', { value: '' }, 'Choose your county')); go.disabled = true;
      endCompare(); cmpBtn.hidden = true; state.shown = null;
      if (state.places?.per_state === true) {
        countySel.disabled = true; left.hidden = true; err.hidden = true; state.pack = null;
        const entry = state.places.states.find(x => x.state === stateSel.value), url = entry && stateUrl(page.remix.places, entry.file);
        if (!url) return;
        const want = stateSel.value;
        try {
          const pack = await fetchJson(url);
          if (stateSel.value !== want) return;                                     // the viewer moved on while it loaded
          if (!packOk(pack, state.places.years) || pack.state !== want) throw new Error('shape');
          state.pack = pack;
          countySel.append(h('option', { value: '000' }, `The whole state (${pack.name})`));
          for (const a of pack.areas) countySel.append(h('option', { value: a.id.slice(2) }, shortName(a.name)));
          if (Array.isArray(pack.left_out) && pack.left_out.length) {
            left.textContent = `Not in the list: ${pack.left_out.map(x => `${shortName(x.name)} (${x.why})`).join('; ')}.`;
            left.hidden = false;
          }
          countySel.disabled = false;
        } catch { fail('That state could not be loaded just now. Try again in a minute.'); }
        return;
      }
      const s = (state.places?.states || []).find(x => x.fips === stateSel.value);
      for (const c of s ? s.counties : []) if (FIPS3.test(c.fips || '') && c.name) countySel.append(h('option', { value: c.fips }, c.name));
      countySel.disabled = !s;
    });
    countySel.addEventListener('change', () => { go.disabled = !countySel.value; });
    const sizeCanvas = () => {
      const narrow = (canvas.parentNode && canvas.parentNode.clientWidth) ? canvas.parentNode.clientWidth < 600 : false;
      canvas.width = narrow ? 720 : 960; canvas.height = narrow ? 900 : 440;
    };
    function showPlace() {
      const { pack, place, years } = state.shown;
      live.textContent = lineFor(place, years, state.places.measure, state.places.label);
      src.textContent = state.places.source_line; src.hidden = false;
      const ctx = canvas.getContext && canvas.getContext('2d');
      if (!ctx) return;
      sizeCanvas();
      animate(years.length, i => countyFrame(ctx, canvas.width, canvas.height, pack, place, years, i, state.places.measure));
    }
    cmpBtn.addEventListener('click', async () => {
      err.hidden = true;
      const shown = state.shown;
      if (!shown || !cmpOn) return;
      if (state.cmp) { endCompare(); showPlace(); return; }
      live.textContent = CMP.loading(state.places.states.length);
      const packs = await allPacks();
      if (state.shown !== shown) return;                                           // the viewer picked another place while the states loaded
      if (!packs) { fail(CMP.failed); live.textContent = lineFor(shown.place, shown.years, state.places.measure, state.places.label); return; }
      const { pack, place, years } = shown, nation = nationSeries(packs, years.length), nName = nationName(state.places.states);
      const { rows, change, span } = compareRows(place, pack.state_pop, nation, years);
      const cName = shortName(place.name), th = (t, scope = 'col') => h('th', { scope }, t), cell = v => h('td', {}, typeof v === 'number' ? num(v) : CMP.noFigure);
      const table = h('table', { class: 'film-remix-table', id: 'remix-compare-table' },
        h('thead', {}, h('tr', {}, th(CMP.year), th(cName), th(pack.name), th(nName), th(CMP.share))),
        h('tbody', {}, rows.map(r => h('tr', {}, th(String(r.year), 'row'), cell(r.county), cell(r.state), cell(r.nation), h('td', {}, r.share))),
          change ? h('tr', { id: 'remix-compare-change' }, th(CMP.change(change.from, change.to), 'row'), h('td', {}, change.county), h('td', {}, change.state), h('td', {}, change.nation), h('td', {}, '')) : null));
      cmpBox.replaceChildren(
        h('h3', { id: 'remix-compare-head', tabindex: '-1' }, CMP.heading(cName, pack.name)),
        h('div', { class: 'film-remix-table-wrap', tabindex: '0', role: 'region', 'aria-labelledby': 'remix-compare-head' }, table),
        h('p', { class: 'film-meta', id: 'remix-compare-method' }, CMP.method(state.places.label)),
        h('p', { class: 'film-meta', id: 'remix-compare-notin' }, CMP.notIn));
      cmpBox.hidden = false; state.cmp = true;
      cmpBtn.textContent = CMP.stop; cmpBtn.setAttribute('aria-expanded', 'true');
      live.textContent = CMP.on(cName, pack.name, nName);
      const ctx = canvas.getContext && canvas.getContext('2d');
      if (!ctx) return;
      sizeCanvas();
      animate(years.length, i => compareFrame(ctx, canvas.width, canvas.height, pack, place, years, [place.pop, pack.state_pop, nation], [cName, pack.name, nName], span, i));
    });
    go.addEventListener('click', () => {
      err.hidden = true;
      if (state.places?.per_state === true) {
        const pack = state.pack, place = pack && placeOf(pack, countySel.value), years = state.places.years;
        const spec = place && buildSpec(page, { state_fips: pack.state, county_fips: countySel.value });
        if (!spec || !place) { fail('That place is not in the list.'); return; }
        if (funnel) funnel.filmEvent('preview_created');
        canvas.hidden = false; final.hidden = false;
        endCompare();
        state.shown = { pack, place, years };
        cmpBtn.hidden = !(cmpOn && !place.whole);                                  // compare is for a county; the whole state has nothing under it to set beside
        showPlace();
        return;
      }
      const s = (state.places?.states || []).find(x => x.fips === stateSel.value), c = s && s.counties.find(x => x.fips === countySel.value);
      const spec = c && buildSpec(page, { state_fips: s.fips, county_fips: c.fips });
      const data = c && Array.isArray(c.series) && c.series.length && c.series.every(n => typeof n === 'number' && isFinite(n)) ? c.series : null;
      const years = state.places.years;
      if (!spec || !data || !Array.isArray(years) || years.length !== data.length) { fail('That place is not in the list.'); return; }
      if (funnel) funnel.filmEvent('preview_created');
      canvas.hidden = false; final.hidden = false;
      const ctx = canvas.getContext && canvas.getContext('2d');
      const note = state.places.practice ? ' (practice numbers, to show how this works; not real data)' : '';
      live.textContent = `${c.name}, ${s.name}: ${state.places.measure?.label || 'value'} reached ${data[data.length - 1]} ${state.places.measure?.unit || ''} by ${years[years.length - 1]}.${note}`;
      if (!ctx) return;
      const still = typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
      let i = still ? data.length - 1 : 0;
      const tick = () => { frame(ctx, canvas.width, canvas.height, data, years, i); if (i < data.length - 1) { i++; setTimeout(tick, 90); } };
      tick();
    });
    return h('section', { class: 'film-section film-remix', id: 'remix', 'aria-labelledby': 'remix-title' },
      h('h2', { id: 'remix-title' }, 'See your county'),
      h('p', {}, 'This film was made from public data, so you can see a version for where you live. It is free, it runs right here in your browser, and you do not need an account.'),
      open, picker);
  }

  window.ryagramFilmRemix = { eligible, buildSpec, section, frame, stateUrl, packOk, placeOf, lineFor, countyFrame,
    compareOn, nationSeries, nationName, tableYears, compareRows, compareFrame, CMP };
})();
