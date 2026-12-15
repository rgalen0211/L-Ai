"""AUTOPILOT 12-13: a SERIES Short request (CONNECT's set_series_short_request, L-Ai connect-series-shorts-1213 at 3e3c1969) in the desktop app. Invented names, a made-up library file and a FAKE engine
(no speech model, no film, no network, no browser).

    A  the series part is read by CONNECT's rules (SeriesRequest in connect-core/types.ts): good shapes pass, bad ones are said in words
    B  the request list: a series request is shown as a Short, and its phrase slot is never taken as words to look for
    C  the word-counter command line: every option is --flag=value, a narration line keeps the title card on, plan vs build options
    D  Plan reads "series" FIRST: a word counter runs word-counter --plan-only (never draft-request); the other templates, an engine with no word counter
       and a computer with no library are refused in words, before anything runs or is reported
    E  a plan's result: found / shown in words, reported as counts only, hits_confirmed not sent before done
    F  the card's switches (title card, hook caption, signature pick): the door's closed body, the narration lock, Build uses them
    G  Build: the Short in the films folder, done reported with hits_confirmed false (true only when every hit is ticked heard); a film outside the films folder is a failed build
    H  report_run: hits_confirmed is a real yes or no only; a plain compilation's report carries no hits_confirmed
    I  the container (AUTOPILOT 12-14, CONNECT's word_counter.container at b8dea68b): read by CONNECT's rules; passed as --container; with none, Plan shows the engine's list (hits and
       seconds) and makes nothing; the person picks a listed one on the card, Plan again uses it, Build uses it; a pick changed after the plan says press Plan again
    J  speed run and context tail (AUTOPILOT 12-14, engine 9013ac48, the fields posted to CONNECT 19:00): speedrun:60 (one politician, no dates, never with the context tail, the title
       holds 'under a minute'), offered on the card for an open request; context_tail (yes or no, off by default, suggested for a generic phrase), passed as --context-tail, Build
       refuses a tail changed after the plan; an engine without them is refused in words; dates stop at 2099 (CC1 12-14 LOW)
    py -I -B tests/test_app_series_requests.py          (exit 0 = every check passed)"""
from __future__ import annotations

import io
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import desktop_maker as D  # noqa: E402
import ryagram_requests as RR  # noqa: E402

RR._nap = lambda s: None
FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  <- " + str(detail)[:300].encode("ascii", "backslashreplace").decode()))
    if not ok:
        FAILS.append(name)


PID = "11111111-2222-3333-4444-555555555555"
SHA = "ab" * 32
WC_PHRASE = {"template": "word-counter", "title_card": False, "hook_caption": False,
             "word_counter": {"politician": ["Alpha Person"], "container": "year:2019", "phrase": "big deal", "signature": False}}
WC_SIG = {"template": "word-counter", "title_card": False, "hook_caption": True,
          "word_counter": {"politician": ["Alpha Person"], "signature": True}}          # no container: open (the app lists what the library supports)
WC_SIG_BOX = {**WC_SIG, "hook": "Their favourite words at rallies", "word_counter": {"politician": ["Alpha Person"], "signature": True, "container": "events:rallies"}}
COOKING = {"template": "cooking", "topic": "Honey garlic bowls", "title_card": False, "title_look": "cooking", "hook_caption": False}


def req_with(series, phrase="big deal"):
    return {"schema": "ryagram.compilation-request/0", "phrase": phrase, "search": "every", "folders": [], "song": False, "clean_cuts": False, "rules": [], "texts": [], "note": "", "series": series}


class FakeProc:
    def __init__(self, rc, out=""):
        self.returncode, self.stdout, self.stderr = rc, io.StringIO(out), io.StringIO("")

    def poll(self):
        return self.returncode

    def kill(self):
        self.returncode = -9


def arg(cmd, flag):
    return next((c[len(flag) + 1:] for c in cmd if c.startswith(flag + "=")), None)


