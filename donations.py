"""Donation sites – Donofa, Reymit and Sibmo – as ``donate`` events in the chat.

Each site has a small parser (its answer → :class:`Donation`) and a client that runs in the ChatHub's loop:

    Donofa   the list of donations, every few seconds, and its WebSocket for instant ones.  The WebSocket can be
             connected and still say nothing (seen with a real key), so it is only trusted once it has delivered.
             Two API addresses (api.donofa.ir / api.donofa.com): when one fails the other is tried.
    Reymit   the list of the last 50 donations, every few seconds (its docs don't show the answer: the fields here
             are from a real one, December 2026).
    Sibmo    the list of the last 50 donations (API key), or – without a key – Sibmo's alert tool, which connects
             to this PC (ws://localhost:8083) and reports donations the moment they are shown.

Rules: the first answer after a start only marks what is already there as seen, so old donations never fire; every
donation counts once (its id / fingerprint is remembered, also across restarts); keys are encrypted for this Windows
user in their own file – not in the settings, their backups or an export – and never written to the log.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import math
import os
import re
import sys
import threading
import time
import uuid
from collections import Counter, deque
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional
from urllib.parse import quote, urlsplit

import aiohttp
from aiohttp import web

from connectors import UA, ConnectorError, make_tcp_connector, resolve_proxy

PROVIDERS = ("donofa", "reymit", "sibmo")
NAMES = {"donofa": "Donofa", "reymit": "Reymit", "sibmo": "Sibmo"}

# API addresses, best one first.  A site with several is asked on the next one when the first fails.
HOSTS: Dict[str, List[str]] = {
    "donofa": ["https://api.donofa.ir", "https://api.donofa.com"],
    "reymit": ["https://api.reymit.ir"],
    "sibmo": ["https://sibmo.ir"],
}
DONOFA_WS = "wss://ws.donofa.com/app/AF5Ed2JK?protocol=7&client=js&version=8.5.0"     # Pusher protocol, public app key
SIBMO_PORT = 8083                  # fixed by Sibmo's alert tool
SIBMO_ORIGINS = ("sibmo.ir",)      # pages that may report donations to this PC (the alert tool's own site)

POLL = {"donofa": 5.0, "reymit": 10.0, "sibmo": 5.0}      # seconds between two looks at the list
POLL_WHEN_LIVE = 30.0              # Donofa: how often the list is still checked once the instant connection has delivered
RETRY_MAX = 120.0
OLD_AFTER = 600                    # an unseen donation this much older than the newest known one is an old one
KEEP_SEEN = 600                    # remembered donations per site


# ══════════════════════════════════════════════════════════════════════════════
# Parsers
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class Donation:
    provider: str
    name: str = ""
    toman: Optional[int] = None     # None = only known in another currency
    other: str = ""                 # "50.00 USD" when it was given in another currency
    note: str = ""
    id: str = ""                    # the site's own id ("" = none)
    ts: Optional[float] = None      # when it was made (Unix time), None = unknown
    extra: str = ""                 # more text that tells two donations apart (an unreadable date)

    def keys(self, nth: int = 1) -> List[str]:
        """What it is remembered by (hashes: no names are stored).  *nth* tells equal ones without id and time apart."""
        out = []
        if self.id:
            out.append(f"id|{self.id}")
        if self.ts or not self.id:
            when = str(int(self.ts)) if self.ts else f"{self.extra}|#{nth}"
            note = "" if self.id else self.note      # with an id: the list and the instant message must agree
            out.append(f"fp|{self.name}|{self.toman}|{self.other}|{note}|{when}")
        return [hashlib.sha1(f"{self.provider}|{k}".encode("utf-8", "replace")).hexdigest()[:20] for k in out]


def clean_key(p: str, s: str) -> str:
    """What the streamer pasted → the key: also from a whole link or an "Authorization: Api …" line."""
    s = (s or "").strip().strip("\"'")
    m = re.search(r"/user/([^/?#\s]+)", s) if p == "reymit" else re.search(r"api_key=([^&#\s]+)", s) if p == "sibmo" else None
    if m:
        return m.group(1)
    return re.sub(r"^(?:authorization\s*:\s*|x-api-key\s*:\s*)?(?:api\s+)?", "", s, flags=re.I).strip()


class FormatError(Exception):
    """The answer isn't a donation list we can read; ``args[0]`` names the fields that were found."""


_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٫", "01234567890123456789.")


def num(v) -> Optional[float]:
    """"50,000", "۵۰٬۰۰۰", 50000.0 … → a positive number (None = not one)."""
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, str):
        v = re.sub(r"[\s,٬،]|تومان|ریال|toman|rial|irt|irr", "", v.translate(_DIGITS), flags=re.I)
    try:
        n = float(v)
    except (TypeError, ValueError):
        return None
    return n if math.isfinite(n) and 0 < n < 1e13 else None


def text(v, limit: int) -> str:
    if isinstance(v, (dict, list)) or v is None:
        return ""
    return re.sub(r"[\x00-\x1f\x7f]+", " ", str(v)).strip()[:limit]


def when(v) -> Optional[float]:
    """A date from an answer → Unix time.  Seconds, milliseconds or ISO ("Z" / offset; without one: UTC)."""
    n = num(v)
    if n is not None:
        n = n / 1000 if n > 1e11 else n
        return n if 1.2e9 < n < 5e9 else None
    if not isinstance(v, str):
        return None
    s = re.sub(r"(\.\d{6})\d+", r"\1", v.translate(_DIGITS).strip().replace("Z", "+00:00"))
    try:
        d = datetime.fromisoformat(s)
        if not 2015 < d.year < 2100:               # a Persian-calendar year
            return None
        return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()
    except (ValueError, OverflowError):
        return None


def _usd(n: Optional[float]) -> str:
    return f"{n:,.2f} USD" if n else ""


def _money(n: Optional[float], currency: str) -> str:
    """19, "USDT_BSC" → "19 USDT" (which network the coin came through doesn't matter here)."""
    cur = re.sub(r"^(usdt|usdc).*", r"\1", currency.strip(), flags=re.I).upper()
    return f"{n:,.2f}".rstrip("0").rstrip(".") + f" {cur[:12]}" if n else ""


