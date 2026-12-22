"""The bigger chat games: punishment wheel, boss fight, site against site, viewer race, guess the word, predictions.

Same rules as :mod:`games` (polls and raffles): nobody wins by being fast, a round that ends still takes late chat for a
few seconds per site, one person counts once, and bots, history and deleted messages don't count.

A game never does anything to the PC itself: it adds ``("do", item, who, test)`` to :attr:`Game.events` and the window
runs the item's action the same way it runs a trigger.  An *item* is ``{"text": …, "act": trigger settings or None}``.

Plain Python (no Qt), so it can be tested with made-up messages and a fake clock."""

from __future__ import annotations

import math
import random
import re
from typing import Callable, Dict, Iterable, List, Optional, Tuple

from games import Game, Raffle, _DIGITS, norm

WHEEL_SECS = 6.0                   # one spin of the punishment wheel
LAND_SECS = 7.0                    # its result stays this long before the next spin
MAX_SLICES = 12
RACE_COUNT = 3.0                   # 3 – 2 – 1 – go
HIT_EVERY = 3.0                    # boss: one hit per person in this many seconds (typing faster doesn't help)
BOSS_LEVELS = {"easy": 1.5, "normal": 3.0, "hard": 6.0}      # health points per chatter and minute
START_POINTS = 100
DEFAULT_STAKE = 10

SPIN_WORDS = ("!spin", "!بچرخان", "!بچرخون")
HIT_WORDS = ("!hit", "!بزن")
PULL_WORDS = ("!pull", "!بکش")
JOIN_WORDS = ("!join", "!شرکت")


def who_of(msg: dict, now: float) -> dict:
    """What a game keeps about a person: enough to show them and to remove them when a moderator bans them."""
    return {"user": msg.get("username", ""), "platform": msg.get("platform", ""), "user_key": msg.get("user_key", ""),
            "source": msg.get("source", ""), "id": str(msg.get("id", "")), "uid": str(msg.get("uid", "")), "t": now}


def says(text: str, words: Iterable[str]) -> bool:
    """The message is one of these words, alone or followed by something."""
    t = norm(text)
    return any(t == w or t.startswith(w + " ") for w in map(norm, words) if w)


def words_for(own: str, both: Tuple[str, ...]) -> Tuple[str, ...]:
    """The word the streamer chose; the standard word works in both languages."""
    return both if norm(own) in [norm(w) for w in both] else (own,)


class _People:
    """Shared by the games that keep ``self.people`` (person → who_of + their choice)."""
    people: Dict[str, dict]

    def remove(self, pred: Callable[[dict], bool]) -> int:
        gone = [k for k, v in self.people.items() if pred(v)]
        for k in gone:
            del self.people[k]
        return len(gone)


def _base_state(g: Game, now: float) -> dict:
    return {"kind": g.kind, "phase": g.phase, "left": g.left(now), "duration": g.duration,
            "result_in": max(0.0, (g.final_at or now) - now) if g.phase == "closing" else None}


# ══════════════════════════════════════════════════════════════════════════════
# Punishment wheel
# ══════════════════════════════════════════════════════════════════════════════

