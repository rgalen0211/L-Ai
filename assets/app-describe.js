// "Describe your film": the manual front door for data films (Ryan 12-06 12:41; paper proposals/GAMES-DESCRIBE-YOUR-FILM-1206.md).
// A person types what the film is about, picks a place and years; this file matches that against the catalog the guided-builder
// function returns and says, for every match, WHY it matched and what it does NOT cover. It never picks a weaker match for the person,
// and when nothing matches it says so plainly, with the closest datasets labelled as not the same thing. The screens come later; this
// part is pure functions so every rule is tested on its own.
// OFF until Ryan says yes to the words: enabled() reads the account switch 'describeFilm', which nothing sets yet.
(function () {
  'use strict';

  // Words that do not carry the topic.
  const STOP = new Set(('a an and the of in on at by for to from with per my our your every each all any over time since until ' +
    'show me film map race top how much many what where when year years county counties state states country city cities u s us ' +
    'united america american recorded history dot dots second seconds').split(' '));

  // Plain words a person types, mapped to the words the catalog uses. Small on purpose: each line is a claim that the two mean the
  // same thing, so a line is added only when it is true (ENGINE 12-06: "murder" is "homicide").
  const SYNONYMS = {
    murder: ['homicide', 'death'], murders: ['homicide', 'death'], killing: ['homicide', 'death'], killings: ['homicide', 'death'],
    homes: ['housing', 'permit'], home: ['housing', 'permit'], houses: ['housing', 'permit'], house: ['housing', 'permit'], building: ['housing', 'permit'], built: ['housing', 'permit'],
    jobs: ['unemployment', 'work', 'employment'], job: ['unemployment', 'work', 'employment'], jobless: ['unemployment'],
    pay: ['income'], wages: ['income'], earnings: ['income'], money: ['income'], rich: ['income'],
    fat: ['obesity'], weight: ['obesity'], restaurants: ['fast', 'food'], burgers: ['fast', 'food'],
    people: ['population'], residents: ['population'], grew: ['population'], growth: ['population'],
  };

  const stem = w => (w.length > 4 && w.endsWith('ies')) ? w.slice(0, -3) + 'y' : (w.length > 3 && w.endsWith('s') && !w.endsWith('ss')) ? w.slice(0, -1) : w;
  function words(text) {
    return String(text || '').toLowerCase().split(/[^a-z0-9]+/).filter(w => w && !STOP.has(w) && !/^\d+$/.test(w));
  }
  // The person's topic words, each with the catalog words it may stand for.
  function topicTerms(text) {
    return [...new Set(words(text))].map(w => ({ word: w, any: [...new Set([stem(w), ...(SYNONYMS[w] || []).map(stem)])] }));
  }

  // Place levels, smallest last. A dataset has ONE level (ENGINE 12-06), read from its geography label.
  const LEVELS = ['country', 'state', 'county', 'city'];
  function levelOf(geo) {
    const g = String(geo || '').toLowerCase();
    if (/county|counties/.test(g)) return 'county';
    if (/city|cities|place/.test(g)) return 'city';
    if (/state/.test(g)) return 'state';
    if (/countr|world|nation/.test(g)) return 'country';
    return '';
  }
  // The place the person picked: 'country' (whole country), 'state' (one state), 'county' (counties in a state), 'city'.
  // Returns what this dataset can and cannot do for it, in plain sentences.
  function placeFit(d, place) {
    const lv = levelOf(d.geography);
    if (!place || place === 'country') return { ok: true, notes: [] };
    if (!lv) return { ok: false, notes: ['We cannot tell which places this data covers.'] };
    if (LEVELS.indexOf(lv) < LEVELS.indexOf(place)) return { ok: false, notes: [`This data is by ${lv === 'country' ? 'country' : lv === 'state' ? 'state' : lv}, not by ${place === 'county' ? 'county' : place}.`] };
    return { ok: true, notes: [] };
  }

  const yearOf = p => { const m = /^(\d{4})/.exec(String(p || '')); return m ? +m[1] : null; };
  // The person's years against the data's own first and last year. Never quietly changed: every clip is a sentence.
  function yearFit(d, from, to) {
    const a = yearOf(d.period && d.period.from), b = yearOf(d.period && d.period.to);
    const notes = []; let ok = true;
    const f = from ? +from : null, t = to ? +to : null;
    if (f && b && f > b) { ok = false; notes.push(`This data ends in ${b}, before your first year.`); }
    if (t && a && t < a) { ok = false; notes.push(`This data starts in ${a}, after your last year.`); }
    if (ok && f && a && f < a) notes.push(`Starts in ${a}, after your first year.`);
    if (ok && t && b && t > b) notes.push(`Ends in ${b}, before your last year.`);
    return { ok, notes, from: a, to: b };
  }

  // Match the description against the catalog. Returns { matches, closest, terms }:
  //  matches: datasets that share a topic word with the description (with why, and what they do not cover), best first;
  //  closest: when nothing matches, up to 3 datasets that fit the place and years, labelled as NOT the same thing.
  // A match that does not fit the place or years is still shown, with the reason, never hidden and never swapped.
  function match(catalog, ask) {
    ask = ask || {};
    const terms = topicTerms(ask.text);
    const list = Array.isArray(catalog) ? catalog : [];
    const scored = [];
    for (const d of list) {
      const hay = new Set(words(`${d.title} ${d.topic}`).map(stem));
      const hits = terms.filter(t => t.any.some(w => hay.has(w)));
      if (!hits.length) continue;
      const place = placeFit(d, ask.place), years = yearFit(d, ask.from, ask.to);
      scored.push({ dataset: d, matched: hits.map(t => t.word), fits: place.ok && years.ok, notCovered: [...place.notes, ...years.notes], score: hits.length });
    }
    scored.sort((x, y) => (y.fits - x.fits) || (y.score - x.score) || String(x.dataset.title).localeCompare(String(y.dataset.title)));
    let closest = [];
    if (!scored.length) {
      closest = list.filter(d => placeFit(d, ask.place).ok && yearFit(d, ask.from, ask.to).ok).slice(0, 3)
        .map(d => ({ dataset: d, note: 'It is not the same thing.' }));
    }
    return { matches: scored, closest, terms: terms.map(t => t.word) };
  }

  // What the description asks of the film itself, read from the text, so the page can say plainly what is and is not built.
  // ENGINE 12-06: dots (1 dot = N), years and seconds per YEAR exist; seconds per DOT does not.
  function asks(text) {
    const t = String(text || '').toLowerCase();
    const out = {};
    const dot = /1\s*dot\s*=\s*([\d,]+)/.exec(t); if (dot) out.dotValue = +dot[1].replace(/,/g, '');
    const perDot = /([\d.]+)\s*s(?:ec(?:ond)?s?)?\s*(?:per|a|each)\s*dot/.exec(t); if (perDot) out.secondsPerDot = +perDot[1];
    const perYear = /([\d.]+)\s*s(?:ec(?:ond)?s?)?\s*(?:per|a|each)\s*year/.exec(t); if (perYear) out.secondsPerYear = +perYear[1];
    if (/all (recorded )?(u\.?s\.? )?history|all time|ever recorded/.test(t)) out.allHistory = true;
    if (/time of (death|day)|hour|exact time/.test(t)) out.timeOfDay = true;
    return out;
  }

  // The honest answers to those asks, as sentences (proposed words; Ryan's yes before they show).
  function askNotes(a, d) {
    const notes = [];
    const y = d ? yearFit(d) : null;
    if (a.secondsPerDot) notes.push({ ask: `${a.secondsPerDot} s per dot`, answer: 'Seconds per dot is not built yet. We offer seconds per year.' });
    if (a.allHistory) notes.push({ ask: 'All of history', answer: y && y.from ? `This data starts in ${y.from}.` : 'We start at the first year the data has, and say so.' });
    if (a.timeOfDay) notes.push({ ask: 'Time of day', answer: d && d.period && d.period.cadence ? `This data is ${d.period.cadence}, not by time of day.` : 'Public data like this is by year or month, not by time of day.' });
    return notes;
  }

  // The account's switch list (the same helper Compilations and Games use); nothing turns 'describeFilm' on yet.
  const enabled = () => !!(window.ryagramSwitches && window.ryagramSwitches.featureOn('describeFilm') === true);

  window.ryagramDescribe = { enabled, match, asks, askNotes, topicTerms, levelOf, placeFit, yearFit, SYNONYMS, STOP, LEVELS };
})();
