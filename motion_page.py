"""Appearance ▸ Motion: make your own message animation with formulas, see it live, share it as a pack.

Every box takes a formula (motion_math.py): numbers, + - * / ^, sin(), back(p) … and the variables listed in the help.
Changing anything switches the chat to "My animation" (ChatStyle.motion_source = "custom").
"""
from __future__ import annotations

import copy
import json
import re
import time
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (QComboBox, QDoubleSpinBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QInputDialog,
                             QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox, QTabWidget, QTextBrowser,
                             QVBoxLayout, QWidget)

import i18n
import motion as mo
import motion_math as mm
from i18n import T

PRESET_NAMES = {"side": "Slide in from its side", "left": "Slide in from the left", "right": "Slide in from the right",
                "fade": "Fade in", "none": "No animation", "pop": "Pop", "cut": "Cut in", "slices": "Slices",
                "drop": "Drop and bounce", "glitch": "Glitch", "typewriter": "Typewriter", "bounce": "Jelly bounce",
                "float": "Float"}
FIELDS_MOVE = ("x", "y", "scale", "sx", "sy", "rotate", "skew_x", "opacity")
FIELD_TIPS = {"x": "px to the side (+ right)", "y": "px down (+) / up (−)", "scale": "size × (1 = normal)",
              "sx": "width ×", "sy": "height ×", "rotate": "degrees", "skew_x": "slant in degrees",
              "opacity": "0 = invisible … 1 = solid", "ease": "0 → 1: how the glide goes (try back(p))"}
HELP = """<b>Variables</b><br>
<code>p</code> progress 0→1 of this part · <code>t</code> seconds in it · <code>d</code> its length ·
<code>age</code> seconds since the message came · <code>i</code> 0 = newest, 1 = the one above … · <code>n</code> messages ·
<code>w h</code> size of the message · <code>W H</code> size of the chat · <code>dir</code> 1, or −1 right-to-left ·
<code>seed</code> random 0–1 per message · <code>k</code> strip 0–1 (slices) · <code>sub mod vip trigger special event first bot</code> 1 or 0<br>
<b>Functions</b><br>
<code>sin cos tan abs min max clamp(x,a,b) floor ceil round frac sqrt pow exp log sign step(e,x) lerp(a,b,t)
smooth(x)</code> · easing <code>ease_in ease_out ease_inout back elastic bounce</code> · waves <code>tri saw pulse(x,duty)</code> ·
<code>noise(x) rand(x)</code> · <code>pi tau</code> · <code>c ? a : b</code>, <code>and or not</code><br>
<b>Recipes</b><br>
pop in: scale <code>back(p)</code> · slide: x <code>(1-ease_out(p))*-80*dir</code> · drop: y <code>(1-bounce(p))*-60</code><br>
cut in: clip end <code>1-ease_out(p)</code> · wobble while waiting: rotate <code>sin(age*3+seed*6)*1.5</code><br>
fall away: y <code>p*p*140</code>, rotate <code>p*30*dir</code> · shake on donation: x <code>sin(p*50)*7*(1-p)</code><br>
only for subs: y <code>sub ? sin(age*4)*3 : 0</code>"""


