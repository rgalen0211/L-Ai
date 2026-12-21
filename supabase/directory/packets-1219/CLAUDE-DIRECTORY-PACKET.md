# Claude Connectors Directory: submission packet (CONNECT, 2026-12-19)

Status: DRAFT. Nothing is submitted. Every word is a draft for Ryan (and the attorney for privacy and terms).
Requirements read on 2026-12-19 from Anthropic's own pages (claude.com/docs/connectors/building/submission, /review-criteria, /authentication, /verification). Re-read them the day you submit: the portal changes.

## 0. What the portal wants (current, in its order)
1. Connection: the https URL of the remote MCP server (or a custom connector already added). Option "Universal URL" fits us.
2. Tools: synced from the live server. Every tool needs a title and readOnlyHint or destructiveHint. The portal flags any that miss them.
3. Listing: server name (100), one-liner (200), description (2000), 1 to 5 categories, documentation URL, privacy policy URL, support contact, icon, URL slug (permanent once published).
4. Use cases: main use cases, what a person needs before connecting, reads / writes / both.
5. Company: company name, website, primary contact for review updates.
6. Authentication: required or not, method (OAuth). Anthropic-held client credentials are optional (we do not need them).
7. Data handling: own API / proxied / third party; personal health data; sponsored content.
8. Test and launch: confirm every tool was run in MCP Inspector or as a custom connector. NO credentials in the portal here: for a Verified review "a reviewer asks for test access by email".
9. Compliance: seven acknowledgements (directory guidelines, first-party API, financial transactions, AI media generation, prompt injection, conversation data, public documentation). All seven are required.
10. Review and submit.
After submit: automatic scan, usually approved as Community; then someone with the Directory permission presses Publish. Escalation to Verified is automatic and slower (a person tests every tool, and asks for test access by email).

Who can submit: any paid Claude plan (submission page, 2026-12-19). Earlier third-party notes said Team/Enterprise owners only; the official page is the one to trust.

## 1. Field values (copy from here)
- Server name: Ryagram
- URL slug: ryagram (permanent once published; Ryan confirms)
- One-liner (under 200; this one is 144): Make short films from public data. Ask your AI to write a film's story, preview it, show you an overview of your films and change a film's look.
- Description (under 2000; this one is 1,159). Ryagram makes short, accurate data films: public data drawn as a film, with every source shown. This connector lets your AI work on your own Ryagram projects. It can open a Ryagram home panel in the chat, list your projects, read the story format and the dataset catalogue, write a story, check it against Ryagram's rules and save it, then ask for a contact sheet or a short preview and bring you the link to watch it. You can pick how a film is shown (map, bar race, lines or paired) and ask for your own data; the upload itself happens in the Ryagram app. With a separate permission your AI can change the look of a film (colours, text, background) and the clip list in the editor you have open, as drafts that you can undo. It can write down a plan to download a public data file, but only you can start that download, in the Ryagram desktop app. It can never render the final film, spend your credits, publish anything or fetch a web address on its own: those stay your buttons in the Ryagram app. You sign in with your own Ryagram account on Ryagram's own page, choose which permissions to give, and can disconnect at any time in Account > Connected AIs.
  (Text to keep OUT of the listing: anything about Compilations, Opportunity Map, Games, Animation Studio or Studio. They show "coming soon" in the home panel and the listing must describe what works today.)
