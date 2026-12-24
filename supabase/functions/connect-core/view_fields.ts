// ENGINE's story fields for VIEW, PLACE LEVEL and "1 dot = N" (ENGINE 12-14, paper proposals/ENGINE-VIEW-FIELDS-1214.md; ryagram/maprace/viewfields.py), as the connector uses them.
// PURE: no database, no network, no clock. Two kinds of thing live here:
//   1. the story's own three fields, checked as the engine checks them (extent = one state, dot_value = the N of "1 dot = N", level = state, county or city), each refusal the ENGINE's plain sentence, word for word;
//   2. the engine's answers about a DATASET (can it be drawn as the globe, the world map, the US map, one state or lines; which place levels does it have; can it draw dots), read from view_fields_data.ts,
//      which tools/gen-connect-view-fields.py writes from the engine itself. The questions the engine answers with a function (view_support, level_support, dot_support) are asked HERE of that table,
//      and tests/connect-view-fields.test.mjs proves the answers equal the engine's over a grid (12 thousand questions) by a digest the generator wrote.
// Nothing here DECIDES a view for a person: the AI recommends one from the data, the person chooses (Ryan's view rule 12-09), and every refusal below is a sentence to pass on, unchanged.
// The connector's own sentences (the ones that are NOT the engine's) are named as such where they are, so a reader always knows whose words they are.
import { VIEW_FIELDS, VIEW_FIELDS_UNKNOWN } from "./view_fields_data.ts";
import { insetsOffFor, mapDefaultsWords } from "../_shared/templates.ts";

export const VIEWS = ["globe", "world", "us", "state", "lines"] as const;
export type View = (typeof VIEWS)[number];
export const LEVELS = ["state", "county", "city"] as const;
export type Level = (typeof LEVELS)[number];
export const DOT_VALUE_MAX: number = VIEW_FIELDS.limits.dot_value_max;
export const DOTS_TOTAL_MAX: number = VIEW_FIELDS.limits.dots_total_max;
export const STATE_CODES: readonly string[] = (VIEW_FIELDS.states as [string, string][]).map((s) => s[0]);
const STATE_NAMES = new Map<string, string>(VIEW_FIELDS.states as [string, string][]);
export const stateName = (code: string): string => STATE_NAMES.get(String(code).trim().toUpperCase()) ?? "";
export const stateCodeOf = (name: string): string => [...STATE_NAMES.entries()].find(([, n]) => n.toLowerCase() === String(name).trim().toLowerCase())?.[0] ?? "";

/** The words for each view (the engine's own: "The views are the globe, the world map, the US map, one state and lines."). */
export const VIEW_WORDS: Readonly<Record<View, string>> = { globe: "the globe", world: "the world map", us: "the US map", state: "one state", lines: "lines" };

// ---------------------------------------------------------------------------------------------- the story's own fields (the engine's check_extent, check_level, check_dot_value)
/** Python's repr() of a JSON value, because the engine's sentences print the value the way Python does: 'town', 5, None, True. */
export function pyRepr(v: unknown): string {
  if (v === null || v === undefined) return "None";
  if (typeof v === "boolean") return v ? "True" : "False";
  if (typeof v === "number") return Number.isNaN(v) ? "nan" : v === Infinity ? "inf" : v === -Infinity ? "-inf" : String(v);
  if (typeof v === "string") {
    const q = v.includes("'") && !v.includes('"') ? '"' : "'";
    let out = "";
    for (const ch of v) {
      const c = ch.codePointAt(0)!;
      if (ch === "\\") out += "\\\\";
      else if (ch === q) out += "\\" + q;
      else if (ch === "\n") out += "\\n";
      else if (ch === "\r") out += "\\r";
      else if (ch === "\t") out += "\\t";
      else if (c < 32 || c === 127) out += "\\x" + c.toString(16).padStart(2, "0");
      else out += ch;
    }
    return q + out + q;
  }
  if (Array.isArray(v)) return "[" + v.map(pyRepr).join(", ") + "]";
  if (typeof v === "object") return "{" + Object.entries(v as Record<string, unknown>).map(([k, x]) => `${pyRepr(k)}: ${pyRepr(x)}`).join(", ") + "}";
  return String(v);
}
/** Python's "{n:,}" for a whole number. */
export function commas(n: number): string { return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ","); }
const isPlainObject = (v: unknown): v is Record<string, unknown> => !!v && typeof v === "object" && !Array.isArray(v);

