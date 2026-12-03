// Voice Match "Coming soon" teaser (WEB 12-02, Ryan's order). Uses assets/soon-teaser-kit.js for the loop; this file only draws the scene and lists the steps. About 13.8 s, then it loops.
// An invented round-headed robot butler says a short invented line, drawn as a coloured wave with the line as a caption. An invented player avatar then does their impression: a second wave in another colour draws
// itself on top of the first and settles closer to it as it plays. A dial sweeps up and lands on a big illustrative score, then four small tip chips pop in, each with a small up or down arrow.
// Everything is flat shapes and made-up characters: no real voice, person, brand or photo. The mic and the waves are only drawn: nothing is played or recorded and nothing is asked of the visitor.
// The words are numbered in docs/voice-match-coming-soon-words-1202.md (FOR RYAN'S YES); tests/voicematch-soon-1202.test.mjs compares the two.
(function () {
  'use strict';
  var WORDS = {
    label: 'Illustration: Voice Match is coming soon.',
    region: 'A short animated example of Voice Match: a made-up robot butler says a line, a made-up player does their impression, the two sound waves line up, a score dial lands on a number, and four tips for pitch, tone, timing and pronunciation pop in',
    line: 'Tea is served. Splendid day!',
    pitch: 'Pitch', tone: 'Tone', timing: 'Timing', accent: 'Pronunciation', score: '87'
  };
  var TOTAL = 13800, BARS = 32;
  var TIPS = [['pitch', 'up'], ['tone', 'down'], ['timing', 'up'], ['accent', 'down']];

  function describe() {
    return 'A made-up robot butler with a round head says a short line, ' + WORDS.line + ', and the line shows as a coloured sound wave with the words under it. ' +
      'A made-up player then does their best impression, and a second wave in another colour draws itself on top of the first and moves closer to it as it goes. ' +
      'A dial sweeps up and lands on a big illustrative score, ' + WORDS.score + '. Then four small tips pop in, each with a small arrow: ' + WORDS.pitch + ', ' + WORDS.tone + ', ' + WORDS.timing + ' and ' + WORDS.accent + '. The sound is only drawn; nothing is played.';
  }

  function build(h) {
    var el = h.el, sv = h.sv, scene = el('div', 'svm');
    function S(tag, attrs, kids) { return sv(tag, attrs, kids); }
    function svg(cls, vb, kids) { return S('svg', { viewBox: vb, 'class': cls, 'aria-hidden': 'true', focusable: 'false' }, kids); }
    function robot() {                                                      // an invented round-headed butler: a head, two eyes, a speaker mouth, an antenna and a bow tie
      return svg('svm-av svm-bot', '0 0 48 56', [
        S('path', { d: 'M24 8V3', 'class': 'bt-a' }), S('circle', { cx: '24', cy: '3', r: '2.6', 'class': 'bt-ball' }),
        S('circle', { cx: '24', cy: '24', r: '17', 'class': 'bt-head' }), S('circle', { cx: '17.5', cy: '21', r: '3.6', 'class': 'bt-eye' }), S('circle', { cx: '30.5', cy: '21', r: '3.6', 'class': 'bt-eye' }),
        S('circle', { cx: '18.3', cy: '20.2', r: '1.2', 'class': 'bt-glint' }), S('circle', { cx: '31.3', cy: '20.2', r: '1.2', 'class': 'bt-glint' }),
        S('rect', { x: '16', y: '29', width: '16', height: '5', rx: '2.5', 'class': 'bt-mouth' }),
        S('path', { d: 'M24 42l-9-4v9zM24 42l9-4v9z', 'class': 'bt-tie' }), S('circle', { cx: '24', cy: '42', r: '2.6', 'class': 'bt-knot' })
      ]);
    }
    function player() {                                                     // an invented player: a head with a hair tuft and shoulders, no face, no name
      return svg('svm-av svm-pl', '0 0 48 56', [
        S('circle', { cx: '24', cy: '20', r: '11', 'class': 'pl-head' }), S('path', { d: 'M13.5 17c2-9 19-11 21 0-5-3-15-3-21 0z', 'class': 'pl-hair' }),
        S('path', { d: 'M6 56a18 17 0 0 1 36 0z', 'class': 'pl-body' })
      ]);
    }
    function mic() {                                                        // a drawn mic with two rings; only a picture, nothing is recorded
      return svg('svm-mic', '0 0 24 24', [
        S('circle', { cx: '12', cy: '12', r: '9', 'class': 'mc-r mc-r1' }), S('circle', { cx: '12', cy: '12', r: '9', 'class': 'mc-r mc-r2' }),
        S('rect', { x: '9', y: '4', width: '6', height: '11', rx: '3', 'class': 'mc-b' }), S('path', { d: 'M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3', 'class': 'mc-s' })
      ]);
    }
    function arrow(dir) {
      return svg('svm-ar ar-' + dir, '0 0 16 16', [S('path', { d: dir === 'up' ? 'M8 14V3M3 7.5L8 2.5l5 5' : 'M8 2v11M3 8.5l5 5 5-5', 'class': 'ar-s' })]);
    }
    function tipIcon(kind) {
      return svg('svm-ti ti-' + kind, '0 0 24 24', {
        pitch: [S('path', { d: 'M3 15l4-6 4 8 4-12 3 10h3', 'class': 'ti-s' })],
        tone: [S('circle', { cx: '12', cy: '12', r: '8', 'class': 'ti-s' }), S('path', { d: 'M12 4a8 8 0 0 0 0 16z', 'class': 'ti-f' })],
        timing: [S('circle', { cx: '12', cy: '13', r: '8', 'class': 'ti-s' }), S('path', { d: 'M12 8v5l3 2M9.5 2.5h5', 'class': 'ti-s' })],
        accent: [S('path', { d: 'M4 6h16v10H11l-4 4v-4H4z', 'class': 'ti-s' })]
      }[kind]);
    }
    function env(a, b, c, i) { return Math.abs(Math.sin(i * a + b) * Math.cos(i * c)); }
    function bars(cls) { return el('div', 'svm-bars ' + cls); }

    // the two waves: the target's bars, and the player's bars on top of them (the same slots)
    var stage = el('div', 'svm-stage'), who = el('div', 'svm-who');
    var tw = el('div', 'svm-tw'), pw = el('div', 'svm-pw');
    var wave = el('div', 'svm-wave'), tb = bars('svm-tb'), pb = bars('svm-pb'), i, t, p, bt, bp;
    for (i = 0; i < BARS; i++) {
      t = 0.16 + 0.84 * env(0.55, 0.4, 0.21, i); p = 0.16 + 0.84 * env(0.43, 1.9, 0.33, i);
      bt = el('span', 'svm-b'); bt.style.setProperty('--t', t.toFixed(2)); bt.style.setProperty('--d', (i * 42) + 'ms'); tb.appendChild(bt);
      bp = el('span', 'svm-b'); bp.style.setProperty('--d', (i * 42) + 'ms');
      bp.style.setProperty('--s0', p.toFixed(2)); bp.style.setProperty('--s1', (p + (t - p) * 0.62).toFixed(2)); bp.style.setProperty('--s2', (p + (t - p) * 0.94).toFixed(2));
      pb.appendChild(bp);
    }
    tw.appendChild(robot()); pw.appendChild(player()); pw.appendChild(mic());
    var cap = el('p', 'svm-cap', WORDS.line);
    who.appendChild(tw); who.appendChild(cap); who.appendChild(pw);
    wave.appendChild(tb); wave.appendChild(pb);
    stage.appendChild(who); stage.appendChild(wave);

    // the dial: a half circle with a sweeping arc, the number inside it
    var res = el('div', 'svm-res'), dial = el('div', 'svm-dial');
    var arcs = svg('svm-arc', '0 0 200 112', [
      S('path', { d: 'M16 100A84 84 0 0 1 184 100', 'class': 'dl-bg', pathLength: '100' }),
      S('path', { d: 'M16 100A84 84 0 0 1 184 100', 'class': 'dl-fg', pathLength: '100' }),
      S('g', { 'class': 'dl-ticks' }, [S('path', { d: 'M100 12v7M43 32l5 5M157 32l-5 5', 'class': 'dl-t' })])
    ]);
    dial.appendChild(arcs); dial.appendChild(el('span', 'svm-num', WORDS.score));
    var tips = el('div', 'svm-tips');
    TIPS.forEach(function (x, k) {
      var c = el('span', 'svm-chip svm-chip' + (k + 1)); c.appendChild(tipIcon(x[0])); c.appendChild(el('span', 'svm-cw', WORDS[x[0]])); c.appendChild(arrow(x[1])); tips.appendChild(c);
    });
    res.appendChild(dial); res.appendChild(tips);
    scene.appendChild(stage); scene.appendChild(res);

    function set(k, v) { scene.setAttribute('data-' + k, v); }
    function reset() { ['run', 'bot', 'tw', 'pl', 'pw', 'dial', 'num', 'c1', 'c2', 'c3', 'c4'].forEach(function (k) { set(k, '0'); }); set('al', '0'); scene.classList.remove('fade'); }
    var steps = [
      { ms: 0, run: function () { set('run', '1'); } },
      { ms: 200, run: function () { set('bot', '1'); } },                       // the made-up robot butler appears and says its line
      { ms: 1000, run: function () { set('tw', '1'); } },                       // its wave draws in
      { ms: 3300, run: function () { set('pl', '1'); } },                       // the made-up player steps up
      { ms: 3900, run: function () { set('pw', '1'); } },                       // their impression draws in on top, a different colour and a little off
      { ms: 5700, run: function () { set('al', '1'); } },                       // the two waves line up more closely
      { ms: 7000, run: function () { set('al', '2'); } },                       // and closer still
      { ms: 8100, run: function () { set('dial', '1'); } },                     // the dial sweeps up
      { ms: 9700, run: function () { set('num', '1'); } },                      // and lands on the score
      { ms: 10300, run: function () { set('c1', '1'); } },                      // four small tips pop in
      { ms: 10800, run: function () { set('c2', '1'); } },
      { ms: 11300, run: function () { set('c3', '1'); } },
      { ms: 11800, run: function () { set('c4', '1'); } },
      { ms: 12900, run: function () { scene.classList.add('fade'); } }
    ];
    function still() {                                                          // reduced motion: both waves lined up, the score and the four tips, all finished
      reset(); ['run', 'bot', 'tw', 'pl', 'pw', 'dial', 'num', 'c1', 'c2', 'c3', 'c4'].forEach(function (k) { set(k, '1'); }); set('al', '2');
    }
    return { root: scene, steps: steps, still: still, reset: reset };
  }
  function make() {
    return window.ryagramSoonKit.make({ id: 'voice_match', hashId: 'voice_match', label: WORDS.label, regionLabel: WORDS.region, description: describe(), total: TOTAL, build: build });
  }
  if (window.ryagramSoonKit) window.ryagramSoonKit.register('voice_match', make);
  window.VoiceMatchTeaser = { make: make, words: WORDS };
})();