class Engine:
    """The fake engine: answers word-counter the way the real one prints (ryagram/local/__main__.py, AUTOPILOT autopilot-shorts-creator-1212)."""

    def __init__(self):
        self.cmds, self.heard, self.film_dir_override, self.found = [], None, None, 12

    def __call__(self, cmd, **kw):
        self.cmds.append(list(cmd))
        if "word-counter" not in cmd:
            raise AssertionError("a series request ran something other than word-counter: " + " ".join(cmd[:4]))
        lines = []
        if arg(cmd, "--container") == "speedrun:60" and "--context-tail" in cmd:
            return FakeProc(1, "Not made: A speed run is cut tight: leave the context tail off.\n")
        if "--signature" in cmd:
            lines += ["Alpha Person's signature phrases in 5 recording(s):", '  1. "never ever": 20 times in 5 recordings (3.1 per 10,000 words; other speakers 0.2)',
                      '  2. "big deal": 9 times in 4 recordings (1.4 per 10,000 words; other speakers 0.3)']
        if arg(cmd, "--container") is None and not (arg(cmd, "--from") and arg(cmd, "--to") and "--signature" not in cmd):
            lines += ["Containers for 'big deal' (tightest first; pick one with --container SPEC):",
                      f"  {'year:2017':<32} {12:>3} hit(s) in 4 recording(s), about 32 s, enough: \"Every 'big deal' in Person's 2017 speeches\"",
                      f"  {'events:rallies':<32} {14:>3} hit(s) in 5 recording(s), about 35 s, enough: \"Every 'big deal' in Person's rallies\"",
                      f"  {'year:2019':<32} {1:>3} hit(s) in 1 recording(s), about 7 s, too few for a Short: \"Every 'big deal' in Person's 2019 speeches\"",
                      f"  {'term:trump-1':<32} {3:>3} hit(s) in 1 recording(s), about 9 s, too few for a Short: \"a term the rules do not give this person\"",
                      "Nothing was made: choose a container."]
            return FakeProc(0, "\n".join(lines) + "\n")
        if "--signature" in cmd and arg(cmd, "--pick") == "1" and "--context-tail" not in cmd and arg(cmd, "--container") != "speedrun:60":
            lines.append("note: 'never ever' is a generic phrase: tick context tail so each clip runs on to the end of its sentence (at most 6 s) and the viewer hears what was said.")
        lines += [f"Alpha Person: 'big deal' {self.found} time(s) in 5 recording(s)", f"about 30 s, {min(self.found, 10)} of {self.found} clips shown"]
        if "--plan-only" in cmd:
            return FakeProc(0, "\n".join(lines) + "\n")
        films = Path(self.film_dir_override or arg(cmd, "--films-dir"))
        films.mkdir(parents=True, exist_ok=True)
        film = films / "Every 'big deal' - Alpha Person.mp4"
        film.write_bytes(b"film")
        film.with_suffix(".short.json").write_text(json.dumps({"hits": [{"n": i + 1, "heard": self.heard} for i in range(self.found)]}), encoding="utf-8")
        lines.append(f"made {film} (30 s); hit list: {films / 'x - hit list' / 'hits.html'}. Play and tick every clip before sharing.")
        return FakeProc(0, "\n".join(lines) + "\n")


class SignIn:
    def __init__(self, series):
        self.calls, self._n, self.series = [], 0, series

    def status(self):
        return {"state": "signed_in"}

    def api(self, method, route, body):
        if route == RR.ROUTE:
            return 200, {"requests": [{"project_id": PID, "title": "Shorts", "request": req_with(self.series, "Signature phrases" if self.series.get("word_counter", {}).get("signature") else "big deal"),
                                       "sha256": SHA, "updated_at": "2026-12-13T10:00:00Z"}]}
        self.calls.append((method, route, json.loads(json.dumps(body))))
        self._n += 1
        return 200, {"run_id": self._n}


HELP = "usage: ryagram.local draft-request [--report-file R] [--project P] [--preview] [--request-sha256 HEX]\nusage: ryagram-local word-counter [-h] --library LIBRARY --politician\n  --politician SPEAKER[|SHOWN NAME[|PARTY]]\n"      # the real argparse shape (checked against the engine 12-13)
HELP_NEW = HELP + ("                                  [--context-tail | --no-context-tail]\n  --container CONTAINER\n                        what unifies the clips: year:2017, term:trump-1, campaign:trump-2020, events:weekly-address,\n"
                   "                        events:rallies/2020, or speedrun:60 (a speed run: the fastest clean hits)\n  --context-tail, --no-context-tail\n")      # engine 9013ac48's shape


def make(tmp, series, *, help_text=HELP, library=True):
    si = SignIn(series)
    airq = RR.AiRequests(si, clock=lambda: 1e9)
    airq.status(force=True)
    lib = Path(tmp) / ("library" if library else "no-library") / "library.db"
    if library:
        lib.parent.mkdir(parents=True, exist_ok=True)
        lib.write_bytes(b"made-up index")
    eng = Engine()
    run = RR.RequestRunner(airq, si, RR.FolderMap(Path(tmp) / "request-folders.json"), engine_dir=tmp, work_dir=Path(tmp) / "work", out_dir=Path(tmp) / "films", popen=eng,
                           kill=lambda p: p.kill(), poll_s=0.01, probe=lambda: (0, help_text), state_file=Path(tmp) / "open.json", page_grace_s=1e6, reap_s=0.02,
                           today=lambda: "2026-12-13", library=lib)
    return si, run, eng


