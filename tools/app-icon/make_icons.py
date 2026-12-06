"""Makes ryagram.ico (Windows) and ryagram.icns (Mac) from Ryan's approved transparent logo. Needs Pillow only. Nothing is downloaded.
Usage: py tools/app-icon/make_icons.py <ryagram-icon-transparent-1024.png> [out-folder]
Windows sizes 16..256; Mac sizes 16..1024 (each size also as its @2x). Resizing is LANCZOS from the 1024 file."""
import sys
from pathlib import Path
from PIL import Image

ICO_SIZES = [16, 24, 32, 48, 64, 128, 256]
ICNS_SIZES = [16, 32, 64, 128, 256, 512, 1024]

def main(src, out):
    out.mkdir(parents=True, exist_ok=True)
    im = Image.open(src).convert("RGBA")
    if im.size != (1024, 1024):
        sys.exit(f"{src} is {im.size}, expected 1024x1024: not the approved file.")
    im.save(out / "ryagram.ico", format="ICO", sizes=[(s, s) for s in ICO_SIZES])
    im.save(out / "ryagram.icns", format="ICNS", sizes=[(s, s) for s in ICNS_SIZES])
    im.resize((256, 256), Image.LANCZOS).save(out / "ryagram-256.png")
    print("wrote", out / "ryagram.ico", out / "ryagram.icns")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).parent)
