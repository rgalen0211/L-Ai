// get_help for the person's AI (CONNECT 2026-12-05, Ryan's help idea; joint plan WORKER + WEB + CONNECT, proposals/HELP-SOURCE-JOINT-PLAN-1205.md): the tool through the REAL dispatch, scope gate and argument check.
// CC1's checks (21:07): it reads only the one help source, returns entries and the help address, never echoes or stores the pasted message. Plus: the steps are the source's words and nothing else, an unknown message never gets an invented step,
// the platform filter holds, the stop entries carry no way round, the copy inside the connector equals help-source/setup-help.json, and the listing says read-only.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import Ajv2020 from 'ajv/dist/2020.js';
import { makeCompile } from '../supabase/functions/connect-core/ajv_adapter.ts';
import { callTool } from '../supabase/functions/connect-core/dispatch.ts';
import { FakeWorld } from '../supabase/functions/connect-core/fake.ts';
import { TOOLS } from '../supabase/functions/connect-core/tools.ts';
import { toolList, INSTRUCTIONS } from '../supabase/functions/connect-core/mcp.ts';
import { HELP_SOURCE } from '../supabase/functions/connect-core/help_source.ts';
import { HELP_MESSAGE_MAX } from '../supabase/functions/connect-core/help_tools.ts';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const SOURCE = JSON.parse(fs.readFileSync(path.join(root, 'help-source/setup-help.json'), 'utf8'));
const compile = makeCompile(Ajv2020);

function world() {
  const w = new FakeWorld();
  const mk = (id, scopes) => { w.addUser(id, id + '@example.test', 100); w.invite(id, 'client-' + id, scopes); return { tokenHash: 'h-' + id, userId: id, clientId: 'client-' + id }; };
  const A = mk('u-a', ['read']);
  const W = mk('u-w', ['write']);                                                              // no read permission
  // a data layer that fails the test the moment get_help touches it: the tool reads nothing of the person's
  const touched = [];
  const spy = new Proxy({}, { get: (_t, k) => { touched.push(String(k)); throw new Error('get_help must not read account or project data: ' + String(k)); } });
  const env = (p, data) => ({ data: data ?? w.data(p.userId), policy: w.policy(), deps: { compile } });
  const call = (p, args = {}) => callTool('get_help', args, p, env(p));
  const callSpy = (p, args = {}) => callTool('get_help', args, p, env(p, spy));
  return { w, A, W, call, callSpy, touched };
}
const ALL_STEPS = new Set(SOURCE.entries.flatMap((e) => e.steps));
const stepsIn = (text) => text.split('\n').filter((l) => /^\s+\d+\. /.test(l)).map((l) => l.replace(/^\s+\d+\. /, ''));
const titleLines = (text) => text.split('\n').filter((l) => /^\d+\. /.test(l));

test('the tool is listed, read-only, idempotent and closed-world, with the read scope and a plain name', () => {
  const t = TOOLS.find((x) => x.name === 'get_help');
  assert.ok(t); assert.equal(t.scope, 'read'); assert.equal(t.readOnly, true); assert.equal(t.idempotent, true);
  const listed = toolList().find((x) => x.name === 'get_help');
  assert.ok(listed);
  assert.deepEqual([listed.annotations.readOnlyHint, listed.annotations.destructiveHint, listed.annotations.idempotentHint, listed.annotations.openWorldHint], [true, false, true, false]);
  assert.ok(!/call it first|you must|read it before/i.test(listed.description));
});

test('the words say guide only: the person does the steps, nothing is run for them, no secrets in the chat', () => {
  const d = TOOLS.find((x) => x.name === 'get_help').description;
  assert.match(d, /It is a guide only/); assert.match(d, /for the person to carry out themselves, one at a time, on their own computer/); assert.match(d, /Nothing is run for them/);
  assert.match(d, /no step turns off a security setting/); assert.match(d, /no step asks for a sign-in code or a password in the chat/);
  assert.match(d, /stores nothing, and does not keep the message/);
  assert.match(INSTRUCTIONS, /get_help/); assert.match(INSTRUCTIONS, /nothing is run for them/);
  assert.ok(!/\$|\bfree\b|\bcredits?\b|\b20\d\d\b/i.test(d), d);                                  // no price, no credit amount, no date in the tool's own words
});

test('the input is three optional words with a message of at most 300 characters and nothing else allowed', () => {
  const s = TOOLS.find((x) => x.name === 'get_help').inputSchema;
  assert.deepEqual(Object.keys(s.properties).sort(), ['message', 'platform', 'topic']);
  assert.deepEqual(s.required, []); assert.equal(s.additionalProperties, false);
  assert.equal(s.properties.message.maxLength, 300); assert.equal(HELP_MESSAGE_MAX, 300);
  assert.deepEqual(s.properties.platform.enum, ['windows', 'mac']);
  assert.deepEqual(s.properties.topic.enum, SOURCE.topics);
});