# Simple choices: each picks a ready-made piece of a motion (the Advanced editor shows the formulas behind it).
APPEAR = {
    "slide": ("Slide in", 0.38, {"x": "(1-ease_out(p))*-80*dir", "opacity": "ease_out(p)"}),
    "pop": ("Pop", 0.42, {"scale": "back(p)", "opacity": "clamp(p*3)"}),
    "cut": ("Cut in", 0.5, {"clip": {"end": "1-ease_out(p)"}, "x": "(1-ease_out(p))*-12*dir"}),
    "strips": ("Strips fly in", 0.6, {"slices": {"count": 8, "dir": "h", "x": "(1-ease_out(clamp(p*1.7-k*0.7)))*-140*dir",
                                                "opacity": "clamp(p*1.7-k*0.7)*1.5"}}),
    "drop": ("Drop and bounce", 0.55, {"y": "(1-bounce(p))*-60", "opacity": "clamp(p*4)"}),
    "glitch": ("Glitch", 0.45, {"x": "(1-p)*(rand(floor(t*30)+seed*50)-0.5)*40",
                                "skew_x": "(1-p)*(rand(floor(t*24))-0.5)*30", "opacity": "pulse(t*20, 0.3+p*0.7)"}),
    "typewriter": ("Typewriter", 0.8, {"clip": {"end": "1-p"}}),
    "jelly": ("Jelly", 0.6, {"sy": "elastic(p)", "sx": "1+(1-elastic(p))*0.3", "opacity": "clamp(p*4)"}),
    "fade": ("Fade in", 0.38, {"opacity": "ease_out(p)"}),
    "none": ("No animation", 0.0, {}),
}
SHOWN = {
    "still": ("Stay still", {}),
    "float": ("Float", {"y": "sin(age*1.6+seed*6.3)*2.2"}),
    "wobble": ("Gentle wobble", {"rotate": "sin(age*2+seed*6)*1"}),
    "breathe": ("Breathe", {"scale": "1+sin(age*2+seed*6)*0.012"}),
    "wave": ("Wave down the chat", {"y": "sin(age*3-i*0.8)*3"}),
}
ROOM = {
    "smooth": ("Smooth", 0.26, "ease_out(p)"),
    "springy": ("Springy", 0.35, "back(p)"),
    "bouncy": ("Bouncy", 0.45, "bounce(p)"),
    "instant": ("Jump at once", 0.0, "1"),
}
DISAPPEAR = {
    "fade": ("Fade out", 0.8, {"opacity": "1-p"}),
    "fall": ("Fall away", 0.55, {"y": "p*p*140", "rotate": "p*30*dir", "opacity": "1-p"}),
    "shrink": ("Shrink", 0.35, {"scale": "1-ease_in(p)", "opacity": "1-p"}),
    "cut": ("Cut out", 0.45, {"clip": {"start": "ease_in(p)"}}),
    "strips": ("Strips fall", 0.5, {"slices": {"count": 6, "dir": "v", "y": "ease_in(clamp(p*1.6-k*0.6))*60",
                                              "opacity": "1-clamp(p*1.6-k*0.6)"}}),
    "slide": ("Slide away", 0.45, {"x": "ease_in(p)*-120*dir", "opacity": "1-p"}),
    "none": ("Vanish at once", 0.0, {}),
}
DONATION = {
    "none": ("Nothing", None),
    "shake": ("Every message shakes", {"on": ["donate", "sub", "gift"], "target": "all", "duration": 0.7,
                                       "x": "sin(p*50)*7*(1-p)"}),
    "jump": ("Every message jumps", {"on": ["donate", "sub", "gift"], "target": "all", "duration": 0.6,
                                     "y": "-sin(p*pi)*12"}),
    "pulse": ("Every message pulses", {"on": ["donate", "sub", "gift"], "target": "all", "duration": 0.7,
                                       "scale": "1+sin(p*pi)*0.07"}),
}
TRIGGER = {
    "none": ("Nothing", None),
    "pulse": ("It pulses", {"on": ["trigger"], "target": "self", "duration": 0.8, "scale": "1+sin(p*pi)*0.15"}),
    "shake": ("It shakes", {"on": ["trigger"], "target": "self", "duration": 0.6, "x": "sin(p*45)*6*(1-p)"}),
}


def _strip(d: dict) -> dict:
    return {k: v for k, v in (d or {}).items() if k != "duration"}


