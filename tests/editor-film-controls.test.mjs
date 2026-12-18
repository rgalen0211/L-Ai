// The data-film editor suite (RENDERER 12-15): fades, transition speed, title place, layers (borders, glow, insets) in the SAME Look panel, and the person's AI through the same keys.
// The keys are one set in four places (page core, TypeScript twin, migration rows, panel rows); none of them touches the data; a bad value is refused by the core and by the twin alike.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const read = p => fs.readFileSync(path.join(here, '..', p), 'utf8');
const ctx = { Math, Number, String, Object, Array, JSON, parseFloat, isFinite, Error, encodeURIComponent };
ctx.window = ctx; ctx.globalThis = ctx; vm.createContext(ctx);
for (const f of ['assets/preview/look-draw.js', 'assets/app-editor-core.js', 'assets/app-editor-data.js']) vm.runInContext(read(f), ctx);
const E = ctx.ryagramEditor, D = ctx.ryagramEditorData, RL = ctx.RyagramLook;
const CASES = JSON.parse(read('tests/edit-op-cases.json'));
const NEW = CASES.film_look_keys;
const bundle = JSON.parse(read('tests/fixtures/look-bundle-synthetic.json'));
const mk = () => new E.Editor({ look: {}, clips: [], duration: 0 });
const GOOD = { 'sequence.transition': 'fade', 'sequence.transition_seconds': 1.5, 'title.fade': 0.8, 'title.align': 'left', 'layout.insets': false, 'state.perimeter_glow': 0 };
const BAD = { 'sequence.transition': 'wipe', 'sequence.transition_seconds': 3.1, 'title.fade': 2.01, 'title.align': 'right', 'layout.insets': 'no', 'state.perimeter_glow': 1.5 };

test('the six film-control keys are the same in the page core, the panel rows, the TypeScript twin and the migration', () => {
  assert.equal(NEW.length, 6);
  const ed = mk();
  for (const k of NEW) assert.equal(ed.do({ op: 'set_look', key: k, value: GOOD[k] }).ok, true, k);
  const rowKeys = D.FILM_ROWS.map(r => r.key).filter(k => k !== 'state.outline_width');
  assert.deepEqual([...rowKeys].sort(), [...NEW].sort());
  const ts = read('supabase/functions/connect-core/edit_state.ts');
  const mig = read('supabase/migrations/20261213000400_film_control_look_keys.sql');
  for (const k of NEW) { assert.ok(ts.includes(`key: "${k}"`), `${k} in the twin`); assert.ok(mig.includes(`('${k}',`), `${k} in the migration`); }
  assert.ok(/stand_in/.test(mig) && /on conflict \(key\) do nothing/.test(mig), 'idempotent rows');
  assert.ok(fs.existsSync(path.join(here, '..', 'supabase/rollbacks/20261213000400_film_control_look_keys_rollback.sql')));
});

test('every good value is accepted and every out-of-range or wrong-shaped value is refused, by the page core', () => {
  for (const k of NEW) {
    const ed = mk();
    assert.equal(ed.do({ op: 'set_look', key: k, value: GOOD[k] }).ok, true, k);
    assert.equal(ed.state.look[k], GOOD[k]);
    const bad = mk(); const r = bad.do({ op: 'set_look', key: k, value: BAD[k] });
    assert.equal(r.ok, false, `${k} refused ${BAD[k]}`); assert.equal(bad.state.look[k], undefined);
  }
});

test('the person\'s AI and the panel make the same ops: set_look / unset_look, one undo each, nothing else changes', () => {
  const ed = mk(); const before = JSON.stringify(ed.state.clips);
  ed.do({ op: 'set_look', key: 'title.align', value: 'left' }); ed.do({ op: 'set_look', key: 'sequence.transition', value: 'crossfade' });
  assert.equal(ed.state.look['title.align'], 'left');
  ed.undo(); assert.equal(ed.state.look['sequence.transition'], undefined); assert.equal(ed.state.look['title.align'], 'left');
  ed.do({ op: 'unset_look', key: 'title.align' }); assert.equal(ed.state.look['title.align'], undefined);
  assert.equal(JSON.stringify(ed.state.clips), before, 'the data and clips are untouched');
});

test('clipLook turns the look into the worker\'s own fields; a transition with seconds and no kind says crossfade', () => {
  assert.deepEqual(JSON.parse(JSON.stringify(D.clipLook({ 'sequence.transition': 'fade', 'sequence.transition_seconds': 1.5, 'title.fade': 0.8, 'title.align': 'left', 'layout.insets': false }))),
    { transition: { kind: 'fade', seconds: 1.5 }, title: { fade: 0.8, align: 'left' }, state_insets: false });
  assert.deepEqual(JSON.parse(JSON.stringify(D.clipLook({ 'sequence.transition_seconds': 2 }).transition)), { kind: 'crossfade', seconds: 2 });
  assert.deepEqual(JSON.parse(JSON.stringify(D.clipLook({}))), { title: {} });
  // the values it produces are inside the worker schema's ranges (ENGINE 64498080: transition seconds 0-3, title fade 0-2, align centre|left)
  const o = D.clipLook(GOOD); assert.ok(o.transition.seconds <= 3 && o.title.fade <= 2 && ['center', 'left'].includes(o.title.align));
});

test('honesty: the film controls never change the picture of the data, colours still do, and glow 0 reaches the drawer', () => {
  const base = D.pictureFor(RL, bundle, 0.5, {});
  for (const k of ['sequence.transition', 'sequence.transition_seconds', 'title.fade', 'title.align', 'layout.insets']) assert.equal(D.pictureFor(RL, bundle, 0.5, { [k]: GOOD[k] }).src, base.src, k);
  assert.notEqual(D.pictureFor(RL, bundle, 0.5, { 'page.background': '#ffffff' }).src, base.src);
  assert.equal(RL.lookFromStory(D.story({ 'state.perimeter_glow': 0 })).look.glow, false);
  assert.ok(!D.story({ 'state.perimeter_glow': 0 }).style_overrides.state.outline_width, 'glow alone sets no border width');
});

