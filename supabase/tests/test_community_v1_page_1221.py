"""COMMUNITY V1'S PAGES AGAINST THE REAL SERVER HALF (WEB 2026-12-21; HOLD: nothing live, no live URL, no Supabase project touched).
Run from the repo root with TEMP/TMP on D: (pgvenv2):
    <pgvenv2>/Scripts/python -m unittest supabase/tests/test_community_v1_page_1221.py -v
A local Postgres is made with EVERY migration (through 20261221000100_community_posts.sql). A tiny server on 127.0.0.1 answers the page script's calls and the test's own set-up calls by running them
as the database role the person would have (anon, or authenticated with that user's id; Ryan's id for the admin calls) and gives back what PostgREST would: the data, or the error's sentence.
tests/community-v1-1221.test.mjs then runs the SAME cases it runs in memory against that. The test fails if the node run fails, if any case was skipped, or if a call the pages make was not used.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import unittest
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_compilations_for_everyone as comp  # noqa: E402

RYAN = core.RYAN
REPO = core.ROOT.parent
PERSON2 = str(uuid.UUID(int=5))
setUpModule = comp.setUpModule

# the calls a page (or the test's set-up) makes: name -> {argument: needs jsonb}
CALLS = {
    "community_hidden_list": {}, "community_feed": {}, "community_profile": {}, "community_recipe": {},
    "my_community_posts": {}, "my_community_profile_set": {}, "my_community_post_recipe": {"p_listing": True}, "my_community_post_withdraw": {},
    "my_community_report_add": {},
}


class CommunityV1Pages(unittest.TestCase):
    tearDown = comp.Compilations.tearDown
    admin = comp.Compilations.admin
    d = comp.Compilations.d

    def setUp(self):
        comp.Compilations.setUp(self)
        self.d().execute("insert into auth.users (id, email) values (%s, 'fifth@x')", (PERSON2,))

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
                for t in ("community_posts", "community_profiles", "community_reports", "community_hidden"):
                    self.d().execute(f"delete from public.{t}")
                self.db.as_(RYAN).one("select admin_community_posting_set(false)")
                return {"ok": True}
            if op == "decide":
                return {"data": self.db.as_(RYAN).one("select admin_community_item_decide(%s, %s, %s)", b["kind"], b["id"], b["decision"])}
            if op == "seed":
                return {"data": self.db.as_(RYAN).one("select admin_community_seed(%s)", Jsonb(b["items"]))}
            if op == "posting":
                return {"data": self.db.as_(RYAN).one("select admin_community_posting_set(%s)", bool(b["open"]))}
            if op == "adminset":
                return {"data": self.db.as_(RYAN).one("select admin_community_post_set(%s, %s)", b["id"], b["status"])}
            if op == "spread":                                    # one seed call stamps every post with the same instant; a feed is paged by that instant
                self.d().execute("update public.community_posts p set created_at = now() - (s.n * interval '1 minute') from "
                                 "(select id, row_number() over (order by id) n from public.community_posts) s where s.id = p.id")
                return {"ok": True}
            if op == "rows":
                return self.admin("select coalesce(jsonb_agg(jsonb_build_object('reason', reason, 'note', note, 'next', next) order by id), '[]') from public.community_reports "
                                  "where item_kind = %s and item_id = %s", b["kind"], b["id"])
            if op == "rpc":
                who, name, a = b["who"], b["name"], b.get("args") or {}
                seen["rpc"].append((name, who))
                if name not in CALLS:
                    return {"error": {"message": "Could not find the function public." + str(name), "code": "PGRST202"}}
                if name == "community_feed":                      # the page asks for a limit it has chosen; null kinds and dates are the function's own defaults
                    a = {k: v for k, v in a.items() if v is not None}
                names = list(a.keys())
                sql = f"select public.{name}(" + ", ".join(f"{k} => %s" for k in names) + ")"
                vals = [Jsonb(a[k]) if CALLS[name].get(k) else a[k] for k in names]
                if name == "my_community_profile_set":
                    sql = "select public.my_community_profile_set(p_handle => %s, p_display_name => %s, p_bio => %s)"
                    vals = [a.get("p_handle"), a.get("p_display_name"), a.get("p_bio")]
                return {"data": self.db.as_(who).one(sql, *vals)}
            return {"error": {"message": "unknown op", "code": "x"}}
        except psycopg.Error as e:
            return {"error": {"message": e.diag.message_primary, "code": e.sqlstate}}

    def test_the_pages_work_against_every_migration(self):
        names = [p.name for p in core.MIGRATIONS]
        self.assertIn("20261221000100_community_posts.sql", names)
        self.assertTrue(self.admin("select to_regclass('public.community_posts') is not null"), "the posts migration is in this database")
        port, seen = self.start_bridge()
        env = dict(os.environ, COMMUNITY_PG_BRIDGE=f"http://127.0.0.1:{port}")
        env.pop("RYAGRAM_V1_JS", None)
        node = shutil.which("node")
        self.assertIsNotNone(node, "node is needed")
        r = subprocess.run([node, "--test", "tests/community-v1-1221.test.mjs"], cwd=str(REPO), env=env, capture_output=True, text=True, encoding="utf-8", timeout=600)
        out = r.stdout + r.stderr
        n = {k: int(v) for k, v in re.findall(r"^ℹ (tests|pass|fail|skipped|todo) (\d+)", out, re.M)}
        self.assertEqual(r.returncode, 0, out[-5000:])
        self.assertEqual((n.get("fail"), n.get("skipped"), n.get("todo")), (0, 0, 0), out[-5000:])
        self.assertEqual(n.get("pass"), n.get("tests"))
        self.assertGreaterEqual(n.get("pass", 0), 21)
        self.assertIn("[postgres]", out, "the cases ran in postgres mode, not in memory")
        self.assertNotIn("[memory]", out)
        called = {x[0] for x in seen["rpc"]}
        self.assertEqual(called, set(CALLS), "every call the pages make was made against postgres")
        for op in ("seed", "posting", "spread", "decide", "rows"):
            self.assertIn(op, seen["ops"])
        sys.stderr.write(f"\nv1 pages vs postgres: {n}\n")


if __name__ == "__main__":
    unittest.main()
