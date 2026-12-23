"""Triggers: a word in chat (role-weighted points) or a donation → an action."""

from __future__ import annotations

import math
import re
import time
import unicodedata
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

ROLES = ("moderator", "subscription", "vip", "regular")
ROLE_LABELS = {"moderator": "Moderator", "subscription": "Subscriber",
               "vip": "VIP", "regular": "Regular"}
DEFAULT_WEIGHTS = {"moderator": 100, "subscription": 75, "vip": 50, "regular": 25}

# what happens when a trigger fires
ACTIONS = {
    "press":          "Press a key",
    "block_key":      "Block keys (they stop working for a while)",
    "block_keyboard": "Block the whole keyboard",
    "block_mouse":    "Block the mouse (movement, buttons, wheel)",
    "shutdown":       "Shut down the PC",
    "media":          "Show a picture / GIF / video on screen",
}
ACTION_ICONS = {"press": "", "block_key": "⛔", "block_keyboard": "⛔⌨", "block_mouse": "⛔🖱", "shutdown": "⏻",
                "media": "🖼"}

MATCH_MODES = {
    "exact":    "Whole message equals the word",
    "word":     "Message contains the word",
    "contains": "Message contains the text anywhere",
    "starts":   "Message starts with the word",
}

# What starts a trigger: a word in chat, or a donation (4.8)
SOURCES = {
    "word":   "💬  A word in chat",
    "donate": "💰  A donation",
}
# "A donation": which ones count. (label, short name on the bar, unit of the smallest amount – "" = no amount)
DONATE_FROM = {
    "toman":     ("Donations in Toman (Donofa, Reymit, Sibmo)", "Donation", "Toman"),
    "ruby":      ("Aparat rubies", "Rubies", "rubies"),
    "kicks":     ("Kicks on Kick", "Kicks", "Kicks"),
    "bits":      ("Bits on Twitch", "Bits", "bits"),
    "superchat": ("Super Chats on YouTube", "Super Chat", ""),
    "any":       ("Any of these", "Any donation", ""),
}
MAX_AMOUNT = 1_000_000_000


def donation_of(msg: dict) -> Optional[tuple]:
    """(kind, amount) of a donation event – kind as in DONATE_FROM, amount None when the site gave none that can be
    compared (another currency).  None when *msg* isn't a donation a trigger may count: a bot's "thanks for the
    donation" message repeats one that already came from the site itself, so those never count."""
    if msg.get("event") != "donate":
        return None
    ev = msg.get("ev") or {}
    if str(ev.get("gift") or "").lower() == "ruby":        # Aparat's chat line of a ruby: the count isn't in it
        return "ruby", None
    for kind, key in (("ruby", "rubies"), ("kicks", "kicks"), ("bits", "bits"), ("toman", "toman")):
        if ev.get(key):
            return kind, int(ev[key])
    if ev.get("text"):                             # a ready sentence: a bot's words, or Twitch's bits badge news
        return None
    plat = msg.get("platform")
    if plat == "youtube":
        return "superchat", None
    if ev.get("provider") or plat == "aparat":
        return ("ruby" if ev.get("gift") else "toman"), None
    if plat == "kick":
        return "kicks", None
    return None


_ARABIC_TO_PERSIAN = str.maketrans({
    "ي": "ی", "ى": "ی", "ك": "ک", "ة": "ه", "ۀ": "ه", "أ": "ا", "إ": "ا", "آ": "ا",
    "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4", "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9",
    "۰": "0", "۱": "1", "۲": "2", "۳": "3", "۴": "4", "۵": "5", "۶": "6", "۷": "7", "۸": "8", "۹": "9",
})


def normalize(s: str) -> str:
    """Case-fold and unify Persian/Arabic letter variants, digits and spacing."""
    s = unicodedata.normalize("NFKC", s or "").translate(_ARABIC_TO_PERSIAN)
    s = re.sub(r"[ً-ٰٟـ‌‍‎‏]", "", s)  # harakat, tatweel, ZWNJ…
    s = re.sub(r"\s+", " ", s).strip().casefold()
    return s


