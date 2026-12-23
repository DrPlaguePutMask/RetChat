"""The donor's name, the amount and their text on top of a gift donation's picture / GIF / video (gifts.py).

Where and when the words show comes from a small data file next to the media, if there is one:

    my-video.webm
    my-video.names.json      {"names_version": 1, "size": [1920, 1080], "beat": …, "styles": …, "lines": [ … ]}

Every line has a text (``{name}``, ``{amount}``, ``{message}`` or words, also per language), a place on the ``size`` canvas (the
canvas covers the video), the moment it comes and goes in the video's own time, and how it comes in (slam / grow / fade / none).
Without such a file the words stand at the lower edge of the picture for as long as it shows.

The file is data from outside: everything in it is checked and limited here (:func:`load`), and no font or other file it
names is opened – the words are always written in RetChat's own fonts: bold (font/names.ttf), or the one a style picks by
name with ``"lettering"`` (:data:`LETTERINGS`).  Names are other people's
text: they are cleaned and shortened (:func:`clean`) and only ever drawn, never read as HTML.

:func:`build` makes one plain dict with the finished words.  The window (:class:`NamePainter`) and the OBS page
(obs_names.py) draw it the same way."""

from __future__ import annotations

import json
import math
import os
import re
import sys
import time
import unicodedata
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (QColor, QFont, QFontDatabase, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath,
                         QPainterPathStroker, QTransform)

import i18n
import sausage
from i18n import T

SUFFIX = ".names.json"
MAX_FILE = 100_000                  # bytes
MAX_LINES, MAX_STYLES = 40, 24
ENTERS = ("slam", "grow", "fade")
MAX_NAME, MAX_AMOUNT, MAX_WORDS, MAX_MESSAGE = 32, 40, 80, 120
ROW = 38                            # the donor's text: letters per row (up to 3 rows)
AUTO_IN = 0.35                      # without a file: the words come this long after the picture

DEFAULT_STYLES = {
    "name": {"fill": [[0, "#ffffff"], [0.48, "#f4f1fb"], [0.54, "#cfc8e0"], [1, "#ffffff"]],
             "outline": "#3a2a66", "outline2": "#0d0818", "glow": "rgba(0,0,0,0.6)"},
    "amount": {"fill": [[0, "#fff6c4"], [0.45, "#ffd23c"], [0.52, "#f79a10"], [1, "#ffdf6b"]],
               "outline": "#6a2c00", "outline2": "#0d0818", "glow": "rgba(0,0,0,0.6)"},
}
# the letterings a style can ask for, by RetChat's own names (never a font name or file from outside).  up, down: how far the
# letters may reach over and under their line, compared with the size – calligraphy climbs high, so tall words get smaller;
# edge: how thick the edges are, compared with the bold letters
LETTERINGS = {"calligraphy": {"file": "calligraphy.ttf", "up": 1.3, "down": 0.5, "edge": 0.5},
              "sausage": {"file": "sausage.ttf", "up": 1.15, "down": 0.55, "edge": 0.42}}     # drawn by sausage.py
SIZES = {"name": 1.0, "amount": 0.8, "message": 0.5}      # without a file: compared with the name

_RTL = re.compile("[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufeff]")
_HEX = re.compile(r"#[0-9a-fA-F]{6}\Z")
_RGBA = re.compile(r"rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*(?:,\s*(\d?(?:\.\d+)?)\s*)?\)\Z")


# ── words ─────────────────────────────────────────────────────────────────────
def clean(text, limit: int = MAX_NAME) -> str:
    """One short line of plain text: no line breaks, control or direction characters, no towers of accents."""
    out, marks = [], 0
    for ch in unicodedata.normalize("NFC", str(text or ""))[:limit * 8]:
        cat = unicodedata.category(ch)
        if ch.isspace():
            ch = " "
        elif cat[0] == "C" and ch not in "\u200c\u200d":       # keeps the half-space of Persian and joined emojis
            continue
        marks = marks + 1 if cat in ("Mn", "Me") else 0
        if marks <= 2:
            out.append(ch)
    s = " ".join("".join(out).split())
    return s if len(s) <= limit else s[:limit - 1].rstrip() + "…"


def is_rtl(text: str) -> bool:
    return bool(_RTL.search(text))


