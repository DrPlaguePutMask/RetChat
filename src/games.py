"""Chat games that viewers play by typing in chat: polls and raffles here, the bigger games in games_play.py.

Fair under stream delay
-----------------------
Chat reaches the streamer 2–20 s after the video, and every site has its own delay.  So nothing here is
about speed: a round is open for a while, *everyone* who answers in time counts, and when a round closes
the game still takes messages for a few more seconds per site (the "grace", e.g. Twitch 3 s, Kick 10 s),
so a viewer on a slow site is not cut off.  The result is shown only after the longest grace of the sites
that are connected.

One person, one vote / one entry: by the name (same name on two sites = one person, can be turned off)
or by ``user_key`` (site + name).  The last vote counts.  Bots, history, events and messages a moderator
deleted never count.

This module is plain Python (no Qt) so it can be tested by feeding it messages and a fake clock.
"""

from __future__ import annotations

import random
import re
import time
from typing import Callable, Dict, Iterable, List, Optional, Tuple

PLATFORMS = ("twitch", "kick", "youtube", "aparat", "onefa")
DEFAULT_GRACE = {"twitch": 3, "kick": 10, "youtube": 10, "aparat": 10, "onefa": 10}
MAX_OPTIONS = 6
SPIN_SECS = 4.0                    # the raffle wheel spins this long before it shows the winner
SPIN_STEPS = 34                    # names it steps through; the winner sits at SPIN_STEPS % len(names)

DEFAULT_SETTINGS = {
    "mods_control": True,          # moderators can start / end games from chat
    "merge_names": True,           # the same name on two sites is one person
    "grace": dict(DEFAULT_GRACE),  # seconds a site's messages still count after a round closes
    "hide_after": 60,              # seconds the result stays on screen (0 = until hidden by hand)
    "claim_secs": 120,             # raffle: how long the winner has to say something in chat
    "show_app": True, "show_overlay": True, "show_obs": True,
    "follow_theme": True,          # the game box takes the chat theme's look (game_look.py)
    # last used setup, so the form comes back filled in
    "poll_question": "", "poll_options": ["", ""], "poll_keys": ["", ""], "poll_secs": 60,
    "raffle_word": "!join", "raffle_secs": 120, "raffle_luck": False,
    # punishment wheel: items are {"text", "act": a trigger's settings or None}
    "wheel_items": [], "wheel_known": False,         # known: the first examples were already put in
    "wheel_don": True, "wheel_from": "toman", "wheel_min": 50000, "wheel_chat": False, "wheel_need": 20,
    "wheel_vote": False, "wheel_vote_secs": 60, "wheel_keep": 6, "wheel_quiet": False,
    "boss_name": "", "boss_secs": 120, "boss_level": "normal", "boss_word": "!hit", "boss_don": 10, "boss_item": {},
    "boss_theme": True,
    "war_mode": "sites", "war_a": "", "war_b": "", "war_secs": 90, "war_word": "!pull",
    "race_word": "!join", "race_secs": 60, "race_len": 15, "race_prize": "",
    "word_mode": "random", "word_lang": "", "word_round": 20, "word_lives": 6,
    "pred_question": "", "pred_options": ["", ""], "pred_secs": 60,
    "points_on": True,             # playing earns points (points only – see games_play.Predict)
}

# Persian / Arabic digits → 0-9, Arabic letters → Persian ones, so "۲" votes for option 2
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩يكة", "01234567890123456789یکه")
_INVISIBLE = re.compile("[\u200b-\u200f\u061c\ufe0f\u202a-\u202e\u2060\u2066-\u2069]")


def norm(text: str) -> str:
    """Text as compared for votes / entry words: case, digits, spaces and punctuation at the end don't matter."""
    t = _INVISIBLE.sub("", str(text or "")).translate(_DIGITS).casefold().strip()
    t = re.sub(r"\s+", " ", t)
    return t.rstrip(".!?؟,،;:)( ").strip() or t


def _roles(msg: dict) -> set:
    r = msg.get("role") or ["regular"]
    return {r} if isinstance(r, str) else set(r)


def is_mod(msg: dict) -> bool:
    """Moderators and the streamer (the sites mark the broadcaster as a moderator too)."""
    if "moderator" in _roles(msg):
        return True
    return any(str(b.get("icon") or "") in ("broadcaster", "moderator") for b in msg.get("badges") or [])


