"""The Live page's look (FACES 12-08; WEB's generated, pinned files in tools/maker-live/ are only READ here): live-base.css and the :root line copied into live.css carry the house tokens
(same values as /maker.css in tools/desktop_maker.py: bg, ink, muted, soft, and the brand is the house orange ff8a3d), the buttons are pills with dark ink on the orange primary, the link colour is the
house link, the page title is still 'Edit your film live', the page's size and hash match the PIN, and tools/check-maker-live-page.py (offline: it only hashes and greps the three files, no browser,
no server) is RUN as a subprocess so a stale PIN fails this run. Opens no window and talks to nothing. ASCII only.
Run:  py -I -B tests/test_app_live_page.py        Must-fail: tools/app_live_page_mutants.py"""
import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

# ---- no real dialog, even in-process (same guard as tests/test_app_look.py): nothing here imports tkinter, but a stub keeps it that way
os.environ["RYAGRAM_NO_DIALOGS"] = "1"
import types  # noqa: E402

_tk0 = types.ModuleType("tkinter")
TK_HITS0 = []
_tk0.Tk = lambda *a, **k: TK_HITS0.append(1)
sys.modules["tkinter"] = _tk0
# ---- end guard

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent
D = ROOT / "tools" / "maker-live"
base_b = (D / "live-base.css").read_bytes()
css_b = (D / "live.css").read_bytes()
html_b = (D / "live.html").read_bytes()
base = base_b.decode("utf-8")
css = css_b.decode("utf-8")
html = html_b.decode("utf-8")
pin_text = (D / "PIN").read_text(encoding="utf-8")
maker = (ROOT / "tools" / "desktop_maker.py").read_text(encoding="utf-8")
ok = True


def check(cond, what):
    global ok
    print(("  ok   " if cond else "  FAIL ") + what)
    ok = ok and bool(cond)


def root_tokens(text):
    m = re.search(r":root\{([^}]*)\}", text)
    return dict(re.findall(r"(--[a-z0-9-]+):([^;]+)", m.group(1))) if m else {}


mk = root_tokens(maker)
bt = root_tokens(base)
ct = root_tokens(css)
same = ("--bg", "--ink", "--muted", "--soft")
check(all(k in bt and bt[k] == mk.get(k) for k in same), "live-base.css bg, ink, muted and soft tokens equal the house tokens in /maker.css")
check(bt.get("--brand") == "#ff8a3d" and mk.get("--accent") == "#ff8a3d", "the brand colour is the house orange ff8a3d (and /maker.css still says so)")
check(bt.get("--brand") == mk.get("--accent") and "6fd1bd" not in base.lower() and ct.get("--brand") != "#6fd1bd", "the old teal 6fd1bd is gone from the base and the page's brand (the video clip dot stays a data colour)")
check(all(k in ct and ct[k] == bt.get(k) for k in tuple(same) + ("--brand", "--line")), "the :root line inside live.css has the same tokens as live-base.css")
check(base.strip() in css, "live.css still carries live-base.css whole (the generated file is not behind its base)")
check(re.search(r"(?m)^\.button\{[^}]*border-radius:999px", base) is not None and re.search(r"(?m)^\.button\{[^}]*border-radius:999px", css) is not None, "buttons are pills (live-base.css and live.css)")
check(re.search(r"\.button\.primary\{background:var\(--brand\);[^}]*color:#1a1008\}", base) is not None and mk.get("--accent-ink") == "#1a1008" and ".button.primary{background:var(--brand);border-color:var(--brand);color:#1a1008}" in css, "the orange primary button has the dark house ink (1a1008)")
check(re.search(r"(?m)^\.button\{[^}]*min-height:44px", base) is not None, "buttons are at least 44 px tall")
check(re.search(r"(?m)^a\{color:#8fb6ea\}", base) is not None and mk.get("--link") == "#8fb6ea", "links keep the house link colour 8fb6ea")
check(re.search(r"<title>Edit your film live</title>", html) is not None, "the page title is still 'Edit your film live'")
check(b"\r\n" not in html_b + css_b + base_b, "the page files use LF line endings")

# the PIN: size and SHA-256 of the three page files, read here the same way tools/check-maker-live-page.py reads them
pins = {m.group(1): (int(m.group(2)), m.group(3)) for m in re.finditer(r"^(live\.\w+) (\d+) bytes sha256 ([0-9a-f]{64})$", pin_text, re.M)}
data = {"live.html": html_b, "live.css": css_b, "live.js": (D / "live.js").read_bytes()}
bad = [n for n, (sz, sha) in pins.items() if n not in data or len(data[n]) != sz or hashlib.sha256(data[n]).hexdigest() != sha]
check(sorted(pins) == ["live.css", "live.html", "live.js"] and not bad, "the PIN names live.html, live.css and live.js and each file's size and SHA-256 match" + ("" if not bad else ": " + ", ".join(bad)))

# CC1's request: run the owner's own checker (offline: hashes, policy, four fetches, nothing remote) so a stale PIN fails this run
chk = ROOT / "tools" / "check-maker-live-page.py"
r = subprocess.run([sys.executable, "-I", "-B", str(chk)], capture_output=True, text=True, timeout=120, cwd=str(ROOT))
check(r.returncode == 0 and "RESULT: PASS" in r.stdout, "tools/check-maker-live-page.py passes (run as a subprocess, offline)" + ("" if r.returncode == 0 else ": " + " | ".join(l.strip() for l in (r.stdout + r.stderr).splitlines() if "FAIL" in l or "Error" in l)[:300]))

mine = (HERE / "test_app_live_page.py").read_bytes() if "__file__" in globals() else b""
check(re.search(rb"[^\x00-\x7f]", html_b + css_b + base_b + mine) is None, "the page files and this test stay ASCII")
check(not TK_HITS0, "no dialog was reached")
print("RESULT: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
