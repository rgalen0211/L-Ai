// "READ THE ROOM" (NEXT-CONNECT 153; Ryan 22:37): Ryagram's guidance for how a connected AI gets started with a person. A PURE function: no database, no network, nothing stored.
// The AI passes what the person has ALREADY told it; the answer is the ONE next step. Rules (Ryan):
//   1. First the basic question: what are you making? A data film, a compilation, or a department that is "coming soon" (said plainly).
//   2. Then the questions that fit the kind. A data film: the scale and the place, what to look at, the years, which picture. ONLY what the engine draws today is offered; the 3D interactive globe
//      (and a city or whole-country picture) is named as coming soon, never promised. A compilation: the Windows desktop app, folder NAMES, a phrase. (A song is not offered: song films are made elsewhere, never through this connection.)
//   3. NEVER ask what the person already said: a field that is known is never asked for again. The one exception is a "not drawn" answer (a globe, a city map): the person is asked to pick again, and the
//      answer says so (reask: true).
// Free text the AI passes (place, dataset, years) is never echoed back: the answer holds fixed sentences only.

import { COMMUNITY_ASK, COMMUNITY_WORDS, communitySay } from "./community_words.ts";
import { BUILT_IN_CONNECTOR, doneSentence, notReadySentence, recommendFromExtent, recommendSentence, viewLabel, type Extent, type ViewId } from "../_shared/view_recommend.ts";
import { BLOCKED_VIEWS } from "../_shared/blocked_views.ts";
import { DATASETS, mapStartOf, slug, TEMPLATES } from "../_shared/templates.ts";
import datasetInfo from "../_shared/dataset_info.ts";
import { checkExtent, clipFieldProblems, datasetFields, dotSupport, fieldsSummary, NOT_ON_WORKER_YET, stateCodeOf, stateName, viewChoices, viewSupport, VIEW_FIELDS_ON_WORKER, type View, type ViewChoice } from "./view_fields.ts";

export const KINDS = ["data_film", "compilation", "series_short", "department", "community_post"] as const;
export const SCALES = ["city", "county", "state", "country", "world"] as const;
export const PICTURES = ["county_map", "state_map", "prism_map", "line", "bars", "paired", "globe"] as const;
export const CHOSE = ["phrase"] as const;
/** The series templates and card looks (the same words as set_series_short_request in tools.ts; tests pin the two lists together). */
export const SERIES = ["cooking", "history", "history-counter", "word-counter", "amv"] as const;
/** AUTOPILOT's own title looks (ryagram/local/title_cards.py THEMES): no more and no fewer. */
export const TITLE_LOOKS = ["sunny", "history", "cooking", "counter", "science", "plain"] as const;
export const LOOK_FOR = ["phrase", "signature"] as const;
/** What can unify a word counter's clips (AUTOPILOT 4b16d850): one year, one term, one campaign, one kind of event, one kind of event in one year, a date range of at most a year, a speed run (speedrun:60, a time limit: AUTOPILOT 9013ac48), or "open" (show what the library supports). */
export const CONTAINER_KINDS = ["year", "term", "campaign", "events", "events_year", "dates", "speedrun", "open"] as const;

export type Kind = (typeof KINDS)[number];
export type Scale = (typeof SCALES)[number];
export type Picture = (typeof PICTURES)[number];

export interface Known {
  kind?: Kind; scale?: Scale; place?: string; dataset?: string; years?: string; picture?: Picture;
  have_app?: boolean; folders_named?: boolean; chose?: string; department?: string;
  // a series Short or an AMV (CONNECT 12-13): every field is a choice, a yes or no, or a "given" flag: what the person typed is never passed here and never echoed
  template?: (typeof SERIES)[number]; topic_named?: boolean; speakers_named?: boolean; dates_chosen?: boolean; look_for?: (typeof LOOK_FOR)[number]; container_kind?: (typeof CONTAINER_KINDS)[number]; context_tail?: boolean;
  music_named?: boolean; cut_to_beat?: boolean; title_card?: boolean; title_look?: (typeof TITLE_LOOKS)[number]; hook_caption?: boolean; hook_named?: boolean;
  // ENGINE's story fields for the view (12-14): the one state to show (its two-letter postal code), the N of "1 dot = N", the place level (state, county or city). Never guessed: only what the person asked for.
  state?: string; dot_value?: number; level?: string;
}

/** A view the person can see offered: the picture id and the plain words for it. */
export interface ViewOption { view: Picture; label: string }
/** The recommendation a step carries (Ryan 12-09): a suggestion from the data, never a forced choice. */
export interface Recommended { view: Picture; label: string; why: string; wanted_view: ViewId; coming_soon: boolean; checked: boolean; view_id: ViewId; engine_says?: string }

export interface Step {
  step: string;                         // an id, for the AI and for tests
  asking: string | null;                // the one field this step asks about, or null when it asks nothing
  reask?: boolean;                      // true only when the field was known but cannot be drawn (the person is asked to pick again)
  ask: string | null;                   // the one question to put to the person, in plain words
  options: string[];                    // what to offer (only what exists today)
  say: string | null;                   // a plain statement to make to the person first (coming soon, not drawn)
  then: string;                         // what the AI does next (tool names), once the person has answered
  kind: Kind | null;                    // the kind as far as it is known (given or inferred)
  known: string[];                      // the fields this answer treats as already answered
  recommended?: Recommended;            // the picture steps only: the view Ryagram suggests from what is known (the person may choose any other)
  others?: ViewOption[];                // the other views that are also available
  soon?: string[];                      // what is coming soon (never offered)
  chosen?: ViewOption & { recommended: boolean }; // the last step only: the view the person chose, and whether it is the recommended one
  clip?: { view: string; settings?: Record<string, unknown> };   // the last step only, when the dataset is known: the render clip's view and settings for the picture the person chose (ENGINE's story fields)
  extras?: string[];                    // the last step only: what the AI still has to know (the one-state clip needs the dataset's id)
  plan?: string;                        // a catalog dataset: the data, years and area that will be used, to tell the person before they choose
  story?: Record<string, unknown>;      // a catalog dataset: a story that set_story accepts as it is (at the picture step, for the recommended view)
}

const PICTURE_WORDS: Record<string, string> = {
  county_map: "a county map", state_map: "a state map", prism_map: "the living 3D prism map", line: "a line chart", bars: "a ranked bar race", paired: "a map and a bar race side by side", globe: "the 3D interactive globe",
};
const SCALE_PICTURES: Record<string, Picture[]> = {
  county: ["county_map", "prism_map", "line", "bars"],
  state: ["state_map", "prism_map", "line", "bars", "paired"],
};
const APP_OPTIONS = ["yes, I have it on Windows", "yes, I have it on a Mac", "no, I don't have it yet"];
const NOT_DRAWN_SCALE = "Ryagram draws state and county pictures today. A city picture and a whole-country or world picture are not drawn yet.";
const GLOBE = "It is coming soon and is not available yet, so do not promise it or a date.";
// Ryan walked a real ChatGPT chat on 11-20 (median age by state) and met the CATALOG-ONLY GAP: the subject was not one of the datasets Ryagram draws, and nothing told the AI what to say. These words are that answer.
// They are true whether or not the connector offers submit_prepared_data (Q634): they name it only as "if it is among your tools". tests/connect-catalog-gap.test.mjs pins them to the real catalog.
export const CATALOG_SAYS = "Ryagram draws only the datasets in the catalog that get_story_schema lists: today obesity and fast food by state, residential building permits by county, state unemployment, and the share of private-sector jobs in each industry by state.";
export const NO_MATCH = "If none of them fits the subject the person named, or the years they asked for, tell them so plainly and name the closest catalog subjects; never swap in a different dataset without saying so, never invent a dataset id, and do not build a film that is not the one they asked for. "
  + "If submit_prepared_data is among your tools, a table of their own subject can be handed over with it for them to look at and accept in the Ryagram app; if it is not, say that this subject cannot be made through this connection yet.";

