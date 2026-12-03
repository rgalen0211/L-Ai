// The connector's own icon (CONNECT, 12-03): the initialize reply carries the Ryagram mark in serverInfo.icons (MCP 2025-11-25), and the site has the same mark as a standalone logo PNG.
// The mark is the site icon's PNG frames (favicon.ico, drawn by the Ryagram repo's tools/make_icon.py), copied byte for byte: no new design.
// The icon travels as a data: address on purpose, so there is no web address to break when the site moves from uselai.com to ryagram.com.
// Must-fails are in tests/connect_server_icon_mutants.mjs.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { handleMcp, SERVER_ICON_DATA, SERVER_INFO } from '../supabase/functions/connect-core/mcp.ts';
import { FakeWorld } from '../supabase/functions/connect-core/fake.ts';

const root = new URL('..', import.meta.url);
const read = (p) => fs.readFileSync(new URL(p, root));
const PNG_MAGIC = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);

// the PNG frames inside favicon.ico, by edge length
function icoFrames(buf) {
  const n = buf.readUInt16LE(4), out = new Map();
  for (let i = 0; i < n; i++) {
    const e = 6 + 16 * i, edge = buf[e] || 256, size = buf.readUInt32LE(e + 8), off = buf.readUInt32LE(e + 12);
    out.set(edge, buf.subarray(off, off + size));
  }
  return out;
}
const pngSize = (b) => ({ ok: b.subarray(0, 8).equals(PNG_MAGIC) && b.subarray(12, 16).toString('latin1') === 'IHDR', w: b.readUInt32BE(16), h: b.readUInt32BE(20) });
const frames = icoFrames(read('favicon.ico'));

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
  assert.ok(ic.src.length < 4000, 'small enough for every initialize reply');
});

test('the icon is a real square PNG of at least 48 px, its claimed size is true, and it is the 128 px frame of favicon.ico byte for byte', async () => {
  const [ic] = (await initialize()).result.serverInfo.icons;
  const bytes = Buffer.from(ic.src.slice('data:image/png;base64,'.length), 'base64');
  const s = pngSize(bytes);
  assert.ok(s.ok, 'a PNG with a header');
  assert.equal(s.w, s.h, 'square');
  assert.ok(s.w >= 48, 'at least 48 px');
  assert.deepEqual(ic.sizes, [`${s.w}x${s.h}`], 'the claimed size is the real size');
  assert.ok(frames.has(128), 'favicon.ico has a 128 px frame');
  assert.ok(bytes.equals(frames.get(128)), 'the same bytes as the site icon, no redraw');
});

test('assets/ryagram-logo-256.png is the 256 px frame of favicon.ico byte for byte: a square PNG within the directory logo rules (square, at least 48 px, at most 5 MiB)', () => {
  const logo = read('assets/ryagram-logo-256.png');
  const s = pngSize(logo);
  assert.ok(s.ok, 'a PNG with a header');
  assert.equal(s.w, 256);
  assert.equal(s.h, 256);
  assert.ok(logo.length <= 5 * 1024 * 1024);
  assert.ok(logo.equals(frames.get(256)), 'the same bytes as the site icon, no redraw');
});