def _part(v) -> float:
    """A saved place on the screen: 0 … 1, the middle when it is missing or broken."""
    try:
        v = float(v)
        return max(0.0, min(1.0, v)) if v == v else 0.5
    except (TypeError, ValueError):
        return 0.5


@dataclass(eq=False)                             # two triggers with the same settings are still two triggers
class Binding:
    word: str
    key: str
    allowed_roles: Set[str] = field(default_factory=lambda: set(ROLES))
    threshold: int = 1
    weights: Dict[str, int] = field(default_factory=lambda: dict(DEFAULT_WEIGHTS))
    match: str = "exact"
    cooldown: float = 0.0          # seconds after firing during which nothing counts
    unique_users: bool = False     # each user counts once per cycle
    hold_ms: int = 80
    repeat: int = 1
    enabled: bool = True
    show_progress: bool = True     # progress bar above the chat
    bar_app: bool = True           # … in the app window
    bar_overlay: bool = True       # … on the overlay
    bar_obs: bool = True           # … on the OBS page
    color: str = "#7c5cff"         # progress bar / glow colour (used when color_theme is off)
    color_theme: bool = True       # the bar takes the chat theme's colour instead of `color`
    bar_scale: float = 1.0         # this trigger's bar size × (on top of Appearance ▸ bar height / text size)
    show_key: bool = False         # show "→ key" on the progress bar
    show_count: bool = True        # show "3 / 10" on the progress bar (never when it starts at 1)
    group: str = "General"         # e.g. "CS GO", "Valorant"
    action: str = "press"          # see ACTIONS
    duration: float = 5.0          # seconds a block lasts / delay before shutdown / media time (0 = until it ends)
    media_path: str = ""           # "Show media": picture, GIF or video file
    media_size: int = 60           # % of the screen
    media_pos: str = "center"      # see media_view.POSITIONS and CUSTOM
    media_x: float = 0.5           # … CUSTOM: where its middle is, as parts of the screen
    media_y: float = 0.5
    media_volume: int = 80         # video sound, %
    media_screen: bool = True      # show on this PC's screen
    media_obs: bool = True         # show on the OBS "Rain + media" page
    source: str = "word"           # what starts it, see SOURCES
    donate_from: str = "toman"     # source "donate": which donations, see DONATE_FROM
    min_amount: int = 0            # … and the smallest one that counts (0 = any), in that kind's own unit
    exact_amount: bool = False     # … only exactly that amount counts, not more
    with_bigger: bool = False      # … it also starts when a better fitting trigger does (see best_donation)
    name: str = ""                 # … the streamer's own title for it ("" = made from the settings)
    donate_word: str = ""          # … and what the donor's message must say, see `match` ("" = anything)

    # runtime state (not saved)
    acc: int = field(default=0, init=False, repr=False)
    last_fire: float = field(default=0.0, init=False, repr=False)
    fired_count: int = field(default=0, init=False, repr=False)
    _users: Set[str] = field(default_factory=set, init=False, repr=False)

    def reset(self):
        self.acc = 0
        self._users.clear()

    def title(self) -> str:
        """The trigger's name in the list, on its bar and in the log: its word, or a donation's own / automatic title."""
        if self.source != "donate":
            return self.word
        return self.name or self.auto_title()

    def auto_title(self) -> str:
        """A donation trigger's title made from its settings: "💰 Donation from 50,000 Toman: jump"."""
        from i18n import T
        _label, short, unit = DONATE_FROM.get(self.donate_from, DONATE_FROM["toman"])
        s = "💰 " + T(short)
        if unit and self.min_amount > 0:
            s = T("{what} of exactly {n}" if self.exact() else "{what} from {n}").format(
                what=s, n=f"{self.min_amount:,} {T(unit)}")
        return s + (f": ⁨{self.donate_word}⁩" if self.donate_word else "")      # isolated: it can be in either direction

    def same_start(self, other: "Binding") -> bool:
        """Does *other* start on exactly the same thing (word, or kind + amount + word)?"""
        if self.source != other.source:
            return False
        if self.source == "word":
            return normalize(self.word) == normalize(other.word) and self.match == other.match
        amount = lambda b: b.min_amount if DONATE_FROM[b.donate_from][2] else 0
        return (self.donate_from == other.donate_from and amount(self) == amount(other) and self.exact() == other.exact()
                and normalize(self.donate_word) == normalize(other.donate_word)
                and (not self.donate_word or self.match == other.match))

    def exact(self) -> bool:
        """Does only exactly its amount count (not more)?  Only with an amount in a unit."""
        return self.exact_amount and self.min_amount > 0 and bool(DONATE_FROM[self.donate_from][2]) \
            and self.donate_from != "any"

    def rank(self) -> tuple:
        """How exactly a donation trigger fits: its own kind before "any", an exact amount before "or more", then the
        bigger amount."""
        return (self.donate_from != "any", self.exact(), self.min_amount if DONATE_FROM[self.donate_from][2] else 0)

    def why_not_donation(self, don: tuple, norm_text: str = "") -> str:
        """"" when the donation (kind, amount) with this message counts for this trigger, else why it doesn't (for the test log)."""
        kind, amount = don
        if self.donate_from != "any" and kind != self.donate_from:
            return f"it waits for '{self.donate_from}', this is '{kind}'"
        if self.donate_from != "any" and DONATE_FROM[self.donate_from][2] and self.min_amount > 0:
            if amount is None:
                return "the amount isn't known in this unit"
            if amount < self.min_amount:
                return f"{amount:,} is under its minimum of {self.min_amount:,}"
            if self.exact() and amount != self.min_amount:
                return f"{amount:,} is not exactly {self.min_amount:,}"
        if self.donate_word and not self._says(self.donate_word, norm_text):
            return "the donor's message doesn't say its word" if norm_text else "the donation has no message"
        return ""

    def matches(self, norm_text: str) -> bool:
        return self.source == "word" and self._says(self.word, norm_text)

    def _says(self, word: str, norm_text: str) -> bool:
        """Does the text say *word*, the way `match` asks for?"""
        w = normalize(word)
        if not w or not norm_text:
            return False
        if self.match == "exact":
            return norm_text == w
        if self.match == "contains":
            return w in norm_text
        if self.match == "starts":
            return norm_text == w or norm_text.startswith(w + " ")
        # "word": whole-word match (works for Persian too – \b is unreliable there)
        return re.search(r"(?:^|[\s\W])" + re.escape(w) + r"(?:$|[\s\W])", norm_text) is not None

    def bar_label(self) -> str:
        """Text on the progress bar, e.g. 'shot  →  MouseLeft    3 / 10' (key optional)."""
        cd = self.cooling()
        name = f"{self.title()}  →  {self.action_text()}" if self.show_key else self.title()
        from i18n import T
        if cd:
            return f"{name}    " + T("cooldown {s}s").format(s=math.ceil(cd))      # never "0 s": it ends instead
        return f"{name}    {self.acc} / {self.threshold}" if self.show_count and self.threshold > 1 else name

    def action_text(self) -> str:
        """Short description of what firing does, e.g. 'MouseLeft', '⛔ W 5s', '⏻ 30s'."""
        a = self.action if self.action in ACTIONS else "press"
        secs = f"{self.duration:g}s"
        if a == "press":
            return self.key
        if a == "block_key":
            return f"⛔ {self.key} {secs}"
        if a == "media":
            import os
            name = os.path.basename(self.media_path) or "?"
            if len(name) > 22:
                name = name[:20] + "…"
            return f"🖼 {name}" + (f" {secs}" if self.duration > 0 else "")
        return f"{ACTION_ICONS[a]} {secs}"

    def cooling(self) -> float:
        left = self.cooldown - (time.time() - self.last_fire)
        return left if self.cooldown > 0 and self.last_fire and left > 0 else 0.0

    def to_dict(self) -> dict:
        return {"word": self.word, "key": self.key, "allowed_roles": sorted(self.allowed_roles),
                "threshold": self.threshold, "weights": dict(self.weights), "match": self.match,
                "cooldown": self.cooldown, "unique_users": self.unique_users, "hold_ms": self.hold_ms,
                "repeat": self.repeat, "enabled": self.enabled, "show_progress": self.show_progress,
                "bar_app": self.bar_app, "bar_overlay": self.bar_overlay, "bar_obs": self.bar_obs,
                "show_key": self.show_key, "show_count": self.show_count, "group": self.group,
                "color": self.color, "color_theme": self.color_theme, "bar_scale": self.bar_scale, "action": self.action, "duration": self.duration,
                "media_path": self.media_path, "media_size": self.media_size, "media_pos": self.media_pos,
                "media_x": self.media_x, "media_y": self.media_y,
                "media_volume": self.media_volume, "media_screen": self.media_screen,
                "media_obs": self.media_obs,
                "source": self.source, "donate_from": self.donate_from, "min_amount": self.min_amount,
                "exact_amount": self.exact_amount,
                "donate_word": self.donate_word, "name": self.name,
                "with_bigger": self.with_bigger}

    @staticmethod
    def from_dict(d: dict) -> "Binding":
        return Binding(
            word=d.get("word", ""), key=d.get("key", ""),
            allowed_roles=set(d.get("allowed_roles", ROLES)),
            threshold=max(1, int(d.get("threshold", 1))),
            weights={**DEFAULT_WEIGHTS, **(d.get("weights") or {})},
            match=d.get("match", "exact"), cooldown=float(d.get("cooldown", 0)),
            unique_users=bool(d.get("unique_users", False)), hold_ms=int(d.get("hold_ms", 80)),
            repeat=int(d.get("repeat", 1)), enabled=bool(d.get("enabled", True)),
            show_progress=bool(d.get("show_progress", True)),
            bar_app=bool(d.get("bar_app", True)), bar_overlay=bool(d.get("bar_overlay", True)),
            bar_obs=bool(d.get("bar_obs", True)),
            color=d.get("color") or "#7c5cff",
            color_theme=bool(d.get("color_theme", True)),
            bar_scale=max(0.5, min(3.0, float(d.get("bar_scale", 1.0) or 1.0))),
            show_key=bool(d.get("show_key", False)), show_count=bool(d.get("show_count", True)),
            group=(d.get("group") or "General").strip() or "General",
            action=d.get("action") if d.get("action") in ACTIONS else "press",
            duration=max(0.0, float(d.get("duration", 5.0))),
            media_path=d.get("media_path") or "",
            media_size=max(5, min(200 if d.get("media_pos") == "custom" else 100, int(d.get("media_size", 60)))),
            media_pos=d.get("media_pos") or "center",
            media_x=_part(d.get("media_x")), media_y=_part(d.get("media_y")),
            media_volume=max(0, min(100, int(d.get("media_volume", 80)))),
            media_screen=bool(d.get("media_screen", True)),
            media_obs=bool(d.get("media_obs", True)),
            source=d.get("source") if d.get("source") in SOURCES else "word",
            donate_from=d.get("donate_from") if d.get("donate_from") in DONATE_FROM else "toman",
            min_amount=max(0, min(MAX_AMOUNT, int(d.get("min_amount") or 0))),
            exact_amount=bool(d.get("exact_amount", False)),
            donate_word=str(d.get("donate_word") or "").strip(),
            name=str(d.get("name") or "").strip(), with_bigger=bool(d.get("with_bigger", False)),
        )