def counts_for_games(msg: dict) -> bool:
    """Only live chat lines from people: no history, bots, events or RetChat's own notes."""
    return not (msg.get("history") or msg.get("bot") or msg.get("event") or msg.get("system")
                or msg.get("type") or not (msg.get("username") or "").strip())


# ══════════════════════════════════════════════════════════════════════════════
# Games
# ══════════════════════════════════════════════════════════════════════════════

class Game:
    """open → closing (grace per site) → done.  ``duration`` 0 = open until the streamer ends it."""
    kind = ""

    def __init__(self, duration: float, grace: Dict[str, float], now: float):
        self.started = now
        self.duration = max(0.0, float(duration or 0))
        self.close_at: Optional[float] = now + self.duration if self.duration else None
        self.final_at: Optional[float] = None
        self.done_at: Optional[float] = None
        self.phase = "open"
        self.events: List[tuple] = []               # what the window has to do, e.g. ("do", item, who, test)
        self.grace = {p: max(0.0, float(grace.get(p, DEFAULT_GRACE.get(p, 10)))) for p in PLATFORMS}

    def _max_grace(self, platforms: Iterable[str]) -> float:
        ps = [p for p in platforms if p in self.grace]
        return max((self.grace[p] for p in ps), default=max(self.grace.values(), default=0.0))

    def close(self, now: float, platforms: Iterable[str]) -> None:
        """Stop the round: the timer ran out or the streamer / a mod ended it early."""
        if self.phase != "open":
            return
        if self.close_at is None or now < self.close_at:
            self.close_at = now
        self.final_at = self.close_at + self._max_grace(platforms)
        self.phase = "closing"

    def accepts(self, platform: str, now: float) -> bool:
        if self.phase == "open":
            return self.close_at is None or now < self.close_at + self.grace.get(platform, 10)
        if self.phase == "closing":
            return now <= self.close_at + self.grace.get(platform, 10)
        return False

    def left(self, now: float) -> Optional[float]:
        if self.phase == "open" and self.close_at is not None:
            return max(0.0, self.close_at - now)
        return None

    def tick(self, now: float, platforms: Iterable[str]) -> bool:
        """Move the phase on. True when it changed."""
        if self.phase == "open" and self.close_at is not None and now >= self.close_at:
            self.close(self.close_at, platforms)
            return True
        if self.phase == "closing" and now >= (self.final_at or 0):
            self.finish(now)
            return True
        return False

    def finish(self, now: float) -> None:
        self.phase = "done"
        self.done_at = now

    def remove(self, pred: Callable[[dict], bool]) -> int:
        return 0

    @property
    def running(self) -> bool:
        return self.phase in ("open", "closing")

    def donate(self, who: str, don: tuple, test: bool, now: float) -> bool:
        """A donation came in: (kind, amount) as from bindings.donation_of.  True when the game used it."""
        return False

    def rewards(self) -> List[tuple]:
        """(person, name, platform, points) for everybody who played, once the game is over."""
        return []

    def sig(self) -> tuple:
        """Changes when the box has to be drawn / sent again."""
        return (self.phase,)


