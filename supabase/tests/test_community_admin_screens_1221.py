"""THE COMMUNITY ADMIN SCREENS (assets/app-community-admin.js, BUILDER 12-21) against a LOCAL Postgres with every migration (the shared template:
supabase_stub.sql + every file in migrations/, so 20261206000300 and 20261206000600 are in). No live URL anywhere: a 127.0.0.1 bridge runs each rpc the
page makes AS the chosen account (request.jwt.claim.sub + role authenticated, as PostgREST does) and answers { data, error } as supabase-js gives it;
the REAL assets/app-data.js and the REAL screens run in node (tests/community_admin_pg_1221.mjs).
Run from the repo root with TEMP/TMP on D:: <pgvenv>/Scripts/python -m unittest supabase/tests/test_community_admin_screens_1221.py -v

What it proves
  * the route condition in assets/app-library.js opens both screens for an admin, and for a member it does not (nor with the ops flag off)
  * an admin sees the reports with titles from community-source/community.json (the bare id when it is not there), Keep shows the item again, Take down
    asks first (No changes nothing) and keeps it hidden, and the database agrees after each
  * a held copyright case refuses Keep and Take down on the reports screen, in the server's own sentence, and nothing changes
  * a member (not an admin) gets no data on either screen: the server's refusal is shown and no row is drawn
  * the copyright screen: a hold through the form opens a case and hides the item; restore with no counter-notice, a second hold and a take-down while a
    counter-notice stands are refused in the server's words; a recorded counter-notice gives the state and the dates marked earliest possible
"""
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_2b_credits as credits  # noqa: E402
import test_compilations_for_everyone as comp  # noqa: E402

RYAN, OTHER, THIRD = core.RYAN, core.OTHER, comp.THIRD
REPO = core.ROOT.parent
SCRIPT = REPO / "tests" / "community_admin_pg_1221.mjs"
COMMUNITY = json.loads((REPO / "community-source" / "community.json").read_text(encoding="utf-8"))
RECIPE, MEDIA = COMMUNITY["recipes"][0], COMMUNITY["examples"][0]
HELD = "This item is held on a copyright notice: decide it in its copyright case (restore after a counter-notice, or take down)."
NOT_ADMIN = "Only an admin can do this."
# The only functions the bridge runs: these screens' own, and is_app_admin for the route
ALLOWED = {"is_app_admin", "admin_community_reports_list", "admin_community_item_decide", "admin_community_copyright_hold", "admin_community_copyright_record",
           "admin_community_copyright_restore", "admin_community_copyright_take_down", "admin_community_copyright_due", "admin_community_copyright_owners"}
WHO = {"admin": RYAN, "member": OTHER}
setUpModule = comp.setUpModule


def start_bridge(uri):
    """A one-request-at-a-time rpc bridge on 127.0.0.1 (its own port), with its own connection to this test's database."""
    db = core.Db(uri)
    lock = threading.Lock()

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["content-length"])))
            name, args, who = body["name"], body.get("args") or {}, body["who"]
            if self.path != "/rpc" or name not in ALLOWED or who not in WHO or not all(k.startswith("p_") and k[2:].isidentifier() for k in args):
                out = {"data": None, "error": {"message": "not a function of these screens", "code": "bridge"}}
            else:
                named = ", ".join(f"{k} => %s" for k in args)
                try:
                    with lock:
                        val = db.as_(WHO[who]).one(f"select public.{name}({named})", *args.values())
                    out = {"data": val, "error": None}
                except psycopg.Error as e:
                    out = {"data": None, "error": {"message": e.diag.message_primary, "code": e.sqlstate}}
            raw = json.dumps(out, default=str).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, db


