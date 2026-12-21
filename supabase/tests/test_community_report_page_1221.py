"""THE COMMUNITY PAGE'S REPORT BUTTON AGAINST THE REAL SERVER HALF (WEB 2026-12-21; HOLD: nothing live, no live URL, no Supabase project touched).
Run from the repo root with TEMP/TMP on D: and the node suite's own file:
    <pgvenv2>/Scripts/python -m unittest supabase/tests/test_community_report_page_1221.py -v
A local Postgres is made with EVERY migration (through 20261206000600_community_takedown.sql, the Community report and takedown ones among them). A tiny server on 127.0.0.1 answers the page
script's two calls (community_hidden_list, my_community_report_add) and the test's own seed calls by running them as the database role the person would have (anon, or authenticated with that
user's id), and gives back what PostgREST would: the data, or the error's sentence. tests/community-report-1221.test.mjs then runs the SAME cases it runs in memory, against that. The test
fails if the node run fails, if any case was skipped, or if the bridge was not used for both calls.
"""
import json
import os
import re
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
import test_compilations_for_everyone as comp  # noqa: E402

RYAN = core.RYAN
REPO = core.ROOT.parent
setUpModule = comp.setUpModule


class CommunityReportPage(unittest.TestCase):
    tearDown = comp.Compilations.tearDown
    admin = comp.Compilations.admin
    d = comp.Compilations.d

    def setUp(self):
        comp.Compilations.setUp(self)

    def start_bridge(self):
        outer = self
        seen = {"ops": [], "rpc": []}
        lock = threading.Lock()

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))) or b"{}")
                with lock:
                    out = outer.handle(body, seen)
                data = json.dumps(out, default=str).encode()
                self.send_response(200)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        srv = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        return srv.server_address[1], seen

    def handle(self, b, seen):
        op = b.get("op")
        seen["ops"].append(op)
        try:
            if op == "reset":
                self.d().execute("delete from public.community_reports")
                self.d().execute("delete from public.community_hidden")
                return {"ok": True}
            if op == "decide":
                return {"data": self.db.as_(RYAN).one("select admin_community_item_decide(%s, %s, %s)", b["kind"], b["id"], b["decision"])}
            if op == "rows":
                rows = self.admin("select coalesce(jsonb_agg(jsonb_build_object('reason', reason, 'note', note, 'next', next) order by id), '[]') from public.community_reports "
                                  "where item_kind = %s and item_id = %s", b["kind"], b["id"])
                return rows
            if op == "rpc":
                who, name, a = b["who"], b["name"], b.get("args") or {}
                seen["rpc"].append((name, who))
                if name == "community_hidden_list":
                    return {"data": self.db.as_(who).one("select community_hidden_list()")}
                if name == "my_community_report_add":
                    return {"data": self.db.as_(who).one("select my_community_report_add(%s, %s, %s, %s)", a.get("p_item_kind"), a.get("p_item_id"), a.get("p_reason"), a.get("p_note"))}
                return {"error": {"message": "Could not find the function public." + str(name), "code": "PGRST202"}}
            return {"error": {"message": "unknown op", "code": "x"}}
        except psycopg.Error as e:
            return {"error": {"message": e.diag.message_primary, "code": e.sqlstate}}

    def test_the_page_script_works_against_every_migration(self):
        names = [p.name for p in core.MIGRATIONS]
        self.assertIn("20261206000300_community_reports.sql", names)
        self.assertIn("20261206000600_community_takedown.sql", names)
        self.assertTrue(self.admin("select to_regclass('public.community_copyright_cases') is not null"), "the takedown migration is in this database")
        port, seen = self.start_bridge()
        env = dict(os.environ, COMMUNITY_PG_BRIDGE=f"http://127.0.0.1:{port}")
        env.pop("RYAGRAM_REPORT_JS", None)
        node = shutil.which("node")
        self.assertIsNotNone(node, "node is needed")
        r = subprocess.run([node, "--test", "tests/community-report-1221.test.mjs"], cwd=str(REPO), env=env, capture_output=True, text=True, encoding="utf-8", timeout=300)
        out = r.stdout + r.stderr
        n = {k: int(v) for k, v in re.findall(r"^ℹ (tests|pass|fail|skipped|todo) (\d+)", out, re.M)}
        self.assertEqual(r.returncode, 0, out[-4000:])
        self.assertEqual((n.get("fail"), n.get("skipped"), n.get("todo")), (0, 0, 0), out[-4000:])
        self.assertEqual(n.get("pass"), n.get("tests"))
        self.assertGreaterEqual(n.get("pass", 0), 13)
        self.assertIn("[postgres]", out, "the cases ran in postgres mode, not in memory")
        self.assertNotIn("[memory]", out)
        called = {x[0] for x in seen["rpc"]}
        self.assertEqual(called, {"community_hidden_list", "my_community_report_add"})
        self.assertIn(("community_hidden_list", "anon"), seen["rpc"], "the hidden list was read signed out")
        sys.stderr.write(f"\npage script vs postgres: {n}\n")


if __name__ == "__main__":
    unittest.main()
