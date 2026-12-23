"""Real-Chrome check of the Community page's report button, hidden-card filter and signed-out view, and of the draft /copyright/ page (WEB 2026-12-21; HOLD: nothing live).
    <pgvenv2>/Scripts/python tools/check-community-report.py SHOTS_DIR      (TEMP on D:; RYAGRAM_TEST_CHROME may name the headless-shell exe)
The site is served from this folder on 127.0.0.1. The pinned supabase-js (the same file the page's integrity hash names) is read from node_modules and handed to the page, so the browser really
checks the hash. Every request to the Supabase project is answered here, never sent: NO live URL, no network. Fonts and everything else are refused. A signed-in person is a session stored
under the same key the app uses, which is how the page finds the sign-in. Widths 375 and 1280, screenshots of each state."""
import functools
import hashlib
import base64
import json
import os
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(os.environ.get("TEMP", ".")) / "community-report-shots"
SHOTS.mkdir(parents=True, exist_ok=True)
SUPA = "https://jxtkfishqfxuptwjzczz.supabase.co"
LIB = ROOT / "node_modules" / "@supabase" / "supabase-js" / "dist" / "umd" / "supabase.js"
IDS = {"recipe": ["sample-phrase-strung", "sample-phrase-quick-cuts", "every-time-hard-cuts", "greeting-unhurried", "farewell-small-file"],
       "media": ["film-interstate", "film-fast-food", "film-housing", "film-cities"]}
fails = []


def check(ok, msg):
    print(("  ok   " if ok else "  FAIL ") + msg)
    if not ok:
        fails.append(msg)


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def b64(o):
    return base64.urlsafe_b64encode(json.dumps(o).encode()).rstrip(b"=").decode()


def session_json():
    exp = int(time.time()) + 86400 * 365
    jwt = ".".join([b64({"alg": "HS256", "typ": "JWT"}), b64({"sub": "00000000-0000-0000-0000-000000000002", "aud": "authenticated", "role": "authenticated", "exp": exp}), "sig"])
    return json.dumps({"access_token": jwt, "refresh_token": "r", "expires_in": 31536000, "expires_at": exp, "token_type": "bearer",
                       "user": {"id": "00000000-0000-0000-0000-000000000002", "aud": "authenticated", "role": "authenticated", "email": "test@example.invalid", "app_metadata": {}, "user_metadata": {}, "created_at": "2026-01-01T00:00:00Z"}})


def run(b, port, width, name, hidden=None, hidden_fail=False, signed_in=False, report_answer=None):
    """Opens the page; returns (page, seen) where seen lists every request this page tried."""
    seen = []
    ctx = b.new_context(viewport={"width": width, "height": 900})
    if signed_in:
        ctx.add_init_script("localStorage.setItem('sb-jxtkfishqfxuptwjzczz-auth-token', %s)" % json.dumps(session_json()))
    page = ctx.new_page()
    logs = []
    page.on("console", lambda m: logs.append((m.type, m.text)))
    page.on("pageerror", lambda e: logs.append(("pageerror", str(e))))

    def handle(route):
        u = route.request.url
        seen.append((route.request.method, u))
        if u.startswith(f"http://127.0.0.1:{port}/"):
            return route.continue_()
        if u.endswith("/supabase.js") and "jsdelivr" in u:
            return route.fulfill(status=200, content_type="application/javascript", body=LIB.read_bytes(), headers={"access-control-allow-origin": "*"})
        if u.startswith(SUPA) and route.request.method == "OPTIONS":
            return route.fulfill(status=204, headers={"access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*"})
        cors = {"access-control-allow-origin": "*"}
        if u.startswith(SUPA + "/rest/v1/rpc/community_hidden_list"):
            if hidden_fail:
                return route.fulfill(status=500, content_type="application/json", body=json.dumps({"message": "down"}), headers=cors)
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(hidden or []), headers=cors)
        if u.startswith(SUPA + "/rest/v1/rpc/my_community_report_add"):
            code, body = report_answer or (200, {"saved": True, "id": 1, "next": "review", "hidden": False})
            return route.fulfill(status=code, content_type="application/json", body=json.dumps(body), headers=cors)
        return route.abort()

    page.route("**/*", handle)
    page.goto(f"http://127.0.0.1:{port}/community/", wait_until="load")
    page.wait_for_timeout(700)
    page.__dict__["_logs"] = logs
    return page, seen, ctx, logs


