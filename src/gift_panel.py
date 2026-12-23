"""Gift donations in the Alerts tab: the list, and the window that makes or changes one (gifts.py)."""

from __future__ import annotations

import os
from typing import Callable, Dict, List, Optional

from PyQt6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMenu,
                             QMessageBox, QPushButton,
                             QSizePolicy, QSpinBox, QVBoxLayout, QWidget)

import alpha_video
import gift_file
import i18n
import media_names
import placing
from binding_dialog import _ScrollDialog
from bindings import DONATE_FROM, MAX_AMOUNT
from follows import FollowVideo, example as follow_example
from gifts import MAX_GIFTS, ORDERS, Gift, Groups, clean_name, new_gift, ordered
from i18n import T, translate_tree
from media_thumb import Grab, Thumb, Thumbs, checks
from media_view import CUSTOM, MEDIA_FILTER, POSITIONS, media_kind, place

EXAMPLE_TEXT = "Keep going, you are the best!"


def example(g: Gift) -> tuple:
    """(name, amount, text) of a made-up donor (follower, sub …)."""
    if isinstance(g, FollowVideo):
        return follow_example(g.event)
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


class _Line(QLabel):
    """One line that never widens the tab: what doesn't fit becomes "…" in the middle (names often differ at the end)."""

    def __init__(self, text: str, css: str, cut=Qt.TextElideMode.ElideMiddle):
        super().__init__()
        self._text, self._cut = text, cut
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setProperty("noTranslate", True)
        self.setStyleSheet(css)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self._fit()

    def _fit(self):
        s = self.fontMetrics().elidedText(self._text, self._cut, max(40, self.width() - 2))
        self.setText("\u200f\u2068" + s + "\u2069" if i18n.LANG == "fa" else s)      # a file name stands on the right side too

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit()


def title_over(title: QWidget, rest: List[QWidget], buttons: List[QWidget]) -> QVBoxLayout:
    """A row's words: the title over the whole width, below it the other lines and next to them the buttons."""
    v = QVBoxLayout()
    v.setSpacing(1)
    v.addWidget(title)
    r = QHBoxLayout()
    r.setSpacing(2)
    text = QVBoxLayout()
    text.setSpacing(1)
    text.addStretch()
    for w in rest:
        text.addWidget(w)
    text.addStretch()
    r.addLayout(text, 1)
    for b in buttons:
        r.addWidget(b)
    v.addLayout(r)
    return v


# ── the list ──────────────────────────────────────────────────────────────────
class GiftRow(QFrame):
    """One gift.  While gifts are being selected: a tick for that, and On / Off in place of the buttons."""

    def __init__(self, g: Gift, home: "GiftList"):
        super().__init__()
        self.g, self._home = g, home
        self.setObjectName("row")
        top = QHBoxLayout(self)
        top.setContentsMargins(10, 8, 6, 8)
        top.setSpacing(8)
        self.box = QCheckBox()
        if home.picking:
            self.box.setChecked(home.is_picked(g))
            self.box.toggled.connect(lambda s: home.pick([g], s))
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.box.setChecked(g.enabled)
            self.box.setToolTip("Switch this gift donation on or off")
            self.box.toggled.connect(lambda s: home.toggle(g, s))
        top.addWidget(self.box)
        self.thumb = Thumb(g.media_path, home.thumbs, True)
        top.addWidget(self.thumb)
        found = os.path.isfile(g.media_path)
        self.lines = []
        for s, css in ((g.title(), "font-weight:700;font-size:14px;color:#ffd23c"),
                       (os.path.basename(g.media_path) if found else T("⚠  File not found"), "color:%s" % ("#e6e8ef" if found else "#ff8a8a")),
                       ("✏  " + g.says(), "color:#8a90a6;font-size:12px")):
            lb = _Line(s, css)
            lb.setToolTip(g.media_path if s == os.path.basename(g.media_path) else s)
            self.lines.append((lb, css))
        title, *rest = (lb for lb, _css in self.lines)
        on, button = home.on, home.button
        top.addLayout(title_over(title, rest, [] if home.picking else [
            button("test", "Test", lambda: on["test"](g), "Plays it in 3 s with a made-up name and amount"),
            button("edit", "Edit", lambda: on["edit"](g), "Change this gift donation (or double-click it)"),
            button("delete", "Delete", lambda: on["delete"]([g]), "Delete this gift donation")]), 1)
        self.state = QLabel()
        self.state.setProperty("noTranslate", True)
        self.state.setVisible(home.picking)
        top.addWidget(self.state)
        if home.picking:
            top.setContentsMargins(10, 8, 14, 8)
        else:
            top.setSpacing(9)
        translate_tree(self)
        self.refresh()

    def refresh(self):
        """Bright when it would play, grey when it or its group is off."""
        works, picked = self._home.groups.works(self.g), self._home.picking and self._home.is_picked(self.g)
        self.thumb.set_on(works)
        for lb, css in self.lines:
            lb.setStyleSheet(css if works else css + ";color:#6d7389")
        self.state.setText("●  " + T("on" if works else "off"))
        self.state.setStyleSheet("font-weight:600;color:%s" % ("#4ade80" if works else "#8a90a6"))
        self.setStyleSheet("QFrame#row{background:#231d3f;border:1px solid #8b6cff}" if picked else "")

    def mouseReleaseEvent(self, e):
        if self._home.picking and self.rect().contains(e.position().toPoint()):
            self.box.toggle()
        super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e):
        if not self._home.picking:
            self._home.on["edit"](self.g)


