// The Community admin screens against a LOCAL Postgres with every migration (BUILDER 12-21). Not in the node suite: run by
// supabase/tests/test_community_admin_screens_1221.py, which seeds the reports, starts a 127.0.0.1 bridge that runs each rpc AS the chosen account
// (request.jwt.claim.sub + role authenticated, as PostgREST does), and passes its address in COMMUNITY_ADMIN_BRIDGE. No live URL: the bridge refuses any
// function that is not one of these screens' own.
// The REAL assets/app-data.js and assets/app-community-admin.js run here; the route condition is the REAL text from assets/app-library.js.
//   node tests/community_admin_pg_1221.mjs <admin|member> <scenario>
// It prints one line "RESULT <json>" and exits 0 when every check held, 1 otherwise (the Python side reads both).
import assert from 'node:assert/strict';
import { h, page, visible, loadAdmin, loadData, read, COMMUNITY } from './community-admin-dom.mjs';

const BRIDGE = process.env.COMMUNITY_ADMIN_BRIDGE;
if (!BRIDGE || !/^http:\/\/127\.0\.0\.1:\d+$/.test(BRIDGE)) { console.log('RESULT {"error":"COMMUNITY_ADMIN_BRIDGE must be http://127.0.0.1:<port>"}'); process.exit(2); }
const [who, scenario] = process.argv.slice(2);
const HELD = 'This item is held on a copyright notice: decide it in its copyright case (restore after a counter-notice, or take down).';
const NOT_ADMIN = 'Only an admin can do this.';
const RECIPE = COMMUNITY.recipes[0], MEDIA = COMMUNITY.examples[0];

const rpc = async (name, args) => {
  const r = await fetch(`${BRIDGE}/rpc`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ who, name, args: args ?? {} }) });
  return r.json();                                             // { data, error } as supabase-js gives it
};
const data = loadData(rpc);
const A = loadAdmin();
const asked = [];
let answer = true;
const SEED = JSON.parse(read('community-source/community-seed-1221.json'));
const went = [];
const ui = A.create({ h, data, titles: async () => COMMUNITY, confirm: t => { asked.push(t); return answer; }, seed: async () => SEED, go: hash => went.push(hash) });

// The route conditions, as written in assets/app-library.js, evaluated with the real data layer
async function routeOpen(hash, opsOn = () => true) {
  const lib = read('assets/app-library.js');
  const conds = [...lib.matchAll(/else if \((.+?)\) view = await communityUi\(\)\.(reportsView|copyrightView|postsView)\(\);/g)].map(m => m[1]);
  assert.equal(conds.length, 3, 'three community routes');
  const f = new Function('opsOn', 'hash', 'data', `return (async () => [${conds.join(', ')}])();`);   // test-only: node, not the page (the page CSP forbids eval)
  return (await f(opsOn, hash, data)).some(Boolean);
}

