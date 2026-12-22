# mcp.ryagram.com in front of the connector: a free Cloudflare Worker (CONNECT, 2026-12-19)

Status: PREPARED, NOT SWITCHED ON. Nothing was deployed, no Cloudflare or Supabase account was opened, no setting was changed, no live address was called.
Files: supabase/connect-proxy/worker.mjs, supabase/connect-proxy/wrangler.toml, tests/connect-proxy-1219.test.mjs (10 tests), tools/connect-proxy-mutants.py (15 fault checks, all caught).
Order Ryan gave: Claude directory first; ChatGPT later.

## 1. What it is
Today the connector answers at https://jxtkfishqfxuptwjzczz.supabase.co/functions/v1/connect/mcp. Both directories want the address to be the service's own domain (Anthropic: "the MCP server domain should match your service"; OpenAI: the domain-check file must be served on the MCP host, and the address can never change after publishing).
The Worker answers at https://mcp.ryagram.com and passes each request to the same function:

    client -> https://mcp.ryagram.com/<path>?<query>  --Worker-->  https://jxtk...supabase.co/functions/v1/connect/<path>?<query>

- The connector's address becomes https://mcp.ryagram.com/mcp. Sign-in pages are /authorize, /token, /register, /revoke and /.well-known/... on the same host.
- The Worker keeps nothing, logs nothing, adds no login, calls only the one fixed upstream, and answers only for mcp.ryagram.com (its free workers.dev address and preview addresses are turned off in wrangler.toml).
- It never follows a redirect (the sign-in answers with a 302 the client has to receive), drops cookies and Cloudflare/client-address headers, and sends no forwarding headers.
- It can serve ChatGPT's domain-check file itself (/.well-known/openai-apps-challenge, the exact token from a variable; 404 while the variable is empty), which the supabase.co host cannot do.
- Free plan fit (Cloudflare's limits page, read 2026-12-19): Workers Free allows 100,000 requests a day, 10 ms of CPU and 50 subrequests per request; this Worker does no work of its own. A tool call is one request, a sign-in about five. If it ever runs out the paid Workers plan is a few dollars a month: that is Ryan's money decision, not mine.

## 2. First question (only Ryan can answer): where does ryagram.com's DNS live today?
A Worker custom domain needs an ACTIVE Cloudflare zone for ryagram.com on the same account (Cloudflare's custom-domains page, read 2026-12-19; it also says a custom domain cannot be created on a hostname that already has a CNAME record, so mcp.ryagram.com must have no record yet). The "CNAME only" partial setup that leaves DNS elsewhere is, as far as I know, not on the free plan (not rechecked).
- A. ryagram.com is already on Cloudflare: go to section 3.
- B. It is not (the site is a GitHub Pages site with its own DNS at the registrar or elsewhere): the whole domain's nameservers move to Cloudflare. That is the one risky step in this plan, because every existing record must be copied first: the site's own records (GitHub Pages), the MAIL records (MX, SPF, DKIM, DMARC: the support mailbox depends on them), any verification TXT records and every other subdomain. Cloudflare's setup scans and imports records; compare the imported list with the current one line by line before changing nameservers; change nameservers outside business hours; keep the old DNS page open for a quick rollback. Ryan or someone he trusts with the registrar does this; CONNECT cannot see or touch it.
- C. Not wanted: use a different, cheap domain that is only for the connector. Rejected here because the listing should be a ryagram.com address; mentioned for completeness.
- D. Fallback with no domain work: the Worker's free workers.dev address. It is not a ryagram.com address (the domain-match rule fails) and would have to be given up later (the address changes), so it is NOT recommended for any directory.

## 3. Steps (Ryan, in the Cloudflare dashboard; no command line needed)
1. Create or sign in to a free Cloudflare account (no card needed for Workers Free). Add ryagram.com as a site on the Free plan and finish section 2 (the zone must say Active).
2. Workers and Pages -> Create -> Worker -> name it ryagram-mcp-proxy -> Deploy the starter, then Edit code and paste the whole of supabase/connect-proxy/worker.mjs over it -> Deploy.
3. In the Worker: Settings -> Variables and Secrets -> add as plain-text variables: PUBLIC_HOST = mcp.ryagram.com ; UPSTREAM_BASE = https://jxtkfishqfxuptwjzczz.supabase.co/functions/v1/connect ; OPENAI_CHALLENGE_TOKEN = (leave empty for Claude).
4. In the Worker: Settings -> Domains and Routes -> Add -> Custom domain -> mcp.ryagram.com. Cloudflare creates the DNS record and the certificate itself (a few minutes).
5. Settings -> Domains and Routes: turn OFF the workers.dev route and preview URLs; Settings -> Observability: leave Workers Logs off.
6. In the zone's Security settings, make sure Bot Fight Mode / Super Bot Fight Mode and any managed challenge do not apply to mcp.ryagram.com (add a Configuration or WAF skip rule for the host, or turn Bot Fight Mode off for the zone). Claude and ChatGPT call from their own servers; a bot challenge answers them with a web page and the connection fails with "couldn't reach the MCP server". Do not add caching or Rocket Loader/minify rules for this host.
7. Test the Worker alone first (public, harmless GETs; Ryan or CC1 runs them, CONNECT does not call live addresses): `https://mcp.ryagram.com/.well-known/oauth-authorization-server` must answer the same JSON as the supabase.co one. At this point it still names the supabase.co issuer: that is expected until section 4.

Same thing with the command line (optional): in supabase/connect-proxy remove the leading # of the three `[[routes]]` lines in wrangler.toml, then `npx wrangler deploy`. The wrangler command was denied to CONNECT's session on purpose, so Ryan runs it.

## 4. Switch-on: what changes in the OAuth and redirect setup (in this order)
| # | What | Change | Why / effect |
|---|------|--------|--------------|
| 1 | Edge function setting CONNECT_PUBLIC_URL (Supabase dashboard -> Edge Functions -> connect -> secrets; runbook note 2) | set to `https://mcp.ryagram.com` (no path, no trailing slash) | It is the only thing that decides what the function advertises. After it: issuer = https://mcp.ryagram.com; authorize, token, register, revoke = https://mcp.ryagram.com/<name>; protected-resource `resource` = https://mcp.ryagram.com/mcp; the 401 challenge points at https://mcp.ryagram.com/.well-known/oauth-protected-resource. Proven in the test with the real router. |
| 2 | Resource check at /authorize | none (code unchanged) | A sign-in that names the old supabase.co address as its resource is refused with a 4xx once the address is pinned. So: people who added the connector at the old address remove it and add https://mcp.ryagram.com/mcp. |
| 3 | Tokens already issued | none | They are looked up by hash, not by host, so a connection made earlier keeps working until its owner disconnects it. Refreshing a token still works at the old address. |
| 4 | Redirect rows (connect_redirect_allowlist, G9) | none | They list the clients' own callbacks, which do not change: claude.ai and claude.com `.../api/mcp/auth_callback`, and ChatGPT's `https://chatgpt.com/connector_platform_oauth_redirect` plus the exact one OpenAI's portal shows (ChatGPT, later). Claude Code's loopback needs no row. |
| 5 | Consent page and CONNECT_CONSENT_URL | none | The consent page is the site's own page (ryagram.com/app/#/connect/consent) and decides through the project's own database function (connect_consent_decide), not through the connector address. The connector has no consent route. |
| 6 | Client ID Metadata Documents (CONNECT_CIMD) | none now | Still off. Anthropic prefers CIMD or Anthropic-held credentials to dynamic registration for busy listings; Ryan decides separately. |
| 7 | MCP Origin / CORS | none | The function already answers CORS with * and exposes WWW-Authenticate; the Worker passes those headers unchanged. |
| 8 | Site pages that show the address | change at switch-on, by WEB or CONNECT on Ryan's word | assets/app-connect.js (connectorAddress builds supabase.co + /functions/v1/connect/mcp: change to the new address) and its tests; connect-ai/index.html (three places); docs/connect-runbook.md; docs/connect-guides/README.md. Until the switch these stay as they are, because they must tell people the address that works today. |
| 9 | Directory files | at switch-on: server.url in both listing JSONs and the ChatGPT mcp.json becomes https://mcp.ryagram.com/mcp | Today they carry `planned_url` beside the live address; `node tools/connect-directory.mjs --check` must stay ok. |
| 10 | The check tools | run with the new base | tools/connect-e2e.mjs --url https://mcp.ryagram.com/mcp --token-env RYAGRAM_E2E_TOKEN (Ryan or CC1; a test account's token kept in the environment variable, never typed). The discovery-proof tool refuses the live project by design; use the next test instead. |

Order: Worker and domain (section 3) -> test GETs -> Ryan sets CONNECT_PUBLIC_URL -> check the three discovery answers show mcp.ryagram.com -> add the connector yourself in Claude as a custom connector at https://mcp.ryagram.com/mcp, press Connect, sign in, press Allow, run each tool once -> only then change the site pages and the listing files -> submit to the Claude directory.

Rollback (one minute): delete the CONNECT_PUBLIC_URL setting (the function goes back to naming its supabase.co address, which still works because the Worker sends no forwarding headers) and, if wanted, remove the custom domain in Cloudflare. Nothing else was changed, so nothing else needs undoing.

## 5. Claude first, ChatGPT later
- Claude directory (now): needs sections 3 and 4, then the submission steps in CLAUDE-DIRECTORY-PACKET.md. Claude's own callback is https://claude.ai/api/mcp/auth_callback; Claude gives discovery and token endpoints 10 seconds (30 for refresh): the Worker adds only a few milliseconds, but a cold start of the function was never timed from outside (a Ryan/CC1 row). Anthropic's callers must not meet a bot challenge (step 6).
- ChatGPT (later): needs the Worker (done), the attorney's answer on credits (D13), then in OpenAI's portal: copy the challenge token it shows into the Worker variable OPENAI_CHALLENGE_TOKEN (exact token, nothing else), open https://mcp.ryagram.com/.well-known/openai-apps-challenge to see it answers, then connect. The address cannot change after publishing, so do not publish to ChatGPT before the Claude listing has proved the address in daily use.

## 6. Risks and limits (plain)
- DNS move (section 2, B) is the only step that can break something else (the site or mail). Everything else is reversible in a minute.
- The Worker is one more thing that can fail: Cloudflare or the free quota. A failure shows as a 502 with a plain sentence. Watch the first days.
- The Worker cannot make the connector more private or more secure than it is; it passes the bearer token straight through and sees it in flight, like any proxy. It keeps and logs nothing (tests pin that: no storage, no logging, one upstream, no cookies).
- Anthropic's WAF note: discovery requests come from Anthropic's published address range; any security rule in front of mcp.ryagram.com must let that range through.
- The 10 ms CPU limit of the free plan is far above this Worker's use; the 100,000-a-day request limit is the only number to watch once there are many users.
- Existing testers who connected at the old address must add the new address (row 2). If that is a problem a small code change can accept both addresses for a while: say so and CONNECT will do it on a branch.
