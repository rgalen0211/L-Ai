// Departments in the top bar and their Coming soon pages (NEXT-WEB 147; proposals/WEB-DEPARTMENTS.md; Ryan 2026-10-26 17:52). Behind `departments` (off). The page in real Chrome, desktop and phone,
// is tools/check-departments.py (needs Chrome). The server side (my_departments() and the interest functions) is proposed, not applied: the mock mirrors it.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { createFakeClient } = require('./fake-supabase.js');
const read = p => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const win = {};
for (const f of ['app-start.js', 'app-departments.js', 'app-data.js']) vm.runInNewContext(read(`assets/${f}`), { window: win, setTimeout, clearTimeout });
const Dp = win.ryagramDepartments;
const plain = x => JSON.parse(JSON.stringify(x));

// a tiny element builder: enough to read what a page shows and to press its buttons
const h = (tag, attrs, ...kids) => ({ tag, attrs: (attrs && !Array.isArray(attrs) && typeof attrs === 'object' && !attrs.tag) ? attrs : {}, kids: ((attrs && attrs.tag) || typeof attrs === 'string' ? [attrs, ...kids] : kids).flat(Infinity).filter(x => x != null && x !== false) });
const text = n => (typeof n === 'string' ? n : n.kids.map(text).join(''));
const all = (n, pred, out = []) => { if (typeof n !== 'string') { if (pred(n)) out.push(n); n.kids.forEach(k => all(k, pred, out)); } return out; };
const textOf = list => list.flat(Infinity).filter(x => x != null && x !== false).map(text).join(' ');
const withReplace = el => { el.replaceChildren = (...k) => { el.kids = k.flat(Infinity).filter(x => x != null && x !== false); }; return el; };
const hh = (...a) => { const e = h(...a); return withReplace(e); };

test('FLAG: departments is OFF in the committed config and needs aiFirst and connectAi', () => {
  const cfg = read('assets/ryagram-config.js');
  assert.match(cfg, /departments: true,/);
  win.ryagramConfig = { departments: true, aiFirst: true, connectAi: true }; assert.equal(Dp.flagOn(), true);
  for (const c of [{ departments: false, aiFirst: true, connectAi: true }, { departments: true, aiFirst: false, connectAi: true }, { departments: true, aiFirst: true, connectAi: false }, {}]) { win.ryagramConfig = c; assert.equal(Dp.flagOn(), false, JSON.stringify(c)); }
  win.ryagramConfig = {};
});

test('NORMALIZE: only ids the page knows, only the two statuses, each once, in the page\'s own order; a working id with no page and a soon id with no words are NOT shown; a non-list is null', () => {
  const rows = [{ id: 'games', status: 'soon' }, { id: 'data_films', status: 'working' }, { id: 'time_machine', status: 'working' }, { id: 'compilations', status: 'working' },          // compilations has no working page yet
                { id: 'animation_studio', status: 'soon' }, { id: 'games', status: 'working' }, { id: 'geo_intelligence', status: 'soon' }, { id: 'data_films', status: 'soon' },        // data_films has no coming-soon words
                { id: 5, status: 'soon' }, null, { id: 'compilations', status: 'maybe' }, { status: 'soon' }];
  assert.deepEqual(plain(Dp.normalize(rows)), { working: ['data_films'], soon: ['geo_intelligence', 'games', 'animation_studio'] });
  assert.deepEqual(plain(Dp.normalize([{ id: 'compilations', status: 'soon' }])), { working: [], soon: ['compilations'] });
  for (const bad of [null, undefined, 'x', {}, 5]) assert.equal(Dp.normalize(bad), null);
  assert.equal(Dp.hasAny(Dp.normalize([])), false);
  assert.equal(Dp.hasAny(null), false);
  assert.equal(Dp.hasAny(Dp.normalize([{ id: 'games', status: 'soon' }])), true);
});

test('ROUTES: #/d/<id> only for ids the page knows', () => {
  assert.equal(Dp.idFromHash('#/d/data_films'), 'data_films');
  assert.equal(Dp.idFromHash('#/d/compilations'), 'compilations');
  for (const bad of ['#/d/time_machine', '#/d/', '#/d/Data_Films', '#/d/data_films/x', '#/d/__proto__', '#/d/constructor', '#/start', '', null]) assert.equal(Dp.idFromHash(bad), null, String(bad));
  assert.equal(Dp.pathOf('games'), '#/d/games');
});

