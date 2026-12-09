"""Chat games in the app: the Games tab (set up and run a poll / raffle), the game box shown in the chat
pane and the overlay, and the glue that feeds chat into :mod:`games` and sends the box to the OBS page.

The app only needs a few small hooks (see app.py): create ``GamesController(self)`` before building the
window, add ``.tab`` as a tab and ``.panel`` to the chat pane, call ``on_message`` / ``on_delete``,
``attach_overlay`` when the overlay opens, and ``to_cfg`` / ``load_cfg`` with the settings.
"""

from __future__ import annotations

import math
import time
from typing import List, Optional

from PyQt6.QtCore import QObject, QRect, QRectF, Qt, QTimer
from PyQt6.QtGui import QBrush, QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (QCheckBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                             QScrollArea, QSizePolicy, QSpinBox, QVBoxLayout, QWidget)

import games as G
import i18n
from i18n import T

# ── Persian text for everything in this file (added to i18n.FA, so translate_tree and T() find it) ──
FA_GAMES = {
    "Games": "بازی‌ها",
    "Game": "بازی",
    "📊  Poll": "📊  نظرسنجی",
    "🎁  Raffle": "🎁  قرعه‌کشی",
    "Poll": "نظرسنجی",
    "Raffle": "قرعه‌کشی",
    "Chat games": "بازی‌های چت",
    "Viewers play by typing in chat. Rounds are open for a while and everyone who answers in time counts, "
    "so chat delay doesn't matter.":
        "بیننده‌ها با نوشتن در چت بازی می‌کنند. هر دور مدتی باز است و هر کس به‌موقع جواب بدهد حساب می‌شود، "
        "پس تأخیر چت مهم نیست.",
    "Question": "سؤال",
    "e.g. Which map next?": "مثلاً: نقشه‌ی بعدی کدام باشد؟",
    "Options": "گزینه‌ها",
    "Option {n}": "گزینه‌ی {n}",
    "Key (optional)": "کلید (اختیاری)",
    "When this option wins, RetChat presses this key (e.g. F2). Leave empty for none.":
        "اگر این گزینه برنده شود، RetChat این کلید را می‌زند (مثلاً F2). برای هیچ، خالی بگذارید.",
    "+  Add option": "+  افزودن گزینه",
    "Remove this option": "حذف این گزینه",
    "Time": "زمان",
    " s": " ثانیه",
    "until I end it": "تا وقتی خودم تمامش کنم",
    "▶  Start poll": "▶  شروع نظرسنجی",
    "▶  Start raffle": "▶  شروع قرعه‌کشی",
    "Word to join": "کلمه‌ی شرکت",
    "Subscribers and VIPs get 2 tickets": "مشترک‌ها و VIPها ۲ بلیت می‌گیرند",
    "Now": "الان",
    "No game running.": "بازی‌ای در جریان نیست.",
    "⏹  End now": "⏹  همین الان تمام کن",
    "🎲  Draw again": "🎲  دوباره قرعه بکش",
    "✕  Cancel": "✕  لغو",
    "👁  Hide": "👁  پنهان کردن",
    "End the round now. Late messages still count for a few seconds (the delay below).":
        "دور را همین الان تمام می‌کند. پیام‌هایی که دیر می‌رسند تا چند ثانیه (تأخیر پایین) هنوز حساب می‌شوند.",
    "Pick another winner (the previous winners are left out)": "برنده‌ی دیگری انتخاب کن (برنده‌های قبلی کنار گذاشته می‌شوند)",
    "Stop the game without a result": "بازی را بدون نتیجه متوقف کن",
    "Hide the game box from the app, overlay and OBS": "کادر بازی را از برنامه، اورلی و OBS پنهان کن",
    "Settings": "تنظیمات",
    "Moderators can run games from chat": "مدیرها می‌توانند از داخل چت بازی راه بیندازند",
    "Same name on different sites = one person": "یک نام در سایت‌های مختلف = یک نفر",
    "On: someone called Ali on Twitch and Ali on Kick get one vote / one ticket together.":
        "روشن: کسی به نام Ali در توییچ و Ali در کیک روی هم یک رأی / یک بلیت دارند.",
    "Chat delay per site (seconds)": "تأخیر چت هر سایت (ثانیه)",
    "After a round ends, messages from that site still count for this long, because its chat arrives "
    "later than the video.":
        "بعد از پایان دور، پیام‌های آن سایت تا این مدت هنوز حساب می‌شوند، چون چتش دیرتر از تصویر می‌رسد.",
    "Result stays on screen": "نتیجه روی صفحه می‌ماند",
    "until hidden": "تا وقتی پنهانش کنم",
    "Winner has this long to answer in chat": "برنده این مدت فرصت دارد در چت جواب بدهد",
    "Show the game in": "بازی را نشان بده در",
    "App": "برنامه",
    "Overlay": "اورلی",
    "OBS": "OBS",
    "OBS: the game box is on the \"Chat + bars\" page, or use the \"Game\" link (Appearance ▸ OBS) for a "
    "separate source.":
        "OBS: کادر بازی در صفحه‌ی «چت + نوارها» هست، یا برای یک سورس جدا از لینک «بازی» (ظاهر ▸ OBS) استفاده کنید.",
    "How viewers play": "بیننده‌ها چطور بازی می‌کنند",
    "Poll: type the number (1, 2 …) or the option name. The last vote counts.\n"
    "Raffle: type the word (e.g. !join) once.\n"
    "Mods in chat: !poll 60 Question? | A | B  ·  !raffle !join 2m  ·  !end  ·  !reroll  ·  !cancel":
        "نظرسنجی: عدد (۱، ۲ …) یا نام گزینه را بنویسید. آخرین رأی حساب می‌شود.\n"
        "قرعه‌کشی: کلمه (مثلاً !join) را یک بار بنویسید.\n"
        "مدیرها در چت: ‎!poll 60 سؤال؟ | الف | ب  ·  ‎!raffle !join 2m  ·  ‎!end  ·  ‎!reroll  ·  ‎!cancel",
    "Write at least two options.": "دست‌کم دو گزینه بنویسید.",
    "Unknown key: {k}": "کلید ناشناخته: {k}",
    # the game box
    "POLL": "نظرسنجی",
    "RAFFLE": "قرعه‌کشی",
    "Type {nums} or the option name": "{nums} یا نام گزینه را بنویسید",
    "Result in {s} s…": "نتیجه تا {s} ثانیه‌ی دیگر…",
    "Open": "باز",
    "Ended": "تمام شد",
    "Drawing…": "قرعه‌کشی…",
    "{n} votes": "{n} رأی",
    "{n} entered": "{n} نفر شرکت کردند",
    "Type {word} to join": "برای شرکت {word} را بنویسید",
    "Subs & VIPs: 2 tickets": "مشترک‌ها و VIPها: ۲ بلیت",
    "Tie – picked at random": "مساوی – تصادفی انتخاب شد",
    "No votes": "رأی‌ای نیامد",
    "No one joined": "کسی شرکت نکرد",
    "Winner": "برنده",
    "Say something in chat! {t}": "در چت چیزی بنویس! {t}",
    "Waiting for the winner…": "منتظر برنده…",
    "(hidden)": "(پنهان)",
    # activity log
    "📊 Poll started: {q}": "📊 نظرسنجی شروع شد: {q}",
    "🎁 Raffle started – type {w}": "🎁 قرعه‌کشی شروع شد – {w} را بنویسید",
    "📊 Poll ended: “{o}” wins ({n} of {t} votes)": "📊 نظرسنجی تمام شد: «{o}» برنده شد ({n} از {t} رأی)",
    "📊 Poll ended with no votes": "📊 نظرسنجی بدون رأی تمام شد",
    "🎁 Raffle winner: {u} ({p})": "🎁 برنده‌ی قرعه‌کشی: {u} ({p})",
    "🎁 Raffle ended – no one joined": "🎁 قرعه‌کشی تمام شد – کسی شرکت نکرد",
    "💬 The winner {u} answered in chat": "💬 برنده {u} در چت جواب داد",
    "🛡 {who} started a poll: {x}": "🛡 {who} یک نظرسنجی شروع کرد: {x}",
    "🛡 {who} started a raffle: {x}": "🛡 {who} یک قرعه‌کشی شروع کرد: {x}",
    "🛡 {who} ended the game": "🛡 {who} بازی را تمام کرد",
    "🛡 {who} cancelled the game": "🛡 {who} بازی را لغو کرد",
    "🛡 {who} drew again: {x}": "🛡 {who} دوباره قرعه کشید: {x}",
    "🔑 Poll winner → {key}": "🔑 برنده‌ی نظرسنجی ← {key}",
    "Follow the chat theme": "پیروی از تم چت",
    "On: the game box takes the chat theme's look – its card shape, colours, texture and font – in the app, overlay "
    "and OBS.\nOff: the classic dark game box.":
        "روشن: کادر بازی ظاهر تم چت را می‌گیرد – شکل کارت، رنگ‌ها، بافت و فونت – در برنامه، اورلی و OBS.\n"
        "خاموش: کادر تیره‌ی کلاسیک بازی.",
}
i18n.FA.update({k: v for k, v in FA_GAMES.items() if k not in i18n.FA})

