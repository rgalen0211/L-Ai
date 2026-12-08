"""The desktop app's SHELL and HOME in REAL Chrome, with the REAL maker and a stand-in site (FACES 12-06; Ryan's notes of 12-06 17:53).

    py -I -B tools/check-app-home-chrome.py <a Ryagram folder that has ryagram/local (a kit folder or a checkout)> <scratch base folder on D:> [screenshot folder]

What it proves (everything named is invented; the website address is answered by the check itself, nothing leaves this computer):
  A  the top bar has exactly Home, Compilations, Game night, My films, Settings (in that order, no Karaoke), plus ONE account item on the right that shows the MASKED address (first character, three stars,
     @domain) and never the whole one; signed out it says Sign in; both open Settings AT THE TOP.
  B  Home: every tile is ONE real link (an anchor whose content is the tile; no button or link inside; no Start or Open button); the whole card works with the mouse, Enter and Space; a keyboard focus ring and a
     hover state show; the screen-reader name is the title. The AI tile is absent with no request and says how many are waiting with some. Song and Karaoke tiles never appear unless the feature is on (Karaoke never).
  C  Settings is its own view that starts at the top, holds the account, the site-films switch and the log note as compact blocks (each under 220 px at 1100 px), and does NOT hold the AI card; Compilations holds
     the AI card (first) and New compilation; Game night holds the Karaoke link only when the feature is on.
  D  the Data films link opens the website in a new tab with noopener; the address hash picks the view (a deep link keeps the token; Back works; a hidden view is truly hidden); every tab title follows the view
     and each separate page has its own title; no sideways scroll at 1280 and 390 px; every control is at least 44 px; no script error.
Screenshots (Home, Settings, Game night with the Karaoke link; 1280 and 390 px) go to the folder named, else beside the scratch run."""
import importlib.util
import json
import re
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
ENGINE = Path(sys.argv[1]).resolve()
BASE = Path(sys.argv[2])
SHOTS = Path(sys.argv[3]) if len(sys.argv) > 3 else None
FAILED = []
DOT = "·"


def wait(pg, js, t=5000):
    """Wait for a page condition; False when it never came (the check lines after it then FAIL by name, the run does not stop)."""
    try:
        pg.wait_for_function(js, timeout=t)
        return True
    except Exception:  # noqa: BLE001
        return False


def check(ok, what):
    print(("  ok   " if ok else "  FAIL ") + what)
    if not ok:
        FAILED.append(what)


spec = importlib.util.spec_from_file_location("desktop_maker", HERE / "desktop_maker.py")
dm = importlib.util.module_from_spec(spec)
sys.modules["desktop_maker"] = dm
spec.loader.exec_module(dm)
import ryagram_requests as RQ  # noqa: E402
import ryagram_signin as si  # noqa: E402

EMAIL = "gina.tester@example-mail.test"
MASKED = "g***@example-mail.test"
SHA = "ab" * 32
BASE_REQ = {"schema": "ryagram.compilation-request/0", "search": "every", "song": False, "clean_cuts": False, "rules": []}
SIGNED_IN = {"enabled": True, "state": "signed_in", "email": EMAIL, "computer_name": "Test PC", "approved_until": "2026-12-28", "days_since_check": 0, "paused": False, "note": ""}
NODE = {"enabled": True, "allowed": True, "on": False, "can_render": True, "phase": "off", "message": "", "last": "", "uploads": []}


class FakeSignIn:
    def __init__(self, n):
        self.n = n

    def status(self):
        return {"state": "signed_in"}

    def api(self, method, route, body):
        rows = [("Moon film " + str(i), "1111111%d-2222-3333-4444-555555555555" % i, {**BASE_REQ, "phrase": "purple banana %d" % i, "folders": ["Holiday Clips"], "note": "For Friday."}, SHA) for i in range(self.n)]
        return 200, {"requests": [{"project_id": p, "title": t, "request": r, "sha256": s, "updated_at": "2026-12-06T10:00:00Z"} for t, p, r, s in rows]}


