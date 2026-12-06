"""Read-only leak scan of a BUILT app zip (WORKER 12-05, CC1 02:07 refill; rules from proposals/RENDERER-BUNDLE-LEAK-SCANNER-1205.md).
The second line after the builder's own in-build scan: it reads the zip with python zipfile, extracts nothing, writes nothing, and prints
counts and entry names only, never the matched text. The patterns are the builder's own (tools/make_app_bundle.py), imported, not copied.

    py -I -B tools/scan_built_zip.py <built zip> [--known <list.json>]

Exit 0: no finding (or only the known list's, exactly). Exit 1: a finding, or a known entry that is now lower or gone (the list only
shrinks). Exit 2: the zip or the list cannot be read, or the list was made for another zip (its zip_sha256 differs).

"ours" = every file outside python/, ffmpeg/ and models/ (the bundled runtime is held to the NAME rules and the hashes only).
  R1  no house folder name (the builder's HOUSE_PATTERN, plus Ryan's private folder name) in an ours file
  R2  no user-folder path (a drive-letter or /Users/ path naming a real account; example names such as 'someone' are allowed)
  R3  no key or token shape in an ours file (the builder's token patterns plus vendor key shapes); hits in the runtime are COUNTED, not failed
  R4  no personal address (the builder's pattern) in an ours file
  R5  launchers (.command, .sh): mode 755, LF only, '#!' first; the run bit only on launchers, python/ and ffmpeg/ffmpeg|ffprobe
  R6  SHA256SUMS.txt names every small ours file with its right hash and nothing absent; every big file and the whole runtime is in
      BUNDLE-MANIFEST.json large_files with its right size and hash
  R7  one top folder, no link, no absolute or '..' path
  R8  the builder's forbidden names and folders anywhere, its forbidden file types in ours
  R9  (counted, never a failure) the customer words the builder counts
  R10 house-only tools (tools/gpu_lock.py) only in a site-film build (a start file that passes --node-auto, or a node job kit)
"""
import argparse
import hashlib
import json
import re
import stat
import sys
import zipfile
from pathlib import PurePosixPath

sys.path.insert(0, str(PurePosixPath(__file__.replace("\\", "/")).parent))
import make_app_bundle as mab          # noqa: E402  the builder's own patterns and lists

RUNTIME_TOPS = ("python", "ffmpeg", "models")
SKIP_TOPS = ("work", "films")
HOUSE = [(mab.HOUSE_PATTERN[0], "house folder name")] + [(p, w) for p, w in mab.SECRET_PATTERNS if w.startswith("the name of Ryan")]
PERSONAL = [(p, w) for p, w in mab.SECRET_PATTERNS if "personal address" in w]
KEYS = [(p, w) for p, w in mab.SECRET_PATTERNS if p not in [h[0] for h in HOUSE] + [q[0] for q in PERSONAL]] + [
    (re.compile(rb"\b(?:sk|rk)_live_[A-Za-z0-9]{10,}"), "a live payment key"),
    (re.compile(rb"\bsk-ant-[A-Za-z0-9_-]{20,}"), "an Anthropic key"),
    (re.compile(rb"\bghp_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{30,}"), "a GitHub token"),
    (re.compile(rb"\bAKIA[0-9A-Z]{16}\b"), "an AWS key"),
    (re.compile(rb"service_role\"?\s*[:=]\s*\"?eyJ"), "a service-role key"),
]
USER_PATH = re.compile(rb"(?:\b[A-Za-z]:(?:\\\\|\\|/)+Users(?:\\\\|\\|/)+|(?<![A-Za-z0-9])/Users/)([A-Za-z0-9._-]+)")
EXAMPLE_USERS = {b"someone", b"you", b"yourname", b"name", b"username", b"user", b"public", b"default", b"shared", b"me", b"x", b"example"}
HOUSE_ONLY_TOOLS = ("tools/gpu_lock.py",)
LAUNCHER_SUFFIX = (".command", ".sh")


def _ext(name: str) -> str:
    """the file type, with a bare dot-file ('.env', '.key') counted as its own type: Path('.env').suffix is EMPTY, so a suffix test alone misses it"""
    low = name.lower()
    return low if low.startswith(".") and low.count(".") == 1 else PurePosixPath(low).suffix


def _forbidden_type(name: str) -> bool:
    """a forbidden file type in our folders: by suffix, by the WHOLE name ('.env', '.key'), and any '.env.<something>' (CONNECT 57887e32, same rule)"""
    low = name.lower()
    return _ext(low) in mab.FORBIDDEN_SUFFIX or low in mab.FORBIDDEN_SUFFIX or low.startswith(".env.")

def _mode(info: zipfile.ZipInfo) -> int:
    return (info.external_attr >> 16) & 0xFFFF