PLATFORM_NAMES = {"twitch": "Twitch", "kick": "Kick", "youtube": "YouTube", "aparat": "Aparat", "onefa": "OneFa"}
POLL_COLOR = "#7c5cff"
RAFFLE_COLOR = "#f5b942"
WIN_COLOR = "#ffd23f"
OPTION_COLORS = ("#7c5cff", "#22c3ee", "#22c55e", "#f97316", "#ec4899", "#eab308")


def fmt_secs(s: Optional[float]) -> str:
    s = max(0, int(math.ceil(s or 0)))
    return f"{s // 60}:{s % 60:02d}"


def _fa_digits(text: str) -> str:
    return text.translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")) if i18n.LANG == "fa" else text


def labels() -> dict:
    """The words the OBS page shows, in the app's language."""
    return {"poll": T("POLL"), "raffle": T("RAFFLE"), "type_nums": T("Type {nums} or the option name"),
            "result_in": T("Result in {s} s…"), "open": T("Open"), "ended": T("Ended"), "drawing": T("Drawing…"),
            "votes": T("{n} votes"), "entered": T("{n} entered"), "type_word": T("Type {word} to join"),
            "luck": T("Subs & VIPs: 2 tickets"), "tie": T("Tie – picked at random"), "no_votes": T("No votes"),
            "no_one": T("No one joined"), "winner": T("Winner"), "say": T("Say something in chat! {t}"),
            "waiting": T("Waiting for the winner…"), "fa": i18n.LANG == "fa"}


# ══════════════════════════════════════════════════════════════════════════════
# The game box (chat pane + overlay)
# ══════════════════════════════════════════════════════════════════════════════

