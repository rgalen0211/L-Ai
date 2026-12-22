"""COMMUNITY v1 THROUGH THE AI CONNECTOR, on a local Postgres with every migration through 20261221000100 (CONNECT 12-21).

Run from the repo root with TEMP/TMP on D: (the storage rule):
    <pgvenv2>/Scripts/python -m unittest supabase/tests/test_connect_community_1221.py -v

What this proves:
  1. as the migrations leave it, whether the connector's login (connect_runner) can run the two public reads (printed), and that it can run NO my_community_* and NO admin_community_* function;
  2. a connected AI's token (a JWT with a client_id) is refused by every one of the person's calls;
  3. the REAL connector code (tests/helpers/community-pg-bridge-1221.mjs), its statements run as connect_runner, returns public posts only: nothing waiting, hidden, withdrawn,
     on the report hidden list, or a film whose page is not published.
If connect_runner lacks EXECUTE on the reads, (3) grants it INSIDE THE THROWAWAY TEST DATABASE ONLY (the grant itself is the SQL owner's to add; no migration is written here).

COMMUNITY_PG_MUTANT (tests/connect_community_mutants.mjs) breaks one database rule in the test database so that this suite must fail: waiting | hidden_list | film_page.
"""
import json
import os
import subprocess
import sys
import unittest
import uuid
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402

setUpModule = core.setUpModule
REPO = core.ROOT.parent
BRIDGE = REPO / "tests" / "helpers" / "community-pg-bridge-1221.mjs"
ANA, OFF = (str(uuid.UUID(int=i)) for i in (1221, 1222))
READS = ["public.community_feed(text, timestamptz, int)", "public.community_profile(text)"]
NEVER = [
    "public.my_community_profile_set(text, text, text)", "public.my_community_post_recipe(jsonb, boolean)",
    "public.my_community_post_film(uuid, text, text)", "public.my_community_post_withdraw(text)", "public.my_community_posts()",
    "public.admin_community_posts(text, int)", "public.admin_community_post_set(text, text, text)", "public.admin_community_posting_set(boolean)",
    "public.admin_community_blocked_name(text, boolean)", "public.admin_community_seed(jsonb)",
]
# one broken database rule each: (what community_visible becomes)
MUTANTS = {
    "waiting": ("p.status = 'public'", "p.status in ('public', 'waiting_review')"),
    "hidden_list": ("and not exists (select 1 from public.community_hidden h where h.item_kind = p.item_kind and h.item_id = p.id)", ""),
    "film_page": ("and fp.published", ""),
}


def pid(letter):
    return "p" + letter * 22


