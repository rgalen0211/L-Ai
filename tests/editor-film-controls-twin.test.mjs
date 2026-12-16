// The TypeScript twin (supabase/functions/connect-core/edit_state.ts) agrees with the page core on the six film-control keys: the same good values pass, the same bad ones are refused, and
// the AI's tool (set_look) can reach them. Needs no packages (the shared-cases test connect-edit-tools.test.mjs needs ajv).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { opProblem, LOOK_KEYS } from '../supabase/functions/connect-core/edit_state.ts';

const here = path.dirname(fileURLToPath(import.meta.url));
const ctx = { Math, Number, String, Object, Array, JSON, parseFloat, isFinite, Error }; ctx.window = ctx; vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(here, '..', 'assets/app-editor-core.js'), 'utf8'), ctx);
const E = ctx.ryagramEditor;
const NEW = JSON.parse(fs.readFileSync(path.join(here, 'edit-op-cases.json'), 'utf8')).film_look_keys;
const VALUES = {
  'sequence.transition': { good: ['cut', 'crossfade', 'fade'], bad: ['wipe', '', 3, null] },
  'sequence.transition_seconds': { good: [0, 1.5, 3], bad: [-0.1, 3.1, '2', null] },
  'title.fade': { good: [0, 0.8, 2], bad: [-1, 2.01, '1'] },
  'title.align': { good: ['center', 'left'], bad: ['right', 'Left', 1] },
  'layout.insets': { good: [true, false], bad: ['true', 0, 1, null] },
  'state.perimeter_glow': { good: [0, 0.5, 1], bad: [1.01, -0.2, '1'] }
};
test('page core and TypeScript twin accept and refuse exactly the same values for the six film-control keys', () => {
  assert.deepEqual(Object.keys(VALUES).sort(), [...NEW].sort());
  for (const [key, { good, bad }] of Object.entries(VALUES)) {
    for (const value of good) {
      assert.equal(opProblem('data', { op: 'set_look', key, value }), null, `twin accepts ${key}=${value}`);
      assert.equal(E.check(E.newState({ look: {} }), { op: 'set_look', key, value }), null, `core accepts ${key}=${value}`);
    }
    for (const value of bad) {
      assert.notEqual(opProblem('data', { op: 'set_look', key, value }), null, `twin refuses ${key}=${value}`);
      assert.equal(typeof E.check(E.newState({ look: {} }), { op: 'set_look', key, value }), 'string', `core refuses ${key}=${value}`);
    }
    assert.equal(opProblem('data', { op: 'unset_look', key }), null);
  }
  assert.equal(LOOK_KEYS.length, 15);
  assert.notEqual(opProblem('data', { op: 'set_look', key: 'title.caption_position', value: 'left' }), null, 'a key the worker has no field for is still refused');
});