class GamePanel(QWidget):
    """Draws the running game from a :meth:`games.Game.state` dict.  Hidden when there is none."""

    PAD = 12

    def __init__(self, parent=None):
        super().__init__(parent)
        self.state: Optional[dict] = None
        self.look: Optional[dict] = None         # game_look.spec – the chat theme's look ("Follow the chat theme")
        self._t0 = time.time()                  # when the state arrived (timers count down from it)
        self._done_at = 0.0
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self.hide()

    # ── look ──────────────────────────────────────────────────────────────────
    def set_look(self, look: Optional[dict]):
        self.look = look
        if self.state:
            self.setFixedHeight(self._layout(None, max(200, self.width())))
        self.update()

    def _c(self, key: str) -> QColor:
        """A colour of the box: the theme's when following it, else the classic one."""
        L = self.look
        if L:
            import pack_render as pr
            return pr._c(L[key])
        return QColor({"poll": POLL_COLOR, "raffle": RAFFLE_COLOR, "win": WIN_COLOR, "text": "#ffffff",
                       "muted": "#aab0c3"}[key])

    def _opt(self, i: int) -> QColor:
        if self.look:
            return QColor(self.look["options"][i % len(self.look["options"])])
        return QColor(OPTION_COLORS[i % len(OPTION_COLORS)])

    def _light(self) -> bool:
        return bool(self.look) and self._c("box").lightness() > 150

    def _soft(self, a: int) -> QColor:
        """A faint shade for tracks and pills that shows on both dark and light boxes."""
        return QColor(0, 0, 0, a + 4) if self._light() else QColor(255, 255, 255, a)

    def _card(self, p: QPainter, width: int, h: int, acc: QColor):
        """The card: the theme's event card (shape, colours, texture / pattern, border) or the classic one."""
        card = QRectF(1, 1, width - 2, h - 2)
        L = self.look
        glow = self._glowing()
        if L:
            import pack_render as pr
            import theme_look
            from chat_view import ChatView
            path = ChatView._event_path(None, card, L["ev"])
            g = QLinearGradient(card.topLeft(), card.bottomLeft())
            g.setColorAt(0, pr._c(L["box"]))
            g.setColorAt(1, pr._c(L["box2"]))
            p.fillPath(path, QBrush(g))
            p.save()
            p.setClipPath(path)
            if L.get("tex") is not None:
                p.setOpacity(L["tex_opacity"])
                p.fillRect(card, QBrush(L["tex"]))
                p.setOpacity(1.0)
            else:
                theme_look.paint_pattern(p, card, L["pattern"], pr._c(L["pattern_color"]))
            if L["ev"].get("bar", "start") != "none":           # the game's accent along the top
                p.fillRect(QRectF(card.x(), card.y(), card.width(), 3), acc)
            p.restore()
            border = pr._c(L["border"])
            bw = max(1.0, L["border_width"])
        else:
            path = QPainterPath()
            path.addRoundedRect(card, 12, 12)
            p.fillPath(path, QColor(18, 20, 30, 232))
            border, bw = acc, 1.6
        if glow:
            k = 0.5 + 0.5 * math.sin((time.time() - self._done_at) * 9)
            gc = QColor(self._c("win"))
            for i in range(4, 0, -1):
                gc.setAlpha(int(40 * k / i))
                p.setPen(QPen(gc, 2 + i * 2))
                p.drawPath(path)
        p.setPen(QPen(self._c("win") if glow else border, 1.6 if glow else bw))
        p.drawPath(path)

    # ── data ──────────────────────────────────────────────────────────────────
    def set_state(self, st: Optional[dict]):
        old = self.state
        self.state = st
        self._t0 = time.time()
        if not st:
            self._timer.stop()
            self.hide()
            return
        if st.get("phase") == "done" and not (old and old.get("phase") == "done" and old.get("kind") == st.get("kind")):
            self._done_at = time.time()           # a fresh result: glow for a moment
        if st.get("phase") == "spin" and not (old and old.get("phase") == "spin"):
            self._spin_t0 = time.time()
        self._timer.start(33 if st.get("phase") == "spin" or self._glowing() else 250)
        self.setFixedHeight(self._layout(None, max(200, self.width())))
        self.show()
        self.update()

    def _elapsed(self) -> float:
        return time.time() - self._t0

    def _glowing(self) -> bool:
        return time.time() - self._done_at < 2.4

    def _tick(self):
        st = self.state
        if not st:
            return
        fast = st.get("phase") == "spin" or self._glowing()
        if fast != (self._timer.interval() == 33):
            self._timer.setInterval(33 if fast else 250)
        self.update()

    def resizeEvent(self, e):
        if self.state:
            self.setFixedHeight(self._layout(None, self.width()))
        super().resizeEvent(e)

    # ── drawing ───────────────────────────────────────────────────────────────
    def paintEvent(self, _):
        if not self.state:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        self._layout(p, self.width())
        p.end()

    def _font(self, px: int, bold: bool = False) -> QFont:
        f = QFont(self.font())
        if self.look and self.look.get("font"):
            f.setFamily(self.look["font"])
        f.setPixelSize(px)
        f.setBold(bold)
        return f

    def _rtl(self) -> bool:
        return self.layoutDirection() == Qt.LayoutDirection.RightToLeft

    def _status(self, st: dict) -> str:
        el = self._elapsed()
        ph = st.get("phase")
        if ph == "open":
            return fmt_secs(st["left"] - el) if st.get("left") is not None else T("Open")
        if ph == "closing":
            return T("Result in {s} s…").format(s=max(0, int(math.ceil((st.get("result_in") or 0) - el))))
        if ph == "spin":
            return T("Drawing…")
        return T("Ended")

    def _layout(self, p: Optional[QPainter], width: int) -> int:
        """Lay out (and with a painter, draw) the box. Returns its height."""
        st = self.state or {}
        raffle = st.get("kind") == "raffle"
        acc = self._c("raffle" if raffle else "poll")
        rtl = self._rtl()
        # AlignAbsolute: in right-to-left mode Qt would otherwise swap left and right a second time
        ab = Qt.AlignmentFlag.AlignAbsolute
        start = (Qt.AlignmentFlag.AlignRight if rtl else Qt.AlignmentFlag.AlignLeft) | ab
        end_ = (Qt.AlignmentFlag.AlignLeft if rtl else Qt.AlignmentFlag.AlignRight) | ab
        P = self.PAD
        x0, w = P, width - 2 * P
        y = P
        # pass 1 (p is None) only measures; pass 2 draws the card first, then the content on top
        if p is not None:
            self._card(p, width, self._layout(None, width), acc)
        # header: "📊 POLL" ··· timer pill
        f = self._font(12, True)
        fm = QFontMetrics(f)
        title = ("🎁  " + T("RAFFLE")) if raffle else ("📊  " + T("POLL"))
        status = _fa_digits(self._status(st))
        sw = fm.horizontalAdvance(status) + 18
        if p is not None:
            p.setFont(f)
            p.setPen(acc)
            p.drawText(QRect(x0, y, w - sw - 8, fm.height() + 6), start | Qt.AlignmentFlag.AlignVCenter, title)
            pill = QRectF(x0 if rtl else x0 + w - sw, y, sw, fm.height() + 6)
            pp = QPainterPath()
            pp.addRoundedRect(pill, pill.height() / 2, pill.height() / 2)
            urgent = st.get("phase") == "open" and st.get("left") is not None and st["left"] - self._elapsed() <= 10
            p.fillPath(pp, QColor(239, 68, 68, 70) if urgent else self._soft(22))
            p.setPen(QColor("#ffb4b4") if urgent and not self._light() else
                     QColor("#c81e1e") if urgent else self._c("text"))
            p.drawText(pill, Qt.AlignmentFlag.AlignCenter, status)
        y += fm.height() + 6 + 8
        y = self._raffle(p, st, x0, y, w, start, end_, acc) if raffle else self._poll(p, st, x0, y, w, start, end_)
        return y + P

    def _wrap(self, p, text, f, x0, y, w, align, color) -> int:
        fm = QFontMetrics(f)
        flags = int(align) | int(Qt.TextFlag.TextWordWrap)
        r = fm.boundingRect(QRect(0, 0, w, 10000), flags, text)
        if p is not None:
            p.setFont(f)
            p.setPen(QColor(color))
            p.drawText(QRect(x0, y, w, r.height()), flags, text)
        return y + r.height()

    def _poll(self, p, st, x0, y, w, start, end_) -> int:
        if st.get("question"):
            y = self._wrap(p, st["question"], self._font(15, True), x0, y, w, start, self._c("text")) + 8
        total = st.get("total", 0)
        done = st.get("phase") == "done"
        fo = self._font(13, True)
        fm = QFontMetrics(fo)
        bh = max(26, fm.height() + 10)
        rtl = self._rtl()
        for i, o in enumerate(st.get("options") or []):
            r = QRectF(x0, y, w, bh)
            if p is not None:
                bg = QPainterPath()
                bg.addRoundedRect(r, 7, 7)
                p.fillPath(bg, self._soft(16))
                c = QColor(self._c("win") if o.get("win") else self._opt(i))
                frac = (o["n"] / total) if total else 0
                if frac > 0:
                    fw = max(10.0, w * frac)
                    fr = QRectF(x0 + w - fw if rtl else x0, y, fw, bh)
                    fp = QPainterPath()
                    fp.addRoundedRect(fr, 7, 7)
                    c.setAlpha(150 if (o.get("win") or not done) else 70)
                    p.fillPath(fp, c)
                if o.get("win"):
                    p.setPen(QPen(self._c("win"), 1.6))
                    p.drawPath(bg)
                p.setFont(fo)
                right = _fa_digits(f"{o['pct']}%  ·  {o['n']}")
                rw = fm.horizontalAdvance(right) + 12
                p.setPen(self._c("text"))
                lead = ("🏆 " if o.get("win") else "") + _fa_digits(f"{i + 1}") + "   " + o["text"]
                inner = QRect(int(x0) + 10, int(y), int(w) - 20, int(bh))
                txt = QRect(inner.x() + (rw if rtl else 0), inner.y(), inner.width() - rw, inner.height())
                p.drawText(txt, start | Qt.AlignmentFlag.AlignVCenter,
                           fm.elidedText(lead, Qt.TextElideMode.ElideRight, txt.width()))
                p.setPen(self._c("text"))
                p.drawText(inner, end_ | Qt.AlignmentFlag.AlignVCenter, right)
            y += bh + 6
        foot = self._font(12)
        n = len(st.get("options") or [])
        if done:
            line = T("{n} votes").format(n=total) if total else T("No votes")
            if st.get("tie"):
                line += "  ·  " + T("Tie – picked at random")
        else:
            nums = ("، " if i18n.LANG == "fa" else ", ").join(str(k) for k in range(1, n + 1))
            line = T("Type {nums} or the option name").format(nums=nums) + "  ·  " + T("{n} votes").format(n=total)
        return self._wrap(p, _fa_digits(line), foot, x0, y + 2, w, start, self._c("muted"))

    def _raffle(self, p, st, x0, y, w, start, end_, acc) -> int:
        ph = st.get("phase")
        big = self._font(20, True)
        mid = self._font(13, True)
        small = self._font(12)
        if ph in ("open", "closing"):
            word = "\u200e" + st.get("word", "") + "\u200e"          # keeps "!join" whole inside Persian text
            y = self._wrap(p, T("Type {word} to join").format(word=word), big, x0, y, w,
                           Qt.AlignmentFlag.AlignHCenter, acc) + 4
            line = T("{n} entered").format(n=st.get("entries", 0))
            if st.get("luck"):
                line += "  ·  " + T("Subs & VIPs: 2 tickets")
            y = self._wrap(p, _fa_digits(line), mid, x0, y, w, Qt.AlignmentFlag.AlignHCenter, self._c("text")) + 6
            names = "   ".join(r["user"] for r in st.get("recent") or [])
            if names:
                fm = QFontMetrics(small)
                if p is not None:
                    p.setFont(small)
                    p.setPen(self._c("muted"))
                    p.drawText(QRect(x0, y, w, fm.height()), Qt.AlignmentFlag.AlignHCenter,
                               fm.elidedText(names, Qt.TextElideMode.ElideRight, w))
                y += fm.height()
            return y
        if ph == "spin":
            names = st.get("spin") or ["…"]
            S = G.SPIN_SECS
            t = min(1.0, (time.time() - getattr(self, "_spin_t0", time.time())) / S)
            steps = G.SPIN_STEPS * (1 - (1 - t) ** 3)     # fast at first, then slows down (stops on the winner)
            name = names[int(steps) % len(names)]
            fm = QFontMetrics(big)
            box = QRectF(x0 + w * 0.1, y, w * 0.8, fm.height() + 18)
            if p is not None:
                bp = QPainterPath()
                bp.addRoundedRect(box, 10, 10)
                sc = QColor(acc)
                sc.setAlpha(45)
                p.fillPath(bp, sc)
                p.setPen(QPen(acc, 1.4))
                p.drawPath(bp)
                p.setFont(big)
                p.setPen(self._c("text"))
                p.drawText(box, Qt.AlignmentFlag.AlignCenter, fm.elidedText(name, Qt.TextElideMode.ElideRight, int(box.width()) - 16))
            y += int(box.height()) + 6
            return self._wrap(p, _fa_digits(T("{n} entered").format(n=st.get("entries", 0))), small, x0, y, w,
                              Qt.AlignmentFlag.AlignHCenter, self._c("muted"))
        # done
        wn = st.get("winner")
        if not wn:
            return self._wrap(p, T("No one joined"), big, x0, y, w, Qt.AlignmentFlag.AlignHCenter, self._c("muted"))
        y = self._wrap(p, "🏆  " + T("Winner"), mid, x0, y, w, Qt.AlignmentFlag.AlignHCenter, self._c("win")) + 2
        fm = QFontMetrics(big)
        from images import platform_icon
        pm = platform_icon(wn.get("platform", ""), 22)
        nw = min(w - 34, fm.horizontalAdvance(wn["user"]))
        tw = nw + 30
        if p is not None:
            xs = x0 + (w - tw) / 2
            p.drawPixmap(int(xs), int(y + (fm.height() - 22) / 2), pm)
            p.setFont(big)
            p.setPen(self._c("text"))
            p.drawText(QRect(int(xs) + 30, y, int(nw) + 2, fm.height()), Qt.AlignmentFlag.AlignVCenter,
                       fm.elidedText(wn["user"], Qt.TextElideMode.ElideRight, int(nw) + 2))
        y += fm.height() + 6
        claim = st.get("claim") or []
        if claim:
            for c in claim[-2:]:
                y = self._wrap(p, "💬  " + c, small, x0, y, w, Qt.AlignmentFlag.AlignHCenter, self._c("text")) + 2
            return y
        left = st.get("claim_left")
        if left is not None:
            left = max(0.0, left - self._elapsed())
            text = T("Say something in chat! {t}").format(t=fmt_secs(left)) if left > 0 else T("Waiting for the winner…")
            return self._wrap(p, _fa_digits(text), small, x0, y, w, Qt.AlignmentFlag.AlignHCenter, self._c("muted"))
        return y