def scan(zip_path) -> dict:
    """{"findings": {"R1:<entry>": count, ...}, "info": {...}} for one built zip. Entry names are relative to the top folder."""
    z = zipfile.ZipFile(zip_path)
    infos = [i for i in z.infolist()]
    find = {}

    def hit(rule, entry, n=1):
        find[f"{rule}:{entry}"] = find.get(f"{rule}:{entry}", 0) + n

    tops = {i.filename.split("/", 1)[0] for i in infos}
    if len(tops) != 1:
        hit("R7", "(top folders: " + str(len(tops)) + ")")
    top = sorted(tops)[0] if tops else ""
    files = {}
    for i in infos:
        name = i.filename
        if name.startswith("/") or re.match(r"^[A-Za-z]:", name) or ".." in PurePosixPath(name).parts:
            hit("R7", name)
            continue
        if stat.S_ISLNK(_mode(i)):
            hit("R7", name)
            continue
        if i.is_dir():
            continue
        rel = name[len(top) + 1:] if name.startswith(top + "/") else name
        files[rel] = i
    runtime_hits = 0
    words = {}
    for rel, i in sorted(files.items()):
        parts = PurePosixPath(rel).parts
        first = parts[0]
        ours = first not in RUNTIME_TOPS
        if set(parts) & mab.FORBIDDEN_DIRS or parts[-1] in mab.FORBIDDEN_NAMES or (ours and _forbidden_type(parts[-1])):
            hit("R8", rel)
        mode = _mode(i)
        is_launcher = ours and rel.endswith(LAUNCHER_SUFFIX)
        runtime_exec_ok = first == "python" or rel in ("ffmpeg/ffmpeg", "ffmpeg/ffprobe")
        if mode & 0o111 and not (is_launcher or runtime_exec_ok):
            hit("R5", rel)
        if not ours:
            if PurePosixPath(rel).suffix.lower() in (".py", ".txt", ".json", ".cfg", ".pem") and i.file_size < 5_000_000:
                data = z.read(i)
                runtime_hits += sum(len(p.findall(data)) for p, _ in KEYS)
            continue
        data = z.read(i)
        if is_launcher:
            if (mode & 0o777) != 0o755 or b"\r" in data or not data.startswith(b"#!"):
                hit("R5", rel)
        for p, _ in HOUSE:
            k = len(p.findall(data))
            if k:
                hit("R1", rel, k)
        k = sum(1 for m in USER_PATH.finditer(data) if m.group(1).lower() not in EXAMPLE_USERS)
        if k:
            hit("R2", rel, k)
        for p, _ in KEYS:
            k = len(p.findall(data))
            if k:
                hit("R3", rel, k)
        for p, _ in PERSONAL:
            k = len(p.findall(data))
            if k:
                hit("R4", rel, k)
        if first in ("tools", "ryagram", "recipes", "docs"):
            for w, p in mab.CUSTOMER_WORDS:
                k = len(p.findall(data))
                if k:
                    words[w] = words.get(w, 0) + k
    # R6: the sums file and the manifest pin every file
    sums, manifest, words_lines = {}, {}, []
    if "SHA256SUMS.txt" in files:
        for line in z.read(files["SHA256SUMS.txt"]).decode("utf-8", "replace").splitlines():
            if len(line) > 66 and line[64:66] == "  " and SUMS_HEX.match(line[:64]):     # exactly what verify_bundle.read_sums accepts
                sums[line[66:]] = line[:64]
            elif line.strip():
                words_lines.append(line)
    else:
        hit("R6", "SHA256SUMS.txt (missing)")
    if "BUNDLE-MANIFEST.json" in files:
        try:
            manifest = json.loads(z.read(files["BUNDLE-MANIFEST.json"]))
        except ValueError:
            hit("R6", "BUNDLE-MANIFEST.json (not JSON)")
    else:
        hit("R6", "BUNDLE-MANIFEST.json (missing)")
    large = manifest.get("large_files", {}) if isinstance(manifest, dict) else {}
    # WORKER 12-05 row 12: a Mac sums file ENDS with one words line saying where the rest is pinned; any other words line is refused
    mac = isinstance(manifest, dict) and bool(manifest)      # CC1 12-05 08:47: every platform's sums file ends with the pin line now (the name kept: Mac had it first)
    pin_ok = bool(words_lines) and words_lines[-1].startswith(SUMS_PIN_PREFIX) and "BUNDLE-MANIFEST.json" in words_lines[-1]
    if "SHA256SUMS.txt" in files:
        if mac and not pin_ok:
            hit("R6", "SHA256SUMS.txt (no pin line)")
        stray = words_lines[:-1] if (mac and words_lines and words_lines[-1].startswith(SUMS_PIN_PREFIX)) else words_lines   # a bad pin line counts once, as "no pin line"
        if stray:
            hit("R6", "SHA256SUMS.txt (stray line)", len(stray))
    fsha = manifest.get("ffmpeg_sha256", {}) if isinstance(manifest, dict) else {}
    for e, want in (fsha.items() if isinstance(fsha, dict) else ()):
        rel = f"ffmpeg/{e}"
        if rel not in files or hashlib.sha256(z.read(files[rel])).hexdigest() != want or large.get(rel, {}).get("sha256") != want:
            hit("R6", rel + " (ffmpeg_sha256)")
    for rel, i in files.items():
        if rel == "SHA256SUMS.txt" or PurePosixPath(rel).parts[0] in SKIP_TOPS:
            continue
        if rel in large:
            h = hashlib.sha256(z.read(i)).hexdigest()
            if large[rel].get("bytes") != i.file_size or large[rel].get("sha256") != h:
                hit("R6", rel)
        elif rel in sums:
            if hashlib.sha256(z.read(i)).hexdigest() != sums[rel]:
                hit("R6", rel)
        else:
            hit("R6", rel)
    for rel in list(sums) + list(large):
        if rel not in files:
            hit("R6", rel + " (listed, not in the zip)")
    # R10: house-only tools only in a site-film build
    starts = [z.read(i) for rel, i in files.items() if "/" not in rel and rel.endswith((".command", ".bat", ".sh"))]
    site_film = any(b"--node-auto" in s for s in starts) or bool(manifest.get("node_job_kit")) if isinstance(manifest, dict) else False
    for t in HOUSE_ONLY_TOOLS:
        if t in files and not site_film:
            hit("R10", t)
    return {"findings": find, "info": {"entries": len(infos), "files": len(files), "ours": sum(1 for r in files if PurePosixPath(r).parts[0] not in RUNTIME_TOPS),
                                        "top": top, "runtime_key_shapes_counted": runtime_hits, "customer_words": words, "site_film": site_film}}


