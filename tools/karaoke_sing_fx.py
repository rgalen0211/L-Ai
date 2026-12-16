"""Karaoke SING voice effects (BETA, Ryan-only first; GAMES 12-15, Ryan typed 12-15): add a voice effect or autotune to the take on the Sing page (the phone's recording,
this computer's microphone, or a chosen file), then play it back with the effect: the whole take, the best line, or any line of the result bar.

THE SWITCHES. The same switches as FACES' Karaoke voice effects (tools/maker_karaoke_voicefx.py): the Karaoke switch AND the voice-effects switch (maker flag --karaoke-voicefx or
RYAGRAM_MAKER_KARAOKE_VOICEFX=1). Both default OFF. With either off: no route, nothing in the Sing page's view, and this module is not even imported.

THE EFFECTS. FACES' adapter run_effect() is the ONE door into ENGINE's request entry (ryagram/local/voice_fx_request.py): Tune it (autotune to a key and scale), Echo, Room reverb,
Chipmunk, Deep voice. All on this computer: numpy and the standard library, plus the app's own ffmpeg only to read a phone recording that is not a wav. No network, no download,
no paid service.

WHAT IS KEPT, AND WHERE. Nothing leaves this computer, and the phone stays the microphone only: the effect is never sent to the phone room. The take is first copied (a wav) or
read with ffmpeg (anything else) into a NEW folder of this app's own inside the Sing work folder, and the effect is made next to that copy. The person's own files are never
written to. That folder is deleted when the person presses Done, records or chooses another take, clears the take, or the app closes; an effect made on an earlier take is
never played for a new one.

All words below are FOR RYAN'S YES."""
from __future__ import annotations

import os
import shutil
import subprocess
import threading
from pathlib import Path

FX_SR = 44100                 # a phone recording is read at this rate for listening (the score reads its own 16000 copy)
FX_TIMEOUT_S = 120
MAX_FX_SECONDS = 600.0        # the engine's own limit; ffmpeg is told to stop reading here

W_TITLE = "Voice effects (Beta)"
W_INTRO = ("Add an effect to your take, then play it back with the effect: the whole take, your best line, or any line of the bar. "
           "Your take and the effect stay on this computer and are deleted when you press Done.")
W_BETA = "Beta: tried on invented test sounds only, not on real singing yet."
W_BUTTON = "Add the effect"
W_PLAY_LABEL = "Play"
W_PLAY_ORIGINAL = "My take as I sang it"
W_PLAY_FX = "With the effect"
W_DONE = "Done. Play my best line and Play my whole take now play it with the effect. To hear your take as you sang it, choose My take as I sang it."
W_NEED_TAKE = "There is no take yet. Sing first, then add an effect."
W_NO_FX = "There is no effect for this take yet. Add one first."
W_CANT_READ = "Your take could not be read for an effect. Record again."
W_NEED_FFMPEG = "This take is not a wav file, and this computer has no ffmpeg to read it, so no effect can be added. Record with this computer's microphone instead."


