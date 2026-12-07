"""The ONE place a folder dialog is made (FACES 12-07, Ryan's n1g3 walk: opening INSIDE the folder and pressing Select Folder with the Folder box empty did nothing, because Tk's
askdirectory answers '' there and the callers read '' as "cancelled").

How a folder is chosen:
  1. The Windows common item dialog (IFileOpenDialog, driven through ctypes, no extra packages) in its OWN process, set to pick folders. After the person presses Select Folder the answer is the
     picked folder; when that is empty (the box was empty) it is the folder the dialog currently has open (GetFolder). A cancel is nothing picked and stays silent.
  2. If that process fails in any way (crash, no answer, an error line, not Windows) the old Tk dialog runs instead, so the app never loses its picker.
  3. Every answer goes through clean_pick(): an existing folder with an absolute path, or nothing. When the dialog was not cancelled but nothing usable came back, NothingChosen is raised with
     one plain sentence (NOTHING_WORDS) for the page to show.

Callers: tools/desktop_maker.py (pick_folder_path), tools/maker_song.py (pick_folder_dialog), tools/maker_edit.py (pick_image_folder_dialog). Stdlib only. Running this file with `--com <title>`
is the dialog process; it prints one JSON line."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

NOTHING_WORDS = "No folder was chosen. Open the folder you want and press Select Folder again, or pick it from the folder above."


class NothingChosen(Exception):
    """The dialog was not cancelled but gave back no usable folder. str(self) is the plain sentence for the person."""


def nothing_words() -> str:
    return NOTHING_WORDS


def folder_state(folder, binds, info) -> dict:
    """What a folder held when the engine's own expand_folder read it (FACES 12-07, the rescan): how many videos it found and uses, the FOLDER-RELATIVE names of the ones used, and the engine's own sentence.
    Names only, never a path."""
    root = Path(folder).resolve()
    names = []
    for b in binds:
        try:
            names.append(Path(b.path).relative_to(root).as_posix())
        except ValueError:
            names.append(Path(b.path).name)
    return {"found": int(info["found"]), "used": int(info["used"]), "names": sorted(names), "message": str(info.get("message") or "")}


def rescan_note(name, was, now) -> str:
    """The plain sentence for what a folder holds NOW against what it held when the person chose it, or "" when nothing changed (the page must not nag). A folder over the engine's cap says the engine's own
    sentence (never a count that is wrong)."""
    if not isinstance(was, dict) or not isinstance(now, dict):
        return ""
    old, cur = set(was.get("names") or ()), set(now.get("names") or ())
    new, gone = len(cur - old), len(old - cur)
    n, wf = int(now["used"]), int(was["found"])
    s = "" if n == 1 else "s"
    if now["found"] > now["used"]:                       # over the engine's cap: its own words say how many are used
        if now["found"] == wf and not (new or gone):
            return ""
        return now["message"] + (f" It had {wf:,} when you chose it." if now["found"] != wf else "")
    if was["found"] > was["used"]:                       # it was over the cap when chosen, so its used names say nothing about what is gone
        return f"Using all {n:,} video{s} in {name}; it had {wf:,} when you chose it." if now["found"] != wf else ""
    if new and not gone:
        return f"Using all {n:,} video{s} in {name}, {new:,} new since you chose it."
    if gone and not new:
        return f"{gone:,} video{'' if gone == 1 else 's'} that {'was' if gone == 1 else 'were'} in {name} {'is' if gone == 1 else 'are'} gone: {n:,} {'is' if n == 1 else 'are'} used."
    if new and gone:
        return f"Using all {n:,} video{s} in {name}, {new:,} new since you chose it, and {gone:,} that {'was' if gone == 1 else 'were'} there {'is' if gone == 1 else 'are'} gone."
    return ""


def clean_pick(raw) -> str | None:
    """What a dialog answered, as an absolute path to an existing folder, or None. Forward-slash (Tk) and back-slash (Windows) forms both work; the answer uses the system's own form."""
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if not s or "\x00" in s:
        return None
    try:
        if not os.path.isabs(s) or not Path(s).is_absolute():
            return None
        p = Path(s)
        return str(p) if p.is_dir() else None
    except (OSError, ValueError):
        return None


