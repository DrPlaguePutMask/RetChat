"""The donate maker: where, when, how and in which colours the donor's name, the amount and their text show on a video.

The streamer drags the words on the picture and their bars on the time line.  The result is an ordinary names file
(media_names.py): it is kept with the gift donation (Gift.words), and "Save as a file" puts it and the video into one
``.retgift`` (gift_file.py) for another PC or streamer."""

from __future__ import annotations

import copy
import os
import time
from typing import Dict, List, Optional, Tuple

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QColor, QGuiApplication, QIcon, QImage, QMovie, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import (QApplication, QCheckBox, QColorDialog, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFrame,
                             QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSizePolicy, QSpinBox, QVBoxLayout,
                             QWidget)

import alpha_video
import gift_file
import i18n
import media_names
from i18n import T, translate_tree
from media_view import DEFAULT_STILL, media_kind

FOREVER = 36000.0                      # "until it ends" in a names file
KINDS = {"name": ("👤", "Name", "#7cc4ff"), "amount": ("💰", "Donation amount", "#ffd23c"),
         "message": ("💬", "Donor's text", "#4ade80"), "words": ("✏", "Your own words", "#f28bd0")}
START = {"name": (0.80, 0.105), "amount": (0.92, 0.085), "message": (0.15, 0.065), "words": (0.5, 0.08)}   # y, size: of the height
ENTER = (("none", "Is just there", 1.0, 0.15), ("fade", "Fades in", 1.0, 0.5), ("grow", "Grows", 0.3, 0.18),
         ("slam", "Flies in big", 3.2, 0.13))
LETTERINGS = (("", "Bold"), ("calligraphy", "Calligraphy"), ("sausage", "Sausages"))      # media_names.LETTERINGS
# ready-made colours: (letters, edge, glow) of the name, the amount and the rest
LOOKS = {
    "Clean": (("#f4f1fb", "#3a2a66", "rgba(0,0,0,0.6)"), ("#ffd23c", "#6a2c00", "rgba(0,0,0,0.6)")),
    "Fire": (("#fff4ea", "#7d0b08", "rgba(255,30,10,0.75)"), ("#ffc52e", "#7a2a00", "rgba(255,120,0,0.75)")),
    "Ice": (("#eaf8ff", "#0b4a7d", "rgba(40,170,255,0.7)"), ("#8fe3ff", "#083a66", "rgba(40,170,255,0.7)")),
    "Pink": (("#fff0f7", "#b0307a", "rgba(255,80,170,0.7)"), ("#ffa9d3", "#8a1f5e", "rgba(255,80,170,0.7)")),
    "Violet": (("#f4efff", "#4b1fa8", "rgba(140,90,255,0.75)"), ("#cdb4ff", "#3b1785", "rgba(140,90,255,0.75)")),
    "Green": (("#f0fff4", "#0b6b3a", "rgba(40,220,120,0.65)"), ("#9dffb0", "#075a2e", "rgba(40,220,120,0.65)")),
}


# ── the design ────────────────────────────────────────────────────────────────
def kind_of(line: dict) -> str:
    text = " ".join(line["text"].values())
    return next((k for k in ("message", "name", "amount") if "{%s}" % k in text), "words")


def _mix(a: QColor, b: str, k: float) -> str:
    c = QColor(b)
    return QColor(*(round(x * (1 - k) + y * k) for x, y in zip(a.getRgb()[:3], c.getRgb()[:3]))).name()


def colours(letters: str, edge: str, glow: str) -> dict:
    """A style from three colours: the letters shine a little at the top and are darker under the middle."""
    c = QColor(letters)
    return {"fill": [[0, _mix(c, "#ffffff", 0.6)], [0.48, c.name()], [0.54, _mix(c, "#000000", 0.14)], [1, _mix(c, "#ffffff", 0.2)]],
            "outline": edge, "outline2": _mix(QColor(edge), "#000000", 0.82), "glow": glow}


def _lettering(style: dict) -> dict:
    """What stays when a style gets other colours."""
    return {k: style[k] for k in ("lettering", "move") if style.get(k)}


def letters_of(style: dict) -> str:
    fill = style["fill"]
    return min(fill, key=lambda s: abs(s[0] - 0.48))[1]


def new_line(kind: str, size: Tuple[float, float], start: float, end: float, style: str) -> dict:
    y, k = START[kind]
    text = {i18n.LANG if i18n.LANG in ("en", "fa") else "en": T("Thank you!")} if kind == "words" else {"en": "{%s}" % kind}
    return {"text": text, "x": size[0] / 2, "y": size[1] * y, "size": size[1] * k, "max_width": size[0] * (0.62 if kind == "message" else 0.88),
            "style": style, "start": start, "end": end, "enter": {"type": "grow", "from": 0.3, "secs": 0.18}, "fade_out": 0.3, "pulse": 0}