class Poll(Game):
    kind = "poll"

    def __init__(self, question: str, options: List[str], duration: float, grace: Dict[str, float],
                 now: float, keys: Optional[List[str]] = None, rng: Optional[random.Random] = None):
        super().__init__(duration, grace, now)
        opts = [str(o).strip() for o in options if str(o or "").strip()][:MAX_OPTIONS]
        if len(opts) < 2:
            raise ValueError("A poll needs at least two options.")
        self.question = str(question or "").strip()
        self.options = opts
        self.keys = [str(k or "").strip() for k in (keys or [])][:len(opts)]
        self.keys += [""] * (len(opts) - len(self.keys))
        self._norm = [norm(o) for o in opts]
        self.votes: Dict[str, dict] = {}            # person → the vote (last one counts)
        self.winner: Optional[int] = None
        self.tie = False
        self._rng = rng or random.Random()

    def parse_vote(self, text: str) -> Optional[int]:
        t = norm(text)
        m = re.fullmatch(r"[!#]?(?:vote ?)?(\d{1,2})", t)
        if m:
            n = int(m.group(1))
            return n - 1 if 1 <= n <= len(self.options) else None
        t = t.lstrip("!#").strip()
        for i, o in enumerate(self._norm):
            if t == o:
                return i
        return None

    def add(self, msg: dict, person: str, now: float) -> bool:
        i = self.parse_vote(msg.get("text", ""))
        if i is None or not self.accepts(msg.get("platform", ""), now):
            return False
        old = self.votes.get(person)
        self.votes[person] = {"opt": i, "user": msg.get("username", ""), "platform": msg.get("platform", ""),
                              "user_key": msg.get("user_key", ""), "source": msg.get("source", ""),
                              "id": str(msg.get("id", "")), "uid": str(msg.get("uid", "")), "t": now}
        return old is None or old["opt"] != i

    def counts(self) -> List[int]:
        c = [0] * len(self.options)
        for v in self.votes.values():
            c[v["opt"]] += 1
        return c

    def finish(self, now: float) -> None:
        super().finish(now)
        c = self.counts()
        top = max(c) if c else 0
        best = [i for i, n in enumerate(c) if n == top] if top > 0 else []
        self.tie = len(best) > 1
        self.winner = self._rng.choice(best) if best else None     # a tie is broken at random (and shown)

    def remove(self, pred: Callable[[dict], bool]) -> int:
        gone = [k for k, v in self.votes.items() if pred(v)]
        for k in gone:
            del self.votes[k]
        return len(gone)

    def rewards(self) -> List[tuple]:
        return [(p, v["user"], v["platform"], 5) for p, v in self.votes.items()]

    def sig(self) -> tuple:
        return (self.phase, *self.counts())

    def state(self, now: float) -> dict:
        c = self.counts()
        total = sum(c)
        return {"kind": "poll", "phase": self.phase, "question": self.question, "total": total,
                "options": [{"text": o, "n": n, "pct": round(100 * n / total) if total else 0,
                             "win": self.phase == "done" and i == self.winner, "key": self.keys[i]}
                            for i, (o, n) in enumerate(zip(self.options, c))],
                "left": self.left(now), "duration": self.duration,
                "result_in": max(0.0, (self.final_at or now) - now) if self.phase == "closing" else None,
                "winner": self.winner, "tie": self.tie}


class Raffle(Game):
    kind = "raffle"

    def __init__(self, word: str, duration: float, grace: Dict[str, float], now: float,
                 luck: bool = False, claim_secs: float = 120, rng: Optional[random.Random] = None):
        super().__init__(duration, grace, now)
        self.word = str(word or "").strip() or "!join"
        self._word = norm(self.word)
        self.luck = bool(luck)                      # subs / VIPs get two tickets
        self.claim_secs = max(0.0, float(claim_secs or 0))
        self.entries: Dict[str, dict] = {}
        self.order: List[str] = []                  # who joined, in order (newest last)
        self.winners: List[str] = []                # every drawn winner (a re-draw skips them)
        self.winner: Optional[str] = None
        self.spin_until: Optional[float] = None
        self.claim: List[dict] = []                 # what the winner said after the draw
        self.claim_until: Optional[float] = None
        self.spin_names: List[str] = []
        self._rng = rng or random.Random()

    def matches(self, text: str) -> bool:
        t = norm(text)
        return t == self._word or t.startswith(self._word + " ")

    def tickets(self, msg: dict) -> int:
        return 2 if self.luck and _roles(msg) & {"subscription", "vip"} else 1

    def add(self, msg: dict, person: str, now: float) -> bool:
        if person in self.entries or not self.matches(msg.get("text", "")):
            return False
        if not self.accepts(msg.get("platform", ""), now):
            return False
        self.entries[person] = {"user": msg.get("username", ""), "platform": msg.get("platform", ""),
                                "user_key": msg.get("user_key", ""), "source": msg.get("source", ""),
                                "id": str(msg.get("id", "")), "uid": str(msg.get("uid", "")),
                                "tickets": self.tickets(msg), "t": now}
        self.order.append(person)
        return True

    def note_claim(self, msg: dict, person: str, now: float) -> bool:
        """The winner wrote in chat after the draw: show it, so the streamer sees them answer."""
        if self.phase != "done" or person != self.winner or self.spin_until is None or now < self.spin_until - SPIN_SECS:
            return False
        self.claim.append({"text": str(msg.get("text", ""))[:160], "t": now})
        del self.claim[:-3]
        return True

    def finish(self, now: float) -> None:
        super().finish(now)
        self.draw(now)

    def draw(self, now: float) -> Optional[str]:
        pool = [p for p in self.order if p in self.entries and p not in self.winners]
        self.claim = []
        if not pool:
            self.winner = None
            self.spin_until = self.claim_until = None
            return None
        self.winner = self._rng.choices(pool, weights=[self.entries[p]["tickets"] for p in pool])[0]
        self.winners.append(self.winner)
        self.spin_until = now + SPIN_SECS
        self.claim_until = self.spin_until + self.claim_secs if self.claim_secs else None
        names = [self.entries[p]["user"] for p in pool if p != self.winner]
        self._rng.shuffle(names)
        names = names[:23]
        names.insert(SPIN_STEPS % (len(names) + 1), self.entries[self.winner]["user"])   # the wheel stops on the winner
        self.spin_names = names
        return self.winner

    def remove(self, pred: Callable[[dict], bool]) -> int:
        gone = [k for k, v in self.entries.items() if pred(v)]
        for k in gone:
            del self.entries[k]
        self.order = [p for p in self.order if p in self.entries]
        return len(gone)

    def rewards(self) -> List[tuple]:
        return [(p, e["user"], e["platform"], 5) for p, e in self.entries.items()]

    def sig(self) -> tuple:
        now_ = self.winner, len(self.claim), len(self.winners)
        return (self.phase, len(self.entries), sum(e["tickets"] for e in self.entries.values()), *now_)

    def state(self, now: float) -> dict:
        w = self.entries.get(self.winner) if self.winner else None
        spinning = self.phase == "done" and self.spin_until is not None and now < self.spin_until
        recent = [{"user": self.entries[p]["user"], "platform": self.entries[p]["platform"]}
                  for p in self.order[-6:]][::-1]
        return {"kind": "raffle", "phase": "spin" if spinning else self.phase, "word": self.word,
                "entries": len(self.entries), "tickets": sum(e["tickets"] for e in self.entries.values()),
                "luck": self.luck, "recent": recent, "left": self.left(now), "duration": self.duration,
                "result_in": max(0.0, (self.final_at or now) - now) if self.phase == "closing" else None,
                "spin": self.spin_names if spinning else [],
                "spin_left": max(0.0, self.spin_until - now) if spinning else 0.0,
                "winner": ({"user": w["user"], "platform": w["platform"], "tickets": w["tickets"]} if w else None),
                "no_one": self.phase == "done" and not w,
                "claim": [c["text"] for c in self.claim],
                "claim_left": (max(0.0, self.claim_until - now) if self.claim_until and not spinning else None),
                "draws": len(self.winners)}


