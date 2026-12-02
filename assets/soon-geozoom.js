// Geo Zoom "Coming soon" teaser (WEB 12-02, Ryan's order). Uses assets/soon-teaser-kit.js for the loop; this file only draws the scene and lists the steps. About 13.3 s, then it loops.
// An INVENTED country (an abstract blob of eight made-up regions, not any real outline) plays a made-up national film: shaded regions shift shade and four bars rise and fall (no years, no values). A cursor taps
// "See this for your county?", a small list offers three invented counties, the cursor picks Marlow County, the map zooms into that county's outline and the film rebuilds around it: the county's own shaded cells
// appear and a line draws itself, under a small "Your county" tag. Flat shapes only: no real place, no person, no figure. The words are numbered in docs/geo-zoom-coming-soon-words-1202.md (FOR RYAN'S YES);
// tests/geozoom-soon-1202.test.mjs compares the two. The zoom numbers in assets/soon-geozoom.css come from the geometry below (see ZOOM).
(function () {
  'use strict';
  var WORDS = {
    label: 'Illustration: Geo Zoom is coming soon.',
    region: 'A short animated example of Geo Zoom rebuilding a national data film for one county',
    button: 'See this for your county?',
    counties: ['Eastbrook County', 'Marlow County', 'Tillery County'],
    tag: 'Your county'
  };
  var TOTAL = 13300;
  // The invented lattice of corners: 4 regions across, 2 down. P[row][col] = [x, y] in a 240 x 130 stage; bumps push the outer edges so the outline is a lumpy blob.
  var P = [[[10, 22], [52, 10], [92, 16], [132, 8], [168, 20]], [[8, 64], [50, 58], [94, 66], [134, 60], [170, 66]], [[14, 108], [54, 116], [96, 110], [136, 116], [166, 104]]];
  var TOPB = [[0, -4], [0, 0], [0, 3], [0, -3]], BOTB = [[0, 4], [0, -3], [0, 3], [0, -4]], LB = [[-5, 0], [-4, 0]], RB = [[4, 0], [5, 0]];
  var SHADE = [[0, 1, 1, 2, 1, 0, 2, 3], [1, 1, 2, 3, 1, 1, 3, 2], [2, 2, 3, 3, 2, 1, 3, 1]];       // region shades on each pass of the film (0 = lightest touch, 3 = strongest)
  var BARS = [[1, 2, 1, 0], [2, 3, 1, 1], [3, 3, 2, 1]];
  var CELLS = [[1, 1, 2, 2, 1, 0], [1, 2, 3, 2, 2, 1], [2, 3, 3, 3, 2, 1], [1, 2, 3, 2, 1, 1], [0, 1, 1, 1, 0, 0]];
  var JIT = { '1,1': [1.2, -1.5], '2,1': [-1.5, 1.4] };
  // The one picked county sits at column 1, row 1 of the second region on the top row; its zoom numbers (centre, scale) are in ZOOM and in the CSS.
  var MARLOW = [1, 1];

  function bil(a, b, d, e, u, v) {
    return [a[0] * (1 - u) * (1 - v) + b[0] * u * (1 - v) + d[0] * u * v + e[0] * (1 - u) * v, a[1] * (1 - u) * (1 - v) + b[1] * u * (1 - v) + d[1] * u * v + e[1] * (1 - u) * v];
  }
  function mid(a, b, k) { return [(a[0] + b[0]) / 2 + k[0], (a[1] + b[1]) / 2 + k[1]]; }
  function pts(list) { return list.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' '); }
  function region(c, r) {
    var a = P[r][c], b = P[r][c + 1], d = P[r + 1][c + 1], e = P[r + 1][c], z = [0, 0];
    return [a, mid(a, b, r === 0 ? TOPB[c] : z), b, mid(b, d, c === 3 ? RB[r] : z), d, mid(d, e, r === 1 ? BOTB[c] : z), e, mid(e, a, c === 0 ? LB[r] : z)];
  }
  function countyLattice() {                                           // 3 columns of lattice points across, 4 down: two counties wide, three tall, inside region (1, 0)
    var a = P[0][1], b = P[0][2], d = P[1][2], e = P[1][1], W = [];
    for (var j = 0; j < 4; j++) {
      W[j] = [];
      for (var i = 0; i < 3; i++) { var p = bil(a, b, d, e, i / 2, j / 3), k = JIT[j + ',' + i]; W[j][i] = k ? [p[0] + k[0], p[1] + k[1]] : p; }
    }
    return W;
  }
  function describe() {
    return 'A made-up film about an invented country plays: its regions change shade and four bars rise and fall. A cursor taps a button reading "' + WORDS.button + '". A small list offers ' +
      WORDS.counties[0] + ', ' + WORDS.counties[1] + ' and ' + WORDS.counties[2] + '. The cursor picks ' + WORDS.counties[1] + '. The map zooms smoothly into that county, and the film rebuilds around it: ' +
      'the county\'s own shaded cells appear and a simple line draws itself, under a small tag reading ' + WORDS.tag + '.';
  }

  function build(h) {
    var el = h.el, sv = h.sv, scene = el('div', 'sgz');
    var viewer = el('div', 'sgz-viewer'), bar = el('div', 'sgz-top');
    for (var d = 0; d < 3; d++) bar.appendChild(el('span', 'sgz-dot'));
    var stage = el('div', 'sgz-stage');
    var svg = sv('svg', { viewBox: '0 0 240 130', 'class': 'sgz-svg', 'aria-hidden': 'true', focusable: 'false' });
    var inner = sv('svg', { x: '4', y: '4', width: '166', height: '116', viewBox: '4 4 166 116' });             // a nested svg clips what the zoom pushes outside the map area
    var world = sv('g', { 'class': 'sgz-world' }), states = [], cells = [];
    for (var r = 0; r < 2; r++) for (var c = 0; c < 4; c++) {
      var s = sv('polygon', { points: pts(region(c, r)), 'class': 'sgz-st sh' + SHADE[0][r * 4 + c] });
      world.appendChild(s); states.push(s);
    }
    var W = countyLattice(), co = sv('g', { 'class': 'sgz-cos' }), marlow;
    for (var j = 0; j < 3; j++) for (var i = 0; i < 2; i++) {
      var q = sv('polygon', { points: pts([W[j][i], W[j][i + 1], W[j + 1][i + 1], W[j + 1][i]]), 'class': 'sgz-co' });
      if (i === MARLOW[0] && j === MARLOW[1]) marlow = [W[j][i], W[j][i + 1], W[j + 1][i + 1], W[j + 1][i]]; else co.appendChild(q);
    }
    world.appendChild(co);
    var cg = sv('g', { 'class': 'sgz-cells' });
    for (var y = 0; y < 5; y++) for (var x = 0; x < 6; x++) {
      var cp = [bil(marlow[0], marlow[1], marlow[2], marlow[3], x / 6, y / 5), bil(marlow[0], marlow[1], marlow[2], marlow[3], (x + 1) / 6, y / 5), bil(marlow[0], marlow[1], marlow[2], marlow[3], (x + 1) / 6, (y + 1) / 5), bil(marlow[0], marlow[1], marlow[2], marlow[3], x / 6, (y + 1) / 5)];
      cg.appendChild(sv('polygon', { points: pts(cp), 'class': 'sgz-cell sh' + CELLS[y][x] + ' cc' + x }));
    }
    world.appendChild(cg);
    world.appendChild(sv('polygon', { points: pts(marlow), 'class': 'sgz-marlow' }));
    inner.appendChild(world); svg.appendChild(inner);
    var panel = sv('g', { 'class': 'sgz-panel' }), bars = [];
    panel.appendChild(sv('rect', { x: '176', y: '12', width: '58', height: '98', rx: '5', 'class': 'sgz-panel-bg' }));
    panel.appendChild(sv('path', { d: 'M180 96 H230', 'class': 'sgz-base' }));
    for (var k = 0; k < 4; k++) { var br = sv('rect', { x: String(182 + k * 12), y: '36', width: '9', height: '60', rx: '2', 'class': 'sgz-bar b' + BARS[0][k] }); panel.appendChild(br); bars.push(br); }
    panel.appendChild(sv('path', { d: 'M182 88 C190 82 194 70 202 72 S214 54 220 50 S226 40 228 34', pathLength: '1', 'class': 'sgz-line' }));
    panel.appendChild(sv('circle', { cx: '228', cy: '34', r: '3.2', 'class': 'sgz-end' }));
    svg.appendChild(panel);
    stage.appendChild(svg); stage.appendChild(el('span', 'sgz-tag', WORDS.tag));
    var ctl = el('div', 'sgz-ctl'), play = sv('svg', { viewBox: '0 0 24 24', width: '20', height: '20', 'class': 'sgz-play', 'aria-hidden': 'true', focusable: 'false' }, [sv('path', { d: 'M7 4 L20 12 L7 20 Z' })]);
    var track = el('div', 'sgz-track'); track.appendChild(el('div', 'sgz-prog'));
    var ui = el('div', 'sgz-ui'), btn = el('div', 'sgz-btn', WORDS.button), pick = el('div', 'sgz-pick'), cur = el('div', 'sgz-cur');
    WORDS.counties.forEach(function (n, m) { pick.appendChild(el('div', 'sgz-opt sgz-opt-' + m, n)); });
    cur.appendChild(sv('svg', { viewBox: '0 0 22 24', width: '22', height: '24', 'aria-hidden': 'true', focusable: 'false' }, [sv('path', { d: 'M3 2 L3 18 L7.5 14 L10.5 21 L13 20 L10 13 L16 13 Z', 'class': 'sgz-cur-a' })]));
    ui.appendChild(btn); ui.appendChild(pick); ui.appendChild(cur);
    ctl.appendChild(play); ctl.appendChild(track); ctl.appendChild(ui);
    viewer.appendChild(bar); viewer.appendChild(stage); viewer.appendChild(ctl); scene.appendChild(viewer);

    function set(n, v) { scene.setAttribute('data-' + n, v); }
    function film(yr) { states.forEach(function (s, n) { s.setAttribute('class', 'sgz-st sh' + SHADE[yr][n]); }); bars.forEach(function (b, n) { b.setAttribute('class', 'sgz-bar b' + BARS[yr][n]); }); set('p', String(yr + 1)); }
    function reset() {
      ['run', 'cur', 'tap', 'picker', 'pick', 'zoom', 'county', 'line', 'p'].forEach(function (n) { set(n, '0'); });
      scene.classList.remove('fade'); film(0); set('p', '0');
    }
    var steps = [
      { ms: 0, run: function () { set('run', '1'); film(0); } },
      { ms: 1000, run: function () { film(1); } },                              // the national film plays: shades shift, bars move
      { ms: 2000, run: function () { film(2); } },
      { ms: 3000, run: function () { set('cur', '1'); } },                      // the cursor travels to the button
      { ms: 4100, run: function () { set('tap', '1'); } },
      { ms: 4400, run: function () { set('picker', '1'); } },                   // the small list of counties
      { ms: 5200, run: function () { set('cur', '2'); } },
      { ms: 6200, run: function () { set('pick', '1'); } },                     // Marlow County is picked and outlined
      { ms: 6700, run: function () { set('picker', '0'); set('cur', '3'); } },
      { ms: 7000, run: function () { set('zoom', '1'); set('p', '4'); } },     // the map zooms into the county's outline
      { ms: 9300, run: function () { set('county', '1'); set('p', '5'); } },    // the film rebuilds: the county's own cells and tag
      { ms: 9400, run: function () { set('p', '6'); } },
      { ms: 9800, run: function () { set('line', '1'); } },                     // a simple line draws itself
      { ms: 12600, run: function () { scene.classList.add('fade'); } }
    ];
    function still() {                                                          // reduced motion: the finished picture, zoomed into the county
      reset(); set('run', '1'); film(2); ['cur', 'tap', 'picker'].forEach(function (n) { set(n, '0'); }); set('cur', '3');
      ['pick', 'zoom', 'county', 'line'].forEach(function (n) { set(n, '1'); }); set('p', '6');
    }
    return { root: scene, steps: steps, still: still, reset: reset };
  }
  function make() {
    return window.ryagramSoonKit.make({ id: 'geo_zoom', hashId: 'geo_zoom', label: WORDS.label, regionLabel: WORDS.region, description: describe(), total: TOTAL, build: build });
  }
  if (window.ryagramSoonKit) window.ryagramSoonKit.register('geo_zoom', make);
  window.GeoZoomTeaser = { make: make, words: WORDS, geometry: function () { return { W: countyLattice(), marlow: MARLOW }; } };
})();