def serve(tmp, name, requests, signed, features, site=True):
    rec = tmp / (name + "-recipes")
    rec.mkdir()
    for n in list((ENGINE / "recipes").glob("*.json"))[:2]:
        shutil.copy(n, rec / n.name)
    srv = dm.make_server(ENGINE, rec, tmp / (name + "-work"), tmp / (name + "-films"), port=0, token="tok", activity=False, site="https://jxtkfishqfxuptwjzczz.supabase.co/functions/v1/node" if site else None,
                         signin_store=si.MemoryStore(), approval_hosts=("uselai.com",))
    dm.STATE["song_on"], dm.STATE["kar_on"] = bool(features), bool(features)
    if site:
        airq = RQ.AiRequests(FakeSignIn(requests))
        airq.status(force=True)
        dm.STATE["airq"] = airq
        dm.signin_status = (lambda: dict(SIGNED_IN)) if signed else (lambda: {"enabled": True, "state": "signed_out", "computer_name": "Test PC"})
        dm.node_status = lambda: dict(NODE)
    else:
        dm.signin_status, dm.node_status = real_status, real_node
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{dm.STATE['port']}/?t=tok"


# ---- no house folder, session name or D:/ path in anything the new shell ships (the module, the separate pages' files, the served page, the shell stylesheet and the shell's own part of the page script)
LEAK = re.compile(r"Ryagram-scratch|D:/|D:\\|\bWEB\b|CONNECT|FACES|RENDERER|\bRyan\b")
dm.STATE.update(song_on=True, kar_on=True, edit_on=False, live_on=False, data_on=False)
_js = dm.maker_js()
_shell_js = _js[_js.index("// ---- THE APP SHELL"):_js.index("if (new URLSearchParams(location.search).get('advanced') === '1') {")]
_ship = {"maker_app_shell.py": (HERE / "maker_app_shell.py").read_text(encoding="utf-8"), "served page": dm.page_html(), "shell stylesheet": dm._shell().css_text(), "shell part of the page script": _shell_js}
for _f in sorted(HERE.glob("maker-*/*.html")):
    _ship[_f.parent.name + "/" + _f.name] = _f.read_text(encoding="utf-8")
_hits = {k: sorted(set(LEAK.findall(v))) for k, v in _ship.items() if LEAK.search(v)}
check(not _hits and len(_ship) >= 11, f"no house folder, session name or D:/ path in what the shell ships ({len(_ship)} files and parts scanned; hits {_hits})")