test('nothing given: the topics and the titles, and the Help address', async () => {
  const { A, call } = world();
  const r = await call(A);
  assert.ok(!r.isError, r.text);
  assert.equal(r.data.found, 'topics'); assert.deepEqual(r.data.topics, SOURCE.topics);
  assert.equal(r.data.help_url, SOURCE.help_url); assert.match(r.text, new RegExp(SOURCE.help_url.replace(/[.\/]/g, '\\$&')));
  assert.match(r.text, /Topics: install, first-open, sign-in, model-download, folders, update, remove, report\./);
  assert.ok(!r.data.titles.some((t) => t.id === 'still-stuck'));
});

test('a topic gives that topic\'s entries, word for word from the source, at most three', async () => {
  const { A, call } = world();
  for (const topic of SOURCE.topics) {
    const r = await call(A, { topic });
    assert.ok(!r.isError, r.text);
    const want = SOURCE.entries.filter((e) => e.topic === topic && e.id !== 'still-stuck');
    if (!want.length) { assert.equal(r.data.found, 'none', topic); continue; }
    assert.equal(r.data.found, 'entries', topic);
    assert.ok(r.data.entries.length >= 1 && r.data.entries.length <= 3, topic);
    for (const e of r.data.entries) { const src = SOURCE.entries.find((x) => x.id === e.id); assert.deepEqual(e.steps, src.steps); assert.equal(e.topic, topic); }
    for (const s of stepsIn(r.text)) assert.ok(ALL_STEPS.has(s), 'a step that is not in the source: ' + s);
  }
});

test('the platform filter holds: a Mac never gets Windows steps and the other way round', async () => {
  const { A, call } = world();
  for (const platform of ['windows', 'mac']) {
    const other = platform === 'windows' ? 'mac' : 'windows';
    for (const topic of SOURCE.topics) {
      const r = await call(A, { topic, platform });
      for (const e of r.data.entries ?? []) assert.notEqual(e.platform, other, `${platform}/${topic}: ${e.id}`);
    }
    const r = await call(A, { platform });
    assert.ok(!r.data.titles.some((t) => t.platform === other));
  }
  const r = await call(A, { platform: 'windows', message: 'Apple could not verify' });                // a Mac sentence on a Windows question: nothing for Windows
  assert.equal(r.data.found, 'none');
});

test('every sentence the app or the computer shows finds its own entry', async () => {
  const { A, call } = world();
  let n = 0;
  for (const e of SOURCE.entries.filter((x) => x.id !== 'still-stuck')) {
    for (const s of e.see) {
      const r = await call(A, { message: s.slice(0, HELP_MESSAGE_MAX) }); n++;
      assert.ok(!r.isError, r.text);
      assert.ok(r.data.entries.map((x) => x.id).includes(e.id), `"${s}" did not find ${e.id}: ${r.data.entries.map((x) => x.id)}`);
    }
  }
  assert.ok(n >= 15, 'sentences tried: ' + n);
});

test('case, spacing and punctuation do not decide a match; the person\'s own surrounding words are allowed', async () => {
  const { A, call } = world();
  const a = await call(A, { message: '  WINDOWS   protected your PC!!  ' });
  assert.deepEqual(a.data.entries.map((e) => e.id), ['win-security-warning']);
  const b = await call(A, { message: 'Hi, when I double click it I get: "Windows protected your PC" and then a blue box. What now?' });
  assert.ok(b.data.entries.map((e) => e.id).includes('win-security-warning'));
  const c = await call(A, { message: 'zsh: permission denied: ./Open Ryagram.command' });
  assert.ok(c.data.entries.map((e) => e.id).includes('mac-access-privileges'));
});

test('a wrong topic guess does not hide a message the help knows: the words on the screen beat the topic (WORKER\'s probe)', async () => {
  const { A, call } = world();
  const a = await call(A, { topic: 'install', message: 'zsh: permission denied: ./Open Ryagram.command' });
  assert.ok(a.data.entries.map((e) => e.id).includes('mac-access-privileges'), a.text);
  const b = await call(A, { topic: 'first-open', message: 'Windows protected your PC' });
  assert.deepEqual(b.data.entries.map((e) => e.id), ['win-security-warning']);
  const c = await call(A, { topic: 'install', platform: 'mac', message: 'is damaged and can\'t be opened' });
  assert.equal(c.data.entries[0].id, 'mac-damaged'); assert.equal(c.data.entries[0].stop, true);
  const d = await call(A, { topic: 'install', platform: 'mac', message: 'Windows protected your PC' });     // the platform filter still holds
  assert.equal(d.data.found, 'none');
  const e = await call(A, { topic: 'folders', message: 'my purple elephant sings' });                       // and a message the help does not know is still "not found"
  assert.equal(e.data.found, 'none');
  const f = await call(A, { topic: 'sign-in', message: 'The site sent an approval address I do not recognise' });   // in its own topic it still leads
  assert.equal(f.data.entries[0].id, 'approval-address');
});