SUMS_HEX = re.compile(r"^[0-9a-f]{64}$")
SUMS_PIN_PREFIX = "# Not listed above: "       # the same words tools/make_app_bundle.py writes (sums_pin_line)


def zip_sha256(zip_path) -> str:
    h = hashlib.sha256()
    with open(zip_path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def compare(findings: dict, known: dict) -> dict:
    """over: a finding not on the list, or more than listed; stale: listed but now lower or gone (the list only shrinks)."""
    over = [f"{k} found {v}, allowed {known.get(k, {}).get('count', 0)}" for k, v in sorted(findings.items()) if v > known.get(k, {}).get("count", 0)]
    stale = [f"{k} listed {e['count']}, found {findings.get(k, 0)}" for k, e in sorted(known.items()) if findings.get(k, 0) < e["count"]]
    return {"over": over, "stale": stale}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("zip")
    ap.add_argument("--known", default="", help="a shrink-only list made for THIS zip (its zip_sha256 must match)")
    a = ap.parse_args(argv)
    try:
        res = scan(a.zip)
    except (OSError, zipfile.BadZipFile) as e:
        print(f"NOT RUN: the zip cannot be read ({type(e).__name__})")
        return 2
    known = {}
    if a.known:
        try:
            doc = json.loads(open(a.known, encoding="utf-8").read())
        except (OSError, ValueError) as e:
            print(f"NOT RUN: the known list cannot be read ({type(e).__name__})")
            return 2
        if doc.get("zip_sha256") != zip_sha256(a.zip):
            print("NOT RUN: this known list was made for another zip (zip_sha256 differs); a new build gets no known list")
            return 2
        known = doc.get("entries", {})
    cmp = compare(res["findings"], known)
    info = res["info"]
    print(f"entries {info['entries']}, files {info['files']}, ours {info['ours']}, top '{info['top']}', site_film {info['site_film']}")
    print(f"runtime key shapes counted (not failed): {info['runtime_key_shapes_counted']}; customer words (counted): {json.dumps(info['customer_words'], sort_keys=True)}")
    by_rule = {}
    for k, v in res["findings"].items():
        by_rule.setdefault(k.split(":", 1)[0], []).append(v)
    print("findings by rule (files, hits): " + (", ".join(f"{r} {len(v)}/{sum(v)}" for r, v in sorted(by_rule.items())) or "none"))
    for k, v in sorted(res["findings"].items()):
        print(f"  {k}  x{v}" + ("  (known)" if k in known and v <= known[k]["count"] else ""))
    for s in cmp["over"]:
        print("NEW: " + s)
    for s in cmp["stale"]:
        print("STALE (lower or remove this entry): " + s)
    ok = not cmp["over"] and not cmp["stale"]
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