// ---------------------------------------------------------------------------------------------- the recommended view (Ryan 12-09)
// A person may put their data on ANY view Ryagram draws; Ryagram only RECOMMENDS one from the data (data for Ohio alone: the Ohio county map), names the others as available, and never forces a choice.
// recommendView is PURE. The place is free text, so it is only READ against the fixed list of state names below; no word the AI passed is ever echoed (the state named in a sentence comes from this list).
// This text is NOT an answer line of the places-question tools: tools.ts keeps its own claim-word check for those, and nothing here is passed through it (tests/connect-view-recommend.test.mjs proves both).
const US_PLACES = ["Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado", "Connecticut", "Delaware", "District of Columbia", "Florida", "Georgia", "Hawaii", "Idaho", "Illinois", "Indiana", "Iowa", "Kansas", "Kentucky",
  "Louisiana", "Maine", "Maryland", "Massachusetts", "Michigan", "Minnesota", "Mississippi", "Missouri", "Montana", "Nebraska", "Nevada", "New Hampshire", "New Jersey", "New Mexico", "New York", "North Carolina", "North Dakota",
  "Ohio", "Oklahoma", "Oregon", "Pennsylvania", "Rhode Island", "South Carolina", "South Dakota", "Tennessee", "Texas", "Utah", "Vermont", "Virginia", "Washington", "West Virginia", "Wisconsin", "Wyoming"];
const PLACE_PATTERNS: [string, RegExp][] = [...US_PLACES].sort((a, b) => b.length - a.length).map((n) => [n, new RegExp(`\\b${n.toLowerCase().replace(/ /g, "\\s+")}\\b`, "g")]);
const DC_WORDS = /\bwashington\s*,?\s*d\.?\s?c\b\.?|\bdistrict\s+of\s+columbia\b/g;
// a county that is named like a state (Washington County) is a county, not a second state
const STATE_NAMED_COUNTY = new RegExp("\\b(" + [...US_PLACES].sort((a, b) => b.length - a.length).map((n) => n.toLowerCase().replace(/ /g, "\\s+")).join("|") + ")\\s+county\\b", "g");
const ALL_WORDS =/\b(all|every|each|nationwide|national|entire|whole|country)\b|\b(the\s+)?(us|u\.s\.|usa|united\s+states|america)\b/;
const FILLER_WORDS = /\b(the|of|in|and|or|plus|all|only|just|for|from|state|states|counties|county|my|data)\b/g;
const NOT_WORDS =/\b(except|excluding|without|besides|other\s+than|not)\b/;
export type PlaceKind = "none" | "one" | "several" | "all" | "other";
export interface PlaceRead { kind: PlaceKind; states: string[] }

/** What a place the person named amounts to: one state, several states, everywhere, something else (a county, a town), or nothing said. Never a guess: "except" or "not" makes it "other". */
export function readPlace(place: string | undefined): PlaceRead {
  const text = typeof place === "string" ? place.toLowerCase().trim() : "";
  if (!text) return { kind: "none", states: [] };
  if (NOT_WORDS.test(text)) return { kind: "other", states: [] };
  const found: string[] = [];
  let rest = ` ${text} `;
  rest = rest.replace(STATE_NAMED_COUNTY, " ");
  const noDc = rest.replace(DC_WORDS, " ");
  if (noDc !== rest) found.push("District of Columbia");
  rest = noDc;
  for (const [name, re] of PLACE_PATTERNS) {
    re.lastIndex = 0;
    if (re.test(rest)) { re.lastIndex = 0; found.push(name); rest = rest.replace(re, " "); }
  }
  const states = [...new Set(found)];
  // a state name only counts when the phrase is nothing but state names and plain joining words: "Kansas City", "Missouri River", "Georgia (country)" and "New York City" lie inside or beside a state (or are another place), so they read as something else
  if (states.length > 0 && rest.replace(FILLER_WORDS, " ").replace(/[^a-z]/g, "").length > 0) return { kind: "other", states: [] };
  if (states.length === 1) return { kind: "one", states };
  if (states.length > 1) return { kind: "several", states };
  if (ALL_WORDS.test(text)) return { kind: "all", states: [] };
  return { kind: "other", states: [] };
}

const SOON = ["the 3D interactive globe"];
const GLOBE_LABEL = "the 3D interactive globe";
// what a picture needs from the dataset's list of usable views (line needs nothing: it works for every dataset)
const NEEDS: Record<Picture, string[]> = { county_map: ["map"], state_map: ["map"], prism_map: ["living"], line: [], bars: ["bars"], paired: ["paired"], globe: ["globe"] };
const DRAWN_NOW: Picture[] = ["county_map", "state_map", "prism_map", "line", "bars", "paired"];
const NOT_DRAWN_LABEL: Record<string, string> = { city: "a city map", country: "a country map", world: "the world map" };

/** The views a dataset may be drawn as in a story: line always, then the engine's list minus the pairs ENGINE's list says fail. A map AND bars together make the paired view unless that pair is blocked. */
export function allowedViews(engineViews: readonly string[], blocked: readonly string[] = []): string[] {
  const bad = new Set(blocked);
  const out = ["line"];
  for (const v of engineViews) if (!bad.has(v) && !out.includes(v)) out.push(v);
  if (out.includes("map") && out.includes("bars") && !bad.has("paired") && !out.includes("paired")) out.push("paired");
  return out;
}

/** What the data covers, as far as the person has said: the input of the shared recommender (supabase/functions/_shared/view_recommend.ts). */
export function extentOf(known: Pick<Known, "scale" | "place"> & { state?: string }): Extent {
  const pl = readPlace(known.place);
  // a state the person asked for in the engine's own field (two-letter postal code) is the one state, whatever their place words say
  const asked = known.state !== undefined ? checkExtent({ state: known.state }) : null;
  if (asked && asked.ok && (known.scale === "county" || known.scale === "state")) return { kind: "one_state", state: stateName(asked.value.state) };
  const s = known.scale;
  if (s === "world") return { kind: "countries" };
  if (s === undefined) return { kind: "none" };
  if (s === "city") return { kind: "unspecified", unit: "city" };
  if (pl.kind === "one") return { kind: "one_state", state: pl.states[0] };
  if (pl.kind === "several" || pl.kind === "all") return { kind: "states" };
  return { kind: "unspecified", unit: s };
}

export interface Recommendation {
  view: Picture;            // the picture id that is recommended (always one the engine draws today and the dataset allows)
  label: string;            // the view in GAMES' words: "the Ohio map", "the U.S. map", "a line chart"
  why: string;              // the reason, from the data's extent only
  others: Picture[];        // the other views available now
  soon: string[];           // coming soon (never recommended, never offered)
  wanted: ViewId;           // the view the shared rule asked for (it may be coming soon)
  comingSoon: boolean;      // the wanted view is not built yet, so the closest drawn view is recommended
  checked: boolean;         // the dataset's own list of views was used
  viewId: ViewId;           // the shared recommender's id for the recommended view (state_map, us_map, line, ...)
  engineSays?: string;      // ENGINE's own sentence when the engine answered no to the view the rule wanted (so the person hears why that view is not the one)
}

