// Shared scaffold for the Coming soon teasers (WEB 12-02). A page's scene file only draws and lists its steps; this file owns the loop and the cleanup.
// ryagramSoonKit.make({id, hashId, label, regionLabel, description, total, build(h)}) -> <section>. build(h) gets h = {el, sv} and returns
// {root: the aria-hidden scene, steps: [{ms, run()}], still(): the finished picture, reset(): back to the start (optional)}. ryagramSoonKit.register(id, fn) / teaser(id) lets the department page find a teaser by id.
// One setTimeout at a time, no setInterval, no network. Reduced motion: no timers, still() once. Hidden tab: paused, resumed when shown. The loop stops, and every listener goes, when the section leaves the page or the hash is not #/d/<hashId>.
(function () {
  'use strict';
  var NS = 'http://www.w3.org/2000/svg', reg = {};
  function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; }
  function sv(tag, attrs, kids) {
    var n = document.createElementNS(NS, tag);
    for (var k in attrs) n.setAttribute(k, attrs[k]);
    (kids || []).forEach(function (c) { n.appendChild(c); });
    return n;
  }
  function make(c) {
    var reduce = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : { matches: false };
    var page = '#/d/' + c.hashId, b = c.build({ el: el, sv: sv }), steps = b.steps, total = c.total || steps[steps.length - 1].ms + 800;
    var root = el('section', 'sk'); root.setAttribute('aria-label', c.regionLabel);
    b.root.setAttribute('aria-hidden', 'true');
    root.appendChild(b.root); root.appendChild(el('p', 'sk-sr', c.description)); root.appendChild(el('p', 'sk-label', c.label));
    var timer = 0, dead = false, i = 0;
    function halt() { if (timer) { clearTimeout(timer); timer = 0; } }
    function stop() { dead = true; halt(); document.removeEventListener('visibilitychange', onVis); window.removeEventListener('hashchange', onHash); if (reduce.removeEventListener) reduce.removeEventListener('change', onMotion); }
    function alive() { if (dead) return false; if (!root.isConnected || location.hash !== page) { stop(); return false; } return true; }
    function onVis() { if (dead) return; if (document.hidden) halt(); else start(); }
    function onHash() { if (location.hash !== page) stop(); }
    function onMotion() { if (!dead) start(); }
    function step() {
      if (!alive()) return;
      var s = steps[i++];
      if (!s) { start(); return; }
      s.run();
      timer = setTimeout(function () { timer = 0; step(); }, Math.max(0, (i < steps.length ? steps[i].ms : total) - s.ms));
    }
    function start() {
      halt(); i = 0; if (b.reset) b.reset();
      if (reduce.matches) { b.still(); b.root.setAttribute('data-still', '1'); return; }
      b.root.removeAttribute('data-still');
      if (document.hidden) return;
      void b.root.offsetWidth;
      timer = setTimeout(function () { timer = 0; step(); }, 80);
    }
    document.addEventListener('visibilitychange', onVis); window.addEventListener('hashchange', onHash);
    if (reduce.addEventListener) reduce.addEventListener('change', onMotion);
    timer = setTimeout(function () { timer = 0; if (alive()) start(); }, 100);       // a section never put on the page stops at its first look
    return root;
  }
  window.ryagramSoonKit = { make: make, register: function (id, fn) { reg[id] = fn; }, teaser: function (id) { return Object.prototype.hasOwnProperty.call(reg, id) ? reg[id]() : null; } };
})();
