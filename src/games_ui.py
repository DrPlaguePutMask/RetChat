"""Chat games in the app: the game box shown in the chat pane and the overlay, and the glue that feeds chat into
:mod:`games`, runs what a game wants done and sends the box to the OBS page.  The Games tab is games_tab.py, the box of
the bigger games is drawn by game_draw.py.

The app only needs a few small hooks (see app.py): create ``GamesController(self)`` before building the
window, add ``.tab`` as a tab and ``.panel`` to the chat pane, call ``on_message`` / ``on_delete``,
``attach_overlay`` when the overlay opens, and ``to_cfg`` / ``load_cfg`` with the settings.
"""

from __future__ import annotations

import math
import time
import zlib
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import QObject, QRect, QRectF, Qt, QTimer
from PyQt6.QtGui import QBrush, QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import QSizePolicy, QWidget

import game_art
import game_draw
import games as G
import i18n
from game_text import EMOJI, LAB, NAMES, lab, num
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
    "OBS: the game box is on the \"Chat + bars\" page, or use the \"Game\" link (OBS tab) for a "
    "separate source.":
        "OBS: کادر بازی در صفحه‌ی «چت + نوارها» هست، یا برای یک سورس جدا از لینک «بازی» (تب OBS) استفاده کنید.",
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
            "waiting": T("Waiting for the winner…"), "fa": i18n.LANG == "fa",
            **{"t_" + k: T(v) for k, v in NAMES.items()}, **{k: T(v) for k, v in LAB.items()}}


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
        self.boss_pm: Optional[QPixmap] = None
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

    def _accent(self, kind: str) -> QColor:
        if self.look or kind in ("poll", "raffle"):
            return self._c(kind if kind in ("poll", "raffle") else game_draw.THEME_ACCENT.get(kind, "poll"))
        return QColor(game_art.COLORS[kind])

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
        if st and st["kind"] in game_draw.DRAW:
            game_draw.new_state(self, old, st)
        if not st:
            self._timer.stop()
            self.hide()
            return
        end = ("done", "land")
        if st.get("phase") in end and st["kind"] != "board" and \
                not (old and old.get("phase") in end and old.get("kind") == st.get("kind")):
            self._done_at = time.time()           # a fresh result: glow for a moment
        if st.get("phase") == "spin" and not (old and old.get("phase") == "spin"):
            self._spin_t0 = time.time()
        self._timer.start(33 if self._fast() else 250)
        self.setFixedHeight(self._layout(None, max(200, self.width())))
        self.show()
        self.update()

    def _elapsed(self) -> float:
        return time.time() - self._t0

    def _glowing(self) -> bool:
        return time.time() - self._done_at < 2.4

    def _fast(self) -> bool:
        st = self.state or {}
        return st.get("phase") == "spin" or self._glowing() or game_draw.wants_frames(self, st)

    def _tick(self):
        st = self.state
        if not st:
            return
        fast = self._fast()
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
        if st["kind"] in game_draw.DRAW:
            own = game_draw.status(self, st)
            if own is not None:
                return own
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
        kind = st.get("kind", "poll")
        raffle = kind == "raffle"
        acc = self._accent(kind)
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
        title = EMOJI[kind] + "  " + (T("RAFFLE") if raffle else T("POLL") if kind == "poll" else T(NAMES[kind]))
        status = _fa_digits(self._status(st))
        sw = fm.horizontalAdvance(status) + 18
        if p is not None:
            p.setFont(f)
            p.setPen(acc)
            p.drawText(QRect(x0 + (sw + 8 if rtl else 0), y, w - sw - 8, fm.height() + 6),
                       start | Qt.AlignmentFlag.AlignVCenter, title)
        if p is not None and status:
            pill = QRectF(x0 if rtl else x0 + w - sw, y, sw, fm.height() + 6)
            pp = QPainterPath()
            pp.addRoundedRect(pill, pill.height() / 2, pill.height() / 2)
            urgent = st.get("phase") == "open" and st.get("left") is not None and st["left"] - self._elapsed() <= 10
            p.fillPath(pp, QColor(239, 68, 68, 70) if urgent else self._soft(22))
            p.setPen(QColor("#ffb4b4") if urgent and not self._light() else
                     QColor("#c81e1e") if urgent else self._c("text"))
            p.drawText(pill, Qt.AlignmentFlag.AlignCenter, status)
        y += fm.height() + 6 + 8
        if kind in game_draw.DRAW:
            return game_draw.draw(self, p, st, x0, y, w, acc) + P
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
        return self._claim(p, st, x0, y + fm.height() + 6, w)

    def _claim(self, p, st, x0, y, w) -> int:
        """What the winner said in chat, or how long they still have to say something."""
        small = self._font(12)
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
# Glue
# ══════════════════════════════════════════════════════════════════════════════

