// Ryan's 12-03 branding rule (L'Ai, LLC is not advertised): nothing the connector shows a person carries the L'Ai name or wordmark.
// This reads what the assistant actually receives: the little cards and pages it draws inside the chat (the account card, the compilation status page, the chat editor, the home panel),
// the server's own name and instructions, and every tool's name and words. The plain legal name belongs only in the terms and privacy pages, never here.
// Must-fails are in tests/connect_brand_no_lai_mutants.mjs.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { CARD_URI, EDITOR_URI, readResource, resourceList } from '../supabase/functions/connect-core/mcp_app.ts';
import { COMPILATION_URI } from '../supabase/functions/connect-core/compilation_card.ts';
import { HOME_URI } from '../supabase/functions/connect-core/home_panel.ts';
import { INSTRUCTIONS, SERVER_INFO, toolList } from '../supabase/functions/connect-core/mcp.ts';

// L'Ai in any spelling a page could use: straight or curly apostrophe, a hyphen, a bare LAi, the HTML entity forms
const LAI = /\bL(?:['’‘`-]|&#0*39;|&apos;|&rsquo;|&#x27;)?Ai\b/i;
const CFG = { enabled: true, chatEditor: true, homePanel: true, appUrl: 'https://uselai.com/app/' };

test('every page the connector serves has no L\'Ai name or wordmark and no badge element', () => {
  const uris = [CARD_URI, COMPILATION_URI, HOME_URI, EDITOR_URI];
  for (const u of uris) {
    const r = readResource(u, CFG);
    assert.ok(r, `${u} is served`);
    const text = r.contents[0].text;
    assert.ok(text.length > 500, `${u} is a real page`);
    assert.doesNotMatch(text, LAI, `${u} shows the L'Ai name`);
    assert.doesNotMatch(text, /class=\\?"mark\\?"|'mark'/, `${u} still draws a badge`);
  }
  assert.ok(resourceList(CFG).length >= 4, 'all four pages are listed');
});

test('the account card and the home panel still say Ryagram in their heading', () => {
  assert.match(readResource(CARD_URI, CFG).contents[0].text, /Ryagramming/);
  assert.match(readResource(HOME_URI, CFG).contents[0].text, /<h1>Ryagram<\/h1>/);
});

test('the server name, title, instructions and every tool name, title and description carry no L\'Ai', () => {
  assert.doesNotMatch(JSON.stringify(SERVER_INFO).replace(/data:image\/png;base64,[A-Za-z0-9+/=]+/, ''), LAI);
  assert.doesNotMatch(INSTRUCTIONS, LAI);
  assert.doesNotMatch(JSON.stringify(toolList(true, true, true)), LAI);
});
