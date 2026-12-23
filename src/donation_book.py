"""Every donation, kept on this PC: who, how much, when, and what RetChat did with it – so that one that went wrong can be
played again (donation_list.py shows them).

A donation is written down before anything is started for it, as "not played"; only when its turn really begins does that
change.  So one that was waiting when the PC crashed, or whose line was cleared, says "not played" by itself.
Fake donations are forgotten when RetChat starts the next time."""
from __future__ import annotations

import json
import sqlite3
import time
import uuid
from pathlib import Path
from typing import List, Optional

from bindings import donation_of

LOST, PLAYED, STARTED, NO_VIDEO, PAUSED, LATE, NO_FILE, NO_OBS = (
    "lost", "played", "started", "none", "paused", "late", "nofile", "noobs")
DONE = (PLAYED, STARTED)
MISSED = (LOST, PAUSED, LATE, NO_FILE, NO_OBS)          # something should have been shown for these, but wasn't
SAME = 24 * 3600                                       # a chat's older messages repeat what came in this time


class Entry:
    __slots__ = ("n", "ts", "platform", "who", "ev", "note", "state", "played", "times", "test")

    def __init__(self, row):
        self.n, self.ts, self.platform, self.who, ev, self.note, self.state, self.played, self.times, self.test = row
        try:
            self.ev = json.loads(ev)
        except ValueError:
            self.ev = {}

    def msg(self) -> dict:
        """The donation as an event again (a new one: another id, the time is now)."""
        return {"id": uuid.uuid4().hex, "event": "donate", "username": self.who, "ev": dict(self.ev), "parts": [],
                "text": self.note, "history": False, "bot": False, "platform": self.platform, "channel": "",
                "source": f"donate:{self.platform}", "proxy": "", "ts": time.time(), "reply": None, "color": None,
                "badges": [], "role": ["regular"], "avatar": None, "user_key": f"{self.platform}:{self.who.lower()}",
                "test": bool(self.test)}