class GamesController(QObject):
    """Owns the :class:`games.GameManager`, the tab and the game boxes; talks to the main window."""

    def __init__(self, app):
        super().__init__(app)
        from games_tab import GamesTab
        from points import Points
        self.app = app
        self.gm = G.GameManager(points=Points(Path.home() / ".retchat2_points.json"))
        self.panel = GamePanel()
        self.overlay_panel: Optional[GamePanel] = None
        self._save_soon = QTimer(self)
        self._save_soon.setSingleShot(True)
        self._save_soon.setInterval(1500)
        self._save_soon.timeout.connect(self.save)
        self._art = ""                              # where the OBS page finds the boss's picture
        self._dirty = True
        self._last_sig = None
        self._points_saved = 0.0
        self.tab = GamesTab(self)
        self.tab.load(self.gm.settings)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(200)

    # ── hooks the main window calls ───────────────────────────────────────────
    def on_message(self, msg: dict):
        try:
            if msg.get("event") == "donate" and not msg.get("history"):
                from bindings import donation_of
                don = donation_of(msg)
                if don:
                    self._handle(self.gm.on_donation((msg.get("username") or "").strip(), don, bool(msg.get("test"))))
                return
            self._handle(self.gm.on_message(msg))
        except Exception as exc:                    # a game must never break the chat
            self._log(f"✗ games: {exc}", error=True)

    def on_delete(self, ev: dict):
        if self.gm.on_delete(ev):
            self._dirty = True

    def attach_overlay(self, overlay):
        """Put a game box in the overlay, under its trigger bars."""
        self.overlay_panel = GamePanel()
        self.overlay_panel.boss_pm = self.panel.boss_pm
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
        self.gm.points.save()
        return self.gm.to_cfg()

    def load_cfg(self, cfg: dict):
        self.gm.load(cfg or {})
        self.tab.load(self.gm.settings)
        self._dirty = True
        self.restyle()

    # ── what the tab asks ─────────────────────────────────────────────────────
    def triggers(self) -> list:
        return list(self.app.bm.ordered())

    def triggers_on(self) -> bool:
        return bool(getattr(self.app, "triggers_on", True))

    def sites(self) -> tuple:
        self._platforms()
        return self.gm.platforms

    def save(self):
        try:
            self.app.save_settings()
        except Exception:
            pass

    # ── tab actions ───────────────────────────────────────────────────────────
    def start(self, kind: str, word: str = "", hint: str = ""):
        gm = self.gm
        self._platforms()
        gm.settings.update(self.tab.form())
        s = gm.settings
        self._prepare(kind)
        try:
            if kind == "poll":
                self.start_poll(s["poll_question"], s["poll_options"], s["poll_secs"], s["poll_keys"])
                return
            if kind == "raffle":
                self.start_raffle(s["raffle_word"], s["raffle_secs"], s["raffle_luck"])
                return
            if kind == "predict":
                names = [o or T(d) for o, d in zip(s["pred_options"], ("Yes", "No"))]
                gm.start_predict(s["pred_question"], names, s["pred_secs"])
            elif kind == "word":
                gm.start_word(word, hint)
            else:
                getattr(gm, "start_" + kind)()
        except ValueError as exc:
            self._log(f"✗ {T(NAMES[kind])}: {exc}", error=True)
            return
        self._log(T("🎮 {game} started").format(game=T(NAMES[kind])))
        self._changed()

    def start_poll(self, q, opts, secs, keys):
        self._platforms()
        pairs = [(o, k) for o, k in zip(opts, list(keys or []) + [""] * len(opts)) if str(o).strip()]
        g = self.gm.start_poll(q, [o for o, _ in pairs], secs, [k for _, k in pairs])
        self._log(T("📊 Poll started: {q}").format(q=g.question or " / ".join(g.options)))
        self._changed()

    def start_raffle(self, word, secs, luck):
        self._platforms()
        g = self.gm.start_raffle(word, secs, luck)
        self._log(T("🎁 Raffle started – type {w}").format(w=g.word))
        self._changed()

    def show_board(self):
        if self.gm.can_start("board"):
            self.gm.show_board()
            self._changed()

    def spin(self):
        if self.gm.spin(T("The streamer")):
            self._changed()

    def settle(self, i: int):
        if self.gm.settle(i):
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
        self.gm.show() if self.gm.hidden else self.gm.hide()
        self._changed()

    def reset_points(self):
        self.gm.points.reset()
        self.gm.points.save()

    def set_setting(self, key, value):
        self.gm.settings[key] = value
        if key.startswith("show_") or key in ("hide_after", "wheel_quiet"):
            self._dirty = True
            self._last_sig = None
        self._save_soon.start()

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

    def _panels(self) -> list:
        return [x for x in (self.panel, self.overlay_panel) if x is not None]

    def restyle(self):
        """The chat theme changed (or the switch did): redraw the game boxes in the new look."""
        lk = self.look()
        if self.gm.game is not None and self.gm.game.kind == "boss":
            self._boss_art()
        self.panel.set_look(lk)
        if self.overlay_panel is not None:
            try:
                self.overlay_panel.set_look(lk)
            except RuntimeError:
                self.overlay_panel = None

    def _boss_art(self):
        """The boss's picture for the app, the overlay and the OBS page."""
        own = self.gm.settings.get("boss_theme", True)
        img = game_art.boss_image(self.app.style_ if own else None)
        for x in self._panels():
            x.boss_pm = QPixmap.fromImage(img)
        try:
            data = game_art.png(img)
            self.app.obs.game_art["boss"] = data
            self._art = f"/gameart/boss?v={zlib.crc32(data):x}"
        except Exception:
            self._art = ""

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
        self._save_soon.start()

    # ── inside ────────────────────────────────────────────────────────────────
    def _prepare(self, kind: str):
        """What a game needs to know before it starts."""
        s = self.gm.settings
        if not s["word_lang"]:
            s["word_lang"] = i18n.LANG
        if kind == "wheel":
            from bindings import DONATE_FROM
            unit, frm = DONATE_FROM[s["wheel_from"]][2], s["wheel_from"]
            self.gm.don_note = (lab("wheel_don", n=f"{num(format(int(s['wheel_min']), ','))} {T(unit)}") if unit else
                                lab("wheel_don_super") if frm == "superchat" else lab("wheel_don_any"))

    def _changed(self):
        self._dirty = True
        self._tick()
        self.save()

    def _platforms(self):
        """Sites with a connected channel: the result waits for the longest delay among them."""
        try:
            ps = {r.target.platform for r in self.app.rows.values() if r.state != "stopped"}
        except Exception:
            ps = set()
        self.gm.platforms = tuple(p for p in G.PLATFORMS if p in ps)
        try:
            self.gm.sizes = dict(self.app._viewer_totals())
        except Exception:
            self.gm.sizes = {}

    def _log(self, text, error=False):
        try:
            self.app.log_activity(text, error=error)
        except Exception:
            pass

    def _do(self, item: dict, who: str, test: bool):
        """Run a wheel item / punishment like a trigger: through the same line as donations, so two blocks never swallow
        each other, with the same limits, breaks, countdown and Esc 5×."""
        act = item.get("act")
        if not act:
            return
        if not self.triggers_on():
            self._log(T("⏸ Triggers are paused: “{x}” was not done").format(x=item["text"]))
            return
        from bindings import Binding
        from games_tab import _same
        b = Binding.from_dict(act)
        live = next((t for t in self.app.bm.bindings if _same(t, b)), None)      # its newest settings, same action
        b = Binding.from_dict((live or b).to_dict())
        b.source, b.word, b.threshold, b.cooldown = "word", item["text"], 1, 0.0
        self.app.line.add([b], who or lab("chat"), test)
        self.app._line_tick()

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
            elif kind == "landed":
                self._log(T("🎡 The wheel landed on “{x}” ({who})").format(x=ev[1]["text"], who=ev[2] or lab("chat")))
            elif kind == "do":
                self._do(*ev[1:])
            elif kind == "result":
                self._log_result(ev[1])
            elif kind == "claimed":
                self._log(T("💬 The winner {u} answered in chat").format(u=ev[1]))

    def _mod_text(self, x) -> str:
        if isinstance(x, str):
            return x
        what, who, arg = x
        fixed = {"mod_poll": T("🛡 {who} started a poll: {x}"), "mod_raffle": T("🛡 {who} started a raffle: {x}"),
                 "mod_end": T("🛡 {who} ended the game"), "mod_cancel": T("🛡 {who} cancelled the game"),
                 "mod_reroll": T("🛡 {who} drew again: {x}"), "mod_spin": T("🛡 {who} spun the wheel"),
                 "mod_result": T("🛡 {who}: the result is “{x}”")}
        if what in fixed:
            return fixed[what].format(who=who, x=arg)
        g = self.gm.game
        if what in ("mod_busy", "mod_failed"):
            name = T(NAMES.get(arg, "Game")) if what == "mod_busy" else T("Game")
            return (T("🛡 {who} wanted to start {game}, but another game is running") if what == "mod_busy" else
                    T("🛡 {who} could not start {game}: set it up in the Games tab first")).format(who=who, game=name)
        return T("🛡 {who} started: {game}").format(who=who, game=T(NAMES.get(what[4:], "Game")) + (
            f" ({arg})" if arg and g is not None and g.kind == "predict" else ""))

    def _log_result(self, g):
        if isinstance(g, G.Poll):
            if g.winner is None:
                self._log(T("📊 Poll ended with no votes"))
            else:
                c = g.counts()
                self._log(T("📊 Poll ended: “{o}” wins ({n} of {t} votes)").format(
                    o=g.options[g.winner], n=c[g.winner], t=sum(c)))
        elif g.kind == "raffle":
            if g.winner:
                e = g.entries[g.winner]
                self._log(T("🎁 Raffle winner: {u} ({p})").format(u=e["user"], p=PLATFORM_NAMES.get(e["platform"], e["platform"])))
            else:
                self._log(T("🎁 Raffle ended – no one joined"))
        elif g.kind == "race":
            self._log(T("🏁 {u} won the race").format(u=g.entries[g.winner]["user"]) if g.winner else
                      T("🏁 Nobody joined the race"))
        elif g.kind == "boss":
            self._log(T("👹 Chat beat the boss") if g.beaten else T("👹 The boss survived"))
        elif g.kind == "war":
            name = g.sides[g.winner] if g.winner is not None else ""
            self._log(T("🚩 {x} won").format(x=PLATFORM_NAMES.get(name, name)) if name else T("🚩 A tie"))
        elif g.kind == "word":
            self._log((T("🔤 The word was “{x}” – found") if g.won else T("🔤 The word was “{x}” – not found")).format(x=g.word))
        elif g.kind == "predict":
            self._log(T("🔮 The result is “{x}”").format(x=g.options[g.winner]))

    def _tick(self):
        if self.gm.running:
            self._platforms()
        try:
            self._handle(self.gm.tick())
        except Exception as exc:
            self._log(f"✗ games: {exc}", error=True)
        g = self.gm.game
        if g is not getattr(self, "_known_game", None):         # a game began (from the tab or by a moderator)
            self._known_game = g
            if g is not None and g.kind == "boss":
                self._boss_art()
        st = self.gm.state()
        sig = None if st is None else (st["kind"], st["phase"], *g.sig())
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
        if self.gm.points.dirty and time.time() - self._points_saved > 10:
            self._points_saved = time.time()
            self.gm.points.save()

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
                data = dict(st, lab=labels(), art=self._art) if (st and s.get("show_obs", True)) else {"kind": None}
                app.obs.publish("chatgame", data)
        except Exception:
            pass
