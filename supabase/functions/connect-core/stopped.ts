// CONNECT 12-24 (Ryan): a sheet or preview that one of Ryagram's checks stopped is explained in plain words with what the person can choose, and the story is never changed to get
// around it unless the person chose that. Pure functions: nothing here reads the database, saves or starts anything.
import { TEMPLATES } from "../_shared/templates.ts";

export const STOPPED = "editorial_action_required";
/** The worker's own lines for a stop that is NOT the story's fault: the checks never ran (ryagram/worker/worker.py gate_message). */
const DID_NOT_RUN = /did not run|local-only override/i;

const COLOURS = "some colours that mean different things look too alike to tell apart";
const DOTS = "the dots would not read clearly";
const MOTION = "the change over the years is too small to see";
const EMPTY = "some places would be left blank without saying why";
const CROWDED = "some words or rows on screen would run into each other";
/** The engine's check ids a person can act on, each in plain words. A check that is not here is named as Ryagram named it. */
export const CHECK_WORDS: Readonly<Record<string, string>> = {
  legend_separability: "two entries in the colour key look too alike to tell apart",
  adjacent_bands_are_separable: COLOURS, categorical_colours_separate: COLOURS, dot_classes_separate: COLOURS, paired_marks_separable: COLOURS, status_separability: COLOURS,
  universe_matches_geometry: "some places in the data and the shapes on the map do not match",
  insets_are_drawn_and_clear: "the Alaska and Hawaii insets could not be drawn cleanly",
  no_unexplained_hole: EMPTY, no_silently_absent_group: EMPTY,
  dot_channel_viability: DOTS, dot_change_perceptibility: DOTS, dot_fill_share: DOTS,
  temporal_perceptibility: MOTION, the_film_actually_moves: MOTION, paced_runs_move: MOTION, line_movement_is_visible: MOTION, film_can_tell_its_periods_apart: MOTION,
  labels_do_not_collide: CROWDED, every_row_is_readable_at_a_mark: CROWDED, rows_do_not_stack: CROWDED, ten_rows_are_readable: CROWDED, callouts_clear_the_data: CROWDED, card_text_fits: CROWDED,
};
const spaced = (id: string) => id.replace(/_/g, " ");
/** The sentence the worker writes for each check above instead of its id (ryagram/worker/engine.py PLAIN_CHECKS at e4406414, and its inset line). A job stopped before that update still names the id. */
export const CHECK_SENTENCES: Readonly<Record<string, readonly string[]>> = {
  legend_separability: ["two entries in the map's key look the same colour"],
  adjacent_bands_are_separable: ["two neighbouring colour bands on the map look the same"],
  categorical_colours_separate: ["two colours in the map's key look too alike"],
  dot_classes_separate: ["the dots are hard to see against the map or each other"],
  paired_marks_separable: ["the two kinds of bars look too alike"],
  status_separability: ["estimated, missing and measured figures look too alike"],
  universe_matches_geometry: ["some places in the data have no shape on this map"],
  insets_are_drawn_and_clear: ["an Alaska or Hawaii inset box is missing or out of place", "Alaska's inset box overlaps the key or other words on the picture", "Hawaii's inset box overlaps the key or other words on the picture"],
  no_unexplained_hole: ["an area disappears from the map with no explanation"],
  no_silently_absent_group: ["a whole state on the map has no data in any year"],
  dot_channel_viability: ["the dots cannot show this figure in a readable way"],
  dot_change_perceptibility: ["the dots change too little to see"],
  dot_fill_share: ["the dots are too small to show their colour"],
  temporal_perceptibility: ["the colours change too little over these years to see"],
  the_film_actually_moves: ["the video sits still for too long"],
  paced_runs_move: ["a slowed part of the video stands still"],
  line_movement_is_visible: ["the lines barely move, so changes cannot be seen"],
  film_can_tell_its_periods_apart: ["some years look so alike that the video cannot be checked"],
  labels_do_not_collide: ["two names or figures print on top of each other"],
  every_row_is_readable_at_a_mark: ["a row's figure is faded when it should be easy to read"],
  rows_do_not_stack: ["two rows sit on top of each other"],
  ten_rows_are_readable: ["fewer than ten rows can be read at times"],
  callouts_clear_the_data: ["a label covers part of the chart or map"],
  card_text_fits: ["text on a title card runs off the screen or overlaps other text"],
};
/** Every way a job's detail can name a check: its id with spaces, or the worker's sentence. */
const namesOf = (id: string) => [spaced(id), ...(CHECK_SENTENCES[id] ?? []).map((t) => t.toLowerCase())];

/** The checks above that a job's detail names, and whether it names any other. The detail is untrusted text, so none of its own words are ever repeated here: only the ids in CHECK_WORDS. */
export function failedChecks(detail: string | null | undefined): { known: string[]; other: boolean } {
  const said = String(detail ?? "").slice(0, 1500).toLowerCase().replace(/_/g, " ");
  const known = Object.keys(CHECK_WORDS).filter((id) => namesOf(id).some((n) => said.includes(n)));
  // what is left of the list once every known name is taken out: a check with another name, or "and 2 more". The old list is joined with commas, the new one with semicolons.
  let rest = /checks? failed:([^.\n]*)/.exec(said)?.[1] ?? "";
  for (const id of known) for (const n of namesOf(id)) rest = rest.split(n).join("");
  return { known, other: rest.replace(/\(clip [^)]*\)/g, "").replace(/[;,\s]/g, "") !== "" };
}