export type Checked<T> = { ok: true; value: T } | { ok: false; why: string };

/** The story's `settings.extent`: {"state": "FL"} (the postal code, any case) -> {"state": "FL"} upper-cased, or the engine's sentence. */
export function checkExtent(raw: unknown): Checked<{ state: string }> {
  if (!isPlainObject(raw)) return { ok: false, why: 'The extent must name one state, like {"state": "FL"}.' };
  const stray = Object.keys(raw).filter((k) => k !== "state").sort();
  if (stray.length) return { ok: false, why: `The extent takes only a state, not ${stray.join(", ")}.` };
  const code = raw.state;
  if (typeof code !== "string" || !STATE_NAMES.has(code.trim().toUpperCase())) return { ok: false, why: `${pyRepr(code)} is not a state or DC. Use the two-letter postal code, like FL.` };
  return { ok: true, value: { state: code.trim().toUpperCase() } };
}

/** The story's `settings.level`: state, county or city (any case), or the engine's sentence. */
export function checkLevel(raw: unknown): Checked<Level> {
  if (typeof raw !== "string" || !(LEVELS as readonly string[]).includes(raw.trim().toLowerCase())) return { ok: false, why: `The place level must be state, county or city, not ${pyRepr(raw)}.` };
  return { ok: true, value: raw.trim().toLowerCase() as Level };
}

/** The N of "1 dot = N": a positive whole number up to the engine's limit; a bool, a fraction, a string, zero and a negative are refused in the engine's words. */
export function checkDotValue(raw: unknown): Checked<number> {
  if (typeof raw === "boolean" || typeof raw !== "number" || !Number.isFinite(raw) || raw !== Math.trunc(raw)) {
    return { ok: false, why: `One dot must stand for a whole number of things, like 1 dot = 1000, not ${pyRepr(raw)}.` };
  }
  if (raw <= 0) return { ok: false, why: `One dot must stand for at least one thing, so 1 dot = ${commas(raw)} cannot be drawn. Use a whole number above zero.` };
  if (raw > DOT_VALUE_MAX) return { ok: false, why: `1 dot = ${commas(raw)} is more than the ${commas(DOT_VALUE_MAX)} a dot may stand for. Use a smaller number.` };
  return { ok: true, value: raw };
}

// ---------------------------------------------------------------------------------------------- the engine's answers about one dataset
interface Answer { ok: boolean; why: string; clip: { kind: string; view: string; settings?: Record<string, unknown> } | null }
export interface DatasetFields {
  geography: string;
  views: Record<"globe" | "world" | "us" | "lines", Answer> & { state: Answer & { only_state: string; none_why: string; other_why: string } };
  levels: { have: string[]; drawn: string[]; why: string; state_version: string; refusals: Record<Level, string>; choices: Record<Level, { ok: boolean; why: string }>; support: Record<Level, { ok: boolean; dataset: string; why: string }> };
  dots: { ok: boolean; why: string; counted: string };
}
const TABLE = VIEW_FIELDS.datasets as Record<string, DatasetFields>;
/** The dataset ids the engine was asked about (every dataset the connector's records name). */
export const FIELD_DATASETS: readonly string[] = Object.keys(TABLE);
export const FIELD_DATASETS_UNKNOWN: readonly string[] = VIEW_FIELDS_UNKNOWN;
/** The engine's answers for a catalog dataset, or null (a person's own uploaded data is not in the table: the engine checks it when the film is built). */
export function datasetFields(id: string): DatasetFields | null { return Object.hasOwn(TABLE, id) ? TABLE[id] : null; }