def amount_of(msg: dict) -> str:
    """What a donation was worth, short: "50,000 Toman", "19 USDT", "30 rubies" ("" = the site didn't say)."""
    ev = msg.get("ev") or {}
    if ev.get("amount"):
        return clean(ev["amount"], MAX_AMOUNT)
    for key, unit in (("toman", "{n} Toman"), ("rubies", "{n} rubies"), ("kicks", "{n} Kicks"), ("bits", "{n} bits")):
        if ev.get(key):
            return clean(T(unit).format(n=f"{int(ev[key]):,}"), MAX_AMOUNT)
    return clean(ev.get("gift"), MAX_AMOUNT)


def example(donate_from: str = "toman", least: int = 0) -> Tuple[str, str]:
    """A made-up donor for the Test button: at least what the trigger asks for."""
    key, n = {"ruby": ("rubies", 30), "kicks": ("kicks", 100), "bits": ("bits", 100),
              "superchat": ("amount", 0)}.get(donate_from, ("toman", 50_000))
    return T("Ali"), amount_of({"ev": {key: max(n, least) or "$5.00"}})


# ── the file ──────────────────────────────────────────────────────────────────
class BadFile(ValueError):
    pass


def _num(v, lo: float, hi: float, default: Optional[float] = None) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        if default is None:
            raise BadFile("a number is missing")
        return default
    return max(lo, min(hi, float(v)))


def _color(v, default: str) -> str:
    if isinstance(v, str):
        if _HEX.match(v):
            return v.lower()
        m = _RGBA.match(v)
        if m:
            r, g, b = (min(255, int(x)) for x in m.group(1, 2, 3))
            a = min(1.0, float(m.group(4))) if m.group(4) not in (None, "", ".") else 1.0
            return f"rgba({r},{g},{b},{a:g})"
    return default


def _style(d, base: dict) -> dict:
    d = d if isinstance(d, dict) else {}
    fill = []
    for stop in (d.get("fill") if isinstance(d.get("fill"), list) else [])[:6]:
        if isinstance(stop, list) and len(stop) == 2:
            fill.append([_num(stop[0], 0, 1, 0), _color(stop[1], "#ffffff")])
    out = {"fill": sorted(fill, key=lambda s: s[0]) or base["fill"],
           **{k: _color(d.get(k), base[k]) for k in ("outline", "outline2", "glow")}}
    if isinstance(d.get("lettering"), str) and d["lettering"] in LETTERINGS:         # anything else: the bold letters
        out["lettering"] = d["lettering"]
        if d["lettering"] == "sausage" and d.get("move") == "jelly":                 # else they stand still
            out["move"] = "jelly"
    return out


def _dict(v) -> dict:
    return v if isinstance(v, dict) else {}


def check(raw) -> dict:
    """The file's data, checked and limited.  Raises BadFile when it can't be used."""
    if not isinstance(raw, dict) or raw.get("names_version") != 1:
        raise BadFile("names_version must be 1")
    size = raw.get("size")
    if not isinstance(size, list) or len(size) != 2:
        raise BadFile("size must be [width, height]")
    w, h = (_num(v, 100, 8000) for v in size)
    styles = {k: _style(None, v) for k, v in DEFAULT_STYLES.items()}
    for k, v in list(_dict(raw.get("styles")).items())[:MAX_STYLES]:
        styles[str(k)[:30]] = _style(v, DEFAULT_STYLES.get(k, DEFAULT_STYLES["name"]))
    beat = _dict(raw.get("beat"))
    lines = []
    for L in (raw.get("lines") if isinstance(raw.get("lines"), list) else [])[:MAX_LINES]:
        if not isinstance(L, dict):
            continue
        text = L.get("text")
        if isinstance(text, dict):
            text = {k: str(v)[:MAX_WORDS] for k, v in text.items() if k in ("en", "fa") and isinstance(v, str)}
        elif isinstance(text, str):
            text = {"en": text[:MAX_WORDS]}
        else:
            text = {}
        if not text:
            raise BadFile("a line has no text")
        enter = _dict(L.get("enter"))
        lines.append({"text": text, "x": _num(L.get("x"), -w, 2 * w), "y": _num(L.get("y"), -h, 2 * h),
                      "size": _num(L.get("size"), 8, h), "max_width": _num(L.get("max_width"), 20, 2 * w, w * 0.9),
                      "style": L.get("style") if isinstance(L.get("style"), str) and L["style"] in styles else "name",
                      "start": _num(L.get("start"), 0, 36000, 0), "end": _num(L.get("end"), 0, 36000, 36000),
                      "enter": enter.get("type") if enter.get("type") in ENTERS else "none",
                      "from": _num(enter.get("from"), 0, 6, 1), "secs": _num(enter.get("secs"), 0.01, 5, 0.15),
                      "fade_out": _num(L.get("fade_out"), 0, 10, 0), "pulse": _num(L.get("pulse"), 0, 0.5, 0)})
    if not lines:
        raise BadFile("there are no lines")
    return {"size": [w, h], "styles": styles, "lines": lines,
            "beat": {"first": _num(beat.get("first"), 0, 3600, 0), "every": _num(beat.get("every"), 0.1, 60, 1),
                     "decay": _num(beat.get("decay"), 0.01, 10, 0.1)}}


