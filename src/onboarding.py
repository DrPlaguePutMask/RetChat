"""First-run welcome tutorial: language → look → first trigger → channels.

Laid out like the main window (settings on the left, a live chat preview on the right).  Every
step tells the user they can change it later in the app.  The choices come back in ``result``
and are applied to the main window by ``MainWindow.apply_welcome``.
"""

from __future__ import annotations

import random
import time
from typing import Callable, Dict, List, Optional

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor, QIcon, QPixmap
from PyQt6.QtWidgets import (QApplication, QCheckBox, QColorDialog, QComboBox, QDialog, QFrame, QHBoxLayout,
                             QLabel, QLineEdit, QPushButton, QScrollArea, QSlider, QSpinBox, QVBoxLayout, QWidget)

import i18n
from i18n import T, translate_tree
from bindings import ROLES, Binding
from chat_view import ChatStyle, ChatView
from connectors import PLATFORM_NAMES, parse_target
from images import platform_icon
from progress import ProgressStrip
from viewers_view import ViewerBar

STEPS = ("Language", "Look", "Trigger", "Channels", "Guide")

# random chat for the live preview: names, texts and badges people see on each site
NAMES = ["NightOwl", "Sara_Plays", "Mamad_GG", "Pixel", "LunaTic", "Arash", "Neo", "Shadow", "Mina", "Kian",
         "Ghost_77", "Parisa", "Blaze", "Nima.TV", "ZeroCool", "Yasi", "Rexx", "Dorsa", "Viper", "Omid_Pro"]
TEXTS_EN = ["let's go! 🔥", "that was insane 😂", "nice shot!", "how long have you been playing?", "one more round 🎮",
            "love this stream ❤️", "W streamer", "clip that!!", "hello from Tehran 👋", "first time here, hi!",
            "LMAO 😂😂", "that aim tho 🎯", "who's winning?", "drop the settings pls", "GG EZ", "🔥🔥🔥",
            "best stream today", "no way 😱", "what game is next?", "ty for the stream 💜"]
TEXTS_FA = ["بزن بریم! 🔥", "این دیگه چی بود 😂", "شات قشنگی بود!", "چند وقته این بازی رو می‌کنی؟", "یه دست دیگه 🎮",
            "عاشق این استریمم ❤️", "دمت گرم", "اینو کلیپ کنید!!", "سلام از تهران 👋", "اولین باره میام، سلام!",
            "خخخخ 😂😂", "چه ایمی 🎯", "کی داره می‌بره؟", "تنظیماتتو بگو", "GG", "🔥🔥🔥",
            "بهترین استریم امروز", "امکان نداره 😱", "بازی بعدی چیه؟", "مرسی بابت استریم 💜"]
BADGES = {"twitch": ["moderator", "subscriber", "vip", "founder", "verified"],
          "kick": ["kick_moderator", "kick_subscriber", "kick_vip", "kick_og", "kick_founder"],
          "youtube": ["moderator", "member", "verified"],
          "aparat": ["moderator", "subscriber", "vip"],
          "onefa": ["subscriber", "vip", "og", "friend"]}
ROLE_OF = {"moderator": "moderator", "kick_moderator": "moderator", "subscriber": "subscription", "member": "subscription",
           "kick_subscriber": "subscription", "founder": "subscription", "kick_founder": "subscription",
           "vip": "vip", "kick_vip": "vip"}
COLOURS = ["#9b8cff", "#53fc18", "#ff8a8a", "#ffd166", "#7cc4ff", "#ff7edb", "#36f9f6", "#00ff41", "#c084fc",
           "#fb7185", "#f59e0b", "#a3e635"]

# (platform, user, colour, role, badge icon, English text, Persian text)
SAMPLE = [
    ("twitch", "NightOwl", "#9b8cff", "moderator", "moderator", "welcome everyone 👋", "سلام به همه 👋"),
    ("kick", "R3sTivE", "#53fc18", "moderator", "kick_broadcaster", "let's go! 🔥", "بزن بریم! 🔥"),
    ("youtube", "Sara_Plays", "#ff8a8a", "subscription", None, "that was insane 😂", "این دیگه چی بود 😂"),
    ("aparat", "Mamad_GG", "#ffd166", "regular", None, "gg", "gg"),
    ("onefa", "Pixel", "#7cc4ff", "vip", "vip", "nice shot!", "شات قشنگی بود!"),
    ("twitch", "LunaTic", "#ff7edb", "subscription", "subscriber", "gg", "gg"),
    ("kick", "Arash", "#36f9f6", "regular", None, "how long have you been playing?", "چند وقته این بازی رو می‌کنی؟"),
    ("youtube", "Neo", "#00ff41", "regular", None, "gg wp", "gg wp"),
    ("aparat", "Shadow", "#c084fc", "vip", "vip", "one more round 🎮", "یه دست دیگه 🎮"),
    ("onefa", "Mina", "#fb7185", "regular", None, "love this stream ❤️", "عاشق این استریمم ❤️"),
]


