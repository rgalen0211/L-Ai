// ENGINE's story fields for the VIEW (12-14: settings.extent = one state, settings.dot_value = 1 dot = N, settings.level = state, county or city) in the connector's data-film tools and intake.
// Ryan: "the AI recommends a view from the data, the user chooses", "ENGINE's plain refusal sentences passed through", "match GEO's builder fields". What is proved here:
//   set_story accepts the three fields on a map clip and saves them; every refusal is the engine's own sentence, word for word (the same ones the equivalence test pins to the engine's Python), at the clip's field path;
//   the vendored story schema is still what it was (an unknown key is refused) while the globe view and settings.state_insets (ENGINE 64498080: the worker's story file takes them) are saved as the engine's own clips;
//   suggest_next_step recommends a view from the data and the engine's answers, never picks one for the person, never guesses a state, a dot number or a level, passes the engine's sentence on when it says no,
//   and hands over the clip's view and settings for the picture the person chose; dataset_info and get_story_schema carry the engine's answers and the rule.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import Ajv2020 from 'ajv/dist/2020.js';
import { makeCompile } from '../supabase/functions/connect-core/ajv_adapter.ts';
import { callTool } from '../supabase/functions/connect-core/dispatch.ts';
import { FakeWorld } from '../supabase/functions/connect-core/fake.ts';
import { nextStep, stepText, stateCodeOfKnown, viewFieldsFor } from '../supabase/functions/connect-core/intake.ts';
import { checkStory, checkStoryStructured, extraProblems, peelViewFields, usesViewFields } from '../supabase/functions/connect-core/story_check.ts';
import storySchema from '../supabase/functions/_shared/story_schema.ts';
import * as vf from '../supabase/functions/connect-core/view_fields.ts';
import { BLOCKED_VIEWS } from '../supabase/functions/_shared/blocked_views.ts';

const compile = makeCompile(Ajv2020);
const A = { tokenHash: 'h-a', userId: 'u-a', clientId: 'client-a' };
function world() {                                                         // a fresh world per group: the per-minute limit is 60 calls per client
  const w = new FakeWorld();
  w.addUser('u-a', 'user-a.example.test', 100); w.invite('u-a', 'client-a', ['read', 'write']);
  const env = { data: w.data('u-a'), policy: w.policy(), deps: { compile } };
  return (name, args) => callTool(name, args, A, env);
}
const story = (settings, view = 'map', dataset = 'bps_county_permits', start = '2019', end = '2022') => ({
  schema: 1, name: 'view-fields', engine: 'sequence',
  sequence: { canvas: [1920, 1080], fps: 30, theme: 'dark', hold_seconds: 0.5, clips: [{ kind: 'render', id: 'main', dataset, view, start, end, ...(settings ? { settings } : {}) }] },
});
async function save(call, s) {
  const p = await call('create_project', { title: 'view fields ' + Math.random().toString(36).slice(2, 8) });
  return call('set_story', { project_id: p.data.project_id, story: s });
}
const messages = (r) => r.data.errors.map((e) => e.message);
const FIELDS = (r) => r.data.errors.map((e) => `${e.path}`);

const ENGINE = {
  county_only_state: 'This data is published by county only, so a state map would mean adding counties up, and Ryagram does not do that. Choose county, or data that is published by state.',
  state_only_one_state: 'This data is published by state only, so a map of one state would be a single shape with nothing beside it. Use the US map, or choose data published by county.',
  rate_dots: 'Dots show counted things, and this data is a rate or an index (Permits per 1,000 residents), not a count, so a dot would mean nothing. Choose data that counts people or things.',
  zero: 'One dot must stand for at least one thing, so 1 dot = 0 cannot be drawn. Use a whole number above zero.',
  fraction: 'One dot must stand for a whole number of things, like 1 dot = 1000, not 2.5.',
  too_big: '1 dot = 1,000,001 is more than the 1,000,000 a dot may stand for. Use a smaller number.',
  town: "The place level must be state, county or city, not 'town'.",
  florida: "'Florida' is not a state or DC. Use the two-letter postal code, like FL.",
  city: 'City figures have no city shapes on the map, so they can be shown as bars or lines.',
};