/** The one view Ryagram recommends from what is known, with the others that are also available. datasetViews is the dataset's allow-list (allowedViews), or undefined when the dataset is not known yet.
 *  The rules are the shared table in _shared/view_recommend.ts (one state: its map; several states: the U.S. map; no place: a line chart; a view not built is never recommended). */
/** ENGINE's block list says ONE STATE of this dataset's map fails (the token map_state) while its U.S. map passes: the one-state map is then never recommended. */
const oneStateBlocked = (datasetId?: string): boolean => datasetId !== undefined && (BLOCKED_VIEWS[datasetId] ?? []).includes("map_state");

export function recommendView(known: Pick<Known, "scale" | "place"> & { state?: string }, datasetViews?: readonly string[], choices?: readonly ViewChoice[] | null, noOneState = false): Recommendation {
  const ok = (p: Picture): boolean => !datasetViews || NEEDS[p].every((n) => datasetViews.includes(n));
  let usable: ViewId[] | undefined = datasetViews ? (["line", ...(datasetViews.includes("map") ? ["state_map", "us_map"] : [])] as ViewId[]) : undefined;
  // ENGINE's own answers for this dataset (view_fields.ts): a view the engine says no to is not usable, whatever the dataset's list of views says
  if (choices) {
    const engineOk = new Set<ViewId>((Object.entries(ENGINE_VIEW_OF) as [ViewId, View][]).filter(([, v]) => choices.find((c) => c.view === v)?.ok === true).map(([id]) => id));
    usable = (usable ?? (["line", "state_map", "us_map"] as ViewId[])).filter((v) => engineOk.has(v) || v === "line");
  }
  if (noOneState) usable = (usable ?? (["line", "state_map", "us_map"] as ViewId[])).filter((v) => v !== "state_map");
  const r = recommendFromExtent(extentOf(known), BUILT_IN_CONNECTOR, usable);
  // the maps are drawn at the scale the film is at: county and city at the county level, state and country at the state level
  const mapPicture: Picture = known.scale === "state" || known.scale === "country" ? "state_map" : "county_map";
  const view: Picture = r.view === "line" ? "line" : mapPicture;
  const ex = extentOf(known);
  // US maps cannot draw data for countries, the world or ocean tracks: such a view is not listed for that data at all
  const usMapsDraw = ex.kind !== "countries" && ex.kind !== "tracks" && !(ex.kind === "unspecified" && ex.unit === "country");
  const base: Picture[] = (known.scale === "county" ? SCALE_PICTURES.county : known.scale === "state" ? SCALE_PICTURES.state : DRAWN_NOW).filter((p) => usMapsDraw || p === "line" || p === "bars");
  const wantedEngine = ENGINE_VIEW_OF[r.wanted];
  const refused = choices && wantedEngine ? choices.find((c) => c.view === wantedEngine && !c.ok) : undefined;
  return { view, label: viewLabel(r.view, r.state), why: r.why, others: base.filter((p) => p !== view && buildable(p) && ok(p)), soon: [...SOON], wanted: r.wanted, comingSoon: r.comingSoon, checked: datasetViews !== undefined || !!choices, viewId: r.view,
    ...(refused && r.view !== r.wanted ? { engineSays: refused.why } : {}) };
}

/** The view of ENGINE's five that each of the shared recommender's view ids is (a city map has no engine view). */
export const ENGINE_VIEW_OF: Partial<Record<ViewId, View>> = { state_map: "state", us_map: "us", world_map: "world", globe: "globe", line: "lines" };

/** The views available now, in words: the recommended one and the others. */
const nowWords = (r: Recommendation): string[] => [r.view, ...r.others].map((p) => PICTURE_WORDS[p]);
const recommendedOf = (r: Recommendation): Recommended => ({ view: r.view, label: r.label, why: r.why, wanted_view: r.wanted, coming_soon: r.comingSoon, checked: r.checked, view_id: r.viewId, ...(r.engineSays ? { engine_says: r.engineSays } : {}) });
const optionsOf = (r: Recommendation): ViewOption[] => r.others.map((p) => ({ view: p, label: PICTURE_WORDS[p] }));
/** The sentence the AI tells the person (GAMES row C1). */
export const recommendLine = (r: Recommendation): string => recommendSentence(r.label, r.why, r.others.map((p) => PICTURE_WORDS[p]));

/** The scale a catalog dataset's own map areas are at: counties, states, or none. */
export function scaleOfGeography(noun: string, label: string): "county" | "state" | null {
  if (/^count(y|ies)$/i.test(noun)) return "county";
  if (/^states?$/i.test(noun) || /\bUS state\b/i.test(label)) return "state";
  return null;
}

/** The picture a story view amounts to, given the scale of the dataset's map areas (a story's "map" is a county map or a state map by the dataset). */
export function pictureOfStoryView(view: string, scale: "county" | "state" | null): { picture: Picture | null; label: string } {
  if (view === "map") return scale === "county" ? { picture: "county_map", label: PICTURE_WORDS.county_map } : scale === "state" ? { picture: "state_map", label: PICTURE_WORDS.state_map } : { picture: null, label: "a map" };
  if (view === "line" || view === "bars" || view === "paired") return { picture: view, label: PICTURE_WORDS[view] };
  return { picture: null, label: view === "panel" ? "a panel view" : "the view you chose" };
}

export function inferKind(k: Known): Kind | null {
  if (k.kind) return k.kind;
  if (k.department !== undefined) return "department";
  if (k.template !== undefined || k.topic_named !== undefined || k.speakers_named !== undefined || k.dates_chosen !== undefined || k.look_for !== undefined || k.container_kind !== undefined || k.context_tail !== undefined || k.music_named !== undefined
    || k.cut_to_beat !== undefined || k.title_card !== undefined || k.title_look !== undefined || k.hook_caption !== undefined || k.hook_named !== undefined) return "series_short";
  if (k.chose !== undefined || k.folders_named !== undefined) return "compilation";
  if (k.scale !== undefined || k.place !== undefined || k.dataset !== undefined || k.years !== undefined || k.picture !== undefined || k.state !== undefined || k.dot_value !== undefined || k.level !== undefined) return "data_film";
  return null;
}

const present = (k: Known): string[] => (Object.entries(k) as [string, unknown][]).filter(([, v]) => v !== undefined && v !== null && v !== "").map(([f]) => f);

// ---------------------------------------------------------------------------------------------- ENGINE's story fields (12-14): one state, 1 dot = N, place level
/** The story view a picture is drawn as. */
const STORY_VIEW_OF: Record<Picture, string> = { county_map: "map", state_map: "map", prism_map: "map", line: "line", bars: "bars", paired: "paired", globe: "globe" };

/** The one state the person means, as a postal code: the state field when it is a state, else the one state their place names (readPlace); "" when there is none. */
export function stateCodeOfKnown(k: Pick<Known, "state" | "place">): string {
  if (k.state !== undefined) { const c = checkExtent({ state: k.state }); return c.ok ? c.value.state : ""; }
  const pl = readPlace(k.place);
  return pl.kind === "one" ? stateCodeOf(pl.states[0]) : "";
}

/** The settings keys the person asked for (state is only the extent when they said it: a place that names one state is the recommender's business, below). */
function askedSettings(k: Known): Record<string, unknown> {
  const s: Record<string, unknown> = {};
  if (k.state !== undefined) s.extent = { state: k.state };
  if (k.level !== undefined) s.level = k.level;
  if (k.dot_value !== undefined) s.dot_value = k.dot_value;
  return s;
}