def raw_of(data: dict) -> dict:
    """Checked data → what a names file holds (so a design can be kept in the settings and written to a file)."""
    lines = []
    for L in data["lines"]:
        d = {k: L[k] for k in ("text", "x", "y", "size", "max_width", "style", "start", "end", "fade_out", "pulse")}
        d["enter"] = {"type": L["enter"], "from": L["from"], "secs": L["secs"]}
        lines.append(d)
    return {"names_version": 1, "size": list(data["size"]), "beat": dict(data["beat"]), "styles": data["styles"], "lines": lines}


def rows_of(text: str) -> List[str]:
    """The donor's text in up to three rows of about the same length."""
    words = [w[i:i + ROW] for w in text.split() for i in range(0, len(w), ROW)]      # a very long word is cut
    for n in (1, 2, 3):
        goal, rows = max(len(text) / n * 1.12, 8), [""]
        for w in words:
            if rows[-1] and len(rows[-1]) + 1 + len(w) > goal and len(rows) < n:
                rows.append("")
            rows[-1] = (rows[-1] + " " + w).strip()
        if max(map(len, rows)) <= ROW * 1.15:
            break
    return rows


def _width(rows: List[str], lettering: str = "") -> float:
    """The widest row's width when the letters are 1 pixel big."""
    f = font(lettering)
    return max(QFontMetricsF(f).horizontalAdvance(r) for r in rows) / 200


def _fit(rows: List[str], lettering: str) -> float:
    """How much smaller words must be to stay within their lettering's "up" and "down" (1 = they do).  Smaller words are
    drawn around a point a third of their size above the line, see _draw_line."""
    if lettering not in LETTERINGS:
        return 1.0
    face, k = LETTERINGS[lettering], 1.0
    for r in rows:
        b = text_path(r, 1, is_rtl(r), lettering).boundingRect()
        k = min(k, (face["up"] - 0.33) / max(-b.top() - 0.33, 0.01), (face["down"] + 0.33) / max(b.bottom() + 0.33, 0.01))
    return k


def _message(L: dict, rows: List[str], lettering: str = "") -> List[dict]:
    """A ``{message}`` line as rows of one size, around the place of the line."""
    fit, high = _fit(rows, lettering), 1.2
    if lettering in LETTERINGS:                                   # the rows of tall letters need more room
        boxes = [text_path(r, 1, is_rtl(r), lettering).boundingRect() for r in rows]
        high = max(1.2, (max(b.bottom() for b in boxes) - min(b.top() for b in boxes)) * fit)
    size = min(L["size"], L["max_width"] / max(_width(rows, lettering) * fit, 0.01))
    return [{**L, "text": r, "rtl": is_rtl(r), "size": size, "fit": fit, "y": L["y"] + (i - (len(rows) - 1) / 2) * size * high}
            for i, r in enumerate(rows)]


def _message_places(data: dict) -> List[dict]:
    """A file that has no ``{message}``: the text stands at the top while the name stands at the bottom (else always)."""
    w, h = data["size"]
    at = {(L["start"], L["end"]) for L in data["lines"]
          if "{name}" in "".join(L["text"].values()) and L["y"] >= h * 0.75 and L["end"] - L["start"] >= 3}
    return [{"text": {"en": "{message}"}, "x": w / 2, "y": h * 0.14, "size": h * 0.07, "max_width": w * 0.62,
             "style": "message" if "message" in data["styles"] else "name", "start": a, "end": b, "enter": "grow", "from": 0.3,
             "secs": 0.14, "fade_out": 0.2, "pulse": 0} for a, b in sorted(at) or [(AUTO_IN, 36000.0)]]


