"""THE DRAFT'S LOOK IN THE FINAL FILM (migrations/20261218000100) on a local Postgres with the 2B ledger and PIPE-1 orders. RENDERER, 2026-12-18 (Ryan's line after CC1's 12-17 look-keys check).

Run from supabase/tests with TEMP/TMP on D: (about 1 GB a run; kill the pgserver it leaves by PID):
    <pgvenv>/Scripts/python -B -m unittest test_film_look_in_story -v

What it proves, each with the opposite case beside it
  * all fifteen look keys of a draft reach the story a contact sheet is made from: the nine base keys land in sequence.theme and sequence.style_overrides.*, the six film controls land
    on every clip's transition, every TITLE clip's fade and align, and the settings.state_insets of every MAP render clip (a bar clip gets no insets, a render clip gets no title fade)
  * the job's story and its sha are the version's, and the sheet, the preview and the final render of one look all carry the same sha (the ladder still holds)
  * a draft with no look changes nothing: the job's story is the saved story, byte for byte
  * values the film already had and the look does not set stay (a title's own fade when only align is set; a clip's own seconds when only the kind is set)
  * taking a setting back (unset) puts the film's own value back on the next job; a story the person or the AI saved meanwhile (set_story) is the new base and is not overwritten
  * a final render NEVER changes the story: when the look changed after the preview, it is refused in plain words and nothing is written; with the look unchanged it goes through
  * a finished version is left as saved (a look never rewrites a film that was already made)
  * the six film-control rows are no longer stand-ins; the desktop twin (tools/maker_live.py) lists the same fifteen keys
  * the rollback puts submit_job_for back as 20261123000300 had it (cap and blocked views stay) and drops the look objects
  MUST-FAIL: the scenarios are run again with apply_draft_look planted out (no merge), planted to ignore the base (an unset leaves the old value) and planted to let a final render change the story; each must FAIL there.
"""
import json
import re
import sys
import unittest
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_2b_credits as credits  # noqa: E402

RYAN = core.RYAN
MIG = core.ROOT / "migrations" / "20261218000100_draft_look_in_final_film.sql"
RB = core.ROOT / "rollbacks" / "20261218000100_draft_look_in_final_film_rollback.sql"
REPO = core.ROOT.parent
CASES = json.loads((REPO / "tests" / "edit-op-cases.json").read_text(encoding="utf-8"))
ALL_FIFTEEN = {
    "network.color": "#aa0001", "network.base_color": "#aa0002", "network.context_color": "#aa0003", "state.fill": "#aa0004", "page.background": "#101010",
    "choropleth.low": "#aa0005", "choropleth.high": "#aa0006", "state.outline_width": 2, "sequence.theme": "light",
    "sequence.transition": "fade", "sequence.transition_seconds": 1.5, "title.fade": 1.2, "title.align": "left", "layout.insets": False, "state.perimeter_glow": 0.4,
}
SAME_WORDS = "The look changed after the preview was made"


def film():
    return {"schema": 1, "engine": "sequence", "name": "t", "sequence": {"canvas": [1920, 1080], "fps": 30, "theme": "dark", "clips": [
        {"kind": "title", "id": "intro", "seconds": 4, "headline": "Hello", "fade": 0.3},
        {"kind": "render", "id": "m1", "dataset": "test_standard", "view": "map", "transition": {"kind": "crossfade", "seconds": 0.7}},
        {"kind": "render", "id": "b1", "dataset": "test_standard", "view": "bars"}]}}


def setUpModule():
    credits.setUpModule()
    core.setUpModule()


