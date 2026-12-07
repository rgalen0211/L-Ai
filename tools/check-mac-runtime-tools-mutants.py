"""Fault runner for tools/mac_wheel_floor.py and tools/mac_runtime_manifest.py (WORKER 12-07). Each fault breaks ONE thing, and
tools/check-mac-runtime-tools.py must FAIL a check of its own (exit 1, a 'FAIL  ' line, no traceback; a crash does not count). A baseline
first; each tool's own bytes are put back after each fault (CRLF kept). It edits the real files for a moment, so run it ALONE in this tree.

    py -I -B tools/check-mac-runtime-tools-mutants.py <scratch base folder on D:>
"""
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECK = HERE / "check-mac-runtime-tools.py"
W = HERE / "mac_wheel_floor.py"
M = HERE / "mac_runtime_manifest.py"
if len(sys.argv) < 2:
    sys.exit("give a scratch base folder")
BASE = Path(sys.argv[1])
BASE.mkdir(parents=True, exist_ok=True)

FLOOR_IF = "            if m and (int(m.group(1)), int(m.group(2))) > floor:\n"
# (file, name, old, new): old must be in the file exactly once (LF form)
MUTANTS = [
    (W, "the minor number is ignored (11.1 passes a floor of 11.0)", FLOOR_IF, "            if m and int(m.group(1)) > floor[0]:\n"),
    (W, "versions are compared as text ('10' after '11' goes wrong)", FLOOR_IF, "            if m and (m.group(1), m.group(2)) > tuple(str(x) for x in floor):\n"),
    (W, "a wheel exactly at the floor is refused", FLOOR_IF, "            if m and (int(m.group(1)), int(m.group(2))) >= floor:\n"),
    (W, "a too-new wheel is not named", '                bad.append(f"{wf.parent.name}: {tag}")\n', "                pass\n"),
    (W, "only the first tag of a wheel is read", 'for tag in re.findall(r"^Tag: (.+)$", wf.read_text(encoding="utf-8", errors="replace"), re.M):',
     'for tag in re.findall(r"^Tag: (.+)$", wf.read_text(encoding="utf-8", errors="replace"), re.M)[:1]:'),
    (W, "an empty site-packages passes", "    sys.exit(1 if bad or n == 0 else 0)\n", "    sys.exit(1 if bad else 0)\n"),
    (M, "the tarball hash covers nothing", "        h.update(chunk)\n", "        pass\n"),
    (M, "the library list is empty", '"libraries": dict(sorted(libs.items()))', '"libraries": {}'),
    (M, "the tarball is named by its full build path", '"tarball": os.path.basename(tgz)', '"tarball": tgz'),
    (M, "it does not say it is unsigned", '"signed": False}', '"signed": None}'),
]


def run(tag: str) -> tuple:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    try:
        r = subprocess.run([sys.executable, "-I", "-B", str(CHECK), str(BASE / tag)], cwd=HERE.parent, stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=600)
    except subprocess.TimeoutExpired:
        return 124, "timed out"
    return r.returncode, r.stdout + r.stderr


def main() -> int:
    rc, out = run("baseline")
    if rc != 0 or "Traceback" in out:
        print(f"REFUSING: the check does not pass on the unbroken tools (rc {rc})")
        print(out[-2000:])
        return 2
    print("baseline: tools/check-mac-runtime-tools.py passes")
    missed = []
    for n, (path, name, old, new) in enumerate(MUTANTS, 1):
        raw = path.read_bytes()
        text = raw.decode("utf-8")
        crlf = "\r\n" in text
        lf = text.replace("\r\n", "\n")
        if lf.count(old) != 1:
            print(f"NOT PLANTED m{n}: {name} (the text was found {lf.count(old)} times in {path.name}, wanted once)")
            missed.append(name)
            continue
        mut = lf.replace(old, new)
        try:
            path.write_bytes((mut.replace("\n", "\r\n") if crlf else mut).encode("utf-8"))
            rc, out = run(f"m{n}")
        finally:
            path.write_bytes(raw)
        failed = [ln for ln in out.splitlines() if ln.startswith("FAIL  ")]
        if rc == 1 and failed and "Traceback" not in out:
            print(f"CAUGHT  m{n}: {name}  ({failed[0][6:110]})")
        else:
            print(f"MISSED  m{n}: {name}  (rc {rc}, {len(failed)} failed checks{', a crash' if 'Traceback' in out else ''})")
            missed.append(name)
    print()
    print(f"{len(MUTANTS) - len(missed)} of {len(MUTANTS)} caught" + ("" if not missed else ": MISSED " + "; ".join(missed)))
    return 0 if not missed else 1


if __name__ == "__main__":
    sys.exit(main())