# ---------------------------------------------------------------------------------------------------- the result chain (pure: the two dialogs are passed in)
def parse_com_output(stdout) -> dict | None:
    """The dialog process's last line, if it is a real answer ({"status": "ok", "result": ..., "current": ...} or {"status": "cancel"}); None for anything else (an error line, nothing, junk)."""
    try:
        d = json.loads(str(stdout).strip().splitlines()[-1])
    except Exception:  # noqa: BLE001
        return None
    if isinstance(d, dict) and d.get("status") in ("ok", "cancel"):
        return d
    return None


def pick_folder(title: str, *, com=None, tk=None) -> str | None:
    """A folder path, None for a plain cancel, or NothingChosen (nothing usable came back). `com(title)` and `tk(title)` are the two dialogs; the checks pass fakes, the real ones never run there."""
    com = com or run_com_dialog
    tk = tk or run_tk_dialog
    try:
        out = com(title)
    except Exception:  # noqa: BLE001
        out = None
    if isinstance(out, dict) and out.get("status") == "cancel":
        return None
    if isinstance(out, dict) and out.get("status") == "ok":
        for key in ("result", "current"):                    # the chosen folder; with the Folder box empty, the folder that is open
            got = clean_pick(out.get(key))
            if got:
                return got
        raise NothingChosen(NOTHING_WORDS)
    try:                                                     # the dialog process failed: the old Tk dialog
        raw = tk(title)
    except Exception:  # noqa: BLE001
        raw = None
    got = clean_pick(raw)
    if got:
        return got
    raise NothingChosen(NOTHING_WORDS)


# ---------------------------------------------------------------------------------------------------- the two real dialogs (each in its own process)
TK_PROGRAM = ("import sys, json\nimport tkinter as tk\nfrom tkinter import filedialog\nr = tk.Tk(); r.withdraw(); r.attributes('-topmost', True)\n"
              "res = filedialog.askdirectory(title=sys.argv[1], mustexist=True)\nprint(json.dumps(res or ''))")


def run_tk_dialog(title: str) -> str | None:
    """The Tk directory dialog (tkinter must own its thread, so its own process). Its raw answer, or None when it failed."""
    if os.environ.get("RYAGRAM_NO_DIALOGS"):                # a check's guard: no real dialog, ever (nothing is started)
        return None
    try:
        r = subprocess.run([sys.executable, "-c", TK_PROGRAM, title], capture_output=True, text=True, encoding="utf-8", timeout=600)
        got = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:  # noqa: BLE001
        return None
    return got if isinstance(got, str) else None


def run_com_dialog(title: str) -> dict | None:
    """The Windows folder dialog in its own process: its answer dict, or None when it failed (the caller then uses Tk). Never on another system."""
    if sys.platform != "win32" or os.environ.get("RYAGRAM_NO_DIALOGS"):
        return None
    try:
        r = subprocess.run([sys.executable, "-I", str(Path(__file__).resolve()), "--com", title], capture_output=True, text=True, encoding="utf-8", timeout=600)
    except subprocess.TimeoutExpired:
        return {"status": "cancel"}
    except Exception:  # noqa: BLE001
        return None
    return parse_com_output(r.stdout)


# ---------------------------------------------------------------------------------------------------- Windows: IFileOpenDialog through ctypes (vtable calls; no comtypes)
CLSID_FILE_OPEN_DIALOG = "DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7"
IID_IFILE_OPEN_DIALOG = "d57c7288-d4ad-4768-be02-9d969532d960"
IID_ISHELL_ITEM = "43826d1e-e718-42ee-bc55-a1e261c37bfe"
FOS_PICKFOLDERS, FOS_FORCEFILESYSTEM, FOS_PATHMUSTEXIST = 0x20, 0x40, 0x800
FOLDER_OPTIONS = FOS_PICKFOLDERS | FOS_FORCEFILESYSTEM | FOS_PATHMUSTEXIST
SIGDN_FILESYSPATH = 0x80058000
HR_CANCELLED = 0x800704C7
# IFileDialog vtable slots: IUnknown 0-2, then
V_SHOW, V_SETOPTIONS, V_GETOPTIONS, V_SETFOLDER, V_GETFOLDER, V_SETTITLE, V_GETRESULT, V_CLOSE = 3, 9, 10, 12, 13, 17, 20, 23
# IShellItem: IUnknown 0-2, BindToHandler 3, GetParent 4, GetDisplayName 5
V_GETDISPLAYNAME = 5


