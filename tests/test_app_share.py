"""The Share box on every finished film (FACES 12-09): tools/maker-share/ (share-model.js, share.js, share.css) mounted on the AMV board, the song board, the compilation request card, the first-run results and My films.
THE REAL DIALOG IS NEVER SHOWN HERE (tkinter is stubbed before any import, subprocess.run refuses a dialog command). No browser, no share sheet, no platform page, no network: the real model and the real
share.js run under node in a tiny stand-in page; the real server answers the page and the assets on a free local port. Invented names and bytes only.

  S1 the words and the caption     the caption is the film's own name (stamp stripped) and one generic line; never a path or a drive letter; the LEGAL line
  S2 the platform addresses        well-known public pages only; encodeURIComponent; which carry the caption and which do not; email has no new tab
  S3 the size guard and detection  at the limit yes, one byte over no; the share sheet only when canShare says yes
  S4 the box (node)                the dialog, the legal line, rel and target, the clipboard on a press, no press by a script, no request before the box opens, nothing read over the guard
  S5 the server                    the three files by fixed name only, a wrong Host refused, the page carries the tags, the route gives a name and a size and no path
  S6 the pages                     the five film places mount the button; no external script, style or image; no inline script or style; no innerHTML
  S7 the style and the bundle      every rule under .share-, the fallbacks equal the house :root, ASCII only, the folder travels in a build

    py -I -B tests/test_app_share.py         (prints ok / FAIL lines, exits 1 on a failure)
"""
from __future__ import annotations

import os
import re
import sys
import tempfile
import threading
import types
from pathlib import Path

# ---- no real dialog, even in-process: tkinter is replaced BEFORE anything imports it, and subprocess.run refuses a dialog command (FACES 12-07)
os.environ["RYAGRAM_NO_DIALOGS"] = "1"
_tk0 = types.ModuleType("tkinter")
_fd0 = types.ModuleType("tkinter.filedialog")
TK_HITS0 = []


def _no_tk_dialog0(*a, **k):
    TK_HITS0.append(1)          # nothing is drawn: it answers "cancelled" and the check at the end of the test FAILS
    return ""


_fd0.askdirectory = _fd0.askopenfilename = _fd0.askopenfilenames = _fd0.asksaveasfilename = _no_tk_dialog0
_tk0.filedialog = _fd0
_tk0.Tk = _no_tk_dialog0
sys.modules["tkinter"] = _tk0
sys.modules["tkinter.filedialog"] = _fd0
import subprocess as _sp0  # noqa: E402

_real_run0 = _sp0.run
DIALOG_REFUSED0 = []


def _no_dialog_run0(cmd, *a, **k):
    text = " ".join(map(str, cmd)) if isinstance(cmd, (list, tuple)) else str(cmd)
    if "filedialog" in text or "askdirectory" in text or ("ryagram_folder_pick" in text and "--com" in text):
        DIALOG_REFUSED0.append(text[:60])
        raise AssertionError("a test tried to open a real file or folder dialog: stub every picker it can reach")
    return _real_run0(cmd, *a, **k)


_sp0.run = _no_dialog_run0
# ---- end guard

import http.client  # noqa: E402
import json  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
SHARE = TOOLS / "maker-share"
sys.path.insert(0, str(TOOLS))
NODE = shutil.which("node")
ENGINE = Path(os.environ.get("AMV_TEST_ENGINE") or os.path.join(tempfile.gettempdir(), "Ryagram-songreq-1206"))     # read only: the server imports its recipe module
FAILS = []


def check(ok, what):
    print(("  ok   " if ok else "  FAIL ") + what)
    if not ok:
        FAILS.append(what)


import desktop_maker as dm  # noqa: E402

