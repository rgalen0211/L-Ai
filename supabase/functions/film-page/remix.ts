// "See this for your county?" on a published film page (GEO 12-15, assets/film-remix.js): the page needs a `remix` block next to its summary, naming the public places file
// (/film/remix/<places>.json) the visitor's county is taken from. The sample films carry it by hand; this gives it to PUBLISHED films too, from what the film is made of.
// A film gets the block only when ALL of this holds: it is made from public data (never an upload), every dataset its story draws is one that has a places file, and they all
// share the one file. Today the only places file is the county population pack (BEA population and Census county outlines), so only the county population datasets are listed;
// a dataset joins this list in the same change that adds its places file under film/remix/. Nothing in the block comes from the film's values.
const REF = /^[a-z0-9-]{1,40}$/;

/** dataset id -> the places file (without .json) that holds its counties. */
export const REMIX_PLACES: Readonly<Record<string, string>> = {
  county_population_1990s: "county-population",
  county_population_2000s: "county-population",
  county_population_2010s: "county-population",
  county_population_2020s: "county-population",
};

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
    places.add(file);
  }
  return places.size === 1 ? block([...places][0]) : null;
}

/** The block a stored summary may hand to the page: re-checked on every read, so a stored value is never trusted as it is (public data only, a known places file, nothing else). */
export function remixFromSummary(summary: unknown): Remix | null {
  const s = summary as { uploaded_data?: unknown; remix?: { version?: unknown; public?: unknown; kind?: unknown; film_ref?: unknown; places?: unknown } } | null | undefined;
  const r = s?.remix;
  if (!s || s.uploaded_data !== false || !r) return null;
  if (r.version !== 1 || r.public !== true || r.kind !== "county") return null;
  const places = r.places;
  if (typeof places !== "string" || !REF.test(places) || !Object.values(REMIX_PLACES).includes(places)) return null;
  return block(places);                                             // rebuilt from the known file name, never copied
}