# ══════════════════════════════════════════════════════════════════════════════
# Manager: the one running game, chat commands, settings
# ══════════════════════════════════════════════════════════════════════════════

def saved_item(d) -> Optional[dict]:
    """A saved wheel item / punishment, checked: {"text", "act"}."""
    if not isinstance(d, dict) or not str(d.get("text") or "").strip():
        return None
    act = d.get("act")
    return {"text": str(d["text"]).strip()[:40], "act": dict(act) if isinstance(act, dict) else None}


class GameManager:
    """Holds the running game.  ``on_message`` / ``on_donation`` / ``tick`` return a list of events:

    ``("changed",)`` the display should update · ``("log", text)`` · ``("press", key)`` the poll's winning
    option has a key · ``("do", item, who, test)`` run a wheel item / punishment · ``("landed", item, who)`` ·
    ``("result", game)`` a round just finished · ``("claimed", name)``.

    One game at a time – only the punishment wheel may wait aside (``parked``) while another game is played:
    donations that come in meanwhile spin it afterwards.
    """

    def __init__(self, clock: Callable[[], float] = time.time, rng: Optional[random.Random] = None, points=None):
        from points import Points
        self.clock = clock
        self.rng = rng or random.Random()
        self.points = points if points is not None else Points(None)
        self.settings: dict = {k: (dict(v) if isinstance(v, dict) else list(v) if isinstance(v, list) else v)
                               for k, v in DEFAULT_SETTINGS.items()}
        self.game: Optional[Game] = None
        self.parked: Optional[Game] = None
        self.hidden = False
        self.platforms: Tuple[str, ...] = ()        # sites with a connected channel (for the grace)
        self.sizes: Dict[str, int] = {}             # viewers per site, as far as the sites say
        self.don_note = ""                          # "50,000 Toman", in the app's language
        self._seen: Dict[str, tuple] = {}           # person → (site, last message)
        self._paid = None                           # the game whose points were already given

    # ── settings ──────────────────────────────────────────────────────────────
    def load(self, cfg: dict) -> None:
        for k, v in (cfg or {}).items():
            if k not in DEFAULT_SETTINGS:
                continue
            if k == "grace" and isinstance(v, dict):
                self.settings["grace"].update({p: max(0, min(60, int(s))) for p, s in v.items()
                                               if p in PLATFORMS and isinstance(s, (int, float))})
            elif k == "wheel_items" and isinstance(v, list):
                self.settings[k] = [i for i in map(saved_item, v) if i]
            elif k == "boss_item":
                self.settings[k] = saved_item(v) or {}
            elif type(v) is type(DEFAULT_SETTINGS[k]) or (isinstance(v, (int, float)) and
                                                          isinstance(DEFAULT_SETTINGS[k], (int, float))
                                                          and not isinstance(v, bool)
                                                          and not isinstance(DEFAULT_SETTINGS[k], bool)):
                self.settings[k] = v

    def to_cfg(self) -> dict:
        return json_safe(self.settings)

    def person(self, msg: dict) -> str:
        name = (msg.get("username") or "").strip().casefold()
        if self.settings.get("merge_names", True):
            return "n:" + name
        return msg.get("user_key") or f"{msg.get('platform', '')}:{name}"

    # ── who is there ──────────────────────────────────────────────────────────
    def chatters(self, platform: str = "") -> int:
        """People who wrote something in the last 10 minutes."""
        t = self.clock() - 600
        self._seen = {k: v for k, v in self._seen.items() if v[1] >= t}
        return sum(1 for pf, _ in self._seen.values() if not platform or pf == platform)

    def size_of(self, platform: str) -> int:
        """How many people a site has right now: its viewers, or at least the ones who write."""
        return max(int(self.sizes.get(platform, 0) or 0), self.chatters(platform))

    # ── starting / ending ─────────────────────────────────────────────────────
    def can_start(self, kind: str = "") -> bool:
        """False while another game is going on (the wheel steps aside, but not in the middle of a spin)."""
        g = self.game
        if g is None or not g.running:
            return True
        return g.kind == "wheel" and g.phase in ("ready", "land") and kind != "wheel"

    def _begin(self, g: Game) -> Game:
        old = self.game
        if old is not None and old.kind == "wheel" and g.kind != "wheel" and old.phase in ("ready", "land"):
            old.phase = "ready"
            self.parked = old
        elif g.kind == "wheel":
            self.parked = None
        self.game, self.hidden = g, False
        return g

    def start_poll(self, question: str, options: List[str], secs: float, keys: Optional[List[str]] = None) -> Poll:
        return self._begin(Poll(question, options, secs, self.settings["grace"], self.clock(), keys, self.rng))

    def start_raffle(self, word: str, secs: float, luck: bool = False) -> Raffle:
        return self._begin(Raffle(word, secs, self.settings["grace"], self.clock(), luck,
                                  self.settings.get("claim_secs", 120), self.rng))

    def start_wheel(self) -> Game:
        import games_play as GP
        from bindings import Binding
        s = self.settings
        don = None
        if s["wheel_don"]:
            want = Binding("", "", source="donate", donate_from=s["wheel_from"], min_amount=int(s["wheel_min"] or 0))
            don = lambda d: not want.why_not_donation(d)
        return self._begin(GP.Wheel(s["wheel_items"], s["grace"], self.clock(),
                                    s["wheel_vote_secs"] if s["wheel_vote"] else 0, s["wheel_keep"], don,
                                    s["wheel_need"] if s["wheel_chat"] else 0, 60, self.don_note if don else "", self.rng))

    def start_boss(self, secs: float = 0) -> Game:
        import games_play as GP
        s = self.settings
        secs = secs or s["boss_secs"]
        people = max(self.chatters(), 0.1 * sum(int(n or 0) for n in self.sizes.values()))
        return self._begin(GP.Boss(s["boss_name"], GP.boss_health(people, secs, s["boss_level"]), secs, s["grace"],
                                   self.clock(), s["boss_word"], s["boss_don"], s["boss_item"] or None))

    def start_war(self, sides: Optional[List[str]] = None, secs: float = 0) -> Game:
        """*sides*: two words; None = as set in the tab (the connected sites, or the saved words)."""
        import games_play as GP
        s = self.settings
        by_site = sides is None and s["war_mode"] != "words"
        if sides is None:
            sides = list(self.platforms) if by_site else [s["war_a"], s["war_b"]]
        return self._begin(GP.War(sides, by_site, secs or s["war_secs"], s["grace"], self.clock(), s["war_word"],
                                  {p: self.size_of(p) for p in PLATFORMS}, self.rng))

    def start_race(self, secs: float = 0) -> Game:
        import games_play as GP
        s = self.settings
        return self._begin(GP.Race(s["race_word"], secs or s["race_secs"], s["grace"], self.clock(), s["race_len"],
                                   s["race_prize"], s["claim_secs"], self.rng))

    def start_word(self, word: str = "", hint: str = "", lang: str = "") -> Game:
        import games_play as GP
        s = self.settings
        if not word:
            import game_words
            word, hint = game_words.pick(lang or s["word_lang"] or "en", self.rng)
        return self._begin(GP.Word(word, hint, s["word_round"], s["word_lives"], s["grace"], self.clock(), self.rng))

    def start_predict(self, question: str, options: List[str], secs: float) -> Game:
        import games_play as GP
        return self._begin(GP.Predict(question, options, secs, self.settings["grace"], self.clock(), self.points))

    def show_board(self) -> Game:
        import games_play as GP
        return self._begin(GP.Board(self.points, self.settings["grace"], self.clock()))

    def end(self) -> bool:
        """End the round now (the result still waits for the grace)."""
        g = self.game
        if g and g.phase == "open":
            g.close(self.clock(), self.platforms)
            return True
        return False

    def cancel(self) -> bool:
        had = self.game is not None
        self.game = None
        self._unpark()
        return had

    def _unpark(self) -> None:
        if self.parked is not None:
            self.game, self.parked, self.hidden = self.parked, None, False

    def reroll(self) -> Optional[str]:
        """Raffle: draw someone else (the previous winners are left out)."""
        g = self.game
        if isinstance(g, Raffle) and g.kind == "raffle" and g.phase == "done":
            p = g.draw(self.clock())
            self.hidden = False
            return g.entries[p]["user"] if p else None
        return None

    def spin(self, who: str = "") -> bool:
        """The streamer or a moderator spins the wheel (when it waits aside, it spins as soon as it is back)."""
        g = next((x for x in (self.game, self.parked) if x is not None and x.kind == "wheel"), None)
        if g is None or g.phase in ("open", "closing"):
            return False
        g.spin(who)
        return True

    def settle(self, i: int) -> bool:
        """The streamer says how the round of a prediction went."""
        g = self.game
        return g is not None and g.kind == "predict" and g.settle(i, self.clock())

    def hide(self) -> None:
        self.hidden = True

    def show(self) -> None:
        self.hidden = False

    @property
    def running(self) -> bool:
        return self.game is not None and self.game.running

    # ── chat ──────────────────────────────────────────────────────────────────
    def _collect(self, g: Optional[Game]) -> List[tuple]:
        """What the game wants done, and – once, when it is over – its result and everybody's points."""
        if g is None:
            return []
        out, g.events = list(g.events), []
        if g.phase == "done" and g is not self._paid and g.kind != "board":
            self._paid = g
            out.append(("result", g))
            if self.settings.get("points_on", True):
                for p, name, platform, n in g.rewards():
                    self.points.add(p, name, platform, n)
        return out

    def on_message(self, msg: dict) -> List[tuple]:
        if not counts_for_games(msg):
            return []
        now = self.clock()
        p = self.person(msg)
        self._seen[p] = (msg.get("platform", ""), now)
        out = self._command(msg)
        if out is not None:
            return out
        g = self.game
        if g is None:
            return []
        if isinstance(g, Raffle) and g.phase == "done":
            if g.note_claim(msg, p, now):
                ev = [("changed",)]
                if len(g.claim) == 1:
                    ev.append(("claimed", g.entries[p]["user"]))
                return ev
            return []
        if g.phase == "done":
            return []
        out = [("changed",)] if g.add(msg, p, now) else []
        return out + self._collect(g)

    def on_donation(self, who: str, don: tuple, test: bool = False) -> List[tuple]:
        """A donation: (kind, amount).  The waiting wheel gets it too."""
        now = self.clock()
        out: List[tuple] = []
        for g in (self.game, self.parked):
            if g is not None and g.phase != "done" and g.donate(who, don, test, now):
                out.append(("changed",))
                out += self._collect(g)
        return out

    def on_delete(self, ev: dict) -> bool:
        """A moderator deleted messages / banned someone: their vote or entry goes too."""
        g = self.game
        if g is None or g.phase in ("done", "race"):
            return False                            # the result is already there
        src = ev.get("source", "")
        ids = {str(i) for i in ev.get("ids") or []}
        uk, uid, every = ev.get("user_key") or "", str(ev.get("uid") or ""), bool(ev.get("all"))
        if every:
            return False                            # "clear chat" is not a ban: votes stay

        def gone(v: dict) -> bool:
            if v.get("source") != src:
                return False
            return v.get("id") in ids or (uk and v.get("user_key") == uk) or (uid and v.get("uid") == uid)

        return g.remove(gone) > 0

    def tick(self) -> List[tuple]:
        g = self.game
        if g is None:
            return []
        now = self.clock()
        out: List[tuple] = []
        before = g.phase
        while g.tick(now, self.platforms):
            out[:] = [("changed",)]
        if g.kind == "wheel" and g.phase == "spin" and before != "spin":
            self.hidden = False                     # a spin is always shown
        out += self._collect(g)
        if g.phase != before and g.phase == "done" and isinstance(g, Poll) and g.winner is not None and g.keys[g.winner]:
            out.append(("press", g.keys[g.winner]))
        if self.parked is not None and not g.running:           # back to the wheel, sooner when somebody paid for a spin
            if not self.visible() or (self.parked.queue and now >= (g.done_at or now) + 15):
                self._unpark()
                out.append(("changed",))
        return out

    def visible(self) -> bool:
        g = self.game
        if g is None or self.hidden:
            return False
        if g.kind == "wheel":
            return g.phase != "ready" or not self.settings.get("wheel_quiet", False)
        if g.phase != "done":
            return True
        now = self.clock()
        hold = float(getattr(g, "secs", 0) if g.kind == "board" else self.settings.get("hide_after", 60) or 0)
        end = g.done_at or now
        if isinstance(g, Raffle):
            end = max(end, g.spin_until or end)
            if g.claim_until and not g.claim:
                end = max(end, g.claim_until - hold + 10)   # keep it up while the winner can still answer
        return hold <= 0 or now < end + hold

    def state(self) -> Optional[dict]:
        if not self.visible():
            return None
        return self.game.state(self.clock())

    # ── moderator commands from chat ──────────────────────────────────────────
    POLL_CMDS = ("!poll", "!نظرسنجی")
    RAFFLE_CMDS = ("!raffle", "!giveaway", "!قرعه‌کشی", "!قرعه")
    WHEEL_CMDS = ("!wheel", "!گردونه", "!چرخ")
    SPIN_CMDS = ("!spin", "!بچرخان", "!بچرخون")
    BOSS_CMDS = ("!boss", "!غول")
    WAR_CMDS = ("!war", "!نبرد")
    RACE_CMDS = ("!race", "!مسابقه")
    WORD_CMDS = ("!word", "!کلمه")
    PREDICT_CMDS = ("!predict", "!پیش‌بینی")
    RESULT_CMDS = ("!result", "!نتیجه")
    TOP_CMDS = ("!top", "!برترین‌ها", "!برترینها")
    END_CMDS = ("!end", "!draw", "!پایان")
    CANCEL_CMDS = ("!cancel", "!game stop", "!gamestop", "!لغو")
    REROLL_CMDS = ("!reroll", "!redraw", "!دوباره")

    def _command(self, msg: dict) -> Optional[List[tuple]]:
        clean = _INVISIBLE.sub("", str(msg.get("text", ""))).strip()       # copied text may begin with a direction mark
        if not clean.startswith("!") or not self.settings.get("mods_control", True) or not is_mod(msg):
            return None
        low = clean.casefold()
        who = msg.get("username", "?")

        def word_is(cmds) -> Optional[str]:
            for c in cmds:
                c = _INVISIBLE.sub("", c)
                if low == c or low.startswith(c + " "):
                    return clean[len(c):].strip()
            return None

        # ── the ones that steer the running game ──
        if word_is(self.CANCEL_CMDS) is not None:
            return [("changed",), ("log", ("mod_cancel", who, ""))] if self.cancel() else []
        if word_is(self.END_CMDS) is not None:
            return [("changed",), ("log", ("mod_end", who, "")), *self._collect(self.game)] if self.end() else []
        if word_is(self.REROLL_CMDS) is not None:
            if not (isinstance(self.game, Raffle) and self.game.kind == "raffle"):
                return []
            name = self.reroll()
            return [("changed",), ("log", ("mod_reroll", who, name or ""))]
        if word_is(self.SPIN_CMDS) is not None:
            return [("changed",), ("log", ("mod_spin", who, ""))] if self.spin(who) else None
        rest = word_is(self.RESULT_CMDS)
        if rest is not None and self.game is not None and self.game.kind == "predict":
            got = self.game.parse(rest)
            if got is None or not self.settle(got[0]):
                return []
            return [("changed",), ("log", ("mod_result", who, self.game.options[got[0]])), *self._collect(self.game)]

        # ── the ones that start something ──
        def start(kind: str, make: Callable[[], Game], what: str = "") -> List[tuple]:
            g = self.game
            if not self.can_start(kind) and not (kind == g.kind and kind != "wheel"):     # the same game again is fine
                return [("log", ("mod_busy", who, kind))]
            try:
                g = make()
            except ValueError as exc:
                return [("log", ("mod_failed", who, str(exc)))]
            return [("changed",), ("log", ("mod_" + kind, who, what or getattr(g, "word", "") if kind != "word" else ""))]

        rest = word_is(self.POLL_CMDS)
        if rest is not None:
            secs, rest = _leading_secs(rest, self.settings.get("poll_secs", 60))
            parts = [p.strip() for p in re.split(r"\s*\|\s*", rest) if p.strip()]
            if not parts:
                return [("log", f"✗ {who}: !poll Question? | A | B")]
            q, opts = parts[0], parts[1:]
            if len(opts) < 2:
                opts = _yes_no(q)
            return start("poll", lambda: self.start_poll(q, opts[:MAX_OPTIONS], secs), q)
        rest = word_is(self.RAFFLE_CMDS)
        if rest is not None:
            secs, rest = _leading_secs(rest, self.settings.get("raffle_secs", 120))
            word = rest.split()[0] if rest.split() else self.settings.get("raffle_word", "!join")
            if rest.split()[1:]:                                    # "!raffle !join 2m": the time may come last
                secs = _leading_secs(rest.split(None, 1)[1], secs)[0]
            return start("raffle", lambda: self.start_raffle(word, secs, bool(self.settings.get("raffle_luck", False))), word)
        rest = word_is(self.PREDICT_CMDS)
        if rest is not None:
            secs, rest = _leading_secs(rest, self.settings.get("pred_secs", 60))
            parts = [p.strip() for p in re.split(r"\s*\|\s*", rest) if p.strip()]
            if not parts:
                return [("log", f"✗ {who}: !predict Question? | A | B")]
            opts = parts[1:] if len(parts) > 2 else _yes_no(parts[0])
            return start("predict", lambda: self.start_predict(parts[0], opts, secs), parts[0])
        if word_is(self.WHEEL_CMDS) is not None:
            return start("wheel", self.start_wheel)
        for kind, cmds, make in (("boss", self.BOSS_CMDS, self.start_boss), ("race", self.RACE_CMDS, self.start_race)):
            rest = word_is(cmds)
            if rest is not None:
                secs = _leading_secs(rest, 0)[0]
                return start(kind, lambda: make(secs))
        rest = word_is(self.WAR_CMDS)
        if rest is not None:
            secs, rest = _leading_secs(rest, 0)
            sides = [p.strip() for p in rest.split("|") if p.strip()][:2]
            return start("war", lambda: self.start_war(sides if len(sides) == 2 else None, secs), " | ".join(sides))
        if word_is(self.WORD_CMDS) is not None:     # always a random word: a word typed in chat would be no secret
            return start("word", self.start_word)
        if word_is(self.TOP_CMDS) is not None:
            return start("board", self.show_board)
        return None


def _yes_no(question: str) -> List[str]:
    return ["آره", "نه"] if re.search("[\u0600-\u06ff]", question) else ["Yes", "No"]


def _leading_secs(rest: str, default) -> Tuple[float, str]:
    """``!poll 90 Question | A | B`` → 90 s.  Also ``2m``, ``2 minutes``, ``۲ دقیقه``.  Without a number: the default."""
    m = re.match(r"^(\d{1,4})\s*(s|secs?|seconds?|m|mins?|minutes?|h|hours?|ثانیه|دقیقه|ساعت)?(?:\s+|$)", rest.translate(_DIGITS), re.I)
    if not m:
        return float(default or 0), rest
    n = int(m.group(1)) * {"m": 60, "د": 60, "h": 3600, "س": 3600}.get((m.group(2) or "s").lower()[0], 1)
    return float(max(10, min(3600, n))), rest[m.end():].strip()


def json_safe(d):
    if isinstance(d, dict):
        return {k: json_safe(v) for k, v in d.items()}
    if isinstance(d, (list, tuple)):
        return [json_safe(v) for v in d]
    return d
