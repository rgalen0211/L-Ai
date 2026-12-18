// guided-builder (WEB's front end for ENGINE's compileFilm): the guided "Make a film step by step" page asks this function three things, as a signed-in person:
//   { action: "catalog" }                       the datasets a person may be shown (listable AND usable on the installed worker), each with its source and licence
//   { action: "describe", dataset }             one dataset in full: measures, coverage, film types, known gaps, method changes, source and licence
//   { action: "compile", request }              the story for a film request (ENGINE's compileFilm), or EVERY reason it refused
//   { action: "sources", ask }                  the sources for a person's topic (Ryan 12-14, the new builder's Free column): each matching dataset with its source and licence
//   { action: "upload_views", geography }       what Ryagram offers for an uploaded spreadsheet of US states or US counties (Ryan 12-15): the film types and ENGINE's own answers
// The rules are the engine's: catalog_rules.ts decides who may be listed (RULINGS 2026-10-17), film.ts compiles and checks the story against the worker's own schema.
// Nothing here chooses, hides or rounds anything. Tested in tests/guided-builder.test.mjs. App sessions only: index.ts verifies with the shared verifyAppUser guard, which refuses a connected AI's (OAuth) token before Supabase is even asked; a connected AI uses CONNECT's
// connect_* functions, which sit on the same film.ts.
import { CATALOG } from "../_shared/catalog_data.ts";
import { listableEntries } from "../_shared/catalog_rules.ts";
import { compileFilm, FILM_TYPES, FilmError } from "../_shared/film.ts";
import { matchTopic } from "../_shared/topic_match.ts";
import { VIEW_FIELDS } from "../_shared/view_fields_data.ts";

type Json = any;

export interface Deps {
  allowedOrigins: string[];
  verifyUser(jwt: string): Promise<{ id: string } | null>;
}

const MAX_BODY = 40_000;     // a request carries at most a look (16 KB) and a few short fields

/** What a person is shown about a dataset: everything the page needs to choose, and the source and licence to read BEFORE committing. */
export function forPerson(e: Json): Json {
  return {
    id: e.id, title: e.title, topic: e.topic, publisher: e.publisher, url: e.url, source_line: e.source_line,
    licence: e.licence, licence_short: e.licence_short,
    geography: { label: e.geography.label, noun: e.geography.noun, kind: e.geography.kind },
    period: e.period, window: e.window,
    measures: e.measures.map((m: Json) => ({ id: m.id, label: m.label, unit: m.unit, selectable: m.story_measure !== null })),
    film_types: e.film_types, known_gaps: e.known_gaps, methodology_breaks: e.methodology_breaks, missing_is_ambiguous: e.missing_is_ambiguous === true,
    continuous_colour: e.style?.choropleth?.continuous === true,
  };
}

const listed = (catalog: Json[]) => listableEntries({ usableOnly: true }, catalog);

export function catalogFor(catalog: Json[] = CATALOG): Json[] {
  return listed(catalog).map((e) => ({
    id: e.id, title: e.title, topic: e.topic, publisher: e.publisher, url: e.url, licence_short: e.licence_short,
    geography: e.geography.label, period: e.period, film_types: e.film_types,
  })).sort((a, b) => a.topic.localeCompare(b.topic) || a.title.localeCompare(b.title));
}

// The new builder's Free column (Ryan 12-14): the person's topic, place and years against every dataset a person may be shown, on the server, so the list is the real catalog's
// and the catalog itself never leaves the server. Each source carries its publisher, link, source line and licence, and in plain sentences what it does not cover.
// No paid source is listed anywhere yet: the answer says so, and lists none (no prices).
const PLACES = ["world", "country", "state", "county"];
export function readAsk(a: Json): { text: string; place: string; from: string; to: string } | null {
  if (!a || typeof a !== "object" || Array.isArray(a)) return null;
  const text = typeof a.text === "string" ? a.text.trim() : "";
  if (!text || text.length > 300) return null;
  const place = a.place === undefined || a.place === null || a.place === "" ? "country" : a.place;
  if (typeof place !== "string" || !PLACES.includes(place)) return null;
  const year = (v: unknown) => (v === undefined || v === null || v === "" ? "" : typeof v === "string" && /^\d{4}$/.test(v) ? v : null);
  const from = year(a.from), to = year(a.to);
  if (from === null || to === null) return null;
  return { text, place, from, to };
}
const MAX_SOURCES = 12;
export function sourcesFor(ask: { text: string; place: string; from: string; to: string }, catalog: Json[] = CATALOG): Json {
  const entries = listed(catalog);
  const card = (id: string) => {
    const e = entries.find((x: Json) => x.id === id);
    return {
      id: e.id, title: e.title, topic: e.topic, publisher: e.publisher, url: e.url, source_line: e.source_line, licence: e.licence, licence_short: e.licence_short,
      geography: e.geography.label, period: e.period, film_types: e.film_types,
    };
  };
  const found = matchTopic(catalogFor(catalog), { text: ask.text, place: ask.place === "world" ? "country" : ask.place, from: ask.from, to: ask.to });
  return {
    free: found.matches.slice(0, MAX_SOURCES).map((m: Json) => ({ ...card(m.dataset.id), matched: m.matched, fits: m.fits, not_covered: m.notCovered })),
    closest: found.closest.map((c: Json) => ({ ...card(c.dataset.id), note: c.note })),
    more: Math.max(0, found.matches.length - MAX_SOURCES),
    terms: found.terms,
    paid: { listed: 0, note: "Paid sources are coming soon." },
  };
}