class Wheel(_People, Game):
    """(open → closing: viewers vote what goes on it) → ready ⇄ spin → land → ready …  It stays until it is stopped."""
    kind = "wheel"

    def __init__(self, items: List[dict], grace: Dict[str, float], now: float, vote_secs: float = 0, keep: int = 6,
                 donation: Optional[Callable[[tuple], bool]] = None, chat_need: int = 0, chat_rest: float = 60,
                 note: str = "", rng: Optional[random.Random] = None):
        items = [i for i in items if str(i.get("text") or "").strip()][:MAX_SLICES]
        if len(items) < 2:
            raise ValueError("The wheel needs at least two things.")
        super().__init__(vote_secs, grace, now)
        self.items = items
        self.keep = max(2, int(keep or 2))
        self.donation = donation                    # does this donation spin the wheel?
        self.don_note = note                        # "50,000 Toman" – shown to viewers
        self.chat_need = max(0, int(chat_need or 0))
        self.chat_rest = chat_rest
        self.chat_from = 0.0                        # after a chat spin chat has to wait until then
        self.callers: Dict[str, dict] = {}          # who typed !spin since the last chat spin
        self.people: Dict[str, dict] = {}           # votes for what goes on the wheel
        self.queue: List[Tuple[str, bool]] = []     # (who, test) – every paid spin is done, one after another
        self.pick: Optional[int] = None
        self.who = ""
        self.test = False
        self.r0 = self.r1 = 0.0                     # turns: the wheel goes from r0 to r1
        self.until = 0.0
        self.spins = 0
        self._rng = rng or random.Random()
        if not vote_secs:
            self.phase, self.close_at = "ready", None

    @property
    def running(self) -> bool:
        return True

    # ── voting for what goes on it ──
    def counts(self) -> List[int]:
        c = [0] * len(self.items)
        for v in self.people.values():
            c[v["opt"]] += 1
        return c

    def finish(self, now: float) -> None:           # the vote is over: the favourites go on the wheel
        c = self.counts()
        best = sorted(range(len(self.items)), key=lambda i: (-c[i], self._rng.random()))
        voted = [i for i in best if c[i] > 0]
        keep = sorted((voted if len(voted) >= 2 else best)[:self.keep])
        self.items = [self.items[i] for i in keep]
        self.phase = "ready"

    # ── chat and donations ──
    def add(self, msg: dict, person: str, now: float) -> bool:
        if self.phase in ("open", "closing"):
            m = re.fullmatch(r"[!#]?(\d{1,2})", norm(msg.get("text", "")))
            i = int(m.group(1)) - 1 if m else next((k for k, it in enumerate(self.items)
                                                    if norm(it["text"]) == norm(msg.get("text", ""))), -1)
            if not 0 <= i < len(self.items) or not self.accepts(msg.get("platform", ""), now):
                return False
            old = self.people.get(person)
            self.people[person] = {**who_of(msg, now), "opt": i}
            return old is None or old["opt"] != i
        if not self.chat_need or now < self.chat_from or person in self.callers \
                or not says(msg.get("text", ""), SPIN_WORDS):
            return False
        self.callers[person] = who_of(msg, now)
        if len(self.callers) >= self.chat_need:
            self.callers = {}
            self.chat_from = now + self.chat_rest
            self.spin("", False)
        return True

    def remove(self, pred) -> int:
        n = super().remove(pred)
        gone = [k for k, v in self.callers.items() if pred(v)]
        for k in gone:
            del self.callers[k]
        return n + len(gone)

    def donate(self, who: str, don: tuple, test: bool, now: float) -> bool:
        if self.donation is None or not self.donation(don):
            return False
        self.spin(who, test)
        return True

    def spin(self, who: str = "", test: bool = False) -> None:
        self.queue.append((who, bool(test)))

    # ── the wheel itself ──
    def tick(self, now: float, platforms: Iterable[str]) -> bool:
        if self.phase in ("open", "closing"):
            return super().tick(now, platforms)
        if self.phase == "ready" and self.queue:
            self.who, self.test = self.queue.pop(0)
            self.pick = self._rng.randrange(len(self.items))
            at = 0.15 + 0.7 * self._rng.random()    # where in the slice it stops
            self.r0 = self.r1 % 1.0
            self.r1 = self.r0 // 1 + 7 - (self.pick + at) / len(self.items)
            self.phase, self.until = "spin", now + WHEEL_SECS
            return True
        if self.phase == "spin" and now >= self.until:
            self.phase, self.until = "land", now + LAND_SECS
            self.spins += 1
            self.events.append(("landed", self.items[self.pick], self.who))
            if self.items[self.pick].get("act"):
                self.events.append(("do", self.items[self.pick], self.who, self.test))
            return True
        if self.phase == "land" and now >= self.until:
            self.phase = "ready"
            return True
        return False

    def sig(self) -> tuple:
        return (self.phase, self.spins, len(self.queue), len(self.callers), tuple(self.counts()) if self.people else ())

    def state(self, now: float) -> dict:
        voting = self.phase in ("open", "closing")
        c = self.counts() if voting else []
        top = max(c, default=0)
        return {**_base_state(self, now), "slices": [i["text"] for i in self.items],
                "votes": c, "top": top, "total": sum(c), "keep": min(self.keep, len(self.items)),
                "pick": self.pick if self.phase == "land" else None, "who": self.who if not voting else "",
                "r0": self.r0, "r1": self.r1, "spin_left": max(0.0, self.until - now) if self.phase == "spin" else 0.0,
                "waiting": len(self.queue), "need": self.chat_need, "have": len(self.callers),
                "rest": max(0.0, self.chat_from - now) if self.chat_need else 0.0, "don": self.don_note}


