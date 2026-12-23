// CC1's two follow-ups (CONNECT 12-23, Ryan): a sheet stopped by a check is reported and left alone, and the county permits map is drawn from 2002 with the Alaska and Hawaii insets off.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import Ajv2020 from 'ajv/dist/2020.js';
import { makeCompile } from '../supabase/functions/connect-core/ajv_adapter.ts';
import { callTool } from '../supabase/functions/connect-core/dispatch.ts';
import { FakeWorld } from '../supabase/functions/connect-core/fake.ts';
import { filmYears, storyFor } from '../supabase/functions/connect-core/intake.ts';
import { fieldsSummary } from '../supabase/functions/connect-core/view_fields.ts';
import { INSETS_OFF_DATASETS, mapDefaultsWords, mapStartOf } from '../supabase/functions/_shared/templates.ts';

const compile = makeCompile(Ajv2020);
const A = { tokenHash: 'h-a', userId: 'u-a', clientId: 'client-a' };
function world() {
  const w = new FakeWorld();
  w.addUser('u-a', 'user-a.example.test', 100); w.invite('u-a', 'client-a', ['read', 'write', 'render_free']);
  const env = { data: w.data('u-a'), policy: w.policy(), deps: { compile } };
  const call = (name, args) => callTool(name, args, A, env);
  return { w, call, jobs: () => w.users.get('u-a').jobs };
}
const permits = (start = '2002', settings) => storyFor('bps_county_permits', { view: 'map', ...(settings ? { settings } : {}) }, { start, end: '2024' });
async function saved(call, story) {
  const p = await call('create_project', { title: 'permits' });
  return { id: p.data.project_id, r: await call('set_story', { project_id: p.data.project_id, story }) };
}
const OWN_FIX = /change the story with set_story|make a new contact sheet|needs a change to the story/i;