class _Formula(QWidget):
    """A label, a formula box and its error line."""

    def __init__(self, page: "MotionPage", key: str, label: str, allowed=mm.MOTION_VARS):
        super().__init__()
        self.page, self.key, self.allowed = page, key, allowed
        g = QGridLayout(self)
        g.setContentsMargins(0, 0, 0, 0)
        g.setHorizontalSpacing(6)
        g.setVerticalSpacing(0)
        lb = QLabel(label)
        lb.setFixedWidth(64)
        lb.setToolTip(T(FIELD_TIPS.get(key.split(".")[-1], "")))
        lb.setProperty("noTranslate", True)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText(T(FIELD_TIPS.get(key.split(".")[-1], "formula")))
        self.edit.setStyleSheet("font-family:Consolas,monospace")
        self.edit.textChanged.connect(self._changed)
        self.err = QLabel("")
        self.err.setStyleSheet("color:#ff7a7a;font-size:11px")
        self.err.setWordWrap(True)
        self.err.hide()
        g.addWidget(lb, 0, 0)
        g.addWidget(self.edit, 0, 1)
        g.addWidget(self.err, 1, 1)

    def _changed(self, text):
        e = mm.check(text, self.allowed) if text.strip() else None
        self.err.setText(e or "")
        self.err.setVisible(bool(e))
        if not e:
            self.page.edited()

    def value(self):
        t = self.edit.text().strip()
        return t if t and not mm.check(t, self.allowed) else None

    def set(self, v):
        self.edit.blockSignals(True)
        self.edit.setText("" if v is None else str(v))
        self.edit.blockSignals(False)
        self.err.hide()


class _PhaseTab(QWidget):
    def __init__(self, page, name: str, fields, duration=True, clip=False, slices=False, ease=False):
        super().__init__()
        self.name = name
        v = QVBoxLayout(self)
        v.setSpacing(4)
        self.dur = None
        if duration:
            r = QHBoxLayout()
            r.addWidget(QLabel(T("Length")))
            self.dur = QDoubleSpinBox()
            self.dur.setRange(0.0, 10.0 if name == "react" else 5.0)
            self.dur.setSingleStep(0.05)
            self.dur.setSuffix(" s")
            self.dur.valueChanged.connect(page.edited)
            r.addWidget(self.dur)
            r.addStretch()
            v.addLayout(r)
        self.f = {}
        for k in fields:
            self.f[k] = _Formula(page, f"{name}.{k}", k)
            v.addWidget(self.f[k])
        if ease:
            self.f["ease"] = _Formula(page, f"{name}.ease", "ease")
            v.addWidget(self.f["ease"])
        self.clip = {}
        if clip:
            v.addWidget(QLabel(T("Cut away (0 = nothing, 1 = all):")))
            for k in ("start", "end", "top", "bottom"):
                self.clip[k] = _Formula(page, f"{name}.clip.{k}", k)
                v.addWidget(self.clip[k])
        self.sl = None
        if slices:
            r = QHBoxLayout()
            r.addWidget(QLabel(T("Slices")))
            self.sl = QSpinBox()
            self.sl.setRange(0, 24)
            self.sl.setSpecialValueText(T("off"))
            self.sl.valueChanged.connect(page.edited)
            self.sl_dir = QComboBox()
            self.sl_dir.addItem(T("horizontal strips"), "h")
            self.sl_dir.addItem(T("vertical strips"), "v")
            self.sl_dir.currentIndexChanged.connect(page.edited)
            r.addWidget(self.sl)
            r.addWidget(self.sl_dir)
            r.addStretch()
            v.addLayout(r)
            self.slf = {}
            for k in ("x", "y", "opacity"):
                self.slf[k] = _Formula(page, f"{name}.slices.{k}", "strip " + k)
                v.addWidget(self.slf[k])
        v.addStretch()

    def get(self) -> dict:
        d = {}
        if self.dur is not None:
            d["duration"] = round(self.dur.value(), 3)
        for k, f in self.f.items():
            if f.value() is not None:
                d[k] = f.value()
        c = {k: f.value() for k, f in self.clip.items() if f.value() is not None}
        if c:
            d["clip"] = c
        if self.sl is not None and self.sl.value() >= 2:
            s = {"count": self.sl.value(), "dir": self.sl_dir.currentData()}
            s.update({k: f.value() for k, f in self.slf.items() if f.value() is not None})
            d["slices"] = s
        return d

    def set(self, d: dict):
        d = d or {}
        if self.dur is not None:
            self.dur.blockSignals(True)
            self.dur.setValue(float(d.get("duration", 0.0 if self.name == "idle" else 0.4)))
            self.dur.blockSignals(False)
        for k, f in self.f.items():
            f.set(d.get(k))
        for k, f in self.clip.items():
            f.set((d.get("clip") or {}).get(k))
        if self.sl is not None:
            s = d.get("slices") or {}
            for w in (self.sl, self.sl_dir):
                w.blockSignals(True)
            self.sl.setValue(int(s.get("count", 0)))
            self.sl_dir.setCurrentIndex(1 if s.get("dir") == "v" else 0)
            for w in (self.sl, self.sl_dir):
                w.blockSignals(False)
            for k, f in self.slf.items():
                f.set(s.get(k))


