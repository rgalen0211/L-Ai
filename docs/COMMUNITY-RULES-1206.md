# Community rules, beta 1: how the Recipes page calls them (BUILDER 2026-12-06)

Ryan's 11:50 line: "the recipe-hub checks (licence declaration, preview must be public-domain or sample footage, a recipe may not name copyrighted works or contain media), as code plus tests WEB's page can call." Branch only (L-Ai `builder-community-rules-1206`). Nothing here is live, and nothing in it publishes anything.

## Files
- `assets/community-rules.js`: pure functions, no network, no storage, ASCII only. Load it with a plain `<script>`; it sets `window.ryagramCommunityRules`.
- `community-rules/preview-sources.json`: the footage a preview may be made from. Seeded from GAMES' starter pack list (six U.S. public-domain items, each with the credit line `sample_pack.credit_for` gives). `ryagram_sample` rows are added when Ryagram's own sample footage exists.
- `community-rules/blocked-names.json`: names of works and characters a listing may not carry. It is kept by the people who review listings, and it is empty at the start on purpose (the tests use invented names).
- `tests/community-rules-1206.test.mjs`: one good listing; one planted fault per rule; the soft signs; the shared case list with Ryagram's `ryagram/recipe/portable.py` (its engine half runs when `RYAGRAM_ENGINE` is set, otherwise it says SKIPPED).

## Calling it
```js
const R = window.ryagramCommunityRules;
const lists = { sources: previewSources.sources, blocked: blockedNames.blocked };   // the two JSON files, from the page's own site
const result = R.checkListing(listing, lists);
// result.status: 'refused' | 'needs_review' | 'ready_for_review'
// result.problems / result.review: [{ field, rule, words }]   (words = the plain sentence to show)
const lines = R.sentences(result);                                                   // each sentence once, refusals first
```
`ready_for_review` does NOT mean "show it". Every card is looked at by a person before it is shown; the rules only decide what can never be shown and what a person must look at closely.

## A listing
```json
{
 "schema": "ryagram.community-listing/0",
 "title": "3 to 60 characters",
 "summary": "10 to 300 characters",
 "licence": { "id": "CC0-1.0 or CC-BY-4.0", "declared": true, "words": "1206a" },
 "preview": { "kind": "public_domain or ryagram_sample", "source_id": "an id from preview-sources.json", "credit": "that row's credit, exactly", "file": "optional: a bare name like every-word.webp" },
 "recipe": { "the recipe file itself (ryagram.recipe/0 or /1)": "..." }
}
```
Unknown keys are refused at every level of the card. `words` is the version of the declaration sentence the author ticked (`WORDS.declaration`); if the sentence changes, the version changes and old ticks must be given again.