class DonationBook:
    COLS = "n, ts, platform, who, ev, note, state, played, times, test"

    def __init__(self, path: Optional[Path]):
        """*path* None = only in memory (tests)."""
        self.safe = path is not None                   # False: the file can't be used, they are kept until RetChat closes
        try:
            self._open(str(path) if path else ":memory:")
        except sqlite3.DatabaseError as e:
            busy = isinstance(e, sqlite3.OperationalError)          # in use or not allowed: the file itself may be fine
            try:
                if not busy:
                    self.db.close()
                    path.replace(path.with_suffix(".broken.db"))    # unreadable: kept aside, not written over
                    self._open(str(path))
                    return
            except (OSError, sqlite3.Error):
                pass
            self.safe = False
            self._open(":memory:")

    def _open(self, where: str):
        self.db = sqlite3.connect(where, timeout=2, isolation_level=None)
        self.db.execute("PRAGMA synchronous=NORMAL")
        self.db.execute("CREATE TABLE IF NOT EXISTS donations (n INTEGER PRIMARY KEY, uid TEXT UNIQUE, ts REAL, "
                        "platform TEXT, who TEXT, ev TEXT, note TEXT, state TEXT, played TEXT DEFAULT '', "
                        "times INTEGER DEFAULT 0, test INTEGER DEFAULT 0, low TEXT DEFAULT '')")
        self.db.execute("DELETE FROM donations WHERE test=1")

    def _do(self, sql: str, args=()) -> Optional[sqlite3.Cursor]:
        try:
            return self.db.execute(sql, args)
        except sqlite3.Error:
            return None

    # ── writing ──
    def add(self, msg: dict, state: str = LOST) -> int:
        """→ its number; 0 = no donation, or one that is there already."""
        if donation_of(msg) is None:
            return 0
        ev, plat, who = dict(msg.get("ev") or {}), msg.get("platform") or "", msg.get("username") or ""
        note = str(ev.get("note") or "")
        ts = float(msg.get("ts") or time.time())
        if msg.get("history"):                         # the chat's older messages: they come again with every connection
            cur = self._do("SELECT 1 FROM donations WHERE platform=? AND who=? AND note=? AND ts>? LIMIT 1",
                           (plat, who, note, ts - SAME))
            if cur is None or cur.fetchone():
                return 0
        cur = self._do("INSERT OR IGNORE INTO donations (uid, ts, platform, who, ev, note, state, test, low) "
                       "VALUES (?,?,?,?,?,?,?,?,?)",
                       (f"{plat}:{msg.get('id') or uuid.uuid4().hex}", ts, plat, who,
                        json.dumps(ev, ensure_ascii=False, default=str), note, state, int(bool(msg.get("test"))),
                        f"{who}\n{note}".casefold()))
        return cur.lastrowid if cur is not None and cur.rowcount > 0 else 0

    def set(self, n: int, state: str, played: str = ""):
        """What happened with it; *played*: the video's title."""
        self._do("UPDATE donations SET state=?, played=?, times=times+? WHERE n=?", (state, played, int(state == PLAYED), n))

    def dump(self, most: int = 20_000) -> List[list]:
        """All of them for a backup file, the newest first (without tests)."""
        cur = self._do(f"SELECT uid, ts, platform, who, ev, note, state, played, times FROM donations WHERE test=0 ORDER BY ts DESC LIMIT {int(most)}")
        return [list(r) for r in cur] if cur is not None else []

    def merge(self, rows) -> int:
        """Put the donations of a backup file back; one that is here already stays as it is.  → how many are new."""
        n = 0
        for r in rows if isinstance(rows, list) else []:
            try:
                uid, ts, plat, who, ev, note, state, played, times = r
                if not isinstance(json.loads(ev), dict):
                    continue
                cur = self._do("INSERT OR IGNORE INTO donations (uid, ts, platform, who, ev, note, state, played, times, low) VALUES (?,?,?,?,?,?,?,?,?,?)",
                               (str(uid), float(ts), str(plat), str(who), str(ev), str(note), str(state), str(played), int(times), f"{who}\n{note}".casefold()))
            except (TypeError, ValueError):
                continue
            n += cur is not None and cur.rowcount > 0
        return n

    def remove(self, n: int):
        self._do("DELETE FROM donations WHERE n=?", (n,))

    def clear(self, done_only: bool = False):
        """All of them, or only the ones that were played."""
        if done_only:
            self._do("DELETE FROM donations WHERE state IN (?,?)", DONE)
        else:
            self._do("DELETE FROM donations")

    # ── reading ──
    @staticmethod
    def _where(find: str, states: tuple) -> tuple:
        parts, args = [], []
        if states:
            parts.append(f"state IN ({','.join('?' * len(states))})")
            args += states
        if find.strip():
            parts.append("instr(low, ?) > 0")
            args.append(find.strip().casefold())
        return (" WHERE " + " AND ".join(parts) if parts else ""), args

    def list(self, limit: int = 50, find: str = "", states: tuple = ()) -> List[Entry]:
        """The newest first.  *states*: only these (MISSED, DONE)."""
        where, args = self._where(find, states)
        cur = self._do(f"SELECT {self.COLS} FROM donations{where} ORDER BY ts DESC, n DESC LIMIT ?", (*args, limit))
        return [Entry(r) for r in cur] if cur is not None else []

    def count(self, find: str = "", states: tuple = ()) -> int:
        where, args = self._where(find, states)
        cur = self._do("SELECT COUNT(*) FROM donations" + where, args)
        return cur.fetchone()[0] if cur is not None else 0

    def get(self, n: int) -> Optional[Entry]:
        cur = self._do(f"SELECT {self.COLS} FROM donations WHERE n=?", (n,))
        row = cur.fetchone() if cur is not None else None
        return Entry(row) if row else None

    def close(self):
        self.db.close()
