"""The Games tab: choose a game → its few settings and Start → while it runs, only its state and its controls.

Four kinds of pages in one stack:

* ``pick``      a card per game, and the way to the settings all games share
* a game's name its own page: the settings that matter and Start; the rest is folded under "More"
* ``run``       what is going on now, and the buttons that make sense at that moment
* ``settings``  where games show, moderators, chat delay

Every setting's widget is registered with :meth:`GamesTab._bind`, so loading and saving need no list of their own."""

from __future__ import annotations

import math
from typing import Callable, Dict, List, Optional

from PyQt6.QtCore import QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (QAbstractButton, QButtonGroup, QCheckBox, QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout,
                             QLabel, QLineEdit, QMessageBox, QPushButton, QScrollArea, QSizePolicy, QSpinBox,
                             QStackedWidget, QVBoxLayout, QWidget)

import game_art
import games as G
import i18n
import theme
from bindings import DONATE_FROM, Binding
from game_text import EMOJI, NAMES, lab, num, platform_name
from i18n import T

GAMES = ("poll", "raffle", "wheel", "boss", "war", "race", "word", "predict")
LINES = {"poll": "Ask chat a question", "raffle": "Pick a random winner",
         "wheel": "Donations and chat spin it, and it really happens", "boss": "Chat beats the boss, or you are safe",
         "war": "Which chat pulls harder?", "race": "Viewers run across your stream",
         "word": "Chat finds a hidden word together", "predict": "Viewers use points to guess what happens"}
HOW = {"poll": "Viewers type the number or the answer. The last vote counts.",
       "raffle": "Viewers type the word once. A name is drawn at the end.",
       "wheel": "The wheel stays on your stream until you stop it. What it lands on really happens.",
       "boss": "Chat hits the boss by typing. If chat wins in time, you get the punishment.",
       "war": "Tug of war. For sites, the share of viewers counts, so a small site can win.",
       "race": "Viewers type the word to get a runner with their name. Who wins is pure luck.",
       "word": "Viewers vote for letters. The letter with the most votes is played.",
       "predict": "Start it before your round. Afterwards you choose what happened. Points only, no money."}
COMMAND = {"poll": "!poll 60 Best map? | Dust | Mirage", "raffle": "!raffle !join 2m", "wheel": "!wheel  ·  !spin", "boss": "!boss 2m",
           "war": "!war  ·  !war Cats | Dogs", "race": "!race 60", "word": "!word", "predict": "!predict 60 Will I win? | Yes | No"}
DONATIONS = {"toman": "Toman", "ruby": "Aparat rubies", "kicks": "Kicks", "bits": "Bits", "superchat": "Super Chat",
             "any": "Any donation"}
LTR = "\u200e"


# ── small helpers ─────────────────────────────────────────────────────────────

def label(text="", obj=None, muted=False, wrap=False, raw=False) -> QLabel:
    lb = QLabel(text)
    if obj:
        lb.setObjectName(obj)
    if muted:
        lb.setProperty("muted", True)
    if wrap:
        lb.setWordWrap(True)
        lb.setMinimumWidth(60)
    if raw:                                         # already in the app's language, or the streamer's own text
        lb.setProperty("noTranslate", True)
    return lb


def button(text, cb=None, obj=None, tip=None) -> QPushButton:
    b = QPushButton(text)
    if obj:
        b.setObjectName(obj)
    if tip:
        b.setToolTip(tip)
    if cb:
        b.clicked.connect(lambda _=False: cb())
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


def secs_box(lo: int, hi: int, zero_text: str = "") -> QSpinBox:
    s = QSpinBox()
    s.setRange(lo, hi)
    s.setSuffix(" s")
    if zero_text:
        s.setSpecialValueText(zero_text)
    return s


def number_box(lo: int, hi: int) -> QSpinBox:
    s = QSpinBox()
    s.setRange(lo, hi)
    return s


def line_edit(hint: str = "", length: int = 60, raw: bool = False) -> QLineEdit:
    e = QLineEdit()
    e.setMaxLength(length)
    if hint:
        e.setPlaceholderText(hint)
    if raw:
        e.setProperty("noTranslate", True)
    return e


def card() -> tuple:
    fr = QFrame()
    fr.setObjectName("card")
    v = QVBoxLayout(fr)
    v.setContentsMargins(12, 11, 12, 12)
    v.setSpacing(8)
    return fr, v


def row(text: str, *widgets) -> QHBoxLayout:
    r = QHBoxLayout()
    r.setSpacing(8)
    r.addWidget(label(text, wrap=True), 1)
    for w in widgets:
        r.addWidget(w)
    return r


def what_happens(act: Optional[dict]) -> str:
    """An action in plain words: "Block the mouse · 10 s"."""
    if not act:
        return T("just the text")
    b = Binding.from_dict(act)
    secs = num(T("{n} s").format(n=f"{b.duration:g}"))
    key = LTR + b.key + LTR
    return {"press": f"{T('RetChat presses a key')}: {key}", "block_key": f"{T('Block these keys')}: {key} · {secs}",
            "block_keyboard": f"{T('Block the whole keyboard')} · {secs}", "block_mouse": f"{T('Block the mouse')} · {secs}",
            "shutdown": f"⏻ {T('Shut down the PC')}"}.get(b.action) or b.action_text()


class Fold(QWidget):
    """"More ▾": a part that is closed until it is needed."""

    def __init__(self, title: str = "More"):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        self.title = title
        self.btn = button("", self.toggle, "ghost")
        self.btn.setProperty("noTranslate", True)
        v.addWidget(self.btn, 0, Qt.AlignmentFlag.AlignLeft)
        self.box, self.lay = card()
        self.box.hide()
        v.addWidget(self.box)
        self._name()

    def _name(self):
        self.btn.setText(f"{T(self.title)}  {'▴' if not self.box.isHidden() else '▾'}")

    def toggle(self):
        self.box.setVisible(self.box.isHidden())
        self._name()