def _ct():
    import ctypes
    return ctypes


def _guid(text: str):
    ct = _ct()
    u = uuid.UUID(text)

    class GUID(ct.Structure):
        _fields_ = [("d1", ct.c_uint32), ("d2", ct.c_uint16), ("d3", ct.c_uint16), ("d4", ct.c_ubyte * 8)]
    g = GUID()
    g.d1, g.d2, g.d3 = u.time_low, u.time_mid, u.time_hi_version
    for i, b in enumerate(bytes([u.clock_seq_hi_variant, u.clock_seq_low]) + u.node.to_bytes(6, "big")):
        g.d4[i] = b
    return g


def vcall(ptr: int, index: int, argtypes: list, *args) -> int:
    """Call slot `index` of the COM object at `ptr`; the HRESULT as an unsigned number."""
    ct = _ct()
    if not ptr:
        return 0x80004003                                     # E_POINTER
    vt = ct.cast(ptr, ct.POINTER(ct.c_void_p))
    tbl = ct.cast(vt[0], ct.POINTER(ct.c_void_p))
    fn = ct.WINFUNCTYPE(ct.c_long, ct.c_void_p, *argtypes)(tbl[index])
    return fn(ptr, *args) & 0xFFFFFFFF


class Ole:
    """The few ole32 / shell32 / user32 calls, declared once with their types (a 64-bit pointer must not be cut to an int)."""

    def __init__(self):
        ct = _ct()
        self.ct = ct
        self.ole32 = ct.WinDLL("ole32")
        self.shell32 = ct.WinDLL("shell32")
        self.user32 = ct.WinDLL("user32")
        o, s, u = self.ole32, self.shell32, self.user32
        o.CoInitializeEx.restype, o.CoInitializeEx.argtypes = ct.c_long, [ct.c_void_p, ct.c_uint32]
        o.CoUninitialize.restype, o.CoUninitialize.argtypes = None, []
        o.CoTaskMemFree.restype, o.CoTaskMemFree.argtypes = None, [ct.c_void_p]
        o.CoCreateInstance.restype = ct.c_long
        o.CoCreateInstance.argtypes = [ct.c_void_p, ct.c_void_p, ct.c_uint32, ct.c_void_p, ct.POINTER(ct.c_void_p)]
        s.SHCreateItemFromParsingName.restype = ct.c_long
        s.SHCreateItemFromParsingName.argtypes = [ct.c_wchar_p, ct.c_void_p, ct.c_void_p, ct.POINTER(ct.c_void_p)]
        u.CreateWindowExW.restype = ct.c_void_p
        u.CreateWindowExW.argtypes = [ct.c_uint32, ct.c_wchar_p, ct.c_wchar_p, ct.c_uint32, ct.c_int, ct.c_int, ct.c_int, ct.c_int, ct.c_void_p, ct.c_void_p, ct.c_void_p, ct.c_void_p]
        u.DestroyWindow.restype, u.DestroyWindow.argtypes = ct.c_int, [ct.c_void_p]

    def init(self) -> int:
        return self.ole32.CoInitializeEx(None, 2) & 0xFFFFFFFF          # apartment threaded

    def uninit(self) -> None:
        self.ole32.CoUninitialize()

    def create_dialog(self) -> int:
        ct = self.ct
        p = ct.c_void_p()
        clsid, iid = _guid(CLSID_FILE_OPEN_DIALOG), _guid(IID_IFILE_OPEN_DIALOG)
        hr = self.ole32.CoCreateInstance(ct.byref(clsid), None, 1, ct.byref(iid), ct.byref(p)) & 0xFFFFFFFF   # CLSCTX_INPROC_SERVER
        if hr != 0 or not p.value:
            raise OSError(f"CoCreateInstance {hr:#x}")
        return p.value

    def item_from_path(self, path: str) -> tuple[int, int]:
        """(HRESULT, IShellItem pointer) for a folder path."""
        ct = self.ct
        p = ct.c_void_p()
        iid = _guid(IID_ISHELL_ITEM)
        hr = self.shell32.SHCreateItemFromParsingName(path, None, ct.byref(iid), ct.byref(p)) & 0xFFFFFFFF
        return hr, (p.value or 0)

    def release(self, ptr: int) -> None:
        if ptr:
            vcall(ptr, 2, [])

    def fs_path(self, item: int) -> str:
        """IShellItem.GetDisplayName(SIGDN_FILESYSPATH); '' when it fails. The returned string is freed with CoTaskMemFree."""
        ct = self.ct
        buf = ct.c_void_p()
        hr = vcall(item, V_GETDISPLAYNAME, [ct.c_uint32, ct.POINTER(ct.c_void_p)], SIGDN_FILESYSPATH, ct.byref(buf))
        if hr != 0 or not buf.value:
            return ""
        try:
            return ct.wstring_at(buf.value)
        finally:
            self.ole32.CoTaskMemFree(buf.value)

    # ----- the dialog's own calls
    def set_options(self, dlg: int, flags: int) -> int:
        return vcall(dlg, V_SETOPTIONS, [self.ct.c_uint32], flags)

    def get_options(self, dlg: int) -> tuple[int, int]:
        v = self.ct.c_uint32(0)
        hr = vcall(dlg, V_GETOPTIONS, [self.ct.POINTER(self.ct.c_uint32)], self.ct.byref(v))
        return hr, v.value

    def set_title(self, dlg: int, title: str) -> int:
        return vcall(dlg, V_SETTITLE, [self.ct.c_wchar_p], title)

    def set_folder(self, dlg: int, item: int) -> int:
        return vcall(dlg, V_SETFOLDER, [self.ct.c_void_p], item)

    def get_folder(self, dlg: int) -> tuple[int, int]:
        p = self.ct.c_void_p()
        hr = vcall(dlg, V_GETFOLDER, [self.ct.POINTER(self.ct.c_void_p)], self.ct.byref(p))
        return hr, (p.value or 0)

    def get_result(self, dlg: int) -> tuple[int, int]:
        p = self.ct.c_void_p()
        hr = vcall(dlg, V_GETRESULT, [self.ct.POINTER(self.ct.c_void_p)], self.ct.byref(p))
        return hr, (p.value or 0)

    def show(self, dlg: int, owner: int) -> int:
        return vcall(dlg, V_SHOW, [self.ct.c_void_p], owner)

    def topmost_owner(self, title: str) -> int:
        """A zero-size topmost tool window to own the dialog (the Tk version's withdrawn topmost root did this), so the dialog is not hidden behind the browser. 0 when it cannot be made."""
        try:
            return self.user32.CreateWindowExW(0x8 | 0x80, "STATIC", title, 0x80000000, 0, 0, 0, 0, None, None, None, None) or 0   # WS_EX_TOPMOST | WS_EX_TOOLWINDOW, WS_POPUP
        except Exception:  # noqa: BLE001
            return 0


