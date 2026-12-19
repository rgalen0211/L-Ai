// The sample film for new accounts (Ryan 12-18): ONE ready-made draft film of public housing data in My films to play with, made only for an account that never had a
// project, opened on the new builder's screen 3 (view picker, settings, the live editor with its Look panel), deletable, never coming back. The data calls here are the
// REAL guided-builder function (describe, compile) behind a fake account; the sample's story also goes through the worker's own validate_story (RYAGRAM_ENGINE_STORY).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import vm from 'node:vm';
import { spawnSync } from 'node:child_process';
import { handle } from '../supabase/functions/guided-builder/builder.ts';

const read = f => fs.readFileSync(new URL(`../${f}`, import.meta.url), 'utf8');
const ORIGIN = 'https://uselai.com';
const deps = { allowedOrigins: [ORIGIN], verifyUser: async jwt => (jwt === 'good' ? { id: 'u1' } : null) };
async function call(body) {
  const r = await handle(new Request('https://x.supabase.co/functions/v1/guided-builder', { method: 'POST',
    headers: { origin: ORIGIN, authorization: 'Bearer good', 'content-type': 'application/json' }, body: JSON.stringify(body) }), deps);
  const j = await r.json();
  if (r.status !== 200) throw Object.assign(new Error(j.error || 'refused'), { errors: j.errors });
  return j;
}
function flow(extra = {}) {
  const win = { ...extra };
  vm.runInNewContext(read('assets/app-builder-flow.js'), { window: win, document: undefined, location: { search: '', hash: '' }, console, URLSearchParams });
  return win.ryagramBuilderFlow;
}
// a fake account: its projects (archived ones too), its notes, and the real function for describe and compile
function account({ projects = [], seen = {}, describe, compile, failSave = false } = {}) {
  const db = { projects: projects.map(p => ({ ...p })), versions: [], notes: { ...seen }, calls: [] };
  let n = 0;
  const id = () => `00000000-0000-4000-8000-${String(++n).padStart(12, '0')}`;
  const data = {
    async noteSeen(k) { db.calls.push('noteSeen'); return !!db.notes[k]; },
    async markNoteSeen(k) { db.calls.push('markNoteSeen'); db.notes[k] = '2026-12-19'; },
    async everHadProject() { db.calls.push('everHadProject'); return db.projects.length > 0; },
    builderDescribe: describe || (ds => call({ action: 'describe', dataset: ds })),
    builderCompile: compile || (request => call({ action: 'compile', request })),
    async createProject(title) {
      await new Promise(r => setTimeout(r, 5));
      const project = { id: id(), title, archived_at: null }, version = { id: id(), project_id: project.id, number: 1, state: 'draft', story_spec: {} };
      db.projects.push(project); db.versions.push(version);
      return { project, version };
    },
    async saveStory(vid, story) { if (failSave) throw new Error('save failed'); db.versions.find(v => v.id === vid).story_spec = story; },
  };
  return { db, data };
}

test('NEW ACCOUNT: one sample film of county housing permits as lines, a draft (no job, no credit), and the account is marked', async () => {
  const F = flow(), { db, data } = account();
  const made = await F.ensureSample(data);
  assert.ok(made && made.project && made.version);
  assert.equal(db.projects.length, 1);
  assert.equal(db.projects[0].title, F.SAMPLE.title);
  assert.equal(F.SAMPLE.dataset, 'bps_county_permits');
  const clip = db.versions[0].story_spec.sequence.clips.find(c => c.kind === 'render');
  assert.equal(clip.dataset, 'bps_county_permits');
  assert.equal(clip.view, 'line', 'lines: the one view both the catalog and the engine allow for this data');
  assert.equal(db.versions[0].state, 'draft');
  assert.equal(db.notes.sample_film, '2026-12-19');
  assert.deepEqual(db.calls.slice(0, 2), ['noteSeen', 'everHadProject'], 'the account is checked before anything is made');
  assert.doesNotMatch(JSON.stringify(db.versions[0].story_spec), /youtu/i, 'not a film already on YouTube');
});

test('ONCE: an account that ever had a project (even only archived ones), or already had the sample, gets none; two pages at once make one', async () => {
  for (const projects of [[{ id: 'a', title: 'Mine', archived_at: null }], [{ id: 'b', title: 'Old', archived_at: '2026-12-01' }]]) {
    const F = flow(), { db, data } = account({ projects });
    assert.equal(await F.ensureSample(data), null);
    assert.equal(db.projects.length, 1, 'nothing made');
  }
  const F = flow(), { db, data } = account({ seen: { sample_film: '2026-12-18' } });
  assert.equal(await F.ensureSample(data), null);
  assert.equal(db.projects.length, 0, 'a deleted sample (account note kept) never comes back, even if the projects were gone');
  const G = flow(), two = account();
  const [x, y] = await Promise.all([G.ensureSample(two.data), G.ensureSample(two.data)]);
  assert.equal(two.db.projects.length, 1, 'two calls at once make one film');
  assert.equal(x, y);
  assert.equal(await G.ensureSample(two.data), null, 'and a later call makes none');
});

