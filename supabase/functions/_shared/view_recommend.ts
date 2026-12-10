// THE SHARED VIEW RECOMMENDER (Ryan's view rule 12-09: the person chooses the view, Ryagram only recommends one from the data and never forces a choice).
// One PURE, table-driven function, so the connector, the web builder and the app can never disagree: it takes the data's EXTENT (where the data is) and the views that are BUILT where the person works,
// and returns { view, why } (plus whether the wanted view is coming soon). The rules are GEO's (section 7 of GEO's interactive globe plan);
// the reasons are GAMES' words (GAMES-VIEW-CHOICE-WORDS-1209.md section 2). The reason comes from the data's own extent and nothing else.
// A view that is NOT built where the person works is never recommended: it is said as coming soon and the closest view that is drawn is recommended instead.
// The table cases in tests/data/view-recommend-cases.json are for anyone to reuse (GEO, WEB): they call recommendFromExtent with the same inputs and must get the same { view, why }.

export type ExtentKind = "none" | "one_state" | "states" | "countries" | "tracks" | "tracks_inside" | "tracks_unknown" | "unspecified";
export interface Extent { kind: ExtentKind; state?: string; unit?: "county" | "state" | "city" | "country" }
export type ViewId = "state_map" | "us_map" | "world_map" | "globe" | "city_map" | "line";
export const VIEW_IDS: readonly ViewId[] = ["state_map", "us_map", "world_map", "globe", "city_map", "line"];

export interface RecommendRule {
  id: string;
  extent: ExtentKind;
  view: ViewId | ((e: Extent) => ViewId);         // the view GEO's rule wants (it may be coming soon)
  why: (e: Extent) => string;                     // the reason, from the data's extent only (GAMES section 2)
}

/** THE RULE TABLE. One row per kind of extent; the order does not matter because each extent kind has exactly one row. */
export const TRACKS_UNKNOWN_WHY = "a line chart works for every dataset";
export const RECOMMEND_RULES: readonly RecommendRule[] = [
  { id: "one_state", extent: "one_state", view: "state_map", why: (e) => `your data covers ${e.state} only` },
  { id: "several_states", extent: "states", view: "us_map", why: () => "your data covers more than one state" },
  { id: "countries", extent: "countries", view: "world_map", why: () => "your data covers more than one country" },
  { id: "tracks", extent: "tracks", view: "globe", why: () => "your data crosses an ocean, and a flat map would cut it at the edge" },
  // tracks_inside: routes whose every point lies inside the United States (GEO 12-09 20:44: the ENGINE flags it from the route's own points and the dataset carries it; the connector only reads the flag, never guesses). Its state is set when all of it is in one state.
  { id: "tracks_inside", extent: "tracks_inside", view: (e) => (e.state ? "state_map" : "us_map"), why: (e) => (e.state ? `your data is routes that stay inside ${e.state}` : "your data is routes that stay inside the United States") },
  // tracks_unknown: a track dataset that does NOT carry the engine's flag: a line chart and no claim about the data (WORDS NOT YET GAMES': one marked place)
  { id: "tracks_unknown", extent: "tracks_unknown", view: "line", why: () => TRACKS_UNKNOWN_WHY },
  { id: "no_place", extent: "none", view: "line", why: () => "your data has no places in it, only numbers over time" },
  // the place was not named in words that can be read as states or countries: say what the data is by
  { id: "by_unit", extent: "unspecified", view: (e) => (e.unit === "country" ? "world_map" : e.unit === "city" ? "city_map" : "us_map"), why: (e) => `your data is by ${e.unit ?? "county"}` },
];
// THE FALLBACK ORDER (GEO 20:14, section 7): when the view the rule wants is not available now, walk DOWN this order from it and recommend the FIRST view that is built where the person works AND can draw the data.
// (The city map sits above the U.S. map: a city is the closest thing a county or state map comes near.) The best view stays listed among the other views as coming soon; it is never the recommendation.
export const FALLBACK_ORDER: readonly ViewId[] = ["globe", "world_map", "city_map", "us_map", "state_map", "line"];
// which views can draw which data: the globe and the world map draw any data that has places; the U.S. map draws data inside the United States; one state's map draws one state; a line chart draws anything
export const CAN_DRAW: Readonly<Record<ViewId, (e: Extent) => boolean>> = {
  globe: (e) => e.kind !== "none" && e.kind !== "tracks_unknown",
  world_map: (e) => e.kind !== "none" && e.kind !== "tracks_unknown",
  city_map: (e) => e.kind === "unspecified" && e.unit === "city",
  us_map: (e) => e.kind === "one_state" || e.kind === "states" || e.kind === "tracks_inside" || (e.kind === "unspecified" && e.unit !== "country"),
  state_map: (e) => e.kind === "one_state" || (e.kind === "tracks_inside" && e.state !== undefined),
  line: () => true,
};
// THE WORDS FOR THE FALLBACK (GAMES' row in GAMES-VIEW-CHOICE-WORDS-1209.md section 2, "the best view for it is not built yet"). One place: change them here when GAMES' final words differ.
export const COMING_SOON_WHY = (best: string, view: string): string => `${best} is coming soon, and ${view} can show your data now`;
// What is built where the connector works today: the engine draws county and state maps; the world map and the 3D interactive globe are coming soon.
export const BUILT_IN_CONNECTOR: readonly ViewId[] = ["state_map", "us_map", "line"];

