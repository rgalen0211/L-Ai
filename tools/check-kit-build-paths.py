"""A KIT folder BEFORE the bundle builder's rewrite (WORKER 12-05, CC1 08:47): every line that names a house folder, a user folder or a
session folder, as 'file line N: what' (never the line itself). The builder rewrites these in what it ships and then refuses any left
(tools/make_app_bundle.build_path_lines), so a bundle is clean either way; this says what should be fixed AT ITS SOURCE (the Ryagram
branch), and stays red (exit 1) until it is. Read only.

    py -I -B tools/check-kit-build-paths.py <kit folder: ryagram/ recipes/ docs/ KIT-MANIFEST.json>

exit 0 = no such line; 1 = lines listed; 2 = NOT RUN (not a kit folder)."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_app_bundle as mab  # noqa: E402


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
    print("FAIL: fix these at their source" if found else "PASS")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
