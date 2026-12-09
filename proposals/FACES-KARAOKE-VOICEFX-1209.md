# FACES: Karaoke voice effects, a Beta behind a switch (12-09)

Status: built on branch `faces-karaoke-voicefx-1209` (base: `faces-no-fixed-scratch-1209`, which carries the restyle chain); review fixes on `-r2`; switched to ENGINE's request entry on `-r3` (section 7 and section 8). Committed locally. Not pushed, not merged. Every word below is NOT final: it is for the owner's yes.

NOTE: sections 1 to 6 describe the first build (the app called `voice_fx.apply` in process, key and scale only). Where they say so, section 7 and section 8 replace them: the app now calls ENGINE's request entry (`voice_fx_request`, ENGINE commit 477ecc82), the page draws every setting from the entry's list answer, and the request carries `settings`, not `key` and `scale`.

## 1. What the engine offers (ENGINE R13, commit f9721b3c, `ryagram/local/voice_fx.py`)

One in-process function: `apply(in_wav, out_wav, effect, max_seconds=120, **settings) -> dict`. There is no command line for it (unlike the AMV engine, which is run as `python -m ...`), and it is not in the L-Ai train tip: the app has to be pointed at a copy of the file.

- Effects: `pitch_correct` (key C..B, scale major/minor/chromatic, strength, speed), `reverb` (room, wet), `echo` (delay, feedback, wet), `chipmunk` and `deep` (1..12 semitones), `pitch_shift` (-12..12).
- Input: a plain 16-bit PCM WAV, mono or stereo, 8000 to 48000 Hz, 0.2 s to 10 minutes, under 200 MB. Output: a NEW 16-bit WAV, same rate and channels; an existing file is never overwritten. Reverb and echo make the result longer; the others keep the length. The whole take is turned down if an effect would clip.
- Answer: JSON with `ok`, `effect`, `params`, `seconds_in/out`, `gain_applied`, `warnings`, `out` (a file NAME), `error` (a sentence that names the file). A refusal is `ok: false` plus the sentence; nothing is written. numpy and the standard library only; no network.
- Engine gap found while building (not edited, engine is read-only for this job): a WAV header with nothing behind it makes `apply` RAISE a `RuntimeError` instead of returning a refusal, although its docstring promises never a traceback. The app's adapter catches it and says the plain failure sentence. ENGINE may want to close it.

## 2. The exact app hookup

Switch (default OFF, like the other Beta switches): maker flag `--karaoke-voicefx`, or environment `RYAGRAM_MAKER_KARAOKE_VOICEFX=1`. It only counts while Karaoke itself is on (`--karaoke`). With it off: no route, no control, the control's script is a 404, the Karaoke view carries no voice-effects part. It is read only inside the existing `--karaoke` block of `tools/desktop_maker.py`.

