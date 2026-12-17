// "See this for your county?" on a published film page (GEO 12-15, assets/film-remix.js): the page needs a `remix` block next to its summary, naming the public places file
// (/film/remix/<places>.json) the visitor's county is taken from. The sample films carry it by hand; this gives it to PUBLISHED films too, from what the film is made of.
// A film gets the block only when ALL of this holds: it is made from public data (never an upload); every dataset its story draws is listed below with a places file; and that
// dataset's source IS the places file's source (Ryan 12-15: BEA with BEA, never Census with BEA: a county's figure from one agency is not set beside another agency's state and
// nation). Today the one places file is film/remix/county-population, built from BEA CAINC1 population (GEO's pack). The catalog's county population datasets are the Census
// Bureau's intercensal estimates, so none of them qualifies yet; a BEA county population dataset joins with one row in REMIX_DATASETS, in the change that adds it to the catalog.
const REF = /^[a-z0-9-]{1,40}$/;

export type SourceTag = "bea" | "census";
export interface RemixData {
  /** places file (without .json) -> who made its figures */
  places: Readonly<Record<string, SourceTag>>;
  /** dataset id -> the places file that holds its counties, and who made the dataset's own figures (tests/film-page-remix.test.mjs checks the tag against the catalog record) */
  datasets: Readonly<Record<string, { places: string; source: SourceTag }>>;
}

export const REMIX_DATA: RemixData = {
  places: { "county-population": "bea" },
  datasets: {
    county_population_1990s: { places: "county-population", source: "census" },
    county_population_2000s: { places: "county-population", source: "census" },
    county_population_2010s: { places: "county-population", source: "census" },
    county_population_2020s: { places: "county-population", source: "census" },
  },
};

/** What the page reads. */
export interface Remix { version: 1; public: true; kind: "county"; film_ref: string; places: string }
/** What is stored with the summary at publish: the block and the datasets it was decided from, so a later tightening of the rule applies to films already published. */
export interface StoredRemix extends Remix { from: string[] }

const block = (places: string): Remix => ({ version: 1, public: true, kind: "county", film_ref: places, places });

/** The places file a dataset may use: its own, and only when the dataset's source is the file's source. */
function placesOf(id: unknown, data: RemixData): string | null {
  if (typeof id !== "string" || !Object.hasOwn(data.datasets, id)) return null;
  const d = data.datasets[id];
  return Object.hasOwn(data.places, d.places) && data.places[d.places] === d.source ? d.places : null;
}

/** The block (with its sources of decision) for a film about to be published, from its story, or null. */
export function remixOf(story: unknown, uploaded: boolean, data: RemixData = REMIX_DATA): StoredRemix | null {
  if (uploaded) return null;
  const clips = (story as { sequence?: { clips?: unknown } } | null | undefined)?.sequence?.clips;
  if (!Array.isArray(clips)) return null;
  const places = new Set<string>();
  const from = new Set<string>();
  for (const c of clips) {
    if (!c || typeof c !== "object" || (c as { kind?: unknown }).kind !== "render") continue;
    const id = (c as { dataset?: unknown }).dataset;
    const file = placesOf(id, data);
    if (!file) return null;                                         // one clip from a dataset with no matching places file: the whole film has no county remix
    places.add(file); from.add(id as string);
  }
  return places.size === 1 ? { ...block([...places][0]), from: [...from].sort() } : null;
}

/** The block a stored summary may hand to the page: re-checked on every read with today's rule (public data only, every dataset it was decided from still matches the one places file), and rebuilt
 *  from the known file name, so a stored value is never trusted as it is. */
export function remixFromSummary(summary: unknown, data: RemixData = REMIX_DATA): Remix | null {
  const s = summary as { uploaded_data?: unknown; remix?: { version?: unknown; public?: unknown; kind?: unknown; places?: unknown; from?: unknown } } | null | undefined;
  const r = s?.remix;
  if (!s || s.uploaded_data !== false || !r) return null;
  if (r.version !== 1 || r.public !== true || r.kind !== "county") return null;
  const places = r.places;
  if (typeof places !== "string" || !REF.test(places) || !Object.hasOwn(data.places, places)) return null;
  if (!Array.isArray(r.from) || r.from.length === 0) return null;
  for (const id of r.from) if (placesOf(id, data) !== places) return null;
  return block(places);                                             // rebuilt from the known file name, never copied
}