class GameCard(QAbstractButton):
    """One game on the first page: a drawn icon, its name, one short line."""

    def __init__(self, kind: str, name: str, line: str, color: str):
        super().__init__()
        self.kind, self.name, self.line, self.color = kind, T(name), T(line), QColor(color)
        self.setAccessibleName(self.name)
        self.setAccessibleDescription(self.line)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.wide = False                           # one card per row: the text stands beside the icon
        self.set_wide(False)

    def _fonts(self):
        a, b = QFont(self.font()), QFont(self.font())
        a.setPixelSize(14)
        a.setBold(True)
        b.setPixelSize(12)
        return a, b

    def set_wide(self, wide: bool):
        self.wide = wide
        h = QFontMetrics(self._fonts()[1]).lineSpacing()
        self.setFixedHeight(66 if wide else 62 + 2 * h)
        self.update()

    def sizeHint(self):
        return QSize(160, self.height())

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        hot = self.underMouse() and self.isEnabled()
        r = QRectF(self.rect()).adjusted(0.8, 0.8, -0.8, -0.8)
        path = QPainterPath()
        path.addRoundedRect(r, 12, 12)
        p.fillPath(path, QColor(theme.CARD_HI if hot or self.isDown() else theme.CARD))
        p.setPen(QPen(self.color if hot or self.hasFocus() else QColor(theme.BORDER), 1.4))
        p.drawPath(path)
        chip = 36
        cx = r.right() - 11 - chip if rtl else r.left() + 11
        cy = r.center().y() - chip / 2 if self.wide else r.top() + 11
        soft = QColor(self.color)
        soft.setAlpha(42)
        cp = QPainterPath()
        cp.addRoundedRect(QRectF(cx, cy, chip, chip), 10, 10)
        p.fillPath(cp, soft)
        game_art.draw_icon(p, self.kind, QRectF(cx + 7, cy + 7, chip - 14, chip - 14), self.color)
        big, small = self._fonts()
        al = (Qt.AlignmentFlag.AlignRight if rtl else Qt.AlignmentFlag.AlignLeft) | Qt.AlignmentFlag.AlignAbsolute
        side = chip + 21
        text_x = r.left() + (11 if rtl else side)
        text_w = r.width() - side - 11
        p.setFont(big)
        p.setPen(QColor(theme.TEXT))
        fm = QFontMetrics(big)
        name = fm.elidedText(self.name, Qt.TextElideMode.ElideRight, int(text_w))
        if self.wide:
            p.drawText(QRectF(text_x, r.top() + 11, text_w, 21), al | Qt.AlignmentFlag.AlignVCenter, name)
            box = QRectF(text_x, r.top() + 33, text_w, 20)
        else:
            p.drawText(QRectF(text_x, cy, text_w, chip), al | Qt.AlignmentFlag.AlignVCenter, name)
            box = QRectF(r.left() + 12, cy + chip + 6, r.width() - 24, r.bottom() - cy - chip - 8)
        p.setFont(small)
        p.setPen(QColor(theme.MUTED))
        if self.wide:
            p.drawText(box, al, QFontMetrics(small).elidedText(self.line, Qt.TextElideMode.ElideRight, int(box.width())))
        else:
            p.drawText(box, int(al) | int(Qt.TextFlag.TextWordWrap), self.line)
        p.end()


class IconButton(QAbstractButton):
    """A small drawn button (the gear, the pen …).  *flat*: without a box around it."""

    def __init__(self, kind: str, tip: str, size: int = 34, flat: bool = False):
        super().__init__()
        self.kind, self.flat = kind, flat
        self.setToolTip(tip)
        self.setAccessibleName(tip)
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        hot = self.underMouse() or self.hasFocus()
        if not self.flat or hot:
            path = QPainterPath()
            path.addRoundedRect(QRectF(self.rect()).adjusted(0.7, 0.7, -0.7, -0.7), 9, 9)
            p.fillPath(path, QColor(theme.CARD_HI))
            p.setPen(QPen(QColor(theme.ACCENT if hot else theme.BORDER), 1.2))
            p.drawPath(path)
        s = 14 if self.flat else 18
        game_art.draw_icon(p, self.kind, QRectF((self.width() - s) / 2, (self.height() - s) / 2, s, s),
                           QColor(theme.TEXT if hot or not self.flat else theme.MUTED))
        p.end()


# ── "what happens": one thing on the wheel, or the boss's punishment ─────────────────────────────

