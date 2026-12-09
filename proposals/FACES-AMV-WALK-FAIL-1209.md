# AMV walk failure, new words for the owner's yes (FACES, Wed 12-09)

Branch faces-amv-walk-fail-1209 (on 9d9fb113). Nothing here is final: every sentence below is a PROPOSAL until the owner says yes.
Page files: tools/maker_amv.py, tools/maker-amv/amv-model.js, amv.js, amv.css.

## The cause (ENGINE 12:25, WORKER 12:28): the song was refused, not the videos
The engine answered ok false, no plan, no progress file: `The song could not be read for its beat: no steady beat found: only 38% of the strong attacks line up with the best 97.0 BPM grid (confidence 0.38; this tempo needs 0.46). If you know the song's tempo, give it with --bpm`.
The page dropped it (it names a command-line switch) and said only the fixed line. The full bar on Getting ready was the page's own drawing (a waiting bar with no value, which a browser can draw as a filled bar).

## Commit 1 (aeafba3a, also on b1e36bc1 as f1c08c12): every failure says what the page knows
The engine's own plain sentence is shown as it is. When the engine gave none, the page says what it knows, in this order: how the engine ended, where the run had got to or what the folder holds, the outcome.
1. `The AMV maker could not be started on this computer.` / `The AMV maker took too long and was stopped.` / `The AMV maker ended without an answer (exit code N).` / `The AMV maker answered with something this page cannot read.` / `The AMV maker answered something this page does not know.`
2. `The AMV could not be planned. The AMV maker did not say why.` / `... gave a reason that cannot be shown here.` (the same two for `The film could not be made.`)
3. `It stopped while reading clip 3 of 12.` / `It stopped before the first video was read.`
4. `Your folder is empty.` / `Your folder has 12 files, and none of them looks like a video (its subfolders were looked at too).` / `Your folder has 24 files that look like videos (its subfolders were looked at too).` (and the one-file forms). Said only when no clip was reached; file names only, no file is opened.
5. The waiting bar (no value) is drawn as moving stripes on an empty track, still stripes for people who ask for less motion; never a fill.
6. Not shown on the page: the app writes engine-last.log in its own work folder (how the engine ended and the last 4000 characters of its error output).

## Commit 3: the beat refusal and the tempo box (GAMES' words, letter for letter, 12-09 12:37)
7. Refusal, instead of the engine's text (which holds a percent, a confidence and a command-line switch): `Ryagram could not find a steady beat in this song, so the AMV could not be planned. Nothing was made. If you know the song's tempo, type it below and press Look first again.`
   After a Look with a tempo typed that still fails: `Ryagram could not find a steady beat in this song, so the AMV could not be planned. Nothing was made. You can try a different tempo, or choose another song.`
8. Field label `Tempo of the song (beats per minute)`, a number box. Hint, only when the engine's sentence names a sane tempo (best N BPM grid, 40 to 250): `Ryagram's best guess was 97. Use it only if it sounds right.` (never put in the box). Help, always with the box: `Not sure? Count the beats you tap along to in 15 seconds and multiply by 4.`
9. A tempo that is not a plain number from 40 to 250 (two decimals at most): `Type a number from 40 to 250.` (the engine's own limits, amv_request.py at b4d358f1; checked on the page before anything is sent and again by the maker).
10. Plan line when a tempo was typed: `Tempo: 97 beats a minute (the one you typed).`
11. Any other engine sentence: only a TRAILING sentence that names a command-line switch is dropped, the rest is kept (when the rest is plain).
How it works: the tempo is sent as the request key bpm for the Look and the Make alike (part of the engine's plan id). A changed tempo drops the plan; a Make with another tempo than the shown plan is refused as changed. A new song clears the tempo, the box and the guess. The box is hidden until the first beat refusal.

## Stop in the not-sure state (coordinator's decision)
12. In the not-sure state (30 minutes after the last clip was announced) Stop STAYS ON (it is asked for), with the line `Stop may come too late if the film is already being made.` (replaces `The film may be being made now, and then it cannot be stopped. Wait for it to finish.`, which is gone). Stop is still refused, and greyed, once the engine writes its making stage.

## What is NOT proven
- The Look with a typed tempo was run only against the invented stand-in engine and the recorded b4d358f1 request rules (key bpm, a number, 40 to 250). It was not run on Ryan's song or any real media. Whether his song then plans (it may fail later, for example not enough picture) is not known.
- The 97.0 is read from the sentence text (`best N BPM grid`). A different wording of the engine's sentence gives no guess (the box still shows). The page cannot tell whether 97.0 is right for the song (it may be half or double the real tempo).
- The guess is only read from the sentence; the engine's percent and confidence are not shown (GAMES' rule).
- The full bar was not looked at in a real browser (no Chrome). The stripes are checked as style rules only.
- The folder count (item 4) uses a list of video file endings; it says `looks like`, never that none can be read. It was not the cause of this failure.
- The time-left estimate and the real-progress bar are built but NOT in this branch (n1g5): saved as D:\Ryagram-scratch\FACES\wt-amvwalkfail-n1g5-estimate.patch (a branch for it was not allowed to be created here).

## What does not change
The plan words, the buttons, the tick, Stop rules, the 600 character refusal rule, the compilation page's words.
