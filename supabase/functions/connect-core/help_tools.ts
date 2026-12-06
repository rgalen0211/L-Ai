// get_help (CONNECT 2026-12-05, Ryan's idea: a person's own AI walks them through setup and problems; joint plan WORKER + WEB + CONNECT, proposals/HELP-SOURCE-JOINT-PLAN-1205.md).
// ONE source of words: help-source/setup-help.json (WORKER's), copied here as help_source.ts by tools/sync-help-source.mjs (a test fails on any difference); WEB builds the Help pages from the same json.
// WHAT THE TOOL IS: read-only, idempotent, no server call, no table, no account data, no project data, no network. It looks entries up in the bundled source and hands them back word for word.
// GUIDE ONLY: every answer says the steps are for the PERSON to do themselves. The connector has no tool that can run anything on a person's computer, and this one adds none.
// PRIVACY: the person may paste a message that holds a folder name. The message is used to pick entries and is never echoed back, stored or logged (the dispatcher logs only the tool name and the result code).
// NO INVENTION: when nothing matches, the answer is the source's own "still-stuck" entry plus the list of topics; no step is ever made up here.
import type { ToolDef, ToolResult } from "./types.ts";
import { HELP_SOURCE, type HelpEntry } from "./help_source.ts";

const obj = (properties: Record<string, unknown> = {}, required: string[] = []) => ({ type: "object", properties, required, additionalProperties: false });
const ok = (text: string, data?: Record<string, unknown>): ToolResult => ({ text, data });

export const HELP_PLATFORMS = ["windows", "mac"] as const;
export const HELP_MESSAGE_MAX = 300;
const STILL_STUCK_ID = "still-stuck";
const MAX_ENTRIES = 3;

/** lower case, every run of anything that is not a letter or a digit becomes one space (so case, spacing and punctuation never decide a match) */
export const norm = (s: string): string => s.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();

const wholeWord = (hay: string, needle: string): boolean => needle !== "" && (" " + hay + " ").includes(" " + needle + " ");

/** How well one entry fits a pasted message. A full on-screen sentence found in the message scores 3; a key phrase found scores 2; a message that is itself a long enough piece of an on-screen sentence scores 2. */
export function scoreEntry(e: HelpEntry, message: string): number {
  const m = norm(message);
  if (m === "") return 0;
  let best = 0;
  for (const s of e.see) { const n = norm(s); if (wholeWord(m, n)) best = Math.max(best, 3); else if (m.length >= 12 && wholeWord(n, m)) best = Math.max(best, 2); }
  for (const k of e.match) { const n = norm(k); if (wholeWord(m, n)) best = Math.max(best, 2); }
  return best;
}

const forPlatform = (e: HelpEntry, platform?: string) => !platform || e.platform === "both" || e.platform === platform;
const platformWord = (p: HelpEntry["platform"]) => (p === "windows" ? "Windows" : p === "mac" ? "Mac" : "Windows and Mac");

const render = (e: HelpEntry, n: number): string => {
  const lines = [`${n}. ${e.title} (${platformWord(e.platform)})`];
  if (e.kind === "if-you-see" && e.see.length) lines.push(`   If you see: ${e.see[0]}`);
  if (e.stop) lines.push("   This is a safety stop. Do not get around it; follow the steps, then write to us if it is still there.");
  e.steps.forEach((s, i) => lines.push(`   ${i + 1}. ${s}`));
  return lines.join("\n");
};

const view = (e: HelpEntry) => ({ id: e.id, title: e.title, topic: e.topic, platform: e.platform, kind: e.kind, stop: e.stop, see: e.see, steps: e.steps });                  // last_checked and see_source are the writers' own notes and name internal builds: they stay in the source and never reach the person's AI

const GUIDE_ONLY = "These steps are for the person to do themselves on their own computer, one at a time. Read them out in your own words and let them tell you what they see; do not run anything for them.";

export type HelpAnswer = { found: "entries" | "topics" | "none"; entries: HelpEntry[] };

