// Perfect City "Coming soon" illustration (WEB 11-30, Ryan's order). A looping picture drawn here with plain elements and CSS: no video, no image file, no network.
// Three made-up examples, about 10 seconds each: a cursor moves to a chat box, a question types, "Searching...", three result cards slide in, a hold, a crossfade to the next.
// EVERY place name is invented and carries no number, score or rank. The words are numbered in docs/perfect-city-illustration-words-1130.md (FOR RYAN'S YES); tests/perfect-city-illustration.test.mjs compares the two.
// The moving parts are aria-hidden; a hidden paragraph states the same three examples in plain text. Reduced motion: no timers, the finished still of the chosen example. Timers stop when the page is hidden,
// when the element leaves the page, or when the address is not the Perfect City page; every listener is removed with them.
(function () {
  'use strict';
  var WORDS = {
    label: 'Illustration: Perfect City is coming soon.',
    searching: 'Searching...',
    region: 'Three example questions for Perfect City',
    dotsGroup: 'Choose an example',
    dotLabel: ['Show example 1 of 3', 'Show example 2 of 3', 'Show example 3 of 3'],
    examples: [
      { q: 'I’m looking to open a machining shop in the Midwest. Where are some viable locations?',
        cards: [['Marlow Junction', 'Skilled machinists nearby'], ['Eastbrook Yards', 'Low industrial rent'], ['Tillery Crossing', 'Highway and rail access']] },
      { q: 'I’m a restaurant franchisee. Where are good places for a new location within 2 hours of Columbus?',
        cards: [['Pennard Heights', 'Busy lunch traffic'], ['Corvin Park', 'Few similar restaurants nearby'], ['Hollis Ridge', 'Growing households']] },
      { q: 'Where should I open an antique and vintage clothing shop?',
        cards: [['Quillan Row', 'Walkable historic downtown'], ['Old Fennick', 'Weekend visitors'], ['Alder Lane Quarter', 'Low storefront rent']] }
    ]
  };
  var PAGE = '#/d/geo_intelligence';
  var NS = 'http://www.w3.org/2000/svg';
  var DOTS = [[16, 14], [38, 22], [27, 28]];          // where the small dot sits on each card's made-up outline: just dots, not a real place

  function describe() {
    var out = 'Three examples of a question and the made-up places that could answer it. ';
    WORDS.examples.forEach(function (e, i) {
      out += 'Example ' + (i + 1) + ' of 3: ' + e.q + ' ';
      e.cards.forEach(function (c) { out += c[0] + ': ' + c[1] + '. '; });
    });
    return out.trim();
  }
  function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; }
  function svg(tag, attrs) { var n = document.createElementNS(NS, tag); for (var k in attrs) n.setAttribute(k, attrs[k]); return n; }
  function mapIcon(i) {
    var s = svg('svg', { viewBox: '0 0 60 40', width: '56', height: '38', 'class': 'pcill-map', 'aria-hidden': 'true', focusable: 'false' });
    s.appendChild(svg('path', { d: 'M6 14 L18 5 L38 8 L54 6 L56 22 L46 35 L24 33 L9 28 Z', 'class': 'pcill-outline' }));
    s.appendChild(svg('circle', { cx: DOTS[i][0], cy: DOTS[i][1], r: '4', 'class': 'pcill-pin' }));
    return s;
  }

  function make() {
    var reduce = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : { matches: false };
    var root = el('section', 'pcill'); root.setAttribute('aria-label', WORDS.region);
    var scene = el('div', 'pcill-scene'); scene.setAttribute('aria-hidden', 'true'); scene.setAttribute('data-phase', 'idle');
    var box = el('div', 'pcill-box'), typed = el('span', 'pcill-typed'), caret = el('span', 'pcill-caret');
    box.appendChild(typed); box.appendChild(caret); box.appendChild(el('span', 'pcill-send'));
    var search = el('div', 'pcill-search'); search.appendChild(el('span', 'pcill-spin')); search.appendChild(el('span', '', WORDS.searching));
    var list = el('div', 'pcill-cards'), cards = [];
    for (var c = 0; c < 3; c++) {
      var card = el('div', 'pcill-card'), txt = el('div', 'pcill-text');
      txt.appendChild(el('strong', 'pcill-name')); txt.appendChild(el('span', 'pcill-why'));
      card.appendChild(mapIcon(c)); card.appendChild(txt); list.appendChild(card); cards.push(card);
    }
    var cursor = svg('svg', { viewBox: '0 0 16 22', width: '18', height: '24', 'class': 'pcill-cursor', focusable: 'false' });
    cursor.appendChild(svg('path', { d: 'M1 1 L1 17 L5 13 L8 20 L11 19 L8 12 L14 12 Z' }));
    scene.appendChild(box); scene.appendChild(search); scene.appendChild(list); scene.appendChild(cursor);
    var said = el('p', 'pcill-sr', describe());
    var nav = el('div', 'pcill-dots'); nav.setAttribute('role', 'group'); nav.setAttribute('aria-label', WORDS.dotsGroup);
    var buttons = WORDS.examples.map(function (_, i) {
      var b = el('button', 'pcill-dot'); b.type = 'button'; b.setAttribute('aria-label', WORDS.dotLabel[i]);
      b.addEventListener('click', function () { show(i); }); nav.appendChild(b); return b;
    });
    root.appendChild(scene); root.appendChild(said); root.appendChild(nav); root.appendChild(el('p', 'pcill-label', WORDS.label));

    var timer = 0, cur = 0, dead = false;
    function later(fn, ms) { timer = setTimeout(function () { timer = 0; if (alive()) fn(); }, ms); }
    function alive() { if (dead) return false; if (!root.isConnected || location.hash !== PAGE) { stop(); return false; } return true; }
    function halt() { if (timer) { clearTimeout(timer); timer = 0; } }
    function stop() { dead = true; halt(); document.removeEventListener('visibilitychange', onVis); window.removeEventListener('hashchange', onHash); if (reduce.removeEventListener) reduce.removeEventListener('change', onMotion); }
    function onVis() { if (dead) return; if (document.hidden) halt(); else show(cur); }
    function onHash() { if (location.hash !== PAGE) stop(); }
    function onMotion() { if (!dead) show(cur); }
    function fill(i) {
      var e = WORDS.examples[i];
      cards.forEach(function (card, k) { card.querySelector('.pcill-name').textContent = e.cards[k][0]; card.querySelector('.pcill-why').textContent = e.cards[k][1]; card.classList.remove('in'); });
      buttons.forEach(function (b, k) { if (k === i) b.setAttribute('aria-current', 'true'); else b.removeAttribute('aria-current'); });
      typed.textContent = '';
    }
    function show(i) {                                           // start example i (or, with reduced motion, draw its finished still)
      halt(); cur = i; fill(i); scene.classList.remove('fade');
      var q = WORDS.examples[i].q;
      if (reduce.matches) {
        scene.setAttribute('data-phase', 'still'); typed.textContent = q; cards.forEach(function (c) { c.classList.add('in'); }); return;
      }
      scene.setAttribute('data-phase', 'idle'); void scene.offsetWidth;                 // idle = everything at its start with no transition; the reflow lets the next phase animate
      later(function () {
        scene.setAttribute('data-phase', 'cursor');                                       // about 1.2 s: the cursor travels to the chat box
        later(function () {
          scene.setAttribute('data-phase', 'typing'); var n = 0, step = Math.max(20, Math.round(4000 / q.length));      // about 4 s of typing
          (function tick() { n++; typed.textContent = q.slice(0, n); if (n < q.length) later(tick, step); else later(searching, 250); })();
        }, 1250);
      }, 60);
      function searching() {
        scene.setAttribute('data-phase', 'search');                                       // about 1.3 s
        later(function () {
          scene.setAttribute('data-phase', 'cards'); var k = 0;                           // about 2.5 s: one card every 0.8 s, then the last one settles
          (function next() { cards[k].classList.add('in'); k++; if (k < 3) later(next, 800); else later(hold, 900); })();
        }, 1300);
      }
      function hold() {
        scene.setAttribute('data-phase', 'hold');                                         // about 1 s still, then a 0.5 s crossfade into the next example
        later(function () { scene.classList.add('fade'); later(function () { show((cur + 1) % 3); }, 500); }, 1000);
      }
    }
    document.addEventListener('visibilitychange', onVis); window.addEventListener('hashchange', onHash);
    if (reduce.addEventListener) reduce.addEventListener('change', onMotion);
    later(function () { show(0); }, 100);                       // an element that is never put on the page stops here, at its first look
    return root;
  }
  window.PerfectCityIllustration = { make: make, words: WORDS };
})();
