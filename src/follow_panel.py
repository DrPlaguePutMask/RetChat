"""The videos for new followers, subs, gifted subs and raids in the Alerts tab: a card with one row for each, and the window
that makes or changes one (follows.py)."""

from __future__ import annotations

import os
from typing import Callable, Dict

from PyQt6.QtWidgets import QCheckBox, QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout

from follows import EVENTS, MOST, SPAN, WAITING, FollowVideo, new_video
from gift_panel import GiftDialog, GiftList, _Line, _muted, title_over
from i18n import T, translate_tree
from media_thumb import Thumb, Thumbs

SAYS = {"follow": "Somebody follows you", "sub": "Somebody subscribes or becomes a member", "gift": "Somebody gifts subs to others",
        "raid": "Another streamer sends their viewers to you"}
WHERE = {"follow": "Kick and Twitch: works when a bot in your chat writes \"Thanks for the follow @name\" (KickBot, BotRix, "
                   "StreamElements …). Aparat: works by itself. YouTube and OneFa don't tell RetChat who follows.",
         "sub": "Works by itself, no bot needed. Subs and gifted subs: every site that has them. Raids: Twitch and Kick."}
RULES = {"follow": "Everybody gets it once in 30 days. Donations always go first. At most {wait} followers wait, and at most {most} "
                   "videos play in {min} minutes, so fake follows can't fill your stream.",
         "sub": "Donations always go first, then subs and gifted subs, then raids, then followers. Somebody who gifts many subs gets "
                "one video, not one for every sub."}


class EventCard(QFrame):
    """One row for each of *events* (keys of follows.EVENTS).  *video(event)* → its FollowVideo; *on*: edit (event) /
    delete (event) / test (event) / changed (event)."""

    def __init__(self, title: str, icon: str, events, video: Callable[[str], FollowVideo], on: Dict[str, Callable], action_button):
        super().__init__()
        self.events, self._video, self.on, self.button = tuple(events), video, on, action_button
        self.thumbs = Thumbs(self)
        self.rows: Dict[str, QFrame] = {}
        self.switches: Dict[str, QCheckBox] = {}
        self._shows: Dict[str, tuple] = {}
        self.setObjectName("secCard")
        self.setStyleSheet("QFrame#secCard{background:#151926;border:1px solid #2a3042;border-radius:10px}"
                           "QFrame#secCard QLabel{background:transparent;border:none}")
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 10, 10, 10)
        v.setSpacing(7)
        head = QHBoxLayout()
        ic = QLabel(icon)
        ic.setProperty("noTranslate", True)
        head.addWidget(ic)
        t = QLabel(title)
        t.setStyleSheet("font-weight:700;font-size:13px;color:#e6e8ef")
        head.addWidget(t)
        head.addStretch()
        v.addLayout(head)
        self.box = QVBoxLayout()
        self.box.setSpacing(6)
        v.addLayout(self.box)
        v.addWidget(_muted(WHERE[self.events[0]]))
        self.setToolTip(T(RULES[self.events[0]]).format(wait=WAITING, most=MOST, min=round(SPAN / 60)))
        translate_tree(self)
        self.rebuild()

    def rebuild(self):
        while self.box.count():
            w = self.box.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        self.rows, self.switches, self._shows = {}, {}, {}
        for ev in self.events:
            self.rows[ev] = self._row(ev) if self._video(ev).media_path else self._choose(ev)
            self.box.addWidget(self.rows[ev])
            self._refresh(ev)

    def _frame(self, ev: str) -> tuple:
        fr = QFrame()
        fr.setObjectName("row")
        fr.mouseDoubleClickEvent = lambda _e: self.on["edit"](ev)
        r = QHBoxLayout(fr)
        r.setContentsMargins(10, 8, 6, 8)
        r.setSpacing(2)
        return fr, r

    def _choose(self, ev: str) -> QFrame:
        """No video yet: what it is, and the button that adds one."""
        fr, r = self._frame(ev)
        r.setContentsMargins(12, 8, 10, 8)
        r.setSpacing(10)
        ic = QLabel(EVENTS[ev][0])
        ic.setProperty("noTranslate", True)
        ic.setStyleSheet("font-size:20px")
        r.addWidget(ic)
        text = QVBoxLayout()
        text.setSpacing(1)
        t = QLabel(EVENTS[ev][1])
        t.setStyleSheet("font-weight:700")
        text.addWidget(t)
        lb = _muted(SAYS[ev])
        lb.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        text.addWidget(lb)
        r.addLayout(text, 1)
        r.addWidget(GiftList._push("+  Add a video", lambda: self.on["edit"](ev)))
        translate_tree(fr)
        return fr

    def _row(self, ev: str) -> QFrame:
        g = self._video(ev)
        fr, r = self._frame(ev)
        sw = self.switches[ev] = QCheckBox()
        sw.setChecked(g.enabled)
        sw.setToolTip("Switch this video on or off")
        sw.toggled.connect(lambda on: self._toggle(ev, on))
        r.addWidget(sw)
        r.addSpacing(6)
        thumb = Thumb(g.media_path, self.thumbs, True)
        r.addWidget(thumb)
        r.addSpacing(8)
        found, lines = os.path.isfile(g.media_path), []
        for s, css in ((EVENTS[ev][0] + "  " + T(EVENTS[ev][1]), "font-weight:700;font-size:14px;color:#ffd23c"),
                       (os.path.basename(g.media_path) if found else T("⚠  File not found"), "color:%s" % ("#e6e8ef" if found else "#ff8a8a")),
                       ("✏  " + g.says(), "color:#8a90a6;font-size:12px")):
            lb = _Line(s, css)
            lb.setToolTip(g.media_path)
            lines.append((lb, css))
        title, *rest = (lb for lb, _css in lines)
        r.addLayout(title_over(title, rest, [
            self.button("test", "Test", lambda: self.on["test"](ev), "Plays it in 3 s with a made-up name"),
            self.button("edit", "Edit", lambda: self.on["edit"](ev), "Change this video (or double-click it)"),
            self.button("delete", "Delete", lambda: self.on["delete"](ev), "Take this video away")]), 1)
        self._shows[ev] = (thumb, lines)
        translate_tree(fr)
        return fr

    def _toggle(self, ev: str, on: bool):
        self._video(ev).enabled = on
        self._refresh(ev)
        self.on["changed"](ev)

    def _refresh(self, ev: str):
        """Bright when it would play, grey when it is off."""
        if ev in self._shows:
            thumb, lines = self._shows[ev]
            on = self._video(ev).works()
            thumb.set_on(on)
            for lb, css in lines:
                lb.setStyleSheet(css if on else css + ";color:#6d7389")


