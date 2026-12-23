"""The first page of the Alerts tab: the videos that play when somebody donates, follows, subscribes, gifts subs or raids.

One "+ Add" for all of them; below it the donations (gift_panel.py), the cards of follow_panel.py, and the link for OBS.
What presses or blocks something is no alert: those are the triggers, in their own tab."""

from __future__ import annotations

from typing import Callable, Dict, List

from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton, QVBoxLayout, QWidget

from follows import EVENTS
from gift_panel import GiftList, _muted
from i18n import T, translate_tree

FOLLOWS = {"follow": "follows you", "sub": "subscribes", "gift": "gifts subs", "raid": "raids you"}


def _card() -> tuple:
    fr = QFrame()
    fr.setObjectName("secCard")
    fr.setStyleSheet("QFrame#secCard{background:#151926;border:1px solid #2a3042;border-radius:10px}"
                     "QFrame#secCard QLabel{background:transparent;border:none}")
    v = QVBoxLayout(fr)
    v.setContentsMargins(10, 10, 9, 11)
    v.setSpacing(7)
    return fr, v


def _head(v: QVBoxLayout, icon: str, title: str) -> QHBoxLayout:
    r = QHBoxLayout()
    ic = QLabel(icon)
    ic.setProperty("noTranslate", True)
    r.addWidget(ic)
    t = QLabel(title)
    t.setStyleSheet("font-weight:700;font-size:13px;color:#e6e8ef")
    r.addWidget(t)
    r.addStretch()
    v.addLayout(r)
    return r


class AlertsPage(QWidget):
    """*gift_list*: the donation videos; *cards*: the EventCards; *has(event)*: is there a video for it already?
    *on*: gift () / event (event) = the entries of "+ Add", resume () = triggers on again, copy () = the OBS link."""

    def __init__(self, gift_list: GiftList, cards: List[QWidget], has: Callable[[str], bool], on: Dict[str, Callable]):
        super().__init__()
        self._has, self.on, self.gift_list = has, on, gift_list
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(9)

        self.paused = QFrame()                                # everything is off: said here too, not only in the Triggers tab
        self.paused.setObjectName("secCard")
        self.paused.setStyleSheet("QFrame#secCard{background:#2a2213;border:1px solid #f5b942;border-radius:10px}"
                                  "QFrame#secCard QLabel{background:transparent;border:none}")
        r = QHBoxLayout(self.paused)
        r.setContentsMargins(12, 8, 8, 8)
        t = QLabel("⏸  Triggers are paused, so no alert plays.")
        t.setWordWrap(True)
        r.addWidget(t, 1)
        r.addWidget(GiftList._push("Resume", on["resume"]))
        self.paused.hide()
        v.addWidget(self.paused)

        self.add = GiftList._push("+  Add", self.open_menu, "A video for a donation, a new follower, a sub, gifted subs or a raid")
        self.add.setObjectName("primary")
        self.add.setMinimumHeight(38)
        v.addWidget(self.add)

        fr, c = _card()
        _head(c, "💰", "Donations")
        c.addWidget(gift_list)
        v.addWidget(fr)

        for w in cards:
            v.addWidget(w)

        fr, c = _card()
        _head(c, "🔗", "OBS link: Alerts")
        r = QHBoxLayout()
        self.link = QLineEdit()
        self.link.setReadOnly(True)
        self.link.setMinimumWidth(60)
        self.link.setProperty("noTranslate", True)
        self.link.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        r.addWidget(self.link, 1)
        self.copy = GiftList._push("Copy", on["copy"])
        r.addWidget(self.copy)
        c.addLayout(r)
        self.link_note = _muted("One link for all videos on this page. In OBS: Sources ▸ + ▸ Browser, paste it, and use the size of your "
                                "whole stream (e.g. 1920×1080).")
        c.addWidget(self.link_note)
        v.addWidget(fr)
        translate_tree(self)

    # ── "+ Add" ──
    def menu(self) -> QMenu:
        m = QMenu(self)
        m.setStyleSheet("QMenu{background:#1b1f2c;border:1px solid #3a4158;border-radius:10px;padding:8px 6px}"
                        "QMenu::item{padding:9px 14px;border-radius:7px;color:#e6e8ef;font-size:13px}"
                        "QMenu::item:selected{background:#7c3aed;color:white}"
                        "QMenu::item:disabled{color:#a78bfa;font-weight:700;background:transparent;padding:6px 10px 4px 10px}"
                        "QMenu::separator{height:1px;background:#2a3042;margin:7px 8px}")

        m.addAction(T("Play a video when somebody …")).setEnabled(False)
        for icon, text, there, cb in [("💰", "donates", False, self.on["gift"])] + [
                (EVENTS[ev][0], text, self._has(ev), lambda e=ev: self.on["event"](e)) for ev, text in FOLLOWS.items()]:
            m.addAction(f"   {icon}   {T(text)}" + (f"   ({T('change it')})" if there else "")).triggered.connect(lambda _=False, c=cb: c())
        return m

    def open_menu(self):
        m = self.menu()
        m.setMinimumWidth(self.add.width())
        m.exec(self.add.mapToGlobal(QPoint(0, self.add.height() + 3)))
        m.deleteLater()

    def show_paused(self, paused: bool):
        self.paused.setVisible(paused)

    def show_link(self, url: str):
        self.link.setText(url)
        self.link.setCursorPosition(0)
