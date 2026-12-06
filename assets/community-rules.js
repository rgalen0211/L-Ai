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
  const LIMITS = { title: [3, 60], summary: [10, 300], recipeBytes: 64 * 1024, string: 200, phraseWords: 10, phraseChars: 80, base64Run: 120 };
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
    phrase_long: 'The words to find can be at most 10 words and 80 characters, so a recipe never carries a long quote or a verse.',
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
    if (pv === null) { /* no preview yet: the card says so; nothing to check */ }
    else if (!isObj(pv) || !PREVIEW_KINDS.includes(pv.kind)) problems.push({ field: 'preview.kind', rule: 'preview_kind', words: WORDS.preview_kind });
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

  // ---------------------------------------------------------------- MEDIA (Ryan 12-06 11:53: Community shares recipes AND media that does not violate copyright)
  // Allowed: the person's own footage, photos and recordings; public-domain works; works under a licence that allows sharing (named); Ryagram data films made
  // from public data. Never: copyrighted material the person has no right to share, and the standing never-list. These checks cannot see inside a file: they
  // hold the person to a declaration, keep the card's words clean, refuse a file already taken down, and send every card to a person before it is shown.
  // USER UPLOADS ARE CLOSED (UPLOADS_OPEN false) until counsel's items are done (DMCA agent registration, terms): only Ryagram's own posts pass the gate.
  const MEDIA_SCHEMA = 'ryagram.community-media/0';
  const UPLOADS_OPEN = false;
  const MEDIA_DECLARATION = '1206m';
  const NEVER_DECLARATION = '1206n';
  const MEDIA_KEYS = ['schema', 'title', 'summary', 'kind', 'file', 'source', 'licence', 'credit', 'source_page', 'people', 'declaration', 'never'];
  const FILE_KEYS = ['name', 'type', 'bytes', 'sha256'];
  const PEOPLE_KEYS = ['real_people', 'minors', 'realistic_other', 'consent'];
  const DECL_KEYS = ['declared', 'words'];
  const MEDIA_TYPES = {
    video: { ext: ['mp4', 'webm'], type: ['video/mp4', 'video/webm'], max: 200 * 1024 * 1024 },
    picture: { ext: ['png', 'jpg', 'jpeg', 'webp'], type: ['image/png', 'image/jpeg', 'image/webp'], max: 20 * 1024 * 1024 },
    sound: { ext: ['mp3', 'm4a', 'ogg', 'wav'], type: ['audio/mpeg', 'audio/mp4', 'audio/ogg', 'audio/wav'], max: 50 * 1024 * 1024 },
  };
  const SOURCES = ['my_own', 'public_domain', 'open_licence', 'ryagram_data_film'];
  // Which licence each source may carry. Sharing must be allowed by the licence itself; NoDerivatives is left out because a Ryagram film is usually an edit.
  const SOURCE_LICENCES = {
    my_own: ['CC0-1.0', 'CC-BY-4.0', 'CC-BY-SA-4.0', 'CC-BY-NC-4.0'],
    public_domain: ['PDM-1.0', 'CC0-1.0'],
    open_licence: ['CC0-1.0', 'CC-BY-4.0', 'CC-BY-SA-4.0', 'CC-BY-NC-4.0', 'CC-BY-NC-SA-4.0'],
    ryagram_data_film: ['CC-BY-4.0'],
  };
  const REAL_PEOPLE = ['none', 'only_me', 'others'];
  const REPORT_SCHEMA = 'ryagram.community-report/0';
  const REPORT_REASONS = ['copyright', 'private_person', 'sexual_real_person', 'minor', 'impersonation', 'harassment', 'other'];
  const URGENT = ['sexual_real_person', 'minor', 'impersonation'];                     // hidden at once while a person looks
  const REPORT_KEYS = ['schema', 'item_id', 'reason', 'note'];
  Object.assign(LIMITS, { reportNote: 500, mediaTitle: [3, 80], mediaSummary: [0, 500], credit: [3, 200] });

  Object.assign(WORDS, {
    media_declaration: 'I made this, or I have the right to share it, and the licence I picked is the one it is shared under.',
    never_declaration: 'It shows no sexual content of a real person, nothing that harms or exploits a child, no harassment, and no one pretending to be a real private person. Anyone whose realistic face or voice is in it has agreed.',
    uploads_closed: 'Sharing your own media is coming soon. For now, Community shows only what Ryagram posts.',
    media_shape: 'This upload is not in the form Community reads.',
    media_title: 'The name must be 3 to 80 characters.',
    media_summary: 'The description can be at most 500 characters.',
    media_kind: 'Pick whether this is a video, a picture or a sound.',
    file_name: 'The file name must be a plain name ending in the right type, with no folder in it.',
    file_type: 'That kind of file cannot be shared here.',
    file_big: 'That file is too big to share here.',
    file_hash: 'The file is missing its fingerprint.',
    taken_down: 'This file was taken down before and cannot be shared again.',
    source: 'Say where this came from: your own, public domain, shared under an open licence, or a Ryagram data film.',
    media_licence: 'That licence does not fit where this came from. Pick one of the licences offered.',
    credit_needed: 'Say who made it, the way its licence or archive asks to be credited.',
    source_page_needed: 'Give the https address of the page that shows its licence.',
    data_film_ours: 'Only Ryagram posts its own data films here.',
    declaration_media: 'Tick the declaration that you made this or have the right to share it.',
    never_ticked: 'Tick the declaration about what Community never shows.',
    people: 'Say whether real people appear in it.',
    consent: 'Anyone whose realistic face or voice is in it must have agreed. Tick that they have, or do not share it.',
    review_people: 'A person will check this: other people appear in it.',
    review_minor: 'A person will check this: a child appears in it.',
    report_shape: 'That report is not in the form Community reads.',
    report_reason: 'Pick why you are reporting this.',
    report_note: 'The note can be at most 500 characters, with no address or link.',
    report_copyright: 'For a copyright claim, use the copyright notice page so the claim has what the law asks for. Your report also asks a person to look now.',
    report_urgent: 'Thank you. This is hidden while a person looks at it.',
    report_queued: 'Thank you. A person will look at this.',
  });

  const SHA256 = /^[0-9a-f]{64}$/;
  const HTTPS_PAGE = /^https:\/\/[a-z0-9.-]+\.[a-z]{2,}(\/[^\s]*)?$/i;

  function decl(obj, words, field, rule, oldRule, out) {
    if (!isObj(obj) || obj.declared !== true) { out.push({ field, rule, words: WORDS[rule] }); return; }
    closedKeys(obj, DECL_KEYS, field, out);
    if (obj.words !== words) out.push({ field: `${field}.words`, rule: oldRule, words: WORDS[oldRule] });
  }

  // by: 'ryagram' for Ryagram's own posts (the Beta gallery); anything else is a user upload, refused while uploads are closed.
  function checkMedia(item, lists, by) {
    const problems = [], review = [];
    const blocked = (lists && lists.blocked) || [], takendown = (lists && lists.takendown) || [];
    const done = () => ({ status: problems.length ? 'refused' : review.length ? 'needs_review' : 'ready_for_review', problems, review });
    if (!UPLOADS_OPEN && by !== 'ryagram') problems.push({ field: 'upload', rule: 'uploads_closed', words: WORDS.uploads_closed });
    if (!isObj(item) || item.schema !== MEDIA_SCHEMA) { problems.push({ field: 'schema', rule: 'media_shape', words: WORDS.media_shape }); return done(); }
    closedKeys(item, MEDIA_KEYS, 'media', problems);

    const t = item.title, s = item.summary === undefined ? '' : item.summary;
    if (typeof t !== 'string' || t.trim().length < LIMITS.mediaTitle[0] || t.length > LIMITS.mediaTitle[1]) problems.push({ field: 'title', rule: 'media_title', words: WORDS.media_title });
    if (typeof s !== 'string' || s.length > LIMITS.mediaSummary[1]) problems.push({ field: 'summary', rule: 'media_summary', words: WORDS.media_summary });

    const spec = MEDIA_TYPES[item.kind];
    if (!spec) problems.push({ field: 'kind', rule: 'media_kind', words: WORDS.media_kind });
    const f = item.file;
    if (!isObj(f)) problems.push({ field: 'file', rule: 'file_name', words: WORDS.file_name });
    else {
      closedKeys(f, FILE_KEYS, 'file', problems);
      const m = typeof f.name === 'string' ? /^[A-Za-z0-9][A-Za-z0-9 ._-]{0,99}\.([a-z0-9]{2,4})$/.exec(f.name) : null;
      if (!m || f.name.includes('..')) problems.push({ field: 'file.name', rule: 'file_name', words: WORDS.file_name });
      else if (spec && (!spec.ext.includes(m[1].toLowerCase()) || !spec.type.includes(f.type))) problems.push({ field: 'file.type', rule: 'file_type', words: WORDS.file_type });
      if (spec && (!Number.isInteger(f.bytes) || f.bytes <= 0 || f.bytes > spec.max)) problems.push({ field: 'file.bytes', rule: 'file_big', words: WORDS.file_big });
      if (typeof f.sha256 !== 'string' || !SHA256.test(f.sha256)) problems.push({ field: 'file.sha256', rule: 'file_hash', words: WORDS.file_hash });
      else if (takendown.includes(f.sha256)) problems.push({ field: 'file.sha256', rule: 'taken_down', words: WORDS.taken_down });
    }

    const src = item.source;
    if (!SOURCES.includes(src)) problems.push({ field: 'source', rule: 'source', words: WORDS.source });
    else {
      if (!SOURCE_LICENCES[src].includes(item.licence)) problems.push({ field: 'licence', rule: 'media_licence', words: WORDS.media_licence });
      const needsCredit = src !== 'my_own';
      const c = item.credit;
      if (needsCredit && (typeof c !== 'string' || c.trim().length < LIMITS.credit[0] || c.length > LIMITS.credit[1])) problems.push({ field: 'credit', rule: 'credit_needed', words: WORDS.credit_needed });
      if (src === 'open_licence' && (typeof item.source_page !== 'string' || !HTTPS_PAGE.test(item.source_page))) problems.push({ field: 'source_page', rule: 'source_page_needed', words: WORDS.source_page_needed });
      if (src === 'ryagram_data_film' && by !== 'ryagram') problems.push({ field: 'source', rule: 'data_film_ours', words: WORDS.data_film_ours });
    }

    decl(item.declaration, MEDIA_DECLARATION, 'declaration', 'declaration_media', 'declaration_old', problems);
    decl(item.never, NEVER_DECLARATION, 'never', 'never_ticked', 'declaration_old', problems);

    const p = item.people;
    if (!isObj(p) || !REAL_PEOPLE.includes(p.real_people) || typeof p.minors !== 'boolean' || typeof p.realistic_other !== 'boolean') {
      problems.push({ field: 'people', rule: 'people', words: WORDS.people });
    } else {
      closedKeys(p, PEOPLE_KEYS, 'people', problems);
      if (p.realistic_other && p.consent !== true) problems.push({ field: 'people.consent', rule: 'consent', words: WORDS.consent });
      if (p.real_people === 'others' || p.realistic_other) review.push({ field: 'people', rule: 'review_people', words: WORDS.review_people });
      if (p.minors) review.push({ field: 'people.minors', rule: 'review_minor', words: WORDS.review_minor });
    }

    // The card's own words: the same checks as a recipe card (no addresses, paths, hidden characters, blocked names; soft signs to a person).
    for (const [where, text] of [['title', t], ['summary', s], ['credit', item.credit]]) {
      if (typeof text !== 'string' || !text) continue;
      textProblems(where, text, problems, review, { scanCaps: where === 'summary' });
      for (const name of blockedHits(text, blocked)) problems.push({ field: where, rule: 'blocked', words: WORDS.blocked, name });
    }
    return done();
  }

  // The report button. It collects no name, address or contact: a copyright claim goes to the copyright notice page (the DMCA draft), which asks for what
  // the law needs. next: 'hide_now' (urgent reasons: hidden at once while a person looks), 'review', or 'review_and_copyright_page'.
  function checkReport(report) {
    const problems = [];
    if (!isObj(report) || report.schema !== REPORT_SCHEMA) return { ok: false, problems: [{ field: 'schema', rule: 'report_shape', words: WORDS.report_shape }] };
    closedKeys(report, REPORT_KEYS, 'report', problems);
    if (typeof report.item_id !== 'string' || !/^[A-Za-z0-9_-]{1,64}$/.test(report.item_id)) problems.push({ field: 'item_id', rule: 'report_shape', words: WORDS.report_shape });
    if (!REPORT_REASONS.includes(report.reason)) problems.push({ field: 'reason', rule: 'report_reason', words: WORDS.report_reason });
    const n = report.note === undefined ? '' : report.note;
    if (typeof n !== 'string' || n.length > LIMITS.reportNote || INVISIBLE.test(n) || PATTERNS.slice(0, 2).some(([re]) => re.test(n))) {
      problems.push({ field: 'note', rule: 'report_note', words: WORDS.report_note });
    }
    if (problems.length) return { ok: false, problems };
    const urgent = URGENT.includes(report.reason);
    const next = urgent ? 'hide_now' : report.reason === 'copyright' ? 'review_and_copyright_page' : 'review';
    const words = urgent ? WORDS.report_urgent : report.reason === 'copyright' ? WORDS.report_copyright : WORDS.report_queued;
    return { ok: true, problems: [], next, words };
  }

  window.ryagramCommunityRules = Object.freeze({ SCHEMA, RECIPE_SCHEMAS, LICENCES, DECLARATION, PREVIEW_KINDS, LIMITS, WORDS, MEDIA_EXT, checkListing, sentences, blockedHits, fold,
    MEDIA_SCHEMA, UPLOADS_OPEN, MEDIA_DECLARATION, NEVER_DECLARATION, MEDIA_TYPES, SOURCES, SOURCE_LICENCES, REPORT_SCHEMA, REPORT_REASONS, URGENT, checkMedia, checkReport });
})();