// ---------------------------------------------------------------------------------------------------------------- set_story
test('set_story saves ONE STATE (settings.extent), a place level and 1 dot = N on a map clip, and names the map it is', async () => {
  const call = world();
  let r = await save(call, story({ extent: { state: 'OH' }, level: 'county' }));
  assert.equal(r.data.saved, true, JSON.stringify(r.data.errors));
  assert.match(r.text, /Done: the Ohio map\./);
  assert.equal(r.data.views[0].one_state, 'OH');
  assert.equal(r.data.views[0].level, 'county');
  r = await save(call, story({ dot_value: 20000 }, 'map', 'bls_state_unemployment', '2020-04', '2020-04'));
  assert.equal(r.data.saved, true, JSON.stringify(r.data.errors));
  assert.equal(r.data.views[0].dot_value, 20000);
  assert.match(r.text, /Done: the U\.S\. map\./, 'the picture is named as before');
  r = await save(call, story({ extent: { state: 'fl' } }));
  assert.equal(r.data.saved, true, 'any case of the postal code');
});

test('the drawing machine takes the new fields (live worker on Ryagram 57386910, 12-22): no story, one state or otherwise, is saved with a warning about it', async () => {
  const call = world();
  assert.equal(vf.VIEW_FIELDS_ON_WORKER, true, 'set back to false only if the worker goes back to an engine without these fields');
  for (const s of [story({ extent: { state: 'OH' } }), story(null, 'line', 'bls_state_unemployment', '2019-01', '2022-12'), story(null, 'globe')]) {
    const saved = await save(call, s);
    assert.equal(saved.data.saved, true, JSON.stringify(saved.data.errors));
    assert.ok(!saved.text.includes(vf.NOT_ON_WORKER_YET));
    assert.doesNotMatch(saved.text, /new in the engine|drawing machine/);
    assert.equal(saved.data.view_fields_on_worker, undefined);
  }
});

test('every refusal is ENGINE\'s sentence, word for word, at the clip\'s own field (nothing saved)', async () => {
  const call = world();
  const cases = [
    [story({ extent: { state: 'Florida' } }), ENGINE.florida, '/sequence/clips/0/settings/extent'],
    [story({ dot_value: 0 }, 'map', 'bls_state_unemployment', '2020-04', '2020-04'), ENGINE.zero, '/sequence/clips/0/settings/dot_value'],
    [story({ dot_value: 2.5 }, 'map', 'bls_state_unemployment', '2020-04', '2020-04'), ENGINE.fraction, '/sequence/clips/0/settings/dot_value'],
    [story({ dot_value: 1000001 }, 'map', 'bls_state_unemployment', '2020-04', '2020-04'), ENGINE.too_big, '/sequence/clips/0/settings/dot_value'],
    [story({ level: 'town' }), ENGINE.town, '/sequence/clips/0/settings/level'],
    [story({ dot_value: 100 }), ENGINE.rate_dots, '/sequence/clips/0/settings/dot_value'],
    [story({ level: 'state' }), ENGINE.county_only_state, '/sequence/clips/0/settings/level'],
    [story({ level: 'city' }), 'This data is published by county only, so a city map would invent numbers. Choose county.', '/sequence/clips/0/settings/level'],
    [story({ extent: { state: 'OH' } }, 'map', 'bls_state_unemployment', '2019-01', '2022-12'), ENGINE.state_only_one_state, '/sequence/clips/0/settings/extent'],
  ];
  for (const [s, sentence, path] of cases) {
    const r = await save(call, s);
    assert.equal(r.data.saved, false, sentence);
    assert.ok(messages(r).some((m) => m === `Clip 1, ${path.split('/').pop()}: ${sentence}`), `${sentence}\n got ${JSON.stringify(messages(r))}`);
    assert.ok(FIELDS(r).includes(path), path);
    const e = r.data.errors.find((x) => x.path === path);
    assert.equal(e.code, 'view_field');
    assert.match(e.fix, /as the sentence says, or leave it out/);
  }
});

test('an extent on a data set the engine says cannot draw one state, a place level or dots on a chart: refused in the connector\'s own words (the engine answers per data, not per chart)', async () => {
  const call = world();
  const line = await save(call, story({ dot_value: 100 }, 'line'));
  assert.equal(line.data.saved, false);
  assert.ok(messages(line).includes('Clip 1, dot_value: 1 dot = N is for a map picture, and this clip is a line chart. Use the map view, or leave dot_value out.'));
  const bars = await save(call, story({ extent: { state: 'OH' } }, 'bars'));
  assert.ok(messages(bars).includes('Clip 1, extent: One state is for a map picture, and this clip is the bars view. Use the map view, or leave extent out.'));
  const lvl = await save(call, story({ level: 'county' }, 'line'));
  assert.ok(messages(lvl).includes('Clip 1, level: A place level is for a map picture, and this clip is a line chart. Use the map view, or leave level out.'));
});