# ══════════════════════════════════════════════════════════════════════════════
# Boss fight
# ══════════════════════════════════════════════════════════════════════════════

def boss_health(chatters: float, secs: float, level: str) -> int:
    """Health that fits the chat: about what this many chatters do in that time (level "normal")."""
    return max(20, int(round(max(3.0, chatters) * BOSS_LEVELS.get(level, 3.0) * max(20.0, secs) / 60.0)))


class Boss(_People, Game):
    kind = "boss"

    def __init__(self, name: str, hp: int, duration: float, grace: Dict[str, float], now: float, word: str = "!hit",
                 donation_pct: float = 10, item: Optional[dict] = None):
        super().__init__(duration or 120, grace, now)
        self.name = str(name or "").strip()
        self.max = self.hp = max(1, int(hp))
        self.word = str(word or "").strip() or "!hit"
        self._words = words_for(self.word, HIT_WORDS)
        self.donation_pct = max(0.0, float(donation_pct or 0))
        self.item = item or None                    # the streamer's punishment when chat wins
        self.people: Dict[str, dict] = {}
        self.hits: List[dict] = []                  # the newest ones, for the numbers that fly off
        self.n = 0
        self.beaten = False

    def _hit(self, user: str, dmg: int, gold: bool, now: float):
        self.n += 1
        self.hits = (self.hits + [{"i": self.n, "user": user, "dmg": dmg, "gold": gold}])[-6:]
        self.hp = max(0, self.hp - dmg)
        if self.hp <= 0:
            self.finish(now)

    def add(self, msg: dict, person: str, now: float) -> bool:
        if not says(msg.get("text", ""), self._words) or not self.accepts(msg.get("platform", ""), now):
            return False
        p = self.people.get(person)
        if p and now - p["t"] < HIT_EVERY:
            return False
        dmg = (p or {}).get("dmg", 0) + 1
        self.people[person] = {**who_of(msg, now), "dmg": dmg}
        self._hit(msg.get("username", ""), 1, False, now)
        return True

    def donate(self, who: str, don: tuple, test: bool, now: float) -> bool:
        if self.phase not in ("open", "closing") or not self.donation_pct:
            return False
        self._hit(who, max(2, int(math.ceil(self.max * self.donation_pct / 100))), True, now)
        return True

    def finish(self, now: float) -> None:
        super().finish(now)
        self.beaten = self.hp <= 0
        if self.beaten and self.item:
            self.events.append(("do", self.item, "", False))

    def remove(self, pred) -> int:
        return 0                                    # a hit that landed stays (the health bar never jumps back up)

    def rewards(self) -> List[tuple]:
        return [(p, v["user"], v["platform"], 10 + (20 if self.beaten else 0)) for p, v in self.people.items()]

    def sig(self) -> tuple:
        return self.phase, self.hp, self.n

    def state(self, now: float) -> dict:
        top = sorted(self.people.values(), key=lambda v: -v["dmg"])[:3]
        return {**_base_state(self, now), "name": self.name, "hp": self.hp, "max": self.max, "word": self.word,
                "hits": self.hits, "fighters": len(self.people), "beaten": self.beaten,
                "pays": bool(self.donation_pct), "item": (self.item or {}).get("text", ""),
                "top": [{"user": v["user"], "platform": v["platform"], "n": v["dmg"]} for v in top]}


# ══════════════════════════════════════════════════════════════════════════════
# Site against site / word against word
# ══════════════════════════════════════════════════════════════════════════════