class GroupHead(QFrame):
    """The title of a group: folding, Active, how many are on, and add / rename / delete – like the triggers' groups."""

    def __init__(self, key: str, members: List[Gift], home: "GiftList"):
        super().__init__()
        self.key, self.members, self._home = key, members, home
        info, own = home.groups.get(key), not key.startswith("@")
        self.setObjectName("groupHead")
        self.setProperty("active", info["active"])
        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 5, 6, 5)
        lay.setSpacing(6)
        fold = QPushButton("▸" if info["collapsed"] and i18n.LANG != "fa" else "◂" if info["collapsed"] else "▾")
        fold.setObjectName("ghost")
        fold.setAutoDefault(False)
        fold.setCursor(Qt.CursorShape.PointingHandCursor)
        fold.setToolTip("Show / hide this group's gift donations")
        fold.clicked.connect(lambda: home.fold(key))
        lay.addWidget(fold)
        self.box = QCheckBox()
        self.box.setObjectName("groupCheck")
        self.box.setEnabled(bool(members) or not home.picking)
        if home.picking:
            self.box.clicked.connect(lambda s: home.pick(members, s))
            self.box.setToolTip("Select this whole group")
        else:
            self.box.setChecked(info["active"])
            self.box.toggled.connect(lambda s: home.activate(key, s))
            self.box.setToolTip("Active: this group's gift donations play.\nInactive: none of them plays.")
        lay.addWidget(self.box)
        name = _Line(home.groups.title(key), "font-weight:700;font-size:14px")
        name.setToolTip(home.groups.title(key))
        lay.addWidget(name, 1)
        self.count = QLabel()
        self.count.setObjectName("muted")
        self.count.setProperty("noTranslate", True)
        lay.addWidget(self.count)
        if not home.picking:
            lay.addWidget(home.button("add", "Add", lambda: home.on["add"](key), "Add a gift donation to this group"))
            if own:
                lay.addWidget(home.button("edit", "Rename", lambda: home.rename(key), "Rename group"))
                lay.addWidget(home.button("delete", "Delete", lambda: home.remove(key), "Delete group"))
        translate_tree(self)
        self.refresh()

    def refresh(self):
        n = len(self.members)
        if self._home.picking:
            k = sum(self._home.is_picked(g) for g in self.members)
            self.box.setChecked(bool(n) and k == n)
            self.count.setText(T("{k} of {n} selected").format(k=k, n=n))
        else:
            self.count.setText(T("{k} of {n} on").format(k=sum(self._home.groups.works(g) for g in self.members), n=n))

    def mouseDoubleClickEvent(self, _):
        self._home.fold(self.key)


