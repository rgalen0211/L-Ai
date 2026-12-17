// "See this for your county?" on a published film page (GEO 12-15, assets/film-remix.js): the page needs a `remix` block next to its summary, naming the public places file
// (/film/remix/<places>.json) the visitor's county is taken from. The sample films carry it by hand; this gives it to PUBLISHED films too, from what the film is made of.
// A film gets the block only when ALL of this holds: it is made from public data (never an upload), every dataset its story draws has a places file, they all share the one file, AND
// each dataset's source is the same as the places file's source (BEA with BEA, Ryan 12-15): a Census intercensal film is never compared with BEA numbers in one answer.
// Today the only places file is the county pack (BEA population, Census outlines; film/remix/county-population.json says so in source_line), so its source is BEA and the one
// dataset that qualifies is BEA's county income index. The Census county population datasets use the same counties and are listed WITH their source so the refusal is the rule's, not an omission.
// A dataset joins in the change that adds its places file under film/remix/. Nothing in the block comes from the film's values.
const REF = /^[a-z0-9-]{1,40}$/;

export type Source = "bea" | "census";

/** dataset id -> the places file (without .json) that holds its counties. */
export const REMIX_PLACES: Readonly<Record<string, string>> = {
  bea_cainc1_county_income_index: "county-population",
  county_population_1990s: "county-population",
  county_population_2000s: "county-population",
  county_population_2010s: "county-population",
  county_population_2020s: "county-population",
};

/** dataset id -> who publishes its numbers (tests/film-page-remix.test.mjs checks this against supabase/catalog_sources_seed.sql). */
export const DATASET_SOURCE: Readonly<Record<string, Source>> = {
  bea_cainc1_county_income_index: "bea",
  county_population_1990s: "census",
  county_population_2000s: "census",
  county_population_2010s: "census",
  county_population_2020s: "census",
};

/** places file -> who publishes the numbers in it (checked against that file's source_line). */
export const PLACES_SOURCE: Readonly<Record<string, Source>> = { "county-population": "bea" };

/** The source stamped on a stored summary beside its block: what the places file's data is. A summary without it (published before the source rule) gets no block on read. */
export const remixSourceOf = (r: Remix): Source => PLACES_SOURCE[r.places];

export interface Remix { version: 1; public: true; kind: "county"; film_ref: string; places: string }

const block = (places: string): Remix => ({ version: 1, public: true, kind: "county", film_ref: places, places });

/** The block for a film about to be published, from its story (or null). */
export function remixOf(story: unknown, uploaded: boolean): Remix | null {
  if (uploaded) return null;
  const clips = (story as { sequence?: { clips?: unknown } } | null | undefined)?.sequence?.clips;
  if (!Array.isArray(clips)) return null;
  const places = new Set<string>();
  for (const c of clips) {
    if (!c || typeof c !== "object" || (c as { kind?: unknown }).kind !== "render") continue;
    const id = (c as { dataset?: unknown }).dataset;
    const file = typeof id === "string" && Object.hasOwn(REMIX_PLACES, id) ? REMIX_PLACES[id] : null;
    if (!file) return null;                                         // one clip from a dataset with no places file: the whole film has no county remix
    if (!Object.hasOwn(DATASET_SOURCE, id as string) || !Object.hasOwn(PLACES_SOURCE, file) || DATASET_SOURCE[id as string] !== PLACES_SOURCE[file]) return null;   // another source than the places file's: never mixed in one comparison
    places.add(file);
  }
  return places.size === 1 ? block([...places][0]) : null;
}

/** The block a stored summary may hand to the page: re-checked on every read, so a stored value is never trusted as it is (public data only, a known places file, nothing else). */
export function remixFromSummary(summary: unknown): Remix | null {
  const s = summary as { uploaded_data?: unknown; remix_source?: unknown; remix?: { version?: unknown; public?: unknown; kind?: unknown; film_ref?: unknown; places?: unknown } } | null | undefined;
  const r = s?.remix;
  if (!s || s.uploaded_data !== false || !r) return null;
  if (r.version !== 1 || r.public !== true || r.kind !== "county") return null;
  const places = r.places;
  if (typeof places !== "string" || !REF.test(places) || !Object.values(REMIX_PLACES).includes(places)) return null;
  if (!Object.hasOwn(PLACES_SOURCE, places) || s.remix_source !== PLACES_SOURCE[places]) return null;   // a block stored before the source rule, or with another source: dropped
  return block(places);                                             // rebuilt from the known file name, never copied
}
