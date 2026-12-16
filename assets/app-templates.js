// Story templates: a new version starts from a valid story instead of a blank {}.
// Each template is one view over catalog datasets with a period window that has been
// rendered before (map and paired from real Ryagram stories; line and bars rendered by CC1 on
// the engine's main, 2026-09-29, both passing the_film_actually_moves). The output follows
// the worker's story schema v1 (Ryagram branch worker, ryagram/worker/schema.py): closed
// keys, canvas/fps/theme from its lists, render views map | bars | line | paired | panel.
// The engine draws each dataset's source credit on every frame, so templates add none.
(() => {
  const DATASETS = {
    state_obesity_fastfood: { label: 'Obesity and fast food by state (CDC + Census, annual)', start: '2011', end: '2023' },
    // Continuous colour, capped at the 99th percentile (the engine's map default): county shapes are
    // too small to hatch. Sheet on engine main 43d4a1c with the worker schema at 0cce7dd: every check
    // passes, 34/34 half-second windows move, colours exact at every mark (316 s). Needs a worker
    // whose schema accepts choropleth.continuous.
    bps_county_permits: { label: 'Residential building permits per 1,000 residents, by county', start: '1990', end: '2024',
                          style: { choropleth: { mode: 'solid', continuous: true } } },
    bls_state_unemployment: { label: 'State unemployment rate (BLS LAUS, monthly)', start: '2019-01', end: '2022-12' }
  };

  // County Business Patterns: each NAICS sector's share of CBP-covered jobs, by state (engine main,
  // 2026-10-02). "CBP-covered", never "all jobs": CBP counts private non-farm employers only. NAICS
  // starts in 1998 (no SIC splice, Ryan). [id slug, the engine's frame label, the headline's words]
  const SECTORS = [
    ['mining', 'Mining, quarrying, oil & gas', 'mining, quarrying and oil & gas'],
    ['utilities', 'Utilities', 'utilities'],
    ['construction', 'Construction', 'construction'],
    ['manufacturing', 'Manufacturing', 'manufacturing'],
    ['wholesale', 'Wholesale trade', 'wholesale trade'],
    ['retail', 'Retail trade', 'retail'],
    ['transportation', 'Transportation & warehousing', 'transportation & warehousing'],
    ['information', 'Information', 'the information sector'],
    ['finance', 'Finance & insurance', 'finance & insurance'],
    ['real_estate', 'Real estate, rental & leasing', 'real estate, rental & leasing'],
    ['professional', 'Professional, scientific & technical services', 'professional, scientific & technical services'],
    ['management', 'Management of companies & enterprises', 'managing companies'],
    ['admin_support', 'Admin, support & waste management', 'admin, support & waste management'],
    ['education', 'Educational services (private sector)', 'private educational services'],
    ['health_care', 'Health care & social assistance (private sector)', 'private health care & social assistance'],
    ['arts', 'Arts, entertainment & recreation', 'arts, entertainment & recreation'],
    ['accommodation_food', 'Accommodation & food services', 'accommodation & food services'],
    ['other_services', 'Other services (except public administration)', 'other services']
  ];
  for (const [slug, label, name] of SECTORS) {
    DATASETS[`cbp_${slug}_share_state`] = { label: `${label}: share of CBP-covered jobs, by state (Census, annual)`,
                                             start: '1998', end: '2023', headline: `Which states depend most on ${name}?` };
  }

  const TEMPLATES = [
    { id: 'line', view: 'line', label: 'Line', blurb: 'How a handful of places move over time.',
      datasets: ['bls_state_unemployment'], settings: { line_top_n: 6 }, confirmed: true },
    { id: 'map', view: 'map', label: 'Map', blurb: 'Where it is high and low, and how that shifts.',
      datasets: ['state_obesity_fastfood', 'bps_county_permits'], confirmed: true,
      // years: a template's own window for one dataset, over the dataset's. The county permits map starts in 2002 (Ryan 12-15): over 1990 to 2001 the engine's
      // legend_separability fails (Broomfield 'not applicable' and 'Connecticut: not shown' are the same empty colour, 0.0 dE); 2002 to 2024 passes every check.
      // Back to 1990 once ENGINE separates those two in the key and a 1990 to 2024 sheet passes. The Line template keeps 1990 to 2024.
      years: { bps_county_permits: { start: '2002' } } },   // county permits map back 2026-12-15: ENGINE block list v3 clears it (it failed legend_separability on 11-23); dark, its own solid continuous colour
    // 2026-11-23: the 'Bars' template (bls_state_unemployment bars) is gone: the engine's rows_move_smoothly check fails it (proposals/ENGINE-CATALOG-BLOCK-LIST-1123.json,
    // tools/data/engine-catalog-block-list-1123.json (v2)). tests/engine-block-list.test.cjs fails if a template offers a pair on that list.
    { id: 'paired', view: 'paired', label: 'Paired', blurb: 'A map and a bar race side by side, one timeline.',
      datasets: ['state_obesity_fastfood'], confirmed: true,
      unmeasured: true },        // a paired film needs keyframes_per_year MEASURED for its own story (Ryan 2026-09-28): never offered, never built here
    // Rendered on engine main ca449be (2026-10-03): passes every check, motion 180/180, sheet 21 s.
    { id: 'highest', view: 'line', label: 'Highest', blurb: 'The six states with the highest values, year by year.',
      headline: 'The states with the highest adult obesity',
      datasets: ['state_obesity_fastfood'], settings: { line_top_n: 6 }, confirmed: true },
    { id: 'sector', view: 'bars', label: 'Industry', blurb: 'Which states depend most on one industry: a race of its share of jobs, 1998 to 2023.',
      // Offered once the worker's dataset allowlist has these (a deliberate edit by Ryan): ryagramConfig.industryTemplate.
      // DO NOT TURN ON as it stands: this is a Bars template and the engine refuses Bars for 11 of its 18 sector datasets; only 7 keep bars (mining, manufacturing, transportation, information, real estate, education, health care). It also refuses the Map for arts, finance and mining. Line is open for all 18 and Map for the other 15 (ENGINE-CATALOG-BLOCK-LIST-1123-v2.json): change its view to line, or cut the list to those 7, before turning it on.
      // R002's pacing: 3 s a year, swaps of 0.5 s, fixed axis. Manufacturing sheet on engine main 43d4a1c
      // passes every check (0 jumps, motion 92.7%, 260 s); without swap_seconds the bars snap and fail.
      flag: 'industryTemplate', defaultDataset: 'cbp_manufacturing_share_state',
      style: { bars: { swap_seconds: 0.5 } }, hold: 3,
      datasets: SECTORS.map(([slug]) => `cbp_${slug}_share_state`), settings: { top_n: 10, axis: 'fixed' }, confirmed: false,
      note: "State shares only. A county’s share and a state’s share are measured against different totals (some jobs aren’t assigned to any county), so the two can’t share a map." }
  ];

  // What the schema allows in text drawn on a frame: no control or invisible characters.
  const INVISIBLE = /[\u0000-\u001f\u007f-\u009f\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff\ufff9-\ufffb]/g;
  const cleanText = (text, max) => String(text || '').replace(INVISIBLE, ' ').replace(/\s+/g, ' ').trim().slice(0, max);

  // Story "name": ^[A-Za-z0-9][A-Za-z0-9-]{0,63}$
  function slug(text) {
    const s = String(text || '').normalize('NFKD').replace(/[\u0300-\u036f]/g, '')
      .replace(/[^A-Za-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 64).replace(/-+$/, '');
    return s || 'ryagram-story';
  }

  // One complete story: a title card and one render clip, in the worker's schema v1.
  function assemble({ datasetId, label, start, end, view, settings, style, hold, title, note }) {
    const render = { kind: 'render', id: 'main', dataset: datasetId, view, start, end,
                     transition: { kind: 'crossfade', seconds: 0.6 } };
    if (settings) render.settings = { ...settings };
    if (hold) render.hold_seconds = hold;
    return {
      schema: 1,
      name: slug(title),
      engine: 'sequence',
      notes: cleanText(note, 4000),
      sequence: {
        canvas: [1920, 1080],
        fps: 30,
        theme: 'dark',
        hold_seconds: 0.5,
        ...(style && Object.keys(style).length ? { style_overrides: JSON.parse(JSON.stringify(style)) } : {}),
        clips: [
          { kind: 'title', id: 'open', seconds: 3, fade: 0.4, headline: title, subhead: cleanText(label, 160) },
          render
        ]
      }
    };
  }

  function build(templateId, datasetId, headline) {
    const t = TEMPLATES.find(x => x.id === templateId);
    if (!t) throw new Error('Unknown template.');
    if (t.unmeasured) throw new Error('A paired or panel view needs keyframes_per_year: how many pictures a year it draws, measured for this film. That takes minutes of drawing and cannot be chosen here, so use a map, bars or line view, or make this film in the Ryagram app.');
    if (!t.datasets.includes(datasetId)) throw new Error('That dataset isn’t offered for this template.');
    const d = DATASETS[datasetId];
    const title = cleanText(headline, 160) || cleanText(t.headline, 160) || cleanText(d.headline, 160) || cleanText(d.label, 160);
    const w = (t.years || {})[datasetId] || {};
    return assemble({ datasetId, label: d.label, start: w.start || d.start, end: w.end || d.end, view: t.view, settings: t.settings,
                      style: { ...(d.style || {}), ...(t.style || {}) }, hold: t.hold, title,
                      note: `Started from the ${t.label} template. Edit the headline, the years (start and end) or the view, then make a contact sheet.` });
  }

  // A story for a dataset chosen from the catalog (assets/app-catalog.js storyInfo()).
  function buildFor(info, headline) {
    if (!info || !/^[a-z0-9_]{1,64}$/.test(info.id || '')) throw new Error('Unknown dataset.');
    if (info.view === 'paired' || info.view === 'panel') throw new Error('A paired or panel view needs keyframes_per_year: how many pictures a year it draws, measured for this film. That takes minutes of drawing and cannot be chosen here, so use a map, bars or line view, or make this film in the Ryagram app.');
    if (!['map', 'bars', 'line'].includes(info.view)) throw new Error('That view isn’t available here.');
    const title = cleanText(headline, 160) || cleanText(info.headline, 160) || cleanText(info.label, 160);
    return assemble({ datasetId: info.id, label: info.label, start: info.start, end: info.end, view: info.view,
                      settings: info.settings, style: info.style, hold: info.hold, title,
                      note: info.note || 'Started from the data catalog. Edit the headline, the years (start and end) or the view, then make a contact sheet.' });
  }

  // A story is "blank" when there is nothing to lose by replacing it.
  const isBlank = story => !story || typeof story !== 'object' || Object.keys(story).length === 0;

  window.ryagramTemplates = { TEMPLATES, DATASETS, build, buildFor, slug, isBlank };
})();