test('the damaged-file stop is not offered for a Gatekeeper message (WORKER\'s source fix 79b48f1e)', async () => {
  const { A, call } = world();
  for (const message of ['cannot be opened because the developer cannot be verified', 'can\'t be opened because Apple cannot check it for malicious software']) {
    const r = await call(A, { message });
    assert.equal(r.data.entries[0].id, 'mac-open-anyway', message);
    assert.ok(!r.data.entries.some((e) => e.id === 'mac-damaged'), 'the safety stop answered a Gatekeeper message: ' + message);
  }
});

test('an unknown message gets "not found", the still-stuck entry and the Help address, and never an invented step', async () => {
  const { A, call } = world();
  for (const message of ['my purple elephant sings at midnight', 'zzzz', 'error 0x80070005 in qwertyuiop']) {
    const r = await call(A, { message });
    assert.ok(!r.isError, r.text);
    assert.equal(r.data.found, 'none');
    assert.deepEqual(r.data.entries.map((e) => e.id), ['still-stuck']);
    assert.deepEqual(r.data.topics, SOURCE.topics);
    assert.match(r.text, /Do not guess a step/); assert.match(r.text, new RegExp(SOURCE.help_url.replace(/[.\/]/g, '\\$&')));
    const stuck = SOURCE.entries.find((e) => e.id === 'still-stuck');
    assert.deepEqual(stepsIn(r.text), stuck.steps);                                                  // exactly the source's own words for this case, nothing added
  }
  const t = await call(A, { topic: 'update', platform: 'mac', message: 'my purple elephant' });
  assert.equal(t.data.found, 'none');
});

test('every step the tool ever says is a step of the source (sweep over all inputs)', async () => {
  let { A, call } = world(), n = 0;
  const inputs = [{}];
  for (const topic of SOURCE.topics) for (const platform of [undefined, 'windows', 'mac']) inputs.push({ topic, platform });
  for (const e of SOURCE.entries) for (const s of [...e.see, ...e.match]) inputs.push({ message: s.slice(0, 300) });
  for (const a of inputs) {
    if (++n % 30 === 0) ({ A, call } = world());                                                       // a fresh connection now and then: the per-minute call limit is not what is tested here
    const r = await call(A, a);
    for (const s of stepsIn(r.text)) assert.ok(ALL_STEPS.has(s), JSON.stringify(a) + ' invented: ' + s);
    assert.ok(!/uselai|l-?ai\b|\b[0-9a-f]{8}\b/i.test(JSON.stringify([r.text, r.data])), JSON.stringify(a) + ' hands on the old brand or a build id');
    assert.match(r.text, /These steps are for the person to do themselves on their own computer/); assert.match(r.text, /do not run anything for them/);    // every answer says it, not only the description
    for (const e of r.data.entries ?? []) assert.ok(!('last_checked' in e) && !('see_source' in e) && !('image' in e), 'internal notes or the help picture handed on');
    assert.ok(titleLines(r.text).length <= 3 || r.data.found === 'topics', JSON.stringify(a));
  }
});

test('the stop entries (approval address, tamper, damaged) say it is a stop and hold no way round', async () => {
  const { A, call } = world();
  const stops = SOURCE.entries.filter((e) => e.stop);
  assert.deepEqual(stops.map((e) => e.id).sort(), ['approval-address', 'mac-damaged', 'tamper']);
  for (const e of stops) {
    assert.ok(!/--|approval-host|flag|turn off|disable|ignore|skip|bypass|anyway|override/i.test(e.steps.join(' ')), e.id + ' offers a way round: ' + e.steps.join(' | '));
    const r = await call(A, { message: e.see[0].slice(0, 300) });
    assert.ok(r.data.entries.some((x) => x.id === e.id && x.stop === true), e.id);
    assert.match(r.text, /safety stop\. Do not get around it/);
  }
  const ap = SOURCE.entries.find((e) => e.id === 'approval-address');
  assert.ok(/ryagram\.com/.test(ap.steps.join(' ')), 'the approval-address step is the current download from ryagram.com');
});

