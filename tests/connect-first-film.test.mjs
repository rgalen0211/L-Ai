// The new user's path (CONNECT 12-23, Ryan: cut every question, warning and step that does not change the film): a topic, one question about the view, a story that saves as it is, a sheet, a preview.
import test from 'node:test';
import assert from 'node:assert/strict';
import Ajv2020 from 'ajv/dist/2020.js';
import { makeCompile } from '../supabase/functions/connect-core/ajv_adapter.ts';
import { callTool } from '../supabase/functions/connect-core/dispatch.ts';
import { FakeWorld } from '../supabase/functions/connect-core/fake.ts';
import { matchDataset, nextStep, parseYears, filmYears } from '../supabase/functions/connect-core/intake.ts';

const compile = makeCompile(Ajv2020);
const A = { tokenHash: 'h-a', userId: 'u-a', clientId: 'client-a' };
function world() {
  const w = new FakeWorld();
  w.addUser('u-a', 'user-a.example.test', 100); w.invite('u-a', 'client-a', ['read', 'write', 'render_free']);
  const env = { data: w.data('u-a'), policy: w.policy(), deps: { compile } };
  const call = (name, args) => callTool(name, args, A, env);
  return { w, call };
}
const next = (call, args) => call('suggest_next_step', args);
async function saved(call, story, title) {
  const p = await call('create_project', { title });
  return { id: p.data.project_id, r: await call('set_story', { project_id: p.data.project_id, story }) };
}
const render = (story) => story.sequence.clips.find((c) => c.kind === 'render');

test('county permits from the topic alone: one question (the view), the data, years and area said, and the story saves as it is', async () => {
  const { call } = world();
  const s = await next(call, { kind: 'data_film', dataset: 'county building permits' });
  assert.equal(s.data.step, 'picture', s.text);
  assert.equal(s.data.asking, 'picture');
  assert.equal(s.data.dataset_id, 'bps_county_permits');
  assert.equal(s.data.ask, 'Shall I make it as the U.S. map? (You can also name other years, one state or another view.)');
  assert.ok(s.text.includes("Tell the person: I'll use this data: Residential building permits per 1,000 residents, by county; 2002 to 2024; the whole country. I recommend the U.S. map, because your data covers more than one state."), s.text);
  assert.equal(s.data.say, null, 'no warning first');
  assert.doesNotMatch(s.text, /coming soon|check before you promise|Offer:|get_story_schema|may also ask for dots/);
  assert.deepEqual(s.data.options, ['a county map', 'a line chart']);
  const clip = render(s.data.story);
  assert.deepEqual([clip.dataset, clip.view, clip.start, clip.end], ['bps_county_permits', 'map', '2002', '2024']);
  assert.ok(s.text.includes('Story: ' + JSON.stringify(s.data.story)), 'the story is in the text the AI reads, not only in the structured answer');
  const { r } = await saved(call, s.data.story, 'county permits');
  assert.equal(r.data.saved, true, JSON.stringify(r.data.errors));
  assert.doesNotMatch(r.text, /Earlier sheets|drawing machine/, 'a new project has nothing to go stale');
});

test('state unemployment from the topic alone: the same single question, the template window of years, and the story saves', async () => {
  const { call } = world();
  const s = await next(call, { kind: 'data_film', dataset: 'state unemployment' });
  assert.equal(s.data.step, 'picture', s.text);
  assert.equal(s.data.dataset_id, 'bls_state_unemployment');
  assert.ok(s.text.includes("I'll use this data: State unemployment rate (BLS LAUS, monthly); 2019 to 2022; the whole country. I recommend the U.S. map"), s.text);
  assert.equal(s.data.ask, 'Shall I make it as the U.S. map? (You can also name other years or another view.)');
  assert.deepEqual(s.data.options, ['a state map', 'a line chart'], 'a paired view needs a measured number and a prism has no setting: neither is offered');
  const clip = render(s.data.story);
  assert.deepEqual([clip.view, clip.start, clip.end], ['map', '2019-01', '2022-12']);
  const { r } = await saved(call, s.data.story, 'state unemployment');
  assert.equal(r.data.saved, true, JSON.stringify(r.data.errors));
});