/** The first refusal the engine gives for what the person asked (its sentence, unchanged), as the one field to ask about again. `view` is the clip's view: a map for now, the chosen picture's at the last step. */
function fieldRefusal(k: Known, datasetId: string | undefined, view: string): { field: "state" | "level" | "dot_value"; why: string } | null {
  const asked = askedSettings(k);
  if (!Object.keys(asked).length) return null;
  const p = clipFieldProblems(datasetId ?? "", view, asked, false)[0];
  return p ? { field: p.field === "extent" ? "state" : p.field, why: p.why } : null;
}
const REFUSED_ASK: Record<string, string> = {
  state: "Which state would you like to see instead, or should it show them all? (Use the two-letter postal code, like FL.)",
  level: "Which place level would you like instead, or should it use the data's own?",
  dot_value: "What number should one dot stand for instead, or should it use colour with no dots?",
};

/** What the AI still has to know before it writes the story. Dots are not offered unasked (CONNECT 12-23): a person who wants them says so, and the engine answers then. */
function extrasFor(k: Known, datasetId: string | undefined, usesFields: boolean): string[] {
  const out: string[] = [];
  // a place that names one state, county data, and no dataset the engine can be asked about: the one-state clip needs the data's answer, so ask for it rather than guess
  if (!datasetId && k.scale === "county" && stateCodeOfKnown(k)) out.push("The engine can draw ONE state of county data (settings.extent). Pass dataset_id (from get_story_schema) so it can say whether this data can, and the clip will carry the state.");
  if (usesFields && !VIEW_FIELDS_ON_WORKER) out.push(NOT_ON_WORKER_YET);
  return out;
}

// ---------------------------------------------------------------------------------------------- what a new user is NOT asked (CONNECT 12-23, Ryan: cut every question that does not change the film)
// A topic that names one catalog dataset answers the dataset, its scale and its years; no place means the whole U.S. The person is told what will be used and may change any of it. The words are only
// READ against the fixed list below (never echoed); anything else, or a level that does not fit the data, is left to the questions.
const TOPICS: { id: string; scale: Scale; words: string[] }[] = [
  { id: "bps_county_permits", scale: "county", words: ["permits", "building permits", "residential building permits", "new building permits", "housing permits", "home building permits"] },
  { id: "bls_state_unemployment", scale: "state", words: ["unemployment", "unemployment rate", "unemployment rates", "jobless rate"] },
  { id: "state_obesity_fastfood", scale: "state", words: ["obesity", "obesity rate", "obesity rates", "adult obesity", "obesity and fast food"] },
];
/** The one catalog dataset a topic names, or undefined: an exact phrase only, so no subject is ever swapped for a different one. */
export function matchDataset(topic: string | undefined, scale?: Scale): string | undefined {
  if (typeof topic !== "string") return undefined;
  const text = topic.toLowerCase().replace(/\bu\.s\.a?\.?/g, " ").replace(/[^a-z\s]/g, " ");
  const level: Scale | undefined = /\bcount(y|ies)\b/.test(text) ? "county" : /\bstates?\b/.test(text) ? "state" : undefined;
  const bare = text.replace(/\b(the|a|an|by|of|in|for|data|county|counties|state|states|us|usa)\b/g, " ").replace(/\s+/g, " ").trim();
  const hit = TOPICS.find((t) => t.words.includes(bare));
  if (!hit || (scale !== undefined && scale !== hit.scale) || (level !== undefined && level !== hit.scale)) return undefined;
  return hit.id;
}

/** A view offered to a person must be one the story can carry: there is no prism setting (the county map is what would be drawn), and a paired film needs a measured number this connection cannot give. */
const buildable = (p: Picture): boolean => p !== "prism_map" && p !== "paired";

/** The years a story of this dataset starts from: the dataset's own, or the window a template measured for that view (the county permits MAP passes the checks from 2002). */
function yearsWindow(datasetId: string, view: string): { start: string; end: string; floor: string | null } {
  const d = DATASETS[datasetId];
  const t = TEMPLATES.find((x) => x.view === view && x.datasets.includes(datasetId)) as { years?: Record<string, { start?: string; end?: string }> } | undefined;
  const w = t?.years?.[datasetId] ?? {};
  return { start: w.start ?? d.start, end: w.end ?? d.end, floor: w.start ?? null };
}

/** "2019", "2010 to 2020", "between 2010 and 2020", "since 2010", "all years": the first and last year (null: the data's own), or null when the words are anything else. */
export function parseYears(words: string): { from: number | null; to: number | null } | null {
  const t = words.trim().toLowerCase().replace(/[\u2013\u2014]/g, "-").replace(/\.$/, "");
  if (/^(all|all years|all of them|all available years|every year|everything)$/.test(t)) return { from: null, to: null };
  const y = "((?:19|20)[0-9]{2})";
  let m = t.match(new RegExp(`^${y}$`));
  if (m) return { from: Number(m[1]), to: Number(m[1]) };
  m = t.match(new RegExp(`^(?:from )?${y} ?(?:to|-|through) ?${y}$`)) ?? t.match(new RegExp(`^between ${y} and ${y}$`));
  if (m) return Number(m[1]) <= Number(m[2]) ? { from: Number(m[1]), to: Number(m[2]) } : null;
  m = t.match(new RegExp(`^(?:since|from) ${y}$`)) ?? t.match(new RegExp(`^${y} ?(?:to|-) ?(?:now|today|present)$`));
  return m ? { from: Number(m[1]), to: null } : null;
}

const RECORD_PERIODS = new Map((datasetInfo as { datasets: { id: string; periods: { from: string; to: string | null } }[] }).datasets.map((d) => [d.id, d.periods]));
/** The years the DATA has, from the engine's record (what dataset_info shows), not the catalog's default window. A series that is still going ("to": null) is taken to the last full year. */
export function dataYears(datasetId: string, now: Date = new Date()): { from: number; to: number; open: boolean; words: string } {
  const p = RECORD_PERIODS.get(datasetId), d = DATASETS[datasetId];
  const open = p !== undefined && p.to === null;
  const from = Number((p?.from ?? d.start).slice(0, 4));
  const to = open ? now.getUTCFullYear() - 1 : Number((p?.to ?? d.end).slice(0, 4));
  return { from, to, open, words: open ? `${from} onward, and ${to} is the last full year` : `${from} to ${to}` };
}

const spanWords = (a: number | string, b: number | string): string => (String(a) === String(b) ? String(a) : `${a} to ${b}`);
/** outside "data": nothing asked for is in the data. outside "map": all of it is before the map's own start. Either way no story is handed over. */
export interface FilmPlan { start: string; end: string; years: string; note: string; outside?: "data" | "map"; wanted?: string }
/** The start and end a story of this dataset and view will carry, and the words that say them. */
export function filmYears(datasetId: string, view: string, asked: string | undefined, now: Date = new Date()): FilmPlan {
  const w = yearsWindow(datasetId, view);
  const monthly = DATASETS[datasetId].start.includes("-");
  let { start, end } = w;
  let note = "";
  let outside: FilmPlan["outside"];
  let wanted: string | undefined;
  const p = asked === undefined ? null : parseYears(asked);
  if (p) {
    const has = dataYears(datasetId, now);
    const first = p.from ?? has.from, last = p.to ?? has.to;
    const lo = Math.max(first, has.from), hi = Math.min(last, has.to);
    const said = p.to === null && p.from !== null ? `${first} onward` : spanWords(first, last);
    if (lo > hi) {
      outside = "data"; note = ` This data covers ${has.words}, so there is nothing to build for ${said}.`;
    } else {
      if (lo !== first || hi !== last) note = ` You asked for ${said}; this data covers ${has.words}.`;
      const from = monthly ? `${lo}-01` : String(lo), to = monthly ? `${hi}-12` : String(hi);
      if (w.floor !== null && to < w.floor) {
        outside = "map"; wanted = spanWords(lo, hi); note += ` This map passes Ryagram's checks only from ${w.floor.slice(0, 4)}, so it cannot show those earlier years; a line chart can.`;
      } else {
        start = w.floor !== null && from < w.floor ? w.floor : from; end = to;
        if (start !== from) note += ` This map passes Ryagram's checks from ${w.floor!.slice(0, 4)}, so it starts there.`;
      }
    }
  }
  return { start, end, years: spanWords(start.slice(0, 4), end.slice(0, 4)), note, ...(outside ? { outside } : {}), ...(wanted ? { wanted } : {}) };
}