class ConnectCommunity(core.Base):
    def setUp(self):
        super().setUp()
        self.owner("insert into auth.users (id, email) values (%s,%s), (%s,%s)", ANA, 'ana' + chr(64) + 'x', OFF, 'ryagram' + chr(64) + 'x')
        self.plant()

    def owner(self, sql, *args):
        return self.db.as_(None).c.execute(sql, args or None)

    def runner(self):
        self.db.c.execute("reset role")
        self.db.c.execute("select set_config('request.jwt.claim.sub', '', false), set_config('request.jwt.claims', '', false)")
        self.db.c.execute("set role connect_runner")
        return self.db

    def may(self, signature):
        return self.owner("select has_function_privilege('connect_runner', %s::regprocedure, 'execute')", signature).fetchone()[0]

    def plant(self):
        name = os.environ.get("COMMUNITY_PG_MUTANT")
        if not name:
            return
        old, new = MUTANTS[name]
        text = self.owner("select pg_get_functiondef('ryagram_private.community_visible(public.community_posts)'::regprocedure)").fetchone()[0]
        self.assertIn(old, text, "the mutant's text is not in the function")
        self.owner(text.replace(old, new))

    def film(self, n, published):
        project = self.owner("insert into public.projects (owner_id, title) values (%s, 'p') returning id", ANA).fetchone()[0]
        version = self.owner("insert into public.versions (owner_id, project_id, number) values (%s, %s, 1) returning id", ANA, project).fetchone()[0]
        slug = f"slug{n}".ljust(22, "x")
        self.owner("insert into public.film_pages (version_id, owner_id, slug, title, summary, published) values (%s, %s, %s, 'A film', '{}', %s)", version, ANA, slug, published)
        return version, slug

    def seed(self):
        self.owner("insert into public.community_profiles (owner_id, handle, display_name, official) values (%s,'ana-maps','Ana', false), (%s,'ryagram','Ryagram', true)", ANA, OFF)
        post = "insert into public.community_posts (id, owner_id, kind, title, status, version_id, listing, licence, youtube_id, created_at) values (%s,%s,%s,%s,%s,%s,%s,%s,%s, now() - make_interval(mins => %s))"
        listing = json.dumps({"recipe": {"schema": "x"}})
        film, self.slug = self.film(1, True)
        unpublished, _ = self.film(2, False)
        self.owner(post, pid("f"), ANA, "film", "Public film", "public", film, None, None, None, 1)
        self.owner(post, pid("r"), ANA, "recipe", "Public recipe", "public", None, listing, "CC0-1.0", None, 2)
        self.owner(post, pid("v"), OFF, "video", "Public video", "public", None, None, None, "dQw4w9WgXcQ", 3)
        self.owner(post, pid("w"), ANA, "recipe", "WAITING-TITLE", "waiting_review", None, listing, "CC0-1.0", None, 4)
        self.owner(post, pid("h"), ANA, "recipe", "ADMIN-HIDDEN-TITLE", "hidden_by_admin", None, listing, "CC0-1.0", None, 5)
        self.owner(post, pid("d"), ANA, "recipe", "WITHDRAWN-TITLE", "withdrawn", None, listing, "CC0-1.0", None, 6)
        self.owner(post, pid("u"), ANA, "recipe", "REPORT-HIDDEN-TITLE", "public", None, listing, "CC0-1.0", None, 7)
        self.owner("insert into public.community_hidden (item_kind, item_id, why) values ('recipe', %s, 'report')", pid("u"))
        self.owner(post, pid("n"), ANA, "film", "UNPUBLISHED-PAGE-TITLE", "public", unpublished, None, None, None, 8)

    # ---- the bridge
    def connector(self):
        node = subprocess.Popen(["node", str(BRIDGE)], cwd=str(REPO), stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8")

        def close():
            node.stdin.close()
            node.wait(timeout=60)
            node.stdout.close()
        self.addCleanup(close)
        self.ran = []

        def send(o):
            node.stdin.write(json.dumps(o) + "\n")
            node.stdin.flush()

        def call(tool, args=None):
            send({"tool": tool, "args": args or {}})
            while True:
                line = node.stdout.readline()
                self.assertTrue(line, "the connector stopped")
                m = json.loads(line)
                if "done" in m:
                    return m["done"]
                sql = m["q"]
                for i in range(1, len(m["p"]) + 1):
                    sql = sql.replace(f"${i}::", "%s::")
                self.ran.append(m["q"])
                try:
                    send({"r": self.runner().c.execute(sql, m["p"]).fetchone()[0]})
                except psycopg.Error as e:
                    send({"err": e.sqlstate})
        return call

    # ---- the tests
    def test_1_the_connector_login_can_run_no_posting_or_admin_function(self):
        for f in NEVER:
            self.assertFalse(self.may(f), f)
        for sql, args in (("select public.my_community_posts()", ()), ("select public.my_community_post_withdraw(%s)", (pid("r"),)),
                          ("select public.admin_community_posting_set(true)", ())):
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                self.runner().one(sql, *args)

    def test_2_a_connected_ai_token_is_refused_by_every_call_of_the_person(self):
        self.seed()
        d = self.db.as_(ANA).c
        d.execute("select set_config('request.jwt.claims', '', false)")
        self.assertIn("posts", d.execute("select public.my_community_posts()").fetchone()[0], "control: the person themselves can")
        d.execute("select set_config('request.jwt.claims', %s, false)", (json.dumps({"sub": ANA, "role": "authenticated", "client_id": "rgc_ai"}),))
        version = str(uuid.uuid4())
        for sql, args in (("select public.my_community_profile_set('ai-handle', 'AI')", ()),
                          ("select public.my_community_post_recipe(%s::jsonb)", (json.dumps({}),)),
                          ("select public.my_community_post_film(%s)", (version,)),
                          ("select public.my_community_post_withdraw(%s)", (pid("r"),)),
                          ("select public.my_community_posts()", ())):
            with self.assertRaises(psycopg.Error) as caught:
                d.execute(sql, args or None)
            self.assertIn("connected AI", str(caught.exception), sql)
        self.assertEqual(self.owner("select count(*) from public.community_posts").fetchone()[0], 8, "nothing was posted or changed")

    def test_3_as_the_migrations_leave_it(self):
        self.seed()
        have = [self.may(f) for f in READS]
        r = self.connector()("community_feed")
        if not all(have):
            print(f"\nFINDING: connect_runner EXECUTE on community_feed, community_profile = {have}; the connector answers 'not available' until the SQL owner grants it.", file=sys.stderr)
            self.assertTrue(r["isError"])
            self.assertEqual(r["code"], "unavailable")
            self.assertNotIn("Public film", json.dumps(r))
            self.assertNotIn("database text", json.dumps(r))
        else:
            self.assertFalse(r.get("isError"), r["text"])

    def test_4_public_posts_only_through_the_real_connector(self):
        self.seed()
        for f in READS:
            self.owner(f"grant execute on function {f} to connect_runner")      # THROWAWAY DATABASE ONLY (see the top)
        call = self.connector()
        feed = call("community_feed")
        self.assertFalse(feed.get("isError"), feed["text"])
        self.assertEqual([c["title"] for c in feed["data"]["cards"]], ["Public film", "Public recipe", "Public video"])
        self.assertEqual(feed["data"]["cards"][0], {"title": "Public film", "kind": "film", "by": "ana-maps", "link": f"https://ryagram.com/film/?s={self.slug}"})
        self.assertEqual(feed["data"]["cards"][1]["link"], f"https://ryagram.com/community/profile/?h=ana-maps#{pid('r')}")
        self.assertEqual([c["title"] for c in call("community_feed", {"kind": "recipe"})["data"]["cards"]], ["Public recipe"])
        profile = call("community_profile", {"handle": "Ana-Maps"})
        self.assertEqual([c["title"] for c in profile["data"]["cards"]], ["Public film", "Public recipe"])
        self.assertTrue(call("community_profile", {"handle": "ryagram"})["data"]["official"])
        self.assertEqual(call("community_profile", {"handle": "nobody-here"})["code"], "not_found")
        for r in (feed, profile):
            for hidden in ("WAITING-TITLE", "ADMIN-HIDDEN-TITLE", "WITHDRAWN-TITLE", "REPORT-HIDDEN-TITLE", "UNPUBLISHED-PAGE-TITLE"):
                self.assertNotIn(hidden, json.dumps(r))
        self.assertTrue(self.ran and all("public.community_feed(" in q or "public.community_profile(" in q for q in self.ran), self.ran)


if __name__ == "__main__":
    unittest.main()
