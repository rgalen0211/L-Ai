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
- The words to find (`find.text`, a hook's `phrase`) over 8 words or 60 characters, so a recipe never carries a quote or a lyric.
- A name on the blocked list, matched as whole words after folding case, punctuation and apostrophes.

## What goes to a person (needs_review)
A quoted title, a trademark or copyright sign, a show or studio word (season, official, soundtrack, studio, sequel, ...), or a run of two or more capitalised words in the summary or the words to find. These are signs, not proof, so they never refuse on their own.

## Not done here
- The recipe's full schema check stays the engine's (`ryagram/recipe/rules.py`), and it runs again when a person re-imports a recipe into the app.
- Uploads by users: not in the Beta. When they come, the same checks run on the server too; a page check alone is never the gate.
- Which licences to offer, the declaration words, and every sentence in `WORDS`: Ryan's yes. The legal questions are in `proposals/BUILDER-LAWYER-REVIEW-ADDENDUM-1206.md` item 10.