test('an unknown key is still refused, and the globe view and settings.state_insets are SAVED: the worker\'s story file takes them since ENGINE 64498080 (the saved story keeps the engine\'s own clip)', async () => {
  const call = world();
  let r = await save(call, story({ colour: 'red' }));
  assert.equal(r.data.saved, false);
  assert.ok(r.data.errors.some((e) => e.code === 'unknown_field' && /colour/.test(e.message)));
  r = await save(call, story({ state_insets: true }));
  assert.equal(r.data.saved, true, JSON.stringify(r.data.errors));
  assert.doesNotMatch(r.text, /drawing machine/, 'the live worker takes it: no warning');
  r = await save(call, story({ state_insets: false }));
  assert.equal(r.data.saved, true, JSON.stringify(r.data.errors));
  r = await save(call, story(null, 'globe'));
  assert.equal(r.data.saved, true, JSON.stringify(r.data.errors));
  assert.equal(r.data.view_fields_on_worker, undefined, 'a globe clip is taken too: nothing to say');
  // a mixed settings: the new field is judged on its own, the schema still judges the rest
  r = await save(call, story({ extent: { state: 'OH' }, state_insets: true, colour: 'red' }));
  assert.equal(r.data.errors.length, 1);
  assert.match(r.data.errors[0].message, /colour/);
  // a view the story file does not know is still refused
  r = await save(call, story(null, 'cube'));
  assert.equal(r.data.saved, false);
  assert.ok(r.data.errors.some((e) => /view/.test(e.where) && /must be one of: map, bars, line, paired, panel, shares/.test(e.message)), JSON.stringify(messages(r)));
});

test('the globe and the insets are judged by the engine: data that cannot be drawn as the globe or the U.S. map is refused in the engine\'s sentence, at the clip\'s field', () => {
  // no dataset of the story catalog refuses the globe, so the data here is one the engine's table has and the catalog does not (bps_us_unit_mix: building sizes, not places); the catalog sentence is set aside
  const mix = 'bps_us_unit_mix';
  const NOT_CATALOG = /not in the Ryagram catalog/;
  const msgs = (s) => extraProblems(s).filter((m) => !NOT_CATALOG.test(m));
  assert.deepEqual(msgs(story(null, 'globe', mix)), [`Clip 1, view: ${vf.viewSupport(mix, 'globe').why}`]);
  assert.deepEqual(msgs(story({ state_insets: true }, 'map', mix)), [`Clip 1, state_insets: ${vf.viewSupport(mix, 'us').why}`]);
  assert.deepEqual(msgs(story({ state_insets: false }, 'map', mix)), [], 'insets turned off need nothing from the data');
  assert.deepEqual(msgs(story(null, 'globe')), [], 'data the engine can draw as the globe');
  assert.deepEqual(msgs(story({ state_insets: 'yes' })), ["Clip 1, state_insets: The U.S. map's insets (Alaska and Hawaii) are on or off: use true or false, not 'yes'."]);
  assert.deepEqual(msgs(story({ state_insets: true }, 'line')), ["Clip 1, state_insets: The U.S. map's insets is for a map picture, and this clip is a line chart. Use the map view, or leave state_insets out."]);
  assert.deepEqual(msgs(story({ state_insets: true }, 'globe')), ["Clip 1, state_insets: The U.S. map's insets is for a map picture, and this clip is the globe view. Use the map view, or leave state_insets out."]);
  const own = new Set(['u_0123456789abcdef01234567']);
  assert.deepEqual(extraProblems(story(null, 'globe', 'u_0123456789abcdef01234567'), own), [], 'a person\'s own data is not in the engine\'s table: the engine checks it when it builds');
  const st = checkStoryStructured(story(null, 'globe', mix), compile(storySchema));
  assert.ok(st.errors.some((e) => e.path === '/sequence/clips/0/view' && e.code === 'view_field' && e.message === `Clip 1, view: ${vf.viewSupport(mix, 'globe').why}`), JSON.stringify(st.errors));
  assert.ok(!st.errors.some((e) => /must be one of/.test(e.message)), 'the vendored schema does not object to the globe');
  const si = checkStoryStructured(story({ state_insets: true }, 'map', mix), compile(storySchema));
  assert.ok(si.errors.some((e) => e.path === '/sequence/clips/0/settings/state_insets' && e.code === 'view_field'), JSON.stringify(si.errors));
  assert.ok(!si.errors.some((e) => e.code === 'unknown_field'), 'the vendored schema does not object to state_insets');
});