def parse_donofa(d) -> Optional[Donation]:
    """One donation: an item of ``/api/v2/donates`` or ``donate.created`` (the same shape), or of v1's list.

    "pending" (v1: 2) is a PAID donation whose money can't be withdrawn yet – every new donation starts like that –
    and "paid" (1) one that can; only the others, such as refunded (3), don't count.  IRT is Toman, and
    ``details.irt`` is the Toman value of crypto and dollar donations (all seen in real answers, December 2026).
    The donor's phone, e-mail, IP and card that Donofa also sends are dropped here."""
    if not isinstance(d, dict):
        return None
    if str(d.get("status", "paid")).lower() not in ("paid", "pending", "1", "2") or d.get("is_blocked") in (True, 1):
        return None
    n = num(d.get("amount"))
    if n is None:
        return None
    cur = text(d.get("currency") or d.get("type") or "IRT", 12).upper()
    details = d.get("details") if isinstance(d.get("details"), dict) else {}
    irt = num(details.get("irt")) or (n if cur == "IRT" else None)
    see = d.get("visible") if isinstance(d.get("visible"), dict) else {}      # what may be shown on the stream
    show = lambda what: see.get("live", True) and see.get(what, True)
    return Donation("donofa", text(d.get("name"), 60) if show("name") else "", int(irt) if irt else None,
                    "" if cur == "IRT" else _money(n, cur),
                    text(d.get("message") or d.get("description"), 500) if show("message") else "",
                    text(d.get("id"), 80), when(d.get("created_at")))


def parse_donofa_list(body) -> List[Donation]:
    return [p for p in map(parse_donofa, _find_list(body, ("amount",))) if p]


def parse_sibmo(d) -> Optional[Donation]:
    """One item of ``recent_donations``.  Read in the docs: ``amount`` is the Toman value, also of USD donations."""
    if not isinstance(d, dict):
        return None
    toman = num(d.get("amount_toman")) or num(d.get("amount"))
    usd = num(d.get("amount_usd")) if str(d.get("currency") or "").upper() == "USD" else None
    if toman is None and usd is None:
        return None
    return Donation("sibmo", text(d.get("name"), 60), int(toman) if toman else None, _usd(usd),
                    text(d.get("description"), 500), "", when(d.get("unixtime")))


def parse_sibmo_list(body) -> List[Donation]:
    return [p for p in map(parse_sibmo, _find_list(body, ("amount", "amount_toman"))) if p]


_SIBMO_CUR = {"toman": "TOMAN", "تومان": "TOMAN", "usd": "USD", "دلار": "USD"}


def parse_sibmo_live(m) -> Optional[Donation]:
    """A message of Sibmo's alert tool.  Follows, subs, rubies and raids also arrive as "donation", but without a
    money currency (said in the docs) – those are not donations."""
    if not isinstance(m, dict) or m.get("type") != "donation" or not isinstance(m.get("data"), dict):
        return None
    d = m["data"]
    cur = _SIBMO_CUR.get(str(d.get("currency_code") or d.get("currency") or "").strip().lower())
    if cur is None:
        return None
    own = num(d.get("amount"))                       # here "amount" is in the donation's own currency
    toman = num(d.get("amount_toman")) or (own if cur == "TOMAN" else None)
    usd = (num(d.get("amount_usd")) or own) if cur == "USD" else None
    if toman is None and usd is None:
        return None
    return Donation("sibmo", text(d.get("name"), 60), int(toman) if toman else None, _usd(usd),
                    text(d.get("message"), 500), "", when(d.get("timestamp") or m.get("timestamp")))


def _find_list(body, amount_fields) -> List[dict]:
    """The donation list in an answer: the first list (up to 4 levels deep) whose items have an amount."""
    empty, fields = False, set()

    def look(x, depth):
        nonlocal empty
        if isinstance(x, list):
            rows = [i for i in x if isinstance(i, dict)]
            if rows and any(str(k).lower() in amount_fields for r in rows for k in r):
                return rows
            if not x:
                empty = True
            x = {i: v for i, v in enumerate(x[:5])}
        if isinstance(x, dict):
            fields.update(str(k) for k in x if not isinstance(k, int))
            if depth < 4:
                for v in x.values():
                    if isinstance(v, (list, dict)):
                        got = look(v, depth + 1)
                        if got:
                            return got
        return None
    rows = look(body, 0)
    if rows:
        return rows
    if empty:                                        # no donations yet
        return []
    raise FormatError(", ".join(sorted(fields))[:200])


def parse_reymit(d) -> Optional[Donation]:
    """One item of ``last-donates``.  ``toman_amount`` is the Toman value in every currency; ``amount`` is in the
    donation's own one (19 USDT …).  ``censored_*`` is filled when Reymit's word filter changed the text: show that."""
    if not isinstance(d, dict):
        return None
    toman, own = num(d.get("toman_amount")), num(d.get("amount"))
    cur = text(d.get("currency") or "Toman", 12)
    is_toman = cur.lower() == "toman"
    toman = toman or (own if is_toman else None)
    if toman is None and own is None:
        return None
    return Donation("reymit", text(d.get("censored_name") or d.get("name"), 60), int(toman) if toman else None,
                    "" if is_toman else _money(own, cur), text(d.get("censored_description") or d.get("description"), 500),
                    text(d.get("id"), 80), when(d.get("time")))


def parse_reymit_list(body) -> List[Donation]:
    if isinstance(body, dict) and body.get("ok") is False:                    # inferred: what a wrong token gets
        raise KeyRejected(text(body.get("message") or body.get("error"), 150))
    return [p for p in map(parse_reymit, _find_list(body, ("toman_amount", "amount"))) if p]


