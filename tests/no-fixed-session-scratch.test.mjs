// No NEW fixed D:/Ryagram-scratch/<folder> path in tests/ or tools/ code (WORKER 12-04, CC1 22:47 refill (2), RENDERER's 22:13 sweep).
// Tonight several tools wrote into another session's scratch by default (CC1 19:53: about 1250 left-over folders in CONNECT's). The scan is
// tools/fixed-scratch-scan.mjs; the known list tests/fixed-session-scratch-known.json may only shrink. The MUST-FAIL half plants files in a
// temp folder (the caller's TEMP) and proves the scan sees a code path, ignores comments and docstrings, and that the list can neither grow nor go stale.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { scan, compare, pyStrings, jsStrings } from '../tools/fixed-scratch-scan.mjs';

const RS = 'Ryagram-' + 'scratch';                   // built, so this file's own planted paths are not literals the scan would find
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const KNOWN = JSON.parse(fs.readFileSync(path.join(ROOT, 'tests', 'fixed-session-scratch-known.json'), 'utf8')).entries;

test('no new fixed D:/Ryagram-scratch/<folder> path in tests/ or tools/ code, and the known list is not stale', () => {
  const { over, stale } = compare(scan(ROOT), KNOWN);
  assert.deepEqual(over, [], 'NEW fixed scratch paths (use the caller\'s TEMP: tempfile.gettempdir() / os.tmpdir(), never a session folder):\n' + over.join('\n'));
  assert.deepEqual(stale, [], 'the known list is STALE (a path was removed): lower or delete these entries in tests/fixed-session-scratch-known.json:\n' + stale.join('\n'));
});

test('every known entry says why it is there', () => {
  for (const [k, e] of Object.entries(KNOWN)) {
    assert.ok(Number.isInteger(e.count) && e.count > 0 && typeof e.reason === 'string' && e.reason.length > 20, k);
  }
});

test('MUST-FAIL: the scan sees code paths, ignores comments and docstrings, and the list can neither grow nor go stale', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'no-fixed-scratch-'));
  try {
    fs.mkdirSync(path.join(dir, 'tests'));
    fs.mkdirSync(path.join(dir, 'tools'));
    fs.writeFileSync(path.join(dir, 'tests', 'planted.py'), [
      '"""Docstring: D:/@RS@/DOCS/x is only words here."""',
      'import os',
      '# comment: D:/@RS@/COMMENT/x',
      'BASE = os.environ.get("X") or r"D:\\@RS@\\PYRAW\\temp"',
      'OTHER = "D:\\\\@RS@\\\\PYESC\\\\temp"  # D:/@RS@/TAIL',
      'def f():',
      '    """Usage: D:/@RS@/FDOC"""',
      '    return call("D:/@RS@/PYARG/a", """D:/@RS@/PYTRIPLE/b""")',
      '',
    ].join('\n').replaceAll('@RS@', RS));
    fs.writeFileSync(path.join(dir, 'tools', 'planted.mjs'), [
      '// comment: D:/@RS@/JSCOMMENT/x',
      '/* block: D:/@RS@/JSBLOCK/x */',
      "const OUT = process.argv[2] || 'D:/@RS@/JSDEFAULT/shots';",
      'fs.rmSync(`D:\\\\@RS@\\\\JSTEMPLATE\\\\${x}`, { recursive: true });',
      '',
    ].join('\n').replaceAll('@RS@', RS));
    fs.writeFileSync(path.join(dir, 'tools', 'planted.cmd'), [
      '@echo off', 'rem D:\\@RS@\\CMDREM\\x', ':: D:\\@RS@\\CMDCOLON\\x', 'set OUT=D:\\@RS@\\CMDSET\\out', '',
    ].join('\r\n').replaceAll('@RS@', RS));
    fs.writeFileSync(path.join(dir, 'tools', 'planted.ps1'), [
      '<#', '.SYNOPSIS', '  Help: D:\\@RS@\\PSHELP\\x', '#>', '# D:\\@RS@\\PSHASH\\x', '$Base = "D:\\@RS@\\PSBASE\\temp"', '',
    ].join('\r\n').replaceAll('@RS@', RS));
    fs.writeFileSync(path.join(dir, 'tests', 'planted.sh'), ['#!/usr/bin/env bash', '# D:/@RS@/SHHASH/x', 'LOG=D:/@RS@/SHLOG/run', ''].join('\n').replaceAll('@RS@', RS));
    fs.writeFileSync(path.join(dir, 'tools', 'notes.txt'), 'D:/' + RS + '/TXT/x\n');           // not code: not scanned
    const got = scan(dir);
    assert.deepEqual(Object.keys(got).sort(), ['tests/planted.py:PYARG', 'tests/planted.py:PYESC', 'tests/planted.py:PYRAW', 'tests/planted.py:PYTRIPLE',
      'tests/planted.sh:SHLOG', 'tools/planted.cmd:CMDSET', 'tools/planted.mjs:JSDEFAULT', 'tools/planted.mjs:JSTEMPLATE', 'tools/planted.ps1:PSBASE'], JSON.stringify(got));
    const all = Object.fromEntries(Object.entries(got).map(([k, v]) => [k, { count: v, reason: 'x'.repeat(30) }]));
    assert.deepEqual(compare(got, all), { over: [], stale: [] });
    const lessOne = { ...all };
    delete lessOne['tools/planted.mjs:JSDEFAULT'];
    assert.equal(compare(got, lessOne).over.length, 1, 'a path not on the list must fail');
    const lower = { ...all, 'tests/planted.py:PYRAW': { count: 0.5, reason: 'x'.repeat(30) } };
    assert.equal(compare(got, lower).over.length, 1, 'more hits than listed must fail');
    const extra = { ...all, 'tools/gone.py:WEB': { count: 1, reason: 'x'.repeat(30) } };
    assert.equal(compare(got, extra).stale.length, 1, 'an entry whose path is gone must fail (the list only shrinks)');
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
  assert.deepEqual(pyStrings('x = 1  # "D:/' + RS + '/A"\n'), []);
  assert.deepEqual(jsStrings("a('b') // 'c'\n"), ['b']);
});
