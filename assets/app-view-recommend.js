// THE VIEW RECOMMENDER, web copy (Ryan 12-09: the person chooses the view; Ryagram recommends one from the data and never forces a choice).
// This is a line-for-line port of the connector's shared recommender (supabase/functions/_shared/view_recommend.ts, CONNECT connect-view-recommend-1209 1bbc3c2a): the same rule table,
// the same fallback order, the same reasons (GAMES-VIEW-CHOICE-WORDS-1209.md section 2). tests/view-recommend-web.test.mjs runs CONNECT's table cases
// (tests/data/view-recommend-cases.json) through this copy, so the page, the app and the connector can never disagree.
// Pure: no page, no network. A reason comes from the data's own extent and nothing else. A view that is not built where the person works is never recommended.
(() => {
  const FALLBACK_ORDER = ['globe', 'world_map', 'city_map', 'us_map', 'state_map', 'line'];
  const NO_MAP_WHY = 'this dataset cannot be drawn as a map here';
  const RULES = [
    { id: 'one_state', extent: 'one_state', view: 'state_map', why: e => `your data covers ${e.state} only` },
    { id: 'several_states', extent: 'states', view: 'us_map', why: () => 'your data covers more than one state' },
    { id: 'countries', extent: 'countries', view: 'world_map', why: () => 'your data covers more than one country' },
    { id: 'tracks', extent: 'tracks', view: 'globe', why: () => 'your data crosses an ocean, and a flat map would cut it at the edge' },
    { id: 'no_place', extent: 'none', view: 'line', why: () => 'your data has no places in it, only numbers over time' },
    { id: 'by_unit', extent: 'unspecified', view: e => (e.unit === 'country' ? 'world_map' : e.unit === 'city' ? 'city_map' : 'us_map'), why: e => `your data is by ${e.unit || 'county'}` }
  ];
  const CAN_DRAW = {
    globe: e => e.kind !== 'none',
    world_map: e => e.kind !== 'none',
    city_map: e => e.kind === 'unspecified' && e.unit === 'city',
    us_map: e => e.kind === 'one_state' || e.kind === 'states' || (e.kind === 'unspecified' && e.unit !== 'country'),
    state_map: e => e.kind === 'one_state',
    line: () => true
  };
  // The view in plain words (GAMES section 2).
  function viewLabel(view, state) {
    switch (view) {
      case 'state_map': return state ? `the ${state} map` : 'a state map';
      case 'us_map': return 'the U.S. map';
      case 'world_map': return 'the world map';
      case 'globe': return 'the globe';
      case 'city_map': return 'a city map';
      default: return 'a line chart';
    }
  }
  const comingSoonWhy = (best, view) => `${best} is coming soon, and ${view} can show your data now`;

  // The one view to recommend. built = the views that exist where the person works; usable = the views the dataset can be drawn as (default: all that are built).
  function recommendFromExtent(extent, built, usable) {
    const rule = RULES.find(r => r.extent === extent.kind) || RULES.find(r => r.id === 'no_place');
    const wantedWhy = rule.why(extent);
    const can = v => built.includes(v) && (usable === undefined || usable === null || usable.includes(v));
    const wanted = typeof rule.view === 'function' ? rule.view(extent) : rule.view;
    let view = wanted, why = wantedWhy;
    const comingSoon = !built.includes(wanted);
    if (!can(view)) {
      const next = FALLBACK_ORDER.slice(FALLBACK_ORDER.indexOf(wanted) + 1).find(v => can(v) && CAN_DRAW[v](extent)) || 'line';
      why = comingSoon ? comingSoonWhy(viewLabel(wanted, extent.state), viewLabel(next, extent.state)) : NO_MAP_WHY;
      view = next;
    }
    return { view, why, wanted, wantedWhy, comingSoon, state: extent.state, rule: rule.id };
  }

  // ---- The builder's side (the page's film types). The builder draws a map (the U.S. map: states or counties), a bar race, lines and paired lines; the world map, the globe and a city map are coming soon.
  const BUILT_IN_BUILDER = ['us_map', 'line'];
  const SOON_IN_BUILDER = ['world_map', 'globe'];
  // GAMES rows V1 to V4 (GAMES-VIEW-CHOICE-WORDS-1209.md section 1), used exactly.
  const WORDS = { label: 'Show it on', tag: 'Recommended', soon: 'Coming soon' };
  const line = (view, why) => `Recommended for your data: ${view}, because ${why}. You can pick any view.`;

  // A dataset's geography, as the builder's describe answer gives it ({ label, noun, kind }), to the extent the recommender reads.
  function extentOf(geography) {
    const g = geography || {};
    const noun = String(g.noun || '').toLowerCase();
    if (g.kind !== 'geographic') return { kind: 'none' };
    if (noun === 'states') return { kind: 'states' };
    if (noun === 'counties') return { kind: 'unspecified', unit: 'county' };
    if (noun === 'countries') return { kind: 'countries' };
    if (noun === 'cities') return { kind: 'unspecified', unit: 'city' };
    return { kind: 'none' };
  }
  // The film types a dataset can be drawn as -> the views it can be drawn on (a map type is the U.S. map; lines are the line chart).
  function usableViews(filmTypes) {
    const t = Array.isArray(filmTypes) ? filmTypes : [];
    return [].concat(t.includes('map') ? ['us_map'] : [], t.includes('line') ? ['line'] : []);
  }
  // For the film-type step: which film type to pre-select, the sentence under the picker, and the views shown as Coming soon. null when no view can honestly be recommended.
  function forBuilder(dataset) {
    const d = dataset || {};
    const usable = usableViews(d.film_types);
    if (!usable.length) return null;
    const rec = recommendFromExtent(extentOf(d.geography), BUILT_IN_BUILDER, usable);
    if (!usable.includes(rec.view)) return null;
    return {
      type: rec.view === 'us_map' ? 'map' : 'line',
      view: rec.view,
      line: line(viewLabel(rec.view), rec.why),
      soon: SOON_IN_BUILDER.map(id => ({ id, label: viewLabel(id) }))
    };
  }
  window.ryagramViewRecommend = { FALLBACK_ORDER, RULES, CAN_DRAW, WORDS, viewLabel, recommendFromExtent, extentOf, usableViews, forBuilder };
})();