class FilmLook(unittest.TestCase):
    tearDown = credits.Ledger.tearDown

    def setUp(self):
        credits.Ledger.setUp(self)
        self.admin("update ops_settings set queue_cap_per_owner = 50 returning 1")
    admin, grant, submit, settle = credits.Ledger.admin, credits.Ledger.grant, credits.Ledger.submit, credits.Ledger.settle

    # ---------------------------------------------------------------- helpers
    def make(self, story=None):
        d = self.db.as_(RYAN)
        pid = d.one("insert into projects (title) values ('p') returning id")
        vid = d.one("select id from create_version(%s)", pid)
        d.one("update versions set story_spec = %s::jsonb where id = %s returning id", json.dumps(story or film()), vid)
        return pid, vid

    def look(self, pid, look):
        self.admin("insert into edit_drafts (project_id, mode, owner_id, state) values (%s, 'data', %s, %s::jsonb) "
                   "on conflict (project_id, mode) do update set state = excluded.state returning 1", pid, RYAN, json.dumps({"look": look}))

    def story_of(self, vid):
        s = self.admin("select story_spec from versions where id = %s", vid)
        return s if isinstance(s, dict) else json.loads(s)

    def job_story(self, job):
        s = self.admin("select story from jobs where id = %s", job)
        return s if isinstance(s, dict) else json.loads(s)

    def made(self, vid, kind):
        """A job that has finished, so the next one of its kind is not 'already in progress'."""
        job = self.submit(vid, kind)
        self.settle(job, "complete")
        return job

    def ddl(self, sql):
        self.db.as_(None).c.execute(sql)

    @staticmethod
    def clips(story):
        return {c["id"]: c for c in story["sequence"]["clips"]}

    # ---------------------------------------------------------------- scenarios (each also runs against a planted fault)
    def scenario_all_fifteen_reach_the_story(self):
        pid, vid = self.make()
        self.look(pid, ALL_FIFTEEN)
        job = self.submit(vid, "contact_sheet")
        s = self.job_story(job)
        so = s["sequence"]["style_overrides"]
        self.assertEqual(s["sequence"]["theme"], "light")
        self.assertEqual(so["network"], {"color": "#aa0001", "base_color": "#aa0002", "context_color": "#aa0003"})
        self.assertEqual(so["state"], {"fill": "#aa0004", "outline_width": 2, "perimeter_glow": 0.4})
        self.assertEqual(so["page"], {"background": "#101010"})
        self.assertEqual(so["choropleth"], {"low": "#aa0005", "high": "#aa0006"})
        c = self.clips(s)
        for cid in ("intro", "m1", "b1"):
            self.assertEqual(c[cid]["transition"], {"kind": "fade", "seconds": 1.5}, cid)
        self.assertEqual((c["intro"]["fade"], c["intro"]["align"]), (1.2, "left"))
        self.assertNotIn("fade", c["m1"])
        self.assertNotIn("align", c["b1"])
        self.assertIs(c["m1"]["settings"]["state_insets"], False)
        self.assertNotIn("settings", c["b1"])
        self.assertNotIn("settings", c["intro"])
        return vid, job

    def scenario_sha_and_the_ladder(self):
        pid, vid = self.make()
        self.look(pid, {"title.align": "left", "sequence.theme": "light"})
        sheet = self.submit(vid, "contact_sheet")
        self.settle(sheet, "complete")
        prev = self.submit(vid, "preview")
        self.settle(prev, "complete")
        sha_v = self.admin("select story_sha256 from versions where id = %s", vid)
        self.assertEqual(self.admin("select story_sha256 from jobs where id = %s", sheet), sha_v)
        self.assertEqual(self.admin("select story_sha256 from jobs where id = %s", prev), sha_v)
        self.assertEqual(self.admin("select encode(sha256(convert_to(story::text, 'UTF8')), 'hex') from jobs where id = %s", sheet), sha_v)
        self.grant(500)
        fin = self.submit(vid, "final_render", sheet, prev)
        self.assertEqual(self.job_story(fin), self.job_story(sheet))
        self.assertEqual(self.clips(self.job_story(fin))["intro"]["align"], "left")

    def scenario_no_look_changes_nothing(self):
        pid, vid = self.make()
        job = self.submit(vid, "contact_sheet")
        self.assertEqual(self.job_story(job), film())
        self.look(pid, {})
        job2 = self.submit(vid, "preview")
        self.assertEqual(self.job_story(job2), film())

    def scenario_the_films_own_values_stay(self):
        pid, vid = self.make()
        self.look(pid, {"title.align": "left", "sequence.transition_seconds": 2})
        c = self.clips(self.job_story(self.made(vid, "contact_sheet")))
        self.assertEqual((c["intro"]["fade"], c["intro"]["align"]), (0.3, "left"))           # its own fade stays; only align was set
        self.assertEqual(c["m1"]["transition"], {"kind": "crossfade", "seconds": 2})          # its own kind stays (it was crossfade)
        self.assertEqual(c["intro"]["transition"], {"kind": "crossfade", "seconds": 2})       # no own kind: the gentlest, a crossfade
        self.look(pid, {"sequence.transition": "cut"})
        c = self.clips(self.job_story(self.made(vid, "preview")))
        self.assertEqual(c["m1"]["transition"], {"kind": "cut", "seconds": 0.7})              # the film's own seconds stay when only the kind is set

    def scenario_unset_puts_the_films_own_back(self):
        pid, vid = self.make()
        self.look(pid, {"page.background": "#101010", "title.fade": 1.9, "layout.insets": True})
        self.made(vid, "contact_sheet")
        self.assertEqual(self.story_of(vid)["sequence"]["style_overrides"]["page"]["background"], "#101010")
        self.look(pid, {})
        job = self.made(vid, "preview")
        self.assertEqual(self.job_story(job), film())
        self.assertEqual(self.story_of(vid), film())

    def scenario_a_story_saved_meanwhile_is_the_new_base(self):
        pid, vid = self.make()
        self.look(pid, {"title.align": "left"})
        self.made(vid, "contact_sheet")
        newer = film()
        newer["name"] = "newer"
        newer["sequence"]["clips"][0]["headline"] = "A newer headline"
        self.admin("update versions set story_spec = %s::jsonb where id = %s returning 1", json.dumps(newer), vid)
        s = self.job_story(self.made(vid, "preview"))
        self.assertEqual(s["name"], "newer")
        self.assertEqual(self.clips(s)["intro"]["headline"], "A newer headline")
        self.assertEqual(self.clips(s)["intro"]["align"], "left")
        self.look(pid, {})
        back = self.job_story(self.made(vid, "preview"))
        self.assertEqual(back["name"], "newer")
        self.assertNotIn("align", self.clips(back)["intro"])

    def scenario_a_final_render_never_changes_the_story(self):
        pid, vid = self.make()
        self.grant(500)
        sheet = self.submit(vid, "contact_sheet")
        self.settle(sheet, "complete")
        prev = self.submit(vid, "preview")
        self.settle(prev, "complete")
        self.look(pid, {"page.background": "#202020"})                      # changed AFTER the preview
        before = self.admin("select story_sha256 from versions where id = %s", vid)
        with self.assertRaises(psycopg.Error) as cm:
            self.db.as_(RYAN).one("select id from submit_job(%s, 'final_render', '{}', %s, %s)", vid, sheet, prev)
        self.assertIn(SAME_WORDS, str(cm.exception))
        self.assertEqual(self.admin("select story_sha256 from versions where id = %s", vid), before)
        self.assertEqual(self.admin("select count(*) from jobs where version_id = %s and job_type = 'final_render'", vid), 0)
        self.look(pid, {})
        fin = self.submit(vid, "final_render", sheet, prev)                  # the look as the preview had it: through
        self.assertIsNotNone(fin)

    def scenario_a_finished_version_is_left_as_saved(self):
        pid, vid = self.make()
        self.admin("update versions set state = 'failed' where id = %s returning 1", vid)
        self.look(pid, {"page.background": "#202020"})
        job = self.submit(vid, "contact_sheet")
        self.assertEqual(self.job_story(job), film())

    SCENARIOS = ["all_fifteen_reach_the_story", "sha_and_the_ladder", "no_look_changes_nothing", "the_films_own_values_stay",
                 "unset_puts_the_films_own_back", "a_story_saved_meanwhile_is_the_new_base", "a_final_render_never_changes_the_story",
                 "a_finished_version_is_left_as_saved"]

    def test_scenarios(self):
        for name in self.SCENARIOS:
            with self.subTest(name):
                getattr(self, "scenario_" + name)()

    # ---------------------------------------------------------------- the rows, the twin, the rollback
    def test_the_six_rows_are_no_longer_stand_ins_and_the_twin_lists_the_same_fifteen(self):
        rows = {k: s for k, s in self.db.as_(None).c.execute("select key, stand_in from edit_look_keys").fetchall()}
        self.assertEqual(sorted(rows), sorted(CASES["look_keys"] + CASES["film_look_keys"]))
        self.assertEqual([k for k, s in rows.items() if s], [])
        sys.path.insert(0, str(REPO / "tools"))
        import maker_live  # noqa: PLC0415
        self.assertEqual(sorted(maker_live.LOOK_KEYS), sorted(rows))

    def test_the_rollback_puts_the_old_function_back(self):
        pid, vid = self.make()
        self.look(pid, {"page.background": "#101010"})
        self.ddl(RB.read_text(encoding="utf-8"))
        self.assertIsNone(self.admin("select to_regprocedure('ryagram_private.apply_draft_look(uuid, public.job_type)')"))
        self.assertIsNone(self.admin("select to_regclass('ryagram_private.film_look_applied')"))
        self.assertEqual(self.admin("select count(*) from edit_look_keys where stand_in"), 6)
        job = self.submit(vid, "contact_sheet")
        self.assertEqual(self.job_story(job), film())                         # the old path: the saved story, no look
        src = self.admin("select prosrc from pg_proc where oid = 'ryagram_private.submit_job_for(uuid, uuid, public.job_type, jsonb, uuid, uuid, public.job_state, uuid)'::regprocedure")
        self.assertIn("blocked_view_check", src)
        self.assertIn("queue_cap_check", src)
        self.assertNotIn("apply_draft_look", src)

    # ---------------------------------------------------------------- must-fail: each guard planted out, the scenarios must fail
    def apply_src(self):
        t = MIG.read_text(encoding="utf-8").replace("\r\n", "\n")
        m = re.search(r"create function ryagram_private\.apply_draft_look.*?end \$\$;", t, re.S)
        return m.group(0).replace("create function", "create or replace function", 1)

    def planted(self, old, new):
        src = self.apply_src()
        self.assertIn(old, src, "the plant text must be in the function")
        self.ddl(src.replace(old, new, 1))

    def fails(self, names):
        for n in names:
            with self.assertRaises((AssertionError, KeyError), msg=f"{n} must FAIL (a wrong answer or a missing field, not a database refusal) with the guard planted out"):
                getattr(self, "scenario_" + n)()

    def test_must_fail_no_merge(self):
        self.planted("  merged := ryagram_private.story_with_look(base, look);", "  merged := v.story_spec;")
        self.fails(["all_fifteen_reach_the_story", "sha_and_the_ladder", "the_films_own_values_stay"])

    def test_must_fail_base_ignored(self):
        self.planted("  base := case when la.version_id is not null and la.applied_sha = cur_sha then la.base else v.story_spec end;", "  base := v.story_spec;")
        self.fails(["unset_puts_the_films_own_back", "a_story_saved_meanwhile_is_the_new_base"])

    def test_must_fail_final_may_change_the_story(self):
        self.planted("  if p_job_type = 'final_render' then\n    raise exception", "  if false then\n    raise exception")
        self.fails(["a_final_render_never_changes_the_story"])

    def test_must_fail_finished_version_rewritten(self):
        self.planted("  if v.state not in ('draft', 'sampling', 'previewing', 'editorial_action_required', 'ready_to_render') then", "  if false then")
        self.fails(["a_finished_version_is_left_as_saved"])

    # ---------------------------------------------------------------- the proof stories (the contact sheet check): the SQL's own answer for a real story, written for the engine's sheet command
    @unittest.skipUnless(__import__("os").environ.get("FILMLOOK_PROOF_STORY"), "set FILMLOOK_PROOF_STORY (a story json) and FILMLOOK_PROOF_OUT (a folder) to write the proof stories")
    def test_write_the_proof_stories(self):
        import os  # noqa: PLC0415
        story = json.loads(Path(os.environ["FILMLOOK_PROOF_STORY"]).read_text(encoding="utf-8"))
        out = Path(os.environ["FILMLOOK_PROOF_OUT"])
        out.mkdir(parents=True, exist_ok=True)
        proof = json.loads(os.environ.get("FILMLOOK_PROOF_LOOK") or json.dumps(ALL_FIFTEEN))
        pid, vid = self.make(story)
        (out / "without-look.json").write_text(json.dumps(self.job_story(self.made(vid, "contact_sheet")), indent=1), encoding="utf-8")
        self.look(pid, proof)
        (out / "with-look.json").write_text(json.dumps(self.job_story(self.made(vid, "preview")), indent=1), encoding="utf-8")
        (out / "look.json").write_text(json.dumps(proof, indent=1), encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
