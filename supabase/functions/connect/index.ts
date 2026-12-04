// Ryagram AI connections (CONNECT, option B). One Edge Function: the authorization server (OAuth 2.1 + PKCE + DCR) and both faces of
// the tool layer (MCP over Streamable HTTP, and REST/OpenAPI). Deploy (it does its own authentication, so the platform check is off):
//   npx supabase functions deploy connect --project-ref <ref> --no-verify-jwt
//
// Settings (Dashboard > Edge Functions > Secrets; none is ever in the repo or in a log):
//   CONNECT_DB_URL        pooler (transaction mode) connection string for the role connect_runner. That role can execute connect_* only.
//   CONNECT_CONSENT_URL   e.g. https://ryagram.com/app/#/connect/consent?request=   (the request id is appended)
//   CONNECT_APP_URL       e.g. https://ryagram.com/app/
//   CONNECT_MCP_APP       (optional) "on" shows the inline Ryagram card in assistants that render MCP Apps. Anything else = off, the connector exactly as it was.
//   CONNECT_CHAT_EDITOR   (optional, needs CONNECT_MCP_APP) "on" opens the live editor inside the chat (the panel and its tools). Anything else = off.
//   CONNECT_HOME_PANEL    (optional, needs CONNECT_MCP_APP) "on" lists open_ryagram_home and serves the Ryagram home panel (the person's departments). Anything else = off.
//   CONNECT_UI_DOMAIN     (optional, with CONNECT_MCP_APP) Claude's sandbox origin for this server: 32 hex characters + .claudemcpcontent.com (sha256 of the server URL; see proposals/CONNECT-MCP-APP-PLAN-1105.md)
//   CONNECT_CIMD          (optional, default off) "on" = accept Claude's published identity; ONLY after the cimd migration is applied to that project
//   CONNECT_PUBLIC_URL    (recommended) https://<ref>.supabase.co/functions/v1/connect  pins the issuer address; if absent the platform's SUPABASE_URL is used
// There is NO Supabase key here: not the service role, not the anon key. The function never reads a Supabase JWT.
import postgres from "npm:postgres@3.4.5";
import Ajv2020 from "npm:ajv@8.17.1/dist/2020.js";
import { makeCompile } from "../connect-core/ajv_adapter.ts";
import { sha256hex, json } from "../connect-core/oauth.ts";
import { handleRequest } from "../connect-core/router.ts";
import { CIMD_ALLOWED, defaultCimdFetcher } from "../connect-core/cimd.ts";
import { ConnectDb } from "./db.ts";

const dbUrl = Deno.env.get("CONNECT_DB_URL") ?? "";
const consentUrl = Deno.env.get("CONNECT_CONSENT_URL") ?? "";
const appUrl = Deno.env.get("CONNECT_APP_URL") ?? "https://ryagram.com/app/";
// "Use Claude's published identity" (client ID metadata documents) is OFF unless this setting is exactly "on". It must stay off wherever the SQL
// migration 20261110000100_connect_cimd.sql has not been applied: with it on, the metadata tells Claude to use that method and every sign-in would fail.
const cimdOn = (Deno.env.get("CONNECT_CIMD") ?? "").trim().toLowerCase() === "on";
// CONNECT_PREPARED_DATA (default off): "on" = the AI may hand Ryagram a table (submit_prepared_data, list_my_data) and the submit_data scope is advertised. Set it in the SAME step as the site push that turns uploads on; until then none of it exists, so no table can wait for a card the person cannot see (GAMES 11-21).
const preparedDataOn = (Deno.env.get("CONNECT_PREPARED_DATA") ?? "").trim().toLowerCase() === "on";
// The address clients are told to use. Inside the platform the request's own Host is an internal name (edge-runtime.supabase.com, found by the
// pre-flight), so it must not be derived from the request. CONNECT_PUBLIC_URL pins it; without that, the platform's own project address
// (SUPABASE_URL, a public address and NOT a key) plus /functions/v1/connect. Never the request headers on the platform.
const projectUrl = (Deno.env.get("SUPABASE_URL") ?? "").replace(/\/+$/, "");
const publicBase = Deno.env.get("CONNECT_PUBLIC_URL") || (/^https:\/\/[a-z0-9]+\.supabase\.co$/.test(projectUrl) ? `${projectUrl}/functions/v1/connect` : undefined);

// A malformed connection string must not take the module down, and its error text must never be printed (it can hold the URL).
// prepare:false because the transaction pooler does not support prepared statements; one connection per isolate.
// deno-lint-ignore no-explicit-any
let sql: any = null;
try { sql = dbUrl ? postgres(dbUrl, { prepare: false, max: 1, idle_timeout: 20, connect_timeout: 10 }) : null; } catch { sql = null; }
const db = new ConnectDb(async (text, params) => {
  if (!sql) throw Object.assign(new Error("not configured"), { code: "CONFIG" });
  return await sql.unsafe(text, params as unknown[]) as unknown as Record<string, unknown>[];
}, appUrl);
const compile = makeCompile(Ajv2020);
const mcpApp = { enabled: Deno.env.get("CONNECT_MCP_APP") === "on", chatEditor: Deno.env.get("CONNECT_CHAT_EDITOR") === "on", homePanel: Deno.env.get("CONNECT_HOME_PANEL") === "on", probe: Deno.env.get("CONNECT_MAP_PROBE") === "on", preparedData: preparedDataOn, uiDomain: Deno.env.get("CONNECT_UI_DOMAIN") || undefined, appUrl };

Deno.serve(async (req) => {
  try {
    if (!sql || !consentUrl) return json(503, { error: "This connection is not set up yet." });
    return await handleRequest(req, {
      store: db.authStore(), consentUrl, publicBase,
      cimd: cimdOn ? { fetch: defaultCimdFetcher, allowed: CIMD_ALLOWED } : undefined,
      preparedData: preparedDataOn,
      mcp: {
        data: null as never, policy: db.policy(), deps: { compile }, mcpApp,
        async verifyToken(token: string) { return await db.verify(await sha256hex(token)); },
        dataFor: (_t: string, p: { tokenHash: string }) => db.data(p),
      },
    });
  } catch (e) {
    console.error("connect:", (e as { code?: string }).code ?? "error");        // never the message: it could hold a value
    return json(500, { error: "Something went wrong. Try again in a moment." });
  }
});
