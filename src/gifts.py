"""Special gift donations: one amount → its own picture or video, with the donor's name, the amount and their text on it.

A :class:`Gift` is a donation trigger of its own kind.  It is kept apart from the triggers (its own list in the Donations
tab) and never takes a donation away from them: a donation starts the one gift that fits it best *and* its triggers.
What is written on the video is chosen for every gift; normal triggers never write anything on theirs."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Dict, List, Optional

import media_names
from bindings import DONATE_FROM, Binding, donation_of
import i18n
from i18n import T

MAX_GIFTS = 100
ORDERS = {"new": "Newest first", "old": "Oldest first", "high": "Highest amount first", "low": "Lowest amount first",
          "file": "File name"}
FIELDS = ("donate_from", "min_amount", "exact_amount", "name", "enabled", "media_path", "media_size", "media_pos", "media_x", "media_y",
          "media_volume", "media_screen", "media_obs", "duration", "show_name", "show_amount", "show_text", "group")


@dataclass(eq=False)
class Gift(Binding):
    group: str = ""                    # one of the streamer's own groups; "" = the group of its kind of donation
    show_name: bool = True
    show_amount: bool = True
    show_text: bool = False            # the donor's own words: off until the streamer wants them on the stream
    words: Optional[dict] = None       # the streamer's own design of the words (donate_maker.py), as in a names file

    def auto_title(self) -> str:
        _label, short, unit = DONATE_FROM[self.donate_from]
        if not unit or not self.min_amount:
            return T(short)
        s = f"{self.min_amount:,} {T(unit)}"
        return s if self.exact() else T("{amount} or more").format(amount=s)

    def title(self) -> str:
        return self.name or self.auto_title()

    def says(self) -> str:
        """What it writes on the video, for the list."""
        amount = "Donation amount" if i18n.LANG == "fa" else "Amount"         # (in Persian "Amount" is "how many")
        parts = [T(t) for on, t in ((self.show_name, "Name"), (self.show_amount, amount), (self.show_text, "Text")) if on]
        return " · ".join(parts) or T("Nothing written on it")

    def to_dict(self) -> dict:
        return {k: getattr(self, k) for k in FIELDS} | ({"words": self.words} if self.words else {})

    @staticmethod
    def from_dict(d: dict) -> "Gift":
        b = Binding.from_dict({"duration": 0, **d, "source": "donate", "action": "media", "word": "", "key": ""})
        return Gift(word="", key="", source="donate", action="media", **{k: getattr(b, k) for k in FIELDS if hasattr(b, k) and k != "group"},
                    group=clean_name(d.get("group")),
                    show_name=bool(d.get("show_name", True)), show_amount=bool(d.get("show_amount", True)),
                    show_text=bool(d.get("show_text", False)), words=design(d.get("words")))


def clean_name(name) -> str:
    """A group's name as it is kept; "@…" are RetChat's own groups."""
    return " ".join(str(name or "").split()).lstrip("@ ")[:60]


class Groups:
    """The groups of the gift donations.  A gift plays only when it is on *and* its group is active, like a trigger.

    Every kind of donation has a group of its own ("@toman", "@bits" …), there as long as a gift is in it.  The streamer's
    own groups stay when they are empty."""

    TITLES = {"toman": "Toman donations", "ruby": "Aparat rubies", "kicks": "Kicks on Kick", "bits": "Bits on Twitch",
              "superchat": "Super Chats on YouTube", "any": "Any donation"}

    def __init__(self, saved=None):
        self.info: Dict[str, dict] = {}                           # key → {"active", "collapsed"}; own ones in their order
        for d in saved if isinstance(saved, list) else []:
            key = d.get("name") if isinstance(d, dict) else None
            if isinstance(key, str) and (key[1:] in self.TITLES if key.startswith("@") else key and key == clean_name(key)):
                self.info[key] = {"active": bool(d.get("active", True)), "collapsed": bool(d.get("collapsed", False))}

    def to_list(self) -> List[dict]:
        return [{"name": k, **v} for k, v in self.info.items()]

    @staticmethod
    def key(g: Gift) -> str:
        return g.group or "@" + g.donate_from

    def own(self) -> List[str]:
        return [k for k in self.info if not k.startswith("@")]

    def keys(self, gifts: List[Gift]) -> List[str]:
        """The groups to show: the streamer's own ones, then the kinds of donation that have a gift."""
        used = {self.key(g) for g in gifts}
        own = self.own()
        return own + sorted(k for k in used if not k.startswith("@") and k not in own) + \
            ["@" + k for k in DONATE_FROM if "@" + k in used]

    @classmethod
    def title(cls, key: str) -> str:
        return T(cls.TITLES[key[1:]]) if key.startswith("@") else key

    def get(self, key: str) -> dict:
        return self.info.setdefault(key, {"active": True, "collapsed": False})

    def active(self, key: str) -> bool:
        return self.info.get(key, {}).get("active", True)

    def works(self, g: Gift) -> bool:
        return g.enabled and self.active(self.key(g))

    def rename(self, old: str, new: str, gifts: List[Gift]):
        self.info = {(new if k == old else k): v for k, v in self.info.items()}
        for g in gifts:
            if g.group == old:
                g.group = new

    def remove(self, key: str, gifts: List[Gift]):
        """The group goes, its gifts stay, in the group of their kind.  None of them starts to play because of that."""
        for g in gifts:
            if g.group == key:
                g.enabled = self.works(g)
                g.group = ""
        self.info.pop(key, None)

    def turn(self, chosen: List[Gift], on: bool, gifts: List[Gift]):
        """Switch these on or off.  On: they really play then, so a group that is off comes on – with its other gifts off,
        as they were not playing before."""
        if on:
            for key in {self.key(g) for g in chosen if not self.active(self.key(g))}:
                for g in gifts:
                    if self.key(g) == key:
                        g.enabled = False
                self.get(key)["active"] = True
        for g in chosen:
            g.enabled = on


