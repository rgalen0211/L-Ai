// Every story the new builder's screen 3 can send to the worker, written as JSON lines: the real guided-builder describe and compile answers, then the
// page's own clipFields (assets/app-builder-flow.js), for each listable dataset x each view the engine allows x states x place levels x 1 dot = N x pace
// and years at their edges. tools/check-builder-stories.py runs the worker's own validate_story on each line (Ryan 12-14, ENGINE 64498080).
//   node tools/builder-flow-stories.mjs <out.jsonl>
import fs from 'node:fs';
import vm from 'node:vm';
import { handle, catalogFor } from '../supabase/functions/guided-builder/builder.ts';
import { CATALOG } from '../supabase/functions/_shared/catalog_data.ts';

const ORIGIN = 'https://uselai.com';
const deps = { allowedOrigins: [ORIGIN], verifyUser: async jwt => (jwt === 'good' ? { id: 'u1' } : null) };
const post = async body => {
  const r = await handle(new Request('https://x.supabase.co/functions/v1/guided-builder', { method: 'POST',
    headers: { origin: ORIGIN, authorization: 'Bearer good', 'content-type': 'application/json' }, body: JSON.stringify(body) }), deps);
  return { status: r.status, body: await r.json() };
};

// the page's own clipFields and viewChoices, loaded the way the browser loads the file
export function pageFlow(root = new URL('..', import.meta.url)) {
  const win = {};
  vm.runInNewContext(fs.readFileSync(new URL('assets/app-builder-flow.js', root), 'utf8'), { window: win, document: undefined, location: { search: '', hash: '' }, console, URLSearchParams });
  return win.ryagramBuilderFlow;
}

// offered: true = a choice screen 3 offers (its compile must succeed); false = a view ENGINE allows but Ryagram's catalog does not offer yet (the page greys
// it out): its story is the line compile with the page's clip fields on it, so the worker's check still judges that shape (one state, county level, ...).
export async function allStories() {
  const { clipFields, viewChoices } = pageFlow();
  const out = [], refused = [];
  const yr = x => String(x || '').slice(0, 4);
  for (const ds of catalogFor(CATALOG).map(d => d.id)) {
    const { body: desc } = await post({ action: 'describe', dataset: ds });
    const d = desc.dataset, vf = desc.view_fields;
    const monthly = d.period && d.period.cadence === 'monthly';
    const yearOf = (y, end) => (!y ? undefined : monthly ? `${y}-${end ? '12' : '01'}` : y);
    const first = yr(d.period && d.period.from), last = yr(d.period && d.period.to);
    const yearSets = [{}, { from: first, to: last }, { from: last, to: last }];
    const states = vf.views.state.only_state ? [vf.views.state.only_state] : vf.states.map(([c]) => c);
    const levels = ['', ...['state', 'county', 'city'].filter(l => vf.levels.choices[l].ok)];
    const dots = vf.dots.ok ? ['', '1', '20000', String(vf.limits.dot_value_max)] : [''];
    const { can } = viewChoices(d, vf, {}, true);                                // as the page offers them once viewFieldsOnWorker is on (off, the globe is never sent)
    for (const view of ['globe', 'world', 'us', 'state', 'line']) {
      const key = { line: 'lines' }[view] || view;
      if (!vf.views[key].ok) continue;
      const offered = !!can[view];
      for (const st of view === 'state' ? states : ['']) for (const level of levels) for (const dot of dots) for (const ys of yearSets) for (const pace of [0.25, 1, 5]) {
        // keep the cross product small where a field cannot change the story: every state once at the plain settings, the rest on FL (or the only state)
        if (view === 'state' && st !== (vf.views.state.only_state || 'FL') && (level || dot || ys.from || pace !== 1)) continue;
        const title = 'An invented question about the numbers here';
        const req = { dataset: ds, film_type: view === 'line' || !offered ? 'line' : 'map', title };
        const years = {}; if (yearOf(ys.from)) years.start = yearOf(ys.from); if (yearOf(ys.to, true)) years.end = yearOf(ys.to, true);
        if (Object.keys(years).length) req.years = years;
        const r = await post({ action: 'compile', request: req });
        const choice = { view, state: st, level, dot, pace };
        if (r.status !== 200) { refused.push({ ds, choice, offered, req, status: r.status, errors: r.body.errors || r.body.error }); continue; }
        out.push({ ds, choice, offered, story: clipFields(r.body.story, choice, vf) });
      }
    }
  }
  out.push(...(await uploadStories()));
  return { out, refused };
}

// An uploaded spreadsheet (Ryan 12-15): the story screen 3 makes for an upload is the BYOD starter (assets/app-templates.js buildFor) on the upload's ref, with the
// page's clipFields from the function's upload_views answer, for each shape (US states, US counties) x each view offered x states x place levels x pace and years.
export async function uploadStories() {
  const { clipFields, viewChoices, uploadVf } = pageFlow();
  const win = {};
  vm.runInNewContext(fs.readFileSync(new URL('../assets/app-templates.js', import.meta.url), 'utf8'), { window: win, console });
  const out = [];
  for (const [geo, ref] of [['us_states', 'u_' + 'a'.repeat(24)], ['us_counties', 'u_' + 'b'.repeat(24)]]) {
    const { body } = await post({ action: 'upload_views', geography: geo });
    const { film_types, view_fields: vf } = uploadVf(body);
    const { can } = viewChoices({ film_types }, vf, {}, true);
    const states = vf.states.map(([c]) => c);
    const levels = ['', ...['state', 'county', 'city'].filter(l => vf.levels.choices[l].ok)];
    for (const view of ['globe', 'world', 'us', 'state', 'line']) {
      if (!can[view]) continue;
      for (const st of view === 'state' ? states : ['']) for (const level of levels) for (const ys of [['2001', '2020'], ['2020', '2020']]) for (const pace of [0.25, 1, 5]) {
        if (view === 'state' && st !== 'OH' && (level || ys[0] !== '2001' || pace !== 1)) continue;
        const story = win.ryagramTemplates.buildFor({ id: ref, label: 'An invented file', start: ys[0], end: ys[1], view: view === 'line' ? 'line' : 'map', note: 'Started from your own data.' }, 'An invented question about my own numbers');
        const choice = { view, state: st, level, dot: '', pace };
        out.push({ ds: ref, choice, offered: true, upload: geo, story: clipFields(story, choice, vf) });
      }
    }
  }
  return out;
}

if (process.argv[1] && import.meta.url.endsWith(process.argv[1].replace(/\\/g, '/').split('/').pop())) {
  const { out, refused } = await allStories();
  fs.writeFileSync(process.argv[2], out.map(x => JSON.stringify(x)).join('\n') + '\n');
  console.log(JSON.stringify({ stories: out.length, offered: out.filter(x => x.offered).length, not_offered: out.filter(x => !x.offered).length, compile_refused: refused.length, refused_sample: refused.slice(0, 3) }));
}