interface Clip { kind?: unknown; view?: unknown; dataset?: unknown; start?: unknown; end?: unknown; settings?: { state_insets?: unknown; dot_value?: unknown; extent?: { state?: unknown }; level?: unknown } }
const renderClips = (story: unknown): Clip[] => {
  const clips = (story as { sequence?: { clips?: unknown } } | null)?.sequence?.clips;
  return Array.isArray(clips) ? (clips as Clip[]).filter((c) => c?.kind === "render") : [];
};
const year = (v: unknown): string | null => (typeof v === "string" && /^[0-9]{4}/.test(v) ? v.slice(0, 4) : null);
/** The first year Ryagram's own map template draws a dataset from, when it starts later than the data does. */
const templateStart = (dataset: unknown): string | null => {
  const years = TEMPLATES.find((t) => t.id === "map")?.years;
  return typeof dataset === "string" && years && Object.hasOwn(years, dataset) ? years[dataset].start?.slice(0, 4) ?? null : null;
};

export interface Stop { checks_ran: boolean; checks: string[]; what: string; choices: string[]; words: string }

/** What stopped it and what the person can choose. `story` is the story that was stopped, or null when it is no longer the saved one. */
export function explainStop(detail: string | null | undefined, story: unknown): Stop {
  if (DID_NOT_RUN.test(String(detail ?? ""))) {
    return { checks_ran: false, checks: [], what: "the checks could not run", choices: ["run the same story again later", "leave it as it is for now"],
      words: "What happened: the checks could not run, so nothing is known to be wrong with the story." };
  }
  const { known, other } = failedChecks(detail);
  const clips = renderClips(story);
  const map = clips.find((c) => c.view === "map" || c.view === "globe");
  const from = map?.view === "map" ? templateStart(map.dataset) : null;
  const start = year(map?.start), end = year(map?.end);
  const early = from !== null && start !== null && start < from;
  const said = [...new Set(known.map((id) => CHECK_WORDS[id]))];
  if (said.length && other) said.push("another check did not pass as well");
  const what = early && known.includes("legend_separability") ? `years before ${from} can't be told apart on this map: two entries in its colour key look the same`
    : said.length ? said.join("; and ") : "one of Ryagram's checks did not pass";
  const choices: string[] = [];
  if (early) choices.push(`keep the map and start at ${from}`);
  if (map) choices.push(start && end ? `use a line chart of ${start} to ${end} instead` : "use a line chart instead");
  if (map?.settings?.state_insets === true) choices.push("leave off the Alaska and Hawaii insets");
  if (map?.settings?.dot_value !== undefined && known.some((id) => CHECK_WORDS[id] === DOTS)) choices.push("draw the map without dots");
  if (!early) choices.push(map ? "keep the map and try other years" : "try other years");
  if (!map) choices.push("choose another dataset or another kind of picture");
  choices.push("leave it as it is for now");
  return { checks_ran: true, checks: known.map(spaced), what, choices,
    words: `What stopped it: ${what}. The person can choose: ${choices.map((c, i) => `${i + 1}) ${c}`).join("; ")}. A new contact sheet is what shows whether a choice passes.` };
}

interface JobLike { job_type: string; state: string; story_sha256?: string | null; error_detail?: string | null }
/** The check stop the SAVED story is still under: of the sheets and previews of exactly that story, the newest one that reached a verdict was stopped by a check. Only a finished one lifts the stop: a rerun
 *  that is queued, running, cancelled or failed has judged nothing. `jobs` are newest first, as the database sends them. */
export function unansweredStop<T extends JobLike>(view: { version: { story_sha256?: string | null }; jobs: readonly T[] }): T | null {
  const sha = view.version.story_sha256;
  if (!sha) return null;
  const last = view.jobs.find((j) => (j.job_type === "contact_sheet" || j.job_type === "preview") && j.story_sha256 === sha
    && (j.state === "complete" || (j.state === STOPPED && !DID_NOT_RUN.test(j.error_detail ?? ""))));
  return last && last.state === STOPPED ? last : null;
}

/** JSON with every object's keys in order, so a story read back from the database compares equal to the same story sent again. */
export function canonical(v: unknown): string {
  if (Array.isArray(v)) return `[${v.map(canonical).join(",")}]`;
  if (v && typeof v === "object") return `{${Object.keys(v as object).sort().map((k) => `${JSON.stringify(k)}:${canonical((v as Record<string, unknown>)[k])}`).join(",")}}`;
  return JSON.stringify(v) ?? "null";
}

/** What differs between the stopped story and the one that replaces it, in words. Only values the story schema has already checked are named. */
export function changesMade(before: unknown, after: unknown): string[] {
  const a = renderClips(before), b = renderClips(after), out: string[] = [];
  const fields: [string, (c: Clip) => unknown][] = [["dataset", (c) => c.dataset], ["view", (c) => c.view], ["start", (c) => c.start], ["end", (c) => c.end],
    ["Alaska and Hawaii insets", (c) => (c.settings?.state_insets === true ? "on" : "off")], ["dots", (c) => c.settings?.dot_value ?? "off"],
    ["one state", (c) => c.settings?.extent?.state ?? "off"], ["place level", (c) => c.settings?.level ?? "as before"]];
  for (let i = 0; i < Math.min(a.length, b.length); i++) {
    for (const [name, of] of fields) if (of(a[i]) !== of(b[i])) out.push(`${name} ${of(a[i])} to ${of(b[i])}`);
  }
  if (a.length !== b.length) out.push(`${a.length} drawn part${a.length === 1 ? "" : "s"} to ${b.length}`);
  return out.length ? out : ["other parts of the story, not the data, view or years"];
}