class ItemDialog(QDialog):
    KINDS = (("", "Nothing, just the text"), ("block_mouse", "Block the mouse"), ("block_keyboard", "Block the whole keyboard"),
             ("block_key", "Block these keys"), ("press", "RetChat presses a key"), ("trigger", "One of my triggers"))

    def __init__(self, parent, triggers: List[Binding], item: Optional[dict] = None):
        super().__init__(parent)
        self.triggers = triggers
        self.item: Optional[dict] = None
        self._kept = (item or {}).get("act")
        self.setWindowTitle(T("What happens"))
        self.setMinimumWidth(380)
        v = QVBoxLayout(self)
        v.setSpacing(9)
        self.name = line_edit(T("e.g. Mouse off 10 s"), 40, raw=True)
        v.addLayout(row(T("Name on the wheel")))
        v.addWidget(self.name)
        self.kind = QComboBox()
        for k, text in self.KINDS:
            self.kind.addItem(T(text), k)
        v.addLayout(row(T("What happens")))
        v.addWidget(self.kind)
        self.key_box, kv = QWidget(), QHBoxLayout()
        self.key_box.setLayout(kv)
        self.key = line_edit(T("e.g. G or W, A"), 40, raw=True)
        self.key.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        kv.addWidget(label(T("Key")))
        kv.addWidget(self.key, 1)
        self.secs_row, sv = QWidget(), QHBoxLayout()
        self.secs_row.setLayout(sv)
        self.secs = secs_box(1, 300)
        self.secs.setSuffix(T(" s"))
        self.secs.setValue(10)
        sv.addWidget(label(T("How long")), 1)
        sv.addWidget(self.secs)
        self.trig = QComboBox()
        for i, b in enumerate(triggers):
            self.trig.addItem(f"{b.title()}  →  {b.action_text()}", i)
        for lay in (kv, sv):
            lay.setContentsMargins(0, 0, 0, 0)
        self.none = label(T("You have no triggers yet."), muted=True, wrap=True)
        note = label(T("Blocks end by themselves. Esc 5 times always ends them."), muted=True, wrap=True)
        for w in (self.key_box, self.secs_row, self.trig, self.none, note):
            v.addWidget(w)
        self.note = note
        self.err = label("", wrap=True)
        self.err.setStyleSheet("color:#ff8a8a")
        self.err.hide()
        v.addWidget(self.err)
        r = QHBoxLayout()
        r.addStretch()
        r.addWidget(button(T("Cancel"), self.reject))
        ok = button(T("Save"), self._save, "primary")
        ok.setDefault(True)
        r.addWidget(ok)
        v.addLayout(r)
        if item:
            self.name.setText(item.get("text", ""))
        act = self._kept
        if act:
            b = Binding.from_dict(act)
            at = next((i for i, t in enumerate(triggers) if _same(t, b)), None)
            kind = "trigger" if at is not None else b.action if b.action in dict(self.KINDS) else "trigger"
            if kind == "trigger" and at is None:                # its trigger is gone; the copy still works
                self.trig.addItem(f"{b.title() or b.action_text()}  →  {b.action_text()}", -1)
                at = self.trig.count() - 1
            self.kind.setCurrentIndex([k for k, _ in self.KINDS].index(kind))
            if kind == "trigger":
                self.trig.setCurrentIndex(at)
            self.key.setText(b.key)
            self.secs.setValue(int(b.duration or 10))
        self.kind.currentIndexChanged.connect(self._sync)
        self._sync()
        theme.fit_number_boxes(self)

    def _sync(self):
        k = self.kind.currentData()
        self.key_box.setVisible(k in ("block_key", "press"))
        self.secs_row.setVisible(k.startswith("block"))
        self.trig.setVisible(k == "trigger" and self.trig.count() > 0)
        self.none.setVisible(k == "trigger" and self.trig.count() == 0)
        self.note.setVisible(k.startswith("block"))
        self.adjustSize()

    def _fail(self, text: str):
        self.err.setText(text)
        self.err.show()
        self.adjustSize()

    def _save(self):
        k, act = self.kind.currentData(), None
        if k in ("block_key", "press"):
            from input_block import split_keys
            from input_sender import parse_key
            key = self.key.text().strip()
            try:
                for one in (split_keys(key) or [""]) if k == "block_key" else [key]:
                    parse_key(one)
            except Exception:
                return self._fail(T("Unknown key: {k}").format(k=key or "–"))
            act = Binding("", key, action=k, duration=float(self.secs.value())).to_dict()
        elif k in ("block_mouse", "block_keyboard"):
            act = Binding("", "", action=k, duration=float(self.secs.value())).to_dict()
        elif k == "trigger":
            if self.trig.count() == 0:
                return self._fail(T("You have no triggers yet."))
            i = self.trig.currentData()
            act = dict(self._kept) if i == -1 else self.triggers[i].to_dict()
            if act.get("action") == "shutdown" and (self._kept or {}).get("action") != "shutdown" and QMessageBox.warning(
                    self, "RetChat", T("This trigger shuts down your PC. If it is chosen here, your PC really turns off. "
                                       "Add it anyway?"),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
                return None
        name = self.name.text().strip()
        if not name and act:
            name = what_happens(act)[:40]
        if not name:
            return self._fail(T("Give it a name."))
        self.item = {"text": name, "act": act}
        self.accept()


def _same(a: Binding, b: Binding) -> bool:
    """The same trigger, even if its bar or its times were changed since."""
    return bool(b.word or b.source == "donate") and a.action == b.action and a.same_start(b)


def examples() -> List[dict]:
    """What a new wheel starts with: nothing here lasts long or can do harm."""
    act = lambda **kw: Binding("", kw.pop("key", ""), **kw).to_dict()
    return [{"text": T("Nothing happens"), "act": None},
            {"text": T("Mouse off 5 s"), "act": act(action="block_mouse", duration=5.0)},
            {"text": T("10 push-ups"), "act": None},
            {"text": T("Keyboard off 3 s"), "act": act(action="block_keyboard", duration=3.0)},
            {"text": T("Drop your weapon"), "act": act(action="press", key="g")}]


# ══════════════════════════════════════════════════════════════════════════════
# The tab
# ══════════════════════════════════════════════════════════════════════════════

class GamesTab(QWidget):
    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        self._bound: List[tuple] = []               # (setting, getter, setter)
        self._loading = False
        self.page = "pick"
        self._was_running = None
        self._cards_wide: Optional[bool] = None
        self.items: List[dict] = []                 # what is on the wheel
        self.boss_item: Optional[dict] = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 10, 0, 0)
        outer.setSpacing(8)

        head = QHBoxLayout()
        self.back = button("", lambda: self.open("pick"))
        self.back.setProperty("noTranslate", True)
        self.back.setFixedHeight(34)
        head.addWidget(self.back)
        self.title = label("", "h2", raw=True)
        self.title.setStyleSheet("font-size:16px;font-weight:700")
        head.addWidget(self.title, 1)
        self.gear = IconButton("gear", T("Game settings"))
        self.gear.clicked.connect(lambda: self.open("settings"))
        head.addWidget(self.gear)
        outer.addLayout(head)

        self.stack = QStackedWidget()
        outer.addWidget(self.stack, 1)
        self.pages: Dict[str, QScrollArea] = {}
        self.starts: Dict[str, QPushButton] = {}
        self.errors: Dict[str, QLabel] = {}
        self._pick_page()
        for k in GAMES:
            v = self._new_page(k)
            v.addWidget(label(HOW[k], muted=True, wrap=True))
            fr, cv = card()
            v.addWidget(fr)
            err = label("", wrap=True, raw=True)
            err.setStyleSheet("color:#ff8a8a;font-size:12px")
            err.hide()
            start = button("▶  Start", lambda k=k: self._start(k), "primary")
            start.setMinimumHeight(40)
            self.starts[k], self.errors[k] = start, err
            more = Fold()
            getattr(self, "_" + k)(cv, more.lay)
            v.addWidget(err)
            v.addWidget(start)
            v.addWidget(more)
            cmd = label(f"🛡  {T('Moderators type:')}  <code style='color:#9be38f'>{LTR}{COMMAND[k]}{LTR}</code>", muted=True, wrap=True, raw=True)
            more.lay.addWidget(cmd)
            v.addStretch()
        self._run_page()
        self._settings_page()
        for _ in range(2):
            self._add_option()
        self.open("pick")

    # ── pages ─────────────────────────────────────────────────────────────────
    def _new_page(self, name: str) -> QVBoxLayout:
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setObjectName("scrollInner")
        sa.setWidget(inner)
        sa.viewport().setAutoFillBackground(False)
        v = QVBoxLayout(inner)
        v.setContentsMargins(0, 0, 6, 4)
        v.setSpacing(9)
        self.pages[name] = sa
        self.stack.addWidget(sa)
        return v

    def open(self, name: str):
        self.page = name
        self.stack.setCurrentWidget(self.pages[name])
        self.pages[name].verticalScrollBar().setValue(0)
        self.back.setVisible(name != "pick")
        self.back.setText(("→  " if i18n.LANG == "fa" else "←  ") + T("Games"))
        self.gear.setVisible(name != "settings")
        g = self.ctl.gm.game
        self.title.setText(T("Choose a game") if name == "pick" else T("Game settings") if name == "settings" else
                           T(NAMES[g.kind if name == "run" and g else name if name in NAMES else "poll"]))
        if name in self.errors:
            self.errors[name].hide()
        self.show_now(self.ctl.gm)

    def _pick_page(self):
        v = self._new_page("pick")
        self.on_btn = button("", lambda: self.open("run"), "toggleOn")
        self.on_btn.setProperty("noTranslate", True)
        self.on_btn.setMinimumHeight(38)
        v.addWidget(self.on_btn)
        self.grid = QGridLayout()
        self.grid.setSpacing(8)
        self.cards = [GameCard(k, NAMES[k], LINES[k], game_art.COLORS[k]) for k in GAMES]
        for c in self.cards:
            c.clicked.connect(lambda _=False, k=c.kind: self.open(k))
        v.addLayout(self.grid)
        v.addWidget(label("Viewers play by typing in chat. Chat delay is fair for every site.", muted=True, wrap=True))
        v.addStretch()
        self._place_cards()

    def _place_cards(self):
        wide = self.width() < 390
        if wide == self._cards_wide:
            return
        self._cards_wide = wide
        cols = 1 if wide else 2
        for i, c in enumerate(self.cards):
            self.grid.removeWidget(c)
            c.set_wide(wide)
            self.grid.addWidget(c, i // cols, i % cols)
        self.grid.setColumnStretch(0, 1)
        self.grid.setColumnStretch(1, 0 if wide else 1)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._place_cards()

    # ── settings ⇄ widgets ────────────────────────────────────────────────────
    def _bind(self, key: str, w):
        if isinstance(w, QCheckBox):
            get, put, sig = w.isChecked, lambda x: w.setChecked(bool(x)), w.toggled
        elif isinstance(w, QSpinBox):
            get, put, sig = w.value, lambda x: w.setValue(int(x)), w.valueChanged
        elif isinstance(w, QComboBox):
            get, put, sig = w.currentData, lambda x: w.setCurrentIndex(max(0, w.findData(x))), w.currentIndexChanged
        else:
            get, put, sig = lambda: w.text().strip(), lambda x: w.setText(str(x)), w.textChanged
        twins = [b for b in self._bound if b[0] == key]
        self._bound.append((key, get, put))

        def changed(*_):
            if self._loading:
                return
            for _k, _g, other in twins + [b for b in self._bound if b[0] == key and b[2] is not put]:
                self._loading = True                # the same setting on another page
                other(get())
                self._loading = False
            self.ctl.set_setting(key, get())
        sig.connect(changed)
        return w

    def load(self, s: dict):
        self._loading = True
        for key, _, put in self._bound:
            put(s.get(key, G.DEFAULT_SETTINGS[key]))
        for pf, box in self.grace_boxes.items():
            box.setValue(int((s.get("grace") or {}).get(pf, G.DEFAULT_GRACE[pf])))
        opts, keys = list(s.get("poll_options") or ["", ""]), list(s.get("poll_keys") or [])
        while len(self.opt_rows) > 2:
            self._remove_option(self.opt_rows[-1][0])
        while len(self.opt_rows) < min(G.MAX_OPTIONS, max(2, len(opts))):
            self._add_option()
        for i, (_, _, ed, k, _) in enumerate(self.opt_rows):
            ed.setText(str(opts[i]) if i < len(opts) else "")
            k.setText(str(keys[i]) if i < len(keys) else "")
        self.keys_cb.setChecked(any(str(k).strip() for k in keys))
        self._show_keys()
        ans = list(s.get("pred_options") or []) + ["", ""]
        for i, ed in enumerate(self.pred_opts):
            ed.setText(str(ans[i]) or T(("Yes", "No")[i]))
        self.items = [dict(i) for i in s.get("wheel_items") or []]
        if not s.get("wheel_known") and not self.items:
            self.items = examples()
        self.boss_item = dict(s["boss_item"]) if s.get("boss_item") else examples()[1]
        self.sites_rb.setChecked(s.get("war_mode") != "words")
        self.words_rb.setChecked(s.get("war_mode") == "words")
        self._loading = False
        self._show_items()
        self._sync()

    def form(self) -> dict:
        out = {key: get() for key, get, _ in self._bound}
        q = [r[2].text().strip() for r in self.opt_rows]
        keys = [r[3].text().strip() for r in self.opt_rows] if self.keys_cb.isChecked() else [""] * len(q)
        out.update(poll_options=q, poll_keys=keys, pred_options=[e.text().strip() for e in self.pred_opts],
                   wheel_items=self.items, wheel_known=True, boss_item=self.boss_item or {},
                   war_mode="words" if self.words_rb.isChecked() else "sites")
        out["raffle_word"] = out["raffle_word"] or "!join"
        out["race_word"] = out["race_word"] or "!join"
        out["boss_word"] = out["boss_word"] or "!hit"
        out["war_word"] = out["war_word"] or "!pull"
        return out

    def _sync(self):
        """Show only what matters for what is chosen."""
        words = self.words_rb.isChecked()
        self.war_words.setVisible(words)
        self.war_word_row.setVisible(not words)
        own = self.word_mode.currentData() == "own"
        self.own_box.setVisible(own)
        self.lang_box.setVisible(not own)
        unit = bool(DONATE_FROM.get(self.wheel_from.currentData(), ("", "", ""))[2])
        self.min_row.setVisible(unit)
        self.min_row.setEnabled(self.wheel_don.isChecked())
        self.wheel_from.setEnabled(self.wheel_don.isChecked())
        self.wheel_need.setEnabled(self.wheel_chat.isChecked())
        self.vote_box.setVisible(self.wheel_vote.isChecked())

    # ── poll ──────────────────────────────────────────────────────────────────
    def _poll(self, v, more):
        v.addWidget(self._bind("poll_question", line_edit("e.g. Which map next?", 140)))
        self.opt_lay = QVBoxLayout()
        self.opt_lay.setSpacing(5)
        v.addLayout(self.opt_lay)
        self.opt_rows: List[tuple] = []
        self.add_opt_btn = button("+  Add option", self._add_option)
        v.addWidget(self.add_opt_btn, 0, Qt.AlignmentFlag.AlignLeft)
        v.addLayout(row("Time", self._bind("poll_secs", secs_box(0, 3600, "until I end it"))))
        self.keys_cb = QCheckBox("Options can press a key")
        self.keys_cb.setToolTip("When this option wins, RetChat presses this key (e.g. F2). Leave empty for none.")
        self.keys_cb.toggled.connect(self._show_keys)
        more.addWidget(self.keys_cb)

    def _show_keys(self):
        for r in self.opt_rows:
            r[3].setVisible(self.keys_cb.isChecked())

    def _add_option(self, text: str = "", key: str = ""):
        if len(self.opt_rows) >= G.MAX_OPTIONS:
            return
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(5)
        n = label("", muted=True, raw=True)
        n.setFixedWidth(14)
        h.addWidget(n)
        ed = line_edit("", 60, raw=True)
        ed.setText(text)
        h.addWidget(ed, 1)
        k = line_edit(T("Key (optional)"), 30, raw=True)
        k.setText(key)
        k.setToolTip(T("When this option wins, RetChat presses this key (e.g. F2). Leave empty for none."))
        k.setFixedWidth(88)
        k.setVisible(self.keys_cb.isChecked())
        h.addWidget(k)
        rm = button("✕", lambda: self._remove_option(w), "ghost", T("Remove this option"))
        rm.setProperty("noTranslate", True)
        h.addWidget(rm)
        self.opt_lay.addWidget(w)
        self.opt_rows.append((w, n, ed, k, rm))
        self._renumber()

    def _remove_option(self, w: QWidget):
        if len(self.opt_rows) <= 2:
            return
        self.opt_rows = [r for r in self.opt_rows if r[0] is not w]
        w.setParent(None)
        w.deleteLater()
        self._renumber()

    def _renumber(self):
        for i, (_, n, ed, _k, rm) in enumerate(self.opt_rows):
            n.setText(num(i + 1))
            ed.setPlaceholderText(T("Option {n}").format(n=num(i + 1)))
            rm.setVisible(len(self.opt_rows) > 2)
        self.add_opt_btn.setVisible(len(self.opt_rows) < G.MAX_OPTIONS)

    # ── raffle ────────────────────────────────────────────────────────────────
    def _word_edit(self, key: str) -> QLineEdit:
        e = line_edit("", 30)
        e.setMaximumWidth(150)
        return self._bind(key, e)

    def _raffle(self, v, more):
        v.addLayout(row("Word to join", self._word_edit("raffle_word")))
        v.addLayout(row("Time", self._bind("raffle_secs", secs_box(0, 3600, "until I end it"))))
        more.addWidget(self._bind("raffle_luck", QCheckBox("Subscribers and VIPs get 2 tickets")))
        more.addLayout(row("Winner has this long to answer in chat", self._bind("claim_secs", secs_box(0, 900))))

    # ── wheel ─────────────────────────────────────────────────────────────────
    def _wheel(self, v, more):
        v.addWidget(label("On the wheel", "h2"))
        self.item_lay = QVBoxLayout()
        self.item_lay.setSpacing(5)
        v.addLayout(self.item_lay)
        self.add_item_btn = button("+  Add", lambda: self._edit_item(None))
        v.addWidget(self.add_item_btn, 0, Qt.AlignmentFlag.AlignLeft)
        v.addWidget(label("What spins it", "h2"))
        self.wheel_don = self._bind("wheel_don", QCheckBox("A donation"))
        self.wheel_from = QComboBox()
        for k, text in DONATIONS.items():
            self.wheel_from.addItem(text, k)
        self._bind("wheel_from", self.wheel_from)
        r = QHBoxLayout()
        r.addWidget(self.wheel_don, 1)
        r.addWidget(self.wheel_from)
        v.addLayout(r)
        self.wheel_min = self._bind("wheel_min", number_box(1, 9_999_999))
        self.wheel_min.setSingleStep(1000)
        self.wheel_min.setGroupSeparatorShown(True)
        self.min_row = QWidget()
        self.min_row.setLayout(row("Smallest amount", self.wheel_min))
        self.min_row.layout().setContentsMargins(26, 0, 0, 0)
        v.addWidget(self.min_row)
        self.wheel_chat = self._bind("wheel_chat", QCheckBox(""))
        self.wheel_need = self._bind("wheel_need", number_box(2, 1000))
        r = QHBoxLayout()
        r.addWidget(self.wheel_chat)
        r.addWidget(label("Chat, when this many viewers type !spin", wrap=True), 1)
        r.addWidget(self.wheel_need)
        v.addLayout(r)
        v.addWidget(label("You can always spin it yourself.", muted=True, wrap=True))
        self.wheel_vote = self._bind("wheel_vote", QCheckBox("Viewers vote what goes on the wheel first"))
        more.addWidget(self.wheel_vote)
        self.vote_box = QWidget()
        vv = QVBoxLayout(self.vote_box)
        vv.setContentsMargins(24, 0, 0, 0)
        vv.addLayout(row("Time to vote", self._bind("wheel_vote_secs", secs_box(15, 600))))
        vv.addLayout(row("How many go on it", self._bind("wheel_keep", number_box(2, 12))))
        more.addWidget(self.vote_box)
        more.addWidget(self._bind("wheel_quiet", QCheckBox("Show the wheel only while it spins")))
        for c in (self.wheel_don, self.wheel_chat, self.wheel_vote):
            c.toggled.connect(self._sync)
        self.wheel_from.currentIndexChanged.connect(self._sync)

    def _item_row(self, item: dict, edit: Callable, remove: Optional[Callable]) -> QFrame:
        fr = QFrame()
        fr.setObjectName("row")
        h = QHBoxLayout(fr)
        h.setContentsMargins(10, 5, 5, 5)
        h.setSpacing(4)
        t = QVBoxLayout()
        t.setSpacing(0)
        a = label(item["text"], wrap=True, raw=True)
        a.setStyleSheet("font-weight:600")
        t.addWidget(a)
        b = label(what_happens(item.get("act")), muted=True, wrap=True, raw=True)
        if (item.get("act") or {}).get("action") == "shutdown":
            b.setStyleSheet("color:#ff8a8a")
        t.addWidget(b)
        h.addLayout(t, 1)
        for kind, tip, cb in (("pen", T("Change"), edit), ("cross", T("Remove"), remove)):
            if cb:
                b = IconButton(kind, tip, 28, True)
                b.clicked.connect(lambda _=False, cb=cb: cb())
                h.addWidget(b)
        return fr

    def _show_items(self):
        for lay in (self.item_lay, self.boss_lay):
            while lay.count():
                w = lay.takeAt(0).widget()
                if w:
                    w.setParent(None)
                    w.deleteLater()
        for i, it in enumerate(self.items):
            self.item_lay.addWidget(self._item_row(it, lambda i=i: self._edit_item(i), lambda i=i: self._remove_item(i)))
        self.add_item_btn.setVisible(len(self.items) < 12)
        if self.boss_item:
            self.boss_lay.addWidget(self._item_row(self.boss_item, self._edit_boss, None))

    def _ask_item(self, item: Optional[dict]) -> Optional[dict]:
        d = ItemDialog(self.window(), self.ctl.triggers(), item)
        ok = d.exec()
        got = d.item
        d.deleteLater()
        return got if ok else None

    def _edit_item(self, i: Optional[int]):
        got = self._ask_item(self.items[i] if i is not None else None)
        if got is None:
            return
        if i is None:
            self.items.append(got)
        else:
            self.items[i] = got
        self._items_changed()

    def _remove_item(self, i: int):
        del self.items[i]
        self._items_changed()

    def _items_changed(self):
        self.errors["wheel"].hide()
        self._show_items()
        self.ctl.save()

    # ── boss ──────────────────────────────────────────────────────────────────
    def _boss(self, v, more):
        e = self._bind("boss_name", line_edit("The boss", 30))
        e.setMaximumWidth(190)
        v.addLayout(row("Boss name", e))
        v.addLayout(row("Time", self._bind("boss_secs", secs_box(30, 1800))))
        v.addWidget(label("If chat wins", "h2"))
        self.boss_lay = QVBoxLayout()
        v.addLayout(self.boss_lay)
        level = QComboBox()
        for k, text in (("easy", "Easy to beat"), ("normal", "Medium"), ("hard", "Hard to beat")):
            level.addItem(text, k)
        level.setToolTip("It adapts to how many people are chatting.")
        more.addLayout(row("Strength", self._bind("boss_level", level)))
        more.addWidget(label("It adapts to how many people are chatting.", muted=True, wrap=True))
        more.addLayout(row("Word to hit", self._word_edit("boss_word")))
        pct = number_box(0, 50)
        pct.setSuffix(" %")
        more.addLayout(row("A donation takes this much health", self._bind("boss_don", pct)))
        cb = self._bind("boss_theme", QCheckBox("Use the chat theme's character"))
        cb.setToolTip("If your chat theme has a character, it is the boss.")
        more.addWidget(cb)

    def _edit_boss(self):
        got = self._ask_item(self.boss_item)
        if got is not None:
            self.boss_item = got
            self._show_items()
            self.ctl.save()

    # ── site against site ─────────────────────────────────────────────────────
    def _war(self, v, more):
        self.sites_rb, self.words_rb = QPushButton("Your sites"), QPushButton("Two words")
        grp = QButtonGroup(self)
        r = QHBoxLayout()
        for b in (self.sites_rb, self.words_rb):
            b.setObjectName("langBtn")              # two buttons side by side, the chosen one lit up
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setMinimumHeight(32)
            grp.addButton(b)
            r.addWidget(b, 1)
        v.addLayout(r)
        self.war_words = QWidget()
        wv = QVBoxLayout(self.war_words)
        wv.setContentsMargins(0, 0, 0, 0)
        wv.addWidget(self._bind("war_a", line_edit("First word", 24)))
        wv.addWidget(self._bind("war_b", line_edit("Second word", 24)))
        v.addWidget(self.war_words)
        v.addLayout(row("Time", self._bind("war_secs", secs_box(0, 1800, "until I end it"))))
        self.war_word_row = QWidget()
        self.war_word_row.setLayout(row("Word to pull", self._word_edit("war_word")))
        self.war_word_row.layout().setContentsMargins(0, 0, 0, 0)
        more.addWidget(self.war_word_row)
        self.sites_rb.toggled.connect(self._sync)

    # ── race ──────────────────────────────────────────────────────────────────
    def _race(self, v, more):
        v.addLayout(row("Time to join", self._bind("race_secs", secs_box(0, 1800, "until I end it"))))
        e = self._bind("race_prize", line_edit("e.g. 1 month sub", 60))
        v.addLayout(row("Prize (optional)", e))
        more.addLayout(row("Word to join", self._word_edit("race_word")))
        more.addLayout(row("Length of the race", self._bind("race_len", secs_box(6, 60))))
        more.addLayout(row("Winner has this long to answer in chat", self._bind("claim_secs", secs_box(0, 900))))

    # ── guess the word ────────────────────────────────────────────────────────
    def _word(self, v, more):
        self.word_mode = QComboBox()
        self.word_mode.addItem("Random word", "random")
        self.word_mode.addItem("My own word", "own")
        v.addWidget(self._bind("word_mode", self.word_mode))
        self.word_mode.currentIndexChanged.connect(self._sync)
        lang = QComboBox()
        lang.setProperty("noTranslate", True)
        lang.addItem("English", "en")
        lang.addItem("فارسی", "fa")
        self.word_lang = lang
        self.lang_box = QWidget()
        self.lang_box.setLayout(row("Language", lang))
        self.lang_box.layout().setContentsMargins(0, 0, 0, 0)
        # "" in the settings = the app's own language, until the streamer chooses one
        self._bound.append(("word_lang", lang.currentData, lambda x: lang.setCurrentIndex(max(0, lang.findData(x or i18n.LANG)))))
        v.addWidget(self.lang_box)
        self.own_box = QWidget()
        ov = QVBoxLayout(self.own_box)
        ov.setContentsMargins(0, 0, 0, 0)
        r = QHBoxLayout()
        self.own_word = line_edit("The secret word", 30)            # not saved, and hidden: the window may be on stream
        self.own_word.setEchoMode(QLineEdit.EchoMode.Password)
        r.addWidget(self.own_word, 1)
        eye = button("👁", None, "iconBtn", "Show or hide the word here")
        eye.setCheckable(True)
        eye.setProperty("noTranslate", True)
        eye.setToolTip(T("Show or hide the word here"))
        eye.toggled.connect(lambda on: self.own_word.setEchoMode(
            QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password))
        r.addWidget(eye)
        ov.addLayout(r)
        self.own_hint = line_edit("Hint (optional)", 60)
        ov.addWidget(self.own_hint)
        v.addWidget(self.own_box)
        more.addLayout(row("Time for each letter", self._bind("word_round", secs_box(10, 120))))
        more.addLayout(row("Wrong letters allowed", self._bind("word_lives", number_box(1, 12))))

    # ── predictions ───────────────────────────────────────────────────────────
    def _predict(self, v, more):
        v.addWidget(self._bind("pred_question", line_edit("e.g. Will I win this round?", 140)))
        v.addWidget(label("Answers", muted=True))
        self.pred_opts = [line_edit("Yes", 40), line_edit("No", 40)]
        r = QHBoxLayout()
        for e in self.pred_opts:
            r.addWidget(e)
        v.addLayout(r)
        v.addLayout(row("Time to answer", self._bind("pred_secs", secs_box(15, 900))))
        more.addWidget(button("Show the best players on stream", self.ctl.show_board))
        more.addWidget(self._bind("points_on", QCheckBox("Playing games earns points")))
        more.addWidget(label("Viewers get a few points for every game they play, more when they win. Points are for fun only: "
                             "nobody can buy them or turn them into money.", muted=True, wrap=True))
        more.addWidget(button("Set all points back to the start", self._reset_points, "danger"))

    def _reset_points(self):
        if QMessageBox.question(self.window(), "RetChat", T("Everybody's points go back to 100. Are you sure?"),
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            self.ctl.reset_points()

    # ── start ─────────────────────────────────────────────────────────────────
    def check(self, kind: str) -> str:
        """What is missing before *kind* can start ("" = nothing)."""
        if not self.ctl.gm.can_start(kind):
            return T("Another game is running. End it first.")
        if kind == "poll":
            rows = [(r[2].text().strip(), r[3].text().strip()) for r in self.opt_rows]
            if sum(bool(o) for o, _ in rows) < 2:
                return T("Write at least two options.")
            if self.keys_cb.isChecked():
                from input_sender import parse_key
                for o, k in rows:
                    if o and k:
                        try:
                            parse_key(k)
                        except Exception:
                            return T("Unknown key: {k}").format(k=k)
        elif kind == "wheel" and len(self.items) < 2:
            return T("Add at least two things to the wheel.")
        elif kind == "war":
            if self.words_rb.isChecked():
                s = self.form()
                if not s["war_a"] or not s["war_b"] or G.norm(s["war_a"]) == G.norm(s["war_b"]):
                    return T("Write both words.")
            elif len(self.ctl.sites()) < 2:
                return T("Connect channels on at least two sites, or choose Two words.")
        elif kind == "word" and self.word_mode.currentData() == "own" and \
                sum(c.isalpha() for c in self.own_word.text()) < 2:
            return T("The word needs at least two letters.")
        return ""

    def _start(self, kind: str):
        err = self.check(kind)
        self.errors[kind].setText(err)
        self.errors[kind].setVisible(bool(err))
        if not err:
            own = kind == "word" and self.word_mode.currentData() == "own"
            self.ctl.start(kind, self.own_word.text().strip() if own else "", self.own_hint.text().strip() if own else "")

    # ── while a game runs ─────────────────────────────────────────────────────
    def _run_page(self):
        v = self._new_page("run")
        fr, cv = card()
        self.run_big = label("", wrap=True, raw=True)
        self.run_big.setStyleSheet("font-size:20px;font-weight:700")
        self.run_text = label("", muted=True, wrap=True, raw=True)
        cv.addWidget(self.run_big)
        cv.addWidget(self.run_text)
        v.addWidget(fr)
        self.paused = label("⏸  " + T("Triggers are paused, so nothing is done to your PC."), wrap=True, raw=True)
        self.paused.setStyleSheet(f"color:{theme.AMBER}")
        v.addWidget(self.paused)
        c = self.ctl
        self.ask_lbl = label("What happened?", "h2")
        v.addWidget(self.ask_lbl)
        self.answer_lay = QVBoxLayout()
        self.answers: List[QPushButton] = []
        v.addLayout(self.answer_lay)
        self.spin_btn = button("⟳  Spin now", c.spin, "primary")
        self.again_btn = button("▶  Again", self._again, "primary")
        self.end_btn = button("⏹  End now", c.end_now, None,
                              "Late chat messages still count for a few seconds.")
        self.reroll_btn = button("🎲  Draw again", c.reroll, None, "Pick another winner (the previous winners are left out)")
        self.other_btn = button("Play another game", lambda: self.open("pick"), None, "The wheel waits and comes back after it.")
        self.hide_btn = button("👁  Hide", c.hide, None, "Hide the game box from the app, overlay and OBS")
        self.hide_btn.setProperty("noTranslate", True)
        self.done_btn = button("✓  Done", c.cancel)
        self.cancel_btn = button("✕  Cancel", self._cancel, "danger")
        self.cancel_btn.setProperty("noTranslate", True)
        for b in (self.spin_btn, self.again_btn):
            b.setMinimumHeight(42)
            v.addWidget(b)
        self.run_grid = QGridLayout()
        self.run_grid.setSpacing(7)
        self.run_btns = (self.end_btn, self.reroll_btn, self.other_btn, self.hide_btn, self.done_btn, self.cancel_btn)
        for b in self.run_btns:
            b.setMinimumHeight(36)
        self._shown: tuple = ()
        v.addLayout(self.run_grid)
        v.addStretch()

    def _again(self):
        k = self.ctl.gm.game.kind if self.ctl.gm.game else "poll"
        self.ctl.cancel()
        self.open(k if k in GAMES else "pick")

    def _cancel(self):
        g = self.ctl.gm.game
        n = len(getattr(g, "queue", []))
        if n and QMessageBox.question(self.window(), "RetChat",
                                      T("Stop the wheel? {n} paid spins are still waiting.").format(n=num(n)),
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        self.ctl.cancel()

    def _set_answers(self, g):
        want = list(g.options) if g is not None and g.kind == "predict" and g.phase == "wait" else []
        self.ask_lbl.setVisible(bool(want))
        if [b.property("answer") for b in self.answers] == want:
            return
        for b in self.answers:
            b.setParent(None)
            b.deleteLater()
        self.answers = []
        for i, o in enumerate(want):
            b = button(o, lambda i=i: self.ctl.settle(i), "primary")
            b.setProperty("answer", o)
            b.setProperty("noTranslate", True)
            b.setMinimumHeight(40)
            self.answer_lay.addWidget(b)
            self.answers.append(b)

    def show_now(self, gm: G.GameManager):
        """Called a few times a second: keeps the pages in step with the game."""
        g = gm.game
        if not hasattr(self, "run_btns") or not hasattr(self, "grace_boxes"):
            return                                              # still being built
        if g is not self._was_running:
            new, self._was_running = g is not None, g
            if new and g.kind != "board" and self.page != "settings":
                self.open("run")
                return
            if not new and self.page == "run":
                self.open("pick")
                return
        self.on_btn.setVisible(g is not None and g.kind != "board")
        if g is not None:
            self.on_btn.setText(f"{EMOJI[g.kind]}  " + T("{game} is on – open it").format(game=T(NAMES[g.kind])))
        for k, b in self.starts.items():
            b.setEnabled(gm.can_start(k))
            if not gm.can_start(k) and self.page == k:
                self.errors[k].setText(T("Another game is running. End it first."))
                self.errors[k].show()
        if self.page != "run":
            return
        if g is None:
            return
        self.title.setText(T(NAMES[g.kind]))
        big, text = run_text(g, gm)
        self.run_big.setText(big)
        self.run_text.setText(text)
        self.run_text.setVisible(bool(text))
        ph, k = g.phase, g.kind
        done = ph == "done"
        wheel_on = k == "wheel" and ph not in ("open", "closing")
        self._set_answers(g)
        self.paused.setVisible((k == "wheel" or (k == "boss" and bool(g.item))) and not self.ctl.triggers_on())
        self.spin_btn.setVisible(wheel_on)
        self.again_btn.setVisible(done and k != "board")
        self.end_btn.setText(T("⏹  End the vote") if k == "wheel" else T("⏹  Show the word") if k == "word" else T("⏹  End now"))
        self.hide_btn.setText(T("👁  Show") if gm.hidden else T("👁  Hide"))
        self.cancel_btn.setText(T("⏹  Stop the wheel") if k == "wheel" else T("✕  Call it off") if k == "predict" else T("✕  Cancel"))
        self.cancel_btn.setToolTip(T("Nobody loses points") if k == "predict" else T("Stop the game without a result"))
        left = k == "raffle" and done and len(g.winners) < len(g.entries)
        shown = tuple(b for b, on in ((self.end_btn, ph == "open"), (self.reroll_btn, left), (self.other_btn, wheel_on),
                                      (self.hide_btn, True), (self.done_btn, done), (self.cancel_btn, not done)) if on)
        if shown != self._shown:
            self._shown = shown
            for b in self.run_btns:
                self.run_grid.removeWidget(b)
                b.setVisible(b in shown)
            for i, b in enumerate(shown):
                last = i == len(shown) - 1 and i % 2 == 0
                self.run_grid.addWidget(b, i // 2, i % 2, 1, 2 if last else 1)

    # ── settings all games share ──────────────────────────────────────────────
    def _settings_page(self):
        v = self._new_page("settings")
        ctl = self.ctl
        v.addWidget(label("Where it shows", "h2"))
        fr, cv = card()
        r = QHBoxLayout()
        for key, text in (("show_app", "App"), ("show_overlay", "Overlay"), ("show_obs", "OBS")):
            r.addWidget(self._bind(key, QCheckBox(text)))
        r.addStretch()
        cv.addLayout(r)
        self.follow_cb = self._bind("follow_theme", QCheckBox("Follow the chat theme"))
        self.follow_cb.setToolTip("On: the game box takes the chat theme's look – its card shape, colours, texture "
                                  "and font – in the app, overlay and OBS.\nOff: the classic dark game box.")
        self.follow_cb.toggled.connect(lambda on: None if self._loading else ctl.set_follow(on))
        cv.addWidget(self.follow_cb)
        cv.addLayout(row("Result stays on screen", self._bind("hide_after", secs_box(0, 3600, "until hidden"))))
        cv.addWidget(label("OBS: the game box is on the \"Chat + bars\" page, or use the \"Game\" link (OBS tab) "
                           "for a separate source.", muted=True, wrap=True))
        v.addWidget(fr)

        v.addWidget(label("Fair play", "h2"))
        fr, cv = card()
        merge = self._bind("merge_names", QCheckBox("Same name on different sites = one person"))
        merge.setToolTip("On: someone called Ali on Twitch and Ali on Kick get one vote / one ticket together.")
        cv.addWidget(merge)
        gl = label("Chat delay per site", wrap=True)
        cv.addWidget(gl)
        cv.addWidget(label("After a round ends, messages from that site still count for this long, because its chat "
                           "arrives later than the video.", muted=True, wrap=True))
        self.grace_boxes: Dict[str, QSpinBox] = {}
        for pf in G.PLATFORMS:
            box = secs_box(0, 60)
            cv.addLayout(row(platform_name(pf), box))
            box.valueChanged.connect(lambda val, pf=pf: None if self._loading else ctl.set_grace(pf, val))
            self.grace_boxes[pf] = box
        v.addWidget(fr)

        v.addWidget(label("Moderators", "h2"))
        fr, cv = card()
        cv.addWidget(self._bind("mods_control", QCheckBox("Moderators can run games from chat")))
        fold = Fold("Show all commands")
        cv.addWidget(fold)
        cmds = label(self._commands(), raw=True, wrap=True)
        cmds.setTextFormat(Qt.TextFormat.RichText)
        cmds.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        fold.lay.addWidget(cmds)
        fold.lay.addWidget(label("Time: a number of seconds (60) or minutes (2m). Without a time the default above is used.",
                                 muted=True, wrap=True))
        v.addWidget(fr)
        v.addStretch()

    @staticmethod
    def _commands() -> str:
        M = G.GameManager
        rows = [(M.POLL_CMDS, "Start a poll – optional time, the question, then options split by |", COMMAND["poll"]),
                (M.RAFFLE_CMDS, "Start a raffle – optional join word and time", COMMAND["raffle"]),
                (M.WHEEL_CMDS, "Turn on the wheel, as set in the tab", ""),
                (M.SPIN_CMDS, "Spin the wheel", ""),
                (M.BOSS_CMDS, "Start the boss fight", COMMAND["boss"]),
                (M.WAR_CMDS, "Site against site, or two words", "!war Cats | Dogs"),
                (M.RACE_CMDS, "Start the race", ""),
                (M.WORD_CMDS, "Start a random word", ""),
                (M.PREDICT_CMDS, "Start a prediction", COMMAND["predict"]),
                (M.RESULT_CMDS, "Say how the prediction ended", "!result 1"),
                (M.TOP_CMDS[:2], "Show the best players", ""),
                (M.END_CMDS, "End the round now", ""),
                (M.REROLL_CMDS, "Raffle: draw another winner", ""),
                (M.CANCEL_CMDS, "Stop the game without a result", "")]
        out = []
        for cmds, what, ex in rows:
            names = " · ".join(f"<code style='color:#ffd36a'>{LTR if c[1].isascii() else ''}{c}{LTR if c[1].isascii() else ''}</code>"
                               for c in cmds)
            out.append(f"<p style='margin:0 0 9px 0'><b>{names}</b><br><span style='color:#c5c9d8'>{T(what)}</span>" +
                       (f"<br><span style='color:#8b90a5'>{T('Example')}:</span> <code style='color:#9be38f'>{LTR}{ex}{LTR}</code>"
                        if ex else "") + "</p>")
        return "".join(out)


def fmt_secs(s) -> str:
    s = max(0, int(math.ceil(s or 0)))
    return num(f"{s // 60}:{s % 60:02d}")


def run_text(g, gm) -> tuple:
    """(big line, small lines) about the running game, for the streamer."""
    st = g.state(gm.clock())
    k, ph = st["kind"], st["phase"]
    if ph == "open":
        big = fmt_secs(st["left"]) if st.get("left") is not None else T("Open")
    elif ph == "closing":
        big = T("Result in {s} s…").format(s=num(int(math.ceil(st.get("result_in") or 0))))
    else:
        big = {"spin": T("Drawing…"), "race": lab("race_on"), "wait": lab("closed")}.get(ph, T("Ended"))
    small: List[str] = []
    who = lambda w: w["user"]
    if k in ("poll", "predict"):
        if st["question"]:
            small.append(st["question"])
        small += [f"{num(i + 1)}. {o['text']} – {num(o['n'])}" for i, o in enumerate(st["options"])]
        if ph == "done" and st.get("winner") is not None:
            big = "🏆 " + st["options"][st["winner"]]["text"]
    elif k in ("raffle", "race"):
        small.append(T("{n} entered").format(n=num(st["entries"])))
        if ph == "done":
            big = "🏆 " + who(st["winner"]) if st.get("winner") else T("No one joined")
            small += ["💬 " + c for c in st["claim"]]
            if st.get("claim_left") and not st["claim"]:
                small.append(T("Say something in chat! {t}").format(t=fmt_secs(st["claim_left"])))
    elif k == "wheel" and ph not in ("open", "closing"):
        name = st["who"] or lab("chat")
        big = {"spin": lab("wheel_spins", who=name), "land": st["slices"][g.pick] if g.pick is not None else ""}.get(
            ph, lab("wheel_ready"))
        if st["don"]:
            small.append(st["don"])
        if st["need"]:
            small.append(lab("wheel_rest", s=num(math.ceil(st["rest"]))) if st["rest"] else
                         lab("wheel_chat", n=num(st["have"]), need=num(st["need"])))
        if st["waiting"]:
            small.append(lab("wheel_waiting", n=num(st["waiting"])))
    elif k == "wheel":
        small += [f"{num(i + 1)}. {t} – {num(v)}" for i, (t, v) in enumerate(zip(st["slices"], st["votes"]))]
    elif k == "boss":
        small = [f"♥ {num(st['hp'])} / {num(st['max'])}", lab("fighters", n=num(st["fighters"]))]
        if ph == "done":
            big = lab("boss_won") if st["beaten"] else lab("boss_lost")
            if st["beaten"] and st["item"]:
                small.insert(0, st["item"])
    elif k == "war":
        name = lambda s: platform_name(s["name"]) if st["by_site"] else s["name"]
        small = [f"{name(s)} – {num(s['n'])}" + (f" ({num(s['pct'])}{num('%')})" if st["by_site"] else "") for s in st["sides"]]
        if ph == "done":
            big = "🏆 " + name(st["sides"][st["winner"]]) if st["winner"] is not None else lab("war_tie")
    elif k == "word":
        if ph == "done":
            big = "🏆 " + g.word if st["won"] else g.word
            small = [lab("word_solver", who=st["solver"]) if st["solver"] else lab("word_won") if st["won"] else lab("word_lost")]
        else:
            small = ["".join(c if c is not None else "_ " for c in st["cells"]), "♥ " + num(st["lives"]),
                     "   ".join(f"{c} {num(n)}" for c, n in st["votes"])]
    if gm.hidden:
        small.append(T("(hidden)"))
    return big, "\n".join(x for x in small if x)