class War(_People, Game):
    """Sites: what counts is the *share* of a site's viewers that pull, so a small site can win.  Words: people."""
    kind = "war"

    def __init__(self, sides: List[str], by_site: bool, duration: float, grace: Dict[str, float], now: float,
                 word: str = "!pull", sizes: Optional[Dict[str, int]] = None, rng: Optional[random.Random] = None):
        sides = [str(s).strip() for s in sides if str(s or "").strip()]
        if len(sides) < 2:
            raise ValueError("Two sides are needed.")
        super().__init__(duration, grace, now)
        self.sides, self.by_site = sides, bool(by_site)
        self.word = str(word or "").strip() or "!pull"
        self._words = words_for(self.word, PULL_WORDS)
        self.sizes = dict(sizes or {})
        self.people: Dict[str, dict] = {}
        self.winner: Optional[int] = None
        self.tie = False

    def add(self, msg: dict, person: str, now: float) -> bool:
        text = msg.get("text", "")
        if self.by_site:
            if msg.get("platform") not in self.sides or not says(text, self._words):
                return False
            i = self.sides.index(msg["platform"])
        else:
            t = norm(text)
            for w in map(norm, self._words):        # "!pull red" is fine too
                if t.startswith(w + " "):
                    t = t[len(w) + 1:]
            t = t.lstrip("!#").strip()
            i = next((k for k, s in enumerate(self.sides) if t in (norm(s).lstrip("!#").strip(), str(k + 1))), -1)
            if i < 0:
                return False
        if not self.accepts(msg.get("platform", ""), now):
            return False
        old = self.people.get(person)
        self.people[person] = {**who_of(msg, now), "side": i}
        return old is None or old["side"] != i

    def counts(self) -> List[int]:
        c = [0] * len(self.sides)
        for v in self.people.values():
            c[v["side"]] += 1
        return c

    def scores(self) -> List[float]:
        """Sites: share of the viewers who pull (at least 5 are assumed, so one lonely viewer isn't 100 %)."""
        c = self.counts()
        if not self.by_site:
            return [float(n) for n in c]
        return [n / max(5, n, int(self.sizes.get(s, 0) or 0)) for s, n in zip(self.sides, c)]

    def finish(self, now: float) -> None:
        super().finish(now)
        s = self.scores()
        best = [i for i, v in enumerate(s) if v == max(s) and v > 0]
        self.winner = best[0] if len(best) == 1 else None
        self.tie = len(best) > 1

    def rewards(self) -> List[tuple]:
        return [(p, v["user"], v["platform"], 10 + (20 if v["side"] == self.winner else 0)) for p, v in self.people.items()]

    def sig(self) -> tuple:
        return (self.phase, *self.counts())

    def state(self, now: float) -> dict:
        c, s = self.counts(), self.scores()
        total = sum(s)
        # where the knot of the rope is: −1 = the first side has it, +1 = the second (a few people can't pull it all the way)
        pos = ((s[1] - s[0]) / total) * min(1.0, sum(c) / 4) if len(s) == 2 and total else 0.0
        done = self.phase == "done"
        return {**_base_state(self, now), "by_site": self.by_site, "word": self.word, "pos": pos,
                "total": sum(c), "winner": self.winner, "tie": self.tie,
                "sides": [{"name": n, "n": k, "score": v, "part": (v / max(s) if max(s) else 0.0),
                           "pct": round(100 * v) if self.by_site else (round(100 * v / total) if total else 0),
                           "win": done and i == self.winner} for i, (n, k, v) in enumerate(zip(self.sides, c, s))]}


# ══════════════════════════════════════════════════════════════════════════════
# Viewer race
# ══════════════════════════════════════════════════════════════════════════════

def race_pos(t: float, finish: float, waves: float, phase: float) -> float:
    """How far a runner is (0…1) after *t* seconds.  The OBS page uses the same formula (obs_play.py)."""
    if t <= 0:
        return 0.0
    u = t / finish
    if u >= 1:
        return 1.0
    return u + 0.085 * math.sin(math.pi * u) * math.sin(2 * math.pi * waves * u + phase)