def design(raw) -> Optional[dict]:
    """A saved design, checked like a file from outside; None when there is none or it can't be used."""
    try:
        return media_names.raw_of(media_names.check(raw)) if raw else None
    except media_names.BadFile:
        return None


FIRST_AMOUNT = {"toman": 500_000}                                  # the others: 100


def new_gift(**k) -> Gift:
    """What a new one starts with."""
    k = {"min_amount": FIRST_AMOUNT.get(k.get("donate_from", "toman"), 100), **k}
    return Gift(**{**dict(word="", key="", source="donate", action="media", donate_from="toman",
                          exact_amount=False, duration=0.0, media_pos="fill", media_size=80), **k})


def load(items) -> List[Gift]:
    out = []
    for d in (items if isinstance(items, list) else [])[:MAX_GIFTS]:
        try:
            out.append(Gift.from_dict(d))
        except (TypeError, ValueError, AttributeError):
            continue                                              # a broken entry doesn't take the others with it
    return out


def ordered(gifts: List[Gift], order: str) -> List[Gift]:
    """How the list shows them; the list itself stays in the order they were added.  Toman, bits … can't be compared, so
    by amount every kind of donation stays together."""
    if order in ("high", "low"):
        kinds, sign = list(DONATE_FROM), -1 if order == "high" else 1
        return sorted(gifts, key=lambda g: (kinds.index(g.donate_from), sign * g.min_amount))
    if order == "file":
        return sorted(gifts, key=lambda g: os.path.basename(g.media_path).lower())
    return list(gifts) if order == "old" else gifts[::-1]


def gift_for(gifts: List[Gift], msg: dict) -> Optional[Gift]:
    """The one gift a donation plays: an exact amount before "or more", then the biggest amount."""
    don = None if msg.get("history") else donation_of(msg)
    if don is None:
        return None
    fits = [g for g in gifts if g.enabled and g.media_path and not g.why_not_donation(don)]
    return max(fits, key=Gift.rank, default=None)                 # equal ones: the one added first
