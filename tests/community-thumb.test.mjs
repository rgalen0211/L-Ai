// The community-thumb function's rules (WEB 12-23): admin only, one address built from the video id, a JPEG or nothing, stored once as <id>.jpg.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { handle, MAX_BYTES } from '../supabase/functions/community-thumb/core.ts';

const ORIGIN = 'https://ryagram.com', ID = 'Ab3_dEfGhIj';
const jpeg = (n = 10) => { const b = new Uint8Array(n); b.set([0xff, 0xd8, 0xff]); return b; };
const image = (bytes, type = 'image/jpeg', status = 200) => new Response(bytes, { status, headers: { 'content-type': type } });
function deps(more = {}) {
  const fetched = [], stored = [];
  return { fetched, stored, d: { allowedOrigins: [ORIGIN], verifyUser: async j => (j === 'good' ? { id: 'u' } : null), isAdmin: async () => true,
    fetch: async (u, init) => { fetched.push([u, init.redirect]); return image(jpeg()); }, store: async (p, b) => { stored.push([p, b.length]); }, ...more } };
}
const ask = (d, { body = { youtube_id: ID }, jwt = 'good', origin = ORIGIN, method = 'POST' } = {}) => handle(new Request('https://x.test/f', { method, headers: { origin, authorization: `Bearer ${jwt}` }, ...(method === 'POST' ? { body: JSON.stringify(body) } : {}) }), d);

test('an admin: the 1280 picture is fetched once, no redirects, and stored as <id>.jpg', async () => {
  const { d, fetched, stored } = deps();
  const r = await ask(d);
  assert.deepEqual([r.status, await r.json()], [200, { stored: true }]);
  assert.deepEqual(fetched, [[`https://i.ytimg.com/vi/${ID}/maxresdefault.jpg`, 'error']]);
  assert.deepEqual(stored, [[`${ID}.jpg`, 10]]);
});

test('no 1280 picture: the smaller 16:9 one; neither: 502 and nothing stored', async () => {
  const a = deps({ fetch: async u => (u.includes('maxres') ? image(jpeg(), 'image/jpeg', 404) : image(jpeg(20))) });
  assert.equal((await ask(a.d)).status, 200);
  assert.deepEqual(a.stored, [[`${ID}.jpg`, 20]]);
  for (const bad of [image(jpeg(), 'text/html'), image(new Uint8Array([1, 2, 3, 4])), image(jpeg(MAX_BYTES + 1))]) {
    const b = deps({ fetch: async () => bad.clone() });
    assert.equal((await ask(b.d)).status, 502);
    assert.equal(b.stored.length, 0);
  }
  const c = deps({ fetch: async () => { throw new Error('down'); } });
  assert.equal((await ask(c.d)).status, 502);
});

test('refused before anything is fetched: another page, no sign-in, not an admin, not a video id, not POST', async () => {
  for (const [more, req, status] of [[{}, { origin: 'https://evil.example' }, 403], [{}, { jwt: 'bad' }, 401], [{ isAdmin: async () => false }, {}, 403], [{ isAdmin: async () => { throw new Error('x'); } }, {}, 403],
    [{}, { body: { youtube_id: '../../etc/pas' } }, 400], [{}, { body: { youtube_id: 'https://youtu.be/Ab3_dEfGhIj' } }, 400], [{}, { method: 'GET' }, 405]]) {
    const x = deps(more);
    assert.equal((await ask(x.d, req)).status, status, JSON.stringify(req));
    assert.equal(x.fetched.length + x.stored.length, 0);
  }
});

test('a store that fails is said, not hidden', async () => {
  const x = deps({ store: async () => { throw new Error('full'); } });
  assert.equal((await ask(x.d)).status, 500);
});