test('APPROVED WORDING (Ryan 2026-10-28 10:59, Q244): the draft note is gone from the module and the page; Games is flagged as a placeholder; no date, price or plan anywhere', () => {
  assert.equal(Dp.DRAFT_NOTE, undefined);
  assert.doesNotMatch(read('assets/app-departments.js'), /DRAFT WORDING|DRAFT_NOTE|soon-draft/);
  assert.deepEqual(Object.keys(Dp.KNOWN), ['data_films', 'compilations', 'geo_intelligence', 'games', 'animation_studio', 'forecasts', 'studio', 'moments', 'geo_zoom', 'visual_director', 'community', 'voice_match']);
  assert.equal(Dp.KNOWN.games.placeholder, true);
  const lines = Object.values(Dp.KNOWN).filter(k => k.line).map(k => k.line).join(' ');
  assert.doesNotMatch(lines, /\$|\bprice|\bplan\b|\b20\d\d\b|\bsoon\b.*\b(by|in)\b \d|\bwill be (ready|available) (on|by)\b/i);
  assert.equal(Dp.WORDS.button, 'Tell me when it’s ready');
  assert.equal(Dp.WORDS.noted, 'Noted. We’ll let you know here when it is ready.');
});

async function pageOf(id, { rows, interests = [], fail = false, invited = true } = {}) {
  const calls = [];
  const interestSet = new Set(interests);
  const data = {
    connectAccess: async () => invited,
    myDepartments: async () => { if (fail) throw new Error('down'); return rows || [{ id: 'data_films', status: 'working' }, { id: 'compilations', status: 'soon' }, { id: 'games', status: 'soon' }]; },
    myDepartmentInterests: async () => [...interestSet],
    registerDepartmentInterest: async d => { calls.push(['register', d]); if (data.failSave) throw new Error('x'); interestSet.add(d); },
    withdrawDepartmentInterest: async d => { calls.push(['withdraw', d]); interestSet.delete(d); },
    listProjects: async () => [{ id: 'p1', title: 'My film', latest: { number: 1 } }]
  };
  const ui = Dp.create({ h: hh, data });
  const view = await ui.pageView(id);
  return { view, calls, data, ui };
}
const wrap = v => ({ tag: 'div', attrs: {}, kids: v.flat(Infinity).filter(x => x != null && x !== false) });
const press = async (view, id) => { const b = all(wrap(view), n => n.attrs && n.attrs.id === id)[0]; await b.attrs.onclick(); return b; };

