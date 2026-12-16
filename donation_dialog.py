"""The "Donation sites" window: switch Donofa, Reymit and Sibmo on, enter a key, see the connection, send a fake
donation – and, in test versions, the log of what RetChat and the sites say to each other."""
from __future__ import annotations

import time
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                             QPlainTextEdit, QPushButton, QSpinBox, QVBoxLayout, QWidget)

import theme
from binding_dialog import _ScrollDialog
from donations import NAMES, PROVIDERS, Donations, clean_key
from i18n import T, translate_tree
from images import platform_icon

DOTS = {"live": theme.GREEN, "connecting": theme.AMBER, "error": theme.RED, "stopped": "#565c70"}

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


class DonationDialog(_ScrollDialog):
    def __init__(self, donations: Donations, states: dict, lasts: dict, on_test, parent=None, show_log: bool = False,
                 log_header: str = ""):
        super().__init__(parent)
        self.don, self.states, self.lasts, self.on_test = donations, states, lasts, on_test
        self.log_header = log_header
        self.setWindowTitle("Donation sites")
        root = self._make_body(540)
        intro = QLabel("Donations from these sites show as event cards in the chat and can start triggers. Keys are "
                       "encrypted on this PC; they are never in exported settings or backups.")
        intro.setWordWrap(True)
        intro.setObjectName("muted")
        root.addWidget(intro)
        self.rows = {}
        for p in PROVIDERS:
            root.addWidget(self._site(p))
        root.addWidget(self._test_card())
        self.log_view = None
        if show_log:
            root.addWidget(self._log_card())
        root.addStretch()
        self.buttons.addStretch()
        close = QPushButton("Close")
        close.setObjectName("primary")
        close.setAutoDefault(False)
        close.clicked.connect(self.accept)
        self.buttons.addWidget(close)
        translate_tree(self)
        self._guard_wheel()
        for p in PROVIDERS:
            self.refresh(p)
        if show_log:
            self._log_seen = -1
            self._log_timer = QTimer(self)
            self._log_timer.timeout.connect(self._show_log)
            self._log_timer.start(500)
            self._show_log()
        self._fit()

    def _fit(self):
        self.ensurePolished()
        for w in self.findChildren(QWidget):
            w.ensurePolished()
        theme.fit_number_boxes(self)
        self._fit_screen()

    def showEvent(self, e):
        super().showEvent(e)
        self._fit()

    def done(self, r):
        self._save_keys()                            # a key typed last, without leaving its box
        super().done(r)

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
        on = QCheckBox("On")
        on.setChecked(c["on"])
        head.addWidget(on)
        w = {"on": on}
        if p == "sibmo":
            r = QHBoxLayout()
            r.addWidget(QLabel("Connect with"))
            w["mode"] = QComboBox()
            w["mode"].addItem("API key (checked every few seconds)", "key")
            w["mode"].addItem("The alert tool in OBS on this PC (instant, no key)", "tool")
            w["mode"].setCurrentIndex(w["mode"].findData(c["mode"]))
            r.addWidget(w["mode"], 1)
            lay.addLayout(r)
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
        if p == "reymit":
            r = QHBoxLayout()
            r.addWidget(QLabel("Reymit sends amounts in"))
            w["unit"] = QComboBox()
            w["unit"].addItem("Toman", "toman")
            w["unit"].addItem("Rial", "rial")
            w["unit"].setCurrentIndex(w["unit"].findData(c["unit"]))
            w["unit"].setToolTip("Compare \"Last donation\" below with your Reymit panel: if it is 10 times too big, "
                                 "choose Rial; if it is 10 times too small, choose Toman.")
            r.addWidget(w["unit"])
            r.addStretch()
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
        on.toggled.connect(lambda v: self._change(p))
        key.editingFinished.connect(lambda: self._change(p))
        for k in ("mode", "unit"):
            if k in w:
                w[k].currentIndexChanged.connect(lambda _=0: self._change(p))
        return fr

    def _change(self, p: str):
        w = self.rows[p]
        k = clean_key(p, w["key"].text())
        if k != w["key"].text():
            w["key"].setText(k)
        new = {"on": w["on"].isChecked(), "key": k}
        for f in ("mode", "unit"):
            if f in w:
                new[f] = w[f].currentData()
        if not self.don.set(p, **new):
            QMessageBox.warning(self, "RetChat", T("The key could not be saved safely. It works until RetChat closes; "
                                                   "enter it again next time."))
        self.refresh(p)
        self._fit_screen()

    def _save_keys(self):
        for p in PROVIDERS:
            if clean_key(p, self.rows[p]["key"].text()) != self.don.cfg(p)["key"]:
                self._change(p)

    def refresh(self, p: str):
        """Show a site's newest state."""
        w = self.rows[p]
        tool = "mode" in w and w["mode"].currentData() == "tool"
        w["key_row"].setVisible(not tool)
        w["hint"].setText(T(TOOL_HINT if tool else KEY_HINTS[p]))
        st = self.states.get(p) or ("stopped", "Off", {})
        w["status"].setText("●  " + status_text(st))
        w["status"].setStyleSheet(f"color:{DOTS.get(st[0], theme.MUTED)};font-weight:600")
        last = self.lasts.get(p)
        w["last"].setVisible(bool(last))
        if last:
            w["last"].setText(T("Last donation: {name} – {amount}").format(
                name="⁨" + (last.get("name") or T("Someone")) + "⁩", amount="⁨" + money(last) + "⁩"))

    # ── test donation ──
    def _test_card(self) -> QWidget:
        fr, lay, _ = self._card("Send a fake donation", "🧪")
        r = QHBoxLayout()
        r.addWidget(QLabel("From"))
        self.test_site = QComboBox()
        self.test_site.setProperty("noTranslate", True)
        for p in PROVIDERS:
            self.test_site.addItem(NAMES[p], p)
        on = next((i for i, p in enumerate(PROVIDERS) if self.don.is_on(p)), 0)
        self.test_site.setCurrentIndex(on)
        r.addWidget(self.test_site)
        r.addWidget(QLabel("How much"))
        self.test_amount = QSpinBox()
        self.test_amount.setRange(1, 1_000_000_000)
        self.test_amount.setGroupSeparatorShown(True)
        self.test_amount.setSingleStep(10_000)
        self.test_amount.setValue(50_000)
        self.test_amount.setSuffix(" Toman")
        r.addWidget(self.test_amount)
        r.addStretch()
        self.test_btn = QPushButton("▶  Test in 3 s")
        self.test_btn.setAutoDefault(False)
        self.test_btn.clicked.connect(self._test)
        r.addWidget(self.test_btn)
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
        self.on_test(p, n)

    # ── log (test versions) ──
    def _log_card(self) -> QWidget:
        fr, lay, _ = self._card("Log for testing", "📋")
        h = QLabel("Everything RetChat and the donation sites say to each other, and which triggers each donation "
                   "started. If something doesn't work, press \"Save log…\" and send the file to the RetChat makers. "
                   "Keys, phone numbers, e-mails and IP addresses are hidden, names and messages are shortened.")
        h.setWordWrap(True)
        h.setObjectName("muted")
        lay.addWidget(h)
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.log_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.log_view.setMinimumHeight(190)
        self.log_view.setStyleSheet("QPlainTextEdit{background:#0d1017;border:1px solid #2a3042;border-radius:8px;"
                                    "padding:6px;font-family:Consolas,monospace;font-size:11px;color:#c5c9d8}")
        lay.addWidget(self.log_view)
        r = QHBoxLayout()
        for txt, cb in (("Save log…", self._save_log), ("Copy", self._copy_log), ("Clear", self._clear_log)):
            b = QPushButton(txt)
            b.setAutoDefault(False)
            b.clicked.connect(cb)
            r.addWidget(b)
        self.log_note = QLabel("")
        self.log_note.setProperty("noTranslate", True)
        self.log_note.setObjectName("muted")
        r.addWidget(self.log_note, 1)
        lay.addLayout(r)
        return fr

    def _log_text(self) -> str:
        sites = []
        for p in PROVIDERS:
            c, st = self.don.cfg(p), self.states.get(p) or ("stopped", "Off", {})
            sites.append(f"{NAMES[p]}: {'on' if c['on'] else 'off'}, {st[0]}"
                         + (", key entered" if c["key"] else ", no key")
                         + (f", mode: {c['mode']}" if p == "sibmo" else "") + (f", unit: {c['unit']}" if p == "reymit" else ""))
        return self.don.log.clean("\n".join([self.log_header, time.strftime("Saved %Y-%m-%d %H:%M:%S %z"), *sites, "",
                                             *self.don.log.lines])) + "\n"

    def _show_log(self):
        log = self.don.log
        if log.count == self._log_seen:
            return
        self._log_seen = log.count
        bar = self.log_view.verticalScrollBar()
        end = bar.value() >= bar.maximum() - 4
        at = bar.value()
        self.log_view.setPlainText("\n".join(list(log.lines)[-800:]))
        bar.setValue(bar.maximum() if end else at)

    def _save_log(self):
        d = Path.home() / "Downloads"
        start = (d if d.is_dir() else Path.home()) / time.strftime("RetChat-donation-log-%Y-%m-%d-%H%M.txt")
        path, _ = QFileDialog.getSaveFileName(self, T("Save log…"), str(start), "Text (*.txt)")
        if not path:
            return
        try:
            Path(path).write_text(self._log_text(), encoding="utf-8")
            self.log_note.setText(T("Saved"))
        except OSError as e:
            self.log_note.setText(T("Could not save the file ({e}).").format(e=e.strerror or type(e).__name__))

    def _copy_log(self):
        QGuiApplication.clipboard().setText(self._log_text())
        self.log_note.setText(T("Copied"))

    def _clear_log(self):
        self.don.log.clear()
        self.log_note.setText("")