class SingFx:
    """One effect at a time on the Sing page's CURRENT take. take_getter() -> path or None. work_getter() -> the Sing work folder. runner = FACES' run_effect (tests replace it)."""

    def __init__(self, take_getter, work_getter, vfx=None, runner=None, ffmpeg=None, exists=None):
        self._take = take_getter
        self._work = work_getter
        self._vfx = vfx
        self._run = runner
        self._ffmpeg = ffmpeg
        self._exists = exists or os.path.isfile
        self._lock = threading.Lock()
        self._busy = False
        self._made = None              # {"dir": Path, "file": Path, "source": take path, "label": effect words}

    # ---------------------------------------------------------------- the FACES adapter, loaded only when used
    def vfx(self):
        if self._vfx is None:
            import maker_karaoke_voicefx as VFX  # noqa: PLC0415
            self._vfx = VFX
        return self._vfx

    # ---------------------------------------------------------------- what the page shows
    def view(self) -> dict:
        V = self.vfx()
        try:
            effects, why = V.VoiceFx(lambda: None)._effects()
        except Exception:  # noqa: BLE001
            effects, why = [], V.W_NOT_HERE
        cur = self._current_made()
        v = {"title": W_TITLE, "intro": W_INTRO, "beta": W_BETA, "effect_label": V.W_EFFECT, "button": W_BUTTON, "my_voice_label": V.W_MY_VOICE,
             "play_label": W_PLAY_LABEL, "play_original": W_PLAY_ORIGINAL, "play_fx": W_PLAY_FX, "effects": effects, "busy": self._busy,
             "has_fx": cur is not None, "fx_label": cur["label"] if cur else None}
        if why:
            v["unavailable"] = why
        return v

    def _current_made(self):
        """The effect, only while it belongs to the take now in use (a new phone recording makes it stale: it is deleted, never played)."""
        with self._lock:
            made = self._made
        if made is None:
            return None
        if made["source"] != self._take() or not made["file"].is_file():
            self.drop()
            return None
        return made

    # ---------------------------------------------------------------- make
    def _copy_in(self, take: str, folder: Path) -> Path:
        """The take as a plain wav inside the app's own folder: a wav is copied, anything else is read with the app's ffmpeg. Raises Refused in words."""
        V = self.vfx()
        src = folder / "take.wav"
        if take.lower().endswith(".wav"):
            try:
                shutil.copyfile(take, src)
            except OSError:
                raise V.Refused(V.W_CANT_OPEN) from None
            return src
        ff = self._ffmpeg() if self._ffmpeg else _ffmpeg_path()
        if not ff:
            raise V.Refused(W_NEED_FFMPEG)
        try:
            import ryagram_platform as RP      # noqa: PLC0415
            hide = RP.popen_group_kwargs(RP.current(), hide_window=True)
        except Exception:  # noqa: BLE001
            hide = {}
        try:
            r = subprocess.run([ff, "-nostdin", "-v", "error", "-i", take, "-t", str(MAX_FX_SECONDS), "-vn", "-ac", "1", "-ar", str(FX_SR), "-c:a", "pcm_s16le",
                                "-f", "wav", str(src)], capture_output=True, timeout=FX_TIMEOUT_S, **hide)
        except (OSError, subprocess.SubprocessError):
            raise V.Refused(W_CANT_READ) from None
        if r.returncode != 0 or not src.is_file() or src.stat().st_size <= 44:
            raise V.Refused(W_CANT_READ)
        return src

    def make(self, body) -> dict:
        V = self.vfx()
        if not isinstance(body, dict) or "effect" not in body or not set(body) <= {"effect", "settings", "my_voice"}:
            raise V.Refused(V.W_BAD)
        eid, settings = body["effect"], body.get("settings")
        if not isinstance(eid, str) or (settings is not None and not isinstance(settings, dict)):
            raise V.Refused(V.W_BAD)
        if body.get("my_voice") is not True:
            raise V.Refused(V.W_NEED_VOICE)
        if eid not in V.EFFECTS:
            raise V.Refused(V.W_NEED_EFFECT)
        take = self._take()
        if not take:
            raise V.Refused(W_NEED_TAKE)
        if not self._exists(take):
            raise V.Refused(V.W_CANT_OPEN)
        with self._lock:
            if self._busy:
                raise V.Refused(V.W_BUSY)
            self._busy = True
        folder = None
        try:
            self.drop()                                        # one effect per take: the earlier one goes first
            work = Path(self._work())
            work.mkdir(parents=True, exist_ok=True)
            folder = work / ("karaoke-fx-" + os.urandom(8).hex())
            folder.mkdir()
            src = self._copy_in(str(take), folder)
            try:
                res = (self._run or V.run_effect)(str(src), eid, settings, my_voice=True)
            except V.Refused:
                raise
            except Exception:  # noqa: BLE001
                raise V.Refused(V.W_FAILED) from None
            out = folder / Path(res["file"]).name
            if not out.is_file():
                raise V.Refused(V.W_FAILED)
            src.unlink(missing_ok=True)                        # only the effect is kept (the take itself is where it was)
            label = V.EFFECTS[eid][1]
            with self._lock:
                self._made = {"dir": folder, "file": out, "source": take, "label": label}
            folder = None
        except V.Refused:
            raise
        except OSError:
            raise V.Refused(V.W_NO_SAVE) from None
        finally:
            if folder is not None:
                shutil.rmtree(folder, ignore_errors=True)
            with self._lock:
                self._busy = False
        words = [W_DONE] + [w for w in res["words"][1:]]       # FACES' first sentence names a file next to the recording: not true here, so it is replaced
        return {"result": {"words": words, "label": label}}

    # ---------------------------------------------------------------- play
    def audio(self):
        made = self._current_made()
        if made is None:
            raise self.vfx().Refused(W_NO_FX)
        return made["file"].read_bytes(), "audio/wav"

    # ---------------------------------------------------------------- forget
    def drop(self) -> None:
        """Deletes the effect's folder (bounded, never raises)."""
        with self._lock:
            made, self._made = self._made, None
        if made is not None:
            shutil.rmtree(made["dir"], ignore_errors=True)


def _ffmpeg_path():
    import karaoke_sing as KS  # noqa: PLC0415
    return KS.ffmpeg_path()


def sweep(work) -> None:
    """Removes any effect folder left in the Sing work folder (an app that was stopped hard). Called when the app closes."""
    try:
        for d in Path(work).glob("karaoke-fx-*"):
            shutil.rmtree(d, ignore_errors=True)
    except OSError:
        pass
