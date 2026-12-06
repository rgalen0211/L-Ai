"""The Karaoke game-night TONE ('Roast and hype'): every line is about the take only, passes the banned-words list, is ASCII, never 'you are', and the rotation is exact.
'Kind' leaves the result untouched; 'roast' only ADDS words beside the facts. Pure Python, no server, no audio. Lines and words here are invented.
Run:  py -I -B tests/test_karaoke_tone.py        Must-fail: tools/karaoke_tone_mutants.py"""
import copy
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent
sys.path.insert(0, str(ROOT / "tools"))
import karaoke_tone as T  # noqa: E402

ok = True


def check(cond, what):
    global ok
    print(("  ok   " if cond else "  FAIL ") + what)
    ok = ok and bool(cond)


def banned_in(text):
    t = " ".join(re.findall(r"[a-z']+", text.lower()))
    return [w for w in T.BANNED if re.search(r"(?<![a-z'])" + re.escape(w) + r"(?![a-z'])", t)]


everything = [(f"LINES/{b}", s) for b, ss in T.LINES.items() for s in ss] + [(f"OPEN/{b}", s) for b, ss in T.OPEN.items() for s in ss] + [(f"CLOSE/{b}", s) for b, ss in T.CLOSE.items() for s in ss]
check(banned_in("You are a terrible singer with an ugly voice") and banned_in("your body is the problem") and banned_in("you are a star") and banned_in("honestly your voice") and not banned_in("That line took the scenic route"), "the banned-words checker itself catches a planted insult and passes a plain take line")
check(all(not banned_in(s) for _, s in everything), "NO line holds a banned word (body, voice type, age, identity, worth, 'you are'): " + str([(k, banned_in(s)) for k, s in everything if banned_in(s)]))
check(all(re.fullmatch(r"[\x20-\x7e]+", s) and len(s) <= 90 for _, s in everything), "every line is plain ASCII and short")
check(all(len(set(ss)) == len(ss) >= 4 for ss in T.LINES.values()) and set(T.LINES) == {"great", "fine", "rough", "unheard"}, "each band has at least 4 different lines, for all four bands")
check(all(len(set(ss)) == len(ss) >= 3 for t in (T.OPEN, T.CLOSE) for ss in t.values()) and set(T.OPEN) == set(T.CLOSE) == {"great", "fine", "rough", "unheard"}, "the opening and closing lines have 3 or more for each of three bands")
check(any("!" in s and s.split("!")[0].isupper() or "THAT" in s for s in T.LINES["great"]) and all("!" in s or s.endswith(".") for s in T.LINES["great"]), "the great band is loud praise (capitals and exclamation marks)")
check(not any(re.search(r"\byou\b", s, re.I) and re.search(r"\byou('re| are)\b", s, re.I) for _, s in everything), "no line says 'you are' or 'you're'")
M = lambda **k: dict({"heard": True, "lag_s": 0.0, "pitch": "on"}, **k)
check(T.line_band(M()) == "great" and T.line_band(M(pitch=None, lag_s=0.1)) == "great", "on time and on the tune (or timing only) is great")
check(T.line_band(M(lag_s=0.4)) == "fine" and T.line_band(M(pitch="a little off")) == "fine", "a little late, or a little off the tune, is fine")
check(T.line_band(M(lag_s=-0.9)) == "rough" and T.line_band(M(pitch="lost")) == "rough", "well early or late, or lost the tune, is rough")
check(T.line_band({"heard": False}) == "unheard", "a line that could not be heard gets the unheard lines (not a verdict)")
check(T.take_band([M(), M(), M(), M(lag_s=0.4)]) == "great" and T.take_band([M(lag_s=0.9), M(lag_s=0.9), M(), M()]) == "rough" and T.take_band([M(), M(lag_s=0.4)]) == "fine" and T.take_band([{"heard": False}]) == "unheard" and T.take_band([]) == "unheard", "the whole take: mostly great, much rough, in between; nothing heard is its own band, never a verdict")
base = {"lines": [{"words": "0:05  one invented line: on time."}, {"words": "0:11  another invented line: 1.0 seconds late."}, {"words": "0:20  a third: could not be heard clearly."}], "tips": ["Invented tip."], "best_words": "Best line: x at 0:05."}
metas = [M(), M(lag_s=1.0), {"heard": False}]
kind = T.decorate(copy.deepcopy(base), "kind", metas)
check(kind == base and T.decorate(copy.deepcopy(base), None, metas) == base and T.decorate(copy.deepcopy(base), "anything else", metas) == base, "Kind (and any unknown tone) leaves the result exactly as it was")
r1, r2 = T.decorate(copy.deepcopy(base), "roast", metas), T.decorate(copy.deepcopy(base), "roast", metas)
check(r1 == r2 and r1["tone"] == "roast" and [l.get("tone_words") for l in r1["lines"]] == [T.LINES["great"][0], T.LINES["rough"][1], T.LINES["unheard"][2]], "Roast is exact and repeatable: the same take always gets the same lines, from the right band")
check([l["words"] for l in r1["lines"]] == [l["words"] for l in base["lines"]] and r1["tips"] == base["tips"] and r1["best_words"] == base["best_words"], "the facts are never replaced: the plain words and tips stay as they were")
r3 = T.decorate(copy.deepcopy(base), "roast", metas, seed=1)
check(r3["lines"][0].get("tone_words") != r1["lines"][0].get("tone_words"), "a different seed rotates the lines")
check(r1["tone_open"] in T.OPEN[T.take_band(metas)] and r1["tone_close"] in T.CLOSE[T.take_band(metas)], "the take gets an opening and a closing line from its own band")
check(T.decorate({"lines": []}, "roast", [])["tone_open"] in T.OPEN["unheard"], "an empty take does not crash and gets the neutral words")
check(all("round" not in x.lower() for x in T.OPEN["great"] + T.OPEN["fine"] + T.OPEN["rough"] + T.OPEN["unheard"]), "no opening line claims a round number (the third take of the night is not round one)")
check(all(not re.search(r"brave|adventure|eyebrow|character|well off|rough", x, re.I) for x in T.OPEN["unheard"] + T.CLOSE["unheard"]) and all(re.search(r"microphone", x) for x in T.OPEN["unheard"] + T.CLOSE["unheard"]), "when nothing was heard the words are about the microphone, never a judgement of the singing")
print("RESULT: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