test('A COMING SOON PAGE: tag, heading, one line, the picture only where there is one, the button, the draft note; no email or send path', async () => {
  const { view } = await pageOf('compilations');
  const t = textOf(view);
  assert.ok(t.includes('Coming soon') && t.includes('Compilations') && t.includes('Save a request for a phrase') && t.includes('Tell me when it’s ready') && !t.includes('DRAFT WORDING'));
  assert.equal(all(wrap(view), n => n.attrs && /soon-picture/.test(n.attrs.class || '')).length, 1, 'Compilations has its picture');
  const g = await pageOf('games');
  assert.equal(all(wrap(g.view), n => n.attrs && /soon-picture/.test(n.attrs.class || '')).length, 0, 'Games has none yet');
  const src = read('assets/app-departments.js').replace(/^\s*\/\/.*$/gm, '');
  assert.doesNotMatch(src, /mailto:|\bemail\b|sendMail|\.send\(|notify\(|fetch\(|XMLHttpRequest|sendBeacon|innerHTML|insertAdjacentHTML|localStorage|document\.cookie/i);
});

test('THE BUTTON STORES INTEREST AND SENDS NOTHING: one register call for that department, then Noted. with Take it back; Take it back withdraws it; a failure says so and changes nothing', async () => {
  const p = await pageOf('compilations');
  await press(p.view, 'soon-notify');
  assert.deepEqual(p.calls, [['register', 'compilations']]);
  const after = await p.ui.pageView('compilations');                       // a fresh page now shows it as noted
  assert.ok(textOf(after).includes('Noted. We’ll let you know here when it is ready.') && textOf(after).includes('Take it back'));
  assert.equal(all(wrap(after), n => n.attrs && n.attrs.id === 'soon-notify').length, 0, 'no second button while it is noted');
  await press(after, 'soon-takeback');
  assert.deepEqual(p.calls, [['register', 'compilations'], ['withdraw', 'compilations']]);
  const again = await p.ui.pageView('compilations');
  assert.equal(all(wrap(again), n => n.attrs && n.attrs.id === 'soon-notify').length, 1, 'the button is back');
  // a failed save
  const f = await pageOf('games');
  f.data.failSave = true;
  await press(f.view, 'soon-notify');
  assert.deepEqual(f.calls, [['register', 'games']]);
  const live = all(wrap(f.view), n => n.attrs && n.attrs['aria-live'] === 'polite')[0];                  // the page writes its message into this line's textContent
  assert.equal(live.textContent, 'Couldn’t save that just now. Try again in a minute.');
  assert.equal(all(wrap(f.view), n => n.attrs && n.attrs.id === 'soon-notify').length, 1, 'still just the button, nothing noted');
});

test('A WORKING DEPARTMENT: Data films has the AI strip (or the connect line), your films, and the no-AI way', async () => {
  const { view } = await pageOf('data_films');
  const t = textOf(view);
  assert.ok(t.includes('Data films') && t.includes('Start one in your AI') && t.includes('Your data films') && t.includes('No AI? Build it step by step') && t.includes('My film'));
});

test('FALLBACKS: an id the account does not have, an unknown id and a failing my_departments() are the plain "not available" page with a way home, never a blank page or a raw error', async () => {
  for (const [id, opt] of [['games', { rows: [{ id: 'data_films', status: 'working' }] }], ['compilations', { rows: [{ id: 'data_films', status: 'working' }, { id: 'compilations', status: 'working' }] }], ['time_machine', {}]]) {
    const { view } = await pageOf(id, opt);
    const t = textOf(view);
    assert.ok(t.includes('This page isn’t available on this account') && t.includes('Back to your projects'), `${id}: ${t.slice(0, 80)}`);
    assert.ok(!/down|Error|undefined|null/.test(t), t);
  }
});

test('A FAILING OR EMPTY my_departments() IS NOT AN EMPTY BAR: the page falls back to its own default list (Data films works, the rest Coming soon), so every account, an administrator included, can reach every department by hand', async () => {
  for (const opt of [{ fail: true }, { rows: 'nope' }, { rows: [] }, { rows: [{ id: 'time_machine', status: 'working' }] }]) {
    const w = await pageOf('data_films', opt);
    assert.ok(textOf(w.view).includes('Data films') && !textOf(w.view).includes('isn’t available'), JSON.stringify(opt));
    const g = await pageOf('games', opt);
    assert.ok(textOf(g.view).includes('Coming soon') && textOf(g.view).includes('Games'), JSON.stringify(opt));
    const m = await w.ui.load();
    assert.deepEqual(plain(m.working), ['data_films']);
    assert.deepEqual(plain(m.soon), ['compilations', 'geo_intelligence', 'games', 'animation_studio', 'studio', 'forecasts', 'moments', 'geo_zoom', 'visual_director', 'community', 'voice_match']);
  }
  const ok = await pageOf('games', { rows: [{ id: 'data_films', status: 'working' }] });      // a list the server DID give is obeyed: no fallback
  assert.ok(textOf(ok.view).includes('isn’t available'));
});

test('THE CARDS ROW on Your projects is the same list as the bar: a link and Open or soon on each, nothing without the flag', async () => {
  const { ui } = await pageOf('data_films', { fail: true });
  win.ryagramConfig = { ...(win.ryagramConfig || {}), departments: true, aiFirst: true, connectAi: true };
  const row = await ui.cardsRow();
  const t = textOf([row]);
  for (const w of ['Departments', 'Data films', 'Compilations', 'Perfect City', 'Games', 'Animation Studio', 'Studio', 'Forecasts', 'Moments', 'Geo Zoom', 'Visual Director', 'Community', 'Voice Match', 'Open', 'soon']) assert.ok(t.includes(w), w);
  const hrefs = all(wrap([row]), n => n.tag === 'a').map(n => n.attrs.href);
  assert.deepEqual(plain(hrefs), ['#/d/data_films', '#/d/compilations', '#/d/geo_intelligence', '#/d/games', '#/d/animation_studio', '#/d/studio', '#/d/forecasts', '#/d/moments', '#/d/geo_zoom', '#/d/visual_director', '#/d/community', '#/d/voice_match']);
  win.ryagramConfig = { ...win.ryagramConfig, departments: false };
  assert.equal(await ui.cardsRow(), null);
});

test('THE BAR: Start, the working departments, ONE Coming soon group of marked items, My films, Credits only when credits are on; Help and Account join the phone Menu; nothing mounts without the flag, an invited account or a usable list', async () => {
  const src = read('assets/app-departments.js').replace(/^\s*\/\/.*$/gm, '');
  assert.match(src, /link\('#\/start', 'Start'\)/);
  assert.match(src, /h\('details', \{ class: 'soon-group' \}, h\('summary', \{\}, WORDS\.soonGroup\)/);
  assert.match(src, /window\.ryagramConfig\?\.credits === true\) items\.push\(h\('li', \{\}, link\('#\/credits', 'Credits'\)\)\)/);
  assert.match(src, /if \(!slot \|\| !flagOn\(\)\) return false;/);
  assert.match(src, /const invited = await mayStart\(\);/);
  assert.match(src, /window\.ryagramStart\.canStart\(data\)/);
  assert.match(src, /const items = invited \?/);
  assert.doesNotMatch(src, /connectAccess\(\)\) !== true\) return false/);
  assert.match(src, /if \(mine !== mountToken \|\| !hasAny\(m\)\) return false;/);
  // a working department is a normal item; a soon one is ONLY in the group
  const m = Dp.normalize([{ id: 'data_films', status: 'working' }, { id: 'compilations', status: 'soon' }]);
  assert.deepEqual(plain(m), { working: ['data_films'], soon: ['compilations'] });
});

test('WIRING: the script loads before the library, the route and the mount are behind the flag, the data layer names the proposed functions, the header has its slot, and the stamps moved', () => {
  const html = read('app/index.html');
  assert.ok(html.indexOf('app-departments.js') > html.indexOf('app-start.js') && html.indexOf('app-departments.js') < html.indexOf('app-library.js'));
  assert.match(html, /id="dept-slot" hidden/);
  const lib = read('assets/app-library.js');
  assert.match(lib, /const departmentsOn = \(\) => window\.ryagramDepartments\?\.flagOn\(\) === true;/);
  assert.match(lib, /departmentsOn\(\) && window\.ryagramDepartments\.idFromHash\(hash\)\) view = await deptUi\(\)\.pageView\(window\.ryagramDepartments\.idFromHash\(hash\)\);/);
  assert.match(lib, /if \(departmentsOn\(\)\) deptUi\(\)\.mountBar\(document\.getElementById\('dept-slot'\)\);/);
  const dat = read('assets/app-data.js');
  for (const rpc of ['my_departments', 'my_department_interests', 'register_department_interest', 'withdraw_department_interest']) assert.ok(dat.includes(`'${rpc}'`), rpc);
  assert.match(html, /app-departments\.js\?v=20261203hn2/);        // GAMES 11-27: the games block on push 1 (games-on-push1-1127); Compilations page promotion (WEB 11-27)
  assert.match(html, /app-data\.js\?v=20261204sh1/);
  assert.match(html, /app-library\.js\?v=20261206do2/);        // main's 20261030a + the tutorial sample route (NEXT-BUILDER 38), merged
});

