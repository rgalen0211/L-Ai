# Directory packets, 2026-12-19 (CONNECT, for Ryan)

Nothing was submitted, no portal was opened signed in, no credential was typed anywhere. Paper and files only.

Files here:
- CLAUDE-DIRECTORY-PACKET.md : the Claude Connectors Directory (claude.ai/directory/manage, "MCP connector").
- CHATGPT-DIRECTORY-PACKET.md : the ChatGPT directory (OpenAI now calls entries "plugins"; ZIP upload at the Platform dashboard's Plugins page).
- chatgpt-plugin/ : draft plugin.json, mcp.json and icons for that ZIP. Remove the _DRAFT key in each file before zipping and replace the server address with the final domain.
- CLOUDFLARE-MCP-DOMAIN.md : (12-19, Ryan's second request) the prepared mcp.ryagram.com address through a free Cloudflare Worker: steps, config, and what changes in the OAuth/redirect setup. Files: ../../connect-proxy/ (worker.mjs, wrangler.toml). NOT switched on.
- screenshots/ : 1-home-*, 2-account-claude, 4-editor-* (cut from D:\Ryagram-scratch\CONNECT\shots1218; test data; widths assumed, not measured in the real host).
Older papers still hold the reasoning (proposals/CONNECT-DIRECTORY-LISTINGS.md and the 11-27 facts paper); supabase/directory/*.json and SUBMISSION-CHECKLIST.md are the machine-checked drafts (`node tools/connect-directory.mjs --check` = ok, 26 tools). The two JSON files were synced to the packets' words on 12-19 (home panel, view picker, own data, look); `--check` is ok.

## What is checked and what is not
Checked on 2026-12-19, from the vendors' own pages: Anthropic submission, review-criteria (pre-submission checklist), authentication and verification pages; OpenAI plugin submission and plugin-guidelines pages.
NOT checked: Anthropic's Software Directory Terms and Policy (the legal text), OpenAI's help article 20001040 and usage policies; the portals themselves (they need a signed-in account); the real Claude and ChatGPT hosts (our widgets were only tested in a stand-in host); every tool with bad input through the MCP Inspector. Anything marked RISK in the packets is a reading of the vendors' rules, not a ruling.

## ONLY RYAN CAN DO (in order)
Accounts and verification
1. Claude: a paid Claude plan that may submit; open claude.ai/directory/manage; decide who holds the Directory permission (needed to press Publish).
2. OpenAI: a Platform account; individual or business verification in organisation settings (the directory shows that name); owner role or Apps Management Write.
3. Company legal name and a primary contact for review updates (Anthropic company step).
4. Support mailbox: confirm it is read every day (both portals email feedback there; the address is in anthropic-listing.json, not repeated here).
Decisions
5. Custom domain (G1): decided as mcp.ryagram.com through a free Cloudflare Worker; PREPARED, not on. Ryan answers where ryagram.com's DNS lives (the zone must be active on Cloudflare; moving nameservers is the one risky step), follows CLOUDFLARE-MCP-DOMAIN.md sections 3 and 4, and sets CONNECT_PUBLIC_URL. Then CONNECT flips the address in the site pages and both JSON files and the plugin files.
6. Invite wall (G10): keep for the first submission, or open connections to every signed-in account. Reviewers must be able to sign in without signing up first.
7. Client ID Metadata Documents: switch the CIMD secret on before listing? (Anthropic prefers it to dynamic registration for busy listings.)
8. Whether to list in ChatGPT at all (Q555: Claude first, ChatGPT only after the attorney answers D13).
9. Country availability (ChatGPT); URL slug "ryagram" (Claude, permanent); the final name (Ryagram, or Ryagram Data Films).
10. (Done 12-19.) Wording pass on tool descriptions and server instructions.
Legal (attorney, not me)
11. Privacy policy page: still carries draft and placeholder text; must state data categories, purposes, recipients, retention and controls, and cover connected AI assistants.
12. Terms page: title says "preview", page is noindex.
13. D13: credits shown in a directory app. OpenAI forbids selling credits, tokens or digital products, even indirectly, and any upgrade or checkout link; Anthropic's policy text was not read this time.
14. Anthropic's "AI media generation" acknowledgement (and the excluded category "generate images, video or audio through AI models"): does a data film drawn by Ryagram's own engine count? Compilations and any future Animation Studio need their own reading.
15. Age statement (OpenAI: suitable for ages 13 to 17).
Public pages (WEB or Ryan)
16. connect-ai page and help page must be public (today connect-ai is noindex and help says DRAFT in six places).
Test accounts
17. Create two reviewer accounts (one per vendor) with the invite, a project with a saved story and a finished contact sheet; no MFA, code or magic link. Enter credentials ONLY where the vendor asks (OpenAI's private review form; Anthropic's reviewer email). Keep them alive after approval.
18. Run the five positive and three negative ChatGPT cases yourself once, and every tool once in MCP Inspector and as a Claude custom connector (the portal asks you to confirm this).
Media
19. Record the 2 to 3 minute video walkthrough for OpenAI (Ryan or Sam).
20. Retake the carousel shots in the real Claude host once the look is final, if you want them from the real thing.
Submit
21. Tick the acknowledgements, read each form back once, press Submit. Later: press Publish. Reply to reviewer mail the same day.

## What CONNECT can do next, only if Ryan types it
Sync the new wording into the two JSON files; the wording pass on descriptions; a CIMD branch test; bad-input run of all 26 tools in a local server; a fourth carousel shot; sign-in re-test after the domain is chosen.