# the progress bar settings a group can set for all its triggers at once (group editor)
BAR_FIELDS = ("show_progress", "bar_app", "bar_overlay", "bar_obs", "show_key", "show_count", "bar_scale", "color_theme", "color")


def shows_on(b: "Binding", where: str) -> bool:
    """Does *b*'s bar show on *where* ("app", "overlay" or "obs")?"""
    return b.show_progress and bool(getattr(b, "bar_" + where, True))


DEFAULT_BOTS = ("RestreamBot, Nightbot, StreamElements, Streamlabs, Moobot, Fossabot, Wizebot, "
                "BotRix, BotRixOficial, KickBot, Sery_Bot, CommanderRoot, SoundAlerts, "
                "PokemonCommunityGame, StreamlootsBot, Kofistreambot, Blerp, LumiaStream, "
                "MixItUpBot, Own3d, SongListBot, DeepBot, PhantomBot, Supibot")


def bot_names(text: str) -> Set[str]:
    return {n.strip().lower() for n in re.split(r"[,\s]+", text or "") if n.strip()}


def name_keys(msg: dict) -> Set[str]:
    """How a message's author can be written in the bot / not-bot lists: "name" (on every site) or "kick:name"
    (only on that site – what right-click ▸ "Mark as a bot" saves). Names are kept exactly, "@" included
    (Kick's "@Restream"); YouTube names arrive without their "@", so "@name" matches them too."""
    u = (msg.get("username") or "").strip().lower()
    if not u:
        return set()
    plat = (msg.get("platform") or "").strip().lower()
    names = {u, "@" + u} if plat == "youtube" else {u}
    return names | ({f"{plat}:{n}" for n in names} if plat else set())


