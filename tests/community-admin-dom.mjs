// A small stand-in DOM for the Community admin screens (BUILDER 12-21): enough of an element for assets/app-community-admin.js and the app's own h()
// (assets/app-library.js: on* attributes become listeners, class -> className, value -> .value, everything else an attribute). Not a test by itself: used by
// tests/community-admin-screens-1221.test.mjs (fake data) and tests/community_admin_pg_1221.mjs (a local Postgres).
import fs from 'node:fs';
import vm from 'node:vm';

const ROOT = new URL('..', import.meta.url);
export const read = p => fs.readFileSync(new URL(p, ROOT), 'utf8').replace(/\r\n/g, '\n');

class El {
  constructor(tag) { this.tag = tag; this.attrs = {}; this.children = []; this.listeners = {}; this.hidden = false; this.value = ''; this.className = ''; this.disabled = false; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return Object.hasOwn(this.attrs, k) ? this.attrs[k] : null; }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  set onclick(fn) { this.listeners.click = [fn]; }
  append(...kids) { for (const k of kids) this.children.push(k); }
  replaceChildren(...kids) { this.children = kids.flat().filter(k => k != null && k !== false); }
  set textContent(t) { this.children = [String(t)]; }
  get textContent() { return this.children.map(c => (c instanceof El ? c.textContent : String(c))).join(''); }
  *walk() { yield this; for (const c of this.children) if (c instanceof El) yield* c.walk(); }
  key(k) { for (const e of this.walk()) if (e.attrs['data-key'] === k) return e; return null; }
  keys(prefix) { return [...this.walk()].filter(e => (e.attrs['data-key'] || '').startsWith(prefix)); }
  async click() { for (const fn of this.listeners.click || []) await fn({ currentTarget: this }); }
}

// The app's h(), as in assets/app-library.js
export function h(tag, attrs = {}, ...children) {
  const el = new El(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value == null || value === false) continue;
    if (key.startsWith('on')) el.addEventListener(key.slice(2), value);
    else if (key === 'class') el.className = value;
    else if (key === 'value') el.value = value;
    else el.setAttribute(key, value === true ? '' : value);
  }
  for (const child of children.flat()) if (child != null && child !== false) el.append(child);
  return el;
}

// The page as returned by a view (an array of nodes), in one root to search
export const page = nodes => { const r = new El('main'); r.replaceChildren(...nodes); return r; };
export const visible = el => !!el && !el.hidden && el.textContent !== '';

export function loadAdmin(root = ROOT) {
  const win = {};
  vm.runInNewContext(fs.readFileSync(new URL('assets/app-community-admin.js', root), 'utf8'), { window: win, URL });
  return win.ryagramCommunityAdmin;
}

// The REAL assets/app-data.js over a stand-in supabase client (only rpc is used by these screens)
export function loadData(rpc, root = ROOT, invoke = async () => ({ data: { stored: true }, error: null })) {
  const win = {};
  vm.runInNewContext(fs.readFileSync(new URL('assets/app-data.js', root), 'utf8'), { window: win, console });
  return win.ryagramData({ rpc, functions: { invoke }, auth: { getSession: async () => ({ data: { session: null } }) } });
}

export const COMMUNITY = JSON.parse(read('community-source/community.json'));