def wait_text(loc, n=20):
    """The page's policy refuses eval, so wait by looking: up to five seconds for an answer longer than n characters."""
    for _ in range(50):
        if len(loc.inner_text()) > n:
            return
        time.sleep(0.1)


def overflow(page):
    return page.evaluate("document.documentElement.scrollWidth - window.innerWidth")


def shot(page, name):
    page.screenshot(path=str(SHOTS / name), full_page=True)


def main():
    if not LIB.exists():
        sys.exit("node_modules/@supabase/supabase-js is needed (npm ci)")
    sri = base64.b64encode(hashlib.sha384(LIB.read_bytes()).digest()).decode()
    check("integrity=\"sha384-%s\"" % sri in (ROOT / "community" / "index.html").read_text(encoding="utf-8"), "the supabase-js file read from node_modules is the one the page's integrity hash names")
    srv = serve()
    port = srv.server_address[1]
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": os.environ["RYAGRAM_TEST_CHROME"]} if os.environ.get("RYAGRAM_TEST_CHROME") else {}))
        for width in (375, 1280):
            tag = f"{width}"
            # 1. signed out, nothing hidden
            page, seen, ctx, logs = run(b, port, width, "out")
            cards = page.locator("[data-community-kind]")
            check(cards.count() == 9, f"{tag}: signed out: nine cards")
            check(page.locator("p.report-row[data-report=signed-out]").count() == 9, f"{tag}: signed out: every card says it")
            check(page.locator("p.report-row a[href='/app/']").first.inner_text() == "Sign in to report", f"{tag}: signed out: 'Sign in to report' links to /app/")
            check(page.locator("p.report-row a[href='/copyright/']").count() == 9, f"{tag}: signed out: the copyright notice link is on every card")
            check(page.locator("form.report-form, button.report-open, textarea").count() == 0, f"{tag}: signed out: no form, no button, no field")
            check(overflow(page) <= 0, f"{tag}: signed out: no sideways scrolling ({overflow(page)})")
            hosts = {u.split("/")[2] for _, u in seen}
            check(hosts <= {f"127.0.0.1:{port}", "cdn.jsdelivr.net", "jxtkfishqfxuptwjzczz.supabase.co", "fonts.googleapis.com", "fonts.gstatic.com"}, f"{tag}: only the page, the pinned library and the project were asked ({sorted(hosts)})")
            check(any("community_hidden_list" in u for _, u in seen), f"{tag}: the hidden list was asked for, signed out")
            check(not [l for l in logs if l[0] in ("pageerror",)], f"{tag}: no script error ({[l for l in logs if l[0] == 'pageerror']})")
            shot(page, f"community-signed-out-{tag}.png")
            ctx.close()
            # 2. two cards hidden
            page, seen, ctx, logs = run(b, port, width, "hid", hidden=[{"kind": "recipe", "id": "sample-phrase-strung"}, {"kind": "media", "id": "film-interstate"}, {"kind": "media", "id": "sample-phrase-quick-cuts"}])
            ids = page.eval_on_selector_all("[data-community-kind]", "els => els.map(e => e.id)")
            check(len(ids) == 7 and "sample-phrase-strung" not in ids and "film-interstate" not in ids and "sample-phrase-quick-cuts" in ids, f"{tag}: hiding: the two listed cards are gone, a wrong-kind entry hides nothing ({len(ids)} left)")
            tops = page.eval_on_selector_all("section.recipe-card", "els => els.map(e => e.getBoundingClientRect().top)")
            check(all(a < b2 for a, b2 in zip(tops, tops[1:])), f"{tag}: hiding: the cards that are left run on with no gap or overlap")
            shot(page, f"community-hidden-{tag}.png")
            ctx.close()
            # 3. the list fails
            page, seen, ctx, logs = run(b, port, width, "fail", hidden_fail=True)
            check(page.locator("[data-community-kind]").count() == 9, f"{tag}: a failed list: every card is shown")
            check(any("hidden list" in t for k, t in logs), f"{tag}: a failed list is logged")
            ctx.close()
            # 4. signed in
            page, seen, ctx, logs = run(b, port, width, "in", signed_in=True)
            check(page.locator("button.report-open").count() == 9, f"{tag}: signed in: 'Report this' on every card")
            check(page.locator("p.report-row[data-report=signed-out]").count() == 0, f"{tag}: signed in: no signed-out line (the page found the app's sign-in)")
            card = page.locator("#sample-phrase-strung")
            card.locator("button.report-open").click()
            form = card.locator("form.report-form")
            check(form.locator("input[type=radio]").count() == 7 and form.locator("textarea").count() == 1, f"{tag}: the form has seven reasons and one note")
            check(form.locator("input[type=text], input[type=email], input[type=tel]").count() == 0, f"{tag}: the form collects no name, address or contact")
            sizes = form.evaluate("f => [...f.querySelectorAll('label.choice, button')].map(e => Math.round(e.getBoundingClientRect().height))")
            check(min(sizes) >= 44, f"{tag}: every choice and button is at least 44 px tall ({min(sizes)})")
            check(overflow(page) <= 0, f"{tag}: the open form does not scroll sideways ({overflow(page)})")
            card.scroll_into_view_if_needed()
            shot(page, f"community-form-open-{tag}.png")
            form.locator("button[type=submit]").click()
            page.wait_for_timeout(200)
            check("Pick why you are reporting this." in form.locator("p.report-status").inner_text(), f"{tag}: no reason: the rules' sentence, nothing sent")
            check(not any("my_community_report_add" in u for _, u in seen), f"{tag}: nothing was sent without a reason")
            form.locator("input[value=copyright]").check()
            form.locator("textarea").fill("It is my drawing.")
            form.locator("button[type=submit]").click()
            wait_text(form.locator("p.report-status"))
            st = form.locator("p.report-status").inner_text()
            check(st.startswith("For a copyright claim, use the copyright notice page") and form.locator("p.report-status a[href='/copyright/']").count() == 1, f"{tag}: a copyright report answers with the rules' words and the notice link")
            sent = [r for r in seen if "my_community_report_add" in r[1] and r[0] == "POST"]
            check(len(sent) == 1, f"{tag}: one report was sent")
            shot(page, f"community-answer-copyright-{tag}.png")
            ctx.close()
            # 5. a server sentence is shown as it is
            page, seen, ctx, logs = run(b, port, width, "dupe", signed_in=True, report_answer=(409, {"code": "PT409", "message": "You have already reported this. A person will look at it."}))
            card = page.locator("#film-housing")
            card.locator("button.report-open").click()
            card.locator("input[value=harassment]").check()
            card.locator("button[type=submit]").click()
            wait_text(card.locator("p.report-status"))
            check(card.locator("p.report-status").inner_text() == "You have already reported this. A person will look at it.", f"{tag}: the server's own sentence is shown as it is")
            check(card.locator("button[type=submit]").is_enabled(), f"{tag}: the form stays open to try again")
            shot(page, f"community-server-sentence-{tag}.png")
            ctx.close()
            # 6. the draft copyright page
            ctx = b.new_context(viewport={"width": width, "height": 900})
            page = ctx.new_page()
            page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(f"http://127.0.0.1:{port}/") else r.abort())
            page.goto(f"http://127.0.0.1:{port}/copyright/", wait_until="load")
            first = page.locator("main > *").first.inner_text()
            check(first == "Draft, pending legal review", f"{tag}: /copyright/ starts with 'Draft, pending legal review'")
            check(page.locator("meta[name=robots]").get_attribute("content") == "noindex", f"{tag}: /copyright/ is noindex")
            check(overflow(page) <= 0, f"{tag}: /copyright/ does not scroll sideways ({overflow(page)})")
            shot(page, f"copyright-{tag}.png")
            ctx.close()
        b.close()
    srv.shutdown()
    print("FAILED: %d" % len(fails) if fails else "all checks passed")
    sys.exit(1 if fails else 0)


main()
