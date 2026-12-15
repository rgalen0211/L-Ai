"""SERIES SHORT AND AMV REQUESTS (migrations/20261213000100_series_requests.sql, NOT APPLIED ANYWHERE) on a local Postgres with every migration.
CONNECT 2026-12-13, rebased on AUTOPILOT's autopilot-shorts-creator-1212 at cbfa249b. The connector's side: tests/connect-series-short.test.mjs.
    <pgvenv>/Scripts/python -m unittest supabase/tests/test_series_requests_1213.py -v

What it proves, each with the opposite case beside it
  * a request with a series part is saved by the site's door (my_compilation_set) and the row the app reads holds it as sent; with the change undone the same request is
    refused as "a part Ryagram does not know: series" and nothing is written
  * a request WITHOUT a series part is judged exactly as before (the old checker, same words)
  * each template saves; a word counter is the one request that may carry no folders; a Short or an AMV with no folders is still refused
  * every rule the connector keeps is kept here too: the six looks, hook 1..90, a caption needs a hook, phrase XOR signature, signature for one politician, dates
    (year, month, day; real dates; not backwards), politicians named once and at most six, narration turns the card on, no topic/folders/look on a word counter,
    AMV has no card/look/hook/topic, the music folder differs from the clip folders, unknown parts refused at every level
  * a path, a link, a file name key or a pasted file inside the series part is refused, as everywhere else
  * the undo puts the old checker back under its own name and refuses while a saved request carries a series part; apply, undo, apply works
  * the new functions are closed to every API role; the file ends with gate_apply
"""
import json
import sys
import unittest
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_2b_credits as credits  # noqa: E402
import test_compilations_for_everyone as comp  # noqa: E402

OTHER = core.OTHER
MIG = core.ROOT / "migrations" / "20261213000100_series_requests.sql"
RB = core.ROOT / "rollbacks" / "20261213000100_series_requests_rollback.sql"
REQ = comp.REQ
OLD = core.ROOT / "migrations" / "20261127000300_compilations_for_everyone.sql"
setUpModule = comp.setUpModule
SERIES_PHRASE = "The first flight"


def short(**series):
    s = {"template": "history", "topic": SERIES_PHRASE, "title_card": False, "hook_caption": False}
    s.update(series)
    return {"schema": "ryagram.compilation-request/0", "phrase": SERIES_PHRASE, "search": "every", "folders": ["History clips"], "song": False, "clean_cuts": False,
            "rules": [], "texts": [], "note": "", "series": s}


def counter(wc=None, folders=None, **series):
    w = {"politician": ["Biden"], "phrase": "here's the deal", "signature": False}
    w.update(wc or {})
    s = {"template": "word-counter", "title_card": False, "hook_caption": False, "word_counter": w}
    s.update(series)
    return {"schema": "ryagram.compilation-request/0", "phrase": "here's the deal", "search": "every", "folders": [] if folders is None else folders, "song": False,
            "clean_cuts": False, "rules": [], "texts": [], "note": "", "series": s}


def amv(am=None, folders=None, **series):
    a = {"music_folder": "My songs", "cut_to_beat": True}
    a.update(am or {})
    s = {"template": "amv", "title_card": False, "hook_caption": False, "amv": a}
    s.update(series)
    return {"schema": "ryagram.compilation-request/0", "phrase": "A music video from my own clips", "search": "every", "folders": folders or ["Episode clips"], "song": False,
            "clean_cuts": False, "rules": [], "texts": [], "note": "", "series": s}