test('FAILURES: a refused describe or compile makes no film at all; a failed save is thrown for the page to ignore', async () => {
  const F = flow();
  const noDesc = account({ describe: async () => { throw new Error('down'); } });
  await assert.rejects(F.ensureSample(noDesc.data), /down/);
  assert.equal(noDesc.db.projects.length, 0);
  const noComp = account({ compile: async () => { throw new Error('refused'); } });
  await assert.rejects(F.ensureSample(noComp.data), /refused/);
  assert.equal(noComp.db.projects.length, 0, 'the compile comes before the project');
  const noData = account({ describe: async () => ({ dataset: null }) });
  assert.equal(await F.ensureSample(noData.data), null);
  assert.equal(noData.db.projects.length, 0);
  const noView = account({ describe: async () => ({ dataset: { id: 'x', film_types: ['bars'] }, view_fields: { views: { lines: { ok: false }, us: { ok: false } } } }) });
  assert.equal(await F.ensureSample(noView.data), null, 'no view the page could open: no sample');
  const noSave = account({ failSave: true });
  await assert.rejects(F.ensureSample(noSave.data), /save failed/);
  assert.equal(noSave.db.notes.sample_film, undefined, 'not marked when it failed; the project made already stops a second one');
  assert.equal(await F.ensureSample(noSave.data), null);
  assert.equal(noSave.db.projects.length, 1);
});

test('ADDRESS: screen 3 opens a film from My films with film=<project>; anything that is not a project id is dropped', () => {
  const F = flow();
  const pid = '12345678-1234-4123-8123-123456789abc';
  assert.equal(F.sampleHref(pid), `#/make/edit?ds=bps_county_permits&film=${pid}`);
  assert.equal(F.parse(F.sampleHref(pid)).film, pid);
  assert.equal(F.parse(F.sampleHref(pid)).ds, 'bps_county_permits');
  assert.equal(F.parse('#/make/edit?ds=bps_county_permits&film=../x').film, '');
  assert.equal(F.parse('#/make/edit?ds=bps_county_permits').film, '');
  assert.equal(F.isSample({ title: F.SAMPLE.title }), true);
  assert.equal(F.isSample({ title: 'My own housing film' }), false);
  assert.equal(F.isSample(null), false);
});

test('PAGES: My films marks the sample, opens it on screen 3 and offers Delete (archive, with a confirm); the home and My films make it first; "Welcome" stays for a new account', () => {
  const films = read('assets/app-films.js'), lib = read('assets/app-library.js'), fl = read('assets/app-builder-flow.js'), dataJs = read('assets/app-data.js');
  assert.match(films, /if \(BF && BF\.isSample && BF\.flagOn\(\)\) for \(const r of made\) if \(r\.film && BF\.isSample\(r\.film\.project\)\) \{ r\.sample = true; r\.href = BF\.sampleHref\(r\.id\); \}/);
  assert.match(films, /if \(!confirm\(window\.ryagramBuilderFlow\.SAMPLE\.confirm\)\) return;/);
  assert.match(films, /await data\.archiveProject\(r\.id\); await load\(\);/);
  assert.match(lib, /function mount\(root, data\) \{[\s\S]{0,400}async function sampleNow\(\) \{\s+if \(!\(flowOn\(\) && window\.ryagramSwitches\?\.featureOn\('liveEditor'\) === true\)\) return;/);
  assert.match(lib, /async function libraryView\(\) \{\s+await sampleNow\(\);\s+const projects = await data\.listProjects\(\);/);
  assert.match(lib, /\{ await sampleNow\(\); view = await filmsUi\(\)\.filmsView\(/);
  assert.match(lib, /ownFilms \? 'Welcome back' : 'Welcome'/);
  assert.match(dataJs, /async everHadProject\(\) \{\s+const rows = await run\(client\.from\('projects'\)\.select\('id'\)\.limit\(1\)/);
  assert.doesNotMatch(dataJs.match(/async everHadProject\(\) \{[\s\S]*?\n\s+\},/)[0], /archived_at/, 'archived projects count: a deleted sample never comes back');
  // screen 3 on a film from My films: its own film, never a new draft; a deleted or foreign film is refused in words
  assert.match(fl, /if \(a\.film && !film\) return \[steps\(3\), h\('h1', \{ tabindex: '-1' \}, 'That film is not available'\)/);
  assert.match(fl, /if \(film\) \{\s+\/\/ the film from My films/);
  assert.match(fl, /window\.ryagramJobs\.versionTakesJobs\(last\.state\) \? last : await data\.createVersion\(film\.project\.id, last\.id\)/);
});

test('WORKER: the sample\'s story passes the worker\'s own validate_story (RYAGRAM_ENGINE_STORY)', async (t) => {
  const engine = process.env.RYAGRAM_ENGINE_STORY;
  if (!engine || !fs.existsSync(`${engine}/ryagram/worker/schema.py`)) { t.skip('RYAGRAM_ENGINE_STORY is not set to a Ryagram tree with ryagram/worker/schema.py: NOT RUN'); return; }
  const F = flow(), { db, data } = account();
  await F.ensureSample(data);
  const file = path.join(process.env.TEMP || os.tmpdir(), 'builder-sample-film-story.jsonl');
  fs.writeFileSync(file, JSON.stringify({ ds: F.SAMPLE.dataset, choice: { view: 'line' }, offered: true, story: db.versions[0].story_spec }) + '\n');
  const r = spawnSync('py', ['-I', '-B', 'tools/check-builder-stories.py', '--engine', engine, file], { cwd: new URL('..', import.meta.url), encoding: 'utf8', env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' } });
  assert.equal(r.status, 0, r.stdout.slice(-2000) + r.stderr.slice(-1000));
  assert.equal(JSON.parse(r.stdout.slice(0, r.stdout.lastIndexOf('}') + 1)).stories, 1);
});
