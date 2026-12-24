// The story templates and catalog, for Edge Functions. Must build exactly what the app's
// assets/app-templates.js builds; tests/ai-editor.test.mjs compares every combination.
// Character ranges are built from code points here, never written as escapes, so this
// source stays plain ASCII (see tests/source-hygiene.test.cjs).

export const DATASETS: Record<string, { label: string; start: string; end: string; headline?: string;
                                         style?: Record<string, unknown> }> = {
  state_obesity_fastfood: { label: "Obesity and fast food by state (CDC + Census, annual)", start: "2011", end: "2023" },
  // Continuous colour with the engine's cap: county shapes are too small to hatch.
  bps_county_permits: { label: "Residential building permits per 1,000 residents, by county", start: "1990", end: "2024",
                        style: { choropleth: { mode: "solid", continuous: true } } },
  bls_state_unemployment: { label: "State unemployment rate (BLS LAUS, monthly)", start: "2019-01", end: "2022-12" },
};

// County Business Patterns sector shares, by state; the same table as the app's.
const SECTORS: [string, string, string][] = [
    ["mining", "Mining, quarrying, oil & gas", "mining, quarrying and oil & gas"],
    ["utilities", "Utilities", "utilities"],
    ["construction", "Construction", "construction"],
    ["manufacturing", "Manufacturing", "manufacturing"],
    ["wholesale", "Wholesale trade", "wholesale trade"],
    ["retail", "Retail trade", "retail"],
    ["transportation", "Transportation & warehousing", "transportation & warehousing"],
    ["information", "Information", "the information sector"],
    ["finance", "Finance & insurance", "finance & insurance"],
    ["real_estate", "Real estate, rental & leasing", "real estate, rental & leasing"],
    ["professional", "Professional, scientific & technical services", "professional, scientific & technical services"],
    ["management", "Management of companies & enterprises", "managing companies"],
    ["admin_support", "Admin, support & waste management", "admin, support & waste management"],
    ["education", "Educational services (private sector)", "private educational services"],
    ["health_care", "Health care & social assistance (private sector)", "private health care & social assistance"],
    ["arts", "Arts, entertainment & recreation", "arts, entertainment & recreation"],
    ["accommodation_food", "Accommodation & food services", "accommodation & food services"],
    ["other_services", "Other services (except public administration)", "other services"],
];
for (const [slug, label, name] of SECTORS) {
  DATASETS[`cbp_${slug}_share_state`] = { label: `${label}: share of CBP-covered jobs, by state (Census, annual)`,
                                           start: "1998", end: "2023", headline: `Which states depend most on ${name}?` };
}

export const TEMPLATES = [
  { id: "line", view: "line", label: "Line", blurb: "How a handful of places move over time.",
    datasets: ["bls_state_unemployment"], settings: { line_top_n: 6 } as Record<string, unknown> | undefined, confirmed: true },
  { id: "map", view: "map", label: "Map", blurb: "Where it is high and low, and how that shifts.",
    datasets: ["state_obesity_fastfood", "bps_county_permits"], settings: undefined, confirmed: true,
    // years: a template's own window for one dataset, over the dataset's. The county permits map starts in 2002 (Ryan 12-15): over 1990 to 2001 the engine's
    // legend_separability fails (Broomfield 'not applicable' and 'Connecticut: not shown' are the same empty colour, 0.0 dE); 2002 to 2024 passes every check.
    // Back to 1990 once ENGINE separates those two in the key and a 1990 to 2024 sheet passes. The Line template keeps 1990 to 2024.
    years: { bps_county_permits: { start: "2002" } } as Record<string, { start?: string; end?: string }> },   // county permits map back 2026-12-15 (ENGINE block list v3 clears it; dark like every template, the dataset's own solid continuous colour); still no Bars template (the engine's checks fail it); same as assets/app-templates.js
  { id: "paired", view: "paired", label: "Paired", blurb: "A map and a bar race side by side, one timeline.",
    datasets: ["state_obesity_fastfood"], settings: undefined, confirmed: true,
    unmeasured: true },   // a paired film needs keyframes_per_year MEASURED for its own story (Ryan 2026-09-28): never offered, never built here
  { id: "highest", view: "line", label: "Highest", blurb: "The six states with the highest values, year by year.",
    headline: "The states with the highest adult obesity",
    datasets: ["state_obesity_fastfood"], settings: { line_top_n: 6 }, confirmed: true },
  { id: "sector", view: "bars", label: "Industry", blurb: "Which states depend most on one industry: a race of its share of jobs, 1998 to 2023.",
    // No flag here on purpose: the site hides this template with ryagramConfig.industryTemplate (off). Its bars are refused by the engine for 11 of these 18 datasets
    // (tools/data/engine-catalog-block-list-1123.json, v2), so the server must not be taught to build it as it stands: change its view or its list first.
    style: { bars: { swap_seconds: 0.5 } } as Record<string, unknown>, hold: 3,
    datasets: SECTORS.map(([slug]) => `cbp_${slug}_share_state`), settings: { top_n: 10, axis: "fixed" }, confirmed: false },
];

