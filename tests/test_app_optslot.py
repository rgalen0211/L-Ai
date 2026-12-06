"""The desktop maker's door check and slot list honour an OPTIONAL recipe slot (ENGINE's `optional: true`, branch engine-optslot-1206 89ccb18a).
An optional slot may stay empty: the door check does not say it "has no file yet"; a required empty slot still does; if every slot is empty the first one is named (as the engine does);
the recipe list says which slots are optional. It reads ENGINE's real recipe and bind code from a Ryagram checkout and talks to nothing else: no film, no listening, no network.
Run:   RYAGRAM_ENGINE=<a Ryagram checkout that has `optional` in its recipe format> py -I -B tests/test_app_optslot.py       (exit 2 and a loud line when the engine is not given: nothing was proved)
Must-fail: tools/app_optslot_mutants.py.  Test text is invented: no real names, lines or songs."""
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))

engine = os.environ.get("RYAGRAM_ENGINE", "")
if not engine or not (Path(engine) / "ryagram" / "local" / "engine.py").is_file():
    print("NOT RUN: set RYAGRAM_ENGINE to a Ryagram checkout (with the optional-slot recipe format). Nothing was proved.")
    sys.exit(2)

import desktop_maker as D  # noqa: E402

ok = True


def check(cond, what):
    global ok
    print(("  ok   " if cond else "  FAIL ") + what)
    ok = ok and bool(cond)


tmp = Path(tempfile.mkdtemp(prefix="optslot-", dir=os.environ.get("TEMP") or None))
try:
    rec_dir = tmp / "recipes"
    rec_dir.mkdir()
    clip = tmp / "a.mp4"
    clip.write_bytes(b"\0" * 2048)                                   # an invented stand-in: the door check only names and sizes files; it never opens one for this check
    base = json.loads((Path(engine) / "recipes" / "every-time.json").read_text("utf-8"))
    base["slots"] = [{"id": "footage-1", "label": "Main footage", "accepts": "video", "multiple": True},
                     {"id": "footage-2", "label": "Extra footage", "accepts": "video", "multiple": True, "optional": True}]
    base["find"]["slots"] = ["footage-1", "footage-2"]
    (rec_dir / "opt.json").write_text(json.dumps(base), "utf-8")
    both = json.loads(json.dumps(base))
    both["slots"][0]["optional"] = True
    (rec_dir / "allopt.json").write_text(json.dumps(both), "utf-8")
    D.STATE["recipes"] = rec_dir
    D.STATE["work"] = tmp / "work"
    D.STATE["R"], D.STATE["E"] = D.load_engine(Path(engine))

    listing = D.list_recipes(rec_dir)
    slots = {s["id"]: s for r in listing if r["file"] == "opt.json" for s in r["slots"]}
    check(slots.get("footage-2", {}).get("optional") is True and slots.get("footage-1", {}).get("optional") is False, "the recipe list says which slots are optional")

    def missing(recipe, binds):
        r = D.precheck({"recipe": recipe, "binds": binds})
        return [p for p in r["problems"] if "has no file yet" in p]

    check(not missing("opt.json", {"footage-1": [str(clip)]}), "an optional slot left empty is not 'has no file yet'")
    m = missing("opt.json", {"footage-2": [str(clip)]})
    check(len(m) == 1 and "Main footage" in m[0], "a REQUIRED slot left empty still says it has no file yet, and names it")
    m = missing("opt.json", {})
    check(len(m) == 1 and "Main footage" in m[0], "nothing chosen at all: the required slot is named, the optional one is not")
    m = missing("allopt.json", {})
    check(len(m) == 1 and "Main footage" in m[0], "when EVERY slot is optional and none has a file, the first slot is named (as the engine does)")
    check(not missing("allopt.json", {"footage-2": [str(clip)]}), "when every slot is optional, one filled slot is enough")
finally:
    shutil.rmtree(tmp, ignore_errors=True)

src = (HERE.parent / "tools" / "desktop_maker.py").read_text("utf-8")
check("s.optional ? s.label + ' (optional)' : s.label" in src, "the page names an optional slot '(optional)'")
check("Nothing chosen: this one is skipped." in src and "Optional: you can leave this empty." in src, "the page says an empty optional slot is skipped, and that it may be left empty")

print("RESULT: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
