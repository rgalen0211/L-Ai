"""Fault runner for the macOS Keychain store in tools/ryagram_signin.py (KeychainStore, WORKER mac-build-1204; CC2's 12-07 gaps table).
Each fault breaks ONE rule of the store, and tools/check-signin-keychain.py (its fake `security` run, which works on any PC) must FAIL a
check of its own (exit 1, a 'FAIL  ' line, no traceback; a crash does not count). A baseline first; the file's own bytes are put back after
each fault (CRLF kept). It edits the real file for a moment, so run it ALONE in this tree.

NOT HERE: which store default_store() picks on a Mac (the check proves that only when it runs on a Mac).

    py -I -B tools/check-signin-keychain-mutants.py
"""
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECK = HERE / "check-signin-keychain.py"
SI = HERE / "ryagram_signin.py"

# (name, old, new): old must be in the file exactly once (LF form)
MUTANTS = [
    ("a Keychain name with a trailing newline passes (a second security -i line)", '        if not KEYCHAIN_TARGET_RE.fullmatch(target or ""):',
     '        if not KEYCHAIN_TARGET_RE.match(target or ""):'),
    ("any Keychain name passes", '        if not KEYCHAIN_TARGET_RE.fullmatch(target or ""):', "        if False:"),
    ("'not found' is an error, not 'not signed in'", "        if r.returncode == KEYCHAIN_NOT_FOUND:\n            return None\n",
     "        if False:\n            return None\n"),
    ("a Keychain error on read is taken as a token", "        if r.returncode != 0:\n            raise SignInError(f\"The macOS Keychain would not read",
     "        if False:\n            raise SignInError(f\"The macOS Keychain would not read"),
    ("a token of any shape is stored", '        if not TOKEN_RE.fullmatch(secret or "") or len(secret.encode("utf-8")) > MAX_BLOB:', "        if False:"),
    ("the read-back after a write is skipped (security -i can say 0 and fail)", "        if r.returncode != 0 or self.read(target) != secret:",
     "        if r.returncode != 0:"),
    ("the token goes on the command line", '        r = self._run([KEYCHAIN_PROGRAM, "-i"], input=line,', '        r = self._run([KEYCHAIN_PROGRAM, "-i", line], input=line,'),
    ("a second sign-in does not replace the first (no -U)", "add-generic-password -U -a", "add-generic-password -a"),
    ("a Keychain error on delete is not said", "        if r.returncode not in (0, KEYCHAIN_NOT_FOUND):", "        if False:"),
    ("off a Mac a real Keychain store starts", '            if sys.platform != "darwin":\n                raise SignInError("Signing in needs the macOS Keychain',
     '            if False:\n                raise SignInError("Signing in needs the macOS Keychain'),
]


def run() -> tuple:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    try:
        r = subprocess.run([sys.executable, "-I", "-B", str(CHECK)], cwd=HERE.parent, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env=env, timeout=300)
    except subprocess.TimeoutExpired:
        return 124, "timed out"
    return r.returncode, r.stdout + r.stderr


def main() -> int:
    rc, out = run()
    if rc != 0 or "Traceback" in out:
        print(f"REFUSING: the check does not pass on the unbroken store (rc {rc})")
        print(out[-2000:])
        return 2
    print("baseline: tools/check-signin-keychain.py passes")
    raw = SI.read_bytes()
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
            SI.write_bytes((mut.replace("\n", "\r\n") if crlf else mut).encode("utf-8"))
            rc, out = run()
        finally:
            SI.write_bytes(raw)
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