// The datasets whose U.S. map is never handed the Alaska and Hawaii insets (CC1 12-23): every county business (cbp_) set and three state sets, which the engine refuses with them on (no
// values for Alaska or Hawaii), county permits (over 1990 to 2024 a sheet check fails) and the 1990s county population (CC1 18:17: it fails with them on). Take one off only when ENGINE posts a sheet that passes with the insets on.
const INSETS_OFF_IDS: readonly string[] = ["bps_county_permits", "easterlin_state_income_index", "redistricting_2026", "fdic_zero_branch_counties", "county_population_1990s"];
export const insetsOffFor = (datasetId: string): boolean => datasetId.startsWith("cbp_") || INSETS_OFF_IDS.includes(datasetId);
/** The first year the map template draws a dataset from, when it is later than the data's own (null: the data's own). */
export function mapStartOf(datasetId: string): string | null {
  return TEMPLATES.find((t) => t.id === "map")?.years?.[datasetId]?.start ?? null;
}
/** Words for a dataset whose map has its own defaults ("" for every other dataset). */
export function mapDefaultsWords(datasetId: string): string {
  const from = mapStartOf(datasetId);
  if (from) return `As a map, Ryagram's own template starts in ${from.slice(0, 4)}${insetsOffFor(datasetId) ? " and leaves the Alaska and Hawaii insets off" : ""}.`;
  return insetsOffFor(datasetId) ? "As a map, the Alaska and Hawaii insets stay off for this data." : "";
}

export const UNMEASURED_WORDS =
  "A paired or panel view needs keyframes_per_year: how many pictures a year it draws, measured for this film. That takes minutes of drawing and cannot be chosen here, so use a line view (it works for every dataset; a map or bars only where dataset_info says the engine draws them).";

// The worker's v1 render views; a story may use any of them on any catalog dataset.
export const RENDER_VIEWS = ["map", "bars", "line", "paired", "panel"];

function charClass(ranges: [number, number][]): RegExp {
  return new RegExp("[" + ranges.map(([a, b]) => String.fromCharCode(a) + "-" + String.fromCharCode(b)).join("") + "]", "g");
}
// What the schema refuses in text drawn on a frame: control and invisible characters.
const INVISIBLE = charClass([[0x00, 0x1f], [0x7f, 0x9f], [0xad, 0xad], [0x200b, 0x200f], [0x202a, 0x202e],
                             [0x2060, 0x206f], [0xfeff, 0xfeff], [0xfff9, 0xfffb]]);
const COMBINING = charClass([[0x0300, 0x036f]]);

export function cleanText(text: unknown, max: number): string {
  return String(text ?? "").replace(INVISIBLE, " ").replace(/\s+/g, " ").trim().slice(0, max);
}

// Story "name": ^[A-Za-z0-9][A-Za-z0-9-]{0,63}$
export function slug(text: unknown): string {
  const s = String(text ?? "").normalize("NFKD").replace(COMBINING, "")
    .replace(/[^A-Za-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 64).replace(/-+$/, "");
  return s || "ryagram-story";
}

export function build(templateId: string, datasetId: string, headline: unknown) {
  const t = TEMPLATES.find((x) => x.id === templateId);
  if (!t) throw new Error("Unknown template.");
  if (!t.datasets.includes(datasetId)) throw new Error("That dataset isn’t offered for this template.");
  const d = DATASETS[datasetId];
  const title = cleanText(headline, 160) || cleanText((t as { headline?: string }).headline, 160) || cleanText(d.headline, 160)
    || cleanText(d.label, 160);
  const w = ((t as { years?: Record<string, { start?: string; end?: string }> }).years || {})[datasetId] || {};
  const render: Record<string, unknown> = { kind: "render", id: "main", dataset: datasetId, view: t.view, start: w.start || d.start, end: w.end || d.end,
                                            transition: { kind: "crossfade", seconds: 0.6 } };
  if (t.settings) render.settings = { ...t.settings };
  const extra = t as { hold?: number; style?: Record<string, unknown> };
  if (extra.hold) render.hold_seconds = extra.hold;
  const style = { ...(d.style || {}), ...(extra.style || {}) };
  return {
    schema: 1,
    name: slug(title),
    engine: "sequence",
    notes: cleanText(`Started from the ${t.label} template. Edit the headline, the years (start and end) or the view, then make a contact sheet.`, 4000),
    sequence: {
      canvas: [1920, 1080],
      fps: 30,
      theme: "dark",
      hold_seconds: 0.5,
      ...(Object.keys(style).length ? { style_overrides: JSON.parse(JSON.stringify(style)) } : {}),
      clips: [
        { kind: "title", id: "open", seconds: 3, fade: 0.4, headline: title, subhead: cleanText(d.label, 160) },
        render,
      ],
    },
  };
}
