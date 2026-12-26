// Must-fail proof for the Community page's report button (assets/community-report.js) and tests/community-report-1221.test.mjs. WEB 12-21.
// Each mutant breaks ONE thing in a scratch copy of the page script (never in this tree) and the test file, pointed at that copy through RYAGRAM_REPORT_JS, must then FAIL with at least
// one failing case. A baseline run on the unbroken script must PASS first, and every text must occur exactly once. A run that dies without a test failing (a crash, a syntax error) is
// "ran badly", not "caught". Run: node tests/community_report_mutants.mjs   (exit 0 only when every mutant is caught). One runner at a time per tree. Scratch: MUT_SCRATCH, else TEMP.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = process.env.MUT_SCRATCH || path.join(os.tmpdir(), `ryagram-mut-community-report-${process.pid}`);
const SRC = path.join(root, 'assets', 'community-report.js');
const text = fs.readFileSync(SRC, 'utf8').replace(/\r\n/g, '\n');      // a checkout may hand the file over with CRLF
const mutants = [
  ['hide filter off: a listed card is never dropped', 'if (keys.has(card.getAttribute(\'data-community-kind\') + \':\' + card.getAttribute(\'id\')))', 'if (false && keys.has(card.getAttribute(\'data-community-kind\') + \':\' + card.getAttribute(\'id\')))'],
  ['wrong kind on the hiding match: the id alone decides', "keys.add(x.kind + ':' + x.id);", "keys.add('recipe:' + x.id); keys.add('media:' + x.id);"],
  ['wrong kind on the report: every card is reported as a media item', 'p_item_kind: kind,', "p_item_kind: 'media',"],
  ['rpc name typo on the report', "client.rpc('my_community_report_add'", "client.rpc('my_community_report_ad'"],
  ['rpc name typo on the hidden list', "client.rpc('community_hidden_list')", "client.rpc('community_hidden')"],
  ['signed-out sees the form: the sign-in check says yes to everyone', 'return !!(r && r.data && r.data.session);', 'return true;'],
  ['a failed list hides all: the catch removes every card', "log('Community: could not read the hidden list, so every card is shown.',", "for (const c of doc.querySelectorAll('[data-community-kind]')) c.remove(); log('Community: could not read the hidden list, so every card is shown.',"],
  ['a failed list is not logged', "log('Community: could not read the hidden list, so every card is shown.', e && e.message ? e.message : e);", 'void e;'],
  ['the rules check is skipped: a report with no reason is sent', "if (!checked.ok) { status.textContent = checked.problems.map(p => p.words).join(' '); return; }", ''],
  ["the server's sentence is replaced by a generic one", 'status.textContent = r.error.message || WORDS.failed;', 'status.textContent = WORDS.failed;'],
  ['a copyright answer has no link to the notice page', "if (checked.next === 'review_and_copyright_page') status.append", "if (false) status.append"],
  ['the answer words are not the rules\' words', 'status.textContent = checked.words;', "status.textContent = 'Thanks.';"],
  ['the form takes a contact: an e-mail field is added', "el(doc, 'div', {}, el(doc, 'label', { for: 'report-note-' + id }, WORDS.note_label), note),", "el(doc, 'div', {}, el(doc, 'label', { for: 'report-note-' + id }, WORDS.note_label), note, el(doc, 'input', { type: 'email', name: 'contact' })),"],
  ['the note is sent as an empty string, not null', "p_note: text || null", "p_note: text"],
  ['the signed-out line drops the copyright notice link', "el(doc, 'a', { class: 'recipe-tap', href: COPYRIGHT_URL }, WORDS.copyright_link));\n  }\n\n  // ---", "'');\n  }\n\n  // ---"],
];
mutants.push(
  ['the dialog is never opened', 'openDialog(built.dialog); open', 'open'],
  ['the dialog is not a modal one', 'if (typeof d.showModal === \'function\') d.showModal(); else', 'if (false) d.showModal(); else'],
  ['Cancel does nothing', "built.cancel.addEventListener('click', shut);", ''],
  ['a click outside does nothing', "if (outside && ev.target === built.dialog) shut();", ''],
  ['any click inside closes it', "if (outside && ev.target === built.dialog) shut();", 'shut();'],
  ['a drag let go outside closes it', "if (outside && ev.target === built.dialog) shut();", 'if (ev.target === built.dialog) shut();'],
  ['Escape is not noticed', "built.dialog.addEventListener('close', closed);", ''],
  ['after sending, the button still says Cancel', 'cancel.textContent = WORDS.close;', ''],
  ['the dialog has no name', "'aria-labelledby': 'report-title-' + id }", '}'],
);
const runTest = file => {
  const r = spawnSync(process.execPath, ['--test', 'tests/community-report-1221.test.mjs'], { cwd: root, encoding: 'utf8', env: { ...process.env, RYAGRAM_REPORT_JS: file, COMMUNITY_PG_BRIDGE: '' }, timeout: 180000 });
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