def file_for(media: str) -> str:
    return os.path.splitext(media)[0] + SUFFIX


def load(media: str) -> Optional[dict]:
    """The checked data of the file next to *media*; None = there is none.  Raises BadFile."""
    path = Path(file_for(media))
    if not path.is_file():
        return None
    try:
        if path.stat().st_size > MAX_FILE:
            raise BadFile("the file is too big")
        return check(json.loads(path.read_text(encoding="utf-8-sig")))
    except (OSError, ValueError, RecursionError) as exc:          # BadFile and JSON errors are ValueErrors
        raise BadFile(str(exc)) from exc


def build(media: str, name: str = "", amount: str = "", message: str = "",
          words: Optional[dict] = None) -> Tuple[Optional[dict], str]:
    """(what to draw over *media* or None, what is wrong with its file or "").

    What is "" (not wanted or unknown) is left out, with the lines that show it.  *words*: a design of the streamer's
    own (as in a names file) instead of the file next to *media*.  "n" in a finished line = its number in the design."""
    name, amount, message, wrong = clean(name), clean(amount, MAX_AMOUNT), clean(message, MAX_MESSAGE), ""
    if not (name or amount or message):
        return None, ""
    rows = rows_of(message) if message else []
    try:
        data = check(words) if words else load(media)
    except BadFile as exc:
        data, wrong = None, str(exc)
    if data is None:                                              # no file: at the lower edge, see auto_place()
        lines = [{"text": t, "style": "amount" if s == "amount" else "name", "k": SIZES[s], "start": AUTO_IN + i * 0.12,
                  "wide": _width(rows) if s == "message" else 0, "end": 36000, "enter": "grow", "from": 0.3,
                  "secs": 0.18, "fade_out": 0, "pulse": 0, "rtl": is_rtl(t)}
                 for i, (s, t) in enumerate([("name", name), ("amount", amount)] + [("message", r) for r in rows]) if t]
        return {"auto": True, "styles": DEFAULT_STYLES, "lines": lines, "beat": {"first": 0, "every": 1, "decay": 0.1}}, wrong
    out, lines = [], [{**L, "n": n} for n, L in enumerate(data["lines"])]
    if rows and not any("{message}" in t for L in lines for t in L["text"].values()):
        lines += [{**L, "n": -1} for L in _message_places(data)]
    for L in lines:
        text = L["text"].get(i18n.LANG) or L["text"].get("en") or next(iter(L["text"].values()))
        lettering = data["styles"][L["style"]].get("lettering", "")
        if ("{name}" in text and not name) or ("{amount}" in text and not amount) or ("{message}" in text and not rows):
            continue
        if "{message}" in text:                                   # always on its own
            out += _message(L, rows, lettering)
            continue
        # one pass, so a donor called "{amount}" stays that
        text = clean(re.sub(r"\{(name|amount)\}", lambda m: name if m.group(1) == "name" else amount, text), 160)
        if text:
            out.append({**L, "text": text, "rtl": is_rtl(text), "fit": _fit([text], lettering)})
    for L in out:
        if data["styles"][L["style"]].get("lettering") == "sausage":
            L["sausage"] = sausage.words(("\u200f" + L["text"]) if L["rtl"] else L["text"], font("sausage"), font_file("sausage").parent, L["rtl"])
            if L["sausage"] and data["styles"][L["style"]].get("move"):
                L["sausage"]["move"] = True
    return ({**data, "auto": False, "lines": out} if out else None), wrong


# ── how it moves (the same in obs_names.py) ───────────────────────────────────
def scale_at(L: dict, t: float, beat: dict) -> float:
    u = (t - L["start"]) / L["secs"]
    k, a = 1.0, L["from"]
    if L["enter"] == "grow":
        k = a + (1 - a) * max(0.0, min(1.0, u))
    elif L["enter"] == "slam":
        k = (a + (1 - a) * max(0.0, u) ** 1.6 if u < 1
             else 1 + 0.07 * math.exp(-(u - 1) * 0.9) * math.sin((u - 1) * 2.4))
    if L["pulse"] and t >= beat["first"]:
        k *= 1 + L["pulse"] * math.exp(-((t - beat["first"]) % beat["every"]) / beat["decay"])
    return k