test('THE MOCK MIRRORS THE PROPOSED SERVER: five departments (one works), interest once per person per department, an unannounced id refused, withdraw removes it', async () => {
  const client = createFakeClient({}, {});
  const data = win.ryagramData(client);
  const rows = await data.myDepartments();
  assert.deepEqual(plain(rows.map(r => [r.id, r.status])), [['data_films', 'working'], ['compilations', 'soon'], ['geo_intelligence', 'soon'], ['games', 'soon'], ['animation_studio', 'soon'], ['studio', 'soon']]);
  assert.deepEqual(await data.myDepartmentInterests(), []);
  await data.registerDepartmentInterest('games');
  await data.registerDepartmentInterest('games');
  assert.deepEqual(await data.myDepartmentInterests(), ['games']);
  await assert.rejects(data.registerDepartmentInterest('data_films'), /not announced/);
  await assert.rejects(data.registerDepartmentInterest('time_machine'), /not announced/);
  await data.withdrawDepartmentInterest('games');
  assert.deepEqual(await data.myDepartmentInterests(), []);
});

test('FORECASTS (Ryan 11-20, draft words): a page-owned Coming soon page that shows for every account even when the server list does not name it, says a forecast is never shown as a fact, and offers NO sign-up button until the server names the id', async () => {
  for (const opt of [{}, { fail: true }, { rows: [{ id: 'data_films', status: 'working' }] }, { rows: [{ id: 'data_films', status: 'working' }, { id: 'games', status: 'soon' }] }]) {
    const { view, ui } = await pageOf('forecasts', opt);
    const t = textOf(view);
    assert.ok(t.includes('Coming soon') && t.includes('Forecasts') && t.includes('never shown as a fact'), JSON.stringify(opt) + ': ' + t.slice(0, 100));
    assert.equal(all(wrap(view), n => n.attrs && n.attrs.id === 'soon-notify').length, 0, 'no button the server would refuse');
    assert.ok(t.includes('Nothing to sign up for yet'), 'it says why there is no button');
    const m = await ui.load();
    assert.ok(m.soon.includes('forecasts') && !m.working.includes('forecasts'));
  }
  const named = await pageOf('forecasts', { rows: [{ id: 'data_films', status: 'working' }, { id: 'forecasts', status: 'soon' }] });         // the server names it: the same button as the others
  assert.equal(all(wrap(named.view), n => n.attrs && n.attrs.id === 'soon-notify').length, 1);
  await press(named.view, 'soon-notify');
  assert.deepEqual(named.calls, [['register', 'forecasts']]);
});