def new_design(size: Tuple[float, float], shows: Dict[str, bool]) -> dict:
    """What the maker starts with: the words that are ticked, at the lower edge (the donor's text at the top)."""
    d = {"names_version": 1, "size": list(size), "beat": {"first": 0, "every": 0.5, "decay": 0.12}, "styles": {}, "lines": []}
    use_look(d, "Clean")
    for i, kind in enumerate(k for k in ("name", "amount", "message") if shows.get(k)):
        d["lines"].append(new_line(kind, size, round(0.4 + i * 0.15, 2), FOREVER, kind))
    return d


def use_look(d: dict, look: str):
    first, second = LOOKS[look]
    for kind in KINDS:
        d["styles"].setdefault(kind, {})
    for name in d["styles"]:
        old = d["styles"][name]
        d["styles"][name] = {**colours(*(second if name.split(".")[0] == "amount" else first)), **_lettering(old)}


def tidy(raw: dict) -> dict:
    """A design from a file, ready to edit: the name, the amount, … each get colours of their own (files share them)."""
    d = media_names.raw_of(media_names.check(raw))
    styles, names = {}, {}
    for L in d["lines"]:
        key = (kind_of(L), L["style"])
        if key not in names:
            n = sum(k[0] == key[0] for k in names)
            names[key] = key[0] + (f".{n}" if n else "")
            styles[names[key]] = copy.deepcopy(d["styles"][L["style"]])
        L["style"] = names[key]
    for kind in KINDS:
        styles.setdefault(kind, copy.deepcopy(d["styles"].get(kind) or d["styles"]["name"]))
    d["styles"] = styles
    return d


