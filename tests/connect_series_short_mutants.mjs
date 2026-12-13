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
  ['RULE: a title card is ON unless the person says no', T, 'const titleCard = a.title_card === true;', 'const titleCard = a.title_card !== false;'],
  ['RULE: a card look is accepted with the card off', T, 'if (a.card_theme !== undefined && !titleCard) return bad(', 'if (false) return bad('],
  ['RULE: narration is ON unless the person says no', T, 'narration: wc.narration === true }', 'narration: wc.narration !== false }'],
  ['RULE: a phrase AND signature phrases together are accepted', T, 'if ((phrase === null) === !signatures) return bad(', 'if (phrase === null && !signatures) return bad('],
  ['RULE: neither a phrase nor signature phrases is accepted', T, 'if ((phrase === null) === !signatures) return bad(', 'if (phrase !== null && signatures) return bad('],
  ['RULE: one date alone is accepted', T, 'if (hasFrom !== hasTo) return bad(', 'if (false) return bad('],
  ['RULE: a date need not be a real YYYY-MM-DD day', T, 'if (hasFrom && (!isDate(wc.from_date) || !isDate(wc.to_date))) return bad(', 'if (false) return bad('],
  ['RULE: a range that ends before it starts is accepted', T, 'if (hasFrom && String(wc.from_date) > String(wc.to_date)) return bad(', 'if (false) return bad('],
  ['RULE: a day that does not exist (the 30th of February) is a day', T, 't.getUTCFullYear() === y && t.getUTCMonth() === m - 1 && t.getUTCDate() === d;', 'true;'],
  ['RULE: a speaker may be named twice', T, 'if (seen.has(e.toLowerCase())) return bad(', 'if (false) return bad('],
  ['RULE: an extra speaker may repeat the politician', T, 'const seen = new Set([politician.toLowerCase()]);', 'const seen = new Set<string>();'],
  ['RULE: any number of extra speakers', T, 'const MAX_EXTRA_SPEAKERS = 5;', 'const MAX_EXTRA_SPEAKERS = 50;'],
  ['RULE: word_counter fields are accepted on any template', T, 'if (wc !== undefined && template !== "word-counter") return bad(', 'if (false) return bad('],
  ['RULE: a word counter needs no word_counter fields', T, 'if (template === "word-counter" && wc === undefined) return bad(', 'if (false) return bad('],
  ['RULE: an AMV may carry a topic, a card or a caption', T, 'if (template === "amv" && (a.title_card !== undefined ||', 'if (false && (a.title_card !== undefined ||'],
  ['RULE: the music folder may also be a clip folder', T, 'if (folders.includes(music)) return bad(', 'if (false) return bad('],
  ['RULE: an AMV does not cut to the beat unless told to', T, 'cut_to_beat: am.cut_to_beat !== false }', 'cut_to_beat: am.cut_to_beat === true }'],
  ['RULE: amv fields are accepted on any template', T, 'if (am !== undefined && template !== "amv") return bad(', 'if (false) return bad('],
  // ---- paths, links, file names and file contents
  ['RULE: a folder may be named like a file', T, 'if (FILE_NAME.test(f)) return bad(', 'if (false) return bad('],
  ['RULE: the music folder may be a song file name', T, 'if (FILE_NAME.test(music)) return bad(', 'if (false) return bad('],
  ['RULE: a speaker may be named like a file', T, 'FILE_NAME.test(p.trim())', 'false'],
  ['RULE: new lines (a pasted file) are accepted in a text', T, 'if (hasControl(raw)) return "It holds', 'if (false) return "It holds'],
  ['RULE: a place on a computer is accepted in a text', T, 'if (looksLikePlace(raw)) return "It names', 'if (false) return "It names'],
  ['RULE: a link is accepted in a text', T, 'if (looksLikeLink(raw)) return "It holds a web address', 'if (false) return "It holds a web address'],
  ['RULE: a data blob is accepted in a text', T, 'if (DATA_BLOB.test(raw)) return "It looks like', 'if (false) return "It looks like'],
  ['RULE: the topic is not checked for a path or a link', T, '[["The topic", topicRaw], ', '['],
  ['RULE: the hook caption is not checked for a path or a link', T, '["The hook caption", hookRaw], ', ''],
  ['RULE: the note is not checked for a path or a link', T, ', ["The note", noteRaw || null]]', ']'],
  ['RULE: a hook caption may be longer than 90 letters', T, 'const HOOK_MAX = 90;', 'const HOOK_MAX = 120;'],
  ['RULE: a hook caption may be "part 2"', T, '/\\bpart\\s*[0-9]+\\b/i.test(hook) || ', ''],
  ['RULE: a hook caption may be a file name', T, '|| FILE_NAME.test(hook))) return bad(', '))) return bad('],
  ['RULE: a folder may be written "." or ".."', T, 'if (folders.some((f) => f === "." || f === "..")) return bad("A folder is a NAME', 'if (false) return bad("A folder is a NAME'],
  // ---- the person's own request
  ['RULE: the closed desktop app does not stop the request', T, '{ const gate = await noDesktopApp(ctx, "A series Short request", true); if (gate) return gate; }', ''],
  ['RULE: the daily limit is not applied to series requests', T, 'series.amv = { music_folder: music, cut_to_beat: am.cut_to_beat !== false };\n    }\n    if (!(await ctx.policy.hit(ctx.principal, "compilation_requests"', 'series.amv = { music_folder: music, cut_to_beat: am.cut_to_beat !== false };\n    }\n    if (false && !(await ctx.policy.hit(ctx.principal, "compilation_requests"'],
  // ---- the status
  ['RULE: a report\'s yes or no is read loosely (any text counts as yes)', T, 'hits_confirmed: typeof rr.hits_confirmed === "boolean" ? rr.hits_confirmed : null }', 'hits_confirmed: rr.hits_confirmed ? true : null }'],
  ['RULE: the whole report reaches the AI for a word counter (words and file names too)', T, '...(sr && sr.template === "word-counter" ? { hits: run.matches, hits_confirmed: run.hits_confirmed } : {}) }', '...(sr && sr.template === "word-counter" ? { hits: run.matches, hits_confirmed: run.hits_confirmed, ...rr } : {}) }'],
  ['RULE: every series status carries a hits line', T, 'const hitsWords = sr && sr.template === "word-counter" ?', 'const hitsWords = sr ?'],
  ['RULE: a report for an earlier request still shows hits', T, 'hitsLine(run && current ? run : null)', 'hitsLine(run)'],
  ['WORDS: unconfirmed hits are not said to need a person', T, 'not every hit is confirmed yet: a person has to check them in the Ryagram app before the Short can be shared', 'the hits are fine'],
  ['RULE: the hook caption is repeated back in the status', T, 'hook_caption: typeof r.hook_caption === "string" && r.hook_caption.length > 0,', 'hook_caption: typeof r.hook_caption === "string" && r.hook_caption.length > 0, hook_text: r.hook_caption,'],
  // ---- suggest_next_step
  ['RULE: the desktop app question offers Windows only', I, 'const APP_OPTIONS = ["yes, I have it on Windows", "yes, I have it on a Mac", "no, I don\'t have it yet"];', 'const APP_OPTIONS = ["yes, I have it on Windows", "no, I don\'t have it yet"];'],
  ['WORDS: the compilation app question says Windows only', I, 'A compilation is made on your own computer, from your own videos, by the Ryagram desktop app, on a Windows PC or a Mac.', 'A compilation is made on your own computer, from your own videos, by the Ryagram desktop app for Windows.'],
  ['WORDS: the series app question says Windows only', I, 'This is made on your own computer, from your own videos, by the Ryagram desktop app, on a Windows PC or a Mac.', 'This is made on your own computer, from your own videos, by the Ryagram desktop app for Windows.'],
  ['WORDS: the no-app answer says Windows only', I, 'A series Short or an AMV is made in the Ryagram desktop app (Windows or Mac),', 'A series Short or an AMV is made in the Ryagram desktop app for Windows,'],
  ['RULE: the series Short asks the app question again although it is known', I, 'if (k.have_app === undefined) {\n      return mk({ step: "app", asking: "have_app", ask: "This is made', 'if (true) {\n      return mk({ step: "app", asking: "have_app", ask: "This is made'],
  ['RULE: the series Short asks for the folders again although they are known', I, 'if (k.folders_named === undefined) {\n      return mk({ step: "folders", asking: "folders_named", ask: "Which folders of your videos or recipes should it use?', 'if (true) {\n      return mk({ step: "folders", asking: "folders_named", ask: "Which folders of your videos or recipes should it use?'],
  ['RULE: the template is asked again although it is known', I, 'if (t === undefined) {', 'if (true) {'],
  ['RULE: the card look is asked even when there is no title card', I, 'if (k.title_card === true && k.card_look === undefined) {', 'if (k.card_look === undefined) {'],
  ['RULE: the title card is never asked', I, 'if (k.title_card === undefined) {', 'if (false) {'],
  ['RULE: the hook line is never asked', I, 'if (k.hook_chosen === undefined) {', 'if (false) {'],
  ['RULE: the beat is never asked for an AMV', I, 'if (k.cut_to_beat === undefined) {', 'if (false) {'],
  ['RULE: the music folder is never asked for an AMV', I, 'if (k.music_named === undefined) {', 'if (false) {'],
  ['RULE: the speakers are never asked for a word counter', I, 'if (k.speakers_named === undefined) {', 'if (false) {'],
  ['RULE: the dates are never asked for a word counter', I, 'if (k.dates_chosen === undefined) {', 'if (false) {'],
  ['RULE: the phrase choice is never asked for a word counter', I, 'if (k.look_for === undefined) {', 'if (false) {'],
  ['RULE: the topic is asked of a word counter too', I, '} else if (k.topic_named === undefined) {', '}\n    if (k.topic_named === undefined) {'],
  ['WORDS: the speakers step no longer says never to suggest a pairing or a party', I, 'say: "Never suggest a pairing or a party: the person picks who is counted."', 'say: null'],
  ['RULE: a series field alone does not make the kind a series Short', I, 'if (k.template !== undefined || k.topic_named !== undefined ||', 'if (k.topic_named !== undefined ||'],
  ['RULE: the first question does not offer the series Short', I, '"a series Short or a music video (AMV) from my own videos", ', ''],
  ['RULE: a series Short with no desktop app is not told plainly', T, '(step.kind === "compilation" || step.kind === "series_short") &&', 'step.kind === "compilation" &&'],
  ['RULE: the narration reminder is dropped from the word counter\'s last step', I, '(word_counter: the politician, any other speakers, the dates if any, the phrase or find_signature_phrases; narration stays off unless they ask)', '(word_counter: the politician)'],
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