test('toggles: a layer is the film\'s own until hidden; only hidden values are saved', () => {
  const row = k => D.FILM_ROWS.find(r => r.key === k);
  assert.equal(D.toggleOn(row('state.outline_width'), {}), true);
  assert.equal(D.toggleOn(row('state.outline_width'), { 'state.outline_width': 0 }), false);
  assert.equal(D.toggleOn(row('state.outline_width'), { 'state.outline_width': 2 }), true);
  assert.equal(D.toggleOn(row('layout.insets'), { 'layout.insets': false }), false);
  assert.equal(D.toggleOn(row('state.perimeter_glow'), { 'state.perimeter_glow': 0 }), false);
  assert.equal(D.toggleOn(row('state.perimeter_glow'), { 'state.perimeter_glow': 0.4 }), true);
});

test('the sketch follows the keys: cut is instant, a fade lasts the seconds set, the title sits left or centre', () => {
  assert.deepEqual(JSON.parse(JSON.stringify(D.sketchOf({}))), { kind: 'cut', seconds: 0, titleFade: 0.5, align: 'center', insets: true });
  const s = D.sketchOf({ 'sequence.transition': 'fade', 'sequence.transition_seconds': 2, 'title.align': 'left', 'title.fade': 1, 'layout.insets': false });
  assert.deepEqual(JSON.parse(JSON.stringify(s)), { kind: 'fade', seconds: 2, titleFade: 1, align: 'left', insets: false });
  assert.equal(D.sketchOf({ 'sequence.transition': 'cut', 'sequence.transition_seconds': 2 }).seconds, 0);
});

test('wiring: both Look panels show the controls, labels and legend are named as waiting, words are plain and ASCII source', () => {
  const src = read('assets/app-editor.js');
  assert.match(src, /\.\.\.rows, \.\.\.filmControls\(\)/); assert.match(src, /'waiting for the engine'\)\)\)\), \.\.\.filmControls\(\),/);
  assert.deepEqual([...D.FILM_WAITING], ['Place names (labels)', 'Colour key (legend)', 'Caption position']);
  for (const f of ['supabase/migrations/20261213000400_film_control_look_keys.sql', 'supabase/rollbacks/20261213000400_film_control_look_keys_rollback.sql']) assert.equal([...read(f)].filter(c => c.charCodeAt(0) > 126 || (c.charCodeAt(0) < 32 && !'\n\r\t'.includes(c))).length, 0, f);
  // the page files keep their own non-ASCII lines (curly apostrophes in older words); the lines this change added are ASCII and hold no control character
  for (const f of ['assets/app-editor-core.js', 'assets/app-editor-data.js', 'assets/app-editor.js', 'assets/app-editor.css']) assert.equal([...read(f)].filter(c => c.charCodeAt(0) < 32 && !'\n\r\t'.includes(c)).length, 0, f);
  assert.ok(!/(Ryagram)/.test(D.FILM_ROWS.map(r => r.label).join(' ')));
});

test('the live play (RENDERER 12-18): the title fades in over its fade, holds, then the scene change runs its seconds; a cut is instant, a fade goes through black', () => {
  const sk = (o) => D.sketchOf(o), at = (s, t) => D.motionAt(s, t);
  const f = sk({ 'sequence.transition': 'fade', 'sequence.transition_seconds': 2, 'title.fade': 1, 'title.align': 'left' });
  assert.deepEqual(JSON.parse(JSON.stringify(D.motionPlan(f))), { t0: 1.8, total: 4.4 });
  assert.equal(at(f, 0).title, 0); assert.equal(at(f, 0.5).title, 0.5); assert.equal(at(f, 1).title, 1); assert.equal(at(f, 1.5).phase, 'title held');
  assert.equal(at(f, 1.8).a, 1); assert.equal(at(f, 2.8).a, 0); assert.equal(at(f, 2.8).b, 0); assert.equal(at(f, 3.8).b, 1); assert.equal(at(f, 4.4).phase, 'done');
  const c = sk({ 'sequence.transition': 'crossfade', 'sequence.transition_seconds': 2 }), m = at(c, c.titleFade + 0.8 + 1);
  assert.ok(Math.abs(m.a - 0.5) < 1e-9 && Math.abs(m.b - 0.5) < 1e-9);
  const k = sk({}); assert.equal(at(k, 1.29).b, 0); assert.equal(at(k, 1.3).b, 1); assert.equal(at(k, 1.3).a, 0);
  const slow = D.motionPlan(sk({ 'sequence.transition': 'crossfade', 'sequence.transition_seconds': 3 })).total, quick = D.motionPlan(sk({ 'sequence.transition': 'crossfade', 'sequence.transition_seconds': 0.5 })).total;
  assert.ok(slow > quick, 'a longer scene change makes a longer play');
});

test('the live play is wired: a Play button, a clock, one play after a motion change, still under reduced motion', () => {
  const src = read('assets/app-editor.js');
  for (const t of ["DD.motionAt(sk, t)", "id: 'le-sk-play'", 'lastMotion !== key', 'stopLastSketch', 'requestAnimationFrame', 'Play the opening and a scene change']) assert.ok(src.includes(t) || src.includes(t.replace('!==', '!== ')), t);
  assert.match(src, /still\) \{ show\(plan\.total\)/);
});