def alpha_at(L: dict, t: float) -> float:
    a = min(1.0, max(0.0, (t - L["start"]) / L["secs"])) if L["enter"] == "fade" else 1.0
    return a * max(0.0, min(1.0, (L["end"] - t) / L["fade_out"])) if L["fade_out"] else a


def auto_place(lines: List[dict], r: Tuple[float, float, float, float], W: float, H: float) -> List[dict]:
    """Sizes and places (pixels) without a file, for a picture at *r* (x, y, w, h) on a W×H screen: on its lower edge;
    a small picture gets the words under it, or above it when there is no room."""
    x, y, w, h = r
    size, most = max(H * 0.034, min(H * 0.085, h * 0.12)), max(w * 0.94, W * 0.3)
    sizes = [min(size * L["k"], most / L["wide"]) if L["wide"] else size * L["k"] for L in lines]
    tall = sum(s * 1.15 for s in sizes)
    if h >= size * 4.5 and tall <= h * 0.6:
        top = y + h - tall - size * 0.25
    elif y + h + tall + size * 0.2 <= H:
        top = y + h + size * 0.1
    else:
        top = max(0.0, y - tall - size * 0.1)
    out = []
    for L, s in zip(lines, sizes):
        top += s * 1.15
        out.append({**L, "x": x + w / 2, "y": top - s * 0.25, "size": s, "max_width": most})
    return out


# ── drawing in the window ─────────────────────────────────────────────────────
_families: Dict[str, str] = {}


def font_file(lettering: str = "") -> Path:
    base = Path(getattr(sys, "_MEIPASS", "") or Path(__file__).resolve().parent)
    return base / "font" / (LETTERINGS[lettering]["file"] if lettering in LETTERINGS else "names.ttf")


def family(lettering: str = "") -> str:
    if lettering not in _families:
        i = QFontDatabase.addApplicationFont(str(font_file(lettering)))
        got = QFontDatabase.applicationFontFamilies(i) if i >= 0 else []
        _families[lettering] = got[0] if got else family() if lettering else "Segoe UI Black"
    return _families[lettering]


def font(lettering: str = "") -> QFont:
    """200 pixels big: widths are exact at any size, the letters are scaled afterwards."""
    f = QFont(family(lettering))
    if lettering:
        f.setFamilies([family(lettering), family()])              # letters it doesn't have: bold
    f.setPixelSize(200)
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return f


def qcolor(s: str) -> QColor:
    m = _RGBA.match(s)
    if m:
        c = QColor(*(int(x) for x in m.group(1, 2, 3)))
        c.setAlphaF(float(m.group(4) or 1))
        return c
    return QColor(s)


def text_path(text: str, px: float, rtl: bool, lettering: str = "") -> QPainterPath:
    f = font(lettering)
    p = QPainterPath()
    p.addText(QPointF(0, 0), f, ("\u200f" + text) if rtl else text)
    w = QFontMetricsF(f).horizontalAdvance(text)
    p = QTransform().scale(px / 200, px / 200).translate(-w / 2, 0).map(p)
    p.setFillRule(Qt.FillRule.WindingFill)                        # parts of a letter overlap: no holes where they do
    return p


