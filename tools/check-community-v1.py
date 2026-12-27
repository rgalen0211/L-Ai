"""Real-Chrome check of the Community v1 pages: the feed, a profile, the post page in each state, and a report (WEB 2026-12-21; HOLD: nothing live).
    <pgvenv2>/Scripts/python tools/check-community-v1.py SHOTS_DIR      (TEMP on D:; RYAGRAM_TEST_CHROME may name the headless-shell exe)
The site is served from this folder on 127.0.0.1. The pinned supabase-js is read from node_modules and handed to the page, so the browser really checks the integrity hash. Every request to the
Supabase project is answered here from made-up data, never sent: NO live URL, no network. Everything else (fonts, YouTube) is refused. Widths 375 and 1280, a screenshot of each state."""
import base64
import functools
import json
import os
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(os.environ.get("TEMP", ".")) / "community-v1-shots"
SHOTS.mkdir(parents=True, exist_ok=True)
SUPA = "https://jxtkfishqfxuptwjzczz.supabase.co"
LIB = ROOT / "node_modules" / "@supabase" / "supabase-js" / "dist" / "umd" / "supabase.js"
UID = "00000000-0000-0000-0000-000000000002"
RECIPE = ROOT / "community" / "files" / "every-time-hard-cuts.json"
fails = []


def check(ok, msg):
    print(("  ok   " if ok else "  FAIL ") + msg)
    if not ok:
        fails.append(msg)


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def b64(o):
    return base64.urlsafe_b64encode(json.dumps(o).encode()).rstrip(b"=").decode()


def session_json():
    exp = int(time.time()) + 86400 * 365
    jwt = ".".join([b64({"alg": "HS256", "typ": "JWT"}), b64({"sub": UID, "aud": "authenticated", "role": "authenticated", "exp": exp}), "sig"])
    return json.dumps({"access_token": jwt, "refresh_token": "r", "expires_in": 31536000, "expires_at": exp, "token_type": "bearer",
                       "user": {"id": UID, "aud": "authenticated", "role": "authenticated", "email": "test@example.invalid", "app_metadata": {}, "user_metadata": {}, "created_at": "2026-01-01T00:00:00Z"}})


def card(n, kind, title, **over):
    c = {"id": "p" + str(n) * 22, "kind": kind, "item_kind": "recipe" if kind == "recipe" else "media", "title": title, "summary": "A made-up post for the browser check.", "licence": "CC0-1.0" if kind == "recipe" else None,
         "youtube_id": None, "credit": None, "at": "2026-12-21T12:00:00+00:00", "film_slug": None, "handle": "ryagram", "display_name": "Ryagram", "official": True}
    c.update(over)
    return c


CARDS = [card(1, "recipe", "A phrase, strung together"),
         card(2, "film", "A made-up film", film_slug="made-up-film", handle="maker-one", display_name="Maker One", official=False),
         card(3, "video", "A made-up video", youtube_id="dQw4w9WgXcQ", credit="Made by Ryagram."),
         card(4, "recipe", "Averyveryveryveryveryveryveryveryveryverylongwordtitle", handle="a-very-long-handle-of-thirty-c", display_name="Maker", official=False)]
PROFILE = {"handle": "maker-one", "display_name": "Maker One", "bio": "I make recipes. <b>This is text, not bold.</b>", "official": False, "since": "2026-12-21T12:00:00+00:00", "posts": CARDS[1:2]}
ME = {"handle": "maker-one", "display_name": "Maker One", "bio": None, "official": False}
MINE = [{"id": "p" + "7" * 22, "kind": "recipe", "title": "Cut the words", "status": "public", "at": "2026-12-21T12:00:00+00:00", "hidden": False},
        {"id": "p" + "8" * 22, "kind": "recipe", "title": "Another one", "status": "waiting_review", "at": "2026-12-21T11:00:00+00:00", "hidden": False}]