def refused(fn, *a):
    try:
        fn(*a)
    except (RR.RunRefused, D.Problem) as e:
        return str(e)
    return None


def reports(si):
    return [b for (_m, r, b) in si.calls if r == RR.REPORT_ROUTE]


# ---- A
check("A1 a word counter with a typed phrase is read", RR.series_problem(WC_PHRASE) is None, RR.series_problem(WC_PHRASE))
check("A2 a word counter with signature phrases is read", RR.series_problem(WC_SIG) is None, RR.series_problem(WC_SIG))
check("A3 a cooking request (topic, title look) is read", RR.series_problem(COOKING) is None, RR.series_problem(COOKING))
check("A4 an AMV request is read", RR.series_problem({"template": "amv", "title_card": False, "hook_caption": False, "amv": {"music_folder": "Songs", "cut_to_beat": True}}) is None)
wc = lambda **w: {**WC_PHRASE, "word_counter": {**WC_PHRASE["word_counter"], **w}}  # noqa: E731
BAD = {
    "A5 phrase AND signature": wc(signature=True),
    "A6 neither phrase nor signature": {**WC_PHRASE, "word_counter": {"politician": ["Alpha Person"], "signature": False}},
    "A7 signature for two politicians": {**WC_SIG, "word_counter": {"politician": ["Alpha Person", "Beta Person"], "signature": True}},
    "A8 a date that is not a year, month or day": wc(date_from="last year"),
    "A9 a range that ends before it starts": wc(date_from="2021", date_to="2020-12"),
    "A10 a politician with an option separator": wc(politician=["Alpha|Beta"]),
    "A11 a phrase that is a path": wc(phrase="C:\\Users\\x.mp4"),
    "A12 a phrase that starts like an option": wc(phrase="--library=x"),
    "A13 seven politicians": wc(politician=[f"P{i}" for i in range(7)], phrase="hi"),
    "A14 a politician named twice": wc(politician=["Alpha Person", "alpha person"]),
    "A15 an unknown template": {**WC_PHRASE, "template": "western"},
    "A16 an unknown title look": {**COOKING, "title_look": "western"},
    "A17 a hook over 90 letters": {**COOKING, "hook": "x" * 91},
    "A18 title_card that is not yes or no": {**COOKING, "title_card": "yes"},
    "A19 a narration line that is a link": wc(add_narration="see https://example.com"),
    "A20 a word counter with no word_counter part": {"template": "word-counter", "title_card": False, "hook_caption": False},
}
for name, s in BAD.items():
    why = RR.series_problem(s)
    check(name + " is said in words", isinstance(why, str) and why.endswith("."), why)
check("A21 hook of exactly 90 letters is read", RR.series_problem({**COOKING, "hook": "x" * 90}) is None)

# ---- B
c = RR._clean({"project_id": PID, "title": "t", "sha256": SHA, "request": req_with(WC_SIG, "Signature phrases")})
check("B1 the list shows a series request as a Short", c and c.get("series", {}).get("name") == "word counter" and c["series"]["signature"] is True, c)
check("B2 the card names the politicians and no phrase for signature", c["series"].get("politicians") == ["Alpha Person"] and c["series"].get("phrase") == "", c)
c2 = RR._clean({"project_id": PID, "title": "t", "sha256": SHA, "request": req_with({**WC_PHRASE, "template": "nope"})})
check("B3 an unreadable series part is shown with its reason", c2["series"].get("problem"), c2)
c3 = RR._clean({"project_id": PID, "title": "t", "sha256": SHA, "request": {k: v for k, v in req_with(WC_PHRASE).items() if k != "series"} | {"folders": ["A"]}})
check("B4 a plain compilation has no series part", "series" not in c3, c3)

# ---- C
cmd = RR.word_counter_command("py", "lib.db", WC_PHRASE, title_card=False, hook_caption=False, plan_only=True)
check("C1 plan command: word-counter --plan-only, values as --flag=value", cmd[3] == "word-counter" and "--plan-only" in cmd and "--phrase=big deal" in cmd and "--container=year:2019" in cmd and arg(cmd, "--from") is None
      and "--politician=Alpha Person" in cmd and "--no-title-card" in cmd and "--no-hook-caption" in cmd and not any(c.startswith("--films-dir") for c in cmd), cmd)
