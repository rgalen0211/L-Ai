"""Tell us what broke / rate this (FACES 11-29, app patch v13): the desktop app's own Beta feedback button for Compilations.

What this module does, in plain words:
  * The PERSON picks one of four choices (it worked, the result is wrong, it broke, it was too slow), may write a short note (at most 300 characters), and presses Send. Nothing is sent without that press;
    nothing is written by an AI or by the app. The press is a speed bump, not proof of a person: the form must have been opened by a press, then left open for a moment (MIN_OPEN_S), and it sends ONE report per
    opening. A program that drives a real browser looks the same to this app, as with Check your matches.
  * ONE closed body goes to the site through the app's own sign-in (the same `signin.api` the other reports use): exactly the five keys the site takes (BUILDER's POST /node/beta-feedback),
    part `compilations_app`, subject_kind `none`, subject_id null. The app does not keep the site's run id after a report (it is thrown away, only "ok" is kept), so the report is never tied to a run:
    that is stated here, not guessed. The app adds nothing of its own: no folder, no file name, no phrase, no name, no time.
  * The SERVER decides what a note may hold. The app only shows a hint on the page. When the site refuses, its one fixed sentence is shown word for word (after a plain-sentence check); when the route is not
    there yet (404) or the site cannot be reached, the person sees one of this module's own closed sentences. No error text, no path, no stack ever reaches the page.
  * Nothing is kept on this computer: the note is not written to any file.
  * v15: the PART is one of a small closed set (PARTS: compilations_app, games). It is chosen by the app's own code when a card's form is made (Feedback(signin, part=...)), once, and cannot be changed
    after that; a page never names it, never sends it, and is never told it. A part outside the set is refused when the form is made, and again by check_body before anything is sent. Each card has its OWN
    form, so the open press, the 2 s wait and the 5 s gap between reports are kept per part, not shared.

FEEDBACK_ROUTE is a PLACEHOLDER until BUILDER's branch (builder-beta-feedback-1129) is live. Every sentence below is FOR RYAN'S YES (listed in FACES-APP-V13-1129.md); most are WEB's words from
docs/beta-feedback-words-1129.md so the site and the app say the same things.
"""
from __future__ import annotations

import re
import threading
import time
import unicodedata

FEEDBACK_ROUTE = "/node/beta-feedback"          # PLACEHOLDER until builder-beta-feedback-1129 is live; before that the site answers 404 and the person sees W_NOT_OPEN
PARTS = ("compilations_app", "games")           # v15: the closed set of BUILDER's parts this app may report for (the desktop app's Compilations, and its Game night); adding one is a code change here, never a page's choice
DEFAULT_PART = "compilations_app"               # the part when a card does not name one
PART = DEFAULT_PART                             # kept for older callers and tests: the default part
SUBJECT_KIND = "none"                           # the app does not know the site's run id (see above), so a report is never about one run
CHOICES = ("worked", "wrong_result", "broke", "too_slow")
NOTE_MAX = 300                                  # the site's own limit; counted after hidden characters are removed, as the site does
BODY_KEYS = ("part", "subject_kind", "subject_id", "choice", "note")
RESULTS = ("ok", "offline", "signed_out", "not_open", "refused", "app_refused", "slow_down")
MIN_OPEN_S = 2.0                                # the form must have been open this long before a Send is taken (the speed bump)
MIN_GAP_S = 5.0                                 # and a report is not sent within this long of the last one that went out
LEFT_MAX = 30                                   # the site's 30 a day; a left_today above it is not shown

