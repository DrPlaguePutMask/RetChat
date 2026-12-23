"""A new follower gets a video of their own, with their name on it – and so do subs, gifted subs and raids (EVENTS).

The video is a gift donation (gifts.py) without an amount, so everything that plays and shows one works for it too.  It
waits behind the donations (donation_line.py: ``later``), subs and gifted subs first, then raids, then followers.

Subs, gifted subs and raids are only believed when the site itself tells of them, not a bot (:class:`Supporters`).

Which follower gets one is decided here.  Following is free and can be repeated, so:

* the same person gets it once in AGAIN days – also when the site and a bot both tell of the follow, or when somebody
  unfollows and follows again to see it once more;
* at most WAITING wait, nobody longer than STALE seconds, and at most MOST start in SPAN seconds: a flood of made-up
  accounts can't fill the stream.  The follows still show in the chat.

No Qt and no real clock in here, the tests bring their own time."""

from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional

from events import announce_kind
from gifts import Gift
from i18n import T

AGAIN = 30                         # days
WAITING, STALE = 5, 180.0
MOST, SPAN = 10, 300.0
KEEP = 5000                        # people remembered
_NAME = re.compile(r"@([\w.\-]{2,40})")


# event → icon, title, what the number on the video is (""= it has none), its text, place in the line
EVENTS = {"follow": ("⭐", "New follower", "", "", 2),
          "sub": ("🎉", "New sub", "How many months", "Their message", 0),
          "gift": ("🎁", "Gifted subs", "How many subs", "", 0),
          "raid": ("🚀", "Raid", "How many viewers", "", 1)}
UNITS = {"sub": "{n} months", "gift": "{n} subs", "raid": "{n} viewers"}
PAID_PATIENCE = 900.0              # subs and raids wait this long for a gap between the donations


@dataclass(eq=False)
class FollowVideo(Gift):
    """The one video for new followers (or for another one of EVENTS); off until it is switched on."""
    event: str = "follow"

    def auto_title(self) -> str:
        return T(EVENTS[self.event][1])

    def says(self) -> str:
        _icon, _title, number, text, _rank = EVENTS[self.event]
        parts = [T(t) for on, t in ((self.show_name, "Name"), (self.show_amount and number, number), (self.show_text and text, text)) if on]
        return " · ".join(parts) or T("Nothing written on it")

    def works(self) -> bool:
        return self.enabled and bool(self.media_path)


def new_video(event: str = "follow", **k) -> FollowVideo:
    _icon, _title, number, text, _rank = EVENTS[event]
    k = {**dict(word="", key="", source="donate", action="media", donate_from="any", min_amount=0, exact_amount=False, enabled=False,
                duration=0.0, media_pos="fill", media_size=80, show_amount=True, show_text=False), **k}
    return FollowVideo(event=event, **{**k, "show_amount": bool(number) and k["show_amount"], "show_text": bool(text) and k["show_text"]})


def load(d, event: str = "follow") -> FollowVideo:
    """The saved one; a new one (off) when there is none or it is broken."""
    try:
        g = Gift.from_dict({**d, "donate_from": "any"}) if isinstance(d, dict) and d.get("media_path") else None
    except (TypeError, ValueError, AttributeError):
        g = None
    if g is None:
        return new_video(event)
    return new_video(event, **{k: getattr(g, k) for k in ("name", "enabled", "media_path", "media_size", "media_pos", "media_x", "media_y", "media_volume",
                                                   "media_screen", "media_obs", "duration", "show_name", "show_amount", "show_text", "words")})


def number_of(event: str, n) -> str:
    """"5 subs", "120 viewers"; "" when it says nothing ("1 month" of a new sub, an unknown number)."""
    try:
        n = int(n or 0)
    except (TypeError, ValueError):
        return ""
    return T(UNITS[event]).format(n=f"{n:,}") if event in UNITS and n > (1 if event != "raid" else 0) else ""


def example(event: str) -> tuple:
    """(name, number, text) of a made-up one."""
    return T("Ali"), number_of(event, {"sub": 6, "gift": 5, "raid": 120}.get(event)), T("I love this stream!") if event == "sub" else ""


