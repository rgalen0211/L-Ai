// Runs the REAL phone.js against a fake phone: a fake DOM, a fake microphone, and a fake AudioContext that behaves like iOS (born suspended, runs only if resume() was called
// inside the tap, before the Allow prompt). Prints one JSON line per scenario. Invented signals only. Used by tests/test_app_karaoke_phone_level.py.
'use strict';
const fs = require('fs');
const vm = require('vm');
const src = fs.readFileSync(process.argv[2], 'utf8');

async function scenario(name, opt) {
  const els = {}, posts = [], log = { ctxClosed: false, reloaded: false, strokes: 0 };
  const mk = id => ({ id, hidden: false, disabled: false, value: '', textContent: '', handlers: {}, width: 300, height: 60,
    addEventListener(t, f) { this.handlers[t] = f; }, getContext() { return { clearRect() {}, beginPath() {}, moveTo() {}, lineTo() {}, stroke() { log.strokes++; } }; } });
  const document = { getElementById: id => els[id] || (els[id] = mk(id)) };
  let inGesture = false, frame = null, intervals = [], sigOn = true;
  class Ctx {
    constructor() { this.state = 'suspended'; this.id = name; }
    resume() { if (inGesture && opt.resumeWorks !== false) { this.state = 'running'; return Promise.resolve(); } return new Promise(() => {}); }      // outside the tap: never answers
    close() { log.ctxClosed = true; this.state = 'closed'; return Promise.resolve(); }
    createAnalyser() { const ctx = this; return { fftSize: 512, getByteTimeDomainData(d) { for (let i = 0; i < d.length; i++) d[i] = (ctx.state === 'running' && sigOn && opt.signal !== 'flat') ? 128 + Math.round(60 * Math.sin(i / 3)) : 128; } }; }
    createMediaStreamSource() { return { connect() {} }; }
  }
  class Rec {
    constructor() { this.state = 'inactive'; this.mimeType = 'audio/mp4'; }
    start() { this.state = 'recording'; }
    stop() { this.state = 'inactive'; if (this.ondataavailable) this.ondataavailable({ data: { size: 5000 } }); if (this.onstop) this.onstop(); }
  }
  const stream = { getVideoTracks: () => [], getAudioTracks: () => [{}], getTracks: () => [{ stop() {} }] };
  const win = { AudioContext: Ctx, MediaRecorder: Rec };
  const ctxo = {
    document, window: win, MediaRecorder: Rec, Blob: class { constructor(p, o) { this.size = 5000; this.type = (o && o.type) || ''; } },
    navigator: { userAgent: opt.ua || 'Mozilla/5.0 (iPhone) AppleWebKit CriOS/120', mediaDevices: { getUserMedia: () => { inGesture = false; return opt.deny ? Promise.reject({ name: 'NotAllowedError' }) : Promise.resolve(stream); } } },
    location: { origin: 'https://192.168.0.2:1', pathname: '/k', reload() { log.reloaded = true; } },
    sessionStorage: { _m: {}, getItem(k) { return this._m[k] || null; }, setItem(k, v) { this._m[k] = v; } },
    fetch: (u, o) => { posts.push({ u, b: o && o.body && typeof o.body === 'string' ? JSON.parse(o.body) : null }); return Promise.resolve({ ok: true, json: async () => ({}) }); },
    requestAnimationFrame: f => { frame = f; return 1; }, cancelAnimationFrame() { frame = null; },
    setInterval: f => { intervals.push(f); return intervals.length; }, clearInterval() {}, setTimeout, clearTimeout, Promise, Uint8Array, Math, Object, JSON, Number, Date, Error, isFinite,
  };
  vm.runInNewContext(src, ctxo);
  els.code.value = 'ABCDEF'; els.code.handlers.input();
  inGesture = true;                                            // the tap
  const done = els.rec.handlers.click({ isTrusted: true });    // everything up to the first await runs inside the tap
  await done;
  for (let i = 0; i < (opt.frames || 5) && frame; i++) { const f = frame; frame = null; f(); }
  intervals.forEach(f => f());
  return { name, level: document.getElementById('level').value, levelRowHidden: document.getElementById('level-row').hidden, msg: document.getElementById('msg').textContent, reloadRowHidden: document.getElementById('reload-row').hidden,
    ctxClosed: log.ctxClosed, strokes: log.strokes, recPosts: posts.filter(p => p.b && p.b.s === 'recording').map(p => p.b), blocked: posts.filter(p => p.b && p.b.s === 'blocked').map(p => p.b), stored: ctxo.sessionStorage._m['ryagram-k-code'] };
}
(async () => {
  const out = [];
  out.push(await scenario('ios_ok', {}));
  out.push(await scenario('never_runs', { resumeWorks: false }));
  out.push(await scenario('muted', { signal: 'flat', frames: 200 }));
  out.push(await scenario('denied_chrome', { deny: true }));
  out.push(await scenario('denied_safari', { deny: true, ua: 'Mozilla/5.0 (iPhone) AppleWebKit Version/17 Safari' }));
  console.log(JSON.stringify(out));
})();
