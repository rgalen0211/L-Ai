# Studio Coming soon page: every visible sentence (FOR RYAN'S YES)

Status: FOR RYAN'S YES. Not approved, nothing live. Ryan's order of 12-02: build excitement, stay honest ("Coming soon" stays), drop "None of this works today." and "There is no price and no date.".
The page (`assets/app-departments.js`, `assets/studio-teaser.js`) must use exactly these words; `tests/studio-soon-1202.test.mjs` checks it. No heading is added: the page reads tag, name, payoff, picture, three lines, price line, button.

## The page

1. Your podcast’s camera crew and editor, in one.   (the payoff, directly under the name "Studio")
2. It switches between your cameras for you.
3. It cuts on what is said: the reaction after the joke, the wide shot when it gets heated, the push-in on the serious line.
4. It finds your best moments and turns them into Shorts.
5. Included with a Ryagram subscription.
6. Be first to try it   (the sign-up button, Studio only; every other department keeps "Tell me when it’s ready")
7. Coming soon   (the tag, unchanged)
8. Studio   (the page name, unchanged)

Unchanged and shared by all departments: the "Noted. We’ll let you know here when it is ready." line and its "Take it back" button, and the account lines.

## The picture (all made up: two hosts drawn as simple shapes, no real people, no names)

9. Illustration: Studio is coming soon.   (the label under the picture)
10. I tried cooking dinner for the whole team.   (subtitle, wide shot, first host)
11. Now everyone knows where the fire exit is.   (subtitle, the punchline; the cut then goes to the second host laughing)
12. But seriously, ask for help early.   (subtitle, close-up of the first host, with a push-in)
13. Cam 1   (small tag on the wide-shot tile)
14. Cam 2   (small tag on the first host's close-up tile)
15. Cam 3   (small tag on the second host's close-up tile)
16. LIVE   (small tag on the monitor and on the camera that is on air)
17. Best moment   (title on the vertical card that flies out)
18. Short   (small tag on that card)
19. A short animated example of Studio cutting a three-camera podcast   (the label a screen reader announces for the picture)

## Hidden text for screen readers (the same story as the picture, built from items 10 to 12 and 17)

20. A made-up podcast with two hosts and three cameras. Camera 1 shows both hosts at a desk, camera 2 is a close-up of the first host and camera 3 is a close-up of the second. The first host says: [10] [11] The cut goes to camera 3 for the second host laughing. Then it goes to camera 2 and pushes in as the first host says: [12] A best moment is marked on the timeline and a vertical Short called Best moment flies out of the monitor.

## Notes

- The sequence takes about 13.6 seconds and loops: wide shot, the cut to the laughing host on the punchline, the push-in on the serious line, the best moment marked on the timeline, the Short flying out, a short fade.
- With reduced motion the picture shows one still (close-up with the serious line, the best moment marked, the Short already out) and nothing moves.
- The scene carries no number, percentage or price.
- The chat home panel (CONNECT's `home_panel.ts`) keeps Ryan's earlier Q639 Studio wording word for word; this page change does not touch it.