class CommunityAdminScreens(unittest.TestCase):
    # Compilations' setup and helpers only (an app admin, THIRD, a fresh database per test from the shared template), not its tests
    d, admin = comp.Compilations.d, comp.Compilations.admin

    def setUp(self):
        comp.Compilations.setUp(self)
        self.srv, self.bdb = start_bridge(credits._server.get_uri(database=self.name))

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.bdb.c.close()
        comp.Compilations.tearDown(self)

    # ------------------------------------------------------------------ helpers
    def today(self):
        return self.admin("select ryagram_private.community_today()")

    def creport(self, kind, item, reason, who=THIRD, note=None):
        return self.db.as_(who).one("select my_community_report_add(%s, %s, %s, %s)", kind, item, reason, note)["id"]

    def hidden(self):
        return sorted((r["kind"], r["id"]) for r in self.db.as_("anon").one("select community_hidden_list()"))

    def seed(self):
        """Three items reported: a recipe from community.json, a recipe that is not in it, and a media item from it held on a copyright notice."""
        self.creport("recipe", RECIPE["id"], "harassment", note="Rude words in the description")
        self.creport("recipe", "not-in-the-file", "other")
        rid = self.creport("media", MEDIA["id"], "copyright")
        notice = self.today() - dt.timedelta(days=3)                        # first: today() runs as the owner on the same connection
        case = self.db.as_(RYAN).one("select admin_community_copyright_hold('media', %s, %s, true, %s, null, null)", MEDIA["id"], notice, rid)
        self.assertEqual(case["outcome"], "held")
        return case["case"]

    def node(self, who, scenario, **env):
        node = shutil.which("node")
        self.assertIsNotNone(node, "node is needed")
        e = {**os.environ, "COMMUNITY_ADMIN_BRIDGE": f"http://127.0.0.1:{self.srv.server_address[1]}", **{k: str(v) for k, v in env.items()}}
        p = subprocess.run([node, str(SCRIPT), who, scenario], cwd=str(REPO), env=e, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        line = next((ln for ln in p.stdout.splitlines() if ln.startswith("RESULT ")), None)
        self.assertIsNotNone(line, p.stdout + p.stderr)
        out = json.loads(line[len("RESULT "):])
        self.assertEqual(p.returncode, 0, out.get("error") or p.stderr)
        return out

    # ------------------------------------------------------------------ the route
    def test_the_route_opens_for_an_admin_only(self):
        a = self.node("admin", "gate")
        self.assertEqual((a["isAdmin"], a["reports"], a["copyright"], a["opsOff"], a["other"]), (True, True, True, False, False))
        m = self.node("member", "gate")
        self.assertEqual((m["isAdmin"], m["reports"], m["copyright"]), (False, False, False), "a member gets no route")

    # ------------------------------------------------------------------ reports: an admin sees and decides
    def test_an_admin_sees_the_reports_and_decides_and_a_held_case_refuses_both(self):
        self.seed()
        self.assertEqual(self.hidden(), [("media", MEDIA["id"])], "the hold hides the media item")
        o = self.node("admin", "reports")
        self.assertEqual(o["draft"], "Draft, pending legal review: every sentence and state name on this screen.")
        self.assertIsNone(o["refusal"])
        items = {i["key"]: i for i in o["items"]}
        self.assertEqual(set(items), {f"item-recipe-{RECIPE['id']}", "item-recipe-not-in-the-file", f"item-media-{MEDIA['id']}"})
        self.assertEqual(items[f"item-recipe-{RECIPE['id']}"]["title"], RECIPE["listing"]["title"])
        self.assertEqual(items[f"item-media-{MEDIA['id']}"]["title"], MEDIA["item"]["title"])
        self.assertEqual(items["item-recipe-not-in-the-file"]["title"], "not-in-the-file", "the bare id when the title is not in community.json")
        self.assertEqual(items[f"item-media-{MEDIA['id']}"]["hidden"], "Hidden now")
        self.assertEqual(items[f"item-recipe-{RECIPE['id']}"]["hidden"], "Shown now")
        self.assertIn("Harassment \u00b7 Open \u00b7 ", items[f"item-recipe-{RECIPE['id']}"]["text"])
        self.assertIn("\u201cRude words in the description\u201d", items[f"item-recipe-{RECIPE['id']}"]["text"])
        # Keep: decided and redrawn (no longer open)
        self.assertEqual(o["afterKeep"]["message"], "Kept: the item is shown again.")
        self.assertIsNone(o["afterKeep"]["refusal"])
        self.assertNotIn(f"item-recipe-{RECIPE['id']}", o["afterKeep"]["items"])
        self.assertEqual(self.admin("select status from public.community_reports where item_id = %s", RECIPE["id"]), "kept")
        # Take down: No changed nothing, Yes took it down
        self.assertIn("item-recipe-not-in-the-file", o["afterNo"])
        self.assertEqual(o["afterTakeDown"]["message"], "Taken down: the item stays hidden.")
        self.assertNotIn("item-recipe-not-in-the-file", o["afterTakeDown"]["items"])
        self.assertEqual(len(o["asked"]), 3, "No, Yes, then the held item (asked first, refused by the server after)")
        self.assertTrue(all(a.startswith("Take down \u201cnot-in-the-file\u201d?") for a in o["asked"][:2]))
        self.assertTrue(o["asked"][2].startswith(f"Take down \u201c{MEDIA['item']['title']}\u201d?"))
        self.assertEqual(self.admin("select status from public.community_reports where item_id = 'not-in-the-file'"), "taken_down")
        # the held case refuses both, in the server's words; nothing changes
        self.assertEqual(o["held"], [{"refusal": HELD, "message": None}, {"refusal": HELD, "message": None}])
        self.assertEqual(self.admin("select status from public.community_reports where item_id = %s", MEDIA["id"]), "open")
        self.assertEqual(self.hidden(), [("media", MEDIA["id"]), ("recipe", "not-in-the-file")])
        all_ = {i["key"]: i["hidden"] for i in o["all"]}
        self.assertEqual(all_, {f"item-recipe-{RECIPE['id']}": "Shown now", "item-recipe-not-in-the-file": "Hidden now", f"item-media-{MEDIA['id']}": "Hidden now"})

    # ------------------------------------------------------------------ a member: no data
    def test_a_member_gets_no_data_on_either_screen(self):
        self.seed()
        for scenario, rows in (("reports", "items"), ("copyright", "cases")):
            o = self.node("member", scenario)
            self.assertEqual(o["refusal"], NOT_ADMIN, scenario)
            self.assertEqual(o[rows], [], scenario)
        self.assertEqual(self.admin("select count(*) from public.community_reports where status = 'open'"), 3, "nothing decided")

    # ------------------------------------------------------------------ copyright
    def test_the_copyright_screen_holds_records_and_shows_every_refusal_as_is(self):
        first = self.seed()
        notice = self.today() - dt.timedelta(days=5)
        counter = self.today() - dt.timedelta(days=2)
        o = self.node("admin", "copyright", COMMUNITY_ADMIN_NOTICE=notice, COMMUNITY_ADMIN_COUNTER=counter)
        self.assertEqual(o["draft"], "Draft, pending legal review: every sentence and state name on this screen.")
        self.assertEqual(o["cases"], [f"case-{first}"])
        self.assertEqual(o["firstState"], ["No counter-notice: the item stays hidden."])
        self.assertEqual(o["afterHold"]["message"], "Held: the item is hidden while the case is open.")
        new = int(o["newCase"])
        self.assertEqual(self.admin("select item_id from public.community_copyright_cases where id = %s", new), RECIPE["id"])
        self.assertIn(("recipe", RECIPE["id"]), self.hidden())
        self.assertEqual(o["restoreRefusal"], "No counter-notice is recorded for this case: the item stays hidden.")
        self.assertEqual(o["secondHold"], "This item already has an open copyright case.")
        due = {r["case"]: r for r in self.db.as_(RYAN).one("select admin_community_copyright_due()")}[new]
        self.assertEqual(o["afterRecord"]["message"], "Recorded.")
        self.assertEqual(o["afterRecord"]["state"], "Counter-notice received: waiting for the restore-from day.")
        self.assertEqual(due["state"], "waiting")
        self.assertEqual(o["afterRecord"]["dates"], f"Restore from {due['restore_from']}, restore by {due['restore_by']} (earliest possible)")
        self.assertIn("holidays are not counted yet", o["afterRecord"]["note"])
        self.assertEqual(o["takeDownNoAsked"], 1)
        self.assertEqual(o["takeDownRefusal"], "A counter-notice is recorded and no court action: the item returns from business day 10 (the restore), it is not taken down.")
        self.assertEqual(self.admin("select outcome from public.community_copyright_cases where id = %s", new), "held", "nothing decided")
        self.assertIn("No copyright take-downs yet.", o["owners"])


if __name__ == "__main__":
    unittest.main()
