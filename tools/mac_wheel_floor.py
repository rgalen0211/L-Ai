"""The Mac runtime's floor check (WORKER mac-build-1204): every installed library's wheel must run on the OLDEST macOS we support (MACOS_FLOOR, for example 11.0).
A wheel tagged for a newer macOS (numpy's macosx_14_0 wheel, picked on a macOS 15 runner) would not start on Ryan's 2015 MacBook. Standard library only.

    python3 -I tools/mac_wheel_floor.py <site-packages folder> <floor, for example 11.0>     exit 0 = every wheel fits; 1 = the names of those that do not"""
import os
import re
import sys
from pathlib import Path


def too_new(site: Path, floor: tuple) -> list:
    bad = []
    for wf in sorted(site.glob("*.dist-info/WHEEL")):
        for tag in re.findall(r"^Tag: (.+)$", wf.read_text(encoding="utf-8", errors="replace"), re.M):
            m = re.search(r"macosx_(\d+)_(\d+)_", tag)
            if m and (int(m.group(1)), int(m.group(2))) > floor:
                bad.append(f"{wf.parent.name}: {tag}")
    return bad


if __name__ == "__main__":
    site, floor_s = Path(sys.argv[1]), sys.argv[2]
    floor = tuple(int(x) for x in floor_s.split("."))
    bad = too_new(site, floor)
    n = len(list(site.glob("*.dist-info")))
    print("\n".join(bad) if bad else f"all {n} installed libraries run on macOS {floor_s} or newer")
    sys.exit(1 if bad or n == 0 else 0)