def com_pick(title: str) -> dict:
    """Show the real dialog (only ever called in the dialog process). {"status": "cancel"}, {"status": "ok", "result": path or "", "current": path or ""} or {"status": "error", "what": ...}."""
    ole = Ole()
    if ole.init() >= 0x80000000:
        return {"status": "error", "what": "CoInitializeEx"}
    dlg = owner = 0
    try:
        dlg = ole.create_dialog()
        hr, cur = ole.get_options(dlg)
        if hr != 0:
            cur = 0
        if ole.set_options(dlg, cur | FOLDER_OPTIONS) != 0:
            return {"status": "error", "what": "SetOptions"}
        ole.set_title(dlg, title)
        owner = ole.topmost_owner(title)
        hr = ole.show(dlg, owner)
        if hr == HR_CANCELLED:
            return {"status": "cancel"}
        if hr != 0:
            return {"status": "error", "what": f"Show {hr:#x}"}
        result = current = ""
        hr, item = ole.get_result(dlg)
        if hr == 0 and item:
            result = ole.fs_path(item)
            ole.release(item)
        hr, item = ole.get_folder(dlg)                        # the folder the dialog has open: the answer when the Folder box was empty
        if hr == 0 and item:
            current = ole.fs_path(item)
            ole.release(item)
        return {"status": "ok", "result": result, "current": current}
    except Exception as e:  # noqa: BLE001
        return {"status": "error", "what": type(e).__name__}
    finally:
        if owner:
            ole.user32.DestroyWindow(owner)
        ole.release(dlg)
        ole.uninit()


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--com":
        try:
            out = com_pick(sys.argv[2])
        except Exception as e:  # noqa: BLE001
            out = {"status": "error", "what": type(e).__name__}
        print(json.dumps(out))