const NOTHING = "Ryagram has no data under that name, so nothing can be drawn from it.";
export interface ViewAnswer { ok: boolean; view: string; why: string; clip: Answer["clip"]; drawn_as: string }

/** level_support: one level asked for. `dataset` is the dataset that draws it: the same one, or its declared state version. */
export function levelSupport(id: string, level: unknown): { ok: boolean; level: unknown; dataset: string; why: string } {
  const f = datasetFields(id);
  if (!f) return { ok: false, level, dataset: id, why: NOTHING };
  const c = checkLevel(level);
  if (!c.ok) return { ok: false, level, dataset: id, why: c.why };
  const s = f.levels.support[c.value];
  return { ok: s.ok, level: c.value, dataset: s.dataset, why: s.why };
}

/** dot_support: can this dataset draw dots, and (with dot_value) is that N usable on its own terms. The limits that depend on the figures (too many dots, none at all) are the engine's answer at build time. */
export function dotSupport(id: string, dotValue: unknown = null): { ok: boolean; dot_value: unknown; why: string; counted?: string } {
  const f = datasetFields(id);
  if (!f) return { ok: false, dot_value: dotValue, why: NOTHING };
  if (!f.dots.ok) return { ok: false, dot_value: dotValue, why: f.dots.why };
  const out: { ok: boolean; dot_value: unknown; why: string; counted?: string } = { ok: true, dot_value: null, counted: f.dots.counted, why: f.dots.why };
  if (dotValue !== null && dotValue !== undefined) {
    const c = checkDotValue(dotValue);
    if (!c.ok) return { ok: false, dot_value: dotValue, why: c.why };
    out.dot_value = c.value;
    out.why = `1 dot = ${commas(c.value)} ${f.dots.counted.toLowerCase()}.`;
  }
  return out;
}

/** view_support: can the engine draw `id` as `view` (globe, world, us, state, lines), at `level` (or the data's own), for `state` (a postal code, for the one-state view)? */
export function viewSupport(id: string, view: unknown, level: unknown = null, state: unknown = null): ViewAnswer {
  const f = datasetFields(id);
  let word = view ? String(view).trim().toLowerCase() : "";
  word = word === "line" ? "lines" : word;
  if (!f) return { ok: false, view: word, why: NOTHING, clip: null, drawn_as: "" };
  const no = (why: string): ViewAnswer => ({ ok: false, view: word, why, clip: null, drawn_as: "" });
  if (word === "map") word = f.geography === "world_countries" ? "world" : "us";
  if (!(VIEWS as readonly string[]).includes(word)) return no(`There is no view called ${pyRepr(view)}. The views are the globe, the world map, the US map, one state and lines.`);
  if (level !== null && level !== undefined && level !== "") {
    const lv = levelSupport(id, level);
    if (!lv.ok) return no(lv.why);
    if (lv.dataset !== id) return no(`The ${lv.level} figures are a separate set of data from this one, so ask for that data to draw them.`);
    if (lv.level === "city") return no("City figures have no city shapes on the map, so they can be shown as bars or lines.");
  }
  if (word !== "state") {
    const a = f.views[word as "globe" | "world" | "us" | "lines"];
    return a.ok ? { ok: true, view: word, why: a.why, clip: a.clip, drawn_as: "vector" } : no(a.why);
  }
  const sv = f.views.state;
  if (!sv.ok && !sv.only_state) return no(sv.why);
  if (sv.only_state && (state === null || state === undefined || String(state).trim().toUpperCase() !== sv.only_state)) return no(sv.other_why || sv.none_why);
  if (state === null || state === undefined || state === "") return no(sv.none_why);
  const ext = checkExtent({ state });
  if (!ext.ok) return no(ext.why);
  return { ok: true, view: word, why: `The counties of ${stateName(ext.value.state)}, filling the picture.`, clip: { kind: "render", view: "map", settings: { extent: ext.value } }, drawn_as: "vector" };
}

