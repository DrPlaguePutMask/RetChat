"""Gift donations in the Donations tab: the list, and the window that makes or changes one (gifts.py)."""

from __future__ import annotations

import os
from typing import Callable, Dict, List, Optional

from PyQt6.QtCore import QRectF, Qt, QTimer, QUrl
from PyQt6.QtGui import QColor, QImage, QMovie, QPainter, QPainterPath
from PyQt6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                             QSizePolicy, QSpinBox, QVBoxLayout, QWidget)

import gift_file
import i18n
import media_names
from binding_dialog import _ScrollDialog
from bindings import DONATE_FROM, MAX_AMOUNT
from gifts import MAX_GIFTS, Gift, new_gift
from i18n import T, translate_tree
from media_view import MEDIA_FILTER, POSITIONS, media_kind, place

EXAMPLE_TEXT = "Keep going, you are the best!"


def example(g: Gift) -> tuple:
    """(name, amount, text) of a made-up donor."""
    return (*media_names.example(g.donate_from, g.min_amount), T(EXAMPLE_TEXT))


def names_for(g: Gift, name: str, amount: str, text: str) -> tuple:
    """media_names.build() with only what this gift shows."""
    return media_names.build(g.media_path, (name or T("Someone")) if g.show_name else "", amount if g.show_amount else "",
                             text if g.show_text else "", g.words)


def _card(title: str, icon: str) -> tuple:
    fr = QFrame()
    fr.setObjectName("secCard")
    fr.setStyleSheet("QFrame#secCard{background:#151926;border:1px solid #2a3042;border-radius:10px}"
                     "QFrame#secCard QLabel{background:transparent;border:none}")
    lay = QVBoxLayout(fr)
    lay.setContentsMargins(12, 10, 12, 12)
    lay.setSpacing(8)
    head = QHBoxLayout()
    ic = QLabel(icon)
    ic.setProperty("noTranslate", True)
    head.addWidget(ic)
    t = QLabel(title)
    t.setStyleSheet("font-weight:700;font-size:13px;color:#e6e8ef")
    head.addWidget(t)
    head.addStretch()
    lay.addLayout(head)
    return fr, lay


def _muted(text: str = "") -> QLabel:
    lb = QLabel(text)
    lb.setObjectName("muted")
    lb.setWordWrap(True)
    return lb


# ── the list ──────────────────────────────────────────────────────────────────
class GiftRow(QFrame):
    def __init__(self, g: Gift, on: Dict[str, Callable], action_button):
        super().__init__()
        self.g, self._on = g, on
        self.setObjectName("row")
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 8, 6, 8)
        v.setSpacing(4)
        top = QHBoxLayout()
        top.setSpacing(8)
        self.en = QCheckBox()
        self.en.setChecked(g.enabled)
        self.en.setToolTip("Switch this gift donation on or off")
        self.en.toggled.connect(lambda s: on["toggle"](g, s))
        top.addWidget(self.en)
        text = QVBoxLayout()
        text.setSpacing(2)
        found = os.path.isfile(g.media_path)
        for s, css in ((g.title(), "font-weight:700;font-size:14px;color:#ffd23c"),
                       (("🖼  " if media_kind(g.media_path) in ("image", "gif") else "🎬  ") + "⁨" + os.path.basename(g.media_path) + "⁩"
                        if found else T("⚠  File not found"), "color:%s" % ("#e6e8ef" if found else "#ff8a8a")),
                       ("✏  " + g.says(), "color:#8a90a6;font-size:12px")):
            lb = QLabel(("\u200f" if i18n.LANG == "fa" else "") + s)           # a file name stands on the right side too
            lb.setTextFormat(Qt.TextFormat.PlainText)
            lb.setProperty("noTranslate", True)
            lb.setStyleSheet(css)
            lb.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)     # a long name never widens the tab
            lb.setToolTip(g.media_path if s.startswith(("🖼", "🎬")) else s)
            text.addWidget(lb)
        top.addLayout(text, 1)
        top.setSpacing(2)
        top.addWidget(action_button("test", "Test", lambda: on["test"](g), "Plays it in 3 s with a made-up name and amount"))
        top.addWidget(action_button("edit", "Edit", lambda: on["edit"](g), "Change this gift donation (or double-click it)"))
        top.addWidget(action_button("delete", "Delete", lambda: on["delete"](g), "Delete this gift donation"))
        v.addLayout(top)
        translate_tree(self)

    def mouseDoubleClickEvent(self, _):
        self._on["edit"](self.g)