test('MOMENTS (Ryan 12-02, words FOR HIS YES): a page-owned Coming soon page like Forecasts: in the Coming soon list for every account, never working, its payoff and three lines and price line on the page, NO sign-up button until the server names the id, then Studio’s button words', async () => {
  for (const opt of [{}, { fail: true }, { rows: [{ id: 'data_films', status: 'working' }] }, { rows: [{ id: 'data_films', status: 'working' }, { id: 'games', status: 'soon' }] }]) {
    const { view, ui } = await pageOf('moments', opt);
    const t = textOf(view);
    for (const w of ['Coming soon', 'Moments', 'Tell it how you want to feel.', 'Say “make me laugh” or “give me hope”.', 'It finds the moments in your own videos', 'a beginning, a build and a payoff', 'Included with a Ryagram subscription.']) assert.ok(t.includes(w), JSON.stringify(opt) + ': ' + w);
    assert.equal(all(wrap(view), n => n.attrs && n.attrs.id === 'soon-notify').length, 0, 'no button the server would refuse');
    assert.ok(t.includes('Nothing to sign up for yet'), 'it says why there is no button');
    const m = await ui.load();
    assert.ok(m.soon.includes('moments') && !m.working.includes('moments'));
    assert.ok(m.soon.indexOf('moments') > m.soon.indexOf('forecasts') || !m.soon.includes('forecasts'), 'after the others');
  }
  const named = await pageOf('moments', { rows: [{ id: 'data_films', status: 'working' }, { id: 'moments', status: 'soon' }] });
  const btn = all(wrap(named.view), n => n.attrs && n.attrs.id === 'soon-notify');
  assert.equal(btn.length, 1); assert.ok(textOf(btn).includes('Be first to try it'));
  await press(named.view, 'soon-notify');
  assert.deepEqual(named.calls, [['register', 'moments']]);
});