class _ReactTab(QWidget):
    """Up to three reactions: when (on), who reacts (target), how long and the movement."""
    ON = ("new_message", "trigger", "event", "donate", "sub", "gift", "redeem", "follow", "raid", "special", "burst")

    def __init__(self, page):
        super().__init__()
        v = QVBoxLayout(self)
        self.rows = []
        self.ons = [[], [], []]                          # the full "on" list (the box shows its first kind)
        for i in range(3):
            box = QFrame()
            box.setStyleSheet("QFrame{border:1px solid #2a3042;border-radius:8px}")
            bv = QVBoxLayout(box)
            r = QHBoxLayout()
            on = QComboBox()
            on.addItem(T("— off —"), "")
            for k in self.ON:
                on.addItem(k, k)
            on.currentIndexChanged.connect(page.edited)
            tg = QComboBox()
            for k, t in (("self", "that message"), ("all", "every message"), ("others", "the others")):
                tg.addItem(T(t), k)
            tg.currentIndexChanged.connect(page.edited)
            du = QDoubleSpinBox()
            du.setRange(0.05, 10)
            du.setSingleStep(0.05)
            du.setValue(0.6)
            du.setSuffix(" s")
            du.valueChanged.connect(page.edited)
            r.addWidget(QLabel(T("When")))
            r.addWidget(on, 1)
            bv.addLayout(r)
            r2 = QHBoxLayout()
            r2.addWidget(tg, 1)
            r2.addWidget(du)
            bv.addLayout(r2)
            fs = {k: _Formula(page, f"react{i}.{k}", k) for k in ("x", "y", "scale", "rotate", "opacity")}
            for f in fs.values():
                bv.addWidget(f)
            v.addWidget(box)
            self.rows.append((on, tg, du, fs))
        v.addStretch()

    def get(self) -> list:
        out = []
        for i, (on, tg, du, fs) in enumerate(self.rows):
            if not on.currentData():
                continue
            ons = self.ons[i] if self.ons[i] and self.ons[i][0] == on.currentData() else [on.currentData()]
            d = {"on": list(ons), "target": tg.currentData(), "duration": round(du.value(), 3)}
            d.update({k: f.value() for k, f in fs.items() if f.value() is not None})
            out.append(d)
        return out

    def set(self, lst):
        lst = list(lst or [])[:3]
        for i, (on, tg, du, fs) in enumerate(self.rows):
            d = lst[i] if i < len(lst) else {}
            self.ons[i] = list(d.get("on") or []) if isinstance(d.get("on"), list) else ([d["on"]] if d.get("on") else [])
            for w in (on, tg, du):
                w.blockSignals(True)
            first = (d.get("on") or [""])[0] if isinstance(d.get("on"), list) else (d.get("on") or "")
            on.setCurrentIndex(max(0, on.findData(first)))
            tg.setCurrentIndex(max(0, tg.findData(d.get("target", "self"))))
            du.setValue(float(d.get("duration", 0.6)))
            for w in (on, tg, du):
                w.blockSignals(False)
            for k, f in fs.items():
                f.set(d.get(k))