/** A story that set_story takes as it is: a title card and the one data view. */
export function storyFor(datasetId: string, clip: { view: string; settings?: Record<string, unknown> }, when: { start: string; end: string }): Record<string, unknown> {
  const d = DATASETS[datasetId];
  const headline = (d.headline ?? d.label).slice(0, 160);
  const settings = { ...(clip.view === "line" ? { line_top_n: 6 } : {}), ...(clip.settings ?? {}) };
  return { schema: 1, name: slug(headline), engine: "sequence",
    sequence: { canvas: [1920, 1080], fps: 30, theme: "dark", hold_seconds: 0.5, ...(d.style && Object.keys(d.style).length ? { style_overrides: JSON.parse(JSON.stringify(d.style)) } : {}),
      clips: [{ kind: "title", id: "open", seconds: 3, fade: 0.4, headline, subhead: d.label.slice(0, 160) },
        { kind: "render", id: "main", dataset: datasetId, view: clip.view, start: when.start, end: when.end, transition: { kind: "crossfade", seconds: 0.6 }, ...(Object.keys(settings).length ? { settings } : {}) }] } };
}

export function nextStep(input: Known, datasetViews?: readonly string[], datasetId?: string): Step {
  const k: Known = {}; for (const [f, v] of Object.entries(input) as [keyof Known, unknown][]) if (v !== undefined && v !== null && v !== "") (k as Record<string, unknown>)[f] = v;
  const kind = inferKind(k);
  const known = present(k);
  const mk = (s: Omit<Step, "kind" | "known"> & Partial<Pick<Step, "kind" | "known">>): Step => ({ kind, known, ...s });

  // ---- 1. the basic question
  if (kind === null) {
    return mk({ step: "kind", asking: "kind", ask: "What would you like to make: a data film (numbers drawn as a map or a chart over time), a compilation of clips from your own videos, a series Short or a music video (AMV) from your own videos, or something else?",
      options: ["a data film", "a compilation of clips from my own videos", "a series Short or a music video (AMV) from my own videos", "something else (some departments are coming soon)"], say: null, then: "Pass the answer back as kind, then continue with suggest_next_step." });
  }

  // ---- Community (CONNECT 12-21): a person posts there themselves; the connector gives the addresses and posts nothing
  if (kind === "community_post" || (kind === "department" && COMMUNITY_ASK.test(k.department ?? ""))) {
    return mk({ step: "community_post", asking: null, ask: null, options: [], say: communitySay(), then: COMMUNITY_WORDS.stepThen, kind: "community_post" });
  }

  // ---- a department that is not built
  if (kind === "department") {
    return mk({ step: "coming_soon", asking: null, ask: "Would you like to make a data film or a compilation of your own clips in the meantime?", options: ["a data film", "a compilation of clips from my own videos"],
      say: "That part of Ryagram is coming soon. It is not available yet, and nothing can be started in it today.", then: "If they choose, pass kind and continue with suggest_next_step. Do not invent a way to do the coming-soon thing." });
  }

  // ---- a compilation: the desktop app, folder names, a phrase
  if (kind === "compilation") {
    if (k.have_app === undefined) {
      return mk({ step: "app", asking: "have_app", ask: "A compilation is made on your own computer, from your own videos, by the Ryagram desktop app, on a Windows PC or a Mac. Do you have the app, on Windows or on a Mac?", options: APP_OPTIONS,
        say: null, then: "Pass have_app, then continue with suggest_next_step." });
    }
    if (k.have_app === false) {
      return mk({ step: "get_app", asking: null, ask: null, options: [], say: "The compilation is made in the Ryagram desktop app (Windows or Mac), on the person's own computer; their videos never leave it. The app is not open to everyone yet: if they do not already have it, tell them plainly that compilations are not available to them yet and offer a data film instead; if they will get it later, you can write down what they want so the app shows it when they open it.",
        then: "When they have the app, pass have_app: true and continue with suggest_next_step." });
    }
    if (k.folders_named === undefined) {
      return mk({ step: "folders", asking: "folders_named", ask: "Which folders of your videos should it look in? Tell me the folder NAMES as the app shows them (not where they are on your computer).", options: [],
        say: null, then: "Pass folders_named: true once you have the names, then continue with suggest_next_step." });
    }
    if (k.chose === undefined) {
      return mk({ step: "phrase", asking: "chose", ask: "Which phrase should it look for? It finds every time that phrase is said in your own videos.", options: ["a phrase: every time it is said"], say: null,
        then: "Pass chose as phrase once they have given you the phrase, then continue with suggest_next_step." });
    }
    if (k.chose !== "phrase") {
      // an old or mistaken answer (a song, or anything else) is not offered: say what is, ask again, never crash and never echo what was passed
      return mk({ step: "phrase_only", asking: "chose", reask: true, ask: "Which phrase should it look for?", options: ["a phrase: every time it is said"], say: "A compilation finds every time a phrase is said in the person's own videos. That is the only kind offered here; a song is not.",
        then: "Pass chose as phrase once they have given you the phrase, then continue with suggest_next_step." });
    }
    return mk({ step: "write_request", asking: null, ask: null, options: [], say: null,
      then: "Use set_compilation_request on their project (create_project first if there is none) with the phrase and the folder names. Tell them to open the Ryagram desktop app, where the request waits for them to check and build." });
  }

    // ---- a series Short or an AMV: the template, the desktop app (Windows or Mac), folder NAMES, then what that template needs, then the card choices. One question at a time.
  if (kind === "series_short") {
    const t = k.template;
    if (t === undefined) {
      return mk({ step: "series_template", asking: "template", ask: "Which would you like: a cooking Short, a history Short, a history counter (how many times something happened), a word counter (how often a politician says a phrase), or an AMV (a music video cut to the beat)?",
        options: ["cooking", "history", "history counter", "word counter", "AMV (a music video)"], say: null, then: "Pass template as cooking, history, history-counter, word-counter or amv, then continue with suggest_next_step." });
    }
    if (k.have_app === undefined) {
      return mk({ step: "app", asking: "have_app", ask: "This is made on your own computer, from your own videos, by the Ryagram desktop app, on a Windows PC or a Mac. Do you have the app, on Windows or on a Mac?", options: APP_OPTIONS,
        say: null, then: "Pass have_app, then continue with suggest_next_step." });
    }
    if (k.have_app === false) {
      return mk({ step: "get_app", asking: null, ask: null, options: [], say: "A series Short or an AMV is made in the Ryagram desktop app (Windows or Mac), on the person's own computer; their videos never leave it. The app is not open to everyone yet: if they do not already have it, tell them plainly that this is not available to them yet and offer a data film instead.",
        then: "When they have the app, pass have_app: true and continue with suggest_next_step." });
    }
    if (t === "amv") {
      if (k.music_named === undefined) {
        return mk({ step: "amv_music", asking: "music_named", ask: "Which folder holds the song? Tell me the folder NAME as the app shows it, and that the song is yours to use.", options: [], say: null, then: "Pass music_named: true once you have the folder name, then continue with suggest_next_step." });
      }
      if (k.folders_named === undefined) {
        return mk({ step: "folders", asking: "folders_named", ask: "Which folders of your videos should the clips come from? Tell me the folder NAMES as the app shows them (not where they are on your computer).", options: [], say: null, then: "Pass folders_named: true once you have the names, then continue with suggest_next_step." });
      }
      if (k.cut_to_beat === undefined) {
        return mk({ step: "amv_beat", asking: "cut_to_beat", ask: "Should the clips be cut to the beat of the song?", options: ["yes, cut to the beat", "no"], say: null, then: "Pass cut_to_beat as true or false, then continue with suggest_next_step." });
      }
      return mk({ step: "write_series_request", asking: null, ask: null, options: [], say: null,
        then: "Use set_series_short_request with template amv, the clip folder names and the music folder name (create_project first if there is none). Tell them to open the Ryagram desktop app, where the request waits for them to check and build; they confirm there that the song is theirs to use." });
    }
    if (t !== "word-counter" && k.folders_named === undefined) {
      return mk({ step: "folders", asking: "folders_named", ask: "Which folders of your videos or recipes should it use? Tell me the folder NAMES as the app shows them (not where they are on your computer).", options: [], say: null,
        then: "Pass folders_named: true once you have the names, then continue with suggest_next_step." });
    }
    if (t === "word-counter") {
      if (k.speakers_named === undefined) {
        return mk({ step: "wc_speakers", asking: "speakers_named", ask: "Which politician should it count? Name them as your library names their voice. You can add others, of any party, if you like.", options: [], say: "A word counter uses the person's own library, so no folders are asked. Never suggest a pairing or a party: the person picks who is counted.", then: "Pass speakers_named: true once you have the names, then continue with suggest_next_step." });
      }
      if (k.look_for === undefined) {
        return mk({ step: "wc_look_for", asking: "look_for", ask: "Which phrase should it count, or should Ryagram find the phrases this politician repeats most?", options: ["a phrase I name", "find signature phrases"], say: "Signature phrases are found for one politician at a time, and the person picks one in the app.", then: "Pass look_for as phrase or signature, then continue with suggest_next_step." });
      }
      if (k.container_kind === undefined) {
        const sig = k.look_for === "signature";
        return mk({ step: "wc_container", asking: "container_kind", ask: "What should the clips have in common? Pick ONE: a year, a term of office, a campaign, one kind of event, one kind of event in one year" + (sig ? "" : ", or a date range of at most one year") + ".",
          options: ["a year (for example 2017)", "a term of office (for example Trump's first term)", "a campaign (for example Trump 2020)", "one kind of event (for example all rallies)", "one kind of event in one year (for example rallies in 2020)", ...(sig ? [] : ["a date range of at most one year"]), "a speed run: as many as fit in under a minute, from all their footage (one politician)", "I'm not sure: show me what my library has"],
          say: "Every word counter Short has ONE container, so clips are never pooled from scattered events across years. NEVER guess or choose one for the person. Which containers work depends on what is in THEIR library, which only the Ryagram app can see: it lists the ones their library supports, with hit counts and seconds, whenever no container is named, and makes nothing until they pick. "
            + "So if they are unsure, pass container_kind open and save the request without a container; when they have picked, save it again with the container. A term or a campaign is for ONE politician (Obama, Trump or Biden). Event sets: state-of-the-union, weekly-address, rallies, troops, press-conferences, debates, inaugural. A speed run (speedrun:60) is a time limit instead: the fastest clean hits from ALL their footage, cut tight, that fit in under a minute; one politician, no dates, no context tail.",
          then: "Pass container_kind as year, term, campaign, events, events_year" + (sig ? "" : ", dates (a date range of at most one year)") + ", speedrun (a speed run: as many as fit in under a minute) or open (they want to see what their library supports), then continue with suggest_next_step." });
      }
      if (k.container_kind === "speedrun" && k.context_tail === true) {
        return mk({ step: "wc_context_tail_refused", asking: "context_tail", reask: true, ask: "A speed run is cut tight, so the context tail cannot go with it. Which would you like: the speed run, or the clips running on to the end of their sentences?", options: ["the speed run (cut tight)", "each clip runs on to the end of its sentence"],
          say: "A speed run is cut tight: leave the context tail off.", then: "Pass context_tail as false to keep the speed run, or pass container_kind as another container (year, term, campaign, events, events_year, dates or open) to keep the context tail, then continue with suggest_next_step." });
      }
      if (k.dates_chosen === undefined && k.container_kind !== "speedrun" && (k.container_kind === "dates" || (k.look_for === "signature" && k.container_kind !== "open"))) {
        return mk({ step: "wc_dates", asking: "dates_chosen", ask: k.container_kind === "dates" ? "Which two dates? Each a year, a month or a day, and at most one year apart." : "Should only some of their footage be read for the phrases? If so, which two dates (each a year, a month or a day), or all their footage?",
          options: k.container_kind === "dates" ? [] : ["between two dates", "all their footage"], say: null, then: "Pass dates_chosen: true once they have chosen (the dates, or all footage), then continue with suggest_next_step." });
      }
      if (k.context_tail === undefined && k.container_kind !== "speedrun") {
        return mk({ step: "wc_context_tail", asking: "context_tail", ask: "Should each clip run on to the end of its sentence (at most 6 seconds after the phrase), so the viewer hears what was said? It is off unless you say yes.", options: ["no, just the phrase", "yes, run on to the end of the sentence"],
          say: "SUGGEST yes only when the phrase is a generic one: every word a small word (a, the, of, we, will...) or one of make, sure, promise, promised, going, gonna, want, wanted, need, needed, let, tell, told, know, think, say, said, get, got, go, come, keep, give, take, do, done, ever, never, always, believe, hope, look (for example make sure, I promise, we will). The person decides; never turn it on for them. The clip never runs into another voice's turn.",
          then: "Pass context_tail as true or false, then continue with suggest_next_step." });
      }
    } else if (k.topic_named === undefined) {
      return mk({ step: "series_topic", asking: "topic_named", ask: "What is the Short about?", options: [], say: null, then: "Pass topic_named: true once they have told you the topic, then continue with suggest_next_step." });
    }
    if (k.title_card === undefined) {
      return mk({ step: "series_title_card", asking: "title_card", ask: "Do you want a title card at the start? A Short opens straight on its first picture or clip unless you say yes.", options: ["no title card", "yes, a title card"], say: null, then: "Pass title_card as true or false, then continue with suggest_next_step." });
    }
    if (k.title_card === true && t !== "word-counter" && k.title_look === undefined) {
      return mk({ step: "series_title_look", asking: "title_look", ask: "Which look should the title card have?", options: [...TITLE_LOOKS], say: "These are the only looks there are. Left alone, the Short uses its own look.", then: "Pass title_look as sunny, history, cooking, counter, science or plain, then continue with suggest_next_step." });
    }
    if (k.hook_caption === undefined) {
      return mk({ step: "series_hook_caption", asking: "hook_caption", ask: "Do you want the hook line shown as words over the first 2 seconds?", options: ["no hook caption", "yes, a hook caption"], say: null, then: "Pass hook_caption as true or false, then continue with suggest_next_step." });
    }
    if (k.hook_caption === true && t !== "word-counter" && k.hook_named === undefined) {
      return mk({ step: "series_hook", asking: "hook_named", ask: "What should the hook line say? One short line, at most 90 letters.", options: [], say: null, then: "Pass hook_named: true once they have given it, then continue with suggest_next_step." });
    }
    return mk({ step: "write_series_request", asking: null, ask: null, options: [], say: null,
      then: "Use set_series_short_request on their project (create_project first if there is none) with the template, the topic, the folder names and the choices they made" + (t === "word-counter" ? " (word_counter: the politician or politicians, the container if they chose one (leave it out if they were unsure: the app lists what their library supports; never guess one), date_from and date_to only for a date range of at most one year, or with signature to choose the footage read (never with a speed run, which reads all their footage); the phrase or signature; no topic and no folders; a custom hook must contain the container's words (for a speed run: under a minute); context_tail true only if they said yes, never with speedrun:60; add_narration only if they ask for a spoken line, which turns the title card on)" : "")
        + ". Tell them to open the Ryagram desktop app, where the request waits for them to check and build." + (t === "word-counter" ? " Every hit must be checked by a person in the app before the Short can be shared." : "") });
  }

  // ---- a data film: the topic first (it usually answers the scale, and a catalog dataset answers the years and the place)
  const cat = datasetId !== undefined && Object.hasOwn(DATASETS, datasetId) ? datasetId : undefined;
  // (a scale that is not drawn is said first, below: asking for a topic would only delay that answer)
  const drawnScale = k.scale === undefined || k.scale === "county" || k.scale === "state";
  if (drawnScale && k.dataset === undefined && datasetId === undefined) {
    return mk({ step: "dataset", asking: "dataset", ask: "What do you want to measure (for example building permits, unemployment, obesity, or the jobs in one industry)?", options: [], say: CATALOG_SAYS,
      then: `Pass dataset as a short name of the topic (and dataset_id once you have matched it in get_story_schema's catalog), then continue with suggest_next_step. ${NO_MATCH}` });
  }
  if (k.scale === undefined) {
    return mk({ step: "scale", asking: "scale", ask: "What place do you want to look at, and at what scale: a city, a county, a state, a country, or the world?", options: [...SCALES].map((s) => s), say: null,
      then: "Pass scale (and place if they named one), then continue with suggest_next_step." });
  }
  const choices = datasetId ? viewChoices(datasetId, { state: stateCodeOfKnown(k) || undefined }) : null;
  if (k.scale !== "county" && k.scale !== "state") {
    const rec = recommendView(k, datasetViews, choices, oneStateBlocked(datasetId));
    return mk({ step: "scale_not_drawn", asking: "scale", reask: true, ask: "Would you like to look at it by state or by county instead?", options: ["by state", "by county"], say: `${notReadySentence(NOT_DRAWN_LABEL[k.scale] ?? "that picture", nowWords(rec))} ${NOT_DRAWN_SCALE}`,
      then: "Pass scale as state or county, then continue with suggest_next_step.", recommended: recommendedOf(rec), others: optionsOf(rec), soon: rec.soon });
  }
  if (cat === undefined && k.place === undefined) {
    return mk({ step: "place", asking: "place", ask: k.scale === "county" ? "Which state or counties do you want to look at?" : "Which states do you want to look at, or all of them?", options: [], say: null,
      then: "Pass place, then continue with suggest_next_step." });
  }
  if (cat === undefined && k.years === undefined) {
    return mk({ step: "years", asking: "years", ask: "Which years do you want to cover?", options: [], say: null,
      then: "Pass years (the dataset's own years are in get_story_schema), then continue with suggest_next_step." });
  }
  // years the words do not give as a first and a last year are asked for, never guessed; so are years the data does not have (Ryan 12-23)
  const askYears = (say: string): Step => mk({ step: "years", asking: "years", reask: true, known: known.filter((x) => x !== "years"), ask: "Which first and last year do you want?", options: [], say,
    then: "Build nothing yet. Pass years as a first and a last year, like 2015 to 2020, then continue with suggest_next_step." });
  if (k.years !== undefined && parseYears(k.years) === null) {
    return askYears(`I could not read which years you mean.${cat !== undefined ? ` This data covers ${dataYears(cat).words}.` : ""}`);
  }
  if (cat !== undefined && k.years !== undefined) {
    const when = filmYears(cat, "line", k.years);
    if (when.outside === "data") return askYears(`${DATASETS[cat].label}:${when.note}`);
  }
  // no place named for a catalog dataset: the whole U.S. (never a state the person did not name). It is used for the picture and the clip and is not listed as answered
  const w: Known = cat !== undefined && k.place === undefined && k.state === undefined ? { ...k, place: "all states" } : k;
  // what the person asked for in ENGINE's three fields is checked first, in the engine's own sentences, never worded again: the first refusal is asked about again
  const early = fieldRefusal(w, datasetId, "map");
  if (early) {
    return mk({ step: `${early.field}_refused`, asking: early.field, reask: true, ask: REFUSED_ASK[early.field], options: [], say: early.why,
      then: `Tell the person that sentence as it is, then pass ${early.field} again (a different one) or leave it out, and continue with suggest_next_step.` });
  }
  const allowed = SCALE_PICTURES[k.scale];
  const rec = recommendView(w, datasetViews, choices, oneStateBlocked(datasetId));
  // offered: what a story can carry AND this data can be drawn as (the recommended view and the others)
  const offered = allowed.filter((p) => buildable(p) && (p === rec.view || rec.others.includes(p)));
  const offer = offered.map((p) => PICTURE_WORDS[p]);
  // what will be used, in one line: the data, the years and the area (catalog datasets only)
  const planFor = (view: string, clip: { settings?: Record<string, unknown> } | null): { plan: string; when: FilmPlan } => {
    const when = filmYears(cat!, view, k.years);
    const code = (clip?.settings?.extent as { state?: string } | undefined)?.state;
    return { when, plan: `I'll use this data: ${DATASETS[cat!].label}; ${when.years}; ${code ? stateName(code) : "the whole country"}.` };
  };
  const shown = { recommended: recommendedOf(rec), others: optionsOf(rec), soon: rec.soon };
  // every year asked for is before the map's own start: the person chooses between a line chart of those years and the map from its start, at the picture step and the last one alike
  const mapYears = (when: FilmPlan): Step => mk({ step: "map_years", asking: "picture", reask: true, known: known.filter((x) => x !== "years" && x !== "picture"),
    ask: `Shall I make it as a line chart of ${when.wanted}, or as the map from ${mapStartOf(cat!)!.slice(0, 4)} on?`, options: [PICTURE_WORDS.line, PICTURE_WORDS[w.scale === "state" ? "state_map" : "county_map"]],
    say: `${DATASETS[cat!].label}:${when.note}`, then: "Build nothing yet: the person chooses. For the line chart pass picture as line; for the map pass years that start there or later; then continue with suggest_next_step." });
  if (k.picture === undefined) {
    if (cat !== undefined) {
      const clip = clipFor({ ...w, picture: rec.view }, datasetId, choices);
      const { plan, when } = planFor(clip?.view ?? STORY_VIEW_OF[rec.view], clip);
      if (when.outside === "map") return mapYears(when);
      const changes = [k.years === undefined ? "other years" : "", w.scale === "county" && k.place === undefined && k.state === undefined ? "one state" : "", "another view"].filter(Boolean).join(", ").replace(/, ([^,]*)$/, " or $1");
      return mk({ step: "picture", asking: "picture", ask: `Shall I make it as ${rec.label}? (You can also name ${changes}.)`, options: offer, say: null, plan: plan + when.note,
        ...(clip ? { story: storyFor(cat, clip, when) } : {}),
        then: `If they say yes: create_project, set_story with the story below exactly, then make_contact_sheet. If they name another view or change something, pass it (picture as ${offered.join(", ")}) and call suggest_next_step again.`, ...shown });
    }
    return mk({ step: "picture", asking: "picture", ask: "Which picture do you want?", options: offer, say: null,
      then: "Pass picture as one of the options, then continue with suggest_next_step. Whichever view the person picks is the one to build. Without dataset_id the views are not checked against the data: pass it (a catalog id) so only views it can be drawn as are offered.", ...shown });
  }
  if (k.picture === "globe") {
    return mk({ step: "picture_coming_soon", asking: "picture", reask: true, ask: "Which of these would you like instead?", options: offer, say: `${notReadySentence(GLOBE_LABEL, nowWords(rec))} ${GLOBE}`,
      then: "Pass picture as one of the options, then continue with suggest_next_step.", ...shown });
  }
  if (!allowed.includes(k.picture)) {
    return mk({ step: "picture_not_for_scale", asking: "picture", reask: true, ask: "Which of these would you like instead?", options: offer,
      say: `That picture does not fit a ${k.scale}-level film. These do.`, then: "Pass picture as one of the options, then continue with suggest_next_step.", ...shown });
  }
  // a picture this data cannot be drawn as is asked about now, not refused at the sheet (the dataset's own list of views)
  if (datasetViews && k.picture !== "prism_map" && !NEEDS[k.picture].every((n) => datasetViews.includes(n))) {
    return mk({ step: "picture_not_for_data", asking: "picture", reask: true, ask: "Which of these would you like instead?", options: offer, say: notReadySentence(PICTURE_WORDS[k.picture], offered.map((p) => PICTURE_WORDS[p])),
      then: "Pass picture as one of the options, then continue with suggest_next_step.", ...shown });
  }
  // there is no prism setting in a story, so a person who asks for the prism map is told what is drawn instead
  const prism = k.picture === "prism_map";
  const chosenLabel = prism ? PICTURE_WORDS[w.scale === "state" ? "state_map" : "county_map"] : k.picture === rec.view ? rec.label : PICTURE_WORDS[k.picture];
  // the three fields go on a map: a dot number or a place level asked for with a chart is refused in words (the connector's own sentence), and the person chooses again
  const late = fieldRefusal(w, datasetId, STORY_VIEW_OF[k.picture]);
  if (late) {
    return mk({ step: `${late.field}_refused`, asking: late.field, reask: true, ask: `${REFUSED_ASK[late.field]} Or choose a map picture.`, options: [], say: late.why,
      then: `Tell the person that sentence as it is, then pass ${late.field} again, leave it out, or pass picture as a map, and continue with suggest_next_step.`, ...shown });
  }
  const clip = clipFor(w, datasetId, choices);
  const extras = extrasFor(k, datasetId, !!clip?.settings && Object.keys(clip.settings).some((s) => s === "extent" || s === "dot_value" || s === "level"));
  const told = cat !== undefined && clip ? planFor(clip.view, clip) : null;
  if (told?.when.outside === "map") return mapYears(told.when);
  const flat = prism ? "Tell the person the raised 3D prism look is not a choice here, so it is drawn as the flat map. " : "";
  return mk({ step: "confirm_and_build", asking: null, ask: null, options: [], say: doneSentence(chosenLabel),
    chosen: { view: k.picture, label: chosenLabel, recommended: k.picture === rec.view }, ...shown, ...(clip ? { clip } : {}), ...(extras.length ? { extras } : {}),
    ...(told ? { plan: told.plan + told.when.note, story: storyFor(cat!, clip!, told.when) } : {}),
    then: told ? `${flat}create_project, then set_story with the story below, then make_contact_sheet; show it with get_film_link when it is ready.`
      : `${flat}${clip ? `Put this in the story's render clip: view "${clip.view}"${clip.settings ? ` and settings ${JSON.stringify(clip.settings)}` : ""} (the engine's own fields: set_story checks them). ` : ""}Do NOT ask the person anything else they already told you. Call get_story_schema, choose the catalog dataset that matches the topic and the years it covers, and tell the person which one you chose and which years it covers (dataset_info); the story uses only those years. ${NO_MATCH} Then create_project, set_story (it checks every rule), and make_contact_sheet; show the result with get_film_link when it is ready.` });
}

