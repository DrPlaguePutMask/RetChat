"""Dialogs: key capture and add/edit trigger."""

from __future__ import annotations

import copy

from PyQt6.QtCore import QEvent, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QGuiApplication, QKeyEvent
from PyQt6.QtWidgets import (QAbstractSpinBox, QApplication, QButtonGroup, QWidget, QCheckBox, QComboBox, QDialog, QDoubleSpinBox,
                             QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea,
                             QSpinBox, QVBoxLayout)

from i18n import T, translate_tree
from bindings import (ACTIONS, BAR_FIELDS, DEFAULT_WEIGHTS, DONATE_FROM, MATCH_MODES, MAX_AMOUNT, ROLE_LABELS, ROLES,
                      SOURCES, Binding, normalize)
from input_block import split_keys
from media_view import MEDIA_FILTER, POSITIONS, media_kind
from input_sender import VK_NAMES, parse_key, pretty_key

_MOD_VKS = {0x10, 0x11, 0x12, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5, 0x5B, 0x5C}


class KeyCaptureDialog(QDialog):
    """Press a key / key combo / mouse button → ``captured(str)``."""
    captured = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Press a key")
        self.setFixedSize(380, 170)
        lay = QVBoxLayout(self)
        self._lbl = QLabel("Press a key, a key combination,\na mouse button or scroll the wheel…")
        self._lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl.setStyleSheet("font-size: 15px;")
        lay.addWidget(self._lbl, 1)
        hint = QLabel("Esc cancels")
        hint.setObjectName("muted")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(hint)
        translate_tree(self)

    def showEvent(self, e):
        super().showEvent(e)
        self.grabKeyboard()

    def done(self, r):
        self.releaseKeyboard()
        super().done(r)

    def _mods(self, m) -> list:
        out = []
        if m & Qt.KeyboardModifier.ControlModifier:
            out.append("Ctrl")
        if m & Qt.KeyboardModifier.ShiftModifier:
            out.append("Shift")
        if m & Qt.KeyboardModifier.AltModifier:
            out.append("Alt")
        if m & Qt.KeyboardModifier.MetaModifier:
            out.append("Win")
        return out

    def _finish(self, name: str, mods: list):
        res = "+".join(mods + [name])
        self.captured.emit(res)
        self.accept()

    def keyPressEvent(self, ev: QKeyEvent):
        if ev.key() == Qt.Key.Key_Escape and not ev.modifiers():
            self.reject()
            return
        vk = ev.nativeVirtualKey()
        if vk in _MOD_VKS or ev.key() in (Qt.Key.Key_Shift, Qt.Key.Key_Control, Qt.Key.Key_Alt,
                                          Qt.Key.Key_Meta, Qt.Key.Key_AltGr):
            return            # wait for the real key (lone modifiers: release handler)
        name = VK_NAMES.get(vk)
        if not name:
            name = f"Key_{vk}" if vk else ev.text() or f"Key_{ev.key()}"
        mods = self._mods(ev.modifiers())
        if name.startswith("num") and "Shift" in mods:
            pass
        self._finish(pretty_key(name), mods)

    def keyReleaseEvent(self, ev: QKeyEvent):
        # allow binding a modifier on its own (e.g. just "Shift")
        if ev.key() in (Qt.Key.Key_Shift, Qt.Key.Key_Control, Qt.Key.Key_Alt):
            self._finish({Qt.Key.Key_Shift: "Shift", Qt.Key.Key_Control: "Ctrl",
                          Qt.Key.Key_Alt: "Alt"}[ev.key()], [])

    def mousePressEvent(self, ev):
        names = {Qt.MouseButton.LeftButton: "MouseLeft", Qt.MouseButton.RightButton: "MouseRight",
                 Qt.MouseButton.MiddleButton: "MouseMiddle", Qt.MouseButton.XButton1: "MouseX1",
                 Qt.MouseButton.XButton2: "MouseX2"}
        n = names.get(ev.button())
        if n:
            self._finish(n, self._mods(ev.modifiers()))

    def wheelEvent(self, ev):
        self._finish("MouseWheelUp" if ev.angleDelta().y() > 0 else "MouseWheelDown",
                     self._mods(ev.modifiers()))


BAR_SIZES = ((0.7, "Small"), (1.0, "Normal"), (1.4, "Large"), (2.0, "Huge"))


class WrapLabel(QLabel):
    """A wrapped text that always has exactly the height its words need at its width.

    Qt works that out through its layouts ("height for width") and gets it wrong when texts change or parts are shown
    and hidden: the rows around it were then squeezed and their letters cut off.  This one tells Qt a fixed height."""

    def __init__(self, text: str = ""):
        super().__init__(text)
        self.setWordWrap(True)
        self._fit()

    def hasHeightForWidth(self) -> bool:
        return False

    def _fit(self):
        h = super().heightForWidth(max(40, self.width()))
        if h > 0 and (h != self.minimumHeight() or h != self.maximumHeight()):
            self.setFixedHeight(h)

    def setText(self, text: str):
        super().setText(text)
        self._fit()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit()

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self._fit()


def _sub_head(icon: str, text: str) -> QWidget:
    """A small heading inside a card (e.g. the Progress bar card's "Show" and "Colour" parts)."""
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 4, 0, 0)
    h.setSpacing(6)
    ic = QLabel(icon)
    ic.setProperty("noTranslate", True)
    h.addWidget(ic)
    t = QLabel(text)
    t.setStyleSheet("font-weight:700;color:#b9bfd3;font-size:12px")
    h.addWidget(t)
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    line.setStyleSheet("color:#2a3042;background:#2a3042;max-height:1px;border:none")
    h.addWidget(line, 1)
    return w