def is_bot(msg: dict, names: Set[str], suffix_rule: bool = True) -> bool:
    """Bot if the platform says so, the name is in *names* (for every site or for this one), or it ends with 'bot'."""
    if msg.get("bot"):
        return True
    u = (msg.get("username") or "").strip().lower()
    if not u:
        return False
    return bool(name_keys(msg) & names) or (suffix_rule and len(u) >= 7 and u.endswith("bot"))


def best_donation(fits: List[Binding]) -> Dict[int, Binding]:
    """Of the triggers a donation fits, the ones that start: {id of one that doesn't: the one that does instead}.

    A trigger whose word the donor wrote goes before those without a word; among the same word (or none) the biggest
    amount goes.  Equal ones all start, and so does every trigger with ``with_bigger``."""
    words: Dict[str, Binding] = {}
    for b in fits:
        w = normalize(b.donate_word)
        if w not in words or b.rank() > words[w].rank():
            words[w] = b
    instead = {}
    for b in fits:
        w = normalize(b.donate_word)
        best = words[w] if w or len(words) == 1 else next(x for k, x in words.items() if k)
        if not b.with_bigger and ((not w and len(words) > 1) or b.rank() < best.rank()):
            instead[id(b)] = best
    return instead


class BindingManager:
    def __init__(self):
        self.bindings: List[Binding] = []
        self.count_bots = False                # bot messages normally never count
        # group name → {"active": bool, "collapsed": bool}; dict order = display order
        self.groups: Dict[str, dict] = {}

    def ensure_groups(self):
        """Every trigger's group exists; there is always at least one group."""
        for b in self.bindings:
            self.groups.setdefault(b.group, {"active": True, "collapsed": False})
        if not self.groups:
            self.groups["General"] = {"active": True, "collapsed": False}

    def group_active(self, name: str) -> bool:
        return bool(self.groups.get(name, {}).get("active", True))

    def is_active(self, b: Binding) -> bool:
        """A trigger works only when it is enabled AND its group is active."""
        return b.enabled and self.group_active(b.group)

    def ordered(self) -> List[Binding]:
        """The triggers in the order of the list: group by group."""
        return [b for g in self.groups for b in self.bindings if b.group == g]

    def move(self, b: Binding, step: int) -> bool:
        """Move a trigger up (-1) or down (+1) in its group."""
        self.ensure_groups()
        self.bindings = self.ordered()
        mates = [x for x in self.bindings if x.group == b.group]
        i = next((i for i, x in enumerate(mates) if x is b), -1)
        if i < 0 or not 0 <= i + step < len(mates):
            return False
        here, there = (next(n for n, x in enumerate(self.bindings) if x is y) for y in (b, mates[i + step]))
        self.bindings[here], self.bindings[there] = self.bindings[there], self.bindings[here]
        return True

    def move_group(self, name: str, step: int) -> bool:
        """Move a whole group up (-1) or down (+1)."""
        names = list(self.groups)
        if name not in names or not 0 <= names.index(name) + step < len(names):
            return False
        i = names.index(name)
        names[i], names[i + step] = names[i + step], names[i]
        self.groups = {n: self.groups[n] for n in names}
        self.bindings = self.ordered()
        return True

    def process(self, msg: dict) -> List[Binding]:
        """Add points for *msg*; return bindings whose threshold was reached."""
        if msg.get("history"):
            return []                              # never fire on old chat backlog
        if msg.get("event"):
            return self._process_donation(msg)     # the only event that starts triggers
        if msg.get("bot") and not self.count_bots:
            return []                              # e.g. RestreamBot relaying the same message
        text = normalize(msg.get("text", ""))
        if not text:
            return []
        roles = msg.get("role") or ["regular"]
        if isinstance(roles, str):
            roles = [roles]
        user = f"{msg.get('platform')}:{(msg.get('username') or '').lower()}"
        fired = []
        for b in self.bindings:
            if not self.is_active(b) or not b.matches(text) or b.cooling():
                continue
            valid = [r for r in roles if r in b.allowed_roles]
            if not valid:
                continue
            if b.unique_users:
                if user in b._users:
                    continue
                b._users.add(user)
            b.acc += max(int(b.weights.get(r, 1)) for r in valid)
            self._counted(b, msg, fired)
        return fired

    @staticmethod
    def _counted(b: Binding, msg: dict, fired: List[Binding], now: bool = True):
        """*now* False: its action waits for its turn (donation_line.py), and the cooldown starts with that."""
        msg["_trigger"] = True
        msg.setdefault("_trigger_color", b.color)
        if b.acc >= b.threshold:
            b.reset()
            if now:
                b.last_fire = time.time()
            b.fired_count += 1
            fired.append(b)

    def _process_donation(self, msg: dict) -> List[Binding]:
        """A donation counts as 1 for the trigger(s) that fit it best (best_donation).  A cooldown doesn't matter here:
        the donation waits for it.  Reasons go to ``msg["_why"]`` (the test log)."""
        don = donation_of(msg)
        if don is None:
            return []
        name = (msg.get("username") or "").strip().lower()
        user = f"{msg.get('platform')}:{name}"
        fired, why = [], msg.setdefault("_why", [])
        says = normalize((msg.get("ev") or {}).get("note") or "")
        mine = [b for b in self.ordered() if b.source == "donate"]
        nos = {id(b): "it is switched off (or its group is)" if not self.is_active(b) else b.why_not_donation(don, says)
               for b in mine}
        instead = best_donation([b for b in mine if not nos[id(b)]])
        for b in mine:
            no = (nos[id(b)] or (f"'{instead[id(b)].title()}' fits better" if id(b) in instead else "")
                  or ("this donor already counted this round" if b.unique_users and name and user in b._users else ""))
            if no:
                why.append((b.title(), no))
                continue
            if b.unique_users and name:            # donors without a name can't be told apart: they always count
                b._users.add(user)
            b.acc += 1
            self._counted(b, msg, fired, now=False)
            why.append((b.title(), "fired" if b in fired else f"counted ({b.acc}/{b.threshold})"))
        return fired