def to_msg(d: Donation, test: bool = False) -> dict:
    """A donation as the app's ``donate`` event (the same shape as ``BaseConnector.emit_event`` makes)."""
    ev = {"provider": d.provider}
    if d.toman:
        ev["toman"] = d.toman
    if d.other:
        ev["amount"] = d.other
    if d.note:
        ev["note"] = d.note
    return {"id": d.id or uuid.uuid4().hex, "event": "donate", "username": d.name, "ev": ev, "parts": [],
            "text": d.note, "history": False, "bot": False, "platform": d.provider, "channel": "",
            "source": f"donate:{d.provider}", "proxy": "", "ts": time.time(), "reply": None, "color": None,
            "badges": [], "role": ["regular"], "avatar": None, "user_key": f"{d.provider}:{d.name.lower()}",
            "test": test}


def sample(provider: str, amount: int, name: str, note: str, live: bool = False) -> Donation:
    """A fake donation that goes through the site's own parser (the "Test" button)."""
    now = int(time.time())
    if provider == "donofa":
        return parse_donofa({"id": f"test-{now}", "type": "IRT", "currency": "IRT", "amount": amount, "name": name,
                             "message": note, "phone": "+980000000000", "email": "test@example.com", "ip": "203.0.113.10",
                             "visible": {"list": True, "live": True, "name": True, "message": True},
                             "status": "pending", "details": {"irt": amount}, "is_visible": 1,
                             "created_at": datetime.now(timezone.utc).isoformat()})
    if provider == "sibmo" and live:
        return parse_sibmo_live({"type": "donation", "subType": "تومان", "timestamp": now * 1000, "data": {
            "name": name, "amount": str(amount), "currency": "تومان", "currency_code": "TOMAN", "amount_usd": None,
            "display_amount": str(amount), "amount_toman": str(amount), "message": note, "timestamp": now * 1000}})
    if provider == "sibmo":
        return parse_sibmo({"name": name, "amount": str(amount), "amount_toman": str(amount), "amount_usd": None,
                            "display_amount": str(amount), "currency": "TOMAN", "description": note, "unixtime": str(now)})
    return parse_reymit({"id": f"test-{now}", "name": name, "description": note, "time": now + 0.5, "amount": amount,
                         "currency": "Toman", "toman_amount": amount, "censored_name": "", "censored_description": ""})


# ══════════════════════════════════════════════════════════════════════════════
# The log (test versions): what RetChat and the sites say to each other
# ══════════════════════════════════════════════════════════════════════════════

_SECRET = re.compile(r"key|token|secret|passw|auth|jwt|session|cookie", re.I)
_PRIVATE = re.compile(r"phone|mobile|^tel|e?mail|^ip$|^ip_|_ip$|address|card|iban|sheba|national|lat$|lng$", re.I)
_WORDS = re.compile(r"name|user|donator|donor|sender|from|message|description|comment|text|note|msg|body|title", re.I)
_PLAIN = re.compile(r"[\w\-:.+/ ]{0,40}", re.A)
_IN_TEXT = (
    (re.compile(r"[\w.+\-]+@[\w\-]+\.[\w.]+"), "(e-mail hidden)"),
    (re.compile(r"(?<![\d.])(?:\+98|0098|0)?9\d{9}(?!\d)"), "(phone hidden)"),
    (re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])"), "(IP hidden)"),
    (re.compile(r"(?<![\d.])\d{16}(?!\d)"), "(card hidden)"),
)


def _short(s: str) -> str:
    return s if len(s) <= 2 else f"{s[:2]}… ({len(s)} letters)"


def mask(v, field: str = ""):
    """The same answer, safe to send to someone: no keys, phones, e-mails, IPs; names and messages shortened."""
    if isinstance(v, dict):
        return {str(k): mask(x, str(k)) for k, x in v.items()}
    if isinstance(v, list):
        return [mask(x, field) for x in v[:3]] + ([f"… {len(v) - 3} more"] if len(v) > 3 else [])
    if v in (None, "") or isinstance(v, bool):
        return v
    if _SECRET.search(field):
        return "(hidden)"
    if _PRIVATE.search(field):
        return "(hidden)"
    if isinstance(v, (int, float)):
        return mask_text(str(v)) if mask_text(str(v)) != str(v) else v
    s = mask_text(str(v))
    if s != str(v):
        return s
    if _WORDS.search(field) and num(s) is None:
        return _short(s)
    if s.startswith(("http://", "https://")):
        return s.split("?")[0][:120]
    return s if _PLAIN.fullmatch(s) else _short(s)


def mask_text(s: str) -> str:
    for rx, by in _IN_TEXT:
        s = rx.sub(by, s)
    return s


def veil(v, field: str = ""):
    """For the full log: everything as it came, only keys and a person's phone / e-mail / IP / card are replaced –
    by what they look like, so an unknown answer can still be understood."""
    if isinstance(v, dict):
        return {str(k): veil(x, str(k)) for k, x in v.items()}
    if isinstance(v, list):
        return [veil(x, field) for x in v]
    if v in (None, "") or isinstance(v, bool):
        return v
    kind = "key" if _SECRET.search(field) else "private" if _PRIVATE.search(field) else ""
    if kind:
        what = "a number" if isinstance(v, (int, float)) else "text"
        return f"(hidden {kind}: {what}, {len(str(v))} characters)"
    s = mask_text(str(v))
    return s if s != str(v) else v


