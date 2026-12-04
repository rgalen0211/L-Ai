// WEB 12-04: the "Why an app?" line is the same words on /download/ and on the Account card (FOR RYAN'S YES: the coordinator's draft, Ryan 12-04 07:5x).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
const read = p => fs.readFileSync(new URL('../' + p, import.meta.url), 'utf8');
const WORDS = `Ryagram's app does the heavy lifting on your own computer, so your videos never leave it: nothing is uploaded, there are no file-size limits, and it's free to run. Your AI plans the film; the app finds the moments in your own library and builds it.`;
test('the Account card carries the line', () => { assert.ok(read('assets/app-device.js').includes(WORDS)); });
test('the download page carries the same line', () => { assert.ok(read('download/index.html').includes(WORDS)); });
test('the folder field is optional on the Compilations page', () => {
  const src = read('assets/app-compilations.js');
  assert.ok(!src.includes('Name at least one folder'));
  assert.ok(src.includes('(optional) Give each a short name'));
});
