// A very small stand-in for the parts of the DOM that assets/community-report.js uses (WEB 12-21): elements with attributes, children, text, events, remove(), and the simple selectors
// the page script and the tests use ('[attr]', '[attr=value]', '.class', 'tag', 'tag.class'). No layout, no styles: the real-Chrome check (tools/check-community-report.py) covers the look.
class Text {
  constructor(data) { this.data = String(data); this.parent = null; }
  get textContent() { return this.data; }
}
export class El {
  constructor(tag) { this.tag = tag.toLowerCase(); this.attrs = new Map(); this.kids = []; this.parent = null; this.listeners = {}; this.value = ''; this.checked = false; }
  setAttribute(k, v) { this.attrs.set(k, String(v)); }
  getAttribute(k) { return this.attrs.has(k) ? this.attrs.get(k) : null; }
  removeAttribute(k) { this.attrs.delete(k); }
  hasAttribute(k) { return this.attrs.has(k); }
  append(...xs) { for (const x of xs) { const n = typeof x === 'string' ? new Text(x) : x; if (n.parent) n.remove(); n.parent = this; this.kids.push(n); } }
  remove() { if (this.parent) { this.parent.kids = this.parent.kids.filter(k => k !== this); this.parent = null; } }
  get children() { return this.kids.filter(k => k instanceof El); }
  get textContent() { return this.kids.map(k => k.textContent).join(''); }
  set textContent(v) { this.kids.forEach(k => { k.parent = null; }); this.kids = []; if (v !== '') this.append(String(v)); }
  get id() { return this.getAttribute('id'); }
  addEventListener(type, fn) { (this.listeners[type] = this.listeners[type] || []).push(fn); }
  async dispatch(type) { const ev = { type, target: this, defaultPrevented: false, preventDefault() { this.defaultPrevented = true; } }; for (const fn of this.listeners[type] || []) await fn(ev); return ev; }
  matches(sel) {
    const m = sel.match(/^([a-z0-9]*)((?:\.[\w-]+)*)(?:\[([\w-]+)(?:=([^\]]*))?\])?$/i);
    if (!m) throw new Error('fake dom: selector not supported: ' + sel);
    const [, tag, classes, attr, val] = m;
    if (tag && this.tag !== tag.toLowerCase()) return false;
    const have = (this.getAttribute('class') || '').split(/\s+/);
    for (const c of classes.split('.').filter(Boolean)) if (!have.includes(c)) return false;
    if (attr && !(val === undefined ? this.hasAttribute(attr) : this.getAttribute(attr) === val.replace(/^["']|["']$/g, ''))) return false;
    return true;
  }
  querySelectorAll(sel) {                                     // 'a b' (descendant) is supported; each part is a simple selector
    const parts = sel.trim().split(/\s+/), out = [];
    const walk = (n, i) => { for (const k of n.children) { const hit = k.matches(parts[i]); if (hit && i === parts.length - 1) { if (!out.includes(k)) out.push(k); } walk(k, hit && i < parts.length - 1 ? i + 1 : i); } };
    walk(this, 0); return out;
  }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
}
export class Doc extends El {
  constructor() { super('body'); }
  createElement(t) { return new El(t); }
  createTextNode(s) { return new Text(s); }
  querySelectorAll(sel) { return [...(!/\s/.test(sel.trim()) && this.matches(sel) ? [this] : []), ...super.querySelectorAll(sel)]; }      // like a document: the body itself can match
}
// The Community page's cards, as the build wrote them: one <section class="recipe-card" id=".." data-community-kind="..">, in page order.
export function docFromPage(html) {
  const doc = new Doc();
  for (const m of html.matchAll(/<section class="recipe-card[^"]*" id="([^"]+)" data-community-kind="([^"]+)">/g)) {
    const s = doc.createElement('section'); s.setAttribute('class', 'recipe-card'); s.setAttribute('id', m[1]); s.setAttribute('data-community-kind', m[2]); doc.append(s);
  }
  return doc;
}

// ---------------------------------------------------------------------------------------------------------------- v1 additions (WEB 12-21)
// innerHTML is a trap: a page script that writes HTML puts the raw string in html and the tree comes out EMPTY of the text, so a test that reads the text back fails.
Object.defineProperty(El.prototype, 'innerHTML', { set(v) { this.html = String(v); this.kids.forEach(k => { k.parent = null; }); this.kids = []; }, get() { return this.html || ''; } });
const decode = s => s.replace(/&quot;/g, '"').replace(/&#x27;/g, "'").replace(/&#39;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
const VOID = new Set(['meta', 'link', 'br', 'input', 'img', 'hr', 'source']);
// The body of a page the build wrote, as a tree: every element with its attributes (so the hooks the page script looks for are the page's own), text in place. No script is run.
export function docFromHtml(html) {
  const doc = new Doc();
  const i = html.indexOf('<body');
  const bm = html.slice(i).match(/^<body([^>]*)>/);
  for (const m of bm[1].matchAll(/([\w:-]+)(?:="([^"]*)")?/g)) doc.setAttribute(m[1], m[2] === undefined ? '' : decode(m[2]));
  let cur = doc;
  const re = /<!--[\s\S]*?-->|<(\/?)([a-zA-Z][\w-]*)((?:\s+[^\s=>\/]+(?:="[^"]*")?)*)\s*\/?>|([^<]+)/g;
  re.lastIndex = i + bm[0].length;
  let m;
  while ((m = re.exec(html))) {
    if (m[4] !== undefined) { if (m[4].trim()) cur.append(decode(m[4])); continue; }
    if (!m[2]) continue;
    const tag = m[2].toLowerCase();
    if (m[1]) { if (tag === 'body') break; if (cur.tag === tag && cur.parent) cur = cur.parent; continue; }
    const n = new El(tag);
    for (const a of m[3].matchAll(/([^\s=>\/]+)(?:="([^"]*)")?/g)) n.setAttribute(a[1], a[2] === undefined ? '' : decode(a[2]));
    cur.append(n);
    if (!VOID.has(tag) && !m[0].endsWith('/>')) cur = n;
  }
  return doc;
}