/** place_levels: the levels the data HAS: {levels, drawn_levels, state_version, why, refusals}. */
export function placeLevels(id: string): { ok: boolean; levels: string[]; drawn_levels: string[]; state_version: string; why: string; refusals: Record<Level, string> } {
  const f = datasetFields(id);
  if (!f) return { ok: false, levels: [], drawn_levels: [], state_version: "", why: NOTHING, refusals: { state: NOTHING, county: NOTHING, city: NOTHING } };
  return { ok: true, levels: f.levels.have, drawn_levels: f.levels.drawn, state_version: f.levels.state_version, why: f.levels.why, refusals: f.levels.refusals };
}

// ---------------------------------------------------------------------------------------------- what the connector's story file takes TODAY (the connector's own facts, named as such)
/** ENGINE's worker story file (ryagram/worker/schema.py at engine head 64498080) takes what the engine's own clips carry: a render clip's `view` may be "globe" (besides map, bars, line, paired, panel, shares) and its
 *  `settings` may carry `state_insets` (the U.S. map's Alaska and Hawaii insets, a true or false) besides `extent`, `dot_value` and `level`. So a saved story keeps the engine's clip as the engine gives it. The story
 *  schema VENDORED here is older (pinned to the engine the live worker runs, and not edited by hand): story_check.ts peels the globe view and these settings before that schema runs and judges them by the engine's rules. */
/** CONNECTOR'S OWN FACT: does the drawing machine (the worker) run an engine that takes these fields and the globe view? True since 12-22 16:46, when the live worker took Ryagram 57386910 (its story file takes
 *  extent, dot_value, level, state_insets and the globe view). While it is false every answer that uses them says so, so set it back to false only if the worker goes back to an older engine. */
export const VIEW_FIELDS_ON_WORKER: boolean = true;
export const NOT_ON_WORKER_YET = "These story fields (one state, 1 dot = N, the place level, the U.S. map's insets) and the globe view are new in the engine. They are checked and saved here, but the drawing machine takes them only once it has been updated with the engine's change; until then it may refuse a contact sheet of this story, and the refusal says so.";

export interface ViewChoice {
  view: View; label: string; ok: boolean; why: string;
  clip: Answer["clip"];                       // the engine's clip, as the engine gives it
  story_clip: { view: string; settings?: Record<string, unknown> } | null;   // what a saved story's render clip carries: the engine's clip, view and settings, as it is (null when the engine said no)
  story_note?: string;                        // a word about the clip (CONNECTOR'S OWN words): the one-state view's state is only an example
  needs_state?: boolean;                      // the one-state view: no state was named, so the answer is for an EXAMPLE state (the engine's sentence and clip are for it) and the person's own state replaces it
  example_state?: string;
}

/** The story-file view of the engine's clip: its view and settings, as the engine gives them (the worker's story file takes the globe view and settings.state_insets since engine 64498080). */
export function storyClipOf(a: ViewAnswer): { clip: ViewChoice["story_clip"] } {
  if (!a.ok || !a.clip) return { clip: null };
  const settings: Record<string, unknown> = { ...(a.clip.settings ?? {}) };
  return { clip: Object.keys(settings).length ? { view: a.clip.view, settings } : { view: a.clip.view } };
}

/** The engine's clip with the insets taken off, for a dataset whose map is drawn without them (insetsOffFor). */
export function insetsOff<T extends { settings?: unknown } | null | undefined>(clip: T): T {
  const settings = clip?.settings as Record<string, unknown> | undefined;
  if (!clip || !settings || !("state_insets" in settings)) return clip;
  const { state_insets: _off, ...rest } = settings;
  const { settings: _was, ...bare } = clip as Record<string, unknown>;
  return (Object.keys(rest).length ? { ...bare, settings: rest } : bare) as T;
}