class NamePainter:
    """Draws one :func:`build` dict over a picture.  Each line is drawn once into a picture of its own."""

    def __init__(self, data: dict, cache: Optional[dict] = None):
        """*cache*: finished pictures to use again (the donate maker makes a new painter after every change)."""
        self.data, self._cache = data, cache
        self._lines: Optional[List[dict]] = None
        self._key: Optional[tuple] = None
        self._pics: Dict[int, Tuple[QImage, float, float, float]] = {}
        self._soft: Dict[int, tuple] = {}                         # sausages: (glow, its left and top, the letters to bend)
        self._made = 0.0

    def _place(self, r: QRectF, screen: QRectF):
        key = (r.x(), r.y(), r.width(), r.height(), screen.width(), screen.height())
        if key == self._key:
            return
        self._key, self._pics, self._soft = key, {}, {}
        if self.data["auto"]:
            self._lines = auto_place(self.data["lines"], key[:4], key[4], key[5])
            return
        cw, ch = self.data["size"]
        s = min(r.width() / cw, r.height() / ch)                  # the canvas lies centred over the video
        ox, oy = r.x() + (r.width() - cw * s) / 2, r.y() + (r.height() - ch * s) / 2
        self._lines = [{**L, "x": ox + L["x"] * s, "y": oy + L["y"] * s, "size": L["size"] * s,
                        "max_width": L["max_width"] * s} for L in self.data["lines"]]

    def _pic(self, i: int) -> Tuple[QImage, float, float, float]:
        """(picture, its left and top from the words' centre, half the words' width)"""
        if i not in self._pics:
            L = self._lines[i]
            st = self.data["styles"][L["style"]]
            key = (L["text"], round(L["size"], 1), round(L["max_width"]), L["rtl"], L.get("fit"), repr(st)) if self._cache is not None else None
            if key is None or key not in self._cache:
                pic = _draw_line(L, st)
                if key is None:
                    self._pics[i] = pic
                    return pic
                if len(self._cache) > 200:
                    self._cache.clear()
                self._cache[key] = pic
            self._pics[i] = self._cache[key]
        return self._pics[i]

    def _bent(self, i: int) -> tuple:
        """Like :meth:`_pic`, for a line of sausages that moves."""
        if i not in self._soft:
            L = self._lines[i]
            st = self.data["styles"][L["style"]]
            key = ("soft", L["text"], round(L["size"], 1), round(L["max_width"]), L["rtl"], L.get("fit"), repr(st))
            got = self._cache.get(key) if self._cache is not None else None
            if got is None:
                got = _draw_soft(L, st)
                if self._cache is not None:
                    self._cache[key] = got
            self._soft[i] = got
        return self._soft[i]

    def prepare(self, r: QRectF, screen: QRectF) -> bool:
        """Make the next missing picture before it is needed, with pauses so a video keeps running smoothly (each takes
        about 20 ms); False = all are ready."""
        self._place(r, screen)
        todo = [i for i in range(len(self._lines)) if i not in self._pics and i not in self._soft]
        if todo and time.monotonic() - self._made >= 0.08:
            i = min(todo, key=lambda i: self._lines[i]["start"])
            self._bent(i) if sausage.moves(self._lines[i].get("sausage")) else self._pic(i)
            self._made = time.monotonic()
        return bool(todo)

    def boxes(self, r: QRectF, screen: QRectF, t: float) -> List[Tuple[int, QRectF]]:
        """(number in the design, where it stands) of every line that shows at *t* – for picking them with the mouse."""
        self._place(r, screen)
        out = []
        for i, L in enumerate(self._lines):
            if L["start"] <= t < L["end"]:
                img, dx, dy, _half = self._pic(i)
                pad = L["size"] * 0.4                             # the outline and glow around the letters
                box = QRectF(L["x"] + dx, L["y"] - L["size"] * 0.33 + dy, img.width(), img.height())
                out.append((L.get("n", -1), box.adjusted(pad, pad, -pad, -pad)))
        return out

    def paint(self, p: QPainter, r: QRectF, screen: QRectF, t: float, alpha: float = 1.0):
        self._place(r, screen)
        for i, L in enumerate(self._lines):
            if not L["start"] <= t < L["end"]:
                continue
            a = alpha_at(L, t) * alpha
            if a <= 0:
                continue
            soft = self._bent(i) if sausage.moves(L.get("sausage")) else None
            img, dx, dy, half = soft[:4] if soft else self._pic(i)
            x = L["x"]
            if self.data["auto"]:                                 # a picture in a corner: the words stay on the screen
                pad = half + L["size"] * 0.2
                x = max(pad, min(screen.width() - pad, x)) if 2 * pad < screen.width() else screen.width() / 2
            k = scale_at(L, t, self.data["beat"])
            p.save()
            p.setOpacity(a)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.translate(x, L["y"] - L["size"] * 0.33)
            p.scale(k, k)
            p.drawImage(QPointF(dx, dy), img)
            if soft:
                p.translate(0, soft[4].size * 0.33)
                soft[4].paint(p, t - L["start"] - (L["secs"] if L["enter"] in ("slam", "grow") else 0))
            p.restore()