class GiftList(QWidget):
    """*gifts()* → the app's list; *on*: add / edit / delete / test (gift) and toggle (gift, on)."""

    def __init__(self, gifts: Callable[[], List[Gift]], on: Dict[str, Callable], action_button):
        super().__init__()
        self._gifts, self._on, self._button = gifts, on, action_button
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        v.addWidget(_muted("Give one amount its own special video. When somebody donates that amount, it plays – with the "
                           "donor's name, the amount and their text on it, as you choose."))
        self.add = QPushButton("+  Add a gift donation")
        self.add.setObjectName("primary")
        self.add.setAutoDefault(False)
        self.add.setMinimumHeight(36)
        self.add.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add.clicked.connect(lambda: on["add"]())
        v.addWidget(self.add)
        self.empty = QLabel("🎁\n" + T("No gift donations yet"))
        self.empty.setProperty("noTranslate", True)
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setStyleSheet("color:#8a90a6;font-size:14px;padding:26px;border:1px dashed #2a3042;border-radius:10px")
        v.addWidget(self.empty)
        self.box = QVBoxLayout()
        self.box.setSpacing(6)
        v.addLayout(self.box)
        v.addWidget(_muted("Your triggers still start as always. If you pause the triggers, gift donations pause too."))
        self.rebuild()

    def rebuild(self):
        while self.box.count():
            w = self.box.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        items = self._gifts()
        for g in sorted(items, key=lambda g: (g.donate_from, -g.min_amount)):
            self.box.addWidget(GiftRow(g, self._on, self._button))
        self.empty.setVisible(not items)
        self.add.setEnabled(len(items) < MAX_GIFTS)