export interface Recommended {
  view: ViewId;           // the recommended view: always built where the person works, and usable for the dataset
  why: string;            // the reason (the data's extent; when the best view is coming soon, that and the view that can show the data now; when the dataset cannot be drawn as a map, that)
  wanted: ViewId;         // the view the rule asks for
  wantedWhy: string;      // the reason the rule gives for it
  comingSoon: boolean;    // the wanted view is not built yet where the person works (it is never recommended)
  state?: string;
  rule: string;
}

// WORDS NOT YET GAMES': the best view is built but cannot draw this dataset, and a wider map can (one marked place; GAMES to confirm or replace)
export const CANNOT_SHOW_WHY = (best: string, view: string): string => `this dataset cannot be drawn on ${best}, and ${view} can show your data`;
const NO_MAP_WHY = "this dataset cannot be drawn as a map here";

/** The one view to recommend. built = the views that exist where the person works; usable = the views the dataset can be drawn as (default: all that are built). */
export function recommendFromExtent(extent: Extent, built: readonly ViewId[], usable?: readonly ViewId[]): Recommended {
  const rule = RECOMMEND_RULES.find((r) => r.extent === extent.kind) ?? RECOMMEND_RULES.find((r) => r.id === "no_place")!;
  const wantedWhy = rule.why(extent);
  const can = (v: ViewId): boolean => built.includes(v) && (usable === undefined || usable.includes(v));
  const wanted: ViewId = typeof rule.view === "function" ? rule.view(extent) : rule.view;
  let view: ViewId = wanted;
  let why = wantedWhy;
  const comingSoon = !built.includes(wanted);
  if (!can(view)) {
    let next: ViewId = FALLBACK_ORDER.slice(FALLBACK_ORDER.indexOf(wanted) + 1).find((v) => can(v) && CAN_DRAW[v](extent)) ?? "line";
    // GEO 12-09 20:34: walk DOWN first; when only the line chart is left, take the nearest view ABOVE the wanted one that is built, usable and able to draw the data (one state whose dataset cannot use the state map but can use the U.S. map gets the U.S. map)
    let up = false;
    if (next === "line") {
      const above = FALLBACK_ORDER.slice(0, FALLBACK_ORDER.indexOf(wanted)).reverse().find((v) => can(v) && CAN_DRAW[v](extent));
      if (above) { next = above; up = true; }
    }
    // a view that is built but cannot draw this dataset gives the dataset as the reason; a view that is not built yet is said as coming soon, and the view that can show the data now is named
    why = comingSoon ? COMING_SOON_WHY(viewLabel(wanted, extent.state), viewLabel(next, extent.state)) : up ? CANNOT_SHOW_WHY(viewLabel(wanted, extent.state), viewLabel(next, extent.state)) : NO_MAP_WHY;
    view = next;
  }
  return { view, why, wanted, wantedWhy, comingSoon, state: extent.state, rule: rule.id };
}

/** The view in plain words (GAMES section 2): "the Ohio map", "the U.S. map", "the world map", "the globe", "a line chart". */
export function viewLabel(view: ViewId, state?: string): string {
  switch (view) {
    case "state_map": return state ? `the ${state} map` : "a state map";
    case "us_map": return "the U.S. map";
    case "world_map": return "the world map";
    case "globe": return "the globe";
    case "city_map": return "a city map";
    default: return "a line chart";
  }
}

/** "a", "a or b", "a, b, or c" (GAMES row C1: joined with "or" before the last one). */
export function joinOr(items: readonly string[]): string {
  if (items.length === 0) return "";
  if (items.length === 1) return items[0];
  if (items.length === 2) return `${items[0]} or ${items[1]}`;
  return `${items.slice(0, -1).join(", ")}, or ${items[items.length - 1]}`;
}

const upper = (s: string): string => (s ? s[0].toUpperCase() + s.slice(1) : s);

// GAMES' connector words (GAMES-VIEW-CHOICE-WORDS-1209.md section 3), used EXACTLY. The same sentences serve the app, the web builder and the connector.
/** Row C1: what the AI tells the person. otherViews = the views available now (never a coming-soon view). */
export function recommendSentence(label: string, why: string, otherViews: readonly string[]): string {
  return otherViews.length
    ? `I recommend ${label}, because ${why}. You can also use ${joinOr(otherViews)}; tell me if you want one of those instead.`
    : `I recommend ${label}, because ${why}.`;
}
/** Row C2: when the person picks another view (no second try at persuading them). */
export function doneSentence(chosenLabel: string): string { return `Done: ${chosenLabel}.`; }
/** Row C3: when the person picks a view that is not built yet (no date is promised). */
export function notReadySentence(label: string, otherViews: readonly string[]): string {
  return otherViews.length ? `${upper(label)} is not ready yet. For now you can use ${joinOr(otherViews)}.` : `${upper(label)} is not ready yet.`;
}
