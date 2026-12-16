"""The Donations tab: a key for Donofa, Reymit and Sibmo, whether each one is connected, a fake donation to try –
and, in test versions, the log of everything the sites answer."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import QEvent, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import (QAbstractSpinBox, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                             QPlainTextEdit, QPushButton, QSpinBox, QVBoxLayout, QWidget)

import theme
from donations import NAMES, PROVIDERS, Donations, clean_key
from i18n import T
from images import platform_icon

# state → (colour, what the mark next to the site's name says)
MARKS = {"live": (theme.GREEN, "Connected"), "connecting": (theme.AMBER, "Connecting…"),
         "error": (theme.RED, "Not connected"), "stopped": (theme.MUTED, "Not connected")}

KEY_HINTS = {
    "donofa": "The API key of your Donofa account. Keep it secret: it can also change your goal and timer.",
    "reymit": "Reymit panel ▸ تنظیمات (Settings) ▸ متفرقه (Miscellaneous) ▸ API Token.",
    "sibmo": "Sibmo dashboard ▸ Tools ▸ API. Sibmo only gives it to accounts with an active plan.",
}
TOOL_HINT = ("No key needed: keep Sibmo's alert tool open in OBS on this PC. It tells RetChat about each donation "
             "when it is shown.")


def status_text(st: tuple) -> str:
    """(state, text, args) → the translated line."""
    _state, txt, args = st
    return T(txt).format(**args) if args else T(txt)


def money(last: dict) -> str:
    s = T("{n} Toman").format(n=f"{last['toman']:,}") if last.get("toman") else ""
    return s + (f" ({last['other']})" if s and last.get("other") else last.get("other") or "")


class DonationPanel(QWidget):
    """The contents of the Donations tab."""
    checked = pyqtSignal()                           # "Create full log": the sites have answered

    def __init__(self, donations: Donations, states: dict, lasts: dict, on_test, on_line=None, show_log: bool = False,
                 log_header: str = ""):
        super().__init__()
        self.don, self.states, self.lasts, self.on_test = donations, states, lasts, on_test
        self._on_line = on_line
        self.log_header = log_header
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 12, 6, 0)
        root.setSpacing(8)
        self.back = QPushButton("←  Back to your trigger")
        self.back.setObjectName("primary")
        self.back.setAutoDefault(False)
        self.back.setMinimumHeight(38)
        self.back.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back.clicked.connect(lambda: self._on_back and self._on_back())
        self._on_back = None
        self.back.hide()
        root.addWidget(self.back)
        intro = QLabel("Put your key here for each site you use. Donations then show in the chat and can start "
                       "triggers. Keys are encrypted on this PC; they are never in exported settings or backups.")
        intro.setWordWrap(True)
        intro.setObjectName("muted")
        root.addWidget(intro)
        self.rows = {}
        for p in PROVIDERS:
            root.addWidget(self._site(p))
        root.addWidget(self._line_card())
        root.addWidget(self._test_card())
        self.log_view = None
        if show_log:
            root.addWidget(self._log_card())
            self.checked.connect(self._full_ready)
        root.addStretch()
        for w in self.findChildren(QWidget):         # the wheel scrolls the page, it doesn't change a box it passes
            if isinstance(w, (QAbstractSpinBox, QComboBox)):
                w.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
                w.installEventFilter(self)
            if isinstance(w, QComboBox):             # long choices must not make the page wider than the side bar
                w.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
                w.setMinimumContentsLength(6)
        for p in PROVIDERS:
            self.refresh(p)
        if show_log:
            self._log_seen = None
            self._log_timer = QTimer(self)
            self._log_timer.timeout.connect(self._show_log)
            self._log_timer.start(500)

    def show_back(self, cb):
        """Came here from the trigger editor: a button that leads back (None = hide it)."""
        self._on_back = cb
        self.back.setVisible(cb is not None)

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Type.Wheel and not obj.hasFocus():
            ev.ignore()
            return True
        return super().eventFilter(obj, ev)

    # ── parts ──
    @staticmethod
    def _card(title: str, icon=None, translate: bool = True):
        fr = QFrame()
        fr.setObjectName("secCard")
        fr.setStyleSheet("QFrame#secCard{background:#151926;border:1px solid #2a3042;border-radius:10px}"
                         "QFrame#secCard QLabel{background:transparent;border:none}")
        lay = QVBoxLayout(fr)
        lay.setContentsMargins(10, 8, 10, 10)
        lay.setSpacing(7)
        head = QHBoxLayout()
        ic = QLabel(icon if isinstance(icon, str) else "")
        if not isinstance(icon, str):
            ic.setPixmap(icon)
        ic.setProperty("noTranslate", True)
        head.addWidget(ic)
        t = QLabel(title)
        t.setProperty("noTranslate", not translate)
        t.setStyleSheet("font-weight:700;font-size:13px;color:#e6e8ef")
        head.addWidget(t)
        head.addStretch()
        lay.addLayout(head)
        return fr, lay, head

    def _site(self, p: str) -> QWidget:
        c = self.don.cfg(p)
        fr, lay, head = self._card(NAMES[p], platform_icon(p, 20), translate=False)
        mark = QLabel()
        mark.setProperty("noTranslate", True)
        head.insertWidget(2, mark)
        w = {"mark": mark}
        if p == "sibmo":
            r = QHBoxLayout()
            r.addWidget(QLabel("Connect with"))
            w["mode"] = QComboBox()
            w["mode"].addItem("API key (checked every few seconds)", "key")
            w["mode"].addItem("The alert tool in OBS on this PC (instant, no key)", "tool")
            w["mode"].setCurrentIndex(w["mode"].findData(c["mode"]))
            lay.addLayout(r)
            lay.addWidget(w["mode"])
        key_row = QWidget()
        r = QHBoxLayout(key_row)
        r.setContentsMargins(0, 0, 0, 0)
        key = QLineEdit(c["key"])
        key.setEchoMode(QLineEdit.EchoMode.Password)
        key.setPlaceholderText("Paste your API key here")
        key.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        r.addWidget(key, 1)
        eye = QPushButton("👁")
        eye.setObjectName("iconBtn")
        eye.setCheckable(True)
        eye.setAutoDefault(False)
        eye.setToolTip("Show the key (not while you are streaming this window!)")
        eye.toggled.connect(lambda s, k=key: k.setEchoMode(
            QLineEdit.EchoMode.Normal if s else QLineEdit.EchoMode.Password))
        r.addWidget(eye)
        lay.addWidget(key_row)
        w["key"], w["key_row"] = key, key_row
        r = QHBoxLayout()
        w["connect"] = QPushButton("Connect")
        w["connect"].setObjectName("primary")
        w["connect"].clicked.connect(lambda: self._connect(p))
        w["disconnect"] = QPushButton("Disconnect")
        w["disconnect"].clicked.connect(lambda: self._disconnect(p))
        for b in (w["connect"], w["disconnect"]):
            b.setAutoDefault(False)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            r.addWidget(b, 1)
        lay.addLayout(r)
        hint = QLabel()
        hint.setProperty("noTranslate", True)
        hint.setWordWrap(True)
        hint.setObjectName("muted")
        lay.addWidget(hint)
        st = QLabel()
        st.setProperty("noTranslate", True)
        st.setWordWrap(True)
        st.setTextFormat(Qt.TextFormat.PlainText)
        lay.addWidget(st)
        last = QLabel()
        last.setProperty("noTranslate", True)
        last.setTextFormat(Qt.TextFormat.PlainText)
        last.setObjectName("muted")
        lay.addWidget(last)
        w.update(hint=hint, status=st, last=last)
        self.rows[p] = w
        key.returnPressed.connect(lambda: self._connect(p))
        key.editingFinished.connect(lambda: self._change(p))
        if "mode" in w:
            w["mode"].currentIndexChanged.connect(lambda _=0: self._change(p))
        return fr

    def _connect(self, p: str):
        w = self.rows[p]
        tool = "mode" in w and w["mode"].currentData() == "tool"
        if not tool and not clean_key(p, w["key"].text()):
            w["key"].setStyleSheet("border-color:#ef4444;")
            w["key"].setFocus()
            w["status"].setText(T("Enter your key first."))
            w["status"].setStyleSheet(f"color:{theme.RED};font-size:12px")
            w["status"].setVisible(True)
            return
        self._change(p, True)

    def _disconnect(self, p: str):
        self._change(p, False)

    def _change(self, p: str, on: Optional[bool] = None):
        """Use what is in the boxes; *on*: connect / disconnect (None = leave that as it is)."""
        w = self.rows[p]
        k = clean_key(p, w["key"].text())
        if k != w["key"].text():
            w["key"].setText(k)
        new = {"on": self.don.is_on(p) if on is None else on, "key": k}
        if "mode" in w:
            new["mode"] = w["mode"].currentData()
        if not self.don.set(p, **new):
            QMessageBox.warning(self, "RetChat", T("The key could not be saved safely. It works until RetChat closes; "
                                                   "enter it again next time."))
        self.refresh(p)

    def save_keys(self):
        """A key typed last, without leaving its box (RetChat is closing)."""
        for p in PROVIDERS:
            if clean_key(p, self.rows[p]["key"].text()) != self.don.cfg(p)["key"]:
                self._change(p)

    def refresh(self, p: str):
        """Show a site's newest state."""
        w = self.rows[p]
        tool = "mode" in w and w["mode"].currentData() == "tool"
        w["key_row"].setVisible(not tool)
        w["connect"].setVisible(not self.don.is_on(p))
        w["disconnect"].setVisible(self.don.is_on(p))
        w["key"].setStyleSheet("")
        w["hint"].setText(T(TOOL_HINT if tool else KEY_HINTS[p]))
        st = self.states.get(p) or ("stopped", "Off", {})
        colour, word = MARKS.get(st[0], MARKS["stopped"])
        w["mark"].setText("●  " + T(word))
        w["mark"].setStyleSheet(f"color:{colour};font-weight:700;font-size:12px;padding:0 8px")
        line = status_text(st)
        w["status"].setText(line)
        w["status"].setStyleSheet(f"color:{colour};font-size:12px")
        w["status"].setVisible(st[0] != "stopped" and line != T(word))
        last = self.lasts.get(p)
        w["last"].setVisible(bool(last))
        if last:
            w["last"].setText(T("Last donation: {name} – {amount}").format(
                name="⁨" + (last.get("name") or T("Someone")) + "⁩", amount="⁨" + money(last) + "⁩"))

    # ── several donations at once ──
    def _line_card(self) -> QWidget:
        fr, lay, _ = self._card("Several donations at once", "⏳")
        h = QLabel("They take turns: the next one starts when the one before is done, and a donation waits for a "
                   "trigger's cooldown instead of being lost. Chat words are not in this line.")
        h.setWordWrap(True)
        h.setObjectName("muted")
        lay.addWidget(h)
        self.line_max, self.line_rest = QSpinBox(), QSpinBox()
        for text, box, lo, hi, tip in (
                ("Block at most", self.line_max, 0, 3600, "How long donations may block your keys or mouse in a row. "
                                                          "A single longer block is still done."),
                ("Then a break of", self.line_rest, 1, 600, "In the break you can play, and donations that block nothing "
                                                            "still get their turn")):
            r = QHBoxLayout()
            r.addWidget(QLabel(text))
            box.setRange(lo, hi)
            box.setSuffix(" s")
            box.setToolTip(tip)
            r.addWidget(box)
            r.addStretch()
            lay.addLayout(r)
            box.editingFinished.connect(self._line_changed)
        self.line_max.setSpecialValueText("No limit")
        self.load_line(60, 10)
        return fr

    def load_line(self, max_block: float, rest: float):
        self.line_max.setValue(int(max_block))
        self.line_rest.setValue(int(rest))
        self.line_rest.setEnabled(max_block > 0)

    def _line_changed(self):
        self.line_rest.setEnabled(self.line_max.value() > 0)
        if self._on_line:
            self._on_line(self.line_max.value(), self.line_rest.value())

    # ── test donation ──
    def _test_card(self) -> QWidget:
        fr, lay, _ = self._card("Send a fake donation", "🧪")
        r = QHBoxLayout()
        r.addWidget(QLabel("From"))
        self.test_site = QComboBox()
        self.test_site.setObjectName("small")
        self.test_site.setProperty("noTranslate", True)
        for p in PROVIDERS:
            self.test_site.addItem(NAMES[p], p)
        on = next((i for i, p in enumerate(PROVIDERS) if self.don.is_on(p)), 0)
        self.test_site.setCurrentIndex(on)
        r.addWidget(self.test_site, 1)
        self.test_btn = QPushButton("▶  Test in 3 s")
        self.test_btn.setAutoDefault(False)
        self.test_btn.clicked.connect(self._test)
        r.addWidget(self.test_btn)
        lay.addLayout(r)
        r = QHBoxLayout()
        r.addWidget(QLabel("How much"))
        self.test_amount = QSpinBox()
        self.test_amount.setRange(1, 100_000_000)
        self.test_amount.setGroupSeparatorShown(True)
        self.test_amount.setSingleStep(10_000)
        self.test_amount.setValue(50_000)
        self.test_amount.setSuffix(" Toman")
        r.addWidget(self.test_amount, 1)
        self.test_times = QSpinBox()
        self.test_times.setRange(1, 20)
        self.test_times.setSuffix("×")
        self.test_times.setToolTip("How many donations at once")
        r.addWidget(self.test_times)
        lay.addLayout(r)
        r = QHBoxLayout()
        r.addWidget(QLabel("Message"))
        self.test_note = QLineEdit(T("This is a test donation"))
        self.test_note.setMaxLength(300)
        self.test_note.setToolTip("Type a trigger's word here to try a donation trigger that needs one")
        r.addWidget(self.test_note, 1)
        lay.addLayout(r)
        h = QLabel("Shows a donation card and starts your triggers like a real one (only \"Shut down the PC\" is "
                   "skipped). Nothing is sent to the site, and the site doesn't have to be on.")
        h.setWordWrap(True)
        h.setObjectName("muted")
        lay.addWidget(h)
        return fr

    def _test(self):
        p, n = self.test_site.currentData(), self.test_amount.value()
        self.test_btn.setEnabled(False)
        QTimer.singleShot(3000, lambda: self.test_btn.setEnabled(True))
        self.on_test(p, n, self.test_note.text().strip(), self.test_times.value())

    # ── log (test versions) ──
    def _log_card(self) -> QWidget:
        fr, lay, _ = self._card("Log for testing", "📋")
        h = QLabel("Use each site for a while (best with one real donation), then press \"Create full log\" and send the "
                   "file to the RetChat makers. RetChat then asks every site with a key once more for everything it can "
                   "read, and puts all answers of the servers in one file.")
        h.setWordWrap(True)
        h.setObjectName("muted")
        lay.addWidget(h)
        self.full_btn = QPushButton("📄  Create full log…")
        self.full_btn.setObjectName("primary")
        self.full_btn.setAutoDefault(False)
        self.full_btn.clicked.connect(self._create_full)
        lay.addWidget(self.full_btn)
        self.log_note = QLabel("")
        self.log_note.setProperty("noTranslate", True)
        self.log_note.setWordWrap(True)
        self.log_note.setObjectName("muted")
        self.log_note.hide()
        lay.addWidget(self.log_note)
        r = QHBoxLayout()
        r.addWidget(QLabel("Show"))
        self.log_kind = QComboBox()
        self.log_kind.addItem("Short: what happened", "short")
        self.log_kind.addItem("Everything from the servers", "full")
        self.log_kind.currentIndexChanged.connect(self._show_log)
        r.addWidget(self.log_kind, 1)
        lay.addLayout(r)
        r = QHBoxLayout()
        for txt, cb in (("Copy", self._copy_log), ("Clear", self._clear_log)):
            b = QPushButton(txt)
            b.setAutoDefault(False)
            b.clicked.connect(cb)
            r.addWidget(b)
        r.addStretch()
        lay.addLayout(r)
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.log_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.log_view.setMinimumHeight(300)
        self.log_view.setStyleSheet("QPlainTextEdit{background:#0d1017;border:1px solid #2a3042;border-radius:8px;"
                                    "padding:6px;font-family:Consolas,monospace;font-size:11px;color:#c5c9d8}")
        lay.addWidget(self.log_view)
        h = QLabel("Your keys, and donors' phone numbers, e-mails, card numbers and IP addresses are replaced in the "
                   "log. Donors' names and messages are in it.")
        h.setWordWrap(True)
        h.setObjectName("muted")
        lay.addWidget(h)
        return fr

    def _note(self, s: str):
        self.log_note.setText(s)
        self.log_note.setVisible(bool(s))

    def _log_text(self) -> str:
        """The whole file: the state of each site, what happened, and every answer of the servers."""
        sites = []
        for p in PROVIDERS:
            c, st = self.don.cfg(p), self.states.get(p) or ("stopped", "Off", {})
            sites.append(f"{NAMES[p]}: {'on' if c['on'] else 'off'}, {st[0]}, "
                         f"{'key entered' if c['key'] else 'no key'}"
                         + (f", mode: {c['mode']}" if p == "sibmo" else "")
                         + f" – {st[1].format(**st[2])}")
        log = self.don.log
        return log.clean("\n".join([self.log_header, time.strftime("Saved %Y-%m-%d %H:%M:%S %z"), *sites, "",
                                    "######## WHAT HAPPENED ########", *log.lines, "",
                                    "######## EVERYTHING FROM THE SERVERS ########", ""])) + log.full_text()

    def _show_log(self, *_):
        log, full = self.don.log, self.log_kind.currentData() == "full"
        now = (full, log.full_count if full else log.count)
        if now == self._log_seen or not self.log_view.isVisible():
            return
        same_kind = self._log_seen is not None and self._log_seen[0] == full
        self._log_seen = now
        bar = self.log_view.verticalScrollBar()
        at, end = bar.value(), bar.value() >= bar.maximum() - 4 or not same_kind
        self.log_view.setPlainText(log.full_text(150_000) if full else "\n".join(list(log.lines)[-800:]))
        bar.setValue(bar.maximum() if end else at)

    def _create_full(self):
        self.save_keys()
        sites = self.don.read_everything(self.checked.emit)
        self.full_btn.setEnabled(False)
        self._note(T("Asking {sites} for everything – this takes up to a minute…").format(
            sites=", ".join(NAMES[p] for p in sites)) if sites else "")

    def _full_ready(self):
        self.full_btn.setEnabled(True)
        d = Path.home() / "Downloads"
        start = (d if d.is_dir() else Path.home()) / time.strftime("RetChat-full-log-%Y-%m-%d-%H%M.txt")
        path, _ = QFileDialog.getSaveFileName(self, T("Create full log…"), str(start), "Text (*.txt)")
        if not path:
            self._note("")
            return
        try:
            Path(path).write_text(self._log_text(), encoding="utf-8")
            self._note(T("Saved: {f}").format(f="\u2066" + path + "\u2069"))
        except OSError as e:
            self._note(T("Could not save the file ({e}).").format(e=e.strerror or type(e).__name__))

    def _copy_log(self):
        log = self.don.log
        QGuiApplication.clipboard().setText(log.full_text(1_000_000) if self.log_kind.currentData() == "full"
                                            else "\n".join(log.lines))
        self._note(T("Copied"))

    def _clear_log(self):
        self.don.log.clear()
        self._note("")
