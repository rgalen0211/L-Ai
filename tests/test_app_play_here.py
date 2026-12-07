"""v17 of the desktop app (FACES 11-30): "Play it here". The finished film plays inside the app's own page, from this computer, through a door that takes only the request's id and serves only a film file that sits
inside the app's own films folder; and a link /?film=<id> from the website or an AI chat opens the app's page at that film. Plain Python and the real HTTP server on 127.0.0.1 with invented bytes, no network, no
engine, no browser (the page itself is exercised by the real-page smoke): every film, name and folder below is invented.

    py -I -B tests/test_app_play_here.py          (exit 0 = every check passed)
"""
from __future__ import annotations

import http.client
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import desktop_maker as D  # noqa: E402
import ryagram_requests as RR  # noqa: E402

FAILS = []
SKIPPED = []
BSL = chr(92)


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  <- " + str(detail)[:300].encode("ascii", "backslashreplace").decode()))
    if not ok:
        FAILS.append(name)


PID = "aaaaaaaa-1111-4222-8333-bbbbbbbbbbbb"
PID2 = "cccccccc-2222-4333-8444-dddddddddddd"
PID3 = "eeeeeeee-3333-4444-8555-ffffffffffff"
TOKEN = "tok-v17-test-0123456789"
BODY = bytes((i * 7 + 3) % 251 for i in range(100000))
FILM_BYTES = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + BODY       # invented bytes, shaped like the start of an mp4: the door does not look inside
NOT_HERE = "This film is not on this computer. A film plays only on the computer that made it."
GONE = "That film is not on this computer any more."
ONLY_OWN = "Ryagram only shows the films it made, in its own films folder."


class FakeProc:
    returncode = 0

    def poll(self):
        return 0


class Rep:
    final, failures = False, 0

    def step(self, *a, **k):
        pass

    def cancel(self):
        pass


def make_runner(work, films):
    return RR.RequestRunner(None, None, RR.FolderMap(), engine_dir=work, work_dir=work, out_dir=films, poll_s=0.01)


def built(run, pid, film):
    """Finish a Build the way the runner does when the engine exits 0 (its own _watch), with a stand-in process."""
    job = {"proc": FakeProc(), "cancelled": False, "kind": "build", "film": film, "stdout": ["built " + Path(film).name + " (12.5 s) from 7 clip(s); receipt beside it"], "rep": Rep(), "project_id": pid, "state": "building"}
    run.job = job
    run._watch(job)
    return job


def req(port, method, path, headers=None, host=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    h = dict(headers or {})
    if host:
        h["Host"] = host
    c.request(method, path, headers=h)
    r = c.getresponse()
    data = r.read()
    out = (r.status, {k.lower(): v for k, v in r.getheaders()}, data)
    c.close()
    return out


def raw_head(port, path, host=None):
    """A HEAD request on a bare socket: the status line, the header lines, and how many bytes follow them (there must be none)."""
    import socket
    sk = socket.create_connection(("127.0.0.1", port), timeout=10)
    sk.sendall(("HEAD " + path + " HTTP/1.1" + chr(13) + chr(10) + "Host: " + (host or "127.0.0.1:%d" % port) + chr(13) + chr(10) + "Connection: close" + chr(13) + chr(10) + chr(13) + chr(10)).encode())
    data = b""
    while True:
        part = sk.recv(65536)
        if not part:
            break
        data += part
    sk.close()
    head, _, rest = data.partition(chr(13).encode() + chr(10).encode() + chr(13).encode() + chr(10).encode())
    return head.decode("latin-1"), len(rest)


def jx(data):
    try:
        return json.loads(data or b"{}")
    except ValueError:
        return {}


def door(pid, tok=TOKEN, extra=""):
    return "/api/film-play?project=" + pid + (("&t=" + tok) if tok is not None else "") + extra


def junction(link, target):
    r = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True, text=True)
    return r.returncode == 0


