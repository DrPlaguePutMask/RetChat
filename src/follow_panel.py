"""The new follower's video in the Donations tab: its card above the gift donations, and its window (follows.py)."""

from __future__ import annotations

import os
from typing import Callable, Dict

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QCheckBox, QFrame, QHBoxLayout, QLabel, QVBoxLayout

from follows import MOST, SPAN, WAITING, FollowVideo, new_video
from gift_panel import GiftDialog, _Line, _muted
from i18n import T, translate_tree
from media_thumb import Thumb, Thumbs

WHERE = ("Kick and Twitch: works when a bot in your chat writes \"Thanks for the follow @name\" (KickBot, BotRix, "
         "StreamElements …). Aparat: works by itself. YouTube and OneFa don't tell RetChat who follows.")
RULES = ("Everybody gets it once in 30 days. Donations always go first. At most {wait} followers wait, and at most {most} "
         "videos play in {min} minutes, so fake follows can't fill your stream.")


class FollowCard(QFrame):
    """*video()* → the FollowVideo; *on*: edit () / delete () / test () / changed ()."""

    def __init__(self, video: Callable[[], FollowVideo], on: Dict[str, Callable], action_button):
        super().__init__()
        self._video, self.on, self.button = video, on, action_button
        self.thumbs = Thumbs(self)
        self.setObjectName("secCard")
        self.setStyleSheet("QFrame#secCard{background:#151926;border:1px solid #2a3042;border-radius:10px}"
                           "QFrame#secCard QLabel{background:transparent;border:none}")
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 10, 8, 10)
        v.setSpacing(6)
        head = QHBoxLayout()
        head.addWidget(QLabel("⭐"))
        t = QLabel("New follower")
        t.setStyleSheet("font-weight:700;font-size:13px;color:#e6e8ef")
        head.addWidget(t)
        head.addStretch()
        self.state = QLabel()
        self.state.setProperty("noTranslate", True)
        head.addWidget(self.state)
        v.addLayout(head)
        v.addWidget(_muted("Somebody follows you: your video plays with their name on it."))
        self.box = QVBoxLayout()
        v.addLayout(self.box)
        v.addWidget(_muted(WHERE))
        self.setToolTip(T(RULES).format(wait=WAITING, most=MOST, min=round(SPAN / 60)))
        translate_tree(self)
        self.rebuild()

    def rebuild(self):
        while self.box.count():
            w = self.box.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        self.box.addWidget(self._row() if self._video().media_path else self._choose())
        self._refresh()

    def _choose(self):
        from gift_panel import GiftList
        b = GiftList._push(T("+  Add a video for new followers"), self.on["edit"])
        b.setObjectName("primary")
        b.setProperty("noTranslate", True)
        b.setMinimumHeight(34)
        self.switch = None
        return b

    def _row(self) -> QFrame:
        g = self._video()
        fr = QFrame()
        fr.setObjectName("row")
        fr.mouseDoubleClickEvent = lambda _e: self.on["edit"]()
        r = QHBoxLayout(fr)
        r.setContentsMargins(10, 8, 6, 8)
        r.setSpacing(2)
        self.switch = QCheckBox()
        self.switch.setChecked(g.enabled)
        self.switch.setToolTip("Switch the new follower's video on or off")
        self.switch.toggled.connect(self._toggle)
        r.addWidget(self.switch)
        r.addSpacing(6)
        self.thumb = Thumb(g.media_path, self.thumbs, True)
        r.addWidget(self.thumb)
        r.addSpacing(8)
        text = QVBoxLayout()
        text.setSpacing(2)
        found = os.path.isfile(g.media_path)
        for s, css in ((os.path.basename(g.media_path) if found else T("⚠  File not found"),
                        "font-weight:700;color:%s" % ("#ffd23c" if found else "#ff8a8a")),
                       ("✏  " + g.says(), "color:#8a90a6;font-size:12px")):
            lb = _Line(s, css)
            lb.setToolTip(g.media_path)
            text.addWidget(lb)
        r.addLayout(text, 1)
        r.addWidget(self.button("test", "Test", self.on["test"], "Plays it in 3 s with a made-up name"))
        r.addWidget(self.button("edit", "Edit", self.on["edit"], "Change the video for new followers (or double-click it)"))
        r.addWidget(self.button("delete", "Delete", self.on["delete"], "Take the video for new followers away"))
        translate_tree(fr)
        return fr

    def _toggle(self, on: bool):
        self._video().enabled = on
        self._refresh()
        self.on["changed"]()

    def _refresh(self):
        g = self._video()
        on = g.works()
        self.state.setVisible(bool(g.media_path))
        self.state.setText("●  " + T("on" if on else "off"))
        self.state.setStyleSheet("font-weight:600;color:%s" % ("#4ade80" if on else "#8a90a6"))
        if g.media_path:
            self.thumb.set_on(on)


class FollowDialog(GiftDialog):
    """The window of a gift donation without everything about amounts and the donor's text."""
    TITLE = "New follower"

    def _build(self):
        super()._build()
        self.when.hide()
        self.show_amount.hide()
        self.show_text.hide()
        self.show_name.setText("The follower's name")
        self.on_obs.setText("On stream (OBS \"Rain + media\" page)")
        self.on_obs.setToolTip("Shows on the OBS page from the \"Rain + media\" link (OBS tab)")
        self.play.setToolTip("Plays it on your screen and / or OBS with a made-up name")
        self.kind["special"].setToolTip("One file that was made for this. It has its own places, moments and colours for the name.")

    def _maker_opened(self, maker):
        for k in ("amount", "message"):
            maker.add_btns[k].hide()

    def gift(self) -> FollowVideo:
        g = super().gift()
        return new_video(**{k: getattr(g, k) for k in ("name", "enabled", "media_path", "media_pos", "media_size", "media_x", "media_y", "media_volume",
                                                       "duration", "media_screen", "media_obs", "show_name", "words")})
