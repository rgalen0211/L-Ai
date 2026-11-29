"""Planted faults for Game night in the desktop app (tests/test_app_game_night.py, GAMES 11-29). Each fault is written into the file, the test must FAIL a check
(rc 1 with a FAIL line, never a crash), and the file is put back byte for byte. The unbroken code must pass first. The real-engine part (G3) is not needed here:
the faults are all caught by the module and door parts, so it runs without RYAGRAM_GAMES_ENGINE (rc 2 = those parts passed, G3 not run). Run alone, in a clean tree:

    py -I -B tests/app_game_night_mutants.py        rc 0 every fault caught, 1 a fault missed or a bad baseline
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "tools" / "ryagram_gamenight.py"
APP = ROOT / "tools" / "desktop_maker.py"
TEST = ROOT / "tests" / "test_app_game_night.py"
M = [
    (MOD, "the host key reaches the page", '                shown = _KEY.sub("key=(hidden)", line)[:300]', "                shown = line[:300]"),
    (MOD, "End the night stops the room by force instead of its own End", '        if base and key:\n            try:\n                req = urllib.request.Request(',
     '        if False:\n            try:\n                req = urllib.request.Request('),
    (MOD, "a room that does not close is left running", "            self._kill(proc.pid)                     # its own PID only\n            try:\n                proc.wait(timeout=30)",
     "            pass\n            try:\n                proc.wait(timeout=30)"),
    (MOD, "the 127.0.0.1 phone address overwrites the home Wi-Fi one", '_WIFI = re.compile(r"(http://(?!127\\.)', '_WIFI = re.compile(r"(http://(?:)'),
    (MOD, "a second night starts while one is on", '            if self.state in ("starting", "running", "ending"):\n                raise Refused', '            if False:\n                raise Refused'),
    (MOD, "closing the app stops the room at once (its clips stay, GEO 11-29)",
     "        while proc.poll() is None and waited < self.close_wait_s:\n            self._sleep(0.5)\n            waited += 0.5\n        if proc.poll() is None:\n            self._kill(proc.pid)                     # its own PID only\n        folder = self.folder",
     "        self._kill(proc.pid)\n        folder = self.folder"),
    (MOD, "the words say deleted even when the folder stayed (GEO 11-29)",
     "                if self.folder and Path(self.folder).exists():\n                    self.words = f\"The night's folder was not deleted",
     "                if False:\n                    self.words = f\"The night's folder was not deleted"),
    (MOD, "the note keeps only the last folder (GEO 11-29)", '                    with self.note_file.open("a", encoding="utf-8") as f:', '                    with self.note_file.open("w", encoding="utf-8") as f:'),
    (MOD, "the watch-along starts a plain game night", '(["--watch-along"] if mode == "watch" else [])', '[]'),
    (MOD, "a watch-along starts on an engine without it", '        if mode == "watch" and not (self.engine / "ryagram" / "games" / "watch_along.py").is_file():', '        if False:'),
    (MOD, "a subtitle file is passed as a video (GEO 11-29)", '["--subs", str(p.resolve())] if subs else', '["--video", str(p.resolve()), "--from-library"] if subs else'),
    (MOD, "the watch-along picker offers no subtitle files", ' if mode == "watch" else [])\n        code =', ' if False else [])\n        code ='),
    (APP, "a broken quote in the card's words leaves the page script unparsable (the blank page found 11-29)", "(or your library\\'s transcript", "(or your library\\\\'s transcript"),
    (APP, "the start door takes any body", '    if set(body) not in ({"video"}, {"video", "mode"}) or not isinstance(body["video"], str) or body.get("mode", "night") not in ("night", "watch"):\n        raise Problem("Bad request.")\n    act("gamenight_start")',
     '    act("gamenight_start")'),
]


def run():
    env = {k: v for k, v in os.environ.items() if k not in ("RYAGRAM_GAMES_ENGINE", "RYAGRAM_ENGINE")}
    env.update(PYTHONDONTWRITEBYTECODE="1", NO_PROXY="127.0.0.1,localhost")
    r = subprocess.run([sys.executable, "-I", "-B", str(TEST)], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=600)
    return r.returncode, r.stdout + r.stderr


def main() -> int:
    rc, out = run()
    if rc != 2 or "FAIL  " in out:
        print(f"BAD BASELINE (rc {rc}): the unbroken code does not pass its module and door parts")
        return 1
    print("baseline: test_app_game_night passes (G3 not run here, rc 2)")
    missed = []
    for path, name, old, new in M:
        raw = path.read_bytes()
        text = raw.decode("utf-8")
        crlf = "\r\n" in text
        lf = text.replace("\r\n", "\n")
        if lf.count(old) != 1:
            print(f"RAN BADLY ({lf.count(old)} matches): {name}")
            missed.append(name)
            continue
        try:
            mut = lf.replace(old, new)
            path.write_bytes((mut.replace("\n", "\r\n") if crlf else mut).encode("utf-8"))
            rc, out = run()
        finally:
            path.write_bytes(raw)
        caught = rc == 1 and "FAIL  " in out and "Traceback" not in out
        print(("caught  " if caught else f"MISSED (rc {rc})  ") + name)
        if not caught:
            missed.append(name)
    rc, out = run()
    restored = rc == 2 and "FAIL  " not in out
    print(f"restored: {restored}")
    print(f"{len(M) - len(missed)} of {len(M)} caught" + (f"; missed: {', '.join(missed)}" if missed else ""))
    return 0 if not missed and restored else 1


if __name__ == "__main__":
    sys.exit(main())