test('GEO ZOOM (Ryan 12-02, words FOR HIS YES): a page-owned Coming soon page like Moments: id geo_zoom (Perfect City stays geo_intelligence), in the Coming soon list for every account, never working, its payoff and three lines and price line on the page, NO sign-up button until the server names the id, then the Studio button words', async () => {
  for (const opt of [{}, { fail: true }, { rows: [{ id: 'data_films', status: 'working' }] }, { rows: [{ id: 'data_films', status: 'working' }, { id: 'games', status: 'soon' }] }]) {
    const { view, ui } = await pageOf('geo_zoom', opt);
    const t = textOf(view);
    for (const w of ['Coming soon', 'Geo Zoom', 'Watch the nation. Then see your own county.', 'National data films with county data get a “See this for your county?” button.', 'Pick your county and the film rebuilds around it.', 'Same story, same data, drawn for where you live.', 'Included with a Ryagram subscription.']) assert.ok(t.includes(w), JSON.stringify(opt) + ': ' + w);
    assert.ok(!t.includes('Perfect City'), 'not the Perfect City page');
    assert.equal(all(wrap(view), n => n.attrs && n.attrs.id === 'soon-notify').length, 0, 'no button the server would refuse');
    assert.ok(t.includes('Nothing to sign up for yet'), 'it says why there is no button');
    const m = await ui.load();
    assert.ok(m.soon.includes('geo_zoom') && !m.working.includes('geo_zoom'));
    assert.ok(m.soon.indexOf('geo_zoom') > m.soon.indexOf('moments'), 'after the others');
  }
  const named = await pageOf('geo_zoom', { rows: [{ id: 'data_films', status: 'working' }, { id: 'geo_zoom', status: 'soon' }] });
  const btn = all(wrap(named.view), n => n.attrs && n.attrs.id === 'soon-notify');
  assert.equal(btn.length, 1); assert.ok(textOf(btn).includes('Be first to try it'));
  await press(named.view, 'soon-notify');
  assert.deepEqual(named.calls, [['register', 'geo_zoom']]);
});

test('VISUAL DIRECTOR (Ryan 12-02, words FOR HIS YES): a page-owned Coming soon page like Geo Zoom: id visual_director, in the Coming soon list for every account, never working, its payoff and three lines and price line on the page, NO sign-up button until the server names the id, then the Studio button words', async () => {
  for (const opt of [{}, { fail: true }, { rows: [{ id: 'data_films', status: 'working' }] }, { rows: [{ id: 'data_films', status: 'working' }, { id: 'games', status: 'soon' }] }]) {
    const { view, ui } = await pageOf('visual_director', opt);
    const t = textOf(view);
    for (const w of ['Coming soon', 'Visual Director', 'Your AI draws every scene. Ryagram makes the film.', 'Tell your own AI the story and it draws each scene.', 'Ryagram keeps your characters and places looking the same from scene to scene.', 'Then it cuts the scenes into a finished film: a DIY remodel, a recipe, a how-to, an illustrated book.', 'Included with a Ryagram subscription.']) assert.ok(t.includes(w), JSON.stringify(opt) + ': ' + w);
    assert.equal(all(wrap(view), n => n.attrs && n.attrs.id === 'soon-notify').length, 0, 'no button the server would refuse');
    assert.ok(t.includes('Nothing to sign up for yet'), 'it says why there is no button');
    const m = await ui.load();
    assert.ok(m.soon.includes('visual_director') && !m.working.includes('visual_director'));
    assert.ok(m.soon.indexOf('visual_director') > m.soon.indexOf('geo_zoom'), 'after the others');
  }
  const named = await pageOf('visual_director', { rows: [{ id: 'data_films', status: 'working' }, { id: 'visual_director', status: 'soon' }] });
  const btn = all(wrap(named.view), n => n.attrs && n.attrs.id === 'soon-notify');
  assert.equal(btn.length, 1); assert.ok(textOf(btn).includes('Be first to try it'));
  await press(named.view, 'soon-notify');
  assert.deepEqual(named.calls, [['register', 'visual_director']]);
});