def open_page(b, port, width, path, state, signed_in=False):
    ctx = b.new_context(viewport={"width": width, "height": 900}, accept_downloads=True)
    if signed_in:
        ctx.add_init_script("localStorage.setItem('sb-jxtkfishqfxuptwjzczz-auth-token', %s)" % json.dumps(session_json()))
    page = ctx.new_page()
    logs, seen = [], []
    page.on("console", lambda m: logs.append((m.type, m.text)))
    page.on("pageerror", lambda e: logs.append(("pageerror", str(e))))
    cors = {"access-control-allow-origin": "*"}

    def handle(route):
        u = route.request.url
        seen.append((route.request.method, u))
        if u.startswith(f"http://127.0.0.1:{port}/"):
            return route.continue_()
        if u.endswith("/supabase.js") and "jsdelivr" in u:
            return route.fulfill(status=200, content_type="application/javascript", body=LIB.read_bytes(), headers=cors)
        if not u.startswith(SUPA):
            return route.abort()
        if route.request.method == "OPTIONS":
            return route.fulfill(status=204, headers={**cors, "access-control-allow-headers": "*", "access-control-allow-methods": "*"})
        name = u.split("/rpc/")[-1].split("?")[0]
        answers = {"community_hidden_list": [], "community_feed": state.get("feed", CARDS), "community_profile": state.get("profile"),
                   "community_recipe": json.loads(RECIPE.read_text(encoding="utf-8")), "my_community_posts": state.get("mine"),
                   "my_community_report_add": {"saved": True, "next": "review", "hidden": False}, "my_community_post_recipe": {"id": "p" + "9" * 22, "status": "public", "review": []}}
        if name not in answers or (name == "community_feed" and state.get("feed_down")):
            return route.fulfill(status=500, content_type="application/json", body=json.dumps({"message": "down"}), headers=cors)
        return route.fulfill(status=200, content_type="application/json", body=json.dumps(answers[name]), headers=cors)

    page.route("**/*", handle)
    page.goto(f"http://127.0.0.1:{port}{path}", wait_until="load")
    page.wait_for_timeout(700)
    return page, seen, ctx, logs


def common(page, logs, width, what):
    over = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    check(over <= 0, f"{width} {what}: no sideways scrolling ({over})")
    bad = [t for k, t in logs if k == "pageerror" or "Content Security Policy" in t]
    check(not bad, f"{width} {what}: no script error, nothing refused by the page's policy ({bad[:2]})")
    page.screenshot(path=str(SHOTS / f"{what}-{width}.png"), full_page=True)


def shown(page):
    """Which parts of the post page a person can see."""
    return {k for k in ("signedout", "closed", "profile", "recipe", "films", "mine") if page.locator(f"[data-post-{k}]").is_visible()}


