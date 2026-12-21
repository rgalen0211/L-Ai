// CONNECT 12-19 (Ryan): the prepared Cloudflare Worker that would answer at mcp.ryagram.com in front of the connector function (supabase/connect-proxy/worker.mjs). Nothing is
// switched on. Here: the Worker passes requests through unchanged (path, query, method, body, the headers the sign-in needs, redirects NOT followed), refuses other hosts and
// methods, serves the ChatGPT challenge file only when a token is set, never leaves the connector's own path, and, wired to the REAL router with the public address pinned to
// the new host (CONNECT_PUBLIC_URL), the discovery answers name mcp.ryagram.com and the 401 points at it.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import Ajv2020 from 'ajv/dist/2020.js';
import worker, { upstreamUrl, forwardHeaders, CHALLENGE_PATH } from '../supabase/connect-proxy/worker.mjs';
import { makeCompile } from '../supabase/functions/connect-core/ajv_adapter.ts';
import { handleRequest } from '../supabase/functions/connect-core/router.ts';
import { sha256hex } from '../supabase/functions/connect-core/oauth.ts';
import { ConnectDb } from '../supabase/functions/connect/db.ts';

const UP = 'https://ref.supabase.co/functions/v1/connect';
const ENV = { PUBLIC_HOST: 'mcp.ryagram.com', UPSTREAM_BASE: UP, OPENAI_CHALLENGE_TOKEN: '' };
const U = (p, init) => new Request('https://mcp.ryagram.com' + p, init);

/** Run the Worker with a stand-in for fetch; returns what the Worker asked for and what it answered. */
async function run(req, upstreamAnswer, env = ENV) {
  const real = globalThis.fetch, calls = [];
  globalThis.fetch = async (url, init) => { calls.push({ url: String(url), init }); if (upstreamAnswer instanceof Error) throw upstreamAnswer; return upstreamAnswer; };
  try { const res = await worker.fetch(req, env); return { res, calls }; } finally { globalThis.fetch = real; }
}

test('the address is the connector path under the new host: same path, same query, nothing added', async () => {
  const { calls } = await run(U('/mcp'), new Response('{}', { status: 200 }));
  assert.equal(calls.length, 1); assert.equal(calls[0].url, UP + '/mcp');
  const a = await run(U('/authorize?response_type=code&client_id=c1&resource=https%3A%2F%2Fmcp.ryagram.com%2Fmcp&state=s%2Fx'), new Response(null, { status: 302 }));
  assert.equal(a.calls[0].url, UP + '/authorize?response_type=code&client_id=c1&resource=https%3A%2F%2Fmcp.ryagram.com%2Fmcp&state=s%2Fx');
  for (const p of ['/token', '/register', '/revoke', '/.well-known/oauth-authorization-server', '/.well-known/oauth-protected-resource', '/.well-known/oauth-protected-resource/mcp', '/openapi.json', '/']) {
    const r = await run(U(p), new Response('{}'));
    assert.equal(r.calls[0].url, UP + p, p);
  }
});

test('the method, the body and the headers the sign-in needs go through; the client address, cookies and Cloudflare headers do not', async () => {
  const body = JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/list' });
  const req = U('/mcp', { method: 'POST', body, headers: { authorization: 'Bearer rga_x', 'content-type': 'application/json', accept: 'application/json, text/event-stream', 'mcp-protocol-version': '2025-11-25', 'mcp-session-id': 'abc', origin: 'https://claude.ai',
    cookie: 'a=b', 'cf-connecting-ip': '1.2.3.4', 'x-forwarded-for': '1.2.3.4', 'x-real-ip': '1.2.3.4', 'x-forwarded-host': 'evil.example' } });
  const { calls } = await run(req, new Response('{}'));
  const c = calls[0], h = new Headers(c.init.headers);
  assert.equal(c.init.method, 'POST'); assert.equal(c.init.redirect, 'manual');
  assert.equal(await new Response(c.init.body).text(), body);
  for (const k of ['authorization', 'content-type', 'accept', 'mcp-protocol-version', 'mcp-session-id', 'origin']) assert.ok(h.get(k), k);
  assert.equal(h.get('authorization'), 'Bearer rga_x');
  for (const k of ['cookie', 'cf-connecting-ip', 'x-forwarded-for', 'x-real-ip', 'host']) assert.equal(h.get(k), null, k);
  assert.equal(h.get('x-forwarded-host'), null); assert.equal(h.get('x-forwarded-proto'), null);   // none sent, and the client cannot choose them
  assert.equal(c.init.cf.cacheTtl, 0);
});

test('GET and HEAD carry no body; a sign-in 302 comes back as a 302 with its Location untouched (redirects are not followed)', async () => {
  const loc = 'https://ryagram.com/app/#/connect/consent?request=abc';
  const { res } = await run(U('/authorize?x=1'), new Response(null, { status: 302, headers: { Location: loc, 'Set-Cookie': 'a=b', 'Cache-Control': 'no-store' } }));
  assert.equal(res.status, 302); assert.equal(res.headers.get('location'), loc); assert.equal(res.headers.get('set-cookie'), null);
  const g = await run(U('/mcp'), new Response('{}'));
  assert.equal(g.calls[0].init.body, undefined);
  const h = await run(U('/mcp', { method: 'HEAD' }), new Response(null));
  assert.equal(h.calls[0].init.method, 'HEAD'); assert.equal(h.calls[0].init.body, undefined);
});

