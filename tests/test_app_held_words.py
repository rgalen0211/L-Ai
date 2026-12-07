"""A file Windows holds, as the app says it (WORKER 12-06, the n1g2 song build of 20:35 and 20:42: "PermissionError: [WinError 32] ...
'a file.76100.16096.tmp' -> 'a file filesa file'"). Invented paths only (C:/Users/someone/...); real held handles for the replace.

  A  the song page's plain(): Windows' held-file error (WinError 32) and the engine's own sentence become ONE plain sentence; a bare
     WinError 5 (also a folder or a read-only file) is not called held.
  B  the masking: a quoted path is one file, spaces and a temp suffix included, so a two-path message reads 'a file' -> 'a file';
     the old pattern's garble is shown first (MUST-FAIL: the new one must differ from it).
  C  tools/ryagram_held.py: waits while the new file is held and succeeds once it is let go; held to the end = the plain sentence;
     a folder fails at once.
  D  the app's saved files: every replace in maker_song, maker_edit, maker_live and ryagram_requests goes through it; the song and
     edit pages' saves use a temp name of their own; the bundle always carries ryagram_held.py.

    python tests/test_app_held_words.py          (Windows for part C; prints ok lines, exits 1 on a failure)
"""
from __future__ import annotations

import contextlib
import ctypes
import os
import re
import sys
import tempfile
import threading
from ctypes import wintypes
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import make_app_bundle as mab  # noqa: E402
import maker_song as m  # noqa: E402
import ryagram_held as H  # noqa: E402

ok = True


def check(c, w):
    global ok
    print(("  ok   " if c else "  FAIL ") + w)
    ok = ok and bool(c)


BS = chr(92)
HOME = "C:" + BS + "Users" + BS + "someone"
WC = HOME + BS + "Videos" + BS + "Ryagram files" + BS + "work" + BS + "song" + BS + "c2" + BS + "w" + BS + "ryagram-local" + BS + "words-cache" + BS
SEEN = ("error: PermissionError: [WinError 32] The process cannot access the file because it is being used by another process: '"
        + WC + "5c67.json.76100.16096.tmp' -> '" + WC + "5c67.json'")

print("A. plain(): one sentence for a held file")
check(m.plain(SEEN, "other") == H.HELD_WORDS, "the n1g2 build's own error (WinError 32, two paths) becomes the plain sentence: " + m.plain(SEEN, "other"))
check(m.plain("refused: " + H.HELD_WORDS, "other") == H.HELD_WORDS, "the fixed engine's refusal is passed on as the same sentence")
check(H.HELD_WORDS == "Windows is still using a file (often antivirus). Press Build again.", "the sentence is the one asked for, word for word")
five = "error: PermissionError: [WinError 5] Access is denied: '" + HOME + BS + "Videos" + BS + "films" + "'"
check(m.plain(five, "other") != H.HELD_WORDS and "someone" not in m.plain(five, "other"), "MUST-FAIL: a bare WinError 5 (a folder or read-only file gives it too) is NOT called held, and its path is still hidden: " + m.plain(five, "other"))

print("B. the masking reads well")
TWO = ("error: FileNotFoundError: [WinError 2] The system cannot find the file specified: '" + WC + "5c67.json.76100.16096.tmp' -> '"
       + HOME + BS + "Videos" + BS + "Ryagram files" + BS + "work" + BS + "my song.json'")
EXT = m._EXT
old_win = re.compile(r"[A-Za-z]:[\\/].*?\." + EXT + r"\b|[A-Za-z]:[\\/]\S*|\\\\\S+", re.I)
old = " ".join(m._POSPATH.sub("a file", old_win.sub("a file", TWO)).split())
new = m.plain(TWO, "other")
check("'a file' -> 'a file'" not in old, "the old pattern garbles a two-path message (this is what the test guards): " + old[-60:])
check("'a file' -> 'a file'" in new, "now a two-path message reads 'a file' -> 'a file': " + new)
check(not any(w in new for w in ("someone", "Ryagram files", "words-cache", ".tmp", "my song", "76100")), "no folder, file name, temp suffix or process number is left")
bare = m.plain("error: OSError: could not open " + HOME + BS + "Videos" + BS + "clip.mp4 now", "other")
check("someone" not in bare and "clip" not in bare and "a file" in bare, "an unquoted path is still one file: " + bare)
share = m.plain("error: OSError: '" + BS + BS + "nas" + BS + "share" + BS + "my clips" + BS + "a.mp4' is gone", "other")
check("nas" not in share and "my clips" not in share, "a quoted share path is one file too: " + share)

