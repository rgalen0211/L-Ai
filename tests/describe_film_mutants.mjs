// Must-fail faults for the Describe-your-film matcher (tests/describe-film.test.mjs). Run ALONE, on a clean committed tree: node tests/describe_film_mutants.mjs
// Each fault is planted in one file (matched with CRLF read as LF, written back in the file's own line ending), the test file is run, and the file is put back byte for byte.
// A fault counts as CAUGHT only when the run fails AND the named test is among the failures (a crash or an unrelated failure is "ran badly", not a catch).
// The baseline (no fault) must pass first. Nothing here touches the network.
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';

const root = path.resolve(new URL('..', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const P = f => path.join(root, f);
const D = 'assets/app-describe.js', B = 'assets/app-builder.js', L = 'assets/app-library.js', HTML = 'app/index.html', AU = 'assets/app-auth.js';

const MUTANTS = [
  ['switch always on', D, "featureOn('describeFilm') === true", "featureOn('describeFilm') !== undefined", 'OFF unless'],
  ['no synonym for murder', D, "    murder: ['homicide', 'death'], murders", "    murders", 'murder is matched'],
  ['a match that misses the place is hidden', D, "      scored.push({", "      if (!place.ok) continue;\n      scored.push({", 'a match that does not fit the place'],
  ['silent swap: closest becomes a match', D, "    let closest = [];", "    if (!scored.length && list.length) scored.push({ dataset: list[0], matched: [], fits: true, notCovered: [], score: 0 });\n    let closest = [];", "Ryan's test case"],
  ['closest loses its label', D, "note: 'It is not the same thing.'", "note: ''", "Ryan's test case"],
  ['closest ignores the place', D, "closest = list.filter(d => placeFit(d, ask.place).ok && yearFit", "closest = list.filter(d => yearFit", "Ryan's test case"],
  ['years quietly clipped (no start note)', D, "    if (ok && f && a && f < a) notes.push(`Starts in ${a}, after your first year.`);\n", "", 'years outside the data'],
  ['years outside the data still fit', D, "if (f && b && f > b) { ok = false;", "if (f && b && f > b) {", 'years outside the data'],
  ['fitting matches not first', D, "(y.fits - x.fits) || ", "", 'fitting matches come before'],
  ['per-dot pace said to be built', D, "'Seconds per dot is not built yet. We offer seconds per year.'", "'Done.'", "what Ryan's sentence asks"],
  ['dot value not read', D, "if (dot) out.dotValue", "if (false) out.dotValue", "what Ryan's sentence asks"],
  ['numbers count as topic words', D, " && !/^\\d+$/.test(w)", "", "Ryan's test case"],  // '1 dot = 20' would match 'per 1,000' in a title
  ['state data passes a county pick', D, "if (LEVELS.indexOf(lv) < LEVELS.indexOf(place))", "if (LEVELS.indexOf(lv) < LEVELS.indexOf(place) - 1)", 'a match that does not fit the place'],
  ['county read as state', D, "if (/county|counties/.test(g)) return 'county';\n", "", 'place levels'],
  ['city accepted from the address', D, "k === q.get('place') && !OFF_PLACES.includes(k)", "k === q.get('place') && k !== 'world'", 'the address'],
  ['bad dataset id reaches the builder', D, "/^[a-z0-9_]{1,64}$/.test(q.get('ds') || '')", "!!q.get('ds')", 'the address'],
  ['text not cut to 300', D, "String(q.get('q') || '').slice(0, 300)", "String(q.get('q') || '')", 'the address'],
  ['years not kept inside the data', D, "const start = a.from && y.from && +a.from < y.from ? String(y.from) :", "const start =", 'Use this data: the years'],
  ['state pick not said on the Review', D, "const where = a.place !== 'country' ?", "const where = false ?", 'Use this data: the years'],
  ['city not greyed', D, "...(OFF_PLACES.includes(k) ? { disabled: true } : {}), onchange: () => { state.hidden = k === 'country'; } }", "...(k === 'world' ? { disabled: true } : {}), onchange: () => { state.hidden = k === 'country'; } }", 'the form'],
  ['AI button for everyone', D, "aiInvited().then(ok => { if (ok) ai", "aiInvited().then(ok => { if (true) ai", 'the form'],
  ['tutorial still the front door', D, "h('a', { href: '#/build', class: 'describe-learn' }, 'Learn how (tutorial)')", "h('a', { href: '#/build', class: 'describe-learn' }, 'Start the tutorial')", 'the form'],
  ['not-covered list dropped from cards', D, "m.notCovered.length ? h('ul'", "false ? h('ul'", 'the results: why'],
  ['a non-fitting match as the main button', D, "class: `button ${m.fits ? 'primary' : 'secondary'}`", "class: 'button primary'", 'the results: why'],
  ['the plain no reworded', D, "class: 'describe-none' }, \"Ryagram doesn't have this data yet.\"", "class: 'describe-none' }, 'No results.'", "the results for Ryan's sentence"],
  ['closest is a main button', D, "h('a', { class: 'button secondary', href: href('use', a, c.dataset.id)", "h('a', { class: 'button primary', href: href('use', a, c.dataset.id)", "the results for Ryan's sentence"],
  ['gone dataset swapped for the first', D, "const d = catalog.find(x => x.id === a.ds);", "const d = catalog.find(x => x.id === a.ds) || catalog[0];", 'Use this data: the builder'],
  ['AI loud under real matches', D, "'Not what you meant? ', aiPlain ? [aiPlain, ' · '] : null,", "'Not what you meant? ', aiLink ? [aiLink, ' · '] : null,", 'under real matches'],
  ['route without the switch', L, "builderOn() && describeOn() && (m = window.ryagramDescribe.parse(hash))", "builderOn() && (m = window.ryagramDescribe.parse(hash))", 'wiring'],
  ['builder ignores opts.from', B, "if (from) { try { await applyStart(from.start); s.step = STEPS.length - 1;", "if (false) { try { await applyStart(from.start); s.step = STEPS.length - 1;", 'wiring'],
  ['Start card opens the old form', L, "id: 'first-film', href: '#/build' }, 'Describe your film')", "id: 'first-film', href: window.ryagramDescribe.HASH }, 'Describe your film')", 'wiring'],
  ['own data open with uploads off', L, "ownDataHref: describeOn() && uploadsOn() ? OWN_DATA : null", "ownDataHref: describeOn() ? OWN_DATA : null", 'Use my own data opens only where uploads are'],
  ['own data route without the uploads switch', L, "builderOn() && describeOn() && uploadsOn() && hash === OWN_DATA", "builderOn() && describeOn() && hash === OWN_DATA", 'Use my own data opens only where uploads are'],
  ['own data lands off the upload', L, "#/v/${version.id}?section=advanced&from=own`", "#/v/${version.id}`", 'Use my own data opens only where uploads are'],
  ['own-data marker kept in the address', L, "        try { history.replaceState(null, '', location.hash.replace(/&from=own(?=&|$)/, '')); } catch { /* the address keeps the marker; the page is the same */ }\n", "", 'the own-data landing'],
  ['own-data lead for everyone', L, "if (uploads && /[?&]from=own(?:&|$)/.test(location.hash)) {", "if (uploads) {", 'the own-data landing'],
  ['router refuses the marker', L, "(?:\\\\?section=[a-z0-9_-]+(?:&from=own)?)?$`", "(?:\\\\?section=[a-z0-9_-]+)?$`", 'the own-data landing'],
  ['script after the library', HTML, "<script src=\"/assets/app-describe.js?v=20261206ds5\"></script>\n<script src=\"/assets/app-upload-preview.js?v=20261206ds1\"></script>\n<script src=\"/assets/app-library.js?v=20261206do3\"></script>", "<script src=\"/assets/app-upload-preview.js?v=20261206ds1\"></script>\n<script src=\"/assets/app-library.js?v=20261206do3\"></script>\n<script src=\"/assets/app-describe.js?v=20261206ds5\"></script>", 'wiring'],
  ['start: a dataset is the main button with nothing typed', D, "return cardFor(d, gaps([...p.notes, ...y.notes]), false);", "return cardFor(d, gaps([...p.notes, ...y.notes]), true);", 'start screen, nothing typed'],
  ['start: no gaps when nothing typed', D, "return cardFor(d, gaps([...p.notes, ...y.notes]), false);", "return cardFor(d, null, false);", 'start screen, nothing typed'],
  ['start: typing does not filter', D, "text.addEventListener('input', () => { a.text = String(text.value || '').slice(0, 300); draw(); });", "text.addEventListener('input', () => {});", 'start screen: typing'],
  ['start: no-match plain no reworded', D, "h('p', { class: 'describe-none', role: 'status' }, \"Ryagram doesn't have this data yet.\")", "h('p', { class: 'describe-none', role: 'status' }, 'No results.')", 'start screen: typing'],
  ['start: AI for everyone on no-match', D, "        ctx.aiInvited && h('p', { class: 'form-note' }, h('a', { class: 'button primary describe-ai', href: '#/start' }", "        true && h('p', { class: 'form-note' }, h('a', { class: 'button primary describe-ai', href: '#/start' }", 'start screen: typing'],
  ['start: Use hands nothing', D, "try { await ctx.onUse(d, { ...a }); }", "try { /* nothing */ }", 'start screen: Use this data'],
  ['start: own-data button with nowhere to go', D, "    const own = ctx.ownDataHref\n", "    const own = true\n", 'start screen: Use my own data'],
  ['card: shown again after Not now', D, "const cardState = () => { const s = store(), k = cardKey(); try { const v = s && k && s.getItem(k); return v === 'done' || v === 'dismissed' ? v : ''; } catch { return ''; } };", "const cardState = () => '';", 'the welcome card'],
  ['card: Not now not remembered', D, "onclick: () => { setCard('dismissed'); card.hidden = true;", "onclick: () => { card.hidden = true;", 'the welcome card'],
  ['card: any value written', D, "if (s && k && (v === 'done' || v === 'dismissed')) s.setItem(k, v);", "if (s && k) s.setItem(k, v);", 'the welcome card'],
  ['card: one key for every account', D, "return /^[A-Za-z0-9_-]{1,64}$/.test(id) ? `${CARD_KEY}:${id}` : ''; };", "return CARD_KEY; };", 'the welcome card is kept PER ACCOUNT'],
  ['card: any account id taken', D, "return /^[A-Za-z0-9_-]{1,64}$/.test(id) ? `${CARD_KEY}:${id}` : ''; };", "return id ? `${CARD_KEY}:${id}` : ''; };", 'the welcome card is kept PER ACCOUNT'],
  ['card: kept with nobody signed in', D, "if (s && k && (v === 'done' || v === 'dismissed')) s.setItem(k, v);", "if (s && (v === 'done' || v === 'dismissed')) s.setItem(k || CARD_KEY, v);", 'the welcome card is kept PER ACCOUNT'],
  ['auth: who is signed in never set', AU, "      window.ryagramApp.userId = session?.user && typeof session.user.id === 'string' ? session.user.id : '';", "", 'app-auth sets who is signed in'],
  ['auth: the last account kept after sign-out', AU, "session?.user && typeof session.user.id === 'string' ? session.user.id : '';", "session?.user && typeof session.user.id === 'string' ? session.user.id : window.ryagramApp.userId;", 'app-auth sets who is signed in'],
  ['card: broken storage throws', D, "const store = () => { try { return window.localStorage || null; } catch { return null; } };", "const store = () => window.localStorage;", 'the welcome card'],
  ['builder: start screen ignores the switch', B, "const describeStart = !sample && !opts.ready && !from && describeOn();", "const describeStart = !sample && !opts.ready && !from;", 'builder wiring'],
  ['builder: tutorial never finished', B, "        if (sample && window.ryagramTutorialCard) window.ryagramTutorialCard.set('done');", "", 'builder wiring'],
  ['library: ready-made films without the route', L, "        else if (builderOn() && describeOn() && hash === '#/build/ready') view = await builderUi().builderView(onStop, { ready: true });", "        else if (false) view = null;", 'builder wiring'],
  ['globe can be picked', D, "const OFF_PLACES = ['world', 'city'];", "const OFF_PLACES = ['city'];", 'WHERE has The world'],
  ['globe missing', D, "[['world', 'The world (3D globe), coming soon'], ", "[", 'WHERE has The world'],
  ['globe without coming soon', D, "'The world (3D globe), coming soon'", "'The world (3D globe)'", 'WHERE has The world'],
  ['start screen invited check throws', L, 'aiInvited: describeOn() && startOn() ? await connectAllowed(data).catch(() => false) : false,', 'aiInvited: describeOn() && startOn() ? await connectAllowed(data) : false,', 'the start screen and Describe your film never throw'],
  ['describe invited check throws', L, 'aiInvited: async () => (startOn() ? connectAllowed(data).catch(() => false) : false)', 'aiInvited: async () => (startOn() ? connectAllowed(data) : false)', 'the start screen and Describe your film never throw'],
  ['text years ignored', D, "  function match(catalog, ask) {\n    ask = withTextYears(ask);\n", "  function match(catalog, ask) {\n", 'years written in the description'],
  ['text years ignored by the film', D, "  function startFor(d, a) {\n    a = withTextYears(a);\n", "  function startFor(d, a) {\n", 'years written in the description'],
  ['text years beat the boxes', D, "return { ...a, from: a.from || t.from, to: a.to || t.to };", "return { ...a, from: t.from || a.from, to: t.to || a.to };", 'years written in the description'],
  ['backwards range taken', D, "if (m) return +m[1] <= +m[2] ? ", "if (m) return true ? ", 'years written in the description'],
  ['end before start kept', D, "if (to && (!out.from || +to >= +out.from)) out.to = to;", "if (to) out.to = to;", 'years written in the description'],
  ['after read as inclusive', D, "m[1] === 'after' ? +m[2] + 1 : m[2]", "m[2]", 'years written in the description'],
  ['before read as inclusive', D, "m[1] === 'before' ? +m[2] - 1 : m[2]", "m[2]", 'years written in the description'],
  ['adjust: Top N on every film', B, "const bars = first.view === 'bars', years = yearsIn(report);", "const bars = true, years = yearsIn(report);", 'adjust: a map film'],
  ['adjust: pace not written', B, "change(c => { c.hold_seconds = v; }); say(v); });", "say(v); });", 'adjust: Pace writes'],
  ['adjust: pace not clamped', B, "const v = clampTo(pace.value, PACE.min, PACE.max, PACE.step);", "const v = Number(pace.value);", 'adjust: Pace writes'],
  ['adjust: top N not clamped', B, "const v = clampTo(top.value, TOP.min, TOP.max, 0);", "const v = Number(top.value);", 'adjust: a bar race'],
  ['adjust: other settings dropped', B, "c.settings = { ...(c.settings || {}), top_n: v };", "c.settings = { top_n: v };", 'adjust: a bar race'],
  ['adjust: pace on monthly data', B, "    if (years) {\n      const pace", "    if (true) {\n      const pace", 'adjust: a hand edit'],
  ['adjust: film length ignores the pace', B, "Math.round(years * v)", "Math.round(years)", 'adjust: Pace writes'],
  ['adjust: hand edit lost', B, "adjustBlock(h, r, () => { try { return JSON.parse(story.value); } catch { return null; } },", "adjustBlock(h, r, () => JSON.parse(JSON.stringify(compiled.story)),", 'adjust: on the Review'],
  ['adjust: in the sample', B, "sample ? '' : adjustBlock(h, r,", "adjustBlock(h, r,", 'adjust: on the Review'],
  ['adjust: read before the story is filled', B, "            story.value = JSON.stringify(compiled.story, null, 2);      // first: the adjust block reads it\n", "", 'adjust: on the Review'],
  ['why-it-matched dropped', D, "matched: hits.map(t => t.word)", "matched: []", 'a plain description'],
];

const readKeep = f => { const b = fs.readFileSync(P(f)); return { b, crlf: b.includes('\r\n'), t: b.toString('utf8').replace(/\r\n/g, '\n') }; };
const run = () => {
  const r = spawnSync(process.execPath, ['--test', 'tests/describe-film.test.mjs', 'tests/describe-adjust.test.mjs'], { cwd: root, encoding: 'utf8', env: { ...process.env, HTTP_PROXY: 'http://127.0.0.1:9', HTTPS_PROXY: 'http://127.0.0.1:9', NO_PROXY: '127.0.0.1,localhost' }, timeout: 120000 });
  const out = (r.stdout || '') + (r.stderr || '');
  const failed = [...out.matchAll(/^✖ (.+?) \(\d/gm)].map(m => m[1]);
  return { code: r.status, failed, pass: /^ℹ pass (\d+)/m.exec(out)?.[1], fail: /^ℹ fail (\d+)/m.exec(out)?.[1] };
};

const base = run();
if (base.code !== 0) { console.log(`REFUSING: the baseline does not pass (rc ${base.code}, fail ${base.fail}): ${base.failed.join(' | ')}`); process.exit(2); }
console.log(`baseline: pass ${base.pass}, fail ${base.fail}`);

let caught = 0, ranBadly = 0;
for (const [name, file, from, to, want] of MUTANTS) {
  const keep = readKeep(file);
  const n = keep.t.split(from).length - 1;
  if (n !== 1) { console.log(`RAN BADLY  ${name}: the pattern is found ${n} times in ${file}`); ranBadly++; continue; }
  const t = keep.t.replace(from, to);
  try {
    fs.writeFileSync(P(file), keep.crlf ? t.replace(/\n/g, '\r\n') : t);
    const r = run();
    const hit = r.code !== 0 && r.failed.some(x => x.startsWith(want));
    if (hit) { caught++; console.log(`CAUGHT     ${name} (by ${want})`); }
    else if (r.code !== 0) { ranBadly++; console.log(`RAN BADLY  ${name}: failed, but not ${want}: ${r.failed.join(' | ')}`); }
    else console.log(`MISSED     ${name}`);
  } finally { fs.writeFileSync(P(file), keep.b); }
  if (!fs.readFileSync(P(file)).equals(keep.b)) { console.log(`STOP: ${file} was not put back`); process.exit(3); }
}
console.log(`${caught} of ${MUTANTS.length} caught${ranBadly ? `, ${ranBadly} ran badly` : ''}`);
process.exit(caught === MUTANTS.length ? 0 : 1);