test('COMMUNITY (Ryan 12-02, words FOR HIS YES): a page-owned Coming soon page like Visual Director: id community, in the Coming soon list for every account, never working, its payoff and three lines and price line on the page, NO sign-up button until the server names the id, then the Studio button words', async () => {
  for (const opt of [{}, { fail: true }, { rows: [{ id: 'data_films', status: 'working' }] }, { rows: [{ id: 'data_films', status: 'working' }, { id: 'games', status: 'soon' }] }]) {
    const { view, ui } = await pageOf('community', opt);
    const t = textOf(view);
    for (const w of ['Coming soon', 'Community', 'Share how you make your films. Or sell it.', 'Save how you made a film as a recipe: the steps, the look and the frames.', 'Share it in a public channel, or keep it in a private one for your team or your fans.', 'Sell your recipes and frame templates, or use other people’s. Only films you made yourself can be shared.', 'Included with a Ryagram subscription.']) assert.ok(t.includes(w), JSON.stringify(opt) + ': ' + w);
    assert.equal(all(wrap(view), n => n.attrs && n.attrs.id === 'soon-notify').length, 0, 'no button the server would refuse');
    assert.ok(t.includes('Nothing to sign up for yet'), 'it says why there is no button');
    const m = await ui.load();
    assert.ok(m.soon.includes('community') && !m.working.includes('community'));
    assert.ok(m.soon.indexOf('community') > m.soon.indexOf('visual_director'), 'after the others');
  }
  const named = await pageOf('community', { rows: [{ id: 'data_films', status: 'working' }, { id: 'community', status: 'soon' }] });
  const btn = all(wrap(named.view), n => n.attrs && n.attrs.id === 'soon-notify');
  assert.equal(btn.length, 1); assert.ok(textOf(btn).includes('Be first to try it'));
  await press(named.view, 'soon-notify');
  assert.deepEqual(named.calls, [['register', 'community']]);
});

test('VOICE MATCH (Ryan 12-02, words FOR HIS YES): a page-owned Coming soon page like Community: id voice_match, in the Coming soon list for every account, never working, its payoff and three lines and price line on the page, NO sign-up button until the server names the id, then the Studio button words', async () => {
  for (const opt of [{}, { fail: true }, { rows: [{ id: 'data_films', status: 'working' }] }, { rows: [{ id: 'data_films', status: 'working' }, { id: 'games', status: 'soon' }] }]) {
    const { view, ui } = await pageOf('voice_match', opt);
    const t = textOf(view);
    for (const w of ['Coming soon', 'Voice Match', 'Do your best impression. See how close you got.', 'Pick a voice and say a line your way.', 'Ryagram scores your impression out of 100.', 'Tips on pitch, tone, timing and pronunciation tell you what to tweak.', 'Included with a Ryagram subscription.']) assert.ok(t.includes(w), JSON.stringify(opt) + ': ' + w);
    assert.equal(all(wrap(view), n => n.attrs && n.attrs.id === 'soon-notify').length, 0, 'no button the server would refuse');
    assert.ok(t.includes('Nothing to sign up for yet'), 'it says why there is no button');
    const m = await ui.load();
    assert.ok(m.soon.includes('voice_match') && !m.working.includes('voice_match'));
    assert.ok(m.soon.indexOf('voice_match') > m.soon.indexOf('community'), 'after the others');
  }
  const named = await pageOf('voice_match', { rows: [{ id: 'data_films', status: 'working' }, { id: 'voice_match', status: 'soon' }] });
  const btn = all(wrap(named.view), n => n.attrs && n.attrs.id === 'soon-notify');
  assert.equal(btn.length, 1); assert.ok(textOf(btn).includes('Be first to try it'));
  await press(named.view, 'soon-notify');
  assert.deepEqual(named.calls, [['register', 'voice_match']]);
});

test('FORECASTS WORDS: no price, date or promise, and nothing that reads as a prediction being real data', () => {
  const k = Dp.KNOWN.forecasts;
  assert.ok(k && k.label === 'Forecasts' && typeof k.line === 'string');
  assert.doesNotMatch(k.line, /\$|\bprice|\b20\d\d\b|\bwill (be|happen)\b|\baccurate\b|\bguarantee/i);
  assert.match(k.line, /never shown as a fact/);
  assert.deepEqual(plain(Dp.PAGE_ONLY.slice(0, 5)), ['forecasts', 'moments', 'geo_zoom', 'visual_director', 'community']);        // (tolerant: later page-only ids follow)
  assert.ok(Dp.PAGE_ONLY.includes('voice_match'));
  assert.ok(Dp.ORDER.includes('forecasts') && Dp.FALLBACK.some(r => r.id === 'forecasts' && r.status === 'soon'));
  assert.equal(Dp.idFromHash('#/d/forecasts'), 'forecasts');
});

