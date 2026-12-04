"""Walk 5 (Ryan on i2d2, 12-03), Game night card findings G6 and G7 (GAMES 12-04, words FOR RYAN'S YES):
G7: a phone on mobile data cannot reach the room at all, so the card says, before the night, that each phone must be on the same Wi-Fi
and that a phone on mobile data cannot join; and, while the night runs and the phone address is shown, what to check when a phone
cannot open it. G6: the first night, Windows' own firewall box names "Python"; the card says that is the game room and to allow it on
private networks. Static checks on the page's own script (tools/desktop_maker.py maker_js) plus a node parse when node is on the PATH.

    py -I -B tests/test_app_game_night_walk5.py          (exit 0 = every check passed; 1 = a check failed)
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import desktop_maker as D  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"   {detail}"), flush=True)
    if not ok:
        FAILS.append(name)


WIFI = "Each phone must be on the same Wi-Fi as this computer. A phone on mobile data cannot join."
FIREWALL = ("The first time, Windows may ask whether to allow \"Python\" on networks: that is the Ryagram game room. "
            "Allow it on private networks, like your home Wi-Fi, so phones can join.")
RUNNING = "If a phone cannot open the address, check that it is on this Wi-Fi and not on mobile data."


def main() -> int:
    js = D.maker_js()
    start = js.find("function drawGameNight(v)")
    end = js.find("async function refreshGameNight()", start)
    card = js[start:end] if start >= 0 and end > start else ""
    check("W5.0 the Game night card's drawing code is found", bool(card))
    check("W5.1 G7 the before-the-night Wi-Fi words, exactly", f"const GN_BEFORE_WIFI = '{WIFI}';" in js, WIFI)
    check("W5.2 G6 the firewall words, exactly", f"const GN_BEFORE_FIREWALL = '{FIREWALL}';" in js, FIREWALL)
    check("W5.3 G7 the while-running Wi-Fi words, exactly", f"const GN_RUNNING_WIFI = '{RUNNING}';" in js, RUNNING)
    idle = card[card.find("if (v.state === 'idle'"):card.find("} else {")]
    pick = idle.find("'Pick a video and start'")
    before = idle.find("id: 'gn-before' }, GN_BEFORE_WIFI + ' ' + GN_BEFORE_FIREWALL")
    check("W5.4 MUST-FAIL: the idle card shows both before-the-night lines, above the Pick a video button", 0 <= before < pick, (before, pick))
    running = card[card.find("} else {"):card.find("if (v.left_before)")]
    check("W5.5 MUST-FAIL: while a night is on and the phone address is shown, the card shows the Wi-Fi check line",
          "if (v.phone) kids.push(el('p', { class: 'note', id: 'gn-wifi' }, GN_RUNNING_WIFI));" in running, running[:200])
    words = WIFI + FIREWALL + RUNNING
    check("W5.6 the words are for a customer: plain ASCII, no file or branch name", all(ord(c) < 127 for c in words)
          and not any(x in words.lower() for x in (".py", "engine", "room_server", "branch", "localhost", "127.0.0.1")))
    node = shutil.which("node")
    if node:
        with tempfile.TemporaryDirectory() as d:
            jf = Path(d) / "maker-check.js"
            jf.write_text(js, encoding="utf-8")
            r = subprocess.run([node, "--check", str(jf)], capture_output=True, text=True, timeout=60)
        check("W5.7 MUST-FAIL: the page's own script still parses in node", r.returncode == 0, r.stderr[-300:])
    else:
        print("NOT RUN  W5.7 (no node on the PATH)", flush=True)
    print(f"RESULT {'FAIL' if FAILS else 'PASS'}  ({len(FAILS)} failed)", flush=True)
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