/** The render clip's view and settings for the picture the person chose, when the dataset is known: a county map of one state carries the engine's extent; what the person asked for (level, dots) rides along. */
function clipFor(k: Known, datasetId: string | undefined, choices: readonly ViewChoice[] | null): { view: string; settings?: Record<string, unknown> } | null {
  if (!k.picture) return null;
  const view = STORY_VIEW_OF[k.picture];
  if (view === "globe") return null;
  const settings: Record<string, unknown> = {};
  if (view === "map") {
    const code = stateCodeOfKnown(k);
    const stateOk = code && choices?.find((c) => c.view === "state")?.ok === true;
    // one state of a county dataset: the engine's extent; a place that names one state for state-level data stays the whole map (the engine refuses one state of it)
    // ENGINE's v4 list names map_state for a dataset whose U.S. map passes but whose ONE state does not: the whole map is the clip then, never an extent
    const noOneState = datasetId !== undefined && (BLOCKED_VIEWS[datasetId] ?? []).includes("map_state");
    if (noOneState) { /* no extent */ }
    else if (stateOk && k.scale === "county" && datasetId && viewSupport(datasetId, "state", null, code).ok) settings.extent = { state: code };
    else if (k.state !== undefined && code) settings.extent = { state: code };
    if (k.level !== undefined) settings.level = k.level;
    if (k.dot_value !== undefined) settings.dot_value = k.dot_value;
  }
  return Object.keys(settings).length ? { view, settings } : { view };
}