MODEL_JS = (SHARE / "share-model.js").read_text(encoding="utf-8")
SHARE_JS = (SHARE / "share.js").read_text(encoding="utf-8")
SHARE_CSS = (SHARE / "share.css").read_text(encoding="utf-8")
ALLOWED_HOSTS = {"www.youtube.com", "www.tiktok.com", "www.instagram.com", "www.facebook.com", "twitter.com", "wa.me"}
DRIVER = r"""
const fs = require('fs'), vm = require('vm');
const [, , modelPath, sharePath] = process.argv;
const rd = p => fs.readFileSync(p, 'utf8').replace(/\r\n/g, '\n');
class Node {}
class Text extends Node { constructor(t) { super(); this.text = String(t); } }
class El extends Node {
  constructor(tag) { super(); this.tag = tag; this.attrs = {}; this.kids = []; this.on = {}; this.open = false; this._v = ''; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
  addEventListener(t, f) { (this.on[t] = this.on[t] || []).push(f); }
  append(...ks) { for (const k of ks) this.kids.push(k); }
  focus() { this.focused = true; } select() {}
  showModal() { this.open = true; } close() { this.open = false; for (const f of this.on.close || []) f(); }
  get hidden() { return 'hidden' in this.attrs; } set hidden(v) { if (v) this.attrs.hidden = ''; else delete this.attrs.hidden; }
  get disabled() { return 'disabled' in this.attrs; } set disabled(v) { if (v) this.attrs.disabled = ''; else delete this.attrs.disabled; }
  get value() { return this._v; } set value(v) { this._v = String(v); }
  set textContent(t) { this.kids = [new Text(t)]; }
  get textContent() { return this.kids.map(k => k instanceof Text ? k.text : k.textContent).join(''); }
  get cls() { return (this.attrs.class || '').split(/\s+/); }
  find(sel) {
    const out = [];
    const ok = n => sel[0] === '#' ? n.attrs.id === sel.slice(1) : sel[0] === '.' ? n.cls.includes(sel.slice(1)) : n.tag === sel;
    const walk = n => { for (const k of n.kids) if (k instanceof El) { if (ok(k)) out.push(k); walk(k); } };
    walk(this); return out;
  }
  querySelector(sel) { return this.find(sel)[0] || null; }
}
const body = new El('body');
const calls = { fetch: [], share: [], copy: [], blobRead: 0, cancelled: false };
const document = { createElement: t => new El(t), createTextNode: t => new Text(t), body, execCommand: () => false };
let cfg = {};
const nav = {
  clipboard: { writeText: async t => { if (cfg.copyFail) throw new Error('no'); calls.copy.push(t); } },
  canShare: d => cfg.canShare !== false && !!d && Array.isArray(d.files),
  share: async d => { calls.share.push({ n: d.files.length, type: d.files[0].type, name: d.files[0].name, text: d.text }); },
};
const fetchStub = async (url, o) => {
  calls.fetch.push({ url, headers: o && o.headers });
  const size = cfg.size === undefined ? 1000 : cfg.size;
  return { ok: true, headers: { get: k => (k.toLowerCase() === 'content-length' && !cfg.noLen ? String(size) : null) }, body: { cancel: async () => { calls.cancelled = true; } }, blob: async () => { calls.blobRead++; return new Blob([new Uint8Array(Math.min(size, 4000))]); } };
};
function fresh(c) {
  cfg = c || {}; body.kids = []; calls.fetch = []; calls.share = []; calls.copy = []; calls.blobRead = 0; calls.cancelled = false;
  const ctx = { window: {}, Node, document, navigator: cfg.noNav ? {} : nav, fetch: fetchStub, File, Blob, AbortController, console, setTimeout, clearTimeout, Uint8Array };
  vm.createContext(ctx);
  vm.runInContext(rd(modelPath), ctx);
  vm.runInContext(rd(sharePath), ctx);
  if (cfg.encFail) vm.runInContext('encodeURIComponent = function () { throw new URIError("x"); }', ctx);
  return ctx.window;
}
const press = (el, trusted) => { const ev = { isTrusted: trusted !== false, prevented: false, preventDefault() { this.prevented = true; } }; for (const f of el.on.click || []) f(ev); return ev; };
const wait = ms => new Promise(r => setTimeout(r, ms));
const text = el => el.textContent;
(async () => {
  const R = {};
  let w = fresh({});
  const opts = { name: 'amv-20261209-101530-ab12.mp4', source: { url: '/api/amv/film', headers: { 'X-Maker-Token': 'tok' } }, openFolder: async () => { R.opened = (R.opened || 0) + 1; } };
  const btn = w.ryagramShare.button(opts);
  R.buttonText = text(btn); R.noFetchBeforeOpen = calls.fetch.length === 0 && body.kids.length === 0;
  press(btn, false); R.scriptPressOpens = body.kids.length > 0;
  press(btn, true); await wait(30);
  const dlg = body.querySelector('.share-dialog');
  R.dlg = { tag: dlg.tag, open: dlg.open, text: text(dlg), legalCount: text(dlg).split(w.ryagramShareModel.LEGAL_LINE).length - 1, caption: dlg.querySelector('#share-caption').value,
    fetches: calls.fetch.map(f => f.url + '|' + JSON.stringify(f.headers)), label: dlg.attrs['aria-labelledby'] };
  const anchors = dlg.find('a');
  R.anchors = anchors.map(a => ({ id: a.attrs['data-platform'], href: a.attrs.href, target: a.attrs.target || null, rel: a.attrs.rel || null, text: text(a) }));
  const ta = dlg.querySelector('#share-caption'); ta.value = 'My title & more\n\nA line #1';
  const xa = anchors.find(a => a.attrs['data-platform'] === 'x'), ya = anchors.find(a => a.attrs['data-platform'] === 'youtube'), ea = anchors.find(a => a.attrs['data-platform'] === 'email');
  const s0 = press(xa, false); R.scriptPlatformPrevented = s0.prevented && calls.copy.length === 0;
  press(xa, true); await wait(20); R.afterX = { href: xa.attrs.href, copy: calls.copy.slice(), status: text(dlg.querySelector('.share-status')) };
  press(ya, true); await wait(20); R.afterY = { href: ya.attrs.href, copies: calls.copy.length };
  press(ea, true); await wait(20); R.afterE = { href: ea.attrs.href, target: ea.attrs.target || null };
  const sb = dlg.querySelector('#share-sheet');
  R.sheetEnabled = !sb.disabled && !sb.hidden;
  press(sb, false); await wait(10); R.scriptSharePress = calls.share.length;
  press(sb, true); await wait(20); R.shared = calls.share.slice();
  press(dlg.querySelector('#share-close'), true); R.closed = dlg.open === false;
  w = fresh({}); let b2 = w.ryagramShare.button(opts); press(b2, true); await wait(30); let d2 = body.querySelector('.share-dialog');
  const cap2 = d2.querySelector('#share-caption'), tk = d2.querySelector('#share-made');
  R.tick = { start: cap2.value, offAtStart: tk.checked !== true };
  tk.checked = true; for (const f of tk.on.change) f({ isTrusted: true }); R.tickOn = cap2.value;
  tk.checked = false; for (const f of tk.on.change) f({ isTrusted: true }); R.tickOff = cap2.value;
  tk.checked = true; for (const f of tk.on.change) f({ isTrusted: false }); R.tickScript = [cap2.value, tk.checked];
  const place = id => d2.find('a').find(a => a.attrs['data-platform'] === id), stat = () => text(d2.querySelector('.share-status'));
  press(place('instagram'), true); await wait(20); R.igNote = stat();
  press(place('email'), true); await wait(20); R.emailNote = stat();
  cfg.copyFail = true; press(place('youtube'), true); await wait(20); R.copyFail = stat(); cfg.copyFail = false;
  R.hintStart = [d2.querySelector('#share-hint').textContent, d2.querySelector('#share-sheet').textContent, d2.querySelector('#share-sheet').getAttribute('data-mode')];
  w = fresh({ size: 200000001 }); b2 = w.ryagramShare.button(opts); press(b2, true); await wait(30); d2 = body.querySelector('.share-dialog');
  const sb2 = d2.querySelector('#share-sheet');
  R.big = { blobRead: calls.blobRead, cancelled: calls.cancelled, mode: sb2.getAttribute('data-mode'), label: text(sb2), hint: d2.querySelector('#share-hint').textContent, status: text(d2.querySelector('.share-status')) };
  R.opened = 0; press(sb2, true); await wait(10); R.bigOpened = R.opened; R.bigShare = calls.share.length;
  w = fresh({ size: 200000000, noLen: true }); b2 = w.ryagramShare.button(opts); press(b2, true); await wait(30); d2 = body.querySelector('.share-dialog');
  R.atLimit = { blobRead: calls.blobRead, shareEnabled: !d2.querySelector('#share-sheet').disabled && d2.querySelector('#share-sheet').getAttribute('data-mode') === 'sheet' };
  w = fresh({ canShare: false }); b2 = w.ryagramShare.button(opts); press(b2, true); await wait(30); d2 = body.querySelector('.share-dialog');
  R.noSheet = { fetches: calls.fetch.length, mode: d2.querySelector('#share-sheet').getAttribute('data-mode'), label: text(d2.querySelector('#share-sheet')), hint: d2.querySelector('#share-hint').textContent, anchors: d2.find('a').length, legal: text(d2).includes(w.ryagramShareModel.LEGAL_LINE) };
  w = fresh({ noNav: true }); b2 = w.ryagramShare.button(opts); press(b2, true); await wait(30); d2 = body.querySelector('.share-dialog');
  R.noNav = { fetches: calls.fetch.length, mode: d2.querySelector('#share-sheet').getAttribute('data-mode'), anchors: d2.find('a').length };
  w = fresh({}); b2 = w.ryagramShare.button({ name: 'film.mp4' }); press(b2, true); await wait(20); d2 = body.querySelector('.share-dialog');
  R.noSource = { fetches: calls.fetch.length, mode: d2.querySelector('#share-sheet').getAttribute('data-mode'), hidden: d2.querySelector('#share-sheet').hidden };
  w = fresh({ size: 0, noLen: true }); b2 = w.ryagramShare.button(opts); press(b2, true); await wait(30); d2 = body.querySelector('.share-dialog');
  R.zero = { mode: d2.querySelector('#share-sheet').getAttribute('data-mode'), status: text(d2.querySelector('.share-status')), shared: calls.share.length };
  w = fresh({ encFail: true }); b2 = w.ryagramShare.button(opts); press(b2, true); await wait(30); d2 = body.querySelector('.share-dialog');
  const xa2 = d2.find('a').find(a => a.attrs['data-platform'] === 'x'), href0 = xa2.attrs.href; press(xa2, true); await wait(20);
  R.encFail = { copies: calls.copy.length, same: xa2.attrs.href === href0, status: text(d2.querySelector('.share-status')) };
  console.log(JSON.stringify(R));
})().catch(e => { console.log(JSON.stringify({ crash: String((e && e.stack) || e) })); });
"""
MODEL_DRIVER = r"""
const M = require(process.argv[2]);
const out = {};
const names = ['amv-20261209-101530-ab12.mp4', 'song-20261209-101530.mp4', 'my-first-film_v2-20261209-101530.mp4', 'C:\\Users\\bob\\Videos\\private.mp4', '/home/bob/x.mp4', '..\\evil.mp4', 'D:film.mp4', '.hidden.mp4', '', null, undefined, 'a'.repeat(300) + '.mp4', 'tab\tname\nline.mp4', 'amv.mp4'];
out.titles = names.map(n => M.titleFromName(n));
out.captions = names.map(n => M.captionFor(n).text);
out.capDesc = [M.captionFor('amv-20261209-101530-ab12.mp4', 'A short film.', false).text, M.captionFor('amv.mp4', 'C:\\Users\\bob\\x', false).text, M.captionFor('amv.mp4', '', true).text, M.captionFor('amv.mp4', '', false).text];
out.urls = {};
for (const id of M.PLATFORMS) out.urls[id] = M.platformUrl(id, { text: 'Hi & bye?\n\nTwo', title: 'Hi & bye?' });
out.xLong = M.platformUrl('x', { text: 'z'.repeat(1000) }).href.length;
out.unknown = M.platformUrl('myspace', { text: 'x' });
out.size = [0, 1, M.SHARE_FILE_MAX - 1, M.SHARE_FILE_MAX, M.SHARE_FILE_MAX + 1, -1, NaN, Infinity, '5', null].map(n => M.sizeOk(n));
const mk = c => ({ share() {}, canShare: c });
out.detect = [M.canShareFiles(mk(() => true), File), M.canShareFiles(mk(() => false), File), M.canShareFiles({ share() {} }, File), M.canShareFiles({ canShare: () => true }, File), M.canShareFiles(null, File), M.canShareFiles(mk(() => { throw new Error('x'); }), File), M.canShareFiles(mk(() => true), null), M.canShareFiles(mk(() => 'yes'), File)];
out.copy = [M.canCopy({ clipboard: { writeText() {} } }), M.canCopy({}), M.canCopy(null)];
const valid = h => { try { decodeURIComponent(h.split('?')[1] || ''); return true; } catch (e) { return false; } };
const lone = s => /[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/.test(s);
const E = String.fromCodePoint(0x1F600);
const tt = M.titleFromName('a'.repeat(99) + E + 'b'.repeat(8) + '.mp4');
out.emoji = { titleLen: Array.from(tt).length, titleEndsEmoji: tt.endsWith(E), titleLone: lone(tt) };
out.emojiX = [236, 237, 238, 239, 240].map(k => { const h = M.platformUrl('x', { text: 'a'.repeat(k) + E + 'b'.repeat(20) }).href; const t = decodeURIComponent(h.split('text=')[1]); return [valid(h), lone(t) || t.includes('\uFFFD'), Array.from(t).length <= 240]; });
out.emojiX2 = [237, 238, 239].map(k => { const h = M.platformUrl('x', { text: 'a'.repeat(k) + E.repeat(5) }).href; const t = decodeURIComponent(h.split('text=')[1]); return [lone(t) || t.includes('\uFFFD'), Array.from(t).length <= 240]; });
const sf = f => { try { return f(); } catch (e) { return { href: '', failed: true }; } };
const ls = sf(() => M.platformUrl('x', { text: 'x\uD83Dy' })), lw = sf(() => M.platformUrl('whatsapp', { text: 'x\uD83Dy' })), le = sf(() => M.platformUrl('email', { text: 'x\uDE00y', title: 'a\uD83D' }));
out.lone = [(ls.href || '').includes('x%EF%BF%BDy'), (lw.href || '').includes('x%EF%BF%BDy'), (le.href || '').includes('x%EF%BF%BDy'), !ls.failed && !lw.failed && !le.failed];
out.hostTable = M.HOSTS;
out.allUrls = M.PLATFORMS.map(id => M.platformUrl(id, { text: 'T', title: 'T' }).href);
const encSave = global.encodeURIComponent; global.encodeURIComponent = () => { throw new URIError('x'); };
out.encFail = ['x', 'whatsapp', 'email', 'youtube'].map(id => { try { const r = M.platformUrl(id, { text: 'T', title: 'T' }); return [!!r.failed, r.href === null]; } catch (e) { return ['threw']; } });
global.encodeURIComponent = encSave;
out.max = M.SHARE_FILE_MAX; out.legal = M.LEGAL_LINE; out.words = M.WORDS;
console.log(JSON.stringify(out));
"""


