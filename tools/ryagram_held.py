"""os.replace that waits while Windows holds the file, for the app's own saved files (WORKER 12-06, the n1g2 song build of 20:35).

The same rule as the engine's ryagram/local/held_replace.py (Ryagram worker-held-replace-1206), kept here as its own small file
because the app's tools must start even with an older engine kit: ONLY WinError 5 (access denied) and 32 (sharing violation) are
waited for -- another program, most often an antivirus scan of a file just written, has it open for a moment -- and a folder or
read-only target fails at once. The waits grow (about 5 s in all); still held after the last one = FileHeld, whose text is
HELD_WORDS, with no path or name in it.

held_words(text) says whether an error text from the engine is a held file (its own words, or WinError 32; a bare WinError 5 is also
a folder or a read-only file, so it is not taken as held), so the page shows
HELD_WORDS instead of the error.
"""
from __future__ import annotations

import os
import re
import time
from pathlib import Path

HELD_WINERRORS = (5, 32)
WAITS_S = (0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0, 1.0)      # 10 waits after the first try: about 5 s in all
HELD_WORDS = "Windows is still using a file (often antivirus). Press Build again."
_HELD_TEXT = re.compile(r"WinError 32\b|being used by another process|Windows is still using a file", re.I)


class FileHeld(PermissionError):
    """The file stayed held for the whole wait. str() is HELD_WORDS: no path, no file name."""

    def __init__(self, words: str = HELD_WORDS):
        super().__init__(words)

    def __str__(self) -> str:
        return HELD_WORDS


def is_held(exc: BaseException) -> bool:
    return isinstance(exc, PermissionError) and not isinstance(exc, FileHeld) and getattr(exc, "winerror", None) in HELD_WINERRORS


def replace(src, dst, *, waits=None, sleep=time.sleep) -> None:
    """os.replace(src, dst), trying again after each of `waits` while the file is held. Any other error is raised at once, unchanged."""
    src, dst = Path(src), Path(dst)
    waits = WAITS_S if waits is None else tuple(waits)
    for i in range(len(waits) + 1):
        try:
            os.replace(src, dst)
            return
        except PermissionError as exc:
            if not is_held(exc) or dst.is_dir() or (dst.exists() and not os.access(dst, os.W_OK)):
                raise
            if i == len(waits):
                raise FileHeld() from exc
            sleep(waits[i])


def held_words(text: str) -> bool:
    """True when an error text says a file was held by another program (WinError 32, or the engine's own plain sentence)."""
    return bool(_HELD_TEXT.search(text or ""))