# ---- the words the person reads (FOR RYAN'S YES). 1-17 are WEB's words (docs/beta-feedback-words-1129.md); N1-N6 are this app's own.
W_TAG = "Beta"
W_MEANS = "Beta means it works but is not finished. It can be wrong or break. Please tell us when it does."
W_OPEN = "Tell us what broke or rate this"
W_HEADING = "Tell us what broke / rate this result"
W_OPEN_GAMES = "Rate tonight or tell us what broke"          # v15, NEW WORDS (FOR RYAN'S YES): the Game night card's open button (GAMES' ask: "Rate tonight / Tell us what broke")
W_HEADING_GAMES = "Tell us what broke / rate tonight"        # v15, NEW WORDS (FOR RYAN'S YES): the Game night card's heading
PART_WORDS = {"compilations_app": {"open_label": W_OPEN, "heading": W_HEADING}, "games": {"open_label": W_OPEN_GAMES, "heading": W_HEADING_GAMES}}      # every other word is the same for every part
W_CHOICES_LABEL = "How did it go?"
CHOICE_WORDS = {"worked": "It worked", "wrong_result": "The result is wrong", "broke": "It broke", "too_slow": "It was too slow"}
W_NOTE_LABEL = "Say what happened (optional)"
W_NOTE_HELP = "Your own words only: no file names, folders, links, email addresses or other personal details. We read what you send."
W_SEND = "Send"
W_SENDING = "Sending…"
W_THANKS = "Sent. Thank you."
W_FAILED = "Couldn’t send that. Try again in a minute."
W_CLOSE = "Close"
# the site's refusals, word for word (BUILDER-BETA-FEEDBACK-1129): the page may show them as a hint before the site is asked, and the app shows the site's own copy afterwards
S_LONG = "The note is at most 300 characters."
S_PLACE = "Leave out file names, folders and links: say what happened in your own words."
S_EMAIL = "Leave out email addresses: we already know which account sent this."   # v20: the site's sentence, word for word (the old one is not kept anywhere)
# this app's own closed sentences
W_NOT_OPEN = "Sending feedback is not open yet. Nothing was sent."                       # N1: the route answered 404 (the site does not have it yet)
W_ASK_CHOICE = "Pick one of the four first."                                              # N2
W_WAIT = "Take a moment to say what happened, then press Send."                            # N3: the speed bump
W_OPEN_FIRST = "Press “Tell us what broke or rate this” first."                  # N4: no open press
W_REFUSED_FALLBACK = "Ryagram did not take that. Nothing was saved."                       # N5: a refusal whose sentence did not pass the plain-sentence check
W_BAD = "Bad request."                                                                    # as the other doors
W_SLOW = "Too many tries. Wait a few minutes and try again."                              # the site's own 429 copy for too many tries
W_APP_REFUSED = "The app could not send that. Nothing was sent."                          # N6: this module's own check refused the body
W_LEFT = "{n} left today."

_HIDDEN = re.compile(r"[\u00ad\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff]")
# a client-side HINT only (the site decides): a drive letter, a slash path, a file name with a video-ish extension, a link, an address
_PATHISH = re.compile(r"([a-z]:[\\/])|(\\)|(/[\w.-]*/)|((^|\s)~?/[\w.-]+)|(\.(mp4|mov|mkv|avi|webm|m4v|wmv|mpg|mpeg|flv|rmvb|mp3|wav|jpg|png|txt|json|py|exe)\b)|(\w+://)|(\bwww\.)", re.IGNORECASE)
_MAILISH = re.compile(r"[^\s@]+@[^\s@]+")


def clean_note(text):
    """The note as the site will count it: hidden characters out, line breaks and tabs become spaces, trimmed; None when nothing is left. Not a string -> None."""
    if not isinstance(text, str):
        return None
    t = "".join(" " if c in "\r\n\t" else c for c in text.replace("\r\n", "\n"))
    t = _HIDDEN.sub("", t)
    t = "".join(c for c in t if unicodedata.category(c) not in ("Cc", "Cf"))
    t = t.strip()
    return t or None


def note_hint(text):
    """A hint for the page only, never a refusal: the site's own sentence when the note looks like it names a file, a folder, a link or an address; '' otherwise."""
    t = clean_note(text) or ""
    if _MAILISH.search(t):
        return S_EMAIL
    if _PATHISH.search(t):
        return S_PLACE
    return ""


def check_body(p, part=DEFAULT_PART) -> list:
    """Problems with a body, in words; [] means it may be sent. Exactly the five keys the site takes, the part one of PARTS and the one this door was made for, the kind fixed, the subject empty, a choice
    from the closed four, a note of text only (at most 300 characters, no hidden characters)."""
    if not isinstance(p, dict) or set(p) != set(BODY_KEYS):
        return ["The body has missing or extra fields."]
    bad = []
    if part not in PARTS:
        bad.append("The part is not one this app reports for.")
    if p["part"] != part:
        bad.append("The part is not this app's.")
    if p["subject_kind"] != SUBJECT_KIND or p["subject_id"] is not None:
        bad.append("The report must not be about a run.")
    if p["choice"] not in CHOICES:
        bad.append("The choice is not one of the four.")
    n = p["note"]
    if n is not None and (not isinstance(n, str) or len(n) > NOTE_MAX or n != clean_note(n) or not n):
        bad.append("The note is not plain text of at most 300 characters.")
    return bad


def plain_sentence(m) -> bool:
    """A refusal sentence from the site is shown word for word only when it is a short plain sentence: text, one line, no link, no path, no address."""
    return (isinstance(m, str) and 3 <= len(m) <= 200 and m == m.strip() and all(unicodedata.category(c) not in ("Cc", "Cf") for c in m)
            and "://" not in m and "\\" not in m and "@" not in m and "www." not in m.lower() and "/" not in m)