/** The five views for one dataset, each with the engine's answer, in the engine's order. `state` is the postal code of the one state asked about (the one-state view needs it). */
export function viewChoices(id: string, opts: { state?: string; level?: string } = {}): ViewChoice[] | null {
  if (!datasetFields(id)) return null;
  const f = datasetFields(id)!;
  return VIEWS.map((view) => {
    let a = viewSupport(id, view, opts.level ?? null, opts.state ?? null);
    // no state named: ask the engine about an example state (the only one a Texas-only dataset can show, else Florida); a "no" for the data itself (state-only data) is the engine's, unchanged
    const example = view === "state" && !opts.state && f.views.state.ok ? (f.views.state.only_state || "FL") : "";
    if (example) a = viewSupport(id, view, opts.level ?? null, example);
    const s = storyClipOf(a);
    const c: ViewChoice = { view, label: VIEW_WORDS[view], ok: a.ok, why: a.why, clip: a.clip, story_clip: s.clip };
    if (example && a.ok) { c.needs_state = true; c.example_state = example; c.story_note = `${example} is only an example: put the person's own state, as its two-letter postal code, in settings.extent.`; }
    // a map this dataset draws with its own defaults (Ryan 12-15): the clip handed over carries no insets, and the words say which years work
    if (insetsOffFor(id)) {
      if (c.ok && c.clip?.settings && "state_insets" in c.clip.settings) c.why = "The lower 48 states, without the Alaska and Hawaii insets.";   // the engine's sentence promises the insets
      c.clip = insetsOff(c.clip); c.story_clip = insetsOff(c.story_clip);
    }
    const own = c.ok && c.story_clip?.view === "map" ? mapDefaultsWords(id) : "";
    if (own) c.story_note = c.story_note ? `${c.story_note} ${own}` : own;
    return c;
  });
}

/** The settings keys of a render clip that are the engine's new fields (state_insets: the U.S. map's Alaska and Hawaii insets, a true or false, added with engine 64498080). */
export const VIEW_SETTINGS = ["extent", "dot_value", "level", "state_insets"] as const;
export type ViewSettings = { extent?: { state: string }; dot_value?: number; level?: Level; state_insets?: boolean };

/** The engine's answer when a clip's view is the globe and the data cannot be drawn as the globe (its sentence, unchanged), else "". A person's own uploaded data is not in the engine's table, so it is not asked. */
export function clipViewProblem(dataset: string, view: unknown, own = false): string {
  if (view !== "globe" || own || !datasetFields(dataset)) return "";
  const a = viewSupport(dataset, "globe");
  return a.ok ? "" : a.why;
}

