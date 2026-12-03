# Geo Zoom Coming soon page: every visible sentence (FOR RYAN'S YES)

Status: FOR RYAN'S YES. Not approved, nothing live. Ryan's order of 12-02: a Coming soon page for Geo Zoom (a viewer watching a national data film taps "See this for your county?", picks a county, and the film rebuilds for it), excited and honest, with a looping teaser like Studio's and Moments'.
The page (`assets/app-departments.js`, `assets/soon-geozoom.js`) must use exactly these words; `tests/geozoom-soon-1202.test.mjs` checks it. No heading is added: the page reads tag, name, payoff, picture, three lines, price line, button.
The id is `geo_zoom` (not `geo_intelligence`, which is Perfect City). It is listed in the Coming soon menu only (no top-bar tab). Its sign-up button shows only when the server announces the id `geo_zoom` (BUILDER's one-line department row); until then the page says "Nothing to sign up for yet. We will say here when it is ready." (the shared words, unchanged).

## The page

1. Watch the nation. Then see your own county.   (the payoff, directly under the name "Geo Zoom")
2. National data films with county data get a “See this for your county?” button.
3. Pick your county and the film rebuilds around it.
4. Same story, same data, drawn for where you live.
5. Included with a Ryagram subscription.
6. Be first to try it   (the sign-up button, only when the server announces the id; as Studio and Moments)
7. Coming soon   (the tag, unchanged)
8. Geo Zoom   (the page name)

## The picture (all made up: an invented country, invented regions and counties, flat shapes, no real place, no person, no number)

9. Illustration: Geo Zoom is coming soon.   (the label under the picture)
10. See this for your county?   (the button in the made-up film viewer, tapped by the cursor)
11. Eastbrook County   (first name in the small county list)
12. Marlow County   (second name in the list; the one the cursor picks)
13. Tillery County   (third name in the list)
14. Your county   (the small tag that appears when the film has rebuilt)
15. A short animated example of Geo Zoom rebuilding a national data film for one county   (the label a screen reader announces for the picture)

## Hidden text for screen readers (the same story as the picture, built from items 10 to 14)

16. A made-up film about an invented country plays: its regions change shade and four bars rise and fall. A cursor taps a button reading "See this for your county?". A small list offers Eastbrook County, Marlow County and Tillery County. The cursor picks Marlow County. The map zooms smoothly into that county, and the film rebuilds around it: the county's own shaded cells appear and a simple line draws itself, under a small tag reading Your county.

## Notes

- The sequence takes about 13.3 seconds and loops: the national film plays (regions change shade, bars move, no years or values), the cursor taps the button, the county list opens, Marlow County is picked and outlined, the map zooms into its outline, the film rebuilds (its own shaded cells, a line drawing itself, the Your county tag), a short fade.
- With reduced motion the picture shows one still: the zoomed county view with its cells, line and tag, and nothing moves.
- The country, its regions and the three counties are invented; none is a real place. The shapes carry no number, percentage, year, price or data figure, and the picture makes no claim about accuracy.

## What was tightened (list of changes to Ryan's draft)

- None to the page words: items 1 to 6 are Ryan's draft word for word (the quotes in item 2 are curly, as the other pages use).
- The picture adds only the words in items 9 to 15, all needed for the scene (the button, the three invented county names, the tag, the label).