check("C2 every option carries its value with '='", all(c.startswith("--") and ("=" in c or c in ("--plan-only", "--signature", "--title-card", "--no-title-card", "--hook-caption", "--no-hook-caption")) for c in cmd[4:]), cmd)
cmd = RR.word_counter_command("py", "lib.db", wc(add_narration="Here we go"), title_card=False, hook_caption=False, plan_only=False, films_dir="F", work_dir="W")
check("C3 a narration line turns the title card on", "--title-card" in cmd and "--add-narration=Here we go" in cmd and "--films-dir=F" in cmd and "--work-dir=W" in cmd and "--plan-only" not in cmd, cmd)
cmd = RR.word_counter_command("py", "lib.db", WC_SIG_BOX, title_card=False, hook_caption=True, pick=2, plan_only=True)
check("C4 signature passes --signature and the pick", "--signature" in cmd and "--pick=2" in cmd and not any(c.startswith("--phrase") for c in cmd) and "--hook=Their favourite words at rallies" in cmd and "--hook-caption" in cmd, cmd)

# ---- D, E, G (a typed phrase)
with tempfile.TemporaryDirectory(dir=str(Path(__file__).resolve().parent.parent.parent / "tmp") if (Path(__file__).resolve().parent.parent.parent / "tmp").is_dir() else None) as tmp:
    si, run, eng = make(tmp, WC_PHRASE)
    got = run.plan(PID)
    run.join()
    check("D1 Plan starts for a word counter", got.get("started") is True, got)
    check("D2 Plan ran word-counter --plan-only and never draft-request", len(eng.cmds) == 1 and "word-counter" in eng.cmds[0] and "--plan-only" in eng.cmds[0] and "draft-request" not in eng.cmds[0], eng.cmds)
    check("D3 the library given is the computer's library index", arg(eng.cmds[0], "--library") == str(Path(tmp) / "library" / "library.db"), eng.cmds)
    st = run.status()
    check("E1 the plan is ready to build", st.get("state") == "drafted" and st.get("series") is True, st)
    check("E2 found in words", st.get("found", {}).get("words", "").startswith("Found 12 times in 5 recordings.") and "10 of them" in st["found"]["words"], st.get("found"))
    rs = reports(si)
    check("E3 reported: planning then matching with counts only", [r["state"] for r in rs] == ["planning", "matching"] and rs[1].get("matches") == 12 and rs[1].get("clips") == 10, rs)
    check("E4 no hits_confirmed before done", all("hits_confirmed" not in r for r in rs), rs)
    check("E5 every report key is one the route takes", all(set(r) <= set(RR.REPORT_KEYS) for r in rs), rs)
    # F: switches
    v = run.series_view(PID)
    check("F1 the card shows both switches off by default", v.get("available") and v["title_card"] is False and v["hook_caption"] is False and v.get("runs_here") is True, v)
    D.STATE["runner"] = run
    v = D.request_series({"project_id": PID, "title_card": True})
    check("F2 the door turns the title card on", v["title_card"] is True, v)
    v = D.request_series({"project_id": PID, "hook_caption": True})
    check("F3 the door turns the hook caption on", v["hook_caption"] is True, v)
    for name, body in (("two keys", {"project_id": PID, "title_card": True, "hook_caption": True}), ("an unknown key", {"project_id": PID, "look": "sunny"}),
                       ("not yes or no", {"project_id": PID, "title_card": "on"}), ("a bad project", {"project_id": "x", "title_card": True}),
                       ("a pick for a typed phrase", {"project_id": PID, "pick": 2})):
        check("F4 the door refuses " + name, refused(D.request_series, body) is not None)
    rs_view = D.request_run_status(PID)
    check("F5 the card's question carries the series view", rs_view.get("series", {}).get("title_card") is True and rs_view.get("auto", {}).get("available") is False, rs_view.get("series"))
    # G: build
    got = run.build(PID)
    run.join()
    b = eng.cmds[-1]
    check("G1 Build ran word-counter with the card's switches into the films folder", "--plan-only" not in b and "--title-card" in b and "--hook-caption" in b and arg(b, "--films-dir") == str(Path(tmp) / "films"), b)
    st = run.status()
    check("G2 the Short is built and its share is shut", st.get("state") == "built" and st.get("film") == "Every 'big deal' - Alpha Person.mp4" and st.get("hits_confirmed") is False, st)
    rs = reports(si)
    check("G3 done carries hits_confirmed false", rs[-1]["state"] == "done" and rs[-1].get("hits_confirmed") is False and rs[-1].get("film_seconds") == 30.0, rs[-1])
    check("G4 nothing sent names a person, a phrase or a file", not any(isinstance(x, str) and ("Alpha" in x or "big deal" in x or ".mp4" in x) for r in rs for x in r.values()), rs)

    # every hit ticked heard: true
    si, run, eng = make(tmp, WC_PHRASE)
    eng.heard = True
    run.plan(PID)
    run.join()
    run.build(PID)
    run.join()
    check("G5 every hit ticked heard: done carries hits_confirmed true", reports(si)[-1].get("hits_confirmed") is True and run.status().get("hits_confirmed") is True, reports(si)[-1])

    # a film the engine says it wrote outside the films folder
    si, run, eng = make(tmp, WC_PHRASE)
    eng.film_dir_override = str(Path(tmp) / "elsewhere")
    run.plan(PID)
    run.join()
    run.build(PID)
    run.join()
    check("G6 a film outside the films folder is a failed build", run.status().get("state") == "failed" and reports(si)[-1].get("error_code") == "build_failed", run.status())

    # nothing found
    si, run, eng = make(tmp, WC_PHRASE)
    eng.found = 0
    run.plan(PID)
    run.join()
    check("E6 no clips found: not_said, nothing to build", run.status().get("state") == "failed" and reports(si)[-1].get("error_code") == "not_said", run.status())

    # D: refusals before anything runs
    for name, series, kw in (("a cooking request", COOKING, {}), ("an engine with no word counter", WC_PHRASE, {"help_text": HELP.split("\n")[0]}),
                             ("a computer with no library", WC_PHRASE, {"library": False}), ("an unreadable series part", {**WC_PHRASE, "template": "western"}, {})):
        si, run, eng = make(tmp, series, **kw)
        why = refused(run.plan, PID)
        run.join()
        check("D4 Plan refuses " + name + " in words, runs and reports nothing", bool(why) and not eng.cmds and not reports(si), (why, eng.cmds, reports(si)))
    si, run, eng = make(tmp, COOKING)
    check("D5 the cooking refusal names the kind", "cooking Short" in (refused(run.plan, PID) or ""))

    # signature: suggestions, pick, pick changed after the plan
    si, run, eng = make(tmp, WC_SIG_BOX)
    run.plan(PID)
    run.join()
    v = run.series_view(PID)
    check("H1 the plan's signature phrases are on the card, the first picked", [g["phrase"] for g in v.get("suggestions", [])] == ["never ever", "big deal"] and v.get("pick") == 1 and "--pick=1" in eng.cmds[0], v)
    v = run.set_series_choice(PID, "pick", 2)
    check("H2 the person picks the second", v.get("pick") == 2)
    check("H3 Build after a new pick says press Plan again", refused(run.build, PID) == RR.SERIES_PICK_CHANGED)
    check("H4 a pick of 6 is refused", refused(run.set_series_choice, PID, "pick", 6) is not None)
    run.plan(PID)
    run.join()
    check("H5 Plan again uses the new pick", "--pick=2" in eng.cmds[-1], eng.cmds[-1])

    # narration keeps the title card on
    si, run, eng = make(tmp, wc(add_narration="Here we go"))
    check("F6 a narration line: the title card is on and stays on", run.series_view(PID)["title_card"] is True and run.series_view(PID)["title_locked"] is True
          and refused(run.set_series_choice, PID, "title_card", False) is not None)

    # ---- I the container (AUTOPILOT 12-14)
    trump = lambda **w: {"template": "word-counter", "title_card": False, "hook_caption": False, "word_counter": {"politician": ["Donald Trump"], "phrase": "never ever", "signature": False, **w}}  # noqa: E731
    GOOD = {"I1 a year": trump(container="year:2017"), "I2 Trump's first term": trump(container="term:trump-1"), "I3 a campaign": trump(container="campaign:trump-2020"),
            "I4 an event set": trump(container="events:troops"), "I5 an event set in one year": trump(container="events:rallies/2020"),
            "I6 a date range of one year, no container": trump(date_from="2017", date_to="2017"), "I7 a date range of 366 days": trump(date_from="2020-01-01", date_to="2020-12-31"),
            "I8 signature, a container and the footage dates": {**trump(container="year:2017", date_from="2016", date_to="2018"), "word_counter": {"politician": ["Donald Trump"], "signature": True, "container": "year:2017", "date_from": "2016", "date_to": "2018"}},
            "I9 no container at all (open)": trump(),
            "I10 a custom title with the container's words, any case": {**trump(container="term:trump-1"), "hook": "Never ever, all through his FIRST TERM"},
            "I11 a custom title with a date range's first day": {**trump(date_from="2017-03-06", date_to="2017-09"), "hook": "Never ever since Mar 6, 2017"}}
    for name, sr in GOOD.items():
        check(name + " is read", RR.series_problem(sr) is None, RR.series_problem(sr))
    BADC = {"I12 a container and dates without signature": trump(container="year:2017", date_from="2017"),
            "I13 a range over a year": trump(date_from="2017", date_to="2018-01"), "I14 half a range": trump(date_from="2017"),
            "I15 a custom title with no container": {**trump(), "hook": "Every never ever"}, "I16 a custom title without the container's words": {**trump(container="term:trump-1"), "hook": "Every never ever"},
            "I17 an unknown event set": trump(container="events:picnics"), "I18 another politician's term": trump(container="term:obama-1"),
            "I19 a term for two politicians": {**trump(container="term:trump-1"), "word_counter": {"politician": ["Donald Trump", "Joe Biden"], "phrase": "x", "signature": False, "container": "term:trump-1"}},
            "I20 a year before 1900": trump(container="year:1850"), "I21 a container over 40 letters": trump(container="events:" + "a" * 34),
            "I22 a container that starts like an option": trump(container="--films-dir=x"), "I23 a container that is not text": trump(container=2017)}
    for name, sr in BADC.items():
        why = RR.series_problem(sr)
        check(name + " is said in words", isinstance(why, str) and why.endswith("."), why)
    check("I24 the card says open vs named", RR.series_card(trump())["container_open"] is True and RR.series_card(trump(container="year:2017"))["container"] == "year:2017"
          and RR.series_card(trump(date_from="2017", date_to="2017"))["container_open"] is False, (RR.series_card(trump()), RR.series_card(trump(date_from="2017", date_to="2017"))))
    si, run, eng = make(tmp, WC_SIG)               # open: signature phrases, no container
    run.plan(PID)
    run.join()
    st = run.status()
    check("I25 Plan with no container: no --container, the list is shown, nothing to build", arg(eng.cmds[0], "--container") is None and st.get("state") == "choose"
          and st.get("words") == RR.SERIES_CHOOSE_CONTAINER, (eng.cmds[0], st))
    v = run.series_view(PID)
    check("I26 the card lists the containers the rules take, with hits and seconds, in the engine's order",
          [(o["spec"], o["hits"], o["seconds"], o["enough"]) for o in v.get("container_options", [])] == [("year:2017", 12, 32, True), ("events:rallies", 14, 35, True), ("year:2019", 1, 7, False)]
          and v.get("container_choice") is None, v.get("container_options"))
    check("I27 the signature phrases from that Plan are on the card too", [g["phrase"] for g in v.get("suggestions", [])] == ["never ever", "big deal"], v.get("suggestions"))
    rs = reports(si)
    check("I28 the run on Ryagram ends cancelled, with no counts and nothing from the library", [r["state"] for r in rs] == ["planning", "cancelled"] and all(set(r) <= set(RR.REPORT_KEYS) for r in rs)
          and not any(isinstance(x, str) and ("big deal" in x or "2017" in x or "rallies" in x) for r in rs for x in r.values()), rs)
    check("I29 Build is refused while no container is picked", refused(run.build, PID) is not None and len(eng.cmds) == 1, eng.cmds)
    for name, val in (("one with too few clips", "year:2019"), ("one the list did not give", "year:2018"), ("one the rules refuse", "term:trump-1"), ("not text", 2017)):
        check("I30 a pick of " + name + " is refused", refused(run.set_series_choice, PID, "container", val) is not None)
    D.STATE["runner"] = run
    v = D.request_series({"project_id": PID, "container": "year:2017"})
    check("I31 the door takes a listed container", v.get("container_choice") == "year:2017", v)
    check("I32 the door refuses a container with another key", refused(D.request_series, {"project_id": PID, "container": "year:2017", "pick": 1}) is not None)
    run.plan(PID)
    run.join()
    check("I33 Plan again passes the pick as --container and is ready to build", arg(eng.cmds[-1], "--container") == "year:2017" and run.status().get("state") == "drafted", (eng.cmds[-1], run.status()))
    run.build(PID)
    run.join()
    check("I34 Build passes the same --container and makes the Short", arg(eng.cmds[-1], "--container") == "year:2017" and "--plan-only" not in eng.cmds[-1] and run.status().get("state") == "built", (eng.cmds[-1], run.status()))
    si, run, eng = make(tmp, WC_SIG)
    run.plan(PID)
    run.join()
    run.set_series_choice(PID, "container", "year:2017")
    run.plan(PID)
    run.join()
    run._series_choice[PID]["container"] = "events:rallies"          # as if picked from an older list after this plan
    check("I35 a container changed after the plan: Build says press Plan again", refused(run.build, PID) == RR.SERIES_CONTAINER_CHANGED)
    si, run, eng = make(tmp, WC_PHRASE)
    check("I36 a request's own container cannot be overridden on the card", refused(run.set_series_choice, PID, "container", "year:2017") is not None)
    run.plan(PID)
    run.join()
    check("I37 a request's own container is passed as written", arg(eng.cmds[0], "--container") == "year:2019" and run.status().get("state") == "drafted", eng.cmds[0])

    # ---- J speed run and context tail (AUTOPILOT 12-14)
    check("J1 dates stop at 2099 (the engine's years): 2099 is read, 2100 is said in words",
          RR.series_problem(trump(date_from="2099", date_to="2099")) is None and all(isinstance(RR.series_problem(trump(date_from=d, date_to="2099-12")), str) for d in ("2100", "2100-01", "2100-01-01"))
          and RR.series_problem({**trump(), "word_counter": {"politician": ["Donald Trump"], "signature": True, "container": "year:2017", "date_from": "2099"}}) is None
          and isinstance(RR.series_problem({**trump(), "word_counter": {"politician": ["Donald Trump"], "signature": True, "container": "year:2017", "date_from": "2100"}}), str),
          RR.series_problem(trump(date_from="2100", date_to="2100")))
    sp = trump(container="speedrun:60")
    check("J2 a speed run is read; the card names it, not open", RR.series_problem(sp) is None and RR.series_card(sp)["container"] == "speedrun:60" and RR.series_card(sp)["container_open"] is False,
          (RR.series_problem(sp), RR.series_card(sp)))
    check("J3 a custom title that holds 'under a minute' is read", RR.series_problem({**sp, "hook": "How many times can he say it in UNDER A MINUTE?!"}) is None, RR.series_problem({**sp, "hook": "x in under a minute"}))
    BADS = {"J4 a speed run for two politicians": {**sp, "word_counter": {"politician": ["Donald Trump", "Joe Biden"], "phrase": "x", "signature": False, "container": "speedrun:60"}},
            "J5 a speed run with dates": trump(container="speedrun:60", date_from="2017", date_to="2017"),
            "J6 a speed run with signature and footage dates": {**sp, "word_counter": {"politician": ["Donald Trump"], "signature": True, "container": "speedrun:60", "date_from": "2017"}},
            "J7 a speed run with the context tail": trump(container="speedrun:60", context_tail=True),
            "J8 a speed run title without 'under a minute'": {**sp, "hook": "How many times can he say it?"},
            "J9 another time limit": trump(container="speedrun:30"), "J10 context_tail that is not yes or no": trump(container="year:2017", context_tail="yes")}
    for name, sr in BADS.items():
        why = RR.series_problem(sr)
        check(name + " is said in words", isinstance(why, str) and why.endswith("."), why)
    check("J11 the context tail with a container is read, and the card says it",
          RR.series_problem(trump(container="year:2017", context_tail=True)) is None and RR.series_card(trump(container="year:2017", context_tail=True))["context_tail"] is True
          and RR.series_card(trump(container="year:2017"))["context_tail"] is False)
    check("J12 the tail is suggested for a generic typed phrase only (the engine's rule)",
          [RR.series_card(trump(container="year:2017", phrase=p))["context_tail_suggested"] for p in ("make sure", "I promise", "we will", "big deal", "men and women")] == [True, True, True, False, False])
    cm = lambda sr, **k: RR.word_counter_command("py", "lib.db", sr, title_card=False, hook_caption=False, plan_only=True, **k)  # noqa: E731
    check("J13 the command: --container=speedrun:60; --context-tail from the request or the card; never with a speed run",
          "--container=speedrun:60" in cm(sp) and "--context-tail" not in cm(sp) and "--context-tail" in cm(trump(container="year:2017", context_tail=True))
          and "--context-tail" in cm(trump(container="year:2017"), context_tail=True) and "--context-tail" not in cm(trump(container="year:2017", context_tail=True), context_tail=False)
          and "--context-tail" not in cm(trump(), container="speedrun:60", context_tail=True), cm(sp))
    si, run, eng = make(tmp, {**WC_PHRASE, "word_counter": {**WC_PHRASE["word_counter"], "container": "speedrun:60"}})
    check("J14 an engine with no speed run: refused in words, nothing run", refused(run.plan, PID) == RR.SERIES_OLD_SPEED and eng.cmds == [], eng.cmds)
    si, run, eng = make(tmp, {**WC_PHRASE, "word_counter": {**WC_PHRASE["word_counter"], "context_tail": True}})
    check("J15 an engine with no context tail: refused in words, nothing run", refused(run.plan, PID) == RR.SERIES_OLD_TAIL and eng.cmds == [], eng.cmds)
    si, run, eng = make(tmp, {**WC_PHRASE, "word_counter": {**WC_PHRASE["word_counter"], "container": "speedrun:60"}}, help_text=HELP_NEW)
    v = run.series_view(PID)
    check("J16 a request's own speed run: the tail is locked off on the card, and cannot be ticked", v.get("speedrun") is True and v.get("context_tail") is False and v.get("context_tail_locked") is True
          and refused(run.set_series_choice, PID, "context_tail", True) == RR.SERIES_SPEED_TAIL, v)
    run.plan(PID)
    run.join()
    run.build(PID)
    run.join()
    check("J17 Plan and Build pass --container=speedrun:60 and no tail; the Short is made",
          [arg(c, "--container") for c in eng.cmds] == ["speedrun:60"] * 2 and not any("--context-tail" in c for c in eng.cmds) and run.status().get("state") == "built", (eng.cmds, run.status()))
    si, run, eng = make(tmp, WC_SIG, help_text=HELP_NEW)              # open, one politician
    v = run.series_view(PID)
    check("J18 an open request for one politician offers the speed run before any Plan, the tail off", v.get("speedrun_offer") is True and v.get("context_tail") is False
          and v.get("context_tail_label") == RR.CONTEXT_TAIL_LABEL, v)
    run.set_series_choice(PID, "context_tail", True)
    check("J19 with the tail ticked, a speed run pick is refused in words", (refused(run.set_series_choice, PID, "container", "speedrun:60") or "").startswith(RR.SERIES_SPEED_TAIL))
    run.set_series_choice(PID, "context_tail", False)
    v = run.set_series_choice(PID, "container", "speedrun:60")
    check("J20 the speed run is picked (never listed by the engine); the tail is locked off", v.get("container_choice") == "speedrun:60" and v.get("context_tail_locked") is True, v)
    run.plan(PID)
    run.join()
    check("J21 Plan passes the picked speed run and is ready to build", arg(eng.cmds[-1], "--container") == "speedrun:60" and run.status().get("state") == "drafted", (eng.cmds[-1], run.status()))
    si2, run2, eng2 = make(tmp, {**WC_SIG, "word_counter": {"politician": ["Alpha Person", "Beta Person"], "phrase": "big deal", "signature": False}}, help_text=HELP_NEW)
    check("J22 two politicians: no speed run offered, and a pick of it is refused", run2.series_view(PID).get("speedrun_offer") is False
          and refused(run2.set_series_choice, PID, "container", "speedrun:60") is not None)
    si, run, eng = make(tmp, WC_SIG_BOX, help_text=HELP_NEW)          # signature, events:rallies; the engine's note says 'never ever' is generic
    run.plan(PID)
    run.join()
    check("J23 the engine's note after Plan: the tail is suggested on the card (still off)", run.series_view(PID).get("context_tail_suggested") is True and run.series_view(PID).get("context_tail") is False,
          run.series_view(PID))
    D.STATE["runner"] = run
    v = D.request_series({"project_id": PID, "context_tail": True})
    check("J24 the door takes the tail as a real yes; text or another key with it is refused", v.get("context_tail") is True and refused(D.request_series, {"project_id": PID, "context_tail": "yes"}) is not None
          and refused(D.request_series, {"project_id": PID, "context_tail": True, "pick": 1}) is not None, v)
    check("J25 a tail changed after the plan: Build says press Plan again, nothing run", refused(run.build, PID) == RR.SERIES_TAIL_CHANGED and len(eng.cmds) == 1, eng.cmds)
    run.plan(PID)
    run.join()
    run.build(PID)
    run.join()
    check("J26 Plan again and Build both pass --context-tail; the Short is made", all("--context-tail" in c for c in eng.cmds[1:]) and len(eng.cmds) == 3 and run.status().get("state") == "built",
          (eng.cmds, run.status()))
    si, run, eng = make(tmp, WC_PHRASE, help_text=HELP_NEW)
    run.plan(PID)
    run.join()
    check("J27 no note from the engine, a phrase that is not generic: not suggested", run.series_view(PID).get("context_tail_suggested") is False and "--context-tail" not in eng.cmds[0], eng.cmds[0])

# ---- H report_run
class Cap:
    def __init__(self):
        self.sent = []

    def api(self, m, r, b):
        self.sent.append(b)
        return 200, {"run_id": 1}


base = {"project_id": PID, "request_sha256": SHA, "state": "done", "matches": 3}
cap = Cap()
check("H6 hits_confirmed true is sent", RR.report_run(cap, {**base, "hits_confirmed": True}) == "ok" and cap.sent[-1].get("hits_confirmed") is True)
check("H7 hits_confirmed that is not yes or no is never sent", RR.report_run(cap, {**base, "hits_confirmed": "yes"}) == "app_refused" and len(cap.sent) == 1)
rep = RR.RunReporter(cap, PID, SHA)
rep.step("planning")
rep.step("done", matches=3, clips=3, film_seconds=9.0)
check("H8 a plain compilation's reports carry no hits_confirmed", all("hits_confirmed" not in p for p in cap.sent[1:]), cap.sent)

print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED: " + ", ".join(FAILS))
sys.exit(1 if FAILS else 0)
