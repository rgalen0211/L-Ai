// The person's topic against the catalog, on the SERVER (Ryan 12-14: the builder's Free column comes from real source lookups for the person's topic).
// The same rules as the page's matcher (assets/app-describe.js: match, levelOf, placeFit, yearFit, textYears). A page file cannot be imported by an edge function,
// so this is a line-by-line copy, and tests/topic-match-parity.test.mjs runs BOTH on the real catalog and many asks and fails on any difference.
// A change here or there is a change in both, or that test fails.
type Json = any;

export const STOP = new Set(("a an and the of in on at by for to from with per my our your every each all any over time since until " +
  "show me film map race top how much many what where when year years county counties state states country city cities u s us " +
  "united america american recorded history dot dots second seconds").split(" "));

export const SYNONYMS: Record<string, string[]> = {
  murder: ["homicide", "death"], murders: ["homicide", "death"], killing: ["homicide", "death"], killings: ["homicide", "death"],
  homes: ["housing", "permit"], home: ["housing", "permit"], houses: ["housing", "permit"], house: ["housing", "permit"], building: ["housing", "permit"], built: ["housing", "permit"],
  jobs: ["unemployment", "work", "employment"], job: ["unemployment", "work", "employment"], jobless: ["unemployment"],
  pay: ["income"], wages: ["income"], earnings: ["income"], money: ["income"], rich: ["income"],
  fat: ["obesity"], weight: ["obesity"], restaurants: ["fast", "food"], burgers: ["fast", "food"],
  people: ["population"], residents: ["population"], grew: ["population"], growth: ["population"],
};

const stem = (w: string) => (w.length > 4 && w.endsWith("ies")) ? w.slice(0, -3) + "y" : (w.length > 3 && w.endsWith("s") && !w.endsWith("ss")) ? w.slice(0, -1) : w;
function words(text: unknown): string[] {
  return String(text || "").toLowerCase().split(/[^a-z0-9]+/).filter((w) => w && !STOP.has(w) && !/^\d+$/.test(w));
}
export function topicTerms(text: unknown) {
  return [...new Set(words(text))].map((w) => ({ word: w, any: [...new Set([stem(w), ...(Object.prototype.hasOwnProperty.call(SYNONYMS, w) ? SYNONYMS[w] : []).map(stem)])] }));
}

export const LEVELS = ["country", "state", "county", "city"];
export function levelOf(geo: unknown): string {
  const g = String(geo || "").toLowerCase();
  if (/county|counties/.test(g)) return "county";
  if (/city|cities|place/.test(g)) return "city";
  if (/state/.test(g)) return "state";
  if (/countr|world|nation/.test(g)) return "country";
  return "";
}
export function placeFit(d: Json, place: string) {
  const lv = levelOf(d.geography);
  if (!place || place === "country") return { ok: true, notes: [] as string[] };
  if (!lv) return { ok: false, notes: ["We cannot tell which places this data covers."] };
  if (LEVELS.indexOf(lv) < LEVELS.indexOf(place)) return { ok: false, notes: [`This data is by ${lv === "country" ? "country" : lv === "state" ? "state" : lv}, not by ${place === "county" ? "county" : place}.`] };
  return { ok: true, notes: [] as string[] };
}

const yearOf = (p: unknown) => { const m = /^(\d{4})/.exec(String(p || "")); return m ? +m[1] : null; };
export function yearFit(d: Json, from?: string, to?: string) {
  const a = yearOf(d.period && d.period.from), b = yearOf(d.period && d.period.to);
  const notes: string[] = []; let ok = true;
  const f = from ? +from : null, t = to ? +to : null;
  if (f && b && f > b) { ok = false; notes.push(`This data ends in ${b}, before your first year.`); }
  if (t && a && t < a) { ok = false; notes.push(`This data starts in ${a}, after your last year.`); }
  if (ok && f && a && f < a) notes.push(`Starts in ${a}, after your first year.`);
  if (ok && t && b && t > b) notes.push(`Ends in ${b}, before your last year.`);
  return { ok, notes, from: a, to: b };
}

const okYear = (v: unknown) => (/^\d{4}$/.test(String(v || "")) && +String(v) >= 1600 && +String(v) <= 2100) ? String(v) : "";
export function textYears(text: unknown) {
  const t = String(text || "").toLowerCase(), Y = "(1[6-9]\\d\\d|20\\d\\d|2100)";
  let m = new RegExp(`(?:between\\s+)?\\b${Y}\\s*(?:-|to|and|through|until)\\s*${Y}\\b`).exec(t);
  if (m) return +m[1] <= +m[2] ? { from: okYear(m[1]), to: okYear(m[2]) } : { from: "", to: "" };
  const out = { from: "", to: "" };
  m = new RegExp(`\\b(since|from|after|starting(?: in)?)\\s+${Y}\\b`).exec(t); if (m) out.from = okYear(m[1] === "after" ? +m[2] + 1 : m[2]);
  m = new RegExp(`\\b(until|till|through|to|before|up to)\\s+${Y}\\b`).exec(t);
  if (m) { const to = okYear(m[1] === "before" ? +m[2] - 1 : m[2]); if (to && (!out.from || +to >= +out.from)) out.to = to; }
  return out;
}
const withTextYears = (a: Json) => { if (!a || (a.from && a.to)) return a; const t = textYears(a.text); return { ...a, from: a.from || t.from, to: a.to || t.to }; };

/** { matches, closest, terms }: every dataset sharing a topic word (with what it does not cover), best first; when none, up to 3 that fit the place and years, labelled NOT the same thing. */
export function matchTopic(catalog: Json[], ask: Json) {
  ask = withTextYears(ask);
  ask = ask || {};
  const terms = topicTerms(ask.text);
  const list = Array.isArray(catalog) ? catalog : [];
  const scored: Json[] = [];
  for (const d of list) {
    const hay = new Set(words(`${d.title} ${d.topic}`).map(stem));
    const hits = terms.filter((t) => t.any.some((w) => hay.has(w)));
    if (!hits.length) continue;
    const place = placeFit(d, ask.place), years = yearFit(d, ask.from, ask.to);
    scored.push({ dataset: d, matched: hits.map((t) => t.word), fits: place.ok && years.ok, notCovered: [...place.notes, ...years.notes], score: hits.length });
  }
  scored.sort((x, y) => (Number(y.fits) - Number(x.fits)) || (y.score - x.score) || String(x.dataset.title).localeCompare(String(y.dataset.title)));
  let closest: Json[] = [];
  if (!scored.length) {
    closest = list.filter((d) => placeFit(d, ask.place).ok && yearFit(d, ask.from, ask.to).ok).slice(0, 3)
      .map((d) => ({ dataset: d, note: "It is not the same thing." }));
  }
  return { matches: scored, closest, terms: terms.map((t) => t.word) };
}