New module `tools/maker_karaoke_voicefx.py`:
- `run_effect(take_path, effect_id, key, scale, folder, loader)` is the ONE adapter and the one place the engine is called (checked by the test: exactly one `.apply(`). The engine file is loaded from `<folder>/ryagram/local/voice_fx.py` by file path (schema `ryagram.voice-fx/0` and an `apply` door checked). Folder = environment `RYAGRAM_VOICEFX_ENGINE` (an engine checkout or a read-only copy), else the maker's own engine folder. No fixed path anywhere in code (tested).
- Request (page to app): `POST /api/karaoke/voicefx` with `{"effect": "tune|echo|reverb|chipmunk|deep"}`, plus `key` and `scale` for `tune` only. Any other key, type or an empty body is "Bad request." The recording is the one already chosen on the Karaoke page ("Your recording"); the page never sends a path.
- Answer (app to page): `{"result": {"words": [sentences], "file": "<new file name>"}}`, or a 400 `{"error": sentence}`. Plain text only. No engine sentence, no engine field, no folder path ever passes through: every engine refusal is turned into one of the app's own sentences (table in the test, D1).
- Settings not exposed on purpose: strength, speed, room, wet, delay, feedback, semitones (the engine defaults are used); `pitch_shift` is not offered (chipmunk and deep are its presets).
- What it writes: ONE new `.wav` next to the chosen recording, named `<recording name> - tuned|echo|reverb|chipmunk|deep.wav`, then ` (2)`, ` (3)` ... if taken (at most 99). It never overwrites and never changes the recording (byte-compared in the test). This is a change of Karaoke's old promise "no file is written"; see the owner decisions.
- One effect at a time (busy sentence). Not touched: the Sing page, the phone page, the score, the microphone take.
- Page: a small card "Voice effects (Beta)" on the Karaoke page, between the Score result and the small print. Built by `tools/maker-karaoke/voicefx.js` (loaded by `karaoke.js` only when the app's view holds the voice-effects part; textContent only, acts only on a person's press), styled by new `.kar-fx` rules in `karaoke.css` with the house tokens only (`--s*`, `--line*`, `--radius*`, `--surface*`, 44 px choice boxes; any colour is only a `var()` fallback).
- Not changed: app bundles. `tools/make_app_bundle.py` does not carry the new module (the switch cannot be baked into a build's start file, and the engine file is not bundled either). Bundling it is a later row if the owner wants the Beta in a build.

## 3. New visible words (NOT final, for the owner's yes)

Card: "Voice effects (Beta)". Intro: "Add an effect to your recording. The result is saved as a new wav file next to your recording. Your recording itself is not changed." Labels: "Effect", "Key of the song", "Scale". Effects: "Tune it", "Echo", "Room reverb", "Chipmunk", "Deep voice". Scales: "Major", "Minor", "Any note"; keys C, C#, D, D#, E, F, F#, G, G#, A, A#, B. Button: "Make a copy with the effect". Beta note: "Beta: this was tried on invented test sounds only, not on real singing yet."

Success: "Done. The new file <file name> is saved next to your recording." Echo and reverb add: "The new file is a little longer than your recording, because the effect rings on after the end." If turned down: "The effect would have been too loud, so the whole recording was turned down a little."

Refusals: "Choose an effect first." / "Your recording is not chosen yet. Press Choose a file next to Your recording, then try again." / "Voice effects need a wav recording. Save or convert your recording as a wav file, choose it again, then try again." / "Your recording could not be opened. It may have been moved or renamed. Choose it again." / "Your recording is too short for an effect. Record at least a second or two, then try again." / "Your recording is too long for an effect (about 10 minutes at most). Choose a shorter one." / "This recording's sound quality is not one the effects can handle. Save it as an ordinary wav file and choose it again." / "No steady singing voice could be found in this recording, so there is nothing to tune. Try another effect, or record again." / "That effect took too long on this computer, so it was stopped and nothing was made. Try a shorter recording." / "This computer ran short of memory for that recording. Nothing was made. Try a shorter recording." / "There are already many copies with that effect next to your recording. Move or delete some, then try again." / "The new file could not be saved next to your recording. Nothing was made." / "An effect is already being made. Wait for it to finish." / "The effect stopped part way and nothing was kept. Try again. If it stops again, try a shorter recording." / "Voice effects are not available on this computer yet: the effects part is not installed." / "Bad request."

## 4. What is NOT proven

- No real singing and no real microphone recording. The engine's own test used an invented sung take; this hookup's real-engine lines (H1 to H6) use an invented four-note tone take. Whether Tune it sounds good on a real voice, and whether Chipmunk, Deep, Echo and Reverb sound good, is nobody's ear-check yet.
- The default key (C) and scale (Major) are only a starting choice. A song in another key tuned in C major is pulled to the wrong notes; the page asks for the key, but nothing checks the song's real key.
- Only wav takes work (engine rule). A take from the phone as the microphone is usually m4a or webm and is refused in words; nothing converts it.
- Time on a real take is unmeasured (the engine bounds it at 120 s and says so in words).
- No browser look: no Chrome, no screenshots were taken of the new card (not allowed for this job). The layout is proven only as text (tokens, 44 px, hidden parts).
- Not run: the full bundle check, the Game night page, any Postgres job, any walk.

## 5. For the owner

1. Yes or no to every word in section 3.
2. Yes to Karaoke writing a new file next to the recording (the old Karaoke promise said nothing is written). Alternative: a save dialog (needs a new real-dialog row; none was opened here).
3. Where the engine file should come from in a real build (a folder named by `RYAGRAM_VOICEFX_ENGINE`, or the maker's engine folder once ENGINE's commit f9721b3c is in the train).
4. Whether the card should show for the Sing page's own microphone take once it can be converted to wav.
5. (r3) Where the new file goes. ENGINE's entry refuses an output in the recording's own folder; the app keeps "next to your recording" by staging in its own temp folder and copying. Is that what the owner wants (the page promise stays as written), or should the copies go to a folder other than the recording's (then the page words and file placement change), or should ENGINE allow the take's folder (it would be ENGINE's change)?
6. (r3) The time limit is now ENGINE's 600 seconds, not the app's 120. Keep it, or ask ENGINE for a limit the app can send?

## 6. Review fixes (WORKER HOLD, 12-09, second round)

- Consent (the face and voice consent rule). The request now carries `my_voice`, the same name and meaning as ENGINE's request entry (`voice_fx_request`, commit 149eb7b3): it must be exactly `true`. Missing, false, the word "true", or 1 is refused in words, before the recording is looked at and before the engine is called; nothing is written. `run_effect` refuses the same way, so a second door cannot skip it. Nothing is remembered on the server: every request must carry the tick. On the page the box is unticked when the control is built and each time a take is chosen (the Karaoke script tells the control with an event), so the tick belongs to one take. It stays ticked for more effects on the same take.
- Refusal words (low). The engine's text holds file names. The take's name and path, and the temporary name and path, are now taken out of the text before any word is matched, so a take called "too short demo.wav" is told "too short" only when the engine said so.
- Older engine (low). An engine file that loads but has no `apply`, takes other arguments (no time limit or no keyword settings), or has another schema string now gets its own sentence ("older version"); a missing or unloadable file still gets "not installed".
- Unused names removed: the module-side switch (`ENV_FLAG`, `on()`, `enable()`) and `JS_PATH`. Nothing used them (the Karaoke side has its own switch and `FX_JS`); one check that read `on()` now reads the Karaoke side only.
- Write to a temporary name, then move; a silent take is refused (see section 7).

New visible words, all NOT final, for the owner (list):
1. Tick label next to the box: "This recording is my own voice, or I have the singer's OK to change it."  (LEGAL: Ryan/lawyer. Keep as short as it is, or replace it.)
2. Refusal when the box is not ticked: "Tick the box that says this recording is your own voice, or that you have the singer's OK. Then try again."  (LEGAL: Ryan/lawyer)
3. Silent take: "Your recording is silent, so there is nothing to change. Record again with the sound on, then try again."
4. Older engine: "Voice effects cannot run here: the effects part on this computer is a different (older) version than this app needs. Update it, then try again."
Unchanged: "not installed" sentence (section 3).

## 7. Contract with ENGINE

STATUS: SWITCHED (r3). ENGINE's request entry (`ryagram/local/voice_fx_request.py`, commit 477ecc82 on 149eb7b3 on R13 218de2b9) now takes an optional `settings` dict per effect (pitch_correct: key, scale, strength, speed_ms; reverb: room, wet; echo: delay_ms, feedback, wet; chipmunk and deep: semitones), answers `list` with every setting of every effect (name, number or choice, starting value, range or choices, meaning) and `apply` with the settings really used, never puts a file name or path in a sentence, refuses a take without `my_voice` true, and refuses a silent take. The app's one adapter (`run_effect` in `tools/maker_karaoke_voicefx.py`) now calls that entry; the in-process `voice_fx.apply` call is gone.

What the app does now:
(a) Loads the entry by path from the folder named by `RYAGRAM_VOICEFX_ENGINE` (or the maker's engine folder), as before, never a fixed path. The entry reads its neighbours (`voice_fx`, `held_replace`) with relative imports, so it is loaded as a submodule of a bare stand-in package that points at its folder.
(b) Sends `what apply` with `take`, `effect`, `settings` (only what the person set; the engine fills the rest), `out` and `my_voice` true. `my_voice` stays required on the server (the service and `run_effect` both refuse without it before anything is read), and the page tick is unchanged.
(c) Checks every setting against the list answer before the engine sees it (known name, number in range and finite, choice from the list) and says refusals in the app's own words. The engine's own sentences are still never passed on; each is turned into one of the app's sentences.
(d) An engine folder with no request entry but with the older `voice_fx.py`, an entry with other schema strings, or an entry whose list has no settings (the entry as it was at 149eb7b3) gets the "older version" sentence. A missing or unloadable entry gets "not installed". The switch is still OFF by default.
(e) Keeps the app's own checks as well: silent take refused before the engine is called, a silent result refused and not kept, written under a temporary name and moved to the real name only when whole and the name is still free.

WHAT DIFFERS FROM ENGINE'S DESIGN (read from the entry's code at 477ecc82; nothing here is a decision of FACES):
1. OUTPUT PLACE. The entry refuses an `out` file in the take's own folder or in any folder below it ("Save the new recording in a different folder from the take"; checked in `_check_paths`: same folder, or the take's folder is a parent of out's folder). The app's promise (and the page's words) is a new file NEXT TO the recording, named `<name> - <effect>.wav`. The entry allows any other out path, so the app kept its placement this way: the engine writes into a new empty staging folder of the app's own (under the computer's temp folder, `ryagram-vfx-...`, one per run, removed afterwards); the app then copies the finished file next to the recording under `<name> - <effect>.part<pid>.wav` and moves it to its real name only when whole and the name is free (never an overwrite). (r4) The temporary name is made with exclusive creation: a file that already has that name is never opened, replaced or removed (the app then uses '-2', '-3' ... after the process number). The staging file is always removed; the staging folder is removed with a few bounded tries (5, 0.05 s apart); if it still cannot be removed nothing new is said to the person and an EMPTY folder named ryagram-vfx-... may remain in the computer's temp folder. This is a FACES workaround of ENGINE's rule, not ENGINE's design; ENGINE's reason is that the take is never in the way. See the owner question 5 below. Proved against the real entry (H13) that the same-folder out is refused.
2. TIME LIMIT. The first build sent the engine a 120 second limit. The entry fixes its own limit at 600 seconds (`CAP_S`, also the longest take) and the app cannot send one. A slow computer can now run an effect up to 10 minutes before the engine says "took too long".
3. WORDS FROM THE ENGINE ON THE PAGE. The first build showed only the app's own words. The list answer carries a meaning sentence for every setting; the page shows it under the control. The app takes it only when it is plain ASCII, at most 200 characters and holds no slash or drive letter (otherwise it shows none). Setting labels are the app's own words (a table in the module; a setting the engine adds later shows its name with the underscores taken out).
4. ECHOED SETTINGS. The apply answer's `settings` (every setting as really used, defaults filled in) is shown as one line "Settings used: ...". The entry's other answer fields (`seconds`, `peak`, `clipped_samples`, `warnings`, `summary`, `out`) are not passed on. The "loud samples were cut flat" warning is not shown; only the existing "turned down" sentence is, when the engine's warnings say so (matched by two words, never passed on).
5. `strength` as a separate top-level key of the entry is not used; the app sends `settings` only.
6. A GAP FOUND IN THE ENTRY (not edited, ENGINE is read-only for this job): a file whose header is a WAV start with nothing behind it makes `_take_peak` RAISE a `RuntimeError` (it catches only `wave.Error` and `EOFError`), so `run` raises instead of answering, although its docstring promises plain JSON. The same gap as in `voice_fx.apply` (section 1). The app's adapter catches it and says the plain failure sentence; checked against the real entry (H6). ENGINE may want to close it.

## 8. What changed in the app (r3), and the new visible words

Page: the control draws its settings from the list answer for the chosen effect (drawn again each time the effect changes). A number setting is a number box (44 px tall, house tokens only) with its range and starting value written under it; a choice setting is a select. Tune it keeps its key and scale (as choices) and adds strength and speed. Nothing about a setting (name, key list, range) is written in the page script. If the effects part is missing or older, the card shows the one sentence and no controls (the view carries `unavailable`). The request from the page is `{effect, settings, my_voice}`; the old `key` and `scale` keys are "Bad request."

NEW VISIBLE WORDS, a LIST for the owner (all NOT final; the sentences marked ENGINE are ENGINE's own words from its list answer, shown by the app):
1. Setting labels: "Key of the song", "Scale", "Strength", "Speed (thousandths of a second)", "Room size", "Loudness of the effect", "Time between repeats (thousandths of a second)", "Length of the trail", "Notes". ("Key of the song" and "Scale" are the old labels.)
2. Range line under a number box: "From <low> to <high>. Starting value <start>." (for example "From 0 to 1. Starting value 0.8.")
3. The meaning line under each setting (ENGINE), for example "how far each note is pulled onto the key (0 leaves it, 1 is the robot sound)", "room size, from a small bright room to a long dark hall", "how many notes higher". Eleven of them, listed by the engine's list answer.
4. Refusal for a number out of range or not a number: "The setting <label> must be a number from <low> to <high>. Change it and try again."
5. Refusal for a choice that is not in the list: "That choice is not one this setting has. Pick one from the list and try again."
6. Refusal if the engine itself does not accept a setting: "One of the settings was not accepted. Put it back to its starting value and try again."
7. Result line: "Settings used: <label> <value>, ..." (for example "Settings used: Key of the song G, Scale Minor, Strength 1, Speed (thousandths of a second) 10.")
8. Unchanged sentences that now also stand in for the card when no controls can be drawn: the "older version" sentence and the "not installed" sentence (section 6 and section 3).
The aria label of the settings part is "Settings" (not shown).

Not proven (r3): no real singing, no real microphone recording, no browser look at the new controls (no Chrome, no screenshots; the layout is proven as text only: tokens, 44 px, hidden parts). The real-engine lines H1 to H13 use invented tone takes only. Time on a real take is unmeasured.
