// Moments "Coming soon" teaser (WEB 12-02, Ryan's order). Uses assets/soon-teaser-kit.js for the loop; this file only draws the scene and lists the steps. About 12.4 s, then it loops.
// A made-up chat prompt ("make me laugh" on one loop, "give me hope" on the next), eight simple invented clip thumbnails slide in, four light up and drop onto a timeline, an arc rises across it
// (Start, Build, Payoff) and a short-film card appears. Flat shapes only: no photo, no real person, no brand mark. The words are numbered in docs/moments-coming-soon-words-1202.md (FOR RYAN'S YES);
// tests/moments-soon-1202.test.mjs compares the two.
(function () {
  'use strict';
  var WORDS = {
    label: 'Illustration: Moments is coming soon.',
    region: 'A short animated example of Moments cutting a short film from home videos',
    prompts: ['make me laugh', 'give me hope'],
    marks: ['Start', 'Build', 'Payoff'],
    title: 'Made for you'
  };
  var TOTAL = 12400;
  // Which strip thumbnails get picked (0 = kid, 1 = dog, 2 = cake, 3 = toast, 4 = sunrise, 5 = kite, 6 = balloon, 7 = boat) on the laugh loop and on the hope loop, in timeline order.
  var PICKS = [[0, 1, 2, 3], [5, 3, 4, 0]];
  function describe() {
    return 'A made-up chat prompt reads "' + WORDS.prompts[0] + '" (on the next turn of the loop, "' + WORDS.prompts[1] + '"). A row of eight small drawn clips slides in: a kid, a dog, a cake sliding off its plate, a wedding toast, a sunrise, a kite, a balloon and a boat. ' +
      'Four of them light up and drop onto a timeline. A line rises across the timeline, marked ' + WORDS.marks.join(', ') + '. A short-film card with a play button and the title ' + WORDS.title + ' appears.';
  }
  function thumb(h, n) {
    var s = h.sv('svg', { viewBox: '0 0 40 30', preserveAspectRatio: 'xMidYMid slice', 'class': 'smo-art smo-art-' + n, 'aria-hidden': 'true', focusable: 'false' });
    function a(tag, at) { s.appendChild(h.sv(tag, at)); }
    a('rect', { width: '40', height: '30', 'class': 'smo-bg smo-bg-' + n });
    if (n === 0) { a('circle', { cx: '20', cy: '11', r: '5', 'class': 'smo-skin' }); a('path', { d: 'M15 10 C15 4 25 4 25 10 C22 8 18 8 15 10 Z', 'class': 'smo-dark' }); a('rect', { x: '14', y: '17', width: '12', height: '13', rx: '5', 'class': 'smo-ink1' }); }
    if (n === 1) { a('ellipse', { cx: '21', cy: '21', rx: '10', ry: '5', 'class': 'smo-tan' }); a('circle', { cx: '11', cy: '15', r: '5', 'class': 'smo-tan' }); a('ellipse', { cx: '7', cy: '14', rx: '2', ry: '4', 'class': 'smo-dark' }); a('path', { d: 'M30 19 Q36 13 35 9', 'class': 'smo-tail' }); a('circle', { cx: '12', cy: '14', r: '1', 'class': 'smo-dark' }); }
    if (n === 2) { a('ellipse', { cx: '20', cy: '26', rx: '14', ry: '2.5', 'class': 'smo-plate' }); a('g', { transform: 'rotate(-14 20 18)' }); s.lastChild.appendChild(h.sv('rect', { x: '11', y: '14', width: '18', height: '8', rx: '2', 'class': 'smo-ink2' })); s.lastChild.appendChild(h.sv('rect', { x: '11', y: '11', width: '18', height: '4', rx: '2', 'class': 'smo-cream' })); s.lastChild.appendChild(h.sv('circle', { cx: '20', cy: '9', r: '1.6', 'class': 'smo-cherry' })); }
    if (n === 3) { a('path', { d: 'M12 8 L20 8 L18 17 Q16 19 14 17 Z M16 19 L16 25 M13 25 L19 25', 'class': 'smo-glass' }); a('path', { d: 'M22 8 L30 8 L28 17 Q26 19 24 17 Z M26 19 L26 25 M23 25 L29 25', 'class': 'smo-glass' }); a('circle', { cx: '21', cy: '5', r: '1.2', 'class': 'smo-spark' }); }
    if (n === 4) { a('circle', { cx: '20', cy: '21', r: '8', 'class': 'smo-sun' }); a('rect', { x: '0', y: '21', width: '40', height: '9', 'class': 'smo-sea' }); a('path', { d: 'M20 7 V3 M9 11 L6 8 M31 11 L34 8', 'class': 'smo-ray' }); }
    if (n === 5) { a('path', { d: 'M20 4 L28 12 L20 21 L12 12 Z', 'class': 'smo-ink1' }); a('path', { d: 'M20 21 Q16 24 20 26 Q24 28 20 30', 'class': 'smo-tail' }); }
    if (n === 6) { a('ellipse', { cx: '20', cy: '12', rx: '7', ry: '8', 'class': 'smo-cherry' }); a('path', { d: 'M20 20 Q17 24 20 30', 'class': 'smo-tail' }); }
    if (n === 7) { a('path', { d: 'M20 5 L30 19 L20 19 Z', 'class': 'smo-cream' }); a('path', { d: 'M8 21 H32 L28 26 H12 Z', 'class': 'smo-ink2' }); a('rect', { x: '0', y: '26', width: '40', height: '4', 'class': 'smo-sea' }); }
    return s;
  }
  function playIcon(h) {
    return h.sv('svg', { viewBox: '0 0 24 24', width: '26', height: '26', 'class': 'smo-play', 'aria-hidden': 'true', focusable: 'false' }, [
      h.sv('circle', { cx: '12', cy: '12', r: '11', 'class': 'smo-play-bg' }), h.sv('path', { d: 'M9.5 7.5 L17 12 L9.5 16.5 Z', 'class': 'smo-play-tri' })]);
  }

  function build(h) {
    var el = h.el, turn = 0, scene = el('div', 'smo');
    var chat = el('div', 'smo-chat'), avatar = el('span', 'smo-avatar'), chip = el('div', 'smo-chip'), typed = el('span', 'smo-typed', WORDS.prompts[0]);
    chip.appendChild(typed); chip.appendChild(el('span', 'smo-caret'));
    chat.appendChild(avatar); chat.appendChild(chip);
    var strip = el('div', 'smo-strip'), thumbs = [];
    for (var n = 0; n < 8; n++) { var t = el('div', 'smo-thumb'); t.appendChild(thumb(h, n)); strip.appendChild(t); thumbs.push(t); }
    var tl = el('div', 'smo-tl'), slots = el('div', 'smo-slots'), slot = [];
    for (var j = 0; j < 4; j++) { var sl = el('div', 'smo-slot'); slots.appendChild(sl); slot.push(sl); }
    var arc = h.sv('svg', { viewBox: '0 0 100 40', preserveAspectRatio: 'none', 'class': 'smo-arc', 'aria-hidden': 'true', focusable: 'false' }, [
      h.sv('path', { d: 'M2 36 C22 36 30 30 46 24 S76 8 98 4', pathLength: '1', 'class': 'smo-arc-line' })]);
    var marks = el('div', 'smo-marks');
    WORDS.marks.forEach(function (w, k) { marks.appendChild(el('span', 'smo-mark smo-mark-' + (k + 1), w)); });
    var card = el('div', 'smo-card');                                  // the short-film card sits in the empty top-left of the arc's box
    card.appendChild(playIcon(h)); card.appendChild(el('span', 'smo-card-title', WORDS.title));
    var box = el('div', 'smo-arcbox'); box.appendChild(arc); box.appendChild(el('span', 'smo-end')); box.appendChild(card);
    tl.appendChild(slots); tl.appendChild(box); tl.appendChild(marks);
    [chat, strip, tl].forEach(function (x) { scene.appendChild(x); });

    function set(k, v) { scene.setAttribute('data-' + k, v); }
    function pickFor(k) { var idx = PICKS[turn % 2][k]; thumbs[idx].classList.add('on'); slot[k].setAttribute('data-on', '1'); }
    function reset() {                                                  // each start of the loop; the prompt changes on every other turn
      var which = turn % 2;
      typed.textContent = WORDS.prompts[which]; set('prompt', String(which));
      ['run', 'typed', 'strip', 'arc', 'l1', 'l2', 'l3', 'card'].forEach(function (k) { set(k, '0'); });
      scene.classList.remove('fade');
      thumbs.forEach(function (t) { t.classList.remove('on'); });
      slot.forEach(function (sl, k) { sl.setAttribute('data-on', '0'); sl.replaceChildren(thumb(h, PICKS[which][k])); });
    }
    function afterTurn() { turn++; }
    var steps = [
      { ms: 0, run: function () { set('run', '1'); } },
      { ms: 300, run: function () { set('typed', '1'); } },                                    // the prompt types itself
      { ms: 1900, run: function () { set('strip', '1'); } },                                   // the eight clips slide in
      { ms: 3400, run: function () { pickFor(0); } },
      { ms: 4000, run: function () { pickFor(1); } },
      { ms: 4600, run: function () { pickFor(2); } },
      { ms: 5200, run: function () { pickFor(3); } },
      { ms: 6200, run: function () { set('arc', '1'); } },                                     // the arc draws itself, rising
      { ms: 6500, run: function () { set('l1', '1'); } },
      { ms: 8000, run: function () { set('l2', '1'); } },
      { ms: 9500, run: function () { set('l3', '1'); } },
      { ms: 10000, run: function () { set('card', '1'); } },
      { ms: 11900, run: function () { scene.classList.add('fade'); afterTurn(); } }
    ];
    function still() {                                                  // reduced motion: one finished picture
      reset(); set('run', '1'); set('typed', '1'); set('strip', '1'); [0, 1, 2, 3].forEach(pickFor); set('arc', '1'); set('l1', '1'); set('l2', '1'); set('l3', '1'); set('card', '1');
    }
    return { root: scene, steps: steps, still: still, reset: reset };
  }
  function make() {
    return window.ryagramSoonKit.make({ id: 'moments', hashId: 'moments', label: WORDS.label, regionLabel: WORDS.region, description: describe(), total: TOTAL, build: build });
  }
  if (window.ryagramSoonKit) window.ryagramSoonKit.register('moments', make);
  window.MomentsTeaser = { make: make, words: WORDS };
})();
