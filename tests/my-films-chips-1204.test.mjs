// WEB 12-04 (Ryan's task 4, paper WEB-MY-FILMS-LIBRARY-1202.md section 1): ONE My films with chips All / Data films / Compilations, a kind label on every row,
// compilation requests shown beside data films. Words are FOR RYAN'S YES. Browser stitch (no new server read).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const read = p => fs.readFileSync(path.join(here, '..', p), 'utf8');
const ctx = { Math, Number, String, Object, Array, JSON, Date, Error, Promise, Set, Map, setTimeout, clearTimeout }; ctx.window = ctx; vm.createContext(ctx);
for (const f of ['assets/app-jobs.js', 'assets/app-films.js', 'assets/app-compilations.js']) vm.runInContext(read(f), ctx);
const F = ctx.ryagramFilms, J = ctx.ryagramJobs, C = ctx.ryagramCompilations, W = x => JSON.parse(JSON.stringify(x));
const req = (id, title, run, t = '2026-12-01T09:00:00Z', request = {}) => ({ project_id: id, title, updated_at: t, request: { phrase: 'x', search: 'every', folders: ['A'], ...request }, run });

test('the address picks the chip: #/films, #/films/data, #/films/compilations, nothing else', () => {
  assert.equal(F.kindFromHash('#/films'), 'all'); assert.equal(F.kindFromHash('#/films/data'), 'data'); assert.equal(F.kindFromHash('#/films/compilations'), 'compilations');
  for (const bad of ['#/films/other', '#/films/', '#/films/data/x', '#/', '', undefined]) assert.equal(F.kindFromHash(bad), null, String(bad));
});

test('a compilation row: kind, state from the run the computer reported, counts only, where it was made', () => {
  const none = W(F.compRowFor(req('c1', 'Rent'), C));
  assert.deepEqual([none.kind, none.status, none.word], ['compilation', 'waiting', 'Waiting']);
  assert.equal(none.href, '#/d/compilations'); assert.equal(none.where, '');
  const making = W(F.compRowFor(req('c2', 'T', { state: 'matching', matches: 3 }), C));
  assert.equal(making.status, 'making');
  const done = W(F.compRowFor(req('c3', 'T', { state: 'done', matches: 5, clips: 5, film_seconds: 40 }), C));
  assert.deepEqual([done.status, done.word, done.where], ['ready', 'Ready', 'Made on your PC']);
  assert.match(done.why, /5 matches/);
  const failed = W(F.compRowFor(req('c4', 'T', { state: 'failed', error_code: 'not_said' }), C)); assert.equal(failed.status, 'failed');
  const stale = W(F.compRowFor(req('c5', 'T', { state: 'stale' }), C)); assert.equal(stale.status, 'failed');
  const old = W(F.compRowFor(req('c6', 'T', { state: 'done', current: false }), C)); assert.equal(old.status, 'waiting', 'a run of an older save is not shown as this one');
  const unknown = W(F.compRowFor(req('c7', 'T', { state: 'mystery' }), C)); assert.equal(unknown.status, 'waiting', 'an unknown state never invents progress');
  const song = W(F.compRowFor(req('c8', 'T', null, undefined, { song: true }), C)); assert.equal(song.why, C.WORDS.songRow);
});

test('a data film row says Data film; the chips count each kind; the filter keeps only that kind', () => {
  const data = W(F.rowsFor([{ project: { id: 'p1', title: 'Rent', updated_at: '2026-12-01T10:00:00Z' }, version: null, jobs: [] }], J));
  assert.equal(data[0].kind, 'data');
  const all = F.sorted(data.concat(W(F.compRowsFor([req('c1', 'A'), req('c2', 'B', { state: 'done' })], C))));
  const chips = W(F.chipsFor(all));
  assert.deepEqual(chips.map(c => [c.kind, c.label, c.count, c.href]), [['all', 'All', 3, '#/films'], ['data', 'Data films', 1, '#/films/data'], ['compilations', 'Compilations', 2, '#/films/compilations']]);
  assert.equal(F.filterRows(all, 'data').length, 1); assert.equal(F.filterRows(all, 'compilations').length, 2); assert.equal(F.filterRows(all, 'all').length, 3);
});

test('rows that need the person come first across both kinds', () => {
  const rows = F.sorted([...W(F.compRowsFor([req('c1', 'Ready', { state: 'done' }), req('c2', 'Broke', { state: 'failed' })], C)),
    ...W(F.rowsFor([{ project: { id: 'p', title: 'Idle', updated_at: '2026-12-02T00:00:00Z' }, version: null, jobs: [] }], J))]);
  assert.deepEqual(rows.map(r => r.title), ['Broke', 'Ready', 'Idle']);
});

test('the words are the paper’s, and the page still builds nothing from the server except text', () => {
  const src = read('assets/app-films.js');
  for (const w of ["noFilms: 'Nothing here yet. Start something from the top bar.'", "chipAll: 'All'", "chipData: 'Data films'", "chipCompilations: 'Compilations'", "madeOnPc: 'Made on your PC'",
    "noCompilations: 'No compilations yet. Say a phrase in Compilations and Ryagram finds it in your own videos.'"]) assert.ok(src.includes(w), w);
  assert.ok(!/innerHTML|insertAdjacentHTML|eval\(|fetch\(|localStorage/.test(src));
  assert.ok(!/—|–/.test(src.slice(src.indexOf('const WORDS'), src.indexOf('const READY_WORD'))), 'no dashes in the words');
});

test('compilation rows are read only behind the account’s Compilations switch, a failed read leaves the data films, and a compilation project is not listed twice', () => {
  const src = read('assets/app-films.js');
  assert.match(src, /featureOn\('compilations'\) === true && typeof data\.myCompilationRequests === 'function'/);
  assert.match(src, /catch \{ reqs = \[\]; \}/);
  assert.match(src, /!\(f && f\.project && mine\.has\(f\.project\.id\)\)/);
});

test('wiring: the router sends all three addresses to the view, the chips are links with the chosen one marked, the stamps and the css are in', () => {
  const lib = read('assets/app-library.js'), html = read('app/index.html'), css = read('assets/app-site.css');
  assert.match(lib, /filmsView\(onStop, window\.ryagramFilms\.kindFromHash\(hash\)\)/);
  assert.match(read('assets/app-films.js'), /'aria-current': 'page'/);
  assert.match(html, /app-films\.js\?v=20261206tr1/); assert.match(html, /app-library\.js\?v=20261206tr1/); assert.match(html, /app-site\.css\?v=20261204mf1/);
  assert.match(css, /\.films-chip\{[^}]*min-height:44px/);
});