/** The lookup alone (no formatting), exported for the tests. */
export function lookup(args: { topic?: string; platform?: string; message?: string }): HelpAnswer {
  const all = HELP_SOURCE.entries.filter((e) => e.id !== STILL_STUCK_ID && forPlatform(e, args.platform));
  const message = typeof args.message === "string" ? args.message : "";
  if (message.trim() !== "") {
    const scoped = args.topic ? all.filter((e) => e.topic === args.topic) : all;
    const rank = (list: HelpEntry[]) => list.map((e, i) => ({ e, s: scoreEntry(e, message), i })).filter((x) => x.s > 0).sort((a, b) => b.s - a.s || a.i - b.i).slice(0, MAX_ENTRIES);
    let scored = rank(scoped);
    if (!scored.length && args.topic) scored = rank(all);          // the words on the screen beat a topic guess (WORKER's probe, 12-05): a message the help knows is never answered "nothing matches" only because the AI guessed the topic wrong
    return scored.length ? { found: "entries", entries: scored.map((x) => x.e) } : { found: "none", entries: [] };
  }
  if (args.topic) {
    const e = all.filter((x) => x.topic === args.topic).slice(0, MAX_ENTRIES);
    return e.length ? { found: "entries", entries: e } : { found: "none", entries: [] };
  }
  return { found: "topics", entries: [] };
}

export function makeHelpTools(): ToolDef[] {
  const getHelp: ToolDef = {
    name: "get_help", title: "Help with setting up Ryagram", scope: "read", readOnly: true, idempotent: true,
    description: "Gives you the plain steps for a person who is installing, opening or signing in to the Ryagram desktop app, or who has met a message they do not understand (on Windows or on a Mac). "
      + "Pass what you know: topic (install, first-open, sign-in, model-download, folders, update, remove, report), platform (windows or mac), and message (the words the person sees on their screen, copied as they wrote them, at most 300 characters). "
      + "You get back up to three matching entries, each with numbered steps and, for a message, what to do when it appears, word for word from Ryagram's own help; with nothing to match you get the list of topics, and when nothing matches you are told so and given the Help page, never a guessed step. "
      + "THIS IS A GUIDE ONLY: read the steps to the person one at a time and let THEM do each one on their own computer. Never run a command for them, never tell them to turn off a security setting, and never ask them to paste a sign-in code or a password into the chat. "
      + "It reads nothing of the person's, stores nothing, and does not keep the message.",
    inputSchema: obj({
      topic: { type: "string", enum: HELP_SOURCE.topics, description: "What the person is doing: install, first-open, sign-in, model-download, folders, update, remove or report." },
      platform: { type: "string", enum: [...HELP_PLATFORMS], description: "windows or mac, when you know which computer they have." },
      message: { type: "string", maxLength: HELP_MESSAGE_MAX, description: "The words the person sees on their screen, as they wrote them (at most 300 characters). It is only used to pick the steps and is not kept." },
    }),
    async run(a) {
      const topic = typeof a.topic === "string" ? a.topic : undefined;
      const platform = typeof a.platform === "string" ? a.platform : undefined;
      const got = lookup({ topic, platform, message: typeof a.message === "string" ? a.message : undefined });
      const page = `The Help page: ${HELP_SOURCE.help_url}`;
      if (got.found === "entries") {
        const text = got.entries.map((e, i) => render(e, i + 1)).join("\n\n") + `\n\n${GUIDE_ONLY}\n${page}`;
        return ok(text, { found: "entries", entries: got.entries.map(view), help_url: HELP_SOURCE.help_url, source_version: HELP_SOURCE.version });
      }
      const stuck = HELP_SOURCE.entries.find((e) => e.id === STILL_STUCK_ID);
      if (got.found === "none" && stuck) {
        return ok(`Nothing in Ryagram's help matches that. Do not guess a step.\n\n${render(stuck, 1)}\n\n${GUIDE_ONLY}\n${page}`,
          { found: "none", entries: [view(stuck)], topics: HELP_SOURCE.topics, help_url: HELP_SOURCE.help_url, source_version: HELP_SOURCE.version });
      }
      const titles = HELP_SOURCE.entries.filter((e) => e.id !== STILL_STUCK_ID && forPlatform(e, platform)).map((e) => `- ${e.title} (topic ${e.topic}, ${platformWord(e.platform)})`).join("\n");
      return ok(`What would the person like help with? Ask them, then call get_help again with the topic or the words they see.\nTopics: ${HELP_SOURCE.topics.join(", ")}.\n${titles}\n\n${GUIDE_ONLY}\n${page}`,
        { found: "topics", topics: HELP_SOURCE.topics, titles: HELP_SOURCE.entries.filter((e) => e.id !== STILL_STUCK_ID && forPlatform(e, platform)).map((e) => ({ id: e.id, title: e.title, topic: e.topic, platform: e.platform })), help_url: HELP_SOURCE.help_url, source_version: HELP_SOURCE.version });
    },
  };
  return [getHelp];
}