class BarSettings(QWidget):
    """A trigger's progress bar settings in two parts – Show (where, size, key) and Colour (the theme's or its own).

    Used by the trigger editor (one trigger) and the group editor (all triggers of a group at once).  In the group
    editor a setting the triggers don't share starts as "mixed" and is left alone unless it is changed."""

    def __init__(self, group_mode: bool = False, parent=None):
        super().__init__(parent)
        self.group_mode = group_mode
        self._color = "#7c5cff"
        self._color_mixed = False
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(7)

        v.addWidget(_sub_head("👁", "Show"))
        self.show_cb = QCheckBox("Show a progress bar")
        self.show_cb.setToolTip("A bar that fills up as chat types the word")
        v.addWidget(self.show_cb)
        r = QHBoxLayout()
        r.setSpacing(10)
        r.addSpacing(22)
        r.addWidget(QLabel("On:"))
        self.on_app = QCheckBox("App window")
        self.on_app.setToolTip("Above the chat in RetChat's own window")
        self.on_overlay = QCheckBox("Overlay")
        self.on_overlay.setToolTip("Above the chat on the overlay (the see-through window on top of your game)")
        self.on_obs = QCheckBox("OBS")
        self.on_obs.setToolTip("On the OBS browser source page")
        for cb in (self.on_app, self.on_overlay, self.on_obs):
            r.addWidget(cb)
        r.addStretch()
        v.addLayout(r)
        r = QHBoxLayout()
        r.addSpacing(22)
        r.addWidget(QLabel("Bar size"))
        self.size_cb = QComboBox()
        for k, t in BAR_SIZES:
            self.size_cb.addItem(t, k)
        self.size_cb.setToolTip("This trigger's bar compared with the others (all bars: Appearance ▸ Triggers)")
        r.addWidget(self.size_cb)
        r.addStretch()
        v.addLayout(r)
        r = QHBoxLayout()
        r.addSpacing(22)
        self.key = QCheckBox("Show the key on the bar")
        self.key.setToolTip("On: shot  →  MouseLeft    3 / 10\nOff: shot    3 / 10")
        r.addWidget(self.key)
        r.addStretch()
        v.addLayout(r)
        r = QHBoxLayout()
        r.addSpacing(22)
        self.count = QCheckBox("Show the count on the bar")
        self.count.setToolTip("On: shot    3 / 10\nOff: shot\nA trigger that starts at once (1) never shows a count.")
        r.addWidget(self.count)
        r.addStretch()
        v.addLayout(r)

        v.addWidget(_sub_head("🎨", "Colour"))
        self.theme = QCheckBox("Use the theme's colour")
        self.theme.setToolTip("On: the bar takes its colour from the chat theme (and changes with it).\n"
                              "Off: the bar uses the colour below.")
        v.addWidget(self.theme)
        r = QHBoxLayout()
        r.addSpacing(22)
        r.addWidget(QLabel("Own colour"))
        self.color_btn = QPushButton()
        self.color_btn.setProperty("noTranslate", True)
        self.color_btn.setFixedSize(64, 24)
        self.color_btn.setToolTip("Colour of the bar and its glow when it doesn't use the theme's colour")
        self.color_btn.clicked.connect(self._pick_color)
        r.addWidget(self.color_btn)
        r.addStretch()
        v.addLayout(r)

        self.mixed_hint = WrapLabel("“mixed” = the triggers differ – left as they are unless you change it.")
        self.mixed_hint.setStyleSheet("color:#8b90a5;font-size:11px")
        self.mixed_hint.hide()
        v.addWidget(self.mixed_hint)

        for cb in self._checks():
            cb.clicked.connect(lambda _=False, c=cb: c.setTristate(False))   # once touched: just on / off
            cb.stateChanged.connect(self._update)
        self._set_color("#7c5cff")

    def _checks(self):
        return (self.show_cb, self.on_app, self.on_overlay, self.on_obs, self.key, self.count, self.theme)

    def _check_of(self, field: str) -> QCheckBox:
        return {"show_progress": self.show_cb, "bar_app": self.on_app, "bar_overlay": self.on_overlay,
                "bar_obs": self.on_obs, "show_key": self.key, "show_count": self.count, "color_theme": self.theme}[field]

    def _update(self, *_):
        on = self.show_cb.checkState() != Qt.CheckState.Unchecked
        for w in (self.on_app, self.on_overlay, self.on_obs, self.size_cb, self.key, self.count, self.theme):
            w.setEnabled(on)
        en = on and self.theme.checkState() != Qt.CheckState.Checked
        self.color_btn.setEnabled(en)
        from PyQt6.QtWidgets import QGraphicsOpacityEffect
        eff = self.color_btn.graphicsEffect() or QGraphicsOpacityEffect(self.color_btn)
        eff.setOpacity(1.0 if en else 0.3)                # clearly unused while the theme's colour is on
        self.color_btn.setGraphicsEffect(eff)

    # ── colour ──
    def _set_color(self, c: str, mixed: bool = False):
        self._color, self._color_mixed = c, mixed
        if mixed:
            self.color_btn.setText(T("mixed"))
            self.color_btn.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #ff4655,stop:.5 #7c5cff,"
                                         "stop:1 #3ee6c1);color:white;border:1px solid #3a4158;border-radius:6px;")
        else:
            self.color_btn.setText("")
            self.color_btn.setStyleSheet(f"background:{c}; border:1px solid #3a4158; border-radius:6px;")

    def _pick_color(self):
        from PyQt6.QtGui import QColor
        from PyQt6.QtWidgets import QColorDialog
        c = QColorDialog.getColor(QColor(self._color), self, T("Progress bar colour"))
        if c.isValid():
            self._set_color(c.name())
            if self.theme.checkState() != Qt.CheckState.Unchecked:
                self.theme.setTristate(False)
                self.theme.setChecked(False)          # picking a colour means "use my colour"

    # ── values ──
    def load(self, items):
        """*items*: the triggers (or plain dicts) to show; several → values they don't share show as mixed."""
        vals = [i if isinstance(i, dict) else {f: getattr(i, f) for f in BAR_FIELDS} for i in items]
        if not vals:
            vals = [{f: getattr(Binding(word="", key=""), f) for f in BAR_FIELDS}]
        any_mixed = False
        for f in ("show_progress", "bar_app", "bar_overlay", "bar_obs", "show_key", "show_count", "color_theme"):
            cb = self._check_of(f)
            got = {bool(v.get(f, getattr(Binding(word="", key=""), f))) for v in vals}
            cb.blockSignals(True)
            if len(got) > 1:
                cb.setTristate(True)
                cb.setCheckState(Qt.CheckState.PartiallyChecked)
                any_mixed = True
            else:
                cb.setTristate(False)
                cb.setChecked(got.pop())
            cb.blockSignals(False)
        sizes = {float(v.get("bar_scale", 1.0) or 1.0) for v in vals}
        mi = self.size_cb.findData(None)
        if mi >= 0:
            self.size_cb.removeItem(mi)
        if len(sizes) > 1:
            self.size_cb.insertItem(0, T("mixed"), None)
            self.size_cb.setCurrentIndex(0)
            any_mixed = True
        else:
            sc = sizes.pop()
            self.size_cb.setCurrentIndex(min(range(self.size_cb.count()), key=lambda i: abs(self.size_cb.itemData(i) - sc)))
        cols = {str(v.get("color") or "#7c5cff").lower() for v in vals}
        self._set_color(sorted(cols)[0], mixed=len(cols) > 1)
        any_mixed = any_mixed or len(cols) > 1
        self.mixed_hint.setVisible(self.group_mode and any_mixed)
        self._update()

    def values(self) -> dict:
        """The settings that are set (a "mixed" one that wasn't touched is left out)."""
        out = {}
        for f in ("show_progress", "bar_app", "bar_overlay", "bar_obs", "show_key", "show_count", "color_theme"):
            st = self._check_of(f).checkState()
            if st != Qt.CheckState.PartiallyChecked:
                out[f] = st == Qt.CheckState.Checked
        if self.size_cb.currentData() is not None:
            out["bar_scale"] = float(self.size_cb.currentData())
        if not self._color_mixed:
            out["color"] = self._color
        return out


