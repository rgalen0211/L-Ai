# Voice Match Coming soon page: every visible sentence (FOR RYAN'S YES)

Status: FOR RYAN'S YES. Not approved, nothing live. Ryan's order of 12-02: a Coming soon page for Voice Match (do your best impression, get a score out of 100 with pitch, tone, timing and accent tips), excited and honest, with a looping teaser like Studio's, Moments', Geo Zoom's, Visual Director's and Community's.
Voice Match is a game idea that GAMES owns. GAMES said on 12-02 (MAILBOX 12:28) that it does not ship as a Beta this week, so this page only says it is coming. The page promises nothing GAMES does not plan: a spoken impression, a score out of 100, and tips. The score is described, never promised as exact.
The page (`assets/app-departments.js`, `assets/soon-voicematch.js`) must use exactly these words; `tests/voicematch-soon-1202.test.mjs` checks it. No heading is added: the page reads tag, name, payoff, picture, three lines, price line, button.
The id is `voice_match`. It is listed in the Coming soon menu only (no top-bar tab). Its sign-up button shows only when the server announces the id `voice_match`; until then the page says "Nothing to sign up for yet. We will say here when it is ready." (the shared words, unchanged).

## The page

1. Do your best impression. See how close you got.   (the payoff, directly under the name "Voice Match")
2. Pick a voice and say a line your way.
3. Ryagram scores your impression out of 100.   (the number 100 is Ryan's wording; it says the scale, not how exact the score is)
4. Tips on pitch, tone, timing and pronunciation tell you what to tweak.
5. Included with a Ryagram subscription.
6. Be first to try it   (the sign-up button, only when the server announces the id; as Studio, Moments, Geo Zoom, Visual Director and Community)
7. Coming soon   (the tag, unchanged)
8. Voice Match   (the page name)

## The picture (all made up: a round-headed robot butler and a plain-shape player, a coloured sound wave drawn for each, a dial and four small tips; no real voice, person, celebrity, brand or photo; the sound is only drawn and nothing is played or recorded)

9. Illustration: Voice Match is coming soon.   (the label under the picture)
10. Pitch   (a small tip chip, with a small up arrow)
11. Tone   (a small tip chip, with a small down arrow)
12. Timing   (a small tip chip, with a small up arrow)
13. Clarity   (a small tip chip, with a small down arrow)
14. Tea is served. Splendid day!   (the invented line the robot butler says, shown as a caption; the player says the same line their own way)
15. 87   (the score on the dial; an ILLUSTRATIVE number only, not a real result)
16. A short animated example of Voice Match: a made-up robot butler says a line, a made-up player does their impression, the two sound waves line up, a score dial lands on a number, and four tips for pitch, tone, timing and clarity pop in   (the label a screen reader announces for the picture)

## Hidden text for screen readers (the same story as the picture, built from items 10 to 15)

17. A made-up robot butler with a round head says a short line, Tea is served. Splendid day!, and the line shows as a coloured sound wave with the words under it. A made-up player then does their best impression, and a second wave in another colour draws itself on top of the first and moves closer to it as it goes. A dial sweeps up and lands on a big illustrative score, 87. Then four small tips pop in, each with a small arrow: Pitch, Tone, Timing and Clarity. The sound is only drawn; nothing is played.

## Notes

- The sequence takes about 13.8 seconds and loops: the robot butler appears and its line shows as a caption; its wave (orange) draws in; the player steps up with a drawn mic; the player's wave (teal) draws in on top, a little off; it moves closer to the first wave in two steps; a dial sweeps up and lands on the score; the four tips pop in one after another; a short fade.
- Digits: the only digits anywhere are 100 in item 3 (Ryan's wording) and 87 in items 15 and 17 (an illustrative score drawn in the picture). 87 is not a real result and the page does not say it is typical. No other number, percentage, year, price or date appears.
- With reduced motion the picture shows one still: both waves lined up, the score, and the four tips, and nothing moves.
- No real voice, person or celebrity is named, drawn or imitated anywhere: the target "voice" is an invented robot butler with no name, the player is a plain invented shape, and the line they say is an invented harmless phrase. This keeps the real-voice questions in the lawyer rows (V1, V2, V7) out of the page.
- Nothing is played, recorded or asked of the visitor: the scene has no sound and no microphone access; the mic is a drawing.
- No accuracy claim: the page says the score is "out of 100" and that tips tell you what to tweak. It does not say the score is exact, fair or matches how people would rate the impression.
- GAMES' note (MAILBOX 12-02 12:28): the scorer's real sub-scores are pitch, timbre (tone), timing, pronunciation, expression and delivery. "Pitch", "tone" and "timing" match. Ryan's draft said "accent" (items 4 and 13); GAMES pointed out that "pronunciation" promises less than "accent" and matches the scorer's real sub-score, so item 4 says "pronunciation". The chip (item 13, and the picture's label and description) says "Clarity" because "Pronunciation" did not fit the chip row at 320 px wide (WEB 12-03, FOR RYAN'S YES).

## What was tightened (list of changes to Ryan's draft)

- None to the page words: items 1 to 6 are Ryan's draft word for word.
- The picture adds only the words in items 9 to 16 (the label, the four tips, the invented line, the illustrative score, the screen-reader label), all needed for the scene.
