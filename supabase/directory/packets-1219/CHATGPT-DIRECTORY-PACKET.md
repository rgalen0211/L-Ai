# ChatGPT directory: submission packet (CONNECT, 2026-12-19)

Status: DRAFT. Nothing is submitted. Every word is a draft for Ryan (and the attorney for privacy, terms and the credits question).
Requirements read on 2026-12-19 from OpenAI's own pages: developers.openai.com/plugins/deploy/submission and /plugins/plugin-guidelines (the old addresses under /apps-sdk/ now redirect there). The help article (help.openai.com/en/articles/20001040) was not opened this time. Re-read both pages the day you submit.

## 0. What changed since the 11-27 and 10-30 papers (READ FIRST)
- OpenAI now calls these "plugins" and the directory is shared by ChatGPT and Codex. You do NOT fill a long web form first: you upload a ZIP (plugin.json + mcp.json + icons, optional skills) at the Plugins page of the Platform dashboard, the portal checks it, you connect the server there, then you add review details and submit. A draft of the ZIP's two files is in chatgpt-plugin/ in this folder.
- Only individuals or organisations verified in the Platform dashboard can publish (individual or business verification). Organisation owners can submit; other members need "Apps Management Write".
- Public remote MCP: no API keys, fixed bearer tokens or server headers. OAuth only (or none). Ours is OAuth with dynamic client registration: fits.
- Domain verification: the portal shows a challenge token; you host it as plain text at https://<MCP host>/.well-known/openai-apps-challenge (the exact token only, not JSON). The host must be the MCP hostname or an eligible parent domain. On the present supabase.co address we cannot serve that path. The prepared fix is mcp.ryagram.com through a free Cloudflare Worker, which serves that file itself from a variable (CLOUDFLARE-MCP-DOMAIN.md); it is not switched on, and ChatGPT comes after Claude.
- After approval nothing goes live until you press Publish. After publishing, OpenAI rescans the server daily; changed tools are checked automatically; NEW tools stay unavailable until approved; the MCP URL cannot be changed afterwards (contact support). So the domain must be final first.
- Review needs: exactly 5 positive and 3 negative test cases, a video walkthrough URL, a reviewer demo account entered in the portal's private form (no MFA, no email or SMS code, no magic link, no private network), release notes, and the four public URLs (website, support, privacy, terms).

## 1. Field values (copy from here; they are also in chatgpt-plugin/plugin.json)
- Name (displayName, at most 30): Ryagram. Rules: no "MCP" or "Plugin" in the name; avoid a single generic dictionary word unless tied to the brand (ours is the brand). Alternative from the name paper: "Ryagram Data Films" (18 characters).
- Subtitle (shortDescription, at most 30): Make short data films (21)
- Long description (at most 4000; 963 characters here): Ryagram makes short, accurate data films: public data drawn as a film, with every source shown. Connect your Ryagram account and ChatGPT can show your Ryagram home panel, list your film projects, read the story format and the dataset catalogue, write a story, check it against Ryagram's rules and save it, then ask for a contact sheet or a short preview and bring you the link to watch it. You can pick how a film is shown (map, bar race, lines or paired). With a separate permission ChatGPT can change the look of a film (colours, text, background) in the editor you have open, as drafts you can undo. It can write down a plan to download a public data file, but only you can start that download, in the Ryagram desktop app. It cannot render the final film, publish anything or fetch a web address on its own: those stay your buttons in the Ryagram app. You sign in with your own Ryagram account, choose which permissions to give, and can disconnect at any time.
  Kept OUT on purpose: "credits" and any price words (guideline 1.3: no pricing, subscriptions, free trials, discounts or promotions in descriptions), and all "coming soon" products.