class SeriesRequests(unittest.TestCase):
    tearDown = credits.Ledger.tearDown
    admin = credits.Ledger.admin
    setUp = comp.Compilations.setUp
    d = comp.Compilations.d
    switch_on = comp.Compilations.switch_on
    project = comp.Compilations.project
    put = comp.Compilations.put
    refused = comp.Compilations.refused

    def problem(self, req):
        return self.admin("select ryagram_private.compilation_request_problem(%s::jsonb)", json.dumps(req))

    def saved(self, pid):
        return self.admin("select request from compilation_requests where project_id = %s", pid)

    def run_file(self, path):
        self.d().execute(path.read_text(encoding="utf-8"))

    def text(self):
        return self.admin("select replace(pg_get_functiondef('ryagram_private.compilation_request_problem(jsonb)'::regprocedure), chr(13), '')")

    def has_base(self):
        return "SERIES REQUESTS (20261213000100)" in self.text()

    # ------------------------------------------------------------------ saving
    def test_a_series_request_is_saved_from_the_site_and_refused_again_after_the_undo(self):
        self.switch_on(OTHER)
        pid = self.project()
        self.assertTrue(self.has_base(), "the migration is in the applied set")
        for req in (short(), short(template="cooking", title_card=True, title_look="cooking", hook="Dinner in twenty minutes", hook_caption=True), counter(), amv()):
            self.assertRegex(self.put(pid, req), r"^[0-9a-f]{64}$", req)
            self.assertEqual(self.saved(pid), req, "the row the app reads holds the request as sent")
        self.d().execute("delete from compilation_requests")        # the undo refuses while a series request is saved (its own test below)
        self.run_file(RB)
        self.assertFalse(self.has_base())
        self.refused(self.put, pid, short(), code="22023")
        self.assertEqual(self.problem(short()), "That compilation request has a part Ryagram does not know: series.")
        self.assertIsNone(self.saved(pid), "nothing was written by the refused save")
        self.run_file(MIG)
        self.assertRegex(self.put(pid, short()), r"^[0-9a-f]{64}$", "forward again")

    def test_a_request_without_a_series_part_is_judged_exactly_as_before(self):
        cases = {
            None: [REQ, dict(REQ, song=True), dict(REQ, mode="song")],
            "That compilation request is not valid.": [dict(REQ, schema="x"), dict(REQ, song="yes")],
            "That compilation request has a part Ryagram does not know: colour.": [dict(REQ, colour="red")],
            "A compilation request holds folder names and a phrase only, never a file, a path or a link.": [dict(REQ, phrase="from C:/Users/x/a.mp4"), dict(REQ, file="a.mp3")],
            "Name 1 to 8 folders.": [dict(REQ, folders=[])],
            "Give the words to look for, at most 200 characters.": [dict(REQ, phrase="")],
        }
        for words, reqs in cases.items():
            for req in reqs:
                with self.subTest(req=req):
                    self.assertEqual(self.problem(req), words)

    def test_only_a_word_counter_may_have_no_folders(self):
        self.assertIsNone(self.problem(counter()))
        self.assertIsNone(self.problem(counter(folders=[])))
        self.assertEqual(self.problem(counter(folders=["Speeches"])), "A word counter has no topic, no title look and no folders: it uses the person's library.")
        self.assertEqual(self.problem(short() | {"folders": []}), "Name 1 to 8 folders.")
        self.assertEqual(self.problem(amv(folders=["x"]) | {"folders": []}), "Name 1 to 8 folders.")
        self.assertEqual(self.problem(dict(REQ, folders=[])), "Name 1 to 8 folders.", "a plain request still needs its folders")
        pid = self.project()
        self.switch_on(OTHER)
        self.assertRegex(self.put(pid, counter()), r"^[0-9a-f]{64}$")
        self.assertEqual(self.saved(pid)["folders"], [], "the stand-in name used for the old rule is never saved")

    # ------------------------------------------------------------------ the rules
    def test_the_template_the_switches_and_the_looks(self):
        for bad in ("sitcom", "", "Cooking", None, 7):
            self.assertEqual(self.problem(short(template=bad)), "Pick cooking, history, history-counter, word-counter or amv.", bad)
        for look in ("sunny", "history", "cooking", "counter", "science", "plain"):
            self.assertIsNone(self.problem(short(title_card=True, title_look=look)), look)
            self.assertIsNone(self.problem(short(title_card=False, title_look=look)), look)
        for look in ("western", "ticker", "blueprint", "show", "Sunny", "", None, 3):
            self.assertEqual(self.problem(short(title_look=look)), "A title look is sunny, history, cooking, counter, science or plain.", look)
        for key in ("title_card", "hook_caption"):
            for bad in ("yes", 1, None):
                self.assertEqual(self.problem(short(**{key: bad})), "The title card and the hook caption are each on or off.", (key, bad))
            r = short()
            del r["series"][key]
            self.assertEqual(self.problem(r), "The title card and the hook caption are each on or off.", key)
        self.assertEqual(self.problem(short(colour="red")), "The series part has a part Ryagram does not know: colour.")
        for bad in ("x", 3, [], None):
            self.assertEqual(self.problem(dict(short(), series=bad)), "The series part of the request is not valid.", bad)

    def test_topic_hook_and_caption(self):
        self.assertEqual(self.problem(short(topic="")), "The topic is 1 to 200 characters.")
        self.assertEqual(self.problem(short(topic="x" * 201)), "The topic is 1 to 200 characters.")
        r = short()
        del r["series"]["topic"]
        self.assertEqual(self.problem(r), "Give the topic: what the Short is about.")
        self.assertIsNone(self.problem(short(hook="a" * 90)))
        self.assertEqual(self.problem(short(hook="a" * 91)), "The hook is 1 to 90 characters.")
        self.assertEqual(self.problem(short(hook="  ")), "The hook is 1 to 90 characters.")
        self.assertEqual(self.problem(short(hook_caption=True)), "A hook caption shows the hook: give the hook line too.")
        self.assertIsNone(self.problem(short(hook_caption=True, hook="Twelve seconds")))

    def test_a_word_counter(self):
        self.assertIsNone(self.problem(counter(wc={"politician": ["Biden", "Trump", "Sanders"], "container": "year:2021"}, hook="Every time in 2021", hook_caption=True)))
        sig = counter()
        del sig["series"]["word_counter"]["phrase"]
        sig["series"]["word_counter"]["signature"] = True
        self.assertIsNone(self.problem(sig))
        sig["series"]["word_counter"]["politician"] = ["Biden", "Trump"]
        self.assertEqual(self.problem(sig), "Signature phrases are found for one politician at a time.")
        both = counter(wc={"signature": True})
        self.assertEqual(self.problem(both), "Give either a phrase to count or signature true, not both and not neither.")
        neither = counter()
        del neither["series"]["word_counter"]["phrase"]
        self.assertEqual(self.problem(neither), "Give either a phrase to count or signature true, not both and not neither.")
        self.assertEqual(self.problem(counter(wc={"phrase": "x" * 101})), "The phrase is 1 to 100 characters.")
        self.assertEqual(self.problem(counter(wc={"signature": "yes"})), "Signature is true or false.")
        for bad in ([], ["A", "B", "C", "D", "E", "F", "G"], "Biden", None):
            self.assertEqual(self.problem(counter(wc={"politician": bad})), "Name 1 to 6 politicians.", bad)
        self.assertEqual(self.problem(counter(wc={"politician": ["  "]})), "A politician is named in 1 to 80 characters.")
        self.assertEqual(self.problem(counter(wc={"politician": ["x" * 81]})), "A politician is named in 1 to 80 characters.")
        self.assertEqual(self.problem(counter(wc={"politician": ["Jane Doe", "jane doe "]})), "Each politician is named once.")
        for key in ("party", "opponent", "extra_speakers", "narration", "find_signature_phrases"):
            self.assertEqual(self.problem(counter(wc={key: "x"})), f"The word counter has a part Ryagram does not know: {key}.", key)
        self.assertEqual(self.problem(counter(topic="x")), "A word counter has no topic, no title look and no folders: it uses the person's library.")
        self.assertEqual(self.problem(counter(title_look="counter")), "A word counter has no topic, no title look and no folders: it uses the person's library.")
        self.assertEqual(self.problem(short(word_counter={"politician": ["Biden"], "phrase": "x", "signature": False})), "Word counter fields go with the word counter only.")
        nowc = counter()
        del nowc["series"]["word_counter"]
        self.assertEqual(self.problem(nowc), "A word counter needs its politician and a phrase.")

    def test_the_dates(self):
        ok = [("2021", "2021"), ("2021-03", "2021-03"), ("2021-03-06", "2021-03-06"), ("2016-02-29", "2016-02-29"), ("2020", "2021-01-01"), ("2021-03", "2021-03-31"),
              ("2021-03-20", "2021-03"), ("2021-06-15", "2021"), ("1900", "1900"), ("2099", "2099"), ("2099-12-31", "2099-12-31")]
        for lo, hi in ok:
            self.assertIsNone(self.problem(counter(wc={"date_from": lo, "date_to": hi})), (lo, hi))
        msg = "A date is a year (2021), a month (2021-03) or a day (2021-03-06), between 1900 and 2099."
        for bad in ("2021-3", "03/06/2021", "last year", "2021-13", "2021-00", "2021-02-30", "2015-02-29", "1899", "2100", "2100-01-01", "2101", "2021-03-06T10", "", 2021, None, "2021-04-31"):
            self.assertEqual(self.problem(counter(wc={"date_from": bad, "date_to": "2021"})), msg, ("from", bad))
            self.assertEqual(self.problem(counter(wc={"date_from": "2021", "date_to": bad})), msg, ("to", bad))
        for lo, hi in (("2022", "2021"), ("2021-04", "2021-03"), ("2021-03-07", "2021-03-06"), ("2021-04", "2021-03-31")):
            self.assertEqual(self.problem(counter(wc={"date_from": lo, "date_to": hi})), "The date range ends before it starts.", (lo, hi))

    def test_a_date_range_is_a_container_only_up_to_a_year_and_with_a_container_only_for_signature_phrases(self):
        self.assertIsNone(self.problem(counter(wc={"date_from": "2020-01-01", "date_to": "2021-01-01"})), "366 days")
        for lo, hi in (("2020-01-01", "2021-01-02"), ("2015", "2021")):
            self.assertEqual(self.problem(counter(wc={"date_from": lo, "date_to": hi})),
                             "A date range is a container only when it is at most a year. For longer, choose a term or a campaign (term:..., campaign:...) or an event set (events:...).", (lo, hi))
        one = "A date range with no container needs both date_from and date_to, and is at most a year. Or choose a container."
        self.assertEqual(self.problem(counter(wc={"date_from": "2021"})), one)
        self.assertEqual(self.problem(counter(wc={"date_to": "2021"})), one)
        for dates in ({"date_from": "2021"}, {"date_to": "2021"}, {"date_from": "2021", "date_to": "2021"}):
            self.assertEqual(self.problem(counter(wc=dict(dates, container="year:2021"))),
                             "A container sets the dates itself: leave date_from and date_to out. They are only allowed with signature true, where they choose the footage read for the phrases.", dates)

        def sig(**wc):
            r = counter(wc=wc)
            del r["series"]["word_counter"]["phrase"]
            r["series"]["word_counter"]["signature"] = True
            return r
        for dates in ({"date_from": "2015"}, {"date_to": "2019-03"}, {"date_from": "2015", "date_to": "2021"}):
            self.assertIsNone(self.problem(sig(container="year:2021", **dates)), dates)
            self.assertIsNone(self.problem(sig(**dates)), "signature phrases read these dates; the container stays open")

    def test_the_container_is_one_of_autopilots_shapes_and_ids(self):
        ok = [("Trump", "year:2017"), ("Trump", "year:1900"), ("Trump", "year:2099"), ("Trump", "term:trump-1"), ("Trump", "term:trump-2"), ("Barack Obama", "term:obama-1"), ("Obama", "term:obama-2"),
              ("Biden", "term:biden-1"), ("Trump", "campaign:trump-2016"), ("Trump", "campaign:trump-2020"), ("Trump", "campaign:trump-2024"), ("Obama", "campaign:obama-2008"),
              ("Obama", "campaign:obama-2012"), ("Biden", "campaign:biden-2020")]
        for name in ("state-of-the-union", "weekly-address", "rallies", "troops", "press-conferences", "debates", "inaugural"):
            ok += [("Trump", "events:" + name), ("Trump", f"events:{name}/2020")]
        for who, c in ok:
            self.assertIsNone(self.problem(counter(wc={"politician": [who], "container": c})), c)
        notc = "That is not a container. Write one of: year:2017, term:trump-1, campaign:trump-2020, events:weekly-address, events:rallies/2020, speedrun:60 (event sets: state-of-the-union, weekly-address, rallies, troops, press-conferences, debates, inaugural; a speed run is as many as fit in under a minute, from all their footage)."
        for c in ("year:1899", "year:2100", "year:20177", "year:abcd", "Year:2017", "year: 2017", "year:2017 ", "year", "2017", "decade:2010", "term:trump", "term:trump-10", "term:Trump-1", "campaign:trump-20",
                  "events:", "events:rallies/20", "events:rallies/2020/x", "events:Rallies", "speedrun:30", "speedrun:", "speedrun:060", "Speedrun:60", "x" * 41, ""):
            self.assertEqual(self.problem(counter(wc={"container": c})), notc, repr(c))
        for c in ("year:2017\nyear:2018", "https://example.org/a", "C:\\Users\\a"):
            self.assertIsNotNone(self.problem(counter(wc={"container": c})), repr(c))
        for bad in (7, None, ["year:2017"], {"a": 1}):
            self.assertEqual(self.problem(counter(wc={"container": bad})), notc, repr(bad))
        self.assertEqual(self.problem(counter(wc={"politician": ["Trump"], "container": "term:trump-3"})), "term:trump-3 is not one of this politician's terms.")
        self.assertEqual(self.problem(counter(wc={"politician": ["Trump"], "container": "term:obama-1"})), "term:obama-1 is not one of this politician's terms.")
        self.assertEqual(self.problem(counter(wc={"politician": ["Biden"], "container": "campaign:trump-2020"})), "campaign:trump-2020 is not one of this politician's campaigns.")
        self.assertEqual(self.problem(counter(wc={"politician": ["Jane Doe"], "container": "term:trump-1"})), "term:trump-1 is not one of this politician's terms.")
        self.assertEqual(self.problem(counter(wc={"politician": ["Trump", "Biden"], "container": "term:trump-1"})), "A term belongs to one politician: choose a year or an event set for more than one.")
        self.assertEqual(self.problem(counter(wc={"politician": ["Trump", "Biden"], "container": "campaign:trump-2020"})), "A campaign belongs to one politician: choose a year or an event set for more than one.")
        self.assertEqual(self.problem(counter(wc={"container": "events:parades"})), "'parades' is not an event set: choose one of state-of-the-union, weekly-address, rallies, troops, press-conferences, debates, inaugural.")
        for c in ("year:2017", "events:rallies/2020", "events:debates"):
            self.assertIsNone(self.problem(counter(wc={"politician": ["Trump", "Biden"], "container": c})), "a year or an event set suits several politicians")
        self.assertEqual(self.problem(short(word_counter={"politician": ["Trump"], "phrase": "x", "signature": False, "container": "year:2017"})), "Word counter fields go with the word counter only.")

    def test_a_speed_run_is_one_politician_with_no_dates_and_no_context_tail(self):
        self.assertIsNone(self.problem(counter(wc={"politician": ["Pence"], "container": "speedrun:60"})))
        self.assertEqual(self.problem(counter(wc={"politician": ["Pence", "Obama"], "container": "speedrun:60"})), "A speed run is one politician.")
        for dates in ({"date_from": "2018"}, {"date_to": "2018"}, {"date_from": "2018", "date_to": "2018"}):
            self.assertEqual(self.problem(counter(wc=dict(dates, politician=["Pence"], container="speedrun:60"))), "A speed run reads all their footage: leave date_from and date_to out.", dates)
        sigrun = counter(wc={"politician": ["Pence"], "container": "speedrun:60"})
        del sigrun["series"]["word_counter"]["phrase"]
        sigrun["series"]["word_counter"]["signature"] = True
        self.assertIsNone(self.problem(sigrun), "signature phrases work with a speed run")
        sigrun["series"]["word_counter"]["date_from"] = "2018"
        self.assertEqual(self.problem(sigrun), "A speed run reads all their footage: leave date_from and date_to out.", "not even with signature true")
        self.assertEqual(self.problem(counter(wc={"politician": ["Pence"], "container": "speedrun:60", "context_tail": True})), "A speed run is cut tight: leave the context tail off.")
        self.assertIsNone(self.problem(counter(wc={"politician": ["Pence"], "container": "speedrun:60", "context_tail": False})))
        self.assertIsNone(self.problem(counter(wc={"politician": ["Pence"], "container": "speedrun:60"}, **{"hook": "How many in Under A Minute?!"})))
        self.assertEqual(self.problem(counter(wc={"politician": ["Pence"], "container": "speedrun:60"}, **{"hook": "Every one in 2018"})), "The title must name the container the clips come from: put 'under a minute' in it.")

    def test_context_tail_is_a_true_or_false_and_nothing_else(self):
        for v in (True, False):
            self.assertIsNone(self.problem(counter(wc={"container": "year:2017", "context_tail": v})), v)
        for bad in ("yes", "true", 1, 0, None, [True], {"a": 1}):
            self.assertEqual(self.problem(counter(wc={"container": "year:2017", "context_tail": bad})), "The context tail is on or off.", repr(bad))
        self.assertEqual(self.problem(short(word_counter={"politician": ["Trump"], "phrase": "x", "signature": False, "context_tail": True})), "Word counter fields go with the word counter only.")

    def test_a_custom_title_must_contain_the_containers_words(self):
        cases = [({"politician": ["Trump"], "container": "year:2017"}, "2017", "Every time Trump said it in 2017"),
                 ({"politician": ["Trump"], "container": "term:trump-1"}, "first term", "The FIRST TERM count"),
                 ({"politician": ["Trump"], "container": "term:trump-2"}, "second term", "Every one in the second term"),
                 ({"politician": ["Biden"], "container": "term:biden-1"}, "term", "Biden's term in words"),
                 ({"politician": ["Trump"], "container": "campaign:trump-2020"}, "2020 campaign", "The 2020 campaign, counted"),
                 ({"politician": ["Obama"], "container": "campaign:obama-2008"}, "2008 campaign", "Obama on the 2008 campaign trail"),
                 ({"politician": ["Trump"], "container": "events:rallies"}, "rallies", "Every one at his rallies"),
                 ({"politician": ["Trump"], "container": "events:rallies/2020"}, "rallies", "rallies of 2020, counted"),
                 ({"politician": ["Trump"], "container": "events:state-of-the-union"}, "State of the Union addresses", "In the State of the Union addresses"),
                 ({"politician": ["Trump"], "container": "events:troops"}, "speeches to the troops", "Speeches to the troops, counted"),
                 ({"politician": ["Trump"], "date_from": "2020", "date_to": "2020"}, "2020", "The whole of 2020"),
                 ({"politician": ["Trump"], "date_from": "2020-01", "date_to": "2020-12"}, "2020", "Every time in 2020"),
                 ({"politician": ["Trump"], "date_from": "2021-03-06", "date_to": "2021-04-30"}, "Mar 6, 2021", "Since Mar 6, 2021"),
                 ({"politician": ["Trump"], "date_from": "2021-03", "date_to": "2021-03-31"}, "Mar 1, 2021", "From Mar 1, 2021, the count"),
                 ({"politician": ["Trump"], "date_from": "2020", "date_to": "2021-01-01"}, "Jan 1, 2020", "Every time since Jan 1, 2020")]
        for wc, must, hook in cases:
            self.assertIsNone(self.problem(counter(wc=wc, hook=hook)), (wc, hook))
            self.assertEqual(self.problem(counter(wc=wc, hook="Every time they said it")), f"The title must name the container the clips come from: put '{must}' in it.", wc)
            self.assertIsNone(self.problem(counter(wc=wc)), "no custom title: the app makes its own")
        self.assertEqual(self.problem(counter(hook="Every time Biden said the deal")),
                         "A custom title must contain the container's words, so choose the container first (container, or a date range of at most a year), or leave hook out.")
        sig = counter(wc={"date_from": "2015", "date_to": "2021"}, hook="In 2017")
        del sig["series"]["word_counter"]["phrase"]
        sig["series"]["word_counter"]["signature"] = True
        self.assertIn("choose the container first", self.problem(sig))
        sig["series"]["word_counter"]["container"] = "year:2017"
        self.assertIsNone(self.problem(sig))

    def test_a_word_counter_with_no_container_is_saved_open_and_a_container_is_saved_as_sent(self):
        self.switch_on(OTHER)
        pid = self.project()
        for req in (counter(), counter(wc={"container": "events:rallies/2020"}, hook="Every time at rallies"), counter(wc={"date_from": "2020", "date_to": "2020"})):
            self.assertRegex(self.put(pid, req), r"^[0-9a-f]{64}$", req)
            self.assertEqual(self.saved(pid), req, "the row the app reads holds the request as sent")
        self.assertEqual(self.saved(pid)["series"]["word_counter"].get("container"), None)
        self.refused(self.put, pid, counter(wc={"container": "events:parades"}), code="22023")

    def test_the_narration_line_turns_the_title_card_on(self):
        self.assertEqual(self.problem(counter(wc={"add_narration": "How often?"})), "A narration line is spoken over the title card, so the title card is on.")
        self.assertIsNone(self.problem(counter(wc={"add_narration": "How often?"}, title_card=True)))
        self.assertEqual(self.problem(counter(wc={"add_narration": "x" * 301}, title_card=True)), "The narration line is 1 to 300 characters.")
        self.assertEqual(self.problem(counter(wc={"add_narration": "  "}, title_card=True)), "The narration line is 1 to 300 characters.")

    def test_an_amv(self):
        self.assertIsNone(self.problem(amv()))
        self.assertIsNone(self.problem(amv(am={"cut_to_beat": False})))
        for extra in ({"topic": "x"}, {"title_card": True}, {"title_look": "plain"}, {"hook": "x"}, {"hook_caption": True}):
            self.assertEqual(self.problem(amv(**extra)), "An AMV has no topic, title card, title look, hook or hook caption.", extra)
        noamv = amv()
        del noamv["series"]["amv"]
        self.assertEqual(self.problem(noamv), "An AMV needs its music folder.")
        self.assertEqual(self.problem(short(amv={"music_folder": "x", "cut_to_beat": True})), "AMV fields go with an AMV only.")
        self.assertEqual(self.problem(amv(am={"music_folder": "Episode clips"})), "The music folder and the clip folders are different folders.")
        for bad in ("", "  ", ".", "..", "a/b", "a:b", "x" * 81, None, 5):
            self.assertIn("The music folder is a NAME", self.problem(amv(am={"music_folder": bad})) or "", bad)
        self.assertEqual(self.problem(amv(am={"cut_to_beat": "yes"})), "Cut to the beat is on or off.")
        self.assertEqual(self.problem(amv(am={"bpm": 120})), "The AMV part has a part Ryagram does not know: bpm.")

    def test_a_path_a_link_a_file_name_key_or_a_pasted_file_is_refused_inside_the_series_part(self):
        words = "A compilation request holds folder names and a phrase only, never a file, a path or a link."
        for bad in ("C:\\Users\\me\\a.mp4", "/home/me/clips", "https://example.org/a", "ftp://x/y", "\\\\server\\share"):
            self.assertEqual(self.problem(short(topic=bad)), words, bad)
            self.assertEqual(self.problem(short(hook=bad)), words, bad)
            self.assertEqual(self.problem(counter(wc={"phrase": bad})), words, bad)
            self.assertEqual(self.problem(counter(wc={"politician": [bad]})), words, bad)
            self.assertEqual(self.problem(amv(am={"music_folder": bad})), words, bad)
        self.assertEqual(self.problem(short(topic="line one\nline two")), "Each part of a series request is one line of words, never the contents of a file.")
        self.assertEqual(self.problem(counter(wc={"phrase": "a\tb"})), "Each part of a series request is one line of words, never the contents of a file.")
        for key in ("path", "file", "url", "video", "audio", "filename"):
            self.assertEqual(self.problem(counter(wc={key: "x"})), words, key)
            self.assertEqual(self.problem(amv(am={key: "x"})), words, key)
        self.assertEqual(self.problem(short(file="a.mp3")), words)

    def test_the_whole_request_still_has_its_size_limit(self):
        big = short(topic="x" * 150)
        big["note"] = "y" * 33000
        self.assertEqual(self.problem(big), "That compilation request is too long.")

    # ------------------------------------------------------------------ the migration itself
    def test_the_undo_and_the_file_in_both_orders(self):
        self.switch_on(OTHER)
        pid = self.project()
        self.put(pid, short())
        with self.assertRaises(psycopg.Error) as cm:
            self.run_file(RB)
        self.db.c.execute("rollback")
        self.assertEqual(cm.exception.diag.message_primary,
                         "There are 1 saved compilation requests with a series part: read them first, and remove them only on Ryan's word. Nothing was changed.")
        self.assertTrue(self.has_base())
        self.d().execute("delete from compilation_requests")
        after = self.text()
        self.run_file(RB)
        before = self.text()
        self.assertFalse(self.has_base())
        self.assertEqual(self.admin("select to_regprocedure('ryagram_private.series_request_problem(jsonb)') is null"), True)
        self.assertNotIn("'series'", before)
        marker = "  -- SERIES REQUESTS (20261213000100): a series Short or an AMV part is judged by series_request_problem.\n"
        clause = marker + "  if p ? 'series' and ryagram_private.series_request_problem(p) is not null then\n    return ryagram_private.series_request_problem(p);\n  end if;\n"
        rebuilt = (before.replace("'checklist']) then", "'checklist', 'series']) then")
                   .replace("  if jsonb_typeof(p -> 'phrase') is distinct from 'string'", clause + "  if jsonb_typeof(p -> 'phrase') is distinct from 'string'")
                   .replace("jsonb_array_length(p -> 'folders') not between 1 and 8 then", "jsonb_array_length(p -> 'folders') not between (case when p #>> '{series,template}' = 'word-counter' then 0 else 1 end) and 8 then"))
        self.assertEqual(rebuilt, after, "the only differences are the three pieces, and the undo restores the checker byte for byte")
        old = OLD.read_text(encoding="utf-8").replace("\r\n", "\n")
        body = old[old.index("create function ryagram_private.compilation_request_problem"):]
        body = body[body.index("$$") + 2:body.index("end $$;")]
        self.assertIn("'checklist']) then", body)
        self.run_file(MIG)
        self.assertEqual(self.text(), after, "apply, undo, apply")
        with self.assertRaises(psycopg.Error) as cm:
            self.run_file(MIG)
        self.db.c.execute("rollback")
        self.assertEqual(cm.exception.diag.message_primary, "The series request change is already in the checker. Nothing was changed.")

    def test_the_new_functions_are_closed_to_every_api_role_and_the_file_ends_with_the_gate(self):
        for fn in ("compilation_request_problem(jsonb)", "series_request_problem(jsonb)"):
            for role in ("anon", "authenticated", "service_role"):
                self.assertFalse(self.admin("select has_function_privilege(%s, %s, 'execute')", role, "ryagram_private." + fn), (fn, role))
        tail = [ln for ln in MIG.read_text(encoding="utf-8").splitlines() if ln.strip()][-2:]
        self.assertTrue(tail[0].startswith("select ryagram_private.gate_apply();"), tail)
        self.assertEqual(tail[1], "commit;")
        self.assertNotIn(chr(64), MIG.read_text(encoding="utf-8") + RB.read_text(encoding="utf-8"))

    def test_the_connector_save_and_the_site_save_use_the_same_checker(self):
        # connect_set_compilation_request is the connector's door when it is present; both name compilation_request_problem
        names = self.admin("select string_agg(p.proname, ',' order by p.proname) from pg_proc p join pg_namespace n on n.oid = p.pronamespace "
                           "where n.nspname = 'public' and case when p.prokind = 'f' then pg_get_functiondef(p.oid) end like '%%compilation_request_problem(%%'")
        self.assertIn("my_compilation_set", names or "")