class FollowDialog(GiftDialog):
    """The window of a gift donation without what is about donations.  *event*: a key of follows.EVENTS."""

    def __init__(self, g: FollowVideo, *args, **kw):
        self.event = g.event
        self.TITLE = EVENTS[g.event][1]
        super().__init__(g, *args, **kw)

    def _build(self):
        super()._build()
        _icon, _title, number, text, _rank = EVENTS[self.event]
        self.when.hide()
        self.show_amount.setVisible(bool(number))
        self.show_text.setVisible(bool(text))
        self.show_name.setText("Their name")
        if number:
            self.show_amount.setText(number)
        if text:
            self.show_text.setText(text)
            self.text_note.setText("⚠  They write this text, and everybody on your stream can read it.")
        self.play.setToolTip("Plays it on your screen and / or OBS with a made-up name")
        self.kind["special"].setToolTip("One file that was made for this. It has its own places, moments and colours for the words.")

    def _maker_opened(self, maker):
        _icon, _title, number, text, _rank = EVENTS[self.event]
        for k, has in (("amount", number), ("message", text)):
            maker.add_btns[k].setVisible(bool(has))
            if has:
                maker.add_btns[k].setToolTip(T(has))
        if number:
            maker.add_btns["amount"].setText("+ 🔢 " + T(number))

    def gift(self) -> FollowVideo:
        g = super().gift()
        return new_video(self.event, **{k: getattr(g, k) for k in (
            "name", "enabled", "media_path", "media_pos", "media_size", "media_x", "media_y", "media_volume", "duration", "media_screen",
            "media_obs", "show_name", "show_amount", "show_text", "words")})