- Categories (pick 1 to 5; the portal's own list decides the exact names): Data and analytics; Creative and media.
- Documentation URL: https://ryagram.com/connect-ai/ (see Ryan list: the page is noindex today and must be public by the publish date)
- Privacy policy URL: https://ryagram.com/privacy-policy.html (see Ryan list: draft and placeholder markers are still in the page)
- Terms URL: https://ryagram.com/terms/ (title still says "preview"; noindex)
- Support contact: the support mailbox named in anthropic-listing.json (Ryan confirms it is read; not repeated here)
- Icon: assets/ryagram-connector-icon-128.png (128 x 128 PNG) and assets/ryagram-logo-256.png (256 x 256). The portal does not state a size; supply the 256 one if it accepts it.
- Company name and website: Ryan supplies the legal company name; website https://ryagram.com/
- Use cases (portal step 4):
  1. Describe a film in plain words and have your AI write the story, check it and save it.
  2. Ask for a contact sheet or a short preview and get the link to watch it.
  3. Change the colours, text or background of a film in your open editor, and undo it.
- Needed before connecting: a Ryagram account that is allowed to connect an AI (Account > Connected AIs shows when it is). Today the connector is invite-only: a stranger sees "This account is not enabled for AI connections". Decision G10 is Ryan's.
- Reads / writes: both. It reads projects, stories and job states; it writes stories, requests (contact sheet, preview, compilation request, download plan) and, with the separate permission, look and clip-list drafts.
- Data handling (portal step 7): our own first-party API; no personal health data; no sponsored content. What the assistant can read: project titles, stories, job states, and only if the person ticks it, names and times in an editor's clip list. It cannot see the person's videos, pictures, sound, file locations, credit history or payment details. Ryagram keeps a log of each call (tool name, credits involved, success, short code), not the arguments, story text or conversation. Tokens are stored only as one-way hashes and are revocable.

## 2. Carousel screenshots (MCP App; the portal asks for them)
Rules (submission page): PNG, width at least 1000 px, 3 to 5 images, cropped to the app response only with no prompt in the image, prompt text given separately for each, no video or GIF, one batch covers all surfaces (no phone set needed).
Files (in packets-1219/screenshots/, made from shots1218, 2x scale, rendered with test data in a stand-in host; widths are assumed chat widths, not measured in the real host):
| # | File | Size | Prompt to enter with it |
|---|------|------|-------------------------|
| 1 | 1-home-claude.png | 1344 x 1560 | Show me Ryagram. |
| 2 | 2-account-claude.png | 1122 x 662 | What can I do with my Ryagram account? |
| 3 | 4-editor-claude.png | 1344 x 1400 | Open my latest film in the editor so I can change its look. |
Notes:
- The home shot is cropped above the "Coming soon" cards on purpose: a reviewer or a user should see only what works today.
- The account shot shows a credits line (test data). It is fine for Claude if Ryan agrees; the credits-in-a-directory question (D13) is open for ChatGPT only.
- The names and numbers in the shots are test data (an example account, fixture projects). Before submitting, Ryan may want the shots retaken once the real look is final; the shooter is tools/shoot-chat-look.py and takes two minutes.
- Three images meet the 3 to 5 rule. A fourth (the home panel with a view chosen) can be added; ask CONNECT.
- Not in the carousel: the compilation card (the Compilations feature is "coming soon").

## 3. Test account instructions (for the portal / the reviewer's email; NO credentials here)
Claude's portal does not take credentials; a Verified review asks by email. Prepare once, reuse for both directories:
- One reviewer account, invited to connect an AI (the invite wall), signed up with a mailbox Ryan controls, no email code, magic link, MFA or private network step at sign-in.
- It holds: one project with a saved story and a finished contact sheet (free), a second empty project, and a few credits (so the cost question is answerable; none can be spent by a connection).
- Short instruction to paste into the reviewer email (fill the bracket): "Add the connector, press Allow on Ryagram's page, sign in with the account we sent separately. Try: 1) Show me Ryagram. 2) List my projects. 3) Open my latest film in the editor and make the background darker. 4) Make a contact sheet for the film called [name]. The final film, credits and downloads are buttons in the Ryagram app on purpose; no connection can press them."
- Credentials: Ryan sends them himself, in the reviewer's channel only; never into the repository, the board or a log.

## 4. Review-criteria self-check (what Anthropic reviewers test)
- Read and write tools separated: yes. 26 tools, annotations from tools.json: 16 read-only, 7 write, 3 destructive (set_look, edit_tracks, undo_my_changes). Decision (a) is now settled in the registry. `node tools/connect-directory.mjs --check` says ok today.
- Tool names at most 64 characters: yes (longest is under 30).
- No catch-all "api_request" tool: none.
- Prompt-injection wording: DONE 12-19 (Ryan's yes). The server instructions and every tool description now say what each tool does and how the tools fit together (create_project, set_story, make_contact_sheet, make_preview, get_film_link; the free-step limit; the 3D globe is coming soon) and no longer tell the model how to behave (no "call X first", "ask the person", "say Done", "never..." lines). A scan of all 36 descriptions and parameter texts for imperative wording leaves only statements of limits ("the AI cannot ..."). Still instruction-shaped, on purpose and NOT in the descriptions: some tool ANSWERS (for example suggest_next_step returns the next question and the sentence to say); reviewers read descriptions and server instructions, but tell Ryan if you want the answers softened too.
- Error messages: the tools return coded, human text; a spot check of every tool with bad input should be run by CONNECT with the MCP Inspector against a local server (not a live probe). Not done in this task.
- "Generate images, video or audio through AI models" is NOT accepted. Ryagram films are drawn by Ryagram's own engine from data (maps, bars, lines), not by an AI image/video model. Compilations and the later Animation Studio are different: that wording needs Ryan or the attorney before the "AI media generation" acknowledgement is ticked. This is a legal reading, not mine.
- "Transfer money": none. Credits cannot be spent by a connection.
- MCP server domain should match the service (API ownership rule): the live address is still a supabase.co function URL (blocker G1). The fix is PREPARED, not on: https://mcp.ryagram.com/mcp through a free Cloudflare Worker (CLOUDFLARE-MCP-DOMAIN.md, files in supabase/connect-proxy). Switch it on before submitting. Claude does not freeze the address the way OpenAI does, but a mismatch is a review risk and a Verified blocker.
- Public documentation required by the publish date: connect-ai page must be public.
- Allowed link URIs (optional): our widgets call ui/open-link to the Ryagram site only. List https://ryagram.com (and any app subdomain the buttons use, for example the app host in the widgets' address; check connect-core appUrl) so users are not asked to confirm every link. Each must be owned by us.
- Embedded websites / entry points of an MCP App are available only under a Verified listing. Our widgets are self-contained pages (no network requests), so a Community label works.

## 5. Authentication facts to have ready
- OAuth 2.1 authorization code with PKCE S256; dynamic client registration works; Client ID Metadata Documents are built but switched off (secret CONNECT_CIMD unset). Anthropic says high-traffic directory servers should prefer CIMD or Anthropic-held credentials over DCR (DCR registers a new client on every fresh connection). Ryan decides whether to switch CIMD on before listing (CONNECT can test it on a branch).
- Redirect: https://claude.ai/api/mcp/auth_callback must be in the allowed list (G9; it does not change with the new address); Claude Code uses a loopback with any port.
- Discovery must come from a 401 with a resource_metadata pointer, and each OAuth endpoint must answer in 10 seconds (30 for refresh). The cold-start timing from outside is a Ryan/CC1 row; CONNECT does not call live functions.
- Scopes: read, write, render_free. None can spend credits.

## 6. Order of work (Ryan)
Switch on mcp.ryagram.com (CLOUDFLARE-MCP-DOMAIN.md) -> legal pages public and reviewed -> reviewer account -> wording pass (optional but advised) -> add as a custom connector yourself and run all tools -> portal steps 1 to 10 -> press Submit -> watch the portal and the review mailbox -> Publish.