print("C. ryagram_held.replace with a real held file")
if os.name == "nt":
    K32 = ctypes.WinDLL("kernel32", use_last_error=True)
    K32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    K32.CreateFileW.restype = wintypes.HANDLE
    K32.CloseHandle.argtypes = [wintypes.HANDLE]

    @contextlib.contextmanager
    def held(path):
        h = K32.CreateFileW(str(path), 0x80000000, 0, None, 3, 0, None)          # read, NO sharing: what a scan of a new file can do
        if h in (None, wintypes.HANDLE(-1).value):
            raise OSError(ctypes.get_last_error(), "CreateFileW")
        try:
            yield
        finally:
            K32.CloseHandle(h)

    base = Path(tempfile.mkdtemp(prefix="heldw-"))
    src, dst = base / "new.json.1.2.tmp", base / "song.json"
    src.write_text("new", encoding="utf-8")
    try:
        with held(src):
            os.replace(src, dst)
        code = None
    except PermissionError as e:
        code = getattr(e, "winerror", None)
    check(code == 32, f"a plain replace of a held NEW file fails with WinError 32, the n1g2 error (got {code})")
    lock = held(src)
    lock.__enter__()
    t = threading.Timer(0.4, lambda: lock.__exit__(None, None, None))
    t.start()
    try:
        H.replace(src, dst)
        err = None
    except Exception as e:  # noqa: BLE001
        err = repr(e)
    t.join()
    check(err is None and dst.read_text(encoding="utf-8") == "new" and not src.exists(), "held for 0.4 s: the replace waits and succeeds once it is let go")
    src.write_text("newer", encoding="utf-8")
    slept = []
    with held(src):
        try:
            H.replace(src, dst, sleep=slept.append)
            got = "no error"
        except H.FileHeld as e:
            got = str(e)
    check(got == H.HELD_WORDS and len(slept) == len(H.WAITS_S) and dst.read_text(encoding="utf-8") == "new" and src.is_file(), "held to the end: the plain sentence after every wait; the saved file unchanged and the new one kept")
    (base / "dir").mkdir()
    slept = []
    try:
        H.replace(src, base / "dir", sleep=slept.append)
        got = "no error"
    except H.FileHeld:
        got = "FileHeld"
    except OSError:
        got = "at once" if not slept else "waited"
    check(got == "at once", "a folder as the target fails at once, never waited for")
    check(4.5 <= sum(H.WAITS_S) <= 6.0 and len(H.WAITS_S) == 10, "10 waits, about 5 s in all")
else:
    print("  NOT RUN: part C needs Windows")

print("D. the app's saved files")
for name in ("maker_song.py", "maker_edit.py", "maker_live.py", "ryagram_requests.py"):
    text = (TOOLS / name).read_text(encoding="utf-8")
    check("os.replace(" not in text and "HELD.replace(" in text and "import ryagram_held as HELD" in text, f"{name}: every replace waits while Windows holds the file")
for name in ("maker_song.py", "maker_edit.py"):
    text = (TOOLS / name).read_text(encoding="utf-8")
    check('with_suffix(".json.tmp")' not in text and "{os.getpid()}.{threading.get_ident()}.tmp" in text, f"{name}: the save's temp file is its own (process and thread in its name), so two saves at once never share one")
check("ryagram_held.py" in mab.RUNTIME_TOOLS and "ryagram_held.py" in mab.shipped("", False)[0] and "ryagram_held.py" in mab.shipped("--song", False)[0], "the bundle always carries ryagram_held.py (the pages import it)")

print()
print("all passed" if ok else "FAILED")
sys.exit(0 if ok else 1)
