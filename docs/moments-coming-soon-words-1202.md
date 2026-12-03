# Moments Coming soon page: every visible sentence (FOR RYAN'S YES)

Status: FOR RYAN'S YES. Not approved, nothing live. Ryan's order of 12-02: a Coming soon page for Moments ("make me laugh" / "give me hope": a short film with an emotional arc cut from your own videos), excited and honest, with a looping teaser like Studio's.
The page (`assets/app-departments.js`, `assets/soon-moments.js`) must use exactly these words; `tests/moments-soon-1202.test.mjs` checks it. No heading is added: the page reads tag, name, payoff, picture, three lines, price line, button.
It is listed in the Coming soon menu only (no top-bar tab). Its sign-up button shows only when the server announces the id `moments` (BUILDER's one-line department row); until then the page says "Nothing to sign up for yet. We will say here when it is ready." (the shared words, unchanged).

## The page

1. Tell it how you want to feel. It cuts a short film from your own videos.   (the payoff, directly under the name "Moments")
2. Say “make me laugh” or “give me hope”.
3. It finds the moments in your own videos that carry that feeling.
4. It cuts them into a short film with a beginning, a build and a payoff.
5. Included with a Ryagram subscription.
6. Be first to try it   (the sign-up button, only when the server announces the id; as Studio)
7. Coming soon   (the tag, unchanged)
8. Moments   (the page name)

## The picture (all made up: simple drawn clips, no real people, no names, no photos)

9. Illustration: Moments is coming soon.   (the label under the picture)
10. make me laugh   (the chat prompt, typed on one turn of the loop)
11. give me hope   (the chat prompt on the next turn of the loop)
12. Start   (label at the left of the timeline arc)
13. Build   (label in the middle)
14. Payoff   (label at the right)
15. Made for you   (title on the short-film card)
16. A short animated example of Moments cutting a short film from home videos   (the label a screen reader announces for the picture)

## Hidden text for screen readers (the same story as the picture, built from items 10 to 15)

17. A made-up chat prompt reads "make me laugh" (on the next turn of the loop, "give me hope"). A row of eight small drawn clips slides in: a kid, a dog, a cake sliding off its plate, a wedding toast, a sunrise, a kite, a balloon and a boat. Four of them light up and drop onto a timeline. A line rises across the timeline, marked Start, Build, Payoff. A short-film card with a play button and the title Made for you appears.

## Notes

- The sequence takes about 12.4 seconds and loops: the prompt types itself, eight clips slide in, four light up and drop onto a timeline, an arc draws itself rising with Start, Build and Payoff, the Made for you card appears, a short fade. The next turn uses the other prompt and a different set of clips.
- With reduced motion the picture shows one still (the first prompt, four clips on the timeline, the whole arc and the card) and nothing moves.
- The scene carries no number, percentage or price.