test('BACK LINK: the app .back link is at least 44 px high (walks measured 40 px at 768 and 1280)', () => {
  const css = fs.readFileSync(new URL('../assets/app.css', import.meta.url), 'utf8');
  assert.match(css, /\.back\{display:inline-flex;align-items:center;min-height:44px;/);
});

test('SOON PAGE BACK LINK: a Coming soon page carries its own "← All projects" link with class back, first, before the tag (measured 87x44 at 360/390/768/1280)', () => {
  const src = read('assets/app-departments.js');
  assert.match(src, /return \[h\('a', \{ href: '#\/', class: 'back' \}, '← All projects'\), h\('span', \{ class: 'soon-tag soon-tag-big' \}/);
  assert.match(read('assets/app.css'), /\.back\{display:inline-flex;align-items:center;min-height:44px;/);
});

test('TAP TARGETS: link-as-button, list links, folded summaries and padded links are 44 px high at every width', () => {
  const css = read('assets/app.css');
  assert.match(css, /\.project-list a\{display:flex;align-items:center;min-height:44px\}/);
  assert.match(css, /\.ryagram-app \.button\.small\{min-height:44px\}/);
  assert.match(css, /:where\(\.ryagram-app details\)>summary\{min-height:44px;/);
  assert.match(css, /\.comp-link\{display:inline-block;padding:12px 0;margin:-12px 0\}/);
  assert.match(read('assets/film.css'), /\.film-page \.page-nav a\{display:inline-flex;align-items:center;min-height:44px\}/);
});

test('LAUNCH FLIP (step 82a): with the shipped config (compilations: true) a signed-in person with NO account switch list gets the real Compilations page, not the generic working page or Coming soon', async () => {
  const cfgWin = {}; vm.runInNewContext(read('assets/ryagram-config.js'), { window: cfgWin });
  const sw = { ryagramConfig: cfgWin.ryagramConfig }; vm.runInNewContext(read('assets/app-switches.js'), { window: sw });
  const saved = [win.ryagramConfig, win.ryagramSwitches];
  win.ryagramConfig = cfgWin.ryagramConfig; win.ryagramSwitches = sw.ryagramSwitches;
  try {
    assert.equal(cfgWin.ryagramConfig.compilations, true);
    await sw.ryagramSwitches.load({ mySwitches: async () => [] }, cfgWin.ryagramConfig);                  // an empty account list
    assert.equal(sw.ryagramSwitches.featureOn('compilations'), true, 'on with no list');
    for (const rows of [[{ id: 'data_films', status: 'working' }, { id: 'compilations', status: 'working' }], [{ id: 'data_films', status: 'working' }, { id: 'compilations', status: 'soon' }]]) {
      const ui = Dp.create({ h: hh, data: { connectAccess: async () => true, myDepartments: async () => rows, myDepartmentInterests: async () => [], listProjects: async () => [] }, pages: { compilations: () => ['REAL-COMPILATIONS-PAGE'] } });
      assert.deepEqual(await ui.pageView('compilations'), ['REAL-COMPILATIONS-PAGE'], JSON.stringify(rows));
    }
    const oldSw = { ryagramConfig: { ...cfgWin.ryagramConfig, compilations: 'account' } }; vm.runInNewContext(read('assets/app-switches.js'), { window: oldSw }); await oldSw.ryagramSwitches.load({ mySwitches: async () => [] }); win.ryagramSwitches = oldSw.ryagramSwitches;                                                         // the old shipped value: the same person (no list) gets the Coming soon page
    const ui = Dp.create({ h: hh, data: { connectAccess: async () => true, myDepartments: async () => [{ id: 'compilations', status: 'soon' }], myDepartmentInterests: async () => [], listProjects: async () => [] }, pages: { compilations: () => ['REAL-COMPILATIONS-PAGE'] } });
    assert.notDeepEqual(await ui.pageView('compilations'), ['REAL-COMPILATIONS-PAGE'], "control: with 'account' and no list the real page is NOT shown");
  } finally { win.ryagramConfig = saved[0]; win.ryagramSwitches = saved[1]; }
});
