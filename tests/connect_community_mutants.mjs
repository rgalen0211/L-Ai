// Must-fail proof for the connector's Community tools: each fault breaks ONE rule and the tests MUST fail. Connector faults are planted in a scratch copy (.mut-community/),
// never in the real files. The database faults (a waiting or hidden post returned) are planted only inside the Postgres lane's throwaway database (COMMUNITY_PG_MUTANT).
// Run:  node tests/connect_community_mutants.mjs                      connector faults
//       PGPY=<pgvenv2>/Scripts/python.exe node tests/connect_community_mutants.mjs --pg      and the database faults
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = path.join(root, '.mut-community');
const D = 'supabase/functions/connect-core/';
const TOOLS = D + 'community_tools.ts', WORDS = D + 'community_words.ts', DB = 'supabase/functions/connect/db.ts', INTAKE = D + 'intake.ts', MCP = D + 'mcp.ts', CTOOLS = D + 'tools.ts';

// a run that was killed for hanging proves nothing: the whole runner stops
const noHang = (r) => { if (r.error || r.signal) { console.log(`A RUN DID NOT FINISH (nothing proved): ${r.error?.message ?? r.signal}`); process.exit(2); } return r; };

const MUTANTS = [
  ['a posting tool is present', CTOOLS, 'TOOLS.push(...makeCommunityTools());', 'TOOLS.push(...makeCommunityTools());\nTOOLS.push({ ...makeCommunityTools()[0], name: "community_post" });'],
  ['the feed calls a my_community_* function', DB, 'self.fn("community_feed", ["text", "timestamptz", "int"], [kind, null, limit])', 'self.fn("my_community_posts", [], [])'],
  ['the profile calls a my_community_* function', DB, 'self.fn("community_profile", ["text"], [handle])', 'self.fn("my_community_profile_set", ["text"], [handle])'],
  ['a card carries what else the database sent', TOOLS, '    link: cardLink(p),\n  };', '    link: cardLink(p),\n    ...(p as object),\n  };'],
  ['a title is not marked as another person\'s words', TOOLS, '${untrusted("post-title", c.title)}', '${c.title}'],
  ['any handle goes into a link', TOOLS, 'if (typeof p.handle !== "string" || !HANDLE.test(p.handle)) return', 'if (typeof p.handle !== "string") return'],
  ['any film slug goes into a link', TOOLS, 'typeof p.film_slug === "string" && SLUG.test(p.film_slug)', 'typeof p.film_slug === "string"'],
  ['the feed has no limit', TOOLS, '.slice(0, COMMUNITY_FEED_LIMIT).map(toCard)', '.map(toCard)'],
  ['the feed tool is not read-only', TOOLS, 'name: "community_feed", title: W.feedTitle, scope: "read", readOnly: true', 'name: "community_feed", title: W.feedTitle, scope: "read", readOnly: false'],
  ['the profile tool needs no read permission', TOOLS, 'name: "community_profile", title: W.profileTitle, scope: "read"', 'name: "community_profile", title: W.profileTitle, scope: "write"'],
  ['a refusal from the database passes through', DB, '|| code === "42501"', ''],
  ['an unknown handle reads as an empty profile', TOOLS, 'if (!p) return {', 'if (!p && p !== null) return {'],
  ['the answers stop saying a connection cannot post', TOOLS, '[W.about, W.selfPost, W.recipeWhere, W.filmWhere].join(" ")', '[W.about, W.recipeWhere, W.filmWhere].join(" ")'],
  ['the words stop saying posting opens later', WORDS, ' Posting opens later.', ''],
  ['suggest_next_step no longer knows Community by its words', INTAKE, 'kind === "community_post" || (kind === "department" && COMMUNITY_ASK.test(k.department ?? ""))', 'kind === "community_post"'],
  ['every department is taken for Community', INTAKE, 'kind === "community_post" || (kind === "department" && COMMUNITY_ASK.test(k.department ?? ""))', 'kind === "community_post" || kind === "department"'],
  ['the connector description forgets Community', MCP, ' +\n  " " + COMMUNITY_WORDS.about + " " + COMMUNITY_WORDS.instructions', ''],
];

const run = (cwd) => noHang(spawnSync(process.execPath, ['--test', '--test-timeout=60000', path.join('tests', 'connect-community-1221.test.mjs')], { encoding: 'utf8', cwd, timeout: 200000, killSignal: 'SIGKILL' }));
function fresh() {
  fs.rmSync(scratch, { recursive: true, force: true });
  for (const d of ['supabase/functions', 'tests']) fs.cpSync(path.join(root, d), path.join(scratch, d), { recursive: true });
  if (fs.existsSync(path.join(root, 'package.json'))) fs.copyFileSync(path.join(root, 'package.json'), path.join(scratch, 'package.json'));
}

fresh();
if (run(scratch).status !== 0) { console.log('BASELINE FAILS (nothing proved)'); process.exit(2); }
console.log('baseline passes');
let missed = 0, total = 0;
for (const [name, file, from, to] of MUTANTS) {
  total++;
  fresh();
  const p = path.join(scratch, file);
  const text = fs.readFileSync(p, 'utf8').replace(/\r\n/g, '\n');
  if (text.split(from).length !== 2) { console.log(`BROKEN MUTANT (text found ${text.split(from).length - 1} times, need 1): ${name}`); missed++; continue; }
  fs.writeFileSync(p, text.replace(from, () => to));
  if (run(scratch).status === 0) { console.log(`NOT CAUGHT: ${name}`); missed++; } else console.log(`caught  ${name}`);
}
fs.rmSync(scratch, { recursive: true, force: true });

if (process.argv.includes('--pg')) {
  const py = process.env.PGPY;
  if (!py) { console.log('NOT RUN: set PGPY to a python that has pgserver and psycopg'); process.exit(2); }
  const lane = (mutant) => noHang(spawnSync(py, ['-B', '-m', 'unittest', 'supabase/tests/test_connect_community_1221.py'], { encoding: 'utf8', cwd: root, timeout: 900000, env: { ...process.env, COMMUNITY_PG_MUTANT: mutant } }));
  const base = lane('');
  if (base.status !== 0) { console.log('PG BASELINE FAILS (nothing proved)\n' + String(base.stderr).slice(-2000)); process.exit(2); }
  console.log('pg baseline passes');
  for (const [mutant, name] of [['waiting', 'a waiting post is returned'], ['hidden_list', 'a post hidden by a report is returned'], ['film_page', 'a film with an unpublished page is returned']]) {
    total++;
    const r = lane(mutant);
    if (r.status === 0) { console.log(`NOT CAUGHT: ${name}`); missed++; }
    else if (!/AssertionError/.test(String(r.stderr))) { console.log(`BROKEN MUTANT (failed, but not by an assertion): ${name}`); missed++; }
    else console.log(`caught  ${name}`);
  }
} else console.log('3 database faults NOT RUN (use --pg)');

console.log(missed ? `${missed} of ${total} not caught` : `all ${total} faults caught`);
process.exit(missed ? 1 : 0);
