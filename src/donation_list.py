"""The list of all donations in the Donations tab (donation_book.py keeps them): who, how much, what happened, and Replay."""
from __future__ import annotations

import os
import time
from typing import Callable, Dict, List

from PyQt6.QtCore import QEvent, Qt, QTimer
from PyQt6.QtWidgets import (QApplication, QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu, QMessageBox,
                             QPushButton, QVBoxLayout, QWidget)

import donation_book as B
import i18n
import media_names
import theme
from gift_panel import _card, _Line, _muted
from i18n import T
from images import platform_icon

FIRST, MORE = 8, 20                    # rows at first, and with every "Show more"
MISSED = "#ffb454"

# what happened → (text, colour)
STATES = {B.PLAYED: ("Played", theme.GREEN), B.STARTED: ("Its triggers started", theme.GREEN),
          B.LOST: ("Not played", MISSED), B.NO_VIDEO: ("No gift donation for it", theme.MUTED),
          B.PAUSED: ("The triggers were paused", MISSED), B.LATE: ("Came while not connected", MISSED),
          B.NO_FILE: ("Not played: file not found", theme.RED), B.NO_OBS: ("Not played: OBS was off", theme.RED)}


def moment(ts: float, now: float = 0) -> str:
    """18:05 · Yesterday 18:05 · 2026-12-20 18:05"""
    t, day = time.localtime(ts), lambda x: time.localtime(x)[:3]
    now = now or time.time()
    clock = time.strftime("%H:%M", t)
    if t[:3] == day(now):
        return clock
    return T("Yesterday") + " " + clock if t[:3] == day(now - 86400) else time.strftime("%Y-%m-%d ", t) + clock


def _button(text: str, cb: Callable, tip: str = "") -> QPushButton:
    b = QPushButton(T(text))
    b.setProperty("noTranslate", True)
    b.setAutoDefault(False)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setToolTip(T(tip) if tip else "")
    b.clicked.connect(lambda: cb())
    return b


class Row(QFrame):
    def __init__(self, e: B.Entry, place: int, home: "DonationList"):
        """*place*: 0 = playing now, 1 … = its place in the line, -1 = neither."""
        super().__init__()
        self.e, self.place = e, place
        self.setObjectName("row")
        top = QHBoxLayout(self)
        top.setContentsMargins(10, 7, 8, 7)
        top.setSpacing(8)
        icon = QLabel()
        icon.setPixmap(platform_icon(e.platform, 20))
        icon.setFixedWidth(22)
        top.addWidget(icon)
        text = QVBoxLayout()
        text.setSpacing(1)
        name = "⁨" + (e.who or T("Someone")) + "⁩"
        lines = [("⁨" + (media_names.amount_of(e.msg()) or T("Donation")) + "⁩  ·  " + name, "font-weight:700;font-size:13px;color:#ffd23c")]
        if e.note:
            lines.append((e.note.replace("\n", " "), "color:#c5c9d8;font-size:12px"))
        for s, css in lines:
            lb = _Line(s, css, Qt.TextElideMode.ElideRight)
            lb.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute | (
                Qt.AlignmentFlag.AlignRight if i18n.LANG == "fa" else Qt.AlignmentFlag.AlignLeft))
            lb.setToolTip(s)
            text.addWidget(lb)
        word, colour = STATES.get(e.state, STATES[B.LOST])
        word = T(word)
        if place == 0:
            word, colour = T("Playing now"), "#a78bfa"
        elif place > 0:
            word, colour = T("In the line: number {n}").format(n=place), "#a78bfa"
        elif e.state == B.PLAYED and e.times > 1:
            word = T("Played {n} times").format(n=e.times)
        self.state = _Line(f"{'🧪 ' + T('Test') + '  ·  ' if e.test else ''}{moment(e.ts)}  ·  ●  {word}",
                           f"color:{colour};font-size:11px", Qt.TextElideMode.ElideRight)
        self.state.setToolTip(word + (f": {e.played}" if e.played else ""))
        text.addWidget(self.state)
        top.addLayout(text, 1)
        if place > 0:
            self.go = _button("✕  Cancel", lambda: home.on["cancel"](e.n), "Take it out of the line")
        else:
            self.go = _button("▶  Replay", lambda: home.replay(e), "Plays its gift donation again, with this donor's name and "
                                                                    "amount. It waits its turn in the line.")
            self.go.setEnabled(place != 0)
        self.go.setStyleSheet("QPushButton{padding:6px 9px;font-weight:600}" + (
            "" if e.state not in B.MISSED or place >= 0 else "QPushButton{border-color:#8b6cff;background:#2a2050}"))
        top.addWidget(self.go)
        self.more = _button("⋯", lambda: home.menu(e, self.more), "More")
        self.more.setStyleSheet("QPushButton{padding:2px 8px 6px 8px;font-size:17px;font-weight:700}")
        top.addWidget(self.more)