class _ScrollDialog(QDialog):
    """A dialog whose contents scroll when they are taller than the screen (4.7.1).

    ``body`` gets the contents, ``buttons`` (Cancel / Save) stays fixed under the scroll area,
    so it can always be reached – even on small or scaled screens."""

    def _make_body(self, min_w: int) -> QVBoxLayout:
        self._min_w = min_w
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 14)
        outer.setSpacing(8)
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._body = QWidget()
        self._body.setObjectName("scrollInner")
        root = QVBoxLayout(self._body)
        root.setSpacing(10)
        root.setContentsMargins(18, 18, 18, 6)
        self._scroll.setWidget(self._body)
        self._scroll.viewport().setAutoFillBackground(False)
        outer.addWidget(self._scroll, 1)
        self.buttons = QHBoxLayout()
        self.buttons.setContentsMargins(18, 0, 18, 0)
        outer.addLayout(self.buttons)
        return root

    def _needs(self) -> int:
        """The height the contents need."""
        for w in self._body.findChildren(QWidget):    # no box may be made lower than its text needs
            if isinstance(w, (QLineEdit, QComboBox, QAbstractSpinBox, QPushButton, QCheckBox)) \
                    and not isinstance(w.parentWidget(), (QComboBox, QAbstractSpinBox)) \
                    and w.minimumHeight() != w.maximumHeight() and w.minimumHeight() < w.sizeHint().height():
                w.setMinimumHeight(w.sizeHint().height())
        self._body.layout().activate()
        return self._body.layout().totalSizeHint().height()

    def _screen_rect(self):
        scr = self.screen() if self.isVisible() else None
        if scr is None and self.parentWidget() is not None:
            scr = self.parentWidget().screen()
        scr = scr or QGuiApplication.primaryScreen()
        return scr.availableGeometry()

    def _fit_screen(self):
        """As big as the contents need, but never taller / wider than the screen's free area."""
        av = self._screen_rect()
        bar = self._scroll.verticalScrollBar().sizeHint().width()
        lay = self.layout()
        m = lay.contentsMargins()
        extra_h = m.top() + m.bottom() + lay.spacing() + self.buttons.sizeHint().height()
        for i in range(lay.count()):                  # what else stays fixed around the scroll area (sample, note)
            it = lay.itemAt(i)
            if it.widget() is self._scroll or it.layout() is self.buttons or it.isEmpty():
                continue
            h = it.heightForWidth(max(self.width(), self._min_w)) if it.hasHeightForWidth() else it.sizeHint().height()
            extra_h += h + lay.spacing()
        want_w = max(self._min_w, self._body.minimumSizeHint().width() + bar + m.left() + m.right() + 4)
        want_h = self._needs() + extra_h + 2
        max_w = max(320, av.width() - 40)
        max_h = max(240, av.height() - 60)          # leave room for the title bar
        w, h = min(want_w, max_w), min(want_h, max_h)
        self.setMinimumWidth(min(want_w, max_w))
        self.setMinimumHeight(min(h, 260))
        self.resize(max(w, min(self.width(), max_w)), h)
        if self.isVisible():                        # keep the whole window on the screen
            g = self.frameGeometry()
            x = min(max(g.x(), av.left()), av.right() - g.width() + 1)
            y = min(max(g.y(), av.top()), av.bottom() - g.height() + 1)
            if (x, y) != (g.x(), g.y()):
                self.move(x, max(y, av.top()))

    def _guard_wheel(self):
        """The mouse wheel scrolls the dialog – it no longer changes a number box or list it passes over."""
        for w in self._body.findChildren(QWidget):
            if isinstance(w, (QAbstractSpinBox, QComboBox)):
                w.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
                w.installEventFilter(self)

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Type.Wheel and isinstance(obj, (QAbstractSpinBox, QComboBox)) \
                and not obj.hasFocus():
            QApplication.sendEvent(self._scroll.verticalScrollBar(), ev)
            return True
        return super().eventFilter(obj, ev)


class GroupDialog(_ScrollDialog):
    """Edit a group: its name, and progress bar settings for all its triggers at once."""

    def __init__(self, name: str, members, defaults: dict | None = None, taken=(), parent=None):
        super().__init__(parent)
        self._taken = set(taken)
        self.setWindowTitle("Edit group")
        root = self._make_body(480)

        def card(icon, title):
            fr = QFrame()
            fr.setObjectName("secCard")
            fr.setStyleSheet("QFrame#secCard{background:#151926;border:1px solid #2a3042;border-radius:10px}"
                             "QFrame#secCard QLabel{background:transparent;border:none}")
            lay = QVBoxLayout(fr)
            lay.setContentsMargins(10, 8, 10, 10)
            lay.setSpacing(8)
            head = QHBoxLayout()
            ic = QLabel(icon)
            ic.setProperty("noTranslate", True)
            head.addWidget(ic)
            t = QLabel(title)
            t.setStyleSheet("font-weight:700;font-size:13px;color:#e6e8ef")
            head.addWidget(t, 1)
            lay.addLayout(head)
            root.addWidget(fr)
            return lay

        lay = card("📁", "Group")
        r = QHBoxLayout()
        r.addWidget(QLabel("Name"))
        self.name = QLineEdit(name)
        self.name.setProperty("noTranslate", True)
        r.addWidget(self.name, 1)
        lay.addLayout(r)
        self.name_err = QLabel("")
        self.name_err.setStyleSheet("color:#ff8a8a; font-size:12px;")
        self.name_err.hide()
        lay.addWidget(self.name_err)

        lay = card("📊", "Progress bar – for all triggers in this group")
        n = len(members)
        note = WrapLabel(T("Changes here apply to the {n} trigger(s) in this group, and to new ones added to it.").format(n=n))
        note.setProperty("noTranslate", True)
        note.setStyleSheet("color:#8b90a5")
        lay.addWidget(note)
        self.bar = BarSettings(group_mode=True)
        lay.addWidget(self.bar)
        self.bar.load(list(members) or ([defaults] if defaults else []))

        btns = self.buttons
        btns.addStretch()
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        ok = QPushButton("Save")
        ok.setObjectName("primary")
        ok.setDefault(True)
        ok.clicked.connect(self._accept)
        btns.addWidget(cancel)
        btns.addWidget(ok)
        translate_tree(self)
        self._guard_wheel()
        self._fit_screen()

    def showEvent(self, e):
        super().showEvent(e)
        self._fit_screen()

    def _accept(self):
        n = self.name.text().strip()
        if not n:
            self.name.setFocus()
            return
        if n in self._taken:
            self.name_err.setText(T("A group called '{name}' already exists.").format(name=n))
            self.name_err.show()
            return
        self.accept()

    def group_name(self) -> str:
        return self.name.text().strip()

    def bar_values(self) -> dict:
        return self.bar.values()