def send_feedback(signin, choice, note, part=DEFAULT_PART):
    """Send ONE report through the app's own sign-in, for ONE part chosen by the app's own code (never by a page). Returns {result, words, sent, left_today}; never raises and never returns an error text
    of the system's. `result` is one word of RESULTS. A part outside PARTS is refused before the sign-in is touched."""
    def out(res, words, left=None):
        return {"result": res, "words": words, "sent": res == "ok", "left_today": left}
    try:
        body = {"part": part, "subject_kind": SUBJECT_KIND, "subject_id": None, "choice": choice, "note": clean_note(note)}
        if check_body(body, part):
            return out("app_refused", W_APP_REFUSED)
        status, obj = signin.api("POST", FEEDBACK_ROUTE, body)
        if status == 200 and isinstance(obj, dict) and obj.get("saved") is True:
            left = obj.get("left_today")
            left = left if isinstance(left, int) and not isinstance(left, bool) and 0 <= left <= LEFT_MAX else None
            return out("ok", W_THANKS + ((" " + W_LEFT.format(n=left)) if left is not None else ""), left)
        if isinstance(status, int) and not isinstance(status, bool):
            if status == 404:
                return out("not_open", W_NOT_OPEN)                       # this site has no such route yet
            if status <= 0 or status >= 500:
                return out("offline", W_FAILED)
        msg = obj.get("message") if isinstance(obj, dict) else None
        if status == 429:
            return out("slow_down", msg if plain_sentence(msg) else W_SLOW)
        return out("refused", msg if plain_sentence(msg) else W_REFUSED_FALLBACK)
    except Exception as e:  # noqa: BLE001
        kind = getattr(e, "kind", None)
        if kind in ("state", "removed") and plain_sentence(str(e)):          # the sign-in's own sentences: not signed in, or this computer was removed
            return out("signed_out", str(e))
        return out("offline", W_FAILED)


class Refused(ValueError):
    """A refusal in plain words for the person (the page shows it)."""


class Feedback:
    """The one open form and the sends. Nothing is stored: the note lives only in the request that carries it."""

    def __init__(self, signin, *, clock=time.time, part=DEFAULT_PART):
        if part not in PARTS:
            raise ValueError("This part is not one the app reports for.")
        self.signin, self.clock, self.part = signin, clock, part      # v15: the part is fixed here, by the door that makes the form (never by a page); there is no way to change it afterwards
        self._lock = threading.Lock()
        self._opened = None           # the time of the press that opened the form (None: not open)
        self._last_sent = None        # the time of the last report that went out and the site answered (any answer). One form per part (one per card), so the 5 s gap is kept PER PART

    def view(self) -> dict:
        """What the page needs: the words and the closed choices. Nothing about this person, and not the part (the page never names it)."""
        w = PART_WORDS[self.part]
        return {"available": True, "tag": W_TAG, "means": W_MEANS, "open_label": w["open_label"], "heading": w["heading"], "choices_label": W_CHOICES_LABEL,
                "choices": [{"key": k, "label": CHOICE_WORDS[k]} for k in CHOICES], "note_label": W_NOTE_LABEL, "note_help": W_NOTE_HELP, "note_max": NOTE_MAX,
                "send_label": W_SEND, "sending_label": W_SENDING, "close_label": W_CLOSE, "hint_long": S_LONG, "hint_place": S_PLACE, "hint_email": S_EMAIL}

    def open(self) -> dict:
        with self._lock:
            self._opened = self.clock()
        return {"open": True}

    def close(self) -> dict:
        with self._lock:
            self._opened = None
        return {"open": False}

    def send(self, choice, note) -> dict:
        if choice not in CHOICES:
            raise Refused(W_ASK_CHOICE if choice in (None, "") else W_BAD)
        if note is not None and not isinstance(note, str):
            raise Refused(W_BAD)
        cleaned = clean_note(note)
        if cleaned is not None and len(cleaned) > NOTE_MAX:
            raise Refused(S_LONG)
        with self._lock:
            now = self.clock()
            if self._opened is None:
                raise Refused(W_OPEN_FIRST)
            if now - self._opened < MIN_OPEN_S or (self._last_sent is not None and now - self._last_sent < MIN_GAP_S):
                raise Refused(W_WAIT)
            self._last_sent = now                    # taken before the call: two presses at once cannot both go
        res = send_feedback(self.signin, choice, cleaned, self.part)
        if res["sent"]:
            with self._lock:
                self._opened = None                  # one report per opening: another needs a new press on the open button
        return res
