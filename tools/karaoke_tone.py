"""Karaoke game-night TONE (FACES 12-06, Ryan's Beta list item 3): 'Kind' (today's words, untouched) or 'Roast and hype' (a light tease on a rough line, loud praise on a great one,
Bop-It or Guitar Hero style). Pure Python, nothing read, nothing sent, nothing kept.

THE RULE: a roast line is about the TAKE and nothing else. Never about the singer's body, voice type, age, identity or worth; never 'you are ...'; never a lyric (these lines
are generic and never see the song's words). The facts are NEVER replaced: the plain result words stay exactly as they are, and a roast line is ADDED beside them as 'tone_words'.
A fixed rotation (no randomness), so a test can say exactly which line a take gets. tests/test_karaoke_tone.py checks every line against BANNED."""
from __future__ import annotations

TONES = ("kind", "roast")
ON_TIME_S, WELL_LATE_S = 0.25, 0.60          # the same limits as karaoke_core: within 0.25 s on time; beyond 0.6 s well off

LINES = {
    "great": (
        "Bullseye! Right on the tune and right on the beat!",
        "THAT is how it is done! Loud applause for that line!",
        "Clean as a whistle. The crowd goes wild!",
        "Nailed it! Take a bow, that line was great!",
        "Spot on, start to finish. Turn it up!",
    ),
    "fine": (
        "Solid. Not a hit, not a miss, a respectable middle.",
        "Close enough for the cheap seats.",
        "Pretty good. The tune and the line were mostly on speaking terms.",
        "A little wobble, still standing. Respectable!",
        "Decent! One more go and it shines.",
    ),
    "rough": (
        "That line wandered off to find itself. Try it again!",
        "The tune left the room and did not leave a note.",
        "Bold choice, that line. The notes were somewhere else.",
        "That one took the scenic route. Back to the start!",
        "The beat and that line had a small disagreement. Go again!",
    ),
    "unheard": (
        "Silence on that line. The microphone filed a missing-persons report.",
        "Too quiet to judge, so it gets the benefit of the doubt.",
        "Was anything sung there? The microphone is not sure.",
        "That line slipped by unheard. Sing it louder next time!",
        "Nothing to score on that line. Encore, please!",
    ),
}
OPEN = {
    "great": ("Game night: a great take!", "Here comes the verdict, and it is a good one!", "The judges lean forward: this take was strong!"),
    "fine": ("Game night: a decent take.", "The verdict is in, and it is a respectable one.", "The judges nod: a fair take with room to grow."),
    "rough": ("Game night: a brave take.", "The verdict is in, and it is an adventure.", "The judges raise an eyebrow: a take with character."),
    # nothing could be heard: that is the microphone or the room, never the singer, so the words are neutral and never a verdict
    "unheard": ("We could not hear that take. Check the microphone and go again!", "No verdict: the microphone heard nothing to judge.", "The judges heard nothing, so there is nothing to say. Check the microphone!"),
}
CLOSE = {
    "great": ("Encore, encore!", "Same again, I dare you!", "Hang that one on the wall!"),
    "fine": ("One more round and it could be a star.", "Try it again: the next take could be the one.", "So close. Go again?"),
    "rough": ("Everyone gets a second take. Go again!", "The tune is waiting. Try it again!", "That is what takes are for. One more round?"),
    "unheard": ("Check the phone's microphone, then go again!", "Sort out the microphone and take it from the top!", "A fresh take, once the microphone is sorted!"),
}
# anything in a line that is about a PERSON rather than the take; the test fails the build if any line holds one (whole words, any case)
BANNED = (
    "fat", "thin", "skinny", "ugly", "body", "weight", "face", "looks", "hair", "old", "young", "age", "aged", "girl", "boy", "woman", "man", "lady", "kid", "accent", "race", "gay", "voice",
    "singer", "loser", "stupid", "idiot", "hopeless", "worthless", "talentless", "terrible", "awful", "pathetic", "dumb", "trash", "garbage", "quit", "bad", "worst", "squeaky", "nasal", "shrill",
    "you are", "you're", "your voice", "your body", "your face",
)


def clean_tone(tone) -> str:
    return tone if tone in TONES else "kind"


def line_band(meta: dict) -> str:
    """meta: {'heard': bool, 'lag_s': float or None, 'pitch': None | 'on' | 'a little off' | 'lost'} (what karaoke_sing already knows about one line)."""
    if not meta.get("heard"):
        return "unheard"
    lag, pitch = meta.get("lag_s"), meta.get("pitch")
    if pitch == "lost" or (lag is not None and abs(lag) > WELL_LATE_S):
        return "rough"
    if pitch == "a little off" or (lag is not None and abs(lag) > ON_TIME_S):
        return "fine"
    return "great"


def take_band(metas) -> str:
    heard = [line_band(m) for m in metas if m.get("heard")]
    if not heard:
        return "unheard"
    great, rough = heard.count("great") / len(heard), heard.count("rough") / len(heard)
    return "great" if great >= 0.6 else ("rough" if rough >= 0.4 else "fine")


def pick(table, n: int, seed: int = 0) -> str:
    return table[(n + seed) % len(table)]


def decorate(out: dict, tone, metas, seed: int = 0) -> dict:
    """'kind' (or anything unknown): returned unchanged. 'roast': each line row gets 'tone_words', and the take gets 'tone_open' and 'tone_close'. The plain words are never touched."""
    if clean_tone(tone) != "roast":
        return out
    rows = out.get("lines") or []
    for i, row in enumerate(rows):
        meta = metas[i] if i < len(metas) else {"heard": False}
        row["tone_words"] = pick(LINES[line_band(meta)], i, seed)
    tb = take_band(metas)
    out["tone"] = "roast"
    out["tone_open"], out["tone_close"] = pick(OPEN[tb], len(rows), seed), pick(CLOSE[tb], len(rows), seed)
    return out