tmp = Path(tempfile.mkdtemp(prefix="ZZThome-", dir=str(BASE)))
shots = SHOTS or (tmp / "shots")
shots.mkdir(parents=True, exist_ok=True)
errors, outside = [], []
srv = None
real_status, real_node = dm.signin_status, dm.node_status
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome")

        def newpage(w, h=900):
            ctx = b.new_context(viewport={"width": w, "height": h})
            ctx.route("https://ryagram.com/**", lambda r: r.fulfill(status=200, content_type="text/html", body="<title>stand-in</title>"))
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.on("request", lambda r: outside.append(r.url) if not re.match(r"^(http://127\.0\.0\.1:\d+/|https://ryagram\.com/|data:|blob:)", r.url) else None)
            return ctx, pg

        def go(pg, url, view):
            pg.goto(url + ("#" + view if view != "home" else ""), wait_until="load")
            pg.wait_for_function("(v) => !document.getElementById('view-' + v).hidden", arg=view, timeout=20000)

        def visible_views(pg):
            return pg.evaluate("() => [...document.querySelectorAll('.app-view')].filter(v => !v.hidden).map(v => v.id)")

        # ================= server A: signed in, 2 waiting requests, song and karaoke on
        srv, url = serve(tmp, "a", 2, True, True)
        ctx, pg = newpage(1100, 900)
        go(pg, url, "home")
        pg.wait_for_function("() => !document.getElementById('tile-ai').hidden && document.getElementById('app-account').textContent.length > 0", timeout=30000)

        # ---- A: the bar
        nav = pg.evaluate("() => [...document.querySelectorAll('.app-nav a')].map(a => a.textContent.trim())")
        check(nav == ["Home", "Compilations", "Game night", "My films", "Settings"], f"the top bar has exactly the five items in order ({nav})")
        check("Karaoke" not in pg.inner_text(".app-top"), "Karaoke is not in the top bar")
        check(pg.locator(".app-nav a").evaluate_all("els => els.every(a => a.tagName === 'A' && a.getAttribute('href').startsWith('#'))"), "the bar items are real links")
        acct = pg.locator("#app-account")
        txt, lab = acct.inner_text(), acct.get_attribute("aria-label") or ""
        check(txt == MASKED, f"signed in: the top-right item shows the masked address ({txt!r})")
        check(EMAIL not in pg.content().split("</header>")[0] and EMAIL.split("@")[0] not in txt + lab, "the whole address is nowhere in the top bar (text, label, attributes)")
        check(MASKED in lab and "Settings" in lab, f"its screen-reader name says who and where it goes ({lab!r})")
        check(pg.evaluate("document.querySelector('.app-nav a[aria-current=page]').textContent") == "Home", "Home is the page the bar marks")

        # ---- B: the tiles
        tiles = pg.evaluate("() => [...document.querySelectorAll('.app-tiles > *')].map(t => [t.tagName, t.id, t.hidden])")
        check(all(t[0] == "A" for t in tiles) and len(tiles) == 5, f"every tile is ONE anchor, five of them ({tiles})")
        check(pg.evaluate("() => [...document.querySelectorAll('.app-tile')].every(t => !t.querySelector('a, button, input, select, textarea, [role=button]'))"), "no tile has a button or a link inside it")
        check(pg.evaluate("() => ![...document.querySelectorAll('#view-home button, #view-home [role=button], .app-tile .button')].length"), "there are no Start or Open buttons on Home")
        check(pg.evaluate("() => ![...document.querySelectorAll('.app-tile')].some(t => /^(Start|Open)$/.test(t.textContent.trim()) || /\\b(Start|Open)\\b/.test(t.querySelector('p').textContent))"), "no tile says Start or Open")
        names = [t for t in ["Make a compilation", "Make a song", "Game night", "What your AI asked for", "My films"] if pg.locator(".app-tiles").get_by_role("link", name=t, exact=True).count() == 1]
        check(len(names) == 5, f"the screen-reader name of each tile is its title ({names})")
        tt = pg.evaluate("() => [...document.querySelectorAll('.app-tile:not([hidden]) h2')].map(h => h.textContent)")
        check(tt == ["Make a compilation", "Make a song", "Game night", "What your AI asked for", "My films"], f"the tiles, in the paper's order ({tt})")
        check("Karaoke" not in pg.inner_text(".app-tiles").replace("and Karaoke", ""), "no tile is Karaoke")
        check(pg.locator("#tile-ai-d").inner_text() == "2 waiting", f"the AI tile says how many are waiting ({pg.locator('#tile-ai-d').inner_text()!r})")
        check(pg.locator("#tile-ai").get_attribute("href") == "#compilations", "the AI tile goes to Compilations")
        check(pg.locator("#song-link").get_attribute("href") == "#mode=song", "the Make a song tile is the song link: it opens the song mode of the Compilations view (12-08 restack: the song page is a mode there, so no token goes in the address)")
        # hover and the whole card
        tile = pg.locator("#tile-compilations")
        before = tile.evaluate("e => getComputedStyle(e).borderColor")
        tile.hover(position={"x": 6, "y": 6})
        pg.wait_for_timeout(250)
        after = tile.evaluate("e => getComputedStyle(e).borderColor")
        check(before != after and tile.evaluate("e => getComputedStyle(e).cursor") == "pointer", f"a tile has a hover state and a pointer ({before} -> {after})")
        tile.click(position={"x": 6, "y": 6})
        wait(pg, "() => location.hash === '#compilations' && !document.getElementById('view-compilations').hidden")
        check(visible_views(pg) == ["view-compilations"], "pressing the corner of a card (no text there) opens it")
        pg.go_back()
        wait(pg, "() => !document.getElementById('view-home').hidden")
        check(visible_views(pg) == ["view-home"], "the Back button returns to Home")
        pg.go_forward()
        wait(pg, "() => !document.getElementById('view-compilations').hidden")
        pg.go_back()
        wait(pg, "() => !document.getElementById('view-home').hidden")
        # the keyboard: Tab to a tile, see the ring, Enter and Space
        pg.evaluate("() => { document.activeElement && document.activeElement.blur(); window.scrollTo(0, 0); }")
        got = False
        for _ in range(30):
            pg.keyboard.press("Tab")
            if pg.evaluate("document.activeElement.id") == "tile-games":
                got = True
                break
        check(got, "Tab reaches the Game night tile")
        ring = pg.evaluate("() => { const s = getComputedStyle(document.activeElement); return [s.outlineStyle, parseFloat(s.outlineWidth)]; }")
        check(ring[0] != "none" and ring[1] >= 2, f"the focused tile shows a focus ring ({ring})")
        pg.keyboard.press("Enter")
        try:
            pg.wait_for_function("() => location.hash === '#games' && !document.getElementById('view-games').hidden", timeout=5000)
        except Exception:  # noqa: BLE001  (a key that does nothing is a FAIL line below, not a stop)
            pass
        check(visible_views(pg) == ["view-games"], "Enter opens the focused tile")
        pg.go_back()
        wait(pg, "() => !document.getElementById('view-home').hidden")
        pg.locator("#tile-films").focus()
        pg.keyboard.press("Space")
        try:
            pg.wait_for_function("() => location.hash === '#films' && !document.getElementById('view-films').hidden", timeout=5000)
        except Exception:  # noqa: BLE001  (a key that does nothing is a FAIL line below, not a stop)
            pass
        check(visible_views(pg) == ["view-films"], "Space opens the focused tile")
        pg.go_back()
        wait(pg, "() => !document.getElementById('view-home').hidden")

        # ---- the log line on Home (a first-time person sees it before the first step)
        lnote = pg.locator("#home-log-note")
        ltext = lnote.inner_text() if lnote.count() == 1 else ""
        check("keeps a short log on this computer" in ltext and "The log is never sent anywhere" in ltext, f"Home says in one plain line that a short log is kept on this computer and that the log is never sent ({ltext!r})")
        if lnote.count() == 1:
            pg.locator("#home-log-link").click()
            wait(pg, "() => location.hash === '#settings' && !document.getElementById('view-settings').hidden")
            check(visible_views(pg) == ["view-settings"], "the log line's link opens Settings")
            pg.go_back()
            wait(pg, "() => !document.getElementById('view-home').hidden")

        # ---- D: the website link
        link = pg.locator("#data-films-link")
        if not link.count():
            check(False, "the slim link names the website and goes to https://ryagram.com/ (the link is missing from Home)")
        else:
            check(link.inner_text() == "Data films: make them on ryagram.com" and link.get_attribute("href") == "https://ryagram.com/", "the slim link names the website and goes to https://ryagram.com/")
            rel = (link.get_attribute("rel") or "").split()
            check(link.get_attribute("target") == "_blank" and "noopener" in rel and "noreferrer" in rel, f"it opens in a new tab with noopener noreferrer ({link.get_attribute('target')}, {rel})")
            with ctx.expect_page() as pop:
                link.click()
            np_ = pop.value
            np_.wait_for_load_state()
            check(np_.url == "https://ryagram.com/" and np_.evaluate("window.opener === null"), f"a new tab opened on the website and cannot reach the app ({np_.url})")
            np_.close()
        check(pg.url.endswith("?t=tok"), "the app tab stayed where it was")
        pg.screenshot(path=str(shots / "home-1100.png"))

        # ---- C: Compilations, Game night, Settings
        go(pg, url, "compilations")
        check(visible_views(pg) == ["view-compilations"], "#compilations shows only Compilations")
        pg.wait_for_function("() => !document.getElementById('airq').hidden && !document.getElementById('newreq').hidden", timeout=30000)
        tops = pg.evaluate("() => [document.querySelector('#airq').getBoundingClientRect().top, document.querySelector('#newreq').getBoundingClientRect().top, document.querySelector('#manual').getBoundingClientRect().top]")
        check(tops[0] < tops[1] < tops[2], f"Compilations: the AI card is first, then New compilation, then the by-hand section ({tops})")
        check(pg.evaluate("() => !!document.querySelector('#view-compilations #airq') && !!document.querySelector('#view-compilations #newreq') && !!document.querySelector('#view-compilations #manual')"), "the AI card, New compilation and Make a film by hand are in Compilations")
        pg.locator("#view-compilations h1").wait_for()
        check(pg.locator("#airq-list > li").count() == 2, "the AI card lists the two stand-in requests")
        go(pg, url, "games")
        check(pg.locator("#view-games #gamenight").is_visible() and pg.locator("#view-games #kar-link").is_visible(), "Game night holds the card and, with the feature on, the Karaoke link")
        check(pg.locator("#kar-link").inner_text() == "Karaoke (Beta)" and pg.locator("#kar-link").get_attribute("href").startswith("/karaoke?t=tok"), "the link says Karaoke (Beta) and carries the token")
        go(pg, url, "films")
        check(pg.locator("#view-films #links").count() == 1 and pg.locator("#view-films #play-card").count() == 1, "My films holds the film card and the private-link card")
        # Settings: reached from the account item, from a scrolled page, lands at the top
        pg.set_viewport_size({"width": 1100, "height": 300})
        go(pg, url, "compilations")
        pg.evaluate("() => window.scrollTo(0, 5000)")
        sy = pg.evaluate("window.scrollY")
        check(sy > 100, f"(set-up) the Compilations page was scrolled down ({sy} px)")
        pg.locator("#app-account").click()
        wait(pg, "() => location.hash === '#settings' && !document.getElementById('view-settings').hidden")
        pg.wait_for_timeout(300)
        check(pg.evaluate("location.hash") == "#settings", "the account item opens Settings")
        check(pg.evaluate("window.scrollY") == 0, f"the account item opens Settings scrolled to the TOP (scrollY {pg.evaluate('window.scrollY')})")
        sig_top = pg.evaluate("document.getElementById('signin').getBoundingClientRect().top")
        check(pg.locator("#signin").is_visible() and sig_top < 200, f"the account card is visible near the top ({sig_top:.0f} px)")
        pg.go_back()
        wait(pg, "() => !document.getElementById('view-compilations').hidden")
        check(visible_views(pg) == ["view-compilations"], "Back from Settings returns to Compilations")
        pg.set_viewport_size({"width": 1100, "height": 900})
        go(pg, url, "settings")
        pg.wait_for_function("() => !document.getElementById('node').hidden && !document.getElementById('signin').hidden && document.getElementById('signin-who')", timeout=30000)
        blocks = pg.evaluate("() => [...document.querySelectorAll('.app-settings > .logbox')].filter(b => !b.hidden).map(b => [b.id, Math.round(b.getBoundingClientRect().height)])")
        check([x[0] for x in blocks] == ["signin", "node", "log-card"], f"Settings holds the account, the site-films switch and the log note, in that order ({blocks})")
        check(all(h < 220 for _i, h in blocks), f"each Settings block is under 220 px tall at 1100 px ({blocks})")
        check(pg.evaluate("() => !document.querySelector('#view-settings #airq, #view-settings #newreq, #view-settings #tile-ai')"), "the AI card is not in Settings")
        hs = pg.evaluate("() => [...document.querySelectorAll('.app-settings > .logbox > h2')].map(h => parseFloat(getComputedStyle(h).fontSize))")
        check(all(x <= 17 for x in hs), f"Settings headings are small ({hs} px)")
        words = pg.inner_text("#view-settings")
        for must in ["Your Ryagram account", "Check my account", "Remove from this computer", "This computer renders my site films", "Let this computer make my site films", "A note about a small log", "Keep this log"]:
            check(must in words, f"Settings keeps today's words: {must}")
        check(pg.evaluate("() => ['signin-check', 'signin-remove', 'node-on', 'log-on', 'log-path', 'signin-who', 'node-state', 'log-state'].every(i => document.getElementById(i))"), "the old element ids are still in Settings")
        pg.screenshot(path=str(shots / "settings-1100.png"), full_page=True)

        # ---- D: titles, routing
        for view, want in [("home", "Home"), ("compilations", "Compilations"), ("games", "Game night"), ("films", "My films"), ("settings", "Settings")]:
            go(pg, url, view)
            check(pg.title() == want + " " + DOT + " Ryagram", f"the tab title follows the view: {view} -> {pg.title()!r}")
        pg.goto("about:blank")
        pg.goto(url + "#settings", wait_until="load")
        check(pg.title() == "Settings " + DOT + " Ryagram" and visible_views(pg) == ["view-settings"] and "t=tok" in pg.url, "a deep link /?t=...#settings opens Settings, keeps the token and the title")
        pg.wait_for_function("() => document.getElementById('log-path').textContent && document.getElementById('log-path').textContent !== '(loading)'", timeout=20000)
        check(pg.locator("#log-path").inner_text() != "(unavailable)", "the page's calls still work behind a deep link (the token stayed)")
        html = pg.request.get(url).text()
        check("<title>Home &middot; Ryagram</title>" in html, "the served page's own <title> is Home &middot; Ryagram")
        check(all(ord(c) < 128 for c in html), "the served page is ASCII")
        check(pg.evaluate("() => [...document.querySelectorAll('.app-view[hidden]')].every(v => getComputedStyle(v).display === 'none' && v.getBoundingClientRect().height === 0)"), "a hidden view is truly hidden")
        pg.goto("about:blank")
        pg.goto(url + "#manual", wait_until="load")
        pg.wait_for_function("() => !document.getElementById('view-compilations').hidden && document.getElementById('manual').open", timeout=5000)
        check(True, "the old #manual address opens Compilations with the by-hand section open")
        ctx.close()

        titles = {}
        for f in sorted((HERE).glob("maker-*/*.html")):
            m = re.search(r"<title>([^<]*)</title>", f.read_text(encoding="utf-8"))
            titles[f.parent.name + "/" + f.name] = m.group(1) if m else ""
        titles.pop("maker-live/live.html", None)   # the live editor page is WEB's standalone page behind a byte pin (tools/maker-live/PIN): its tab title is changed only by a WEB re-pin, so the title rule does not read it (CC2 and WEB 12-08)
        generic = {"", "Ryagram", "Desktop maker", "Ryagram &middot; Ryagram"}
        check(titles and all(t.endswith(" &middot; Ryagram") and t not in generic for t in titles.values()), f"every separate page has a '<Page> &middot; Ryagram' title ({titles})")
        check(len(set(titles.values())) == len(titles), "and each of them is different from the others")

        # ---- the phone and the wide window: no sideways scroll, 44 px controls, screenshots
        for w in (1280, 390):
            ctx, pg = newpage(w, 900)
            for view in ("home", "compilations", "games", "films", "settings"):
                go(pg, url, view)
                pg.wait_for_timeout(500 if view in ("compilations", "settings") else 150)
                over = pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
                check(over <= 0, f"{w} px, {view}: no sideways scroll ({over})")
                small = pg.evaluate("""() => [...document.querySelectorAll('a, button, summary, select, textarea, input:not([type=checkbox]):not([type=hidden]), label.logswitch')]
                    .filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && !e.closest('[hidden]') && !e.closest('details:not([open]) > :not(summary)'); })
                    .filter(e => e.getBoundingClientRect().height < 43.5).map(e => (e.id || e.className || e.tagName) + ':' + Math.round(e.getBoundingClientRect().height))""")
                check(not small, f"{w} px, {view}: every control is at least 44 px tall ({small[:4]})")
                if view == "home":
                    pg.screenshot(path=str(shots / f"home-{w}.png"))
                if view == "games":
                    pg.screenshot(path=str(shots / f"gamenight-karaoke-{w}.png"), full_page=True)
                if view == "settings":
                    pg.screenshot(path=str(shots / f"settings-{w}.png"), full_page=True)
            ctx.close()
        srv.shutdown()
        srv.server_close()
        srv = None

        # ================= server B: signed out, nothing waiting, no song, no karaoke
        srv, url = serve(tmp, "b", 0, False, False)
        ctx, pg = newpage(1100, 900)
        go(pg, url, "home")
        pg.wait_for_function("() => document.getElementById('app-account').textContent.length > 0", timeout=30000)
        pg.wait_for_timeout(800)
        check(pg.locator("#app-account").inner_text() == "Sign in" and "Settings" in (pg.locator("#app-account").get_attribute("aria-label") or ""), "signed out: the top-right item says Sign in and opens Settings")
        check(pg.locator("#tile-ai").is_hidden() and pg.locator("#tile-ai").evaluate("e => getComputedStyle(e).display") == "none", "no request waiting: the AI tile is absent")
        check(pg.locator("#song-link").count() == 0, "the Make a song tile is absent without the song feature")
        tt = pg.evaluate("() => [...document.querySelectorAll('.app-tile:not([hidden]) h2')].map(h => h.textContent)")
        check(tt == ["Make a compilation", "Game night", "My films"], f"Home with nothing extra has three tiles ({tt})")
        check("Karaoke" not in pg.inner_text("#view-home"), "no Karaoke on Home when the feature is off")
        pg.locator("#app-account").click()
        wait(pg, "() => location.hash === '#settings' && !document.getElementById('view-settings').hidden")
        check(pg.locator("#signin-start").count() == 1 and pg.evaluate("window.scrollY") == 0, "Sign in opens Settings at the top, where the sign-in button is")
        go(pg, url, "games")
        check(pg.locator("#kar-link").count() == 0, "Game night has no Karaoke link without the feature")
        check(pg.locator("#gamenight").is_visible(), "Game night itself is still there")
        ctx.close()
        srv.shutdown()
        srv.server_close()
        srv = None

        # ================= server C: a build with no site address: no account item, Settings keeps the log note
        srv, url = serve(tmp, "c", 0, False, False, site=False)
        ctx, pg = newpage(1100, 900)
        go(pg, url, "settings")
        pg.wait_for_timeout(600)
        check(pg.locator("#app-account").is_hidden() and pg.locator("#signin").is_hidden() and pg.locator("#log-card").is_visible(), "without a site address: no account item, no account card, the log note stays")
        ctx.close()
        b.close()
    check(not errors, f"no script error on any page ({errors[:2]})")
    check(not outside, f"nothing reached outside this computer except the website's own address ({outside[:2]})")
except Exception as e:  # noqa: BLE001
    check(False, "the check itself stopped before the end: " + repr(e)[:200])
finally:
    dm.signin_status, dm.node_status = real_status, real_node
    if srv:
        srv.shutdown()
        srv.server_close()
print()
print("RESULT: " + ("FAIL: " + "; ".join(FAILED) if FAILED else "PASS") + f"   (screenshots: {shots})")
sys.exit(1 if FAILED else 0)
