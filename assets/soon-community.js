// Community "Coming soon" teaser (WEB 12-02, Ryan's order). Uses assets/soon-teaser-kit.js for the loop; this file only draws the scene and lists the steps. About 13.8 s, then it loops.
// A made-up creator's film gets a "recipe card": a small film picture and four icons only (data, frames, look, voice) and a Recipe tag. A Private / Public switch flips to Public, the card flies into a feed of other
// made-up creators' cards (one more recipe and two frame templates, each tagged), a plain coin tag shows one card can be sold, then a made-up viewer taps "Use this recipe" and the look of the viewer's own film
// picture swaps to match. Flat shapes only: no real person, brand, photo or figure; the avatars are plain shapes with no names. The words are numbered in docs/community-coming-soon-words-1202.md
// (FOR RYAN'S YES); tests/community-soon-1202.test.mjs compares the two.
(function () {
  'use strict';
  var WORDS = {
    label: 'Illustration: Community is coming soon.',
    region: 'A short animated example of Community: a recipe for a film is switched from private to public, joins a feed of recipes and frame templates, and a viewer uses a recipe on their own film',
    recipe: 'Recipe', frames: 'Frames', pub: 'Public', priv: 'Private', use: 'Use this recipe'
  };
  var TOTAL = 13800;
  var STEPS = ['data', 'frames', 'look', 'voice'];

  function describe() {
    return 'A small card shows how a made-up creator made a film: a tiny picture of the film and four icons for the steps, which are the data, the frames, the look and the voice, with a tag that says ' + WORDS.recipe + '. ' +
      'A switch at the top reads ' + WORDS.priv + ' and then ' + WORDS.pub + '. When it flips to ' + WORDS.pub + ', the card flies into a feed of cards from other made-up creators: one more recipe and two frame templates, ' +
      'each with a grid of small frames and a tag that says ' + WORDS.frames + '. A small coin tag sits on one card to show it can be sold. Then a second made-up person taps ' + WORDS.use + ' on a card, ' +
      'and the picture of their own film beside it changes to the same look.';
  }

  function build(h) {
    var el = h.el, sv = h.sv, scene = el('div', 'scm');
    function S(tag, attrs, kids) { return sv(tag, attrs, kids); }
    function svg(cls, vb, kids) { return S('svg', { viewBox: vb, 'class': cls, 'aria-hidden': 'true', focusable: 'false' }, kids); }
    function icon(kind) {
      var k = {
        data: [S('path', { d: 'M5 20V12M12 20V5M19 20V14', 'class': 'ic-s', 'stroke-width': '4' })],
        frames: [S('path', { d: 'M3 3h8v8H3zM13 3h8v8h-8zM3 13h8v8H3zM13 13h8v8h-8z' })],
        look: [S('path', { d: 'M12 3a9 9 0 1 0 0 18c1.5 0 2.1-1.1 1.6-2.3-.5-1.3.3-2.3 1.7-2.3H18a3 3 0 0 0 3-3C21 6.8 17 3 12 3z' }), S('circle', { cx: '7.5', cy: '11', r: '1.6', 'class': 'ic-h' }), S('circle', { cx: '10.5', cy: '6.8', r: '1.6', 'class': 'ic-h' }), S('circle', { cx: '15.5', cy: '7.4', r: '1.6', 'class': 'ic-h' })],
        voice: [S('rect', { x: '9', y: '3', width: '6', height: '11', rx: '3' }), S('path', { d: 'M5.5 11a6.5 6.5 0 0 0 13 0M12 18v3', 'class': 'ic-s', 'stroke-width': '2' })],
        globe: [S('circle', { cx: '12', cy: '12', r: '8.5', 'class': 'ic-s', 'stroke-width': '2' }), S('path', { d: 'M3.5 12h17M12 3.5c3 3.2 3 13.8 0 17M12 3.5c-3 3.2-3 13.8 0 17', 'class': 'ic-s', 'stroke-width': '1.6' })],
        lock: [S('rect', { x: '5', y: '10.5', width: '14', height: '10', rx: '2.4' }), S('path', { d: 'M8 10.5V8a4 4 0 0 1 8 0v2.5', 'class': 'ic-s', 'stroke-width': '2.2' })],
        coin: [S('circle', { cx: '12', cy: '12', r: '10.5', 'class': 'cn-o' }), S('circle', { cx: '12', cy: '12', r: '7.2', 'class': 'cn-i' }), S('path', { d: 'M12 7.4l1.5 3.1 3.4.5-2.5 2.4.6 3.4-3-1.6-3 1.6.6-3.4-2.5-2.4 3.4-.5z', 'class': 'cn-s' })]
      }[kind];
      return svg('scm-ic ic-' + kind, '0 0 24 24', k);
    }
    function avatar(cls) {                                                 // a plain shape: a head and shoulders on a colour; no face, no name
      return svg('scm-av ' + cls, '0 0 24 24', [S('circle', { cx: '12', cy: '9.6', r: '4.2', 'class': 'av-h' }), S('path', { d: 'M4 24a8 7.4 0 0 1 16 0z', 'class': 'av-b' })]);
    }
    function thumb(cls) {                                                  // a film picture: sky, sun, two hills; the palette comes from the pal-* class
      return svg('scm-thumb ' + cls, '0 0 120 68', [S('rect', { width: '120', height: '68', 'class': 'tb-sky' }), S('circle', { cx: '92', cy: '20', r: '9', 'class': 'tb-sun' }),
        S('path', { d: 'M0 68V46Q30 28 60 44T120 40V68Z', 'class': 'tb-h1' }), S('path', { d: 'M0 68V57Q40 45 80 57T120 54V68Z', 'class': 'tb-h2' })]);
    }
    function grid(kind) {                                                  // a frame template: a grid of small frames
      var r = kind === 1 ? [[0, 2, 36, 30], [42, 2, 36, 30], [84, 2, 36, 30], [0, 36, 36, 30], [42, 36, 36, 30], [84, 36, 36, 30]] : [[0, 2, 120, 30], [0, 36, 36, 30], [42, 36, 36, 30], [84, 36, 36, 30]], k = [];
      r.forEach(function (b, i) {
        k.push(S('rect', { x: b[0], y: b[1], width: b[2], height: b[3], rx: '3', 'class': 'gf gf' + ((i + kind * 2) % 6) }));
        k.push(S('circle', { cx: b[0] + b[2] * 0.7, cy: b[1] + b[3] * 0.35, r: '4', 'class': 'gs' }));
      });
      return svg('scm-thumb scm-grid', '0 0 120 68', k);
    }
    function card(cls, kind, art, av) {
      var c = el('div', 'scm-card ' + cls), tw = el('div', 'scm-tw'), row = el('div', 'scm-row');
      tw.appendChild(art); tw.appendChild(avatar(av)); c.appendChild(tw);
      if (kind === 'recipe') {
        var st = el('div', 'scm-steps');
        STEPS.forEach(function (s, i) { var w = el('span', 'scm-st scm-st' + (i + 1)); w.appendChild(icon(s)); st.appendChild(w); });
        row.appendChild(st);
      }
      row.appendChild(el('span', 'scm-tag scm-tag-' + kind, kind === 'recipe' ? WORDS.recipe : WORDS.frames));
      c.appendChild(row);
      return c;
    }
    var top = el('div', 'scm-top'), dots = el('div', 'scm-dots');
    for (var d = 0; d < 3; d++) dots.appendChild(el('span', 'scm-dot'));
    var pill = el('div', 'scm-pill'), hi = el('span', 'scm-hi'), sp = el('span', 'scm-seg scm-seg-priv'), sb = el('span', 'scm-seg scm-seg-pub');
    sp.appendChild(icon('lock')); sp.appendChild(el('span', 'scm-sw', WORDS.priv)); sb.appendChild(icon('globe')); sb.appendChild(el('span', 'scm-sw', WORDS.pub));
    pill.appendChild(hi); pill.appendChild(sp); pill.appendChild(sb); top.appendChild(dots); top.appendChild(pill);
    var feed = el('div', 'scm-feed');
    var a = card('cA', 'recipe', thumb('pal-warm'), 'av1'), b = card('cB', 'recipe', thumb('pal-cool'), 'av2'), c = card('cC', 'frames', grid(1), 'av3'), g = card('cD', 'frames', grid(2), 'av2');
    var use = el('span', 'scm-use', WORDS.use); use.appendChild(el('span', 'scm-ring')); b.querySelector('.scm-tw').appendChild(use);
    var coin = icon('coin'); coin.setAttribute('class', 'scm-ic scm-coin'); b.appendChild(coin);
    [a, b, c, g].forEach(function (x) { feed.appendChild(x); });
    var vw = el('div', 'scm-vw'), vt = thumb('scm-vthumb pal-gray'), dd = el('div', 'scm-pd');
    ['#8fd3d1', '#2f9d9a', '#1c6f78'].forEach(function (_, i) { dd.appendChild(el('span', 'scm-pdot scm-pdot' + (i + 1))); });
    vw.appendChild(avatar('av4')); vw.appendChild(dd); vw.appendChild(vt);
    scene.appendChild(top); scene.appendChild(feed); scene.appendChild(vw);

    function set(k, v) { scene.setAttribute('data-' + k, v); }
    function reset() { ['run', 'c', 'i1', 'i2', 'i3', 'i4', 'feed', 'coin', 'viewer', 'tap', 'applied'].forEach(function (k) { set(k, '0'); }); set('ch', 'priv'); scene.classList.remove('fade'); }
    var steps = [
      { ms: 0, run: function () { set('run', '1'); } },
      { ms: 200, run: function () { set('c', '1'); } },                         // the recipe card of a made-up creator's film appears
      { ms: 1100, run: function () { set('i1', '1'); } },                       // the steps appear as icons: data, frames, look, voice
      { ms: 1700, run: function () { set('i2', '1'); } },
      { ms: 2300, run: function () { set('i3', '1'); } },
      { ms: 2900, run: function () { set('i4', '1'); } },
      { ms: 4400, run: function () { set('ch', 'pub'); } },                     // the channel switch flips from Private to Public
      { ms: 5600, run: function () { set('feed', '1'); } },                     // the card flies into the feed of other creators' cards
      { ms: 7300, run: function () { set('coin', '1'); } },                     // a coin tag: this one can be sold
      { ms: 8300, run: function () { set('viewer', '1'); } },                   // a viewer arrives
      { ms: 9300, run: function () { set('tap', '1'); } },                      // taps Use this recipe
      { ms: 9900, run: function () { set('applied', '1'); } },                  // the viewer's own film takes the recipe's look
      { ms: 12900, run: function () { scene.classList.add('fade'); } }
    ];
    function still() {                                                          // reduced motion: the feed with the three other cards, the coin tag and the restyled film
      reset(); set('run', '1'); set('c', '1'); set('ch', 'pub'); ['i1', 'i2', 'i3', 'i4', 'feed', 'coin', 'viewer', 'applied'].forEach(function (k) { set(k, '1'); });
    }
    return { root: scene, steps: steps, still: still, reset: reset };
  }
  function make() {
    return window.ryagramSoonKit.make({ id: 'community', hashId: 'community', label: WORDS.label, regionLabel: WORDS.region, description: describe(), total: TOTAL, build: build });
  }
  if (window.ryagramSoonKit) window.ryagramSoonKit.register('community', make);
  window.CommunityTeaser = { make: make, words: WORDS };
})();
