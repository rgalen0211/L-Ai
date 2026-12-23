// Years a person asks for (CONNECT 12-23, CC2's review): held to the years the data has, said as they are built, never guessed from words that are not two years.
import test from 'node:test';
import assert from 'node:assert/strict';
import Ajv2020 from 'ajv/dist/2020.js';
import { makeCompile } from '../supabase/functions/connect-core/ajv_adapter.ts';
import { callTool } from '../supabase/functions/connect-core/dispatch.ts';
import { FakeWorld } from '../supabase/functions/connect-core/fake.ts';
import { dataYears, filmYears, parseYears, storyFor } from '../supabase/functions/connect-core/intake.ts';

const compile = makeCompile(Ajv2020);
const A = { tokenHash: 'h-a', userId: 'u-a', clientId: 'client-a' };
function world() {
  const w = new FakeWorld();
  w.addUser('u-a', 'user-a.example.test', 100); w.invite('u-a', 'client-a', ['read', 'write', 'render_free']);
  const env = { data: w.data('u-a'), policy: w.policy(), deps: { compile } };
  return { call: (name, args) => callTool(name, args, A, env) };
}
const ask = (call, dataset, years, extra = {}) => call('suggest_next_step', { kind: 'data_film', dataset, years, ...extra });
const render = (story) => { const c = story.sequence.clips.find((x) => x.kind === 'render'); return [c.view, c.start, c.end]; };
const LAST = new Date().getUTCFullYear() - 1;   // the last full year of a series that is still going

test('the data years are the engine record\'s, not the catalog window', () => {
  assert.deepEqual([dataYears('bls_state_unemployment').from, dataYears('bls_state_unemployment').to], [1976, LAST]);
  assert.deepEqual([dataYears('bps_county_permits').from, dataYears('bps_county_permits').to], [1990, 2024]);
  assert.deepEqual([dataYears('state_obesity_fastfood').from, dataYears('state_obesity_fastfood').to], [2011, 2023]);
  assert.equal(dataYears('bls_state_unemployment', new Date('2030-03-01')).words, '1976 onward, and 2029 is the last full year');
});

test('more years than the data has: said plainly, and only the covered ones are built', async () => {
  const { call } = world();
  const cases = [
    ['obesity', '1980 to 2030', {}, ['map', '2011', '2023'], 'You asked for 1980 to 2030; this data covers 2011 to 2023.'],
    ['building permits', '1980 to 2024', { picture: 'line' }, ['line', '1990', '2024'], 'You asked for 1980 to 2024; this data covers 1990 to 2024.'],
    ['building permits', '1980 to 2030', {}, ['map', '2002', '2024'], 'You asked for 1980 to 2030; this data covers 1990 to 2024. This map passes Ryagram\'s checks from 2002, so it starts there.'],
    ['unemployment', '1960 to 1990', {}, ['map', '1976-01', '1990-12'], `You asked for 1960 to 1990; this data covers 1976 onward, and ${LAST} is the last full year.`],
    ['unemployment', 'since 1970', {}, ['map', '1976-01', `${LAST}-12`], 'You asked for 1970 onward;'],
  ];
  for (const [topic, years, extra, built, words] of cases) {
    const s = await ask(call, topic, years, extra);
    assert.deepEqual(render(s.data.story), built, `${topic} ${years}`);
    assert.ok(s.text.includes(words), `${topic} ${years}: ${s.text}`);
    assert.doesNotMatch(s.text, /years you asked for/);
  }
});

test('years inside the data carry no note; "since" runs to the newest year and "all years" takes them all', async () => {
  const { call } = world();
  const inside = await ask(call, 'unemployment', '2000 to 2010');
  assert.deepEqual(render(inside.data.story), ['map', '2000-01', '2010-12']);
  assert.doesNotMatch(inside.text, /You asked for|this data covers/);
  assert.deepEqual(render((await ask(call, 'unemployment', 'since 2019')).data.story), ['map', '2019-01', `${LAST}-12`]);
  assert.deepEqual(render((await ask(call, 'obesity', 'all years')).data.story), ['map', '2011', '2023']);
  assert.deepEqual(render((await ask(call, 'building permits', 'between 2010 and 2012')).data.story), ['map', '2010', '2012']);
});

test('nothing the data has: no story, the covered years are said and two years are asked for', async () => {
  const { call } = world();
  for (const [topic, years, covers] of [['unemployment', '1960 to 1970', '1976 onward'], ['obesity', '1980 to 2000', '2011 to 2023'], ['building permits', 'since 2028', '1990 to 2024']]) {
    for (const extra of [{}, { picture: 'line' }]) {
      const s = await ask(call, topic, years, extra);
      assert.equal(s.data.step, 'years', `${topic} ${years}: ${s.text}`);
      assert.equal(s.data.story, null);
      assert.ok(s.text.includes(`This data covers ${covers}`) && s.text.includes('there is nothing to build for'), s.text);
      assert.equal(s.data.ask, 'Which first and last year do you want?');
      assert.doesNotMatch(s.text, /set_story|Already answered[^\n]*years/);
    }
  }
});

test('words that are not two years are asked about, never guessed, with or without a catalog dataset', async () => {
  const { call } = world();
  for (const years of ['1990s', 'last 10 years', 'before 2002', 'around 2010', '2020 to 2010', 'recent']) {
    assert.equal(parseYears(years), null, years);
    for (const [topic, extra] of [['building permits', {}], ['building permits', { picture: 'county_map' }], ['median age', { scale: 'county', place: 'Ohio', picture: 'county_map' }]]) {
      const s = await ask(call, topic, years, extra);
      assert.equal(s.data.step, 'years', `${years} ${topic}: ${s.text}`);
      assert.equal(s.data.story, null);
      assert.ok(s.text.includes('I could not read which years you mean.'), s.text);
      assert.match(s.text, /Build nothing yet\./);
      assert.doesNotMatch(s.text, /Already answered[^\n]*years/);
    }
  }
});

test('a story saved by hand outside the data is kept as sent and said', async () => {
  const { call } = world();
  const p = await call('create_project', { title: 'years' });
  const save = (story) => call('set_story', { project_id: p.data.project_id, story });
  const story = (id, start, end, view = 'line') => storyFor(id, { view }, { start, end });
  const wide = story('state_obesity_fastfood', '1980', '2030');
  const r = await save(wide);
  assert.equal(r.data.saved, true, JSON.stringify(r.data.errors));
  assert.match(r.text, /covers 2011 to 2023; this story asks for 1980 to 2030, and there are no figures outside what it covers\. The story was saved as you sent it\./);
  assert.deepEqual((await call('get_story', { project_id: p.data.project_id })).data.story, wide);
  assert.match((await save(story('bls_state_unemployment', '1960-01', '1970-12'))).text, /covers 1976 onward/);
  for (const fine of [story('state_obesity_fastfood', '2011', '2023'), story('bls_state_unemployment', '1976-01', `${LAST + 1}-10`), story('bps_county_permits', '1990', '2024')]) {
    assert.doesNotMatch((await save(fine)).text, /no figures outside/);
  }
});