class Race(Raffle):
    """Join like a raffle; then everybody runs.  Who wins is pure luck and the same for everybody."""
    kind = "race"

    def __init__(self, word: str, duration: float, grace: Dict[str, float], now: float, race_secs: float = 15,
                 prize: str = "", claim_secs: float = 120, rng: Optional[random.Random] = None):
        super().__init__(word, duration, grace, now, False, claim_secs, rng)
        self._all = words_for(self.word, JOIN_WORDS)
        self.race_secs = max(6.0, min(60.0, float(race_secs or 15)))
        self.prize = str(prize or "").strip()
        self.runners: List[tuple] = []              # (person, finish, waves, phase) in the order of joining
        self.places: List[str] = []
        self.go_at = 0.0

    @property
    def running(self) -> bool:
        return self.phase in ("open", "closing", "race")

    def matches(self, text: str) -> bool:
        return says(text, self._all)

    def finish(self, now: float) -> None:
        """Nobody joins any more: line up and run."""
        pool = [p for p in self.order if p in self.entries]
        if not pool:
            self.phase, self.done_at = "done", now
            return
        rng, T = self._rng, self.race_secs
        self.places = rng.sample(pool, len(pool))   # the result; everything below only makes it look like a race
        times = sorted(T * (0.80 + 0.20 * rng.random()) for _ in pool)
        times[0] = min(times[0], (times[1] if len(times) > 1 else T) - 0.02 * T)       # you can see who was first
        when = dict(zip(self.places, times))
        self.runners = [(p, when[p], 1.0 + 0.7 * rng.random(), 6.283 * rng.random()) for p in pool]
        self.go_at = now + RACE_COUNT
        self.phase = "race"

    def tick(self, now: float, platforms: Iterable[str]) -> bool:
        if self.phase == "race":
            if now < self.go_at + self.race_secs + 0.6:
                return False
            self.phase, self.done_at = "done", now
            self.winner = self.places[0]
            self.winners = [self.winner]
            self.spin_until = now
            self.claim_until = now + self.claim_secs if self.claim_secs else None
            return True
        return super().tick(now, platforms)

    def rewards(self) -> List[tuple]:
        extra = dict(zip(self.places, (50, 30, 20)))
        return [(p, e["user"], e["platform"], 5 + extra.get(p, 0)) for p, e in self.entries.items()]

    def sig(self) -> tuple:
        return self.phase, len(self.entries), len(self.claim)

    def state(self, now: float) -> dict:
        st = super().state(now)
        st.update(kind="race", phase=self.phase, prize=self.prize, secs=self.race_secs)
        if self.phase == "race":
            st.update(t=now - self.go_at, runners=[
                [self.entries[p]["user"][:18] if p in self.entries else "", (self.entries.get(p) or {}).get("platform", ""),
                 round(f, 3), round(w, 3), round(a, 3)] for p, f, w, a in self.runners])
        if self.phase == "done":
            st["places"] = [{"user": self.entries[p]["user"], "platform": self.entries[p]["platform"]}
                            for p in self.places[:3] if p in self.entries]
        return st


# ══════════════════════════════════════════════════════════════════════════════
# Guess the word
# ══════════════════════════════════════════════════════════════════════════════

_SAME = str.maketrans({"آ": "ا", "أ": "ا", "إ": "ا", "ؤ": "و", "ئ": "ی", "ۀ": "ه"})      # norm() already did ي ك ة


def fold(text: str) -> str:
    """Letters as compared: آ counts as ا, ي as ی …, capitals as small ones."""
    return norm(text).translate(_SAME)


