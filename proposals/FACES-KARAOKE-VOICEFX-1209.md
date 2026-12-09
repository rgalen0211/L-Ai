# FACES: Karaoke voice effects, a Beta behind a switch (12-09)

Status: built on branch `faces-karaoke-voicefx-1209` (base: `faces-no-fixed-scratch-1209`, which carries the restyle chain). Committed locally. Not pushed, not merged. Every word below is NOT final: it is for the owner's yes.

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

ENGINE's request entry (`voice_fx_request`, commit 149eb7b3) takes `strength` only (no key or scale for Tune it), writes in a folder other than the take's with a silent-take refusal, and writes under a temporary name then moves. The app calls `voice_fx.apply` directly, because it needs key and scale. FACES will switch to the request entry once it takes key and scale. Until then the app:
(a) requires `my_voice` true on every request (same name and meaning as ENGINE's);
(b) writes to a temporary name next to the new file (`<name> - <tag>.part<pid>.wav`) and moves it to its real name only when the result is whole and the real name is still free; if the move fails or the engine stops, the temporary file is removed. A process killed in the middle can still leave one `.part` file (the same as ENGINE's entry); it never has the real name and is never picked up as a result;
(c) refuses a silent take in words before the engine is called (loudest sample under 0.001, the same figure as ENGINE's), and a silent result is refused and not kept. A recording that cannot be read as a plain 16-bit wav is left to the engine to judge.
Differences kept on purpose: the app writes NEXT TO the take (the page promises that); ENGINE's entry demands another folder. If ENGINE keeps that rule when the switch happens, the owner decides where copies go.
