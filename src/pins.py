"""Pinned messages: one message stands above (or below) the chat until its time is over.

The streamer pins with a right-click; a moderator answers a message with ``!pin 5m``.  The pin exists only in RetChat
(app, overlay, OBS page), never on the streaming site.  pin_view.py draws it in the app, obs_pin.py on the OBS page."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Iterable, Optional, Tuple

from PyQt6.QtGui import QColor

from games import _DIGITS, _INVISIBLE, is_mod

PIN_CMDS = ("!pin", "!پین", "!سنجاق")
UNPIN_CMDS = ("!unpin", "!آنپین", "!ان‌پین", "!برداشتن")
MAX_SECS = 24 * 3600
MAX_TEXT = 300                         # letters of a pinned message (it must not fill the whole chat)
CHOICES = (60, 300, 900, 3600, 0)      # "Pin for…" (0 = until it is unpinned)
CHOICE_NAMES = {60: "1 minute", 300: "5 minutes", 900: "15 minutes", 3600: "1 hour", 0: "Until I unpin it"}
STYLES = ("theme", "banner", "note")
_UNITS = ((3600, ("h", "hr", "hrs", "hour", "hours", "ساعت", "س")), (60, ("m", "min", "mins", "minute", "minutes", "دقیقه", "دقیقه‌ای", "د")),
          (1, ("s", "sec", "secs", "second", "seconds", "ثانیه", "ث")))
_UNIT = {_INVISIBLE.sub("", u): n for n, us in _UNITS for u in us}
_FOREVER = ("forever", "always", "همیشه")


@dataclass
class Pin:
    msg: dict
    by: str = ""                       # the moderator ("" = the streamer, in the app)
    secs: int = 0                      # 0 = until it is unpinned
    start: float = field(default_factory=time.time)

    def left(self, now: Optional[float] = None) -> Optional[float]:
        """Seconds that are left (None = no end)."""
        return max(0.0, self.start + self.secs - (time.time() if now is None else now)) if self.secs else None

    def over(self, now: Optional[float] = None) -> bool:
        return self.left(now) == 0.0

    def is_msg(self, msg: dict) -> bool:
        return bool(msg.get("id")) and (msg.get("source"), str(msg.get("id"))) == (self.msg.get("source"), str(self.msg.get("id")))


# ── the moderator's command ───────────────────────────────────────────────────
def parse_time(text: str) -> Optional[int]:
    """"5m", "1h30m", "90 s", "۵ دقیقه", "10" (minutes), "forever" (0) → seconds; None = not a time."""
    t = _INVISIBLE.sub("", str(text or "")).translate(_DIGITS).casefold().strip()
    if t in _FOREVER:
        return 0
    if re.fullmatch(r"\d{1,5}", t):
        n = int(t) * 60
    else:
        parts = re.findall(r"(\d{1,5})\s*([^\W\d_]+)", t)
        if not parts or re.sub(r"(\d{1,5})\s*([^\W\d_]+)", "", t).strip() or any(u not in _UNIT for _n, u in parts):
            return None
        n = sum(int(a) * _UNIT[u] for a, u in parts)
    return min(MAX_SECS, max(5, n)) if n > 0 else None


def _clean(words) -> list:
    return [_INVISIBLE.sub("", w).translate(_DIGITS) for w in words]


def command(msg: dict) -> Optional[Tuple[str, str, Optional[int]]]:
    """("pin", name or "", seconds or None = the usual time) / ("unpin", "", None) – or None when *msg* is something
    else.  Only live lines of moderators and the streamer count."""
    if msg.get("history") or msg.get("bot") or msg.get("event") or msg.get("system") or not is_mod(msg):
        return None
    text = _INVISIBLE.sub("", str(msg.get("text") or "")).strip()
    if not text.startswith(("!", "@")):
        return None
    if msg.get("reply"):
        text = re.sub(r"^@\S+\s+(?=!)", "", text)             # some sites start an answer with the other one's name
    word, _, rest = text.partition(" ")
    low, rest = word.casefold().translate(_DIGITS), rest.strip()
    if low in _clean(UNPIN_CMDS):
        return "unpin", "", None
    if low not in _clean(PIN_CMDS):
        return None
    if not rest:
        return "pin", "", None
    secs = parse_time(rest)
    if secs is not None:
        return "pin", "", secs
    m = re.match(r"^@(\S+)\s*(.*)$", rest)                    # "!pin @name 5m": for sites without answers (YouTube)
    if m:
        secs = parse_time(m[2]) if m[2] else None
        if secs is not None or not m[2]:
            return "pin", m[1], secs
        words = m[2].rsplit(" ", 1)                           # a name with a space in it
        secs = parse_time(words[-1])
        return "pin", f"{m[1]} {words[0] if secs is not None and len(words) > 1 else m[2]}".strip(), secs
    return "pin", "?", None                                   # "!pin something": nobody knows what it means


def _plain(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip().casefold()


def target(cmd: dict, name: str, messages: Iterable[dict]) -> Optional[dict]:
    """The message a moderator means: the one they answered, or the last one of *name* on the same channel."""
    here = [m for m in messages if m.get("source") == cmd.get("source") and can_pin(m)]
    if name:
        want = name.lstrip("@").casefold()
        return next((m for m in reversed(here) if str(m.get("username") or "").lstrip("@").casefold() == want), None)
    rep = cmd.get("reply")
    if not rep:
        return None
    if rep.get("id"):
        hit = next((m for m in reversed(here) if str(m.get("id")) == str(rep["id"])), None)
        if hit:
            return hit
    user, text = _plain(rep.get("user")).lstrip("@"), _plain(rep.get("text"))
    for m in reversed(here):                                  # sites cut long texts, and leave emotes out
        mine = _plain(m.get("text"))
        if _plain(m.get("username")).lstrip("@") == user and text and (mine == text or mine.startswith(text)):
            return m
    if not (rep.get("user") and rep.get("text")):
        return None
    return {**{k: cmd.get(k) for k in ("platform", "channel", "source", "proxy")},      # an older one RetChat never saw
            "id": str(rep.get("id") or f"pin-{cmd.get('id')}"), "username": rep["user"], "text": rep["text"],
            "parts": [{"type": "text", "text": rep["text"]}], "badges": [], "role": ["regular"], "color": None, "avatar": None,
            "user_key": f"{cmd.get('platform')}:{str(rep['user']).lower()}", "reply": None, "ts": time.time()}


def can_pin(msg: dict) -> bool:
    return not (msg.get("system") or msg.get("event") or msg.get("type")) and bool(msg.get("username"))


# ── what is shown ─────────────────────────────────────────────────────────────
def shown(msg: dict) -> dict:
    """The message as it stands in the pin: without trigger glow, and not longer than MAX_TEXT."""
    out = {k: v for k, v in msg.items() if not k.startswith("_trigger")}
    parts, room = [], MAX_TEXT
    for p in msg.get("parts") or [{"type": "text", "text": msg.get("text", "")}]:
        if room <= 0:
            break
        if p.get("type") == "text":
            t = re.sub(r"!(?=\w)", "!\u2060", str(p.get("text") or ""))      # "!join" stays on one line
            parts.append({**p, "text": t if len(t) <= room else t[:room].rstrip() + "…"})
            room -= len(t)
        else:
            parts.append(p)
            room -= 3
    out["parts"] = parts
    out["history"] = False
    return out


def clock(secs: float) -> str:
    n = int(secs + 0.999)
    return f"{n // 3600}:{n % 3600 // 60:02d}:{n % 60:02d}" if n >= 3600 else f"{n // 60}:{n % 60:02d}"


def _mix(a: QColor, b: QColor, k: float) -> QColor:
    return QColor(*(round(x + (y - x) * k) for x, y in zip(a.getRgb()[:3], b.getRgb()[:3])))


def _lum(c: QColor) -> float:
    return 0.299 * c.redF() + 0.587 * c.greenF() + 0.114 * c.blueF()


def style_of(st) -> str:
    """A compact chat has no message boxes: "In the theme's box" becomes the banner there."""
    s = st.pin_style if st.pin_style in STYLES else "theme"
    return "banner" if s == "theme" and st.layout == "compact" else s


def colours(st) -> dict:
    """The pin's colours, the same for the app and the OBS page: accent (the theme's strongest colour or the user's
    own), ink (words on the accent), the banner's and the note's."""
    own = QColor(st.pin_color)
    ac = own if st.pin_own_color and own.isValid() else max(
        (QColor(c) for c in (st.color_user, st.border_color, st.name_bg)),
        key=lambda c: c.hsvSaturationF() * c.valueF() + 0.15 * c.valueF())
    dark = QColor("#201828")
    paper = _mix(QColor("#fff8e6"), ac, 0.16)
    bg = QColor(st.name_bg)
    out = {"accent": ac, "ink": QColor("#14101c") if _lum(ac) > 0.5 else QColor("#ffffff"),
           "bg1": _mix(bg, ac, 0.28), "bg2": bg, "text": QColor(st.color_text),
           "label": ac if abs(_lum(ac) - _lum(bg)) > 0.28 else QColor(st.color_text),
           "paper": paper, "paper2": _mix(paper, ac, 0.12), "fold": _mix(paper, ac, 0.45),
           "pen": QColor("#2a2230"), "penname": _mix(ac, dark, 0.45 if _lum(ac) < 0.6 else 0.62)}
    return {k: c.name() for k, c in out.items()}
