// community-thumb: keeps our own copy of a Ryagram video's YouTube picture (see core.ts). NOT DEPLOYED. No migration: the public bucket is made on the first call.
//   npx.cmd supabase functions deploy community-thumb --project-ref <ref> --no-verify-jwt
// The JWT is checked inside (verifyActiveUser: an AI's token and a WAITING person are refused) and the database says whether the caller is an admin (is_app_admin).
import { createClient } from "npm:@supabase/supabase-js@2.117.2";
import { activeGate, verifyActiveUser } from "../_shared/oauth_guard.ts";
import { guardedServe, resolveServiceKey } from "../_shared/service_key.ts";
import { resolveSiteOrigins } from "../_shared/site_origins.ts";
import { BUCKET, handle, MAX_BYTES } from "./core.ts";

const sk = resolveServiceKey();
const serve = guardedServe(sk);

const url = Deno.env.get("SUPABASE_URL")!;
const service = createClient(url, sk.forClient, { auth: { persistSession: false } });
const asCaller = (jwt: string) => createClient(url, Deno.env.get("SUPABASE_ANON_KEY")!, { auth: { persistSession: false }, global: { headers: { Authorization: `Bearer ${jwt}` } } });

async function put(path: string, bytes: Uint8Array) {
  const upload = () => service.storage.from(BUCKET).upload(path, bytes, { contentType: "image/jpeg", upsert: true, cacheControl: "86400" });
  let { error } = await upload();
  if (error) {                                    // the first time: the bucket is not there yet
    const made = await service.storage.createBucket(BUCKET, { public: true, fileSizeLimit: MAX_BYTES, allowedMimeTypes: ["image/jpeg"] });
    if (made.error) throw new Error(error.message);
    ({ error } = await upload());
    if (error) throw new Error(error.message);
  }
}

serve((req) => handle(req, {
  allowedOrigins: resolveSiteOrigins(),
  verifyUser: (jwt) => verifyActiveUser(service.auth, jwt, activeGate(service)),
  async isAdmin(jwt) {
    const { data, error } = await asCaller(jwt).rpc("is_app_admin");
    return !error && data === true;
  },
  fetch: (u, init) => fetch(u, init),
  store: put,
}));