class GiftList(QWidget):
    """The gift donations, group by group.

    *gifts()* → the app's list, *groups()* → its gifts.Groups; *on*: add (group key or None) / edit (gift) / test (gift) /
    delete (gifts), order (key of ORDERS), changed () after something here changed them, and log (text)."""

    def __init__(self, gifts: Callable[[], List[Gift]], groups: Callable[[], Groups], on: Dict[str, Callable], action_button):
        super().__init__()
        self.thumbs = Thumbs(self)
        self._gifts, self._groups, self.on, self.button = gifts, groups, on, action_button
        self.picking, self._picked = False, set()               # selecting; the id() of the selected gifts
        self.rows: List[GiftRow] = []
        self.heads: List[GroupHead] = []
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        v.addWidget(_muted("Give one amount its own special video. When somebody donates that amount, it plays – with the "
                           "donor's name, the amount and their text on it, as you choose."))
        self.bar = QWidget()
        r = QHBoxLayout(self.bar)
        r.setContentsMargins(0, 0, 0, 0)
        self.select = self._push("☑  Select", lambda: self.set_picking(True), "Switch on or off, move or delete several at once")
        r.addWidget(self.select)
        self.more = self._push("+  New group", self.new_group, "Your own group, for example for one stream or event")
        r.addWidget(self.more)
        self.order = QComboBox()
        for k, t in ORDERS.items():
            self.order.addItem(t, k)
        self.order.setToolTip("Only how the list looks. Which video plays is decided by the amount.")
        self.order.currentIndexChanged.connect(self._reorder)
        self.order.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        r.addWidget(self.order, 1)
        v.addWidget(self.bar)
        v.addWidget(self._pick_bar())

        self.empty = QLabel("🎁\n" + T("No gift donations yet"))
        self.empty.setProperty("noTranslate", True)
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setStyleSheet("color:#8a90a6;font-size:13px;padding:12px;border:1px dashed #2a3042;border-radius:10px")
        v.addWidget(self.empty)
        self.add = self._push("+  Add a video for a donation", lambda: on["add"](None))     # only while there is none: later "+ Add" is enough
        v.addWidget(self.add)
        self.box = QVBoxLayout()
        self.box.setSpacing(6)
        v.addLayout(self.box)
        self.rebuild()

    @staticmethod
    def _push(text: str, cb: Callable, tip: str = "") -> QPushButton:
        b = QPushButton(text)
        b.setAutoDefault(False)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setToolTip(tip)
        b.clicked.connect(lambda: cb())
        return b

    def _pick_bar(self) -> QFrame:
        self.pickbar = QFrame()
        self.pickbar.setObjectName("secCard")
        self.pickbar.setStyleSheet("QFrame#secCard{background:#1b1733;border:1px solid #8b6cff;border-radius:10px}"
                                   "QFrame#secCard QLabel{background:transparent;border:none}QPushButton{padding:6px 7px}")
        v = QVBoxLayout(self.pickbar)
        v.setContentsMargins(10, 9, 10, 10)
        v.setSpacing(8)
        r = QHBoxLayout()
        r.setSpacing(6)
        self.chosen = QLabel()
        self.chosen.setProperty("noTranslate", True)
        self.chosen.setStyleSheet("font-weight:700;font-size:13px")
        r.addWidget(self.chosen, 1)
        self.all = self._push("Select all", self._all)
        r.addWidget(self.all)
        self.only = self._push("Only…", self._menu_only, "Select the ones of one platform, or those that are on or off")
        r.addWidget(self.only)
        r.addWidget(self._push("Done", lambda: self.set_picking(False)))
        v.addLayout(r)
        r = QHBoxLayout()
        r.setSpacing(6)
        self.acts = [self._push("✓  Turn on", lambda: self.turn(True)), self._push("✕  Turn off", lambda: self.turn(False)),
                     self._push("📁  Move…", self._menu_move, "Put them into a group"),
                     self._push("🗑  Delete", lambda: self.on["delete"](self.picked()))]
        for b in self.acts:
            r.addWidget(b, 1)
        v.addLayout(r)
        return self.pickbar

    # ── the list ──
    @property
    def groups(self) -> Groups:
        return self._groups()

    def set_order(self, key: str):
        """The saved choice."""
        self.order.blockSignals(True)
        self.order.setCurrentIndex(max(0, self.order.findData(key)))
        self.order.blockSignals(False)
        self.rebuild()

    def _reorder(self):
        self.rebuild()
        self.on["order"](self.order.currentData())

    def rebuild(self):
        while self.box.count():
            w = self.box.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        items, groups = self._gifts(), self.groups
        self._picked &= {id(g) for g in items}
        if len(items) < 2:
            self.picking = False
        self.rows, self.heads = [], []
        for key in groups.keys(items):
            members = [g for g in items if groups.key(g) == key]
            head = GroupHead(key, members, self)
            self.heads.append(head)
            self.box.addWidget(head)
            if groups.get(key)["collapsed"]:
                continue
            for w in [GiftRow(g, self) for g in ordered(members, self.order.currentData())] or [self._hint()]:
                if isinstance(w, GiftRow):
                    self.rows.append(w)
                holder = QWidget()                              # rows stand a little in, under their group
                h = QHBoxLayout(holder)
                h.setContentsMargins(10, 0, 0, 0)
                h.addWidget(w)
                self.box.addWidget(holder)
        self.empty.setVisible(not items and not self.heads)
        self.add.setVisible(not items)
        self.bar.setVisible(bool(items) and not self.picking)
        self.select.setVisible(len(items) > 1)
        self.order.setVisible(len(items) > 1)
        self.pickbar.setVisible(self.picking)
        self._refresh()
        if self.isVisible():                                    # the page gets its new height now, not a moment later:
            for i in range(self.box.count()):                   # else the rows look squashed for a blink
                self.box.itemAt(i).widget().show()
            for _ in range(6):
                QApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest.value)

    @staticmethod
    def _hint() -> QLabel:
        lb = _muted("No gift donations in this group yet. Click Add on the group, or select some and move them here.")
        lb.setText(T(lb.text()))
        lb.setProperty("noTranslate", True)
        return lb

    def _refresh(self):
        """Colours and numbers, after a change that leaves the list as it is."""
        for w in (*self.rows, *self.heads):
            w.refresh()
        n = len(self._picked)
        self.chosen.setText(T("{n} selected").format(n=n))
        self.all.setText(T("Select none" if n and n == len(self._gifts()) else "Select all"))
        for b in self.acts:
            b.setEnabled(n > 0)

    def _changed(self):
        self.rebuild()
        self.on["changed"]()

    def toggle(self, g: Gift, on: bool):
        g.enabled = on
        self._refresh()
        self.on["changed"]()

    # ── groups ──
    def fold(self, key: str):
        info = self.groups.get(key)
        info["collapsed"] = not info["collapsed"]
        self._changed()

    def activate(self, key: str, on: bool):
        self.groups.get(key)["active"] = on
        self.on["log"](T("Group '{name}' activated" if on else "Group '{name}' deactivated").format(name=self.groups.title(key)))
        self._changed()

    def _ask_name(self, title: str, old: str = "") -> str:
        name, ok = QInputDialog.getText(self, T(title), T("Group name (e.g. Kick stream, Friday event):"), text=old)
        name = clean_name(name) if ok else ""
        if name and name != old and name in self.groups.own():
            QMessageBox.information(self, T(title), T("A group called '{name}' already exists.").format(name=name))
            return ""
        return "" if name == old else name

    def new_group(self) -> str:
        name = self._ask_name("New group")
        if name:
            self.groups.get(name)
            self._changed()
        return name

    def rename(self, key: str):
        name = self._ask_name("Rename group", key)
        if name:
            self.groups.rename(key, name, self._gifts())
            self._changed()

    def remove(self, key: str):
        n = sum(g.group == key for g in self._gifts())
        text = (T("Delete the group '{name}'? Its {n} gift donation(s) stay: they go back to the group of their platform.")
                if n else T("Delete the empty group '{name}'?")).format(name=key, n=n)
        if QMessageBox.question(self, T("Delete group"), text) == QMessageBox.StandardButton.Yes:
            self.groups.remove(key, self._gifts())
            self._changed()

    # ── several at once ──
    def set_picking(self, on: bool):
        self.picking, self._picked = on, set()
        self.rebuild()

    def is_picked(self, g: Gift) -> bool:
        return id(g) in self._picked

    def picked(self) -> List[Gift]:
        return [g for g in self._gifts() if id(g) in self._picked]

    def pick(self, gifts: List[Gift], on: bool = True, only: bool = False):
        if only:
            self._picked.clear()
        for g in gifts:
            (self._picked.add if on else self._picked.discard)(id(g))
        for r in self.rows:
            r.box.blockSignals(True)
            r.box.setChecked(self.is_picked(r.g))
            r.box.blockSignals(False)
        self._refresh()

    def _all(self):
        items = self._gifts()
        self.pick(items, len(self._picked) < len(items))

    def turn(self, on: bool):
        self.groups.turn(self.picked(), on, self._gifts())
        self._changed()

    def move(self, key: str):
        """The selected ones into this group ("" = the group of their platform)."""
        for g in self.picked():
            g.group = key
        self._changed()

    def _menu_only(self):
        m, items, works = QMenu(self), self._gifts(), self.groups.works
        for k in DONATE_FROM:
            some = [g for g in items if g.donate_from == k]
            if some:
                m.addAction(f"{Groups.title('@' + k)}  ({len(some)})", lambda s=some: self.pick(s, only=True))
        m.addSeparator()
        for text, some in (("The ones that are on", [g for g in items if works(g)]),
                           ("The ones that are off", [g for g in items if not works(g)])):
            m.addAction(f"{T(text)}  ({len(some)})", lambda s=some: self.pick(s, only=True)).setEnabled(bool(some))
        m.exec(self.only.mapToGlobal(self.only.rect().bottomLeft()))
        m.deleteLater()

    def _menu_move(self):
        m = QMenu(self)
        m.addAction(T("The group of its platform"), lambda: self.move(""))
        for k in self.groups.own():
            m.addAction("📁  " + k.replace("&", "&&"), lambda k=k: self.move(k))
        m.addSeparator()
        m.addAction(T("+  New group"), self._move_to_new)
        b = self.acts[2]
        m.exec(b.mapToGlobal(b.rect().bottomLeft()))
        m.deleteLater()

    def _move_to_new(self):
        name = self.new_group()
        if name:
            self.move(name)


