"""No build paths in a shipped bundle (WORKER 12-05, CC1 08:47): the checks check-app-bundle.py (Windows) and check-app-bundle-mac.py (Mac
layout) both run on the bundle folder they just built. Every planted fault is made on a COPY of that folder inside the caller's own
scratch base, never in a shared tree, and every planted name is invented and built in pieces, so this file holds no house path itself.
A check is a named line; the caller counts the lines (never the exit code alone)."""
import shutil
from pathlib import Path

BS = chr(92)
SCR = "Ryagram-" + "scratch"


def run(mab, check, out: Path, base: Path, label: str) -> None:
    """mab = tools/make_app_bundle; check(ok, what) = the caller's own check; out = a bundle the caller built; base = its scratch."""
    bpl = mab.build_path_lines(out)
    check(bpl == [], f"{label}: no shipped text file of ours names a house folder, a user folder or a session folder ({bpl[:3]})")
    cov = mab.sums_coverage(out)
    check(cov["uncovered"] == [] and cov["pin_ok"],
          f"{label}: every shipped file is in SHA256SUMS.txt or in BUNDLE-MANIFEST.json large_files, and the sums file ENDS with the line naming"
          f" where the rest is pinned ({cov['uncovered'][:3]}, pin line {cov['pin_ok']})")

    # the planted faults, on a copy in the caller's own scratch
    cp = base / ("bp-copy-" + label.lower().replace(" ", "-"))
    if cp.exists():
        shutil.rmtree(cp)
    shutil.copytree(out, cp)
    doc = cp / "docs" / "bp-note.md"
    doc.parent.mkdir(exist_ok=True)
    planted = "D:/" + SCR + "/INVENTED/out.json"
    doc.write_text("A note.\nThe film came from " + planted + " last night.\n", encoding="utf-8")
    got = mab.build_path_lines(cp)
    check(got == ["docs/bp-note.md line 2: a house folder (Ryagram-scratch, -logs or -tools)"] and not any(planted in g or "INVENTED" in g for g in got),
          f"MUST-FAIL {label}: a house folder planted on line 2 of a copied text file is named by FILE AND LINE, and the line itself is never printed ({got})")
    doc.write_text("Saved to C:" + BS + "Users" + BS + "Inventedperson" + BS + "Videos.\n", encoding="utf-8")
    got = mab.build_path_lines(cp)
    check(got == ["docs/bp-note.md line 1: a user folder"], f"MUST-FAIL {label}: ANY user folder is named, not only the house's ({got})")
    doc.write_text("Saved to c:" + BS + "users" + BS + "inventedlower" + BS + "Videos and C:/USERS/INVENTEDUPPER/x.\n", encoding="utf-8")
    got = mab.build_path_lines(cp)
    check(got == ["docs/bp-note.md line 1: a user folder"], f"MUST-FAIL {label}: a user folder in lower or upper case is named too (Windows paths ignore case) ({got})")
    doc.write_text("See https://api.example.invalid/v1/users/profile and http://example.invalid/USERS/inventedweb for the API; open for users/admins.\n", encoding="utf-8")
    got = mab.build_path_lines(cp)
    check(got == [], f"{label}: a web address with a /users/ path, and prose like 'for users/admins', is not a build path (CC1 12:27, RENDERER 12:38) ({got})")
    for _line, _want in (("https://api.example.invalid/v1/users/profile", 0), ("/Users/inventedmac/x", 1), ("c:/users/inventedlower/x", 1),
                         ("p = \"/Users/inventedq/x\"", 1), ("Users/inventedrel/x", 1), ("a/users/inventedmid/x", 0),
                         ("open for users/inventedadmins and more", 0), ("p = \"/users/inventedlowq/x\"", 0)):
        _n = len(mab.INTERNAL_PATH.findall(_line))
        check(_n == _want, f"{label}: the rewrite matches {_line!r} {_want} time(s), a user folder only where a path starts (got {_n})")
    doc.write_text("Pick a file such as C:" + BS + "Users" + BS + "someone" + BS + "clip.mp4 or /Users/you/Movies.\n", encoding="utf-8")
    got = mab.build_path_lines(cp)
    check(got == [], f"{label}: an invented example name (someone, you) in help text is not a build path ({got})")
    doc.write_text("Results went to E:/WORKER/out last night.\n", encoding="utf-8")
    got = mab.build_path_lines(cp)
    check(got == ["docs/bp-note.md line 1: a session folder"], f"MUST-FAIL {label}: a session folder name used as a folder is named ({got})")
    doc.unlink()
    sums = cp / "SHA256SUMS.txt"
    lines = sums.read_text(encoding="utf-8").splitlines(keepends=True)
    victim = next(ln for ln in lines if ln[66:].strip().startswith("tools/"))
    sums.write_text("".join(ln for ln in lines if ln is not victim), encoding="utf-8", newline="")
    cov = mab.sums_coverage(cp)
    check(cov["uncovered"] == [victim[66:].strip()], f"MUST-FAIL {label}: a shipped file whose sums line is missing is named ({cov['uncovered']})")
    sums.write_text("".join(lines[:-1]), encoding="utf-8", newline="")
    cov = mab.sums_coverage(cp)
    check(not cov["pin_ok"], f"MUST-FAIL {label}: a sums file without its last 'Not listed above' line is refused")
    shutil.rmtree(cp)