/** Every problem the engine's rules find in these fields of one render clip, as sentences (the engine's own when the engine has one; the connector's own where it says so). `view` is the clip's view. */
export function clipFieldProblems(dataset: string, view: unknown, settings: Record<string, unknown>, own = false): { field: (typeof VIEW_SETTINGS)[number]; why: string }[] {
  const out: { field: (typeof VIEW_SETTINGS)[number]; why: string }[] = [];
  const f = own ? null : datasetFields(dataset);
  const isMap = view === "map";
  // CONNECTOR'S OWN sentence: the engine's answers are given for a view; these three fields go on a map picture
  const needsMap = (field: string, what: string): string => `${what} is for a map picture, and this clip is ${view === "line" ? "a line chart" : `the ${String(view)} view`}. Use the map view, or leave ${field} out.`;
  if ("extent" in settings) {
    const e = checkExtent(settings.extent);
    if (!e.ok) out.push({ field: "extent", why: e.why });
    else if (!isMap) out.push({ field: "extent", why: needsMap("extent", "One state") });
    else if (f) {
      const lvl = typeof settings.level === "string" ? settings.level : null;
      const a = viewSupport(dataset, "state", lvl && checkLevel(lvl).ok ? lvl : null, e.value.state);
      if (!a.ok) out.push({ field: "extent", why: a.why });
    }
  }
  if ("level" in settings) {
    const l = checkLevel(settings.level);
    if (!l.ok) out.push({ field: "level", why: l.why });
    else if (!isMap) out.push({ field: "level", why: needsMap("level", "A place level") });
    else if (f) {
      const lv = levelSupport(dataset, l.value);
      if (!lv.ok) out.push({ field: "level", why: lv.why });
      else if (lv.dataset !== dataset) out.push({ field: "level", why: `The ${lv.level} figures are a separate set of data from this one, so ask for that data to draw them.` });
      else if (l.value === "city") out.push({ field: "level", why: "City figures have no city shapes on the map, so they can be shown as bars or lines." });
    }
  }
  if ("state_insets" in settings) {
    // the engine's schema says only that it is a true or false; the U.S. map is the picture that has the insets (the engine's own US-map clip carries it)
    if (typeof settings.state_insets !== "boolean") out.push({ field: "state_insets", why: `The U.S. map's insets (Alaska and Hawaii) are on or off: use true or false, not ${pyRepr(settings.state_insets)}.` });
    else if (!isMap) out.push({ field: "state_insets", why: needsMap("state_insets", "The U.S. map's insets") });
    else if (f && settings.state_insets) {
      const a = viewSupport(dataset, "us");
      if (!a.ok) out.push({ field: "state_insets", why: a.why });
    }
  }
  if ("dot_value" in settings) {
    const d = checkDotValue(settings.dot_value);
    if (!d.ok) out.push({ field: "dot_value", why: d.why });
    else if (!isMap) out.push({ field: "dot_value", why: needsMap("dot_value", "1 dot = N") });
    else if (f) {
      const a = dotSupport(dataset, d.value);
      if (!a.ok) out.push({ field: "dot_value", why: a.why });
    }
  }
  return out;
}

export interface FieldsSummary {
  dataset: string;
  views: ViewChoice[];                                              // the five views, each with the engine's answer (ok and why) and the clip fields a saved story may carry
  dots: { ok: boolean; why: string; counted: string; dot_value_max: number };
  levels: { have: string[]; drawn: string[]; why: string; state_version: string; choices: Record<Level, { ok: boolean; why: string }> };
  story_fields: string;                                            // where the three fields go (CONNECTOR'S OWN words)
  worker: { takes_view_fields: boolean; note: string };
}
/** Everything the engine says about one dataset's views, place levels and dots, for the person's AI to read: ok or not, each with the engine's sentence. null when the table does not have the dataset. */
export function fieldsSummary(id: string, opts: { state?: string; level?: string } = {}): FieldsSummary | null {
  const f = datasetFields(id);
  const views = viewChoices(id, opts);
  if (!f || !views) return null;
  return {
    dataset: id, views,
    dots: { ok: f.dots.ok, why: f.dots.why, counted: f.dots.counted, dot_value_max: DOT_VALUE_MAX },
    levels: { have: f.levels.have, drawn: f.levels.drawn, why: f.levels.why, state_version: f.levels.state_version, choices: f.levels.choices },
    story_fields: 'In the render clip of the story: "view" ("map", "line" or "globe"), and in its "settings": "extent" {"state": "FL"} for one state, "dot_value" (a whole number, 1 dot = N) for dots, "level" ("state", "county" or "city") for the place level, "state_insets" (true) for the U.S. map with Alaska and Hawaii in their insets. Dots, a place level, one state and the insets go on a map. The globe is its own view: a clip with view "globe" (the engine draws it with no settings).' + (mapDefaultsWords(id) ? ` For this data: ${mapDefaultsWords(id)} Leave state_insets off for it.` : ""),
    worker: { takes_view_fields: VIEW_FIELDS_ON_WORKER, note: VIEW_FIELDS_ON_WORKER ? "" : NOT_ON_WORKER_YET },
  };
}