class DonationLog:
    """The log of the Donations tab in test versions; off = nothing is kept.  Two of them:

    the short one (``lines``): what happened, one line each, answers shortened;
    the full one (``full``): every answer of the servers, whole, with its headers.
    With a *path* both are also kept in files, so they survive closing the app."""
    MAX_FILE = 2_000_000
    MAX_FULL = 20_000_000

    def __init__(self, path: Optional[Path] = None, enabled: bool = False):
        self.path, self.enabled = path, enabled
        self.lines: deque = deque(maxlen=3000)
        self.count = 0                               # grows with every line: the window looks for new ones
        self._secrets: set = set()
        self._last: Dict[str, list] = {}             # provider → [last answer, how often it came again]
        self._lock = threading.Lock()
        self.full_path = path.with_name(path.stem + "_full.txt") if path else None
        self.full_count = 0
        self._full_mem: deque = deque(maxlen=200)    # without a file
        self._full_last: Dict[tuple, list] = {}      # (who, what) → [its last answer, how often it came again]
        if enabled and path:
            try:
                old = path.read_text(encoding="utf-8").splitlines()[-1500:]
                self.lines.extend(old)
                self.count = len(old)
            except OSError:
                pass

    def hide(self, secret: str):
        if secret and len(secret) >= 4:
            self._secrets |= {secret, quote(secret, safe="")}

    def clean(self, s: str) -> str:
        for k in sorted(self._secrets, key=len, reverse=True):
            s = s.replace(k, "(KEY)")
        return s

    def add(self, who: str, what: str, data=None):
        if not self.enabled:
            return
        if data is not None:
            try:
                body = json.dumps(mask(data), ensure_ascii=False) if isinstance(data, (dict, list)) else \
                    mask_text(str(data))
            except Exception:
                body = "?"
            what += "  " + (body[:3000] + (" …" if len(body) > 3000 else ""))
        line = self.clean(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {NAMES.get(who, who):<8}  {what}").replace("\n", " ")
        with self._lock:
            self.lines.append(line)
            self.count += 1
            if self.path:
                try:
                    if self.path.exists() and self.path.stat().st_size > self.MAX_FILE:
                        self.path.write_text("\n".join(list(self.lines)[-1500:]) + "\n", encoding="utf-8")
                    else:
                        with open(self.path, "a", encoding="utf-8") as f:
                            f.write(line + "\n")
                except OSError:
                    pass

    def answer(self, who: str, what: str, body):
        """A list answer: written out when it changed, else only counted."""
        if not self.enabled:
            return
        try:
            same = json.dumps(body, sort_keys=True, default=str)
        except Exception:
            same = repr(body)
        last = self._last.get(who)
        if last and last[0] == same:
            last[1] += 1
            if last[1] % 60 == 0:
                self.add(who, f"← the same answer {last[1]} times in a row (nothing new)")
            return
        self._last[who] = [same, 0]
        self.add(who, what, body)

    def full(self, who: str, what: str, body=None, headers=None, always: bool = True):
        """One entry of the full log.  *body*: the raw text / bytes; *always* False = the same answer again is only
        counted, not written out again."""
        if not self.enabled:
            return
        raw = body.decode("utf-8", "replace") if isinstance(body, (bytes, bytearray)) else body
        head = f"══ {time.strftime('%Y-%m-%d %H:%M:%S')}  {NAMES.get(who, who)}  {what}"
        with self._lock:
            last = self._full_last.get((who, what))
            if not always and last and last[0] == raw:
                last[1] += 1
                return
            if last and last[1]:
                head = f"   (the answer before this one came {last[1]} more times, unchanged)\n" + head
            if raw is not None:
                self._full_last[(who, what)] = [raw, 0]
        out = [head]
        if headers:
            out += [f"   {k}: {v}" for k, v in veil({str(k): str(v) for k, v in headers.items()}).items()]
        if raw is not None:
            try:
                d = json.loads(raw)
                if isinstance(d, dict) and isinstance(d.get("data"), str) and d["data"][:1] in "{[":
                    d["data"] = json.loads(d["data"])          # Donofa's instant messages: JSON inside JSON
                out.append(json.dumps(veil(d), ensure_ascii=False, indent=1))
            except (ValueError, TypeError):
                out.append(mask_text(str(raw)) if raw else "(empty)")
        entry = self.clean("\n".join(out)) + "\n\n"
        with self._lock:
            self.full_count += 1
            if not self.full_path:
                self._full_mem.append(entry)
                return
            try:
                if self.full_path.exists() and self.full_path.stat().st_size > self.MAX_FULL:
                    os.replace(self.full_path, self.full_path.with_suffix(".old.txt"))
                with open(self.full_path, "a", encoding="utf-8") as f:
                    f.write(entry)
            except OSError:
                pass

    def full_text(self, tail: int = 0) -> str:
        """The full log (*tail*: only about the last so many bytes, for showing it)."""
        if not self.full_path:
            return "".join(self._full_mem)
        out = ""
        for f in ([] if tail else [self.full_path.with_suffix(".old.txt")]) + [self.full_path]:
            try:
                with open(f, "rb") as h:
                    if tail:
                        h.seek(max(0, f.stat().st_size - tail))
                    out += h.read().decode("utf-8", "replace")
            except OSError:
                pass
        return self.clean(out.replace("\r\n", "\n"))

    def clear(self):
        with self._lock:
            self.lines.clear()
            self._last.clear()
            self._full_mem.clear()
            self._full_last.clear()
            self.count += 1
            self.full_count += 1
            if self.path:
                for f in (self.path, self.full_path, self.full_path.with_suffix(".old.txt")):
                    try:
                        f.unlink(missing_ok=True)
                    except OSError:
                        pass


# ══════════════════════════════════════════════════════════════════════════════
# Keys and remembered donations: their own file, next to the settings
# ══════════════════════════════════════════════════════════════════════════════

def _dpapi(data: bytes, protect: bool) -> Optional[bytes]:
    """Windows' own encryption for the signed-in user (another user or PC can't read it)."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("n", wintypes.DWORD), ("p", ctypes.POINTER(ctypes.c_char))]
    buf = ctypes.create_string_buffer(data, len(data))
    src, out = Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), Blob()
    fn = ctypes.windll.crypt32.CryptProtectData if protect else ctypes.windll.crypt32.CryptUnprotectData
    if not fn(ctypes.byref(src), None, None, None, None, 1, ctypes.byref(out)):    # 1 = never show a window
        return None
    try:
        return ctypes.string_at(out.p, out.n)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.cast(out.p, ctypes.c_void_p))


class Store:
    """{"sites": {donofa: {on, key, mode}}, "seen": {donofa: [hashes]}} – keys encrypted."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock = threading.RLock()
        self.sites = {p: {"on": False, "key": "", "mode": "key"} for p in PROVIDERS}
        self.seen: Dict[str, deque] = {p: deque(maxlen=KEEP_SEEN) for p in PROVIDERS}
        self.lost_key = False                        # a saved key could not be read (other PC / Windows user)
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raw = {}
        if not isinstance(raw, dict):
            raw = {}
        for p in PROVIDERS:
            s = (raw.get("sites") or {}).get(p) or {}
            c = self.sites[p]
            c["on"] = bool(s.get("on"))
            c["mode"] = "tool" if p == "sibmo" and s.get("mode") == "tool" else "key"
            if s.get("key"):
                try:
                    c["key"] = (_dpapi(base64.b64decode(s["key"]), False) or b"").decode("utf-8")
                except Exception:
                    c["key"] = ""
                self.lost_key = self.lost_key or not c["key"]
            self.seen[p].extend(str(k) for k in (raw.get("seen") or {}).get(p) or [])

    def save(self) -> bool:
        """→ False when a key could not be encrypted (it is then kept only until RetChat closes) or the file not saved."""
        with self._lock:
            ok, sites = True, {}
            for p, c in self.sites.items():
                enc = _dpapi(c["key"].encode("utf-8"), True) if c["key"] else b""
                ok = ok and enc is not None
                sites[p] = {**c, "key": base64.b64encode(enc or b"").decode()}
            tmp = self.path.with_name(self.path.name + ".tmp")
            try:
                tmp.write_text(json.dumps({"sites": sites, "seen": {p: list(v) for p, v in self.seen.items()}}),
                               encoding="utf-8")
                os.replace(tmp, self.path)
            except OSError:
                return False
            return ok

    def is_new(self, p: str, keys: List[str]) -> bool:
        """Remember a donation; True when none of its keys was known."""
        with self._lock:
            new = not any(k in self.seen[p] for k in keys)
            self.seen[p].extend(k for k in keys if k not in self.seen[p])
            return new


# ══════════════════════════════════════════════════════════════════════════════
# Clients
# ══════════════════════════════════════════════════════════════════════════════

class KeyRejected(Exception):
    """``args[0]`` = the site's own words about it ("" = none)."""


class Busy(Exception):
    """429: asked too often; ``args[0]`` = seconds to wait."""


class Unreachable(Exception):
    """None of the site's addresses gave a usable answer; ``args[0]`` = [(address, why), …]."""


def _why(exc: BaseException) -> str:
    """A network error in a few words.  Never ``str(exc)``: aiohttp puts the address in it, and Reymit's has the key."""
    if isinstance(exc, asyncio.TimeoutError):
        return "timed out"
    if isinstance(exc, aiohttp.WSServerHandshakeError):
        return f"HTTP {exc.status}"
    if isinstance(exc, aiohttp.ClientConnectorDNSError) or "getaddrinfo" in str(exc):
        return "address not found (DNS)"
    if isinstance(exc, (aiohttp.ClientConnectorCertificateError, aiohttp.ClientSSLError)):
        return "secure connection failed"
    if isinstance(exc, (aiohttp.ClientConnectorError, ConnectionError)):
        return "can't connect"
    return type(exc).__name__


class SiteClient:
    """One donation site.  ``status(provider, state, text, args)``: state = connecting / live / error / stopped, *text*
    is translated (and filled with *args*) by the window."""

    def __init__(self, provider: str, cfg: dict, store: Store, emit: Callable[[dict], None],
                 status: Callable[[str, str, str, dict], None], log: DonationLog):
        self.p, self.cfg, self.store, self._emit, self._status, self.log = provider, dict(cfg), store, emit, status, log
        self.key = cfg.get("key") or ""
        self._sessions: Dict[str, aiohttp.ClientSession] = {}
        self._good: Optional[tuple] = None           # (route, address) that answered last
        self._newest: Optional[float] = None
        self._based = False                          # the first list has been marked as seen
        self._ws_up = False
        self._ws_works = False                       # it has really delivered a donation
        self._rest = ("connecting", "Connecting…", {})
        self._wake: Optional[asyncio.Event] = None

    def say(self, state: str, txt: str, **args):
        now = (state, txt, args)
        if now != getattr(self, "_said", None):
            self._said = now
            self.log.add(self.p, f"• {state}: " + txt.format(**args))
        self._status(self.p, state, txt, args)

    # ── life ──
    async def run(self):
        self._wake = asyncio.Event()
        try:
            if self.p == "sibmo" and self.cfg.get("mode") == "tool":
                await self._alert_tool()
            elif not self.key:
                self.say("error", "Enter your key first.")
            elif self.p == "donofa":
                await asyncio.gather(self._poll(), self._donofa_ws())
            else:
                await self._poll()
        except Exception as exc:
            self.say("error", "Can't reach {site} ({why}). Trying again…", site=NAMES[self.p], why=type(exc).__name__)
        finally:
            for s in self._sessions.values():
                await s.close()

    def _session(self, route: str) -> aiohttp.ClientSession:
        s = self._sessions.get(route)
        if s is None or s.closed:
            s = self._sessions[route] = aiohttp.ClientSession(
                connector=make_tcp_connector(route), headers={"User-Agent": UA, "Accept": "application/json"},
                timeout=aiohttp.ClientTimeout(total=10, sock_connect=6), cookie_jar=aiohttp.DummyCookieJar())
        return s

    @staticmethod
    def _routes() -> List[str]:
        """Direct first; then the Windows proxy when there is one (the browser may only work through it)."""
        return ["direct"] + (["system"] if resolve_proxy("system") else [])

    # ── asking for the list ──
    def _request(self) -> tuple:
        if self.p == "donofa":
            return "/api/v2/donates?page=1&per_page=20", {"Authorization": f"Api {self.key}"}
        if self.p == "sibmo":
            return "/api/?endpoint=recent_donations", {"X-API-Key": self.key}
        return f"/user/{quote(self.key, safe='')}/donates/last-donates", {}

    async def _ask(self):
        """The list, from the first address that gives one: the one that worked last, then the others."""
        path, headers = self._request()
        ways = [(r, h) for r in self._routes() for h in HOSTS[self.p]]
        if self._good in ways:
            ways.remove(self._good)
            ways.insert(0, self._good)
        failed, refused, said = {}, set(), ""
        for way in ways:
            route, host = way
            if host in refused:
                continue
            name = host.split("://")[-1]
            via = " (through the Windows proxy)" if route == "system" else ""
            if way != self._good or failed:
                self.log.add(self.p, f"→ GET {host}{path}{via}")
            t0 = time.time()
            try:
                async with self._session(route).get(host + path, headers=headers, allow_redirects=False) as r:
                    raw = await r.content.read(4_000_000)
                    code = r.status
                    self.log.full(self.p, f"← GET {host}{path}{via} → HTTP {code}", raw, r.headers, always=code != 200)
                    wait = num(r.headers.get("Retry-After"))
            except ConnectorError:
                failed[name] = "proxy not usable"
                self.log.add(self.p, f"✗ {name}{via}: proxy not usable")
                continue
            except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as exc:
                failed[name] = _why(exc)
                self.log.add(self.p, f"✗ {name}{via}: {failed[name]} after {time.time() - t0:.1f} s")
                self.log.full(self.p, f"✗ GET {host}{path}{via}: {mask_text(repr(exc))}")
                continue
            try:
                body = json.loads(raw.decode("utf-8", "replace"))
            except ValueError:
                body = None
            if code == 200 and body is not None:
                self.log.answer(self.p, f"← {name}{via} 200:", body)
                if self._good != way:
                    self.log.add(self.p, f"• using {name}{via}")
                self._good = way
                return body
            self.log.add(self.p, f"← {name}{via} HTTP {code}:",
                         body if body is not None else raw[:300].decode("utf-8", "replace"))
            if code == 429:
                raise Busy(min(RETRY_MAX, max(15.0, wait or 30.0)))
            if code in (401, 403) or (code == 404 and self.p == "reymit"):   # Reymit's key is part of the address
                refused.add(host)
                if isinstance(body, dict):           # e.g. Donofa: "this key doesn't have the permission …"
                    said = text(body.get("message") or body.get("error"), 150)
            failed[name] = f"HTTP {code}" if code != 200 else "not a list of donations"
        if refused:                                  # an address that answered "wrong key" knows better than a dead one
            raise KeyRejected(said)
        raise Unreachable(list(failed.items()))

    def _parse(self, body) -> List[Donation]:
        if self.p == "donofa":
            return parse_donofa_list(body)
        if self.p == "sibmo":
            return parse_sibmo_list(body)
        return parse_reymit_list(body)

    def _take_list(self, ds: List[Donation]):
        """The first list only marks what is there; after that, the ones not seen before are new."""
        counts: Counter = Counter()
        fresh = []
        for d in ds:
            k1 = d.keys()[-1]
            counts[k1] += 1
            if self.store.is_new(self.p, d.keys(counts[k1])):
                fresh.append(d)
        first, self._based = not self._based, True
        known = self._newest
        stamps = [d.ts for d in ds if d.ts]
        if stamps:
            self._newest = max(stamps + ([known] if known else []))
        if ds:
            last = max(ds, key=lambda d: d.ts or 0)
            self._status(self.p, "last", "", {"name": last.name, "toman": last.toman, "other": last.other})
        if fresh:
            self.store.save()
        if first:
            self.log.add(self.p, f"• {len(ds)} older donations marked as seen – they don't fire")
            return
        if len(ds) >= 10 and len(fresh) == len(ds):
            self.log.add(self.p, "• every donation in the list is unknown: the list changed, so they only get marked as seen")
            return
        fresh.sort(key=lambda d: d.ts or 0)
        for d in fresh:
            if known and d.ts and d.ts < known - OLD_AFTER:
                self.log.add(self.p, "• an unseen but old donation is skipped")
                continue
            if self._ws_up:
                self._ws_works = False
                self.log.add(self.p, "• the instant connection didn't tell us about this one, the list did")
            self._new(d)

    def _new(self, d: Donation):
        self.log.add(self.p, f"★ new donation: {_short(d.name) or '(no name)'}, {d.toman} Toman {d.other}".rstrip())
        self._status(self.p, "last", "", {"name": d.name, "toman": d.toman, "other": d.other})
        self._emit(to_msg(d))

    async def _poll(self):
        every, wait, fails = POLL[self.p], 0.0, 0
        self.say("connecting", "Connecting…")
        while True:
            if wait:
                self._wake.clear()
                try:
                    await asyncio.wait_for(self._wake.wait(), wait)     # the instant connection changed: look now
                except asyncio.TimeoutError:
                    pass
            try:
                self._take_list(self._parse(await self._ask()))
                fails = 0
                self._rest = ("live", "Connected – checked every {n} s", {"n": f"{every:g}"})
                wait = POLL_WHEN_LIVE if self._ws_up and self._ws_works else every
            except KeyRejected as exc:
                said = self.log.clean(exc.args[0]) if exc.args else ""
                self._rest = ("error", "{site} refused this key: {why}", {"site": NAMES[self.p], "why": said}) if said else \
                    ("error", "{site} doesn't accept this key. Check that you copied all of it.", {"site": NAMES[self.p]})
                wait = 300.0
            except Busy as exc:
                wait = exc.args[0]
                self._rest = ("live" if self._based else "connecting", "{site} asks to wait – next try in {n} s",
                              {"site": NAMES[self.p], "n": f"{wait:.0f}"})
            except FormatError as exc:
                self._rest = ("error", "{site} answered, but RetChat can't read its donations. Fields: {f}",
                              {"site": NAMES[self.p], "f": self.log.clean(exc.args[0]) or "–"})
                wait = 60.0
            except Unreachable as exc:
                fails += 1
                why = ", ".join(f"{h}: {w}" for h, w in exc.args[0])
                self._rest = ("error", "Can't reach {site} ({why}). Trying again…", {"site": NAMES[self.p], "why": why})
                wait = min(RETRY_MAX, every * 2 ** min(fails - 1, 5))
            except asyncio.CancelledError:
                raise
            except Exception as exc:                 # an answer we didn't think of must not end the loop
                self._rest = ("error", "Can't reach {site} ({why}). Trying again…",
                              {"site": NAMES[self.p], "why": type(exc).__name__})
                wait = 60.0
            self._tell()

    def _tell(self):
        """One state out of the two ways Donofa reaches us (the list and the instant connection)."""
        state, txt, args = self._rest
        if self._ws_up and self._ws_works and state == "live":
            self.say("live", "Connected – donations arrive instantly")
        elif self._ws_up and "Can't reach" in txt:
            self.say("live", "Connected – donations arrive instantly (the donation list can't be checked)")
        else:
            self.say(state, txt, **args)

    # ── Donofa: instant ──
    async def _donofa_ws(self):
        delay, turn = 5.0, 0
        while True:
            routes = self._routes()
            route = routes[turn % len(routes)]
            try:
                self.log.add(self.p, "→ opening the instant connection" +
                             (" (through the Windows proxy)" if route == "system" else ""))
                async with self._session(route).ws_connect(DONOFA_WS, heartbeat=30, timeout=aiohttp.ClientWSTimeout(
                        ws_close=5)) as ws:
                    self.log.full(self.p, f"← instant connection {DONOFA_WS.split('?')[0]} opened", None, ws._response.headers)
                    async for m in ws:
                        self.log.full(self.p, f"← instant message ({m.type.name})", m.data if isinstance(m.data, (str, bytes))
                                      else str(m.data))
                        if m.type != aiohttp.WSMsgType.TEXT:
                            break
                        if await self._donofa_event(ws, m.data):
                            delay = 5.0
                    why = f"closed by the server (code {ws.close_code})"
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                why, turn = _why(exc), turn + 1
                self.log.full(self.p, f"✗ instant connection: {mask_text(repr(exc))}")
            was, self._ws_up = self._ws_up, False
            self.log.add(self.p, f"✗ instant connection: {why} – again in {delay:.0f} s")
            if was:
                self._wake.set()                     # look at the list right away: nothing is missed meanwhile
            await asyncio.sleep(delay)
            delay = min(60.0, delay * 2)

    async def _donofa_event(self, ws, raw: str) -> bool:
        """→ True once the connection works."""
        try:
            m = json.loads(raw)
            name = str(m.get("event") or "").lstrip(".")
            d = m.get("data")
            if isinstance(d, str):
                d = json.loads(d) if d else {}
        except (ValueError, AttributeError):
            return False
        if name == "pusher:connection_established":
            self.log.add(self.p, "← instant connection open; → subscribing to your donations")
            await ws.send_str(json.dumps({"event": "pusher:subscribe", "data": {"channel": f"user.{self.key}"}}))
        elif name == "pusher_internal:subscription_succeeded":
            self.log.add(self.p, "← subscribed")
            self._ws_up = True
            self._wake.set()                         # catch up on what came while we were away
            return True
        elif name == "pusher:ping":
            await ws.send_str(json.dumps({"event": "pusher:pong", "data": {}}))
        elif name == "pusher:error":
            self.log.add(self.p, "← error:", d)
        elif name == "donate.created":
            self.log.add(self.p, "← donate.created:", d)
            self._ws_works = True
            don = parse_donofa(d)
            if don is None:
                self.log.add(self.p, "• not counted: not paid, blocked or without an amount")
            elif self.store.is_new(self.p, don.keys()):
                self.store.save()
                self._new(don)
            else:
                self.log.add(self.p, "• already counted")
        else:
            self.log.add(self.p, f"← {name} (not used)")
        return False

    # ── Sibmo: its alert tool connects to us ──
    async def _alert_tool(self):
        clients: set = set()

        def tell():
            if clients:
                self.say("live", "Connected – Sibmo's alert tool is sending donations")
            else:
                self.say("connecting", "Waiting for Sibmo's alert tool – keep it open in OBS on this PC")

        async def handler(request: web.Request):
            origin = request.headers.get("Origin")
            host = (urlsplit(origin).hostname or "") if origin else ""
            self.log.full(self.p, f"← a page asks for {request.method} {request.path} on port {SIBMO_PORT}", None,
                          request.headers)
            if origin and not any(host == o or host.endswith("." + o) for o in SIBMO_ORIGINS):
                self.log.add(self.p, f"✗ refused a page that isn't Sibmo's: {mask_text(host or origin)[:80]}")
                return web.Response(status=403)      # any web page could try to fake donations
            ws = web.WebSocketResponse(heartbeat=30, max_msg_size=1_000_000)
            if not ws.can_prepare(request).ok:
                return web.Response(text="RetChat waits here for Sibmo's alert tool.")
            await ws.prepare(request)
            clients.add(ws)
            self.log.add(self.p, f"← the alert tool connected ({host or 'no address given'})")
            tell()
            try:
                async for m in ws:
                    if m.type != aiohttp.WSMsgType.TEXT:
                        break
                    if self._alert_message(m.data):
                        await ws.send_str(json.dumps({"type": "ack", "status": "received"}))
            finally:
                clients.discard(ws)
                self.log.add(self.p, "← the alert tool disconnected")
                tell()
            return ws

        tries = 0
        while True:
            app = web.Application()
            app.router.add_get("/{any:.*}", handler)
            runner = web.AppRunner(app, access_log=None, shutdown_timeout=1)
            await runner.setup()
            try:
                try:
                    await web.TCPSite(runner, "127.0.0.1", SIBMO_PORT).start()
                except OSError:
                    tries += 1
                    if tries <= 3:                   # our own last connection may still be closing
                        await asyncio.sleep(0.7)
                        continue
                    self.say("error", "Port {n} is used by another program, so Sibmo's alert tool can't reach RetChat. "
                                      "Close that program.", n=SIBMO_PORT)
                    await asyncio.sleep(15)
                    continue
                try:
                    await web.TCPSite(runner, "::1", SIBMO_PORT).start()      # "localhost" can also mean this
                except OSError:
                    pass
                tell()
                await asyncio.Event().wait()
            finally:
                for ws in list(clients):
                    await ws.close()
                await runner.cleanup()

    def _alert_message(self, raw: str) -> bool:
        self.log.full(self.p, "← alert tool message", raw)
        try:
            m = json.loads(raw)
        except ValueError:
            self.log.add(self.p, "← not JSON:", raw[:200])
            return False
        self.log.add(self.p, "← alert tool:", m)
        if not isinstance(m, dict) or m.get("type") != "donation":
            return False
        d = parse_sibmo_live(m)
        if d is None:
            self.log.add(self.p, "• not counted: not a money donation")
        elif d.ts and d.ts < time.time() - 6 * 3600:
            self.store.is_new(self.p, d.keys())
            self.log.add(self.p, "• not counted: an old donation shown again")
        elif self.store.is_new(self.p, d.keys()):
            self.store.save()
            self._new(d)
        else:
            self.log.add(self.p, "• already counted")
        return True


# Everything a site's docs say can be read (GET only, nothing is changed) – for "Create full log" in test versions
READABLE = {
    "donofa": ["/api/v1/donates/last", "/api/v1/donates?page=1&per_page=15", "/api/v2/donates/last",
               "/api/v2/donates?page=1&per_page=15", "/api/v2/donates/top", "/api/v2/goals/default", "/api/v2/timer"],
    "reymit": ["", "/donates/last-donates", "/donates/top-donates", "/donates/top-donators",
               "/donates/regular-donators", "/donates/totals", "/goal", "/timer"],
    "sibmo": ["recent_donations", "user_info", "goal_info", "top_donations", "top_donators", "leaderboard"],
}


async def read_everything(p: str, cfg: dict, log: DonationLog):
    """Ask a site for everything in READABLE, on each of its addresses, and write every answer to the full log."""
    c = SiteClient(p, cfg, None, None, lambda *a: None, log)
    _path, headers = c._request()
    try:
        for host in HOSTS[p]:
            for route in c._routes():
                via = " (through the Windows proxy)" if route == "system" else ""
                reached = False
                for what in READABLE[p]:
                    path = f"/user/{quote(c.key, safe='')}{what}" if p == "reymit" else \
                        f"/api/?endpoint={what}" if p == "sibmo" else what
                    try:
                        async with c._session(route).get(host + path, headers=headers, allow_redirects=False) as r:
                            raw = await r.content.read(4_000_000)
                            log.full(p, f"← CHECK GET {host}{path}{via} → HTTP {r.status}", raw, r.headers)
                            log.add(p, f"← check {path}{via}: HTTP {r.status}, {len(raw)} bytes (see the full log)")
                            reached = True
                    except (ConnectorError, aiohttp.ClientError, asyncio.TimeoutError, OSError) as exc:
                        log.full(p, f"✗ CHECK GET {host}{path}{via}: {mask_text(repr(exc))}")
                        log.add(p, f"✗ check {path}{via}: {_why(exc)}")
                        if not reached:              # this address doesn't answer at all: no need to try the rest
                            break
                    await asyncio.sleep(0.8)         # Sibmo allows 2 questions a second
                if reached:
                    break
    finally:
        for s in c._sessions.values():
            await s.close()


class Donations:
    """Owns the sites' clients; everything here is called from the window's thread."""

    def __init__(self, loop: asyncio.AbstractEventLoop, path: Path, emit: Callable[[dict], None],
                 status: Callable[[str, str, str, dict], None], log: Optional[DonationLog] = None):
        self.loop, self._emit, self._status = loop, emit, status
        self.store = Store(path)
        self.log = log or DonationLog()
        self._runs: Dict[str, object] = {}
        self.log.add("app", "── RetChat started ──")

    def cfg(self, p: str) -> dict:
        return self.store.sites[p]

    def start(self):
        for p in PROVIDERS:
            if self.cfg(p)["on"]:
                self.restart(p)

    def set(self, p: str, **values) -> bool:
        """Change a site's settings and (re)connect it.  → False when they could not be saved for next time."""
        c = self.cfg(p)
        if all(c.get(k) == v for k, v in values.items()):
            return True
        c.update(values)
        ok = self.store.save()
        self.restart(p)
        return ok

    def restart(self, p: str):
        self.stop(p)
        c = self.cfg(p)
        self.log.hide(c["key"])
        if not c["on"]:
            self._status(p, "stopped", "Off", {})
            return

        def guard(fn):                               # a client that was stopped says nothing more
            return lambda *a: fn(*a) if self._runs.get(p) is run else None
        run = object.__new__(_Run)
        self._runs[p] = run
        client = SiteClient(p, c, self.store, guard(self._emit), guard(self._status), self.log)
        run.future = asyncio.run_coroutine_threadsafe(client.run(), self.loop)

    def stop(self, p: str):
        run = self._runs.pop(p, None)
        if run is not None:
            run.future.cancel()

    def stop_all(self):
        for p in list(self._runs):
            self.stop(p)

    def is_on(self, p: str) -> bool:
        return bool(self.cfg(p)["on"])

    def read_everything(self, done: Callable[[], None]) -> List[str]:
        """Test versions: every answer of every site with a key → the full log, then *done()* (on another thread).
        → the sites that are asked."""
        sites = [p for p in PROVIDERS if self.cfg(p)["key"] and self.cfg(p)["mode"] == "key"]
        for p in sites:
            self.log.hide(self.cfg(p)["key"])

        async def go():
            try:
                await asyncio.wait_for(asyncio.gather(*(read_everything(p, dict(self.cfg(p)), self.log) for p in sites),
                                                      return_exceptions=True), 180)
            except asyncio.TimeoutError:
                self.log.add("app", "✗ the check took too long and was stopped")
            finally:
                done()
        asyncio.run_coroutine_threadsafe(go(), self.loop)
        return sites

    def test_msg(self, p: str, amount: int, name: str, note: str) -> dict:
        c = self.cfg(p)
        self.log.add(p, f"▶ test donation of {amount:,} Toman from the app (not from the site)")
        return to_msg(sample(p, amount, name, note, c["mode"] == "tool"), test=True)


class _Run:
    future = None
