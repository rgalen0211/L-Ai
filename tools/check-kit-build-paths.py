"""A KIT folder BEFORE the bundle builder's rewrite (WORKER 12-05, CC1 08:47): every line that names a house folder, a user folder or a
session folder, as 'file line N: what' (never the line itself). The builder rewrites these in what it ships and then refuses any left
(tools/make_app_bundle.build_path_lines), so a bundle is clean either way; this says what should be fixed AT ITS SOURCE (the Ryagram
branch), and stays red (exit 1) until it is. Read only.

    py -I -B tools/check-kit-build-paths.py <kit folder: ryagram/ recipes/ docs/ KIT-MANIFEST.json>

It also runs the builder's own rewrite on the kit's text IN MEMORY (rewrite_text) and its guard rules on the result: a file the
rewrite would break, or a line the guard would still refuse, means a real build from this kit STOPS (RENDERER 12-05 10:38).

exit 0 = no such line; 1 = lines listed (the build still goes on); 2 = NOT RUN (not a kit folder); 3 = a real build STOPS."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_app_bundle as mab  # noqa: E402


def after_rewrite(kit: Path):
    """(files the rewrite would break, lines the guard would refuse after it) over what a build copies: ryagram/ recipes/ docs/"""
    broken, left = [], []
    for part in ("ryagram", "recipes", "docs"):
        if not (kit / part).is_dir():
            continue
        for p in sorted((kit / part).rglob("*")):
            if not p.is_file() or "__pycache__" in p.parts or (p.suffix.lower() not in mab.GUARD_SUFFIX and "." in p.name):
                continue
            rel = p.relative_to(kit).as_posix()
            try:
                text = p.read_bytes().decode("utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            if p.suffix.lower() in mab.FILTER_SUFFIX:
                try:
                    text, _n = mab.rewrite_text(rel, text)
                except mab.Refused as e:
                    broken.append(str(e))
                    continue
                except Exception as e:      # noqa: BLE001  (any other error from the rewrite still stops a build; never a crash here)
                    broken.append(f"{rel}: the rewrite raised {type(e).__name__}")
                    continue
            for i, line in enumerate(text.splitlines(), 1):
                for what, pat in mab.BUILD_PATH_RULES:
                    if pat.search(line):
                        left.append(f"{rel} line {i}: {what}")
    return broken, left


def main(argv) -> int:
    if len(argv) != 1 or not (Path(argv[0]) / "ryagram").is_dir():
        print("NOT RUN: give one kit folder (it must hold ryagram/)")
        return 2
    kit = Path(argv[0])
    found = mab.build_path_lines(kit, everything=True)
    data = [f for f in found if not f.split(" line ")[0].endswith(".py")]
    print(f"kit {kit.name}: {len(found)} line(s) name a build path ({len(data)} in data files, not code)")
    for f in found:
        print(("  DATA  " if f in data else "  code  ") + f)
    broken, left = after_rewrite(kit)
    print(f"after the builder's rewrite: {len(broken)} file(s) it would break, {len(left)} line(s) its guard would refuse")
    for x in broken + left:
        print("  STOPS " + x)
    if broken or left:
        print("FAIL: a real build from this kit STOPS")
        return 3
    print("FAIL: fix these at their source" if found else "PASS")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
