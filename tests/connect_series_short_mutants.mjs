// Must-fail proof for tests/connect-series-short.test.mjs (CONNECT 12-13): each mutant breaks ONE thing in a scratch copy of the connector code (the series Short tool, the status, the intake) and the suites
// must then FAIL. A baseline run on the unbroken copy must PASS first, and every text must occur exactly once (all of them are checked before the first run). A nonzero exit that is not a test failure is
// "ran badly", not "caught". The original files are never touched: every mutant is planted in the scratch copy only (the one target file is put back from the tree before each mutant).
// Run: node tests/connect_series_short_mutants.mjs   (exit 0 only when every mutant is caught). One runner at a time per tree; TEMP on D:.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = process.env.MUT_SCRATCH || path.join(os.tmpdir(), `ryagram-mut-series-short-${process.pid}`);
const C = 'supabase/functions/connect-core/';
const I = C + 'intake.ts', T = C + 'tools.ts';
const SUITES = ['tests/connect-series-short.test.mjs', 'tests/connect-intake.test.mjs'];
const mutants = [
  // ---- the request: the template and its own fields
  ['RULE: a title card is ON unless the person says no', T, 'let titleCard = a.title_card === true;', 'let titleCard = a.title_card !== false;'],
  ['RULE: a hook caption is ON unless the person says no', T, 'const hookCaption = a.hook_caption === true;', 'const hookCaption = a.hook_caption !== false;'],
  ['RULE: a hook caption needs no hook', T, 'if (hookCaption && a.hook === undefined && !isWc) return bad(', 'if (false) return bad('],
  ['RULE: a western look is added to the six', T, 'export const TITLE_LOOKS = ["sunny", "history", "cooking", "counter", "science", "plain"] as const;', 'export const TITLE_LOOKS = ["sunny", "history", "cooking", "counter", "science", "plain", "western"] as const;'],
  ['RULE: a look is dropped from the six', T, 'export const TITLE_LOOKS = ["sunny", "history", "cooking", "counter", "science", "plain"] as const;', 'export const TITLE_LOOKS = ["sunny", "history", "cooking", "counter", "science"] as const;'],
  ['RULE: a word counter is given a look of its own choosing', T, 'if (isWc && a.title_look !== undefined) return bad(', 'if (false) return bad('],
  ['RULE: a word counter may carry a topic or folders', T, 'if (isWc && (a.topic !== undefined || a.folders !== undefined)) return bad(', 'if (false) return bad('],
  ['RULE: narration is spoken without the title card (the card is not turned on)', T, 'if (narration && !titleCard) { titleCard = true; series.title_card = true;', 'if (false) { titleCard = true; series.title_card = true;'],
  ['WORDS: the turned-on title card is not said', T, ' A narration line is spoken over the title card, so the title card is on.', ''],
  ['RULE: a phrase AND signature together are accepted', T, 'if ((phrase === null) === !signature) return bad(', 'if (phrase === null && !signature) return bad('],
  ['RULE: neither a phrase nor signature is accepted', T, 'if ((phrase === null) === !signature) return bad(', 'if (phrase !== null && signature) return bad('],
  ['RULE: signature phrases for several politicians at once', T, 'if (signature && people.length !== 1) return bad(', 'if (false) return bad('],
  ['RULE: a date that is not a year, month or day is accepted', T, 'if ((wc.date_from !== undefined && !lo) || (wc.date_to !== undefined && !hi)) return bad(', 'if (false) return bad('],
  ['RULE: a range that ends before it starts is accepted', T, 'if (lo && hi && lo.lo > hi.hi) return bad(', 'if (false) return bad('],
  ['RULE: a range compares the first days (a month end is not read as the month end)', T, 'if (lo && hi && lo.lo > hi.hi) return bad(', 'if (lo && hi && lo.lo > hi.lo) return bad('],
  ['RULE: a year before 1900 is a date', T, 'if (y < 1900 || y > 2099) return null;', 'if (y > 2099) return null;'],
  ['RULE: the year 2100 is a date (the engine stops at 2099)', T, 'if (y < 1900 || y > 2099) return null;', 'if (y < 1900 || y > 2100) return null;'],
  ['WORDS: the date words still say 2100', T, 'between 1900 and 2099.");', 'between 1900 and 2100.");'],
  ['RULE: a month 13 is a month', T, 'if (mo < 1 || mo > 12) return null;', 'if (mo < 1) return null;'],
  ['RULE: the 30th of February is a day', T, 'if (d < 1 || d > last) return null;', 'if (d < 1 || d > 31) return null;'],
  ['RULE: a month ends on the 31st', T, 'const last = new Date(Date.UTC(y, mo, 0)).getUTCDate();', 'const last = 31;'],
  ['RULE: a politician may be named twice', T, 'if (seen.has(p.toLowerCase())) return bad(', 'if (false) return bad('],
  ['RULE: any number of politicians', T, 'const MAX_POLITICIANS = 6;', 'const MAX_POLITICIANS = 60;'],
  ['RULE: word_counter fields are accepted on any template', T, 'if (wc !== undefined && !isWc) return bad(', 'if (false) return bad('],
  ['RULE: a word counter needs no word_counter fields', T, 'if (isWc && wc === undefined) return bad(', 'if (false) return bad('],
  ['RULE: an AMV may carry a topic, a card, a look or a hook', T, 'if (isAmv && (a.title_card !== undefined ||', 'if (false && (a.title_card !== undefined ||'],
  ['RULE: the music folder may also be a clip folder', T, 'if (folders.includes(music)) return bad(', 'if (false) return bad('],
  ['RULE: an AMV does not cut to the beat unless told to', T, 'cut_to_beat: am.cut_to_beat !== false }', 'cut_to_beat: am.cut_to_beat === true }'],
  ['RULE: amv fields are accepted on any template', T, 'if (am !== undefined && !isAmv) return bad(', 'if (false) return bad('],
  ['RULE: a Short with no folders is accepted', T, 'if (!isWc && !folders.length) return bad(', 'if (false) return bad('],
  // ---- paths, links, file names and file contents
  ['RULE: a folder may be named like a file', T, 'if (FILE_NAME.test(f)) return bad(', 'if (false) return bad('],
  ['RULE: the music folder may be a song file name', T, 'if (FILE_NAME.test(music)) return bad(', 'if (false) return bad('],
  ['RULE: a politician may be named like a file', T, 'FILE_NAME.test(p.trim())', 'false'],
  ['RULE: new lines (a pasted file) are accepted in a text', T, 'if (hasControl(raw)) return "It holds', 'if (false) return "It holds'],
  ['RULE: a place on a computer is accepted in a text', T, 'if (looksLikePlace(raw)) return "It names', 'if (false) return "It names'],
  ['RULE: a link is accepted in a text', T, 'if (looksLikeLink(raw)) return "It holds a web address', 'if (false) return "It holds a web address'],
  ['RULE: a data blob is accepted in a text', T, 'if (DATA_BLOB.test(raw)) return "It looks like', 'if (false) return "It looks like'],
  ['RULE: the topic is not checked for a path or a link', T, '[["The topic", topicRaw], ', '['],
  ['RULE: the hook is not checked for a path or a link', T, '["The hook", hookRaw], ', ''],
  ['RULE: the note is not checked for a path or a link', T, '["The note", noteRaw || null], ', ''],
  ['RULE: the narration line is not checked for a path or a link', T, ', ["The narration line", narrRaw]]', ']'],
  ['RULE: the phrase is not checked for a path or a link', T, 'if (phraseRaw !== null) { const why = notWords(phraseRaw);', 'if (false) { const why = notWords(phraseRaw as string);'],
  ['RULE: a hook may be longer than 90 letters', T, 'const HOOK_MAX = 90;', 'const HOOK_MAX = 120;'],
  ['RULE: a hook may be "part 2"', T, '/\\bpart\\s*[0-9]+\\b/i.test(hook) || ', ''],
  ['RULE: a hook may be a file name', T, '|| FILE_NAME.test(hook))) return bad(', '))) return bad('],
  ['RULE: a folder may be written "." or ".."', T, 'if (folders.some((f) => f === "." || f === "..")) return bad("A folder is a NAME', 'if (false) return bad("A folder is a NAME'],
  // ---- the person's own request
  ['RULE: the closed desktop app does not stop the request', T, '{ const gate = await noDesktopApp(ctx, "A series Short request", true); if (gate) return gate; }', ''],
  ['RULE: the daily limit is not applied to series requests', T, 'series.amv = { music_folder: music, cut_to_beat: am.cut_to_beat !== false };\n    }\n    if (!(await ctx.policy.hit(ctx.principal, "compilation_requests"', 'series.amv = { music_folder: music, cut_to_beat: am.cut_to_beat !== false };\n    }\n    if (false && !(await ctx.policy.hit(ctx.principal, "compilation_requests"'],
  // ---- the status
  ['RULE: a report\'s yes or no is read loosely (any text counts as yes)', T, 'hits_confirmed: typeof rr.hits_confirmed === "boolean" ? rr.hits_confirmed : null }', 'hits_confirmed: rr.hits_confirmed ? true : null }'],
  ['RULE: the whole report reaches the AI for a word counter (words and file names too)', T, '{ hits: run.matches, hits_confirmed: run.hits_confirmed } : {}) }', '{ hits: run.matches, hits_confirmed: run.hits_confirmed, ...rr } : {}) }'],
  ['RULE: every series status carries a hits line', T, 'const hitsWords = sr && sr.template === "word-counter" ?', 'const hitsWords = sr ?'],
  ['RULE: a report for an earlier request still shows hits', T, 'hitsLine(run && current ? run : null)', 'hitsLine(run)'],
  ['WORDS: unconfirmed hits are not said to need a person', T, 'not every hit is confirmed yet: a person has to check them in the Ryagram app before the Short can be shared', 'the hits are fine'],
  ['RULE: the hook is repeated back in the status', T, 'hook: typeof r.hook === "string" && r.hook.length > 0,', 'hook: typeof r.hook === "string" && r.hook.length > 0, hook_text: r.hook,'],
  ['RULE: the politicians\' names are repeated back in the status', T, 'politicians: w && Array.isArray(w.politician) ? Math.min(w.politician.length, MAX_POLITICIANS) : 0,', 'politicians: w && Array.isArray(w.politician) ? Math.min(w.politician.length, MAX_POLITICIANS) : 0, names: w ? w.politician : null,'],
  // ---- suggest_next_step
  ['RULE: the desktop app question offers Windows only', I, 'const APP_OPTIONS = ["yes, I have it on Windows", "yes, I have it on a Mac", "no, I don\'t have it yet"];', 'const APP_OPTIONS = ["yes, I have it on Windows", "no, I don\'t have it yet"];'],
  ['WORDS: the compilation app question says Windows only', I, 'A compilation is made on your own computer, from your own videos, by the Ryagram desktop app, on a Windows PC or a Mac.', 'A compilation is made on your own computer, from your own videos, by the Ryagram desktop app for Windows.'],
  ['WORDS: the series app question says Windows only', I, 'This is made on your own computer, from your own videos, by the Ryagram desktop app, on a Windows PC or a Mac.', 'This is made on your own computer, from your own videos, by the Ryagram desktop app for Windows.'],
  ['WORDS: the no-app answer says Windows only', I, 'A series Short or an AMV is made in the Ryagram desktop app (Windows or Mac),', 'A series Short or an AMV is made in the Ryagram desktop app for Windows,'],
  ['RULE: the series Short asks the app question again although it is known', I, 'if (k.have_app === undefined) {\n      return mk({ step: "app", asking: "have_app", ask: "This is made', 'if (true) {\n      return mk({ step: "app", asking: "have_app", ask: "This is made'],
  ['RULE: the series Short asks for the folders again although they are known', I, 'if (t !== "word-counter" && k.folders_named === undefined) {', 'if (t !== "word-counter") {'],
  ['RULE: a word counter is asked for folders', I, 'if (t !== "word-counter" && k.folders_named === undefined) {', 'if (k.folders_named === undefined) {'],
  ['RULE: the template is asked again although it is known', I, 'if (t === undefined) {', 'if (true) {'],
  ['RULE: the look is asked even when there is no title card', I, 'if (k.title_card === true && t !== "word-counter" && k.title_look === undefined) {', 'if (t !== "word-counter" && k.title_look === undefined) {'],
  ['RULE: a word counter is asked for a look', I, 'if (k.title_card === true && t !== "word-counter" && k.title_look === undefined) {', 'if (k.title_card === true && k.title_look === undefined) {'],
  ['RULE: the title card is never asked', I, 'if (k.title_card === undefined) {', 'if (false) {'],
  ['RULE: the hook caption is never asked', I, 'if (k.hook_caption === undefined) {', 'if (false) {'],
  ['RULE: the hook line is asked although no caption is wanted', I, 'if (k.hook_caption === true && t !== "word-counter" && k.hook_named === undefined) {', 'if (t !== "word-counter" && k.hook_named === undefined) {'],
  ['RULE: the beat is never asked for an AMV', I, 'if (k.cut_to_beat === undefined) {', 'if (false) {'],
  ['RULE: the music folder is never asked for an AMV', I, 'if (k.music_named === undefined) {', 'if (false) {'],
  ['RULE: the politicians are never asked for a word counter', I, 'if (k.speakers_named === undefined) {', 'if (false) {'],
  ['RULE: the dates are never asked for a date range container', I, 'if (k.dates_chosen === undefined && k.container_kind !== "speedrun" && (k.container_kind === "dates" ||', 'if (false && (k.container_kind === "dates" ||'],
  ['RULE: the phrase choice is never asked for a word counter', I, 'if (k.look_for === undefined) {', 'if (false) {'],
  ['RULE: the topic is asked of a word counter too', I, '} else if (k.topic_named === undefined) {', '}\n    if (k.topic_named === undefined) {'],
  ['WORDS: the politician step no longer says never to suggest a pairing or a party', I, 'Never suggest a pairing or a party: the person picks who is counted.', 'The person picks who is counted.'],
  ['WORDS: the phrase step no longer says signature is for one politician', I, 'say: "Signature phrases are found for one politician at a time, and the person picks one in the app."', 'say: null'],
  ['RULE: the look list offers a look AUTOPILOT does not have', I, 'export const TITLE_LOOKS = ["sunny", "history", "cooking", "counter", "science", "plain"] as const;', 'export const TITLE_LOOKS = ["sunny", "history", "cooking", "counter", "science", "plain", "western"] as const;'],
  ['RULE: a series field alone does not make the kind a series Short', I, 'if (k.template !== undefined || k.topic_named !== undefined ||', 'if (k.topic_named !== undefined ||'],
  ['RULE: the first question does not offer the series Short', I, '"a series Short or a music video (AMV) from my own videos", ', ''],
  ['RULE: a series Short with no desktop app is not told plainly', T, '(step.kind === "compilation" || step.kind === "series_short") &&', 'step.kind === "compilation" &&'],
  ['WORDS: the word counter\'s last step no longer says no topic and no folders', I, 'no topic and no folders; a custom hook must contain the container\'s words (for a speed run: under a minute); context_tail true only if they said yes, never with speedrun:60; add_narration', 'no topic and no folders; add_narration'],
  // ---- the container (AUTOPILOT 4b16d850)
  ['RULE: a term or a campaign of another politician is accepted', T, 'if (!own.includes(rest)) return no(', 'if (!Object.hasOwn(table, rest)) return no('],
  ['RULE: a term or a campaign for several politicians is accepted', T, 'if (people.length !== 1) return no(`A ${kind} belongs', 'if (false) return no(`A ${kind} belongs'],
  ['RULE: an event set is dropped', T, '"troops": "speeches to the troops",', ''],
  ['RULE: an event set is added', T, '"weekly-address": "Weekly Addresses", "rallies"', '"weekly-address": "Weekly Addresses", "parades": "parades", "rallies"'],
  ['RULE: an event set that is not AUTOPILOT\'s is accepted', T, 'if (!Object.hasOwn(CONTAINER_EVENT_SETS, name)) return no(', 'if (false) return no('],
  ['RULE: a term is given other words', T, '"trump-1": "first term",', '"trump-1": "term",'],
  ['RULE: a campaign is given other words', T, '"trump-2020": "2020 campaign",', '"trump-2020": "campaign",'],
  ['RULE: a container with a date range is accepted without signature', T, 'if ((lo || hi) && !signature) return bad("A container sets', 'if (false) return bad("A container sets'],
  ['RULE: signature phrases may not read a date range with a container', T, 'if ((lo || hi) && !signature) return bad("A container sets', 'if (lo || hi) return bad("A container sets'],
  ['RULE: a date range of more than a year is a container', T, ') / 86400000 > CONTAINER_MAX_DAYS)', ') / 86400000 > 4000)'],
  ['RULE: a year and a day is a container', T, 'export const CONTAINER_MAX_DAYS = 366;', 'export const CONTAINER_MAX_DAYS = 367;'],
  ['RULE: one end of a date range is a container', T, 'if (!(lo && hi)) return bad("A date range with no container needs both', 'if (false) return bad("A date range with no container needs both'],
  ['RULE: a whole-year range is titled by its first day', T, 'must = lo.lo === `${y0}-01-01` && hi.hi === `${y0}-12-31` ? y0 : fmtDate(lo.lo);', 'must = fmtDate(lo.lo);'],
  ['RULE: a range is titled by the year only', T, ': fmtDate(lo.lo);', ': y0;'],
  ['RULE: a custom title need not contain the container\'s words', T, 'if (hook !== null && must !== null && !hook.toLowerCase()', 'if (false && hook !== null && must !== null && !hook.toLowerCase()'],
  ['RULE: the title check is case sensitive', T, '!hook.toLowerCase().includes(must.toLowerCase())', '!hook.includes(must)'],
  ['RULE: a custom title is accepted with no container', T, 'if (hook !== null && must === null) return bad(', 'if (false) return bad('],
  ['RULE: the open request is not marked open', T, 'containerOpen = containerRaw === null && must === null;', 'containerOpen = false;'],
  ['WORDS: the open request no longer says never to choose one', T, " Do not choose one for them.\";\n", "\";\n"],
  ['RULE: the status shows a container that is not AUTOPILOT\'s shape', T, 'w.container.length <= CONTAINER_MAX && CONTAINER_FORMAT.test(w.container) ? w.container : null', 'w.container.length <= CONTAINER_MAX ? w.container : null'],
  ['RULE: a date range request is shown as open', T, '&& !(typeof w.date_from === "string" && typeof w.date_to === "string" && w.signature !== true), context_tail:', ', context_tail:'],
  ['RULE: the container is saved even when it is not given (a guess)', T, '...(containerRaw !== null ? { container: containerRaw } : {}), ...(wc.date_from', '...({ container: containerRaw ?? "year:2020" }), ...(wc.date_from'],
  ['RULE: the intake never asks for the container', I, 'if (k.container_kind === undefined) {\n        const sig', 'if (false) {\n        const sig'],
  ['RULE: signature phrases are offered a date range as a container', I, '...(sig ? [] : ["a date range of at most one year"]), "a speed run', '"a date range of at most one year", "a speed run'],
  ['RULE: the intake offers no way to say they are unsure', I, ', "I\'m not sure: show me what my library has"],', '],'],
  ['WORDS: the intake no longer says never to guess a container', I, 'NEVER guess or choose one for the person. ', ''],
  ['WORDS: the intake no longer says the app lists what the library supports', I, 'which only the Ryagram app can see: it lists the ones their library supports, with hit counts and seconds, whenever no container is named, and makes nothing until they pick. ', ''],
  ['RULE: the dates are asked for every container with signature phrases, even when open', I, '(k.look_for === "signature" && k.container_kind !== "open")', 'k.look_for === "signature"'],
  ['RULE: the dates are asked for every container', I, 'k.dates_chosen === undefined && k.container_kind !== "speedrun" && (k.container_kind === "dates" || (k.look_for === "signature" && k.container_kind !== "open"))', 'k.dates_chosen === undefined'],
  // ---- a speed run and the context tail (AUTOPILOT 9013ac48, 12-14)
  ['RULE: a speed run is for several politicians', T, 'if (people.length !== 1) return no("A speed run is one politician.");', ''],
  ['RULE: a speed run may be any number of seconds', T, '|speedrun:60)$/;', '|speedrun:[0-9]+)$/;'],
  ['WORDS: a speed run is not under a minute', T, 'export const CONTAINER_SPEEDRUNS: Readonly<Record<string, string>> = { "60": "under a minute" };', 'export const CONTAINER_SPEEDRUNS: Readonly<Record<string, string>> = { "60": "in a minute" };'],
  ['RULE: a speed run takes the AI\'s dates', T, 'if (speed && (lo || hi)) return bad(', 'if (false) return bad('],
  ['RULE: a speed run takes the context tail', T, 'if (speed && wc.context_tail === true) return bad(', 'if (false) return bad('],
  ['RULE: the schema does not know speedrun:60', T, '|events:[a-z-]+(/(19|20)[0-9]{2})?|speedrun:60)$", description:', '|events:[a-z-]+(/(19|20)[0-9]{2})?)$", description:'],
  ['RULE: the context tail is a field the schema does not have', T, '      context_tail: { type: "boolean", description: "Each clip runs on', '      context_tail_x: { type: "boolean", description: "Each clip runs on'],
  ['RULE: the context tail is turned on by a generic phrase', T, 'const contextTail = wc.context_tail === true;', 'const contextTail = wc.context_tail === true || (phrase !== null && genericPhrase(phrase));'],
  ['RULE: the context tail is always stored', T, '...(wc.context_tail !== undefined ? { context_tail: contextTail } : {}), ...(narration', '...({ context_tail: contextTail }), ...(narration'],
  ['RULE: the context tail is stored on when it was asked off', T, '{ context_tail: contextTail } : {}), ...(narration', '{ context_tail: true } : {}), ...(narration'],
  ['RULE: a phrase is suggested the tail when it is not generic', T, 'contextTailSuggested = !contextTail && phrase !== null && !(containerRaw ?? "").startsWith("speedrun:") && genericPhrase(phrase);', 'contextTailSuggested = !contextTail && phrase !== null && !(containerRaw ?? "").startsWith("speedrun:");'],
  ['RULE: a speed run is suggested the tail', T, ' && !(containerRaw ?? "").startsWith("speedrun:") && genericPhrase(phrase);', ' && genericPhrase(phrase);'],
  ['RULE: the tail is suggested when it is already on', T, 'contextTailSuggested = !contextTail && phrase !== null', 'contextTailSuggested = phrase !== null'],
  ['WORDS: the AI is not told to leave the tail off until the person says yes', T, ' It stays off until they say yes: ask them, and do not turn it on for them.', ''],
  ['WORDS: a context tail that is on is not said', T, ' Context tail is on: each clip runs on to the end of its sentence, at most 6 seconds.', ''],
  ['RULE: sure is not a generic word', T, 'const WC_GENERIC = new Set("make sure promise', 'const WC_GENERIC = new Set("make promise'],
  ['RULE: we is not a small word', T, 'i you he she we they', 'i you he she they'],
  ['RULE: an empty phrase is generic', T, 'return ws.length > 0 && ws.every(', 'return ws.every('],
  ['RULE: one other word still counts as generic', T, '.every((w) => WC_STOP.has(w) || WC_GENERIC.has(w))', '.some((w) => WC_STOP.has(w) || WC_GENERIC.has(w))'],
  ['RULE: the status never shows the context tail', T, 'context_tail: !!w && w.context_tail === true, looks_for:', 'context_tail: false, looks_for:'],
  ['WORDS: the status line does not say the context tail is on', T, '${sr.context_tail ? ", context tail on" : ""}', ''],
  ['RULE: the intake does not know a speed run', I, '"dates", "speedrun", "open"] as const;', '"dates", "open"] as const;'],
  ['RULE: the intake asks the speed run for a context tail', I, 'if (k.context_tail === undefined && k.container_kind !== "speedrun") {', 'if (k.context_tail === undefined) {'],
  ['RULE: the intake never asks about the context tail', I, 'if (k.context_tail === undefined && k.container_kind !== "speedrun") {', 'if (false) {'],
  ['RULE: the intake lets a speed run and a context tail go together', I, 'if (k.container_kind === "speedrun" && k.context_tail === true) {', 'if (false) {'],
  ['RULE: a context tail alone is not a series Short', I, '|| k.container_kind !== undefined || k.context_tail !== undefined || k.music_named', '|| k.container_kind !== undefined || k.music_named'],
  ['WORDS: the intake no longer says the person decides the context tail', I, ' The person decides; never turn it on for them.', ''],
  ['WORDS: the intake no longer says what a speed run is', I, ' A speed run (speedrun:60) is a time limit instead:', ' A time limit instead:'],
  ['WORDS: the last step does not say context_tail is the person\'s yes', I, ' context_tail true only if they said yes, never with speedrun:60;', ''],
];

