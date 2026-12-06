// The connector's own icon (CONNECT, 12-03): the initialize reply carries the Ryagram mark in serverInfo.icons (MCP 2025-11-25), and the repo has the same mark as a standalone logo PNG.
// REPLACED 12-05 with Ryan's approved final logo: his full-bleed square (Ryagram-logs/LOGO/ryagram-icon-square-1024.png, sha256 ab22dc28...cd6c8c0) cut by one Lanczos downscale to 128 px (assets/ryagram-connector-icon-128.png) and 256 px (assets/ryagram-logo-256.png): no redraw.
// The icon travels as a data: address on purpose, so there is no web address to break when the site moves from uselai.com to ryagram.com.
// Must-fails are in tests/connect_server_icon_mutants.mjs.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import crypto from 'node:crypto';
import { handleMcp, SERVER_ICON_DATA, SERVER_INFO } from '../supabase/functions/connect-core/mcp.ts';
import { FakeWorld } from '../supabase/functions/connect-core/fake.ts';

const root = new URL('..', import.meta.url);
const read = (p) => fs.readFileSync(new URL(p, root));
const PNG_MAGIC = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);

const sha = (b) => crypto.createHash('sha256').update(b).digest('hex');
// the two cut files are pinned by hash: a changed picture is a decision, not an accident
const ICON_128_SHA = 'ba223bdae9abedf10774b75b9b45315aff1c76083283f5fd5378436529ee8315', LOGO_256_SHA = 'f6f8a755aa0de28199740a9aeb76089798052931671697647b9c154775275f22';
const pngSize = (b) => ({ ok: b.subarray(0, 8).equals(PNG_MAGIC) && b.subarray(12, 16).toString('latin1') === 'IHDR', w: b.readUInt32BE(16), h: b.readUInt32BE(20) });

async function initialize() {
  const w = new FakeWorld();
  const P = { tokenHash: 'h-a', userId: 'u-a', clientId: 'client-a' };
  w.addUser(P.userId, 'a@example.test', 100);
  w.invite(P.userId, P.clientId, ['read']);
  w.issue('tok-a', P);
  const deps = { data: null, policy: w.policy(), deps: {}, verifyToken: w.verifyToken, dataFor: () => w.data(P.userId), resourceMetadataUrl: 'http://127.0.0.1:1/.well-known/oauth-protected-resource' };
  const res = await handleMcp(new Request('http://127.0.0.1:1/mcp', { method: 'POST',
    headers: { 'content-type': 'application/json', accept: 'application/json, text/event-stream', authorization: 'Bearer tok-a' },
    body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'initialize', params: { protocolVersion: '2025-11-25', capabilities: {}, clientInfo: { name: 'test', version: '1' } } }) }), deps);
  return JSON.parse(await res.text());
}

test('the initialize reply carries exactly one icon, as a data: PNG address, and the name and title did not change', async () => {
  const r = await initialize();
  const si = r.result.serverInfo;
  assert.equal(si.name, 'ryagram');
  assert.equal(si.title, 'Ryagram');
  assert.equal(si.version, '1.0.0');
  assert.deepEqual(si, SERVER_INFO);
  assert.equal(si.icons.length, 1);
  const [ic] = si.icons;
  assert.equal(ic.mimeType, 'image/png');
  assert.ok(ic.src.startsWith('data:image/png;base64,'), 'a data: address, never a web address');
  assert.ok(!/^https?:/i.test(ic.src), 'no web address that could break with the site');
  assert.equal(ic.src, SERVER_ICON_DATA);
  assert.ok(ic.src.length < 32000, 'small enough for every initialize reply (the 128 px picture is about 27 KB as text)');
});

test('the icon is a real square PNG of at least 48 px, its claimed size is true, and it is assets/ryagram-connector-icon-128.png byte for byte', async () => {
  const [ic] = (await initialize()).result.serverInfo.icons;
  const bytes = Buffer.from(ic.src.slice('data:image/png;base64,'.length), 'base64');
  const s = pngSize(bytes);
  assert.ok(s.ok, 'a PNG with a header');
  assert.equal(s.w, s.h, 'square');
  assert.ok(s.w >= 48, 'at least 48 px');
  assert.deepEqual(ic.sizes, [`${s.w}x${s.h}`], 'the claimed size is the real size');
  const file = read('assets/ryagram-connector-icon-128.png');
  assert.ok(bytes.equals(file), 'the same bytes as the committed 128 px cut of the approved logo');
  assert.equal(sha(file), ICON_128_SHA, 'the approved picture (a changed picture needs a new pin on purpose)');
});

test('assets/ryagram-logo-256.png is the 256 px cut of the approved logo: a square PNG within the directory logo rules (square, at least 48 px, at most 5 MiB)', () => {
  const logo = read('assets/ryagram-logo-256.png');
  const s = pngSize(logo);
  assert.ok(s.ok, 'a PNG with a header');
  assert.equal(s.w, 256);
  assert.equal(s.h, 256);
  assert.ok(logo.length <= 5 * 1024 * 1024);
  assert.equal(sha(logo), LOGO_256_SHA, 'the approved picture');
});
