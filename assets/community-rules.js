// Community rules, beta 1 (BUILDER 12-06, Ryan's 11:50 line: "the recipe-hub checks ... as code plus tests WEB's page can call").
// Pure functions: no network, no storage, no clock. The same file runs in the Recipes page (window.ryagramCommunityRules) and in node tests (tests/community-rules-1206.test.mjs).
// A LISTING is one card on the Recipes page: { schema, title, summary, licence, preview, recipe }. checkListing(listing, lists) answers
//   { status: 'refused' | 'needs_review' | 'ready_for_review', problems: [{ field, rule, words }], review: [{ field, rule, words }] }
// and NOTHING is ever published by this file: 'ready_for_review' still means a person looks at it before a card is shown.
// lists = { sources, blocked } from community-rules/preview-sources.json and community-rules/blocked-names.json (the page loads them from its own site).
// What it does NOT do: the recipe's full schema check. That is the engine's (Ryagram ryagram/recipe/rules.py), run again when a person re-imports a recipe
// into the app. This file checks what a public card must never carry, which the schema cannot see.
// The path, address and episode patterns are ported from Ryagram ryagram/recipe/portable.py; tests/community-rules-1206.test.mjs holds the shared case list.
// FOR RYAN'S YES: every sentence a person can see is in WORDS below.
(() => {
  const SCHEMA = 'ryagram.community-listing/0';
  const RECIPE_SCHEMAS = ['ryagram.recipe/0', 'ryagram.recipe/1'];
  const LICENCES = ['CC0-1.0', 'CC-BY-4.0'];                       // a closed choice; which ones is Ryan's pick (proposals/BUILDER-LAWYER-REVIEW-ADDENDUM-1206.md item 10a)
  const DECLARATION = '1206a';                                     // the version of the declaration words the author ticked (WORDS.declaration)
  const PREVIEW_KINDS = ['public_domain', 'ryagram_sample'];
  const LIMITS = { title: [3, 60], summary: [10, 300], recipeBytes: 64 * 1024, string: 200, phraseWords: 8, phraseChars: 60, base64Run: 120 };
  const LISTING_KEYS = ['schema', 'title', 'summary', 'licence', 'preview', 'recipe'];
  const LICENCE_KEYS = ['id', 'declared', 'words'];
  const PREVIEW_KEYS = ['kind', 'source_id', 'credit', 'file'];
  const PREVIEW_FILE = /^[a-z0-9][a-z0-9-]{0,62}\.(png|webp|jpg|mp4|webm)$/;     // optional: the preview's bare file name in the page's own folder (WEB's recipes-source); never a path or an address
  const PHRASE_KEYS = ['text', 'phrase'];                          // the words a recipe searches for (find.text, a hook's phrase)

  const WORDS = {
    declaration: 'I wrote this recipe. It names no film, show, song or other work, and it holds no video, sound, picture or lyric.',
    shape: 'This listing is not in the form the Recipes page reads.',
    unknown_key: 'This listing has a part the Recipes page does not know: ',
    title: 'The name must be 3 to 60 characters.',
    summary: 'The description must be 10 to 300 characters.',
    licence: 'Pick one of the licences offered for the recipe.',
    declared: 'Tick the declaration that you wrote the recipe and that it names no one else\'s work.',
    declaration_old: 'The declaration has changed since this was ticked. Read it and tick it again.',
    preview_kind: 'A preview can only be made from public-domain footage on Ryagram\'s checked list, or from Ryagram\'s own sample footage.',
    preview_source: 'That preview footage is not on Ryagram\'s checked list.',
    preview_credit: 'The preview must show the credit line exactly as Ryagram\'s checked list gives it.',
    preview_file: 'The preview file must be a plain file name made by Ryagram, not a path or an address.',
    recipe_shape: 'This is not a Ryagram recipe file.',
    recipe_big: 'The recipe file is too big for a recipe. A recipe holds instructions only, never media.',
    song: 'Song recipes carry lyric lines, so they cannot be listed in Community.',
    invisible: 'Remove the hidden or control characters.',
    long_text: 'A recipe holds short instructions only. Shorten this text.',
    media: 'A recipe never holds a media file. Remove the file name.',
    data_uri: 'A recipe never holds embedded media or data.',
    base64: 'A recipe never holds embedded media or data.',
    web: 'A recipe never holds a web address.',
    email: 'A recipe never holds an e-mail address.',
    path: 'A recipe never holds a folder or file path from a computer.',
    episode: 'A recipe never names an episode or a season.',
    phrase_long: 'The words to find can be at most 8 words and 60 characters, so a recipe never carries a quote or a lyric.',
    blocked: 'A recipe may not name a film, show, song, game, book or other work, or its characters. Remove the name.',
    review_quote: 'A person will check this: it looks like a quoted title.',
    review_mark: 'A person will check this: it has a trademark or copyright sign.',
    review_word: 'A person will check this: it has a word often used for a show or a studio.',
    review_names: 'A person will check this: it has a run of capitalised words, which may be a name or a title.',
  };

  const MEDIA_EXT = ['.mp4', '.mkv', '.mov', '.avi', '.webm', '.m4v', '.mpg', '.mpeg', '.wmv', '.flv', '.mp3', '.wav', '.flac', '.m4a', '.aac', '.ogg', '.srt', '.vtt',
    '.lrc', '.jpg', '.jpeg', '.png', '.gif', '.webp', '.heic', '.ass', '.ssa'];                         // portable.py's list, plus lyric files and pictures
  const BS = String.fromCharCode(92);
  // Ported from portable.py _PATTERNS (same meaning); a backslash is built from BS so this file holds no escape a copy can mangle. Web and e-mail are tried
  // FIRST so the sentence names them: portable.py reads 'https://' as the drive path 's:/' (both refuse it; only the words differ).
  const PATTERNS = [
    [/\bhttps?:\/\/|\bwww\./i, 'web'],
    [/[\w.+-]+@[\w-]+\.[\w.-]+/, 'email'],
    [/\bfile:/i, 'path'],
    [new RegExp('[A-Za-z]:[' + BS + BS + '/]'), 'path'],
    [new RegExp(BS + BS + BS + BS), 'path'],
    [new RegExp(BS + BS), 'path'],
    [/(^|\s)(\/[A-Za-z0-9._-]+){2,}/, 'path'],
    [new RegExp('(^|[' + BS + BS + '/])' + BS + '.' + BS + '.($|[' + BS + BS + '/])'), 'path'],
    [/\bs\d{1,2}\s?e\d{1,3}\b/i, 'episode'],
    [/\b(season|series)\s*\d+\b|\bepisode\s*\d+\b|\bep\.?\s*\d{1,3}\b/i, 'episode'],
  ];
  const INVISIBLE = /[\u0000-\u001f\u007f-\u009f\u00ad\u061c\u115f\u1160\u180e\u200b-\u200f\u2028-\u202e\u2060-\u2064\u2066-\u206f\u3164\ufe00-\ufe0f\ufeff\uffa0\ufff9-\ufffb]/;
  const REVIEW_WORDS = /\b(season|seasons|series|episode|episodes|official|trailer|soundtrack|studios?|pictures|entertainment|franchise|sequel|prequel|spin-?off|fandom|fan[- ]?made|cast of)\b/i;
  const REVIEW_MARK = /[\u00a9\u00ae\u2122\u2120]|\((c|r|tm)\)/i;
  const REVIEW_QUOTE = /["\u201c\u201d\u00ab\u00bb][^"\u201c\u201d\u00ab\u00bb]{2,}["\u201c\u201d\u00ab\u00bb]|(^|\s)'[^']*\s[^']*'(\s|$|[.,;:!?])/;
  const CAPS_RUN = /(^|[^.!?:]\s)([A-Z][a-z'\u2019]+)(\s+[A-Z][a-z'\u2019]+)+/;          // two or more Capitalised words in a row, at the start or after a word (not after a full stop: "Done. Then" is two sentences)

  const own = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
  const isObj = v => v !== null && typeof v === 'object' && !Array.isArray(v);
  const fold = s => String(s).normalize('NFKC').toLowerCase().replace(/['\u2019`]/g, '').replace(/[^\p{L}\p{N}]+/gu, ' ').trim();

  function* strings(node, where) {
    if (typeof node === 'string') { yield [where, node]; return; }
    if (Array.isArray(node)) { for (let i = 0; i < node.length; i++) yield* strings(node[i], `${where}[${i}]`); return; }
    if (isObj(node)) for (const k of Object.keys(node)) { yield [`${where}.${k}`, k]; yield* strings(node[k], `${where}.${k}`); }
  }
  const lastKey = where => where.replace(/\[\d+\]$/, '').split('.').pop();

  function closedKeys(obj, allowed, field, out) {
    for (const k of Object.keys(obj)) if (!allowed.includes(k)) out.push({ field: `${field}.${k}`, rule: 'unknown_key', words: WORDS.unknown_key + k });
  }

  function textProblems(where, text, out, review, { scanCaps }) {
    if (INVISIBLE.test(text)) { out.push({ field: where, rule: 'invisible', words: WORDS.invisible }); return; }
    const low = text.toLowerCase();
    for (const ext of MEDIA_EXT) if (new RegExp(ext.replace('.', BS + '.') + '($|[^\\w])').test(low)) { out.push({ field: where, rule: 'media', words: WORDS.media }); break; }
    if (/\bdata:[a-z]+\/[\w.+-]+[;,]/i.test(text)) out.push({ field: where, rule: 'data_uri', words: WORDS.data_uri });
    if (new RegExp('[A-Za-z0-9+/]{' + LIMITS.base64Run + ',}={0,2}').test(text)) out.push({ field: where, rule: 'base64', words: WORDS.base64 });
    for (const [re, rule] of PATTERNS) if (re.test(text)) { out.push({ field: where, rule, words: WORDS[rule] }); break; }
    if (REVIEW_QUOTE.test(text)) review.push({ field: where, rule: 'review_quote', words: WORDS.review_quote });
    if (REVIEW_MARK.test(text)) review.push({ field: where, rule: 'review_mark', words: WORDS.review_mark });
    if (REVIEW_WORDS.test(text)) review.push({ field: where, rule: 'review_word', words: WORDS.review_word });
    if (scanCaps && CAPS_RUN.test(text)) review.push({ field: where, rule: 'review_names', words: WORDS.review_names });
  }

  // A blocked name matches as whole words after folding (case, accents in compatibility form, punctuation, apostrophes), so "The  Example-Show!" and "the example show" are one.
  function blockedHits(text, blocked) {
    const hay = ` ${fold(text)} `;
    const hits = [];
    for (const b of blocked || []) {
      const needle = fold(b && b.name);
      if (needle && hay.includes(` ${needle} `)) hits.push(b.name);
    }
    return hits;
  }

  function checkListing(listing, lists) {
    const problems = [], review = [];
    const sources = (lists && lists.sources) || [], blocked = (lists && lists.blocked) || [];
    const done = () => ({ status: problems.length ? 'refused' : review.length ? 'needs_review' : 'ready_for_review', problems, review });
    if (!isObj(listing) || listing.schema !== SCHEMA) { problems.push({ field: 'schema', rule: 'shape', words: WORDS.shape }); return done(); }
    closedKeys(listing, LISTING_KEYS, 'listing', problems);

    const t = listing.title, s = listing.summary;
    if (typeof t !== 'string' || t.trim().length < LIMITS.title[0] || t.length > LIMITS.title[1]) problems.push({ field: 'title', rule: 'title', words: WORDS.title });
    if (typeof s !== 'string' || s.trim().length < LIMITS.summary[0] || s.length > LIMITS.summary[1]) problems.push({ field: 'summary', rule: 'summary', words: WORDS.summary });

    const lic = listing.licence;
    if (!isObj(lic)) problems.push({ field: 'licence', rule: 'licence', words: WORDS.licence });
    else {
      closedKeys(lic, LICENCE_KEYS, 'licence', problems);
      if (!LICENCES.includes(lic.id)) problems.push({ field: 'licence.id', rule: 'licence', words: WORDS.licence });
      if (lic.declared !== true) problems.push({ field: 'licence.declared', rule: 'declared', words: WORDS.declared });
      else if (lic.words !== DECLARATION) problems.push({ field: 'licence.words', rule: 'declaration_old', words: WORDS.declaration_old });
    }

    const pv = listing.preview;
    if (!isObj(pv) || !PREVIEW_KINDS.includes(pv.kind)) problems.push({ field: 'preview.kind', rule: 'preview_kind', words: WORDS.preview_kind });
    else {
      closedKeys(pv, PREVIEW_KEYS, 'preview', problems);
      const src = sources.find(x => x && x.id === pv.source_id && x.kind === pv.kind);
      if (!src) problems.push({ field: 'preview.source_id', rule: 'preview_source', words: WORDS.preview_source });
      else if (pv.credit !== src.credit) problems.push({ field: 'preview.credit', rule: 'preview_credit', words: WORDS.preview_credit });
      if (own(pv, 'file') && (typeof pv.file !== 'string' || !PREVIEW_FILE.test(pv.file))) problems.push({ field: 'preview.file', rule: 'preview_file', words: WORDS.preview_file });
    }

    const r = listing.recipe;
    if (!isObj(r) || !RECIPE_SCHEMAS.includes(r.schema) || typeof r.name !== 'string' || !Array.isArray(r.slots)) {
      problems.push({ field: 'recipe', rule: 'recipe_shape', words: WORDS.recipe_shape });
    } else {
      let bytes = Infinity;
      try { bytes = new TextEncoder().encode(JSON.stringify(r)).length; } catch (e) { bytes = Infinity; }
      if (bytes > LIMITS.recipeBytes) problems.push({ field: 'recipe', rule: 'recipe_big', words: WORDS.recipe_big });
      if (own(r, 'song') || own(r, 'lines') || own(r, 'lyrics')) problems.push({ field: 'recipe.song', rule: 'song', words: WORDS.song });
    }

    // Every string in the card and the recipe, keys included: what a public card must never carry, and what a person should look at.
    const seen = [['title', t], ['summary', s], ...(isObj(r) ? [...strings(r, 'recipe')] : [])];
    for (const [where, text] of seen) {
      if (typeof text !== 'string') continue;
      const isPhrase = PHRASE_KEYS.includes(lastKey(where)) && where.startsWith('recipe.');
      if (where.startsWith('recipe.') && !isPhrase && text.length > LIMITS.string) problems.push({ field: where, rule: 'long_text', words: WORDS.long_text });
      if (isPhrase && (text.length > LIMITS.phraseChars || text.trim().split(/\s+/).filter(Boolean).length > LIMITS.phraseWords)) {
        problems.push({ field: where, rule: 'phrase_long', words: WORDS.phrase_long });
      }
      textProblems(where, text, problems, review, { scanCaps: where === 'summary' || isPhrase });
      for (const name of blockedHits(text, blocked)) problems.push({ field: where, rule: 'blocked', words: WORDS.blocked, name });
    }
    return done();
  }

  // The lines a person sees for a result, in order, each once.
  function sentences(result) {
    const out = [];
    for (const p of [...(result.problems || []), ...(result.review || [])]) if (!out.includes(p.words)) out.push(p.words);
    return out;
  }

  window.ryagramCommunityRules = Object.freeze({ SCHEMA, RECIPE_SCHEMAS, LICENCES, DECLARATION, PREVIEW_KINDS, LIMITS, WORDS, MEDIA_EXT, checkListing, sentences, blockedHits, fold });
})();