def _draw_soft(L: dict, st: dict) -> tuple:
    """A line of sausages that moves: only its glow stands still."""
    img, dx, dy, half = _draw_line(L, st, only_glow=True)
    box, e = L["sausage"]["box"], LETTERINGS["sausage"]["edge"]
    size = half * 2000 / max(-2 * box[0], 2 * box[2], 1000 / L["size"])                    # after it was made to fit
    return img, dx, dy, half, sausage.Soft(L["sausage"], size, [(e * 0.115, e * 0.03, qcolor(st["outline2"])),
                                                                (e * 0.06, e * 0.045, qcolor(st["outline"]))])


def _draw_line(L: dict, st: dict, only_glow: bool = False) -> Tuple[QImage, float, float, float]:
    z, lettering = L["size"], st.get("lettering", "")
    edge = z * LETTERINGS[lettering]["edge"] if lettering in LETTERINGS else z
    saus = L.get("sausage")
    if saus:
        a, b, c, d = (v * z / 1000 for v in saus["box"])
        br = QRectF(a, b, c - a, d - b)
    else:
        path = text_path(L["text"], z, L["rtl"], lettering)
        br = path.boundingRect()
    wide = 2 * max(-br.left(), br.right(), 1.0)
    f = min(1.0, L["max_width"] / wide, L.get("fit", 1.0))
    pad = z * 0.62                                                # outline + glow
    left, top = br.left() - pad, br.top() - pad
    w, h = math.ceil((br.width() + 2 * pad) * f) + 2, math.ceil((br.height() + 2 * pad) * f) + 2
    img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)

    def stroke(width: float) -> QPainterPath:
        if saus:
            return QTransform().scale(z / 1000, z / 1000).map(sausage.outside(saus, width / 2 * 1000 / z))
        s = QPainterPathStroker()
        s.setWidth(width)
        s.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        s.setCapStyle(Qt.PenCapStyle.RoundCap)
        return s.createStroke(path).united(path) if len(L["text"]) < 3 else s.createStroke(path)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    dark, line = stroke(edge * 0.23), stroke(edge * 0.12)
    _glow(p, dark.translated(-left, -top + edge * 0.03), w, h, f, z * 0.19, qcolor(st["glow"]))
    if only_glow:
        p.end()
        return img, left * f, (top + z * 0.33) * f, wide * f / 2
    p.scale(f, f)
    p.translate(-left, -top)
    p.fillPath(dark.translated(0, edge * 0.03), qcolor(st["outline2"]))
    p.fillPath(line.translated(0, edge * 0.045), qcolor(st["outline"]))
    g = QLinearGradient(0, -z * 0.78, 0, z * 0.16)
    for at, c in st["fill"]:
        g.setColorAt(at, qcolor(c))
    if saus:
        p.scale(z / 1000, z / 1000)
        sausage.draw(p, saus, sausage.R * z * f / 1000)
    else:
        p.fillPath(path, g)
    p.end()
    # the words grow and shrink around a point a third of their size above the baseline
    return img, left * f, (top + z * 0.33) * f, wide * f / 2


def _glow(p: QPainter, shape: QPainterPath, w: int, h: int, f: float, sigma: float, color: QColor):
    """A soft copy of *shape* in *color*, blurred at a quarter of the size (it is only a glow)."""
    from PIL import Image, ImageFilter
    q = max(1.0, min(4.0, sigma / 3))
    sw, sh = max(1, math.ceil(w / q)), max(1, math.ceil(h / q))
    m = QImage(sw, sh, QImage.Format.Format_Grayscale8)
    m.fill(0)
    mp = QPainter(m)
    mp.setRenderHint(QPainter.RenderHint.Antialiasing)
    mp.scale(f / q, f / q)
    mp.fillPath(shape, QColor("white"))
    mp.end()
    bits = m.constBits()
    bits.setsize(m.sizeInBytes())
    mask = Image.frombuffer("L", (sw, sh), bytes(bits), "raw", "L", m.bytesPerLine(), 1)
    mask = mask.filter(ImageFilter.GaussianBlur(sigma * f / q))
    rgba = Image.new("RGBA", (sw, sh), (color.blue(), color.green(), color.red(), 0))     # B, G, R, A in memory
    a = color.alphaF()
    rgba.putalpha(mask.point([int(v * a + 0.5) for v in range(256)]))
    data = rgba.tobytes()
    p.save()
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.drawImage(QRectF(0, 0, sw * q, sh * q), QImage(data, sw, sh, sw * 4, QImage.Format.Format_ARGB32).copy())
    p.restore()