/** The dataset's views, place levels and dots as the engine answers them, for the answer's structured data (null when the dataset is not in the engine's table). */
export function viewFieldsFor(k: Known, datasetId: string): ReturnType<typeof fieldsSummary> {
  return fieldsSummary(datasetId, { state: stateCodeOfKnown(k) || undefined, level: typeof k.level === "string" ? k.level : undefined });
}
export { datasetFields };

export function stepText(s: Step): string {
  const lines: string[] = [];
  if (s.say) lines.push(s.say);
  const offers = s.plan !== undefined && s.step === "picture";      // one sentence says it all: the plan, the recommended view and the others
  if (s.plan !== undefined && s.step !== "picture") lines.push(`Tell the person: ${s.plan}`);
  if (s.recommended && s.step !== "confirm_and_build" && !/_refused$/.test(s.step)) lines.push(`Tell the person: ${offers ? `${s.plan} ` : ""}${recommendSentence(s.recommended.label, s.recommended.why, (s.others ?? []).map((o) => o.label))}${s.recommended.engine_says ? ` The engine says why: ${s.recommended.engine_says}` : ""}`);
  if (s.ask) lines.push(`Ask the person (one question only): ${s.ask}`);
  if (s.options.length && !offers) lines.push("Offer: " + s.options.join("; ") + ".");
  if (s.extras?.length) for (const e of s.extras) lines.push(`Also: ${e}`);
  lines.push(`Then: ${s.then}`);
  if (s.story) lines.push(`Story: ${JSON.stringify(s.story)}`);
  if (s.known.length) lines.push(`Already answered, do not ask again: ${s.known.join(", ")}.`);
  return lines.join("\n");
}
