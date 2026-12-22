"""Pinned messages in the app: who pins what and until when, on every screen – and the page Appearance ▸ Pin."""

from __future__ import annotations

import copy
import time

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout)

import glass
import pins
import theme_tex
from chat_view import ChatStyle, ChatView
from i18n import T
from mod_guide_view import guide_button

SAMPLE_SECS = 20


class PinController:
    def __init__(self, app):
        self.app = app
        self.now = None                                # the pins.Pin that stands there
        self._timer = QTimer(app)
        self._timer.timeout.connect(self._tick)
        self.sample = None

    @property
    def st(self) -> ChatStyle:
        return self.app.style_

    # ── pin / unpin ──
    def pin(self, msg: dict, secs=None, by: str = ""):
        self.now = pins.Pin(msg, by, self.st.pin_secs if secs is None else secs)
        self._timer.start(500)
        self.app.view.set_pin(self.now)
        self.overlay()
        self.publish()
        self._status()
        self.app.log_activity(T("📌 {by} pinned a message of {name}").format(by=by, name=msg.get("username", "?")) if by
                              else T("📌 You pinned a message of {name}").format(name=msg.get("username", "?")))

    def unpin(self):
        if self.now is None:
            return
        self.now = None
        self._timer.stop()
        self.app.view.set_pin(None)
        self.overlay()
        self.publish()
        self._status()

    def _tick(self):
        if self.now is not None and self.now.over():
            self.unpin()

    def on_message(self, msg: dict) -> bool:
        """A moderator's "!pin 5m" / "!unpin"?  Then do it – the command itself isn't shown in the chat."""
        cmd = pins.command(msg) if self.st.pin_mods else None
        if cmd is None:
            return False
        what, name, secs = cmd
        who = msg.get("username") or "?"
        if what == "unpin":
            if self.now is not None:
                self.app.log_activity(T("📌 {by} unpinned the message").format(by=who))
                self.unpin()
            return True
        target = pins.target(msg, name, list(self.app.messages))
        if target is None:
            self.app.log_activity(T("📌 {by} wrote !pin, but RetChat couldn't tell which message – answer a message with "
                                    "“!pin 5m”, or write “!pin @name 5m”").format(by=who))
        else:
            self.pin(target, secs, who)
        return True

    def drop_if(self, gone):
        """Messages were deleted: the pinned one, too?"""
        if self.now is not None and gone(self.now.msg):
            self.unpin()

    def on_avatar(self, user_key: str, url: str):
        if self.now is None or self.now.msg.get("user_key") != user_key:
            return
        if not self.now.msg.get("avatar"):
            self.now.msg["avatar"] = url
        for v in [self.app.view] + ([self.app.overlay.view] if self.app.overlay else []):
            v.repin()
        self.publish()

    # ── the other screens ──
    def overlay(self):
        if self.app.overlay:
            v = self.app.overlay.view
            want = self.now if self.st.pin_overlay else None
            if v.pin is not want:
                v.set_pin(want)

    def restyle(self):
        """A setting changed (the views restyle their card themselves)."""
        self.overlay()
        if self.sample is not None and getattr(self.app, "_look_section", "") == "pin":
            self.show_sample()

    def publish(self):
        app = self.app
        if not hasattr(app, "obs_cb") or not app.obs_cb.isChecked():
            return
        p = self.now if self.st.pin_obs else None
        app.obs.publish("pin", {} if p is None else {
            "msg": app._obs_msg(pins.shown(p.msg)), "by": p.by, "secs": p.secs, "left": p.left(), "key": f"{p.start:.3f}",
            "words": T("Pinned by {name}").format(name=f"\u2068{p.by}\u2069"), "word0": T("Pinned")})

    def obs_config(self) -> dict:
        """How the OBS page draws the pin (obs_pin.py)."""
        st = self.st
        c, look = pins.colours(st), pins.style_of(st)
        s = copy.copy(st)
        if look == "theme" and not glass.is_glass(st):       # a pin is never paler than this, like in the app
            s.bubble_alpha = max(0.85, st.bubble_alpha)
        ma = 1.0 if glass.is_glass(st) else s.bubble_alpha

        def css(col, a):
            q = QColor(col)
            return f"rgba({q.red()},{q.green()},{q.blue()},{a:.3f})"
        v = {"--pa": c["accent"], "--pi": c["ink"], "--pb1": c["bg1"], "--pb2": c["bg2"], "--pt": c["text"], "--pl": c["label"],
             "--pw1": c["paper"], "--pw2": c["paper2"], "--pf": c["fold"], "--pp": c["pen"], "--pn": c["penname"],
             "--ma": f"{ma:.3f}", "--bubble": css(st.bubble_bg, s.bubble_alpha), "--namebg": css(st.name_bg, s.bubble_alpha),
             "--bc": css(st.border_color, ma)}
        box, tab = theme_tex.css_for(st, ma), theme_tex.css_tab_for(st, ma)
        if box:
            v["--ttbox"] = box
        if tab:
            v["--tttab"] = tab
        return {"style": look, "place": st.pin_place, "anim": st.pin_anim, "glow": st.pin_glow, "who": st.pin_who,
                "time": st.pin_time, "avatar": st.pin_avatar, "size": max(8, round(st.font_size * st.pin_scale / 100)), "vars": v}

    # ── Appearance ▸ Pin ──
    def build_page(self, v: QVBoxLayout, label):
        def row(text, *widgets):
            r = QHBoxLayout()
            lb = label(text)
            lb.setFixedWidth(112)
            r.addWidget(lb)
            for i, w in enumerate(widgets):
                r.addWidget(w, 1 if i == 0 else 0)
            v.addLayout(r)

        def hint(text):
            h = label(text, muted=True)
            h.setWordWrap(True)
            v.addWidget(h)

        def box(key, items, tip=""):
            b = QComboBox()
            b.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            for k, t in items:
                b.addItem(t, k)
            b.setToolTip(tip)
            b.currentIndexChanged.connect(lambda: self.app._set(key, b.currentData()))
            self.boxes[key] = b
            return b

        def check(key, text, tip=""):
            c = QCheckBox(text)
            c.setToolTip(tip)
            c.toggled.connect(lambda on: self.app._set(key, on))
            self.checks[key] = c
            v.addWidget(c)
            return c

        def slider(key, lo, hi):
            s, val = QSlider(Qt.Orientation.Horizontal), label("", muted=True)
            s.setRange(lo, hi)
            s.setSingleStep(5)
            val.setFixedWidth(46)
            s.valueChanged.connect(lambda x: (val.setText(f"{x}%"), self.app._set(key, x)))
            self.sliders[key] = (s, val)
            return s, val

        self.boxes, self.checks, self.sliders = {}, {}, {}
        hint("One message stands above the chat until its time is over. Right-click a message ▸ “Pin this message”.")
        self.sample_st = ChatStyle()
        self.sample = ChatView(self.app.images, self.sample_st)
        self.sample.setMinimumWidth(40)
        self.sample.setFixedHeight(130)
        v.addWidget(self.sample)
        self.status = QLabel()
        self.status.setProperty("noTranslate", True)
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)      # names are only ever text
        self.btn = QPushButton()
        self.btn.setProperty("noTranslate", True)
        self.btn.clicked.connect(self._button)
        r = QHBoxLayout()
        r.addWidget(self.status, 1)
        r.addWidget(self.btn)
        v.addLayout(r)

        v.addWidget(label("Look", "h2"))
        row("Style", box("pin_style", (("theme", "In the theme's own box"), ("banner", "Banner"), ("note", "Paper note")),
                         "Compact chats have no message boxes: there the first one looks like the banner"))
        self.colour = QPushButton()
        self.colour.setFixedSize(46, 24)
        self.colour.clicked.connect(self._pick)
        self.follow = QCheckBox("The theme's colour")
        self.follow.toggled.connect(lambda on: (self.app._set("pin_own_color", not on), self._colour()))
        row("Colour", self.follow, self.colour)
        row("Text size", *slider("pin_scale", 80, 180))
        row("Glow", *slider("pin_glow", 0, 200))

        v.addWidget(label("What it shows", "h2"))
        check("pin_who", "Who pinned it")
        check("pin_time", "The time that is left")
        check("pin_avatar", "The profile picture", "Only in the theme's own box")

        v.addWidget(label("Place", "h2"))
        row("Where", box("pin_place", (("top", "Above the chat"), ("bottom", "Below the chat"))))
        row("Comes in", box("pin_anim", (("drop", "Drops in"), ("slide", "From the side"), ("pop", "Pops up"), ("fade", "Fades in"),
                                         ("none", "At once"))))
        check("pin_overlay", "Show it in the overlay")
        check("pin_obs", "Show it in OBS")

        v.addWidget(label("Time and moderators", "h2"))
        row("Usual time", box("pin_secs", [(n, pins.CHOICE_NAMES[n]) for n in pins.CHOICES], "For “Pin this message” and a plain “!pin”"))
        check("pin_mods", "Moderators may pin with a chat command")
        hint("They answer a message with “!pin 5m” (or 1h, 90s; just “!pin” = the usual time). “!unpin” takes it away. "
             "YouTube has no answers in its live chat: there they write “!pin @name 5m” for that person's last message. "
             "The command itself isn't shown, and nothing is pinned on the site itself.")
        v.addWidget(guide_button(self.app, "pin"))
        self._status()

    def sync(self):
        """The widgets show what the settings say."""
        if self.sample is None:
            return
        st = self.st
        ws = [*self.boxes.values(), *self.checks.values(), self.follow, *(s for s, _v in self.sliders.values())]
        for w in ws:
            w.blockSignals(True)
        for k, b in self.boxes.items():
            b.setCurrentIndex(max(0, b.findData(getattr(st, k))))
        for k, c in self.checks.items():
            c.setChecked(bool(getattr(st, k)))
        for k, (s, val) in self.sliders.items():
            s.setValue(int(getattr(st, k)))
            val.setText(f"{int(getattr(st, k))}%")
        self.follow.setChecked(not st.pin_own_color)
        for w in ws:
            w.blockSignals(False)
        self._colour()

    def _colour(self):
        st = self.st
        self.colour.setEnabled(st.pin_own_color)
        c = st.pin_color if st.pin_own_color else pins.colours(st)["accent"]
        self.colour.setStyleSheet(f"background:{c}; border:1px solid #3a4158; border-radius:6px;")

    def _pick(self):
        self.app._pick_color("pin_color")

    def _sample_msg(self) -> dict:
        return {"id": f"pin-sample-{time.time()}", "source": "demo", "platform": "kick", "channel": "", "username": T("Nima"),
                "text": T("The tournament starts at 21:00 – write !join"),
                "parts": [{"type": "text", "text": T("The tournament starts at 21:00 – write !join")}], "badges": [],
                "role": ["regular"], "user_key": "demo:nima", "color": "#53fc18", "avatar": None, "proxy": "", "reply": None,
                "bot": False, "history": False, "ts": time.time()}

    def show_sample(self):
        """The sample at the top of the page, with the settings as they are now."""
        st = copy.copy(self.st)
        st.rain_enabled = st.theme_rain = st.theme_bursts_on = False
        st.pin_place, st.bg_alpha = "top", max(0.6, st.bg_alpha)
        self.sample_st.__dict__.update(st.__dict__)
        p = pins.Pin(self._sample_msg(), T("Sara"), 300)
        p.start -= 95
        self.sample.apply_style()
        old = self.sample.pin
        self.sample.set_pin(p if old is None else old)
        card = self.sample._pin_card
        card.on_height = lambda h: self.sample.setFixedHeight(max(60, h + 6))
        card.on_height(card.height())
        if old is not None and (old.left() or 0) < 60:
            old.start = time.time() - 95

    def _status(self):
        if self.sample is None:
            return
        if self.now is None:
            self.status.setText(T("Nothing is pinned now."))
            self.btn.setText(T("▶  Show a sample for {n} seconds").format(n=SAMPLE_SECS))
        else:
            self.status.setText(T("Pinned now: {name}").format(name=f"\u2068{self.now.msg.get('username', '?')}\u2069"))
            self.btn.setText(T("📌  Unpin"))

    def _button(self):
        if self.now is None:
            self.pin(self._sample_msg(), SAMPLE_SECS, T("Sara"))
        else:
            self.unpin()
