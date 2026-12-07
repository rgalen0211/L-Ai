"""tools/scan_built_zip.py, with MUST-FAILs (WORKER 12-05, CC1 02:07 refill). Builds small FAKE zips in a throwaway folder: one clean bundle
that must scan with no finding, then one planted fault per rule, each of which must be caught BY NAME (rule and entry). Every planted word
is invented and built in pieces, so this file holds no house path, key or address the repo's own guards would see. Nothing real is read.

    py -I -B tools/check-scan-built-zip.py <scratch base folder on D:>
"""
import hashlib
import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import scan_built_zip as S        # noqa: E402

if len(sys.argv) < 2:
    sys.exit("give a scratch base folder")
BASE = Path(tempfile.mkdtemp(prefix="scan-built-zip-", dir=sys.argv[1]))
FAILS = []
TOP = "My App"
SCR = "Ryagram-" + "scratch"
LOGS = "Ryagram-" + "logs"
BS = chr(92)


def check(ok, what):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        FAILS.append(what)


def clean_files() -> dict:
    """{rel: (bytes, mode)} of a small, clean macOS-shaped bundle"""
    return {
        "Open App.command": (b"#!/bin/bash\ncd \"$(dirname \"$0\")\"\n./python/bin/python3 tools/app.py\n", 0o100755),
        "START-HERE.txt": (b"Double-click Open App.command.\n", 0o100644),
        "tools/app.py": (b"print('hello')\n# an example: C:" + BS.encode() * 2 + b"Users" + BS.encode() * 2 + b"someone" + BS.encode() * 2 + b"clip.mp4\n", 0o100644),
        "ryagram/__init__.py": (b"# engine\n", 0o100644),
        "docs/notes.md": (b"Made with care.\n", 0o100644),
        "python/bin/python3": (b"\x7fELF-not-really" * 10, 0o100755),
        "python/lib/python3.12/os.py": (b"# stdlib stand-in\n", 0o100644),
        "ffmpeg/ffmpeg": (b"\0bin" * 50, 0o100755),
        "ffmpeg/ffprobe": (b"\0bin" * 40, 0o100755),
    }


PIN = "# Not listed above: the python runtime and ffmpeg/ffmpeg and ffmpeg/ffprobe are pinned by size and SHA-256 in BUNDLE-MANIFEST.json large_files.\n"


def make_zip(name: str, files: dict, sums_drop=(), sums_extra=(), extra_entries=(), pin=PIN, fsha_fix=None, sums_words=()) -> Path:
    """writes the zip with a right SHA256SUMS.txt and BUNDLE-MANIFEST.json (as the builder does), then the plants"""
    large, sums = {}, {}
    for rel, (data, _m) in files.items():
        h = hashlib.sha256(data).hexdigest()
        if rel.split("/")[0] in ("python", "ffmpeg", "models"):
            large[rel] = {"bytes": len(data), "sha256": h}
        else:
            sums[rel] = h
    fsha = {e: large[f"ffmpeg/{e}"]["sha256"] for e in ("ffmpeg", "ffprobe") if f"ffmpeg/{e}" in large}
    fsha.update(fsha_fix or {})
    man = json.dumps({"large_files": large, "ffmpeg_sha256": fsha, "platform": "macos", "signed": False}).encode()
    sums["BUNDLE-MANIFEST.json"] = hashlib.sha256(man).hexdigest()
    for r in sums_drop:
        sums.pop(r, None)
    for r in sums_extra:
        sums[r] = "0" * 64
    allf = dict(files)
    allf["BUNDLE-MANIFEST.json"] = (man, 0o100644)
    allf["SHA256SUMS.txt"] = ("".join(f"{h}  {r}\n" for r, h in sorted(sums.items())).encode() + "".join(sums_words).encode() + pin.encode(), 0o100644)
    p = BASE / (name + ".zip")
    with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
        for rel, (data, mode) in sorted(allf.items()):
            zi = zipfile.ZipInfo(f"{TOP}/{rel}")
            zi.external_attr = mode << 16
            z.writestr(zi, data)
        for zname, data, mode in extra_entries:
            zi = zipfile.ZipInfo(zname)
            zi.external_attr = mode << 16
            z.writestr(zi, data)
    return p