# ── the picture ───────────────────────────────────────────────────────────────
class Stage(QWidget):
    """The video with the words; a click picks one, dragging moves it."""
    picked = pyqtSignal(int)
    moved = pyqtSignal(int, float, float)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(480, 270)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)
        self.image: Optional[QImage] = None
        self.painter_: Optional[media_names.NamePainter] = None
        self.design: Optional[dict] = None
        self.t, self.selected = 0.0, -1
        self._cache: dict = {}
        self._drag: Optional[tuple] = None
        self._centred = False

    def sizeHint(self):
        return QSize(768, 432)

    def video_rect(self) -> QRectF:
        w, h = (self.image.width(), self.image.height()) if self.image is not None and not self.image.isNull() else (16, 9)
        s = min(self.width() / w, self.height() / h)
        return QRectF((self.width() - w * s) / 2, (self.height() - h * s) / 2, w * s, h * s)

    def show_words(self, design: dict, data: Optional[dict]):
        self.design = design
        self.painter_ = media_names.NamePainter(data, self._cache) if data else None
        self.update()

    def _boxes(self) -> List[Tuple[int, QRectF]]:
        return self.painter_.boxes(self.video_rect(), QRectF(self.rect()), self.t) if self.painter_ else []

    def _at(self, pos: QPointF) -> int:
        hits = [n for n, box in self._boxes() if n >= 0 and box.adjusted(-6, -6, 6, 6).contains(pos)]
        return self.selected if self.selected in hits else hits[-1] if hits else -1

    def _scale(self) -> float:
        r, (w, h) = self.video_rect(), self.design["size"]
        return min(r.width() / w, r.height() / h)

    def mousePressEvent(self, e):
        n = self._at(e.position()) if e.button() == Qt.MouseButton.LeftButton and self.design else -1
        if n >= 0:
            L = self.design["lines"][n]
            self._drag = (e.position(), n, L["x"], L["y"])
            self.picked.emit(n)

    def mouseMoveEvent(self, e):
        if self._drag is None:
            self.setCursor(Qt.CursorShape.SizeAllCursor if self._at(e.position()) >= 0 else Qt.CursorShape.ArrowCursor)
            return
        at, n, x, y = self._drag
        s, (w, h) = self._scale(), self.design["size"]
        x = min(w, max(0.0, x + (e.position().x() - at.x()) / s))
        self._centred = abs(x - w / 2) < w * 0.012
        self.moved.emit(n, w / 2 if self._centred else x, min(h, max(h * 0.03, y + (e.position().y() - at.y()) / s)))

    def mouseReleaseEvent(self, _):
        self._drag, self._centred = None, False
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        r = self.video_rect()
        clip = QPainterPath()
        clip.addRoundedRect(r, 10, 10)
        p.setClipPath(clip)
        p.fillRect(r, QColor("#0a0d15"))
        if self.image is not None:
            p.drawImage(r, self.image)
        if self.painter_:
            self.painter_.paint(p, r, QRectF(self.rect()), self.t)
        if self._centred:
            p.setPen(QPen(QColor("#ff5fa2"), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(r.center().x(), r.top()), QPointF(r.center().x(), r.bottom()))
        mine = [box for n, box in self._boxes() if n == self.selected and n >= 0]
        if mine:
            box = mine[0]
            for b in mine[1:]:
                box = box.united(b)
            p.setPen(QPen(QColor("#ffffff"), 1.4, Qt.PenStyle.DashLine))
            p.drawRoundedRect(box.adjusted(-5, -4, 5, 4), 6, 6)
        p.end()


# ── the time line ─────────────────────────────────────────────────────────────
class TimeLine(QWidget):
    """One row for each kind of words; a bar shows from when to when they stand there."""
    picked = pyqtSignal(int)
    seek = pyqtSignal(float)
    timed = pyqtSignal(int, float, float)
    LEFT, ROW, TOP = 40, 24, 20

    def __init__(self):
        super().__init__()
        self.setLayoutDirection(Qt.LayoutDirection.LeftToRight)          # time runs to the right in every language
        self.setFixedHeight(self.TOP + self.ROW * len(KINDS) + 4)
        self.setMouseTracking(True)
        self.lines: List[dict] = []
        self.length, self.t, self.selected = DEFAULT_STILL, 0.0, -1
        self._drag: Optional[tuple] = None

    def _x(self, t: float) -> float:
        return self.LEFT + min(t, self.length) / self.length * (self.width() - self.LEFT - 10)

    def _t(self, x: float) -> float:
        return max(0.0, min(self.length, (x - self.LEFT) / max(1, self.width() - self.LEFT - 10) * self.length))

    def _bar(self, L: dict) -> QRectF:
        a = self._x(L["start"])
        return QRectF(a, self.TOP + list(KINDS).index(kind_of(L)) * self.ROW + 3, max(7.0, self._x(L["end"]) - a), self.ROW - 6)

    def _hit(self, pos: QPointF) -> tuple:
        """(line, "start" / "end" / "move") under the mouse, or (-1, "")"""
        order = sorted(range(len(self.lines)), key=lambda i: i != self.selected)
        for i in order:
            b = self._bar(self.lines[i])
            if b.adjusted(-4, 0, 4, 0).contains(pos):
                edge = min(7.0, b.width() / 3)
                return i, "start" if pos.x() < b.left() + edge else "end" if pos.x() > b.right() - edge else "move"
        return -1, ""

    def mousePressEvent(self, e):
        i, part = self._hit(e.position())
        if i < 0:
            self._drag = (-1, "seek", 0, 0, 0)
            self.seek.emit(self._t(e.position().x()))
            return
        L = self.lines[i]
        self._drag = (i, part, self._t(e.position().x()), L["start"], min(L["end"], self.length))
        self.picked.emit(i)

    def mouseMoveEvent(self, e):
        t = self._t(e.position().x())
        if self._drag is None:
            part = self._hit(e.position())[1]
            self.setCursor({"move": Qt.CursorShape.OpenHandCursor, "": Qt.CursorShape.PointingHandCursor}.get(
                part, Qt.CursorShape.SizeHorCursor))
            return
        i, part, at, a, b = self._drag
        if part == "seek":
            self.seek.emit(t)
        elif part == "start":
            self.timed.emit(i, min(max(0.0, a + t - at), b - 0.2), b)
        elif part == "end":
            self.timed.emit(i, a, max(min(self.length, b + t - at), a + 0.2))
        else:
            d = max(-a, min(self.length - b, t - at))
            self.timed.emit(i, a + d, b + d)

    def mouseReleaseEvent(self, _):
        self._drag = None

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        f = p.font()
        f.setPixelSize(10)
        p.setFont(f)
        step = next((s for s in (0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300) if self.length / s <= 14), 600)
        for n in range(int(self.length / step) + 1):
            x = self._x(n * step)
            p.setPen(QColor("#232838"))
            p.drawLine(QPointF(x, self.TOP), QPointF(x, self.height()))
            p.setPen(QColor("#8a90a6"))
            p.drawText(QRectF(x - 30, 2, 60, 14), Qt.AlignmentFlag.AlignCenter, clock(n * step))
        f.setPixelSize(13)
        p.setFont(f)
        for i, (icon, _name, _c) in enumerate(KINDS.values()):
            y = self.TOP + i * self.ROW
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 9))
            p.drawRoundedRect(QRectF(self.LEFT, y + 1, self.width() - self.LEFT - 8, self.ROW - 2), 5, 5)
            p.setPen(QColor("#e6e8ef"))
            p.drawText(QRectF(4, y, 30, self.ROW), Qt.AlignmentFlag.AlignCenter, icon)
        for i in sorted(range(len(self.lines)), key=lambda i: i == self.selected):
            c = QColor(KINDS[kind_of(self.lines[i])][2])
            c.setAlpha(235 if i == self.selected else 130)
            p.setBrush(c)
            p.setPen(QPen(QColor("white"), 1.6) if i == self.selected else Qt.PenStyle.NoPen)
            p.drawRoundedRect(self._bar(self.lines[i]), 5, 5)
        x = self._x(self.t)
        p.setPen(QPen(QColor("#ff5f6d"), 2))
        p.drawLine(QPointF(x, 14), QPointF(x, self.height()))
        p.setBrush(QColor("#ff5f6d"))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(x, 15), 4.5, 4.5)
        p.end()


