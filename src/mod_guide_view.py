"""The window of the moderator guide (its words are in mod_guide.py): every command as a card, its pieces in colour and
explained, everything can be selected, and every command, card and the whole guide has a Copy button."""
from __future__ import annotations

import re
from typing import Dict, List, Optional

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (QApplication, QCheckBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
                             QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

import i18n
import mod_guide as G
import theme
from i18n import T

MONO = "'Consolas','Vazirmatn','Segoe UI'"
# the buttons at the top: card → short name (en, fa)
JUMP = (("basics", "How to read", "شروع"), ("pin", "Pin", "سنجاق"), ("poll", "Poll", "نظرسنجی"), ("raffle", "Raffle", "قرعه‌کشی"),
        ("predict", "Prediction", "پیش‌بینی"), ("boss", "Boss", "غول"), ("war", "War", "نبرد"), ("race", "Race", "مسابقه"),
        ("word", "Word", "کلمه"), ("wheel", "Wheel", "گردونه"), ("end", "Running game", "وسط بازی"), ("trouble", "Help", "کمک"))


def guide_button(app, card: str = "", text: str = "What moderators can type") -> QPushButton:
    """The button that opens the guide (at *card*), for the other pages."""
    b = QPushButton("🛡  " + T(text))
    b.setProperty("noTranslate", True)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setToolTip(T("Every command, with each piece explained – to read, select and copy"))
    b.clicked.connect(lambda: show(app, card))
    return b


def show(app, card: str = "") -> "ModGuide":
    d = getattr(app, "_mod_guide", None)
    if d is None:
        d = app._mod_guide = ModGuide(app)
    d.fill()
    d.show()
    d.raise_()
    d.activateWindow()
    QTimer.singleShot(0, lambda: d.go(card))
    return d


class ModGuide(QDialog):
    def __init__(self, app):
        super().__init__(app)
        self.app, self.lang = app, i18n.LANG
        self.setWindowTitle(T("What moderators can type"))
        self.setModal(False)
        self.cards: Dict[str, QFrame] = {}
        self.sections: List[G.Section] = []
        self.switches: Dict[str, QCheckBox] = {}
        v = QVBoxLayout(self)
        v.setContentsMargins(16, 14, 16, 14)
        v.setSpacing(10)
        head = QHBoxLayout()
        head.setSpacing(8)
        self.title = QLabel()
        self.title.setStyleSheet("font-size:18px;font-weight:700")
        head.addWidget(self.title, 1)
        self.langs = {}
        for code, name in (("en", "English"), ("fa", "فارسی")):
            b = self.langs[code] = self._button(name, lambda code=code: self.set_lang(code))
            b.setCheckable(True)
            head.addWidget(b)
        v.addLayout(head)
        self.sub = QLabel()
        self.sub.setWordWrap(True)
        self.sub.setProperty("muted", True)
        v.addWidget(self.sub)
        self.copy_all = self._button("", lambda: self.copy(G.text(self.sections, self.fa), self.copy_all))
        self.copy_all.setObjectName("primary")
        self.copy_all.setMinimumHeight(38)
        v.addWidget(self.copy_all)
        self.jumps = QGridLayout()
        self.jumps.setSpacing(6)
        self._jump, self._cols = [], 0
        for i, (key, _en, _fa) in enumerate(JUMP):
            b = self._button("", lambda key=key: self.go(key))
            b.setProperty("jump", key)
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            self._jump.append(b)
        v.addLayout(self.jumps)
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.area.viewport().setAutoFillBackground(False)
        v.addWidget(self.area, 1)
        av = (app.screen() or QApplication.primaryScreen()).availableGeometry()
        self.setMinimumSize(520, 420)
        self.resize(min(760, av.width() - 60), min(860, av.height() - 70))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        cols = 6 if self.width() >= 720 else 4 if self.width() >= 600 else 3
        if cols != self._cols:
            self._cols = cols
            for i, b in enumerate(self._jump):
                self.jumps.removeWidget(b)
                self.jumps.addWidget(b, i // cols, i % cols)

    @property
    def fa(self) -> bool:
        return self.lang == "fa"

    def _button(self, text: str, cb, tip: str = "") -> QPushButton:
        b = QPushButton(text)
        b.setProperty("noTranslate", True)
        b.setAutoDefault(False)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setToolTip(tip)
        b.clicked.connect(lambda _=False: cb())
        return b

    def L(self, en: str, fa: str) -> str:
        return fa if self.fa else en

    # ── what it says ──
    def set_lang(self, lang: str):
        self.lang = lang
        self.fill()

    def fill(self):
        """Build the cards new: the times and words in them come from the settings of now."""
        fa = self.fa
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if fa else Qt.LayoutDirection.LeftToRight)
        for code, b in self.langs.items():
            b.setChecked(code == self.lang)
            b.setStyleSheet(f"background:{theme.ACCENT};border-color:{theme.ACCENT};color:white" if code == self.lang else "")
        self.title.setText("🛡  " + self.L("What moderators can type", "مدیرها چه چیزهایی می‌توانند بنویسند"))
        self.sub.setText(self.L("Every command in English and in Persian – both always work – with each piece explained. You can select any "
                                "text here. Send the guide to your moderators with the button below.",
                                "همه‌ی دستورها به فارسی و انگلیسی – هر دو همیشه کار می‌کنند – با توضیح هر بخش. هر نوشته‌ای را می‌توانید انتخاب "
                                "و کپی کنید. با دکمه‌ی پایین راهنما را برای مدیرهایتان بفرستید."))
        self.copy_all.setText("📋  " + self.L("Copy the whole guide", "کپی کل راهنما"))
        self.sections = G.build(self.lang, self.app.games.gm.settings, int(self.app.style_.pin_secs))
        by_key = {c.key: c for s in self.sections for c in s.cards}
        for b in self._jump:
            _k, en, per = next(j for j in JUMP if j[0] == b.property("jump"))
            b.setText(f"{'🎛' if _k == 'end' else by_key[_k].emoji} {per if fa else en}")
        self.cards, self.switches = {}, {}
        inner = QWidget()
        inner.setObjectName("scrollInner")
        v = QVBoxLayout(inner)
        v.setContentsMargins(0, 0, 8, 4)
        v.setSpacing(10)
        for s in self.sections:
            h = self._label(f"<b style='font-size:15px'>{G.html(s.title)}</b>" +
                            (f"<span style='color:{theme.MUTED}'> &nbsp; {G.html(s.intro)}</span>" if s.intro else ""))
            v.addSpacing(4)
            v.addWidget(h)
            if s.key and s.key not in self.switches:
                v.addWidget(self._switch(s.key))
            for c in s.cards:
                self.cards[c.key] = w = self._card(c)
                v.addWidget(w)
        v.addStretch()
        self.area.setWidget(inner)
        inner.show()

    def _switch(self, key: str) -> QCheckBox:
        """The same switch as on the page of the pin / the games: is it allowed at all?"""
        app = self.app
        c = self.switches[key] = QCheckBox(self.L("Moderators may use these commands", "مدیرها اجازه‌ی استفاده از این دستورها را دارند"))
        c.setProperty("noTranslate", True)
        c.setChecked(bool(app.style_.pin_mods if key == "pin" else app.games.gm.settings.get("mods_control", True)))
        c.toggled.connect(lambda on: self._allow(key, on))
        return c

    def _allow(self, key: str, on: bool):
        app = self.app
        if key == "pin":
            app._set("pin_mods", on)
            app.pins.sync()
        else:
            app.games.tab.mods_box.setChecked(on)           # it saves the setting, too

    # ── the pieces of a card ──
    def _label(self, html: str, wrap: bool = True) -> QLabel:
        lb = QLabel(html)
        lb.setTextFormat(Qt.TextFormat.RichText)
        lb.setProperty("noTranslate", True)
        lb.setWordWrap(wrap)
        lb.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lb.setCursor(Qt.CursorShape.IBeamCursor)
        if wrap:
            lb.setMinimumWidth(60)
            p = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            p.setHeightForWidth(True)
            lb.setSizePolicy(p)
        return lb

    def _small(self, text: str) -> QLabel:
        return self._label(f"<span style='color:{theme.MUTED};font-size:12px'>{G.html(text)}</span>")

    def _code(self, pieces, size: int) -> str:
        """A command with every piece in its colour.  "!poll 60 Best map? | …" is one run of text, so it is copied as it is."""
        body = "".join(f"<span style='color:{G.COLORS[k]}'>{G.html(t)}</span>" for k, t in pieces)
        return f"<span style=\"font-family:{MONO};font-size:{size}px;font-weight:600\">{body}</span>"

    def _card(self, c: G.Card) -> QFrame:
        fr = QFrame()
        fr.setObjectName("card")
        v = QVBoxLayout(fr)
        v.setContentsMargins(14, 11, 12, 13)
        v.setSpacing(8)
        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(self._label(f"<b style='font-size:15px'>{c.emoji}&nbsp; {G.html(c.title)}</b>"), 1)
        b = self._button("📋 " + self.L("Copy this part", "کپی این بخش"), lambda: self.copy(G.card_text(c, self.fa), b))
        b.setObjectName("ghost")
        top.addWidget(b)
        v.addLayout(top)
        v.addWidget(self._label(G.html(c.what)))
        if c.template and c.parts:
            v.addWidget(self._box([[(k, t[i]) for k, t in c.template] for i in (0, 1)], 16))
        if c.parts:
            g = QGridLayout()
            g.setHorizontalSpacing(12)
            g.setVerticalSpacing(7)
            g.setColumnStretch(1, 1)
            for i, p in enumerate(c.parts):
                name = self._label("<br>".join(self._code([(p.kind, n)], 13) for n in G.names(p, self.fa)) + (
                    f"<br><span style='color:{theme.MUTED};font-size:11px'>{self.L('may be left out', 'اختیاری')}</span>" if p.optional else ""))
                name.setFixedWidth(124)
                g.addWidget(name, i, 0, Qt.AlignmentFlag.AlignTop)
                g.addWidget(self._label(G.html(p.text)), i, 1, Qt.AlignmentFlag.AlignTop)
            v.addLayout(g)
        if c.examples:
            if c.parts:
                v.addWidget(self._small(self.L("Examples" if len(c.examples) > 1 else "Example", "مثال‌ها" if len(c.examples) > 1 else "مثال")))
            for cmd, what in c.examples:
                v.addWidget(self._box([self._colour(cmd[i], c) for i in (0, 1)], 14, what))
        if c.viewers:
            v.addWidget(self._label(f"👥 <b>{self.L('Viewers type:', 'بیننده‌ها می‌نویسند:')}</b> {G.html(c.viewers)}"))
        for n in c.notes:
            v.addWidget(self._label("•&nbsp; " + G.html(n)))
        if c.also:
            v.addWidget(self._small(self.L("The same command, other words: ", "همین دستور به شکل دیگر: ") + "  ·  ".join(c.also)))
        return fr

    def _colour(self, cmd: str, c: G.Card) -> list:
        """Split an example into its pieces, so they have the colours of the template."""
        word, _, rest = cmd.partition(" ")
        out, kinds = [(G.CMD, word)], [k for k, _t in c.template if k and k != G.CMD]
        if not rest:
            return out
        out.append(("", " "))
        if G.NAME in kinds and rest.startswith("@"):
            n, _, rest = rest.partition(" ")
            out += [(G.NAME, n), ("", " ")]
        first, bar, more = rest.partition(" | ")
        head = first
        t = r"(?:[\d۰-۹]+(?:[smh]\b| (?:ثانیه|دقیقه|ساعت))?|forever|همیشه)"
        if kinds[0] == G.WORD and G.TIME in kinds and not bar:                 # !raffle WORD TIME
            m = re.fullmatch(rf"(?:(?!{t}$)(\S+)(?: |$))?({t})?", head)
            out += [(k, x) for k, x in ((G.WORD, m[1] or ""), ("", " " if m[1] and m[2] else ""), (G.TIME, m[2] or "")) if x] if m else [(G.WORD, head)]
            return out
        m = re.match(rf"({t})(?: |$)", head) if G.TIME in kinds else None
        if m:
            out.append((G.TIME, m[1]))
            head = head[m.end():]
            if head:
                out.append(("", " "))
        main = next((k for k in kinds if k != G.TIME and k != G.NAME), G.TIME)
        if head:
            out.append((main, head))
        for a in more.split(" | ") if bar else ():
            out += [("", " | "), (G.ANSWER if G.ANSWER in kinds else main, a)]
        return out

    def _box(self, both, size: int, what: str = "") -> QFrame:
        """One command in a dark box: what it does, then how it is written in English and in Persian – the reader's own
        language first, each with its Copy button.  *both*: the coloured pieces of the English and the Persian one."""
        fr = QFrame()
        fr.setObjectName("codeBox")
        fr.setStyleSheet(f"QFrame#codeBox{{background:{theme.BG};border:1px solid {theme.BORDER};border-radius:9px}}")
        g = QGridLayout(fr)
        g.setContentsMargins(11, 8, 7, 7)
        g.setHorizontalSpacing(9)
        g.setVerticalSpacing(5)
        g.setColumnStretch(1, 1)
        if what:
            g.addWidget(self._label(G.html(what)), 0, 0, 1, 3)
        side = Qt.AlignmentFlag.AlignRight if self.fa else Qt.AlignmentFlag.AlignLeft
        for n, i in enumerate(G.order(self.fa), 1):
            tag = QLabel(("EN", "فا")[i])
            tag.setProperty("noTranslate", True)
            tag.setObjectName("pill")
            tag.setFixedWidth(34)
            tag.setAlignment(Qt.AlignmentFlag.AlignCenter)
            g.addWidget(tag, n, 0, Qt.AlignmentFlag.AlignVCenter)
            lb = self._label(self._code(both[i], size))
            lb.setLayoutDirection(Qt.LayoutDirection.RightToLeft if i else Qt.LayoutDirection.LeftToRight)     # how it is read …
            lb.setAlignment(side | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)              # … and where it stands
            g.addWidget(lb, n, 1)
            g.addWidget(self._copy_button("".join(t for _k, t in both[i])), n, 2, Qt.AlignmentFlag.AlignVCenter)
        return fr

    def _copy_button(self, raw: str) -> QPushButton:
        b = self._button("📋 " + self.L("Copy", "کپی"), lambda: self.copy(raw, b))
        b.setStyleSheet("padding:4px 11px")
        return b

    # ── what the buttons do ──
    def copy(self, text: str, b: Optional[QPushButton] = None):
        QApplication.clipboard().setText(text)
        if b is None or b.property("was"):
            return
        b.setProperty("was", b.text())
        b.setMinimumWidth(b.width())
        b.setText("✓ " + self.L("Copied", "کپی شد"))

        def back():
            try:
                b.setText(b.property("was"))
                b.setProperty("was", None)
            except RuntimeError:                            # the guide was built anew meanwhile
                pass
        QTimer.singleShot(1400, back)

    def go(self, card: str = ""):
        w = self.cards.get(card)
        if w is None:
            return
        self.area.widget().layout().activate()
        self.area.verticalScrollBar().setValue(max(0, w.y() - 6))
