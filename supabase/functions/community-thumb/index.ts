// community-thumb: keeps our own copy of a Ryagram video's YouTube picture (see core.ts). NOT DEPLOYED. No migration: the private bucket is made on the first call.
//   npx.cmd supabase functions deploy community-thumb --project-ref <ref> --no-verify-jwt
// The GET limit is the connector's hit counter over CONNECT_DB_URL (already set for connect-core; role connect_runner). No new SQL and no new secret.
// The JWT is checked inside (verifyActiveUser: an AI's token and a WAITING person are refused) and the database says whether the caller is an admin (is_app_admin).
import { createClient } from "npm:@supabase/supabase-js@2.117.2";
import postgres from "npm:postgres@3.4.5";
import { activeGate, verifyActiveUser } from "../_shared/oauth_guard.ts";
import { guardedServe, resolveServiceKey } from "../_shared/service_key.ts";
import { resolveSiteOrigins } from "../_shared/site_origins.ts";
import { BUCKET, handle, MAX_BYTES, PAGE } from "./core.ts";

const sk = resolveServiceKey();
const serve = guardedServe(sk);

const url = Deno.env.get("SUPABASE_URL")!;
const service = createClient(url, sk.forClient, { auth: { persistSession: false } });
const asCaller = (jwt: string) => createClient(url, Deno.env.get("SUPABASE_ANON_KEY")!, { auth: { persistSession: false }, global: { headers: { Authorization: `Bearer ${jwt}` } } });

const visitor = createClient(url, Deno.env.get("SUPABASE_ANON_KEY")!, { auth: { persistSession: false } });
const PRIVATE = { public: false, fileSizeLimit: MAX_BYTES, allowedMimeTypes: ["image/jpeg"] };

let locked = false;                                // 12-23's version made the bucket public: shut that way in before serving anything
async function lock() {
  if (locked) return;
  const { data } = await service.storage.getBucket(BUCKET);
  if (data?.public) {
    const { error } = await service.storage.updateBucket(BUCKET, PRIVATE);
    if (error) throw new Error(error.message);
  }
  locked = !!data;
}

async function put(path: string, bytes: Uint8Array) {
  await lock();
  const upload = () => service.storage.from(BUCKET).upload(path, bytes, { contentType: "image/jpeg", upsert: true, cacheControl: "86400" });
  let { error } = await upload();
  if (error) {                                    // the first time: the bucket is not there yet
    const made = await service.storage.createBucket(BUCKET, PRIVATE);
    if (made.error) throw new Error(error.message);
    ({ error } = await upload());
    if (error) throw new Error(error.message);
  }
}

// The connector's counter. A malformed string must not take the module down, and its error text is never printed (it can hold the URL).
const dbUrl = Deno.env.get("CONNECT_DB_URL") ?? "";
// deno-lint-ignore no-explicit-any
let sql: any = null;
try { sql = dbUrl ? postgres(dbUrl, { prepare: false, max: 1, idle_timeout: 20, connect_timeout: 10 }) : null; } catch { sql = null; }

serve((req) => handle(req, {
  async hit(caller, bucket, max, windowSeconds) {
    if (!sql) throw new Error("not configured");
    const rows = await sql.unsafe("select public.connect_anon_hit($1::text, $2::text, $3::int, $4::int) as r", [caller, bucket, max, windowSeconds]);
    return rows[0]?.r === true;
  },
  allowedOrigins: resolveSiteOrigins(),
  verifyUser: (jwt) => verifyActiveUser(service.auth, jwt, activeGate(service)),
  async isAdmin(jwt) {
    const { data, error } = await asCaller(jwt).rpc("is_app_admin");
    return !error && data === true;
  },
  fetch: (u, init) => fetch(u, init),
  store: put,
  async load(path) {
    const { data, error } = await service.storage.from(BUCKET).download(path);
    return error || !data ? null : new Uint8Array(await data.arrayBuffer());
  },
  async feed(before) {
    const { data, error } = await visitor.rpc("community_feed", { p_kind: "video", p_before: before, p_limit: PAGE });
    if (error || !Array.isArray(data)) throw new Error(error?.message ?? "the feed was not a list");
    return data;
  },
  lock,
}));