def node_json(src, args, tmp):
    f = tmp / "driver.js"
    f.write_text(src, encoding="utf-8")
    p = subprocess.run([NODE, str(f)] + [str(a) for a in args], capture_output=True, text=True, encoding="utf-8", timeout=120)
    if p.returncode != 0 or not p.stdout.strip():
        print(p.stderr[-800:])
        return None
    return json.loads(p.stdout.strip().splitlines()[-1])


LEGAL = "You're posting this yourself. Only share what you have the rights to."
work = Path(tempfile.mkdtemp(prefix="share-node-"))
try:
    print("S1 S2 S3  the model (node)")
    if not NODE:
        check(False, "S0 node is not on the path: the model and the box DID NOT RUN")
    else:
        D = node_json(MODEL_DRIVER, [SHARE / "share-model.js"], work)
        check(D is not None, "S0 the model loads under node and answers")
        if D:
            t = D["titles"]
            check(t[0] == "My AMV" and t[1] == "My song film" and t[2] == "my first film v2" and t[13] == "My AMV", f"S1 a bare amv or song name gets a plain title and the stamp is dropped ({t[0]!r}, {t[1]!r}, {t[2]!r})")
            check(all(x == "My film" for x in (t[3], t[4], t[5], t[6], t[7], t[8], t[9], t[10])), "S1 a name that holds a path, a drive letter, a leading dot, or nothing falls back to My film (never the path)")
            check(len(t[11]) <= 100 and "\t" not in t[12] and "\n" not in t[12], "S1 a title is at most 100 characters and has no control character")
            caps = D["captions"]
            check(all(not re.search(r"[A-Za-z]:|[\\/]|Users|bob", c) for c in caps) and all(c == t[k] for k, c in enumerate(caps)), "S1 the caption is the film's own title (and its own one-line description when the page has one), and never holds a path, a drive letter or a folder name")
            check(D["capDesc"] == ["My AMV\nA short film.", "My AMV", "My AMV\nMade with Ryagram", "My AMV"], f"S1 Made with Ryagram is added only when ticked, and a description that holds a path is dropped ({D['capDesc']})")
            WORDS_GAMES = {"share": "Share", "heading": "Share your film", "shareVideo": "Share this video", "shareHint": "Opens your computer's share menu with the video file.", "openFolder": "Open the folder", "folderHint": "Opens the folder with your video, so you can drag it where you want it.", "postOn": "Or post it on", "rowHint": "Each one opens in a new tab and copies your caption. Then add the video from your films folder.", "copiedNote": "Caption copied. {PLACE} is open in a new tab.", "copyFail": "Could not copy the caption. Select it below and copy it yourself.", "phoneApp": "On a computer, {PLACE} may ask you to use its phone app.", "caption": "Caption", "copy": "Copy", "copied": "Copied", "close": "Done", "madeWithTick": "Add Made with Ryagram", "madeWithLine": "Made with Ryagram", "tooBig": "This film is too big to share from here (over 200 MB). Use Open the folder instead."}
            check(all(D["words"].get(k) == v for k, v in WORDS_GAMES.items()), "S1 GAMES' dialog words are in the model letter for letter")
            check(not re.search(r"\b(Posted|Uploaded|Shared)\b|Connect your", " ".join(D["words"].values())) and not re.search(r"accept", " ".join(D["words"].values()), re.I), "S1 no word says Ryagram posted, uploaded or shared, promises a platform will accept the film, or asks to connect an account")
            check(D["legal"] == LEGAL and D["words"]["legal"] == LEGAL, "S1 LEGAL: the line is GAMES' words, exactly")
            u = D["urls"]
            check(u["youtube"]["href"] == "https://www.youtube.com/upload" and u["tiktok"]["href"] == "https://www.tiktok.com/upload" and u["instagram"]["href"] == "https://www.instagram.com/" and u["facebook"]["href"] == "https://www.facebook.com/", "S2 YouTube, TikTok, Instagram and Facebook open their own public page, with nothing in the address")
            check(not any(u[k]["inUrl"] or "?" in u[k]["href"] for k in ("youtube", "tiktok", "instagram", "facebook")) and all(u[k]["newTab"] for k in ("youtube", "tiktok", "instagram", "facebook", "x", "whatsapp")), "S2 those four carry no caption in the address, and every web page opens in a new tab")
            check(u["x"]["href"] == "https://twitter.com/intent/tweet?text=Hi%20%26%20bye%3F%0A%0ATwo" and u["whatsapp"]["href"] == "https://wa.me/?text=Hi%20%26%20bye%3F%0A%0ATwo", "S2 X and WhatsApp take the caption, encoded with encodeURIComponent (an & or ? cannot leak into the address)")
            check(u["email"]["href"] == "mailto:?subject=Hi%20%26%20bye%3F&body=Hi%20%26%20bye%3F%0D%0A%0D%0ATwo" and u["email"]["newTab"] is False, "S2 Email takes the subject and body, encoded, and is a plain mailto link (no new tab)")
            check(D["xLong"] < 400 and D["unknown"] is None, "S2 a long caption is cut for X, and an unknown platform gets no address")
            check(D["emoji"] == {"titleLen": 100, "titleEndsEmoji": True, "titleLone": False}, f"S1 the title is cut by code point: an emoji at character 100 stays whole ({D['emoji']})")
            check(all(v == [True, False, True] for v in D["emojiX"]) and all(v == [False, True] for v in D["emojiX2"]), f"S2 the cut for X is by code point: an emoji at characters 237 to 241 is never split and the address always decodes ({D['emojiX']}, {D['emojiX2']})")
            check(D["lone"] == [True, True, True, True], f"S2 a lone surrogate in an edited caption becomes a replacement character: no error, the address is still built ({D['lone']})")
            check(D["encFail"] == [[True, True], [True, True], [True, True], [False, False]], f"S2 if the address cannot be encoded the answer says so (no throw); the four plain pages are not affected ({D['encFail']})")
            hs = set(D["hostTable"].values())
            check(hs == ALLOWED_HOSTS and all(re.match(r"https://([A-Za-z0-9.-]+)", x) and re.match(r"https://([A-Za-z0-9.-]+)", x).group(1) in hs for x in D["allUrls"][:6]) and D["allUrls"][6].startswith("mailto:"), f"S2 one table of https hosts: every platform address starts with https:// and uses a host from the table ({sorted(hs)})")
            check(D["max"] == 200000000 and D["size"] == [False, True, True, True, False, False, False, False, False, False], f"S3 the size guard (200 MB): at the limit yes, one byte over no, and not a number is no ({D['size']})")
            check(D["detect"] == [True, False, False, False, False, False, False, False], f"S3 the share sheet only when the browser has share and canShare and canShare says yes ({D['detect']})")
            check(D["copy"] == [True, False, False], "S3 the clipboard is used only where the browser has it")
        print("S4  the box (node)")
        R = node_json(DRIVER, [SHARE / "share-model.js", SHARE / "share.js"], work)
        check(R is not None and "crash" not in R, "S4 share.js runs against a stand-in page" + ("" if R is None or "crash" not in R else " " + R["crash"][:300]))
        if R and "crash" not in R:
            check(R["buttonText"] == "Share" and R["noFetchBeforeOpen"] is True and R["scriptPressOpens"] is False, "S4 the button says Share; nothing is built or requested before a press; a press a script made opens nothing")
            d = R["dlg"]
            check(d["tag"] == "dialog" and d["open"] is True and d["label"] == "share-title" and all(x in d["text"] for x in ("Share your film", "Share this video", "Opens your computer's share menu with the video file.", "Or post it on", "Each one opens in a new tab and copies your caption.", "Caption", "Done", "Add Made with Ryagram")), "S4 the box is a dialog opened as a modal, with GAMES' title, hints, caption label, tick and Done")
            check(d["legalCount"] == 1 and LEGAL in d["text"], "S4 the one line about posting it yourself is on the box, once")
            check(d["fetches"] == ['/api/amv/film|{"X-Maker-Token":"tok"}'], f"S4 the only request is to the maker's own door for the film, with the token in a header ({d['fetches']})")
            check(d["caption"] == "My AMV", "S4 the caption box starts from the film's own name")
            an = {a["id"]: a for a in R["anchors"]}
            check(list(an) == ["youtube", "tiktok", "instagram", "facebook", "x", "whatsapp", "email"] and [a["text"] for a in R["anchors"]] == ["YouTube", "TikTok", "Instagram", "Facebook", "X", "WhatsApp", "Email"], "S4 the seven platform buttons, in order")
            check(all(an[k]["target"] == "_blank" and an[k]["rel"] == "noopener noreferrer" and an[k]["href"].startswith("https://") for k in ("youtube", "tiktok", "instagram", "facebook", "x", "whatsapp")), "S4 every web platform is a link with target=_blank and rel='noopener noreferrer' to an https page")
            check(an["email"]["target"] is None and an["email"]["href"].startswith("mailto:?"), "S4 Email is a mailto link without a new tab")
            check(R["scriptPlatformPrevented"] is True, "S4 a platform press a script made is stopped and copies nothing")
            check(R["afterX"]["copy"] == ["My title & more\n\nA line #1"] and R["afterX"]["href"] == "https://twitter.com/intent/tweet?text=My%20title%20%26%20more%0A%0AA%20line%20%231" and R["afterX"]["status"] == "Caption copied. X is open in a new tab.", f"S4 a press on X copies the caption AS EDITED and the address carries that text, encoded ({R['afterX']['href']})")
            check(R["afterY"]["href"] == "https://www.youtube.com/upload" and R["afterY"]["copies"] == 2 and R["afterE"]["href"].startswith("mailto:?subject=My%20title%20%26%20more&body="), "S4 YouTube gets the caption on the clipboard and nothing in its address; Email gets the edited subject and body")
            check(R["sheetEnabled"] is True and R["scriptSharePress"] == 0 and len(R["shared"]) == 1 and R["shared"][0]["n"] == 1 and R["shared"][0]["type"] == "video/mp4" and R["shared"][0]["name"] == "My AMV.mp4" and "My title" in R["shared"][0]["text"], f"S4 Share this video: ready after the film is read, a script press does nothing, one press gives the share sheet ONE mp4 file and the edited text ({R['shared']})")
            check(R["closed"] is True and R["hintStart"] == ["Opens your computer's share menu with the video file.", "Share this video", "sheet"], "S4 the first button is Share this video with its hint, and Done closes the box")
            check(R["tick"] == {"start": "My AMV", "offAtStart": True} and R["tickOn"] == "My AMV\nMade with Ryagram" and R["tickOff"] == "My AMV" and R["tickScript"] == ["My AMV", False], f"S4 Add Made with Ryagram is off at the start, adds the line when ticked, takes it away when unticked, and a script cannot tick it ({R['tick']}, {R['tickOn']!r})")
            check(R["igNote"] == "Caption copied. Instagram is open in a new tab. On a computer, Instagram may ask you to use its phone app." and R["emailNote"] == "Caption copied. Email is open." and R["copyFail"] == "Could not copy the caption. Select it below and copy it yourself.", f"S4 after a platform press the note names the place (the phone-app line for Instagram and TikTok), and a failed copy says so ({R['igNote']!r})")
            check(R["big"]["blobRead"] == 0 and R["big"]["cancelled"] is True and R["big"]["mode"] == "folder" and R["big"]["label"] == "Open the folder" and R["big"]["hint"] == "Opens the folder with your video, so you can drag it where you want it." and "too big" in R["big"]["status"] and R["bigOpened"] == 1 and R["bigShare"] == 0, f"S3 a film over the guard is never read: the first button becomes Open the folder (one press opens it), one plain sentence ({R['big']})")
            check(R["atLimit"] == {"blobRead": 1, "shareEnabled": True}, "S3 a film exactly at the guard is allowed")
            check(R["zero"]["mode"] == "folder" and "could not be read" in R["zero"]["status"] and R["zero"]["shared"] == 0, f"S3 a film of zero bytes is not offered to the share sheet and the page says it could not be read ({R['zero']})")
            check(R["encFail"] == {"copies": 1, "same": True, "status": "The caption could not be put in the address. Paste it on the page that opens."}, f"S4 if the address cannot be built, a press on X still copies the caption and says so in plain words ({R['encFail']})")
            check(R["noSheet"]["fetches"] == 0 and R["noSheet"]["mode"] == "folder" and R["noSheet"]["label"] == "Open the folder" and R["noSheet"]["hint"].startswith("Opens the folder with your video") and R["noSheet"]["anchors"] == 7 and R["noSheet"]["legal"] is True, "S3 a browser whose canShare says no: the film is not read, the first button is Open the folder with its hint, the platforms and the legal line stay")
            check(R["noNav"]["fetches"] == 0 and R["noNav"]["mode"] == "folder" and R["noNav"]["anchors"] == 7, "S3 a browser with no share or clipboard at all still shows the box")
            check(R["noSource"]["fetches"] == 0 and R["noSource"]["mode"] == "none" and R["noSource"]["hidden"] is True, "S4 a board with no film source and no folder door reads nothing and shows no first button")