const out = { who, scenario };
try {
  if (scenario === 'gate') {
    out.isAdmin = await data.isAppAdmin();
    out.reports = await routeOpen('#/admin/community');
    out.copyright = await routeOpen('#/admin/community/copyright');
    out.posts = await routeOpen('#/admin/community/posts');
    out.opsOff = await routeOpen('#/admin/community', () => false);
    out.other = await routeOpen('#/admin/community/elsewhere');
  } else if (scenario === 'reports') {
    const p = page(await ui.reportsView());
    out.draft = p.key('draft').textContent;
    out.refusal = visible(p.key('refusal')) ? p.key('refusal').textContent : null;
    out.items = p.keys('item-').map(li => ({ key: li.attrs['data-key'], title: li.key('title').textContent, hidden: li.key('hidden').textContent, text: li.textContent }));
    if (who === 'admin') {
      // Keep on the recipe: decided, redrawn, gone from the open list
      await p.key(`keep-recipe-${RECIPE.id}`).click();
      out.afterKeep = { message: p.key('message').textContent, refusal: visible(p.key('refusal')) ? p.key('refusal').textContent : null, items: p.keys('item-').map(li => li.attrs['data-key']) };
      // Take down on the unknown id: No first (nothing happens), then Yes
      answer = false;
      await p.key('take_down-recipe-not-in-the-file').click();
      out.afterNo = p.keys('item-').map(li => li.attrs['data-key']);
      answer = true;
      await p.key('take_down-recipe-not-in-the-file').click();
      out.afterTakeDown = { message: p.key('message').textContent, items: p.keys('item-').map(li => li.attrs['data-key']) };
      // The held media item: Keep and Take down are both refused, in the server's words
      out.held = [];
      for (const b of [`keep-media-${MEDIA.id}`, `take_down-media-${MEDIA.id}`]) {
        await p.key(b).click();
        out.held.push({ refusal: p.key('refusal').textContent, message: p.key('message').hidden ? null : p.key('message').textContent });
      }
      await p.key('filter-all').click();
      out.all = p.keys('item-').map(li => ({ key: li.attrs['data-key'], hidden: li.key('hidden').textContent }));
      out.asked = asked;
    }
  } else if (scenario === 'copyright') {
    const p = page(await ui.copyrightView());
    out.draft = p.key('draft').textContent;
    out.refusal = visible(p.key('refusal')) ? p.key('refusal').textContent : null;
    out.cases = p.keys('case-').map(li => li.attrs['data-key']);
    if (who === 'admin') {
      out.firstState = p.keys('state-').map(e => e.textContent);
      // a hold through the form, on a recipe from community.json
      p.key('hold-kind').value = 'recipe'; p.key('hold-id').value = RECIPE.id; p.key('hold-notice').value = process.env.COMMUNITY_ADMIN_NOTICE; p.key('hold-complete').value = 'yes';
      await p.key('hold').click();
      out.afterHold = { message: p.key('message').textContent, cases: p.keys('case-').map(li => ({ key: li.attrs['data-key'], text: li.textContent })) };
      const caseKey = out.afterHold.cases.find(c => c.text.includes(RECIPE.listing.title)).key;
      const id = caseKey.slice('case-'.length);
      out.newCase = id;
      // restore with no counter-notice: the server's sentence, as is
      await p.key(`restore-${id}`).click();
      out.restoreRefusal = p.key('refusal').textContent;
      // a second hold on the same item: refused as is
      p.key('hold-kind').value = 'recipe'; p.key('hold-id').value = RECIPE.id; p.key('hold-notice').value = process.env.COMMUNITY_ADMIN_NOTICE; p.key('hold-complete').value = 'yes';
      await p.key('hold').click();
      out.secondHold = p.key('refusal').textContent;
      // record a counter-notice (the date the Python side chose), then the state and the dates
      p.key(`record-what-${id}`).value = 'counter_notice'; p.key(`record-on-${id}`).value = process.env.COMMUNITY_ADMIN_COUNTER;
      await p.key(`record-${id}`).click();
      out.afterRecord = { message: p.key('message').textContent, state: p.key(`state-${id}`).textContent, dates: p.key(`dates-${id}`) ? p.key(`dates-${id}`).textContent : null, note: p.key('dates-note') ? p.key('dates-note').textContent : null };
      // take down while a counter-notice stands: No first, then Yes, refused as is
      answer = false; await p.key(`take-down-${id}`).click(); out.takeDownNoAsked = asked.length;
      answer = true; await p.key(`take-down-${id}`).click();
      out.takeDownRefusal = p.key('refusal').textContent;
      out.owners = p.key('owners').textContent;
    }
  } else if (scenario === 'posts') {                             // Community version 1 (migration 20261221000100)
    const p = page(await ui.postsView());
    const said = () => ({ message: visible(p.key('message')) ? p.key('message').textContent : null, refusal: visible(p.key('refusal')) ? p.key('refusal').textContent : null });
    const rows = () => p.keys('post-p').map(li => li.attrs['data-key'].slice(5));
    out.draft = p.key('draft').textContent;
    out.first = { ...said(), rows: rows(), state: p.key('posting-state').textContent };
    if (who === 'admin') {
      const waiting = process.env.COMMUNITY_WAITING;
      answer = false; await p.key(`approve-${waiting}`).click(); out.approveNo = !!p.key(`approve-${waiting}`);
      answer = true; await p.key(`approve-${waiting}`).click(); out.approved = said();
      p.key(`hide-why-${waiting}`).value = 'off topic'; await p.key(`hide-${waiting}`).click(); out.hidden = said();
      await p.key(`show-${waiting}`).click(); out.shown = said();
      p.key(`hide-why-${waiting}`).value = 'again'; await p.key(`hide-${waiting}`).click();
      await p.key('seed').click(); out.seed1 = said();
      await p.key('seed').click(); out.seed2 = said();
      p.key('video-link').value = 'https://youtube.com/shorts/Ab3_dEfGhIj'; p.key('video-title').value = 'Bridges by decade'; p.key('video-credit').value = 'Made by Ryagram. Data: an invented source.';
      await p.key('video-add').click(); out.video = said();
      p.key('blocked-name').value = 'Zorblax Chronicles'; await p.key('blocked-add').click(); out.blockedAdd = said();
      p.key('blocked-name').value = 'Zorblax Chronicles'; await p.key('blocked-remove').click(); out.blockedRemove = said();
      await p.key('posting-close').click(); out.closed = { ...said(), state: p.key('posting-state').textContent };
      await p.key('posting-open').click(); out.opened = { ...said(), state: p.key('posting-state').textContent };
      // the copyright hold, filled in from the post's row
      await p.key(`to-hold-${waiting}`).click();
      const c = page(await ui.copyrightView());
      out.went = went; out.owner = c.key('hold-owner').value;
      c.key('hold-notice').value = process.env.COMMUNITY_ADMIN_NOTICE; c.key('hold-complete').value = 'yes';
      await c.key('hold').click(); out.held = c.key('message').textContent;
      // Show is refused while the case holds it, in the server's words
      const again = page(await ui.postsView());
      await again.key(`show-${waiting}`).click(); out.showRefused = again.key('refusal').textContent;
      out.asked = asked;
    }
  } else if (scenario === 'film') {                              // what the "Post to Community" button calls, with the real data layer
    out.films = [];
    for (const v of process.env.COMMUNITY_FILMS.split(',')) {
      try { out.films.push({ status: (await data.myCommunityPostFilm(v, null, null)).status }); } catch (err) { out.films.push({ refusal: err.message }); }
    }
  } else throw new Error(`unknown scenario ${scenario}`);
  console.log('RESULT ' + JSON.stringify(out));
  process.exitCode = 0;                                        // no process.exit(): on Windows it can abort while fetch sockets close (libuv async.c assert)
} catch (err) {
  out.error = String(err && err.stack || err);
  console.log('RESULT ' + JSON.stringify(out));
  process.exitCode = 1;
}
export { HELD, NOT_ADMIN };