class MotionPage(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self._loading = False
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        intro = QLabel(T("Choose how messages appear, behave and disappear. Changing anything here switches "
                         "the chat to “My animation”."))
        intro.setWordWrap(True)
        intro.setMinimumWidth(10)
        intro.setStyleSheet("color:#8b90a5")
        v.addWidget(intro)
        r = QHBoxLayout()
        r.addWidget(QLabel(T("Animation")))
        self.start = QComboBox()
        self.start.addItem(T("The theme's own animation"), "auto")
        for k in mo.PRESET_ORDER:
            self.start.addItem(T(PRESET_NAMES.get(k, k)), "preset:" + k)
        self.start.addItem(T("✏ My animation (edited)"), "custom")
        self.start.setToolTip(T("The animation the chat uses now. Pick another one, or change anything below "
                                "to make it your own (“My animation”)."))
        self.start.activated.connect(self._start_from)
        r.addWidget(self.start, 1)
        v.addLayout(r)
        # live preview + clear test buttons
        from chat_view import ChatStyle, ChatView
        self.pst = ChatStyle()
        self.preview = ChatView(app.images, self.pst)
        self.preview.setMinimumHeight(230)
        self.preview.setMaximumHeight(260)
        v.addWidget(self.preview)
        br = QGridLayout()
        br.setSpacing(6)
        for n, (text, tip, fn) in enumerate((
                ("💬 New message", "Shows how a message appears", self.send),
                ("👋 Remove one", "Shows how a message disappears (the oldest one leaves)", self.expire),
                ("💸 Donation", "Shows the reaction to a donation", self.donation),
                ("✨ Trigger", "Shows the reaction to a message that counts toward a trigger", self.trigger_msg))):
            b = QPushButton(T(text))
            b.setToolTip(T(tip))
            b.clicked.connect(fn)
            br.addWidget(b, n // 2, n % 2)
        v.addLayout(br)
        # simple choices
        box = QFrame()
        box.setObjectName("motionSimple")
        box.setStyleSheet("QFrame#motionSimple{background:#151926;border:1px solid #2a3042;border-radius:10px}"
                          "QFrame#motionSimple QLabel{background:transparent;border:none}")
        g = QGridLayout(box)
        g.setContentsMargins(8, 8, 8, 8)
        g.setHorizontalSpacing(6)
        g.setVerticalSpacing(6)
        self.simple = {}

        def pick(row, text, key, table, with_len=False):
            lb = QLabel(T(text))
            g.addWidget(lb, row, 0)
            cb = QComboBox()
            for k, val in table.items():
                cb.addItem(T(val[0]), k)
            cb.addItem(T("Custom (Advanced)"), "custom")
            cb.currentIndexChanged.connect(self._simple_changed)
            cb.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            cb.setMinimumContentsLength(3)
            cb.setMinimumWidth(60)
            g.addWidget(cb, row, 1)
            ln = None
            if with_len:
                ln = QDoubleSpinBox()
                ln.setRange(0.0, 3.0)
                ln.setSingleStep(0.05)
                ln.setSuffix(" s")
                ln.setToolTip(T("How long it takes"))
                ln.setFixedWidth(74)
                ln.valueChanged.connect(self._simple_changed)
                g.addWidget(ln, row, 2)
            self.simple[key] = (cb, ln)
        pick(0, "Appear", "appear", APPEAR, True)
        pick(1, "While shown", "shown", SHOWN)
        pick(2, "Make room", "room", ROOM)
        pick(3, "Disappear", "disappear", DISAPPEAR, True)
        pick(4, "On a donation", "donation", DONATION)
        pick(5, "On a trigger", "trigger", TRIGGER)
        g.setColumnStretch(1, 1)
        v.addWidget(box)
        self.adv_btn = QPushButton(T("⚙ Advanced: formulas ▾"))
        self.adv_btn.setCheckable(True)
        self.adv_btn.setObjectName("ghost")
        self.adv_btn.setToolTip(T("Write every movement yourself with maths formulas"))
        v.addWidget(self.adv_btn)
        self.adv = QWidget()
        av = QVBoxLayout(self.adv)
        av.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        self.enter = _PhaseTab(self, "enter", FIELDS_MOVE, clip=True, slices=True)
        self.idle = _PhaseTab(self, "idle", ("x", "y", "scale", "rotate", "opacity"), duration=False)
        self.stack = _PhaseTab(self, "stack", (), ease=True)
        self.exit = _PhaseTab(self, "exit", FIELDS_MOVE, clip=True, slices=True)
        self.react = _ReactTab(self)
        for w, t in ((self.enter, "Appear"), (self.idle, "While shown"), (self.stack, "Make room"),
                     (self.exit, "Disappear"), (self.react, "React")):
            self.tabs.addTab(w, T(t))
        av.addWidget(self.tabs)
        v.addWidget(self.adv)
        self.adv.setVisible(False)
        self.adv_btn.toggled.connect(lambda on: (self.adv.setVisible(on), self.help_.setVisible(on),
                                                 self.adv_btn.setText(T("⚙ Advanced: formulas ▴") if on
                                                                      else T("⚙ Advanced: formulas ▾"))))
        self.state = QLabel("")
        self.state.setStyleSheet("color:#8b90a5")
        v.addWidget(self.state)
        er = QHBoxLayout()
        b = QPushButton(T("📦 Save as a pack…"))
        b.setToolTip(T("Write a pack folder with this animation (and your colours and shape) to share or publish"))
        b.clicked.connect(self.export_pack)
        er.addWidget(b)
        er.addStretch()
        v.addLayout(er)
        self.help_ = QTextBrowser()
        self.help_.setHtml(HELP)
        self.help_.setMinimumHeight(190)
        self.help_.setProperty("noTranslate", True)
        self.help_.setVisible(False)
        v.addWidget(self.help_)
        for cb in self.findChildren(QComboBox):          # long names must not widen the sidebar
            cb.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            cb.setMinimumContentsLength(6)
        self.tabs.setUsesScrollButtons(True)
        self.preview.setMinimumWidth(40)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._push)
        self.load(app.style_.motion if app.style_.motion_source == "custom" else self._current_src())
        self._fill_preview()
        self.sync_source()

    # ── data ──────────────────────────────────────────────────────────────────
    def _current_src(self) -> dict:
        m = mo.resolve(self.app.style_, self._pack_motion())
        return copy.deepcopy(m.src)

    def _pack_motion(self):
        import pack_render as pr
        import theme_look                          # built-in themes have their own animation too
        return pr.motion(self.app.style_.theme_fx) or theme_look.motion(self.app.style_)

    def get(self) -> dict:
        d = {"enter": self.enter.get(), "idle": {k: x for k, x in self.idle.get().items() if k != "duration"},
             "stack": self.stack.get(), "exit": self.exit.get(), "react": self.react.get()}
        return {k: x for k, x in d.items() if x}

    def _simple_changed(self, *_):
        if self._loading:
            return
        d = self.get()
        for key, phase, table in (("appear", "enter", APPEAR), ("disappear", "exit", DISAPPEAR)):
            cb, ln = self.simple[key]
            k = cb.currentData()
            if k in table:
                name, dur, piece = table[k]
                old = d.get(phase, {})
                if self.sender() is cb:                      # a new effect brings its own good length
                    ln.blockSignals(True)
                    ln.setValue(dur)
                    ln.blockSignals(False)
                d[phase] = dict(copy.deepcopy(piece), duration=ln.value())
            elif k == "custom" and phase in d:
                d[phase]["duration"] = ln.value()
        k = self.simple["shown"][0].currentData()
        if k in SHOWN:
            d["idle"] = copy.deepcopy(SHOWN[k][1])
        k = self.simple["room"][0].currentData()
        if k in ROOM:
            d["stack"] = {"duration": ROOM[k][1], "ease": ROOM[k][2]}
        reacts = [r for r in d.get("react", []) if not (set(r.get("on") or []) & {"donate", "sub", "gift", "trigger"})]
        for key, table in (("donation", DONATION), ("trigger", TRIGGER)):
            k = self.simple[key][0].currentData()
            if k in table and table[k][1]:
                reacts.append(copy.deepcopy(table[k][1]))
            elif k == "custom":
                reacts += [r for r in self.get().get("react", [])
                           if set(r.get("on") or []) & ({"donate", "sub", "gift"} if key == "donation" else {"trigger"})]
        d["react"] = reacts
        self.load({k: x for k, x in d.items() if x or k in ("idle",)})
        self.edited()

    def _sync_simple(self, d: dict):
        """Show which ready-made choice the current motion is (or "Custom")."""
        def match(table, piece, with_dur=True):
            for k, val in table.items():
                ref = val[2] if with_dur else val[1]
                if _strip(piece) == ref:
                    return k
            return "custom"
        en, ex = d.get("enter") or {}, d.get("exit") or {}
        vals = {"appear": (match(APPEAR, en), en.get("duration", 0.0)),
                "disappear": (match(DISAPPEAR, ex), ex.get("duration", 0.0)),
                "shown": (match(SHOWN, d.get("idle") or {}, False), None)}
        st = d.get("stack") or {}
        vals["room"] = (next((k for k, (_n, du, e) in ROOM.items() if st.get("ease", "ease_out(p)") == e), "custom"), None)
        reacts = d.get("react") or []
        for key, table, ons in (("donation", DONATION, {"donate", "sub", "gift"}), ("trigger", TRIGGER, {"trigger"})):
            rs = [r for r in reacts if set(r.get("on") or []) & ons]
            if not rs:
                vals[key] = ("none", None)
            else:
                vals[key] = (next((k for k, (_n, ref) in table.items() if ref and len(rs) == 1 and rs[0] == ref), "custom"), None)
        for key, (k, dur) in vals.items():
            cb, ln = self.simple[key]
            cb.blockSignals(True)
            cb.setCurrentIndex(max(0, cb.findData(k)))
            cb.blockSignals(False)
            if ln is not None and dur is not None:
                ln.blockSignals(True)
                ln.setValue(float(dur))
                ln.blockSignals(False)

    def load(self, d: dict):
        self._loading = True
        d = d or {}
        self._sync_simple(d)
        self.enter.set(d.get("enter"))
        self.idle.set(d.get("idle"))
        self.stack.set(d.get("stack") or {"duration": 0.26, "ease": "ease_out(p)"})
        self.exit.set(d.get("exit"))
        self.react.set(d.get("react"))
        self._loading = False

    def _start_from(self, _i):
        """Use the picked animation now; the boxes below show it, ready to be changed."""
        src = self.start.currentData() or "auto"
        st = self.app.style_
        if src == "custom" and not st.motion:
            st.motion = self.get()                    # nothing of my own yet: start from what is shown
        box = getattr(self.app, "anim_box", None)
        if box is not None and box.findData(src) >= 0:
            box.blockSignals(True)
            box.setCurrentIndex(box.findData(src))
            box.blockSignals(False)
        st.motion_source = src
        if src.startswith("preset:") and src[7:] in ("side", "left", "right", "fade", "none"):
            st.anim_in = src[7:]                       # older versions / the OBS fallback keep working
        elif src == "auto":
            st.anim_in = "side"
        self.app._set("motion_source", src)
        self.load(copy.deepcopy(st.motion) if src == "custom" else self._current_src())
        self.state.setText(T("✓ My animation is in use") if src == "custom" else "")
        self._apply_preview()
        self.replay()

    def sync_source(self):
        """Show the animation in use in the picker (theme / a ready-made one / mine)."""
        st = self.app.style_
        src = st.motion_source or "auto"
        if src == "auto" and st.anim_in != "side":
            src = "preset:" + st.anim_in              # settings from before 4.6
        self.start.blockSignals(True)
        self.start.setCurrentIndex(max(0, self.start.findData(src)))
        self.start.blockSignals(False)

    def edited(self, *_):
        if self._loading:
            return
        self._timer.start(250)

    def _push(self):
        d = self.get()
        self._loading = True
        self._sync_simple(d)
        self._loading = False
        _m, problems = mo.parse(d, "my animation")
        self.state.setText(T("Problems: ") + "; ".join(problems[:3]) if problems else T("✓ My animation is in use"))
        st = self.app.style_
        st.motion, st.motion_source = d, "custom"
        self.app._set("motion", d)
        if hasattr(self.app, "_sync_motion_box"):
            self.app._sync_motion_box()
        self.sync_source()
        self._apply_preview()
        self.replay()

    # ── preview ───────────────────────────────────────────────────────────────
    def _apply_preview(self):
        st = self.app.style_
        for k, val in st.to_dict().items():
            if not k.startswith(("rain", "viewers")):
                setattr(self.pst, k, copy.deepcopy(val))
        self.pst.motion_source, self.pst.motion = "custom", self.get()
        self.pst.max_messages, self.pst.fade_after = 5, 0.0
        self.pst.bg_alpha = max(0.6, st.bg_alpha)
        self.preview.apply_style()

    def _msg(self, user, text, **kw):
        m = {"source": "kick:preview", "platform": "kick", "id": f"pv{time.time()}", "username": user, "text": text,
             "parts": [{"type": "text", "text": text}], "badges": [], "role": ["regular"], "ts": time.time(),
             "user_key": f"kick:{user}"}
        m.update(kw)
        return m

    def _fill_preview(self):
        self._apply_preview()
        for u, t in (("PixelFox", T("first message")), ("NightOwl", T("gg")), ("QuietStorm", T("watch this one"))):
            self.preview.add_message(self._msg(u, t, history=True))

    def replay(self):
        self.send()

    def trigger_msg(self):
        self.preview.add_message(self._msg("Fan", T("!hype – counts toward a trigger"), _trigger=True,
                                           _trigger_color="#7c5cff"))

    def send(self):
        self.preview.add_message(self._msg("RetChat", T("a brand new message!")))

    def donation(self):
        self.preview.add_message(self._msg("Donor", T("donated 5$"), event="donate"))

    def expire(self):
        v = self.preview
        if v._items:
            v._leave(v._items[:1], 1.0)
            v._items = v._items[1:]
            v._relayout()
            v._kick()

    def showEvent(self, e):
        super().showEvent(e)
        if self.app.style_.motion_source != "custom":
            self.load(self._current_src())
        self._apply_preview()
        self.sync_source()

    # ── share ─────────────────────────────────────────────────────────────────
    def export_pack(self):
        name, ok = QInputDialog.getText(self, T("Save as a pack"), T("Name of the pack:"), text="My animation")
        if not ok or not name.strip():
            return
        folder = QFileDialog.getExistingDirectory(self, T("Where to save the pack folder"))
        if not folder:
            return
        pid = re.sub(r"[^a-z0-9_]+", "_", name.strip().lower()).strip("_")[:40] or "my_animation"
        if len(pid) < 2:
            pid = "my_" + pid
        st = self.app.style_
        theme = {"colors": {"text": st.color_text, "name": st.color_user, "box": st.bubble_bg, "tab": st.name_bg,
                            "border": st.border_color, "background": st.bg, "box_opacity": round(st.bubble_alpha, 2)},
                 "shape": {"radius": st.radius, "border_width": st.border_width}, "motion": self.get()}
        if st.shape_source == "custom":
            theme["shape"].update({"box": {"corners": {"all": st.shape_corner}, "slant": st.shape_slant},
                                   "avatar": {"shape": st.avatar_shape, "size": st.avatar_scale}})
        pack = {"format": 1, "id": pid, "version": "1.0.0", "min_app": "4.6", "name": {"en": name.strip(), "fa": name.strip()},
                "author": "", "theme": theme}
        out = Path(folder) / pid
        try:
            out.mkdir(parents=True, exist_ok=True)
            (out / "pack.json").write_text(json.dumps(pack, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as e:
            QMessageBox.warning(self, T("Save as a pack"), str(e))
            return
        QMessageBox.information(self, T("Save as a pack"),
                                T("Saved to {path}. Install it with Style ▸ Install from file, or share the folder.").format(path=str(out)))