test('the answer, its status, its WWW-Authenticate and CORS headers come back unchanged; a missing Cache-Control becomes no-store', async () => {
  const up = new Response('{"error":"x"}', { status: 401, headers: { 'WWW-Authenticate': 'Bearer resource_metadata="https://mcp.ryagram.com/.well-known/oauth-protected-resource"', 'Access-Control-Allow-Origin': '*', 'Access-Control-Expose-Headers': 'WWW-Authenticate', 'Content-Type': 'application/json' } });
  const { res } = await run(U('/mcp', { method: 'POST', body: '{}' }), up);
  assert.equal(res.status, 401); assert.match(res.headers.get('www-authenticate'), /^Bearer resource_metadata="https:\/\/mcp\.ryagram\.com\//);
  assert.equal(res.headers.get('access-control-allow-origin'), '*'); assert.equal(res.headers.get('cache-control'), 'no-store');
  assert.equal(await res.text(), '{"error":"x"}');
  const kept = await run(U('/openapi.json'), new Response('{}', { headers: { 'Cache-Control': 'public, max-age=60' } }));
  assert.equal(kept.res.headers.get('cache-control'), 'public, max-age=60');
});

test('MUST FAIL: another host, another method, a path that tries to climb out, or a broken setup never reaches the upstream', async () => {
  const other = await run(new Request('https://ryagram-mcp-proxy.example.workers.dev/mcp'), new Response('{}'));
  assert.equal(other.res.status, 404); assert.equal(other.calls.length, 0);
  for (const m of ['PUT', 'PATCH', 'TRACE', 'CONNECT']) {
    let req; try { req = U('/mcp', { method: m }); } catch { continue; }                                    // some methods cannot even be built here
    const r = await run(req, new Response('{}')); assert.equal(r.res.status, 405, m); assert.equal(r.calls.length, 0, m);
  }
  // dot segments collapse at the root before the Worker sees them, so they land INSIDE the connector path (a 404 there), never beside it
  assert.equal(upstreamUrl(UP, 'https://mcp.ryagram.com/%2e%2e/%2e%2e/rest/v1/x').pathname, '/functions/v1/connect/rest/v1/x');
  assert.equal(upstreamUrl(UP, 'https://mcp.ryagram.com/../../../rest/v1/x').pathname, '/functions/v1/connect/rest/v1/x');
  assert.equal(upstreamUrl('https://ref.supabase.co/functions/v1/connect', 'https://mcp.ryagram.com/mcp').pathname.startsWith('/functions/v1/connect'), true);
  assert.equal(upstreamUrl(UP, 'https://mcp.ryagram.com//evil.example/x')?.origin, 'https://ref.supabase.co');
  assert.equal(upstreamUrl(UP, 'https://mcp.ryagram.com/mcp').toString(), UP + '/mcp');
  for (const env of [{}, { PUBLIC_HOST: 'mcp.ryagram.com' }, { UPSTREAM_BASE: UP }, { ...ENV, UPSTREAM_BASE: 'http://ref.supabase.co/functions/v1/connect' }, { ...ENV, UPSTREAM_BASE: 'https://ref.supabase.co/rest/v1' }, { ...ENV, UPSTREAM_BASE: 'https://ref.supabase.co/functions/v1/connect/../../rest' }]) {
    const r = await run(U('/mcp'), new Response('{}'), env); assert.equal(r.res.status, 500, JSON.stringify(env)); assert.equal(r.calls.length, 0);
  }
});

test('an upstream that cannot be reached gives a plain 502 with no detail', async () => {
  const { res } = await run(U('/mcp'), new Error('connect ETIMEDOUT ref.supabase.co secret-detail'));
  assert.equal(res.status, 502); const t = await res.text(); assert.doesNotMatch(t, /ETIMEDOUT|supabase|secret/); assert.match(t, /Try again/);
});

test('the ChatGPT challenge file: 404 while no token is set; the exact token, as plain text and nothing else, once it is; never forwarded', async () => {
  const off = await run(U(CHALLENGE_PATH), new Response('{}')); assert.equal(off.res.status, 404); assert.equal(off.calls.length, 0);
  const env = { ...ENV, OPENAI_CHALLENGE_TOKEN: 'tok_ABC-123' };
  const on = await run(U(CHALLENGE_PATH), new Response('{}'), env);
  assert.equal(on.res.status, 200); assert.equal(await on.res.text(), 'tok_ABC-123'); assert.match(on.res.headers.get('content-type'), /^text\/plain/); assert.equal(on.calls.length, 0);
  const post = await run(U(CHALLENGE_PATH, { method: 'POST', body: 'x' }), new Response('{}'), env); assert.equal(post.res.status, 404); assert.equal(post.calls.length, 0);
});

test('the Worker keeps nothing and calls nothing else: no storage, no cookies, no console, one fixed upstream, no secrets or at-signs in the files', () => {
  const src = fs.readFileSync('supabase/connect-proxy/worker.mjs', 'utf8'), cfg = fs.readFileSync('supabase/connect-proxy/wrangler.toml', 'utf8');
  assert.doesNotMatch(src, /console\.|caches\.|KV|\bD1\b|R2|waitUntil|setHeader\(["']set-cookie/i);
  assert.equal((src.match(/\bfetch\(/g) || []).length, 2, 'exactly one outgoing fetch (plus the handler, a method that is itself named fetch)');
  for (const s of [src, cfg]) { assert.ok(!/[^\x09\x0a\x0d\x20-\x7e]/.test(s), 'ASCII only'); assert.ok(!s.includes(String.fromCharCode(64)), 'no at-sign'); assert.doesNotMatch(s, /password|api[_-]?key|eyJ[A-Za-z0-9_-]{10,}|sb_secret|service_role/i); }
  assert.match(cfg, /workers_dev = false/); assert.match(cfg, /preview_urls = false/); assert.match(cfg, /enabled = false/);
  assert.match(cfg, /^# \[\[routes\]\]$/m, 'the custom domain stays switched off in the file');
  assert.doesNotMatch(cfg.replace(/^#.*$/gm, ''), /routes|custom_domain/, 'no live route line');
  assert.equal(forwardHeaders(new Headers({ Host: 'x', 'X-Forwarded-Host': 'evil' })).get('x-forwarded-host'), null);
});

// ---- the Worker wired to the real router, public address pinned to the new host (what CONNECT_PUBLIC_URL does in supabase/functions/connect/index.ts)
async function routerWorld(publicBase) {
  const db = new ConnectDb(async (sql, params) => {
    const fn = /public\.(connect_[a-z_]+)\(/.exec(sql)?.[1];
    if (fn === 'connect_scopes') return [{ r: null }];
    return [{ r: null }];
  }, 'https://ryagram.com/app/');
  const compile = makeCompile(Ajv2020);
  return { store: db.authStore(), consentUrl: 'https://ryagram.com/app/#/connect/consent?request=', publicBase,
    mcp: { data: null, policy: db.policy(), deps: { compile }, verifyToken: async (t) => db.verify(await sha256hex(t)), dataFor: (_t, p) => db.data(p) } };
}
async function throughWorker(path, init, deps) {
  const real = globalThis.fetch;
  globalThis.fetch = async (url, i) => handleRequest(new Request(url, { method: i.method, headers: i.headers, body: i.body ? await new Response(i.body).text() : undefined }), deps);
  try { return await worker.fetch(U(path, init), ENV); } finally { globalThis.fetch = real; }
}

test('WIRED to the real router with the public address pinned: discovery names mcp.ryagram.com, the MCP address is https://mcp.ryagram.com/mcp, and a call with no token gets a 401 that points there', async () => {
  const deps = await routerWorld('https://mcp.ryagram.com');
  const as = await (await throughWorker('/.well-known/oauth-authorization-server', undefined, deps)).json();
  assert.equal(as.issuer, 'https://mcp.ryagram.com');
  for (const k of ['authorization_endpoint', 'token_endpoint', 'registration_endpoint', 'revocation_endpoint']) assert.match(as[k], /^https:\/\/mcp\.ryagram\.com\/(authorize|token|register|revoke)$/, k);
  assert.deepEqual(as.code_challenge_methods_supported, ['S256']);
  for (const p of ['/.well-known/oauth-protected-resource', '/.well-known/oauth-protected-resource/mcp']) {
    const pr = await (await throughWorker(p, undefined, deps)).json();
    assert.equal(pr.resource, 'https://mcp.ryagram.com/mcp', p); assert.deepEqual(pr.authorization_servers, ['https://mcp.ryagram.com'], p);
  }
  const r = await throughWorker('/mcp', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/list' }) }, deps);
  assert.equal(r.status, 401);
  assert.match(r.headers.get('www-authenticate'), /resource_metadata="https:\/\/mcp\.ryagram\.com\/\.well-known\/oauth-protected-resource"/);
  assert.equal(r.headers.get('access-control-expose-headers'), 'WWW-Authenticate');
  // a sign-in that names the OLD address as its resource is refused once the address is pinned (people re-add the connector at the new address)
  const old = await throughWorker('/authorize?response_type=code&client_id=nobody&redirect_uri=https%3A%2F%2Fclaude.ai%2Fapi%2Fmcp%2Fauth_callback&code_challenge=x&code_challenge_method=S256&resource=' + encodeURIComponent(UP + '/mcp'), undefined, deps);
  assert.ok(old.status >= 400 && old.status < 500, 'status ' + old.status);
});

test('MUST FAIL: WITHOUT the pinned address the same discovery still names the old supabase.co address (so setting CONNECT_PUBLIC_URL is a required step, and forgetting it is safe, not half-right)', async () => {
  const deps = await routerWorld(undefined);
  const as = await (await throughWorker('/.well-known/oauth-authorization-server', undefined, deps)).json();
  assert.equal(as.issuer, UP);
});
