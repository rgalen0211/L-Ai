"""The macOS Keychain store for the sign-in token (tools/ryagram_signin.py KeychainStore, WORKER mac-build-1204), with MUST-FAILs.

    py -I -B tools/check-signin-keychain.py            a fake `security` program: runs anywhere, proves the shape of every call
    python3 -I -B tools/check-signin-keychain.py --real   ON A MAC ONLY (the build runner): a real round trip in a THROWAWAY keychain made for this run and deleted after;
                                                          the person's own login keychain is never touched (the search list and default are put back)

What it proves: the token goes in on stdin and never on a command line; a write counts only when it reads back; 'not found' is None, not an error; a name or a token with a
quote, a space or a newline is refused before anything runs (a newline would start a second security -i command); off a Mac, default_store() is still the Windows one."""
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ryagram_signin as s  # noqa: E402

FAILS = []
TOKEN = "Tk_" + "a1B2-c3.D4" * 5
TARGET = s.TARGET_PREFIX + "https://abcdefghijklmnopqrst.supabase.co/functions/v1/node"


def check(ok, what):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        FAILS.append(what)


def refuses(fn):
    try:
        fn()
        return False
    except s.SignInError:
        return True
    except Exception:                       # WORKER 12-07: anything else is NOT a refusal (and must not crash the check)
        return False


def got(fn):
    """fn()'s answer, or the name of what it raised (so one broken step fails its own check instead of stopping the run)"""
    try:
        return fn()
    except Exception as e:
        return f"raised {type(e).__name__}"


class R:
    def __init__(self, rc, out=""):
        self.returncode, self.stdout, self.stderr = rc, out, ""


class FakeSecurity:
    """Behaves like /usr/bin/security for the three calls the store makes, and records every argv and stdin."""

    def __init__(self, lie=False):
        self.items, self.calls, self.lie = {}, [], lie

    def __call__(self, argv, input=None, **kw):
        self.calls.append((list(argv), input))
        assert argv[0] == s.KEYCHAIN_PROGRAM
        if argv[1] == "-i":
            a = shlex.split(input)
            key = (a[a.index("-a") + 1], a[a.index("-s") + 1])
            if not self.lie and (key not in self.items or "-U" in a):       # as the real program: an existing item is replaced only with -U
                self.items[key] = a[a.index("-w") + 1]
            return R(0)
        key = (argv[argv.index("-a") + 1], argv[argv.index("-s") + 1])
        if argv[1] == "find-generic-password":
            return R(0, self.items[key] + "\n") if key in self.items else R(s.KEYCHAIN_NOT_FOUND)
        if argv[1] == "delete-generic-password":
            return R(0) if self.items.pop(key, None) is not None else R(s.KEYCHAIN_NOT_FOUND)
        return R(1)


