// The in-chat look (CONNECT, 2026-12-18; Ryan: the in-chat Ryagram "should look as polished as the redesigned website: same dark look, colours, type, buttons", with the view picker, the upload entry and the look controls).
// What this pins: the chat pages (home panel, account card, compilation card, chat editor) carry the website's own design values (assets/ryagram-ds.css), not their own; the home panel's view picker uses the site's
// film types and words; the upload entry points at the site's own upload page with the site's own label; the look button asks the chat to open the editor; nothing in the pages moves, loads or blurs; the chat editor page
// does not throw on a data film for want of the engine's data helpers. The real-Chrome behaviour is tools/check-home-panel.py and tools/shoot-chat-look.py. Must-fails: tests/connect_chat_look_mutants.mjs.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { THEME_COMMON, THEME_TOKENS, themePanel } from '../supabase/functions/connect-core/chat_theme.ts';
import { HOME_MAX_BYTES, LOOK_HELP, OWN_DATA, VIEW_CHOICES, homeEntries, homeHtml } from '../supabase/functions/connect-core/home_panel.ts';
import { CARD_MAX_BYTES, cardHtml } from '../supabase/functions/connect-core/mcp_app.ts';
import { compilationHtml } from '../supabase/functions/connect-core/compilation_card.ts';
import { EDITOR_HTML } from '../supabase/functions/connect-core/editor_page.ts';