class SeriesStops(unittest.TestCase):
    """The file and its undo stop in words, and change nothing, on a checker that is not the one they expect."""
    tearDown = credits.Ledger.tearDown
    admin = credits.Ledger.admin
    setUp = comp.Compilations.setUp
    d = comp.Compilations.d
    text = SeriesRequests.text
    run_file = SeriesRequests.run_file
    has_base = SeriesRequests.has_base
    problem = SeriesRequests.problem

    def test_a_checker_changed_by_hand_stops_the_file_and_the_undo(self):
        self.run_file(RB)
        before = self.text()
        for words, edit in (("known-parts list", ("'checklist']) then", "'checklist', 'extra']) then")),
                            ("end of its known-parts loop", ("  if jsonb_typeof(p -> 'phrase') is distinct from 'string'", "  if jsonb_typeof(p -> 'phrase') is distinct from 'text'")),
                            ("folders rule", ("not between 1 and 8 then", "not between 1 and 9 then"))):
            self.d().execute(before.replace(*edit))
            changed = self.text()
            with self.assertRaises(psycopg.Error) as cm:
                self.run_file(MIG)
            self.db.c.execute("rollback")
            self.assertIn(f"does not hold {'its ' if words != 'end of its known-parts loop' else 'the '}{words.replace('end of its ', 'end of its ')} exactly once (found 0)", cm.exception.diag.message_primary.replace("the end of its", "the end of its"))
            self.assertEqual(self.text(), changed, "nothing was changed")
            self.d().execute(before)
        self.run_file(MIG)
        self.d().execute(self.text().replace("-- SERIES REQUESTS (20261213000100)", "-- SERIES REQUESTS (hand edited)"))
        with self.assertRaises(psycopg.Error) as cm:
            self.run_file(RB)
        self.db.c.execute("rollback")
        self.assertIn("does not hold the series clause exactly once (found 0)", cm.exception.diag.message_primary)

    def test_a_checker_stored_with_windows_line_ends_is_read_the_same(self):
        self.run_file(RB)
        self.d().execute(self.text().replace("\n", "\r\n"))
        self.run_file(MIG)
        self.assertTrue(self.has_base())
        self.assertIsNone(self.problem(counter()))
        self.assertEqual(self.problem(dict(REQ, colour="red")), "That compilation request has a part Ryagram does not know: colour.")


if __name__ == "__main__":
    unittest.main()