# ── what viewers will see ─────────────────────────────────────────────────────
class Preview(QWidget):
    """One moment of the picture or video on a small 16:9 stream, with the words over it."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(236)
        self._img: Optional[QImage] = None
        self._names = None
        self._data: Optional[dict] = None
        self._path, self._at, self._size, self._pos = "", 1.0, 60, "center"
        self._words: Optional[dict] = None
        self._clear = False                           # a see-through video: only OBS can show it as it is
        self._player = self._sink = None

    def show_gift(self, g: Gift):
        if g.media_path != self._path or g.words is not self._words:
            self._path, self._words = g.media_path, g.words
            self._at = self._moment(g)
            self._grab()
        self._data = names_for(g, *example(g))[0]
        self._names = media_names.NamePainter(self._data) if self._data else None
        self._size, self._pos = g.media_size, g.media_pos
        self.update()

    @staticmethod
    def _moment(g: Gift) -> float:
        """A moment of the video at which as many of the words as possible show."""
        name, amount, text = example(g)
        data = media_names.build(g.media_path, name, amount, text, g.words)[0]
        if not data or data["auto"]:
            return 1.0
        still = [(L["start"] + L["secs"] * 4, L["end"] - L["fade_out"],                 # not flying in or fading
                  2 if name in L["text"] or amount in L["text"] or L["text"] in text else 1) for L in data["lines"]]
        return max((a + min(2.0, max(0.0, b - a) / 2) for a, b, _ in still), key=lambda t: sum(n for a, b, n in still if a <= t <= b))

    def _grab(self):
        self.stop()
        self._img = None
        kind = media_kind(self._path) if os.path.isfile(self._path) else ""
        self._clear = kind == "video" and gift_file.see_through(self._path)
        if self._clear:
            self._img = QImage(1920, 1080, QImage.Format.Format_RGB32)
            self._img.fill(QColor("#1b2030"))
            return
        if kind == "image":
            self._img = QImage(self._path)
        elif kind == "gif":
            mv = QMovie(self._path)
            mv.jumpToFrame(max(0, mv.frameCount() // 3))
            self._img = mv.currentImage()
        elif kind == "video":
            try:
                from PyQt6.QtMultimedia import QMediaPlayer, QVideoSink
            except ImportError:
                return
            self._player, self._sink = QMediaPlayer(self), QVideoSink(self)       # no sound output: it is silent
            self._player.setVideoSink(self._sink)
            self._sink.videoFrameChanged.connect(self._frame)
            self._player.setSource(QUrl.fromLocalFile(os.path.abspath(self._path)))
            self._player.play()

    def _frame(self, f):
        if self._player is None or not f.isValid():
            return
        first, there = self._img is None, f.startTime() / 1e6 >= self._at - 0.05
        if first or there:
            self._img = f.toImage()
            self.update()
        if there or 0 < self._player.duration() < self._at * 1000:       # a short video: its first picture will do
            QTimer.singleShot(0, self.stop)
        elif first:                                                      # it is open now: go to the moment
            QTimer.singleShot(0, lambda p=self._player: p is self._player and p.setPosition(int(self._at * 1000)))

    def stop(self):
        p, s, self._player, self._sink = self._player, self._sink, None, None
        if p is not None:
            p.stop()
            p.deleteLater()
            s.deleteLater()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        h = self.height() - 2.0
        w = min(self.width() - 2.0, h * 16 / 9)
        r = QRectF((self.width() - w) / 2, 1, w, w * 9 / 16)
        clip = QPainterPath()
        clip.addRoundedRect(r, 9, 9)
        p.fillPath(clip, QColor("#0a0d15"))
        p.setClipPath(clip)
        full = QRectF(0, 0, 1920, 1080)
        p.save()
        p.translate(r.topLeft())
        p.scale(r.width() / 1920, r.width() / 1920)
        if self._img is not None and not self._img.isNull():
            to = place(full, self._img.width(), self._img.height(), self._size, self._pos)
            p.drawImage(to, self._img)
            if self._clear:
                f = p.font()
                f.setPixelSize(54)
                p.setFont(f)
                p.setPen(QColor("#59617a"))
                p.drawText(to, Qt.AlignmentFlag.AlignCenter, T("See-through: your stream shows here"))
            if self._names is not None:
                self._names.paint(p, to, full, 5.0 if self._data["auto"] else self._at)
        p.restore()
        p.setClipping(False)
        if self._img is None or self._img.isNull():
            p.setPen(QColor("#8a90a6"))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, T("Choose a video – you see here how it will look"))
        p.setPen(QColor("#2a3042"))
        p.drawPath(clip)
        p.end()


# ── making and changing one ───────────────────────────────────────────────────
class GiftDialog(_ScrollDialog):
    _last = ""                                        # the folder of the file chosen last

    def __init__(self, g: Optional[Gift], parent=None, others: Optional[List[Gift]] = None, play: Optional[Callable] = None,
                 start: Optional[dict] = None):
        """*others*: the other gifts (for the "already used" note); *play(gift)*: the Play button; *start*: how a new
        one differs from the usual."""
        super().__init__(parent)
        self._others, self._play, self._enabled = list(others or []), play, g.enabled if g else True
        self.setWindowTitle("Gift donation")
        self._build()
        self._load(g or new_gift(**(start or {})))
        translate_tree(self)
        self._guard_wheel()
        self._look = None
        self._soon = QTimer(self)                     # after the last change: preview and notes
        self._soon.setSingleShot(True)
        self._soon.timeout.connect(self._refresh)
        for w in self.findChildren(QWidget):
            for sig in ("textChanged", "valueChanged", "currentIndexChanged", "toggled"):
                if isinstance(w, (QLineEdit, QSpinBox, QComboBox, QCheckBox)) and hasattr(w, sig):
                    getattr(w, sig).connect(lambda *_: self._soon.start(60))
        self._refresh()

    def _build(self):
        root = self._make_body(540)
        root.setSpacing(10)
        self.preview = Preview()
        self.layout().insertWidget(0, self.preview)
        self.layout().setContentsMargins(0, 14, 0, 14)

        fr, v = _card("For which donation", "💰")
        r = QHBoxLayout()
        self.don_from = QComboBox()
        for k, (text, _s, _u) in DONATE_FROM.items():
            self.don_from.addItem(text, k)
        r.addWidget(self.don_from, 1)
        v.addLayout(r)
        r = QHBoxLayout()
        self.amount = QSpinBox()
        self.amount.setRange(1, MAX_AMOUNT)
        self.amount.setGroupSeparatorShown(True)
        r.addWidget(self.amount, 1)
        self.exact = QComboBox()
        self.exact.addItem("exactly this amount", True)
        self.exact.addItem("this amount or more", False)
        r.addWidget(self.exact, 1)
        v.addLayout(r)
        self.same = _muted()
        self.same.setProperty("noTranslate", True)
        self.same.setStyleSheet("color:#fbbf24")
        v.addWidget(self.same)
        root.addWidget(fr)

        fr, v = _card("What plays", "🎬")
        self._body.setStyleSheet("QPushButton#kindBtn{padding:9px 6px;border-radius:9px;background:#1b1f2c;"
                                 "border:1px solid #2a3042;color:#c5c9d8;font-weight:600}"
                                 "QPushButton#kindBtn:hover{border-color:#7c5cff}"
                                 "QPushButton#kindBtn:checked{background:#2a2150;border-color:#8b6cff;color:white}")
        r = QHBoxLayout()
        r.setSpacing(8)
        self.kinds = QButtonGroup(self)
        self.kind = {}
        for key, text, tip in (
                ("simple", "🎬  Simple video", "Your own video, GIF or picture. RetChat writes the words at its lower edge."),
                ("special", "✨  Special donate", "One file that was made for this. It has its own places, moments and colours "
                                                  "for the name, the amount and the text.")):
            b = QPushButton(text)
            b.setObjectName("kindBtn")
            b.setCheckable(True)
            b.setAutoDefault(False)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setToolTip(tip)
            b.clicked.connect(lambda _, k=key: self._browse(k))
            self.kinds.addButton(b)
            self.kind[key] = b
            r.addWidget(b, 1)
        v.addLayout(r)
        self.hint = _muted("Click one of the two to choose its file.")
        v.addWidget(self.hint)
        self.path = QLineEdit()
        self.path.setReadOnly(True)
        v.addWidget(self.path)
        self.note = _muted()
        self.note.setProperty("noTranslate", True)
        v.addWidget(self.note)
        r = QHBoxLayout()
        r.addWidget(QLabel("Position"))
        self.pos = QComboBox()
        for k, t in POSITIONS.items():
            self.pos.addItem(t, k)
        r.addWidget(self.pos, 1)
        r.addSpacing(6)
        self.size_lbl = QLabel("Size")
        r.addWidget(self.size_lbl)
        self.size_ = QSpinBox()
        self.size_.setRange(5, 100)
        self.size_.setSuffix(" %")
        r.addWidget(self.size_)
        v.addLayout(r)
        r = QHBoxLayout()
        r.addWidget(QLabel("Show for"))
        self.secs = QSpinBox()
        self.secs.setRange(0, 600)
        self.secs.setSuffix(" s")
        self.secs.setSpecialValueText("until it ends")
        r.addWidget(self.secs, 1)
        r.addSpacing(6)
        self.vol_lbl = QLabel("Sound")
        r.addWidget(self.vol_lbl)
        self.vol = QSpinBox()
        self.vol.setRange(0, 100)
        self.vol.setSuffix(" %")
        r.addWidget(self.vol)
        v.addLayout(r)
        r = QHBoxLayout()
        self.on_screen = QCheckBox("On my screen")
        self.on_screen.setToolTip("On top of every window on the monitor chosen under Appearance ▸ Emoji rain")
        self.on_obs = QCheckBox("On stream (OBS \"Rain + media\" page)")
        self.on_obs.setToolTip("Shows on the OBS page from the \"Rain + media\" link (OBS tab)")
        r.addWidget(self.on_screen)
        r.addSpacing(10)
        r.addWidget(self.on_obs)
        r.addStretch()
        v.addLayout(r)
        root.addWidget(fr)

        fr, v = _card("What is written on it", "✏")
        self.show_name = QCheckBox("The donor's name")
        self.show_amount = QCheckBox("The amount")
        self.show_text = QCheckBox("The donor's text")
        for cb in (self.show_name, self.show_amount, self.show_text):
            v.addWidget(cb)
        self.make = QPushButton("🎨  Design the words…")
        self.make.setToolTip("Where, when, how and in which colours they show")
        self.make.setAutoDefault(False)
        self.make.setCursor(Qt.CursorShape.PointingHandCursor)
        self.make.clicked.connect(self._design)
        self.text_note = _muted("⚠  The donor writes this text, and everybody on your stream can read it.")
        v.addWidget(self.text_note)
        v.addWidget(self.make)
        root.addWidget(fr)

        self.err = QLabel("")
        self.err.setProperty("noTranslate", True)
        self.err.setStyleSheet("color:#ff8a8a")
        self.buttons.addWidget(self.err, 1)
        self.play = QPushButton("▶  Play it now")
        self.play.setToolTip("Plays it on your screen and / or OBS with a made-up name and amount")
        self.play.clicked.connect(self._try)
        cancel, save = QPushButton("Cancel"), QPushButton("Save")
        cancel.clicked.connect(self.reject)
        save.setObjectName("primary")
        save.clicked.connect(self._save)
        for b in (self.play, cancel, save):
            b.setAutoDefault(False)
            self.buttons.addWidget(b)

    def _load(self, g: Gift):
        self._name, self._words = g.name, g.words
        self.don_from.setCurrentIndex(self.don_from.findData(g.donate_from))
        self.amount.setValue(max(1, g.min_amount))
        self.exact.setCurrentIndex(0 if g.exact_amount else 1)
        self.path.setText(g.media_path)
        self.pos.setCurrentIndex(max(0, self.pos.findData(g.media_pos)))
        self.size_.setValue(g.media_size)
        self.secs.setValue(round(g.duration))
        self.vol.setValue(g.media_volume)
        for cb, on in ((self.on_screen, g.media_screen), (self.on_obs, g.media_obs), (self.show_name, g.show_name),
                       (self.show_amount, g.show_amount), (self.show_text, g.show_text)):
            cb.setChecked(on)

    def gift(self) -> Gift:
        kind = self.don_from.currentData()
        priced = bool(DONATE_FROM[kind][2])
        return Gift(word="", key="", source="donate", action="media", name=self._name, enabled=self._enabled, donate_from=kind,
                    min_amount=self.amount.value() if priced else 0, exact_amount=priced and self.exact.currentData(),
                    media_path=self.path.text().strip().strip('"'), media_pos=self.pos.currentData(), media_size=self.size_.value(),
                    media_volume=self.vol.value(), duration=float(self.secs.value()), media_screen=self.on_screen.isChecked(),
                    media_obs=self.on_obs.isChecked(), show_name=self.show_name.isChecked(),
                    show_amount=self.show_amount.isChecked(), show_text=self.show_text.isChecked(),
                    words=self._words)

    def _refresh(self):
        g = self.gift()
        unit = DONATE_FROM[g.donate_from][2]
        for w in (self.amount, self.exact):
            w.setVisible(bool(unit))
        self.amount.setSuffix(" " + T(unit) if unit else "")
        self.amount.setSingleStep(50_000 if g.donate_from == "toman" else 10)
        twin = next((x for x in self._others if x.same_start(g)), None)
        self.same.setText("⚠  " + T("Another gift donation has this amount. Only the first one in the list plays.") if twin else "")
        self.same.setVisible(bool(twin))
        self.size_.setEnabled(g.media_pos != "fill")
        self.size_lbl.setEnabled(g.media_pos != "fill")
        video = media_kind(g.media_path) == "video"
        self.vol.setEnabled(video)
        self.vol_lbl.setEnabled(video)
        note, colour, special = "", "#8a90a6", False
        clear = gift_file.see_through(g.media_path)
        self.on_screen.setEnabled(not clear)
        if clear:
            self.on_screen.setChecked(False)
        if g.media_path and self._problem(g):
            note, colour = self._problem(g), "#ff8a8a"
        elif g.media_path:
            try:
                if g.words:
                    note, colour, special = T("✓  With your own design of the words"), "#4ade80", True
                elif media_names.load(g.media_path):
                    note, colour, special = T("✓  It has its own places, moments and colours for the words"), "#4ade80", True
                else:
                    note = T("The words stand at the lower edge")
            except media_names.BadFile as exc:
                note, colour = T("✗ {file} can't be used: {why}").format(
                    file=os.path.basename(media_names.file_for(g.media_path)), why=exc), "#ff8a8a"
        if clear and colour != "#ff8a8a":
            note += "\n" + T("It is see-through, so it shows only on stream (OBS), not on your screen.")
        self.kinds.setExclusive(False)
        self.kind["simple"].setChecked(bool(g.media_path) and not special)
        self.kind["special"].setChecked(special)
        self.kinds.setExclusive(True)
        self.path.setVisible(bool(g.media_path))
        self.path.setToolTip(g.media_path)
        self.hint.setVisible(not g.media_path)
        self.note.setText(note)
        self.note.setStyleSheet(f"color:{colour}")
        self.note.setVisible(bool(note))
        self.text_note.setVisible(g.show_text)
        self.make.setEnabled(bool(media_kind(g.media_path)) and os.path.isfile(g.media_path))
        self.err.setText("")
        self.preview.show_gift(g)
        look = (note.count("\n") + bool(note), bool(twin), g.show_text, bool(unit))
        if look != self._look:                        # something appeared or went: fit the window to it
            self._look = look
            self._fit()

    def _fit(self):
        import theme
        self.ensurePolished()
        theme.fit_number_boxes(self)
        self._fit_screen()

    def showEvent(self, e):
        super().showEvent(e)
        self._fit()

    @staticmethod
    def _problem(g: Gift) -> str:
        if not g.media_path:
            return T("⚠  Choose a file")
        if not media_kind(g.media_path):
            return T("⚠  Not a supported picture, GIF or video file")
        if not os.path.isfile(g.media_path):
            return T("⚠  File not found")
        if not (g.media_screen or g.media_obs):
            return T("⚠  Tick 'On my screen' and/or 'On stream'")
        return ""

    def _browse(self, kind: str):
        self._refresh()                               # the button stays as it was until a file is chosen
        at = self._last or os.path.dirname(self.path.text()) or os.path.expanduser("~")
        if kind == "special":
            path, _ = QFileDialog.getOpenFileName(self, T("Choose a special donate"), at,
                                                  T("Special donate") + f" (*{gift_file.EXT} *.zip *{media_names.SUFFIX})")
        else:
            path, _ = QFileDialog.getOpenFileName(self, T("Choose a picture, GIF or video"), at, MEDIA_FILTER)
        if path:
            GiftDialog._last = os.path.dirname(path)
            self.take(os.path.normpath(path))

    def take(self, path: str):
        """Use the chosen file: a medium, a special donate in one file, or the names file next to its medium."""
        if gift_file.is_package(path):
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                path = gift_file.unpack(path)
            except gift_file.BadGift as exc:
                self.err.setText("✗  " + T(str(exc)))
                return
            finally:
                QApplication.restoreOverrideCursor()
        elif path.lower().endswith(media_names.SUFFIX):
            stem = path[:-len(media_names.SUFFIX)]
            path = next((stem + e for e in (".webm", ".mp4", ".mov", ".mkv", ".m4v", ".gif", ".webp", ".png", ".jpg")
                         if os.path.isfile(stem + e)), "")
            if not path:
                self.err.setText("✗  " + T("Its video isn't in the same folder"))
                return
        self.path.setText(path)
        self._words = None                            # a design belongs to its video
        self._refresh()

    def _design(self):
        """The donate maker: starts with the gift's own design, the file's, or the words that are ticked."""
        from donate_maker import DonateMaker
        g = self.gift()
        try:
            words = g.words or media_names.load(g.media_path)
            words = words if g.words or not words else media_names.raw_of(words)
        except media_names.BadFile:
            words = None
        d = DonateMaker(g.media_path, words, example(g), {"name": g.show_name, "amount": g.show_amount, "message": g.show_text},
                        self, g.duration, g.media_volume)
        if d.exec():
            self.use_design(d)
        d.deleteLater()

    def use_design(self, maker):
        self._words = maker.words()
        for box, kind in ((self.show_name, "name"), (self.show_amount, "amount"), (self.show_text, "message")):
            box.setChecked(bool(self._words) and maker.has(kind))
        self._refresh()

    def _try(self):
        g = self.gift()
        self.err.setText(self._problem(g))
        if not self._problem(g) and self._play:
            self._play(g)

    def _save(self):
        problem = self._problem(self.gift())
        self.err.setText(problem)
        if not problem:
            self.accept()

    def done(self, r):
        self.preview.stop()
        super().done(r)