## What is refused
- The card is not in that shape, or a key is unknown; a title or summary outside its length.
- A licence not on the list; the declaration not ticked, or ticked against old words.
- A preview that is not public-domain or Ryagram sample footage, an id not on the checked list (or under the wrong kind), or a credit that is not the list's exactly.
- Not a recipe file; a recipe over 64 KB; a song recipe (it carries lyric lines).
- Anywhere in the card or the recipe: hidden or control characters; a media, lyric or picture file name; embedded data (`data:` or a long base64 run); a web, file or e-mail address; a drive or folder path; an episode or season number; a recipe text over 200 characters.
- The words to find (`find.text`, a hook's `phrase`) over 10 words or 80 characters, so a recipe never carries a long quote or a verse.
- A name on the blocked list, matched as whole words after folding case, punctuation and apostrophes.

## What goes to a person (needs_review)
A quoted title, a trademark or copyright sign, a show or studio word (season, official, soundtrack, studio, sequel, ...), or a run of two or more capitalised words in the summary or the words to find. These are signs, not proof, so they never refuse on their own.

## Not done here
- The recipe's full schema check stays the engine's (`ryagram/recipe/rules.py`), and it runs again when a person re-imports a recipe into the app.
- Uploads by users: not in the Beta. When they come, the same checks run on the server too; a page check alone is never the gate.
- Which licences to offer, the declaration words, and every sentence in `WORDS`: Ryan's yes. The legal questions are in `proposals/BUILDER-LAWYER-REVIEW-ADDENDUM-1206.md` item 10.

# Media in Community (Ryan 12-06 11:53)

Community shares recipes AND media that does not violate copyright. **User uploads are CLOSED** (`UPLOADS_OPEN = false` in the rules file) until counsel's items are done: the DMCA agent registration and the terms (`proposals/BUILDER-LAWYER-REVIEW-ADDENDUM-1206.md` item 11). For Thursday the gallery shows only what Ryagram posts: public-domain works and our own films.

## Calling it
```js
const r = R.checkMedia(item, { blocked, takendown }, 'ryagram');   // 'ryagram' for our own posts; anything else is a user upload, refused while uploads are closed
// r.status: 'refused' | 'needs_review' | 'ready_for_review'   (a person still reviews every card)
```
`takendown` is the list of SHA-256 fingerprints of files taken down before; a file on it can never be shared again.

## An item
```json
{
 "schema": "ryagram.community-media/0",
 "title": "3 to 80 characters", "summary": "up to 500 characters",
 "kind": "video | picture | sound",
 "file": { "name": "a-plain-name.mp4", "type": "video/mp4", "bytes": 123, "sha256": "64 hex" },
 "source": "my_own | public_domain | open_licence | ryagram_data_film",
 "licence": "one that fits the source (below)",
 "credit": "who made it (needed for everything but my_own)",
 "source_page": "https page that shows the licence (open_licence only)",
 "people": { "real_people": "none | only_me | others", "minors": false, "realistic_other": false, "consent": true },
 "declaration": { "declared": true, "words": "1206m" },
 "never": { "declared": true, "words": "1206n" }
}
```
Licences by source: my_own: CC0, CC BY, CC BY-SA, CC BY-NC. public_domain: Public Domain Mark or CC0. open_licence: CC0, CC BY, CC BY-SA, CC BY-NC, CC BY-NC-SA (NoDerivatives is left out, since a Ryagram film is usually an edit). ryagram_data_film: CC BY, and only Ryagram posts these.

## Refused
Uploads closed (for anyone but Ryagram); the wrong shape or an unknown key; a title or summary out of length; a kind not offered; a file name with a folder, a type that does not match its name or kind, a file too big (video 200 MB, picture 20 MB, sound 50 MB), no fingerprint, or a fingerprint that was taken down; no source; a licence that does not fit the source; no credit where one is needed; an open licence with no https licence page; either declaration not ticked, or ticked against old words; people not said; a realistic face or voice of someone else without their consent ticked; and in the title, summary and credit the same text checks as a recipe card (addresses, paths, hidden characters, blocked names).

## To a person (needs_review)
Other people in it (even with consent ticked), any child in it, and the soft signs of a recipe card. The checks cannot see inside a file: the declaration, the fingerprint list and a person's review are the gate.

## The two declarations (Ryan's yes on the words)
- `WORDS.media_declaration`: "I made this, or I have the right to share it, and the licence I picked is the one it is shared under."
- `WORDS.never_declaration`: the standing never-list in plain words (no sexual content of a real person, nothing that harms or exploits a child, no harassment, no one pretending to be a real private person; a realistic face or voice only with that person's agreement).

# The report button
```js
const res = R.checkReport({ schema: 'ryagram.community-report/0', item_id, reason, note });
// res.ok, res.problems, res.next: 'hide_now' | 'review' | 'review_and_copyright_page', res.words: the sentence to show
```
Reasons: copyright, private_person, sexual_real_person, minor, impersonation, harassment, other. It collects no name, address or contact, and a note of at most 500 characters with no link or address. Urgent reasons (sexual content of a real person, a child, impersonation) hide the item at once while a person looks. A copyright report sends the person on to the copyright notice page as well, because a legal notice must carry what the law asks for.

# The takedown path
1. Anyone presses Report on a card. Urgent reasons hide it at once; the rest wait for a person.
2. A copyright owner uses the copyright notice page (the DMCA draft: L-Ai `builder-copyright-page-draft-1206` b2ef8bda, not live, agent details as placeholders). A complete notice takes the item down.
3. The item's fingerprint goes on the takendown list, so the same file cannot be shared again.
4. The person who shared it is told and may send a counter-notice through the same page; repeat infringers lose sharing. (Counsel writes the exact steps, times and the repeat-infringer rule.)
5. None of this is live. Before public uploads open: the DMCA agent registration, the terms, the server copy of these checks (a page check alone is never the gate), and a tested report and takedown queue.