def caught(name: str, rule_entry: str, **kw) -> None:
    files = kw.pop("files")
    f = S.scan(make_zip(name, files, **kw))["findings"]
    others = sorted(k for k in f if k != rule_entry)
    check(rule_entry in f and not others, f"MUST-FAIL {name}: caught as {rule_entry} and nothing else ({sorted(f)})")


try:
    print("A. a clean bundle scans with no finding")
    good = make_zip("clean", clean_files())
    res = S.scan(good)
    check(res["findings"] == {}, f"no finding ({res['findings']})")
    check(res["info"]["ours"] == 7 and res["info"]["top"] == TOP, f"ours counted apart from the runtime ({res['info']['ours']}), one top folder")
    check(S.main([str(good)]) == 0, "the command line says PASS (exit 0)")

    print("B. one planted fault per rule, each caught by name")
    f = clean_files(); f["tools/run.py"] = (("OUT = 'D:/" + SCR + "/INVENTED/out'\n").encode(), 0o100644)
    caught("r1-scratch-in-py", "R1:tools/run.py", files=f)
    f = clean_files(); f["docs/x.json"] = (json.dumps({"src": "C:" + BS + "Users" + BS + "Inventedperson" + BS + "a.txt"}).encode(), 0o100644)
    caught("r2-user-path-in-json", "R2:docs/x.json", files=f)
    f = clean_files(); f["docs/k.txt"] = (("token " + "eyJ" + "a" * 20 + "." + "b" * 20 + ".c\n").encode(), 0o100644)
    caught("r3-key-shape-in-txt", "R3:docs/k.txt", files=f)
    # WORKER 12-07 (its fault runner found no R4 must-fail): the planted address is the builder's own pattern, taken from it, so no copy is held here
    f = clean_files(); f["docs/p.txt"] = (b"write to " + S.PERSONAL[0][0].pattern + b" today\n", 0o100644)
    caught("r4-personal-address-in-txt", "R4:docs/p.txt", files=f)
    f = clean_files(); f["Open App.command"] = (f["Open App.command"][0].replace(b"\n", b"\r\n"), 0o100755)
    caught("r5-crlf-command", "R5:Open App.command", files=f)
    f = clean_files(); f["Open App.command"] = (f["Open App.command"][0], 0o100644)
    caught("r5-644-command", "R5:Open App.command", files=f)
    f = clean_files(); f["docs/notes.md"] = (f["docs/notes.md"][0], 0o100755)
    caught("r5-run-bit-on-a-text-file", "R5:docs/notes.md", files=f)
    f = clean_files()
    caught("r6-missing-from-sums", "R6:docs/notes.md", files=f, sums_drop=("docs/notes.md",))
    f = clean_files()
    caught("r6-listed-not-shipped", "R6:docs/gone.md (listed, not in the zip)", files=f, sums_extra=("docs/gone.md",))
    f = clean_files(); f["docs/notes.md"] = (b"changed after the sums were made\n", 0o100644)
    p = make_zip("r6-wrong-hash", clean_files())
    with zipfile.ZipFile(p) as z0, zipfile.ZipFile(BASE / "r6-wrong-hash-2.zip", "w") as z1:
        for i in z0.infolist():
            z1.writestr(i, f["docs/notes.md"][0] if i.filename == f"{TOP}/docs/notes.md" else z0.read(i))
    fnd = S.scan(BASE / "r6-wrong-hash-2.zip")["findings"]
    check(list(fnd) == ["R6:docs/notes.md"], f"MUST-FAIL r6-wrong-hash: a file changed after the sums were made is caught ({sorted(fnd)})")
    f = clean_files(); f["python/lib/python3.12/os.py"] = (b"# changed runtime file\n", 0o100644)
    p = make_zip("r6-runtime", clean_files())
    with zipfile.ZipFile(p) as z0, zipfile.ZipFile(BASE / "r6-runtime-2.zip", "w") as z1:
        for i in z0.infolist():
            z1.writestr(i, f["python/lib/python3.12/os.py"][0] if i.filename.endswith("python3.12/os.py") else z0.read(i))
    fnd = S.scan(BASE / "r6-runtime-2.zip")["findings"]
    check(list(fnd) == ["R6:python/lib/python3.12/os.py"], f"MUST-FAIL r6-runtime: a changed runtime file is caught by its manifest hash ({sorted(fnd)})")
    f = clean_files()
    fnd = S.scan(make_zip("r7-dotdot", f, extra_entries=[(f"{TOP}/../escape.txt", b"x", 0o100644)]))["findings"]
    check(any(k.startswith("R7:") and "escape" in k for k in fnd), f"MUST-FAIL r7-dotdot: a '..' path is caught ({sorted(fnd)})")
    fnd = S.scan(make_zip("r7-link", f, extra_entries=[(f"{TOP}/docs/link", b"/etc", 0o120777)]))["findings"]
    check("R7:" + TOP + "/docs/link" in fnd, f"MUST-FAIL r7-link: a link is caught ({sorted(fnd)})")
    fnd = S.scan(make_zip("r7-two-tops", f, extra_entries=[("Other/x.txt", b"x", 0o100644)]))["findings"]
    check(any(k.startswith("R7:(top folders") for k in fnd), f"MUST-FAIL r7-two-tops: a second top folder is caught ({sorted(fnd)})")
    f = clean_files(); f["tools/.env"] = (b"X=1\n", 0o100644)
    caught("r8-env-file", "R8:tools/.env", files=f)
    for nm, rel in (("r8-env-local", "ryagram/.env.local"), ("r8-bare-key", "recipes/.key"), ("r8-bare-pem", "docs/.pem")):   # CONNECT 57887e32's cases
        f = clean_files(); f[rel] = (b"X=1\n", 0o100644)
        caught(nm, "R8:" + rel, files=f)
    f = clean_files(); f["tools/gpu_lock.py"] = (b"# stand-in house tool\n", 0o100644)
    caught("r10-house-tool", "R10:tools/gpu_lock.py", files=f)
    f = clean_files(); f["tools/gpu_lock.py"] = (b"# stand-in house tool\n", 0o100644)
    f["Open App.command"] = (f["Open App.command"][0].replace(b"tools/app.py", b"tools/app.py --node-auto"), 0o100755)
    fnd = S.scan(make_zip("r10-site-film", f))["findings"]
    check(fnd == {}, f"a site-film build (start file passes --node-auto) may carry the house GPU tool ({sorted(fnd)})")

    print("B2. row 12: a Mac sums file says where the rest is pinned, and every pin holds (CC1 03:17)")
    f = clean_files()
    caught("r6-mac-no-pin-line", "R6:SHA256SUMS.txt (no pin line)", files=f, pin="")
    caught("r6-pin-line-names-no-manifest", "R6:SHA256SUMS.txt (no pin line)", files=f, pin="# Not listed above: trust me.\n")
    caught("r6-stray-words-line", "R6:SHA256SUMS.txt (stray line)", files=f, sums_words=("an invented note in the middle\n",))
    caught("r6-half-hash-line", "R6:SHA256SUMS.txt (stray line)", files=f, sums_words=("abc123  docs/notes.md\n",))
    caught("r6-ffmpeg-pin-disagrees", "R6:ffmpeg/ffmpeg (ffmpeg_sha256)", files=f, fsha_fix={"ffmpeg": "1" * 64})
    # an ffmpeg swapped after pinning: refused BY NAME, both by its large_files pin and its ffmpeg_sha256 pin
    p = make_zip("r6-ffmpeg-swapped", clean_files())
    with zipfile.ZipFile(p) as z0, zipfile.ZipFile(BASE / "r6-ffmpeg-swapped-2.zip", "w") as z1:
        for i in z0.infolist():
            z1.writestr(i, b"\0bad" * 50 if i.filename == f"{TOP}/ffmpeg/ffmpeg" else z0.read(i))
    fnd = S.scan(BASE / "r6-ffmpeg-swapped-2.zip")["findings"]
    check(sorted(fnd) == ["R6:ffmpeg/ffmpeg", "R6:ffmpeg/ffmpeg (ffmpeg_sha256)"], f"MUST-FAIL r6-ffmpeg-swapped: an ffmpeg that differs from its pinned hash is refused by name ({sorted(fnd)})")
    w = make_zip("windows-no-pin", clean_files(), pin="")
    with zipfile.ZipFile(w) as z0:
        mb = z0.read(f"{TOP}/BUNDLE-MANIFEST.json")      # read before writing: writestr moves the shared ZipInfo offsets
    with zipfile.ZipFile(w) as z0, zipfile.ZipFile(BASE / "windows-no-pin-2.zip", "w") as z1:
        for i in z0.infolist():
            d = z0.read(i)
            if i.filename.endswith("BUNDLE-MANIFEST.json"):
                d = d.replace(b'"macos"', b'"windows"')
            if i.filename.endswith("SHA256SUMS.txt"):
                d = d.replace(hashlib.sha256(mb).hexdigest().encode(), hashlib.sha256(mb.replace(b'"macos"', b'"windows"')).hexdigest().encode())
            z1.writestr(i, d)
    fnd = S.scan(BASE / "windows-no-pin-2.zip")["findings"]
    check(fnd == {"R6:SHA256SUMS.txt (no pin line)": 1}, f"MUST-FAIL: a Windows-shaped bundle without the pin line is refused too (CC1 12-05 08:47) ({sorted(fnd)})")

    print("C. the known list only shrinks and belongs to one zip")
    f = clean_files(); f["tools/run.py"] = (("OUT = 'D:/" + SCR + "/INVENTED/out'\nLOG = 'D:/" + SCR + "/INVENTED/log'\n").encode(), 0o100644)
    zk = make_zip("known", f)
    fnd = S.scan(zk)["findings"]
    exact = {k: {"count": v, "reason": "x" * 30} for k, v in fnd.items()}
    check(S.compare(fnd, exact) == {"over": [], "stale": []}, "the exact list passes")
    lower = {k: {"count": v - 1, "reason": "x"} for k, v in fnd.items()}
    check(len(S.compare(fnd, lower)["over"]) == 1, "MUST-FAIL: one more hit than listed fails")
    extra = dict(exact, **{"R1:tools/gone.py": {"count": 1, "reason": "x"}})
    check(len(S.compare(fnd, extra)["stale"]) == 1, "MUST-FAIL: an entry whose finding is gone fails (lower or remove it)")
    kl = BASE / "known.json"
    kl.write_text(json.dumps({"zip_sha256": S.zip_sha256(zk), "entries": exact}), encoding="utf-8")
    check(S.main([str(zk), "--known", str(kl)]) == 0, "the command line passes the exact list for its own zip")
    check(S.main([str(good), "--known", str(kl)]) == 2, "MUST-FAIL: a known list is REFUSED for another zip (exit 2), so it never excuses a new build")
    check(S.main([str(BASE / "nothing.zip")]) == 2, "a zip that cannot be read is NOT RUN (exit 2), never a pass")
finally:
    shutil.rmtree(BASE, ignore_errors=True)

print()
print("FAILED:" if FAILS else "all passed")
for x in FAILS:
    print("  " + x)
sys.exit(1 if FAILS else 0)