def main():
    if not LIB.exists():
        sys.exit("node_modules/@supabase/supabase-js is needed (npm ci)")
    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": os.environ["RYAGRAM_TEST_CHROME"]} if os.environ.get("RYAGRAM_TEST_CHROME") else {}))
        for w in (375, 1280):
            # the feed, signed out
            page, seen, ctx, logs = open_page(b, port, w, "/community/", {})
            check(page.locator("[data-community-kind]").count() == 4 and page.locator("[data-community-static]").count() == 0, f"{w} feed: the four posts replace the Beta 1 cards")
            check(page.locator("iframe").count() == 0 and not any("youtube" in u or "ytimg" in u for _, u in seen), f"{w} feed: nothing from YouTube before a click")
            check(not page.locator("[data-community-note]").is_visible() and not page.locator("[data-community-more]").is_visible(), f"{w} feed: no failure note, no Load more for four posts")
            common(page, logs, w, "feed")
            # the side column: beside the feed on a wide screen; folded under one button on a phone
            side, fold = page.locator(".community-side"), page.locator("[data-community-side-button]")
            if w == 375:
                check(fold.is_visible() and not side.is_visible(), f"{w} feed: the side column is folded under its button")
                fold.click()
                check(side.is_visible() and fold.get_attribute("aria-expanded") == "true", f"{w} feed: the button opens it")
                fold.click()
            else:
                check(side.is_visible() and not fold.is_visible(), f"{w} feed: the side column shows beside the posts")
            check(page.locator(".community-sorts button:disabled").count() == 2 and page.locator(".community-vote button:disabled").count() == 4, f"{w} feed: Hot, Top and the votes are off")
            before = len([u for _, u in seen if "community_feed" in u])
            page.locator('[data-community-filter="video"]').click()
            page.wait_for_timeout(500)
            check(len([u for _, u in seen if "community_feed" in u]) == before + 1, f"{w} feed: a kind button asks the server again")
            page.locator('[data-community-filter=""]').click()
            page.wait_for_timeout(500)
            with page.expect_download() as d:
                page.locator("button.recipe-use").first.click()
            check(d.value.suggested_filename.endswith(".json"), f"{w} feed: 'Use this recipe' downloads a .json file ({d.value.suggested_filename})")
            pic, btn = page.locator("div.community-video-holder").first.bounding_box(), page.locator("button.community-play").first.bounding_box()
            check(btn["y"] >= pic["y"] + pic["height"], f"{w} feed: the Play button is under the picture, not on it")
            page.locator("button.community-play").click()
            page.wait_for_timeout(300)
            src = page.locator("iframe.community-video").get_attribute("src")
            check(src.startswith("https://www.youtube-nocookie.com/embed/"), f"{w} feed: the click makes the no-cookie player")
            check(not [t for _, t in logs if "Content Security Policy" in t], f"{w} feed: the player is allowed by the policy")
            ctx.close()
            # the feed cannot load
            page, seen, ctx, logs = open_page(b, port, w, "/community/", {"feed_down": True})
            check(page.locator("[data-community-kind]").count() == 9 and page.locator("[data-community-note]").is_visible(), f"{w} feed down: the Beta 1 cards and the note")
            common(page, logs, w, "feed-failed")
            ctx.close()
            # a profile
            page, seen, ctx, logs = open_page(b, port, w, "/community/profile/?h=maker-one", {"profile": PROFILE})
            check(page.locator("[data-profile-name]").inner_text() == "Maker One" and page.locator("[data-community-kind]").count() == 1, f"{w} profile: name and one post")
            check(page.locator("[data-profile-bio] b").count() == 0 and "<b>" in page.locator("[data-profile-bio]").inner_text(), f"{w} profile: a bio with markup is shown as text")
            check(not page.locator("[data-profile-mark]").is_visible(), f"{w} profile: no Ryagram mark on a person")
            common(page, logs, w, "profile")
            ctx.close()
            page, seen, ctx, logs = open_page(b, port, w, "/community/profile/?h=nobody-here", {"profile": None})
            check("No profile with that name" in page.locator("[data-profile-status]").inner_text() and not page.locator("[data-profile-box]").is_visible(), f"{w} unknown profile: the plain message")
            common(page, logs, w, "profile-unknown")
            ctx.close()
            # the post page, each state
            states = [("post-signed-out", False, {}, {"signedout"}),
                      ("post-closed", True, {"mine": {"profile": ME, "posting_open": False, "posts": MINE}}, {"closed", "mine"}),
                      ("post-profile-form", True, {"mine": {"profile": None, "posting_open": True, "posts": []}}, {"profile", "mine"}),
                      ("post-recipe-form", True, {"mine": {"profile": ME, "posting_open": True, "posts": MINE}}, {"recipe", "films", "mine"})]
            for name, signed, state, want in states:
                page, seen, ctx, logs = open_page(b, port, w, "/community/post/", state, signed_in=signed)
                check(shown(page) == want, f"{w} {name}: shows exactly {sorted(want)} (saw {sorted(shown(page))})")
                common(page, logs, w, name)
                if name == "post-recipe-form":
                    page.locator("[data-field=title]").fill("Cut the words")
                    page.locator("[data-field=summary]").fill("A recipe that cuts the moments together.")
                    page.locator("[data-field=licence]").select_option("CC0-1.0")
                    page.locator("[data-field=declared]").check()
                    page.locator("[data-field=file]").set_input_files(str(RECIPE))
                    page.locator("[data-form=recipe] button[type=submit]").click()
                    for _ in range(50):
                        if page.locator("[data-post-status]").inner_text():
                            break
                        time.sleep(0.1)
                    check(page.locator("[data-post-status]").inner_text() == "Posted", f"{w} post: a clean recipe says Posted ({page.locator('[data-post-status]').inner_text()!r})")
                    common(page, logs, w, "post-posted")
                ctx.close()
            # a report, from a feed card
            page, seen, ctx, logs = open_page(b, port, w, "/community/", {}, signed_in=True)
            c = page.locator("[data-community-kind]").nth(2)
            c.locator("button.report-open").click()
            c.locator("input[value=harassment]").check()
            common(page, logs, w, "report-form")
            c.locator("form.report-form button[type=submit]").click()
            for _ in range(50):
                if len(c.locator("p.report-status").inner_text()) > 20:
                    break
                time.sleep(0.1)
            check(len([1 for m, u in seen if m == "POST" and "my_community_report_add" in u]) == 1, f"{w} report: one report was sent")
            common(page, logs, w, "report-sent")
            ctx.close()
        b.close()
    srv.shutdown()
    print("FAILED: %d" % len(fails) if fails else "all checks passed")
    sys.exit(1 if fails else 0)


main()