class TriggerSample(QFrame):
    """The sample on top of the trigger editor: the trigger's real bar (filling up) and a message that starts it,
    in the chat's own look."""
    DONOR = {"toman": "donofa", "ruby": "aparat", "kicks": "kick", "bits": "twitch", "superchat": "youtube", "any": "reymit"}

    def __init__(self, app, parent=None):
        super().__init__(parent)
        from chat_view import ChatView
        from progress import ProgressStrip
        self.setObjectName("sampleCard")
        self.setStyleSheet("QFrame#sampleCard{background:#0e1016;border:1px solid #7c5cff;border-radius:10px}"
                           "QFrame#sampleCard QLabel{background:transparent;border:none}")
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 6, 10, 6)
        v.setSpacing(2)
        head = QLabel("👁  " + T("Sample – this is how it will look"))
        head.setProperty("noTranslate", True)
        head.setStyleSheet("font-weight:700;color:#b9bfd3;font-size:12px")
        v.addWidget(head)
        st = copy.copy(app.style_)
        st.fade_after, st.max_messages = 0.0, 1
        st.rain_enabled = st.theme_rain = st.theme_bursts_on = False
        st.show_events, st.event_kinds = True, ["donate"]      # shown here even if the chat hides donations
        st.show_history = True
        self.strip = ProgressStrip(st.bar_height, st.bar_font, st.bar_gap)
        self.strip.set_look(*app._bar_look())
        v.addWidget(self.strip)
        self.no_bar = QLabel(T("This trigger shows no progress bar."))
        self.no_bar.setProperty("noTranslate", True)
        self.no_bar.setObjectName("muted")
        v.addWidget(self.no_bar)
        self.view = ChatView(app.images, st)
        self.view.setFixedHeight(96)
        self.view.setMinimumWidth(40)
        v.addWidget(self.view)
        self.b = None
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._fill)
        self._timer.start(1100)

    def show_trigger(self, b: Binding):
        self.b = b
        b.acc = 0
        self.strip.rebuild([b] if b.show_progress else [])
        self.no_bar.setVisible(not b.show_progress)
        self.view.clear_chat()
        self.view.add_message(self._message(b))
        self._step = 0

    def _message(self, b: Binding) -> dict:
        import time
        import uuid
        word = b.donate_word if b.source == "donate" else b.word
        text = word or (T("e.g. the word you type below") if b.source == "word" else "")
        if b.match != "exact" and word:
            text = f"{word} …"
        who = T("Ali")
        msg = {"id": uuid.uuid4().hex, "source": "demo", "platform": "kick", "channel": "", "username": who, "text": text,
               "parts": [{"type": "text", "text": text}], "user_key": "demo:ali", "color": "#53fc18", "badges": [],
               "role": ["regular"], "history": True, "reply": None, "avatar": None, "proxy": "", "ts": time.time(),
               "bot": False, "_trigger": bool(word) or b.source == "donate", "_trigger_color": b.color}
        if b.source == "donate":
            kind, n = b.donate_from, b.min_amount
            ev = {"note": text}
            if kind in ("toman", "any"):
                ev.update(provider=self.DONOR[kind], toman=n if n and kind == "toman" else 50_000)
            elif kind == "ruby":
                ev["rubies"] = n or 30
            elif kind == "superchat":
                ev["amount"] = "$5.00"
            else:
                ev["amount"] = f"{n or 100:,} {'Kicks' if kind == 'kicks' else 'bits'}"
            msg.update(event="donate", ev={k: v for k, v in ev.items() if v}, parts=[], platform=self.DONOR[kind])
        return msg

    def _fill(self):
        """Fill the bar in a few steps, let it fire, start again."""
        b = self.b
        if b is None or not b.show_progress or not self.isVisible():
            return
        self._step += 1
        n = min(4, max(1, b.threshold))
        if self._step % (n + 2) <= n:
            b.acc = round(b.threshold * (self._step % (n + 2)) / n)
            self.strip.refresh()
            if b.acc >= b.threshold:
                self.strip.celebrate(b)
                b.acc = 0


