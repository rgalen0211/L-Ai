"""COMMUNITY VERSION 1, SERVER HALF (migrations/20261221000100_community_posts.sql, CC1 draft owned by BUILDER 12-21; NOT APPLIED) on a local Postgres with
every migration (the shared template: supabase_stub.sql + every file in migrations/). Ports CC1's functional checks (proposals/CC1-COMMUNITY-V1-1221.md
section 5, D:/Ryagram-scratch/CC1/tools-1215/community_v1_checks.py) into the repo, and adds: the seed's posts page through the feed's "Load more"; a seed
video key that is not a YouTube id is refused in words; connect_runner reads the feed and a profile and holds no other Community call; and the JS/SQL parity of the listing rules.
Run from the repo root with TEMP/TMP on D:: <pgvenv>/Scripts/python -m unittest supabase/tests/test_community_posts_1221.py -v

People (invented): Ryan (admin, core.RYAN), Ann and Ben (active), a waiting account. Every name, title and summary here is invented.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_compilations_for_everyone as comp  # noqa: E402

RYAN = core.RYAN
ANN, BEN, WAIT = (str(uuid.UUID(int=i)) for i in (0xA2, 0xA3, 0xA4))
REPO = Path(os.environ.get("COMMUNITY_REPO_ROOT") or core.ROOT.parent)        # the mutant runner tests a scratch copy of supabase/ only: it points here at the tree
CHECK = core.ROOT / "live-steps" / "120_community_posts_check.sql"
UNDO = core.ROOT / "rollbacks" / "20261221000100_community_posts_rollback.sql"
SEED = json.loads((REPO / "community-source" / "community-seed-1221.json").read_text(encoding="utf-8"))
CAP = "Community takes films up to 1080p, 120 seconds and 50 MB"
setUpModule = comp.setUpModule


def listing(title="Quiet hellos", summary="Finds the moments people say hello and joins them with short cuts.", **kw):
    rec = {"schema": "ryagram.recipe/0", "name": "Quiet hellos", "slots": [{"id": "source-1", "label": "Your videos", "accepts": "video", "multiple": True}],
           "find": {"op": "words", "text": "hello", "unit": "words", "slots": ["source-1"]}}
    rec.update(kw.pop("recipe_extra", {}))
    out = {"schema": "ryagram.community-listing/0", "title": title, "summary": summary,
           "licence": {"id": "CC0-1.0", "declared": True, "words": "1206a"}, "preview": None, "recipe": rec}
    out.update(kw)
    return out


class CommunityPosts(unittest.TestCase):
    d, admin = comp.Compilations.d, comp.Compilations.admin

    def setUp(self):
        comp.Compilations.setUp(self)
        for u in (ANN, BEN, WAIT):
            self.d().execute("insert into auth.users (id, email_confirmed_at) values (%s, now())", (u,))
        for u, s in ((ANN, "active"), (BEN, "active"), (WAIT, "waiting")):
            self.d().execute("insert into public.account_status (user_id, status, source) values (%s, %s, 'signup') "
                             "on conflict (user_id) do update set status = excluded.status", (u, s))

    def tearDown(self):
        comp.Compilations.tearDown(self)

    # ------------------------------------------------------------------ helpers
    def call(self, who, sql, *a, ai=False):
        """(value, None) or (None, the server's first line). who None = a visitor (anon)."""
        c = self.db.c
        c.execute("reset role")
        claims = json.dumps({"sub": who, "role": "authenticated", **({"client_id": "x"} if ai else {})}) if who else ""
        c.execute("select set_config('request.jwt.claim.sub', %s, false), set_config('request.jwt.claims', %s, false)", (who or "", claims))
        c.execute("set role authenticated" if who else "set role anon")
        try:
            return c.execute(sql, a).fetchone()[0], None
        except psycopg.Error as e:
            return None, e.diag.message_primary
        finally:
            c.execute("reset role")
            c.execute("select set_config('request.jwt.claim.sub', '', false), set_config('request.jwt.claims', '', false)")

    def ok(self, who, sql, *a, **kw):
        v, e = self.call(who, sql, *a, **kw)
        self.assertIsNone(e, sql)
        return v

    def refused(self, who, sql, *a, **kw):
        v, e = self.call(who, sql, *a, **kw)
        self.assertIsNotNone(e, f"expected a refusal: {sql} -> {v}")
        return e

    def su(self, sql, *a):
        """As the owner of the tables: one value back, or None for a statement that returns no rows."""
        cur = self.db.as_(None).c.execute(sql, a)
        if cur.description is None:
            return None
        row = cur.fetchone()
        return row[0] if row and len(row) == 1 else row

    def feed(self, who=None, **kw):
        args = ", ".join(f"{k} => %s" for k in kw)
        return self.call(who, f"select community_feed({args})", *kw.values())[0] or []

    def ids(self, who=None):
        return {x["id"] for x in self.feed(who)}

    def seed(self):
        return self.ok(RYAN, "select admin_community_seed(%s::jsonb)", json.dumps(SEED))

    def open_with_profiles(self):
        self.ok(RYAN, "select admin_community_posting_set(true)")
        self.ok(ANN, "select my_community_profile_set('ann-makes', 'Ann', 'I make short films.')")
        self.ok(BEN, "select my_community_profile_set('ben-cuts', 'Ben')")

    def post(self, who=ANN, review=False, **kw):
        return self.call(who, "select my_community_post_recipe(%s::jsonb, %s)", json.dumps(listing(**kw)), review)

    def film(self, owner, uploaded=False, published=True, w=1280, h=720, secs=60, size=30_000_000):
        """A finished film with its final video, receipt, thumbnail and film page, written as the owner of the tables (triggers off)."""
        p, v, ds, j1, j2, j3 = (str(uuid.uuid4()) for _ in range(6))
        d = self.d()
        d.execute("set session_replication_role = replica")
        try:
            d.execute("insert into public.projects (id, owner_id, title) values (%s, %s, 'Rivers by year')", (p, owner))
            if uploaded:
                d.execute("insert into public.datasets (id, owner_id, name) values (%s, %s, 'mine')", (ds, owner))
            d.execute("insert into public.versions (id, owner_id, project_id, number, state, dataset_id) values (%s, %s, %s, 1, 'complete', %s)",
                      (v, owner, p, ds if uploaded else None))
            for j, jt in ((j1, "contact_sheet"), (j2, "preview")):
                d.execute("insert into public.jobs (id, owner_id, project_id, version_id, job_type, story, story_sha256, state) values (%s,%s,%s,%s,%s,'{}',%s,'complete')",
                          (j, owner, p, v, jt, "0" * 64))
            d.execute("insert into public.jobs (id, owner_id, project_id, version_id, job_type, story, story_sha256, state, sheet_job_id, preview_job_id, approved_by, "
                      "approved_at, ended_at) values (%s,%s,%s,%s,'final_render','{}',%s,'complete',%s,%s,%s,now(),now())", (j3, owner, p, v, "0" * 64, j1, j2, owner))
            for k in ("final_video", "receipt", "thumbnail"):
                d.execute("insert into public.artifacts (owner_id, project_id, version_id, job_id, kind, storage_path, mime, bytes, sha256, width, height, duration_s) "
                          "values (%s,%s,%s,%s,%s,%s,'video/mp4',%s,%s,%s,%s,%s)",
                          (owner, p, v, j3, k, f"{owner}/{v}/{k}", size if k == "final_video" else 1, "0" * 64, w, h, secs))
            d.execute("insert into public.film_pages (version_id, owner_id, slug, title, summary, published) values (%s, %s, %s, 'Rivers by year', '{}', %s)",
                      (v, owner, (v.replace("-", "") + "ab")[:22], published))
        finally:
            d.execute("set session_replication_role = origin")
        return v

    # ------------------------------------------------------------------ the check, the closed switch, the seed, the public reads
    def test_closed_at_first_and_the_seed_is_admin_only_safe_to_repeat_and_public(self):
        self.assertEqual(self.su(CHECK.read_text(encoding="utf-8")), True, "120 check true after the file")
        self.assertIs(self.su("select posts_open from ryagram_private.community_post_rules"), False, "posting starts CLOSED")
        self.assertEqual(self.feed(), [], "feed empty before the seed")
        self.assertIn("not open yet", self.post()[1])
        self.assertEqual(len(SEED), 8)
        self.assertIn("Only an admin", self.refused(BEN, "select admin_community_seed(%s::jsonb)", json.dumps(SEED)))
        self.assertEqual(self.seed(), {"added": 8, "skipped": 0, "waiting_review": 0})
        self.assertEqual(self.seed(), {"added": 0, "skipped": 8, "waiting_review": 0}, "a second run skips all 8")
        f = self.feed()
        self.assertEqual(len(f), 8)
        self.assertTrue(all(x["handle"] == "ryagram" and x["official"] for x in f))
        vids = [x for x in f if x["kind"] == "video"]
        self.assertEqual(len(vids), 3)
        self.assertTrue(all(x["item_kind"] == "media" and len(x["youtube_id"]) == 11 and x["credit"] for x in vids))
        rid = next(x["id"] for x in f if x["kind"] == "recipe")
        self.assertTrue(self.ok(None, "select community_recipe(%s)", rid)["schema"].startswith("ryagram.recipe/"), "a visitor gets a public recipe file")
        prof = self.ok(None, "select community_profile('Ryagram')")
        self.assertTrue(prof["official"])
        self.assertEqual(len(prof["posts"]), 8)
        self.assertIsNone(self.ok(None, "select community_profile('nobody-here')"))

    def test_the_seeds_posts_page_through_load_more_and_a_bad_video_key_is_refused_in_words(self):
        self.seed()
        seen, before = [], None
        for _ in range(10):                                        # pages of 3, as "Load more" asks: p_before = the last card's time
            page = self.feed(p_limit=3, **({"p_before": before} if before else {}))
            if not page:
                break
            seen += [x["id"] for x in page]
            before = page[-1]["at"]
        self.assertEqual(len(seen), 8, "every seed post is reached by Load more (equal times would skip some)")
        self.assertEqual(len(set(seen)), 8)
        bad = [{"kind": "video", "key": "short-id", "title": "A Ryagram video", "credit": "Ryagram"}]
        self.assertEqual(self.refused(RYAN, "select admin_community_seed(%s::jsonb)", json.dumps(bad)),
                         "Seed video video:short-id needs the 11-character YouTube id as its key.")

    # ------------------------------------------------------------------ profiles
    def test_profiles(self):
        self.ok(RYAN, "select admin_community_posting_set(true)")
        self.assertIn("Only an admin", self.refused(ANN, "select admin_community_posting_set(true)"))
        self.assertIn("profile first", self.post()[1])
        self.refused(ANN, "select my_community_profile_set('ryagram', 'Ann')")
        self.refused(ANN, "select my_community_profile_set('a', 'Ann')")
        self.refused(ANN, "select my_community_profile_set('ann-makes', 'Ann', 'see https://x.example')")
        self.assertEqual(self.ok(ANN, "select my_community_profile_set('Ann-Makes', 'Ann', 'I make short films.')")["handle"], "ann-makes")
        self.assertIn("taken", self.refused(BEN, "select my_community_profile_set('ann-makes', 'Ben')"))
        self.ok(BEN, "select my_community_profile_set('ben-cuts', 'Ben')")
        self.refused(WAIT, "select my_community_profile_set('waiter', 'W')")
        self.refused(ANN, "select my_community_profile_set('ann-ai', 'Ann')", ai=True)
        self.refused(None, "select my_community_posts()")

    # ------------------------------------------------------------------ recipes
    def test_recipes_clean_refused_blocked_and_review(self):
        self.seed()
        self.open_with_profiles()
        v, e = self.post()
        self.assertEqual(v["status"], "public", e)
        bad = {
            "web address": listing(summary="Finds hellos, see https://x.example for more."),
            "email": listing(summary="Finds hellos; write to a" + "\x40" + "b.example ok"),
            "path": listing(recipe_extra={"note": "C:/Users/me/clip"}),
            "media file": listing(recipe_extra={"note": "uses clip.mp4 here"}),
            "episode": listing(summary="Finds hellos in s01e02 and more of them."),
            "invisible": listing(title="Quiet\u200bhellos"),
            "song": listing(recipe_extra={"lyrics": "la"}),
            "preview": listing(preview={"kind": "public_domain", "source_id": "x", "credit": "y"}),
            "old declaration": listing(licence={"id": "CC0-1.0", "declared": True, "words": "1201a"}),
            "licence": listing(licence={"id": "MIT", "declared": True, "words": "1206a"}),
            "too big": listing(recipe_extra={"pad": ["x" * 190] * 400}),
            "long phrase": listing(recipe_extra={"find": {"op": "words", "text": "one two three four five six seven eight nine ten eleven", "unit": "words"}}),
            "unknown key": listing(extra=1),
            "not a recipe": listing(recipe_extra={"schema": "other/0"}),
        }
        n0 = self.su("select count(*) from public.community_posts")
        for name, lst in bad.items():
            with self.subTest(name):
                self.assertIn("cannot be posted", self.refused(ANN, "select my_community_post_recipe(%s::jsonb)", json.dumps(lst)))
        self.assertEqual(self.su("select count(*) from public.community_posts"), n0, "no refused recipe was saved")
        self.su("insert into ryagram_private.community_blocked_names values ('Example Show')")
        self.assertIn("cannot be posted", self.post(summary="Finds every hello in the example-show clips.")[1], "a blocked name, folded")
        for name, summary in {"trademark sign": "Finds hellos (tm) in your own videos.", "show word": "Finds hellos in the official clips you made.",
                              "quoted title": 'Finds hellos like "A Big Day" in your clips.', "capitalised names": "Finds hellos from Big Town Players in your clips."}.items():
            with self.subTest(name):
                self.assertEqual(self.post(summary=summary)[0]["status"], "waiting_review")
        v, _ = self.post(title="Page says review", review=True)
        self.assertEqual(v["status"], "waiting_review", "the page's own needs_review is kept")
        self.assertNotIn(v["id"], self.ids())
        self.ok(RYAN, "select admin_community_post_set(%s, 'public', 'checked')", v["id"])
        self.assertIn(v["id"], self.ids(), "Ryan approves a waiting post")

    # ------------------------------------------------------------------ reports and copyright (114/117 unchanged)
    def test_reports_and_copyright_work_on_posts(self):
        self.open_with_profiles()
        pid = self.post()[0]["id"]
        self.assertTrue(self.ok(BEN, "select my_community_report_add('recipe', %s, 'minor', null)", pid)["hidden"], "an urgent report hides at once")
        self.assertNotIn(pid, self.ids())
        self.assertNotIn(pid, {x["id"] for x in self.ok(None, "select community_profile('ann-makes')")["posts"]})
        self.assertIsNone(self.ok(None, "select community_recipe(%s)", pid))
        self.assertTrue(any(p["id"] == pid and p["hidden"] for p in self.ok(ANN, "select my_community_posts()")["posts"]), "Ann sees it is hidden")
        self.assertIn("decide it there", self.refused(RYAN, "select admin_community_post_set(%s, 'public', null)", pid))
        self.ok(RYAN, "select admin_community_item_decide('recipe', %s, 'keep')", pid)
        self.assertIn(pid, self.ids(), "report kept: shown again")
        owner = next(p for p in self.ok(RYAN, "select admin_community_posts()") if p["id"] == pid)["owner_id"]
        self.assertEqual(owner, ANN, "the admin list gives the owner for a copyright case")
        today = self.su("select ryagram_private.community_today()")      # U.S. Eastern, as the server compares: current_date is UTC here, already tomorrow in the evening
        self.ok(RYAN, "select admin_community_copyright_hold('recipe', %s, %s::date, true, null, %s::uuid, null)", pid, today, owner)
        self.assertNotIn(pid, self.ids(), "a copyright hold hides it")
        self.refused(RYAN, "select admin_community_item_decide('recipe', %s, 'keep')", pid)

    # ------------------------------------------------------------------ admin hide, the owner's take-down
    def test_admin_hide_and_the_owners_take_down(self):
        self.open_with_profiles()
        pid = self.post()[0]["id"]
        self.ok(RYAN, "select admin_community_post_set(%s, 'hidden_by_admin', 'off topic')", pid)
        self.assertNotIn(pid, self.ids())
        self.refused(ANN, "select admin_community_post_set(%s, 'public', null)", pid)
        self.ok(RYAN, "select admin_community_post_set(%s, 'public', null)", pid)
        self.assertIn(pid, self.ids())
        self.refused(BEN, "select my_community_post_withdraw(%s)", pid)
        self.ok(ANN, "select my_community_post_withdraw(%s)", pid)
        self.assertNotIn(pid, self.ids())
        self.refused(RYAN, "select admin_community_post_set(%s, 'public', null)", pid)

    # ------------------------------------------------------------------ films
    def test_films_published_ryagram_data_only_once_and_under_the_size_cap(self):
        self.open_with_profiles()
        f1, f2, f3 = self.film(ANN), self.film(ANN, uploaded=True), self.film(ANN, published=False)
        v = self.ok(ANN, "select my_community_post_film(%s::uuid, null, 'Rivers drawn year by year.')", f1)
        self.assertEqual(v["status"], "public")
        card = next(x for x in self.feed() if x["id"] == v["id"])
        self.assertEqual((card["kind"], card["item_kind"], len(card["film_slug"])), ("film", "media", 22))
        self.assertIn("already posted", self.refused(ANN, "select my_community_post_film(%s::uuid)", f1))
        self.assertIn("data you uploaded", self.refused(ANN, "select my_community_post_film(%s::uuid)", f2))
        self.assertIn("Publish", self.refused(ANN, "select my_community_post_film(%s::uuid)", f3))
        self.assertIn("Publish", self.refused(BEN, "select my_community_post_film(%s::uuid)", f1), "someone else's film")
        for name, kw in {"2160p": dict(w=3840, h=2160), "vertical 2160x3840": dict(w=2160, h=3840), "121 seconds": dict(secs=121), "51 MB": dict(size=51_000_000)}.items():
            with self.subTest(name):
                self.assertEqual(self.refused(ANN, "select my_community_post_film(%s::uuid)", self.film(ANN, **kw)),
                                 f"{CAP}. Make a shorter or smaller version of this film to post it.")
        self.assertEqual(self.ok(ANN, "select my_community_post_film(%s::uuid)", self.film(ANN, w=1920, h=1080, secs=120, size=50_000_000))["status"], "public",
                         "exactly at the cap posts")
        self.assertEqual(self.ok(ANN, "select my_community_post_film(%s::uuid)", self.film(ANN, w=1080, h=1920))["status"], "public", "vertical 1080x1920 posts")
        self.su("update public.film_pages set published = false where version_id = %s", f1)
        self.assertNotIn(v["id"], self.ids(), "unpublishing the page takes the post off the feed")

    def test_a_film_without_recorded_size_is_held_to_the_file_size_and_recorded_values_to_the_full_cap(self):
        """Ryan 12-21: the worker records no width, height or duration_s yet. Not recorded: 50 MB of bytes decides. Recorded: the full cap."""
        self.open_with_profiles()
        none = dict(w=None, h=None, secs=None)
        cap = f"{CAP}. Make a shorter or smaller version of this film to post it."
        post = "select my_community_post_film(%s::uuid)"
        self.assertEqual(self.ok(ANN, post, self.film(ANN, **none, size=50_000_000))["status"], "public", "nothing recorded, exactly 50 MB: posts")
        self.assertEqual(self.refused(ANN, post, self.film(ANN, **none, size=50_000_001)), cap, "nothing recorded, one byte over 50 MB")
        self.assertEqual(self.refused(ANN, post, self.film(ANN, w=None, h=None, secs=121)), cap, "a recorded length is still held to 120 s")
        self.assertEqual(self.refused(ANN, post, self.film(ANN, w=3840, h=2160, secs=None)), cap, "a recorded picture size is still held to 1080")
        self.assertEqual(self.refused(ANN, post, self.film(ANN, w=1920, h=1080, secs=60, size=50_000_001)), cap, "all recorded and fine, file too big")

    def test_the_admin_list_puts_waiting_posts_first_even_under_the_limit(self):
        self.open_with_profiles()
        waiting = self.post(title="Older and waiting", review=True)[0]["id"]
        newer = self.post(title="Newer and public")[0]["id"]
        self.assertEqual([p["id"] for p in self.ok(RYAN, "select admin_community_posts(null, 1)")], [waiting])
        self.assertEqual([p["id"] for p in self.ok(RYAN, "select admin_community_posts()")], [waiting, newer])

    # ------------------------------------------------------------------ limits and access
    def test_ten_posts_a_day_and_closed_tables_and_no_posting_for_connect_runner(self):
        self.open_with_profiles()
        errs = [self.post(title=f"Hellos number {i}")[1] for i in range(11)]
        self.assertEqual(sum(e is None for e in errs), 10)
        self.assertIn("Try again tomorrow", errs[-1])
        self.assertIs(self.su("select has_table_privilege('anon','public.community_posts','select') or has_table_privilege('authenticated','public.community_profiles','select')"), False)
        if self.su("select exists (select 1 from pg_roles where rolname = 'connect_runner')"):
            for fn in ("my_community_profile_set(text,text,text)", "my_community_post_recipe(jsonb,boolean)", "my_community_post_film(uuid,text,text)",
                       "my_community_post_withdraw(text)", "my_community_posts()", "admin_community_seed(jsonb)", "admin_community_post_set(text,text,text)"):
                with self.subTest(fn):
                    self.assertIs(self.su("select has_function_privilege('connect_runner', %s, 'execute')", "public." + fn), False)
        else:
            self.fail("connect_runner is not in the template: the connected-AI role check did not run")

    def runner(self, sql, *a):
        """(value, None, None) or (None, SQLSTATE, the server's first line), called AS connect_runner with no person signed in, as the connector does."""
        c = self.db.as_(None).c
        c.execute("select set_config('request.jwt.claims', '', false)")
        c.execute("set role connect_runner")
        try:
            return c.execute(sql, a).fetchone()[0], None, None
        except psycopg.Error as e:
            return None, e.sqlstate, e.diag.message_primary
        finally:
            c.execute("reset role")

    def test_connect_runner_reads_the_feed_and_a_profile_and_nothing_else_of_community(self):
        self.seed()
        self.open_with_profiles()
        shown = self.post()[0]["id"]
        waiting = self.post(title="Waiting hellos", review=True)[0]["id"]
        feed, _, e = self.runner("select public.community_feed()")
        self.assertIsNone(e, "the feed is allowed for connect_runner")
        self.assertEqual({x["id"] for x in feed}, self.ids(), "the same public posts a visitor sees")
        self.assertIn(shown, {x["id"] for x in feed})
        self.assertNotIn(waiting, {x["id"] for x in feed})
        prof, _, e = self.runner("select public.community_profile('ann-makes')")
        self.assertIsNone(e, "a profile is allowed for connect_runner")
        self.assertEqual([x["id"] for x in prof["posts"]], [shown])
        for sql in ("select public.my_community_posts()", "select public.my_community_post_withdraw('x')", "select public.admin_community_posts()"):
            with self.subTest(sql):
                _, state, said = self.runner(sql)
                self.assertEqual(state, "42501", said)
                self.assertIn("permission denied for function", said, "refused by the missing grant, not by a check inside the function")
        mine = self.su("select coalesce(jsonb_agg(p.proname), '[]') from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public' "
                       "and (starts_with(p.proname, 'my_community_') or starts_with(p.proname, 'admin_')) and has_function_privilege('connect_runner', p.oid, 'execute')")
        self.assertEqual(mine, [], "no my_community_* and no admin_* function at all")
        self.assertGreaterEqual(self.su("select count(*) from pg_proc where pronamespace = 'public'::regnamespace and (starts_with(proname, 'my_community_') or starts_with(proname, 'admin_'))"), 10)

    # ------------------------------------------------------------------ the undo
    def test_the_undo_refuses_while_people_have_posts_then_works_with_only_the_seed(self):
        self.seed()
        self.open_with_profiles()
        self.post()
        before = self.su("select count(*) from public.community_posts")
        c = self.d()
        with self.assertRaises(psycopg.Error) as cm:
            c.execute(UNDO.read_text(encoding="utf-8"))
        c.execute("rollback")
        self.assertIn("undoing would delete them", cm.exception.diag.message_primary)
        self.assertEqual(self.su("select count(*) from public.community_posts"), before, "nothing changed")
        c.execute("set session_replication_role = replica")
        c.execute("delete from public.community_posts where seed_key is null")
        c.execute("delete from public.community_profiles where not official")
        c.execute("set session_replication_role = origin")
        c.execute(UNDO.read_text(encoding="utf-8"))
        self.assertIs(self.su(CHECK.read_text(encoding="utf-8")), False, "with only the seed left the undo works; the check says false")

    # ------------------------------------------------------------------ JS / SQL parity of the listing rules
    def test_parity_every_listing_of_the_rules_test_gets_the_same_status_and_rule_names_in_js_and_sql(self):
        node = shutil.which("node")
        self.assertIsNotNone(node)
        tmp = Path(tempfile.mkdtemp(prefix="parity-", dir=os.environ.get("TEMP")))
        cap = tmp / "listings.jsonl"
        env = {**os.environ, "COMMUNITY_RULES_CAPTURE": str(cap)}
        p = subprocess.run([node, "--test", "tests/community-rules-1206.test.mjs"], cwd=str(REPO), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(p.returncode, 0, p.stdout[-2000:])
        q = subprocess.run([node, "tests/community_rules_parity_1221.mjs", str(cap)], cwd=str(REPO), capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(q.returncode, 0, q.stderr)
        js = [json.loads(x) for x in q.stdout.splitlines() if x]
        self.assertGreaterEqual(len(js), 60, "the rules test's listings were captured")
        for name in ("Zorblax Chronicles", "Captain Pellwick"):
            self.su("insert into ryagram_private.community_blocked_names values (%s)", name)
        diffs, unsendable = [], 0
        for r in js:
            if "\\u0000" in r["listing"]:                          # Postgres jsonb cannot hold NUL: such a listing never reaches the server
                unsendable += 1
                self.assertEqual(r["status"], "refused", "the page refuses a NUL too")
                continue
            s = self.su("select ryagram_private.community_listing_check(%s::jsonb)", r["listing"])
            got = (s["status"], sorted(x["rule"] for x in s["problems"]), sorted(x["rule"] for x in s["review"]))
            if got != (r["status"], r["problems"], r["review"]):
                diffs.append({"listing": r["listing"][:160], "js": (r["status"], r["problems"], r["review"]), "sql": got})
        print(f"\nparity: {len(js)} listings, {len(js) - unsendable - len(diffs)} same, {unsendable} cannot reach the server (NUL), {len(diffs)} differ")
        self.assertEqual(diffs, [], json.dumps(diffs[:5], indent=1))


if __name__ == "__main__":
    unittest.main()