finally:
    shutil.rmtree(work, ignore_errors=True)

print("S5  the server")
if not (ENGINE / "ryagram" / "local" / "engine.py").is_file():
    check(False, f"S0 the read-only engine folder {ENGINE} is not here: part S5 DID NOT RUN")
else:
    tmp = Path(tempfile.mkdtemp(prefix="share-test-"))
    for d in ("rec", "work", "films"):
        (tmp / d).mkdir()
    TOK = "tok-share_9"
    srv = dm.make_server(ENGINE, tmp / "rec", tmp / "work", tmp / "films", port=0, token=TOK)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = dm.STATE["port"]

    def req(path, host=None, token=True):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
        c.putrequest("GET", path, skip_host=True)
        c.putheader("Host", host or f"127.0.0.1:{port}")
        if token:
            c.putheader("X-Maker-Token", TOK)
        c.endheaders()
        r = c.getresponse()
        out = (r.status, {k.lower(): v for k, v in r.getheaders()}, r.read())
        c.close()
        return out

    try:
        for p, f in (("/share-model.js", "share-model.js"), ("/share.js", "share.js"), ("/share.css", "share.css")):
            st, h, b = req(p, token=False)
            check(st == 200 and b == (SHARE / f).read_bytes() and h["content-type"].startswith(("text/javascript", "text/css")), f"S5 {p} is served from the Share folder, byte for byte")
        check(all(req(p, host="evil.example", token=False)[0] == 403 for p in ("/share.js", "/share-model.js", "/share.css")), "S5 the three files are refused for another Host name")
        check(all(req(p, token=False)[0] != 200 for p in ("/share.js/../desktop_maker.py", "/share.js%2f..%2fdesktop_maker.py", "/share-model.js.bak", "/Share.js", "/share.html", "/maker-share/share.js")), "S5 only the three fixed names are served: no other name, no path trick")
        st, h, body = req(f"/?t={TOK}", token=False)
        html = body.decode()
        tags = re.findall(r"<script\b[^>]*>", html)
        links = re.findall(r"<link\b[^>]*>", html)
        check(st == 200 and tags[:2] == ['<script src="/share-model.js">', '<script src="/share.js">'] and tags[-1] == '<script src="/maker.js">' and '<link rel="stylesheet" href="/share.css">' in links, f"S5 the page loads the Share box's two scripts and its style before the page script ({tags})")
        csp = h["content-security-policy"]
        check("script-src 'self';" in csp and "style-src 'self';" in csp and "connect-src 'self';" in csp and "http" not in csp and "unsafe" not in csp, "S5 the page's content policy is unchanged: its own scripts, styles and requests only")
        check(not re.search(r"<script\b(?![^>]*\bsrc=)", html) and "<style" not in html and not re.search(r"\bon[a-z]+=\"", html.split("</head>")[1]), "S5 no inline script, no inline style, no inline handler in the page")
        outside = [u for u in re.findall(r"""<(?:script|img|iframe|source|video|audio|link)\b[^>]*?\b(?:src|href)=["']([^"']+)["']""", html) if u.startswith(("http:", "https:", "//"))]
        check(not outside, f"S6 the page loads no script, style or image from outside ({outside[:3]})")
        _rx = re.compile(r"""<(?:script|img|iframe|source|video|audio|link)\b[^>]*?\b(?:src|href)=["']([^"']+)["']""")
        check(_rx.findall('<script src="https://x.example/a.js"></script><img src="//y.example/b.png">') == ["https://x.example/a.js", "//y.example/b.png"], "S6 the outside-address pattern really matches a planted outside script and image (it could never match before)")
        _keep = dm.SHARE_DIR
        dm.SHARE_DIR = tmp / "no-such-folder"
        try:
            def safe(p):
                try:
                    return req(p, token=False)
                except Exception:                      # a dropped connection is a crash of the handler
                    return (0, {}, b"{}")
            r404 = [safe(p) for p in ("/share.js", "/share-model.js", "/share.css")]
        finally:
            dm.SHARE_DIR = _keep
        check(all(r[0] == 404 and json.loads(r[2]) == {"error": "Not found."} for r in r404) and req("/share.js", token=False)[0] == 200, "S5 a copy with no Share folder answers the house 404 (no crash) and the server keeps answering")
        check(req("/api/share-film", token=False)[0] == 403, "S5 the film's name is not given without the token")
        st, h, b = req("/api/share-film")
        check(st == 200 and json.loads(b) == {"film": None}, "S5 with no film made, My films has nothing to share")
        film = tmp / "films" / "amv-20261209-101530-ab12.mp4"
        film.write_bytes(b"INVENTED-FILM-BYTES")
        dm.STATE["last_film"] = str(film)
        st, h, b = req("/api/share-film")
        j = json.loads(b)
        check(st == 200 and j == {"film": film.name, "size": 19} and str(tmp) not in b.decode() and "/" not in b.decode().replace("\\/", ""), f"S5 with a film made, the answer is its NAME and size only: no path ({j})")
        st, h, b = req(f"/film?t={TOK}", token=False)
        check(st == 200 and b == b"INVENTED-FILM-BYTES" and h.get("content-length") == "19", "S5 the door the Share box reads from answers the film with its size, so the guard can refuse before reading")
        check(req("/film", token=False)[0] == 403, "S5 and that door refuses a request with no token")
    finally:
        srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)