test('the person\'s own view, state and years are used, and each story saves', async () => {
  const { call } = world();
  const line = await next(call, { kind: 'data_film', dataset: 'building permits', picture: 'line' });
  assert.equal(line.data.step, 'confirm_and_build');
  assert.deepEqual([render(line.data.story).view, render(line.data.story).start, render(line.data.story).settings.line_top_n], ['line', '1990', 6]);
  assert.match(line.text, /Tell the person: I'll use this data/);
  assert.equal((await saved(call, line.data.story, 'line film')).r.data.saved, true);
  const ohio = await next(call, { kind: 'data_film', dataset: 'building permits', place: 'Ohio', years: '2010 to 2020', picture: 'county_map' });
  assert.deepEqual(render(ohio.data.story).settings, { extent: { state: 'OH' } });
  assert.deepEqual([render(ohio.data.story).start, render(ohio.data.story).end], ['2010', '2020']);
  assert.match(ohio.text, /2010 to 2020; Ohio\./);
  assert.equal((await saved(call, ohio.data.story, 'ohio film')).r.data.saved, true);
  const early = await next(call, { kind: 'data_film', dataset: 'building permits', years: 'since 1995' });
  assert.equal(render(early.data.story).start, '2002', 'the map fails its checks before 2002');
  assert.match(early.text, /passes Ryagram's checks from 2002, so it starts there/);
  const months = await next(call, { kind: 'data_film', dataset: 'unemployment', years: '2020' });
  assert.deepEqual([render(months.data.story).start, render(months.data.story).end], ['2020-01', '2020-12']);
  const vague = await next(call, { kind: 'data_film', dataset: 'unemployment', years: 'the pandemic' });
  assert.match(vague.text, /Set the story's start and end to the years the person asked for/);
  assert.ok(!vague.text.includes('pandemic'), 'the words are not echoed');
});

test('a picture this data cannot be drawn as is asked about at once, not left to fail on the sheet', async () => {
  const { call } = world();
  const s = await next(call, { kind: 'data_film', dataset: 'building permits', picture: 'bars' });
  assert.equal(s.data.step, 'picture_not_for_data', s.text);
  assert.equal(s.data.reask, true);
  assert.equal(s.data.say, 'A ranked bar race is not ready yet. For now you can use a county map or a line chart.');
  assert.deepEqual(s.data.options, ['a county map', 'a line chart']);
});

test('a topic is matched only by an exact catalog phrase at the data\'s own level: nothing is swapped', () => {
  for (const [words, id] of [['permits', 'bps_county_permits'], ['County building permits', 'bps_county_permits'], ['U.S. state unemployment rate', 'bls_state_unemployment'], ['obesity by state', 'state_obesity_fastfood']]) assert.equal(matchDataset(words), id, words);
  for (const words of ['youth unemployment', 'gun permits', 'county unemployment', 'state building permits', 'median age', 'rent', 'work permits', '']) assert.equal(matchDataset(words), undefined, words);
  assert.equal(matchDataset('unemployment', 'county'), undefined, 'the person asked for counties and the data is by state');
  assert.equal(matchDataset('permits', 'county'), 'bps_county_permits');
  assert.equal(matchDataset(undefined), undefined);
});

test('a topic the catalog does not name still gets the questions, and no story is made up', async () => {
  const { call } = world();
  const s = await next(call, { kind: 'data_film', dataset: 'median age by state' });
  assert.equal(s.data.asking, 'scale');
  assert.equal(s.data.dataset_id, null);
  assert.equal(s.data.story, null);
  assert.equal(nextStep({ kind: 'data_film' }).asking, 'dataset', 'the topic is asked first');
  assert.equal(nextStep({ kind: 'data_film', scale: 'world' }).step, 'scale_not_drawn', 'a scale that is not drawn is said at once');
});

test('years are read only in plain forms', () => {
  assert.deepEqual(parseYears('2019'), { from: 2019, to: 2019 });
  assert.deepEqual(parseYears('2010 to 2020'), { from: 2010, to: 2020 });
  assert.deepEqual(parseYears('2010-2020'), { from: 2010, to: 2020 });
  assert.deepEqual(parseYears('since 2010'), { from: 2010, to: null });
  for (const w of ['2020 to 2010', 'the last ten years', 'around 2010', '1812']) assert.equal(parseYears(w), null, w);
  assert.equal(filmYears('bps_county_permits', 'map', undefined).start, '2002');
  assert.equal(filmYears('bps_county_permits', 'line', undefined).start, '1990');
});

test('after the contact sheet the answer goes on to the preview, with nothing to price or confirm', async () => {
  const { w, call } = world();
  const s = await next(call, { kind: 'data_film', dataset: 'unemployment' });
  const { id } = await saved(call, s.data.story, 'sheet');
  const sheet = await call('make_contact_sheet', { project_id: id });
  const job = w.users.get('u-a').jobs.find((j) => j.id === sheet.data.job_id);
  assert.ok(job, 'the fake world keeps the job');
  job.state = 'complete';
  const st = await call('job_status', { job_id: sheet.data.job_id });
  assert.match(st.text, /When the person is happy with the sheet, call make_preview: there is nothing to price or confirm first\./);
});