test('a sheet stopped by a check: said plainly, nothing changed, nothing started, and the person is waited for', async () => {
  const { call, jobs } = world();
  const { id } = await saved(call, permits());
  const sheet = await call('make_contact_sheet', { project_id: id });
  const job = jobs().find((j) => j.id === sheet.data.job_id);
  job.state = 'editorial_action_required'; job.error_code = 'gate_failed'; job.error_detail = "2 of the film's checks failed: legend separability; universe.";
  const before = (await call('get_story', { project_id: id })).data.story_sha256;
  const r = await call('job_status', { job_id: job.id });
  assert.match(r.text, /contact sheet stopped by one of Ryagram's checks\./);
  assert.match(r.text, /2 of the film's checks failed/, 'what stopped it is passed on');
  assert.match(r.text, /Nothing in the story was changed and nothing new was started\./);
  assert.match(r.text, /Ryagram waits for the person here: tell them what stopped it in plain words, and change the story or make another sheet only when they ask\./);
  assert.doesNotMatch(r.text, OWN_FIX);
  assert.doesNotMatch(r.text, /did not say which check/);
  assert.equal((await call('get_story', { project_id: id })).data.story_sha256, before);
  assert.equal(jobs().length, 1, 'no new job');
  const pv = await call('make_preview', { project_id: id });
  assert.equal(pv.code, 'sheet_failed');
  assert.ok(pv.text.includes(job.id) && /only when they ask/.test(pv.text), pv.text);
  assert.doesNotMatch(pv.text, OWN_FIX);
  assert.equal(jobs().length, 1);
});

test('a stopped sheet with no reason from Ryagram says so; a finished sheet says nothing of the kind', async () => {
  const { call, jobs } = world();
  const { id } = await saved(call, permits());
  const sheet = await call('make_contact_sheet', { project_id: id });
  const job = jobs().find((j) => j.id === sheet.data.job_id);
  job.state = 'editorial_action_required'; job.error_detail = null;
  assert.match((await call('job_status', { job_id: job.id })).text, /Ryagram did not say which check it was\./);
  job.state = 'complete';
  assert.doesNotMatch((await call('job_status', { job_id: job.id })).text, /Ryagram waits for the person|nothing new was started/);
});

test('no connector answer tells the AI to change a stopped story on its own', () => {
  const src = fs.readFileSync(new URL('../supabase/functions/connect-core/tools.ts', import.meta.url), 'utf8');
  assert.doesNotMatch(src, OWN_FIX);
});

test('the permits map handed to the AI carries no insets; other data keeps them; the words say the years', () => {
  assert.deepEqual([...INSETS_OFF_DATASETS], ['bps_county_permits']);
  assert.equal(mapStartOf('bps_county_permits'), '2002');
  const own = fieldsSummary('bps_county_permits');
  for (const v of own.views) {
    assert.ok(!v.clip?.settings?.state_insets && !v.story_clip?.settings?.state_insets, `${v.view} carries insets`);
    if (v.ok && v.story_clip?.view === 'map') assert.match(v.story_note, /starts in 2002 and leaves the Alaska and Hawaii insets off/, v.view);
    else assert.doesNotMatch(v.story_note ?? '', /2002/, v.view);
  }
  const us = own.views.find((v) => v.view === 'us');
  assert.deepEqual(us.story_clip, { view: 'map' }, 'an emptied settings object is left out');
  const other = fieldsSummary('cbp_county_establishments').views.find((v) => v.view === 'us');
  assert.equal(other.story_clip.settings.state_insets, true, 'only the listed data loses its insets');
  assert.equal(mapDefaultsWords('cbp_county_establishments'), '');
});

test('the catalog and the dataset record say it: from 2002, insets off', async () => {
  const { call } = world();
  const schema = await call('get_story_schema', {});
  assert.match(schema.text, /bps_county_permits: Residential building permits per 1,000 residents, by county, 1990 to 2024\. As a map, Ryagram's own template starts in 2002 and leaves the Alaska and Hawaii insets off\./);
  const info = await call('dataset_info', { dataset_id: 'bps_county_permits' });
  assert.match(info.text, /starts in 2002 and leaves the Alaska and Hawaii insets off/);
});

test('the suggested permits story starts in 2002 with no insets', async () => {
  const { call } = world();
  for (const extra of [{}, { picture: 'county_map' }, { years: 'since 1995' }]) {
    const s = await call('suggest_next_step', { kind: 'data_film', dataset: 'building permits', ...extra });
    const clip = s.data.story.sequence.clips.find((c) => c.kind === 'render');
    assert.equal(clip.start, '2002', JSON.stringify(extra));
    assert.ok(!clip.settings?.state_insets, JSON.stringify(clip));
  }
});

test('years that all come before 2002 build nothing as a map: the person chooses', async () => {
  const early = filmYears('bps_county_permits', 'map', '1995 to 2000');
  assert.equal(early.outside, true);
  assert.match(early.note, /only from 2002, so it cannot show those earlier years; a line chart can/);
  assert.equal(filmYears('bps_county_permits', 'line', '1995 to 2000').outside, undefined);
  assert.equal(filmYears('bps_county_permits', 'map', '2001 to 2010').outside, undefined);
  const { call } = world();
  const s = await call('suggest_next_step', { kind: 'data_film', dataset: 'building permits', years: '1995 to 2000', picture: 'county_map' });
  assert.equal(s.data.story, null, s.text);
  assert.match(s.text, /Build nothing yet: the person chooses/);
  assert.doesNotMatch(s.text, /set_story with the story below/);
});

test('a story outside the map defaults is saved as sent and said; inside them nothing is said', async () => {
  const { call } = world();
  const sent = permits('1990', { state_insets: true });
  const { id, r } = await saved(call, sent);
  assert.equal(r.data.saved, true, JSON.stringify(r.data.errors));
  assert.match(r.text, /starts in 2002 in Ryagram's own template, because one of the sheet's checks stops an earlier start\./);
  assert.match(r.text, /leaves the Alaska and Hawaii insets off/);
  assert.match(r.text, /The story was saved as you sent it\./);
  const kept = (await call('get_story', { project_id: id })).data.story;
  assert.deepEqual(kept, sent, 'not one field was changed');
  const fine = await saved(call, permits('2002'));
  assert.equal(fine.r.data.saved, true);
  assert.doesNotMatch(fine.r.text, /own template|insets|saved as you sent it/);
  const line = storyFor('bps_county_permits', { view: 'line' }, { start: '1990', end: '2024' });
  assert.doesNotMatch((await saved(call, line)).r.text, /own template/);
});