class Supporters:
    """Subs, gifted subs and raids: which of them gets a video.  Only for as long as RetChat runs, so nothing is saved."""
    AGAIN = {"sub": 600.0, "raid": 3600.0}      # some sites tell of the same one twice; a gift can really come twice
    AFTER_GIFT = 20.0                           # the people who were given a sub show up as new subs: the giver had the video

    def __init__(self, clock: Callable[[], float] = time.time):
        self._clock, self._seen, self._gift = clock, {}, {}

    def news(self, msg: dict) -> Optional[tuple]:
        """(event, name, number, text) when it is one, else None."""
        kind, ev = msg.get("event"), msg.get("ev") or {}
        if kind not in ("sub", "gift", "raid") or msg.get("history") or msg.get("late") or msg.get("by_bot") or ev.get("received"):
            return None
        now, site = self._clock(), str(msg.get("source") or msg.get("platform") or "")
        name = (msg.get("username") or "").strip()
        if kind == "gift":
            self._gift[site] = now
        elif kind == "sub" and now - self._gift.get(site, -1e9) < self.AFTER_GIFT and int(ev.get("months") or 0) < 2:
            return None
        if name and kind in self.AGAIN:
            key = (kind, site, _same(name))
            before, self._seen[key] = self._seen.get(key, -1e9), now
            if now - before < self.AGAIN[kind]:
                return None
            if len(self._seen) > 2000:
                self._seen = {k: t for k, t in self._seen.items() if now - t < 3600}
        n = {"sub": ev.get("months"), "gift": ev.get("count") or 1, "raid": ev.get("viewers")}[kind]
        return kind, name or T("Someone"), number_of(kind, n), str(ev.get("note") or "") if kind == "sub" else ""


def follower_of(msg: dict) -> str:
    """Who followed just now, or "".  *msg*: a follow the site or a bot told of – as an event, or still as the bot's own
    words (when bots' news don't become cards).  Without a name there is nobody to welcome: many bots say "thanks for
    following" every few minutes."""
    if msg.get("history") or msg.get("late"):
        return ""
    if msg.get("event") == "follow":
        name = msg.get("username") or ""
    elif not msg.get("event") and msg.get("bot") and announce_kind(msg.get("text", "")) == "follow":
        m = _NAME.search(msg.get("text", ""))
        name = m.group(1) if m else ""
    else:
        return ""
    name = name.strip().lstrip("@").rstrip(".")
    return "" if _same(name) == _same(str(msg.get("channel") or "")) else name      # "thanks for following @the_streamer"


def _same(name: str) -> str:
    """Kick writes one name in two ways: Some_Name and some-name."""
    return name.strip().lstrip("@").lower().replace("-", "_")


class Followers:
    """Who was welcomed already.  Kept in *file* as fingerprints, not as names."""

    def __init__(self, file: Optional[Path] = None, clock: Callable[[], float] = time.time):
        self._file, self._clock, self._seen, self._changed = file, clock, {}, False
        self._starts: List[float] = []
        try:
            saved = json.loads(file.read_text(encoding="utf-8")) if file else {}
            self._seen: Dict[str, float] = {str(k): float(v) for k, v in saved.items()}
        except (OSError, ValueError, TypeError, AttributeError):
            pass

    @staticmethod
    def _key(platform: str, name: str) -> str:
        return hashlib.sha256(f"{platform}:{_same(name)}".encode("utf-8")).hexdigest()[:20]

    def welcome(self, msg: dict, waiting: int = 0) -> tuple:
        """(name, "") when this follower gets the video now; (name, why not) or ("", "") when nobody followed.
        *waiting*: how many followers wait already."""
        name = follower_of(msg)
        if not name:
            return "", ""
        now, key = self._clock(), self._key(str(msg.get("platform") or ""), name)
        before = self._seen.get(key)
        self._seen[key], self._changed = now, True                    # whoever tries again and again waits from the last try
        if before is not None and 0 <= now - before < AGAIN * 86400:
            return name, "again"
        self._starts = [t for t in self._starts if 0 <= now - t < SPAN]
        if waiting >= WAITING or len(self._starts) >= MOST:
            return name, "flood"
        self._starts.append(now)
        return name, ""

    def forget_changes(self):
        """Its file was just replaced (settings were imported): closing must not write over it."""
        self._changed = False

    def save(self):
        if not self._file or not self._changed:
            return
        now = self._clock()
        self._seen = dict(sorted(((k, t) for k, t in self._seen.items() if now - t < AGAIN * 86400), key=lambda x: x[1])[-KEEP:])
        try:
            tmp = self._file.with_name(self._file.name + ".tmp")
            tmp.write_text(json.dumps({k: round(t) for k, t in self._seen.items()}), encoding="utf-8")
            tmp.replace(self._file)
            self._changed = False
        except OSError:
            pass