class _Backdrop(QWidget):
    """A simple drawn game scene behind the preview chat, so you can see what is transparent."""

    def paintEvent(self, _):
        from PyQt6.QtCore import QPointF, QRectF
        from PyQt6.QtGui import QLinearGradient, QPainter, QPainterPath, QPolygonF
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), 12, 12)
        p.setClipPath(clip)
        sky = QLinearGradient(0, 0, 0, h)
        sky.setColorAt(0, QColor("#1f3b73"))
        sky.setColorAt(0.55, QColor("#c86b4a"))
        sky.setColorAt(1, QColor("#f2b05e"))
        p.fillRect(self.rect(), sky)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 236, 170, 230))
        p.drawEllipse(QPointF(w * 0.72, h * 0.42), h * 0.09, h * 0.09)
        for col, base, peaks in (("#4a3b5c", 0.62, (0.0, 0.18, 0.35, 0.55, 0.75, 1.0)),
                                 ("#2d2440", 0.74, (0.0, 0.25, 0.45, 0.7, 0.9, 1.0))):
            pts = [QPointF(0, h)]
            for i, x in enumerate(peaks):
                pts.append(QPointF(w * x, h * (base - (0.12 if i % 2 else 0.02))))
            pts.append(QPointF(w, h))
            p.setBrush(QColor(col))
            p.drawPolygon(QPolygonF(pts))
        p.setBrush(QColor("#1b2a1e"))
        p.drawRect(QRectF(0, h * 0.86, w, h * 0.14))
        p.setPen(QColor(255, 255, 255, 150))
        f = p.font()
        f.setPixelSize(11)
        p.setFont(f)
        p.drawText(QRectF(10, h - 22, w - 20, 16), Qt.AlignmentFlag.AlignLeft, T("your game / stream"))
        p.end()