print("S6  the pages")
DM_TXT = (TOOLS / "desktop_maker.py").read_text(encoding="utf-8")
AMV_TXT = (TOOLS / "maker-amv" / "amv.js").read_text(encoding="utf-8")
SONG_TXT = (TOOLS / "maker-song" / "song.js").read_text(encoding="utf-8")
PAGE = dm.page_html()
mine = dm.maker_js()
check(mine.count("window.ryagramShare.button(") == 3 and 'id="film-share"' in PAGE and 'id="film-share-body"' in PAGE and "refreshFilmShare" in mine, "S6 the page script mounts the button on the compilation request's film card, the first-run results and My films")
check(AMV_TXT.count("window.ryagramShare.button(") == 1 and "filmSource: () =>" in AMV_TXT and "/api/amv/film" in AMV_TXT, "S6 the AMV board mounts the button beside Open the folder")
check(SONG_TXT.count("window.ryagramShare.button(") == 1 and "filmSource: () =>" in SONG_TXT and "/api/song/film" in SONG_TXT, "S6 the song board mounts the button beside Open the folder")
check("window.ryagramShare ?" in AMV_TXT and "window.ryagramShare ?" in SONG_TXT and mine.count("window.ryagramShare ?") + mine.count("!window.ryagramShare") >= 3, "S6 a page without the Share box still works: every mount asks first")
allj = MODEL_JS + SHARE_JS
check(not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(|new Function|\.src\s*=|importScripts|XMLHttpRequest|sendBeacon|WebSocket|localStorage|sessionStorage|document\.cookie", allj), "S6 no innerHTML, eval, script or image address set, beacon, socket, storage or cookie in the Share box")
check(len(re.findall(r"\bfetch\(", allj)) == 1 and "fetch(source.url" in SHARE_JS and not re.search(r"https?://", SHARE_JS), "S6 share.js makes ONE kind of request: the film from the maker's own door (a relative address); it names no web address")
hosts = set(re.findall(r"https?://([A-Za-z0-9.-]+)", MODEL_JS))
check(hosts == set() and "https://" in MODEL_JS and "noopener noreferrer" in SHARE_JS and "'_blank'" in SHARE_JS, f"S6 the only web addresses in the model are the well-known public pages ({sorted(hosts)})")
check(not re.search(r"https?://|<link|@import|url\(", SHARE_CSS), "S6 the style loads nothing from outside")
check("share-dialog" in SHARE_JS and "showModal" in SHARE_JS and "isTrusted" in SHARE_JS and "AbortController" in SHARE_JS, "S6 the box is a modal dialog, acts only on a person's press, and stops its read when it closes")
PAPER = ROOT / "proposals" / "FACES-SHARE-FILM-1209.md"
paper = PAPER.read_text(encoding="utf-8") if PAPER.is_file() else ""
check(LEGAL in paper and "LEGAL" in paper and "counsel list" in paper and "LEGAL (counsel list)" in MODEL_JS, "S6 LEGAL: the line is in the paper's counsel list and marked LEGAL in the code")

print("S7  the style and the bundle")
css = re.sub(r"/\*.*?\*/", "", SHARE_CSS, flags=re.S)
sels = [s.strip() for blk in re.findall(r"([^{}]+)\{", css) for s in blk.split(",")]
check(sels and all(s.startswith(".share-") for s in sels), f"S7 every rule of share.css starts with .share- ({len(sels)} selectors)")
root_block = DM_TXT[DM_TXT.index(":root{"):DM_TXT.index("*{box-sizing:border-box}")]
tokens = dict(re.findall(r"(--[a-z0-9-]+):([^;]+);", root_block))
bad = []
vars_ = []
for m in re.finditer(r"var\((--[a-z0-9-]+),", SHARE_CSS):         # the fallback runs to the matching close bracket
    i, depth = m.end(), 1
    while depth:
        depth += {"(": 1, ")": -1}.get(SHARE_CSS[i], 0)
        i += 1
    vars_.append((m.group(1), SHARE_CSS[m.end():i - 1]))
for name, fb in vars_:
    want = tokens.get(name)
    if want is None or re.sub(r"\s+", "", want) != re.sub(r"\s+", "", fb):
        bad.append((name, fb, want))
check(not bad and len(re.findall(r"var\(--", SHARE_CSS)) > 10, f"S7 every fallback in share.css equals the house :root value in desktop_maker.py ({bad[:3]})")
check(re.search(r"\.share-btn\{[^}]*min-height:44px", SHARE_CSS) is not None and ":focus-visible" in SHARE_CSS, "S7 the buttons are at least 44 px tall and show focus")
check((MODEL_JS + SHARE_JS + SHARE_CSS).isascii(), "S7 the Share box's three files are ASCII only")
import make_app_bundle as mab  # noqa: E402
check(mab.SHARE_FILES == ("share-model.js", "share.js", "share.css") and "maker-share" in mab.ALWAYS_PAGE_DIRS and (SHARE / "share.js").is_file() and not (SHARE / "fixture.js").exists(), "S7 the bundle builder names the Share folder as always shipped, and the folder holds no test fixture")
check(not any(re.search(r"Ryagram-scratch|C:/Users|D:/", f.read_text(encoding="utf-8")) for f in SHARE.iterdir()), "S7 no scratch folder or drive path in the Share files")

print("the end: no dialog was reached")
check(not TK_HITS0 and not DIALOG_REFUSED0, f"no picker was reached in this whole run (tk hits {len(TK_HITS0)}, refused dialog commands {len(DIALOG_REFUSED0)})")
print()
if FAILS:
    print(f"{len(FAILS)} FAILED")
    sys.exit(1)
print("all ok")
