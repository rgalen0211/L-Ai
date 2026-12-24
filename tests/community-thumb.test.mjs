// The community-thumb function's rules (WEB 12-23): admin only, one address built from the video id, a JPEG or nothing, stored once as <id>.jpg.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { handle, MAX_BYTES, PAGE } from '../supabase/functions/community-thumb/core.ts';

const ORIGIN = 'https://ryagram.com', ID = 'Ab3_dEfGhIj';
const jpeg = (n = 10) => { const b = new Uint8Array(n); b.set([0xff, 0xd8, 0xff]); return b; };
const image = (bytes, type = 'image/jpeg', status = 200) => new Response(bytes, { status, headers: { 'content-type': type } });
function deps(more = {}) {
  const fetched = [], stored = [];
  return { fetched, stored, d: { allowedOrigins: [ORIGIN], verifyUser: async j => (j === 'good' ? { id: 'u' } : null), isAdmin: async () => true,
    fetch: async (u, init) => { fetched.push([u, init.redirect]); return image(jpeg()); }, store: async (p, b) => { stored.push([p, b.length]); }, load: async () => null, feed: async () => [{ youtube_id: ID, at: '2026-12-23T00:00:00Z' }], lock: async () => {}, ...more } };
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
    [{}, { body: { youtube_id: '../../etc/pas' } }, 400], [{}, { body: { youtube_id: 'https://youtu.be/Ab3_dEfGhIj' } }, 400], [{}, { method: 'PUT' }, 405]]) {
    const x = deps(more);
    assert.equal((await ask(x.d, req)).status, status, JSON.stringify(req));
    assert.equal(x.fetched.length + x.stored.length, 0);
  }
});

test('a store that fails is said, not hidden', async () => {
  const x = deps({ store: async () => { throw new Error('full'); } });
  assert.equal((await ask(x.d)).status, 500);
});

const get = (d, id = ID) => handle(new Request('https://x.test/f?id=' + id), d);      // an <img>: no Origin, no login

test('GET: the picture of a post the public can see, from our copy, kept one minute at most; nothing is asked of YouTube', async () => {
  const x = deps({ load: async p => (p === `${ID}.jpg` ? jpeg(30) : null) });
  const r = await get(x.d);
  assert.equal(r.status, 200); assert.equal(r.headers.get('content-type'), 'image/jpeg'); assert.equal(r.headers.get('cache-control'), 'public, max-age=60');
  assert.equal((await r.arrayBuffer()).byteLength, 30); assert.equal(x.fetched.length, 0);
});

test('GET: a hidden, taken-down or withdrawn post is not in the feed, so its kept picture is NOT served or fetched', async () => {
  for (const [name, feed, status] of [['not in the feed', async () => [{ youtube_id: 'ZZZZZZZZZZZ', at: 'x' }], 404], ['nothing posted', async () => [], 404], ['the feed cannot be read', async () => { throw new Error('down'); }, 503]]) {
    let read = 0;
    const x = deps({ feed, load: async () => { read++; return jpeg(); } });
    const r = await get(x.d);
    assert.equal(r.status, status, name); assert.equal(r.headers.get('cache-control'), 'no-store', name);
    assert.equal(read + x.fetched.length + x.stored.length, 0, name);
  }
  for (const bad of ['', 'short', '..%2F..%2Fetc']) { const x = deps(); assert.equal((await get(x.d, bad)).status, 404, bad); assert.equal(x.fetched.length, 0); }
});

test('GET: an older post is found by reading the feed back a page at a time', async () => {
  const asked = [];
  const full = n => Array.from({ length: PAGE }, (_, i) => ({ youtube_id: 'other000000', at: `page${n}-${i}` }));
  const x = deps({ feed: async before => { asked.push(before); return before === null ? full(1) : [{ youtube_id: ID, at: 'old' }]; }, load: async () => jpeg() });
  assert.equal((await get(x.d)).status, 200);
  assert.deepEqual(asked, [null, `page1-${PAGE - 1}`]);
});

test('GET: no kept copy yet (the videos posted before the function): fetched once, kept, and served; the bucket is locked first', async () => {
  const order = [];
  const x = deps({ lock: async () => { order.push('lock'); }, store: async () => { order.push('store'); } });
  const r = await get(x.d);
  assert.equal(r.status, 200); assert.equal(x.fetched.length, 1); assert.deepEqual(order, ['lock', 'store']);
});
