# AMV page fixes, new words for the owner's yes (FACES, Wed 12-09)

Branch faces-amv-page-fixes-1209 (on b1e36bc1, the AMV page 089f849f). Nothing here is final: every sentence below is a PROPOSAL until the owner says yes.
Page files: tools/maker_amv.py, tools/maker-amv/amv-model.js, amv.js. The compilation page's words (tools/ryagram_folder_pick.py) are not changed.

## New visible words (a list)

Heading of the progress card
1. `Working on your film` (new, neutral): shown for Make from the first second, until the engine itself says it is making the film. (The old heading `Making your film` was shown at once.)
2. `Making your film`: now ONLY when the engine writes its making stage (stage making, done k, of n). The RC2 engine (b4d358f1) never writes it, so on RC2 this heading does not appear.
3. `Looking at your videos` and `Stopping...`: unchanged.

Progress line under the heading
4. `Reading clip k of n: name`: unchanged, and now kept for the LAST clip too, for as long as the page cannot tell better.
5. `Making your film: d of n done`: new, only with the engine's making stage and a done count (the bar goes from d of n). With a making stage and no count: `Making your film` and a bar with no fill value.
6. `Working on it, still reading or making. This can take a while.`: new. Shown when the last clip was announced more than 30 minutes ago and nothing newer came (the guess, LAST_CLIP_GUESS_S = 1800 s; one clip of a long episode takes about 20 minutes on a CPU). The bar has no fill value (indeterminate).
7. `Working on it`: unchanged, for a stage the page does not know; its bar is now indeterminate (it used to show clips finished).

The bar
8. While reading: clips finished out of all (n-1 of n at the last clip), never full. No wording change.

Stop
9. `The film is being made now and cannot be stopped. Wait for it to finish.`: new. Shown under the card (and as the refusal if Stop is asked) once the engine says it is making the film. Stop is greyed.
10. `The film may be being made now, and then it cannot be stopped. Wait for it to finish.`: new. The same, when the page is in the not-sure state (item 6).
11. `Stop came too late, the film was finished: here it is.` then the film name and folder (`amv-....mp4, in films.`): new. Said when Stop was pressed and the film was finished anyway. The page never says `Your film is ready` after a Stop; the film, its path, the player and Open the folder are still shown.
12. `Stopped. Nothing was kept.`: unchanged (a real stop).

Refusals
13. Folder dialog gave nothing usable (AMV page only): `No folder was chosen. Press Choose the folder of your videos and select the folder again.` (the compilation page keeps `... or pick it from the folder above.`).
14. The engine's refusal for too little picture (Not enough picture for this song ...) is now shown whole, up to 600 characters (was 300, which dropped it when two or three kinds were short; 302 and 381 characters measured). Longer text, or text with a path or file name, is still the fixed `The AMV could not be planned. Nothing was made.`
15. Wherever the engine says `the show folder` the page now says `your folder` (`The show folder was not found.` becomes `Your folder was not found.`; `Add videos to the show folder` becomes `Add videos to your folder`; `no videos in the show folder` becomes `no videos in your folder`), matching the line `Your folder: <name>` on the page.

## What does not change
Plan words, Look first / Make it / Stop buttons, the tick, Open the folder, Choose your music and Choose the folder of your videos.

## Limits that stay true (for the release notes' AMV Beta line)
- On the RC2 engine the page cannot see the making stage: after the last clip it keeps saying `Reading clip n of n`, and after 30 minutes of quiet it says it is not sure. It never claims Making your film from a quiet file.
- Stop works between clips and once before the cuts are placed; the page cannot know when that point has passed, so a Stop pressed during the last clip can come too late (item 11).
