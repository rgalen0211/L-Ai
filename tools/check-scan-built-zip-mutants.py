"""Fault runner for tools/scan_built_zip.py (WORKER 12-07; CC2's 12-07 gaps table: the Mac kit's scanner had checks but no fault runner).
Each fault breaks ONE rule of the scanner, and tools/check-scan-built-zip.py must FAIL a check of its own (exit 1, a 'FAIL  ' line, no
traceback; a crash does not count). A baseline first. The scanner's own bytes are put back after each fault (CRLF kept). It edits the
real file for a moment, so run it ALONE in this tree. The check writes only small fake zips under the base folder given.

    py -I -B tools/check-scan-built-zip-mutants.py <scratch base folder on D:>
"""
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCAN = HERE / "scan_built_zip.py"
CHECK = HERE / "check-scan-built-zip.py"
if len(sys.argv) < 2:
    sys.exit("give a scratch base folder")
BASE = Path(sys.argv[1])
BASE.mkdir(parents=True, exist_ok=True)

# (name, old, new): old must be in the scanner exactly once (LF form); it is replaced by new
MUTANTS = [
    ("R7: two top folders pass", "    if len(tops) != 1:\n", "    if False:\n"),
    ("R7: an absolute or '..' path passes", '        if name.startswith("/") or re.match(r"^[A-Za-z]:", name) or ".." in PurePosixPath(name).parts:\n', "        if False:\n"),
    ("R7: a link passes", "        if stat.S_ISLNK(_mode(i)):\n", "        if False:\n"),
    ("R8: forbidden names and folders pass", "        if set(parts) & mab.FORBIDDEN_DIRS or parts[-1] in mab.FORBIDDEN_NAMES or (ours and _forbidden_type(parts[-1])):\n", "        if False:\n"),
    ("R5: the run bit on any file passes", "        if mode & 0o111 and not (is_launcher or runtime_exec_ok):\n", "        if False:\n"),
    ("R5: a launcher with CR line ends passes", '            if (mode & 0o777) != 0o755 or b"\\r" in data or not data.startswith(b"#!"):\n', '            if (mode & 0o777) != 0o755 or not data.startswith(b"#!"):\n'),
    ("R1: a house folder name passes", '                hit("R1", rel, k)\n', "                pass\n"),
    ("R2: a real user folder passes", "        k = sum(1 for m in USER_PATH.finditer(data) if m.group(1).lower() not in EXAMPLE_USERS)\n", "        k = 0\n"),
    ("R2: example names are not allowed (the clean bundle fails)", "        k = sum(1 for m in USER_PATH.finditer(data) if m.group(1).lower() not in EXAMPLE_USERS)\n", "        k = sum(1 for m in USER_PATH.finditer(data))\n"),
    ("R3: a key shape passes", '                hit("R3", rel, k)\n', "                pass\n"),
    ("R4: a personal address passes", '                hit("R4", rel, k)\n', "                pass\n"),
    ("R6: no pin line passes on a Mac zip", "        if mac and not pin_ok:\n", "        if False:\n"),
    ("R6: a stray line in the sums passes", "        if stray:\n", "        if False:\n"),
    ("R6: a small file whose hash differs passes", "        elif rel in sums:\n            if hashlib.sha256(z.read(i)).hexdigest() != sums[rel]:\n", "        elif rel in sums:\n            if False:\n"),
    ("R6: a big file whose size or hash differs passes", '            if large[rel].get("bytes") != i.file_size or large[rel].get("sha256") != h:\n', "            if False:\n"),
    ("R6: a listed file missing from the zip passes", "    for rel in list(sums) + list(large):\n        if rel not in files:\n", "    for rel in list(sums) + list(large):\n        if False:\n"),
    ("R10: the GPU lock tool passes in any build", "        if t in files and not site_film:\n", "        if False:\n"),
    ("the known list may grow (a new finding is excused)", '    over = [f"{k} found {v}, allowed {known.get(k, {}).get(\'count\', 0)}" for k, v in sorted(findings.items()) if v > known.get(k, {}).get("count", 0)]\n',
     "    over = []\n"),
    ("a known entry whose finding is gone is not stale", '    stale = [f"{k} listed {e[\'count\']}, found {findings.get(k, 0)}" for k, e in sorted(known.items()) if findings.get(k, 0) < e["count"]]\n',
     "    stale = []\n"),
    ("a known list made for another zip is used", "        if doc.get(\"zip_sha256\") != zip_sha256(a.zip):\n", "        if False:\n"),
]


def run(tag: str) -> tuple:
    d = BASE / tag
    d.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    try:
        r = subprocess.run([sys.executable, "-I", "-B", str(CHECK), str(d)], cwd=HERE.parent, stdin=subprocess.DEVNULL, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", env=env, timeout=600)
    except subprocess.TimeoutExpired:
        return 124, "timed out"
    return r.returncode, r.stdout + r.stderr


def main() -> int:
    rc, out = run("baseline")
    if rc != 0 or "Traceback" in out:
        print(f"REFUSING: the check does not pass on the unbroken scanner (rc {rc})")
        print(out[-2000:])
        return 2
    print("baseline: tools/check-scan-built-zip.py passes")
    raw = SCAN.read_bytes()
    text = raw.decode("utf-8")
    crlf = "\r\n" in text
    lf = text.replace("\r\n", "\n")
    missed = []
    for n, (name, old, new) in enumerate(MUTANTS, 1):
        if lf.count(old) != 1:
            print(f"NOT PLANTED m{n}: {name} (the text was found {lf.count(old)} times, wanted once)")
            missed.append(name)
            continue
        mut = lf.replace(old, new)
        try:
            SCAN.write_bytes((mut.replace("\n", "\r\n") if crlf else mut).encode("utf-8"))
            rc, out = run(f"m{n}")
        finally:
            SCAN.write_bytes(raw)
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
