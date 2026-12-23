"""Donations take turns: what one donation starts is done before the next donation's turn begins.

Somebody paid for each of them, so none may be lost or swallowed by another one:

* two donations that block the mouse for 10 s block it for 20 s, not for 10;
* a donation whose trigger is cooling down waits for the cooldown – others may go before it meanwhile;
* they run in the order they came. Only when the streamer wants breaks (``max_block`` > 0) blocking (keys, keyboard,
  mouse) goes on for at most that many seconds in a row, then there is a break of ``rest`` seconds in which donations
  that block nothing still get their turn.

A video for a sub, a raid or a new follower (``later``, see follows.py) stands behind them: it starts only when no donation can, and a
donation that comes meanwhile is next.

Everything one donation starts begins together.  Chat words are not in this line: they act at once, as always.
No Qt and no real clock in here: the window calls :meth:`DonationLine.tick`, the tests bring their own time."""
from __future__ import annotations

import time
from typing import Callable, List, Optional

GAP = 0.4                          # seconds between two turns, so viewers see where one ends
LONGEST = 900.0                    # a turn that doesn't end by itself (a video that hangs) is over after this
BLOCKS = ("block_key", "block_keyboard", "block_mouse")


def seconds_of(b) -> float:
    """How long a trigger's action takes (media that plays "until it ends" is looked after by the window)."""
    if b.action in BLOCKS:
        return max(0.0, min(600.0, b.duration))
    if b.action == "media":
        return max(0.0, b.duration)
    if b.action == "press":
        return b.repeat * (b.hold_ms / 1000 + 0.05)
    return 0.0


class Turn:
    def __init__(self, triggers: list, who: str, test: bool, amount: str = "", text: str = "", number: int = 0):
        self.number = number                         # in the list of all donations (donation_book.py); 0 = not in it
        self.triggers, self.who, self.test, self.amount, self.text = list(triggers), who, test, amount, text
        self.began = self.until = self.came = 0.0
        self.rank, self.patience = 0, 0.0            # behind the donations: who goes first, and for how long it waits

    @property
    def block(self) -> float:
        return max((seconds_of(b) for b in self.triggers if b.action in BLOCKS), default=0.0)


class DonationLine:
    def __init__(self, start: Callable[[Turn], None], busy: Callable[[Turn], bool] = lambda t: False,
                 clock: Callable[[], float] = time.time):
        """*start(turn)* does the actions; *busy(turn)*: is something of it still going on (media)?"""
        self._start, self._busy, self._clock = start, busy, clock
        self.max_block, self.rest = 0.0, 10.0        # max_block 0 = no breaks: strictly one after the other
        self.now: Optional[Turn] = None
        self.waiting: List[Turn] = []
        self.later: List[Turn] = []                  # what nobody paid for: only while no donation can start
        self.patience = 180.0                        # … and forgotten after this many seconds
        self._free_at = 0.0
        self._row = 0.0                              # seconds blocked in a row so far …
        self._block_end = 0.0                        # … and when that ended

    def add(self, triggers: list, who: str = "", test: bool = False, amount: str = "", text: str = "", number: int = 0):
        """*amount*, *text*: what was donated and the donor's words, for the video of a gift donation; *number*: which
        one of the list of all donations."""
        if triggers:
            self.waiting.append(Turn(triggers, who, test, amount, text, number))
            self.tick()

    def add_later(self, trigger, who: str = "", amount: str = "", text: str = "", rank: int = 2, patience: float = 0.0):
        """Behind every donation, those that come after it too.  *rank*: a smaller one goes first; *patience*: seconds it
        may wait (0 = the usual)."""
        t = Turn([trigger], who, False, amount, text)
        t.came, t.rank, t.patience = self._clock(), rank, patience or self.patience
        self.later.append(t)
        self.later.sort(key=lambda x: x.rank)        # those of one rank stay in the order they came
        self.tick()

    def active(self) -> bool:
        return self.now is not None or bool(self.waiting or self.later)

    # ── whose turn is it? ──
    def _break_left(self, t: Turn) -> float:
        """Seconds until *t* may block again (0 = now)."""
        if not t.block or not self.max_block or not self._row or self._row + t.block <= self.max_block:
            return 0.0
        return max(0.0, self._block_end + self.rest - self._clock())

    def _wait(self, t: Turn) -> float:
        return max([self._break_left(t)] + [b.cooling() for b in t.triggers])

    def tick(self):
        now = self._clock()
        t = self.now
        if t is not None:
            if now < t.until or (self._busy(t) and now - t.began < LONGEST):
                return
            if t.block:
                self._block_end = t.began + t.block
            self.now, self._free_at = None, now + GAP
        self.later = [w for w in self.later if now - w.came < w.patience]
        if now < self._free_at or not (self.waiting or self.later):
            return
        if self._row and now - self._block_end >= self.rest:
            self._row = 0.0                          # the last block is long over: a new row starts
        t = next((w for w in self.waiting if self._wait(w) <= 0), None)
        if t is None and not self.later:
            return
        if t is None:
            t = self.later.pop(0)
        else:
            self.waiting.remove(t)
        self.now, t.began = t, now
        t.until = now + max(seconds_of(b) for b in t.triggers)
        self._row += t.block
        for b in t.triggers:
            b.last_fire = now                        # the cooldown runs from here, not from the donation
        self._start(t)

    def why_waiting(self) -> tuple:
        """("", 0), or ("break" / "cooldown", seconds) when nobody's turn has come although the line isn't empty."""
        if self.now is not None or not self.waiting:
            return "", 0.0
        left, t = min(((self._wait(w), i) for i, w in enumerate(self.waiting)))
        if left <= 0:
            return "", 0.0
        return ("break" if self._break_left(self.waiting[t]) >= left else "cooldown"), left

    def places(self) -> dict:
        """Number of a donation → its place in the line (0 = it is its turn now)."""
        out = {t.number: i for i, t in reversed(list(enumerate(self.waiting, 1))) if t.number}
        if self.now is not None and self.now.number:
            out[self.now.number] = 0
        return out

    # ── changes meanwhile ──
    def cancel(self, number: int) -> int:
        """This donation doesn't wait any more.  → how many turns that were."""
        n = len(self.waiting)
        self.waiting = [t for t in self.waiting if t.number != number]
        return n - len(self.waiting)

    def clear(self) -> int:
        """Forget everyone who still waits.  → how many."""
        n = len(self.waiting)
        self.waiting = []
        return n

    def drop(self, triggers=None) -> int:
        """Triggers were switched off or deleted (None = all): their waiting actions are forgotten."""
        if triggers is None:
            n, self.later = len(self.later), []
            return n + self.clear()
        gone, n = {id(b) for b in triggers}, 0
        for t in self.waiting + self.later:
            keep = [b for b in t.triggers if id(b) not in gone]
            n += len(t.triggers) - len(keep)
            t.triggers = keep
        self.waiting, self.later = [t for t in self.waiting if t.triggers], [t for t in self.later if t.triggers]
        return n

    def replace(self, old, new):
        """A trigger was edited: donations that wait for it get the new version."""
        for t in self.waiting + self.later:
            t.triggers = [new if b is old else b for b in t.triggers]
