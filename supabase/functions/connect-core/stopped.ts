// CONNECT 12-24 (Ryan): a sheet or preview that one of Ryagram's checks stopped is explained in plain words with what the person can choose, and the story is never changed to get
// around it unless the person chose that. Pure functions: nothing here reads the database, saves or starts anything.
import { TEMPLATES } from "../_shared/templates.ts";
import { CHECK_SENTENCES } from "./check_sentences.ts";

export { CHECK_SENTENCES };

export const STOPPED = "editorial_action_required";
/** The worker's own lines for a stop that is NOT the story's fault: the checks never ran (ryagram/worker/worker.py gate_message). */
const DID_NOT_RUN = /did not run|local-only override/i;
const OVERRIDE = /local-only override/i;
/** The checks did not run at all: the render machine's fault, never the story's. */
export const machineFault = (detail: string | null | undefined): boolean => /did not run/i.test(String(detail ?? ""));
/** The worker's line when it names no check at all. */
const NAMES_NONE = /^\s*(?:\d+ of the film's|the film's) checks failed\.?\s*$/i;

/** The checks the person can answer with "draw the map without dots". */
const DOT_CHECKS = new Set(["dot_channel_viability", "dot_change_perceptibility", "dot_fill_share"]);
const spaced = (id: string) => id.replace(/_/g, " ");
const literal = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
/** Every way a detail can name a check (the worker's sentence, or the id an older worker wrote), longest first so a name inside a longer one is not read as a second check. */
const NAMES = Object.entries(CHECK_SENTENCES)
  .flatMap(([id, sentences]) => [...sentences.map((s) => ({ name: s.toLowerCase(), id, sentence: s })), { name: spaced(id), id, sentence: sentences[0] }])
  .sort((a, b) => b.name.length - a.name.length)
  .map((n) => ({ ...n, find: new RegExp(`(?<![a-z0-9])${literal(n.name)}(?![a-z0-9])`, "g") }));

/** The checks a job's detail names (with each one's own sentence), how many more the worker counted without naming, and whether anything else is listed. The detail is untrusted text, so none of its own
 *  words are ever repeated from here: only the sentences in CHECK_SENTENCES and the count. */
export function failedChecks(detail: string | null | undefined): { known: string[]; sentences: string[]; more: number; other: boolean } {
  const text = String(detail ?? "").slice(0, 1500).toLowerCase().replace(/_/g, " ");
  const list = /checks? failed:([^.\n]*)/.exec(text)?.[1];
  let more = 0;
  let rest = (list ?? text).replace(/\(clip [^)]*\)/g, " ").replace(/\band (\d{1,3}) more\b/g, (_, n: string) => { more = Number(n); return " "; });
  const found: { at: number; id: string; sentence: string }[] = [];
  for (const { id, sentence, find } of NAMES) rest = rest.replace(find, (hit: string, at: number) => { found.push({ at, id, sentence }); return ";".repeat(hit.length); });
  found.sort((a, b) => a.at - b.at);
  return { known: [...new Set(found.map((f) => f.id))], sentences: [...new Set(found.map((f) => f.sentence))], more, other: list !== undefined && rest.replace(/[;,\s]/g, "") !== "" };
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

/** `in_job`: the stopped job's own line says something that is not repeated here, so job_status is worth pointing at. */
export interface Stop { checks_ran: boolean; checks: string[]; what: string; choices: string[]; words: string; in_job: boolean }

/** What stopped it and what the person can choose. `story` is the story that was stopped, or null when it is no longer the saved one. */
export function explainStop(detail: string | null | undefined, story: unknown): Stop {
  if (OVERRIDE.test(String(detail ?? ""))) {
    return { checks_ran: false, checks: [], what: "the film carried a setting the web never accepts", choices: ["leave it as it is for now"], in_job: false,
      words: "What happened: the film carried a setting that the web never accepts, so it was not delivered. Nothing is known to be wrong with the story." };
  }
  if (DID_NOT_RUN.test(String(detail ?? ""))) {
    return { checks_ran: false, checks: [], what: "the checks could not run", choices: ["run the same story again later", "leave it as it is for now"], in_job: false,
      words: "What happened: the checks could not run, so nothing is known to be wrong with the story." };
  }
  const { known, sentences, more, other } = failedChecks(detail);
  const clips = renderClips(story);
  const map = clips.find((c) => c.view === "map" || c.view === "globe");
  const from = map?.view === "map" ? templateStart(map.dataset) : null;
  const start = year(map?.start), end = year(map?.end);
  const early = from !== null && start !== null && start < from;
  const legend = CHECK_SENTENCES.legend_separability[0];
  const said = sentences.map((s) => (early && s === legend ? `years before ${from} can't be told apart on this map: two entries in its key look the same colour` : s));
  const unnamed = more + (other ? 1 : 0);
  if (said.length && unnamed) said.push(unnamed === 1 ? "another check did not pass as well" : `${unnamed} more checks did not pass as well`);
  const silent = !String(detail ?? "").trim() || NAMES_NONE.test(String(detail));
  const what = said.length ? said.join("; and ") : silent ? "Ryagram did not say which check it was" : "one of Ryagram's checks did not pass";
  const choices: string[] = [];
  if (early) choices.push(`keep the map and start at ${from}`);
  if (map) choices.push(start && end ? `use a line chart of ${start} to ${end} instead` : "use a line chart instead");
  if (map?.settings?.state_insets === true) choices.push("leave off the Alaska and Hawaii insets");
  if (map?.settings?.dot_value !== undefined && known.some((id) => DOT_CHECKS.has(id))) choices.push("draw the map without dots");
  if (!early) choices.push(map ? "keep the map and try other years" : "try other years");
  if (!map) choices.push("choose another dataset or another kind of picture");
  choices.push("leave it as it is for now");
  return { checks_ran: true, checks: known.map(spaced), what, choices, in_job: !known.length && !silent,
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
