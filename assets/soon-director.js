// Visual Director "Coming soon" teaser (WEB 12-02, Ryan's order). Uses assets/soon-teaser-kit.js for the loop; this file only draws the scene and lists the steps. About 14.4 s, then it loops.
// A made-up three-scene series of a DIY room remodel: one INVENTED recurring person (red cap, teal overalls) and one INVENTED recurring room (the same window and doorway in every scene), so the sameness is visible.
// An AI prompt chip types one short line per scene, each scene draws itself into a filmstrip of three frames, pulsing outlines link the same person and the same room across the frames, the strip becomes a small film
// player that cuts through the three frames with a progress bar, then three sibling chips drift in below. Flat shapes only: no real place, person, photo, brand or figure. The words are numbered in
// docs/visual-director-coming-soon-words-1202.md (FOR RYAN'S YES); tests/director-soon-1202.test.mjs compares the two.
(function () {
  'use strict';
  var WORDS = {
    label: 'Illustration: Visual Director is coming soon.',
    region: 'A short animated example of Visual Director turning three drawn scenes of a room remodel into one film',
    prompts: ['Scene 1: the room before', 'Scene 2: painting the wall', 'Scene 3: the finished room'],
    chips: ['Cooking', 'How-tos', 'Illustrated books']
  };
  var TOTAL = 14400;
  var FX = [6, 84, 162], FW = 72, FH = 48, FY = 24, K = FW / 120;       // the three frames in the 240 x 96 strip; K scales a 120 x 80 room into a frame
  var CX = 54;                                                              // the person stands at the same place in every scene

  function describe() {
    return 'A small box shows what a person might tell their own AI, one short line per scene: "' + WORDS.prompts[0] + '", "' + WORDS.prompts[1] + '" and "' + WORDS.prompts[2] + '". ' +
      'Each scene draws itself as a picture in a row of three. It is the same made-up room with the same window and doorway each time, and the same person in a red cap and teal overalls: first holding a paint roller beside a bare wall, ' +
      'then painting it, then smiling beside a finished wall with a shelf and a plant. Outlines pulse to show the same person and the same room in all three. The row then becomes a small film player that plays the three ' +
      'pictures one after another with a progress bar. Three small tags drift in below: ' + WORDS.chips[0] + ', ' + WORDS.chips[1] + ' and ' + WORDS.chips[2] + '.';
  }

  function person(sv, g, n) {                                              // the same drawing every scene; only the arms, the roller and the mouth change
    function A(t, a) { var e = sv(t, a); g.appendChild(e); return e; }
    function arm(x1, y1, x2, y2) { A('path', { d: 'M' + x1 + ' ' + y1 + ' L' + x2 + ' ' + y2, 'class': 'ch-arm' }); A('circle', { cx: x2, cy: y2, r: '1.9', 'class': 'ch-skin' }); }
    A('rect', { x: CX - 5.4, y: '55', width: '4.8', height: '12', 'class': 'ch-ov' });
    A('rect', { x: CX + 0.6, y: '55', width: '4.8', height: '12', 'class': 'ch-ov' });
    A('rect', { x: CX - 6.2, y: '66.4', width: '6.2', height: '2.8', rx: '1.2', 'class': 'ch-shoe' });
    A('rect', { x: CX, y: '66.4', width: '6.2', height: '2.8', rx: '1.2', 'class': 'ch-shoe' });
    A('rect', { x: CX - 6, y: '40', width: '12', height: '17', rx: '2.6', 'class': 'ch-shirt' });
    A('rect', { x: CX - 5.6, y: '45.5', width: '11.2', height: '12', rx: '1.4', 'class': 'ch-ov' });
    A('path', { d: 'M' + (CX - 3.6) + ' 46 V40.6 M' + (CX + 3.6) + ' 46 V40.6', 'class': 'ch-strap' });
    A('rect', { x: CX - 2.2, y: '49.5', width: '4.4', height: '3.2', rx: '0.8', 'class': 'ch-pk' });
    A('circle', { cx: CX, cy: '34', r: '5.6', 'class': 'ch-skin' });
    A('circle', { cx: CX - 2, cy: '35.4', r: '0.8', 'class': 'ch-eye' }); A('circle', { cx: CX + 2, cy: '35.4', r: '0.8', 'class': 'ch-eye' });
    A('path', { d: n === 3 ? 'M' + (CX - 2.4) + ' 37.4 Q' + CX + ' 40.6 ' + (CX + 2.4) + ' 37.4' : 'M' + (CX - 1.3) + ' 38.4 H' + (CX + 1.3), 'class': 'ch-mouth' });
    A('path', { d: 'M' + (CX - 6) + ' 33 A6.2 6.2 0 0 1 ' + (CX + 6) + ' 33 Z', 'class': 'ch-cap' });
    A('ellipse', { cx: CX, cy: '33.4', rx: '7.2', ry: '1.6', 'class': 'ch-brim' });
    arm(CX - 5.8, 43, CX - 8.8, 52);
    if (n === 1) {                                                          // holding the roller low: handle, frame, loaded cylinder
      A('path', { d: 'M' + (CX + 11.5) + ' 47 V40.5', 'class': 'rl-h' }); A('rect', { x: CX + 6.8, y: '36', width: '9.4', height: '4.8', rx: '2', 'class': 'rl-c' }); arm(CX + 5.8, 43, CX + 11.5, 47.2);
    } else if (n === 2) {                                                   // rolling paint up the wall edge
      A('path', { d: 'M' + (CX + 13) + ' 38.5 V35', 'class': 'rl-h' }); A('rect', { x: CX + 10.8, y: '23', width: '4.6', height: '12', rx: '2', 'class': 'rl-c' }); arm(CX + 5.8, 42.5, CX + 12.6, 38.8);
    } else arm(CX + 5.8, 42.5, CX + 11.2, 33.6);                            // a wave
  }

  function room(sv, n) {                                                    // 120 x 80: wall, window at left, doorway at right, wood floor; n = 1 bare, 2 half painted, 3 finished
    var g = sv('g', { 'class': 'sdr-room' });
    function A(t, a) { var e = sv(t, a); g.appendChild(e); return e; }
    A('rect', { x: '0', y: '0', width: '120', height: '58', 'class': 'rm-wall' });
    if (n === 2) { A('rect', { x: '0', y: '0', width: '66', height: '58', 'class': 'rm-paint' }); A('rect', { x: '64', y: '0', width: '2.4', height: '58', 'class': 'rm-wet' }); }
    if (n === 3) A('rect', { x: '0', y: '0', width: '120', height: '58', 'class': 'rm-paint' });
    A('rect', { x: '0', y: '56', width: '120', height: '24', 'class': 'rm-floor' });
    A('path', { d: 'M0 64 H120 M0 72 H120 M30 56 V64 M80 64 V72 M44 72 V80 M100 56 V64', 'class': 'rm-seam' });
    A('rect', { x: '0', y: '54', width: '120', height: '3', 'class': 'rm-base' });
    A('rect', { x: '9', y: '9', width: '30', height: '30', rx: '1', 'class': 'rm-frame' });                  // the window: the same in every scene
    A('rect', { x: '11', y: '11', width: '26', height: '26', 'class': 'rm-sky' });
    A('ellipse', { cx: '17', cy: '18', rx: '4.5', ry: '2', 'class': 'rm-cloud' });
    A('path', { d: 'M24 11 V37 M11 24 H37', 'class': 'rm-mull' });
    A('rect', { x: '7', y: '38.5', width: '34', height: '3', rx: '1', 'class': 'rm-frame' });
    A('rect', { x: '89', y: '11', width: '22', height: '46', rx: '1', 'class': 'rm-frame' });                // the doorway: the same in every scene
    A('rect', { x: '91.4', y: '13.4', width: '17.2', height: '43.6', 'class': 'rm-hall' });
    A('rect', { x: '91.4', y: '50', width: '17.2', height: '7', 'class': 'rm-hall2' });
    if (n === 3) {                                                          // a shelf, two books and a plant
      A('rect', { x: '67', y: '30', width: '20', height: '2.4', rx: '0.6', 'class': 'rm-shelf' });
      A('path', { d: 'M70 32.4 V36 M84 32.4 V36', 'class': 'rm-brk' });
      A('rect', { x: '69', y: '24.4', width: '3', height: '5.6', 'class': 'rm-bk1' }); A('rect', { x: '72.3', y: '26', width: '2.8', height: '4', 'class': 'rm-bk2' });
      A('path', { d: 'M78 25 H84 L83 30 H79 Z', 'class': 'rm-pot' });
      A('ellipse', { cx: '79.2', cy: '20.4', rx: '1.9', ry: '4.4', transform: 'rotate(-28 79.2 20.4)', 'class': 'rm-leaf' });
      A('ellipse', { cx: '82.8', cy: '20.4', rx: '1.9', ry: '4.4', transform: 'rotate(28 82.8 20.4)', 'class': 'rm-leaf' });
      A('ellipse', { cx: '81', cy: '18.6', rx: '1.9', ry: '5', 'class': 'rm-leaf' });
    }
    person(sv, g, n);
    return g;
  }

  function build(h) {
    var el = h.el, sv = h.sv, scene = el('div', 'sdr');
    var viewer = el('div', 'sdr-viewer'), bar = el('div', 'sdr-top');
    for (var d = 0; d < 3; d++) bar.appendChild(el('span', 'sdr-dot'));
    var prompt = el('div', 'sdr-prompt'), line = el('span', 'sdr-line');
    prompt.appendChild(sv('svg', { viewBox: '0 0 24 24', width: '18', height: '18', 'class': 'sdr-spark', 'aria-hidden': 'true', focusable: 'false' }, [sv('path', { d: 'M12 2 L14 9.5 L21.5 12 L14 14.5 L12 22 L10 14.5 L2.5 12 L10 9.5 Z' })]));
    WORDS.prompts.forEach(function (t, m) { line.appendChild(el('span', 'sdr-ty sdr-ty' + (m + 1), t)); });
    prompt.appendChild(line);
    var stage = el('div', 'sdr-stage');
    var svg = sv('svg', { viewBox: '0 0 240 96', 'class': 'sdr-svg', 'aria-hidden': 'true', focusable: 'false' });
    for (var n = 1; n <= 3; n++) {
      var x = FX[n - 1], fr = sv('g', { 'class': 'sdr-fr fr' + n });
      fr.appendChild(sv('rect', { x: x, y: FY, width: FW, height: FH, rx: '2', 'class': 'sdr-bg' }));
      var inner = sv('svg', { x: x, y: FY, width: FW, height: FH, viewBox: '0 0 120 80' }); inner.appendChild(room(sv, n)); fr.appendChild(inner);
      fr.appendChild(sv('rect', { x: x - 1, y: FY - 1, width: FW + 2, height: FH + 2, 'class': 'sdr-cover' }));
      fr.appendChild(sv('rect', { x: x, y: FY, width: FW, height: FH, rx: '2', pathLength: '1', 'class': 'sdr-bd' }));
      svg.appendChild(fr);
    }
    var lk = sv('g', { 'class': 'sdr-lk' });                                // the "same room, same person" link: pulsing outlines, and two brackets that draw across the strip
    FX.forEach(function (x) {
      [[8, 8, 32, 32, 'lk-room'], [88, 10, 24, 48, 'lk-room'], [41, 24, 31, 46, 'lk-ch']].forEach(function (r) {
        lk.appendChild(sv('rect', { x: (x + r[0] * K).toFixed(1), y: (FY + r[1] * K).toFixed(1), width: (r[2] * K).toFixed(1), height: (r[3] * K).toFixed(1), rx: '2', 'class': 'lk ' + r[4] }));
      });
    });
    var wx = FX.map(function (x) { return (x + 24 * K).toFixed(1); }), cxs = FX.map(function (x) { return (x + 56 * K).toFixed(1); });
    lk.appendChild(sv('path', { d: 'M' + wx[0] + ' ' + (FY + 8 * K).toFixed(1) + ' V14 H' + wx[2] + ' V' + (FY + 8 * K).toFixed(1) + ' M' + wx[1] + ' 14 V' + (FY + 8 * K).toFixed(1), pathLength: '1', 'class': 'lk-b lk-b1' }));
    lk.appendChild(sv('path', { d: 'M' + cxs[0] + ' ' + (FY + 70 * K).toFixed(1) + ' V84 H' + cxs[2] + ' V' + (FY + 70 * K).toFixed(1) + ' M' + cxs[1] + ' 84 V' + (FY + 70 * K).toFixed(1), pathLength: '1', 'class': 'lk-b lk-b2' }));
    svg.appendChild(lk);
    var player = el('div', 'sdr-player'), psv = sv('svg', { viewBox: '0 0 120 80', 'class': 'sdr-psv', 'aria-hidden': 'true', focusable: 'false' });
    for (var c = 1; c <= 3; c++) { var pg = sv('g', { 'class': 'sdr-pc pc' + c }); pg.appendChild(room(sv, c)); psv.appendChild(pg); }
    player.appendChild(psv);
    stage.appendChild(svg); stage.appendChild(player);
    var ctl = el('div', 'sdr-ctl'), play = sv('svg', { viewBox: '0 0 24 24', width: '20', height: '20', 'class': 'sdr-play', 'aria-hidden': 'true', focusable: 'false' }, [sv('path', { d: 'M7 4 L20 12 L7 20 Z' })]);
    var track = el('div', 'sdr-track'); track.appendChild(el('div', 'sdr-prog'));
    ctl.appendChild(play); ctl.appendChild(track);
    var chips = el('div', 'sdr-chips');
    WORDS.chips.forEach(function (t, m) { chips.appendChild(el('span', 'sdr-chip sdr-chip' + (m + 1), t)); });
    viewer.appendChild(bar); viewer.appendChild(prompt); viewer.appendChild(stage); viewer.appendChild(ctl); viewer.appendChild(chips); scene.appendChild(viewer);

    function set(k, v) { scene.setAttribute('data-' + k, v); }
    function reset() { ['run', 's', 'f1', 'f2', 'f3', 'link', 'play', 'cut', 'chips'].forEach(function (k) { set(k, '0'); }); scene.classList.remove('fade'); }
    var steps = [
      { ms: 0, run: function () { set('run', '1'); } },
      { ms: 200, run: function () { set('s', '1'); } },                         // the prompt chip types a line for scene one
      { ms: 1500, run: function () { set('f1', '1'); } },                       // scene one draws itself into the strip
      { ms: 2900, run: function () { set('s', '2'); } },
      { ms: 4200, run: function () { set('f2', '1'); } },
      { ms: 5600, run: function () { set('s', '3'); } },
      { ms: 6900, run: function () { set('f3', '1'); } },
      { ms: 8100, run: function () { set('link', '1'); } },                     // the same person and the same room: outlines pulse and link the frames
      { ms: 9800, run: function () { set('play', '1'); set('cut', '1'); } },    // the strip becomes a film player: three cuts and a progress bar
      { ms: 10900, run: function () { set('cut', '2'); } },
      { ms: 12000, run: function () { set('cut', '3'); } },
      { ms: 12900, run: function () { set('chips', '1'); } },                   // the series' siblings drift in
      { ms: 13800, run: function () { scene.classList.add('fade'); } }
    ];
    function still() {                                                          // reduced motion: the filmstrip with all three frames, the link outlines and the chips
      reset(); set('run', '1'); set('s', '3'); ['f1', 'f2', 'f3', 'link', 'chips'].forEach(function (k) { set(k, '1'); });
    }
    return { root: scene, steps: steps, still: still, reset: reset };
  }
  function make() {
    return window.ryagramSoonKit.make({ id: 'visual_director', hashId: 'visual_director', label: WORDS.label, regionLabel: WORDS.region, description: describe(), total: TOTAL, build: build });
  }
  if (window.ryagramSoonKit) window.ryagramSoonKit.register('visual_director', make);
  window.DirectorTeaser = { make: make, words: WORDS };
})();