test('EVERY clip the engine hands over, for every dataset it can draw, is a story the connector saves (the engine\'s own clips are story clips)', () => {
  let n = 0;
  for (const id of vf.FIELD_DATASETS) {
    for (const v of vf.VIEWS) {
      const a = vf.viewSupport(id, v, null, v === 'state' ? (vf.datasetFields(id).views.state.only_state || 'FL') : null);
      if (!a.ok) continue;
      const clip = vf.storyClipOf(a).clip;
      assert.deepEqual(clip, { view: a.clip.view, ...(a.clip.settings ? { settings: a.clip.settings } : {}) }, `${id} ${v}: the story clip is the engine's clip`);
      const s = story(clip.settings ?? null, clip.view, id, '2019', '2022');
      const probs = checkStory(s, compile(storySchema)).filter((m) => !/not in the Ryagram catalog|needs "keyframes_per_year"/.test(m));
      assert.deepEqual(probs, [], `${id} ${v}: ${JSON.stringify(probs)}`);
      n++;
    }
  }
  assert.ok(n > 200, `checked ${n} clips`);
});

test('a story with none of the new fields is checked exactly as before (nothing is peeled)', () => {
  const s = story({ line_top_n: 6 }, 'line', 'bls_state_unemployment', '2019-01', '2022-12');
  assert.equal(peelViewFields(s), s, 'the same object comes back');
  assert.equal(usesViewFields(s), false);
  assert.deepEqual(extraProblems(s), []);
});

test('peelViewFields copies, never changes the story, and leaves other settings and other clips alone', () => {
  const s = story({ extent: { state: 'OH' }, dot_value: 5, level: 'county', state_insets: true, line_top_n: 3 });
  s.sequence.clips.push({ kind: 'title', id: 't', seconds: 2, headline: 'x' });
  const before = JSON.stringify(s);
  const p = peelViewFields(s);
  assert.equal(JSON.stringify(s), before, 'the story is untouched');
  assert.deepEqual(p.sequence.clips[0].settings, { line_top_n: 3 });
  const g = story(null, 'globe');
  const gp = peelViewFields(g);
  assert.equal(gp.sequence.clips[0].view, 'map', 'the vendored schema sees the globe as a map');
  assert.equal(g.sequence.clips[0].view, 'globe', 'the story itself keeps the globe');
  assert.equal(usesViewFields(g), true);
  assert.equal(p.sequence.clips[1], s.sequence.clips[1]);
  assert.equal(usesViewFields(s), true);
  assert.equal(usesViewFields({ sequence: { clips: [{ kind: 'title', settings: { extent: 1 } }] } }), false, 'a title card has no such settings');
  assert.equal(peelViewFields(null), null);
  assert.equal(peelViewFields({ sequence: { clips: 'x' } }).sequence.clips, 'x');
});

test('a person\'s OWN uploaded data is not in the engine\'s table: only the value of each field is checked (the engine checks the rest when it builds)', () => {
  const own = new Set(['u_0123456789abcdef01234567']);
  const s = story({ extent: { state: 'OH' }, dot_value: 100, level: 'state' }, 'map', 'u_0123456789abcdef01234567');
  assert.deepEqual(extraProblems(s, own), []);
  const bad = story({ extent: { state: 'Florida' }, dot_value: 0, level: 'town' }, 'map', 'u_0123456789abcdef01234567');
  assert.equal(extraProblems(bad, own).length, 3);
  // a name that is not the person's own is not exempt from the table: it is simply not in the catalog (the existing sentence), and the field values are still checked
  const other = extraProblems(story({ dot_value: 0 }, 'map', 'u_0123456789abcdef01234567'), new Set());
  assert.ok(other.some((m) => /not in the Ryagram catalog/.test(m)) && other.some((m) => m.endsWith(ENGINE.zero)));
});

test('the plain checkStory and the structured check agree', () => {
  const s = story({ dot_value: 0 }, 'map', 'bls_state_unemployment', '2020-04', '2020-04');
  const plain = checkStory(s, compile(storySchema));
  const structured = checkStoryStructured(s, compile(storySchema));
  assert.deepEqual(plain, [`Clip 1, dot_value: ${ENGINE.zero}`]);
  assert.deepEqual(structured.plain, plain);
  assert.equal(structured.ok, false);
  assert.equal(checkStory(story({ dot_value: 20000 }, 'map', 'bls_state_unemployment', '2020-04', '2020-04'), compile(storySchema)).length, 0);
});

