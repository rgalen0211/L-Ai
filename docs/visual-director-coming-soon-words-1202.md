# Visual Director Coming soon page: every visible sentence (FOR RYAN'S YES)

Status: FOR RYAN'S YES. Not approved, nothing live. Ryan's order of 12-02: a Coming soon page for Visual Director (your own AI draws every scene; Ryagram keeps the characters and places consistent and makes the film), excited and honest, with a looping teaser like Studio's, Moments' and Geo Zoom's.
The page (`assets/app-departments.js`, `assets/soon-director.js`) must use exactly these words; `tests/director-soon-1202.test.mjs` checks it. No heading is added: the page reads tag, name, payoff, picture, three lines, price line, button.
The id is `visual_director`. It is listed in the Coming soon menu only (no top-bar tab). Its sign-up button shows only when the server announces the id `visual_director` (BUILDER's one-line department row); until then the page says "Nothing to sign up for yet. We will say here when it is ready." (the shared words, unchanged).

## The page

1. Your AI draws every scene. Ryagram makes the film.   (the payoff, directly under the name "Visual Director")
2. Tell your own AI the story and it draws each scene.
3. Ryagram keeps your characters and places looking the same from scene to scene.
4. Then it cuts the scenes into a finished film: a DIY remodel, a recipe, a how-to, an illustrated book.
5. Included with a Ryagram subscription.
6. Be first to try it   (the sign-up button, only when the server announces the id; as Studio, Moments and Geo Zoom)
7. Coming soon   (the tag, unchanged)
8. Visual Director   (the page name)

## The picture (all made up: one invented person in a red cap and teal overalls, one invented room with the same window and doorway in every scene, flat shapes, no real place, no real person, no photo, no brand, no number)

9. Illustration: Visual Director is coming soon.   (the label under the picture)
10. Scene 1: the room before   (the line the AI prompt chip types for the first frame)
11. Scene 2: painting the wall   (the second line)
12. Scene 3: the finished room   (the third line)
13. Cooking   (first small chip that drifts in below the film)
14. How-tos   (second chip)
15. Illustrated books   (third chip)
16. A short animated example of Visual Director turning three drawn scenes of a room remodel into one film   (the label a screen reader announces for the picture)

## Hidden text for screen readers (the same story as the picture, built from items 10 to 15)

17. A small box shows what a person might tell their own AI, one short line per scene: "Scene 1: the room before", "Scene 2: painting the wall" and "Scene 3: the finished room". Each scene draws itself as a picture in a row of three. It is the same made-up room with the same window and doorway each time, and the same person in a red cap and teal overalls: first holding a paint roller beside a bare wall, then painting it, then smiling beside a finished wall with a shelf and a plant. Outlines pulse to show the same person and the same room in all three. The row then becomes a small film player that plays the three pictures one after another with a progress bar. Three small tags drift in below: Cooking, How-tos and Illustrated books.

## Notes

- The sequence takes about 14.4 seconds and loops: the prompt chip types a line, scene 1 draws itself into a filmstrip of three frames, then scene 2, then scene 3; pulsing outlines and two brackets link the same person and the same room across the frames; the strip becomes a small film player that cuts through the three frames with a progress bar; the three chips drift in; a short fade.
- The "Scene 1/2/3" lines are the only place a digit appears in any visible or hidden word.
- With reduced motion the picture shows one still: the filmstrip with all three frames, the link outlines and the three chips, and nothing moves.
- The person, the room and the series are invented; none is a real person or place. The shapes carry no number, percentage, year, price or data figure, and the picture makes no claim about quality or speed.

## What was tightened (list of changes to Ryan's draft)

- None to the page words: items 1 to 6 are Ryan's draft word for word.
- The picture adds only the words in items 9 to 16, all needed for the scene (the three prompt lines, the three sibling chips, the label).
