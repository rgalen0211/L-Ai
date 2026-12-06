"""SONG REQUESTS, THE CONNECTOR'S DOOR (migrations/20261206000500_song_requests_open.sql, NOT APPLIED). BUILDER 2026-12-06.
The person's AI saves a song request through connect_set_compilation_request (its own token, the person's own project); with the change undone the same
request is refused with 'Songs are not open in compilations yet' and nothing is written. The site's door and the rest: test_song_open_1206.py.
    <pgvenv>/Scripts/python -m unittest supabase/tests/test_song_open_connect_1206.py -v
"""
import json
import sys
import unittest
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_2a_core as core  # noqa: E402
import test_compilation_requests as cr  # noqa: E402
from test_connect import ALICE, setUpModule  # noqa: E402,F401  (setUpModule is what unittest calls)

MIG = core.ROOT / "migrations" / "20261206000500_song_requests_open.sql"
RB = core.ROOT / "rollbacks" / "20261206000500_song_requests_open_rollback.sql"


class SongOpenConnector(core.Base):
    setUp = cr.CompilationRequests.setUp
    open_accounts = cr.CompilationRequests.open_accounts
    runner = cr.CompilationRequests.runner
    app = cr.CompilationRequests.app
    register = cr.CompilationRequests.register
    connect = cr.CompilationRequests.connect
    admin = cr.CompilationRequests.admin
    project_for = cr.CompilationRequests.project_for
    save = cr.CompilationRequests.save

    def test_the_persons_ai_saves_a_song_request_and_the_undo_refuses_it(self):
        _, a, _ = self.connect(ALICE)
        p = self.project_for(a)
        song = dict(cr.REQ, song=True, mode="song")
        self.assertRegex(self.save(a, p, song), r"^[0-9a-f]{64}$")
        self.assertEqual(self.admin("select request from public.compilation_requests where project_id = %s", p), song)
        self.admin("delete from public.compilation_requests returning 1")
        self.db.as_(None).c.execute(RB.read_text(encoding="utf-8"))
        with self.assertRaisesRegex(psycopg.Error, "Songs are not open in compilations yet"):
            self.save(a, p, song)
        self.assertEqual(self.admin("select count(*) from public.compilation_requests"), 0, "nothing was written")
        self.assertRegex(self.save(a, p, cr.REQ), r"^[0-9a-f]{64}$", "a plain request still saves")
        self.db.as_(None).c.execute(MIG.read_text(encoding="utf-8"))
        self.assertRegex(self.save(a, p, song), r"^[0-9a-f]{64}$", "forward again")
        with self.assertRaisesRegex(psycopg.Error, "That compilation request is not valid."):
            self.save(a, p, dict(cr.REQ, song="yes"))


if __name__ == "__main__":
    unittest.main()