class BindingDialog(_ScrollDialog):
    """Create / edit a :class:`Binding`.  ``test_press(key, hold, repeat)`` fires a test."""

    def __init__(self, binding: Binding | None, sender, parent=None, groups=None, group: str = "",
                 run_action=None, defaults: dict | None = None, new: bool | None = None, others=()):
        """*new*: is this a new trigger (default: yes without *binding*)?  *others*: the streamer's other triggers,
        for the "already used" note."""
        super().__init__(parent)
        self.sender_ = sender
        self._others = list(others)
        self._fit_soon = QTimer(self)         # fits the window once shown / hidden parts have been laid out
        self._fit_soon.setSingleShot(True)
        self._fit_soon.timeout.connect(self._fit)
        self.goto_donations = False           # closed with "Go to Donations": the caller goes there and comes back
        self.run_action = run_action          # runs any trigger action (for the Test button)
        self._groups = list(groups or ["General"])
        self.setWindowTitle("New trigger" if (binding is None if new is None else new) else "Edit trigger")
        self._build()
        if binding is None:                       # a new trigger starts with its group's bar settings
            binding = Binding(word="", key="", match="word", group=group or self._groups[0])
            for k_, v_ in (defaults or {}).items():
                if k_ in BAR_FIELDS:
                    setattr(binding, k_, v_)
        self._load(binding)
        self.group.setProperty("noTranslate", True)
        self.word.setProperty("noTranslate", True)
        self.key.setProperty("noTranslate", True)
        translate_tree(self)
        self._guard_wheel()
        self._look = None
        self._tick()
        self._ticker = QTimer(self)
        self._ticker.timeout.connect(self._tick)
        self._ticker.start(300)
        self._fit()

    def _tick(self):
        """Keep the sample, the notes and the donation sites' state right while the streamer edits."""
        b = self.binding()
        look = b.to_dict()
        if look != self._look:
            self._look = look
            self.don_name.setPlaceholderText(b.auto_title())
            amount_shown = self.don_min.value() > 0 and self.don_min.isVisibleTo(self)
            self.don_more.setVisible(amount_shown and not self.don_exact.isChecked())
            if self.don_exact.isVisibleTo(self) != amount_shown or self.don_too.isVisibleTo(self) == b.exact():
                self.don_exact.setVisible(amount_shown)
                self.don_too.setVisible(not b.exact())        # an exact amount never fits a bigger donation
                self._fit_soon.start(0)
            if self.sample is not None:
                self.sample.show_trigger(b)
            bigger = sorted((x for x in self._others if b.source == x.source == "donate" and not b.with_bigger
                             and x.donate_from == b.donate_from and normalize(x.donate_word) == normalize(b.donate_word)
                             and not x.exact() and not b.exact() and x.rank() > b.rank() and x.enabled), key=Binding.rank)
            self.don_next.setText(T("From {n} on, {name} starts instead.").format(
                n=f"\u2068{bigger[0].min_amount:,} {T(DONATE_FROM[b.donate_from][2])}\u2069",
                name=f"\u2068{bigger[0].title()}\u2069") if bigger else "")
            if bool(bigger) != self.don_next.isVisibleTo(self.don_box):
                self.don_next.setVisible(bool(bigger))
                self._fit_soon.start(0)
            same = [x for x in self._others if b.same_start(x)] if b.source == "donate" or b.word else []
            if same:
                names = ", ".join(f"⁨{x.title()}⁩ → ⁨{x.action_text()}⁩" for x in same[:2]) + (" …" if len(same) > 2 else "")
                self.same_note.setText("⚠  " + T("You already have a trigger for this: {names}. You can keep both – then "
                                                 "both start.").format(names=names))
            if bool(same) != self.same_note.isVisibleTo(self):
                self.same_note.setVisible(bool(same))
                if self.isVisible():
                    self._fit_soon.start(0)
        self._show_sites()

    def _fit(self):
        """Size the dialog to its (styled, translated) contents: number boxes wide enough for their
        values, and longer texts – e.g. Persian – never squeezed by the 520 px minimum."""
        import theme
        self.ensurePolished()
        for w in self.findChildren(QWidget):
            w.ensurePolished()
        theme.fit_number_boxes(self)
        self._fit_screen()

    def showEvent(self, e):
        super().showEvent(e)
        self._fit()                                   # the style sheet is fully applied now

    def _section(self, lay, text):
        l = QLabel(text)
        l.setObjectName("h2")
        lay.addWidget(l)

    CARD_ICONS = {"Group": "📁", "What starts it": "💬", "…then": "⚡", "Who counts, and how much": "👥",
                  "Progress bar": "📊"}

    def _cardify(self, root: QVBoxLayout):
        """Put each part of the editor (a heading and what follows it) in its own frame, like Appearance."""
        items = []
        while root.count():
            items.append(root.takeAt(0))
        card = None
        self._card_titles = {}                        # heading → its label (the last card's changes with the source)
        for it in items:
            w = it.widget()
            if isinstance(w, QFrame) and w.frameShape() == QFrame.Shape.HLine:
                w.hide()
                w.deleteLater()
                continue
            if isinstance(w, QLabel) and w.objectName() == "h2":
                fr = QFrame()
                fr.setObjectName("secCard")
                fr.setStyleSheet("QFrame#secCard{background:#151926;border:1px solid #2a3042;border-radius:10px}"
                                 "QFrame#secCard QLabel{background:transparent;border:none}")
                card = QVBoxLayout(fr)
                card.setContentsMargins(10, 8, 10, 10)
                card.setSpacing(8)
                head = QHBoxLayout()
                ic = QLabel(self.CARD_ICONS.get(w.text(), "•"))
                ic.setProperty("noTranslate", True)
                head.addWidget(ic)
                t = QLabel(T(w.text()))
                t.setStyleSheet("font-weight:700;font-size:13px;color:#e6e8ef")
                t.setProperty("noTranslate", True)
                self._card_titles[w.text()] = t
                head.addWidget(t, 1)
                card.addLayout(head)
                root.addWidget(fr)
                w.hide()
                w.deleteLater()
                continue
            target = card if card is not None else root
            if w is not None:
                target.addWidget(w)
            elif it.layout() is not None:
                target.addLayout(it.layout())
            elif it.spacerItem() is not None:
                target.addItem(it)

    def _build(self):
        root = self._make_body(520)
        app = self.parent()                           # the sample stays on top while the settings scroll under it
        self.sample = None
        if hasattr(app, "style_") and hasattr(app, "images"):
            self.sample = TriggerSample(app)
            top = QHBoxLayout()
            top.setContentsMargins(18, 14, 18, 0)
            top.addWidget(self.sample)
            self.layout().insertLayout(0, top)
        self.same_note = WrapLabel()                     # under the settings, right above Cancel / Save
        self.same_note.setProperty("noTranslate", True)
        self.same_note.setStyleSheet("color:#f59e0b;font-size:12px;padding:0 18px")
        self.same_note.hide()
        self.layout().insertWidget(self.layout().count() - 1, self.same_note)

        self._section(root, "Group")
        gr = QHBoxLayout()
        self.group = QComboBox()
        self.group.setEditable(True)
        self.group.addItems(self._groups)
        self.group.setToolTip("Pick a group or type a new name (e.g. CS GO, Valorant)")
        gr.addWidget(self.group, 1)
        root.addLayout(gr)

        self._section(root, "What starts it")
        r = QHBoxLayout()
        r.setSpacing(8)
        self.src_btn, grp = {}, QButtonGroup(self)    # two buttons, one of them pressed
        for k, v in SOURCES.items():
            b = QPushButton(v)
            b.setObjectName("srcBtn")
            b.setCheckable(True)
            b.setAutoDefault(False)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(self._on_source)
            grp.addButton(b)
            r.addWidget(b, 1)
            self.src_btn[k] = b
        self.src_btn["word"].setChecked(True)
        root.addLayout(r)
        self.word_row = QWidget()
        r = QHBoxLayout(self.word_row)
        r.setContentsMargins(0, 0, 0, 0)
        self.word = QLineEdit()
        self.word.setPlaceholderText("e.g.  gg   or   سلام")
        r.addWidget(self.word, 2)
        self.match = QComboBox()
        for k, v in MATCH_MODES.items():
            self.match.addItem(v, k)
        r.addWidget(self.match, 3)
        root.addWidget(self.word_row)
        self._build_donation(root)

        self._section(root, "…then")
        self.action = QComboBox()
        for k, v in ACTIONS.items():
            self.action.addItem(v, k)
        self.action.currentIndexChanged.connect(self._on_action)
        root.addWidget(self.action)
        r = QHBoxLayout()
        self.key = QLineEdit()
        self.key.setPlaceholderText("Click Record, or type e.g. Ctrl+F1, Space, MouseMiddle")
        self.key.textChanged.connect(self._validate_key)
        r.addWidget(self.key, 1)
        rec = QPushButton("⏺  Record")
        rec.clicked.connect(self._record)
        r.addWidget(rec)
        self.special = QPushButton("Special keys  ▾")
        self.special.setAutoDefault(False)
        self.special.setToolTip("Keys that Record can't catch, because Windows or RetChat uses them: Esc, Alt+F4 …")
        self.special.clicked.connect(self._special_menu)
        r.addWidget(self.special)
        self.key_row = r
        root.addLayout(r)
        self.key_err = QLabel("")
        self.key_err.setStyleSheet("color:#ff8a8a; font-size:12px;")
        root.addWidget(self.key_err)

        r = QHBoxLayout()
        self.hold_lbl = QLabel("Hold for")
        r.addWidget(self.hold_lbl)
        self.hold = QSpinBox()
        self.hold.setRange(10, 5000)
        self.hold.setSuffix(" ms")
        self.hold.setToolTip("How long the key stays down. Games often need 50–150 ms.")
        r.addWidget(self.hold)
        r.addSpacing(12)
        self.repeat_lbl = QLabel("Repeat")
        r.addWidget(self.repeat_lbl)
        self.repeat = QSpinBox()
        self.repeat.setRange(1, 50)
        self.repeat.setSuffix("×")
        r.addWidget(self.repeat)
        self.dur_lbl = QLabel("For")
        r.addWidget(self.dur_lbl)
        self.duration = QDoubleSpinBox()
        self.duration.setRange(0.5, 600)
        self.duration.setDecimals(1)
        self.duration.setSuffix(" s")
        r.addWidget(self.duration)
        r.addStretch()
        self.test_btn = QPushButton("▶  Test in 3 s")
        self.test_btn.setToolTip("Switch to your game – the key is pressed after 3 seconds")
        self.test_btn.clicked.connect(self._test)
        r.addWidget(self.test_btn)
        root.addLayout(r)
        self._build_media(root)
        self.action_hint = WrapLabel("")
        self.action_hint.setObjectName("muted")
        root.addWidget(self.action_hint)

        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color:#2a3042;")
        root.addWidget(line)

        self._section(root, "Who counts, and how much")
        self.role_box = QWidget()
        grid = QGridLayout(self.role_box)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(14)
        grid.addWidget(QLabel("Role"), 0, 0)
        hdr = QLabel("Points per message")
        hdr.setObjectName("muted")
        grid.addWidget(hdr, 0, 1)
        self.role_cb, self.weight = {}, {}
        for i, role in enumerate(ROLES, start=1):
            cb = QCheckBox(ROLE_LABELS[role])
            sp = QSpinBox()
            sp.setRange(0, 1_000_000)
            cb.toggled.connect(sp.setEnabled)
            self.role_cb[role], self.weight[role] = cb, sp
            grid.addWidget(cb, i, 0)
            grid.addWidget(sp, i, 1)
        root.addWidget(self.role_box)

        r = QHBoxLayout()
        self.thr_lbl = QLabel("Fire when points reach")
        self.thr_lbl.setProperty("noTranslate", True)     # set by _on_source, like the next check box
        r.addWidget(self.thr_lbl)
        self.threshold = QSpinBox()
        self.threshold.setRange(1, 100_000_000)
        r.addWidget(self.threshold)
        r.addStretch()
        root.addLayout(r)
        r = QHBoxLayout()
        r.addWidget(QLabel("Cooldown after firing"))
        self.cooldown = QDoubleSpinBox()
        self.cooldown.setRange(0, 3600)
        self.cooldown.setDecimals(1)
        self.cooldown.setSuffix(" s")
        r.addWidget(self.cooldown)
        r.addStretch()
        root.addLayout(r)
        self.unique = QCheckBox()
        self.unique.setProperty("noTranslate", True)
        root.addWidget(self.unique)
        self._section(root, "Progress bar")
        self.bar = BarSettings()
        root.addWidget(self.bar)

        self._cardify(root)
        root.addStretch()                             # spare height goes under the cards, not into them
        btns = self.buttons
        btns.addStretch()
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        ok = QPushButton("Save")
        ok.setObjectName("primary")
        ok.setDefault(True)
        ok.clicked.connect(self._accept)
        btns.addWidget(cancel)
        btns.addWidget(ok)

    def _build_donation(self, root):
        """Settings for "A donation" as the start: which ones, and from which amount."""
        self.don_box = QWidget()
        v = QVBoxLayout(self.don_box)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        r = QHBoxLayout()
        r.addWidget(QLabel("Which"))
        self.don_from = QComboBox()
        for k, (text, _short, _unit) in DONATE_FROM.items():
            self.don_from.addItem(text, k)
        self.don_from.currentIndexChanged.connect(self._on_source)
        r.addWidget(self.don_from, 1)
        v.addLayout(r)
        r = QHBoxLayout()
        self.don_min_lbl = QLabel("Donation amount")
        r.addWidget(self.don_min_lbl)
        self.don_min = QSpinBox()
        self.don_min.setRange(0, MAX_AMOUNT)
        self.don_min.setGroupSeparatorShown(True)
        self.don_min.setSpecialValueText("Any amount")
        self.don_min.setToolTip("Smaller donations don't count for this trigger")
        r.addWidget(self.don_min)
        self.don_more = QLabel("or more")
        r.addWidget(self.don_more)
        r.addStretch()
        v.addLayout(r)
        self.don_exact = QCheckBox("Exactly this amount")
        self.don_exact.setToolTip("On: only a donation of exactly this amount starts the trigger, not a bigger one.\n"
                                  "Off: this amount or more.")
        v.addWidget(self.don_exact)
        self.don_next = WrapLabel()                      # "From 100,000 Toman on, … starts instead."
        self.don_next.setProperty("noTranslate", True)
        self.don_next.setObjectName("muted")
        self.don_next.hide()
        v.addWidget(self.don_next)
        self.don_too = QCheckBox("Also start on bigger donations")
        self.don_too.setToolTip("Off: when several donation triggers fit, only the best one starts – one whose word is in "
                                "the message first, then the one with the biggest amount.\n"
                                "On: this one always starts too, for example a GIF for every donation.")
        v.addWidget(self.don_too)
        self.don_word_on = QCheckBox("Only when the donor's message says:")
        self.don_word_on.setToolTip("Off: every donation of this amount starts the trigger, whatever its message says")
        self.don_word_on.toggled.connect(self._on_word_box)
        v.addWidget(self.don_word_on)
        self.don_word_row = QWidget()                 # greyed out while the box above isn't ticked
        r = QHBoxLayout(self.don_word_row)
        r.setContentsMargins(0, 0, 0, 0)
        r.addSpacing(22)
        self.don_word = QLineEdit()
        self.don_word.setProperty("noTranslate", True)
        self.don_word.setPlaceholderText(T("a word, e.g. jump"))
        r.addWidget(self.don_word, 2)
        self.don_match = QComboBox()
        for k, t in MATCH_MODES.items():
            self.don_match.addItem(t, k)
        r.addWidget(self.don_match, 3)
        v.addWidget(self.don_word_row)
        v.addSpacing(6)                               # the title below is a thing of its own
        r = QHBoxLayout()
        r.addWidget(QLabel("Title on the bar"))
        self.don_name = QLineEdit()
        self.don_name.setProperty("noTranslate", True)
        self.don_name.setMaxLength(60)
        self.don_name.setToolTip(T("Your own title for this trigger's bar. Empty: RetChat writes one from the settings."))
        r.addWidget(self.don_name, 1)
        v.addLayout(r)
        self.don_hint = WrapLabel()
        self.don_hint.setProperty("noTranslate", True)
        self.don_hint.setObjectName("muted")
        v.addWidget(self.don_hint)
        self.don_go = QPushButton("Go to Donations  →")
        self.don_go.setAutoDefault(False)
        self.don_go.setCursor(Qt.CursorShape.PointingHandCursor)
        self.don_go.setToolTip("Opens the Donations tab to enter a key or connect. Your trigger is kept: "
                               "a button there brings you back to it.")
        self.don_go.clicked.connect(self._go_donations)
        v.addWidget(self.don_go)
        root.addWidget(self.don_box)

    def _on_word_box(self, on: bool):
        from PyQt6.QtWidgets import QGraphicsOpacityEffect
        self.don_word_row.setEnabled(on)
        eff = self.don_word_row.graphicsEffect() or QGraphicsOpacityEffect(self.don_word_row)
        eff.setOpacity(1.0 if on else 0.35)           # plainly off, but still there: one sees what the tick is for
        self.don_word_row.setGraphicsEffect(eff)
        self.don_word.setStyleSheet("")
        if on and self.isVisible():
            self.don_word.setFocus()

    def _go_donations(self):
        self.goto_donations = True
        self.reject()

    def _show_sites(self):
        """Which donation sites are connected – when none is, but a key is there, connect it (once)."""
        if self.source() != "donate":
            return
        kind, app = self.don_from.currentData(), self.parent()
        overview = getattr(app, "donation_overview", None)
        if kind not in ("toman", "any") or overview is None:
            text, go = (T("Super Chats come in many currencies, so every one of them counts.") if kind == "superchat"
                        else T("From the chat of your connected channels.")), False
        else:
            if not getattr(self, "_tried", False):
                self._tried = True
                app.connect_known_donations()
            rows = overview()
            live = [n for n, st, _why in rows if st == "live"]
            marks = {"live": "●  " + T("Connected"), "connecting": "…  " + T("Connecting…"),
                     "error": "✗  " + T("Not connected"), "stopped": "○  " + T("Not connected")}
            lines = [f"{marks[st]}: {n}" + (f" – {why}" if why and st == "error" else "") for n, st, why in rows]
            if not rows:
                lines = [T("No donation site has a key yet, so no donation can start this trigger. Add a key in the "
                           "Donations tab.") if kind == "toman" else
                         T("No donation site has a key yet, so only gifts on the streaming sites count.")]
            text, go = "\n".join(lines), not live
        colour = "#8b90a5" if not go else "#f59e0b"
        if (text, go) != getattr(self, "_sites_shown", None):
            self._sites_shown = (text, go)
            self.don_hint.setText(text)
            self.don_hint.setStyleSheet(f"color:{colour}")
            self.don_go.setVisible(go)
            if self.isVisible():
                self._fit_soon.start(0)

    def source(self) -> str:
        return "donate" if self.src_btn["donate"].isChecked() else "word"

    def set_source(self, source: str):
        self.src_btn[source if source in self.src_btn else "word"].setChecked(True)
        self._on_source()

    def _on_source(self, *_):
        don = self.source() == "donate"
        self.word_row.setVisible(not don)
        self.don_box.setVisible(don)
        self.role_box.setVisible(not don)
        self._card_titles["Who counts, and how much"].setText(T("How many" if don else "Who counts, and how much"))
        self.thr_lbl.setText(T("Fire after this many donations" if don else "Fire when points reach"))
        self.unique.setText(T("Each donor counts only once per round" if don else
                              "Each viewer counts only once per round (stops one person spamming)"))
        kind = self.don_from.currentData()
        unit = DONATE_FROM[kind][2]
        self.don_min.setVisible(bool(unit))
        self.don_min_lbl.setVisible(bool(unit))
        self.don_min.setSuffix(" " + T(unit) if unit else "")
        self.don_min.setSingleStep(10_000 if kind == "toman" else 10)
        if hasattr(self, "_min_w") and self.isVisible():
            self._fit_soon.start(0)

    def _build_media(self, root):
        """Settings for the "Show a picture / GIF / video" action."""
        from PyQt6.QtWidgets import QWidget
        self.media_box = QWidget()
        v = QVBoxLayout(self.media_box)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        r = QHBoxLayout()
        self.media_path = QLineEdit()
        self.media_path.setPlaceholderText("Picture, GIF or video file (png, jpg, gif, webp, mp4, webm…)")
        self.media_path.setProperty("noTranslate", True)
        self.media_path.textChanged.connect(lambda _: self._validate_media())
        r.addWidget(self.media_path, 1)
        browse = QPushButton("Browse…")
        browse.clicked.connect(self._browse_media)
        r.addWidget(browse)
        v.addLayout(r)
        r = QHBoxLayout()
        r.addWidget(QLabel("Size"))
        self.media_size = QSpinBox()
        self.media_size.setRange(5, 100)
        self.media_size.setSuffix(" %")
        self.media_size.setToolTip("How big, compared with the screen (ignored for 'Whole screen')")
        r.addWidget(self.media_size)
        r.addSpacing(8)
        r.addWidget(QLabel("Position"))
        self.media_pos = QComboBox()
        for k, t in POSITIONS.items():
            self.media_pos.addItem(t, k)
        self.media_pos.currentIndexChanged.connect(
            lambda _: self.media_size.setEnabled(self.media_pos.currentData() != "fill"))
        r.addWidget(self.media_pos)
        r.addSpacing(8)
        self.media_vol_lbl = QLabel("Sound")
        r.addWidget(self.media_vol_lbl)
        self.media_vol = QSpinBox()
        self.media_vol.setRange(0, 100)
        self.media_vol.setSuffix(" %")
        self.media_vol.setToolTip("Volume of a video's sound (0 = silent)")
        r.addWidget(self.media_vol)
        r.addStretch()
        v.addLayout(r)
        r = QHBoxLayout()
        self.media_screen = QCheckBox("On my screen")
        self.media_screen.setToolTip("On top of every window on the monitor chosen under Appearance ▸ Emoji rain")
        r.addWidget(self.media_screen)
        r.addSpacing(10)
        self.media_obs = QCheckBox("On stream (OBS \"Rain + media\" page)")
        self.media_obs.setToolTip("Shows on the OBS page from the \"Rain + media\" link (OBS tab)")
        r.addWidget(self.media_obs)
        r.addStretch()
        v.addLayout(r)
        self.media_err = QLabel("")
        self.media_err.setStyleSheet("color:#ff8a8a; font-size:12px;")
        v.addWidget(self.media_err)
        root.addWidget(self.media_box)

    def _browse_media(self):
        from PyQt6.QtWidgets import QFileDialog
        import os
        start = os.path.dirname(self.media_path.text().strip()) or os.path.expanduser("~")
        path, _ = QFileDialog.getOpenFileName(self, T("Choose a picture, GIF or video"), start, MEDIA_FILTER)
        if path:
            self.media_path.setText(os.path.normpath(path))

    def _validate_media(self) -> bool:
        import os
        path = self.media_path.text().strip()
        kind = media_kind(path)
        if not path:
            msg = T("⚠  Choose a file")
        elif not kind:
            msg = T("⚠  Not a supported picture, GIF or video file")
        elif not os.path.isfile(path):
            msg = T("⚠  File not found")
        else:
            msg = ""
        self.media_err.setText(msg)
        self.media_err.setVisible(bool(msg))
        self.media_vol.setEnabled(kind == "video")
        return not msg

    def _load(self, b: Binding):
        if b.group not in self._groups:
            self.group.addItem(b.group)
        self.group.setCurrentText(b.group)
        self.word.setText(b.word)
        self.src_btn[b.source].setChecked(True)
        self.don_from.setCurrentIndex(max(0, self.don_from.findData(b.donate_from)))
        self.don_min.setValue(b.min_amount)
        self.don_word.setText(b.donate_word)
        self.don_match.setCurrentIndex(max(0, self.don_match.findData(b.match)))
        self.don_word_on.setChecked(bool(b.donate_word))
        self._on_word_box(bool(b.donate_word))
        self.don_name.setText(b.name)
        self.don_too.setChecked(b.with_bigger)
        self.don_exact.setChecked(b.exact_amount)
        i = self.match.findData(b.match)
        self.match.setCurrentIndex(max(0, i))
        self.key.setText(b.key)
        self.media_path.setText(b.media_path)
        self.media_size.setValue(b.media_size)
        self.media_pos.setCurrentIndex(max(0, self.media_pos.findData(b.media_pos)))
        self.media_vol.setValue(b.media_volume)
        self.media_screen.setChecked(b.media_screen)
        self.media_obs.setChecked(b.media_obs)
        self.action.setCurrentIndex(max(0, self.action.findData(b.action)))
        self._on_action()
        self.duration.setValue(b.duration)
        self._on_action()
        self.hold.setValue(b.hold_ms)
        self.repeat.setValue(b.repeat)
        for role in ROLES:
            self.role_cb[role].setChecked(role in b.allowed_roles)
            self.weight[role].setValue(int(b.weights.get(role, DEFAULT_WEIGHTS[role])))
            self.weight[role].setEnabled(role in b.allowed_roles)
        self.threshold.setValue(b.threshold)
        self.cooldown.setValue(b.cooldown)
        self.unique.setChecked(b.unique_users)
        self._enabled = b.enabled
        self.bar.load([b])
        self._on_source()

    def _act(self) -> str:
        return self.action.currentData() or "press"

    def _on_action(self, *_):
        a = self._act()
        keyed = a in ("press", "block_key")
        for w in (self.key, self.key_err):
            w.setVisible(keyed)
        for i in range(self.key_row.count()):
            w = self.key_row.itemAt(i).widget()
            if w:
                w.setVisible(keyed)
        for w in (self.hold_lbl, self.hold, self.repeat_lbl, self.repeat):
            w.setVisible(a == "press")
        for w in (self.dur_lbl, self.duration):
            w.setVisible(a != "press")
        self.dur_lbl.setText(T("Shut down after") if a == "shutdown" else T("Show for") if a == "media" else T("For"))
        self.media_box.setVisible(a == "media")
        if a == "shutdown":
            self.duration.setMinimum(10)
        elif a == "media":
            self.duration.setMinimum(0)
        else:
            self.duration.setMinimum(0.5)
        # 0 s = show the GIF / video once to the end (a picture stays 5 s)
        self.duration.setSpecialValueText(T("until it ends") if a == "media" else "")
        if a == "media":
            self._validate_media()
        self.key.setPlaceholderText(T("Keys to block, e.g.  W   or   W, A, S, D   or   MouseLeft")
                                    if a == "block_key" else
                                    T("Click Record, or type e.g. Ctrl+F1, Space, MouseMiddle"))
        hints = {
            "press": "",
            "block_key": T("These keys / mouse buttons stop working for the set time. "
                           "Emergency: press Esc 5 times quickly to unblock everything."),
            "block_keyboard": T("Your whole keyboard stops working for the set time (RetChat's own trigger "
                                "presses still work). Emergency: press Esc 5 times quickly."),
            "block_mouse": T("Mouse movement, buttons and wheel stop working for the set time. In a game this needs "
                             "RetChat to run as administrator; then the keyboard is blocked too (Windows can only "
                             "block both together) and Ctrl+Alt+Del ends it early. Without administrator: press Esc "
                             "5 times quickly to end it."),
            "shutdown": T("⚠ Windows shuts the PC down after the delay – unsaved work is lost. "
                          "RetChat shows a window where you can cancel it. Use a high threshold!"),
            "media": T("Shows the file on top of everything (clicks go through it). Set the time to 0 to play a "
                       "GIF / video once to the end. A short video repeats until the time is up."),
        }
        self.action_hint.setText(hints.get(a, ""))
        self.action_hint.setStyleSheet("color:#ff8a8a;" if a == "shutdown" else "")
        self.action_hint.setVisible(bool(hints.get(a)))
        self.test_btn.setEnabled(a != "shutdown")
        self.test_btn.setToolTip(T("Not available for shut down") if a == "shutdown" else
                                 T("Switch to your game – the action happens after 3 seconds"))
        self._validate_key()
        if hasattr(self, "_min_w"):
            self._fit_screen()

    # keys Record can't catch: (key, what it does)
    SPECIAL_KEYS = (("Esc", ""), ("Alt+F4", "closes the game or window in front"), ("Alt+Tab", "switches windows"),
                    ("Win", "Start menu"), ("Win+D", "shows the desktop"), ("Win+Tab", "all windows"),
                    ("Ctrl+Shift+Esc", "Task Manager"), ("PrintScreen", ""))
    SPECIAL_BLOCK = ("Esc", "Tab", "Win", "PrintScreen")

    def special_menu(self):
        from PyQt6.QtWidgets import QMenu
        block = self._act() == "block_key"            # combinations can't be blocked, single keys can
        m = QMenu(self)
        for k, what in ([(k, "") for k in self.SPECIAL_BLOCK] if block else self.SPECIAL_KEYS):
            a = m.addAction(f"\u2066{k}\u2069" + (f"   –   {T(what)}" if what else ""))
            a.triggered.connect(lambda _=False, x=k: self._pick_special(x))
        return m

    def _special_menu(self):
        self.special_menu().exec(self.special.mapToGlobal(self.special.rect().bottomLeft()))

    def _pick_special(self, key: str):
        if self._act() == "block_key":                # a list of keys: add to it
            have = split_keys(self.key.text())
            if key.lower() not in [k.lower() for k in have]:
                self.key.setText(", ".join(have + [key]))
        else:
            self.key.setText(key)

    def _record(self):
        d = KeyCaptureDialog(self)
        d.captured.connect(self.key.setText)
        d.exec()

    def _validate_key(self) -> bool:
        try:
            a = self._act() if hasattr(self, "action") else "press"
            if a == "block_key":
                for k in split_keys(self.key.text()):
                    parse_key(k)
            elif a == "press" and self.key.text().strip():
                parse_key(self.key.text())
            self.key_err.setText("")
            return True
        except ValueError as e:
            self.key_err.setText(f"⚠  {e}")
            return False

    def _test(self):
        a = self._act()
        if a == "shutdown":
            return
        if a in ("press", "block_key") and (not self.key.text().strip() or not self._validate_key()):
            return
        self._count = 3
        self.test_btn.setEnabled(False)

        def tick():
            if self._count == 0:
                if self.run_action:
                    self.run_action(self.binding())
                else:
                    self.sender_.press(self.key.text().strip(), self.hold.value(), self.repeat.value())
                self.test_btn.setText(T("▶  Test in 3 s"))
                self.test_btn.setEnabled(True)
                return
            self.test_btn.setText(T("Pressing in {n}…").format(n=self._count))
            self._count -= 1
            self._test_timer.start(1000)
        self._test_timer = QTimer(self)               # closing the dialog ends the countdown
        self._test_timer.setSingleShot(True)
        self._test_timer.timeout.connect(tick)
        tick()

    def _accept(self):
        don = self.source() == "donate"
        if not don and not self.word.text().strip():
            self.word.setFocus()
            self.word.setStyleSheet("border-color:#ef4444;")
            return
        if don and self.don_word_on.isChecked() and not self.don_word.text().strip():
            self.don_word.setFocus()
            self.don_word.setStyleSheet("border-color:#ef4444;")
            return
        if self._act() in ("press", "block_key") and (not self.key.text().strip() or not self._validate_key()):
            self.key.setFocus()
            self.key.setStyleSheet("border-color:#ef4444;")
            return
        if self._act() == "media":
            if not self._validate_media():
                self.media_path.setFocus()
                return
            if not (self.media_screen.isChecked() or self.media_obs.isChecked()):
                self.media_err.setText(T("⚠  Tick 'On my screen' and/or 'On stream'"))
                self.media_err.setVisible(True)
                return
        if not don and not any(cb.isChecked() for cb in self.role_cb.values()):
            self.key_err.setText(T("⚠  Allow at least one role"))
            return
        self.accept()

    def binding(self) -> Binding:
        don = self.source() == "donate"
        return Binding(
            word="" if don else self.word.text().strip(), key=self.key.text().strip(),
            source=self.source(), donate_from=self.don_from.currentData(), min_amount=self.don_min.value(),
            exact_amount=don and self.don_exact.isChecked(),
            allowed_roles={r for r, cb in self.role_cb.items() if cb.isChecked()} or set(ROLES),
            threshold=self.threshold.value(),
            weights={r: sp.value() for r, sp in self.weight.items()},
            donate_word=self.don_word.text().strip() if don and self.don_word_on.isChecked() else "",
            name=self.don_name.text().strip() if don else "", with_bigger=don and self.don_too.isChecked() and not (
                self.don_exact.isChecked() and self.don_min.value() > 0),
            match=(self.don_match if don else self.match).currentData(), cooldown=self.cooldown.value(),
            unique_users=self.unique.isChecked(), hold_ms=self.hold.value(),
            repeat=self.repeat.value(), enabled=getattr(self, "_enabled", True),
            group=self.group.currentText().strip() or "General",
            **self.bar.values(),
            action=self._act(), duration=self.duration.value(),
            media_path=self.media_path.text().strip(), media_size=self.media_size.value(),
            media_pos=self.media_pos.currentData() or "center", media_volume=self.media_vol.value(),
            media_screen=self.media_screen.isChecked(), media_obs=self.media_obs.isChecked(),
        )