def fake_run():
    print("A. with a fake security program")
    f = FakeSecurity()
    k = s.KeychainStore(run=f)
    check(got(lambda: k.read(TARGET)) is None, "nothing saved yet: read says None, not an error")
    k.write(TARGET, TOKEN)
    check(k.read(TARGET) == TOKEN, "a saved token reads back exactly")
    check(all(TOKEN not in " ".join(argv) for argv, _ in f.calls), "the token is never on any command line")
    ins = [i for argv, i in f.calls if argv[1] == "-i"]
    check(len(ins) == 1 and TOKEN in ins[0] and ins[0].count("\n") == 1, "it goes in on stdin, as ONE security -i line")
    check(got(lambda: k.write(TARGET, TOKEN[::-1].replace("_", "x"))) is None and got(lambda: k.read(TARGET)) == TOKEN[::-1].replace("_", "x"),
          "a second sign-in replaces the first (-U)")
    k.delete(TARGET)
    check(got(lambda: k.read(TARGET)) is None, "delete removes it")
    k.delete(TARGET)
    check(True, "deleting what is not there is not an error")
    print("B. MUST-FAILs")
    check(refuses(lambda: s.KeychainStore(run=FakeSecurity(lie=True)).write(TARGET, TOKEN)), "MUST-FAIL: security says 0 but nothing was saved: the read-back refuses")
    for bad in ('x" -w "y' + "a" * 40, TOKEN + "\n", TOKEN + " ", "short"):
        f2 = FakeSecurity()
        check(refuses(lambda: s.KeychainStore(run=f2).write(TARGET, bad)) and not f2.calls, f"MUST-FAIL: token {bad[-6:]!r} refused before anything runs")
    for bad in ('Ryagram/node/a"b', "Ryagram/node/a b", TARGET + "\n", ""):
        f3 = FakeSecurity()
        check(refuses(lambda: s.KeychainStore(run=f3).write(bad, TOKEN)) and refuses(lambda: s.KeychainStore(run=f3).read(bad)) and not f3.calls,
              f"MUST-FAIL: name {bad[-8:]!r} refused before anything runs")

    def failing(argv, input=None, **kw):
        return R(51)
    check(refuses(lambda: s.KeychainStore(run=failing).read(TARGET)), "MUST-FAIL: a Keychain error on read is said, not taken as 'not signed in'")
    check(refuses(lambda: s.KeychainStore(run=failing).delete(TARGET)), "MUST-FAIL: a Keychain error on delete is said")
    print("C. which store")
    if sys.platform == "darwin":
        check(type(s.default_store()).__name__ == "KeychainStore", "on a Mac the default store is the Keychain")
    else:
        check(refuses(lambda: s.KeychainStore()), "off a Mac, a real Keychain store refuses to start")
        if sys.platform == "win32":
            check(type(s.default_store()).__name__ == "WindowsCredentialStore", "on Windows the default store is still the Credential Manager")


def real_run():
    print("R. a real round trip in a throwaway keychain (Mac only)")
    if sys.platform != "darwin":
        sys.exit("--real runs on a Mac only")
    sec = s.KEYCHAIN_PROGRAM
    old_list = subprocess.run([sec, "list-keychains", "-d", "user"], capture_output=True, text=True).stdout.split()
    old_list = [x.strip('"') for x in old_list]
    old_default = subprocess.run([sec, "default-keychain", "-d", "user"], capture_output=True, text=True).stdout.strip().strip('"')
    tmp = Path(tempfile.mkdtemp(prefix="kc-check-"))
    kc = str(tmp / "ryagram-check.keychain-db")
    pw = os.urandom(12).hex()                                              # a throwaway keychain's own lock word, made now and forgotten
    try:
        subprocess.run([sec, "create-keychain", "-p", pw, kc], check=True)
        subprocess.run([sec, "unlock-keychain", "-p", pw, kc], check=True)
        subprocess.run([sec, "list-keychains", "-d", "user", "-s", kc, *old_list], check=True)
        subprocess.run([sec, "default-keychain", "-d", "user", "-s", kc], check=True)
        k = s.KeychainStore()
        check(k.read(TARGET) is None, "real: nothing saved yet")
        k.write(TARGET, TOKEN)
        check(k.read(TARGET) == TOKEN, "real: the token reads back")
        found = subprocess.run([sec, "find-generic-password", "-a", s.KEYCHAIN_ACCOUNT, "-s", TARGET, kc], capture_output=True, text=True)
        check(found.returncode == 0, "real: it is in the throwaway keychain, under the Ryagram account")
        k.write(TARGET, TOKEN + "x")
        check(k.read(TARGET) == TOKEN + "x", "real: a second sign-in replaces the first")
        k.delete(TARGET)
        check(k.read(TARGET) is None, "real: delete removes it")
    finally:
        if old_default:
            subprocess.run([sec, "default-keychain", "-d", "user", "-s", old_default])
        subprocess.run([sec, "list-keychains", "-d", "user", "-s", *old_list])
        subprocess.run([sec, "delete-keychain", kc])


if "--real" in sys.argv:
    real_run()
else:
    fake_run()
print()
if FAILS:
    print(f"{len(FAILS)} FAILED")
    sys.exit(1)
print("all passed")