def clock(t: float) -> str:
    return f"{int(t) // 60}:{int(t) % 60:02d}" if t == int(t) else f"{t:.1f}"


# ── the window ────────────────────────────────────────────────────────────────
class DonateMaker(QDialog):
    def __init__(self, media: str, words: Optional[dict], example: Tuple[str, str, str], shows: Dict[str, bool], parent=None,
                 still_secs: float = 0.0, volume: int = 80):
        """*words*: the design so far (None = a new one); *example*: a made-up (name, amount, text); *shows*: which of
        name / amount / message are ticked – what a new design starts with."""
        super().__init__(parent)
        self.media, self.example, self._shows = media, example, shows
        self.kind = media_kind(media)
        self._first = tidy(words) if words else None
        self.design: dict = copy.deepcopy(self._first) if words else new_design((1920, 1080), shows)
        self._sized = bool(words)                     # a new design takes the video's own size once that is known
        self.length = still_secs or DEFAULT_STILL
        self.t, self._playing, self._loading, self._clock = 0.4 if not words else 0.0, False, False, (0.0, 0.0)
        self._player = self._sink = self._audio = self._movie = None
        self._new = False                             # there is a video picture that is not drawn yet
        self._want: Optional[int] = None              # the place to jump to next (ms), and since when the last jump runs
        self._jump = 0.0
        self.setWindowTitle("Donate maker")
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        self._build()
        translate_tree(self)
        self._open(volume)
        self._changed()
        self.select(0 if self.design["lines"] else -1)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)
        av = (parent.screen() if parent else QGuiApplication.primaryScreen()).availableGeometry()
        self.resize(min(1180, av.width() - 60), min(760, av.height() - 70))

    # ── parts ──
    def _build(self):
        self.setStyleSheet("QFrame#side{background:#151926;border:1px solid #2a3042;border-radius:10px}"
                           "QFrame#side QLabel{background:transparent}")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(9)
        tip = QLabel("Drag the words to where you want them. The bars below show when they are there: drag a bar, or its ends.")
        tip.setObjectName("muted")
        tip.setWordWrap(True)
        outer.addWidget(tip)
        if alpha_video.see_through(self.media):
            note = QLabel("This video is see-through. Here its background looks solid, but when it plays, your game or stream shows there.")
            note.setStyleSheet("color:#ffc857")
            note.setWordWrap(True)
            outer.addWidget(note)
        mid = QHBoxLayout()
        mid.setSpacing(12)
        self.stage = Stage()
        self.stage.picked.connect(self.select)
        self.stage.moved.connect(self._move)
        mid.addWidget(self.stage, 1)
        mid.addWidget(self._side())
        outer.addLayout(mid, 1)

        r = QHBoxLayout()
        self.play_btn = self._button("▶", self.toggle_play, "Play / pause")
        self.play_btn.setFixedWidth(46)
        r.addWidget(self.play_btn)
        self.time_lbl = QLabel()
        self.time_lbl.setProperty("noTranslate", True)
        self.time_lbl.setMinimumWidth(92)
        r.addWidget(self.time_lbl)
        r.addStretch()
        self.add_btns = {}
        for kind, (icon, name, _c) in KINDS.items():
            b = self._button(f"+ {icon} {T(name)}", lambda _=0, k=kind: self.add(k), "Adds it at the moment you see now")
            b.setProperty("noTranslate", True)
            b.setToolTip(T("Adds it at the moment you see now"))
            self.add_btns[kind] = b
            r.addWidget(b)
        outer.addLayout(r)
        self.line = TimeLine()
        self.line.picked.connect(self._pick_bar)
        self.line.seek.connect(self.seek)
        self.line.timed.connect(self._time)
        outer.addWidget(self.line)

        r = QHBoxLayout()
        r.addWidget(self._button("↺  Start again", self.start_again, "Back to how it was when you opened this window"))
        r.addWidget(self._button("💾  Save as a file…", self.export,
                                 "The video and your design in one file, for another PC or another streamer"))
        self.msg = QLabel()
        self.msg.setProperty("noTranslate", True)
        self.msg.setWordWrap(True)
        r.addWidget(self.msg, 1)
        r.addWidget(self._button("Cancel", self.reject))
        save = self._button("Save", self.accept)
        save.setObjectName("primary")
        r.addWidget(save)
        outer.addLayout(r)

    def _button(self, text: str, cb, tip: str = "") -> QPushButton:
        b = QPushButton(text)
        b.setAutoDefault(False)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setToolTip(tip)
        b.clicked.connect(cb)
        return b

    def _side(self) -> QWidget:
        side = QFrame()
        side.setObjectName("side")
        side.setFixedWidth(292)
        v = QVBoxLayout(side)
        v.setContentsMargins(14, 12, 14, 12)
        v.setSpacing(9)
        self.head = QLabel()
        self.head.setProperty("noTranslate", True)
        self.head.setStyleSheet("font-weight:700;font-size:14px")
        v.addWidget(self.head)
        self.text = QLineEdit()
        self.text.setMaxLength(media_names.MAX_WORDS)
        self.text.setProperty("noTranslate", True)
        self.text.textEdited.connect(self._text)
        v.addWidget(self.text)
        g = QGridLayout()
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(8)
        g.setColumnStretch(1, 1)
        v.addLayout(g)
        rows = [0]

        def row(label: str, *widgets):
            g.addWidget(QLabel(label), rows[0], 0)
            box = QHBoxLayout()
            box.setSpacing(6)
            for w in widgets:
                box.addWidget(w, 0 if isinstance(w, QPushButton) else 1)
            g.addLayout(box, rows[0], 1)
            rows[0] += 1

        self.swatch = {}
        sw = QHBoxLayout()
        sw.setSpacing(8)
        for key, name in (("letters", "Letters"), ("outline", "Edge"), ("glow", "Glow")):
            b = self._button("", lambda _=0, k=key: self._pick_colour(k), "Click to choose a colour. It counts everywhere these words show.")
            b.setFixedHeight(28)
            self.swatch[key] = b
            col = QVBoxLayout()
            col.setSpacing(2)
            col.addWidget(b)
            lb = QLabel(name)
            lb.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lb.setStyleSheet("color:#8a90a6;font-size:11px")
            col.addWidget(lb)
            sw.addLayout(col, 1)
        g.addLayout(sw, 0, 0, 1, 2)
        rows[0] = 1
        self.size_ = QSpinBox()
        self.size_.setRange(2, 50)
        self.size_.setSuffix(" %")
        self.size_.valueChanged.connect(lambda n: self._set(size=self.design["size"][1] * n / 100))
        row("Size", self.size_)
        self.lettering = QComboBox()
        for key, text in LETTERINGS:
            self.lettering.addItem(text, key)
        self.lettering.setToolTip("It counts everywhere these words show.")
        self.lettering.currentIndexChanged.connect(lambda _: self.set_lettering(self.lettering.currentData()))
        row("Lettering", self.lettering)
        self.soft = QCheckBox("Soft: they wobble and dance")
        self.soft.setToolTip("For sausages. It counts everywhere these words show.")
        self.soft.toggled.connect(self.set_soft)
        g.addWidget(self.soft, rows[0], 0, 1, 2)
        rows[0] += 1
        self.enter = QComboBox()
        for key, text, *_ in ENTER:
            self.enter.addItem(text, key)
        self.enter.currentIndexChanged.connect(self._enter)
        row("Comes in", self.enter)
        self.start, self.end = QDoubleSpinBox(), QDoubleSpinBox()
        for box in (self.start, self.end):
            box.setDecimals(1)
            box.setSingleStep(0.1)
            box.setSuffix(" s")
        self.start.valueChanged.connect(lambda t: self._time(self.selected, t, max(self._now()["end"], t + 0.2)))
        self.end.valueChanged.connect(lambda t: self._time(self.selected, min(self._now()["start"], max(0.0, t - 0.2)), t))
        row("Starts at", self.start, self._button("Now", lambda: self.start.setValue(self.t), "The moment you see now"))
        row("Ends at", self.end, self._button("Now", lambda: self.end.setValue(self.t), "The moment you see now"))
        self.fade = QCheckBox("Fades out at the end")
        self.fade.toggled.connect(lambda on: self._set(fade_out=0.3 if on else 0))
        v.addWidget(self.fade)
        r = QHBoxLayout()
        self.pulse = QCheckBox("Moves with the beat")
        self.pulse.toggled.connect(self._pulse)
        r.addWidget(self.pulse, 1)
        self.bpm = QSpinBox()
        self.bpm.setRange(30, 300)
        self.bpm.setToolTip("Beats per minute of the music, the same for all words")
        self.bpm.valueChanged.connect(self._bpm)
        r.addWidget(self.bpm)
        v.addLayout(r)
        r = QHBoxLayout()
        r.addWidget(self._button("Copy", self.copy_line, "The same words once more, a little later"), 1)
        r.addWidget(self._button("Delete", self.delete_line), 1)
        v.addLayout(r)
        self.options = [w for w in side.findChildren(QWidget) if w is not self.head]
        v.addStretch()
        lb = QLabel("Ready-made colours for everything")
        lb.setObjectName("muted")
        v.addWidget(lb)
        looks = QGridLayout()
        looks.setSpacing(6)
        for i, (name, (first, second)) in enumerate(LOOKS.items()):
            b = self._button(T(name), lambda _=0, n=name: self._look(n))
            b.setProperty("noTranslate", True)
            b.setIcon(QIcon(_dots((first[0], first[1], second[0]))))
            b.setIconSize(QSize(26, 12))
            b.setStyleSheet("padding:5px 4px")
            looks.addWidget(b, i // 3, i % 3)
        v.addLayout(looks)
        return side

    # ── the video ──
    def _open(self, volume: int):
        if self.kind == "video":
            try:
                from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer, QVideoSink
            except ImportError:
                return
            self._player, self._sink, self._audio = QMediaPlayer(self), QVideoSink(self), QAudioOutput(self)
            self._audio.setVolume(volume / 100)
            self._player.setAudioOutput(self._audio)
            self._player.setVideoSink(self._sink)
            self._sink.videoFrameChanged.connect(self._frame)
            self._player.durationChanged.connect(lambda ms: ms > 0 and self._set_length(ms / 1000))
            self._player.mediaStatusChanged.connect(self._status)
            self._player.setSource(QUrl.fromLocalFile(os.path.abspath(self.media)))
            self._player.pause()                      # shows its first picture
        elif self.kind == "gif":
            self._movie = QMovie(self.media)
            self._movie.frameChanged.connect(lambda _: self._picture(self._movie.currentImage()))
            self._movie.start()
        else:
            self._picture(QImage(self.media))

    def _status(self, status):
        from PyQt6.QtMultimedia import QMediaPlayer
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self._playing = False
            self.seek(0.0)
        elif status == QMediaPlayer.MediaStatus.InvalidMedia:
            self.msg.setText("✗  " + T("This video can't be opened"))

    def _frame(self, f):
        if not f.isValid():
            return
        self._new = True                              # drawn by _tick: a busy PC then skips pictures instead of falling behind
        self._jump = 0.0
        if self._want is not None:
            QTimer.singleShot(0, self._go)
        if self._playing and f.startTime() >= 0:
            self._clock = (f.startTime() / 1e6, time.monotonic())

    def _picture(self, img: QImage):
        if img.isNull():
            return
        self.stage.image = img
        if not self._sized:                           # a new design: written for this video's own size
            self._sized = True
            old, new = self.design["size"], [img.width(), img.height()]
            for L in self.design["lines"]:
                L["x"], L["max_width"] = L["x"] * new[0] / old[0], L["max_width"] * new[0] / old[0]
                L["y"], L["size"] = L["y"] * new[1] / old[1], L["size"] * new[1] / old[1]
            self.design["size"] = new
            self._changed()
            self._fill()
        self.stage.update()

    def _set_length(self, secs: float):
        self.length = max(0.5, secs)
        self._changed()
        self._fill()

    def toggle_play(self):
        self._playing = not self._playing
        self._clock, self._want = (self.t, time.monotonic()), None
        if self._player is not None:
            self._player.setPosition(int(self.t * 1000))
            self._player.play() if self._playing else self._player.pause()

    def seek(self, t: float):
        self.t = max(0.0, min(self.length, t))
        self._clock = (self.t, time.monotonic())
        if self._player is not None:
            self._want = min(int(self.t * 1000), max(0, int(self.length * 1000) - 40))
            self._go()

    def _go(self):
        """Jump to the wanted place, but let the jump before show its picture first: dragging then shows the video move."""
        if self._want is None or (self._jump and time.monotonic() - self._jump < 0.5):
            return
        self._jump = time.monotonic()
        self._player.setPosition(self._want)
        self._want = None
        if not self._playing:
            self._player.pause()

    def _tick(self):
        if self._playing:
            at, since = self._clock
            self.t = at + min(0.1 if self._player is not None else 1e9, time.monotonic() - since)
            if self._player is None and self.t >= self.length:
                self._playing = False
                self.seek(0.0)
        if self._new:
            self._new = False
            self._picture(self._sink.videoFrame().toImage())   # asked for now: Qt frees the one the signal gave
        if self._want is not None:
            self._go()
        self.play_btn.setText("⏸" if self._playing else "▶")
        text = f"{int(self.t) // 60}:{self.t % 60:04.1f} / {clock(int(self.length))}"
        if text != self.time_lbl.text():
            self.time_lbl.setText(text)
        if self.stage.t != self.t:
            self.stage.t = self.line.t = self.t
            self.stage.update()
            self.line.update()

    # ── changes ──
    def _now(self) -> dict:
        return self.design["lines"][self.selected]

    def _changed(self):
        """The design is different: draw it anew."""
        self.line.lines, self.line.length = self.design["lines"], self.length
        self.line.selected = self.stage.selected = self.selected if hasattr(self, "selected") else -1
        name, amount, text = self.example
        has = {kind_of(L) for L in self.design["lines"]}
        data = media_names.build(self.media, name, amount, text if "message" in has else "", self.design)[0] if has else None
        self.stage.show_words(self.design, data)
        self.line.update()
        for b in self.add_btns.values():
            b.setEnabled(len(self.design["lines"]) < media_names.MAX_LINES)

    def select(self, n: int):
        self.selected = n if 0 <= n < len(self.design["lines"]) else -1
        self.stage.selected = self.line.selected = self.selected
        self._fill()
        self.stage.update()
        self.line.update()

    def _pick_bar(self, n: int):
        self.select(n)
        L = self._now()
        if not L["start"] <= self.t < L["end"]:       # go where these words can be seen
            self.seek(min(L["start"] + 0.6, (L["start"] + min(L["end"], self.length)) / 2))

    def _fill(self):
        """Show the picked words' settings."""
        if not hasattr(self, "selected"):
            return
        for w in self.options:
            w.setEnabled(self.selected >= 0)
        if self.selected < 0:
            self.head.setText(T("Click words to change them"))
            self.text.hide()
            return
        L, self._loading = self._now(), True
        icon, name, _c = KINDS[kind_of(L)]
        self.head.setText(f"{icon}  {T(name)}")
        own = any(t not in ("{name}", "{amount}", "{message}") for t in L["text"].values())
        self.text.setVisible(own)
        if own:
            now = L["text"].get(i18n.LANG) or L["text"].get("en") or next(iter(L["text"].values()))
            if self.text.text() != now:
                self.text.setText(now)
        self.size_.setValue(round(L["size"] / self.design["size"][1] * 100))
        self.enter.setCurrentIndex(self.enter.findData(L["enter"]["type"]))
        for box, t in ((self.start, L["start"]), (self.end, min(L["end"], self.length))):
            box.setRange(0, self.length)
            box.setValue(t)
        self.fade.setChecked(L["fade_out"] > 0)
        self.pulse.setChecked(L["pulse"] > 0)
        self.bpm.setValue(round(60 / self.design["beat"]["every"]))
        self.bpm.setEnabled(L["pulse"] > 0)
        st = self.design["styles"][L["style"]]
        self.lettering.setCurrentIndex(max(0, self.lettering.findData(st.get("lettering", ""))))
        for key, colour in (("letters", letters_of(st)), ("outline", st["outline"]), ("glow", st["glow"])):
            c = media_names.qcolor(colour)
            self.swatch[key].setStyleSheet(f"background:rgb({c.red()},{c.green()},{c.blue()});border:1px solid #59617a;border-radius:7px")
        self.swatch["letters"].setEnabled(st.get("lettering") != "sausage")      # they have their own colour
        self.soft.setVisible(st.get("lettering") == "sausage")
        self.soft.setChecked(bool(st.get("move")))
        self._loading = False

    def _set(self, **new):
        if self._loading or self.selected < 0:
            return
        self._now().update(new)
        self._changed()

    def _move(self, n: int, x: float, y: float):
        self.design["lines"][n].update(x=x, y=y)
        self._changed()

    def _time(self, n: int, start: float, end: float):
        if self._loading or n < 0:
            return
        self.design["lines"][n].update(start=round(start, 3), end=FOREVER if end >= self.length - 0.05 else round(end, 3))
        self._changed()
        self._fill()

    def _text(self, s: str):
        if self.selected >= 0:
            L = self._now()
            L["text"][i18n.LANG if i18n.LANG in L["text"] or len(L["text"]) > 1 else next(iter(L["text"]))] = s
            self._changed()

    def _enter(self, _=0):
        kind, _t, frm, secs = ENTER[self.enter.currentIndex()]
        self._set(enter={"type": kind, "from": frm, "secs": secs})

    def _pulse(self, on: bool):
        self.bpm.setEnabled(on)
        self._set(pulse=0.06 if on else 0)

    def _bpm(self, n: int):
        if not self._loading:
            self.design["beat"]["every"] = 60 / n
            self._changed()

    def _pick_colour(self, key: str):
        st = self.design["styles"][self._now()["style"]]
        old = media_names.qcolor(letters_of(st) if key == "letters" else st[key])
        c = QColorDialog.getColor(old, self, T("Choose colour"),
                                  QColorDialog.ColorDialogOption.ShowAlphaChannel if key == "glow" else QColorDialog.ColorDialogOption(0))
        if c.isValid():
            self.set_colour(key, c)

    def set_colour(self, key: str, c: QColor):
        """The colours count for every place these words show."""
        st = self.design["styles"][self._now()["style"]]
        new = {**colours(c.name(), st["outline"], st["glow"]), **_lettering(st)} if key == "letters" else dict(st)
        if key == "letters":
            new["outline2"] = st["outline2"]
        elif key == "outline":
            new.update(outline=c.name(), outline2=_mix(c, "#000000", 0.82))
        else:
            new["glow"] = f"rgba({c.red()},{c.green()},{c.blue()},{c.alphaF():.2f})"
        self.design["styles"][self._now()["style"]] = new
        self._changed()
        self._fill()

    def set_lettering(self, lettering: str):
        """Like the colours, it counts for every place these words show."""
        if self._loading or self.selected < 0:
            return
        st = self.design["styles"][self._now()["style"]]
        for key in ("lettering", "move"):
            st.pop(key, None)
        if lettering:
            st["lettering"] = lettering
        self._changed()
        self._fill()

    def set_soft(self, on: bool):
        if self._loading or self.selected < 0:
            return
        st = self.design["styles"][self._now()["style"]]
        st.pop("move", None)
        if on and st.get("lettering") == "sausage":
            st["move"] = "jelly"
        self._changed()

    def _look(self, name: str):
        use_look(self.design, name)
        self._changed()
        self._fill()

    def add(self, kind: str):
        if len(self.design["lines"]) >= media_names.MAX_LINES:
            return
        start = min(self.t, max(0.0, self.length - 1))
        end = start + 5
        L = new_line(kind, tuple(self.design["size"]), round(start, 2), FOREVER if end >= self.length - 0.05 else round(end, 2), kind)
        self.design["lines"].append(L)
        self.selected = len(self.design["lines"]) - 1
        self._changed()
        self.select(self.selected)
        if not self._playing:
            self.seek(min(start + 0.5, self.length))  # it has come in: it can be seen and dragged

    def copy_line(self):
        if self.selected < 0 or len(self.design["lines"]) >= media_names.MAX_LINES:
            return
        L = copy.deepcopy(self._now())
        long = min(L["end"], self.length) - L["start"]
        start = min(min(L["end"], self.length) + 0.5, max(0.0, self.length - long))
        L.update(start=round(start, 3), end=FOREVER if start + long >= self.length - 0.05 else round(start + long, 3))
        self.design["lines"].append(L)
        self._changed()
        self._pick_bar(len(self.design["lines"]) - 1)

    def delete_line(self):
        if self.selected >= 0:
            del self.design["lines"][self.selected]
            self._changed()
            self.select(min(self.selected, len(self.design["lines"]) - 1))

    def start_again(self):
        self.design = copy.deepcopy(self._first) if self._first else new_design(tuple(self.design["size"]), self._shows)
        self._changed()
        self.select(0)

    # ── the result ──
    def words(self) -> Optional[dict]:
        """The finished design, as in a names file (None = there are no words left)."""
        try:
            return media_names.raw_of(media_names.check(self.design))
        except media_names.BadFile:
            return None

    def has(self, kind: str) -> bool:
        return any("{%s}" % kind in t for L in self.design["lines"] for t in L["text"].values())

    def export(self):
        words = self.words()
        if not words:
            self.msg.setText("⚠  " + T("There are no words on it yet"))
            return
        at = os.path.join(os.path.expanduser("~"), "Desktop", os.path.splitext(os.path.basename(self.media))[0] + gift_file.EXT)
        path, _ = QFileDialog.getSaveFileName(self, T("Save as a file"), at, T("Special donate") + f" (*{gift_file.EXT})")
        if path:
            self.save_file(path, words)

    def save_file(self, path: str, words: dict):
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            gift_file.pack(self.media, path, words)
            self.msg.setText("✓  " + T("Saved: {file}").format(file="⁨" + os.path.basename(path) + "⁩"))
        except (OSError, ValueError) as exc:
            self.msg.setText("✗  " + T(str(exc)))
        finally:
            QApplication.restoreOverrideCursor()

    def showEvent(self, e):
        super().showEvent(e)
        import theme
        theme.fit_number_boxes(self)

    def done(self, r):
        self._timer.stop()
        if self._player is not None:
            self._player.stop()
        if self._movie is not None:
            self._movie.stop()
        super().done(r)


def _dots(cols) -> QPixmap:
    pm = QPixmap(52, 24)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    for i, c in enumerate(cols):
        p.setBrush(QColor(c))
        p.drawEllipse(QRectF(i * 14 + 1, 2, 20, 20))
    p.end()
    return pm
