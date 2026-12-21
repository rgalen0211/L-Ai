// JS half of the JS/SQL parity test (BUILDER 12-21). Reads listings, one JSON per line (written by tests/community-rules-1206.test.mjs with
// COMMUNITY_RULES_CAPTURE), and prints one JSON line per listing: what assets/community-rules.js checkListing answers with v1's lists: NO preview source
// (a person's post has no preview in v1) and the rules test's own invented blocked names. supabase/tests/test_community_posts_1221.py runs the same
// listings through ryagram_private.community_listing_check and compares the status and the rule names.
//   node tests/community_rules_parity_1221.mjs <listings.jsonl>
import fs from 'node:fs';
import vm from 'node:vm';

const root = new URL('..', import.meta.url);
const win = {};
vm.runInNewContext(fs.readFileSync(new URL('assets/community-rules.js', root), 'utf8'), { window: win, TextEncoder });
const CR = win.ryagramCommunityRules;
export const BLOCKED = ['Zorblax Chronicles', 'Captain Pellwick'];          // the rules test's LISTS.blocked
const LISTS = { sources: [], blocked: BLOCKED.map(name => ({ name })) };

const lines = fs.readFileSync(process.argv[2], 'utf8').split('\n').filter(Boolean);
for (const line of [...new Set(lines)]) {
  const r = CR.checkListing(JSON.parse(line), LISTS);
  process.stdout.write(JSON.stringify({ listing: line, status: r.status, problems: r.problems.map(p => p.rule).sort(), review: r.review.map(p => p.rule).sort() }) + '\n');
}