test('the pasted message is used to pick entries and nothing else: never echoed, stored or logged, even when refused', async () => {
  const { w, A, call } = world();
  const secret = 'C:/Users/ZedQuimby-Private/My Secret Folder-7c1e9';
  const probes = [
    { message: `zsh: permission denied ${secret}` },                                    // matches an entry
    { message: `qwerty ${secret} asdf` },                                               // matches nothing
    { topic: 'folders', message: secret },
    { message: secret.repeat(20) },                                                      // over 300 characters: the argument check refuses
    { message: 12345 },                                                                  // not text: refused
  ];
  for (const a of probes) {
    const r = await call(A, a);
    const blob = JSON.stringify([r.text, r.data, r.code]);
    assert.ok(!blob.includes('ZedQuimby') && !blob.includes('Secret Folder') && !blob.includes('7c1e9'), 'echoed: ' + blob.slice(0, 300));
  }
  const over = await call(A, { message: 'x'.repeat(301) });
  assert.equal(over.isError, true); assert.equal(over.code, 'args');
  assert.ok(!over.text.includes('xxxxxxxxxx'), 'the refusal repeats the pasted text');
  const logged = JSON.stringify(w.logs);
  assert.ok(!logged.includes('ZedQuimby') && !logged.includes('7c1e9') && !logged.includes('permission denied'), 'the message reached the log');
  assert.ok(w.logs.length >= probes.length);
  for (const l of w.logs) assert.deepEqual(Object.keys(l).sort(), ['code', 'credits', 'failedChecks', 'result', 'tool']);          // the log holds the tool name, result and code only
});

test('it reads nothing of the person\'s and writes nothing: it works with a data layer that fails on any touch', async () => {
  const { A, callSpy, touched } = world();
  for (const a of [{}, { topic: 'install' }, { message: 'Windows protected your PC' }, { platform: 'mac', message: 'zzzz' }]) {
    const r = await callSpy(A, a);
    assert.ok(!r.isError, r.text);
    assert.equal(r.credits ?? 0, 0);
  }
  assert.deepEqual(touched, []);
});

test('a connection without the read permission is refused in the usual way', async () => {
  const { W, call } = world();
  const r = await call(W, { topic: 'install' });
  assert.equal(r.isError, true); assert.equal(r.code, 'scope');
});

test('the copy inside the connector equals help-source/setup-help.json (the pin: source, page and tool cannot drift)', () => {
  assert.deepEqual(JSON.parse(JSON.stringify(HELP_SOURCE)), SOURCE);
  const r = spawnSync(process.execPath, [path.join(root, 'tools/sync-help-source.mjs'), '--check'], { encoding: 'utf8' });
  assert.equal(r.status, 0, String(r.stdout) + String(r.stderr));
  assert.match(fs.readFileSync(path.join(root, 'supabase/functions/connect-core/help_source.ts'), 'utf8'), /GENERATED by tools\/sync-help-source\.mjs/);
});

test('the source itself: the shape every entry must have, the fallback entry exists, no outside address but the Help page', () => {
  assert.equal(SOURCE.help_url, 'https://ryagram.com/help/');
  const ids = new Set();
  for (const e of SOURCE.entries) {
    assert.ok(!ids.has(e.id), 'duplicate id ' + e.id); ids.add(e.id);
    assert.ok(SOURCE.topics.includes(e.topic), e.id); assert.ok(['windows', 'mac', 'both'].includes(e.platform), e.id); assert.ok(['steps', 'if-you-see'].includes(e.kind), e.id);
    assert.ok(e.steps.length >= 1 && e.steps.every((s) => typeof s === 'string' && s.trim()), e.id);
    if (e.kind === 'if-you-see') assert.ok(e.see.length >= 1, e.id);
    const { last_checked, see_source, image, ...said } = e;                                             // the writers' own notes and the help picture's capture notes (image.on names the build it was captured from) may name internal builds; none of them is handed on (the test above proves get_help leaves them out)
    assert.ok(!/uselai|l-?ai\b/i.test(JSON.stringify(said)), e.id + ' carries the old brand');
  }
  assert.ok(ids.has('still-stuck'));
});

test('the directory listing has get_help, read-only, with a reason', () => {
  const j = JSON.parse(fs.readFileSync(path.join(root, 'supabase/directory/tools.json'), 'utf8'));
  const e = j.tools.find((t) => t.name === 'get_help');
  assert.ok(e);
  assert.deepEqual([e.readOnlyHint, e.destructiveHint, e.idempotentHint, e.openWorldHint], [true, false, true, false]);
  assert.ok(e.justification.length > 60 && /cannot run anything on the person's computer/.test(e.justification));
});