// ---------------------------------------------------------------------------------------------------------------- suggest_next_step
// ENGINE's v4 blocks one state of cbp_county_establishments (the only county dataset that counts things and draws one state; the Texas sets' maps are blocked too), so the tests of the one-state FIELDS lift that
// block on it for their own run (BLOCKED_VIEWS is a plain object), and the tests after them prove what the block does. Tests in a file run one after another.
const lifted = (id, fn) => async () => {
  const saved = BLOCKED_VIEWS[id]; delete BLOCKED_VIEWS[id];
  try { await fn(); } finally { BLOCKED_VIEWS[id] = saved; }
};
const OH = { kind: 'data_film', scale: 'county', place: 'Ohio', dataset: 'grocery stores', years: '2010 to 2020', dataset_id: 'cbp_county_establishments' };

test('the AI RECOMMENDS the Ohio map from the data and the person CHOOSES: the engine\'s one-state field comes with the choice', lifted('cbp_county_establishments', async () => {
  const call = world();
  const first = await call('suggest_next_step', OH);
  assert.equal(first.data.step, 'picture');
  assert.equal(first.data.recommended.label, 'the Ohio map');
  assert.equal(first.data.recommended.view_id, 'state_map');
  assert.match(first.text, /I recommend the Ohio map, because your data covers Ohio only\./);
  assert.equal(first.data.clip, null, 'nothing is chosen yet, so no clip');
  const chosen = await call('suggest_next_step', { ...OH, picture: 'county_map' });
  assert.equal(chosen.data.step, 'confirm_and_build');
  assert.deepEqual(chosen.data.clip, { view: 'map', settings: { extent: { state: 'OH' } } });
  assert.match(chosen.text, /Put this in the story's render clip: view "map" and settings \{"extent":\{"state":"OH"\}\}/);
  assert.ok(!(chosen.data.extras ?? []).some((e) => /new in the engine|drawing machine/.test(e)), 'one state is taken by the live worker: no warning');
  // the person picks another view: it stands, with no second try at persuading them
  const line = await call('suggest_next_step', { ...OH, picture: 'line' });
  assert.equal(line.data.step, 'confirm_and_build');
  assert.deepEqual(line.data.clip, { view: 'line' });
  assert.match(line.text, /Done: a line chart\./);
  assert.equal(line.data.chosen.recommended, false);
}));

test('NEVER GUESSED: no state, no dots, no level unless the person asked (a whole-US map has no extent; dots are offered, never added)', lifted('cbp_county_establishments', async () => {
  const call = world();
  const all = await call('suggest_next_step', { ...OH, place: 'all states', picture: 'county_map' });
  assert.deepEqual(all.data.clip, { view: 'map' });
  assert.equal(all.data.recommended.label, 'the U.S. map');
  assert.ok(all.data.extras.some((e) => /may also ask for dots: 1 dot = N/.test(e) && /grocery stores/.test(e)), 'this data counts something, so dots are OFFERED');
  assert.ok(!all.data.extras.some((e) => e.includes(vf.NOT_ON_WORKER_YET)), 'no new field is used, so no drawing-machine note');
  const rate = await call('suggest_next_step', { kind: 'data_film', scale: 'county', place: 'all states', dataset: 'permits', years: '2010', dataset_id: 'bps_county_permits', picture: 'county_map' });
  assert.ok(!(rate.data.extras ?? []).some((e) => /dots/.test(e)), 'a rate is never offered as dots');
  assert.equal(rate.data.view_fields.dots.ok, false);
}));

test('what the person ASKED for rides along: an explicit state beats the place words, dots and a level are put in the clip', lifted('cbp_county_establishments', async () => {
  const call = world();
  const r = await call('suggest_next_step', { ...OH, picture: 'county_map', state: 'fl', dot_value: 50, level: 'county' });
  assert.deepEqual(r.data.clip, { view: 'map', settings: { extent: { state: 'FL' }, level: 'county', dot_value: 50 } });
  assert.match(r.text, /Done: the Florida map\./);
  assert.equal(stateCodeOfKnown({ state: 'fl', place: 'Ohio' }), 'FL');
  assert.equal(stateCodeOfKnown({ place: 'Ohio' }), 'OH');
  assert.equal(stateCodeOfKnown({ place: 'Ohio and Indiana' }), '');
  assert.equal(stateCodeOfKnown({ state: 'Florida', place: 'Ohio' }), '');
  assert.equal(stateCodeOfKnown({}), '');
}));

test('ENGINE\'S SENTENCE PASSED THROUGH when the engine says no: the step asks again, in the engine\'s words', async () => {
  const call = world();
  const cases = [
    [{ ...OH, picture: 'county_map', dot_value: 0 }, 'dot_value_refused', 'dot_value', ENGINE.zero],
    [{ ...OH, picture: 'county_map', state: 'Florida' }, 'state_refused', 'state', ENGINE.florida],
    [{ ...OH, picture: 'county_map', level: 'town' }, 'level_refused', 'level', ENGINE.town],
    [{ ...OH, picture: 'county_map', level: 'state' }, 'level_refused', 'level', ENGINE.county_only_state],
    [{ kind: 'data_film', scale: 'county', place: 'Ohio', dataset: 'permits', years: '2010', dataset_id: 'bps_county_permits', picture: 'county_map', dot_value: 100 }, 'dot_value_refused', 'dot_value', ENGINE.rate_dots],
    [{ kind: 'data_film', scale: 'state', place: 'all', dataset: 'unemployment', years: '2019', dataset_id: 'bls_state_unemployment', picture: 'state_map', state: 'OH' }, 'state_refused', 'state', ENGINE.state_only_one_state],
  ];
  for (const [args, step, asking, sentence] of cases) {
    const r = await call('suggest_next_step', args);
    assert.equal(r.data.step, step, JSON.stringify(args));
    assert.equal(r.data.asking, asking);
    assert.equal(r.data.reask, true);
    assert.equal(r.data.say, sentence, 'the engine\'s sentence, unchanged');
    assert.ok(r.text.startsWith(sentence), 'it is the first thing the AI is told to say');
    assert.ok(!/Put this in the story/.test(r.text), 'nothing is built on a refused field');
    assert.equal(r.data.clip, null);
  }
  // without a dataset the value is still checked, in the engine's words
  const noDs = await call('suggest_next_step', { kind: 'data_film', scale: 'state', place: 'all', dataset: 'unemployment', years: '2019', dot_value: 2.5 });
  assert.equal(noDs.data.say, ENGINE.fraction);
});

test('dots with a chart: the connector says plainly that dots go on a map, and asks again (a map picture, or no dots)', async () => {
  const call = world();
  const r = await call('suggest_next_step', { kind: 'data_film', scale: 'state', place: 'all', dataset: 'unemployment', years: '2019', dataset_id: 'bls_state_unemployment', picture: 'line', dot_value: 20000 });
  assert.equal(r.data.step, 'dot_value_refused');
  assert.equal(r.data.say, '1 dot = N is for a map picture, and this clip is a line chart. Use the map view, or leave dot_value out.');
  assert.match(r.data.ask, /Or choose a map picture\.$/);
  assert.equal(r.data.recommended.view, 'state_map', 'the recommendation is still there to choose from');
  const ok = await call('suggest_next_step', { kind: 'data_film', scale: 'state', place: 'all', dataset: 'unemployment', years: '2019', dataset_id: 'bls_state_unemployment', picture: 'state_map', dot_value: 20000 });
  assert.equal(ok.data.step, 'confirm_and_build');
  assert.deepEqual(ok.data.clip, { view: 'map', settings: { dot_value: 20000 } });
});

test('state-level data and ONE state: the engine\'s sentence says why the one-state map is not the recommendation, and the U.S. map is', async () => {
  const call = world();
  const r = await call('suggest_next_step', { kind: 'data_film', scale: 'state', place: 'Ohio', dataset: 'unemployment', years: '2019', dataset_id: 'bls_state_unemployment' });
  assert.equal(r.data.recommended.label, 'the U.S. map');
  assert.equal(r.data.recommended.view_id, 'us_map');
  assert.equal(r.data.recommended.engine_says, ENGINE.state_only_one_state);
  assert.match(r.text, /I recommend the U\.S\. map, because the Ohio map cannot show this data, and the U\.S\. map can\./);
  assert.ok(r.text.includes(`The engine says why: ${ENGINE.state_only_one_state}`));
  const chosen = await call('suggest_next_step', { kind: 'data_film', scale: 'state', place: 'Ohio', dataset: 'unemployment', years: '2019', dataset_id: 'bls_state_unemployment', picture: 'state_map' });
  assert.deepEqual(chosen.data.clip, { view: 'map' }, 'no one-state extent for data the engine says is published by state only');
});

test('view_fields in the answer: the five views, each with the engine\'s ok and sentence, and the clip a saved story carries (the engine\'s own: the globe view and the U.S. map\'s state_insets too)', lifted('cbp_county_establishments', async () => {
  const call = world();
  const r = await call('suggest_next_step', { ...OH, picture: 'county_map' });
  const by = Object.fromEntries(r.data.view_fields.views.map((v) => [v.view, v]));
  assert.deepEqual(Object.keys(by), ['globe', 'world', 'us', 'state', 'lines']);
  assert.equal(by.world.ok, false);
  assert.match(by.world.why, /so a world map would show nothing for the rest of the world/);
  assert.deepEqual(by.us.story_clip, { view: 'map', settings: { state_insets: true } });
  assert.deepEqual(by.us.clip.settings, { state_insets: true }, 'the engine\'s own clip is shown as it is');
  assert.equal(by.us.story_note, undefined, 'nothing is left out of the clip, so nothing to explain');
  assert.equal(by.globe.ok, true);
  assert.deepEqual(by.globe.story_clip, { view: 'globe' });
  assert.equal(by.globe.story_note, undefined);
  assert.deepEqual(by.state.story_clip, { view: 'map', settings: { extent: { state: 'OH' } } });
  assert.equal(by.state.needs_state, undefined, 'the state is known');
  assert.deepEqual(by.lines.story_clip, { view: 'line' });
  assert.equal(r.data.view_fields.dots.ok, true);
  assert.equal(r.data.view_fields.worker.takes_view_fields, true);
  assert.equal(r.data.view_fields.worker.note, '');
  const noState = await call('suggest_next_step', { ...OH, place: 'all states', picture: 'county_map' });
  const ex = noState.data.view_fields.views.find((v) => v.view === 'state');
  assert.equal(ex.ok, true);
  assert.equal(ex.needs_state, true);
  assert.equal(ex.example_state, 'FL');
  assert.match(ex.story_note, /FL is only an example/);
  const tx = world();
  const txi = await tx('dataset_info', { dataset_id: 'tx_county_income' });
  assert.equal(txi.data.view_fields.views.find((v) => v.view === 'state').example_state, 'TX', 'Texas-only data: the example is Texas');
  const without = await call('suggest_next_step', { kind: 'data_film', scale: 'county', place: 'Ohio' });
  assert.equal(without.data.view_fields, null, 'no dataset_id, no engine answers: nothing invented');
}));

test('the old intake is unchanged for everyone who passes none of the new fields', () => {
  const k = { scale: 'county', place: 'Ohio', dataset: 'permits', years: '2010 to 2020' };
  const s = nextStep(k);
  assert.equal(s.step, 'picture');
  assert.equal(s.recommended.label, 'the Ohio map');
  assert.equal(s.recommended.engine_says, undefined);
  const noDs = nextStep({ ...k, picture: 'county_map' });
  assert.deepEqual(noDs.clip, { view: 'map' }, 'no dataset known: the view only, no state is guessed into the clip');
  assert.ok(noDs.extras.some((e) => /Pass dataset_id/.test(e)), 'and the AI is told how to get the one-state clip');
  assert.equal(nextStep({ ...k, picture: 'globe' }).step, 'picture_coming_soon', 'the 3D interactive globe is still coming soon');
  assert.equal(nextStep({ kind: 'data_film', state: 'OH' }).step, 'scale');
  assert.equal(nextStep({ state: 'OH' }).kind, 'data_film', 'a state alone says a data film');
  assert.match(stepText(nextStep({ ...k, picture: 'county_map' })), /Done: the Ohio map\./);
  assert.equal(viewFieldsFor({}, 'nope'), null);
});

// ---------------------------------------------------------------------------------------------------------------- dataset_info and get_story_schema
test('dataset_info carries the engine\'s answers for the dataset, in the engine\'s sentences', async () => {
  const call = world();
  const r = await call('dataset_info', { dataset_id: 'bls_state_unemployment' });
  assert.match(r.text, /The engine's views for it: the globe, the US map, lines\./);
  assert.ok(r.text.includes('Not the world map: This data is published for places in the United States only (areas)'));
  assert.ok(r.text.includes(ENGINE.state_only_one_state));
  assert.match(r.text, /Dots \(1 dot = N\): Each dot can stand for a number of unemployed\. N is a whole number from 1 to 1,000,000\./);
  assert.match(r.text, /Place level: This data is published by state\./);
  assert.equal(r.data.view_fields.dataset, 'bls_state_unemployment');
  assert.equal(r.data.view_fields.dots.counted, 'Unemployed');
  const county = await call('dataset_info', { dataset_id: 'bps_county_permits' });
  assert.ok(county.text.includes(ENGINE.rate_dots));
  assert.match(county.text, /The engine's views for it: the globe, the US map, one state, lines\./);
  assert.equal(county.data.view_fields.views.find((v) => v.view === 'state').ok, true);
});

test('get_story_schema tells the AI the three fields, and the story file\'s schema is untouched', async () => {
  const call = world();
  const r = await call('get_story_schema', {});
  assert.ok(r.data.rules.some((x) => /"extent"/.test(x) && /"dot_value"/.test(x) && /"level"/.test(x) && /"state_insets"/.test(x) && /"view": "globe"/.test(x) && !/not in the story file/.test(x)));
  // The schema the AI is given IS the vendored worker file, as it is (regenerated by the engine's export, never edited here). Whether that file already lists the four fields depends on which engine commit it was taken from
  // (WEB 749c2862 re-took it from ENGINE 64498080 and it does), so this does not pin their absence: it pins that the tool adds nothing of its own to it.
  const settingsOf = (sch) => sch.properties.sequence.properties.clips.items.oneOf[1].properties.settings.properties;
  const vendored = JSON.parse(fs.readFileSync(new URL('../supabase/functions/_shared/story.schema.json', import.meta.url), 'utf8'));
  assert.deepEqual(settingsOf(r.data.schema), settingsOf(vendored), 'the story schema in the answer is the vendored file\'s, field for field');
  assert.deepEqual(r.data.schema, JSON.parse(JSON.stringify(vendored)), 'and nothing else in it was changed by the tool');
});

test('the tool\'s own input fields: state, dot_value and level are accepted, other things are not, and the tool count is unchanged', async () => {
  const call = world();
  const ok = await call('suggest_next_step', { kind: 'data_film', state: 'OH', dot_value: 5, level: 'county' });
  assert.equal(ok.isError, undefined);
  const bad = await call('suggest_next_step', { kind: 'data_film', colour: 'red' });
  assert.equal(bad.isError, true);
  const wrongType = await call('suggest_next_step', { kind: 'data_film', dot_value: 'many' });
  assert.equal(wrongType.isError, true);
});

test('the engine\'s own limits are the ones the connector enforces', () => {
  assert.equal(vf.DOT_VALUE_MAX, 1000000);
  assert.equal(vf.DOTS_TOTAL_MAX, 50000);
  assert.equal(vf.STATE_CODES.length, 51, 'the 50 states and DC');
  assert.equal(vf.stateName('dc'), 'District of Columbia');
  assert.equal(vf.stateCodeOf('new york'), 'NY');
  assert.equal(vf.stateCodeOf('Narnia'), '');
});

test('v4: ENGINE blocks one state of the county establishments (the U.S. map is offered), so the AI is told so and is never given an extent for it', async () => {
  assert.deepEqual([...BLOCKED_VIEWS.cbp_county_establishments].sort(), ['map_state']);
  const call = world();
  const info = await call('dataset_info', { dataset_id: 'cbp_county_establishments' });
  assert.match(info.text, /Views to use in a story for it: [a-z, ]*map[a-z, ]*\./);
  assert.match(info.text, /One state of the map \(settings\.extent\) is known to FAIL for this dataset: draw the whole U\.S\. map, never one state\./);
  const r = await call('suggest_next_step', { ...OH, picture: 'county_map' });
  assert.notEqual(r.data.recommended.view_id, 'state_map', 'no Ohio map is recommended for it');
  assert.ok(!r.data.clip || !r.data.clip.settings || !r.data.clip.settings.extent, 'and no extent is put in a clip for it');
});

test('v4 map_state: a dataset whose U.S. map passes but one state does not is told that, and gets the whole map, never an extent, even when the person names a state', async () => {
  const id = Object.keys(BLOCKED_VIEWS).find((i) => BLOCKED_VIEWS[i].includes('map_state') && !BLOCKED_VIEWS[i].includes('map'));
  assert.ok(id, 'no dataset has map_state without map: this test needs one');
  const call = world();
  const info = await call('dataset_info', { dataset_id: id });
  assert.ok(!info.isError, info.text);
  assert.match(info.text, /Views to use in a story for it: line, map/);
  assert.match(info.text, /One state of the map \(settings\.extent\) is known to FAIL for this dataset: draw the whole U\.S\. map, never one state\./);
  const r = await call('suggest_next_step', { kind: 'data_film', scale: 'county', place: 'Ohio', dataset: 'x', years: '2010', dataset_id: id, picture: 'county_map', state: 'oh' });
  assert.equal(r.isError, undefined, r.text);
  assert.deepEqual(r.data.clip, { view: 'map' }, 'the whole map, with no extent');
});
