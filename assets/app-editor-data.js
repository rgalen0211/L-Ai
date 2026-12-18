// The live editor's data-film mode, the part that is not the page: what the look panel offers, RENDERER's six presets, how a look becomes the story's look block that
// ENGINE's drawer (assets/preview/look-draw.js) reads, and the scrubber's numbers. NEXT-WEB 154. Pure: no DOM, no network, no storage; the page calls it.
// Only the keys the live worker accepts TODAY are ever saved (choropleth.low, choropleth.high, page.background, sequence.theme, state.outline_width); the drawer's other keys
// (middle colour, metal finish, glow) are named in WAITING and are neither offered nor saved until the worker's schema takes them.
(() => {
  const isBanded = b => !!b && b.mode === 'banded';
  // THE BAR RACE (ENGINE's bars-rules scene, drawn by the rules drawer assets/preview/scene-draw-rules.min.js after look-draw's barsApply): the bars have ONE colour, which the worker cannot take yet, so only the page colour and
  // (where the scene carries the other theme's colour table) the theme are offered; no ramp, so no low or high colour.
  const isBars = b => !!b && b.format === 'ryagram-scene' && b.kind === 'bars-rules';
  // A banded map that RECORDS its ramp (the engine's banded bundle since look-banded-key-1030) takes the low and high colours: its bands are recomputed from them. One that does not (an older bundle) ignores them.
  const hasRamp = b => isBanded(b) && !!b.ramp && Array.isArray(b.ramp.low) && Array.isArray(b.ramp.high);
  const noRamp = b => (isBanded(b) && !hasRamp(b)) || isBars(b);
  // A bar-race scene may hold only a slice of the film (the first seconds): true when its clock names more periods than the frames it carries ever reach.
  const barsPartial = b => isBars(b) && new Set(b.clock.ticks.slice(0, b.frames).map(t => t[0])).size < b.clock.periods.length;
  const hex2 = n => Math.max(0, Math.min(255, Math.round(n))).toString(16).padStart(2, '0');
  const rgbHex = c => `#${hex2(c[0])}${hex2(c[1])}${hex2(c[2])}`;
  const hexRgb = h => { const m = /^#([0-9a-fA-F]{6})$/.exec(String(h)); return m ? [parseInt(m[1].slice(0, 2), 16), parseInt(m[1].slice(2, 4), 16), parseInt(m[1].slice(4, 6), 16)] : null; };
  const DARK_PAGE = '#14141a';                                                  // the drawer's own page colour on the dark theme (RENDERER's legibility sheet: 20,20,26)
  const ROWS = [                                                                // [key, label, kind], the order the panel shows them
    ['choropleth.low', 'Low colour', 'colour'], ['choropleth.high', 'High colour', 'colour'], ['page.background', 'Page colour', 'colour'],
    ['sequence.theme', 'Theme', 'theme'], ['state.outline_width', 'Border width', 'number']
  ];
  const WAITING = ['Middle colour', 'Metal finish', 'Glow'];                    // the drawer draws these; the worker does not take them yet, so they are shown, not offered
  // RENDERER's presets (Ryagram-logs\screens\look-presets, look-<name>.json and legibility.json): `look` is the drawer's own shape ({theme, page, palette}); only what the
  // worker takes is kept here (low, high, page, theme). The middle colour of a preset is not saved today, so the preview never shows it either.
  const PRESETS = [
    { id: 'dark-default', label: 'Dark default', blurb: 'Gold, silver and bronze on the dark page: the approved look.', look: {}, dE: { lowVsPage: 65.6, closestStep: 31.3 } },
    { id: 'white-background', label: 'White background', blurb: 'The light theme with darker colours so nothing is pale on white.', look: { theme: 'light', page: [255, 255, 255], low: [140, 70, 30], high: [214, 160, 20] }, dE: { lowVsPage: 76.7, closestStep: 28.8 } },
    { id: 'colour-blind-safe', label: 'Colour-blind safe', blurb: 'Orange to blue, easy to tell apart in all common kinds of colour vision.', look: { low: [230, 159, 0], high: [0, 114, 178] }, dE: { lowVsPage: 102.6, closestStep: 31.3 } },
    { id: 'high-contrast', label: 'High contrast', blurb: 'A black page with bright orange and cyan.', look: { page: [0, 0, 0], low: [255, 120, 0], high: [0, 200, 255] }, dE: { lowVsPage: 108.7, closestStep: 25.5 } },
    { id: 'monochrome', label: 'Monochrome', blurb: 'Dark to white greys, for print or a quiet look.', look: { low: [70, 70, 80], high: [255, 255, 255] }, dE: { lowVsPage: 23.6, closestStep: 16.0 } },
    { id: 'subject-colour-money', label: 'Money: amber to green', blurb: 'Amber for poorer areas through to green for richer ones.', look: { low: [166, 97, 26], high: [0, 150, 70] }, dE: { lowVsPage: 70.5, closestStep: 31.3 } }
  ];
  // Plain-words cautions from RENDERER's legibility numbers (colour distance dE; under about 30 for the lowest colour against the page, or under about 20 between two
  // neighbouring steps of the ramp, is hard to tell apart on screen). Nothing here blocks a preset; the person sees the note and decides.
  function cautions(p, bundle) {
    const out = [];
    // RENDERER's measurement on the engine's state map with solid bands (look-presets-new-types, 10-29): on a white page the bands are only about 11 colour steps apart.
    if (isBanded(bundle) && p.id === 'white-background') out.push('On a white page the colour bands sit close together (about 11 colour steps apart), so differences are hard to see.');
    if (p.dE.lowVsPage < 30) out.push('The lowest colour is close to the page colour, so low areas can sink into the background.');
    if (p.dE.closestStep < 20) out.push('Neighbouring steps of the colour ramp are close, so small differences are hard to see.');
    return out;
  }
  // The look the person has set (editor keys) -> the story's look block that ENGINE's drawer and the engine's final render both read.
  function story(look) {
    const l = look || {}, so = {};
    if (l['choropleth.low'] !== undefined || l['choropleth.high'] !== undefined) { so.choropleth = {}; if (l['choropleth.low'] !== undefined) so.choropleth.low = l['choropleth.low']; if (l['choropleth.high'] !== undefined) so.choropleth.high = l['choropleth.high']; }
    if (l['page.background'] !== undefined) so.page = { background: l['page.background'] };
    if (l['state.outline_width'] !== undefined || l['state.perimeter_glow'] !== undefined) { so.state = {}; if (l['state.outline_width'] !== undefined) so.state.outline_width = l['state.outline_width']; if (l['state.perimeter_glow'] !== undefined) so.state.perimeter_glow = l['state.perimeter_glow']; }
    const seq = { style_overrides: so };
    if (l['sequence.theme'] !== undefined) seq.theme = l['sequence.theme'];
    return seq;
  }
  // The rows the drawer really honours: ask the drawer itself with every key set, and drop the ones it reports in `ignored` (by name, never a guess here).
  function honoured(RL) {
    const probe = RL.lookFromStory(story({ 'choropleth.low': '#000001', 'choropleth.high': '#000002', 'page.background': '#000003', 'sequence.theme': 'light', 'state.outline_width': 1 }));
    return ROWS.filter(([k]) => !probe.ignored.includes(k));
  }
  // A BANDED bundle (the engine's mode 'banded': solid colours with breaks, no ramp) ignores the low and high colours, so offering them would be a dishonest control; the rows are the page colour and the
  // theme only, and band colours are shown, not edited, because the story's look block has no key for them yet (lookFromStory does not read one).
  // The light theme exists only when the bundle carries one (the engine's banded map has none: one colour would map to two), so then neither the Theme row nor a preset's theme is offered.
  const hasLight = b => { if (isBars(b)) return !!(b.look_themes && b.look_themes.light); const t = b && b.templates && b.periods && b.templates[b.periods[0]]; return !!(t && t.themes && t.themes.light); };
  function rowsFor(RL, bundle) { return honoured(RL).filter(([k]) => !(noRamp(bundle) && (k === 'choropleth.low' || k === 'choropleth.high')) && !(k === 'sequence.theme' && bundle && !hasLight(bundle)) && !(isBars(bundle) && (k === 'choropleth.low' || k === 'choropleth.high' || k === 'state.outline_width'))); }
  function bandColours(bundle) { return isBanded(bundle) && Array.isArray(bundle.stops) ? bundle.stops.map(rgbHex) : []; }
  // The preset as ops against the look as it stands: every key the preset owns is set, and a key it does not set is removed, so a preset is a complete look and not a patch.
  function presetOps(preset, current, bundle) {
    const l = preset.look, banded = noRamp(bundle), want = { 'choropleth.low': l.low && !banded ? rgbHex(l.low) : null, 'choropleth.high': l.high && !banded ? rgbHex(l.high) : null, 'page.background': l.page ? rgbHex(l.page) : null, 'sequence.theme': l.theme && (!bundle || hasLight(bundle)) ? l.theme : null };
    const ops = [];
    for (const [key, value] of Object.entries(want)) {
      if (value !== null) { if (current[key] !== value) ops.push({ op: 'set_look', key, value }); }
      else if (current[key] !== undefined) ops.push({ op: 'unset_look', key });
    }
    return ops;
  }
  const presetOf = (look, bundle) => PRESETS.find(p => presetOps(p, look || {}, bundle).length === 0) || null;
  // What the colour inputs show before the person has set anything: the bundle's own ramp ends (stops are [r,g,b]; the drawer's low is stop 0, its high stop 2).
  function defaults(bundle, look) {
    const s = (bundle && bundle.stops) || [], light = look && look['sequence.theme'] === 'light';
    if (hasRamp(bundle)) return { 'choropleth.low': rgbHex(bundle.ramp.low), 'choropleth.high': rgbHex(bundle.ramp.high), 'page.background': light ? '#ffffff' : DARK_PAGE, 'sequence.theme': 'dark', 'state.outline_width': 1 };
    if (isBars(bundle)) { const pg = bundle.rules.page, lt = bundle.look_themes && bundle.look_themes.light && bundle.look_themes.light[`rgb(${pg[0]},${pg[1]},${pg[2]})`]; const lc = light && lt && /\d+/.test(lt) ? lt.match(/\d+/g).map(Number) : pg; return { 'page.background': rgbHex(lc), 'sequence.theme': 'dark' }; }
    return { 'choropleth.low': s[0] ? rgbHex(s[0]) : '#a8562a', 'choropleth.high': s[2] ? rgbHex(s[2]) : '#f0c23a', 'page.background': light ? '#ffffff' : DARK_PAGE, 'sequence.theme': 'dark', 'state.outline_width': 1 };
  }
  // Under about 40 apart in RGB the two read as the same colour to most eyes; the page says so and still lets the person render.
  const near = (a, b) => { const x = hexRgb(a), y = hexRgb(b); return !!x && !!y && Math.hypot(x[0] - y[0], x[1] - y[1], x[2] - y[2]) < 40; };
  function warnings(bundle, look) {
    if (noRamp(bundle)) return [];                                              // the low and high colours do not apply to a banded film or a bar race
    const d = defaults(bundle, look), v = k => (look && look[k] !== undefined ? look[k] : d[k]), out = [];
    if (near(v('choropleth.low'), v('page.background'))) out.push('The lowest colour is nearly the page colour, so low areas will look empty.');
    if (near(v('choropleth.high'), v('page.background'))) out.push('The highest colour is nearly the page colour, so high areas will look empty.');
    if (near(v('choropleth.low'), v('choropleth.high'))) out.push('The lowest and highest colours are nearly the same, so every area will look alike.');
    return out;
  }
  // The scrubber: one step per frame of the bundle, 0 .. frames - 1, label = the period on screen, ticks = each period's start as a fraction of the way along.
  function timeline(RL, bundle) {
    const per = n => Math.max(1, Math.ceil(n / 8));
    if (isBars(bundle)) {                                                      // a bar race: one step per frame of the scene; the scene may hold only a slice of the film (the first seconds), and the page says so
      const SC = window.RyagramScene, fps = bundle.fps, frames = bundle.frames, last = Math.max(1, frames - 1), seen = [];
      bundle.clock.ticks.forEach((t, f) => { if (t[0] !== (seen.length ? seen[seen.length - 1].i : -1)) seen.push({ i: t[0], period: bundle.clock.periods[t[0]], at: Math.min(1, f / last) }); });
      const e = per(seen.length);
      return { fps, frames, seconds: f => Math.min(f, frames - 1) / fps, frame: s => Math.max(0, Math.min(frames - 1, Math.round(s * fps))), ticks: seen.filter((m, i) => i % e === 0 || i === seen.length - 1).map(m => ({ period: m.period, at: m.at })),
        label: s => String(SC.describe(bundle, Math.max(0, Math.min(frames - 1, Math.round(s * fps)))).period) };
    }
    if (bundle.loaded) {                                                       // a streamed bundle: the periods are known from the head, so the scrubber is whole before the chunks have arrived
      const ps = bundle.periods, fps = bundle.fps, fpp = bundle.frames_per_period, frames = (ps.length - 1) * fpp + 1, last = Math.max(1, frames - 1), e = per(ps.length);
      return { fps, frames, seconds: f => Math.min(f, frames - 1) / fps, frame: s => Math.max(0, Math.min(frames - 1, Math.round(s * fps))), ticks: ps.map((p, i) => ({ period: p, at: Math.min(1, i * fpp / last) })).filter((m, i) => i % e === 0 || i === ps.length - 1),
        label: s => String(ps[Math.min(ps.length - 1, Math.floor(Math.max(0, Math.round(s * fps)) / fpp))]) };
    }
    const d = RL.describe(bundle, 0), fps = bundle.fps, frames = Math.round(d.duration * fps), last = Math.max(1, frames - 1);
    const mk = RL.marks(bundle).map(m => ({ period: m.period, at: Math.min(1, Math.round(m.seconds * fps) / last) }));
    const every = Math.max(1, Math.ceil(mk.length / 8));                       // never more than about eight labels: fifty years would not fit on a phone
    return { fps, frames, seconds: frame => Math.min(frame, frames - 1) / fps, frame: seconds => Math.max(0, Math.min(frames - 1, Math.round(seconds * fps))), ticks: mk.filter((m, i) => i % every === 0 || i === mk.length - 1),
      label: seconds => String(RL.describe(bundle, Math.min(seconds, (frames - 1) / fps)).period) };
  }
  // One frame as a picture the page can show: ENGINE's drawer, then a standalone SVG document as a data address (the app's policy allows data images, not inline script).
  // opts.draft: the engine's DRAFT frame (no county outlines, no metal finish: an exact subset of the full frame, about twice as cheap to paint) for a slider being dragged or a film playing.
  function pictureFor(RL, bundle, seconds, look, opts) {
    try {
      const lf = RL.lookFromStory(story(look));
      if (isBars(bundle)) {                                                    // the bar race: the look's page colour and theme onto the scene, then the rules drawer; the bar colour waits for the worker
        const SC = window.RyagramScene;
        if (!SC || typeof SC.draw !== 'function') return { error: 'The bar-race drawer is not loaded on this page.' };
        const applied = RL.barsApply(bundle, { page: lf.look.page, theme: lf.look.theme });
        const frame = Math.max(0, Math.min(bundle.frames - 1, Math.round(seconds * bundle.fps)));
        return { src: `data:image/svg+xml;charset=utf-8,${encodeURIComponent(SC.draw(applied, frame))}`, ignored: lf.ignored };
      }
      if (opts && opts.draft) lf.look.draft = true;
      const frame = RL.drawFrame(bundle, seconds, lf.look);
      if (frame && frame.loading) return { loading: true };                  // a streamed period whose chunk has not arrived yet: say so, never a half picture
      if (!frame || !frame.elements) return { error: (frame && frame.unsupported) || 'The engine could not draw that.' };
      return { src: `data:image/svg+xml;charset=utf-8,${encodeURIComponent(RL.document(bundle, frame))}`, ignored: lf.ignored };
    } catch (e) {                                                              // drawing data that the drawer cannot read is said in words; the page keeps working
      return { error: 'The engine could not draw this film with that look.' };
    }
  }
  // A bundle from anywhere is checked before it is trusted: the format name, a version this drawer knows, and the pieces the drawer reads.
  function bundleProblem(b) {
    if (!b || typeof b !== 'object') return 'The film’s drawing data did not arrive.';
    if (isBars(b)) {                                                           // the engine's bar-race scene (rules drawer, version 5)
      if (b.version !== 5) return 'That drawing data is from a different version of Ryagram.';
      if (!Array.isArray(b.canvas) || b.canvas.length !== 2 || !Number.isFinite(b.fps) || b.fps <= 0 || !Number.isInteger(b.frames) || b.frames < 1 || !b.clock || !Array.isArray(b.clock.ticks) || b.clock.ticks.length < b.frames || !Array.isArray(b.clock.periods) || !b.rules || !Array.isArray(b.rules.page) || !b.static || !b.years) return 'The film’s drawing data is incomplete.';
      return null;
    }
    if (b.format !== 'ryagram-look') return 'That is not drawing data this editor knows.';
    if (b.version !== 1) return 'That drawing data is from a different version of Ryagram.';
    if (!Array.isArray(b.periods) || !b.periods.length || !Array.isArray(b.canvas) || b.canvas.length !== 2 || !b.templates || !b.defs || !Number.isFinite(b.fps) || b.fps <= 0 || !Number.isFinite(b.frames_per_period) || b.frames_per_period < 1) return 'The film’s drawing data is incomplete.';
    return null;
  }
  // A streamed bundle's HEAD (look.pack_progressive): checked before the chunks are asked for.
  function streamProblem(h) {
    if (!h || typeof h !== 'object' || h.format !== 'ryagram-look' || h.version !== 1) return 'That is not drawing data this editor knows.';
    if (!Array.isArray(h.period_list) || !h.period_list.length || !Array.isArray(h.canvas) || h.canvas.length !== 2 || !Array.isArray(h.table) || !h.defs || !Number.isFinite(h.fps) || h.fps <= 0 || !Number.isFinite(h.frames_per_period) || h.frames_per_period < 1) return 'The film’s drawing data is incomplete.';
    return null;
  }
  // THE FILM CONTROLS (RENDERER 12-15): what the person can change live besides colours. Every row is a key the draft ACCEPTS (edit_look_keys, migration 20261213000400; the person's AI uses the same keys
  // through set_look) and a field the worker's story schema already has. `where` says what the preview can show: 'glow' = the picture changes only when this film has a glow to hide; 'film' = it changes the
  // film (borders, fades, speed, title place, insets) and the still picture cannot show it (the drawer ignores border width), so the panel's small sketch shows motion and title place instead. Nothing here touches the data. Labels and legend have NO key in the worker yet, so they are named in FILM_WAITING.
  const FILM_ROWS = [
    { key: 'state.outline_width', label: 'Borders', kind: 'toggle', on: null, off: 0, where: 'picture', group: 'Layers' },
    { key: 'state.perimeter_glow', label: 'Glow around the map', kind: 'toggle', on: 1, off: 0, where: 'glow', group: 'Layers' },
    { key: 'layout.insets', label: 'Alaska and Hawaii insets', kind: 'toggle', on: true, off: false, where: 'film', group: 'Layers' },
    { key: 'sequence.transition', label: 'Change between scenes', kind: 'choice', choices: [['cut', 'Cut'], ['crossfade', 'Crossfade'], ['fade', 'Dip to black']], where: 'film', group: 'Motion' },
    { key: 'sequence.transition_seconds', label: 'Transition speed (seconds)', kind: 'number', min: 0, max: 3, step: 0.1, where: 'film', group: 'Motion' },
    { key: 'title.fade', label: 'Title fade (seconds)', kind: 'number', min: 0, max: 2, step: 0.1, where: 'film', group: 'Titles' },
    { key: 'title.align', label: 'Title position', kind: 'choice', choices: [['center', 'Centre'], ['left', 'Left']], where: 'film', group: 'Titles' }
  ];
  const FILM_WAITING = ['Place names (labels)', 'Colour key (legend)', 'Caption position'];
  const FILM_KEYS = FILM_ROWS.map(r => r.key).filter(k => k !== 'state.outline_width');
  // The film controls a draft's look holds, as the story fields the final film reads (per clip kind). Pure; the worker's schema is the judge of the values.
  function clipLook(look) {
    const l = look || {}, out = { transition: undefined, title: {}, state_insets: undefined };
    if (l['sequence.transition'] !== undefined || l['sequence.transition_seconds'] !== undefined) {
      out.transition = {};
      if (l['sequence.transition'] !== undefined) out.transition.kind = l['sequence.transition'];
      else out.transition.kind = 'crossfade';                                  // seconds with no kind: the worker needs a kind; a crossfade is the gentlest and is said in the panel
      if (l['sequence.transition_seconds'] !== undefined) out.transition.seconds = l['sequence.transition_seconds'];
    }
    if (l['title.fade'] !== undefined) out.title.fade = l['title.fade'];
    if (l['title.align'] !== undefined) out.title.align = l['title.align'];
    if (l['layout.insets'] !== undefined) out.state_insets = l['layout.insets'];
    return out;
  }
  // The sketch's numbers: how long the scene change lasts and how the title sits, from the same look keys. Cut is instant; 'crossfade' and 'fade' last the seconds the person set (or 1 when only the kind is set).
  function sketchOf(look) {
    const l = look || {}, kind = l['sequence.transition'] || (l['sequence.transition_seconds'] !== undefined ? 'crossfade' : 'cut'), sec = kind === 'cut' ? 0 : (l['sequence.transition_seconds'] !== undefined ? l['sequence.transition_seconds'] : 1);
    return { kind, seconds: sec, titleFade: l['title.fade'] !== undefined ? l['title.fade'] : 0.5, align: l['title.align'] === 'left' ? 'left' : 'center', insets: l['layout.insets'] !== false };
  }
  // The live play (RENDERER 12-18, Ryan): the opening title card fades in over the title fade, holds, then turns into the map scene over the transition seconds. motionAt gives the three opacities at time t from the same numbers the film is made from, so the page and the tests read one truth. A cut is instant; a fade goes through black (out in the first half, in in the second); a crossfade overlaps.
  const MOTION_HOLD = 0.8, MOTION_TAIL = 0.6;
  const clamp01 = x => (x < 0 ? 0 : x > 1 ? 1 : Math.round(x * 1e6) / 1e6);
  function motionPlan(sk) { const r = x => Math.round(x * 1000) / 1000, t0 = r(sk.titleFade + MOTION_HOLD); return { t0, total: r(t0 + sk.seconds + MOTION_TAIL) }; }
  function motionAt(sk, t) {
    const p = motionPlan(sk), fin = sk.titleFade > 0 ? clamp01(t / sk.titleFade) : 1;
    const tr = sk.kind === 'cut' || sk.seconds <= 0 ? (t >= p.t0 ? 1 : 0) : clamp01((t - p.t0) / sk.seconds);
    const a = sk.kind === 'fade' ? clamp01(1 - 2 * tr) : 1 - tr, b = sk.kind === 'fade' ? clamp01(2 * tr - 1) : tr;
    const title = fin * (sk.kind === 'crossfade' ? 1 - tr : a);
    return { a, b, title, phase: t < sk.titleFade ? 'title in' : t < p.t0 ? 'title held' : t < p.t0 + sk.seconds ? 'scene change' : 'done' };
  }
  // A layer is the film's own until the person hides it (borders 0, glow 0, insets false); toggleOn is false only for those saved off values.
  function toggleOn(row, look) { const v = (look || {})[row.key]; return v === undefined ? true : row.key === 'layout.insets' ? v !== false : !(v === 0); }
  // What the person's AI changed, in words for a list: only values of a known SHAPE are shown (a colour, a theme name, a small number); anything else is said without being repeated, because the AI's text is data, not words to display.
  const VALUE = /^(#[0-9a-fA-F]{6}|dark|light|cut|crossfade|fade|center|left|true|false|\d{1,3}(\.\d{1,2})?)$/;
  function describeOps(ops) {
    return (Array.isArray(ops) ? ops : []).slice(0, 12).map(o => {
      const row = o && (ROWS.find(r => r[0] === o.key) || (FILM_ROWS.find(r => r.key === o.key) ? [o.key, FILM_ROWS.find(r => r.key === o.key).label] : null)), label = row ? row[1] : null;
      if (o && o.op === 'set_look') return label ? `${label}: ${VALUE.test(String(o.value)) ? (o.value === 'dark' ? 'Dark' : o.value === 'light' ? 'Light' : o.value) : 'a new value'}` : 'A setting this editor does not show';
      if (o && o.op === 'unset_look') return label ? `${label}: back to the film’s own` : 'A setting this editor does not show';
      return 'A change to the film';
    });
  }
  // Things worth asking for, in the person's words, only for what THIS film can really change (a banded map or a bar race has no low and high colours; no light theme means no light-theme ask).
  function suggestions(RL, bundle) {
    const keys = rowsFor(RL, bundle).map(r => r[0]), out = [];
    if (keys.includes('page.background')) out.push('Make the page white', 'Make the page black');
    if (keys.includes('sequence.theme')) out.push('Switch to the light theme');
    if (keys.includes('choropleth.low') && keys.includes('choropleth.high')) out.push('Use colours that are easy to tell apart if you are colour-blind');
    out.push('Fade between scenes over two seconds', 'Put the titles on the left');   // the film controls (the person's AI has them through set_look)
    return out.slice(0, 5);
  }
  window.ryagramEditorData = { FILM_ROWS, FILM_WAITING, FILM_KEYS, clipLook, toggleOn, sketchOf, motionPlan, motionAt, hasRamp, describeOps, suggestions, barsPartial, isBars, noRamp, streamProblem, ROWS, WAITING, PRESETS, DARK_PAGE, cautions, story, honoured, rowsFor, bandColours, isBanded, hasLight, presetOps, presetOf, defaults, warnings, timeline, pictureFor, bundleProblem, rgbHex, hexRgb };
})();