const copy = (rel) => { fs.mkdirSync(path.dirname(path.join(scratch, rel)), { recursive: true }); fs.cpSync(path.join(root, rel), path.join(scratch, rel), { recursive: true }); };
function fresh() {
  fs.rmSync(scratch, { recursive: true, force: true });
  for (const rel of ['supabase/functions', 'tests/data', 'node_modules', 'package.json', ...SUITES]) if (fs.existsSync(path.join(root, rel))) copy(rel);
}
function run() {
  const r = spawnSync(process.execPath, ['--test', '--test-timeout=120000', ...SUITES], { cwd: scratch, encoding: 'utf8', timeout: 300000, killSignal: 'SIGKILL' });
  const out = String(r.stdout) + String(r.stderr);
  return { pass: r.status === 0, ranBadly: !!r.error || !new RegExp(String.fromCharCode(0x2139) + ' tests [0-9]+').test(out), out };
}

// every text must occur exactly once, checked before anything runs
let bad = 0;
for (const [name, rel, from] of mutants) {
  const n = fs.readFileSync(path.join(root, rel), 'utf8').replace(/\r\n/g, '\n').split(from).length - 1;
  if (n !== 1) { bad++; console.log(`BAD MUTANT (text occurs ${n} times): ${name}`); }
}
if (bad) process.exit(2);

fresh();
const base = run();
if (!base.pass || base.ranBadly) { console.log('BASELINE FAILS (nothing proved)'); console.log(base.out.slice(-1500)); process.exit(2); }
console.log('baseline passes');
let missed = 0;
for (const [name, rel, from, to] of mutants) {
  copy(rel);                                                                         // the target file back from the tree: one fault at a time
  const f = path.join(scratch, rel);
  const s = fs.readFileSync(f, 'utf8').replace(/\r\n/g, '\n');
  fs.writeFileSync(f, s.split(from).join(to));                                       // split/join, never String.replace: a dollar sign in the new text stays a dollar sign
  const r = run();
  copy(rel);
  if (r.ranBadly) { console.log(`RAN BADLY: ${name}`); console.log(r.out.slice(-600)); process.exit(2); }
  if (r.pass) { missed++; console.log(`MISSED  ${name}`); } else console.log(`caught  ${name}`);
}
fs.rmSync(scratch, { recursive: true, force: true });
console.log(missed ? `${missed} mutant(s) MISSED` : `all ${mutants.length} mutants caught`);
process.exit(missed ? 1 : 0);
