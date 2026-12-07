"""Swap Ryagram's logo in ONE step (CONNECT 12-04, Ryan's 'icon slots ready for the logo'). A developer tool: it is NOT part of the app bundle.

    py -I tools/brand_swap.py <logo.png> <a NEW empty folder on D:>             dry run: writes Ryagram.ico, PINS.json and ryagram_icon.py into that folder and prints what would change; nothing in this checkout is touched
    py -I tools/brand_swap.py <logo.png> <a NEW empty folder on D:> --apply     the same, and then copies the three files into brand/ and tools/

The logo must be a square PNG, at least 256 px a side (512 or more is best). Frames: 16, 24, 32, 48, 64, 128 and 256 px, each a PNG, resized with Lanczos from the logo. The 128 px frame is also the app page's mark (tools/ryagram_icon.py),
byte for byte. brand/PINS.json carries the SHA-256 of the .ico and of the 128 px frame; the installer builder refuses any other icon, and tests/test_app_icon.py + tests/test_app_installer_icon.py compare against it.
Needs Pillow (a build tool here, not in the app). Nothing is downloaded and no network is used.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SIZES = (16, 24, 32, 48, 64, 128, 256)
MIN_SIDE = 256
MAX_BYTES = 40 * 1024 * 1024


class Refused(Exception):
    pass


def frames_from_logo(logo: Path) -> dict[int, bytes]:
    from PIL import Image
    if not logo.is_file() or logo.stat().st_size > MAX_BYTES:
        raise Refused("The logo file is missing or too big.")
    try:
        img = Image.open(logo)
        img.load()
    except Exception as e:  # noqa: BLE001
        raise Refused("The logo could not be read as a picture (%s)." % type(e).__name__)
    if img.format != "PNG":
        raise Refused("The logo must be a PNG file.")
    if img.width != img.height:
        raise Refused("The logo must be square (it is %d by %d)." % (img.width, img.height))
    if img.width < MIN_SIDE:
        raise Refused("The logo must be at least %d pixels a side (it is %d)." % (MIN_SIDE, img.width))
    img = img.convert("RGBA")
    out = {}
    for n in SIZES:
        buf = io.BytesIO()
        img.resize((n, n), Image.LANCZOS).save(buf, "PNG", optimize=True)
        out[n] = buf.getvalue()
    return out


def make_ico(frames: dict[int, bytes]) -> bytes:
    head = struct.pack("<HHH", 0, 1, len(frames))
    off = 6 + 16 * len(frames)
    dirs, body = b"", b""
    for n in sorted(frames):
        d = frames[n]
        dirs += struct.pack("<BBBBHHII", 0 if n >= 256 else n, 0 if n >= 256 else n, 0, 0, 1, 32, len(d), off + len(body))
        body += d
    return head + dirs + body


def icon_module(png128: bytes) -> str:
    """tools/ryagram_icon.py, with the new 128 px frame, in the same shape the app and its tests expect."""
    b64 = base64.b64encode(png128).decode("ascii")
    lines = "\n".join('    "%s"' % b64[i:i + 76] for i in range(0, len(b64), 76))
    return ('"""The Ryagram mark for the desktop app\'s own page (the tab icon and the logo beside the name).\n'
            'It is the 128 px frame of brand/Ryagram.ico, byte for byte (tools/brand_swap.py writes both from one logo; tests/test_app_icon.py compares them).\n'
            'Standard library only; nothing here reads a file or the network.\n"""\n'
            'from __future__ import annotations\n\nimport base64\n\n'
            'PNG_128_SHA256 = "%s"\n_PNG_128_B64 = (\n%s\n)\n\n\ndef png() -> bytes:\n    return base64.b64decode("".join(_PNG_128_B64))\n'
            % (hashlib.sha256(png128).hexdigest(), lines))


def main(argv: list[str]) -> int:
    args = [a for a in argv if not a.startswith("--")]
    apply = "--apply" in argv
    if len(args) != 2:
        print(__doc__)
        return 2
    logo, out = Path(args[0]), Path(args[1])
    if out.exists() and any(out.iterdir()):
        print("Give a NEW empty folder for the result.")
        return 2
    try:
        frames = frames_from_logo(logo)
    except Refused as e:
        print("REFUSED: " + str(e))
        return 1
    ico = make_ico(frames)
    pins = {"ico_sha256": hashlib.sha256(ico).hexdigest(), "png128_sha256": hashlib.sha256(frames[128]).hexdigest()}
    out.mkdir(parents=True, exist_ok=True)
    (out / "Ryagram.ico").write_bytes(ico)
    (out / "PINS.json").write_text(json.dumps(pins, indent=2) + "\n", encoding="utf-8", newline="\n")
    (out / "ryagram_icon.py").write_text(icon_module(frames[128]), encoding="utf-8", newline="\n")
    print("new icon: %d bytes, SHA-256 %s; 128 px frame %s" % (len(ico), pins["ico_sha256"], pins["png128_sha256"]))
    if not apply:
        print("DRY RUN: the three files are in %s; nothing in this checkout was changed. Add --apply to put them in brand/ and tools/." % out)
        return 0
    (ROOT / "brand").mkdir(exist_ok=True)
    for name, dest in (("Ryagram.ico", ROOT / "brand" / "Ryagram.ico"), ("PINS.json", ROOT / "brand" / "PINS.json"), ("ryagram_icon.py", ROOT / "tools" / "ryagram_icon.py")):
        dest.write_bytes((out / name).read_bytes())
    print("APPLIED: brand/Ryagram.ico, brand/PINS.json, tools/ryagram_icon.py. Now run tests/test_app_icon.py and tests/test_app_installer_icon.py.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