class Welcome(QDialog):
    """``Welcome(images, theme_grid, logo)`` – run with exec(); read ``result`` afterwards."""

    def __init__(self, images, theme_grid: Callable, logo: str = "", parent=None, style: Optional[ChatStyle] = None,
                 import_settings: Optional[Callable] = None):
        super().__init__(parent)
        self.import_settings = import_settings         # first start: "Used RetChat before? Import my settings"
        self.setObjectName("welcome")
        self.images = images
        self.theme_grid = theme_grid
        self.logo = logo
        self.page = 0
        self.style_ = ChatStyle.from_dict(style.to_dict()) if style else ChatStyle()
        self.style_.max_messages = 40
        self.style_.fade_after = 0                     # messages stay in the preview unless a fade is picked
        if style is None:                              # first start: what most streamers want
            self.style_.bg_alpha = 0.0                 # fully transparent chat area
            # Persian: messages on the right, text right-to-left; English: both left-to-right
            self.style_.direction, self.style_.side = ("rtl", "right") if i18n.LANG == "fa" else ("ltr", "left")
            look = {"bg_alpha": 0.0, "direction": self.style_.direction, "side": self.style_.side}
        else:                                          # opened again later: start from the user's settings
            look = {}
        self._dir_manual = style is not None           # True once the direction should no longer follow the language
        self.style_.fade_overlay_only = False
        self.style_.show_events, self.style_.event_kinds = True, ["donate"]     # the preview's sample donation
        self._viewers = {"twitch": 1840, "kick": 920, "youtube": 610, "aparat": 340, "onefa": 120}
        self.result: Dict = {"lang": i18n.LANG, "finished": False, "theme": None, "colors": {}, "font_size": None,
                             "look": look,
                             "trigger": {"on": True, "word": "gg", "times": 5, "key": "Space"},
                             "links": [], "proxy": {"type": "socks5", "host": "127.0.0.1", "port": 10808}}
        self._demo = QTimer(self)
        self._demo.timeout.connect(self._demo_step)
        self._sample_i = 0
        self.resize(1180, 760)
        self.setMinimumSize(980, 640)
        self._outer = QHBoxLayout(self)
        self._outer.setContentsMargins(0, 0, 0, 0)
        self._body: Optional[QWidget] = None
        self._rebuild()

    # ── building ──────────────────────────────────────────────────────────────
    def _rebuild(self):
        """(Re)build everything in the current language (the language step changes it live)."""
        self._demo.stop()
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if i18n.LANG == "fa" else Qt.LayoutDirection.LeftToRight)
        self.setWindowTitle(T("Welcome to RetChat"))
        if self._body is not None:
            self._outer.removeWidget(self._body)
            self._body.hide()
            self._body.deleteLater()
        body = QWidget()
        lay = QHBoxLayout(body)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self._left(), 0)
        lay.addWidget(self._right(), 1)
        self._body = body
        self._outer.addWidget(body)
        self._fill_preview()
        self._demo.start(1300 if self.page == 2 else 1700)     # live chat keeps coming in on every page

    def _left(self) -> QWidget:
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(430)
        v = QVBoxLayout(side)
        v.setContentsMargins(22, 20, 22, 18)
        v.setSpacing(12)
        head = QHBoxLayout()
        if self.logo:
            ic = QLabel()
            ic.setPixmap(QPixmap(self.logo).scaled(40, 40, Qt.AspectRatioMode.KeepAspectRatio,
                                                    Qt.TransformationMode.SmoothTransformation))
            head.addWidget(ic)
        col = QVBoxLayout()
        t = QLabel("RetChat")
        t.setObjectName("brand")
        col.addWidget(t)
        st = QLabel(T("Welcome! Let's set things up – it takes a minute."))
        st.setObjectName("brandSub")
        st.setWordWrap(True)
        col.addWidget(st)
        head.addLayout(col, 1)
        v.addLayout(head)
        # step dots
        steps = QHBoxLayout()
        steps.setSpacing(6)
        for i, name in enumerate(STEPS):
            b = QLabel(f"{i + 1}  {T(name)}")
            b.setAlignment(Qt.AlignmentFlag.AlignCenter)
            on = i == self.page
            done = i < self.page
            b.setStyleSheet("padding:5px 8px;border-radius:9px;font-size:12px;font-weight:%s;"
                            "background:%s;color:%s;border:1px solid %s;"
                            % ("700" if on else "500", "#7c5cff" if on else ("#2a2f45" if done else "transparent"),
                               "white" if on else ("#c5c9d8" if done else "#7d8297"), "#7c5cff" if on else "#2a3042"))
            steps.addWidget(b, 1)
        v.addLayout(steps)
        # the page itself, scrollable
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.Shape.NoFrame)
        sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        sa.setStyleSheet("QScrollArea{background:transparent;border:none}")
        sa.viewport().setAutoFillBackground(False)
        sa.viewport().setStyleSheet("background:transparent")
        pagew = QWidget()
        pagew.setObjectName("welcomePage")
        pagew.setStyleSheet("QWidget#welcomePage{background:transparent}")
        pv = QVBoxLayout(pagew)
        pv.setContentsMargins(0, 4, 4, 4)
        pv.setSpacing(10)
        [self._page_language, self._page_look, self._page_trigger, self._page_channels,
         self._page_use][self.page](pv)
        pv.addStretch()
        sa.setWidget(pagew)
        v.addWidget(sa, 1)
        # buttons
        nav = QHBoxLayout()
        skip = QPushButton(T("Skip tutorial"))
        skip.setObjectName("ghost")
        skip.setToolTip(T("Start with the default settings (your language choice is kept)"))
        skip.clicked.connect(self._skip)
        nav.addWidget(skip)
        nav.addStretch()
        if self.page > 0:
            back = QPushButton(T("Back"))
            back.clicked.connect(lambda: self._go(self.page - 1))
            nav.addWidget(back)
        last = self.page == len(STEPS) - 1
        nxt = QPushButton(T("Start RetChat") if last else T("Next"))
        nxt.setObjectName("primary")
        nxt.setDefault(True)
        nxt.clicked.connect(self._finish if last else (lambda: self._go(self.page + 1)))
        nav.addWidget(nxt)
        v.addLayout(nav)
        credit = QLabel(T("Made by") + " <b>DrPlague</b> &amp; <b>R3sTivE</b> · "
                        "<a href='https://kick.com/r3stive' style='color:#9b8cff'>kick.com/r3stive</a>")
        credit.setObjectName("muted")
        credit.setOpenExternalLinks(True)
        credit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        credit.setProperty("noTranslate", True)
        v.addWidget(credit)
        translate_tree(side)
        return side

    def _right(self) -> QWidget:
        pane = QWidget()
        pane.setObjectName("chatPane")
        v = QVBoxLayout(pane)
        v.setContentsMargins(16, 14, 16, 12)
        v.setSpacing(8)
        bar = QHBoxLayout()
        h = QLabel(T("Preview"))
        h.setObjectName("brand")
        bar.addWidget(h)
        pill = QLabel(T("sample chat"))
        pill.setObjectName("pill")
        bar.addWidget(pill)
        bar.addStretch()
        v.addLayout(bar)
        self.viewer_bar = ViewerBar()
        self.viewer_bar.set_theme(self.style_)
        self.viewer_bar.set_data(dict(self._viewers), True, list(self._viewers), T("viewers"))
        v.addWidget(self.viewer_bar)
        self.progress = ProgressStrip(self.style_.bar_height, self.style_.bar_font)
        v.addWidget(self.progress)
        back = _Backdrop()
        bl = QVBoxLayout(back)
        bl.setContentsMargins(0, 0, 0, 0)
        self.view = ChatView(self.images, self.style_)
        self.view.set_force_bottom(True)                # no scroll bar, always the newest sample messages
        bl.addWidget(self.view)
        v.addWidget(back, 1)
        return pane

    @staticmethod
    def _title(v, text, hint):
        t = QLabel(text)
        t.setObjectName("h2")
        t.setWordWrap(True)
        t.setStyleSheet("font-size:18px;")
        v.addWidget(t)
        if hint:
            h = QLabel(hint)
            h.setWordWrap(True)
            h.setObjectName("muted")
            v.addWidget(h)

    @staticmethod
    def _later(v, text):
        """The "you can change this later" note every page has."""
        rtl = i18n.LANG == "fa"
        n = QLabel(("\u200f" if rtl else "") + "ⓘ  " + text + ("\u200f" if rtl else ""))
        n.setWordWrap(True)
        n.setStyleSheet("background:#1d2236;border:1px solid #2f3654;border-radius:8px;padding:8px 10px;color:#c5c9d8;")
        v.addWidget(n)

    # ── pages ─────────────────────────────────────────────────────────────────
    def _page_language(self, v):
        # both languages, each in its own direction (Persian right-to-left)
        for text, rtl in (("Choose your language", False), ("زبان خود را انتخاب کنید", True)):
            t = QLabel(text)
            t.setObjectName("h2")
            t.setStyleSheet("font-size:18px;")
            t.setProperty("noTranslate", True)
            t.setAlignment(Qt.AlignmentFlag.AlignCenter)
            t.setLayoutDirection(Qt.LayoutDirection.RightToLeft if rtl else Qt.LayoutDirection.LeftToRight)
            v.addWidget(t)
        note = QFrame()
        note.setObjectName("laterNote")
        note.setStyleSheet("QFrame#laterNote{background:#1d2236;border:1px solid #2f3654;border-radius:8px;}"
                           "QFrame#laterNote QLabel{border:none;background:transparent;color:#c5c9d8;}")
        nv = QVBoxLayout(note)
        nv.setContentsMargins(10, 8, 10, 8)
        for text, rtl in (("ⓘ  You can change it any time in the app (top of the window).", False),
                          ("\u200fⓘ  بعداً هم هر وقت خواستید از بالای پنجره‌ی برنامه تغییرش دهید.\u200f", True)):
            n = QLabel(text)
            n.setWordWrap(True)
            n.setProperty("noTranslate", True)
            n.setLayoutDirection(Qt.LayoutDirection.RightToLeft if rtl else Qt.LayoutDirection.LeftToRight)
            n.setAlignment(Qt.AlignmentFlag.AlignCenter)
            nv.addWidget(n)
        v.addWidget(note)
        row = QHBoxLayout()
        for code, name in i18n.LANGUAGES:
            b = QPushButton(name)
            b.setCheckable(True)
            b.setChecked(code == i18n.LANG)
            b.setProperty("noTranslate", True)
            b.setMinimumHeight(70)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet("QPushButton{font-size:20px;font-weight:700;border-radius:12px;}"
                            "QPushButton:checked{background:#7c5cff;border-color:#7c5cff;color:white;}")
            b.clicked.connect(lambda _=False, c=code: self._set_lang(c))
            row.addWidget(b)
        v.addLayout(row)
        if self.import_settings:                       # settings from an export or a backup → skip the tutorial
            v.addSpacing(14)
            imp = QFrame()
            imp.setObjectName("laterNote")
            imp.setStyleSheet("QFrame#laterNote{background:#1d2236;border:1px solid #2f3654;border-radius:8px;}"
                              "QFrame#laterNote QLabel{border:none;background:transparent;color:#c5c9d8;}")
            iv = QVBoxLayout(imp)
            iv.setContentsMargins(12, 10, 12, 10)
            for text, rtl in (("Used RetChat before? Load your exported settings and skip the tutorial.", False),
                              ("\u200fقبلاً از RetChat استفاده کرده‌اید؟ تنظیماتی را که ذخیره کرده‌اید بارگذاری کنید و از آموزش رد شوید.\u200f", True)):
                n = QLabel(text)
                n.setWordWrap(True)
                n.setProperty("noTranslate", True)
                n.setLayoutDirection(Qt.LayoutDirection.RightToLeft if rtl else Qt.LayoutDirection.LeftToRight)
                n.setAlignment(Qt.AlignmentFlag.AlignCenter)
                iv.addWidget(n)
            br = QHBoxLayout()
            br.addStretch()
            ib = QPushButton("📥  Import settings  ·  بارگذاری تنظیمات")
            ib.setProperty("noTranslate", True)
            ib.setCursor(Qt.CursorShape.PointingHandCursor)
            ib.clicked.connect(self._import)
            br.addWidget(ib)
            br.addStretch()
            iv.addLayout(br)
            v.addWidget(imp)

    def _page_look(self, v):
        self._title(v, T("Pick a look for your chat"),
                    T("Click a theme – the preview on the right changes right away. Effect and game themes "
                      "add glow, textures and animations."))
        grid = self.theme_grid(self._pick_theme)
        holder = QWidget()
        holder.setLayout(grid)
        v.addWidget(holder)
        # background opacity: most streamers keep the chat area fully transparent (0 %)
        card = QFrame()
        card.setObjectName("bgCard")
        card.setStyleSheet("QFrame#bgCard{background:#1d1a33;border:2px solid #7c5cff;border-radius:10px;}"
                           "QFrame#bgCard QLabel{background:transparent;border:none;}")
        cv = QVBoxLayout(card)
        cv.setContentsMargins(12, 10, 12, 10)
        cv.setSpacing(6)
        t = QLabel("🎥  " + T("Background – important for streaming"))
        t.setStyleSheet("font-weight:700;font-size:14px;")
        cv.addWidget(t)
        h = QLabel(T("0% = fully transparent: only the messages show over your game or stream. Most streamers "
                     "use 0%. The preview shows a game behind the chat so you can see it."))
        h.setWordWrap(True)
        h.setObjectName("muted")
        cv.addWidget(h)

        def slider(text, key, value):
            row = QHBoxLayout()
            lab = QLabel(T(text))
            lab.setMinimumWidth(120)
            row.addWidget(lab)
            sl = QSlider(Qt.Orientation.Horizontal)
            sl.setRange(0, 100)
            sl.setValue(int(round(value * 100)))
            val = QLabel(f"{sl.value()}%")
            val.setMinimumWidth(38)
            sl.valueChanged.connect(lambda x: (val.setText(f"{x}%"), self._set_style({key: x / 100.0})))
            row.addWidget(sl, 1)
            row.addWidget(val)
            cv.addLayout(row)
            return sl
        self._bg_sl = slider("Background opacity", "bg_alpha", self.style_.bg_alpha)
        self._bub_sl = slider("Message opacity", "bubble_alpha", self.style_.bubble_alpha)
        clear = QPushButton(T("Fully transparent (0%)"))
        clear.setObjectName("primary")
        clear.clicked.connect(lambda: self._bg_sl.setValue(0))
        rr = QHBoxLayout()
        rr.addWidget(clear)
        rr.addStretch()
        cv.addLayout(rr)
        v.addWidget(card)
        r = QHBoxLayout()
        for key, text in (("color_text", "Message colour"), ("color_user", "Name colour")):
            b = QPushButton(T(text))
            b.clicked.connect(lambda _=False, k=key: self._pick_color(k))
            r.addWidget(b)
        r.addStretch()
        v.addLayout(r)
        r = QHBoxLayout()
        r.addWidget(QLabel(T("Text size")))
        sl = QSlider(Qt.Orientation.Horizontal)
        sl.setRange(10, 28)
        sl.setValue(self.style_.font_size)
        val = QLabel(f"{self.style_.font_size}px")
        val.setObjectName("muted")
        sl.valueChanged.connect(lambda x: (val.setText(f"{x}px"), self._set_style({"font_size": x})))
        r.addWidget(sl, 1)
        r.addWidget(val)
        v.addLayout(r)

        def combo(text, key, items, current):
            row = QHBoxLayout()
            lab = QLabel(T(text))
            lab.setMinimumWidth(100)
            row.addWidget(lab)
            box = QComboBox()
            box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            box.setMinimumContentsLength(8)
            for k, t in items:
                box.addItem(T(t), k)
            box.setCurrentIndex(max(0, box.findData(current)))
            box.currentIndexChanged.connect(lambda _: (setattr(self, "_dir_manual", self._dir_manual or key in ("direction", "side")),
                                                       self._set_style({key: box.currentData()})))
            row.addWidget(box, 1)
            v.addLayout(row)
        combo("Layout", "layout", (("bubbles", "Bubbles – name on top, rounded"),
                                   ("compact", "Compact – one line per message")), self.style_.layout)
        combo("New message", "anim_in", (("side", "Slide in from its side"), ("right", "Slide in from the right"),
                                         ("left", "Slide in from the left"), ("fade", "Fade in"),
                                         ("none", "No animation")), self.style_.anim_in)
        combo("Message side", "side", (("left", "Left"), ("right", "Right"),
                                              ("auto", "Automatic (by each message's language)")), self.style_.side)
        combo("Text direction", "direction", (("auto", "Automatic (by each message's language)"),
                                              ("rtl", "Right-to-left (Persian, Arabic)"),
                                              ("ltr", "Left-to-right (English)")), self.style_.direction)
        combo("Fade out after", "fade_after", ((0, "never"), (5, "5 s"), (10, "10 s"), (20, "20 s")),
              int(self.style_.fade_after))
        tip = QLabel(T("New messages keep coming into the preview, so you can see how they slide in and fade out."))
        tip.setWordWrap(True)
        tip.setObjectName("muted")
        v.addWidget(tip)
        self._later(v, T("You can change the look any time in the Appearance tab – it has more options in its "
                         "sections Style, Messages, Rain and Viewers (opacity, fade, special effects for subs and "
                         "VIPs, emoji rain…)."))

    def _page_trigger(self, v):
        tr = self.result["trigger"]
        self._title(v, T("Your first trigger"),
                    T("A trigger makes chat play with you: when chat types a word enough times, RetChat presses a "
                      "key in your game. Watch the preview: every \"gg\" fills the bar."))
        on = QCheckBox(T("Add this trigger"))
        on.setChecked(tr["on"])
        v.addWidget(on)
        form = QWidget()
        f = QVBoxLayout(form)
        f.setContentsMargins(22, 0, 0, 0)
        r = QHBoxLayout()
        r.addWidget(QLabel(T("When chat types")))
        self._word = QLineEdit(tr["word"])
        self._word.setProperty("noTranslate", True)
        self._word.textChanged.connect(lambda s: (tr.update(word=s.strip()), self._fill_progress()))
        r.addWidget(self._word, 1)
        f.addLayout(r)
        r = QHBoxLayout()
        r.addWidget(QLabel(T("this many times")))
        sp = QSpinBox()
        sp.setRange(1, 1000)
        sp.setValue(tr["times"])
        sp.valueChanged.connect(lambda n: (tr.update(times=n), self._fill_progress()))
        r.addWidget(sp)
        r.addStretch()
        f.addLayout(r)
        r = QHBoxLayout()
        r.addWidget(QLabel(T("press this key")))
        self._key = QLineEdit(tr["key"])
        self._key.setProperty("noTranslate", True)
        self._key.textChanged.connect(lambda s: (tr.update(key=s.strip()), self._fill_progress()))
        r.addWidget(self._key, 1)
        rec = QPushButton("⏺  " + T("Record"))
        rec.clicked.connect(self._record)
        r.addWidget(rec)
        f.addLayout(r)
        v.addWidget(form)
        on.toggled.connect(lambda x: (tr.update(on=x), form.setEnabled(x), self._fill_progress()))
        form.setEnabled(tr["on"])
        self._donation_card(v)
        self._later(v, T("You can add more triggers, make groups (one per game) and use other actions – block keys, "
                         "show a picture or video, shut down the PC – any time in the Triggers tab."))

    @staticmethod
    def _donation_card(v):
        """A donation can start a trigger too – but only once the donation site is connected with its key."""
        card = QFrame()
        card.setObjectName("donCard")
        card.setStyleSheet("QFrame#donCard{background:#2a2213;border:2px solid #f5b942;border-radius:10px;}"
                           "QFrame#donCard QLabel{background:transparent;border:none;}")
        cv = QVBoxLayout(card)
        cv.setContentsMargins(12, 10, 12, 10)
        cv.setSpacing(7)
        t = QLabel("💰  " + T("A donation can start a trigger too"))
        t.setStyleSheet("font-weight:700;font-size:14px;")
        t.setWordWrap(True)
        cv.addWidget(t)
        h = QLabel(T("For example: 50,000 Toman blocks your mouse for 10 seconds. RetChat only sees donations after "
                     "you connect your donation site, so set it up once RetChat is open:"))
        h.setWordWrap(True)
        h.setObjectName("muted")
        cv.addWidget(h)
        for n, text in enumerate((
                "Alerts tab ▸ 🔑 Donation sites: paste your API key from Donofa, Reymit or Sibmo and press Connect. Under each site it "
                "says where to find the key.",
                "Triggers tab ▸ \"+ Add trigger\" ▸ choose \"A donation\", then set the amount and what happens.",
                "Alerts tab ▸ 🔔 My alerts ▸ \"+ Add\": give one amount its own video, with the donor's name on it.",
                "Same \"+ Add\": a video for new followers, subs, gifted subs and raids, with their name on it.",
                "Try it with \"Send a fake donation\" in Alerts ▸ Test and order. Nobody has to pay.",
                "Every donation is saved in Alerts ▸ History. Did one go unnoticed? Click Replay there."), 1):
            r = QHBoxLayout()
            r.setSpacing(8)
            num = QLabel(str(n))
            num.setProperty("noTranslate", True)
            num.setFixedSize(22, 22)
            num.setAlignment(Qt.AlignmentFlag.AlignCenter)
            num.setStyleSheet("background:#f5b942;color:#1b1608;border-radius:11px;font-weight:700;font-size:12px;")
            r.addWidget(num, 0, Qt.AlignmentFlag.AlignTop)
            d = QLabel(T(text))
            d.setWordWrap(True)
            r.addWidget(d, 1)
            cv.addLayout(r)
        free = QLabel(T("No key needed for Aparat rubies, Kicks, bits and Super Chats: they come with your channel's "
                        "chat."))
        free.setWordWrap(True)
        free.setObjectName("muted")
        cv.addWidget(free)
        v.addWidget(card)

    def _page_channels(self, v):
        self._title(v, T("Add your channels"),
                    T("Paste the link of your channel on Twitch, Kick, YouTube, Aparat or OneFa. You can add "
                      "several – all their chats show together."))
        r = QHBoxLayout()
        self._link = QLineEdit()
        self._link.setPlaceholderText(T("Paste a channel link…"))
        self._link.setText(getattr(self, "_pending_link", ""))
        self._link.textChanged.connect(lambda t_: setattr(self, "_pending_link", t_))
        self._link.returnPressed.connect(self._add_link)
        r.addWidget(self._link, 1)
        add = QPushButton(T("Add"))
        add.setObjectName("primary")
        add.clicked.connect(lambda: self._add_link())
        r.addWidget(add)
        v.addLayout(r)
        self._link_err = QLabel("")
        self._link_err.setStyleSheet("color:#ff8a8a;font-size:12px;")
        self._link_err.hide()
        v.addWidget(self._link_err)
        ex = QLabel("twitch.tv/name · kick.com/name · youtube.com/@name · aparat.com/name · onefa.ir/name")
        ex.setObjectName("muted")
        ex.setWordWrap(True)
        ex.setProperty("noTranslate", True)
        v.addWidget(ex)
        self._links_box = QVBoxLayout()
        v.addLayout(self._links_box)
        self._show_links()
        # proxy
        card = QFrame()
        card.setObjectName("card")
        cv = QVBoxLayout(card)
        cv.setContentsMargins(12, 10, 12, 10)
        t = QLabel(T("Is a site blocked where you live?"))
        t.setObjectName("h2")
        cv.addWidget(t)
        h = QLabel(T("Use a proxy: set the channel's route to \"Proxy\" (for example your v2ray / xray: SOCKS5 "
                     "127.0.0.1:10808) or \"System proxy\" (the proxy Windows uses)."))
        h.setWordWrap(True)
        h.setObjectName("muted")
        cv.addWidget(h)
        px = self.result["proxy"]
        r = QHBoxLayout()
        ty = QComboBox()
        ty.addItem("SOCKS5", "socks5")
        ty.addItem("HTTP", "http")
        ty.setCurrentIndex(max(0, ty.findData(px["type"])))
        ty.currentIndexChanged.connect(lambda _: px.update(type=ty.currentData()))
        r.addWidget(ty)
        host = QLineEdit(px["host"])
        host.setProperty("noTranslate", True)
        host.textChanged.connect(lambda s: px.update(host=s.strip()))
        r.addWidget(host, 1)
        r.addWidget(QLabel(":"))
        port = QSpinBox()
        port.setRange(1, 65535)
        port.setValue(px["port"])
        port.valueChanged.connect(lambda n: px.update(port=n))
        r.addWidget(port)
        cv.addLayout(r)
        v.addWidget(card)
        self._later(v, T("You can add, remove and change channels and their route any time in the Channels tab."))

    def _page_use(self, v):
        self._title(v, T("How to use RetChat"),
                    T("That's it! Here is where everything is once RetChat opens."))

        def item(icon, title, text):
            card = QFrame()
            card.setObjectName("card")
            cv = QVBoxLayout(card)
            cv.setContentsMargins(12, 9, 12, 9)
            cv.setSpacing(3)
            t = QLabel(f"{icon}  <b>{T(title)}</b>")
            cv.addWidget(t)
            d = QLabel(T(text))
            d.setWordWrap(True)
            d.setObjectName("muted")
            cv.addWidget(d)
            v.addWidget(card)
        item("⧉", "Overlay (on top of your game)",
             "The Overlay button above the chat opens a see-through chat window that stays on top of your game. "
             "Drag it where you want it and resize it from the corner. Press 🔒 to lock it: clicks then go through "
             "to the game. Run the game in borderless or windowed mode.")
        item("📺", "OBS (on your stream)",
             "OBS tab ▸ tick \"Serve chat as a web page\". Then copy a link and add it in "
             "OBS as a Browser source:")
        links = QLabel(
            "<table cellspacing='4'>"
            f"<tr><td><b>{T('Chat + bars')}</b></td><td>{T('the chat with the trigger progress bars')}</td></tr>"
            f"<tr><td><b>{T('Chat only')}</b></td><td>{T('just the chat')}</td></tr>"
            f"<tr><td><b>{T('Bars only')}</b></td><td>{T('just the trigger progress bars')}</td></tr>"
            f"<tr><td><b>{T('Rain + media')}</b></td><td>{T('emoji rain and trigger pictures / videos – use your full canvas size')}</td></tr>"
            f"<tr><td><b>{T('Alerts')}</b></td><td>{T('only the videos for donations, followers, subs and raids – full canvas size too')}</td></tr>"
            f"<tr><td><b>{T('Viewers')}</b></td><td>{T('the live viewer count')}</td></tr>"
            f"<tr><td><b>{T('Game')}</b></td><td>{T('just the chat game')}</td></tr>"
            "</table>")
        links.setWordWrap(True)
        links.setProperty("noTranslate", True)
        links.setStyleSheet("padding:0 6px;color:#c5c9d8;")
        v.addWidget(links)
        ex = QLabel("http://127.0.0.1:8787/  ·  /?bars=0  ·  /?chat=0  ·  /?rain=only  ·  /?donate=only  ·  /?viewers=only  ·  /?game=only")
        ex.setObjectName("muted")
        ex.setWordWrap(True)
        ex.setProperty("noTranslate", True)
        v.addWidget(ex)
        item("👁", "Viewer counters",
             "Appearance ▸ Viewers ▸ \"+ New viewer counter\" puts a floating viewer count anywhere on your "
             "screen – open as many as you like.")
        item("🔑", "Triggers",
             "The Triggers tab: words from chat press keys, block keys, show pictures or videos… Use ▶ to test one. "
             "How bars and the on-screen countdown look: Appearance ▸ Triggers.")
        item("🎮", "Chat games",
             "Games tab: pick a game and press Start – a poll, a raffle, a punishment wheel, a boss fight and more. "
             "Viewers play by typing in chat. The wheel and the boss can really block your mouse or keyboard: press "
             "Esc 5 times to stop that.")
        item("🛡", "For your moderators",
             "Moderators can pin messages and run the games from chat. The button \"What moderators can type\" in the Games tab "
             "explains every command piece by piece, and copies the whole guide so you can send it to them.")
        item("🔔", "Alerts",
             "Your video plays when somebody donates, follows, subscribes, gifts subs or raids: Alerts tab ▸ \"+ Add\". "
             "In OBS all of them need one link: \"Alerts\".")
        item("💰", "Donation triggers",
             "A donation can press a key or block your mouse too. Connect your site first (Alerts ▸ Donation sites), then add a "
             "trigger in the Triggers tab and choose \"A donation\" as what starts it.")
        item("📌", "Pin a message",
             "Right-click a message ▸ \"Pin this message\" keeps it above the chat, in the overlay and in OBS. "
             "Moderators answer a message with !pin 5m. Its look: Appearance ▸ Pin.")
        item("🤖", "Bot messages",
             "Bot messages (Nightbot, StreamElements…) are hidden. If your stream has another bot, right-click one "
             "of its messages ▸ \"Mark as a bot\". The list is in Appearance ▸ Bots.")
        item("💾", "Back up your settings",
             "Appearance ▸ Backup ▸ \"Export settings…\" saves everything to a file you can keep anywhere, with your videos and "
             "themes if you want. RetChat also keeps a copy of the settings every day, so they can come back if they are ever deleted.")
        item("❔", "This tutorial",
             "The ❔ button at the top of the window opens this tutorial again any time.")

    # ── page actions ──────────────────────────────────────────────────────────
    def _set_lang(self, code: str):
        i18n.LANG = code
        self.result["lang"] = code
        if not self._dir_manual:                       # Persian: right side, right-to-left; English: left, left-to-right
            d, side = ("rtl", "right") if code == "fa" else ("ltr", "left")
            self.style_.direction, self.style_.side = d, side
            self.result.setdefault("look", {}).update(direction=d, side=side)
        app = QApplication.instance()
        app.setLayoutDirection(Qt.LayoutDirection.RightToLeft if code == "fa" else Qt.LayoutDirection.LeftToRight)
        import theme                                  # drop-down / number-box arrows sit on the other side in Persian
        app.setStyleSheet(theme.STYLE + theme.checkbox_css())
        self._rebuild()

    def _set_style(self, values: dict):
        for k, val in values.items():
            setattr(self.style_, k, val)
        if "font_size" in values:
            self.result["font_size"] = values["font_size"]
        for k in ("layout", "anim_in", "fade_after", "bg_alpha", "bubble_alpha", "direction", "side"):
            if k in values:
                self.result.setdefault("look", {})[k] = values[k]
        self.view.apply_style()
        self.viewer_bar.set_theme(self.style_)

    def _pick_theme(self, th: dict):
        th = {k: v for k, v in th.items() if k != "bg_alpha"}   # a theme never changes the background opacity
        self.result["theme"] = dict(th)
        self.result["colors"] = {}
        self._set_style(th)
        look = self.result.setdefault("look", {})
        for k in ("bubble_alpha",):                     # a theme sets this: show its value on the slider
            if k in th:
                look[k] = th[k]
        for sl, k in ((getattr(self, "_bg_sl", None), "bg_alpha"), (getattr(self, "_bub_sl", None), "bubble_alpha")):
            if sl is not None:
                sl.blockSignals(True)
                sl.setValue(int(round(getattr(self.style_, k) * 100)))
                sl.blockSignals(False)
                sl.valueChanged.emit(sl.value())

    def _pick_color(self, key: str):
        c = QColorDialog.getColor(QColor(getattr(self.style_, key)), self, T("Choose colour"))
        if c.isValid():
            self.result["colors"][key] = c.name()
            self._set_style({key: c.name()})

    def _record(self):
        from binding_dialog import KeyCaptureDialog
        d = KeyCaptureDialog(self)
        d.captured.connect(self._key.setText)
        d.exec()

    def _add_link(self, text: Optional[str] = None):
        if text is None:
            text = self._link.text().strip()
        t = parse_target(text)
        if not t:
            self._link_err.setText(T("⚠  Not a supported link. Use a Twitch, Kick, YouTube, Aparat or OneFa channel URL."))
            self._link_err.show()
            return
        self._link_err.hide()
        if all(u != t.to_str() for u, _ in self.result["links"]):
            self.result["links"].append((t.to_str(), "direct"))
        self._pending_link = ""
        try:
            self._link.clear()
        except RuntimeError:                           # the channels page is not on screen any more
            pass
        if self.page == 3:
            self._show_links()

    def _show_links(self):
        while self._links_box.count():
            it = self._links_box.takeAt(0)
            if it.widget():
                it.widget().hide()                     # gone at once, not only when Qt deletes it later
                it.widget().deleteLater()
        for i, (url, route) in enumerate(self.result["links"]):
            t = parse_target(url)
            row = QFrame()
            row.setObjectName("row")
            r = QHBoxLayout(row)
            r.setContentsMargins(10, 6, 6, 6)
            ic = QLabel()
            ic.setPixmap(platform_icon(t.platform, 20))
            r.addWidget(ic)
            name = QLabel(f"{t.channel}  ·  {PLATFORM_NAMES.get(t.platform, t.platform)}")
            name.setProperty("noTranslate", True)
            r.addWidget(name, 1)
            rt = QComboBox()
            for k, txt in (("direct", T("Direct")), ("custom", T("Proxy")), ("system", T("System proxy"))):
                rt.addItem(txt, k)
            rt.setCurrentIndex(max(0, rt.findData(route)))
            rt.setToolTip(T("How this channel connects"))
            rt.currentIndexChanged.connect(lambda _, n=i, box=rt: self._set_route(n, box.currentData()))
            r.addWidget(rt)
            x = QPushButton("✕")
            x.setObjectName("ghost")
            x.setToolTip(T("Remove"))
            x.clicked.connect(lambda _=False, n=i: self._remove_link(n))
            r.addWidget(x)
            self._links_box.addWidget(row)

    def _set_route(self, i: int, route: str):
        url, _ = self.result["links"][i]
        self.result["links"][i] = (url, route)

    def _remove_link(self, i: int):
        del self.result["links"][i]
        self._show_links()

    # ── navigation ────────────────────────────────────────────────────────────
    def _go(self, page: int):
        self.page = max(0, min(len(STEPS) - 1, page))
        self._rebuild()

    def _import(self):
        if self.import_settings and self.import_settings(self):
            self.result["imported"] = True
            self._demo.stop()
            self.accept()

    def _skip(self):
        self.result["theme"] = None
        self.result["colors"] = {}
        self.result["font_size"] = None
        self.result["trigger"]["on"] = False
        self.result["links"] = []
        self.result["finished"] = False
        self._demo.stop()
        self.accept()

    def _finish(self):
        pending = getattr(self, "_pending_link", "").strip()
        if pending and parse_target(pending):          # a pasted link that was not added yet
            self._add_link(pending)
        self.result["finished"] = True
        self._demo.stop()
        self.accept()

    def closeEvent(self, e):
        self._demo.stop()
        super().closeEvent(e)

    # ── preview ───────────────────────────────────────────────────────────────
    def _msg(self, i: int, text: Optional[str] = None) -> dict:
        pf, user, color, role, badge, en, fa = SAMPLE[i % len(SAMPLE)]
        txt = text if text is not None else (fa if i % 2 else en)    # half Persian, half English
        return {"source": f"{pf}:demo", "platform": pf, "channel": "demo", "id": f"demo{time.time()}{i}",
                "username": user, "user_key": f"{pf}:{user.lower()}", "color": color,
                "parts": [{"type": "text", "text": txt}], "text": txt,
                "badges": [{"url": None, "icon": badge, "title": badge}] if badge else [],
                "role": [role], "history": False, "reply": None, "avatar": None, "proxy": "", "ts": time.time()}

    def _random_msg(self, text: Optional[str] = None) -> dict:
        """A random chat message: random site, name, colour, 0–2 badges of that site, text in the UI language."""
        pf = random.choice(list(BADGES))
        user = random.choice(NAMES)
        badges = random.sample(BADGES[pf], k=random.choice((0, 0, 1, 1, 2)))
        role = next((ROLE_OF[b] for b in badges if b in ROLE_OF), "regular")
        if text is None:                               # real chats mix both languages
            text = random.choice(TEXTS_FA + TEXTS_EN)
        return {"source": f"{pf}:demo", "platform": pf, "channel": "demo", "id": f"demo{time.time()}{random.random()}",
                "username": user, "user_key": f"{pf}:{user.lower()}", "color": random.choice(COLOURS),
                "parts": [{"type": "text", "text": text}], "text": text,
                "badges": [{"url": None, "icon": b, "title": b} for b in badges],
                "role": [role], "history": False, "reply": None, "avatar": None, "proxy": "", "ts": time.time()}

    def _fill_preview(self):
        for i in range(len(SAMPLE)):
            self.view.add_message(self._msg(i))
        if self.page == 2:
            self.view.add_message(self._donation_msg())
        self._fill_progress()

    def _donation_msg(self) -> dict:
        """A made-up donation, as it shows in the chat once a donation site is connected."""
        m = self._random_msg("")
        m.update(platform="reymit", source="reymit:demo", event="donate", parts=[], badges=[], role=["regular"],
                 ev={"provider": "reymit", "toman": random.choice((20_000, 50_000, 100_000)),
                     "note": T("This is a test donation")})
        return m

    def _tick_viewers(self):
        for pf in self._viewers:
            self._viewers[pf] = max(5, int(self._viewers[pf] * random.uniform(0.97, 1.035)))
        self.viewer_bar.set_data(dict(self._viewers), True, list(self._viewers), T("viewers"))

    def _demo_binding(self) -> Optional[Binding]:
        tr = self.result["trigger"]
        if self.page != 2 or not tr["on"] or not tr["word"]:
            return None
        b = getattr(self, "_demo_b", None)
        if b is None or b.word != tr["word"] or b.threshold != tr["times"] or b.key != tr["key"]:
            acc = min(b.acc, tr["times"] - 1) if b else min(2, tr["times"] - 1)
            b = Binding(word=tr["word"], key=tr["key"] or "?", threshold=tr["times"], match="word",
                        weights={r: 1 for r in ROLES}, color="#7c5cff")
            b.acc = max(0, acc)
            self._demo_b = b
        return b

    def _fill_progress(self):
        b = self._demo_binding()
        self.progress.rebuild([b] if b else [])

    def _demo_step(self):
        """Live preview: random messages keep coming in (with badges and the viewer count moving). On the
        trigger page chat also types the trigger word, the bar fills and glows when it fires."""
        if random.random() < 0.35:
            self._tick_viewers()
        b = self._demo_binding()
        if b is None:
            self.view.add_message(self._random_msg())
            return
        self._sample_i += 1
        i = self._sample_i
        if i % 8 == 0:
            self.view.add_message(self._donation_msg())
            return
        typed = i % 2 == 1
        m = self._random_msg(b.word if typed else None)
        if typed:
            m["_trigger"] = True
            m["_trigger_color"] = b.color
        self.view.add_message(m)
        if typed:
            b.acc += 1
            if b.acc >= b.threshold:
                self.progress.refresh()
                self.progress.celebrate(b)
                b.acc = 0
                QTimer.singleShot(900, lambda: self.progress.refresh())
                return
        self.progress.refresh()