saved = {k: D.STATE.get(k) for k in ("runner", "out", "port", "token", "activity", "job", "work")}
srv = None
try:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        films = root / "Studio Reels" / "Ryagram files" / "films"                 # the shape the installed app has: a space in the films folder (v14's lesson)
        work = root / "Studio Reels" / "Ryagram files" / "work"
        outside = root / "elsewhere"
        for d in (films, work, outside):
            d.mkdir(parents=True)
        film = films / "purple elephant 2026-10-09.mp4"
        film.write_bytes(FILM_BYTES)
        size = len(FILM_BYTES)
        run = make_runner(work, films)
        D.STATE.update(runner=run, out=films, token=TOKEN, job=None, work=work, activity=D.ActivityLog(tmp, enabled=False))
        srv = D.LocalServer(("127.0.0.1", 0), D.Handler)
        port = srv.server_address[1]
        D.STATE["port"] = port
        threading.Thread(target=srv.serve_forever, daemon=True).start()

        # ---- 1 the runner writes down which film each request made (the name only), and finds it again after a restart
        built(run, PID, film)
        try:
            idx = json.loads((work / RR.FILMS_NAME).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            idx = {"no file": "was written"}                                            # a missing file is a failed check below, not a crash
        check("v17 1 Build writes the film's NAME (no folder, no path) against the request's id in a file in the work folder", idx == {PID: film.name}, idx)
        check("v17 1 the file holds no path separator or drive letter anywhere", all(not any(c in v for c in "/:" + BSL) for v in idx.values()) and str(root) not in (work / RR.FILMS_NAME).read_text(encoding="utf-8"), idx)
        run2 = make_runner(work, films)
        check("v17 1 after the app is closed and opened again a NEW runner still finds this request's film (inside the films folder)", run2.film_to_play(PID) == films / film.name, None)
        def _try(fn, *a):
            try:
                fn(*a)
                return "no error"
            except RR.RunRefused as e:
                return str(e)
            except Exception as e:  # noqa: BLE001  a crash is a failed check, not a pass
                return "crashed: " + type(e).__name__
        check("v17 1 a request that made no film here is refused in one plain sentence", _try(run2.film_to_play, PID2) == NOT_HERE, _try(run2.film_to_play, PID2))
        check("v17 1 an id that is not an id is refused the same way", all(_try(run2.film_to_play, x) == NOT_HERE for x in ("", "../x", "not-an-id", PID.upper() + "x")), None)
        # a request that is being rebuilt still has its earlier film; another request's current job is not this one's film
        other = films / "second film 2026-10-09.mp4"
        other.write_bytes(FILM_BYTES)
        built(run, PID2, other)
        check("v17 1 the film for a request is the one that request made, not the run that is current now", run.film_to_play(PID) == films / film.name and run.film_to_play(PID2) == films / other.name, None)
        # a hand-written or damaged file: names with a folder part are not believed
        bad = {PID3: BSL + ".." + BSL + "evil.mp4", "dddddddd-4444-4555-8666-aaaaaaaaaaaa": "../evil.mp4", "ffffffff-5555-4666-8777-aaaaaaaaaaaa": "C:" + BSL + "x.mp4", "not-an-id": "a.mp4", "11111111-6666-4777-8888-aaaaaaaaaaaa": "notes.txt"}
        (work / RR.FILMS_NAME).write_text(json.dumps({**json.loads((work / RR.FILMS_NAME).read_text(encoding="utf-8")), **bad}), encoding="utf-8")
        run3 = make_runner(work, films)
        check("v17 1 a name with a folder part, a drive, a '..', or not ending .mp4, and an id that is not an id, are not believed", all(_try(run3.film_to_play, k) == NOT_HERE for k in bad) and run3.film_to_play(PID) == films / film.name, [_try(run3.film_to_play, k) for k in bad])
        (work / RR.FILMS_NAME).write_text("{not json", encoding="utf-8")
        check("v17 1 a damaged file is the same as none: the plain sentence, no crash", _try(make_runner(work, films).film_to_play, PID) == NOT_HERE, None)
        many = {"%08x-0000-4000-8000-000000000000" % i: "f%d.mp4" % i for i in range(RR.FILMS_KEEP + 20)}
        (work / RR.FILMS_NAME).write_text(json.dumps(many), encoding="utf-8")
        rm = make_runner(work, films)
        rm._remember_film(PID, film)
        got = json.loads((work / RR.FILMS_NAME).read_text(encoding="utf-8"))
        check("v17 1 the file is kept to the newest few hundred films, and the newest is in it", len(got) == RR.FILMS_KEEP and got.get(PID) == film.name, len(got))
        (work / RR.FILMS_NAME).write_text(json.dumps({PID: film.name, PID2: other.name}), encoding="utf-8")
        run = make_runner(work, films)
        D.STATE["runner"] = run

        # ---- 2 the door: what it sends
        s, h, b = req(port, "GET", door(PID))
        check("v17 2 the door sends the whole film: 200, video/mp4, the right Content-Length, the right bytes", s == 200 and h.get("content-type") == "video/mp4" and h.get("content-length") == str(size) and b == FILM_BYTES, (s, h.get("content-type"), h.get("content-length"), len(b)))
        check("v17 2 it says it takes ranges, and the film is never kept by the browser (no-store)", h.get("accept-ranges") == "bytes" and "no-store" in h.get("cache-control", ""), h)
        check("v17 2 a nosniff header and a same-origin-only resource policy, and nothing that lets another website read it", h.get("x-content-type-options") == "nosniff" and h.get("cross-origin-resource-policy") == "same-origin" and not any(k.startswith("access-control-") for k in h), h)
        s, h, b = req(port, "GET", door(PID, tok=None), headers={"X-Maker-Token": TOKEN})
        check("v17 2 the token may also come in the header, as for the other doors", s == 200 and b == FILM_BYTES, s)
        s, h, b = req(port, "GET", door(PID), host="localhost:%d" % port)
        check("v17 2 the name localhost with the app's own port is accepted like 127.0.0.1", s == 200 and len(b) == size, s)
        s2, h2, b2 = req(port, "GET", door(PID2))
        check("v17 2 a second request's film is its own file", s2 == 200 and b2 == FILM_BYTES and h2.get("content-length") == str(size), s2)
        film2 = films / "third 2026-10-10.mp4"
        film2.write_bytes(FILM_BYTES[:5000] + b"zz")
        built(run, PID3, film2)
        s, h, b = req(port, "GET", door(PID3))
        check("v17 2 a film built after the app started plays at once (the run in memory), with its own length", s == 200 and h.get("content-length") == str(5002) and len(b) == 5002, (s, h.get("content-length")))

        # ---- 3 HEAD
        s, h, b = req(port, "HEAD", door(PID))
        check("v17 3 HEAD answers 200 with the same Content-Length and Content-Type", s == 200 and h.get("content-length") == str(size) and h.get("content-type") == "video/mp4" and b == b"", (s, h.get("content-length"), len(b)))
        head_txt, extra = raw_head(port, door(PID))
        check("v17 3 HEAD sends the headers and then no bytes at all (checked on a bare socket)", head_txt.startswith("HTTP/1.0 200") and ("Content-Length: %d" % size) in head_txt and extra == 0, (head_txt[:40], extra))
        head_txt, extra = raw_head(port, door(PID, tok="wrong"))
        check("v17 3 a refused HEAD sends no body bytes either", head_txt.startswith("HTTP/1.0 403") and extra == 0, (head_txt[:40], extra))
        s, h, b = req(port, "HEAD", door(PID), host="evil.example:%d" % port)
        check("v17 3 HEAD with a wrong Host is refused (403) and has no body", s == 403 and b == b"", (s, len(b)))
        s, h, b = req(port, "HEAD", "/")
        check("v17 3 HEAD on any other address is still not answered (501, as before)", s == 501, s)
        s, h, b = req(port, "HEAD", "/api/job", headers={"X-Maker-Token": TOKEN})
        check("v17 3 ... not even a door that works with GET", s == 501, s)
        s, h, b = req(port, "HEAD", door(PID2 + "x"))
        check("v17 3 HEAD for a bad id: a refusal with no body", s == 400 and b == b"", (s, len(b)))

        # ---- 4 Range
        def rng(spec, pid=PID):
            return req(port, "GET", door(pid), headers={"Range": spec})
        s, h, b = rng("bytes=0-99")
        check("v17 4 bytes=0-99 gives 206, Content-Range bytes 0-99/size, 100 bytes, the right 100", s == 206 and h.get("content-range") == "bytes 0-99/%d" % size and h.get("content-length") == "100" and b == FILM_BYTES[:100], (s, h.get("content-range"), len(b)))
        s, h, b = rng("bytes=1000-")
        check("v17 4 bytes=1000- gives everything from 1000 to the end", s == 206 and h.get("content-range") == "bytes 1000-%d/%d" % (size - 1, size) and b == FILM_BYTES[1000:] and h.get("content-length") == str(size - 1000), (s, h.get("content-range"), len(b)))
        s, h, b = rng("bytes=-50")
        check("v17 4 bytes=-50 gives the last 50 bytes", s == 206 and h.get("content-range") == "bytes %d-%d/%d" % (size - 50, size - 1, size) and b == FILM_BYTES[-50:], (s, h.get("content-range"), len(b)))
        s, h, b = rng("bytes=%d-%d" % (size - 1, size - 1))
        check("v17 4 the last single byte", s == 206 and b == FILM_BYTES[-1:] and h.get("content-length") == "1", (s, len(b)))
        s, h, b = rng("bytes=50-%d" % (size + 5000))
        check("v17 4 an end past the file is cut to the file's end", s == 206 and h.get("content-range") == "bytes 50-%d/%d" % (size - 1, size) and b == FILM_BYTES[50:], (s, h.get("content-range"), len(b)))
        s, h, b = rng("bytes=%d-" % size)
        check("v17 4 a start at or past the end is refused 416 with Content-Range bytes */size and no film bytes", s == 416 and h.get("content-range") == "bytes */%d" % size and len(b) == 0, (s, h.get("content-range"), len(b)))
        s, h, b = rng("bytes=9-3")
        check("v17 4 a range that ends before it starts is refused 416", s == 416 and len(b) == 0, (s, len(b)))
        s, h, b = rng("bytes=abc")
        check("v17 4 a range it cannot read gets the whole film (200), not a crash", s == 200 and b == FILM_BYTES, (s, len(b)))
        s, h, b = rng("bytes=-0")
        check("v17 4 an empty suffix range is refused 416", s == 416 and len(b) == 0, (s, len(b)))
        s, h, b = rng("bytes=0-0")
        check("v17 4 one byte from the start is exactly one byte", s == 206 and b == FILM_BYTES[:1] and h.get("content-range") == "bytes 0-0/%d" % size, (s, len(b)))

        # ---- 5 who may ask
        s, h, b = req(port, "GET", door(PID, tok=None))
        check("v17 5 no token: refused 403, no film bytes", s == 403 and FILM_BYTES[:50] not in b and h.get("content-type", "").startswith("application/json"), (s, len(b)))
        s, h, b = req(port, "GET", door(PID, tok="not-the-token"))
        check("v17 5 a wrong token: refused 403", s == 403 and len(b) < 400, (s, len(b)))
        s, h, b = req(port, "GET", door(PID, tok=TOKEN[:-1]))
        check("v17 5 a token one letter short: refused 403", s == 403, s)
        s, h, b = req(port, "GET", door(PID, tok=""))
        check("v17 5 an empty token: refused 403", s == 403, s)
        s, h, b = req(port, "GET", door(PID), headers={"X-Maker-Token": "wrong"})
        check("v17 5 a wrong token in the header does not fall back to the right one in the address", s == 403, s)
        s, h, b = req(port, "GET", door(PID), host="evil.example:%d" % port)
        check("v17 5 a wrong Host name (another website pointing at 127.0.0.1): refused 403", s == 403 and len(b) < 400, (s, len(b)))
        s, h, b = req(port, "GET", door(PID), host="127.0.0.1:%d" % (port + 1))
        check("v17 5 the right name with another port: refused 403", s == 403, s)
        s, h, b = req(port, "GET", door(PID), host="127.0.0.1")
        check("v17 5 no port in the Host: refused 403", s == 403, s)
        s, h, b = req(port, "GET", door(PID), host="127.0.0.1:%d.evil.example" % port)
        check("v17 5 a Host that only begins with the right name: refused 403", s == 403, s)
        s, h, b = req(port, "GET", door(PID), headers={"Origin": "https://evil.example", "Referer": "https://evil.example/x", "Sec-Fetch-Site": "cross-site"})
        check("v17 5 a request that says it comes from another website gets no Access-Control header: that site cannot read the film", not any(k.startswith("access-control-") for k in h) and h.get("cross-origin-resource-policy") == "same-origin", h)
        s, h, b = req(port, "OPTIONS", door(PID), headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"})
        check("v17 5 a cross-origin pre-flight (OPTIONS) is not answered with permission", s in (501, 403, 404, 405) and not any(k.startswith("access-control-") for k in h), (s, h))
        s, h, b = req(port, "GET", door(PID, tok="bad"), headers={"Origin": "https://evil.example"})
        check("v17 5 even a refusal carries no Access-Control header", not any(k.startswith("access-control-") for k in h), h)

        # ---- 6 the page never names a path or a file
        for label, extra in (("path", "&path=" + "C%3A%5CUsers%5Cx.mp4"), ("file", "&file=x.mp4"), ("name", "&name=" + film.name.replace(" ", "%20")), ("film", "&film=" + PID2), ("item", "&item=1")):
            s, h, b = req(port, "GET", door(PID, extra=extra))
            check("v17 6 an extra address part '%s' is refused (400), the door takes the id and the token only" % label, s == 400 and FILM_BYTES[:50] not in b, (s, len(b)))
        s, h, b = req(port, "GET", "/api/film-play?t=" + TOKEN)
        check("v17 6 no id at all: refused 400 (it never falls back to 'the last film')", s == 400 and FILM_BYTES[:50] not in b, (s, len(b)))
        s, h, b = req(port, "GET", door(PID) + "&project=" + PID2)
        check("v17 6 two ids in one address: refused 400", s == 400 and FILM_BYTES[:50] not in b, (s, len(b)))
        for label, bad_id in (("a '..' path", "..%2F..%2Fx"), ("a Windows path", "C%3A%5CWindows%5Cx.mp4"), ("a film's own name", film.name.replace(" ", "%20")), ("an id with a letter too many", PID + "0"), ("an upper-case id", PID.upper()), ("a NUL", PID[:-1] + "%00"), ("an id with a slash", PID[:-1] + "%2F")):
            s, h, b = req(port, "GET", "/api/film-play?project=" + bad_id + "&t=" + TOKEN)
            check("v17 6 %s as the id: refused 400, nothing served" % label, s == 400 and FILM_BYTES[:50] not in b, (s, len(b)))

        # ---- 7 only a film inside the films folder
        hold = dict(run.job)
        run.job["state"] = "built"
        # (a) a file outside the films folder, named by a run that says it built it
        o = outside / "someone else.mp4"
        o.write_bytes(b"secret-outside-film-bytes" * 20)
        run.job.update(project_id=PID2, film=o)
        (work / RR.FILMS_NAME).write_text(json.dumps({}), encoding="utf-8")
        s, h, b = req(port, "GET", door(PID2))
        check("v17 7 a file outside the films folder is not served (404, the plain sentence)", s == 404 and jx(b).get("error") == ONLY_OWN and b"secret-outside" not in b, (s, b[:120]))
        # (b) a folder next to the films folder whose name starts with the same letters
        near = root / "Studio Reels" / "Ryagram files" / "films-old"
        near.mkdir()
        (near / "x.mp4").write_bytes(b"secret-near-film-bytes" * 20)
        run.job.update(film=near / "x.mp4")
        s, h, b = req(port, "GET", door(PID2))
        check("v17 7 a sibling folder whose name begins like the films folder is outside it (404)", s == 404 and b"secret-near" not in b, (s, b[:120]))
        # (c) a '..' that leads out
        run.job.update(film=films / ".." / "films-old" / "x.mp4")
        s, h, b = req(port, "GET", door(PID2))
        check("v17 7 a '..' that leads out of the films folder is out (404)", s == 404 and b"secret-near" not in b, (s, b[:120]))
        # (d) a '..' that stays inside is fine (the real place is inside)
        run.job.update(film=films / "sub" / ".." / film.name)
        (films / "sub").mkdir()
        s, h, b = req(port, "GET", door(PID2))
        check("v17 7 a '..' that ends inside the films folder still plays the film it names", s == 200 and b == FILM_BYTES, (s, len(b)))
        # (e) a junction inside the films folder that leads out
        jl = films / "linked folder"
        if junction(jl, outside):
            run.job.update(film=jl / "someone else.mp4")
            s, h, b = req(port, "GET", door(PID2))
            check("v17 7 a junction inside the films folder that leads outside is not followed (404, nothing served)", s == 404 and b"secret-outside" not in b, (s, b[:120]))
            s, h, b = req(port, "HEAD", door(PID2))
            check("v17 7 ... and HEAD does not show its length either", s == 404 and h.get("content-length") != str(len(b"secret-outside-film-bytes" * 20)), (s, h.get("content-length")))
            os.rmdir(jl)                                                      # the link itself only, before the folder is cleaned up
        else:
            SKIPPED.append("junction")
            print("SKIPPED  v17 7 junction (mklink /J was not allowed on this computer)")
        # (f) a symbolic link to a file outside, where this computer lets a program make one
        sl = films / "linked film.mp4"
        try:
            os.symlink(o, sl)
            made = True
        except (OSError, NotImplementedError):
            made = False
        if made:
            run.job.update(film=sl)
            s, h, b = req(port, "GET", door(PID2))
            check("v17 7 a symbolic link inside the films folder to a file outside is not followed (404)", s == 404 and b"secret-outside" not in b, (s, b[:120]))
        else:
            SKIPPED.append("symlink")
            print("SKIPPED  v17 7 symlink (this computer does not let a program make one without a special right)")
        # (g) a file that is not an .mp4 inside the folder, a folder, a missing name
        txt = films / "notes.txt"
        txt.write_bytes(b"not a film")
        run.job.update(film=txt)
        s, h, b = req(port, "GET", door(PID2))
        check("v17 7 a file that is not an .mp4, even inside the films folder, is not served", s == 404 and b"not a film" not in b, (s, b[:80]))
        run.job.update(film=films / "sub")
        s, h, b = req(port, "GET", door(PID2))
        check("v17 7 a folder is not served and not listed", s == 404 and b"sub" not in b.replace(b"Ryagram only shows", b""), (s, b[:80]))
        s, h, b = req(port, "GET", "/api/film-play?t=" + TOKEN + "&project=" + PID2 + "&x=/")
        check("v17 7 there is no listing of the films folder at any address (a '/' is refused)", s == 400, s)
        run.job.clear()
        run.job.update(hold)

        # ---- 8 a film that is not there
        (work / RR.FILMS_NAME).write_text(json.dumps({PID: film.name, PID2: other.name}), encoding="utf-8")
        run = make_runner(work, films)
        D.STATE["runner"] = run
        s, h, b = req(port, "GET", door(PID))
        check("v17 8 the film plays while it is there", s == 200 and b == FILM_BYTES, s)
        film.unlink()
        s, h, b = req(port, "GET", door(PID))
        check("v17 8 the film is deleted: the very next request is 404 with the plain sentence and no film bytes (nothing is kept from before)", s == 404 and jx(b).get("error") == GONE and FILM_BYTES[:50] not in b, (s, b[:120]))
        s, h, b = req(port, "GET", "/api/play-check?project=" + PID, headers={"X-Maker-Token": TOKEN})
        check("v17 8 the page's own question says the same sentence", s == 404 and jx(b).get("error") == GONE, (s, b[:120]))
        s, h, b = req(port, "GET", door("99999999-9999-4999-8999-999999999999"))
        check("v17 8 a request this computer never made a film for: 404 and the 'not on this computer' sentence", s == 404 and jx(b).get("error") == NOT_HERE, (s, b[:120]))
        film.write_bytes(FILM_BYTES)
        s, h, b = req(port, "GET", door(PID))
        check("v17 8 a film put back is played again (no memory of the missing one)", s == 200 and b == FILM_BYTES, s)
        import shutil
        shutil.rmtree(films)
        s, h, b = req(port, "GET", door(PID))
        check("v17 8 the whole films folder gone: a plain sentence, no crash, nothing served", s == 404 and jx(b).get("error", "").endswith(".") and "Traceback" not in b.decode("utf-8", "replace") and "Errno" not in b.decode("utf-8", "replace"), (s, b[:120]))
        films.mkdir(parents=True)
        film.write_bytes(FILM_BYTES)
        D.STATE["runner"] = None
        s, h, b = req(port, "GET", door(PID))
        check("v17 8 with no signed-in runner the door says 'not on this computer' and serves nothing", s == 404 and jx(b).get("error") == NOT_HERE, (s, b[:120]))
        D.STATE["runner"] = run

        # ---- 9 the page's own question
        s, h, b = req(port, "GET", "/api/play-check?project=" + PID, headers={"X-Maker-Token": TOKEN})
        a = jx(b)
        check("v17 9 the page's question gives yes, the film's name for the card, and the sentences the page shows", s == 200 and a.get("playable") is True and a.get("name") == film.name and a.get("words") == D.PLAY_OK_WORDS and a.get("failed_words") == D.PLAY_FAILED_WORDS, (s, a))
        check("v17 9 ... and no path, no folder, no drive letter anywhere in it", str(root) not in b.decode() and "Studio Reels" not in b.decode() and ":" + BSL not in b.decode() and set(a) == {"playable", "name", "words", "failed_words"}, a)
        s, h, b = req(port, "GET", "/api/play-check?project=" + PID)
        check("v17 9 the question needs the token in the header (no token: 403)", s == 403, s)
        s, h, b = req(port, "GET", "/api/play-check?project=" + PID + "&t=" + TOKEN)
        check("v17 9 ... and a token in the address does not do for it (403)", s == 403, s)
        s, h, b = req(port, "GET", "/api/play-check?project=" + PID, headers={"X-Maker-Token": TOKEN}, host="evil.example:%d" % port)
        check("v17 9 the question with a wrong Host: 403", s == 403, s)
        s, h, b = req(port, "GET", "/api/play-check?project=" + PID + "&path=x", headers={"X-Maker-Token": TOKEN})
        check("v17 9 an extra part in the question: 400", s == 400, s)
        s, h, b = req(port, "GET", "/api/play-check?project=nope", headers={"X-Maker-Token": TOKEN})
        check("v17 9 a bad id in the question: 400 'Bad request.'", s == 400 and jx(b).get("error") == "Bad request.", (s, b))
        s, h, b = req(port, "GET", "/api/play-check?project=" + PID2 + "x", headers={"X-Maker-Token": TOKEN, "Origin": "https://evil.example"})
        check("v17 9 no Access-Control header on the question either", not any(k.startswith("access-control-") for k in h), h)

        # ---- 10 the link from the website or an AI chat: /?film=<id>, no token
        before_job = dict(run.job) if run.job else None
        s, h, b = req(port, "GET", "/?film=" + PID)
        t = b.decode("utf-8", "replace")
        check("v17 10 a link with a film this computer has: 200, a small page that moves on to the app's own page at that film (with the token)", s == 200 and h.get("content-type", "").startswith("text/html") and ('url=/?t=' + TOKEN + "&film=" + PID) in t, (s, t[:200]))
        check("v17 10 ... saying 'Opening your film in Ryagram...' and giving a link to press if nothing moves", D.PLAY_OPENING_WORDS in t and 'href="/?t=' + TOKEN + "&film=" + PID + '"' in t, t[:300])
        check("v17 10 ... a response only this website's own page may read (no Access-Control header, same-origin resource and opener policies, no-store)", h.get("cross-origin-resource-policy") == "same-origin" and h.get("cross-origin-opener-policy") == "same-origin" and not any(k.startswith("access-control-") for k in h) and "no-store" in h.get("cache-control", ""), h)
        s, h, b = req(port, "GET", "/?film=" + PID, headers={"Origin": "https://evil.example"})
        check("v17 10 a page of another website asking gets no Access-Control header", not any(k.startswith("access-control-") for k in h), h)
        s, h, b = req(port, "GET", "/?film=99999999-9999-4999-8999-999999999999")
        t2 = b.decode("utf-8", "replace")
        check("v17 10 a link with a film this computer does not have: 200, ONE sentence, and no token in the page", s == 200 and NOT_HERE in t2 and TOKEN not in t2 and "refresh" not in t2, (s, t2[:200]))
        film.unlink()
        s, h, b = req(port, "GET", "/?film=" + PID)
        t3 = b.decode("utf-8", "replace")
        check("v17 10 a film that was deleted is 'not on this computer' too, with no token", s == 200 and NOT_HERE in t3 and TOKEN not in t3, (s, t3[:200]))
        film.write_bytes(FILM_BYTES)
        s, h, b = req(port, "GET", "/?film=" + PID, host="evil.example:%d" % port)
        check("v17 10 a wrong Host name gets the usual refusal (403) and no token", s == 403 and TOKEN not in b.decode("utf-8", "replace"), (s, b[:120]))
        s, h, b = req(port, "GET", "/?film=" + PID, host="127.0.0.1:%d" % (port + 1))
        check("v17 10 another port in the Host: the usual refusal", s == 403 and TOKEN not in b.decode("utf-8", "replace"), s)
        for label, q in (("not an id", "film=../etc"), ("an upper-case id", "film=" + PID.upper()), ("an id with more after it", "film=" + PID + "x"), ("an empty id", "film="), ("two ids", "film=" + PID + "&film=" + PID2), ("an extra part", "film=" + PID + "&x=1"), ("a path part", "film=" + PID + "&path=c"), ("a wrong token with it", "film=" + PID + "&t=wrong"), ("no film part", "x=" + PID)):
            s, h, b = req(port, "GET", "/?" + q)
            check("v17 10 %s: the usual refusal (403), no token given, no film" % label, s == 403 and TOKEN not in b.decode("utf-8", "replace"), (s, b[:100]))
        s, h, b = req(port, "GET", "/?film=" + PID, headers={"X-Maker-Token": "wrong"})
        check("v17 10 a wrong token in the header: the usual refusal", s == 403 and TOKEN not in b.decode("utf-8", "replace"), s)
        s, h, b = req(port, "GET", "/?t=" + TOKEN + "&film=" + PID)
        check("v17 10 with the token the app's own page is served, as before", s == 200 and b"<title>Home &middot; Ryagram</title>" in b and b'id="play-card"' in b, (s, b[:100]))
        s, h, b = req(port, "GET", "/?film=" + PID)
        check("v17 10 opening the link started no run, sent nothing, and changed no state of the runner", (dict(run.job) if run.job else None) == before_job, None)
        s, h, b = req(port, "POST", "/?film=" + PID)
        check("v17 10 only a GET is answered at that address (a POST is not)", s in (403, 501), s)
        s, h, b = req(port, "GET", "/")
        check("v17 10 the bare address with nothing in it is refused, as before", s == 403 and TOKEN not in b.decode("utf-8", "replace"), s)
        s, h, b = req(port, "GET", "/maker.js")
        js = b.decode("utf-8", "replace")

        # ---- 11 the page: the words, the button, nothing that names a file
        sp, hp, bp = req(port, "GET", "/?t=" + TOKEN)
        page = bp.decode("utf-8")
        check("v17 11 the page has the card for a linked film, hidden until a link names a film", 'id="play-card"' in page and re.search(r'<section[^>]*id="play-card"[^>]*hidden', page) is not None, None)
        check("v17 11 the button next to 'Open the folder' reads 'Ready player' (12-04, walk 5) and sits in the same actions row", re.search(r"'Open the folder'\);\s*const fp = filmPlayer\(x\.project_id\);\s*const playBtn = [^\n]*'Ready player'\);", js) is not None and "el('div', { class: 'actions' }, openBtn, playBtn)" in js, None)
        check("12-04 the old film-button words 'Play it here' appear nowhere in the page or its script (no label, title or aria-label keeps them)", "Play it here" not in page and "Play it here" not in js and "'Ready player'" in js, [x for x in ("page", "js") if "Play it here" in {"page": page, "js": js}[x]])
        check("v17 11 the player is built inside the same film card (the card holds the player node)", "fp.node) : null;" in js, None)
        m = re.search(r"function filmPlayer\(pid\) \{.*?\n  \}\n", js, re.S)
        fp_src = m.group(0) if m else ""
        check("v17 11 the player's code asks only with the id: '?project=' and the token, no path, no file name", fp_src.count("project=") == 2 and not re.search(r"path|file|name|\.mp4", fp_src.replace("/api/film-play", "").replace("/api/play-check", "").replace("class: 'play-video'", "")), fp_src[:300])
        check("v17 11 it uses the page's own address (a relative one), never another host", "http://" not in fp_src and "https://" not in fp_src and "//" not in fp_src.replace("// ", ""), None)
        check("v17 11 the card for a linked film reads the id from ?film= (or #film=), cuts it to 64 letters, starts nothing", "new URLSearchParams(location.search).get('film')" in js and "#film=" in js and "slice(0, 64)" in js and "fp.open();" in js and "request-plan" not in fp_src, None)
        check("v17 11 the list of the AI's requests is not drawn again when it has not changed (it is asked for every minute), so a film playing in its card is not stopped", "const sig = JSON.stringify((r && r.requests) || []);" in js and "if (sig !== reqSig) { reqSig = sig;" in js and "let reqSig = '';" in js, None)
        check("v17 11 a failure to play (the video element's error) shows the one sentence, and the sentence comes from the app", "v.addEventListener('error'" in fp_src and "r.failed_words" in fp_src and "r.words" in fp_src, None)
        for nm, w in (("PLAY_NOT_HERE", NOT_HERE), ("PLAY_OK_WORDS", "This plays from this computer only. Nothing is sent anywhere."), ("PLAY_FAILED_WORDS", "Your computer could not play this film here. It is still in your films folder: use Open the folder."), ("PLAY_OPENING_WORDS", "Opening your film in Ryagram...")):
            check("v17 11 the sentence %s is exactly the one for Ryan's yes, plain ASCII" % nm, getattr(D, nm) == w and getattr(D, nm).isascii(), getattr(D, nm))
        check("v17 11 none of the new sentences has a path, a number, a file name, a legal word, or an exclamation mark", not any(re.search(r"[0-9]|!|\.mp4|terms|privacy|policy|licen|consent|gdpr|warrant", x, re.I) for x in (D.PLAY_NOT_HERE, D.PLAY_OK_WORDS, D.PLAY_FAILED_WORDS, D.PLAY_OPENING_WORDS)), None)
        check("v17 11 the endpoints the activity log may name include the two new doors (the log writes only a word from a fixed list)", "play-check" in D.ENDPOINTS and "film-play" in D.ENDPOINTS, None)
        check("v17 11 the new code in the page script and the two modules is ASCII only", fp_src.isascii() and all(ord(c) < 128 for c in (D.PLAY_NOT_HERE + D.PLAY_OK_WORDS + D.PLAY_FAILED_WORDS + D.PLAY_OPENING_WORDS + RR.NOT_HERE_WORDS + RR.FILMS_NAME)), None)
        check("v17 11 the runner's sentence and the app's are the same sentence", RR.NOT_HERE_WORDS == D.PLAY_NOT_HERE, (RR.NOT_HERE_WORDS, D.PLAY_NOT_HERE))
        check("v17 11 the old doors are still there: the open-folder door and the last-film door", "open-folder" in D.ENDPOINTS and "request-open-folder" in D.ENDPOINTS and hasattr(D, "film_inside") and hasattr(D.Handler, "_film"), None)
        s, h, b = req(port, "GET", "/film?t=" + TOKEN)
        check("w5 A4 (Ryan 12-04) a press on 'Ready player' shows the ready player on its first frame (open(true)) and NEVER starts the film; the page's film link still only shows it (open())", "fp.open(true).then(" in js and "fp.open();" in js and "if (fromPress) {" in fp_src and "v.play(" not in fp_src and "scrollIntoView" in fp_src and "#t=0.1" in fp_src, None)
        check("w5 A4 the player has its own controls (the person presses play) and no code starts the film", "controls: true" in fp_src and ".play(" not in fp_src and "autoplay" not in fp_src.lower(), None)
        check("v17 11 the older last-film door still answers (404 sentence when no film was made by the maker itself)", s in (200, 404) and not any(k.startswith("access-control-") for k in h), s)
finally:
    if srv is not None:
        srv.shutdown()
        srv.server_close()
    D.STATE.update(saved)

print()
for x in SKIPPED:
    print("SKIPPED section: " + x)
print("FAILED: " + ", ".join(FAILS) if FAILS else "all checks passed")
sys.exit(1 if FAILS else 0)