class Word(_People, Game):
    """Chat finds a hidden word together.  Every *round_secs* the letter with the most votes is played.  A vote stays
    until its letter was played, so a vote that arrives late simply counts in the next round."""
    kind = "word"

    def __init__(self, word: str, hint: str, round_secs: float, lives: int, grace: Dict[str, float], now: float,
                 rng: Optional[random.Random] = None):
        word = re.sub(r"[\u200b-\u200f]", "", re.sub(r"\s+", " ", str(word or ""))).strip()
        if len([c for c in word if c.isalpha()]) < 2:
            raise ValueError("The word needs at least two letters.")
        super().__init__(0, grace, now)
        self.word, self.hint = word, str(hint or "").strip()
        self._key = [fold(c) if c.isalpha() else "" for c in word]      # "" = shown from the start (spaces, digits, -)
        self.round_secs = max(5.0, float(round_secs or 20))
        self.round_end = now + self.round_secs
        self.lives = self.max_lives = max(1, int(lives or 6))
        self.played: List[str] = []
        self.wrong: List[str] = []
        self.people: Dict[str, dict] = {}           # person → their letter right now
        self.helpers: Dict[str, dict] = {}          # everybody who voted for a letter that was in the word
        self.voters: Dict[str, dict] = {}
        self.last: Optional[dict] = None
        self.won = False
        self.solver: Optional[str] = None
        self._rng = rng or random.Random()

    def left(self, now: float) -> Optional[float]:
        return max(0.0, self.round_end - now) if self.phase == "open" else None

    def close(self, now: float, platforms: Iterable[str]) -> None:
        if self.phase == "open":                    # "End now": show the word
            self.finish(now)

    def _complete(self) -> bool:
        return all(not k or k in self.played for k in self._key)

    def add(self, msg: dict, person: str, now: float) -> bool:
        if self.phase != "open":
            return False
        t = fold(msg.get("text", "")).lstrip("!#").strip()
        if t and t == fold(self.word):              # somebody has the whole word
            self.solver = person
            self.voters[person] = self.helpers[person] = who_of(msg, now)
            self.won = True
            self.finish(now)
            return True
        if len(t) != 1 or not t.isalpha() or t in self.played:
            return False
        old = self.people.get(person)
        self.people[person] = {**who_of(msg, now), "ch": t}
        self.voters[person] = self.people[person]
        return old is None or old["ch"] != t

    def votes(self) -> List[Tuple[str, int]]:
        c: Dict[str, int] = {}
        for v in self.people.values():
            c[v["ch"]] = c.get(v["ch"], 0) + 1
        return sorted(c.items(), key=lambda x: (-x[1], x[0]))

    def tick(self, now: float, platforms: Iterable[str]) -> bool:
        if self.phase != "open" or now < self.round_end:
            return False
        self.round_end = now + self.round_secs
        votes = self.votes()
        if not votes:
            return True                             # nobody voted: the round starts again
        best = [ch for ch, n in votes if n == votes[0][1]]
        ch = self._rng.choice(best)
        hit = ch in self._key
        self.played.append(ch)
        for p, v in list(self.people.items()):
            if v["ch"] == ch:
                if hit:
                    self.helpers[p] = v
                del self.people[p]
        self.last = {"ch": ch, "hit": hit, "n": votes[0][1], "i": len(self.played)}
        if not hit:
            self.wrong.append(ch)
            self.lives -= 1
        if hit and self._complete():
            self.won = True
            self.finish(now)
        elif self.lives <= 0:
            self.finish(now)
        return True

    def rewards(self) -> List[tuple]:
        return [(p, v["user"], v["platform"], 5 + (20 if self.won and p in self.helpers else 0)
                 + (30 if p == self.solver else 0)) for p, v in self.voters.items()]

    def sig(self) -> tuple:
        return self.phase, len(self.played), round(self.round_end, 2), tuple(self.votes()[:5]), len(self.people)

    def state(self, now: float) -> dict:
        done = self.phase == "done"
        return {**_base_state(self, now), "duration": self.round_secs, "hint": self.hint,
                "cells": [c if not k or k in self.played or done else None for c, k in zip(self.word, self._key)],
                "found": [bool(not k or k in self.played) for k in self._key],
                "wrong": self.wrong, "lives": self.lives, "max_lives": self.max_lives,
                "votes": self.votes()[:5], "total": len(self.people), "last": self.last,
                "won": self.won, "solver": (self.helpers.get(self.solver) or {}).get("user") if self.solver else None,
                "rtl": bool(re.search("[\u0600-\u06ff]", self.word))}


# ══════════════════════════════════════════════════════════════════════════════
# Points and predictions
# ══════════════════════════════════════════════════════════════════════════════