# ── what viewers will see ─────────────────────────────────────────────────────
class Preview(QWidget):
    """One moment of the picture or video on a small 16:9 stream, with the words over it.  The mouse moves it (drag it) and
    sizes it (drag a corner, or the wheel): *placed* tells the new size, position and middle."""
    placed = pyqtSignal(int, str, float, float)
    FULL = QRectF(0, 0, 1920, 1080)
    CORNERS = {"tl": (0, 0), "tr": (1, 0), "bl": (0, 1), "br": (1, 1)}

    def __init__(self):
        super().__init__()
        self.setFixedHeight(286)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self._img: Optional[QImage] = None
        self._names = None
        self._data: Optional[dict] = None
        self._path, self._at, self._size, self._pos, self._xy = "", 1.0, 60, "center", (0.5, 0.5)
        self._words: Optional[dict] = None
        self._grabber: Optional[Grab] = None
        self._hold: Optional[tuple] = None                               # (corner or "move", where the mouse began, the place then)
        self._lines: List[tuple] = []                                    # what it sticks to right now
        self._before = (60, CUSTOM, 0.5, 0.5)                            # the place a double-click goes back to

    def show_gift(self, g: Gift):
        if g.media_path != self._path or g.words is not self._words:
            self._path, self._words = g.media_path, g.words
            self._at = self._moment(g)
            self._grab()
        self._data = names_for(g, *example(g))[0]
        self._names = media_names.NamePainter(self._data) if self._data else None
        if self._hold is None:
            self._size, self._pos, self._xy = g.media_size, g.media_pos, (g.media_x, g.media_y)
        self.update()

    # ── the mouse ──
    def _stage(self) -> QRectF:
        h = self.height() - 2.0
        w = min(self.width() - 2.0, h * 16 / 9)
        return QRectF((self.width() - w) / 2, 1, w, w * 9 / 16)

    def _wh(self) -> tuple:
        return (self._img.width(), self._img.height()) if self._img is not None and not self._img.isNull() else (0, 0)

    def where(self) -> QRectF:
        """Where it is on a 1920 × 1080 stream."""
        return place(self.FULL, *self._wh(), self._size, self._pos, *self._xy)

    def _dot(self, r: QRectF, c: str) -> QPointF:
        """The middle of a corner's handle: always on the stream, so it can be caught."""
        x, y = self.CORNERS[c]
        in_ = 28.0
        return QPointF(max(in_, min(1920 - in_, r.right() if x else r.left())), max(in_, min(1080 - in_, r.bottom() if y else r.top())))

    def _at_mouse(self, e) -> QPointF:
        st = self._stage()
        return (e.position() - st.topLeft()) * (1920 / st.width())

    def _what(self, at: QPointF) -> str:
        """"tl" … "br", "move" or "" at this point."""
        if not self._wh()[0]:
            return ""
        r = self.where()
        near = min(((at - self._dot(r, c)).manhattanLength(), c) for c in self.CORNERS)
        return near[1] if near[0] < 80 else "move" if r.contains(at) else ""

    def _put(self, size: int, pos: str, x: float, y: float):
        if pos == CUSTOM and size == 100 and abs(x - 0.5) < 1e-6 and abs(y - 0.5) < 1e-6:
            pos = "fill"
        self._size, self._pos, self._xy = size, pos, (x, y)
        self.update()
        self.placed.emit(size, pos, x, y)

    def own(self) -> tuple:
        """The place now, as an own one: (size, x, y)."""
        return (100 if self._pos == "fill" else self._size, *placing.middle(self.FULL, self.where()))

    def mousePressEvent(self, e):
        what = self._what(self._at_mouse(e)) if e.button() == Qt.MouseButton.LeftButton else ""
        if what:
            self._hold = (what, self._at_mouse(e), self.where())
            self._look(what)

    def mouseMoveEvent(self, e):
        at = self._at_mouse(e)
        if self._hold is None:
            self._look(self._what(at))
            return
        what, start, r = self._hold
        free = bool(e.modifiers() & Qt.KeyboardModifier.AltModifier)     # Alt: it sticks to nothing
        if what == "move":
            if self._pos != CUSTOM and (at - start).manhattanLength() < 12:
                return                                                   # only a click
            xy, self._lines = placing.moved(self.FULL, r, at - start, not free)
            self._put(self.own()[0], CUSTOM, *xy)
        else:
            x, y = self.CORNERS[what]
            corner = QPointF(r.right() if x else r.left(), r.bottom() if y else r.top())
            size, xy = placing.resized(self.FULL, r, what, corner + at - start, *self._wh(), not free)
            self._put(size, CUSTOM, *xy)

    def mouseReleaseEvent(self, e):
        self._hold, self._lines = None, []
        self._look(self._what(self._at_mouse(e)))
        self.update()

    def mouseDoubleClickEvent(self, e):
        if not self._what(self._at_mouse(e)):
            return
        if self._pos == "fill":
            self._put(*self._before)
        else:
            self._before = (self._size, self._pos, *self._xy)
            self._put(100, "fill", 0.5, 0.5)

    def wheelEvent(self, e):
        e.accept()
        if self._wh()[0] and self._hold is None and e.angleDelta().y():
            self._grow(3 if e.angleDelta().y() > 0 else -3)

    def _grow(self, by: int):
        size, x, y = self.own()
        self._put(max(placing.LEAST, min(placing.MOST, size + by)), CUSTOM, x, y)

    def keyPressEvent(self, e):
        step = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0), Qt.Key.Key_Up: (0, -1), Qt.Key.Key_Down: (0, 1)}.get(e.key())
        grow = {Qt.Key.Key_Plus: 1, Qt.Key.Key_Equal: 1, Qt.Key.Key_Minus: -1}.get(e.key())
        if not self._wh()[0] or not (step or grow):
            super().keyPressEvent(e)
        elif grow:
            self._grow(grow)
        else:
            size, x, y = self.own()
            self._put(size, CUSTOM, max(0.0, min(1.0, x + step[0] / 192)), max(0.0, min(1.0, y + step[1] / 108)))

    def _look(self, what: str):
        shapes = {"": Qt.CursorShape.ArrowCursor, "move": Qt.CursorShape.SizeAllCursor, "tl": Qt.CursorShape.SizeFDiagCursor,
                  "br": Qt.CursorShape.SizeFDiagCursor, "tr": Qt.CursorShape.SizeBDiagCursor, "bl": Qt.CursorShape.SizeBDiagCursor}
        self.setCursor(shapes[what])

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
        if os.path.isfile(self._path):
            self._grabber = Grab(self._path, self._at, lambda img, _ms: self._show(img), self, first=self._show)

    def _show(self, img: Optional[QImage]):
        if img is not None:
            self._img = img
            self.update()

    def stop(self):
        grab, self._grabber = self._grabber, None
        if grab is not None:
            try:
                grab.stop()
            except RuntimeError:                                         # it is done and gone
                pass

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        r = self._stage()
        clip = QPainterPath()
        clip.addRoundedRect(r, 9, 9)
        p.fillPath(clip, QColor("#0a0d15"))
        p.setClipPath(clip)
        full = self.FULL
        p.save()
        p.translate(r.topLeft())
        p.scale(r.width() / 1920, r.width() / 1920)
        if self._img is not None and not self._img.isNull():
            to = self.where()
            if self._img.hasAlphaChannel():
                checks(p, to.intersected(full), 60)
            p.drawImage(to, self._img)
            if self._names is not None:
                self._names.paint(p, to, full, 5.0 if self._data["auto"] else self._at)
            self._frame(p, to)
        p.restore()
        p.setClipping(False)
        if self._img is None or self._img.isNull():
            p.setPen(QColor("#8a90a6"))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, T("Choose a video – you see here how it will look"))
        p.setPen(QColor("#2a3042"))
        p.drawPath(clip)
        p.end()


    def _frame(self, p: QPainter, to: QRectF):
        """The edge of the video with its four handles, the lines it sticks to, and its size while it changes."""
        p.setBrush(Qt.BrushStyle.NoBrush)
        for axis, at in self._lines:
            p.setPen(QPen(QColor("#34d399"), 5, Qt.PenStyle.DashLine))
            at = max(3.0, min((1920 if axis == "x" else 1080) - 3.0, at))
            p.drawLine(*((QPointF(at, 0), QPointF(at, 1080)) if axis == "x" else (QPointF(0, at), QPointF(1920, at))))
        edge = to.intersected(self.FULL.adjusted(4, 4, -4, -4))
        p.setPen(QPen(QColor(0, 0, 0, 120), 9))
        p.drawRect(edge)
        p.setPen(QPen(QColor("#a78bfa"), 5))
        p.drawRect(edge)
        p.setPen(QPen(QColor("#7c5cff"), 6))
        p.setBrush(QColor("white"))
        for c in self.CORNERS:
            p.drawEllipse(self._dot(to, c), 19, 19)
        if self._hold is None:
            return
        f = p.font()
        f.setPixelSize(46)
        f.setBold(True)
        p.setFont(f)
        p.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        text = f"{self.own()[0]} %"
        box = QRectF(0, 0, p.fontMetrics().horizontalAdvance(text) + 48, 70)
        box.moveCenter(QPointF(max(box.width() / 2 + 40, min(1880 - box.width() / 2, to.center().x())), max(80.0, min(1000.0, to.center().y()))))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(12, 14, 22, 215))
        p.drawRoundedRect(box, 35, 35)
        p.setPen(QColor("white"))
        p.drawText(box, Qt.AlignmentFlag.AlignCenter, text)