/** ENGINE's answers for one dataset, with the engine's list of states and its dot limit; null when the engine was not asked about it (a dataset listed after the file was made). */
export function viewFieldsFor(id: string): Json {
  const d = Object.prototype.hasOwnProperty.call(VIEW_FIELDS.datasets, id) ? VIEW_FIELDS.datasets[id] : null;
  return d ? { ...JSON.parse(JSON.stringify(d)), states: VIEW_FIELDS.states, limits: VIEW_FIELDS.limits } : null;
}

// An uploaded spreadsheet (Ryan 12-15, the new builder's "Upload your own data"). The database takes two shapes (confirm_dataset_mapping): US states and US counties.
// The catalog side: Ryagram offers an upload as a map and as lines, the two films the BYOD path already makes (app-templates buildFor); ENGINE's answers (VIEW_FIELDS.uploads,
// asked exactly as the worker hands an upload over) say which views of each it draws. Narrow this one list to offer less.
export const UPLOAD_SHAPES = ["us_states", "us_counties"];
export const UPLOAD_FILM_TYPES = ["map", "line"];
export function uploadViewsFor(geography: unknown): Json {
  if (typeof geography !== "string" || !UPLOAD_SHAPES.includes(geography)) return null;
  const vf = VIEW_FIELDS.uploads && VIEW_FIELDS.uploads[geography];
  return { geography, film_types: [...UPLOAD_FILM_TYPES], view_fields: vf ? { ...JSON.parse(JSON.stringify(vf)), states: VIEW_FIELDS.states, limits: VIEW_FIELDS.limits } : null };
}

export async function handle(req: Request, deps: Deps, catalog: Json[] = CATALOG): Promise<Response> {
  const origin = req.headers.get("origin");
  const allowed = !!origin && deps.allowedOrigins.includes(origin);
  const headers: Record<string, string> = allowed
    ? { "Access-Control-Allow-Origin": origin!, "Vary": "Origin", "Access-Control-Allow-Headers": "authorization, content-type, apikey, x-client-info", "Access-Control-Allow-Methods": "POST, OPTIONS" }
    : { "Vary": "Origin" };
  const reply = (status: number, body: Record<string, unknown>) =>
    new Response(JSON.stringify(body), { status, headers: { ...headers, "Content-Type": "application/json", "Cache-Control": "no-store" } });
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers });
  if (req.method !== "POST") return reply(405, { error: "Use POST." });
  if (!allowed) return reply(403, { error: "Not allowed from this page." });

  const jwt = (req.headers.get("authorization") ?? "").replace(/^Bearer\s+/i, "");
  const user = jwt ? await deps.verifyUser(jwt).catch(() => null) : null;
  if (!user) return reply(401, { error: "Sign in first." });

  let raw: string;
  try { raw = await req.text(); } catch { return reply(400, { error: "Bad request." }); }
  if (raw.length > MAX_BODY) return reply(413, { error: "That request is too large." });
  let body: Json;
  try { body = JSON.parse(raw); } catch { return reply(400, { error: "Bad request." }); }
  if (!body || typeof body !== "object" || Array.isArray(body)) return reply(400, { error: "Bad request." });

  if (body.action === "catalog") return reply(200, { datasets: catalogFor(catalog), film_types: FILM_TYPES });
  if (body.action === "describe") {
    const e = typeof body.dataset === "string" ? listed(catalog).find((x: Json) => x.id === body.dataset) : undefined;
    // view_fields (Ryan 12-14): ENGINE's own answers for this dataset (views, place levels, dots, each with its plain sentence and the clip fields), generated by tools/gen-view-fields.py
    return e ? reply(200, { dataset: forPerson(e), view_fields: viewFieldsFor(e.id) }) : reply(404, { error: "That dataset is not available." });         // unlisted and unknown look the same
  }
  if (body.action === "sources") {
    const ask = readAsk(body.ask);
    if (!ask) return reply(400, { error: "Say what your film is about, in up to 300 characters. Years are four digits." });
    return reply(200, sourcesFor(ask, catalog));
  }
  if (body.action === "upload_views") {
    const got = uploadViewsFor(body.geography);
    return got ? reply(200, got) : reply(400, { error: "Uploads are US states or US counties." });
  }
  if (body.action === "compile") {
    try {
      const { story, report } = compileFilm(body.request, { catalog });                    // audience defaults to "person": only listable entries exist
      return reply(200, { story, report });
    } catch (err) {
      if (err instanceof FilmError) return reply(422, { errors: err.errors });
      console.error(`guided-builder compile: ${(err as Error).message}`);
      return reply(500, { error: "That film couldn't be checked just now. Try again in a minute." });
    }
  }
  return reply(400, { error: "Unknown action." });
}