class Predict(_People, Game):
    """open → closing → wait (closed; the streamer plays the round) → done.  Points only: they can't be bought or
    turned into anything."""
    kind = "predict"

    def __init__(self, question: str, options: List[str], duration: float, grace: Dict[str, float], now: float, points):
        opts = [str(o).strip() for o in options if str(o or "").strip()][:4]
        if len(opts) < 2:
            raise ValueError("Two answers are needed.")
        super().__init__(duration, grace, now)
        self.question, self.options, self.points = str(question or "").strip(), opts, points
        self._norm = [norm(o) for o in opts]
        self.people: Dict[str, dict] = {}
        self.winner: Optional[int] = None
        self.gains: Dict[str, int] = {}

    @property
    def running(self) -> bool:
        return self.phase in ("open", "closing", "wait")

    def parse(self, text: str) -> Optional[Tuple[int, Optional[str]]]:
        """"yes", "yes 50", "1 all" → (answer, stake text or None)."""
        t = norm(text).lstrip("!#").strip()
        for i, o in enumerate(self._norm):
            for name in (o, str(i + 1)):
                m = re.fullmatch(re.escape(name) + r"(?: (\d{1,7}|all|همه))?", t)
                if m:
                    return i, m.group(1)
        return None

    def add(self, msg: dict, person: str, now: float) -> bool:
        got = self.parse(msg.get("text", ""))
        if got is None or not self.accepts(msg.get("platform", ""), now):
            return False
        i, amount = got
        have = self.points.get(person)
        stake = have if amount in ("all", "همه") else int(amount) if amount else DEFAULT_STAKE
        self.people[person] = {**who_of(msg, now), "opt": i, "pts": max(0, min(have, stake))}
        return True

    def finish(self, now: float) -> None:           # the time is over, but only the streamer knows the result
        self.phase = "wait"

    def settle(self, i: int, now: float) -> bool:
        if self.phase != "wait" or not 0 <= i < len(self.options):
            return False
        self.winner, self.phase, self.done_at = i, "done", now
        won = {p: v for p, v in self.people.items() if v["opt"] == i}
        lost = {p: v for p, v in self.people.items() if v["opt"] != i}
        pot, mine = sum(v["pts"] for v in lost.values()), sum(v["pts"] for v in won.values())
        for p, v in lost.items():
            self.gains[p] = -v["pts"]
        for p, v in won.items():                    # their share of the other side's points, at least half of their own
            share = pot * v["pts"] / mine if mine else 0
            self.gains[p] = max(int(share), int(math.ceil(v["pts"] / 2)), DEFAULT_STAKE if not v["pts"] else 0)
        for p, n in self.gains.items():
            self.points.add(p, self.people[p]["user"], self.people[p]["platform"], n)
        return True

    def sig(self) -> tuple:
        return self.phase, len(self.people), sum(v["pts"] * (v["opt"] + 1) for v in self.people.values())

    def state(self, now: float) -> dict:
        n, pts = [0] * len(self.options), [0] * len(self.options)
        for v in self.people.values():
            n[v["opt"]] += 1
            pts[v["opt"]] += v["pts"]
        total = sum(n)
        best = sorted(((g, p) for p, g in self.gains.items() if g > 0), reverse=True)[:3]
        return {**_base_state(self, now), "question": self.question, "total": total, "pot": sum(pts),
                "options": [{"text": o, "n": a, "pts": b, "pct": round(100 * a / total) if total else 0,
                             "win": i == self.winner} for i, (o, a, b) in enumerate(zip(self.options, n, pts))],
                "best": [{"user": self.people[p]["user"], "platform": self.people[p]["platform"], "n": g} for g, p in best]}


class Board(Game):
    """The best players, shown for a moment."""
    kind = "board"

    def __init__(self, points, grace: Dict[str, float], now: float, secs: float = 25):
        super().__init__(0, grace, now)
        self.phase, self.done_at, self.secs = "done", now, secs
        self.rows = points.top(5)

    def sig(self) -> tuple:
        return "board", self.done_at

    def state(self, now: float) -> dict:
        return {**_base_state(self, now), "rows": self.rows}