# ── making and changing one ───────────────────────────────────────────────────
class GiftDialog(_ScrollDialog):
    _last = ""                                        # the folder of the file chosen last
    TITLE = "Gift donation"

    def __init__(self, g: Optional[Gift], parent=None, others: Optional[List[Gift]] = None, play: Optional[Callable] = None,
                 start: Optional[dict] = None, groups: Optional[List[str]] = None, live: Optional[Callable] = None):
        """*others*: the other gifts that play (for the "already used" note); *play(gift)*: the Play button; *start*: how
        a new one differs from the usual; *groups*: the streamer's own groups; *live(gift)*: the gift of the Play button was moved or sized."""
        super().__init__(parent)
        self._halves: Dict[str, bool] = {}            # see-through videos: can they show on the screen?
        self._others, self._play, self._enabled = list(others or []), play, g.enabled if g else True
        self.setWindowTitle(self.TITLE)
        self._own = list(groups or [])
        self._live, self._played = live, None
        self._xy = (0.5, 0.5)                         # the own place of the video, see placing.py
        self._build()
        self._load(g or new_gift(**(start or {})))
        translate_tree(self)
        self._guard_wheel()
        self._look = None
        self._soon = QTimer(self)                     # after the last change: preview and notes
        self._soon.setSingleShot(True)
        self._soon.timeout.connect(self._refresh)
        self.size_.valueChanged.connect(lambda _: self._follow())
        for w in self.findChildren(QWidget):
            for sig in ("textChanged", "valueChanged", "currentIndexChanged", "toggled"):
                if isinstance(w, (QLineEdit, QSpinBox, QComboBox, QCheckBox)) and hasattr(w, sig):
                    getattr(w, sig).connect(lambda *_: self._soon.start(60))
        self._refresh()

    def _build(self):
        root = self._make_body(540)
        root.setSpacing(10)
        self.preview = Preview()
        self.preview.placed.connect(self._placed)
        self.layout().insertWidget(0, self.preview)
        self.layout().insertWidget(1, self._place_row())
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
        self.exact.addItem("this amount or more", False)      # what a new one starts with
        self.exact.addItem("exactly this amount", True)
        r.addWidget(self.exact, 1)
        v.addLayout(r)
        self.group = QComboBox()
        self.group.addItem(T("The group of its platform"), "")
        for k in self._own:
            self.group.addItem("📁  " + k, k)
        self.group.setProperty("noTranslate", True)
        row = QWidget()
        r = QHBoxLayout(row)
        r.setContentsMargins(0, 0, 0, 0)
        r.addWidget(QLabel("Group"))
        r.addWidget(self.group, 1)
        row.setVisible(bool(self._own))
        v.addWidget(row)
        self.same = _muted()
        self.same.setProperty("noTranslate", True)
        self.same.setStyleSheet("color:#fbbf24")
        v.addWidget(self.same)
        root.addWidget(fr)
        self.when = fr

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
        self.on_obs = QCheckBox("On stream (OBS)")
        self.on_obs.setToolTip("Shows on the page of the \"Alerts\" link (OBS tab). If that one isn't in OBS, the \"Rain + media\" page shows it.")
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

    def _place_row(self) -> QWidget:
        """Under the picture: how the mouse works, and the same in numbers."""
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(18, 0, 18, 2)
        v.setSpacing(6)
        tip = _muted("🖱  Drag the video to move it, drag a corner to change its size. Double-click it for the whole screen.")
        tip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(tip)
        r = QHBoxLayout()
        r.addWidget(QLabel("Position"))
        self.pos = QComboBox()
        for k, t in {**POSITIONS, CUSTOM: "✋  My own place"}.items():
            self.pos.addItem(t, k)
        self.pos.setToolTip("Arrow keys move the video in small steps, the mouse wheel changes its size (click the video first)")
        self.pos.activated.connect(self._pos_chosen)
        r.addWidget(self.pos, 1)
        r.addSpacing(6)
        self.size_lbl = QLabel("Size")
        r.addWidget(self.size_lbl)
        self.size_ = QSpinBox()
        self.size_.setRange(placing.LEAST, 100)
        self.size_.setSuffix(" %")
        r.addWidget(self.size_)
        v.addLayout(r)
        self._last_pos = "fill"
        return w

    def _placed(self, size: int, pos: str, x: float, y: float):
        """The mouse moved or sized it."""
        self._show_place(size, pos, x, y)
        self._soon.start(60)
        self._follow()

    def _show_place(self, size: int, pos: str, x: float, y: float):
        self._xy, self._last_pos = (x, y), pos
        size = 100 if pos == "fill" else size
        self.size_.setMaximum(placing.MOST if pos == CUSTOM else 100)
        for w, set_ in ((self.pos, lambda: self.pos.setCurrentIndex(max(0, self.pos.findData(pos)))), (self.size_, lambda: self.size_.setValue(size))):
            w.blockSignals(True)
            set_()
            w.blockSignals(False)

    def _pos_chosen(self, _i: int):
        pos, size = self.pos.currentData(), self.size_.value()
        if pos == CUSTOM and self._last_pos != CUSTOM:                   # starts where it is now
            size, *self._xy = self.preview.own() if self.preview.where().width() else (size, 0.5, 0.5)
        elif self._last_pos == "fill" and pos != "fill" and size == 100:
            size = 60                                                    # a whole-screen video in a corner is still whole-screen
        self._show_place(min(size, 100) if pos != CUSTOM else size, pos, *self._xy)
        self._soon.start(60)
        self._follow()

    def _follow(self):
        """What the Play button started moves along at once."""
        if self._played is None or self._live is None:
            return
        if not getattr(self, "_step", None):
            self._step = QTimer(self)                                    # not more often than this
            self._step.setSingleShot(True)
            self._step.setInterval(35)
            self._step.timeout.connect(self._tell)
        if not self._step.isActive():
            self._step.start()

    def _tell(self):
        g, now = self._played, self.gift()
        g.media_size, g.media_pos, g.media_x, g.media_y = now.media_size, now.media_pos, now.media_x, now.media_y
        self._live(g)

    def _load(self, g: Gift):
        self._name, self._words = g.name, g.words
        self.don_from.setCurrentIndex(self.don_from.findData(g.donate_from))
        self.amount.setValue(max(1, g.min_amount))
        self.exact.setCurrentIndex(self.exact.findData(bool(g.exact_amount)))
        self.group.setCurrentIndex(max(0, self.group.findData(g.group)))
        self.path.setText(g.media_path)
        self._show_place(g.media_size, g.media_pos, g.media_x, g.media_y)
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
                    media_x=self._xy[0], media_y=self._xy[1],
                    media_volume=self.vol.value(), duration=float(self.secs.value()), media_screen=self.on_screen.isChecked(),
                    media_obs=self.on_obs.isChecked(), show_name=self.show_name.isChecked(),
                    show_amount=self.show_amount.isChecked(), show_text=self.show_text.isChecked(),
                    words=self._words, group=self.group.currentData())

    def _refresh(self):
        g = self.gift()
        unit = DONATE_FROM[g.donate_from][2]
        for w in (self.amount, self.exact):
            w.setVisible(bool(unit))
        self.amount.setSuffix(" " + T(unit) if unit else "")
        self.amount.setSingleStep(50_000 if g.donate_from == "toman" else 10)
        twin = next((x for x in self._others if x.same_start(g)), None)
        self.same.setText("⚠  " + T("Another gift donation has this amount. Only the one you added first plays.") if twin else "")
        self.same.setVisible(bool(twin))
        self.size_.setEnabled(g.media_pos != "fill")
        self.size_lbl.setEnabled(g.media_pos != "fill")
        video = media_kind(g.media_path) == "video"
        self.vol.setEnabled(video)
        self.vol_lbl.setEnabled(video)
        note, colour, special = "", "#8a90a6", False
        clear = alpha_video.see_through(g.media_path)
        only_obs = clear and not self._half(g.media_path)
        self.on_screen.setEnabled(not only_obs)
        if only_obs:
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
            note += "\n" + (T("It is see-through, and RetChat can show this kind only on stream (OBS), not on your screen.") if only_obs
                            else T("It is see-through: your game or stream shows behind it."))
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

    def _half(self, path: str) -> bool:
        """Can this see-through video play on the screen?  Gets its other half ready, so the first donation needn't wait."""
        if self._halves.get(path) is None:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                alpha_video.alpha_file(path)
                self._halves[path] = True
            except (ValueError, OSError):
                self._halves[path] = False
            finally:
                QApplication.restoreOverrideCursor()
        return self._halves[path]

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
        self._maker_opened(d)
        if d.exec():
            self.use_design(d)
        d.deleteLater()

    def _maker_opened(self, maker):
        """For windows that offer less (follow_panel.py)."""

    def use_design(self, maker):
        self._words = maker.words()
        for box, kind in ((self.show_name, "name"), (self.show_amount, "amount"), (self.show_text, "message")):
            box.setChecked(bool(self._words) and maker.has(kind))
        self._refresh()

    def _try(self):
        g = self.gift()
        self.err.setText(self._problem(g))
        if not self._problem(g) and self._play:
            self._played = g
            self._play(g)

    def _save(self):
        problem = self._problem(self.gift())
        self.err.setText(problem)
        if not problem:
            self.accept()

    def done(self, r):
        self.preview.stop()
        super().done(r)