# ══════════════════════════════════════════════════════════════════════════════
# The Games tab
# ══════════════════════════════════════════════════════════════════════════════

def _label(text="", obj=None, muted=False) -> QLabel:
    lb = QLabel(text)
    if obj:
        lb.setObjectName(obj)
    if muted:
        lb.setProperty("muted", True)
    return lb


def _button(text, cb=None, obj=None, tip=None) -> QPushButton:
    b = QPushButton(text)
    if obj:
        b.setObjectName(obj)
    if tip:
        b.setToolTip(tip)
    if cb:
        b.clicked.connect(cb)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


def _secs_box(lo: int, hi: int, val: int, zero_text: str = "") -> QSpinBox:
    s = QSpinBox()
    s.setRange(lo, hi)
    s.setSuffix(" s")
    if zero_text:
        s.setSpecialValueText(zero_text)
    s.setValue(val)
    return s


class GamesTab(QWidget):
    def __init__(self, ctl: "GamesController"):
        super().__init__()
        self.ctl = ctl
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 12, 0, 0)
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setObjectName("scrollInner")
        sa.setWidget(inner)
        sa.viewport().setAutoFillBackground(False)
        outer.addWidget(sa)
        v = QVBoxLayout(inner)
        v.setContentsMargins(0, 0, 6, 0)
        v.setSpacing(8)

        intro = _label("Viewers play by typing in chat. Rounds are open for a while and everyone who answers in "
                       "time counts, so chat delay doesn't matter.", muted=True)
        intro.setWordWrap(True)
        v.addWidget(intro)

        # which game
        r = QHBoxLayout()
        self.poll_btn = _button("📊  Poll", lambda: self._pick("poll"))
        self.raffle_btn = _button("🎁  Raffle", lambda: self._pick("raffle"))
        for b in (self.poll_btn, self.raffle_btn):
            b.setCheckable(True)
            b.setMinimumHeight(34)
            r.addWidget(b, 1)
        v.addLayout(r)

        # ── poll setup ──
        self.poll_card = QFrame()
        self.poll_card.setObjectName("card")
        pv = QVBoxLayout(self.poll_card)
        pv.setContentsMargins(12, 10, 12, 12)
        pv.setSpacing(6)
        pv.addWidget(_label("Question", "h2"))
        self.question = QLineEdit()
        self.question.setPlaceholderText("e.g. Which map next?")
        self.question.setMaxLength(140)
        pv.addWidget(self.question)
        pv.addWidget(_label("Options", "h2"))
        self.opt_lay = QVBoxLayout()
        self.opt_lay.setSpacing(4)
        pv.addLayout(self.opt_lay)
        self.opt_rows: List[tuple] = []
        self.add_opt_btn = _button("+  Add option", lambda: self._add_option())
        pv.addWidget(self.add_opt_btn, 0, Qt.AlignmentFlag.AlignLeft)
        r = QHBoxLayout()
        r.addWidget(_label("Time", muted=True))
        self.poll_secs = _secs_box(0, 3600, 60, "until I end it")
        r.addWidget(self.poll_secs)
        r.addStretch()
        pv.addLayout(r)
        self.poll_err = _label("")
        self.poll_err.setStyleSheet("color:#ff8a8a; font-size:12px;")
        self.poll_err.hide()
        pv.addWidget(self.poll_err)
        self.poll_start = _button("▶  Start poll", self._start_poll, "primary")
        self.poll_start.setMinimumHeight(34)
        pv.addWidget(self.poll_start)
        v.addWidget(self.poll_card)

        # ── raffle setup ──
        self.raffle_card = QFrame()
        self.raffle_card.setObjectName("card")
        rv = QVBoxLayout(self.raffle_card)
        rv.setContentsMargins(12, 10, 12, 12)
        rv.setSpacing(6)
        r = QHBoxLayout()
        r.addWidget(_label("Word to join", "h2"))
        self.raffle_word = QLineEdit("!join")
        self.raffle_word.setMaxLength(30)
        r.addWidget(self.raffle_word, 1)
        rv.addLayout(r)
        r = QHBoxLayout()
        r.addWidget(_label("Time", muted=True))
        self.raffle_secs = _secs_box(0, 3600, 120, "until I end it")
        r.addWidget(self.raffle_secs)
        r.addStretch()
        rv.addLayout(r)
        self.raffle_luck = QCheckBox("Subscribers and VIPs get 2 tickets")
        rv.addWidget(self.raffle_luck)
        self.raffle_start = _button("▶  Start raffle", self._start_raffle, "primary")
        self.raffle_start.setMinimumHeight(34)
        rv.addWidget(self.raffle_start)
        v.addWidget(self.raffle_card)

        # ── what is running now ──
        v.addWidget(_label("Now", "h2"))
        now = QFrame()
        now.setObjectName("card")
        nv = QVBoxLayout(now)
        nv.setContentsMargins(12, 10, 12, 10)
        self.now_lbl = _label("No game running.", muted=True)
        self.now_lbl.setWordWrap(True)
        self.now_lbl.setProperty("noTranslate", True)
        nv.addWidget(self.now_lbl)
        r = QGridLayout()
        r.setSpacing(6)
        self.end_btn = _button("⏹  End now", ctl.end_now, None,
                               "End the round now. Late messages still count for a few seconds (the delay below).")
        self.reroll_btn = _button("🎲  Draw again", ctl.reroll, None,
                                  "Pick another winner (the previous winners are left out)")
        self.cancel_btn = _button("✕  Cancel", ctl.cancel, "danger", "Stop the game without a result")
        self.hide_btn = _button("👁  Hide", ctl.hide, None, "Hide the game box from the app, overlay and OBS")
        for i, b in enumerate((self.end_btn, self.reroll_btn, self.hide_btn, self.cancel_btn)):
            r.addWidget(b, i // 2, i % 2)
        nv.addLayout(r)
        v.addWidget(now)

        # ── settings ──
        v.addWidget(_label("Settings", "h2"))
        sc = QFrame()
        sc.setObjectName("card")
        sv = QVBoxLayout(sc)
        sv.setContentsMargins(12, 10, 12, 12)
        sv.setSpacing(6)
        self.mods_cb = QCheckBox("Moderators can run games from chat")
        sv.addWidget(self.mods_cb)
        self.merge_cb = QCheckBox("Same name on different sites = one person")
        self.merge_cb.setToolTip("On: someone called Ali on Twitch and Ali on Kick get one vote / one ticket together.")
        sv.addWidget(self.merge_cb)
        gl = _label("Chat delay per site (seconds)", muted=True)
        gl.setToolTip("After a round ends, messages from that site still count for this long, because its chat "
                      "arrives later than the video.")
        sv.addWidget(gl)
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        self.grace_boxes = {}
        for i, pf in enumerate(G.PLATFORMS):
            lb = _label(PLATFORM_NAMES[pf])
            lb.setProperty("noTranslate", True)
            box = QSpinBox()
            box.setRange(0, 60)
            box.setValue(G.DEFAULT_GRACE[pf])
            box.setToolTip(gl.toolTip())
            grid.addWidget(lb, i // 2, (i % 2) * 2)
            grid.addWidget(box, i // 2, (i % 2) * 2 + 1)
            self.grace_boxes[pf] = box
        grid.setColumnStretch(4, 1)
        sv.addLayout(grid)
        r = QHBoxLayout()
        r.addWidget(self._wrapping("Result stays on screen"), 1)
        self.hide_after = _secs_box(0, 3600, 60, "until hidden")
        r.addWidget(self.hide_after)
        r.addStretch()
        sv.addLayout(r)
        r = QHBoxLayout()
        r.addWidget(self._wrapping("Winner has this long to answer in chat"), 1)
        self.claim_secs = _secs_box(0, 900, 120)
        r.addWidget(self.claim_secs)
        r.addStretch()
        sv.addLayout(r)
        r = QHBoxLayout()
        r.addWidget(self._wrapping("Show the game in"), 1)
        self.show_app = QCheckBox("App")
        self.show_overlay = QCheckBox("Overlay")
        self.show_obs = QCheckBox("OBS")
        for c in (self.show_app, self.show_overlay, self.show_obs):
            r.addWidget(c)
        r.addStretch()
        sv.addLayout(r)
        self.follow_cb = QCheckBox("Follow the chat theme")
        self.follow_cb.setToolTip("On: the game box takes the chat theme's look – its card shape, colours, texture "
                                  "and font – in the app, overlay and OBS.\nOff: the classic dark game box.")
        sv.addWidget(self.follow_cb)
        ol = _label("OBS: the game box is on the \"Chat + bars\" page, or use the \"Game\" link (Appearance ▸ OBS) "
                    "for a separate source.", muted=True)
        ol.setWordWrap(True)
        sv.addWidget(ol)
        v.addWidget(sc)

        # how viewers play – and every moderator command, plainly listed (from games.GameManager's command lists)
        def card(title):
            fr = QFrame()
            fr.setObjectName("cmdCard")
            fr.setStyleSheet("QFrame#cmdCard{background:#151926;border:1px solid #2a3042;border-radius:10px}"
                             "QFrame#cmdCard QLabel{background:transparent;border:none}")
            cv = QVBoxLayout(fr)
            cv.setContentsMargins(10, 8, 10, 10)
            cv.setSpacing(6)
            t = _label(title)
            t.setStyleSheet("font-weight:700;font-size:13px;color:#e6e8ef")
            cv.addWidget(t)
            v.addWidget(fr)
            return cv
        cv = card(T("🎮 How viewers play"))
        how = _label(T("Poll: type the number (1, 2 …) or the option name. The last vote counts.") + chr(10) +
                     T("Raffle: type the word (e.g. !join) once."), muted=True)
        how.setWordWrap(True)
        cv.addWidget(how)
        cv = card(T("🛡 Moderator commands (in chat)"))
        note = _label(T("Moderators (and you) can run the games by typing these in chat – on any site. "
                        "Turn it off above with \"Moderators can run games from chat\"."), muted=True)
        note.setWordWrap(True)
        cv.addWidget(note)
        M = G.GameManager
        rows = [
            (M.POLL_CMDS, T("Start a poll – optional time, the question, then options split by |"),
             "!poll 60 Best map? | Dust | Mirage | Inferno"),
            (M.RAFFLE_CMDS, T("Start a raffle – optional join word and time"), "!raffle !join 2m"),
            (M.END_CMDS, T("End the poll now / draw the raffle winner now"), "!end"),
            (M.REROLL_CMDS, T("Raffle: draw another winner"), "!reroll"),
            (M.CANCEL_CMDS, T("Stop the game without a result"), "!cancel"),
        ]
        html = ["<table cellspacing='0' cellpadding='4' style='width:100%'>"]
        for cmds, what, ex in rows:
            names = " · ".join(f"<code style='color:#ffd36a'>{c}</code>" for c in cmds)
            html.append(f"<tr><td style='padding-top:6px'><b>{names}</b><br>"
                        f"<span style='color:#c5c9d8'>{what}</span><br>"
                        f"<span style='color:#8b90a5'>{T('Example')}:</span> "
                        f"<code style='color:#9be38f'>{ex}</code></td></tr>")
        html.append("</table>")
        cmds_lbl = QLabel("".join(html))
        cmds_lbl.setWordWrap(True)
        cmds_lbl.setTextFormat(Qt.TextFormat.RichText)
        cmds_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        cmds_lbl.setProperty("noTranslate", True)
        cv.addWidget(cmds_lbl)
        tip = _label(T("Time: a number of seconds (60) or minutes (2m). Without a time the default above is used."),
                     muted=True)
        tip.setWordWrap(True)
        cv.addWidget(tip)
        v.addStretch()

        for _ in range(2):
            self._add_option()
        self._pick("poll")
        # settings → manager as they change
        self.mods_cb.toggled.connect(lambda on: ctl.set_setting("mods_control", on))
        self.merge_cb.toggled.connect(lambda on: ctl.set_setting("merge_names", on))
        for pf, box in self.grace_boxes.items():
            box.valueChanged.connect(lambda val, pf=pf: ctl.set_grace(pf, val))
        self.hide_after.valueChanged.connect(lambda val: ctl.set_setting("hide_after", val))
        self.claim_secs.valueChanged.connect(lambda val: ctl.set_setting("claim_secs", val))
        self.show_app.toggled.connect(lambda on: ctl.set_setting("show_app", on))
        self.show_overlay.toggled.connect(lambda on: ctl.set_setting("show_overlay", on))
        self.show_obs.toggled.connect(lambda on: ctl.set_setting("show_obs", on))
        self.follow_cb.toggled.connect(ctl.set_follow)

    @staticmethod
    def _wrapping(text: str) -> QLabel:
        lb = _label(text, muted=True)
        lb.setWordWrap(True)
        lb.setMinimumWidth(60)
        return lb

    # ── options ───────────────────────────────────────────────────────────────
    def _add_option(self, text: str = "", key: str = ""):
        if len(self.opt_rows) >= G.MAX_OPTIONS:
            return
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(4)
        num = _label(str(len(self.opt_rows) + 1))
        num.setFixedWidth(16)
        num.setProperty("noTranslate", True)
        h.addWidget(num)
        ed = QLineEdit(text)
        ed.setMaxLength(60)
        ed.setPlaceholderText(T("Option {n}").format(n=len(self.opt_rows) + 1))
        ed.setProperty("noTranslate", True)
        h.addWidget(ed, 1)
        key_ed = QLineEdit(key)
        key_ed.setPlaceholderText(T("Key (optional)"))
        key_ed.setToolTip(T("When this option wins, RetChat presses this key (e.g. F2). Leave empty for none."))
        key_ed.setMaxLength(30)
        key_ed.setFixedWidth(84)
        key_ed.setProperty("noTranslate", True)
        h.addWidget(key_ed, 1)
        rm = _button("✕", None, "ghost", T("Remove this option"))
        rm.setProperty("noTranslate", True)
        rm.clicked.connect(lambda: self._remove_option(row))
        h.addWidget(rm)
        self.opt_lay.addWidget(row)
        self.opt_rows.append((row, num, ed, key_ed, rm))
        self._renumber()

    def _remove_option(self, row: QWidget):
        if len(self.opt_rows) <= 2:
            for r in self.opt_rows:
                if r[0] is row:
                    r[2].clear()
                    r[3].clear()
            return
        self.opt_rows = [r for r in self.opt_rows if r[0] is not row]
        row.setParent(None)
        row.deleteLater()
        self._renumber()

    def _renumber(self):
        for i, (_, num, ed, _k, rm) in enumerate(self.opt_rows):
            num.setText(str(i + 1))
            ed.setPlaceholderText(T("Option {n}").format(n=i + 1))
            rm.setEnabled(len(self.opt_rows) > 2)
        self.add_opt_btn.setEnabled(len(self.opt_rows) < G.MAX_OPTIONS)

    def _pick(self, kind: str):
        self.poll_btn.setChecked(kind == "poll")
        self.raffle_btn.setChecked(kind == "raffle")
        self.poll_btn.setObjectName("primary" if kind == "poll" else "")
        self.raffle_btn.setObjectName("primary" if kind == "raffle" else "")
        for b in (self.poll_btn, self.raffle_btn):
            b.style().unpolish(b)
            b.style().polish(b)
        self.poll_card.setVisible(kind == "poll")
        self.raffle_card.setVisible(kind == "raffle")

    # ── start ─────────────────────────────────────────────────────────────────
    def poll_form(self):
        opts = [ed.text().strip() for _, _, ed, _, _ in self.opt_rows]
        keys = [k.text().strip() for _, _, _, k, _ in self.opt_rows]
        return self.question.text().strip(), opts, keys, self.poll_secs.value()

    def _start_poll(self):
        q, opts, keys, secs = self.poll_form()
        pairs = [(o, k) for o, k in zip(opts, keys) if o]
        err = ""
        if len(pairs) < 2:
            err = T("Write at least two options.")
        else:
            from input_sender import parse_key
            for _, k in pairs:
                if k:
                    try:
                        parse_key(k)
                    except Exception:
                        err = T("Unknown key: {k}").format(k=k)
                        break
        self.poll_err.setText(err)
        self.poll_err.setVisible(bool(err))
        if not err:
            self.ctl.start_poll(q, [o for o, _ in pairs], secs, [k for _, k in pairs])

    def _start_raffle(self):
        word = self.raffle_word.text().strip() or "!join"
        self.raffle_word.setText(word)
        self.ctl.start_raffle(word, self.raffle_secs.value(), self.raffle_luck.isChecked())

    # ── settings in / out ─────────────────────────────────────────────────────
    def load(self, s: dict):
        widgets = (self.mods_cb, self.merge_cb, self.hide_after, self.claim_secs, self.show_app,
                   self.show_overlay, self.show_obs, self.follow_cb, *self.grace_boxes.values())
        for w in widgets:
            w.blockSignals(True)
        self.mods_cb.setChecked(bool(s.get("mods_control", True)))
        self.merge_cb.setChecked(bool(s.get("merge_names", True)))
        for pf, box in self.grace_boxes.items():
            box.setValue(int(s.get("grace", {}).get(pf, G.DEFAULT_GRACE[pf])))
        self.hide_after.setValue(int(s.get("hide_after", 60)))
        self.claim_secs.setValue(int(s.get("claim_secs", 120)))
        self.show_app.setChecked(bool(s.get("show_app", True)))
        self.show_overlay.setChecked(bool(s.get("show_overlay", True)))
        self.show_obs.setChecked(bool(s.get("show_obs", True)))
        self.follow_cb.setChecked(bool(s.get("follow_theme", True)))
        for w in widgets:
            w.blockSignals(False)
        self.question.setText(str(s.get("poll_question", "")))
        opts = list(s.get("poll_options") or ["", ""])
        keys = list(s.get("poll_keys") or [])
        while len(self.opt_rows) > 2:
            self._remove_option(self.opt_rows[-1][0])
        while len(self.opt_rows) < min(G.MAX_OPTIONS, max(2, len(opts))):
            self._add_option()
        for i, (_, _, ed, k, _) in enumerate(self.opt_rows):
            ed.setText(str(opts[i]) if i < len(opts) else "")
            k.setText(str(keys[i]) if i < len(keys) else "")
        self.poll_secs.setValue(int(s.get("poll_secs", 60)))
        self.raffle_word.setText(str(s.get("raffle_word", "!join")) or "!join")
        self.raffle_secs.setValue(int(s.get("raffle_secs", 120)))
        self.raffle_luck.setChecked(bool(s.get("raffle_luck", False)))

    def form(self) -> dict:
        q, opts, keys, secs = self.poll_form()
        return {"poll_question": q, "poll_options": opts, "poll_keys": keys, "poll_secs": secs,
                "raffle_word": self.raffle_word.text().strip() or "!join", "raffle_secs": self.raffle_secs.value(),
                "raffle_luck": self.raffle_luck.isChecked()}

    def show_now(self, gm: G.GameManager):
        g = gm.game
        if g is None:
            self.now_lbl.setText(T("No game running."))
        else:
            st = g.state(gm.clock())
            name = T("Poll") if g.kind == "poll" else T("Raffle")
            bits = [name]
            if g.kind == "poll" and g.question:
                bits.append(f"“{g.question}”")
            ph = st["phase"]
            if ph == "open":
                bits.append(fmt_secs(st["left"]) if st.get("left") is not None else T("Open"))
            elif ph == "closing":
                bits.append(T("Result in {s} s…").format(s=int(math.ceil(st.get("result_in") or 0))))
            elif ph == "spin":
                bits.append(T("Drawing…"))
            else:
                bits.append(T("Ended"))
            bits.append(T("{n} votes").format(n=st["total"]) if g.kind == "poll"
                        else T("{n} entered").format(n=st["entries"]))
            if g.kind == "raffle" and st.get("winner"):
                bits.append("🏆 " + st["winner"]["user"])
            if gm.hidden:
                bits.append(T("(hidden)"))
            self.now_lbl.setText(_fa_digits("  ·  ".join(bits)))
        running = gm.running
        self.end_btn.setEnabled(running)
        self.cancel_btn.setEnabled(g is not None)
        self.hide_btn.setEnabled(g is not None and not gm.hidden)
        self.reroll_btn.setVisible(g is not None and g.kind == "raffle")
        self.reroll_btn.setEnabled(g is not None and g.kind == "raffle" and g.phase == "done"
                                   and len(getattr(g, "winners", [])) < len(getattr(g, "entries", {})))


# ══════════════════════════════════════════════════════════════════════════════
# Glue
# ══════════════════════════════════════════════════════════════════════════════

class GamesController(QObject):
    """Owns the :class:`games.GameManager`, the tab and the game boxes; talks to the main window."""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.gm = G.GameManager()
        self.panel = GamePanel()
        self.overlay_panel: Optional[GamePanel] = None
        self.tab = GamesTab(self)
        self.tab.load(self.gm.settings)
        self._dirty = True
        self._last_sig = None
        self._last_obs = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(200)

    # ── hooks the main window calls ───────────────────────────────────────────
    def on_message(self, msg: dict):
        try:
            self._handle(self.gm.on_message(msg))
        except Exception as exc:                    # a game must never break the chat
            self._log(f"✗ games: {exc}", error=True)

    def on_delete(self, ev: dict):
        if self.gm.on_delete(ev):
            self._dirty = True

    def attach_overlay(self, overlay):
        """Put a game box in the overlay, under its trigger bars."""
        self.overlay_panel = GamePanel()
        lay = overlay.layout()
        idx = lay.indexOf(overlay.progress)
        lay.insertWidget(idx + 1 if idx >= 0 else 1, self.overlay_panel)
        self.overlay_panel.set_look(self.look())
        overlay.destroyed.connect(lambda *_: setattr(self, "overlay_panel", None))
        if hasattr(overlay, "closed"):
            overlay.closed.connect(lambda: setattr(self, "overlay_panel", None))
        self._last_sig = None
        self._push(force=True)

    def to_cfg(self) -> dict:
        self.gm.settings.update(self.tab.form())
        return self.gm.to_cfg()

    def load_cfg(self, cfg: dict):
        self.gm.load(cfg or {})
        self.tab.load(self.gm.settings)
        self._dirty = True
        self.restyle()

    # ── tab actions ───────────────────────────────────────────────────────────
    def start_poll(self, q, opts, secs, keys):
        self._platforms()
        g = self.gm.start_poll(q, opts, secs, keys)
        self._log(T("📊 Poll started: {q}").format(q=g.question or " / ".join(g.options)))
        self._changed()

    def start_raffle(self, word, secs, luck):
        self._platforms()
        g = self.gm.start_raffle(word, secs, luck)
        self._log(T("🎁 Raffle started – type {w}").format(w=g.word))
        self._changed()

    def end_now(self):
        self._platforms()
        if self.gm.end():
            self._changed()

    def reroll(self):
        if self.gm.reroll() is not None or self.gm.game:
            self._changed()

    def cancel(self):
        self.gm.cancel()
        self._changed()

    def hide(self):
        self.gm.hide()
        self._changed()

    def set_setting(self, key, value):
        self.gm.settings[key] = value
        self._dirty = True
        self._last_sig = None

    # ── look ──────────────────────────────────────────────────────────────────
    def look(self) -> Optional[dict]:
        """The chat theme's look for the game box, or None (classic box) when "Follow the chat theme" is off."""
        if not self.gm.settings.get("follow_theme", True):
            return None
        try:
            import game_look
            return game_look.spec(self.app.style_)
        except Exception as exc:                    # a look problem must never break the game
            self._log(f"✗ game look: {exc}", error=True)
            return None

    def restyle(self):
        """The chat theme changed (or the switch did): redraw the game boxes in the new look."""
        lk = self.look()
        self.panel.set_look(lk)
        if self.overlay_panel is not None:
            try:
                self.overlay_panel.set_look(lk)
            except RuntimeError:
                self.overlay_panel = None

    def set_follow(self, on: bool):
        self.set_setting("follow_theme", bool(on))
        self.restyle()
        try:
            self.app._obs_config()                  # the OBS page gets the look with its settings
            self.app.save_settings()
        except Exception:
            pass

    def set_grace(self, pf, val):
        self.gm.settings["grace"][pf] = int(val)
        g = self.gm.game
        if g is not None and g.phase == "open":
            g.grace[pf] = float(val)

    # ── inside ────────────────────────────────────────────────────────────────
    def _changed(self):
        self._dirty = True
        self._tick()
        try:
            self.app.save_settings()
        except Exception:
            pass

    def _platforms(self):
        """Sites with a connected channel: the result waits for the longest delay among them."""
        try:
            ps = {r.target.platform for r in self.app.rows.values() if r.state != "stopped"}
        except Exception:
            ps = set()
        self.gm.platforms = tuple(sorted(ps))

    def _log(self, text, error=False):
        try:
            self.app.log_activity(text, error=error)
        except Exception:
            pass

    def _handle(self, events):
        for ev in events:
            kind = ev[0]
            if kind == "changed":
                self._dirty = True
            elif kind == "log":
                self._log(self._mod_text(ev[1]))
            elif kind == "press":
                try:
                    self.app.sender.press(ev[1], 80, 1)
                    self._log(T("🔑 Poll winner → {key}").format(key=ev[1]))
                except Exception as exc:
                    self._log(f"✗ {ev[1]}: {exc}", error=True)
            elif kind == "result":
                self._log_result(ev[1])
            elif kind == "claimed":
                self._log(T("💬 The winner {u} answered in chat").format(u=ev[1]))

    def _mod_text(self, x) -> str:
        if isinstance(x, str):
            return x
        what, who, arg = x
        return {"mod_poll": T("🛡 {who} started a poll: {x}"), "mod_raffle": T("🛡 {who} started a raffle: {x}"),
                "mod_end": T("🛡 {who} ended the game"), "mod_cancel": T("🛡 {who} cancelled the game"),
                "mod_reroll": T("🛡 {who} drew again: {x}")}.get(what, "{who} {x}").format(who=who, x=arg)

    def _log_result(self, g):
        if isinstance(g, G.Poll):
            if g.winner is None:
                self._log(T("📊 Poll ended with no votes"))
            else:
                c = g.counts()
                self._log(T("📊 Poll ended: “{o}” wins ({n} of {t} votes)").format(
                    o=g.options[g.winner], n=c[g.winner], t=sum(c)))
        elif isinstance(g, G.Raffle):
            if g.winner:
                e = g.entries[g.winner]
                self._log(T("🎁 Raffle winner: {u} ({p})").format(u=e["user"], p=PLATFORM_NAMES.get(e["platform"], e["platform"])))
            else:
                self._log(T("🎁 Raffle ended – no one joined"))

    def _tick(self):
        if self.gm.running:
            self._platforms()
        try:
            self._handle(self.gm.tick())
        except Exception as exc:
            self._log(f"✗ games: {exc}", error=True)
        st = self.gm.state()
        sig = None if st is None else (st["kind"], st["phase"], st.get("total"), st.get("entries"),
                                        str(st.get("winner")), len(st.get("claim") or []), st.get("draws"),
                                        tuple(o["n"] for o in st.get("options") or []))
        try:
            obs_on = bool(self.app.obs_cb.isChecked())
        except Exception:
            obs_on = False
        if obs_on and not getattr(self, "_obs_on", False):
            self._dirty = True                       # OBS was just switched on: send the running game
        self._obs_on = obs_on
        if sig != self._last_sig or self._dirty:
            self._last_sig = sig
            self._dirty = False
            self._push(st)
        self.tab.show_now(self.gm)

    def _push(self, st=None, force=False):
        if force:
            st = self.gm.state()
        s = self.gm.settings
        self.panel.set_state(st if s.get("show_app", True) else None)
        if self.overlay_panel is not None:
            try:
                self.overlay_panel.set_state(st if s.get("show_overlay", True) else None)
            except RuntimeError:
                self.overlay_panel = None
        app = self.app
        try:
            if app.obs_cb.isChecked():
                data = dict(st, lab=labels()) if (st and s.get("show_obs", True)) else {"kind": None}
                app.obs.publish("chatgame", data)
        except Exception:
            pass