class DonationList(QWidget):
    """*book*; *gifts()* → the gift donations; *fits(entry)* → the one that goes with it or None; *places()* → {number: place in
    the line, 0 = playing}.  *on*: replay (entry, gift), cancel (number), card (entry)."""

    def __init__(self, book: B.DonationBook, gifts: Callable[[], List], fits: Callable, places: Callable[[], Dict[int, int]],
                 on: Dict[str, Callable]):
        super().__init__()
        self.book, self._gifts, self._fits, self._places, self.on = book, gifts, fits, places, on
        self.rows: List[Row] = []
        self._limit = FIRST
        self._soon = QTimer(self)
        self._soon.setSingleShot(True)
        self._soon.setInterval(120)
        self._soon.timeout.connect(self.rebuild)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        fr, v = _card("All donations", "📜")[:2]
        outer.addWidget(fr)
        self.wipe = _button("🗑  Clear", self._wipe_menu, "Empty this list")
        self.wipe.setStyleSheet("QPushButton{padding:5px 10px}")
        v.itemAt(0).layout().addWidget(self.wipe)
        v.addWidget(_muted("Every donation is saved here. If one wasn't shown, or nobody noticed it, click Replay: its gift "
                           "donation plays again when it is its turn."))
        r = QHBoxLayout()
        self.find = QLineEdit()
        self.find.setPlaceholderText("Search a name or message")
        self.find.setClearButtonEnabled(True)
        self.find.textChanged.connect(self._new_view)
        r.addWidget(self.find, 1)
        self.which = QComboBox()
        self.which.addItem("All")
        self.which.addItem("Not played")
        self.which.currentIndexChanged.connect(self._new_view)
        r.addWidget(self.which)
        v.addLayout(r)
        self.empty = QLabel()
        self.empty.setProperty("noTranslate", True)
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setStyleSheet("color:#8a90a6;padding:18px")
        v.addWidget(self.empty)
        self.box = QVBoxLayout()
        self.box.setSpacing(5)
        v.addLayout(self.box)
        r = QHBoxLayout()
        self.count = QLabel()
        self.count.setObjectName("muted")
        self.count.setProperty("noTranslate", True)
        r.addWidget(self.count, 1)
        self.show_more = _button("Show more", self._more)
        r.addWidget(self.show_more)
        v.addLayout(r)
        if not book.safe:
            v.addWidget(_muted("⚠ The list can't be saved right now (is another RetChat open?). It is kept until RetChat closes."))
        self.rebuild()

    # ── showing ──
    def refresh(self):
        """Something changed: shown in a moment, and only when somebody looks."""
        if self.isVisible() and not self._soon.isActive():
            self._soon.start()

    def showEvent(self, e):
        super().showEvent(e)
        self._soon.start(0)

    def _new_view(self):
        self._limit = FIRST
        self.rebuild()

    def _more(self):
        self._limit += MORE
        self.rebuild()

    def rebuild(self):
        self._soon.setInterval(120)
        find, only = self.find.text(), B.MISSED if self.which.currentIndex() else ()
        items, n, places = self.book.list(self._limit, find, only), self.book.count(find, only), self._places()
        while self.box.count():
            w = self.box.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        self.rows = [Row(e, places.get(e.n, -1), self) for e in items]
        for w in self.rows:
            self.box.addWidget(w)
        self.empty.setVisible(not items)
        self.empty.setText(T("Nothing found") if self.book.count() else "📜\n" + T("No donations yet"))
        self.count.setText(T("{k} of {n} shown").format(k=len(items), n=n) if n > len(items) else "")
        self.show_more.setVisible(n > len(items))
        self.wipe.setEnabled(self.book.count() > 0)
        if self.isVisible():                           # the page gets its new height now: else the rows look squashed for a blink
            for w in self.rows:
                w.show()
            for _ in range(6):
                QApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest.value)

    # ── doing ──
    def replay(self, e: B.Entry):
        g = self._fits(e)
        if g is not None:
            self.on["replay"](e, g)
            return
        row = next((r for r in self.rows if r.e.n == e.n), None)
        if row is not None:                            # nothing goes with this amount: choose
            self.menu(e, row.go, T("No gift donation goes with this amount. Choose what to show:"))

    def build_menu(self, e: B.Entry, title: str = "") -> QMenu:
        m = QMenu(self)
        if title:
            m.addAction(title).setEnabled(False)
        videos = m if title else m.addMenu("🎁  " + T("Play another gift donation"))
        for g in self._gifts():
            a = videos.addAction(("🎁  " if title else "") + f"{g.title()}  ·  {os.path.basename(g.media_path)}".replace("&", "&&"),
                                 lambda g=g: self.on["replay"](e, g))
            a.setEnabled(os.path.isfile(g.media_path))
        if not self._gifts():
            videos.addAction(T("No gift donations yet")).setEnabled(False)
        m.addAction("💬  " + T("Show its card in the chat again"), lambda: self.on["card"](e))
        if not title:
            if e.note:
                m.addAction("📋  " + T("Copy the message"), lambda: QApplication.clipboard().setText(e.note))
            m.addSeparator()
            m.addAction("🗑  " + T("Remove from the list"), lambda: self._remove(e))
        return m

    def menu(self, e: B.Entry, at: QWidget, title: str = ""):
        m = self.build_menu(e, title)
        m.exec(at.mapToGlobal(at.rect().bottomLeft()))
        m.deleteLater()

    def _remove(self, e: B.Entry):
        self.on["cancel"](e.n)
        self.book.remove(e.n)
        self.rebuild()

    def _wipe_menu(self):
        n, done = self.book.count(), self.book.count(states=B.DONE)
        m = QMenu(self)
        m.addAction(T("Only the ones that were played") + f"  ({done})", lambda: self.clear(True)).setEnabled(done > 0)
        m.addAction(T("All donations") + f"  ({n})", lambda: self.clear(False))
        m.exec(self.wipe.mapToGlobal(self.wipe.rect().bottomLeft()))
        m.deleteLater()

    def clear(self, done_only: bool):
        n = self.book.count(states=B.DONE if done_only else ())
        text = T("Delete {n} donation(s) from this list? This can't be undone. Nothing changes on the donation sites.").format(n=n)
        if QMessageBox.question(self, T("Clear the list"), text) == QMessageBox.StandardButton.Yes:
            self.book.clear(done_only)
            self._new_view()