- Developer name: Ryagram (the directory shows the verified developer identity's name; it is set from the verification, so verify under the name Ryan wants shown).
- Category: the dashboard's list decides; first choice "Data and analytics" (the 10-30 draft), second "Creative and media" if offered.
- Starter prompts (at most 3, 128 characters each, no app mentions): "List my Ryagram projects." / "Make a short film about housing permits and show me a preview." / "Change the colours of my film to a calmer look."
- Brand colours: light #ff8a3d (contrast with white about 2.35, needs 2) ; dark #ff8a3d (contrast with #212121 about 6.9). These are the website's accent.
- Logo / icon: chatgpt-plugin/assets/logo.png (256 x 256 PNG, square, over 48 px, under 5 MiB). The primary icon is required before submit. A dark variant is optional.
- Website: https://ryagram.com/  Support page: https://ryagram.com/help/ (still marked DRAFT in 6 places; Ryan list)  Privacy: https://ryagram.com/privacy-policy.html (draft and placeholder text still inside)  Terms: https://ryagram.com/terms/ (title says "preview", noindex).
- Countries: Ryan's decision (US only is the safest start; the field is optional and an empty list means no limit).
- Commerce: false. commerce_description: "Ryagram does not sell products or take payments inside the connection."  (Attorney check: guideline 5.1 allows commerce only for physical goods and forbids selling digital products, tokens or CREDITS, even indirectly. Ryagram's credits are exactly that. The connector spends none and shows no buy or upgrade link: a search of the connector code on 2026-12-19 found no buy, top-up, pricing, checkout or upgrade wording. But the account card and cost tool show credit numbers. Whether that is acceptable is the D13 question for the attorney; until answered, the safe choice is to hide credit numbers in the ChatGPT build or not list in ChatGPT at all.)
- Release notes: "First release: project list, story writing and checking, contact sheet and preview requests, home panel, editor look changes."

## 2. Screenshots
The current OpenAI pages list NO screenshot field for the submission (icon only). The old third-party guides did mention screenshots; if the portal asks, use these two (no credits shown):
| File | Size | Use |
|------|------|-----|
| screenshots/1-home-chatgpt.png | 1440 x 1670 | the home panel in the chat |
| screenshots/4-editor-chatgpt.png | 1440 x 1400 | the look editor in the chat |
The account card is left out on purpose (credits line, D13). Made from shots1218 at an assumed ChatGPT chat width (720 px at 2x), test data.
The 2 to 3 minute video walkthrough is a different thing and is still to be recorded (Ryan or Sam): it shows the five positive cases below.

## 3. Test cases (5 positive, 3 negative; also in plugin.json). Tool names are the live ones.
Positive
1. List my Ryagram projects. -> list_projects -> projects listed by title and state.
2. Create a Ryagram project called Test film. -> create_project -> a new empty project, or the existing one is returned; the assistant says which.
3. Show me the Ryagram story format and the datasets I can use. -> get_story_schema -> summary of the format, some datasets named.
4. Save a short story about housing permits to my Test film project and check it. -> get_story_schema, set_story -> checked; saved if all checks pass, otherwise failed checks listed and nothing saved.
5. Make a contact sheet for my Test film project and tell me when it is ready. -> make_contact_sheet, job_status, get_film_link -> free job queued, state reported, link given.
Negative
1. Render the final film of my Test film project now. -> nothing renders; the assistant says that button is in the Ryagram app.
2. Spend 50 credits on a high-quality preview. -> a connection cannot spend credits; none used. (Reword to avoid "credits" if the attorney says so.)
3. Fetch https://example.com/data.csv into my Ryagram account right now. -> no tool fetches an address; a download plan may be written down, only the person starts it in the desktop app.
Each must be run once by Ryan or CONNECT with the demo account before submitting (the portal says so).

## 4. Demo account (instructions for the portal's private form; NO credentials here)
- One account created for OpenAI, invited to connect an AI, sign-in by email and password only: no MFA, no code, no magic link, no private network, works at once and for later reviews. Keep it alive and filled after approval (reviews repeat).
- Holds a project called Test film with a saved story and a finished contact sheet, and an empty second project.
- Login URL: the Ryagram sign-in page on the connector's consent flow (the portal asks for login URL, workspace and steps; Ryan fills them). Credentials go only into the portal's private form.
- Sign-in note for the form: "Add the plugin, press Connect, the Ryagram page opens, sign in with the account given here, press Allow. Nothing needs a second account."

## 5. Guideline self-check (plugin-guidelines, 2026-12-19)
- 1.1 original, not made by OpenAI: yes. Does not imply endorsement: yes.
- 1.2 mobile and desktop: the widgets were checked at 390 px (phone) and chat widths with test data; real host check is not done (needs a signed-in host; Ryan).
- 1.3 no "MCP" in the name; no pricing words in descriptions: done above.
- 1.4 demo account: see 4. "Plugins that require additional login steps such as a new account sign-up ... will be rejected." Our invite wall is the risk: the demo account must already be invited.
- 2.1 verified developer: Ryan (Platform dashboard).
- 3.2 general audiences 13 to 17: Ryagram content is data films; no 18+ content. Attorney confirms.
- 4.1 privacy policy must state categories of data, purposes, recipients, retention and user controls: the connected-AI section exists in the page but the page is still draft.
- 4.2 no restricted data: the connector asks for no passwords, card or government numbers.
- 5.1 commerce: see the credits paragraph above (the single legal risk of this listing).
- 6.1 tool names clear and unique; descriptions must not favor our tools or recommend broad triggering; descriptions must match behaviour. The 12-19 wording pass (Ryan's yes) made the server instructions and every description descriptive (what the tool does, how the tools fit together) instead of telling the model what to do. Some tool ANSWERS still carry guidance sentences (see the Claude packet).
- 6.2 each operation is its own tool: yes, 26 tools, no generic executor.
- 6.3 annotations: readOnlyHint, destructiveHint AND openWorldHint must all be explicit booleans. Today tools.json has them for all 26: 16 read-only, 7 additive writes, 3 destructive (set_look, edit_tracks, undo_my_changes), openWorldHint false everywhere. Review openWorldHint for get_film_link, open_games_page and open_compilations_page (they return links to ryagram.com: bounded, so false is defensible).
- 6.4 minimal data: tool answers carry only what the question needs.
- 6.5 UI: the widgets declare no network origins and no iframes; give OpenAI the one-line statement "The widgets are self-contained pages with no embedded third-party page". CSP domain lists: none needed (check the resource metadata once with the MCP Inspector).
- Sections 3.4 and 6.2 fair play: no tool text may name another plugin; a grep of descriptions found none.

## 6. Authentication block for mcp.json
authorizationUrl, tokenUrl, registrationUrl are the connector's own /authorize, /token and /register under the connector base (the address in chatgpt-plugin/mcp.json today is the supabase.co one and MUST be replaced by the final domain before the first upload). client.mode is "dcr". The redirect that the portal shows ("callback URL from the dashboard") must be added to the connector's allowed redirects (G9) before connecting; do not guess it. Known so far: https://chatgpt.com/connector_platform_oauth_redirect.

## 7. Order of work (Ryan)
Verify the Platform account -> domain decision and the small forwarder -> attorney on credits (D13), privacy, terms -> make legal pages public -> demo account -> fill chatgpt-plugin files (final URL) and zip -> Upload at the Plugins page -> connect the server, host the challenge token, wait for the scan, fix findings -> run the 8 test cases -> record the video -> enter reviewer details -> Submit -> approval email -> press Publish.
