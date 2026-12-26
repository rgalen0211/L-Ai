// Must-fail proof for the Community v1 pages (assets/community-v1.js) and tests/community-v1-1221.test.mjs. WEB 12-21.
// Each mutant breaks ONE thing in a scratch copy of the page script (never in this tree) and the test file, pointed at that copy through RYAGRAM_V1_JS, must then FAIL with at least
// one failing case. A baseline run on the unbroken script must PASS first, and every text must occur exactly once. A run that dies without a test failing (a crash, a syntax error) is
// "ran badly", not "caught". Run: node tests/community_v1_mutants.mjs   (exit 0 only when every mutant is caught). One runner at a time per tree. Scratch: MUT_SCRATCH, else TEMP.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = process.env.MUT_SCRATCH || path.join(os.tmpdir(), `ryagram-mut-community-v1-${process.pid}`);
const SRC = path.join(root, 'assets', 'community-v1.js');
const text = fs.readFileSync(SRC, 'utf8').replace(/\r\n/g, '\n');
const mutants = [
  // the six the paste names
  ['a waiting post is shown: the page guard on a post that is not public is gone', "if (p.status !== undefined && p.status !== 'public') return null;", ''],
  ["wrong item_kind on a film or video report: every card is reported as a recipe", "const itemKind = p.kind === 'recipe' ? 'recipe' : 'media';", "const itemKind = 'recipe';"],
  ['the post form is shown while posting is closed', 'if (!state.posting_open) { show(closed, true); return; }', 'if (!state.posting_open) { show(closed, true); }'],
  ['a refused listing is sent', "if (result.status === 'refused') return;", ''],
  ['user text is put in as HTML', "for (const c of kids) n.append(typeof c === 'string' ? doc.createTextNode(c) : c);", "for (const c of kids) { if (typeof c === 'string') n.innerHTML += c; else n.append(c); }"],
  ['an empty page when the feed fails: the Beta 1 cards are removed', 'await fallback(true); return; }', 'if (stat) stat.remove(); return; }'],
  // the rest
  ['an empty feed shows an empty page', 'if (!cards.length) { await fallback(false); return; }', 'if (!cards.length) { if (stat) stat.remove(); return; }'],
  ['a feed failure has no note', 'if (failed) say(note, WORDS.feed_failed);', ''],
  ['the cards get no Report button', 'await ctx.report.addReportRow(doc, c, ctx.client, ctx.rules, ctx.log);', ''],
  ['the kind buttons ask for everything', "kind = f.getAttribute('data-community-filter') || null;", 'kind = null;'],
  ['a video picture is asked of YouTube', "server + '/functions/v1/community-thumb?id=' + id", "'https://i.ytimg.com/vi/' + id + '/hqdefault.jpg'"],
  ['an older linked post is never looked for', 'if (!found && first.length >= LIMIT) {', 'if (false) {'],
  ['the look for a linked post asks for the first page again', 'const next = await load(last.at, LINK_PAGE);', 'const next = await load(null, LINK_PAGE);'],
  ['the Play button sits on the picture', 'body.append(holder, play);', 'holder.append(play); body.append(holder);'],
  ['an empty kind says nothing', "say(empty, next.length ? '' : kind === 'film' ? WORDS.empty_film : WORDS.empty);", ''],
  ['Load more asks for the first page again', 'const next = await load(last && last.at ? last.at : null);', 'const next = await load(null);'],
  ['the video player is the cookie-setting youtube host', 'https://www.youtube-nocookie.com/embed/', 'https://www.youtube.com/embed/'],
  ['a handle that is not a handle is made a link', 'const who = HANDLE.test(handle) ? el(', 'const who = true ? el('],
  ['a film card links to the wrong page', "'/film/?s=' + encodeURIComponent(p.film_slug)", "'/films/?s=' + encodeURIComponent(p.film_slug)"],
  ['the recipe download asks for the wrong call', "ctx.client.rpc('community_recipe'", "ctx.client.rpc('community_recipes'"],
  ['a malformed profile handle is sent to the server', 'if (!HANDLE.test(h)) { say(status, WORDS.profile_none); return; }', ''],
  ['an unknown profile is an empty box, not the plain message', "if (p === null || typeof p !== 'object') { say(status, WORDS.profile_none); return; }", "if (p === null || typeof p !== 'object') { return; }"],
  ['the Ryagram mark is shown for everyone', "say(mark, p.official === true ? WORDS.official : '');", 'say(mark, WORDS.official);'],
  ['signed out is asked for its posts', 'if (!(await ctx.report.signedIn(client))) { show(out, true); return; }', 'if (!(await ctx.report.signedIn(client))) { show(out, true); }'],
  ['a post that needs a look is sent as not needing one', "p_page_says_review: result.status === 'needs_review'", 'p_page_says_review: false'],
  ["the server's sentence is replaced by a generic one", "if (r && r.error) { say(status, r.error.message || WORDS.send_failed); return; }       // the server's own sentence, as it is", "if (r && r.error) { say(status, WORDS.send_failed); return; }       // the server's own sentence, as it is"],
  ['My posts is not redrawn after a take down', 'await runPost(ctx);\n        });\n        li.append', 'void 0;\n        });\n        li.append'],
  ['the profile form sends the handle unchanged in case', "p_handle: String(q('[data-field=handle]').value || '').trim().toLowerCase()", "p_handle: String(q('[data-field=handle]').value || '').trim()"],
  ['sign-in is read with a second storage (no shared sign-in)', 'persistSession: true, autoRefreshToken: true, detectSessionInUrl: false', 'persistSession: false, autoRefreshToken: true, detectSessionInUrl: false'],
];
const runTest = file => {
  const r = spawnSync(process.execPath, ['--test', 'tests/community-v1-1221.test.mjs'], { cwd: root, encoding: 'utf8', env: { ...process.env, RYAGRAM_V1_JS: file, COMMUNITY_PG_BRIDGE: '' }, timeout: 180000 });
  const out = r.stdout + r.stderr;
  const n = k => Number((out.match(new RegExp(`^ℹ ${k} (\\d+)`, 'm')) || [0, NaN])[1]);
  return { code: r.status, pass: n('pass'), fail: n('fail'), tests: n('tests') };
};
fs.rmSync(scratch, { recursive: true, force: true }); fs.mkdirSync(scratch, { recursive: true });
const base = path.join(scratch, 'baseline.js'); fs.writeFileSync(base, text);
const b = runTest(base);
if (b.code !== 0 || b.fail !== 0 || !(b.pass > 0)) { console.log('BASELINE DID NOT PASS', b); process.exit(2); }
console.log(`baseline: ${b.pass} pass, ${b.fail} fail`);
let bad = 0;
mutants.forEach(([name, from, to], i) => {
  const parts = text.split(from);
  if (parts.length !== 2) { console.log(`  BAD MUTANT (text occurs ${parts.length - 1} times): ${name}`); bad += 1; return; }
  const f = path.join(scratch, `m${i}.js`); fs.writeFileSync(f, parts.join(to));
  const r = runTest(f);
  const caught = r.code !== 0 && r.fail > 0;
  const crashed = r.code !== 0 && !(r.fail > 0);
  console.log(`  ${caught ? 'caught ' : crashed ? 'RAN BADLY' : 'MISSED '} (${r.fail} failing of ${r.tests}) ${name}`);
  if (!caught) bad += 1;
});
fs.rmSync(scratch, { recursive: true, force: true });
console.log(bad ? `${bad} mutant(s) not caught` : `all ${mutants.length} mutants caught`);
process.exit(bad ? 1 : 0);