const read = (p) => fs.readFileSync(new URL('../' + p, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const DS = read('assets/ryagram-ds.css');
const token = (css, name) => { const m = [...css.matchAll(new RegExp('--' + name + ':([^;}]+)[;}]', 'g'))]; assert.ok(m.length, 'token --' + name); return m[m.length - 1][1].trim(); };      // the LAST definition is the one that applies
const APP = 'https://uselai.com/app/';
const PAGES = { home: homeHtml(APP), account: cardHtml(APP), compilation: compilationHtml(APP) };

test('the chat pages carry the website\'s own colours: every value is the design system\'s, read from assets/ryagram-ds.css', () => {
  for (const name of ['paper', 'soft', 'ink', 'ink-2', 'muted', 'accent', 'accent-2', 'accent-ink', 'ok', 'glow', 'line', 'line-2', 'sans']) {
    const site = token(DS, name), chat = token(THEME_TOKENS, name);
    assert.equal(chat.replace(/\s+/g, ''), site.replace(/\s+/g, ''), '--' + name);
  }
  const extra = read('tools/chat-editor/chat-extra.css');
  for (const name of ['paper', 'soft', 'ink', 'ink-2', 'muted', 'accent', 'accent-2', 'accent-ink', 'glow', 'line-2', 'sans']) {
    assert.equal(token(extra, name).replace(/\s+/g, ''), token(DS, name).replace(/\s+/g, ''), 'the chat editor\'s --' + name);
  }
  assert.equal(token(extra, 'bg'), '#14141a', 'the editor\'s ground is the site\'s dark');
  assert.ok(DS.includes('linear-gradient(180deg,#ffa05c,#ff7a26)'), 'the primary button gradient is still the site\'s');
  assert.ok(THEME_COMMON.includes('linear-gradient(180deg,#ffa05c,#ff7a26)') && extra.includes('linear-gradient(180deg,#ffa05c,#ff7a26)'), 'and so is the chat\'s, on every page');
});

test('every chat page uses the one theme: pill buttons, the 20px panel, the site\'s heading, no colour of the old chat look', () => {
  for (const [name, html] of Object.entries(PAGES)) {
    assert.ok(html.includes(THEME_TOKENS), name + ': tokens');
    assert.ok(html.includes('button{min-height:44px;padding:0 20px;border-radius:999px'), name + ': pill button, 44px');
    assert.ok(html.includes('font:800 22px/1.15'), name + ': the site\'s 800-weight heading');
    assert.ok(/border-radius:20px;border:1px solid var\(--line\)/.test(html), name + ': the 20px panel');
    for (const old of ['#6fd1bd', '#3a3a44', '#0e0e13', '#8fe0cf', 'Georgia']) assert.ok(!html.includes(old), name + ' still has the old ' + old);
    assert.ok(html.includes('button.primary'), name + ': the primary button');
  }
  assert.ok(themePanel('.x', 500).includes('max-width:500px'));
});

test('nothing in a chat page moves, loads or blurs: no animation, transition, web font, image, import or backdrop', () => {
  const editorCss = read('tools/chat-editor/chat-extra.css');
  for (const [name, html] of [...Object.entries(PAGES), ['editor look', editorCss]]) {
    assert.ok(!/@keyframes|animation\s*:|transition\s*:|@font-face|@import|url\(|backdrop-filter|filter:blur/.test(name === 'editor look' ? editorCss.split('/* In-chat look')[1] : html.replace('filter:brightness(1.06)', '')), name + ' moves, loads or blurs');
  }
});

test('pages stay inside their byte budgets with the new look', () => {
  assert.ok(Buffer.byteLength(PAGES.home) <= HOME_MAX_BYTES, 'home ' + Buffer.byteLength(PAGES.home));
  assert.ok(Buffer.byteLength(PAGES.account) <= CARD_MAX_BYTES, 'account ' + Buffer.byteLength(PAGES.account));
});

const entries = homeEntries([{ id: 'data_films', status: 'working' }, { id: 'games', status: 'soon' }], ['myFilms']);
const films = entries.find((e) => e.id === 'data_films'), mine = entries.find((e) => e.id === 'my_films');

test('the view picker: Recommended first, then the site\'s four film types with the site\'s own words', () => {
  const src = read('assets/app-builder.js');
  const block = src.slice(src.indexOf('const TYPE_WORDS = {'), src.indexOf('};', src.indexOf('const TYPE_WORDS = {')));
  const site = [...block.matchAll(/(\w+): \['([^']+)', '([^']+)'\]/g)].map((m) => ({ id: m[1], label: m[2], line: m[3] }));
  assert.equal(site.length, 4, 'the site has four film types');
  assert.deepEqual(VIEW_CHOICES.map((c) => c.id), ['auto', ...site.map((s) => s.id)]);
  for (const s of site) { const c = VIEW_CHOICES.find((x) => x.id === s.id); assert.equal(c.label, s.label); assert.equal(c.line, s.line); assert.match(c.say, /^Show /); }
  assert.equal(VIEW_CHOICES[0].say, '', 'Recommended adds nothing to the line: the AI recommends from the data');
  assert.deepEqual(films.views.map((v) => v.id), VIEW_CHOICES.map((c) => c.id));
  assert.deepEqual(mine.views, [], 'only Data films has a picker');
  assert.deepEqual(entries.find((e) => e.id === 'games').views, [], 'and a coming-soon entry has none');
  const other = homeEntries([{ id: 'data_films', status: 'working' }, { id: 'compilations', status: 'working' }, { id: 'games', status: 'working' }]).filter((e) => e.id !== 'data_films' && e.id !== 'my_films');
  assert.ok(other.length === 2 && other.every((e) => e.views.length === 0 && e.own_data === null && e.look === null), 'no other working department has a picker, an upload entry or a look button');
  assert.ok(Object.isFrozen(VIEW_CHOICES) && VIEW_CHOICES.every((c) => Object.isFrozen(c)));
});

test('upload your own data: the site\'s label and page, an honest line about uploads that are not open, and one chat line', () => {
  const flow = read('assets/app-builder-flow.js');
  assert.ok(flow.includes("'Upload your own data'") && flow.includes('#/make/upload'), 'the site\'s entry still has this label and page');
  assert.equal(OWN_DATA.label, 'Upload your own data'); assert.equal(OWN_DATA.page, '#/make/upload');
  assert.match(OWN_DATA.note, /If uploads are not open for you yet, that page says so\./);
  assert.deepEqual(films.own_data, { ...OWN_DATA }); assert.equal(mine.own_data, null);
  assert.ok(OWN_DATA.start.length <= 200 && /own data/.test(OWN_DATA.start));
  assert.ok(!/\b(price|credits?|free|\$)\b/i.test(OWN_DATA.line + OWN_DATA.note), 'no price or promise about credits');
});

test('the look button: one line that asks the chat to open the film in the editor, on My films only', () => {
  assert.deepEqual(mine.look, { ...LOOK_HELP }); assert.equal(films.look, null);
  assert.match(LOOK_HELP.start, /editor/); assert.ok(LOOK_HELP.start.length <= 200);
});

test('the page draws the three new pieces from text nodes only and cuts what it is given', () => {
  const h = PAGES.home;
  for (const need of ["wrap.appendChild(el('p','cap','Show it on'))", "chips.setAttribute('role','group')", "all[k].setAttribute('aria-pressed'", "s?t+' '+s:t", 'if(d.own_data&&typeof d.own_data===\'object\')', 'openPage(o.page)', 'clean(lk.start,200)']) assert.ok(h.includes(need), need);
  assert.ok(!/innerHTML|outerHTML|insertAdjacentHTML|document\.write/.test(h), 'no markup is written');
});

test('the chat editor page opens a data film: the engine\'s data helpers are not in this page, so an empty stand-in is there before the film controls read them', () => {
  assert.ok(EDITOR_HTML.includes('if (!window.ryagramEditorData) window.ryagramEditorData = {};'), 'the stand-in line is in the page');
  assert.ok(EDITOR_HTML.indexOf('if (!window.ryagramEditorData) window.ryagramEditorData = {};') > EDITOR_HTML.indexOf('function filmControls()'), 'it comes after the editor code and before any film is opened');
  assert.ok(EDITOR_HTML.includes('html body .container{max-width:none'), 'the editor page has the in-chat look');
});
