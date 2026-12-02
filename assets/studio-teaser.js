// Studio "Coming soon" teaser (WEB 12-02, Ryan's order). A looping picture drawn here with plain elements, inline SVG and CSS: no video, no image file, no network.
// A made-up three-camera podcast: the cut goes wide, then to the laughing host on the punchline, then pushes in on a serious line, a best moment is marked, and a vertical Short flies out. About 13.6 s, then it loops.
// The two hosts are simple shapes with no names and no real people. The words are numbered in docs/studio-coming-soon-words-1202.md (FOR RYAN'S YES); tests/studio-soon-1202.test.mjs compares the two.
// The moving parts are aria-hidden; a hidden paragraph states the same story in plain text. Reduced motion: no timers, one finished still (the Short out). Timers stop when the page is hidden,
// when the element leaves the page, or when the address is not the Studio page; every listener is removed with them.
(function () {
  'use strict';
  var WORDS = {
    label: 'Illustration: Studio is coming soon.',
    region: 'A short animated example of Studio cutting a three-camera podcast',
    cams: ['Cam 1', 'Cam 2', 'Cam 3'],
    live: 'LIVE',
    lines: ['I tried cooking dinner for the whole team.', 'Now everyone knows where the fire exit is.', 'But seriously, ask for help early.'],
    best: 'Best moment',
    shortTag: 'Short'
  };
  var PAGE = '#/d/studio';
  var NS = 'http://www.w3.org/2000/svg';
  var TOTAL = 13600;

  function describe() {
    return 'A made-up podcast with two hosts and three cameras. Camera 1 shows both hosts at a desk, camera 2 is a close-up of the first host and camera 3 is a close-up of the second. ' +
      'The first host says: ' + WORDS.lines[0] + ' ' + WORDS.lines[1] + ' The cut goes to camera 3 for the second host laughing. ' +
      'Then it goes to camera 2 and pushes in as the first host says: ' + WORDS.lines[2] + ' A best moment is marked on the timeline and a vertical Short called ' + WORDS.best + ' flies out of the monitor.';
  }
  function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; }
  function sv(tag, attrs, kids) {
    var n = document.createElementNS(NS, tag);
    for (var k in attrs) n.setAttribute(k, attrs[k]);
    (kids || []).forEach(function (c) { n.appendChild(c); });
    return n;
  }
  // One host, drawn around (0,0) = the middle of the head. who is 'a' or 'b'; the mouth and the head carry classes so the CSS can talk and laugh.
  function host(who, x, y, s) {
    return sv('g', { transform: 'translate(' + x + ' ' + y + ') scale(' + s + ')', 'class': 'stz-host stz-host-' + who }, [
      sv('rect', { x: '-16', y: '12', width: '32', height: '34', rx: '12', 'class': 'stz-body' }),
      sv('g', { 'class': 'stz-head' }, [
        sv('circle', { r: '11', 'class': 'stz-skin' }),
        sv('path', { d: 'M-11 -2 C-12 -14 12 -14 11 -2 C7 -8 -6 -8 -11 -2 Z', 'class': 'stz-hair' }),
        sv('circle', { cx: '-4', cy: '0', r: '1.3', 'class': 'stz-eye' }), sv('circle', { cx: '4', cy: '0', r: '1.3', 'class': 'stz-eye' }),
        sv('path', { d: 'M-6 1 Q-4 -2 -2 1 M2 1 Q4 -2 6 1', 'class': 'stz-eye-laugh' }),
        sv('ellipse', { cx: '0', cy: '5.5', rx: '3', ry: '1.4', 'class': 'stz-mouth stz-mouth-' + who })
      ]),
      sv('rect', { x: '8', y: '16', width: '3', height: '9', rx: '1.5', 'class': 'stz-mic' })
    ]);
  }
  function view(n) {
    var s = sv('svg', { viewBox: '0 0 160 90', 'class': 'stz-view stz-view-' + n, 'aria-hidden': 'true', focusable: 'false', preserveAspectRatio: 'xMidYMid slice' });
    s.appendChild(sv('rect', { width: '160', height: '90', 'class': 'stz-wall' }));
    s.appendChild(sv('rect', { x: '6', y: '8', width: '26', height: '16', rx: '2', 'class': 'stz-shelf' }));
    if (n === 1) { s.appendChild(host('a', 50, 40, 1)); s.appendChild(host('b', 112, 40, 1)); s.appendChild(sv('rect', { x: '0', y: '66', width: '160', height: '24', 'class': 'stz-desk' })); }
    else { s.appendChild(host(n === 2 ? 'a' : 'b', 80, 36, 2)); s.appendChild(sv('rect', { x: '0', y: '80', width: '160', height: '10', 'class': 'stz-desk' })); }
    return s;
  }
  function playIcon() {
    return sv('svg', { viewBox: '0 0 24 24', width: '22', height: '22', 'class': 'stz-play', 'aria-hidden': 'true', focusable: 'false' }, [
      sv('circle', { cx: '12', cy: '12', r: '11', 'class': 'stz-play-bg' }), sv('path', { d: 'M9.5 7.5 L17 12 L9.5 16.5 Z', 'class': 'stz-play-tri' })]);
  }

  function make() {
    var reduce = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : { matches: false };
    var root = el('section', 'stz'); root.setAttribute('aria-label', WORDS.region);
    var scene = el('div', 'stz-scene'); scene.setAttribute('aria-hidden', 'true');
    ['data-cam', 'data-speaker', 'data-laugh', 'data-zoom', 'data-sub', 'data-marker', 'data-short', 'data-run'].forEach(function (a) { scene.setAttribute(a, '0'); });
    scene.setAttribute('data-speaker', 'none'); scene.setAttribute('data-cam', '1');

    var stage = el('div', 'stz-stage'), main = el('div', 'stz-main');
    var prog = el('div', 'stz-prog'), progIn = el('div', 'stz-prog-in');
    [1, 2, 3].forEach(function (n) { var w = el('div', 'stz-pv stz-pv-' + n); w.appendChild(view(n)); progIn.appendChild(w); });
    var live = el('div', 'stz-live'); live.appendChild(el('span', 'stz-dot')); live.appendChild(el('span', '', WORDS.live));
    var sub = el('div', 'stz-sub');
    prog.appendChild(progIn); prog.appendChild(live); prog.appendChild(sub);
    var line = el('div', 'stz-line'), segs = el('div', 'stz-segs');
    ['stz-seg stz-seg-1', 'stz-seg stz-seg-3', 'stz-seg stz-seg-2'].forEach(function (c) { segs.appendChild(el('span', c)); });
    line.appendChild(segs); line.appendChild(el('span', 'stz-head-bar')); line.appendChild(el('span', 'stz-flag'));
    main.appendChild(prog); main.appendChild(line);

    var tiles = el('div', 'stz-tiles');
    [1, 2, 3].forEach(function (n) {
      var t = el('div', 'stz-tile stz-tile-' + n); t.appendChild(view(n));
      t.appendChild(el('span', 'stz-camtag', WORDS.cams[n - 1])); t.appendChild(el('span', 'stz-tilelive', WORDS.live)); tiles.appendChild(t);
    });
    var slot = el('div', 'stz-slot'), card = el('div', 'stz-short'), thumb = el('div', 'stz-thumb');
    thumb.appendChild(playIcon());
    card.appendChild(thumb); card.appendChild(el('span', 'stz-short-title', WORDS.best)); card.appendChild(el('span', 'stz-short-tag', WORDS.shortTag));
    slot.appendChild(card);
    stage.appendChild(main); stage.appendChild(tiles); stage.appendChild(slot);
    scene.appendChild(stage);
    var said = el('p', 'stz-sr', describe());
    root.appendChild(scene); root.appendChild(said); root.appendChild(el('p', 'stz-label', WORDS.label));

    var timer = 0, dead = false, queue = [];
    function set(k, v) { scene.setAttribute('data-' + k, v); }
    function say(i) { sub.textContent = i < 0 ? '' : WORDS.lines[i]; set('sub', i < 0 ? '0' : '1'); }
    function alive() { if (dead) return false; if (!root.isConnected || location.hash !== PAGE) { stop(); return false; } return true; }
    function halt() { if (timer) { clearTimeout(timer); timer = 0; } }
    function stop() { dead = true; halt(); document.removeEventListener('visibilitychange', onVis); window.removeEventListener('hashchange', onHash); if (reduce.removeEventListener) reduce.removeEventListener('change', onMotion); }
    function onVis() { if (dead) return; if (document.hidden) halt(); else start(); }
    function onHash() { if (location.hash !== PAGE) stop(); }
    function onMotion() { if (!dead) start(); }
    function reset() {
      set('cam', '1'); set('speaker', 'none'); set('laugh', '0'); set('zoom', '0'); set('marker', '0'); set('short', '0'); set('run', '0'); say(-1); scene.classList.remove('fade');
    }
    // [milliseconds from the start, what happens]. One timer at a time walks this list.
    var SCRIPT = [
      [0, function () { set('run', '1'); set('speaker', 'a'); }],
      [400, function () { say(0); }],
      [3400, function () { say(-1); }],
      [3800, function () { say(1); }],
      [5100, function () { set('speaker', 'none'); set('cam', '3'); set('laugh', '1'); }],      // the cut: on the punchline, to the laughing host
      [7000, function () { say(-1); set('laugh', '0'); }],
      [7300, function () { set('cam', '2'); set('speaker', 'a'); say(2); }],
      [7600, function () { set('zoom', '1'); }],                                               // the push-in on the serious line
      [9900, function () { say(-1); set('speaker', 'none'); set('marker', '1'); }],            // the best moment is marked
      [10700, function () { set('short', '1'); }],                                             // the Short flies out of the monitor
      [12900, function () { scene.classList.add('fade'); }]
    ];
    function step() {
      if (!alive()) return;
      var item = queue.shift();
      if (!item) { start(); return; }
      item[1]();
      var next = queue.length ? queue[0][0] : TOTAL;
      timer = setTimeout(function () { timer = 0; step(); }, Math.max(0, next - item[0]));
    }
    function start() {                                          // (re)start the loop, or with reduced motion draw the finished still
      halt(); reset();
      if (reduce.matches) {
        set('cam', '2'); set('zoom', '1'); say(2); set('marker', '1'); set('short', '1'); set('run', '1'); scene.setAttribute('data-still', '1'); return;
      }
      scene.removeAttribute('data-still');
      if (document.hidden) return;
      void scene.offsetWidth;                                   // the reflow lets the next phase animate from the start
      queue = SCRIPT.slice();
      timer = setTimeout(function () { timer = 0; step(); }, 80);
    }
    document.addEventListener('visibilitychange', onVis); window.addEventListener('hashchange', onHash);
    if (reduce.addEventListener) reduce.addEventListener('change', onMotion);
    timer = setTimeout(function () { timer = 0; if (alive()) start(); }, 100);       // an element that is never put on the page stops here, at its first look
    return root;
  }
  window.StudioTeaser = { make: make, words: WORDS };
})();
