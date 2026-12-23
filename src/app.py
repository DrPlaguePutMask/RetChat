#!/usr/bin/env python3
"""RetChat 2 – multi-platform live-chat reader that turns chat words into key presses.

Supported:  Twitch · Kick · YouTube · Aparat · OneFa   (no browser needed)

    pip install -r requirements.txt
    python app.py
"""

from __future__ import annotations

import copy
import json
import math
import os
import random
import sys
import time
from collections import deque
from pathlib import Path
import re
import shutil
from typing import Dict, List, Optional

if __name__ == "__main__" and "--input-blocker" in sys.argv:     # the input blocker's helper process: nothing else
    import input_block
    input_block.helper_main(int(sys.argv[sys.argv.index("--input-blocker") + 1]))
    sys.exit(0)

from PyQt6.QtCore import QObject, QPoint, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QIcon, QPixmap
from PyQt6.QtWidgets import (QApplication, QCheckBox, QColorDialog, QComboBox, QFileDialog,
                             QFontComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                             QMainWindow, QMessageBox, QProgressBar, QPushButton, QScrollArea,
                             QSizeGrip, QSlider, QSpinBox, QSplitter, QVBoxLayout,
                             QWidget)

import i18n
import input_sender as isend
import theme
from i18n import T, translate_tree
from binding_dialog import BindingDialog
from bindings import donation_of, BAR_FIELDS, DEFAULT_BOTS, ROLES, Binding, BindingManager, bot_names, is_bot, name_keys, shows_on
from chat_view import FX_ROLES, ChatStyle, ChatView, msg_alpha, RainCount, ScreenRain, _readable, effect_for, rain_symbol, rain_symbols
import special_users
from special_users import special_for
from events import EVENT_KINDS, announce_kind, event_look, from_bot as events_from_bot
import packs
from pin_panel import PinController
import motion
from pack_render import motion as pr_motion, shape as pr_shape
import msg_shape
import game_themes
import glass
import glass_capture
import theme_look
import theme_tex
import bar_look
import game_look
from input_block import make_blocker
from countdown import LOOKS as TIMER_LOOKS, PLACES as TIMER_PLACES, Countdown, for_trigger
import follows
import gift_file
import gifts
import media_names
import settings_backup
from media_view import MediaWindow, gif_length_ms, media_kind
from viewers_view import ViewerBar, ViewerTheme, ViewerWindow
from obs_server import ObsServer
from progress import GlowBar, ProgressStrip
import donation_book
from donation_line import DonationLine, Turn
from donations import NAMES as DONATION_SITES, DonationLog, Donations
from connectors import PLATFORM_NAMES, PLATFORMS, ChatHub, Target, parse_target, proxy_label, resolve_proxy
from images import BADGE_STYLE, ImageCache, _logo_path, all_badge_kinds, badge_icon, platform_icon
from games_ui import GamesController
from main_tabs import MainTabs

APP_NAME = "RetChat"
VERSION = "5.12"
SETTINGS = Path.home() / ".retchat2_settings.json"
# Theme presets (Appearance ▸ Theme): message text, name, message box, name tab, border, chat area
def _theme(text, user, bubble, name_bg, border, bg="#12131a", alpha=0.88, fx="none", font=""):
    return {"color_text": text, "color_user": user, "bubble_bg": bubble, "name_bg": name_bg,
            "border_color": border, "bg": bg, "bubble_alpha": alpha, "theme_fx": fx, "theme_font": font}


FX_LABELS = (("none", "None"), ("glow", "Glow"), ("pulse", "Pulse"), ("rainbow", "Rainbow glow"),
             ("rborder", "Rainbow border"), ("shine", "Shine"))

THEMES = [
    ("Midnight", _theme("#e6e8ef", "#7cc4ff", "#1d2130", "#2a3046", "#3a4158")),
    ("Neon", _theme("#f5f3ff", "#c084fc", "#1e1033", "#3b1d6e", "#7c3aed", "#0d0618")),
    ("Ocean", _theme("#e0f2fe", "#38bdf8", "#0c2236", "#11405f", "#1e6a96", "#06121c")),
    ("Forest", _theme("#ecfdf5", "#4ade80", "#0f241a", "#1a3d2b", "#2f6b4a", "#07130d")),
    ("Sunset", _theme("#fff7ed", "#fb923c", "#2a160c", "#4a2412", "#c2410c", "#140a05")),
    ("Rose", _theme("#fff1f2", "#fb7185", "#2a1018", "#4c1d2b", "#be123c", "#14070b")),
    ("Gold", _theme("#fefce8", "#facc15", "#1f1a0a", "#3d3210", "#a16207", "#0f0c04")),
    ("Light", _theme("#1f2430", "#2563eb", "#f4f6fb", "#dfe6f5", "#c3cbe0", "#e9edf5", 0.95)),
    ("Glass", _theme("#ffffff", "#a5f3fc", "#000000", "#000000", "#8090a0", "#000000", 0.35)),
    ("Pink", _theme("#fdf2f8", "#f472b6", "#2a0f1f", "#4a1838", "#db2777", "#14060f")),
    ("Bubblegum", _theme("#3b1030", "#db2777", "#ffe4f1", "#fbcfe8", "#f472b6", "#fff0f7", 0.95)),
    ("Lavender", _theme("#f5f3ff", "#a78bfa", "#1c1630", "#2e2550", "#7c6bd6", "#0e0b18")),
    ("Crimson", _theme("#fef2f2", "#f87171", "#2a0c0c", "#4a1414", "#b91c1c", "#140505")),
    ("Teal", _theme("#f0fdfa", "#2dd4bf", "#0b2422", "#123d39", "#0f766e", "#051211")),
    ("Aqua", _theme("#ecfeff", "#22d3ee", "#0a1f2a", "#0e3a4a", "#0891b2", "#050f14")),
    ("Lime", _theme("#f7fee7", "#a3e635", "#172109", "#273a10", "#4d7c0f", "#0b1104")),
    ("Mono", _theme("#f4f4f5", "#d4d4d8", "#1c1c1f", "#2e2e33", "#52525b", "#0e0e10")),
    ("Coral", _theme("#fff5f2", "#ff8a65", "#2b130d", "#4a2016", "#e8590c", "#150906")),
]

# themes with a live effect (glow, falling code, lightning…), shown in their own row.
# They also give the chat area a background (85 %) so the falling code / lightning / embers show;
# lower "Background opacity" to keep only the glow on the messages.
FX_THEMES = [
    ("Matrix", _theme("#b6ffb0", "#00ff41", "#010a03", "#031a0a", "#00c832", "#000000", 0.92, "matrix", "Consolas")),
    ("Thunder", _theme("#e8f6ff", "#5ad1ff", "#03070f", "#0a1830", "#2aa7ff", "#000207", 0.92, "thunder")),
    ("Fire", _theme("#fff6e5", "#ffc233", "#140703", "#331004", "#ff6a00", "#060100", 0.92, "fire")),
    ("Lava", _theme("#ffece6", "#ff6b4a", "#160403", "#360b06", "#e0220b", "#070101", 0.92, "fire")),
    ("Cyberpunk", _theme("#f2f0ff", "#fcee0a", "#12081d", "#2a0d3d", "#ff2a6d", "#07020c", 0.92, "neon")),
    ("Aurora", _theme("#eafff8", "#7cffcb", "#060f18", "#0d2030", "#3ad6b0", "#03070b", 0.92, "aurora")),
    ("Synthwave", _theme("#ffe9fb", "#36f9f6", "#190a2c", "#2d1150", "#ff7edb", "#0d0518", 0.92, "neon")),
    ("Toxic", _theme("#efffe0", "#b6ff00", "#061003", "#102208", "#7fff00", "#020500", 0.92, "neon")),
    # iOS-style glass that bends what is behind the chat (glass.py); "Message box opacity" = how milky it is
    ("Liquid Glass", _theme("#ffffff", "#a5e1ff", "#ffffff", "#ffffff", "#ffffff", "#0b0f18", 0.04)),
    ("Liquid Glass frosted", _theme("#ffffff", "#a5e1ff", "#ffffff", "#ffffff", "#ffffff", "#0b0f18", 0.14)),
]
for _n, _t in FX_THEMES:
    if _t["theme_fx"] in ("matrix", "thunder", "fire"):
        _t["bg_alpha"] = 0.85

# game-flavoured themes: textures, a game background and a big effect of their own (all drawn by
# RetChat itself – no logos or artwork of the games)
GAME_THEMES = [
    ("Football", _theme("#f1fff3", "#ffffff", "#0b2914", "#2f8f3a", "#f4fff6", "#0a2412", 0.9, "football")),
    ("Valorant style", _theme("#ece8e1", "#ff4655", "#0f1923", "#1b2733", "#ff4655", "#0b121a", 0.92, "valorant")),
    ("Counter-Strike style", _theme("#e8e2d0", "#f5a623", "#1c1f1a", "#3a3f2e", "#c98a2b", "#13140f", 0.92, "cs")),
    ("Fortnite style", _theme("#ffffff", "#ffe23d", "#1a1450", "#2d6cf0", "#b44dff", "#110a2e", 0.92, "fortnite")),
    ("PUBG style", _theme("#efe6cf", "#e8b84a", "#262a1c", "#6b4f2a", "#a89a6a", "#181a12", 0.92, "pubg")),
    ("Dota 2 style", _theme("#ece3d0", "#e8b25a", "#1a1412", "#5a1a14", "#b8863b", "#0e0b0a", 0.92, "dota")),
    ("GTA 6 style", _theme("#fff4f0", "#ff5fa2", "#1b1030", "#251243", "#ff5fa2", "#120a24", 0.92, "gta")),
]
GAME_THEMES += list(getattr(game_themes, "EXTRA_GAME_THEMES", []))     # e.g. Minecraft style
for _n, _t in GAME_THEMES:
    _t["bg_alpha"] = 0.8
# streamer themes (R3sTivE, hamid_scorpion): built like the game themes, icons are the streamers' avatars
STREAMER_THEMES = list(getattr(game_themes.sth, "STREAMER_THEMES", []))
# the simple colour themes stay exactly as they were (plain look, top row); their styled versions – own motion,
# shape, event card and icon from theme_look.py – get a row of their own
STYLED_THEMES = [(_n, dict(_t, theme_key=_n)) for _n, _t in THEMES]
for _n, _t in THEMES:
    _t["theme_key"] = ""
for _n, _t in FX_THEMES:                   # the theme's name → its own motion, shape and event card (theme_look.py)
    _t["theme_key"] = _n
for _n, _t in GAME_THEMES + STREAMER_THEMES:
    _t.setdefault("theme_key", "")


# which downloaded themes the user has not looked at yet ({pack id: version seen}; None = don't mark anything)
NEW_PACKS = {"seen": None, "on_seen": None}
EXAMPLE_PACKS = ("sausage_party", "ocean_jelly", "demo_robot")      # shipped since 4.5 – never "new"


def pack_is_new(th: dict) -> bool:
    seen = NEW_PACKS["seen"]
    pk = packs.pack_of_fx(th.get("theme_fx", "")) if seen is not None else None
    return bool(pk) and seen.get(pk["id"]) != pk["version"]


def _pack_button(b: QPushButton, th: dict, on_pick):
    """A downloaded theme's button: a small red dot while it is new; clicking it counts as seen."""
    new = pack_is_new(th)
    if new:
        dot = QLabel(b)
        dot.setFixedSize(10, 10)
        dot.move(b.width() - 10, 0)
        dot.setStyleSheet("background:#ff3b5c;border:2px solid #12131a;border-radius:5px")
        dot.setToolTip(T("New"))
        b.setToolTip(b.toolTip() + " · " + T("New"))

    def pick(_=False, t=th):
        if pack_is_new(t):
            pk = packs.pack_of_fx(t["theme_fx"])
            NEW_PACKS["seen"][pk["id"]] = pk["version"]
            if NEW_PACKS["on_seen"]:
                QTimer.singleShot(0, NEW_PACKS["on_seen"])
        on_pick(t)
    b.clicked.connect(pick)
    return new


def _row_label(text: str, n_new: int) -> QLabel:
    lb = label(T(text), muted=True)
    lb.setProperty("noTranslate", True)
    if n_new:
        lb.setText(f"{T(text)}  <span style='color:#ff3b5c;font-weight:700'>· "
                   f"{T('{n} new').format(n=n_new)}</span>")
    return lb


def theme_grid(on_pick, cols: int = 6):
    """The theme buttons (colour, effect and game themes) as a grid; on_pick(theme dict) is called
    on a click.  Used in Appearance and in the welcome tutorial."""
    from PyQt6.QtWidgets import QGridLayout
    grid = QGridLayout()
    grid.setSpacing(6)
    for n_, (name_, th) in enumerate(THEMES):                # simple colour themes: the classic two-colour buttons
        b = QPushButton()
        b.setFixedSize(28, 28)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setToolTip(name_)
        b.setStyleSheet(
            "QPushButton{border:2px solid %s;border-radius:14px;background:qlineargradient("
            "x1:0,y1:0,x2:1,y2:1,stop:0 %s,stop:0.5 %s,stop:0.51 %s,stop:1 %s);}"
            "QPushButton:hover{border-color:white;}"
            % (th["border_color"], th["bubble_bg"], th["bubble_bg"], th["color_user"], th["color_user"]))
        b.clicked.connect(lambda _, t=th: on_pick(t))
        grid.addWidget(b, n_ // cols, n_ % cols)
    srows_ = (len(THEMES) + cols - 1) // cols
    grid.addWidget(label("Styled colour themes", muted=True), srows_, 0, 1, cols)
    for n_, (name_, th) in enumerate(STYLED_THEMES):         # the same colours with their own motion, shape and card
        b = QPushButton()
        b.setFixedSize(28, 28)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setToolTip(name_ + " ✦")
        b.setProperty("noTranslate", True)
        pm_ = game_themes.theme_icon(name_, th) if hasattr(game_themes, "theme_icon") else None
        if pm_:                                  # a small message card in the theme's colours and shape
            b.setIcon(QIcon(pm_))
            b.setIconSize(QSize(24, 24))
            b.setStyleSheet("QPushButton{border:2px solid %s;border-radius:14px;background:%s;padding:0;}"
                            "QPushButton:hover{border-color:white;}" % (th["border_color"], th["bg"]))
        else:
            b.setStyleSheet(
                "QPushButton{border:2px solid %s;border-radius:14px;background:qlineargradient("
                "x1:0,y1:0,x2:1,y2:1,stop:0 %s,stop:0.5 %s,stop:0.51 %s,stop:1 %s);}"
                "QPushButton:hover{border-color:white;}"
                % (th["border_color"], th["bubble_bg"], th["bubble_bg"], th["color_user"], th["color_user"]))
        b.clicked.connect(lambda _, t=th: on_pick(t))
        grid.addWidget(b, srows_ + 1 + n_ // cols, n_ % cols)
    rows_ = srows_ + 1 + (len(STYLED_THEMES) + cols - 1) // cols
    grid.addWidget(label("Effect themes", muted=True), rows_, 0, 1, cols)
    icons_ = {"matrix": "01", "thunder": "⚡", "fire": "🔥", "neon": "✦", "aurora": "≈"}
    theme_icon = getattr(game_themes, "theme_icon", None)
    for n_, (name_, th) in enumerate(FX_THEMES):
        pm_ = theme_icon(name_, th) if theme_icon else None
        b = QPushButton("" if pm_ else icons_.get(th["theme_fx"], ""))
        if pm_:
            b.setIcon(QIcon(pm_))
            b.setIconSize(QSize(24, 24))
        b.setFixedSize(28, 28)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setToolTip(name_)
        b.setProperty("noTranslate", True)
        b.setStyleSheet(
            "QPushButton{border:2px solid %s;border-radius:14px;background:%s;color:%s;font-size:11px;"
            "font-weight:700;padding:0;}QPushButton:hover{border-color:white;}"
            % (th["color_user"], th["bg"], th["color_user"]))
        b.clicked.connect(lambda _, t=th: on_pick(t))
        grid.addWidget(b, rows_ + 1 + n_ // cols, n_ % cols)
    grow_ = rows_ + 1 + (len(FX_THEMES) + cols - 1) // cols
    gpacks = packs.theme_list(i18n.LANG, "game")        # packs that belong with the game themes ("category": "game")
    grid.addWidget(_row_label("Game themes", sum(pack_is_new(t) for _n, t in gpacks)), grow_, 0, 1, cols)
    for n_, (name_, th) in enumerate(GAME_THEMES):
        b = QPushButton()
        b.setFixedSize(28, 28)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setToolTip(name_)
        b.setIcon(QIcon(game_themes.button_icon(th["theme_fx"], th)))
        b.setIconSize(QSize(24, 24))
        b.setStyleSheet("QPushButton{border:2px solid %s;border-radius:14px;background:%s;padding:0;}"
                        "QPushButton:hover{border-color:white;}" % (th["border_color"], th["bg"]))
        b.clicked.connect(lambda _, t=th: on_pick(t))
        grid.addWidget(b, grow_ + 1 + n_ // cols, n_ % cols)
    for n_, (name_, th) in enumerate(gpacks):
        b = QPushButton()
        b.setFixedSize(28, 28)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setToolTip(name_)
        b.setProperty("noTranslate", True)
        b.setIcon(QIcon(game_themes.button_icon(th["theme_fx"], th)))
        b.setIconSize(QSize(24, 24))
        b.setStyleSheet("QPushButton{border:2px solid %s;border-radius:14px;background:%s;padding:0;}"
                        "QPushButton:hover{border-color:white;}" % (th["border_color"], th["bg"]))
        _pack_button(b, th, on_pick)
        k_ = len(GAME_THEMES) + n_
        grid.addWidget(b, grow_ + 1 + k_ // cols, k_ % cols)
    srow_ = grow_ + 1 + (len(GAME_THEMES) + len(gpacks) + cols - 1) // cols
    # built-in streamer themes, R3sTivE's in its pack version (packs.REPLACED)
    streamers = [(n_, packs.replacement(t_["theme_fx"]) or t_) for n_, t_ in STREAMER_THEMES]
    own_ = {t_["theme_fx"] for _n, t_ in streamers}
    spacks = [(n_, t_) for n_, t_ in packs.theme_list(i18n.LANG, "streamer")     # those that come as packs ("category": "streamer")
              if t_["theme_fx"] not in own_]
    if STREAMER_THEMES or spacks:
        grid.addWidget(_row_label("Streamer themes", sum(pack_is_new(t) for _n, t in streamers + spacks)), srow_, 0, 1, cols)
    for n_, (name_, th) in enumerate(streamers):
        b = QPushButton()
        b.setFixedSize(28, 28)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setToolTip(name_)
        b.setProperty("noTranslate", True)
        b.setIcon(QIcon(game_themes.button_icon(th["theme_fx"], th)))
        b.setIconSize(QSize(24, 24))
        b.setStyleSheet("QPushButton{border:2px solid %s;border-radius:14px;background:%s;padding:0;}"
                        "QPushButton:hover{border-color:white;}" % (th["border_color"], th["bg"]))
        _pack_button(b, th, on_pick)
        grid.addWidget(b, srow_ + 1 + n_ // cols, n_ % cols)
    for n_, (name_, th) in enumerate(spacks):
        b = QPushButton()
        b.setFixedSize(28, 28)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setToolTip(name_)
        b.setProperty("noTranslate", True)
        b.setIcon(QIcon(game_themes.button_icon(th["theme_fx"], th)))
        b.setIconSize(QSize(24, 24))
        b.setStyleSheet("QPushButton{border:2px solid %s;border-radius:14px;background:%s;padding:0;}"
                        "QPushButton:hover{border-color:white;}" % (th["border_color"], th["bg"]))
        _pack_button(b, th, on_pick)
        k_ = len(STREAMER_THEMES) + n_
        grid.addWidget(b, srow_ + 1 + k_ // cols, k_ % cols)
    n_str = len(STREAMER_THEMES) + len(spacks)
    prow_ = srow_ + (1 + (n_str + cols - 1) // cols if n_str else 0)
    pthemes = packs.theme_list(i18n.LANG, "downloaded")  # themes from downloaded packs (packs.py)
    if pthemes:
        grid.addWidget(_row_label("Downloaded themes", sum(pack_is_new(t) for _n, t in pthemes)), prow_, 0, 1, cols)
    for n_, (name_, th) in enumerate(pthemes):
        b = QPushButton()
        b.setFixedSize(28, 28)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setToolTip(name_)
        b.setProperty("noTranslate", True)
        b.setIcon(QIcon(game_themes.button_icon(th["theme_fx"], th)))
        b.setIconSize(QSize(24, 24))
        b.setStyleSheet("QPushButton{border:2px solid %s;border-radius:14px;background:%s;padding:0;}"
                        "QPushButton:hover{border-color:white;}" % (th["border_color"], th["bg"]))
        _pack_button(b, th, on_pick)
        grid.addWidget(b, prow_ + 1 + n_ // cols, n_ % cols)
    return grid

FA_EN_RESTART = {"fa": "برای تغییر زبان به فارسی، RetChat دوباره اجرا شود؟",
                 "en": "Restart RetChat to switch the language to English?"}
OLD_SETTINGS = Path.home() / ".ret_chat_settings.json"


def resource(rel: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


# A test version (built with RETCHAT_TEST_BUILD=1, or started with RETCHAT_TEST=1) shows the donation log.
TEST_BUILD = bool(os.environ.get("RETCHAT_TEST")) or os.path.exists(resource("test_build.txt"))


def app_logo() -> str:
    """The app icon: the new logo/app.png (or app.ico), else the old logo/app.jpg; '' when none."""
    for rel in ("logo/app.png", "logo/app.ico", "logo/app.jpg"):
        if os.path.exists(resource(rel)):
            return resource(rel)
    return ""


def lan_ips() -> List[str]:
    """This PC's IPv4 addresses on local networks, best guess first.

    The UDP "connect" sends no packet; it only asks Windows which adapter it
    would use for the internet, which is normally the one the OBS PC shares.
    """
    import ipaddress
    import socket
    found: List[str] = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        found.append(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            found.append(info[4][0])
    except OSError:
        pass
    out: List[str] = []
    for ip in found:
        try:
            a = ipaddress.ip_address(ip)
        except ValueError:
            continue
        if a.is_loopback or a.is_link_local or ip in out:
            continue
        out.append(ip)
    # Home/office routers almost always use 192.168.x.x; VPN, Docker and WSL adapters
    # usually take 172.16-31.x or 10.x and may even carry the internet route – so rank by
    # range first, and use "carries the internet route" only as a tie-breaker.
    default = found[0] if found else ""

    def rank(ip: str):
        cls = 0 if ip.startswith("192.168.") else 1 if ip.startswith("10.") else 2
        return (cls, 0 if ip == default else 1)
    out.sort(key=rank)
    return out or ["127.0.0.1"]


# Liquid Glass on the OBS page: how the link to OBS is doing (obs_link.ObsLink) → (sentence, all good?)
GLASS_STATUS = {
    "off": ("Off – the messages keep a plain glass edge.", False),
    "noobs": ("Waiting for OBS… open OBS on this PC (version 28 or newer).", False),
    "disabled": ("One step in OBS: Tools ▸ WebSocket Server Settings ▸ tick “Enable WebSocket server” ▸ OK. "
                 "Until then the messages keep a plain glass edge.", False),
    "auth": ("OBS did not accept the connection – restart OBS and try again.", False),
    "nochat": ("Connected to OBS – the RetChat browser source is not in the scene that is live now.", False),
    "nosource": ("Connected to OBS – no game or video source found under the chat. Pick one above.", False),
    "ok": ("✓ Showing “{name}” through the glass.", True),
}


class Bridge(QObject):
    """Moves callbacks from background threads onto the GUI thread."""
    message = pyqtSignal(dict)
    status = pyqtSignal(str, str, str)
    key_result = pyqtSignal(str, bool, str)
    proxy_result = pyqtSignal(bool, str)
    obs_result = pyqtSignal(bool, str)
    glass_status = pyqtSignal(str, str, list)   # Liquid Glass: link to OBS (code, source name, names)
    block_state = pyqtSignal(str)
    update_found = pyqtSignal(object, bool)     # release info (or None), manual check?
    update_failed = pyqtSignal(str, bool)       # error text, during download?
    update_progress = pyqtSignal(int, int)
    update_ready = pyqtSignal(str)              # path of the downloaded exe
    update_latest = pyqtSignal(object)          # the newest release, fetched again right before downloading
    packs_found = pyqtSignal(object, bool, str)  # new / updated packs on GitHub, manual check?, error
    packs_done = pyqtSignal(object, str)         # names of installed packs, error
    packs_progress = pyqtSignal(str)
    donation_status = pyqtSignal(str, str, str, object)   # site, state, text, what goes into the text


# ══════════════════════════════════════════════════════════════════════════════
# Small widgets
# ══════════════════════════════════════════════════════════════════════════════

def label(text="", obj=None, muted=False) -> QLabel:
    l = QLabel(text)
    if obj:
        l.setObjectName(obj)
    if muted:
        l.setProperty("muted", True)
    return l


# ── settings backup / export ─────────────────────────────────────────────────
# What an export can hold, and which settings belong to each part: settings_backup.PARTS
BACKUP_KEEP = 7                                   # daily backup copies to keep


def _local_dir() -> Path:
    """%LOCALAPPDATA%\\RetChat – not one of the folders Windows Defender's "Controlled folder access" protects."""
    return Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")) / "RetChat"


BACKUP_POINTER = "backup_folder.txt"            # remembers a backup folder the user picked (outside the settings)


def default_backup_dir() -> Path:
    if os.environ.get("RETCHAT_BACKUP_DIR"):
        return Path(os.environ["RETCHAT_BACKUP_DIR"])
    return _local_dir() / "Backups"


def backup_dir() -> Path:
    """Where the daily copies go: the folder the user picked, else %LOCALAPPDATA%\\RetChat\\Backups."""
    try:
        picked = (_local_dir() / BACKUP_POINTER).read_text(encoding="utf-8").strip()
        if picked and not os.environ.get("RETCHAT_BACKUP_DIR"):
            return Path(picked)
    except Exception:
        pass
    return default_backup_dir()


def set_backup_dir(folder: Optional[str]):
    p = _local_dir() / BACKUP_POINTER
    if folder:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(str(folder), encoding="utf-8")
    else:
        p.unlink(missing_ok=True)


def _legacy_backup_dir() -> Optional[Path]:
    """4.3 test builds kept copies in Documents\\RetChat (read only now: Defender may block writing there)."""
    try:
        from PyQt6.QtCore import QStandardPaths
        docs = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
        return Path(docs) / "RetChat" if docs else None
    except Exception:
        return None


def backups() -> List[Path]:
    """Backup copies from every place RetChat may have put them, newest first."""
    found = {}
    dirs = [backup_dir(), default_backup_dir()]
    if not os.environ.get("RETCHAT_BACKUP_DIR"):
        dirs.append(_legacy_backup_dir())
    for d in dirs:
        try:
            for f in d.glob("RetChat-settings-*.json"):
                found.setdefault(f.name, f) if d != backup_dir() else found.__setitem__(f.name, f)
        except Exception:
            pass
    return [found[k] for k in sorted(found, reverse=True)]


def downloads_dir() -> Path:
    d = Path.home() / "Downloads"
    return d if d.is_dir() else Path.home()


def blocked_text(e: Exception) -> str:
    """A clear message for a save that Windows refused (often Defender's Controlled folder access)."""
    if isinstance(e, PermissionError):
        return T("Windows didn't let RetChat save there. This is usually Windows Security's \"Controlled folder "
                 "access\" protecting folders like Documents and Desktop. Pick another folder (for example "
                 "Downloads), or allow RetChat in Windows Security ▸ Virus & threat protection ▸ Ransomware "
                 "protection ▸ Allow an app through Controlled folder access.")
    return T("Could not save the file ({e}).").format(e=e)


def bring_files(path, data: dict, picked: List[str]) -> int:
    """The videos, pictures and themes of a .retbackup → how many videos and pictures are missing here."""
    if "files" not in picked or not data.get("files"):
        return sum(not os.path.isfile(str(d["media_path"])) for d in settings_backup._holders(settings_backup.pick(data, picked)))
    if not settings_backup.room_for(path):
        raise OSError(T("not enough free space on the disk"))
    import pack_hub
    lost = settings_backup.take_media(path, data)
    settings_backup.take_packs(path, lambda folder: pack_hub.install_from(folder, VERSION))
    return lost


def extra_files() -> Dict[str, Path]:
    """What is kept in files of its own and belongs into a backup too."""
    return {"x_points": Path.home() / ".retchat2_points.json", "x_followers": SETTINGS.with_name(".retchat2_followers.json")}


def split_names(text) -> List[str]:
    """'A, B  C' or ['A', 'B'] → ['A', 'B', 'C'] (keeps the spelling, drops repeats)."""
    items = text if isinstance(text, (list, tuple)) else re.split(r"[,\s]+", text or "")
    out, seen = [], set()
    for n in items:
        n = str(n).strip()                  # keep a leading "@": on Kick it is part of names like "@Restream"
        if n and n.lower() not in seen:
            seen.add(n.lower())
            out.append(n)
    return out


class NameList(QWidget):
    """Names with a ✕ on each row and an Add box (bot names, not-bots)."""
    changed = pyqtSignal()

    def __init__(self, placeholder: str, empty_text: str, min_h: int = 170):
        super().__init__()
        self._names: List[str] = []
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        r = QHBoxLayout()
        self.edit = QLineEdit()
        self.edit.setPlaceholderText(T(placeholder))
        self.edit.setProperty("noTranslate", True)
        self.edit.returnPressed.connect(self._add_typed)
        r.addWidget(self.edit, 1)
        r.addWidget(button("+  Add", self._add_typed, "primary"))
        v.addLayout(r)
        self.listw = QListWidget()
        self.listw.setMinimumHeight(min_h)
        self.listw.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self.listw.setStyleSheet("QListWidget{background:#151821;border:1px solid #2a3042;border-radius:8px;"
                                 "padding:3px;} QListWidget::item{border-bottom:1px solid #1f2433;}")
        v.addWidget(self.listw)
        self.empty = label(empty_text, muted=True)
        self.empty.setWordWrap(True)
        v.addWidget(self.empty)

    def names(self) -> List[str]:
        return list(self._names)

    def lower(self) -> set:
        return {n.lower() for n in self._names}

    def set_names(self, names, emit=False):
        self._names = split_names(names)
        self._rebuild()
        if emit:
            self.changed.emit()

    def add(self, name: str) -> bool:
        new = [n for n in split_names(name) if n.lower() not in self.lower()]
        if not new:
            return False
        self._names.extend(new)
        self._rebuild()
        self.changed.emit()
        return True

    def remove(self, name: str):
        low = name.lower()
        if low in self.lower():
            self._names = [n for n in self._names if n.lower() != low]
            self._rebuild()
            self.changed.emit()

    def _add_typed(self):
        if self.edit.text().strip():
            self.add(self.edit.text())
            self.edit.clear()

    def _rebuild(self):
        self.listw.clear()
        for n in sorted(self._names, key=str.lower):
            it = QListWidgetItem()
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(8, 2, 4, 2)
            nm = QLabel(n)
            nm.setProperty("noTranslate", True)
            h.addWidget(nm, 1)
            x = QPushButton("✕")
            x.setObjectName("ghost")
            x.setFixedSize(26, 22)
            x.setToolTip(T("Remove"))
            x.setProperty("noTranslate", True)
            x.clicked.connect(lambda _, n_=n: self.remove(n_))
            h.addWidget(x)
            it.setSizeHint(QSize(10, 30))
            self.listw.addItem(it)
            self.listw.setItemWidget(it, row)
        self.listw.setVisible(bool(self._names))
        self.empty.setVisible(not self._names)


class AutoHideLabel(QLabel):
    """A label that hides itself while it has no text (no empty gap)."""

    def setText(self, text):
        super().setText(text)
        self.setVisible(bool(text))


class ElideLabel(QLabel):
    """A one-line label that ends in "…" when there is no room, instead of pushing its neighbours out of view."""

    def __init__(self, text="", obj=None, least: int = 44):
        super().__init__()
        self._full, self._least = "", least
        if obj:
            self.setObjectName(obj)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setText(text)

    def setText(self, text: str):
        self._full = text
        super().setText(text)
        self.updateGeometry()
        self._fit()

    def fullText(self) -> str:
        return self._full

    def _room(self) -> int:                              # what the style sheet's padding and border take
        return max(0, super().sizeHint().width() - self.fontMetrics().horizontalAdvance(super().text())) + 1

    def _fit(self):
        super().setText(self.fontMetrics().elidedText(self._full, Qt.TextElideMode.ElideRight,
                                                      max(10, self.width() - self._room())))

    def sizeHint(self) -> QSize:
        s = super().sizeHint()
        return QSize(self.fontMetrics().horizontalAdvance(self._full) + self._room() + 2, s.height())

    def minimumSizeHint(self) -> QSize:
        s = self.sizeHint()
        return QSize(min(self._least, s.width()), s.height())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit()


def move_buttons(on_move, up: bool, down: bool) -> QWidget:
    """Small ▲ ▼ on top of each other: *on_move*(-1 / +1)."""
    from PyQt6.QtWidgets import QToolButton
    w = QWidget()
    v = QVBoxLayout(w)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(1)
    for text, step, on, tip in (("▲", -1, up, "Move up (its bar moves up too)"),
                                ("▼", 1, down, "Move down (its bar moves down too)")):
        b = QToolButton()
        b.setText(text)
        b.setProperty("noTranslate", True)
        b.setToolTip(T(tip))
        b.setEnabled(on)
        b.setFixedSize(20, 17)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setStyleSheet("QToolButton{color:#aab0c4;font-size:9px;border:none;border-radius:4px;background:#232838}"
                        "QToolButton:hover{background:#7c5cff;color:white}"
                        "QToolButton:disabled{color:#3a4158;background:transparent}")
        b.clicked.connect(lambda _=False, s=step: on_move(s))
        v.addWidget(b)
    return w


ACTION_COLORS = {"test": "#4ade80", "edit": "#7cc4ff", "delete": "#ff6b7a", "add": "#c4b5fd"}


def action_icon(kind: str, size: int = 18) -> QIcon:
    """Clear little drawn icons: ▶ test, a pencil (edit), a trash can (delete), + (add)."""
    from PyQt6.QtCore import QPointF, QRectF
    from PyQt6.QtGui import QPainter, QPainterPath, QPen, QPolygonF
    dpr = 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    c = QColor(ACTION_COLORS.get(kind, "#c5c9d8"))
    s_ = float(size)
    if kind == "test":                                   # play triangle
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c)
        p.drawPolygon(QPolygonF([QPointF(s_ * 0.28, s_ * 0.18), QPointF(s_ * 0.82, s_ * 0.5), QPointF(s_ * 0.28, s_ * 0.82)]))
    elif kind == "edit":                                 # pencil, tip at the bottom left
        p.save()
        p.translate(s_ / 2, s_ / 2)
        p.rotate(45)
        body = QRectF(-s_ * 0.13, -s_ * 0.42, s_ * 0.26, s_ * 0.58)
        p.setPen(QPen(c, 1.4))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(body)
        p.drawLine(QPointF(-s_ * 0.13, -s_ * 0.28), QPointF(s_ * 0.13, -s_ * 0.28))
        tip = QPainterPath()
        tip.moveTo(-s_ * 0.13, s_ * 0.16)
        tip.lineTo(0, s_ * 0.42)
        tip.lineTo(s_ * 0.13, s_ * 0.16)
        p.setBrush(c)
        p.drawPath(tip)
        p.restore()
    elif kind == "delete":                               # trash can: lid, handle, can with lines
        pen = QPen(c, 1.5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(s_ * 0.16, s_ * 0.26), QPointF(s_ * 0.84, s_ * 0.26))
        p.drawLine(QPointF(s_ * 0.4, s_ * 0.13), QPointF(s_ * 0.6, s_ * 0.13))
        p.drawLine(QPointF(s_ * 0.4, s_ * 0.13), QPointF(s_ * 0.4, s_ * 0.26))
        p.drawLine(QPointF(s_ * 0.6, s_ * 0.13), QPointF(s_ * 0.6, s_ * 0.26))
        can = QPainterPath()
        can.moveTo(s_ * 0.24, s_ * 0.3)
        can.lineTo(s_ * 0.3, s_ * 0.88)
        can.lineTo(s_ * 0.7, s_ * 0.88)
        can.lineTo(s_ * 0.76, s_ * 0.3)
        p.drawPath(can)
        for x_ in (0.41, 0.5, 0.59):
            p.drawLine(QPointF(s_ * x_, s_ * 0.42), QPointF(s_ * x_, s_ * 0.76))
    else:                                                # +
        pen = QPen(c, 2.0)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawLine(QPointF(s_ * 0.5, s_ * 0.2), QPointF(s_ * 0.5, s_ * 0.8))
        p.drawLine(QPointF(s_ * 0.2, s_ * 0.5), QPointF(s_ * 0.8, s_ * 0.5))
    p.end()
    return QIcon(pm)


def action_button(kind: str, text: str, cb, tip: str = ""):
    """An icon with a one-word caption under it (trigger rows: Test / Edit / Delete)."""
    from PyQt6.QtWidgets import QToolButton
    b = QToolButton()
    b.setIcon(action_icon(kind))
    b.setIconSize(QSize(18, 18))
    b.setText(T(text))
    b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
    b.setAutoRaise(True)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setMinimumWidth(44)
    b.setToolTip(T(tip) if tip else "")
    b.setProperty("noTranslate", True)
    col = ACTION_COLORS.get(kind, "#c5c9d8")
    b.setStyleSheet("QToolButton{color:#aab0c4;font-size:10px;border:none;border-radius:6px;padding:2px 4px;"
                    "background:transparent}QToolButton:hover{background:#232838;color:%s}" % col)
    if cb:
        b.clicked.connect(cb)
    return b


def section_card(title: str, icon: str = ""):
    """A framed group with a title row – keeps the parts of a long settings page clearly apart.
    → (frame, body layout, title row layout)."""
    fr = QFrame()
    fr.setObjectName("secCard")
    fr.setStyleSheet("QFrame#secCard{background:#151926;border:1px solid #2a3042;border-radius:10px}"
                     "QFrame#secCard QLabel{background:transparent;border:none}")
    v = QVBoxLayout(fr)
    v.setContentsMargins(8, 8, 8, 9)
    v.setSpacing(7)
    head = QHBoxLayout()
    t = QLabel((icon + " " if icon else "") + T(title))
    t.setProperty("noTranslate", True)
    t.setStyleSheet("font-weight:700;font-size:13px;color:#e6e8ef")
    head.addWidget(t)
    head.addStretch()
    v.addLayout(head)
    return fr, v, head


def button(text, cb=None, obj=None, tip=None) -> QPushButton:
    b = QPushButton(text)
    if obj:
        b.setObjectName(obj)
    if tip:
        b.setToolTip(tip)
    if cb:
        b.clicked.connect(cb)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


ROUTES = (("direct", "Direct"), ("custom", "Proxy"), ("system", "System proxy"))


def route_combo(tip: str = "") -> QComboBox:
    cb = QComboBox()
    cb.setObjectName("small")
    for key, text in ROUTES:
        cb.addItem(text, key)
    if tip:
        cb.setToolTip(tip)
    return cb


class ChannelRow(QFrame):
    def __init__(self, target: Target, on_toggle, on_remove, on_route=None, route: str = "direct"):
        super().__init__()
        self.setObjectName("row")
        self.target = target
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 8, 8, 8)
        lay.setSpacing(10)
        ic = QLabel()
        ic.setPixmap(platform_icon(target.platform, 26))
        lay.addWidget(ic)
        col = QVBoxLayout()
        col.setSpacing(1)
        name = label(target.channel, "h2")
        name.setProperty("noTranslate", True)
        col.addWidget(name)
        self.status = label(f"{PLATFORM_NAMES[target.platform]} · not connected", muted=True)
        from PyQt6.QtWidgets import QSizePolicy
        for w in (name, self.status):
            w.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            w.setMinimumWidth(40)
        col.addWidget(self.status)
        rr = QHBoxLayout()
        rr.setContentsMargins(0, 3, 0, 0)
        rr.setSpacing(6)
        rr.addWidget(label("Route", muted=True))
        self.route = route_combo("How this channel connects:\n"
                                 "Direct – no proxy\n"
                                 "Proxy – the proxy server set above (e.g. v2ray 127.0.0.1:10808)\n"
                                 "System proxy – Windows proxy settings")
        self.route.setCurrentIndex(max(0, self.route.findData(route)))
        if on_route:
            self.route.currentIndexChanged.connect(lambda _: on_route(self))
        rr.addWidget(self.route)
        rr.addStretch()
        col.addLayout(rr)
        lay.addLayout(col, 1)
        self.toggle = button("Connect", lambda: on_toggle(self), tip="Connect / disconnect")
        self.toggle.setFixedWidth(96)
        lay.addWidget(self.toggle)
        rm = button("✕", lambda: on_remove(self), "ghost", "Remove channel")
        lay.addWidget(rm)
        self.count = 0
        self.state = "stopped"
        self.text = ""
        translate_tree(self)

    @property
    def route_mode(self) -> str:
        return self.route.currentData() or "direct"

    def set_state(self, state: str, text: str = ""):
        self.state, self.text = state, text or self.text
        self.refresh()

    def refresh(self):
        col = theme.STATUS_COLORS.get(self.state, theme.MUTED)
        plat = PLATFORM_NAMES[self.target.platform]
        if i18n.LANG == "fa":
            txt = T("not connected") if self.state == "stopped" else T(self.text or "Connected")
        else:
            txt = {"live": (self.text or "connected").replace("Connected", "connected"),
                   "stopped": "not connected"}.get(self.state, self.text)
            if self.state == "error":
                txt = self.text
        cnt = (" · " + T("{n} msgs").format(n=self.count)) if self.count else ""
        self.status.setText(f"<span style='color:{col}'>●</span> {plat} · {txt}{cnt}")
        self.status.setToolTip(self.text)
        on = self.state in ("live", "connecting", "error")
        self.toggle.setText(T("Disconnect") if on else T("Connect"))
        self.toggle.setObjectName("" if on else "primary")
        self.toggle.style().unpolish(self.toggle)
        self.toggle.style().polish(self.toggle)


class GroupHeader(QFrame):
    """Group title row: collapse arrow, Active checkbox, counts, add / rename / delete."""

    def __init__(self, name: str, info: dict, count: int, on_active, on_collapse, on_add,
                 on_rename, on_delete, move=None):
        super().__init__()
        self.setObjectName("groupHead")
        self.setProperty("active", bool(info.get("active", True)))
        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 5, 6, 5)
        lay.setSpacing(6)
        if move:                                        # (on_move, can go up, can go down) – with several groups
            lay.addWidget(move_buttons(*move))
            lay.addSpacing(6)
        lay.addWidget(button("▸" if info.get("collapsed") else "▾", lambda: on_collapse(name), "ghost",
                             "Show / hide this group's triggers"))
        self.active = QCheckBox(name)
        self.active.setObjectName("groupCheck")
        self.active.setChecked(bool(info.get("active", True)))
        self.active.setToolTip("Active: this group's triggers count points, press keys and show bars.\n"
                               "Inactive: they are ignored and their bars are hidden.")
        self.active.toggled.connect(lambda on: on_active(name, on))
        lay.addWidget(self.active)
        lay.addWidget(label(T("{n} trigger" if count == 1 else "{n} triggers").format(n=count), muted=True))
        lay.addStretch()
        lay.addWidget(action_button("add", "Add", lambda: on_add(name), "Add a trigger to this group"))
        lay.addWidget(action_button("edit", "Edit", lambda: on_rename(name),
                                    "Edit group: its name, and bar settings for all its triggers"))
        lay.addWidget(action_button("delete", "Delete", lambda: on_delete(name), "Delete group"))
        if name != "General":
            self.active.setProperty("noTranslate", True)    # user-made group names stay as typed
        translate_tree(self)


class BindingRow(QFrame):
    def __init__(self, b: Binding, on_edit, on_test, on_delete, on_toggle, move=None):
        super().__init__()
        self.setObjectName("row")
        self.b = b
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 8, 6, 8)
        v.setSpacing(6)
        top = QHBoxLayout()
        top.setSpacing(8)
        if move:
            top.addWidget(move_buttons(*move))
            top.addSpacing(8)
        self.en = QCheckBox()
        self.en.setChecked(b.enabled)
        self.en.setToolTip("Enable / disable this trigger")
        self.en.toggled.connect(lambda on: on_toggle(self, on))
        top.addWidget(self.en)
        self.word = ElideLabel(b.title(), "wordChip")
        top.addWidget(self.word)
        top.addWidget(label("→", muted=True))
        self.key = ElideLabel(b.action_text(), "keyChip")
        top.addWidget(self.key)
        top.addStretch()
        top.setSpacing(2)
        top.addWidget(action_button("test", "Test", lambda: on_test(self), "Test: run this trigger in 3 s"))
        top.addWidget(action_button("edit", "Edit", lambda: on_edit(self), "Edit this trigger (or double-click it)"))
        top.addWidget(action_button("delete", "Delete", lambda: on_delete(self), "Delete this trigger"))
        self._on_edit = on_edit
        v.addLayout(top)
        bot = QHBoxLayout()
        self.bar = GlowBar(b.color, height=8, show_text=False)
        bot.addWidget(self.bar, 1)
        self.info = label("", muted=True)
        self.info.setMinimumWidth(110)
        self.info.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        bot.addWidget(self.info)
        v.addLayout(bot)
        self.word.setProperty("noTranslate", True)
        self.key.setProperty("noTranslate", True)
        translate_tree(self)
        self.refresh()

    def mouseDoubleClickEvent(self, e):                 # double-click a trigger to edit it
        self._on_edit(self)

    def refresh(self):
        b = self.b
        for lb, text in ((self.word, b.title()), (self.key, b.action_text())):
            if lb.fullText() != text:
                lb.setText(text)
        self.word.setToolTip(b.title() + (f"\n{b.auto_title()}" if b.source == "donate" and b.name else ""))
        self.key.setToolTip(b.action_text())
        self.bar.set_color(getattr(self, "theme_color", None) or b.color if b.color_theme else b.color)
        self.bar.set_progress(b.acc, b.threshold)
        cd = b.cooling()
        extra = (" · " + T("cooldown {s}s").format(s=math.ceil(cd))) if cd else \
                (" · " + T("fired {n}×").format(n=b.fired_count) if b.fired_count else "")
        self.info.setText(f"{b.acc}/{b.threshold}{extra}" if b.threshold > 1 else extra.removeprefix(" · "))
        on = b.enabled and getattr(self, "group_active", True)
        self.word.setEnabled(on)
        self.key.setEnabled(on)
        self.bar.setEnabled(on)
        self.setToolTip("" if on else T("Group is inactive" if b.enabled else "Trigger is disabled"))


# ══════════════════════════════════════════════════════════════════════════════
# Overlay window
# ══════════════════════════════════════════════════════════════════════════════

class OverlayWindow(QWidget):
    closed = pyqtSignal()

    def __init__(self, images: ImageCache, style: ChatStyle):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool |
                         Qt.WindowType.WindowStaysOnTopHint)
        self.setWindowTitle("RetChat overlay")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.resize(420, 600)
        self._drag: Optional[QPoint] = None
        self.locked = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(4)
        self.bar = QWidget()
        bl = QHBoxLayout(self.bar)
        bl.setContentsMargins(4, 0, 4, 0)
        t = label("RetChat overlay – drag to move", muted=True)
        bl.addWidget(t, 1)
        bl.addWidget(button("✕", self.close, "ghost", "Close overlay"))
        self.bar.setStyleSheet("background: rgba(20,22,32,0.85); border-radius: 8px;")
        lay.addWidget(self.bar)
        self.viewer_bar = ViewerBar()
        lay.addWidget(self.viewer_bar)
        self.progress = ProgressStrip(style.bar_height, style.bar_font, style.bar_gap)
        lay.addWidget(self.progress)
        self.view = ChatView(images, style)
        lay.addWidget(self.view, 1)
        self.glass = glass_capture.OverlayGlass(self, self.view)     # Liquid Glass: what is on the screen behind
        grip = QHBoxLayout()
        grip.addStretch()
        self.grip = QSizeGrip(self)
        grip.addWidget(self.grip)
        lay.addLayout(grip)
        translate_tree(self)

    def set_locked(self, locked: bool):
        """Locked = click-through (mouse goes to the game underneath)."""
        self.locked = locked
        geo = self.geometry()
        self.setWindowFlag(Qt.WindowType.WindowTransparentForInput, locked)
        self.bar.setVisible(not locked)
        self.grip.setVisible(not locked)
        self.view.set_force_bottom(locked)          # no scroll bar, always the newest messages
        self.setGeometry(geo)
        self.show()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag is not None:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        self._drag = None

    def closeEvent(self, e):
        self.closed.emit()
        super().closeEvent(e)


# ══════════════════════════════════════════════════════════════════════════════
# Main window
# ══════════════════════════════════════════════════════════════════════════════

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} {VERSION}" + (" – test" if TEST_BUILD else ""))
        self.resize(1240, 780)
        self.setMinimumSize(900, 560)

        self.bridge = Bridge()
        self.bridge.message.connect(self.on_message)
        self.bridge.status.connect(self.on_status)
        self.bridge.key_result.connect(self.on_key_result)
        self.bridge.proxy_result.connect(self.on_proxy_result)
        self.bridge.obs_result.connect(self.on_obs_result)
        self.bridge.glass_status.connect(self.on_glass_status)
        self.hub = ChatHub(self.bridge.message.emit, self.bridge.status.emit)
        # donation sites (donations.py): keys and remembered donations are in their own file, never in the settings
        self.donation_states: Dict[str, tuple] = {}      # site → (state, text, args)
        self.donation_lasts: Dict[str, dict] = {}        # site → its newest donation
        self._recent_donors: deque = deque(maxlen=30)    # (time, name) – a bot repeating them is no second donation
        self.bridge.donation_status.connect(self.on_donation_status)
        self.line = DonationLine(self._start_turn, self._turn_busy)      # donations take turns
        self.gifts: List[gifts.Gift] = []                     # one amount → its own video (gifts.py)
        self.gift_groups = gifts.Groups()                     # their groups: by platform, and the streamer's own
        self.gift_order = "new"                               # how their list is sorted (gifts.ORDERS)
        self.follow_video = follows.new_video()               # a new follower's own video (follows.py)
        self.event_videos = {ev: follows.new_video(ev) for ev in follows.EVENTS if ev != "follow"}      # subs, gifted subs, raids
        self.supporters = follows.Supporters()
        self.followers = follows.Followers(SETTINGS.with_name(".retchat2_followers.json"))
        self.line.patience = follows.STALE
        self.book = donation_book.DonationBook(SETTINGS.with_name(".retchat2_donation_list.db"))     # every donation
        self._line_places: dict = {}                          # its places in the line, as the list shows them
        self._line_timer = QTimer(self)
        self._line_timer.setInterval(100)
        self._line_timer.timeout.connect(self._line_tick)
        self._video_secs: Dict[str, float] = {}          # video file → its length
        self.donations = Donations(self.hub.loop, SETTINGS.with_name(".retchat2_donations.json"),
                                   self.bridge.message.emit, self.bridge.donation_status.emit,
                                   DonationLog(TEST_BUILD))
        self.sender = isend.InputSender(self.bridge.key_result.emit)
        self.blocker = make_blocker(self.bridge.block_state.emit)     # its hooks run in a helper process
        self.bridge.block_state.connect(self._on_block_state)
        self.bridge.update_found.connect(self._on_update_found)
        self.bridge.update_failed.connect(self._on_update_failed)
        self.bridge.update_progress.connect(self._on_update_progress)
        self.bridge.update_ready.connect(self._on_update_ready)
        self.bridge.update_latest.connect(self._on_update_latest)
        self.bridge.packs_found.connect(self._on_packs_found)
        self.bridge.packs_done.connect(self._on_packs_done)
        self.bridge.packs_progress.connect(lambda t: self.pack_status.setText(t))
        self.check_updates = True
        self.check_packs_on = True             # look for new themes / looks on GitHub at start
        self._pack_updates: list = []
        packs.refresh(VERSION)
        self._update_info = None
        self._updating = False
        self._shutdown_box = None
        self._shutdown_tag = ""
        self.images = ImageCache(self)
        self.style_ = ChatStyle()
        self._rain_counts = RainCount()                 # the same emoji in many messages → rain
        self.countdown = Countdown(self.style_)         # how long a trigger still blocks something, on the screen
        self.bm = BindingManager()
        self._bots = bot_names(DEFAULT_BOTS)
        self._not_bots: set = set()            # names always shown, even if they look like bots
        self._settings_locked = False          # set after an import: don't overwrite the imported file
        self.obs = ObsServer(self.hub.loop, _logo_path("x").parent, self._render_icons())
        self.obs.link.on_status = lambda code, name, names: self.bridge.glass_status.emit(code, name, names)
        self.triggers_on = True
        self.messages: deque = deque(maxlen=1000)
        self.rows: Dict[str, ChannelRow] = {}
        self.brows: List[BindingRow] = []
        self._bind_widgets: List[QWidget] = []
        self.exclusive_groups = False
        self.overlay: Optional[OverlayWindow] = None
        self.screen_rain: Optional[ScreenRain] = None    # full-screen emoji rain window
        self.media_win: Optional[MediaWindow] = None     # trigger pictures / GIFs / videos on screen
        self.viewer_counts: Dict[str, tuple] = {}        # channel key → (platform, viewers)
        self.viewer_windows: List[ViewerWindow] = []     # floating viewer counters
        self._top_timer = QTimer(self)                   # keep overlay + counters above games
        self._top_timer.timeout.connect(self._keep_on_top)
        self._top_timer.start(2000)
        self._train_timer = QTimer(self)                 # game themes: footballs now and then
        self._train_timer.timeout.connect(self._theme_rain_tick)
        self._train_timer.start(5000)
        self._quitting = False
        self._rate: deque = deque(maxlen=600)
        self.pins = PinController(self)                  # the pinned message (pin_panel.py)
        self.games = GamesController(self)               # chat games: poll / raffle (games_ui.py)

        self._build()
        self.view.on_mark_bot = self.mark_bot
        self.view.on_pin, self.view.on_unpin = self.pins.pin, self.pins.unpin
        self.load_settings()
        self.donations.start()
        if self.donations.store.lost_key:
            self.log_activity(T("✗ A donation site's key could not be read on this PC – enter it again"), error=True)
        if self.check_updates:
            QTimer.singleShot(4000, self.start_update_check)    # quietly look for a newer RetChat
        self._upd_timer = QTimer(self)                  # RetChat often runs for days: look again every 6 hours
        self._upd_timer.timeout.connect(lambda: self.check_updates and not self._updating and self.start_update_check())
        self._upd_timer.start(6 * 3600 * 1000)
        if self.check_packs_on:
            QTimer.singleShot(6000, lambda: self.check_packs(False))   # …and for new themes / looks
        theme.fit_number_boxes(self)

        self._tick = QTimer(self)
        self._tick.timeout.connect(self._periodic)
        self._tick.start(500)
        self._elev_tick = QTimer(self)
        self._elev_tick.timeout.connect(self._check_elevation)
        self._elev_tick.start(2000)
        translate_tree(self)

    # ── layout ────────────────────────────────────────────────────────────────
    def _build(self):
        central = QWidget()
        cl = QVBoxLayout(central)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)
        cl.addWidget(self._build_update_bar())
        cl.addWidget(self._build_pack_bar())
        split = QSplitter()
        split.setHandleWidth(1)
        self.split = split
        cl.addWidget(split, 1)
        self.setCentralWidget(central)

        side = QWidget()
        side.setObjectName("sidebar")
        side.setMinimumWidth(360)
        side.setMaximumWidth(640)
        sv = QVBoxLayout(side)
        sv.setContentsMargins(16, 14, 16, 12)
        sv.setSpacing(10)

        head = QHBoxLayout()
        logo = QLabel()
        if app_logo():
            logo.setPixmap(QPixmap(app_logo()).scaled(
                36, 36, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            head.addWidget(logo)
        tcol = QVBoxLayout()
        tcol.setSpacing(0)
        tcol.addWidget(label(APP_NAME, "brand"))
        tcol.addWidget(label(T("v{v} · by DrPlague & R3sTivE").format(v=VERSION), "brandSub"))
        head.addLayout(tcol, 1)
        sv.addLayout(head)

        # second row: language + admin status (own row so nothing gets cut off)
        head2 = QHBoxLayout()
        head2.addWidget(label("🌐", muted=True))
        # both languages side by side (no drop-down): the current one is highlighted
        from PyQt6.QtWidgets import QButtonGroup
        self.lang_btns = {}
        self._lang_group = QButtonGroup(self)
        self._lang_group.setExclusive(True)
        for code, name_ in i18n.LANGUAGES:
            b_ = QPushButton(name_)
            b_.setObjectName("langBtn")
            b_.setCheckable(True)
            b_.setChecked(code == i18n.LANG)
            b_.setCursor(Qt.CursorShape.PointingHandCursor)
            b_.setProperty("noTranslate", True)
            b_.setToolTip("Language")
            b_.clicked.connect(lambda _=False, c=code: self._change_language(c))
            self._lang_group.addButton(b_)
            self.lang_btns[code] = b_
            head2.addWidget(b_)
        head2.addWidget(button("❔", self.show_welcome, "iconBtn", "Show the welcome tutorial again"))
        head2.addStretch()
        from admin_button import AdminButton
        self.admin_btn = AdminButton()                   # off: a button that restarts as admin; on: a green badge
        self.admin_btn.set_texts(T("Turn on admin mode"), T("Admin mode on"))
        self.admin_btn.clicked.connect(self.restart_admin)
        head2.addWidget(self.admin_btn)
        sv.addLayout(head2)

        self.tabs = MainTabs()
        self.tabs.addTab(self._tab_channels(), "Channels")
        self.tabs.addTab(self._tab_triggers(), "Triggers")
        self.tabs.addTab(self._tab_look(), "Appearance")
        self.tabs.addTab(self.games.tab, "Games")
        self.tabs.addTab(self._tab_obs(), "OBS")
        self.donation_tab = self.tabs.addTab(self._tab_donations(), "Alerts")     # last: the saved tab number of older versions stays right
        sv.addWidget(self.tabs, 1)
        split.addWidget(side)

        # chat pane
        pane = QWidget()
        pane.setObjectName("chatPane")
        pv = QVBoxLayout(pane)
        pv.setContentsMargins(16, 14, 16, 12)
        pv.setSpacing(8)
        bar = QHBoxLayout()
        bar.addWidget(label("Live chat", "brand"))
        self.rate_lbl = label("", "pill")
        bar.addWidget(self.rate_lbl)
        bar.addStretch()
        self.overlay_btn = button("⧉  Overlay", self.toggle_overlay, tip="Open a transparent always-on-top chat overlay")
        bar.addWidget(self.overlay_btn)
        self.lock_btn = button("🔓", self.toggle_lock, "iconBtn",
                               "Lock the overlay and the viewer counters (click-through, they stay on top)")
        self.lock_btn.setEnabled(False)
        bar.addWidget(self.lock_btn)
        bar.addWidget(button("💾", self.save_json, "iconBtn", "Save chat as JSON"))
        bar.addWidget(button("🧹", self.clear_chat, "iconBtn", "Clear chat"))
        pv.addLayout(bar)
        self.viewer_bar = ViewerBar()
        pv.addWidget(self.viewer_bar)
        self.progress = ProgressStrip(self.style_.bar_height, self.style_.bar_font, self.style_.bar_gap)
        self.progress.set_look(*self._bar_look())
        pv.addWidget(self.progress)
        self.line_bar = QFrame()                        # donations that wait for their turn
        self.line_bar.setObjectName("lineBar")
        self.line_bar.setStyleSheet("QFrame#lineBar{background:#1b1f2b;border:1px solid #f59e0b;border-radius:8px}"
                                    "QFrame#lineBar QLabel{background:transparent;border:none}")
        lb = QHBoxLayout(self.line_bar)
        lb.setContentsMargins(10, 4, 6, 4)
        self.line_lbl = ElideLabel("", least=60)
        self.line_lbl.setProperty("noTranslate", True)
        lb.addWidget(self.line_lbl, 1)
        lb.addWidget(button("Clear the line", self.clear_line, tip="Forget the donations that are still waiting "
                                                                   "(the one that is on now goes on)"))
        self.line_bar.hide()
        pv.addWidget(self.line_bar)
        pv.addWidget(self.games.panel)
        self.view = ChatView(self.images, self.style_, main=True)
        pv.addWidget(self.view, 1)
        self.last_lbl = label("", muted=True)
        pv.addWidget(self.last_lbl)
        split.addWidget(pane)
        split.setStretchFactor(1, 1)
        split.setSizes([470, 770])

    def _scroll(self, inner: QWidget) -> QScrollArea:
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner.setObjectName("scrollInner")
        sa.setWidget(inner)
        sa.viewport().setAutoFillBackground(False)
        return sa

    def _tab_channels(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 12, 0, 0)
        v.setSpacing(8)
        r = QHBoxLayout()
        self.target_in = QLineEdit()
        self.target_in.setPlaceholderText("Paste a channel link…")
        self.target_in.returnPressed.connect(self.add_target)
        r.addWidget(self.target_in, 1)
        self.add_route = route_combo("Route for the channel you add (can be changed per channel later)")
        r.addWidget(self.add_route)
        r.addWidget(button("Add", self.add_target, "primary"))
        v.addLayout(r)
        hint = label("twitch.tv/name · kick.com/name · youtube.com/@name or watch link · "
                     "aparat.com/name · onefa.ir/name", muted=True)
        hint.setWordWrap(True)
        v.addWidget(hint)
        self.add_err = label("")
        self.add_err.setStyleSheet("color:#ff8a8a; font-size:12px;")
        self.add_err.hide()
        v.addWidget(self.add_err)

        # proxy server card
        card = QFrame()
        card.setObjectName("card")
        cv = QVBoxLayout(card)
        cv.setContentsMargins(12, 10, 12, 10)
        cv.setSpacing(6)
        top = QHBoxLayout()
        top.addWidget(label("Proxy server", "h2"))
        top.addStretch()
        self.sys_proxy_lbl = label("", muted=True)
        top.addWidget(self.sys_proxy_lbl)
        cv.addLayout(top)
        pr = QHBoxLayout()
        pr.setSpacing(6)
        # type + Test on the first line, host : port on the second (one line squeezed the address)
        self.proxy_type = QComboBox()
        self.proxy_type.addItem("SOCKS5", "socks5")
        self.proxy_type.addItem("HTTP", "http")
        pr.addWidget(self.proxy_type)
        pr.addStretch(1)
        self.proxy_test_btn = button("Test", self.test_proxy, tip="Check the proxy can reach the internet")
        pr.addWidget(self.proxy_test_btn)
        cv.addLayout(pr)
        pr2 = QHBoxLayout()
        self.proxy_host = QLineEdit("127.0.0.1")
        self.proxy_host.setPlaceholderText("host")
        pr2.addWidget(self.proxy_host, 1)
        pr2.addWidget(label(":", muted=True))
        self.proxy_port = QSpinBox()
        self.proxy_port.setRange(1, 65535)
        self.proxy_port.setValue(10808)
        pr2.addWidget(self.proxy_port)
        cv.addLayout(pr2)
        self.proxy_result = label("v2ray / xray default: SOCKS5 127.0.0.1:10808 (HTTP 10809). "
                                  "Channels set to Route ▸ Proxy use this.", muted=True)
        self.proxy_result.setWordWrap(True)
        cv.addWidget(self.proxy_result)
        v.addWidget(card)
        self._proxy_timer = QTimer(self)
        self._proxy_timer.setSingleShot(True)
        self._proxy_timer.timeout.connect(self._proxy_changed)
        self.proxy_type.currentIndexChanged.connect(self._on_proxy_type)
        self.proxy_host.textChanged.connect(lambda _: self._proxy_timer.start(900))
        self.proxy_port.valueChanged.connect(lambda _: self._proxy_timer.start(900))

        inner = QWidget()
        self.chan_lay = QVBoxLayout(inner)
        self.chan_lay.setContentsMargins(0, 0, 4, 0)
        self.chan_lay.setSpacing(6)
        self.chan_lay.addStretch()
        v.addWidget(self._scroll(inner), 1)
        self.empty_chan = label("No channels yet. Add one above, then press Connect.", muted=True)
        self.empty_chan.setWordWrap(True)
        self.chan_lay.insertWidget(0, self.empty_chan)

        r = QHBoxLayout()
        r.addWidget(button("Connect all", self.connect_all, "primary"))
        r.addWidget(button("Disconnect all", self.disconnect_all))
        v.addLayout(r)
        return w

    def _tab_triggers(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 12, 0, 0)
        v.setSpacing(8)

        r = QHBoxLayout()
        self.master = button("", self.toggle_triggers)
        self.master.setMinimumHeight(36)
        r.addWidget(self.master, 1)
        v.addLayout(r)

        # a clear way to add a trigger, right under the on/off switch (word or donation: chosen in the editor)
        add = button("+  Add trigger", lambda: self.add_binding(), "primary",
                     "A trigger presses a key (or blocks one, shows a picture …) when chat types a word enough times "
                     "or someone donates")
        add.setMinimumHeight(38)
        v.addWidget(add)
        r = QHBoxLayout()
        r.addWidget(button("+  New group", self.add_group), 1)
        r.addWidget(button("Reset points", self.reset_points, "ghost", "Set every trigger's points back to 0"), 1)
        v.addLayout(r)

        self.elev_warn = QLabel()
        self.elev_warn.setWordWrap(True)
        self.elev_warn.setObjectName("pillWarn")
        self.elev_warn.hide()
        v.addWidget(self.elev_warn)
        self.bind_help = label("☑ turns a trigger on / off · Test, Edit and Delete are next to each trigger "
                               "(or double-click a trigger to edit it)", muted=True)
        self.bind_help.setWordWrap(True)
        self.bind_help.setStyleSheet("background:#151926;border:1px dashed #2a3042;border-radius:8px;padding:5px 8px")
        v.addWidget(self.bind_help)

        inner = QWidget()
        self.bind_lay = QVBoxLayout(inner)
        self.bind_lay.setContentsMargins(0, 0, 4, 0)
        self.bind_lay.setSpacing(6)
        self.bind_lay.addStretch()
        self.empty_bind = label("No triggers yet. A trigger presses a key when chat types a word "
                                "enough times, or when someone donates.", muted=True)
        self.empty_bind.setWordWrap(True)
        self.bind_lay.insertWidget(0, self.empty_bind)
        v.addWidget(self._scroll(inner), 3)

        # settings for all triggers, in their own frame
        card, cv, _h = section_card("Trigger settings", "⚙")
        r = QHBoxLayout()
        r.addWidget(label("Send keys as", muted=True))
        self.key_mode = QComboBox()
        self.key_mode.addItem("Scan codes (games – recommended)", True)
        self.key_mode.addItem("Virtual keys (desktop apps)", False)
        self.key_mode.currentIndexChanged.connect(
            lambda: setattr(self.sender, "use_scancode", self.key_mode.currentData()))
        r.addWidget(self.key_mode, 1)
        cv.addLayout(r)
        self.count_bots_cb = QCheckBox("Bot messages count toward triggers")
        self.count_bots_cb.setToolTip("Off: messages from bots (e.g. RestreamBot relaying another chat) "
                                      "never add points, so relayed words aren't counted twice.")
        self.count_bots_cb.toggled.connect(lambda on: setattr(self.bm, "count_bots", on))
        cv.addWidget(self.count_bots_cb)
        self.exclusive_cb = QCheckBox("Only one group active at a time (e.g. switch game)")
        self.exclusive_cb.setToolTip("Ticking a group's Active box un-ticks all other groups")
        self.exclusive_cb.toggled.connect(lambda on: setattr(self, "exclusive_groups", on))
        cv.addWidget(self.exclusive_cb)
        cv.addWidget(button("🎨  Bars and countdown: how they look", self.show_trigger_look, None,
                            "Appearance ▸ Triggers: bar size and spacing, theme colours, the on-screen countdown"))
        v.addWidget(card)

        card, cv, _h = section_card("Activity", "📜")
        self.activity = QListWidget()
        self.activity.setStyleSheet("QListWidget{background:#11141d;border:1px solid #2a3042;"
                                    "border-radius:8px;padding:4px;} QListWidget::item{padding:3px;}")
        self.activity.setMinimumHeight(110)
        cv.addWidget(self.activity, 1)
        v.addWidget(card, 1)
        self._refresh_master()
        return w

    # ── OBS ───────────────────────────────────────────────────────────────────
    def _tab_obs(self) -> QWidget:
        inner = QWidget()
        page = QVBoxLayout(inner)
        page.setContentsMargins(0, 8, 4, 0)
        page.setSpacing(10)
        card, v, _h = section_card("OBS browser source", "📺")
        page.addWidget(card)
        r = QHBoxLayout()
        self.obs_cb = QCheckBox("Serve chat as a web page")
        self.obs_cb.toggled.connect(self.toggle_obs)
        r.addWidget(self.obs_cb)
        r.addStretch()
        v.addLayout(r)
        r = QHBoxLayout()                            # port on its own line so the row fits the sidebar
        r.addSpacing(22)
        r.addWidget(label("Port"))
        self.obs_port = QSpinBox()
        self.obs_port.setRange(1024, 65535)
        self.obs_port.setValue(8787)
        self.obs_port.editingFinished.connect(lambda: self.obs_cb.isChecked() and self.toggle_obs(True))
        r.addWidget(self.obs_port)
        r.addStretch()
        v.addLayout(r)

        self.obs_lan = QCheckBox("Allow other PCs on my network (OBS on another PC)")
        self.obs_lan.setToolTip("Listen on your network address instead of only this PC, so a "
                                "streaming PC on the same Wi-Fi/LAN can open the page.")
        self.obs_lan.toggled.connect(self._on_obs_lan)
        v.addWidget(self.obs_lan)
        r = QHBoxLayout()
        l = label("This PC's address")
        l.setFixedWidth(110)
        r.addWidget(l)
        self.obs_ip = QComboBox()
        self.obs_ip.setEditable(True)
        self.obs_ip.setMinimumWidth(60)
        self.obs_ip.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.obs_ip.setToolTip("Pick the address on the same network as the OBS computer "
                               "(usually 192.168.x.x)")
        self.obs_ip.addItems(lan_ips())
        self.obs_ip.currentTextChanged.connect(lambda _: self._refresh_obs_links())
        r.addWidget(self.obs_ip, 1)
        self.fw_btn = button("Open firewall", self.open_firewall,
                             tip="Adds a Windows Firewall rule allowing this port on private networks "
                                 "(asks for administrator permission)")
        r.addWidget(self.fw_btn)
        v.addLayout(r)
        self.obs_lan_row = [l, self.obs_ip, self.fw_btn]
        for w_ in self.obs_lan_row:
            w_.setEnabled(False)

        card, v, _h = section_card("Links for OBS", "🔗")
        page.addWidget(card)
        self.obs_links = {}
        for key, text, q in (("all", "Chat + bars", ""), ("chat", "Chat only", "?bars=0"),
                             ("bars", "Bars only", "?chat=0"), ("rain", "Rain + media", "?rain=only"),
                             ("donate", "Alerts", "?donate=only"),
                             ("viewers", "Viewers", "?viewers=only"), ("game", "Game", "?game=only")):
            r = QHBoxLayout()
            l = label(text)
            l.setFixedWidth(90)
            r.addWidget(l)
            url = QLineEdit()
            url.setReadOnly(True)
            url.setMinimumWidth(60)
            r.addWidget(url, 1)
            copied = ("✓ Copied – in OBS: Sources ▸ + ▸ Browser ▸ paste the URL, width 1920, height 1080 (the size of your whole stream)"
                      if key in ("rain", "donate") else "✓ Copied – in OBS: Sources ▸ + ▸ Browser ▸ paste the URL")
            r.addWidget(button("Copy", lambda _, u=url, c=copied: (QApplication.clipboard().setText(u.text()), self.obs_status.setText(T(c)))))
            if key == "donate":
                for w_ in (l, url):
                    w_.setToolTip("Only the videos of the Alerts tab: for donations, followers, subs and raids. While it is open in OBS, they play only there and not in \"Rain + media\".")
            v.addLayout(r)
            self.obs_links[key] = (url, q)
        self.obs_status = label("In OBS add a Browser source, paste the URL, size e.g. 400×600. "
                                "Add &fade=30 to hide messages after 30 s. For \"Rain + media\" and \"Alerts\" "
                                "use the full canvas size (e.g. 1920×1080) so they cover the whole stream. While \"Alerts\" "
                                "is open in OBS, the videos of the Alerts tab play only there.", muted=True)
        self.obs_status.setWordWrap(True)
        v.addWidget(self.obs_status)
        self._refresh_obs_links()

        card, v, _h = section_card("Liquid Glass on stream", "💧")     # only shown while a glass theme is on
        page.addWidget(card)
        self.glass_card = card
        self.glass_cb = QCheckBox("Bend the game's picture inside the messages")
        self.glass_cb.setToolTip("RetChat asks OBS on this PC for small pictures of the source under the chat. "
                                 "Nothing in OBS is changed, and the pictures never leave this PC.")
        self.glass_cb.toggled.connect(lambda on: (self._set("glass_bend", on), self._glass_link()))
        v.addWidget(self.glass_cb)
        r = QHBoxLayout()
        r.addWidget(label("Picture from"))
        self.glass_src = QComboBox()
        self.glass_src.setMinimumWidth(60)
        self.glass_src.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.glass_src.setProperty("noTranslate", True)
        self.glass_src.addItem(T("Automatic (the source under the chat)"), "")
        self.glass_src.activated.connect(lambda _i: (self._set("glass_source", self.glass_src.currentData() or ""), self._glass_link()))
        r.addWidget(self.glass_src, 1)
        v.addLayout(r)
        self.glass_status = label("", muted=True)
        self.glass_status.setWordWrap(True)
        self.glass_status.setProperty("noTranslate", True)
        v.addWidget(self.glass_status)
        card.hide()
        page.addStretch()
        return self._scroll(inner)
    # ── donations ─────────────────────────────────────────────────────────────
    def _tab_donations(self) -> QWidget:
        from donation_panel import DonationPanel
        self.donation_panel = DonationPanel(self.donations, self.donation_states, self.donation_lasts,
                                            self.test_donation, on_line=self._line_limits, show_log=TEST_BUILD,
                                            scroll=self._scroll)
        from alerts_panel import AlertsPage
        from follow_panel import EventCard
        from gift_panel import GiftList
        self.gift_list = GiftList(lambda: self.gifts, lambda: self.gift_groups, {
            "add": self.add_gift, "edit": self.edit_gift, "delete": self.delete_gifts, "test": self.test_gift,
            "order": self._gift_order_chosen, "changed": self._gifts_kept, "log": self.log_activity}, action_button)
        on = {"edit": self.edit_event, "delete": self.delete_event, "test": lambda ev: self.test_gift(self.event_video(ev)),
              "changed": self._event_kept}
        self.event_cards = [EventCard("New followers", "⭐", ("follow",), self.event_video, on, action_button),
                            EventCard("Subs, gifted subs and raids", "🎉", ("sub", "gift", "raid"), self.event_video, on, action_button)]
        self.alerts = AlertsPage(self.gift_list, self.event_cards, lambda ev: bool(self.event_video(ev).media_path), {
            "gift": self.add_gift, "event": self.edit_event,
            "resume": self.toggle_triggers, "copy": self._copy_alerts_link})
        self.donation_panel.put("alerts", self.alerts)
        from donation_list import DonationList
        self.donation_list = DonationList(self.book, lambda: self.gifts, self._gift_again, self.line.places, {
            "replay": self.replay_donation, "cancel": self._cancel_turn, "card": self._card_again})
        self.donation_panel.put("list", self.donation_list)
        return self.donation_panel

    def _copy_alerts_link(self):
        QApplication.clipboard().setText(self.obs_links["donate"][0].text())
        self.alerts.copy.setText(T("✓ Copied"))
        QTimer.singleShot(2500, lambda: self.alerts.copy.setText(T("Copy")))

    def show_alerts(self, section: str = "alerts"):
        self.donation_panel.show_section(section)
        self.tabs.setCurrentIndex(self.donation_tab)

    # ── a donation once more (donation_book.py, donation_list.py) ──
    def _gift_again(self, e) -> Optional[gifts.Gift]:
        """The gift donation that goes with it: one that is on, or else one that is off – the streamer asks for it."""
        msg = e.msg()
        g = gifts.gift_for([g for g in self.gifts if self.gift_groups.works(g)], msg)
        if g is None:
            don = donation_of(msg)
            g = max((x for x in self.gifts if x.media_path and not x.why_not_donation(don)), key=gifts.Gift.rank, default=None)
        return g

    def replay_donation(self, e, g: gifts.Gift):
        """Its video once more, when it is its turn.  Its triggers (blocked keys …) don't start again."""
        self.line.add([g], e.who or T("Someone"), bool(e.test), media_names.amount_of(e.msg()), e.note, e.n)
        self.log_activity(T("↻ Replay: {gift} (from {who})").format(gift=g.title(), who=e.who or T("Someone")))
        self._line_tick()

    def _cancel_turn(self, n: int):
        self.line.cancel(n)
        self._line_tick()

    def _card_again(self, e):
        self._show_message(e.msg())

    def _show_message(self, msg: dict):
        """In the app, the overlay and OBS."""
        self.messages.append(msg)
        self.view.add_message(msg)
        if self.overlay:
            self.overlay.view.add_message(msg)
        if self.obs_cb.isChecked() and self.view.visible(msg):
            self.obs.publish("msg", self._obs_msg(msg))

    # ── gift donations (gifts.py, gift_panel.py) ──
    def _gifts_changed(self):
        self.gift_list.rebuild()
        self._gifts_kept()

    def _gifts_kept(self):
        """They or their groups were changed: what is off now doesn't play later either."""
        off = [g for g in self.gifts if not self.gift_groups.works(g)]
        if off:
            self.drop_pending(off)
        self.save_settings()

    def add_gift(self, group: Optional[str] = None):
        """A new one, in the group whose Add was clicked ("@bits": for that kind of donation)."""
        start = {} if not group else {"donate_from": group[1:]} if group.startswith("@") else {"group": group}
        self.edit_gift(None, start)

    def _gift_order_chosen(self, key: str):
        self.gift_order = key
        self.save_settings()

    def edit_gift(self, old: Optional[gifts.Gift] = None, start: Optional[dict] = None):
        """The window for a new gift donation (*old* None, *start*: how it begins) or for *old*."""
        from gift_panel import GiftDialog
        st = self.style_
        d = GiftDialog(old, self, others=[g for g in self.gifts if g is not old and self.gift_groups.works(g)],
                       play=self.play_gift, live=self.move_media, start={"show_name": st.don_name, "show_amount": st.don_amount, **(start or {})},
                       groups=self.gift_groups.own())
        ok, new = bool(d.exec()), d.gift()
        d.deleteLater()
        if not ok:
            return
        at = next((i for i, g in enumerate(self.gifts) if g is old), None)
        if at is None:
            self.gifts.append(new)
        else:
            self.gifts[at] = new
            self.line.replace(old, new)                 # donations that wait for it get the new version
            self._forget_file(old)
        self._gifts_changed()

    def delete_gifts(self, some: List[gifts.Gift]):
        text = (T("Delete the gift donation '{name}'? The file you chose for it stays on your PC.").format(name=some[0].title())
                if len(some) == 1 else T("Delete these {n} gift donations? The files you chose for them stay on your PC.").format(n=len(some)))
        if some and QMessageBox.question(self, T("Delete gift donation"), text) == QMessageBox.StandardButton.Yes:
            self.drop_pending(some)
            gone = {id(g) for g in some}
            self.gifts = [x for x in self.gifts if id(x) not in gone]
            for g in some:
                self._forget_file(g)
            self._gifts_changed()

    def _forget_file(self, g: gifts.Gift):
        """*g* is gone: RetChat's own copy of its file goes too, unless something else plays it."""
        gift_file.forget(g.media_path, [x.media_path for x in (*self.gifts, self.follow_video, *self.event_videos.values(), *self.bm.bindings)])

    # ── videos for followers, subs, gifted subs and raids (follows.py, follow_panel.py) ──
    def event_video(self, ev: str) -> follows.FollowVideo:
        return self.follow_video if ev == "follow" else self.event_videos[ev]

    def _set_event_video(self, ev: str, video: follows.FollowVideo):
        if ev == "follow":
            self.follow_video = video
        else:
            self.event_videos[ev] = video

    def _events_changed(self):
        for c in self.event_cards:
            c.rebuild()

    def edit_event(self, ev: str):
        from follow_panel import FollowDialog
        old = self.event_video(ev)
        # a new one is on after Save: that is why it was made
        d = FollowDialog(old if old.media_path else follows.new_video(ev, enabled=True), self, play=self.play_gift, live=self.move_media)
        ok, new = bool(d.exec()), d.gift()
        d.deleteLater()
        if ok:
            self._set_event_video(ev, new)
            self.line.replace(old, new)
            self._forget_file(old)
            self._events_changed()
            self._event_kept(ev)

    def delete_event(self, ev: str):
        if QMessageBox.question(self, T(follows.EVENTS[ev][1]), T("Take this video away? The file you chose stays on your PC.")
                                ) == QMessageBox.StandardButton.Yes:
            old = self.event_video(ev)
            self._set_event_video(ev, follows.new_video(ev))
            self.drop_pending([old])
            self._forget_file(old)
            self._events_changed()
            self._event_kept(ev)

    def _event_kept(self, ev: str):
        if not self.event_video(ev).works():
            self.drop_pending([self.event_video(ev)])
        self.save_settings()

    def _on_follow(self, msg: dict):
        """Somebody follows: their video waits behind the donations."""
        who, why = self.followers.welcome(msg, sum(isinstance(t.triggers[0], follows.FollowVideo) and t.triggers[0].event == "follow"
                                                   for t in self.line.later))
        if not who:
            return
        QTimer.singleShot(3000, self.followers.save)
        if why:
            if why == "flood":
                self.log_activity(T("⭐ {who} follows – no video: too many followers at once").format(who=who))
            return
        self.line.add_later(self.follow_video, who)
        self._line_tick()

    def _on_support(self, msg: dict):
        """A sub, a gifted sub or a raid: the same, but before the followers."""
        news = self.supporters.news(msg)
        if news is None or not self.triggers_on:
            return
        ev, who, number, text = news
        video = self.event_video(ev)
        if video.works() and len(self.line.later) < self.MOST_LATER:
            self.line.add_later(video, who, number, text, rank=follows.EVENTS[ev][4], patience=follows.PAID_PATIENCE)
            self._line_tick()

    MOST_LATER = 60                    # subs and raids that wait; more would play for hours

    def test_gift(self, g: gifts.Gift):
        self.log_activity(T("Test: {key} in 3 s – switch to your game now").format(key=g.action_text()))
        QTimer.singleShot(3000, lambda: self.play_gift(g))

    def play_gift(self, g: gifts.Gift):
        """Play it with a made-up donor."""
        from gift_panel import example
        self._show_media(g, example(g))

    def donation_overview(self) -> List[tuple]:
        """(site, state, why not) of every donation site that is in use or has a key – for the trigger editor."""
        out = []
        for p, name in DONATION_SITES.items():
            on = self.donations.is_on(p)
            if on or self.donations.cfg(p)["key"]:
                st, text, args = self.donation_states.get(p, ("connecting", "Connecting…", {})) if on else ("stopped", "", {})
                out.append((name, st, T(text).format(**args) if text else ""))
        return out

    def connect_known_donations(self):
        """A donation trigger is being made, but no site is connected: connect the ones that have a key."""
        if any(self.donations.is_on(p) for p in DONATION_SITES):
            return
        for p in DONATION_SITES:
            if self.donations.cfg(p)["key"] and self.donations.cfg(p)["mode"] == "key":
                self.donations.set(p, on=True)
                self.donation_panel.refresh(p)

    def on_donation_status(self, site: str, state: str, text: str, args):
        if state == "last":
            self.donation_lasts[site] = args
        else:
            old = self.donation_states.get(site, ("", "", {}))
            self.donation_states[site] = (state, text, args)
            if state == "error" and old[:2] != (state, text):
                self.log_activity(f"✗ {DONATION_SITES[site]}: " + T(text).format(**args), error=True)
        self.donation_panel.refresh(site)

    def _line_limits(self, max_block: float, rest: float):
        self.line.max_block, self.line.rest = float(max_block), float(rest)
        self.save_settings()

    def test_donation(self, site: str, amount: int, note: str = "", times: int = 1):
        self.log_activity(T("Test donation in 3 s – switch to your game now"))

        def send():
            for i in range(times):                      # several at once: they take turns
                self.on_message(self.donations.test_msg(site, amount, T("Test") + (f" {i + 1}" if times > 1 else ""), note))
        QTimer.singleShot(3000, send)

    LOOK_SECTIONS = (("style", "🎨", "Style"), ("messages", "💬", "Messages"), ("pin", "📌", "Pin"),
                     ("donation", "💰", "Donation card"), ("motion", "🎬", "Motion"),
                     ("bots", "🤖", "Bots"), ("rain", "🌧", "Rain"), ("viewers", "👁", "Viewers"), ("triggers", "⚡", "Triggers"),
                     ("backup", "💾", "Backup"))

    CARD_ICONS = {"Emoji rain": "🌧", "Viewer count": "👁", "Counter colours": "🎨", "Shape": "🔷", "Events": "🎉",
                  "Special effects": "✨", "Bots": "🤖", "Progress bars": "📊", "Countdown": "⏱",
                  "Backup": "💾", "Updates": "🔄", "Animation": "🎬",
                  "Look": "🎨", "What it shows": "👤", "Place": "📍", "Time and moderators": "⏱"}

    def _card_page(self, key: str, lay: QVBoxLayout):
        """Group a settings page into framed cards: a new card starts at each big heading (label "h2"); the parts
        before the first heading get a card named after the page.  Existing cards stay as they are."""
        items = []
        while lay.count():
            items.append(lay.takeAt(0))
        card_v = None
        page_name = next((t for k, _i, t in self.LOOK_SECTIONS if k == key), key)

        def new_card(title, icon):
            nonlocal card_v
            fr, card_v, _h = section_card(title, icon)
            lay.addWidget(fr)

        for it in items:
            w_ = it.widget()
            if w_ is not None and w_.objectName() == "secCard":
                lay.addWidget(w_)
                card_v = None
                continue
            if isinstance(w_, QLabel) and w_.objectName() == "h2":
                new_card(w_.text(), self.CARD_ICONS.get(w_.text(), "•"))
                w_.hide()
                w_.deleteLater()
                continue
            if card_v is None:
                if it.spacerItem() is not None:
                    lay.addItem(it)
                    continue
                new_card(page_name, next((i for k, i, _t in self.LOOK_SECTIONS if k == key), "•"))
            if w_ is not None:
                card_v.addWidget(w_)
            elif it.layout() is not None:
                card_v.addLayout(it.layout())
            elif it.spacerItem() is not None:
                card_v.addItem(it)

    def show_look_section(self, key: str):
        if key not in self._look_index:
            key = "style"
        self.look_stack.setCurrentIndex(self._look_index[key])
        self.look_btns[key].setChecked(True)
        self._look_section = key
        if key == "donation":
            self._donation_sample()
        elif key == "pin":
            self.pins.show_sample()

    def _tab_look(self) -> QWidget:
        from PyQt6.QtWidgets import QButtonGroup, QStackedWidget
        w = QWidget()
        w.setStyleSheet("QPushButton#secBtn{padding:6px 2px;border-radius:8px;background:#1b1f2c;"
                        "border:1px solid #2a3042;color:#c5c9d8;font-weight:600}"
                        "QPushButton#secBtn:hover{border-color:#7c5cff}"
                        "QPushButton#secBtn:checked{background:#7c3aed;border-color:#a78bfa;color:white}")
        outer = QVBoxLayout(w)
        outer.setContentsMargins(0, 12, 4, 0)
        outer.setSpacing(8)
        from PyQt6.QtWidgets import QGridLayout as _QGrid
        nav = _QGrid()
        nav.setSpacing(5)
        self.look_btns, self._look_index, pages = {}, {}, {}
        self.look_stack = QStackedWidget()
        grp = QButtonGroup(w)
        grp.setExclusive(True)
        for n_, (key, ico, text) in enumerate(self.LOOK_SECTIONS):
            b = QPushButton(f"{ico} {T(text)}")
            b.setObjectName("secBtn")
            b.setCheckable(True)
            b.setProperty("noTranslate", True)
            b.clicked.connect(lambda _, k=key: self.show_look_section(k))
            grp.addButton(b)
            alone = n_ % 3 == 0 and n_ == len(self.LOOK_SECTIONS) - 1
            nav.addWidget(b, n_ // 3, n_ % 3, 1, 3 if alone else 1)       # the last one fills its row
            self.look_btns[key] = b
            inner = QWidget()
            lay = QVBoxLayout(inner)
            lay.setContentsMargins(0, 4, 4, 0)
            lay.setSpacing(10)
            pages[key] = lay
            self._look_index[key] = self.look_stack.count()
            self.look_stack.addWidget(self._scroll(inner))
        outer.addLayout(nav)
        outer.addWidget(self.look_stack, 1)

        def page(key):
            return pages[key]

        v = page("style")
        st = self.style_

        def row(text, widget, stretch=True):
            r = QHBoxLayout()
            l = label(text)
            l.setFixedWidth(112)
            r.addWidget(l)
            r.addWidget(widget, 1 if stretch else 0)
            if not stretch:
                r.addStretch()
            v.addLayout(r)

        _style_page = v
        _text_card, v, _h = section_card("🔤 Text and layout")
        _style_page.addWidget(_text_card)
        self.font_box = QFontComboBox()
        self.font_box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.font_box.setMinimumContentsLength(8)
        self.font_box.currentFontChanged.connect(lambda f: self._set("font_family", f.family()))
        row("Font", self.font_box)

        self.size_sl = QSlider(Qt.Orientation.Horizontal)
        self.size_sl.setRange(8, 40)
        self.size_lbl = label("", muted=True)
        self.size_lbl.setFixedWidth(46)
        self.size_sl.valueChanged.connect(lambda x: (self.size_lbl.setText(f"{x}px"), self._set("font_size", x)))
        r = QHBoxLayout()
        l = label("Size")
        l.setMinimumWidth(120)
        r.addWidget(l)
        r.addWidget(self.size_sl, 1)
        r.addWidget(self.size_lbl)
        v.addLayout(r)

        self.layout_box = QComboBox()
        self.layout_box.addItem("Bubbles – name on top, rounded", "bubbles")
        self.layout_box.addItem("Compact – one line per message", "compact")
        self.layout_box.currentIndexChanged.connect(lambda: self._set("layout", self.layout_box.currentData()))
        row("Layout", self.layout_box)

        # theme presets: one click sets all chat colours – each group in its own frame
        page_v = v = _style_page
        card, v, _h = section_card("🎨 Theme")
        r = QHBoxLayout()
        grid = theme_grid(self.apply_theme)
        r.addLayout(grid)
        r.addStretch()
        v.addLayout(r)
        self._theme_row, self._theme_grid = r, grid
        page_v.addWidget(card)
        # downloaded themes and special looks (packs from GitHub or a file – no app update needed)
        card, v, head = section_card("📦 Downloaded themes and looks")
        self.pack_count_lbl = label("", muted=True)
        self.pack_count_lbl.setProperty("noTranslate", True)
        v.addWidget(self.pack_count_lbl)
        self.pack_details_btn = QPushButton(T("Details ▾"))
        self.pack_details_btn.setObjectName("ghost")
        self.pack_details_btn.setCheckable(True)
        self.pack_details_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pack_details_btn.setProperty("noTranslate", True)
        self.pack_details_btn.setToolTip(T("Show the installed packs (remove one with ✕) and how packs work"))
        head.addWidget(self.pack_details_btn)
        pr_ = QHBoxLayout()
        self.pack_get_btn = button("🔄  Get new themes", lambda: self.check_packs(True), "primary",
                                   "Look on GitHub for new or updated themes and looks and download them")
        pr_.addWidget(self.pack_get_btn, 1)
        pr_.addWidget(button("📥  From file…", self.install_pack_file, None,
                             "Install a pack folder or .zip – e.g. one an AI made – after checking it"))
        fb = button("📁", self.open_packs_folder, "ghost", "Open packs folder")
        fb.setFixedWidth(38)
        pr_.addWidget(fb)
        v.addLayout(pr_)
        self.pack_status = AutoHideLabel("")
        self.pack_status.setProperty("muted", True)
        self.pack_status.setWordWrap(True)
        self.pack_status.setProperty("noTranslate", True)
        self.pack_status.setVisible(False)
        v.addWidget(self.pack_status)
        self.pack_details = QWidget()                        # hidden until "Details" is pressed
        dv = QVBoxLayout(self.pack_details)
        dv.setContentsMargins(0, 2, 0, 0)
        dv.setSpacing(6)
        ph = label("New themes and special looks for streamers come as small packs – RetChat downloads them from "
                   "GitHub, no app update needed.", muted=True)
        ph.setWordWrap(True)
        dv.addWidget(ph)
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color:#2a3042;background:#2a3042;max-height:1px;border:none")
        dv.addWidget(sep)
        self.pack_list_box = QWidget()
        self.pack_list = QVBoxLayout(self.pack_list_box)
        self.pack_list.setContentsMargins(0, 0, 0, 0)
        self.pack_list.setSpacing(4)
        dv.addWidget(self.pack_list_box)
        self.pack_details.setVisible(False)
        v.addWidget(self.pack_details)
        self.pack_details_btn.toggled.connect(
            lambda on: (self.pack_details.setVisible(on),
                        self.pack_details_btn.setText(T("Details ▴") if on else T("Details ▾"))))
        page_v.addWidget(card)
        self.refresh_packs_ui()
        card, v, _h = section_card("✨ Big theme effects")
        self._burst_card = card
        btip = ("Effect and game themes: some messages get a big theme effect – Thunder strikes lightning, "
                "Matrix a code storm, Football scores a goal, PUBG drops a supply crate…")
        self.burst_cb = QCheckBox("Big effects on messages")
        self.burst_cb.setToolTip(btip)
        self.burst_cb.toggled.connect(lambda on: (self._set("theme_bursts_on", on), self.burst_box.setEnabled(on),
                                                  self._burst_chance_info()))
        v.addWidget(self.burst_cb)
        rb = QHBoxLayout()
        rb.addSpacing(12)
        rb.addWidget(label("For:"))
        self.burst_box = QComboBox()
        for k_, t_ in (("both", "VIP / mod / sub + random"), ("special", "VIP / mod / sub"),
                       ("random", "Random messages")):
            self.burst_box.addItem(t_, k_)
        self.burst_box.setToolTip(btip)
        self.burst_box.currentIndexChanged.connect(
            lambda i: (self._set("theme_bursts", self.burst_box.itemData(i) or "both"), self._burst_chance_info()))
        self.burst_box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.burst_box.setMinimumContentsLength(8)
        rb.addWidget(self.burst_box, 1)
        rb.addWidget(button("Test", self._test_burst, tip="Play the big effect of the theme now"))
        v.addLayout(rb)
        # a short guide: how likely a big effect is with the current choice
        self.burst_info = label("", muted=True)
        self.burst_info.setWordWrap(True)
        self.burst_info.setProperty("noTranslate", True)       # the text is already translated (T) when it is set
        rbi = QHBoxLayout()
        rbi.addSpacing(22)
        rbi.addWidget(self.burst_info, 1)
        v.addLayout(rbi)
        self.train_cb = QCheckBox("Theme rain now and then (footballs, hot dogs)")
        self.train_cb.setToolTip("Football and R3sTivE themes: drawn footballs / hot dogs rain down at random times. Uses the amount, "
                                 "whole-screen and OBS choices of Emoji rain.")
        self.train_cb.toggled.connect(lambda on: self._set("theme_rain", on))
        v.addWidget(self.train_cb)
        page_v.addWidget(self._burst_card)
        _col_card, v, _h = section_card("🖌 Colours and sizes")
        page_v.addWidget(_col_card)

        self.color_btns = {}
        for key, text in (("color_text", "Message colour"), ("color_user", "Name colour"),
                          ("bubble_bg", "Message background"), ("name_bg", "Name background"),
                          ("border_color", "Message border"),
                          ("bg", "Background colour")):
            b = QPushButton()
            b.setFixedSize(46, 26)
            b.clicked.connect(lambda _, k=key: self._pick_color(k))
            self.color_btns[key] = b
            row(text, b, stretch=False)

        def pct_slider(text, key, lo=0, hi=100, scale=100.0, unit="%"):
            sl = QSlider(Qt.Orientation.Horizontal)
            sl.setRange(lo, hi)
            val = label("", muted=True)
            val.setFixedWidth(46)
            sl.valueChanged.connect(lambda x: (val.setText(f"{x}{unit}"), self._set(key, x / scale if scale != 1 else x)))
            r = QHBoxLayout()
            l = label(text)
            l.setFixedWidth(112)
            r.addWidget(l)
            r.addWidget(sl, 1)
            r.addWidget(val)
            v.addLayout(r)
            return sl, val
        self.bub_sl, self.bub_lbl = pct_slider("Message opacity", "bubble_alpha")
        self.alpha_sl, self.alpha_lbl = pct_slider("Background opacity", "bg_alpha")
        self.fxa_sl, self.fxa_lbl = pct_slider("Animation opacity", "fx_alpha")
        self.fxa_sl.setToolTip("Effect, game and pack themes: how strong their animations are (falling code, lightning, "
                               "embers, characters …). Separate from the background – they stay at background 0.")
        self.ns_sl, self.ns_lbl = pct_slider("Name size", "name_scale", 50, 130)
        self.ns_sl.setToolTip("Size of the user name compared with the message text")
        self.rad_sl, self.rad_lbl = pct_slider("Corner roundness", "radius", 0, 30, 1, "px")
        self.bw_sl, self.bw_lbl = pct_slider("Border thickness", "border_width", 0, 6, 1, "px")
        v = page_v

        v = page("messages")
        import motion_page as _mp
        self.anim_box = QComboBox()
        self.anim_box.addItem("The theme's own (or slide in)", "auto")
        for k in motion.PRESET_ORDER:
            self.anim_box.addItem(_mp.PRESET_NAMES.get(k, k), "preset:" + k)
        self.anim_box.addItem("🎬 My animation (Motion section)", "custom")
        self.anim_box.setToolTip("How messages appear, move and leave. Make your own in the 🎬 Motion section.")
        self.anim_box.currentIndexChanged.connect(self._on_motion_box)
        row("Animation", self.anim_box)

        self.fade_spin = QSpinBox()
        self.fade_spin.setRange(0, 3600)
        self.fade_spin.setSuffix(" s")
        self.fade_spin.setSpecialValueText("never")
        self.fade_spin.setToolTip("Each message fades out this many seconds after it appears (0 = never)")
        self.fade_spin.valueChanged.connect(lambda x: self._set("fade_after", float(x)))
        row("Fade out after", self.fade_spin, stretch=False)
        self.fade_only_cb = QCheckBox("Fade only in the overlay and OBS")
        self.fade_only_cb.setToolTip("Keep all messages in the app window")
        self.fade_only_cb.toggled.connect(lambda on: self._set("fade_overlay_only", on))
        v.addWidget(self.fade_only_cb)

        # direction: two separate things – where a message sits (layout) and which way its words run (text)
        _msg_page = v
        dir_card, v, _h = section_card("Direction", "↔")
        _msg_page.addWidget(dir_card)
        self.side_box = QComboBox()
        self.side_box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        for k, t in (("left", "Left"), ("right", "Right"), ("auto", "Automatic (by each message's language)")):
            self.side_box.addItem(t, k)
        self.side_box.setToolTip("Where the profile picture, the name and the message box sit")
        self.side_box.currentIndexChanged.connect(lambda: self._set("side", self.side_box.currentData()))
        row("Message side", self.side_box)
        self.dir_box = QComboBox()
        self.dir_box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        for k, t in (("auto", "Automatic (by each message's language)"), ("rtl", "Right-to-left (Persian, Arabic)"),
                     ("ltr", "Left-to-right (English)")):
            self.dir_box.addItem(t, k)
        self.dir_box.setToolTip("Only which way the words of a message run – where it sits is set above")
        self.dir_box.currentIndexChanged.connect(lambda: self._set("direction", self.dir_box.currentData()))
        row("Text direction", self.dir_box)
        dir_hint = label("Message side: where the name and the message box sit. Text direction: which way the words "
                         "run – Persian right-to-left, English left-to-right. Each can be automatic on its own, e.g. "
                         "messages on the left with Persian text inside.", muted=True)
        dir_hint.setWordWrap(True)
        v.addWidget(dir_hint)
        v = _msg_page

        self.max_spin = QSpinBox()
        self.max_spin.setRange(1, 1000)
        self.max_spin.setToolTip("Only the newest this-many messages are shown, e.g. 5")
        self.max_spin.valueChanged.connect(lambda x: self._set("max_messages", x))
        row("Messages shown", self.max_spin, stretch=False)

        self.checks = {}
        for key, text in (("use_user_colors", "Use each viewer's name colour"),
                          ("show_platform", "Show platform icon"),
                          ("show_badges", "Show badges"),
                          ("show_time", "Show time"),
                          ("show_history", "Show messages sent before connecting"),
                          ("show_avatars", "Show profile pictures"),
                          ("highlight_triggers", "Glow on messages that count toward a trigger")):
            cb = QCheckBox(text)
            cb.toggled.connect(lambda on, k=key: self._set(k, on))
            self.checks[key] = cb
            v.addWidget(cb)
        self.anim_cb = QCheckBox("Animate GIF emotes")
        self.anim_cb.toggled.connect(lambda on: setattr(self.images, "animate", on))
        v.addWidget(self.anim_cb)

        self.pins.build_page(page("pin"), label)

        v = page("donation")
        dh = label("What a donation's card shows in the chat, the overlay and OBS – for every kind of donation: donation "
                   "sites, Super Chats, bits, Kicks and rubies.", muted=True)
        dh.setWordWrap(True)
        v.addWidget(dh)
        self.don_st = ChatStyle()
        self.don_view = ChatView(self.images, self.don_st)     # a sample card in the chat's own look
        self.don_view.setFixedHeight(112)
        self.don_view.setMinimumWidth(40)
        v.addWidget(self.don_view)
        self.don_cbs = {}
        for key_, text_, tip_ in (
                ("don_name", "Show the donor's name", "Off: the card says “Someone”"),
                ("don_amount", "Show the amount", "Off: the card only says that somebody donated"),
                ("don_text", "Show the donor's message", "Off: nobody can put words on your stream by donating")):
            c = QCheckBox(text_)
            c.setToolTip(tip_)
            c.toggled.connect(lambda on, k=key_: self._set_donation_card(k, on))
            self.don_cbs[key_] = c
            v.addWidget(c)
        dh = label("Triggers don't change: one that waits for a word in the message still starts when the message is "
                   "hidden. Which events show at all: Messages ▸ Events.", muted=True)
        dh.setWordWrap(True)
        v.addWidget(dh)

        v = page("rain")
        v.addWidget(label("Emoji rain", "h2"))
        self.rain_cb = QCheckBox("Rain a message's emoji / GIF over the chat")
        self.rain_cb.toggled.connect(lambda on: self._set("rain_enabled", on))
        v.addWidget(self.rain_cb)
        self.rain_trig_cb = QCheckBox("Only for messages that count toward a trigger")
        self.rain_trig_cb.toggled.connect(lambda on: self._set("rain_triggers_only", on))
        v.addWidget(self.rain_trig_cb)
        self.rain_cnt_spin, self.rain_win_spin = QSpinBox(), QSpinBox()
        for text_, sp_, lo_, hi_, key_, tip_ in (
                ("Same emoji in", self.rain_cnt_spin, 1, 500, "rain_count",
                 "How many messages must have the same emoji before it rains. A message counts once, even when it "
                 "repeats the emoji."),
                ("Within", self.rain_win_spin, 2, 3600, "rain_window",
                 "The messages must come within this time. After a rain the count starts from zero again.")):
            sp_.setRange(lo_, hi_)
            sp_.setToolTip(tip_)
            sp_.valueChanged.connect(lambda n, k=key_: (self._set(k, n), self._rain_count_hint()))
            row(text_, sp_, False)
        self.rain_cnt_spin.setSpecialValueText("1 – every emoji")
        self.rain_cnt_spin.setSuffix(" messages")
        self.rain_win_spin.setSuffix(" s")
        self.rain_cnt_lbl = label("", muted=True)
        self.rain_cnt_lbl.setWordWrap(True)
        self.rain_cnt_lbl.setProperty("noTranslate", True)
        v.addWidget(self.rain_cnt_lbl)
        self.rain_amt_sl, self.rain_amt_lbl = pct_slider("Amount", "rain_amount", 5, 120, 1, "")
        self.rain_cd_sl, self.rain_cd_lbl = pct_slider("Wait between rains", "rain_cooldown", 0, 60, 1, "s")
        rs = QHBoxLayout()
        self.rain_screen_cb = QCheckBox("Also rain over the whole screen")
        self.rain_screen_cb.setToolTip("Drops fall over your whole monitor, on top of every window (click-through).\n"
                                       "Works over games in borderless / windowed mode, not exclusive full screen.")
        self.rain_screen_cb.toggled.connect(lambda on: (self._set("rain_screen", on),
                                                        self.rain_mon_box.setEnabled(on)))
        rs.addWidget(self.rain_screen_cb)
        rs.addStretch()
        v.addLayout(rs)
        rs = QHBoxLayout()                           # monitor + test on their own line so the row fits
        rs.addSpacing(22)
        self.rain_mon_box = QComboBox()
        self.rain_mon_box.setProperty("noTranslate", True)
        for i_, scr in enumerate(QApplication.screens()):
            g_ = scr.geometry()
            self.rain_mon_box.addItem(f"{i_ + 1}: {g_.width()}×{g_.height()}", i_)
        self.rain_mon_box.currentIndexChanged.connect(
            lambda i: self._set("rain_screen_monitor", int(self.rain_mon_box.itemData(i) or 0)))
        rs.addWidget(self.rain_mon_box)
        rs.addWidget(button("Test", self._test_rain, tip="Drop a test rain now"))
        rs.addStretch()
        v.addLayout(rs)
        self.rain_obs_cb = QCheckBox("Rain on the OBS chat page too")
        self.rain_obs_cb.setToolTip("The OBS \"Rain + media\" page always rains")
        self.rain_obs_cb.toggled.connect(lambda on: (self._set("rain_obs_chat", on), self._obs_config()))
        v.addWidget(self.rain_obs_cb)

        v = page("viewers")
        v.addWidget(label("Viewer count", "h2"))
        vh = label("Live viewers of your connected channels. The total always counts every site; the site "
                   "ticks only choose which numbers are shown. For OBS use the "
                   "\"Viewers\" link in the OBS section below.", muted=True)
        vh.setWordWrap(True)
        v.addWidget(vh)
        v.addWidget(label("Where to show it:"))
        self.viewers_cb = QCheckBox("Above the chat in the app")
        self.viewers_cb.toggled.connect(lambda on: self._set("viewers_show", on))
        v.addWidget(self.viewers_cb)
        self.viewers_ov_cb = QCheckBox("In the chat overlay")
        self.viewers_ov_cb.toggled.connect(lambda on: self._set("viewers_overlay", on))
        v.addWidget(self.viewers_ov_cb)
        vwh = label("…and/or in separate viewer counters (button below). Pick any of them.", muted=True)
        vwh.setWordWrap(True)
        v.addWidget(vwh)
        self.viewers_total_cb = QCheckBox("Show the total of all sites")
        self.viewers_total_cb.toggled.connect(lambda on: self._set("viewers_total", on))
        v.addWidget(self.viewers_total_cb)
        self.viewers_sites_cb = QCheckBox("Show each site's number")
        self.viewers_sites_cb.toggled.connect(lambda on: (self._set("viewers_sites", on),
                                                          [c.setEnabled(on) for c in self.viewers_pf.values()]))
        v.addWidget(self.viewers_sites_cb)
        from PyQt6.QtWidgets import QGridLayout as _QG
        vr = _QG()                                   # 3 per row so every site fits in the sidebar
        vr.setContentsMargins(22, 0, 0, 0)
        vr.setHorizontalSpacing(10)
        vr.addWidget(label("Sites to show:"), 0, 0, 1, 3)
        self.viewers_pf = {}
        for n_, pf in enumerate(PLATFORMS):
            cb = QCheckBox(PLATFORM_NAMES.get(pf, pf.title()))
            cb.setProperty("noTranslate", True)
            cb.setIcon(QIcon(platform_icon(pf, 16)))
            cb.toggled.connect(lambda _on: self._set("viewers_platforms",
                                                     [k for k, c in self.viewers_pf.items() if c.isChecked()]))
            self.viewers_pf[pf] = cb
            vr.addWidget(cb, 1 + n_ // 3, n_ % 3)
        vr.setColumnStretch(3, 1)
        v.addLayout(vr)
        vw = QHBoxLayout()
        vw.addWidget(button("+  New viewer counter", lambda: self.new_viewer_window(),
                            tip="A floating viewer counter on top of every window. Drag it to move, "
                                "right-click it for its own options (total, sites, size, lock). Open as many as you like."))
        vw.addStretch()
        v.addLayout(vw)
        vw2 = QHBoxLayout()
        vw2.addWidget(button("Unlock counters", self.unlock_viewer_windows, "ghost",
                             "Make locked (click-through) viewer counters movable again"))
        vw2.addWidget(button("Close counters", self.close_viewer_windows, "ghost", "Close all viewer counters"))
        vw2.addStretch()
        v.addLayout(vw2)
        v.addWidget(label("Counter colours", "h2"))
        self.vfollow_cb = QCheckBox("Follow the chat theme")
        self.vfollow_cb.setToolTip("On: the counters take their colours from the chat theme (a theme can bring its own). "
                                   "Off: use the colours below, whatever the chat theme is.")
        self.vfollow_cb.toggled.connect(lambda on: (self._set("viewers_follow_theme", on), self._sync_look_widgets()))
        v.addWidget(self.vfollow_cb)
        self.vcolor_btns = {}
        for key, text in (("viewers_outline", "Outline"), ("viewers_fill", "Inside"), ("viewers_text", "Text"),
                          ("viewers_accent", "Total: colour 1"), ("viewers_accent2", "Total: colour 2"),
                          ("viewers_accent_text", "Total: text")):
            b = QPushButton()
            b.setFixedSize(46, 26)
            b.clicked.connect(lambda _, k=key: self._pick_color(k))
            self.vcolor_btns[key] = b
            row(text, b, stretch=False)
        vc = QHBoxLayout()
        vc.addWidget(button("Copy colours from the theme", self._viewer_colors_from_theme, "ghost",
                            "Start your own counter colours from what the current theme uses"))
        vc.addStretch()
        v.addLayout(vc)

        v = page("motion")
        self.motion_page = _mp.MotionPage(self)
        v.addWidget(self.motion_page)

        v = page("messages")
        v.addSpacing(8)
        v.addWidget(label("Shape", "h2"))
        self.shape_box = QComboBox()
        self.shape_box.addItem("The theme's shape", "theme")
        self.shape_box.addItem("My shape (below)", "custom")
        self.shape_box.setToolTip("Use the shape the theme brings, or your own corners, slant, sizes and picture shape")
        self.shape_box.currentIndexChanged.connect(lambda: (self._set("shape_source", self.shape_box.currentData()),
                                                            self._sync_look_widgets()))
        row("Message shape", self.shape_box)
        self.corner_box = QComboBox()
        for k, t in (("round", "Round"), ("cut", "Cut (angled)"), ("notch", "Notch"), ("square", "Square"),
                     ("scoop", "Scoop (curved in)")):
            self.corner_box.addItem(t, k)
        self.corner_box.setToolTip("The corner size is “Corner roundness” in the Style section")
        self.corner_box.currentIndexChanged.connect(lambda: self._set("shape_corner", self.corner_box.currentData()))
        row("Corners", self.corner_box)
        self.slant_sl, self.slant_lbl = pct_slider("Slant", "shape_slant", -20, 20, 1, "px")
        self.pad_sl, self.pad_lbl = pct_slider("Padding", "shape_pad", 50, 200)
        self.tabh_sl, self.tabh_lbl = pct_slider("Name tab height", "shape_tab", 50, 250)
        self.avshape_box = QComboBox()
        for k, t in (("circle", "Circle"), ("rounded", "Rounded square"), ("square", "Square"), ("hexagon", "Hexagon"),
                     ("diamond", "Diamond"), ("octagon", "Octagon"), ("none", "No picture")):
            self.avshape_box.addItem(t, k)
        self.avshape_box.currentIndexChanged.connect(lambda: self._set("avatar_shape", self.avshape_box.currentData()))
        row("Picture shape", self.avshape_box)
        self.avsz_sl, self.avsz_lbl = pct_slider("Picture size", "avatar_scale", 50, 200)
        self.gap_sl, self.gap_lbl = pct_slider("Space between", "line_gap", 0, 30, 1, "px")
        v.addSpacing(8)
        v.addWidget(label("Events", "h2"))
        eh = label("Channel point redeems, follows, subs, gifted subs, donations and tips, raids and announcements "
                   "show as a coloured card in the chat, the overlay and OBS.", muted=True)
        eh.setWordWrap(True)
        v.addWidget(eh)
        self.events_cb = QCheckBox("Show events in the chat")
        self.events_cb.toggled.connect(lambda on: (self._set("show_events", on),
                                                   [c.setEnabled(on) for c in self.event_cbs.values()],
                                                   self.events_bot_cb.setEnabled(on)))
        v.addWidget(self.events_cb)
        from PyQt6.QtWidgets import QGridLayout as _QGE
        eg = _QGE()
        eg.setContentsMargins(12, 0, 0, 0)
        eg.setHorizontalSpacing(6)
        self.event_cbs = {}
        for n_, (kind, ico, text, _col) in enumerate(EVENT_KINDS):
            c = QCheckBox(f"{ico} {T(text)}")
            c.setProperty("noTranslate", True)
            c.toggled.connect(lambda _on: self._set("event_kinds", [k for k, c_ in self.event_cbs.items()
                                                                    if c_.isChecked()]))
            self.event_cbs[kind] = c
            eg.addWidget(c, n_ // 2, n_ % 2)
        v.addLayout(eg)
        self.events_bot_cb = QCheckBox("Show bot announcements as events")
        self.events_bot_cb.setToolTip("For example KickBot's or BotRix's \"Thanks for the follow @name\" – Kick only "
                                      "tells chat about follows through bots. Shown even while bot messages are hidden.")
        self.events_bot_cb.toggled.connect(lambda on: self._set("events_from_bots", on))
        v.addWidget(self.events_bot_cb)
        v.addSpacing(8)
        v.addWidget(label("Special effects", "h2"))
        fx_hint = label("Subscribers, VIPs and OG users can get an effect on their messages. Pick one per site.",
                        muted=True)
        fx_hint.setWordWrap(True)
        v.addWidget(fx_hint)
        from PyQt6.QtWidgets import QGridLayout
        fxg = QGridLayout()
        fxg.setHorizontalSpacing(6)
        fxg.setVerticalSpacing(4)
        for col, title in enumerate(("Sub", "VIP", "OG"), start=1):
            fxg.addWidget(label(title, muted=True), 0, col, Qt.AlignmentFlag.AlignCenter)
        self.fx_boxes = {}
        for r_, plat in enumerate(PLATFORMS, start=1):
            ic = QLabel()
            ic.setPixmap(platform_icon(plat, 20))
            ic.setToolTip(PLATFORM_NAMES[plat])
            fxg.addWidget(ic, r_, 0)
            for col, role in enumerate(FX_ROLES, start=1):
                if role == "og" and plat not in ("kick", "onefa"):
                    fxg.addWidget(label("–", muted=True), r_, col, Qt.AlignmentFlag.AlignCenter)
                    continue
                cb = QComboBox()
                cb.setObjectName("small")
                for code, text in FX_LABELS:
                    cb.addItem(text, code)
                cb.currentIndexChanged.connect(lambda _, p_=plat, ro=role, c_=cb: self._set_fx(p_, ro, c_.currentData()))
                fxg.addWidget(cb, r_, col)
                self.fx_boxes[(plat, role)] = cb
        v.addLayout(fxg)
        v.addSpacing(8)

        v = page("bots")
        v.addWidget(label("Bots", "h2"))
        bh = label("Messages from bots (Nightbot, StreamElements, RestreamBot…) are hidden from the chat, the overlay "
                   "and OBS, and never count toward triggers. Every stream has its own bots: right-click a message "
                   "in the chat ▸ \"Mark as a bot\" to add its name here – saved with its site (e.g. kick:@Restream), "
                   "so it is a bot only there. A name without a site is a bot on every site.", muted=True)
        bh.setWordWrap(True)
        v.addWidget(bh)
        cb = QCheckBox("Show bot messages")
        cb.setToolTip("Off (recommended): bot messages are hidden")
        cb.toggled.connect(lambda on: self._set("show_bots", on))
        self.checks["show_bots"] = cb
        v.addWidget(cb)
        self.bot_count_lbl = label("", "h3")
        v.addWidget(self.bot_count_lbl)
        self.bot_list = NameList("Add a bot name…", "No bot names yet.")
        self.bot_list.set_names(DEFAULT_BOTS)
        self.bot_list.changed.connect(self._bots_changed)
        v.addWidget(self.bot_list)
        br = QHBoxLayout()
        br.addWidget(button("Reset to the default list", lambda: self.bot_list.set_names(DEFAULT_BOTS, emit=True),
                            "ghost", "Nightbot, StreamElements, Streamlabs, RestreamBot and other common bots"))
        br.addStretch()
        v.addLayout(br)
        ah = label("Names of 7 or more letters ending in \"bot\" are treated as bots too.", muted=True)
        ah.setWordWrap(True)
        v.addWidget(ah)
        v.addSpacing(6)
        v.addWidget(label("Not bots", "h3"))
        nh = label("These names are always shown, even if their name ends in \"bot\" or the site marks them as a bot. "
                   "Right-click a message ▸ \"… is not a bot\" adds a name here.", muted=True)
        nh.setWordWrap(True)
        v.addWidget(nh)
        self.not_bot_list = NameList("Add a name…", "Nobody here.", min_h=90)
        self.not_bot_list.changed.connect(self._bots_changed)
        v.addWidget(self.not_bot_list)
        self._bots_changed(save=False)

        v = page("triggers")
        v.addWidget(label("Progress bars", "h2"))
        hint_ = label("These are for all bars. One trigger's own colour, size and where its bar shows are set in its "
                      "editor (Triggers ▸ Edit), or for a whole group with the group's Edit.", muted=True)
        hint_.setWordWrap(True)
        v.addWidget(hint_)

        def slider_row(text, lo, hi, key, unit="px"):
            sl = QSlider(Qt.Orientation.Horizontal)
            sl.setRange(lo, hi)
            val = label("", muted=True)
            val.setFixedWidth(46)
            sl.valueChanged.connect(lambda x: (val.setText(f"{x}{unit}"), self._set(key, x)))
            r = QHBoxLayout()
            l = label(text)
            l.setFixedWidth(112)
            r.addWidget(l)
            r.addWidget(sl, 1)
            r.addWidget(val)
            v.addLayout(r)
            return sl, val
        self.bars_theme_cb = QCheckBox("Bars follow the chat theme")
        self.bars_theme_cb.setToolTip("On: the trigger bars get the theme's colours, texture and shape." + chr(10) +
                                      "Off: each bar uses the colour set in its trigger.")
        self.bars_theme_cb.toggled.connect(lambda on: self._set("bars_follow_theme", on))
        v.addWidget(self.bars_theme_cb)
        self.barh_sl, self.barh_lbl = slider_row("Bar height", 6, 60, "bar_height")
        self.barf_sl, self.barf_lbl = slider_row("Bar text size", 8, 32, "bar_font")
        self.barg_sl, self.barg_lbl = slider_row("Bar spacing", 0, 40, "bar_gap")
        self.barg_sl.setToolTip(T("Smaller = the bars sit closer together (0 = touching)"))

        v.addSpacing(8)
        v.addWidget(label("Countdown", "h2"))
        hint_ = label("While a trigger blocks a key, the keyboard or the mouse – or is about to shut down the PC – the "
                      "seconds that are left show on your screen, in your theme's colours. Clicks go through it.", muted=True)
        hint_.setWordWrap(True)
        v.addWidget(hint_)
        self.timer_cb = QCheckBox("Show the countdown on the screen")
        self.timer_cb.setToolTip("Works over games in borderless / windowed mode, not exclusive full screen.")
        self.timer_cb.toggled.connect(self._on_timer_show)
        v.addWidget(self.timer_cb)
        self.timer_lbl_cb = QCheckBox("Say what is blocked")
        self.timer_lbl_cb.toggled.connect(lambda on: self._set("timer_label", on))
        v.addWidget(self.timer_lbl_cb)
        self.timer_who_cb = QCheckBox("Say who set it off")
        self.timer_who_cb.setToolTip("The name of the last viewer who filled the trigger, or of the donor. A donor's name "
                                     "stays hidden when Appearance ▸ Donation card hides it.")
        self.timer_who_cb.toggled.connect(lambda on: self._set("timer_who", on))
        v.addWidget(self.timer_who_cb)
        self.timer_anim_cb = QCheckBox("Animation beside it")
        self.timer_anim_cb.setToolTip("A little keyboard in chains, a mouse in a cage … In a theme with its own character, the character comes "
                                      "running and tries to free it.")
        self.timer_anim_cb.toggled.connect(lambda on: self._set("timer_anim", on))
        v.addWidget(self.timer_anim_cb)

        def box_row(text, items, key):
            box = QComboBox()
            for k_, t_ in items:
                box.addItem(t_, k_)
            box.currentIndexChanged.connect(lambda _i: self._set(key, box.currentData()))
            row(text, box)
            return box
        self.timer_look_box = box_row("Look", TIMER_LOOKS.items(), "timer_look")
        self.timer_pos_box = box_row("Position", TIMER_PLACES.items(), "timer_pos")
        self.timer_mon_box = box_row("Monitor", [(i_, f"{i_ + 1}: {g_.width()}×{g_.height()}") for i_, g_ in
                                                 enumerate(x.geometry() for x in QApplication.screens())], "timer_monitor")
        self.timer_mon_box.setProperty("noTranslate", True)
        self.timer_sl, self.timer_sl_lbl = slider_row("Size", 50, 200, "timer_scale", "%")
        self.timer_test = button("▶  Show an example (10 s)", self.test_countdown, None,
                                 "Only the countdown – nothing is blocked. Click again for the next one: keyboard, mouse, keys.")
        v.addWidget(self.timer_test)

        v = page("backup")
        v.addWidget(label("Backup", "h2"))
        bk = label("RetChat saves your settings on this PC by itself. It also keeps a copy of them every day in a "
                   "backup folder (the last 7 days), so they can come back if the settings file is ever deleted. "
                   "Export them to keep a copy anywhere you like (a USB stick, the cloud, another PC).", muted=True)
        bk.setWordWrap(True)
        v.addWidget(bk)
        er = QHBoxLayout()
        er.addWidget(button("📤  Export settings…", self.export_settings, "primary",
                            "Save your settings (all of them or only some parts) to a file"))
        er.addWidget(button("📥  Import settings…", self.import_settings, None,
                            "Load settings from an exported file or a backup"))
        er.addStretch()
        v.addLayout(er)
        er2 = QHBoxLayout()
        er2.addWidget(button("📁  Open backup folder", self.open_backup_folder, "ghost"))
        er2.addWidget(button("Change folder…", self.change_backup_folder, "ghost",
                             "Keep the daily copies somewhere else, e.g. another drive or a cloud folder"))
        er2.addStretch()
        v.addLayout(er2)
        self.backup_lbl = label("", muted=True)
        self.backup_lbl.setWordWrap(True)
        self.backup_lbl.setProperty("noTranslate", True)
        v.addWidget(self.backup_lbl)
        v.addSpacing(10)
        v.addWidget(label("Updates", "h2"))
        self.upd_cb = QCheckBox("Check for updates when RetChat starts")
        self.upd_cb.setToolTip("Asks GitHub once at start whether a newer RetChat is out (no personal data is sent)")
        self.upd_cb.toggled.connect(lambda on: (setattr(self, "check_updates", on), self.save_settings()))
        v.addWidget(self.upd_cb)
        self.packs_cb = QCheckBox("Check for new themes when RetChat starts")
        self.packs_cb.setToolTip("Asks GitHub once at start whether new themes or looks are out (no personal data is sent)")
        self.packs_cb.toggled.connect(lambda on: (setattr(self, "check_packs_on", on), self.save_settings()))
        v.addWidget(self.packs_cb)
        ur = QHBoxLayout()
        ur.addWidget(button("Check now", lambda: self.start_update_check(manual=True)))
        self.upd_status = label(T("You have version {v}.").format(v=VERSION), muted=True)
        self.upd_status.setWordWrap(True)
        ur.addWidget(self.upd_status, 1)
        v.addLayout(ur)
        for key_, lay_ in pages.items():                     # every page in framed sections, like the Style page
            if key_ != "motion":
                self._card_page(key_, lay_)
        for lay_ in pages.values():
            lay_.addStretch()
        self.show_look_section("style")
        # keep every row inside the sidebar: drop-downs may shrink and show "…" instead of widening the page
        for cb_ in w.findChildren(QComboBox):
            if cb_.sizeAdjustPolicy() != QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon:
                cb_.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
                cb_.setMinimumContentsLength(6)
        self.rain_mon_box.setMinimumContentsLength(12)          # "1: 3440×1440" stays readable
        for cb_ in self.fx_boxes.values():                       # Special effects: three per row must fit
            cb_.setMinimumContentsLength(3)
            cb_.setMinimumWidth(56)
        return w

    # ── appearance ────────────────────────────────────────────────────────────
    def _sync_look_widgets(self):
        st = self.style_
        extra = (self.layout_box, self.bub_sl, self.ns_sl, self.rad_sl, self.bw_sl, self.anim_box, self.fade_spin,
                 self.shape_box, self.corner_box, self.slant_sl, self.pad_sl, self.tabh_sl, self.avshape_box,
                 self.avsz_sl, self.gap_sl, self.vfollow_cb,
                 self.rain_cb, self.rain_trig_cb,
                 self.rain_cnt_spin, self.rain_win_spin, self.rain_amt_sl, self.rain_cd_sl, self.rain_screen_cb, self.rain_mon_box, self.rain_obs_cb, self.glass_cb,
                 self.viewers_cb, self.viewers_ov_cb, self.viewers_total_cb, self.viewers_sites_cb,
                 *self.viewers_pf.values(), self.burst_box, self.burst_cb, self.train_cb,
                 self.events_cb, self.events_bot_cb, *self.event_cbs.values())
        for w in (self.font_box, self.size_sl, self.alpha_sl, self.dir_box, self.side_box, self.max_spin,
                  *extra, *self.checks.values()):
            w.blockSignals(True)
        self.layout_box.setCurrentIndex(max(0, self.layout_box.findData(st.layout)))
        self.bub_sl.setValue(int(st.bubble_alpha * 100))
        self.bub_lbl.setText(f"{int(st.bubble_alpha * 100)}%")
        self.rad_sl.setValue(st.radius)
        self.rad_lbl.setText(f"{st.radius}px")
        self.rain_cb.setChecked(st.rain_enabled)
        self.rain_trig_cb.setChecked(st.rain_triggers_only)
        self.rain_cnt_spin.setValue(st.rain_count)
        self.rain_win_spin.setValue(st.rain_window)
        self._rain_count_hint()
        self.rain_amt_sl.setValue(st.rain_amount)
        self.rain_amt_lbl.setText(str(st.rain_amount))
        self.rain_cd_sl.setValue(int(st.rain_cooldown))
        self.rain_cd_lbl.setText(f"{int(st.rain_cooldown)}s")
        self.rain_screen_cb.setChecked(st.rain_screen)
        self.rain_mon_box.setEnabled(st.rain_screen)
        self.rain_mon_box.setCurrentIndex(max(0, self.rain_mon_box.findData(st.rain_screen_monitor)))
        self.rain_obs_cb.setChecked(st.rain_obs_chat)
        if hasattr(self, "glass_cb"):
            self.glass_cb.setChecked(st.glass_bend)
        self.viewers_cb.setChecked(st.viewers_show)
        self.viewers_ov_cb.setChecked(st.viewers_overlay)
        self.burst_box.setCurrentIndex(max(0, self.burst_box.findData(st.theme_bursts)))
        self.burst_cb.setChecked(st.theme_bursts_on)
        for k_, c_ in self.don_cbs.items():
            c_.setChecked(getattr(st, k_))
        self._donation_sample()
        self.pins.sync()
        self.events_cb.setChecked(st.show_events)
        self.events_bot_cb.setChecked(st.events_from_bots)
        self.events_bot_cb.setEnabled(st.show_events)
        for k_, c_ in self.event_cbs.items():
            c_.setChecked(k_ in (st.event_kinds or []))
            c_.setEnabled(st.show_events)
        self.burst_box.setEnabled(st.theme_bursts_on)
        self._burst_chance_info()
        self.train_cb.setChecked(st.theme_rain)
        self.viewers_total_cb.setChecked(st.viewers_total)
        self.viewers_sites_cb.setChecked(st.viewers_sites)
        for pf, cb in self.viewers_pf.items():
            cb.setChecked(pf in st.viewers_platforms)
            cb.setEnabled(st.viewers_sites)
        self.bw_sl.setValue(st.border_width)
        self.bw_lbl.setText(f"{st.border_width}px")
        self._sync_motion_box()
        self.shape_box.setCurrentIndex(max(0, self.shape_box.findData(st.shape_source)))
        self.corner_box.setCurrentIndex(max(0, self.corner_box.findData(st.shape_corner)))
        self.avshape_box.setCurrentIndex(max(0, self.avshape_box.findData(st.avatar_shape)))
        for sl, lb, val, unit in ((self.slant_sl, self.slant_lbl, st.shape_slant, "px"),
                                  (self.pad_sl, self.pad_lbl, int(round(st.shape_pad * 100)), "%"),
                                  (self.tabh_sl, self.tabh_lbl, int(round(st.shape_tab * 100)), "%"),
                                  (self.avsz_sl, self.avsz_lbl, int(round(st.avatar_scale * 100)), "%"),
                                  (self.gap_sl, self.gap_lbl, st.line_gap, "px")):
            sl.setValue(int(val))
            lb.setText(f"{int(val)}{unit}")
        own = st.shape_source == "custom"
        for w_ in (self.corner_box, self.slant_sl, self.pad_sl, self.tabh_sl, self.avshape_box, self.avsz_sl):
            w_.setEnabled(own)
        self.vfollow_cb.setChecked(st.viewers_follow_theme)
        for k_, b_ in self.vcolor_btns.items():
            b_.setStyleSheet(f"background:{getattr(st, k_)}; border:1px solid #3a4158; border-radius:6px;")
            b_.setEnabled(not st.viewers_follow_theme)
        self.fade_spin.setValue(int(st.fade_after))
        self.fade_only_cb.blockSignals(True)
        self.fade_only_cb.setChecked(st.fade_overlay_only)
        self.fade_only_cb.blockSignals(False)
        self.ns_sl.setValue(int(round(st.name_scale * 100)))
        self.ns_lbl.setText(f"{int(round(st.name_scale * 100))}%")
        self._sync_trigger_look()
        self.font_box.setCurrentFont(QFont(st.font_family))
        self.size_sl.setValue(st.font_size)
        self.size_lbl.setText(f"{st.font_size}px")
        self.alpha_sl.setValue(int(st.bg_alpha * 100))
        self.alpha_lbl.setText(f"{int(st.bg_alpha * 100)}%")
        self.fxa_sl.blockSignals(True)
        self.fxa_sl.setValue(int(round(st.fx_alpha * 100)))
        self.fxa_sl.blockSignals(False)
        self.fxa_lbl.setText(f"{int(round(st.fx_alpha * 100))}%")
        self.dir_box.setCurrentIndex(max(0, self.dir_box.findData(st.direction)))
        self.side_box.setCurrentIndex(max(0, self.side_box.findData(st.side)))
        self.max_spin.setValue(st.max_messages)
        for k, cb in self.checks.items():
            cb.setChecked(getattr(st, k))
        for w in (self.font_box, self.size_sl, self.alpha_sl, self.dir_box, self.side_box, self.max_spin,
                  *extra, *self.checks.values()):
            w.blockSignals(False)
        for k, b in self.color_btns.items():
            b.setStyleSheet(f"background:{getattr(st, k)}; border:1px solid #3a4158; border-radius:6px;")
        for (plat, role), cb in self.fx_boxes.items():
            cb.blockSignals(True)
            cb.setCurrentIndex(max(0, cb.findData((st.effects or {}).get(plat, {}).get(role, "none"))))
            cb.blockSignals(False)

    def _set(self, key, value):
        setattr(self.style_, key, value)
        if not hasattr(self, "_restyle"):
            self._restyle = QTimer(self)
            self._restyle.setSingleShot(True)
            self._restyle.timeout.connect(self._apply_style)
        self._restyle.start(150)

    def _set_donation_card(self, key: str, on: bool):
        """Name, amount or message of a donation: also on the cards that are already in the chat and on the stream."""
        if getattr(self.style_, key) == on:
            return
        self._set(key, on)
        self._donation_sample()
        if self.obs_cb.isChecked():
            self.obs.publish("cards", [{"id": f"{m.get('source', '')}|{m.get('id', '')}", "event": self._obs_event(m)}
                                       for m in self.messages if m.get("event") == "donate"])

    def _donation_sample(self):
        """The sample card on Appearance ▸ Donation card."""
        st = copy.copy(self.style_)
        st.fade_after, st.max_messages, st.bg_alpha = 0.0, 1, max(0.6, st.bg_alpha)
        st.rain_enabled = st.theme_rain = st.theme_bursts_on = False
        st.show_events, st.event_kinds, st.show_history = True, ["donate"], True
        self.don_st.__dict__.update(st.__dict__)
        self.don_view.apply_style()
        self.don_view.clear_chat()
        self.don_view.add_message({
            "id": "don-sample", "source": "demo", "platform": "donofa", "channel": "", "username": T("Ali"), "event": "donate",
            "ev": {"provider": "donofa", "toman": 50_000, "note": T("Good luck!")}, "text": "", "parts": [], "badges": [],
            "role": ["regular"], "user_key": "demo:ali", "color": None, "avatar": None, "proxy": "", "reply": None,
            "bot": False, "history": True, "ts": time.time()})

    def _bar_look(self):
        """(spec, texture, palette) of the trigger bars – the chat theme's look (None when they don't follow it) and
        its bar colours (for triggers set to "the theme's colour")."""
        look = bar_look.spec(self.style_)
        return look, (bar_look.texture_image(look, self.style_) if look else None), bar_look.theme_palette(self.style_)

    def _glass_link(self):
        """Liquid Glass on the OBS page: ask OBS for the picture under the chat while such a theme is on."""
        st, on = self.style_, hasattr(self, "obs_cb") and self.obs_cb.isChecked()
        kind = glass.mode(st)
        live = kind if on and st.glass_bend else None
        self.obs.link.want(live, st.glass_source)
        if live is None and hasattr(self, "glass_status"):
            self.on_glass_status("off", "", [])
        if hasattr(self, "glass_card"):
            self.glass_card.setVisible(kind is not None)

    def on_glass_status(self, code: str, name: str, names: list):
        text, good = GLASS_STATUS.get(code, ("", False))
        self.glass_status.setText(T(text).format(name=name))
        self.glass_status.setStyleSheet(f"color:{theme.GREEN if good else theme.MUTED}; font-size:12px;")
        pick, cb = self.style_.glass_source, self.glass_src
        want = [""] + [n for n in names if n] + ([pick] if pick and pick not in names else [])
        if [cb.itemData(i) for i in range(cb.count())] != want:
            cb.blockSignals(True)
            cb.clear()
            for n in want:
                cb.addItem(n or T("Automatic (the source under the chat)"), n)
            cb.setCurrentIndex(max(0, cb.findData(pick)))
            cb.blockSignals(False)

    def _apply_style(self):
        self.view.apply_style()
        self.progress.set_size(self.style_.bar_height, self.style_.bar_font, self.style_.bar_gap)
        self.progress.set_look(*self._bar_look())
        self.countdown.set_style(self.style_)
        if self.overlay:
            self.overlay.view.apply_style()
            self.overlay.progress.set_size(self.style_.bar_height, self.style_.bar_font, self.style_.bar_gap)
            self.overlay.progress.set_look(*self._bar_look())
            self.overlay.viewer_bar.set_theme(self.style_)
            self.overlay.glass.refresh()
        self.viewer_bar.set_theme(self.style_)
        for w in self.viewer_windows:
            w.set_theme(self.style_)
        if getattr(self, "_look_section", "") == "donation":
            self._donation_sample()
        self.pins.restyle()
        self._obs_config()
        self._glass_link()
        self._obs_progress()                         # bars set to the theme's colour change with the theme
        if hasattr(self, "games"):
            self.games.restyle()                     # the game box follows the theme too (Games ▸ Follow the chat theme)
        pal_, vis_ = bar_look.theme_palette(self.style_), self.visible_bars("app") or self.visible_bars("obs")
        for r_ in getattr(self, "brows", []):
            r_.theme_color = pal_[(vis_.index(r_.b) if r_.b in vis_ else 0) % len(pal_)]
            r_.refresh()
        self._refresh_viewers()

    # ── OBS browser source ────────────────────────────────────────────────────
    def _render_icons(self) -> Dict[str, bytes]:
        from PyQt6.QtCore import QBuffer, QIODevice
        out = {}
        for kind in all_badge_kinds():
            pm = badge_icon(kind, 36)
            buf = QBuffer()
            buf.open(QIODevice.OpenModeFlag.WriteOnly)
            pm.toImage().save(buf, "PNG")
            out[kind] = bytes(buf.data())
        return out

    def _refresh_obs_links(self):
        host = (self.obs_ip.currentText().strip() or "127.0.0.1") if self.obs_lan.isChecked() else "127.0.0.1"
        base = f"http://{host}:{self.obs_port.value()}/"
        for url, q in self.obs_links.values():
            url.setText(base + q)
            url.setCursorPosition(0)            # show the start of the link, not the end
        if hasattr(self, "alerts"):
            self.alerts.show_link(self.obs_links["donate"][0].text())
        if self.obs_ip.lineEdit():
            self.obs_ip.lineEdit().setCursorPosition(0)

    def _on_obs_lan(self, on: bool):
        for w_ in self.obs_lan_row:
            w_.setEnabled(on)
        if on and self.obs_ip.count() == 0:
            self.obs_ip.addItems(lan_ips())
        self._refresh_obs_links()
        if self.obs_cb.isChecked():
            self.toggle_obs(True)                  # restart on the new interface

    def open_firewall(self):
        """Ask Windows (UAC prompt) to allow incoming connections on the OBS port."""
        import ctypes
        port = self.obs_port.value()
        args = (f'advfirewall firewall add rule name="RetChat OBS {port}" dir=in action=allow '
                f'protocol=TCP localport={port} profile=private,domain')
        try:
            rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", "netsh", args, None, 0)
        except Exception:
            rc = 0
        if rc > 32:
            self.obs_status.setText(T("✓ Firewall rule added for port {port} (private networks). "
                                      "Now open the link on the OBS PC.").format(port=port))
            self.obs_status.setStyleSheet(f"color:{theme.GREEN}; font-size:12px;")
        else:
            self.obs_status.setText(T("✗ Firewall rule not added (permission was declined)."))
            self.obs_status.setStyleSheet("color:#ff8a8a; font-size:12px;")

    def toggle_obs(self, on: bool):
        self._refresh_obs_links()
        if on:
            self.obs_status.setText(T("Starting…"))
            self.obs.start(self.obs_port.value(), lambda ok, msg: self.bridge.obs_result.emit(ok, msg),
                           lan=self.obs_lan.isChecked())
        else:
            self.obs.stop()
            self.obs_status.setText(T("Off."))
            self._glass_link()

    def on_obs_result(self, ok: bool, msg: str):
        if ok:
            if self.obs.lan:
                self.obs_status.setText(T(
                    "✓ Running on your network. On the OBS PC: Sources ▸ + ▸ Browser ▸ paste a URL above. "
                    "If it doesn't load there, click 'Open firewall' and make sure both PCs are on "
                    "the same network (Windows network type: Private)."))
            else:
                self.obs_status.setText(T("✓ Running – in OBS: Sources ▸ + ▸ Browser ▸ paste a URL above "
                                          "(width 400, height 600 works well). Add &fade=30 to hide old messages."))
            self.obs_status.setStyleSheet(f"color:{theme.GREEN}; font-size:12px;")
            self._obs_config()
            self._glass_link()
            self._obs_progress()
            for m in list(self.messages)[-60:]:
                if self.view.visible(m):
                    self.obs.publish("msg", self._obs_msg(m))
        else:
            self.obs_status.setText("✗ " + msg)
            self.obs_status.setStyleSheet("color:#ff8a8a; font-size:12px;")
            self.obs_cb.blockSignals(True)
            self.obs_cb.setChecked(False)
            self.obs_cb.blockSignals(False)

    def _obs_on(self) -> bool:
        return self.obs_cb.isChecked() and self.obs.port is not None

    @staticmethod
    def _obs_pack_look(kind) -> dict:
        """For a pack user look: the look itself + its pack id (the OBS page draws it, pictures from /packs/…)."""
        got = packs.look_of(kind) if packs.is_pack_fx(kind) else None
        return {"sp_look": got[1], "sp_pack": got[0]["id"]} if got else {}

    def _obs_config(self):
        if not hasattr(self, "obs_cb") or not self.obs_cb.isChecked():
            return
        st = self.style_
        c = QColor(st.bg)
        cfg = {k: getattr(st, k) for k in ("font_family", "font_size", "color_text", "color_user",
                                           "show_platform", "show_badges", "max_messages",
                                           "bar_height", "bar_font", "bar_gap", "bars_follow_theme")}
        cfg["bg_rgba"] = f"rgba({c.red()},{c.green()},{c.blue()},{st.bg_alpha:.2f})"
        bc = QColor(st.bubble_bg)
        cfg["bubble_rgba"] = f"rgba({bc.red()},{bc.green()},{bc.blue()},{st.bubble_alpha:.2f})"
        cfg.update(layout=st.layout, radius=st.radius, show_time=st.show_time, anim_in=st.anim_in,
                   fade_after=st.fade_after, border_width=st.border_width, border_color=st.border_color,
                   name_scale=st.name_scale, show_avatars=st.show_avatars, rain_in_chat=st.rain_obs_chat,
                   theme_fx=st.theme_fx, font_family=st.family(), bg_alpha=st.bg_alpha, lang=i18n.LANG,
                   fx_alpha=st.fx_alpha)
        pk = packs.pack_of_fx(st.theme_fx)                   # a downloaded pack theme: send its description
        cfg["pack"] = {"id": pk["id"], "theme": pk["theme"]} if pk and pk.get("theme") else None
        cfg["motion"] = motion.to_js(motion.resolve(st, pr_motion(st.theme_fx) or theme_look.motion(st)))   # checked JS
        cfg["shape"] = msg_shape.to_js(msg_shape.from_style(st) if st.shape_source == "custom"
                                       else pr_shape(st.theme_fx) or theme_look.shape(st))
        evs = theme_look.event_spec(st)
        cfg["evkind"] = {} if evs.get("texture") or glass.is_glass(st) else theme_tex.kind_css(evs)   # a texture per event kind (like the app)
        cfg["evcard"] = theme_look.css(evs, "none" if cfg["evkind"] else "")     # this theme's event card
        cfg["msgtex"] = theme_tex.css_for(st, msg_alpha(st))          # this theme's own message texture
        cfg["msgtab"] = theme_tex.css_tab_for(st, msg_alpha(st))      # …and its name-tab texture, if it has one
        cfg["glass"] = glass.mode(st)                                 # iOS-style glass: "clear" / "frost" / None
        cfg["msg_alpha"] = msg_alpha(st)                              # "Message opacity": the whole message but its text
        cfg["bars"] = bar_look.css(st)                                # trigger bars in the theme's look (None = off)
        try:                                                          # the game box in the theme's look (None = classic)
            cfg["game"] = game_look.css(st) if self.games.gm.settings.get("follow_theme", True) else None
        except Exception:
            cfg["game"] = None
        nc = QColor(st.name_bg)
        cfg["name_rgba"] = f"rgba({nc.red()},{nc.green()},{nc.blue()},{st.bubble_alpha:.2f})"
        cfg["pin"] = self.pins.obs_config()
        self.obs.publish("config", cfg)
        self.pins.publish()

    def _obs_event(self, m: dict) -> dict:
        lk = event_look(m, self.style_)
        ev = {k: lk.get(k, "") for k in ("kind", "icon", "user", "rest", "note", "img")}
        ev["color"] = theme_look.kind_color(theme_look.event_spec(self.style_), lk["kind"], lk["color"])
        return ev

    def _obs_msg(self, m: dict) -> dict:
        st = self.style_
        ev = self._obs_event(m) if m.get("event") else None
        if m.get("event") == "donate":                  # what the card hides doesn't leave the app at all
            m = {**m, "username": ev["user"], "text": "", "parts": [{"type": "text", "text": ""}],
                 "user_key": m.get("user_key") if st.don_name else ""}
        return {
            "id": f"{m.get('source', '')}|{m.get('id', '')}",
            "event": ev,
            "username": m.get("username", "?"),
            "color": game_themes.tab_name_color(
                st.theme_fx, _readable(m.get("color"), st.color_user) if st.use_user_colors else st.color_user,
                st.name_bg) if st.layout == "bubbles" else
            (_readable(m.get("color"), st.color_user) if st.use_user_colors else st.color_user),
            **({"color": own} if (own := special_users.name_color(special_for(m))) and not packs.is_pack_fx(special_for(m)) else {}),
            "parts": m.get("parts") or [{"type": "text", "text": m.get("text", "")}],
            "badges": m.get("badges") or [],
            "platform": m.get("platform", ""),
            "reply": m.get("reply"),
            "rtl": self.view.side_rtl(m),               # where the message starts (layout)
            "trtl": self.view.is_rtl(m),                # which way its text runs
            "trig": bool(m.get("_trigger") and st.highlight_triggers),
            "trig_color": m.get("_trigger_color") or "#7c5cff",
            **dict(zip(("fx", "fxc"), effect_for(m, st.effects))),
            "special": special_for(m) or "",            # built-in look of a few streamers (special_users.py)
            **self._obs_pack_look(special_for(m)),
            "sp_lines": special_users.say_lines(special_for(m)),   # what the character says, by mood
            "proxy": m.get("proxy") or "",
            "avatar": m.get("avatar") or "",
            "user_key": m.get("user_key") or "",
            # motion: kind flags for the formulas (sub, mod, trigger …), the event name and a fixed random seed
            "mf": (mf := motion.flags_of(m, bool(m.get("_trigger")), bool(special_for(m)))),
            "mk": motion.kind_of(mf),
            "ev_kind": m.get("event") or "",
            "seed": motion.seed_of(m.get("id") or m.get("_shown_at") or ""),
        }

    def _obs_progress(self):
        if not self.obs_cb.isChecked():
            return
        out = []
        look = bar_look.spec(self.style_)
        pal = bar_look.theme_palette(self.style_)
        for i, b in enumerate(self.visible_bars("obs")):
            item = {"id": str(id(b)), "color": b.color if not b.color_theme else pal[i % len(pal)],
                    "acc": min(b.acc, b.threshold), "threshold": b.threshold, "label": b.bar_label(),
                    "scale": b.bar_scale}
            if look and not b.color_theme:               # the theme's bar look in this trigger's own colour
                item["pal"] = bar_look.own_entry(self.style_, b.color)
            out.append(item)
        self.obs.publish("progress", out)

    def _set_fx(self, plat: str, role: str, code: str):
        eff = {k: dict(v_) for k, v_ in (self.style_.effects or {}).items()}
        eff.setdefault(plat, {})[role] = code
        self._set("effects", eff)

    def apply_theme(self, theme_: dict):
        for k, val in theme_.items():
            if k in ("bg_alpha", "fx_alpha"):      # a theme never changes the user's background / animation opacity
                continue
            setattr(self.style_, k, val)
        self._sync_look_widgets()
        self._apply_style()
        self.save_settings()

    def _first_start_size(self):
        """First start: use most of the screen, with a sidebar wide enough that its settings need no widening."""
        scr = self.screen() or QApplication.primaryScreen()
        if scr is None:
            return
        ag = scr.availableGeometry()
        w_, h_ = min(1600, int(ag.width() * 0.9)), min(1000, int(ag.height() * 0.9))
        self.resize(max(1100, w_), max(700, h_))
        self.move(ag.x() + (ag.width() - self.width()) // 2, ag.y() + (ag.height() - self.height()) // 2)
        side = 480 if self.width() >= 1300 else 440
        self.split.setSizes([side, max(400, self.width() - side)])

    def _sync_trigger_look(self):
        """Appearance ▸ Triggers shows what the style says."""
        st = self.style_
        for w_, val in ((self.bars_theme_cb, st.bars_follow_theme), (self.timer_cb, st.timer_show),
                        (self.timer_lbl_cb, st.timer_label), (self.timer_who_cb, st.timer_who),
                        (self.timer_anim_cb, st.timer_anim)):
            w_.blockSignals(True)
            w_.setChecked(bool(val))
            w_.blockSignals(False)
        for sl_, lb_, val, unit in ((self.barh_sl, self.barh_lbl, st.bar_height, "px"),
                                    (self.barf_sl, self.barf_lbl, st.bar_font, "px"),
                                    (self.barg_sl, self.barg_lbl, st.bar_gap, "px"),
                                    (self.timer_sl, self.timer_sl_lbl, st.timer_scale, "%")):
            sl_.blockSignals(True)
            sl_.setValue(int(val))
            sl_.blockSignals(False)
            lb_.setText(f"{int(val)}{unit}")
        for box, val in ((self.timer_look_box, st.timer_look), (self.timer_pos_box, st.timer_pos),
                         (self.timer_mon_box, st.timer_monitor)):
            box.blockSignals(True)
            box.setCurrentIndex(max(0, box.findData(val)))
            box.blockSignals(False)
        self._enable_timer_rows()

    def _enable_timer_rows(self):
        for w_ in (self.timer_lbl_cb, self.timer_who_cb, self.timer_anim_cb, self.timer_look_box, self.timer_pos_box, self.timer_mon_box, self.timer_sl,
                   self.timer_test):
            w_.setEnabled(self.style_.timer_show)

    def _on_timer_show(self, on: bool):
        self._set("timer_show", on)
        self._enable_timer_rows()
        if not on:
            self.countdown.stop()

    def show_trigger_look(self):
        self.tabs.setCurrentIndex(2)
        self.show_look_section("triggers")

    def _on_motion_box(self):
        src = self.anim_box.currentData() or "auto"
        self.style_.motion_source = src
        if src.startswith("preset:") and src[7:] in ("side", "left", "right", "fade", "none"):
            self.style_.anim_in = src[7:]                # older versions / the OBS fallback keep working
        elif src == "auto":
            self.style_.anim_in = "side"
        self._set("motion_source", src)
        if getattr(self, "motion_page", None) is not None:
            self.motion_page.sync_source()
            self.motion_page.load(self.motion_page._current_src())
        if src == "custom":
            self.show_look_section("motion")

    def _sync_motion_box(self):
        st = self.style_
        src = st.motion_source or "auto"
        if src == "auto" and st.anim_in != "side":
            src = "preset:" + st.anim_in                 # settings from before 4.6
        self.anim_box.blockSignals(True)
        self.anim_box.setCurrentIndex(max(0, self.anim_box.findData(src)))
        self.anim_box.blockSignals(False)
        if getattr(self, "motion_page", None) is not None:
            self.motion_page.sync_source()

    def _viewer_colors_from_theme(self):
        from viewers_view import ViewerTheme
        import copy as _copy
        st = _copy.copy(self.style_)
        st.viewers_follow_theme = True
        th = ViewerTheme(st)
        for key, c in (("viewers_outline", th.chip_border), ("viewers_fill", th.chip_bg), ("viewers_text", th.chip_text),
                       ("viewers_accent", th.accent), ("viewers_accent2", th.accent2),
                       ("viewers_accent_text", th.on_accent)):
            setattr(self.style_, key, c.name())
        self.style_.viewers_follow_theme = False
        self._sync_look_widgets()
        self._apply_style()
        self.save_settings()

    def _pick_color(self, key):
        c = QColorDialog.getColor(QColor(getattr(self.style_, key)), self, T("Choose colour"))
        if c.isValid():
            self._set(key, c.name())
            self._sync_look_widgets()

    # ── channels ──────────────────────────────────────────────────────────────
    # ── proxy ─────────────────────────────────────────────────────────────────
    def proxy_spec(self) -> str:
        host = self.proxy_host.text().strip() or "127.0.0.1"
        return f"{self.proxy_type.currentData()}://{host}:{self.proxy_port.value()}"

    def row_proxy(self, row: ChannelRow) -> Optional[str]:
        mode = row.route_mode
        if mode == "custom":
            return self.proxy_spec()
        if mode == "system":
            return "system"
        return None

    def _start_row(self, row: ChannelRow):
        spec = self.row_proxy(row)
        self.hub.start(row.target, spec)
        via = proxy_label(spec)
        row.set_state("connecting", "Connecting…" if via == "direct" else T("Connecting via {p}…").format(p=via))

    def _restart_row(self, row: ChannelRow):
        if row.state == "stopped":
            return
        self.hub.stop(row.target.key)
        self._start_row(row)

    def on_route_changed(self, row: ChannelRow):
        self._restart_row(row)
        self.save_settings()

    def _on_proxy_type(self):
        # flip between the usual v2ray ports when the type changes
        if self.proxy_port.value() in (10808, 10809):
            self.proxy_port.blockSignals(True)
            self.proxy_port.setValue(10808 if self.proxy_type.currentData() == "socks5" else 10809)
            self.proxy_port.blockSignals(False)
        self._proxy_timer.start(300)

    def _proxy_changed(self):
        for row in self.rows.values():
            if row.route_mode == "custom":
                self._restart_row(row)

    def test_proxy(self):
        spec = self.proxy_spec()
        self.proxy_test_btn.setEnabled(False)
        self.proxy_result.setText(T("Testing {p} …").format(p=spec))
        self.proxy_result.setStyleSheet("")
        self.hub.test_proxy(spec, lambda ok, msg: self.bridge.proxy_result.emit(ok, msg))

    def on_proxy_result(self, ok: bool, msg: str):
        self.proxy_test_btn.setEnabled(True)
        self.proxy_result.setText(("✓ " if ok else "✗ ") + msg)
        self.proxy_result.setStyleSheet(f"color: {theme.GREEN if ok else '#ff8a8a'}; font-size: 12px;")

    def _refresh_system_proxy(self):
        url = resolve_proxy("system")
        self.sys_proxy_lbl.setText(T("System: {p}").format(p=url.split('://')[-1]) if url else T("System proxy: off"))
        self.sys_proxy_lbl.setToolTip(url or "Windows has no proxy configured")

    # ── channels ──────────────────────────────────────────────────────────────
    def add_target(self, raw: Optional[str] = None, connect: bool = True, route: Optional[str] = None):
        text = raw if isinstance(raw, str) else self.target_in.text()
        t = parse_target(text)
        if not t:
            self.add_err.setText(T("⚠  Not a supported link. Use a Twitch, Kick, YouTube, Aparat or OneFa channel URL."))
            self.add_err.show()
            return
        self.add_err.hide()
        if t.key in self.rows:
            self.target_in.clear()
            return
        row = ChannelRow(t, self.toggle_channel, self.remove_channel, self.on_route_changed,
                         route or self.add_route.currentData() or "direct")
        self.rows[t.key] = row
        self.chan_lay.insertWidget(self.chan_lay.count() - 1, row)
        self.empty_chan.hide()
        self.target_in.clear()
        if connect:
            self._start_row(row)

    def toggle_channel(self, row: ChannelRow):
        if row.state in ("live", "connecting", "error"):
            self.hub.stop(row.target.key)
            row.set_state("stopped")
            self._drop_viewers(row.target.key)
        else:
            self._start_row(row)

    def remove_channel(self, row: ChannelRow):
        self.hub.stop(row.target.key)
        self._drop_viewers(row.target.key)
        self.rows.pop(row.target.key, None)
        row.deleteLater()
        self.empty_chan.setVisible(not self.rows)

    def connect_all(self):
        for row in self.rows.values():
            if row.state == "stopped":
                self.toggle_channel(row)

    def disconnect_all(self):
        for row in self.rows.values():
            if row.state != "stopped":
                self.toggle_channel(row)

    def on_status(self, key: str, state: str, text: str):
        row = self.rows.get(key)
        if not row:
            return
        if state == "stopped" and row.state == "stopped":
            return
        if state == "stopped":
            return            # user-initiated stop already reflected
        row.set_state(state, text)
        if state == "error":
            self.view.log(f"{row.target.label()}: {text}", "#ff8a8a")

    # ── messages & triggers ───────────────────────────────────────────────────
    def on_message(self, msg: dict):
        if msg.get("type") == "avatar":                 # a looked-up profile picture
            for m in self.messages:
                if m.get("user_key") == msg["user_key"] and not m.get("avatar"):
                    m["avatar"] = msg["avatar"]
            self.view.update_avatar(msg["user_key"], msg["avatar"], msg.get("proxy") or None)
            if self.overlay:
                self.overlay.view.update_avatar(msg["user_key"], msg["avatar"], msg.get("proxy") or None)
            if self.obs_cb.isChecked():
                self.obs.publish("avatar", {"user_key": msg["user_key"], "avatar": msg["avatar"],
                                            "proxy": msg.get("proxy") or ""})
            self.pins.on_avatar(msg["user_key"], msg["avatar"])
            return
        if msg.get("late"):                             # donated while RetChat was closed: only for the list
            if self.book.add(msg, donation_book.LATE):
                self.donation_list.refresh()
            return
        if msg.get("type") == "delete":                 # a moderator deleted / banned / cleared
            self._on_delete(msg)
            return
        if msg.get("type") == "viewers":                # live viewer count of one channel
            row = self.rows.get(msg.get("source", ""))
            if row is not None and row.state != "stopped":
                self.viewer_counts[msg["source"]] = (msg.get("platform", ""), int(msg.get("count") or 0))
                self._refresh_viewers()
            return
        row = self.rows.get(msg.get("source", ""))
        site = (msg.get("ev") or {}).get("provider")      # a donation site has no channel row
        if site:
            if not self.donations.is_on(site) and not msg.get("test"):
                return                              # switched off a moment ago
            if msg.get("username"):
                self._recent_donors.append((time.time(), msg["username"].lower()))
        elif row is None or row.state == "stopped":
            return                                  # late message from a stopped channel
        else:
            row.count += 1
        if row is not None and row.state != "live":
            row.set_state("live", row.text if row.text.startswith("Connected") else "Connected")
        if not msg.get("history"):
            self._rate.append(time.time())
        msg.setdefault("_site_bot", bool(msg.get("bot")))      # what the site itself said
        if msg.get("event"):
            msg["bot"] = False
        else:
            msg["bot"] = (is_bot(msg, self._bots)
                          and not (name_keys(msg) & self._not_bots))
            kind = announce_kind(msg.get("text", "")) if msg["bot"] and self.style_.events_from_bots else None
            if kind == "donate" and self._bot_repeats(msg):
                kind = None                         # its card is already there, from the donation site itself
            if kind:                                # "Thanks for the follow @x" from KickBot → an event card
                events_from_bot(msg, kind)
        if self.pins.on_message(msg):                   # a moderator's "!pin 5m": the command itself isn't shown
            return
        self.games.on_message(msg)                      # votes / raffle entries / mod game commands
        fired = self.bm.process(msg) if self.triggers_on else []      # words, and donations (no other event)
        gift = gifts.gift_for([g for g in self.gifts if self.gift_groups.works(g)], msg) if self.triggers_on else None
        if gift is not None:
            fired = [gift] + fired
            msg.setdefault("_why", []).append((gift.title(), "gift donation plays"))
        if self.triggers_on and self.follow_video.works():
            self._on_follow(msg)
        self._on_support(msg)
        number = 0
        if msg.get("event") == "donate":
            self._log_donation(msg)
            number = self.book.add(msg, donation_book.LATE if msg.get("history") else donation_book.LOST if fired else
                                   donation_book.NO_VIDEO if self.triggers_on else donation_book.PAUSED)
            self.donation_list.refresh()
        self._show_message(msg)
        if msg.get("_trigger"):
            self._dirty_bindings = True
        if not msg.get("event"):
            self._maybe_rain(msg)
            self._maybe_burst(msg)
        who = msg.get("username") or (T("Someone") if site else "?")
        if msg.get("event"):                            # a donation: its triggers start together, when it is its turn
            self.line.add(fired, who, bool(msg.get("test")), media_names.amount_of(msg),
                          str((msg.get("ev") or {}).get("note") or ""), number)
            self._line_tick()
        else:
            for b in fired:
                self._fire(b, who)

    def _fire(self, b: Binding, who: str, test: bool = False, first: bool = False, name: Optional[str] = None):
        """A trigger's moment: its bar celebrates and its action is done.  *name*: who the countdown names (a donor's
        name stays off the screen when the donation card hides it)."""
        self.progress.celebrate(b)
        if self.overlay:
            self.overlay.progress.celebrate(b)
        if self.obs_cb.isChecked():
            self.obs.publish("celebrate", {"id": str(id(b))})
        if test and b.action == "shutdown":
            self.log_activity(T("Shut down triggers can't be tested (it would shut down the PC)"))
            return
        self._media_first = first
        self._by = who if name is None else name
        self.run_action(b)
        self._media_first, self._by = False, ""
        self.log_activity(T("🔑 '{word}' reached {n} → {key}  (last: {who})").format(
            word=b.title(), n=b.threshold, key=b.action_text(), who=who))

    # ── donations take turns (donation_line.py) ───────────────────────────────
    def _start_turn(self, t: Turn):
        self.donations.log.add("app", f"turn of {len(t.triggers)} trigger(s): " + ", ".join(
            f"'{b.title()}' → {b.action_text()}" for b in t.triggers) + f" – {len(self.line.waiting)} still waiting")
        for b in t.triggers:
            if isinstance(b, gifts.Gift):
                event = follows.EVENTS[b.event] if isinstance(b, follows.FollowVideo) else None
                self._media_first = event is None
                self._show_media(b, (t.who, t.amount, t.text))
                self._media_first = False
                self.log_activity(f"{event[0]} {T(event[1])}: {t.who} → {b.action_text()}" if event else
                                  T("🎁 {gift} → {file}  (from {who})").format(gift=b.title(), file=b.action_text(), who=t.who))
            else:
                self._fire(b, t.who, t.test, first=True, name=t.who if self.style_.don_name else "")
            if b.action == "media" and not b.duration and not b.media_screen:
                self._obs_media_turn(t, b)            # only OBS knows when it ends: ask the file how long it is
        if t.number:
            g = next((b for b in t.triggers if isinstance(b, gifts.Gift)), None)
            state = (donation_book.STARTED if g is None else donation_book.NO_FILE if not os.path.isfile(g.media_path) else
                     donation_book.PLAYED if g.media_screen or (g.media_obs and self.obs_cb.isChecked()) else donation_book.NO_OBS)
            self.book.set(t.number, state, g.title() if g else "")
            self.donation_list.refresh()
        self._dirty_bindings = True

    def _turn_busy(self, t: Turn) -> bool:
        return self.media_win is not None and any(b.action == "media" and b.media_screen and self.media_win.has(str(id(b)))
                                                  for b in t.triggers)

    def _obs_media_turn(self, t: Turn, b: Binding):
        """A picture / GIF / video shown once, only on the stream: the turn lasts as long as the file."""
        kind, path = media_kind(b.media_path), b.media_path
        if not self.obs_cb.isChecked() or not os.path.isfile(path):
            return
        secs = {"image": 5.0, "gif": gif_length_ms(path) / 1000 or 5.0}.get(kind) or self._video_secs.get(path)
        t.until = max(t.until, t.began + (secs or 10.0) + 0.6)
        if secs is None:
            from PyQt6.QtCore import QUrl
            from PyQt6.QtMultimedia import QMediaPlayer
            pl = QMediaPlayer(self)

            def known(ms):
                if ms > 0 and path not in self._video_secs:
                    self._video_secs[path] = ms / 1000
                    t.until = max(t.began + ms / 1000 + 0.6, *(t.began + x.duration for x in t.triggers))
                    pl.deleteLater()
            pl.durationChanged.connect(known)
            pl.setSource(QUrl.fromLocalFile(os.path.abspath(path)))

    def _line_tick(self):
        self.line.tick()
        if self.line.active() != self._line_timer.isActive():
            self._line_timer.start() if self.line.active() else self._line_timer.stop()
        places = self.line.places()
        if places != self._line_places:
            self._line_places = places
            self.donation_list.refresh()
        n, now = len(self.line.waiting), self.line.now
        self.line_bar.setVisible(n > 0)
        if not n:
            return
        why, left = self.line.why_waiting()
        what = (T("now: {who} → {key}").format(who=f"⁨{now.who}⁩", key="⁨" + " + ".join(
                    b.action_text() for b in now.triggers) + "⁩") if now else
                T("a break of {s} s, then blocking goes on").format(s=f"{left:.0f}") if why == "break" else
                T("waiting for a cooldown: {s} s").format(s=f"{left:.0f}") if why == "cooldown" else "")
        text = "💰 " + T("{n} waiting").format(n=n) + (f"  ·  {what}" if what else "")
        if text != self.line_lbl.fullText():
            self.line_lbl.setText(text)

    def clear_line(self):
        n = self.line.clear()
        if n:
            self.log_activity(T("⏹ {n} waiting donation(s) cleared").format(n=n))
        self._line_tick()

    def _bot_repeats(self, msg: dict) -> bool:
        """A bot announces a donation that a donation site reported in the last two minutes."""
        low, now = (msg.get("text") or "").lower(), time.time()
        return any(now - t < 120 and len(n) >= 2 and n in low for t, n in self._recent_donors)

    def _log_donation(self, msg: dict):
        """The test log: what a donation did with the triggers."""
        log, why = self.donations.log, msg.pop("_why", [])
        if not log.enabled or msg.get("history"):
            return
        ev = msg.get("ev") or {}
        worth = " ".join(f"{k}={ev[k]}" for k in ("toman", "amount", "rubies", "kicks", "bits") if ev.get(k))
        head = f"donation from {msg.get('platform')}" + (f" ({worth})" if worth else "")
        if not self.triggers_on:
            log.add("app", head + " – triggers are paused")
        elif not why:
            log.add("app", head + (" – there is no donation trigger" if not ev.get("text") else
                                   " – a bot's message, never starts a trigger"))
        for name, what in why:
            log.add("app", f"{head} – trigger '{name}': {what}")

    def _viewer_totals(self) -> Dict[str, int]:
        """Viewers per site of every connected channel (channels of the same site added up).
        The total is always the sum of all of them; the site ticks only choose which chips show."""
        per: Dict[str, int] = {}
        for pf, n in self.viewer_counts.values():
            per[pf] = per.get(pf, 0) + n
        return per

    def _viewer_sites(self) -> List[str]:
        st = self.style_
        return list(st.viewers_platforms) if st.viewers_sites else []

    def _refresh_viewers(self):
        st = self.style_
        per = self._viewer_totals()
        lab = T("viewers")
        sites = self._viewer_sites()
        if st.viewers_show:
            self.viewer_bar.set_data(per, st.viewers_total, sites, lab)
        else:
            self.viewer_bar.set_data({}, False, (), lab)
        if self.overlay:
            if st.viewers_overlay:
                self.overlay.viewer_bar.set_data(per, st.viewers_total, sites, lab)
            else:
                self.overlay.viewer_bar.set_data({}, False, (), lab)
        for w in self.viewer_windows:
            w.set_app_options(st.viewers_total, sites)       # counters follow these unless set on their own
            w.set_data(per, lab)
        if hasattr(self, "obs_cb") and self.obs_cb.isChecked():
            self.obs.publish("viewers", {
                "items": [{"platform": pf, "count": per[pf]} for pf in ViewerBar.ORDER if pf in per],
                "total": sum(per.values()), "show_total": st.viewers_total, "sites": sites, "label": lab,
                "theme": ViewerTheme(st).css()})

    # ── floating viewer counters ─────────────────────────────────────────────
    def new_viewer_window(self, cfg: Optional[dict] = None, save: bool = True):
        w = ViewerWindow(cfg, T)
        w.set_theme(self.style_)
        w.changed.connect(self.save_settings)
        w.changed.connect(self._sync_lock_btn)
        w.closed.connect(self._viewer_window_closed)
        self.viewer_windows.append(w)
        if not (cfg or {}).get("pos"):                  # a new one: middle of the screen, a bit staggered
            g = QApplication.primaryScreen().availableGeometry()
            k = (len(self.viewer_windows) - 1) % 6
            w.move(g.center().x() - 160 + 30 * k, g.top() + 120 + 50 * k)
        w.set_app_options(self.style_.viewers_total, self._viewer_sites())
        w.set_data(self._viewer_totals(), T("viewers"))
        if cfg is None and self.overlay and self.overlay.locked:
            w.set_locked(True)                          # new counter follows the overlay's lock
        w.show()
        self._sync_lock_btn()
        if save:
            self.save_settings()
        return w

    def _viewer_window_closed(self, w):
        if self._quitting:
            return                                      # app is closing: keep it in the saved list
        if w in self.viewer_windows:
            self.viewer_windows.remove(w)
            self._sync_lock_btn()
            self.save_settings()

    def unlock_viewer_windows(self):
        for w in self.viewer_windows:
            w.set_locked(False)
        if self.overlay and self.overlay.locked:
            self.overlay.set_locked(False)
        self._sync_lock_btn()

    def close_viewer_windows(self):
        for w in list(self.viewer_windows):
            w.close()

    def _drop_viewers(self, key: str):
        if self.viewer_counts.pop(key, None) is not None:
            self._refresh_viewers()

    # ── bots ──────────────────────────────────────────────────────────────────
    def _bots_changed(self, save: bool = True):
        self._bots = self.bot_list.lower()
        self._not_bots = self.not_bot_list.lower()
        self.bot_count_lbl.setText(T("Bot names ({n})").format(n=len(self._bots)))
        if save:
            self.save_settings()

    def mark_bot(self, msg: dict, on: bool):
        """Right-click ▸ Mark as a bot / is not a bot."""
        name = (msg.get("username") or "").strip()      # exactly as the site sends it, e.g. "@Restream" on Kick
        if not name:
            return
        low = name.lower()
        plat = (msg.get("platform") or "").strip().lower()
        key = f"{plat}:{name}" if plat else name       # only on this site: @Restream on Kick, not on Twitch
        same = lambda m: (not m.get("system") and m.get("platform") == msg.get("platform")
                          and (m.get("username") or "").strip().lower() == low)
        if on:
            self.not_bot_list.remove(key)
            self.bot_list.add(key)
            for m in self.messages:
                if same(m):
                    m["bot"] = True
            if not self.style_.show_bots:
                self._remove_messages(same)
            self.log_activity(T("🤖 {name} is now treated as a bot").format(name=name))
        else:
            self.bot_list.remove(key)
            if is_bot({"username": name, "platform": plat, "bot": msg.get("_site_bot")}, self._bots):
                self.not_bot_list.add(key)        # still looks like a bot (on the list for every site / ends in "bot")
            for m in self.messages:
                if same(m):
                    m["bot"] = False
            self.log_activity(T("👤 {name} is not treated as a bot any more").format(name=name))

    def _remove_messages(self, gone):
        self.pins.drop_if(gone)
        hit = [m for m in self.messages if gone(m)]
        if not hit:
            return
        keep = [m for m in self.messages if not gone(m)]
        self.messages.clear()
        self.messages.extend(keep)
        self.view.remove_messages(gone)
        if self.overlay:
            self.overlay.view.remove_messages(gone)
        if self.obs_cb.isChecked():
            self.obs.publish("delete", {"ids": [f"{m.get('source', '')}|{m.get('id', '')}" for m in hit]})

    # ── settings backup / export / import ─────────────────────────────────────
    def _write_backup(self):
        """One copy a day in backup_dir(); the oldest are removed after BACKUP_KEEP days."""
        try:
            d = backup_dir()
            d.mkdir(parents=True, exist_ok=True)
            f = d / time.strftime("RetChat-settings-%Y-%m-%d.json")
            settings_backup.safe_write(f, json.dumps(self._everything(), ensure_ascii=False, indent=2))
            mine = sorted(d.glob("RetChat-settings-*.json"), reverse=True)
            for old in mine[BACKUP_KEEP:]:
                old.unlink(missing_ok=True)
            self._backup_error = ""
            if hasattr(self, "backup_lbl"):
                shown = "⁦" + str(f).replace("\\", "\\​") + "⁩"   # may wrap after each folder
                self.backup_lbl.setText(T("Latest backup: {f}").format(f=shown))
        except Exception as e:
            if getattr(self, "_backup_error", None) != str(e):          # say it once, not on every save
                self._backup_error = str(e)
                if hasattr(self, "backup_lbl"):
                    d_ = "⁦" + str(backup_dir()).replace("\\", "\​") + "⁩"   # may wrap after each folder
                    self.backup_lbl.setText("⚠ " + T("The daily backup could not be saved in {d}.").format(d=d_)
                                            + " " + blocked_text(e))

    def change_backup_folder(self):
        cur = backup_dir()
        d = QFileDialog.getExistingDirectory(self, T("Folder for the daily backups"), str(cur))
        if not d:
            return
        from updater import can_write
        if not can_write(Path(d)):
            QMessageBox.warning(self, "RetChat", blocked_text(PermissionError()))
            return
        set_backup_dir(None if Path(d) == default_backup_dir() else d)
        self._backup_error = None
        self.save_settings()                          # writes today's copy there right away
        self.log_activity(T("💾 Daily backups now go to {d}").format(d=d))

    def open_backup_folder(self):
        d = backup_dir()
        try:
            d.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        from PyQt6.QtGui import QDesktopServices
        from PyQt6.QtCore import QUrl
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(d)))

    def _parts_dialog(self, title: str, intro: str, parts: List[str], ok_text: str, size: int = 0, note: str = "") -> Optional[List[str]]:
        """Tick boxes for the setting parts → the ticked ones (None = cancelled).  *size*: bytes of the files."""
        from PyQt6.QtWidgets import QDialog, QDialogButtonBox
        dlg = QDialog(self)
        dlg.setWindowTitle(T(title))
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(18, 16, 18, 14)
        lay.setSpacing(8)

        def text_line(s: str, muted: bool = False):
            t = label(s, muted=muted)
            t.setWordWrap(True)
            t.setProperty("noTranslate", True)
            lay.addWidget(t)
        text_line(T(intro))
        boxes = {}
        for key, text, _keys in settings_backup.PARTS:
            if key in parts:
                c = QCheckBox(T(text) + (f"  ·  {max(1, round(size / 1e6)):,} MB" if key == "files" and size else ""))
                c.setProperty("noTranslate", True)
                c.setChecked(key not in settings_backup.QUIET)
                boxes[key] = c
                lay.addWidget(c)
        if note:
            text_line(T(note), muted=True)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.button(QDialogButtonBox.StandardButton.Ok).setText(T(ok_text))
        bb.button(QDialogButtonBox.StandardButton.Cancel).setText(T("Cancel"))
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        lay.addWidget(bb)
        dlg.setMinimumWidth(440)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return None
        picked = [k for k, c in boxes.items() if c.isChecked()]
        return picked or None

    def _everything(self) -> dict:
        """All settings, also those that have files of their own.  Never the keys of the donation sites."""
        data = self._settings_data()
        self.followers.save()
        data.update(settings_backup.extras(extra_files()))
        data["x_sites"] = {p: {"on": self.donations.is_on(p), "mode": self.donations.cfg(p)["mode"]} for p in DONATION_SITES}
        return data

    def export_settings(self):
        data = self._everything()
        size = settings_backup.files_size(data)
        parts = [k for k, _t, _k in settings_backup.PARTS if (k != "files" or size) and (k != "donations" or self.book.count())]
        picked = self._parts_dialog("Export settings", "What should the file contain?", parts, "Export…", size,
                                    "The keys of your donation sites are never in the file: on another PC you enter them again.")
        if not picked:
            return
        files = "files" in picked
        ext = settings_backup.EXT if files else ".json"
        start = downloads_dir() / (time.strftime("RetChat-settings-%Y-%m-%d") + ext)
        path, _ = QFileDialog.getSaveFileName(self, T("Export settings"), str(start), T("RetChat settings") + f" (*{ext})")
        if not path:
            return
        if "donations" in picked:
            data["x_donations"] = self.book.dump()
        try:
            self.write_export(path, data, picked)
        except Exception as e:
            QMessageBox.warning(self, "RetChat", blocked_text(e))
            return
        self.log_activity(T("📤 Settings exported to {f}").format(f=path))
        QMessageBox.information(self, "RetChat", T("Your settings were saved to:\n{f}").format(f=path))

    def write_export(self, path, data: dict, picked: List[str]):
        out = {"retchat_settings": 1, "app_version": VERSION, "exported": time.strftime("%Y-%m-%d %H:%M"), "parts": picked,
               **settings_backup.pick(data, picked)}
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            settings_backup.write(path, out, "files" in picked)
        finally:
            QApplication.restoreOverrideCursor()

    def import_settings(self):
        path, _ = QFileDialog.getOpenFileName(self, T("Import settings"), str(backup_dir()),
                                              T("RetChat settings") + f" (*.json *{settings_backup.EXT})")
        if not path:
            return
        data = settings_backup.read(path)
        if data is None:
            QMessageBox.warning(self, "RetChat", T("This file doesn't contain RetChat settings."))
            return
        picked = self._parts_dialog("Import settings",
                                    T("Which parts should RetChat use from this file? Parts you don't tick stay as "
                                      "they are. RetChat restarts to use them."), settings_backup.parts_in(data), "Import and restart")
        if not picked:
            return
        try:
            lost = self.take_import(path, data, picked)
        except Exception as e:
            QMessageBox.warning(self, "RetChat", T("Could not save the file ({e}).").format(e=e))
            return
        if lost:
            QMessageBox.information(self, "RetChat", T("{n} video(s) or picture(s) of your alerts and triggers are not on this PC and not in "
                                                       "the file. Choose them again in RetChat.").format(n=lost))
        self._restart()

    def take_import(self, path, data: dict, picked: List[str]) -> int:
        """Use the *picked* parts of a file from the next start on.  → how many videos and pictures are missing."""
        lost = bring_files(path, data, picked)
        new = settings_backup.pick(data, picked)
        cur = {**self._settings_data(), **{k: v for k, v in new.items() if not k.startswith("x_")}}
        settings_backup.safe_write(SETTINGS, json.dumps(cur, ensure_ascii=False, indent=2))
        self._settings_locked = True                  # closing must not overwrite what was just imported …
        self.followers.forget_changes()               # … nor these
        self.games.gm.points.dirty = False
        settings_backup.put_extras(new, extra_files())
        self.book.merge(new.get("x_donations"))
        for p, c in (new.get("x_sites") or {}).items() if isinstance(new.get("x_sites"), dict) else ():
            if p in DONATION_SITES and isinstance(c, dict):       # its key is here or not: a file never has it
                tool = p == "sibmo" and c.get("mode") == "tool"
                self.donations.set(p, mode="tool" if tool else "key", on=bool(c.get("on")) and (tool or bool(self.donations.cfg(p)["key"])))
        return lost

    def _restart(self):
        import subprocess
        args = sys.argv[1:] if getattr(sys, "frozen", False) else sys.argv
        # The one-file exe unpacks itself to a temp folder that is deleted when this copy closes.
        # Without this flag the new copy would reuse that folder and fail with
        # "no Qt platform plugin could be initialized" once it disappears.
        env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
        subprocess.Popen([sys.executable] + args, env=env, close_fds=True)
        self.close()
        QApplication.quit()

    def _on_delete(self, ev: dict):
        """Remove messages a moderator deleted from the app, the overlay and OBS."""
        self.games.on_delete(ev)                        # a deleted / banned viewer's vote or entry goes too
        src = ev.get("source", "")
        ids = set(ev.get("ids") or [])
        uk, uid, every = ev.get("user_key") or "", ev.get("uid") or "", bool(ev.get("all"))

        def gone(m: dict) -> bool:
            if m.get("system") or m.get("source") != src:
                return False
            return (every or str(m.get("id", "")) in ids
                    or (uk and m.get("user_key") == uk) or (uid and str(m.get("uid", "")) == uid))

        self.pins.drop_if(gone)
        hit = [m for m in self.messages if gone(m)]
        if not hit:
            return
        keep = [m for m in self.messages if not gone(m)]
        self.messages.clear()
        self.messages.extend(keep)
        self.view.remove_messages(gone)
        if self.overlay:
            self.overlay.view.remove_messages(gone)
        if self.obs_cb.isChecked():
            self.obs.publish("delete", {"ids": [f"{src}|{m.get('id', '')}" for m in hit]})

    # big theme effects are meant to be rare surprises, not something every VIP message does
    BURST_GAP = 45.0             # at least this many seconds between two big effects
    BURST_SPECIAL_CHANCE = 0.15  # a VIP / mod / sub message gets one only now and then
    BURST_CHANCE = 1 / 60        # "random": about one message in sixty

    def _burst_chance_info(self):
        """The guide under "Big effects on messages": the chance of a big effect with the current choice."""
        if not hasattr(self, "burst_info"):
            return
        st = self.style_
        gap = int(self.BURST_GAP)
        sp, rnd = self.BURST_SPECIAL_CHANCE, self.BURST_CHANCE

        def pct(x):
            return f"{x * 100:.0f}%" if x >= 0.1 else f"{x * 100:.1f}%"

        mode = self.burst_box.currentData() or st.theme_bursts or "both"
        if not st.theme_bursts_on or mode == "off":
            text = T("Big effects are off.")
        elif mode == "special":
            text = T("Chance now: VIP / mod / sub messages {s}, other messages never.").format(s=pct(sp))
        elif mode == "random":
            text = T("Chance now: every message about {r} (1 in {n}).").format(r=pct(rnd), n=round(1 / rnd))
        else:
            both = 1 - (1 - sp) * (1 - rnd)
            text = T("Chance now: VIP / mod / sub messages about {s}, other messages about {r} (1 in {n}).").format(
                s=pct(both), r=pct(rnd), n=round(1 / rnd))
        if st.theme_bursts_on and mode != "off":
            text += " " + T("At most one big effect every {gap} seconds. Only with an effect, game or streamer theme.").format(gap=gap)
        self.burst_info.setText(text)

    def _maybe_burst(self, msg: dict):
        """Effect themes: a big theme effect (lightning strike, code storm, flames…) for some messages."""
        st = self.style_
        if (st.theme_fx == "none" or not st.theme_bursts_on or st.theme_bursts == "off"
                or msg.get("history") or msg.get("bot")):
            return
        if not self.view.visible(msg):
            return
        now = time.time()
        if now - getattr(self, "_last_burst", 0.0) < self.BURST_GAP:
            return
        roles = set(msg.get("role") or [])
        special = bool(roles & {"vip", "moderator", "subscription"}) or any(
            "og" in str(b_.get("icon") or "").lower().split("_") for b_ in msg.get("badges") or [])
        mode = st.theme_bursts
        if not ((mode in ("both", "special") and special and random.random() < self.BURST_SPECIAL_CHANCE) or
                (mode in ("both", "random") and random.random() < self.BURST_CHANCE)):
            return
        self._last_burst = now
        self._burst_everywhere(msg)

    def _burst_everywhere(self, msg: Optional[dict]):
        st = self.style_
        self.view.burst(msg)
        if self.overlay:
            self.overlay.view.burst(msg)
        if self.obs_cb.isChecked():
            mid = f"{msg.get('source', '')}|{msg.get('id', '')}" if msg else ""
            payload = {"fx": st.theme_fx, "id": mid, "label": T("GOAL!"), "sosis": T("SOSIS!")}
            th = packs.theme_of_fx(st.theme_fx)
            if th and th["big_effects"]:                     # a pack theme: send one of its big effects
                payload.update(pack_id=packs.pack_of_fx(st.theme_fx)["id"], pack_effect=random.choice(th["big_effects"]))
            self.obs.publish("burst", payload)

    def _test_burst(self):
        if self.style_.theme_fx == "none":
            self.view.log(T("Pick an effect or game theme first (Appearance ▸ Theme)."))
            return
        last = next((m for m in reversed(self.view._msgs) if not m.get("system")), None)
        self._burst_everywhere(last)
        if self.style_.theme_fx in game_themes.GAME_RAIN:
            self._theme_rain(force=True)

    def _theme_rain_tick(self):
        """Game themes with a rain (Football): drawn drops at random times, every minute or two."""
        st = self.style_
        now = time.time()
        if st.theme_fx not in game_themes.GAME_RAIN or not st.theme_rain:
            self._next_theme_rain = 0.0
            return
        if not getattr(self, "_next_theme_rain", 0.0):
            self._next_theme_rain = now + random.uniform(40, 110)
        elif now >= self._next_theme_rain:
            self._next_theme_rain = now + random.uniform(50, 150)
            self._theme_rain()

    def _theme_rain(self, force: bool = False):
        st = self.style_
        if not force and time.time() - getattr(self, "_last_rain", 0) < st.rain_cooldown:
            return
        self._last_rain = time.time()
        kind = game_themes.GAME_RAIN.get(st.theme_fx)
        if kind:
            self._rain_everywhere({"draw": kind}, amount=max(6, int(st.rain_amount * 0.6)))

    def _rain_count_hint(self):
        st = self.style_
        self.rain_win_spin.setEnabled(st.rain_count > 1)
        self.rain_cnt_lbl.setText(
            T("It rains when {n} messages with the same emoji come within {s} seconds.").format(n=st.rain_count, s=st.rain_window)
            if st.rain_count > 1 else T("Every emoji in chat can make it rain."))

    def _maybe_rain(self, msg: dict):
        st = self.style_
        if not st.rain_enabled or msg.get("history") or not self.view.visible(msg):
            return
        if st.rain_triggers_only and not msg.get("_trigger"):
            return
        now = time.time()
        if st.rain_count > 1:                           # only when enough messages have the same emoji
            syms = rain_symbols(msg)
            if not syms:
                return
            key = self._rain_counts.add(syms, st.rain_count, st.rain_window, now)
            if key is None or now - getattr(self, "_last_rain", 0) < st.rain_cooldown:
                return
            self._rain_counts.rained(key)
            sym = syms[key]
        else:
            if now - getattr(self, "_last_rain", 0) < st.rain_cooldown:
                return
            sym = rain_symbol(msg)
            if not sym:
                return
        self._last_rain = now
        proxy = msg.get("proxy") or None
        self._rain_everywhere(sym, proxy)

    def _rain_everywhere(self, sym: dict, proxy=None, amount: Optional[int] = None):
        st = self.style_
        amount = st.rain_amount if amount is None else amount
        self.view.rain(sym, proxy, amount)
        if self.overlay:
            self.overlay.view.rain(sym, proxy, amount)
        if st.rain_screen:
            if self.screen_rain is None:
                self.screen_rain = ScreenRain(self.images)
            self.screen_rain.rain(sym, amount, proxy, st.rain_screen_monitor)
        if self.obs_cb.isChecked():
            pack = packs.pack_of_fx(sym.get("draw"))         # a pack theme's rain: the page needs its picture (or emoji)
            r = pack["theme"]["rain"] if pack else None
            extra = {} if not r else {"pack": pack["id"], "image": r["image"]} if r["image"] else {"draw": "", "emoji": r["emoji"]}
            self.obs.publish("rain", {**sym, **extra, "amount": amount})

    def _test_rain(self):
        self._rain_everywhere({"emoji": random.choice(["🎉", "🔥", "😂", "❤️", "⭐", "🍕", "👑", "💎"])})

    def on_key_result(self, key: str, ok: bool, err: str):
        if ok:
            self.last_lbl.setText(T("✓ Pressed {key} at {t}  →  focused window: {w}").format(
                key=key, t=time.strftime('%H:%M:%S'), w=isend.foreground_title()[:60] or '?'))
        else:
            self.last_lbl.setText(f"✗ {key}: {err}")
            self.log_activity(f"✗ {key}: {err}", error=True)

    def log_activity(self, text: str, error=False):
        self.activity.insertItem(0, f"{time.strftime('%H:%M:%S')}  {text}")
        it = self.activity.item(0)
        it.setForeground(QColor("#ff8a8a" if error else theme.TEXT))
        while self.activity.count() > 200:
            self.activity.takeItem(self.activity.count() - 1)

    def toggle_triggers(self):
        self.triggers_on = not self.triggers_on
        if not self.triggers_on:
            self.drop_pending()                   # stopped: what was still waiting never happens
        self._refresh_master()
        self.refresh_bars()                       # paused → no bars anywhere

    def _refresh_master(self):
        if self.triggers_on:
            self.master.setText(T("●  Triggers ON – key presses will be sent"))
            self.master.setObjectName("toggleOn")
        else:
            self.master.setText(T("⏸  Triggers PAUSED – click to resume"))
            self.master.setObjectName("")
        if hasattr(self, "alerts"):
            self.alerts.show_paused(not self.triggers_on)
        self.master.style().unpolish(self.master)
        self.master.style().polish(self.master)

    # ── bindings UI ───────────────────────────────────────────────────────────
    def visible_bars(self, where: str = "app") -> List[Binding]:
        """Bars to show on *where* ("app", "overlay", "obs"): none while paused; otherwise active triggers whose bar
        is set to show there."""
        if not self.triggers_on:
            return []
        return [b for b in self.bm.ordered() if self.bm.is_active(b) and shows_on(b, where)]

    def refresh_bars(self):
        self.progress.rebuild(self.visible_bars("app"))
        if self.overlay:
            self.overlay.progress.rebuild(self.visible_bars("overlay"))
        self._obs_progress()

    def rebuild_bindings(self):
        self.bm.ensure_groups()
        for w_ in self._bind_widgets:
            w_.deleteLater()
        self._bind_widgets, self.brows = [], []

        def add(widget):
            self.bind_lay.insertWidget(self.bind_lay.count() - 1, widget)
            self._bind_widgets.append(widget)

        pal_ = bar_look.theme_palette(self.style_)
        vis_ = self.visible_bars("app") or self.visible_bars("obs")
        names = list(self.bm.groups)
        for name, info in self.bm.groups.items():
            members = [b for b in self.bm.bindings if b.group == name]
            g_i = names.index(name)
            add(GroupHeader(name, info, len(members), self.set_group_active, self.toggle_group_collapsed,
                            self.add_binding, self.edit_group, self.delete_group,
                            (lambda s, n=name: self._moved(self.bm.move_group(n, s)), g_i > 0, g_i < len(names) - 1)
                            if len(names) > 1 else None))
            if info.get("collapsed"):
                continue
            for k_, b in enumerate(members):
                r = BindingRow(b, self.edit_binding, self.test_binding, self.delete_binding,
                               self.enable_binding,
                               (lambda s, x=b: self._moved(self.bm.move(x, s)), k_ > 0, k_ < len(members) - 1)
                               if len(members) > 1 else None)
                r.group_active = bool(info.get("active", True))
                r.theme_color = pal_[(vis_.index(b) if b in vis_ else 0) % len(pal_)]   # its bar's theme colour
                r.refresh()
                holder = QWidget()                    # indent rows under their group
                hl = QHBoxLayout(holder)
                hl.setContentsMargins(16, 0, 0, 0)
                hl.addWidget(r)
                add(holder)
                self.brows.append(r)
            if not members:
                hint = label("   No triggers in this group yet – click + on the group.", muted=True)
                add(hint)
        self.empty_bind.setVisible(not self.bm.bindings)
        self.refresh_bars()

    def _moved(self, ok: bool):
        if ok:
            QTimer.singleShot(0, self.rebuild_bindings)   # don't delete the button inside its own click
            QTimer.singleShot(0, self.save_settings)

    # ── groups ────────────────────────────────────────────────────────────────
    def set_group_active(self, name: str, on: bool):
        if on and self.exclusive_groups:
            for g in self.bm.groups:
                self.bm.groups[g]["active"] = False
        self.bm.groups.setdefault(name, {"collapsed": False})["active"] = on
        off = [b for b in self.bm.bindings if not self.bm.is_active(b)]
        if off:
            self.drop_pending(off)                    # triggers of a group switched off: forget their waiting actions
        state = "activated" if on else "deactivated"
        self.log_activity(T("Group '{name}' activated" if on else "Group '{name}' deactivated").format(name=name))
        QTimer.singleShot(0, self.rebuild_bindings)   # don't delete the checkbox inside its own signal
        self.save_settings()

    def toggle_group_collapsed(self, name: str):
        g = self.bm.groups.setdefault(name, {"active": True})
        g["collapsed"] = not g.get("collapsed", False)
        QTimer.singleShot(0, self.rebuild_bindings)
        self.save_settings()

    def add_group(self):
        from PyQt6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, T("New group"), T("Group name (e.g. CS GO, Valorant):"))
        name = (name or "").strip()
        if not ok or not name:
            return
        if name in self.bm.groups:
            QMessageBox.information(self, T("New group"), T("A group called '{name}' already exists.").format(name=name))
            return
        self.bm.groups[name] = {"active": not self.exclusive_groups, "collapsed": False}
        self.rebuild_bindings()
        self.save_settings()

    def rename_group(self, old: str):
        from PyQt6.QtWidgets import QInputDialog
        new, ok = QInputDialog.getText(self, T("Rename group"), T("New name:"), text=old)
        new = (new or "").strip()
        if not ok or not new or new == old:
            return
        if new in self.bm.groups:
            QMessageBox.information(self, T("Rename group"), T("A group called '{name}' already exists.").format(name=new))
            return
        self.bm.groups = {(new if k == old else k): v for k, v in self.bm.groups.items()}
        for b in self.bm.bindings:
            if b.group == old:
                b.group = new
        self.rebuild_bindings()
        self.save_settings()

    def edit_group(self, old: str):
        """Group editor: rename, and set progress bar settings for all the group's triggers at once."""
        from binding_dialog import GroupDialog
        members = [b for b in self.bm.bindings if b.group == old]
        info = self.bm.groups.setdefault(old, {"active": True, "collapsed": False})
        d = GroupDialog(old, members, info.get("bar"), taken=[g for g in self.bm.groups if g != old], parent=self)
        if not d.exec():
            return
        vals = d.bar_values()
        for b in members:
            for k_, v_ in vals.items():
                setattr(b, k_, v_)
        info["bar"] = {**(info.get("bar") or {}), **vals}      # new triggers in this group start with these
        new = d.group_name()
        if new != old:
            self.bm.groups = {(new if k == old else k): v for k, v in self.bm.groups.items()}
            for b in members:
                b.group = new
        self.rebuild_bindings()
        self.save_settings()

    def delete_group(self, name: str):
        members = [b for b in self.bm.bindings if b.group == name]
        msg = (T("Delete the group '{name}' and its {n} trigger(s)?").format(name=name, n=len(members)) if members
               else T("Delete the empty group '{name}'?").format(name=name))
        if QMessageBox.question(self, T("Delete group"), msg) != QMessageBox.StandardButton.Yes:
            return
        self.drop_pending(members)
        self.bm.bindings = [b for b in self.bm.bindings if b.group != name]
        self.bm.groups.pop(name, None)
        self.rebuild_bindings()
        self.save_settings()

    # ── triggers ──────────────────────────────────────────────────────────────
    def _default_group(self) -> str:
        for g, info in self.bm.groups.items():
            if info.get("active"):
                return g
        return next(iter(self.bm.groups), "General")

    def _open_editor(self, b: Optional[Binding], old: Optional[Binding], group: str = "") -> Optional[Binding]:
        """The trigger editor for a new trigger (*old* None) or for *old*; *b*: what it starts with.  → the saved
        trigger, or None.  "Go to Donation sites" keeps the unfinished trigger as a draft (see resume_draft)."""
        self._draft = None
        self.donation_panel.show_back(None)
        d = BindingDialog(b, self.sender, self, groups=list(self.bm.groups), group=group, run_action=self.run_action,
                          defaults=(self.bm.groups.get(group) or {}).get("bar"), new=old is None,
                          others=[x for x in self.bm.bindings if x is not old])
        ok, nb = bool(d.exec()), d.binding()
        go = d.goto_donations
        d.deleteLater()
        if go:
            self._draft = (nb, old)
            self.donation_panel.show_back(self.resume_draft)
            self.show_alerts("keys")
            return None
        return nb if ok else None

    def resume_draft(self):
        """Back from the donation sites to the trigger that was being made."""
        draft = getattr(self, "_draft", None)
        if not draft:
            return
        b, old = draft
        if old is not None and not any(x is old for x in self.bm.bindings):
            old = None                                # it was deleted meanwhile: this becomes a new one
        self.tabs.setCurrentIndex(1)
        self._keep_trigger(self._open_editor(b, old, b.group), old)

    def _keep_trigger(self, nb: Optional[Binding], old: Optional[Binding]):
        if nb is None:
            return
        if nb.group not in self.bm.groups:              # typed a new group name
            self.bm.groups[nb.group] = {"active": not self.exclusive_groups, "collapsed": False}
        at = next((i for i, x in enumerate(self.bm.bindings) if x is old), None)
        if at is None:
            self.bm.bindings.append(nb)
        else:
            nb.acc = old.acc if (nb.threshold, nb.source) == (old.threshold, old.source) else 0
            nb.last_fire = old.last_fire                # a cooldown that is running goes on
            self.bm.bindings[at] = nb
            self.line.replace(old, nb)
        self.rebuild_bindings()
        self.save_settings()

    def add_binding(self, group: Optional[str] = None):
        self.bm.ensure_groups()
        self._keep_trigger(self._open_editor(None, None, group or self._default_group()), None)

    def edit_binding(self, row: BindingRow):
        self._keep_trigger(self._open_editor(row.b, row.b), row.b)

    def delete_binding(self, row: BindingRow):
        if QMessageBox.question(self, T("Delete trigger"),
                                T("Delete the trigger '{word}' → {key}?").format(word=row.b.title(), key=row.b.action_text())) \
                == QMessageBox.StandardButton.Yes:
            self.drop_pending([row.b])
            self.bm.bindings.remove(row.b)
            self.rebuild_bindings()
            self.save_settings()

    def enable_binding(self, row: BindingRow, on: bool):
        row.b.enabled = on
        if not on:
            self.drop_pending([row.b])
        row.refresh()
        self.refresh_bars()
        self.save_settings()

    def test_binding(self, row: BindingRow):
        b = row.b
        if b.action == "shutdown":
            self.log_activity(T("Shut down triggers can't be tested (it would shut down the PC)"))
            return
        self.log_activity(T("Test: {key} in 3 s – switch to your game now").format(key=b.action_text()))
        QTimer.singleShot(3000, lambda: self.run_action(b))

    # ── trigger actions ──────────────────────────────────────────────────────
    def run_action(self, b: Binding):
        """Do what a fired trigger is set to do (press / block / shut down)."""
        a = b.action
        try:
            if a == "block_key":
                self.blocker.block_keys(b.key, b.duration)
            elif a == "block_keyboard":
                self.blocker.block_keyboard(b.duration)
            elif a == "block_mouse":
                self.blocker.block_mouse(b.duration)
            elif a == "shutdown":
                self._schedule_shutdown(int(max(10, b.duration)), b.title(), str(id(b)))
            elif a == "media":
                self._show_media(b)
            else:
                self.sender.press(b.key, b.hold_ms, b.repeat, tag=str(id(b)))
            self._count_down(b)
        except Exception as exc:
            self.log_activity(f"✗ {b.action_text()}: {exc}", error=True)

    def _count_down(self, b: Binding):
        """The on-screen countdown of an action that lasts (Appearance ▸ Triggers ▸ Countdown)."""
        what = for_trigger(b.action, b.key, T)
        if not what or not self.style_.timer_show:
            return
        secs = self.blocker._clamp(b.duration)
        if b.action == "shutdown":
            if self._shutdown_box is None or self.countdown.running("shutdown"):
                return                                  # Windows refused, or one is counting down already
            secs = int(max(10, b.duration))
        self.countdown.start(what["key"], what["icon"], what["text"], secs, getattr(self, "_by", ""), what.get("keys", ()))

    def test_countdown(self):
        """An example; every click shows the next one: keyboard, mouse, a few keys."""
        self._example = (getattr(self, "_example", -1) + 1) % 3
        what = for_trigger(*(("block_keyboard", ""), ("block_mouse", ""), ("block_key", "W, A"))[self._example], T)
        self.countdown.items = [it for it in self.countdown.items if not it.key.startswith("test:")]
        self.countdown.start("test:" + what["key"], what["icon"], what["text"], 10, T("Ali"), what.get("keys", ()))

    def _names_over(self, b: Binding, donor: Optional[tuple]) -> Optional[dict]:
        """What a gift donation writes over its video (its own choice, see gifts.py); triggers write nothing."""
        if donor is None or not isinstance(b, gifts.Gift):
            return None
        from gift_panel import names_for
        names, wrong = names_for(b, *donor)
        if wrong:
            self.log_activity(T("✗ {file} can't be used: {why}").format(
                file=os.path.basename(media_names.file_for(b.media_path)), why=wrong), error=True)
        return names

    def _show_media(self, b: Binding, donor: Optional[tuple] = None):
        """Show the trigger's picture / GIF / video on this screen and/or the OBS "Rain + media" page.
        *donor*: (name, amount, text) for a gift donation."""
        kind = media_kind(b.media_path)
        if not kind or not os.path.isfile(b.media_path):
            self.log_activity(T("✗ Media file not found: {path}").format(path=b.media_path or "–"), error=True)
            return
        names = self._names_over(b, donor)
        if b.media_screen:
            if self.media_win is None:
                self.media_win = MediaWindow(on_error=lambda t: self.log_activity("✗ " + t, error=True))
            self.media_win.show_media(b.media_path, b.duration, b.media_size, b.media_pos, b.media_volume,
                                      self.style_.rain_screen_monitor, tag=str(id(b)),
                                      first=getattr(self, "_media_first", False), names=names, x=b.media_x, y=b.media_y)
        if b.media_obs and self.obs_cb.isChecked():
            self.obs.publish("media", {"url": self.obs.media_url(b.media_path), "kind": kind,
                                       "secs": b.duration, "size": b.media_size, "pos": b.media_pos, "x": b.media_x, "y": b.media_y,
                                       "vol": b.media_volume, "gif_ms": gif_length_ms(b.media_path),
                                       "tag": str(id(b)), "names": names,
                                       "donate": isinstance(b, gifts.Gift)})      # the videos of the Alerts tab, a new follower's too

    def move_media(self, b: Binding):
        """*b* plays and was moved or sized meanwhile (in its window): it follows at once, here and on the stream."""
        tag = str(id(b))
        if self.media_win is not None:
            self.media_win.move(tag, b.media_size, b.media_pos, b.media_x, b.media_y)
        if b.media_obs and self.obs_cb.isChecked():
            self.obs.publish("media_place", {"tag": tag, "size": b.media_size, "pos": b.media_pos, "x": b.media_x, "y": b.media_y})

    def drop_pending(self, bindings=None):
        """Triggers were stopped (all of them, or *bindings*): actions that fired but still wait – key presses in
        the queue, media waiting for its turn, a shut down counting down – are forgotten, not done later."""
        tags = None if bindings is None else {str(id(b)) for b in bindings}
        n = self.sender.drop(tags) + self.line.drop(bindings)
        if self.media_win is not None:
            n += self.media_win.drop(tags)
        if hasattr(self, "obs_cb") and self.obs_cb.isChecked():
            self.obs.publish("media_drop", {"tags": sorted(tags) if tags is not None else None})
        if self._shutdown_box is not None and (tags is None or self._shutdown_tag in tags):
            self._cancel_shutdown()
            n += 1
        if n:
            self.log_activity(T("⏹ {n} waiting trigger action(s) dropped").format(n=n))

    def _on_block_state(self, state: str):
        if state == "blocking_full":                    # the mouse switched off (admin mode): games can't read it
            self.last_lbl.setText(T("⛔ Mouse switched off: {what}  ·  press Esc 5× to switch it on").format(
                what=self.blocker.describe() or "…"))
        elif state == "mouse_hook_only":
            if time.time() - getattr(self, "_mouse_warned", 0) > 600:      # once in a while, not on every donation
                self._mouse_warned = time.time()
                self.log_activity(T("⚠ Most games still get the mouse: blocking it in a game needs RetChat to run as "
                                    "administrator (button at the top)."), error=True)
        elif state == "blocking":
            self.last_lbl.setText(T("⛔ Blocking input: {what}  ·  press Esc 5× to unblock").format(
                what=self.blocker.describe() or "…"))
            if isend.foreground_is_elevated() and not isend.is_admin():
                self.log_activity(T("✗ The focused app runs as administrator – Windows doesn't let RetChat block "
                                    "its input. Restart RetChat as administrator."), error=True)
        elif state == "unblocked":
            self.countdown.stop("block:")
            self.log_activity(T("✓ Esc pressed 5× – all input unblocked"))
        elif state == "ended":
            self.last_lbl.setText(T("✓ Input unblocked at {t}").format(t=time.strftime('%H:%M:%S')))
        elif state == "error":
            self.countdown.stop("block:")
            self.log_activity(T("✗ Could not block input (Windows refused the input hook)"), error=True)

    def _cancel_shutdown(self):
        import subprocess
        box = self._shutdown_box
        self._shutdown_box = None
        self.countdown.stop("shutdown")
        subprocess.run(["shutdown", "/a"], capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.log_activity(T("✓ Shut down cancelled"))
        if box is not None:
            box.finished.disconnect()
            box.close()
            box.deleteLater()

    def _schedule_shutdown(self, secs: int, word: str, tag: str = ""):
        import subprocess
        if self._shutdown_box is not None:
            return                                        # one is already counting down
        self._shutdown_tag = tag
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        r = subprocess.run(["shutdown", "/s", "/t", str(secs), "/c",
                            f"RetChat: chat trigger '{word}' – shutting down in {secs} s"],
                           capture_output=True, creationflags=flags)
        if r.returncode != 0:
            self.log_activity(T("✗ Shut down failed: {e}").format(
                e=(r.stderr or r.stdout or b"").decode(errors="replace").strip() or r.returncode), error=True)
            return
        self.log_activity(T("⏻ Shutting down the PC in {s} s (trigger '{word}')").format(s=secs, word=word),
                          error=True)
        box = QMessageBox(QMessageBox.Icon.Warning, "RetChat",
                          T("A chat trigger ('{word}') is shutting down this PC in {s} seconds.").format(
                              word=word, s=secs), parent=self)
        cancel = box.addButton(T("Cancel shut down"), QMessageBox.ButtonRole.RejectRole)
        box.addButton(T("Let it shut down"), QMessageBox.ButtonRole.AcceptRole)
        box.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        box.setModal(False)
        self._shutdown_box = box

        def done(_):
            self._shutdown_box = None
            if box.clickedButton() is cancel:
                self.countdown.stop("shutdown")
                subprocess.run(["shutdown", "/a"], capture_output=True, creationflags=flags)
                self.log_activity(T("✓ Shut down cancelled"))
        box.finished.connect(done)
        box.show()
        box.raise_()

    def reset_points(self):
        for b in self.bm.bindings:
            b.reset()
            b.last_fire = 0
        self._dirty_bindings = True

    # ── periodic ──────────────────────────────────────────────────────────────
    def _periodic(self):
        now = time.time()
        self._save_look = getattr(self, "_save_look", 0) + 1
        if self._save_look % 10 == 0:                  # every 5 s
            self.save_if_changed()
        n = sum(1 for t in self._rate if now - t < 60)
        live = sum(1 for r in self.rows.values() if r.state == "live")
        self.rate_lbl.setText(T("{live} connected · {n} msg/min").format(live=live, n=n))
        cooling = any(b.cooling() for b in self.bm.bindings)
        ended, self._was_cooling = getattr(self, "_was_cooling", False) and not cooling, cooling
        if getattr(self, "_dirty_bindings", False) or cooling or ended:     # ended: one last look without the time
            self._dirty_bindings = False
            for r in self.brows:
                r.refresh()
            self.progress.refresh()
            if self.overlay:
                self.overlay.progress.refresh()
            self._obs_progress()
        for r in self.rows.values():
            r.refresh()

    def _check_elevation(self):
        self._refresh_system_proxy()
        admin = isend.is_admin()
        if getattr(self, "_admin_shown", None) != admin:
            self._admin_shown = admin
            self.admin_btn.set_admin(admin)
            self.admin_btn.setToolTip(T(
                "RetChat runs as administrator: key presses reach every game, and \"Block the mouse\" works in games."
                if admin else
                "Restarts RetChat as administrator. Needed when a game runs as administrator (key presses), and to "
                "block the mouse inside games."))
        if self.isActiveWindow():
            return
        title = isend.foreground_title()
        if not admin and title and isend.foreground_is_elevated():
            self.elev_warn.setText(T("⚠  '{title}' runs as administrator – Windows will block key presses "
                                     "to it. Click 'Turn on admin mode' at the top.").format(title=title[:50]))
            self.elev_warn.show()
        else:
            self.elev_warn.hide()

    # ── updates ─────────────────────────────────────────────────────────────────
    # ── packs: themes and looks from GitHub / files ───────────────────────────
    def _build_pack_bar(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("packBar")
        bar.setStyleSheet("QFrame#packBar{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #0f766e,stop:1 #14b8a6);}"
                          "QFrame#packBar QLabel{color:white;background:transparent;}"
                          "QFrame#packBar QPushButton{background:white;color:#0f5c56;border:none;border-radius:7px;"
                          "padding:5px 14px;font-weight:700;}"
                          "QFrame#packBar QPushButton#packClose{background:transparent;color:white;padding:2px 8px;}")
        h = QHBoxLayout(bar)
        h.setContentsMargins(14, 6, 10, 6)
        self.pack_bar_text = QLabel("")
        h.addWidget(self.pack_bar_text, 1)
        self.pack_bar_btn = QPushButton(T("Get them"))
        self.pack_bar_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pack_bar_btn.clicked.connect(self.download_packs)
        h.addWidget(self.pack_bar_btn)
        x = QPushButton("✕")
        x.setObjectName("packClose")
        x.setToolTip(T("Hide until RetChat starts again"))
        x.clicked.connect(bar.hide)
        h.addWidget(x)
        bar.hide()
        self.pack_bar = bar
        return bar

    def check_packs(self, manual: bool):
        """Ask GitHub's pack index for new / updated packs (in the background)."""
        import threading
        import pack_hub
        if manual:
            self.pack_status.setText(T("Looking on GitHub for new themes…"))
            self.pack_get_btn.setEnabled(False)

        def work():
            try:
                found = pack_hub.updates(pack_hub.fetch_index(), VERSION)
                self.bridge.packs_found.emit(found, manual, "")
            except Exception as exc:
                self.bridge.packs_found.emit([], manual, str(exc))
        threading.Thread(target=work, daemon=True, name="PackCheck").start()

    def _pack_label(self, e: dict) -> str:
        return packs.label(e.get("name") or {}, i18n.LANG, e.get("id", "?"))

    def _on_packs_found(self, found, manual: bool, err: str):
        self._pack_updates = list(found or [])
        self.pack_get_btn.setEnabled(True)
        if err:
            if manual:
                self.pack_status.setText(T("Could not reach GitHub ({e}).").format(e=err))
            return
        if not found:
            if manual:
                self.pack_status.setText(T("You have all themes and looks – nothing new on GitHub."))
            return
        names = ", ".join(self._pack_label(e) for e in found[:4]) + ("…" if len(found) > 4 else "")
        if manual:
            self.download_packs()
            return
        self.pack_bar_text.setText("🎨  " + T("{n} new themes or looks are available: {names}").format(n=len(found), names=names))
        self.pack_bar.show()

    def download_packs(self):
        import threading
        import pack_hub
        todo = list(self._pack_updates)
        if not todo:
            return
        self.pack_bar.hide()
        self.pack_get_btn.setEnabled(False)

        def work():
            ok, errs = [], []
            for e in todo:
                self.bridge.packs_progress.emit(T("Downloading {name}…").format(name=self._pack_label(e)))
                try:
                    pack_hub.install(e, VERSION)
                    ok.append(self._pack_label(e))
                except Exception as exc:
                    errs.append(f"{self._pack_label(e)}: {exc}")
            self.bridge.packs_done.emit(ok, "; ".join(errs))
        threading.Thread(target=work, daemon=True, name="PackDownload").start()

    def _on_packs_done(self, ok, err: str):
        self.pack_get_btn.setEnabled(True)
        self._pack_updates = []
        packs.refresh(VERSION)
        self.rebuild_theme_grid()
        self.refresh_packs_ui()
        msg = T("Installed: {names}").format(names=", ".join(ok)) if ok else ""
        if err:
            msg = (msg + "  ·  " if msg else "") + T("Not installed: {e}").format(e=err)
        self.pack_status.setText(msg)
        if ok:
            self.log_activity("🎨 " + msg)

    def install_pack_file(self):
        import pack_hub
        path, _ = QFileDialog.getOpenFileName(self, T("Install a pack"), str(downloads_dir()),
                                              T("Pack (pack.json or .zip)") + " (pack.json *.zip)")
        if not path:
            return
        if Path(path).name.lower() == "pack.json":
            path = str(Path(path).parent)
        try:
            pack = pack_hub.install_from(path, VERSION)
        except Exception as exc:
            QMessageBox.warning(self, "RetChat", T("This pack can't be installed:\n{e}").format(e=exc))
            return
        self.rebuild_theme_grid()
        self.refresh_packs_ui()
        self.pack_status.setText(T("Installed: {names}").format(names=packs.label(pack["name"], i18n.LANG, pack["id"])))

    def remove_pack(self, pid: str):
        import pack_hub
        pack = packs.get(pid)
        if not pack:
            return
        name = packs.label(pack["name"], i18n.LANG, pid)
        if QMessageBox.question(self, "RetChat", T("Remove “{name}”?").format(name=name)) != QMessageBox.StandardButton.Yes:
            return
        if packs.is_pack_fx(self.style_.theme_fx) and self.style_.theme_fx == packs.fx_of(pid):
            self.style_.theme_fx = "none"
        pack_hub.remove(pid, VERSION)
        self.rebuild_theme_grid()
        self.refresh_packs_ui()
        self._apply_style()

    def open_packs_folder(self):
        from PyQt6.QtGui import QDesktopServices
        from PyQt6.QtCore import QUrl
        d = packs.packs_dir()
        try:
            d.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(d)))

    def rebuild_theme_grid(self):
        """Put a fresh theme grid in place (after packs were added or removed) – no restart needed."""
        old = getattr(self, "_theme_grid", None)
        if old is None:
            return
        while old.count():
            it_ = old.takeAt(0)
            if it_.widget():
                it_.widget().hide()
                it_.widget().deleteLater()
        idx = self._theme_row.indexOf(old)
        self._theme_row.removeItem(old)
        self._theme_grid = theme_grid(self.apply_theme)
        self._theme_row.insertLayout(idx, self._theme_grid)

    def refresh_packs_ui(self):
        if hasattr(self, "pack_count_lbl"):
            allp = packs.all_packs()
            dl = sum(1 for p_ in allp if p_.get("source") != "bundled")
            self.pack_count_lbl.setText(T("{n} installed · {d} downloaded").format(n=len(allp), d=dl))
        while self.pack_list.count():
            it_ = self.pack_list.takeAt(0)
            if it_.widget():
                it_.widget().hide()
                it_.widget().deleteLater()
        for pk in packs.all_packs():
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(4, 0, 0, 0)
            what = []
            if pk["theme"]:
                what.append(T("theme"))
            for u in pk["users"]:
                what.append(T("look for {names}").format(names=", ".join(u["names"][:3])))
            src = T("built in") if pk.get("source") == "bundled" else T("downloaded")
            t = QLabel(f"<b>{packs.label(pk['name'], i18n.LANG, pk['id'])}</b> {pk['version']} · "
                       f"{' · '.join(what)} · <span style='color:#8a90a8'>{src}</span>")
            t.setProperty("noTranslate", True)
            t.setWordWrap(True)
            h.addWidget(t, 1)
            if pk.get("source") != "bundled":
                x = QPushButton("✕")
                x.setObjectName("ghost")
                x.setFixedSize(26, 22)
                x.setToolTip(T("Remove"))
                x.clicked.connect(lambda _, p_=pk["id"]: self.remove_pack(p_))
                h.addWidget(x)
            self.pack_list.addWidget(row)
        bad = len(packs.PROBLEMS)
        if bad:
            w = label(T("{n} pack(s) could not be loaded – see pack_tool.py validate").format(n=bad), muted=True)
            w.setProperty("noTranslate", True)
            self.pack_list.addWidget(w)

    def _build_update_bar(self) -> QWidget:
        """A slim bar at the very top that appears when a newer RetChat is out."""
        bar = QFrame()
        bar.setObjectName("updateBar")
        bar.setStyleSheet("QFrame#updateBar{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #5b3fd9,stop:1 #7c5cff);}"
                          "QFrame#updateBar QLabel{color:white;background:transparent;}"
                          "QFrame#updateBar QPushButton{background:white;color:#3b2a8f;border:none;border-radius:7px;"
                          "padding:5px 14px;font-weight:700;}"
                          "QFrame#updateBar QPushButton:disabled{background:#d9d2ff;color:#6b5fb0;}"
                          "QFrame#updateBar QPushButton#updClose{background:transparent;color:white;padding:2px 8px;}")
        h = QHBoxLayout(bar)
        h.setContentsMargins(14, 6, 10, 6)
        self.upd_text = QLabel("")
        self.upd_text.setTextFormat(Qt.TextFormat.RichText)
        self.upd_text.setOpenExternalLinks(True)
        h.addWidget(self.upd_text, 1)
        self.upd_btn = QPushButton(T("Update now"))
        self.upd_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.upd_btn.clicked.connect(lambda: self.download_update())
        h.addWidget(self.upd_btn)
        x = QPushButton("✕")
        x.setObjectName("updClose")
        x.setToolTip(T("Hide until RetChat starts again"))
        x.clicked.connect(bar.hide)
        h.addWidget(x)
        bar.hide()
        self.update_bar = bar
        return bar

    def start_update_check(self, manual: bool = False):
        import threading
        import updater
        if manual:
            self.upd_status.setText(T("Checking GitHub…"))

        def work():
            try:
                self.bridge.update_found.emit(updater.check(VERSION), manual)
            except Exception as exc:                      # offline etc.: only a manual check says so
                if manual:
                    self.bridge.update_failed.emit(str(exc), False)
        threading.Thread(target=work, daemon=True, name="UpdateCheck").start()

    def _on_update_found(self, info, manual: bool):
        if not info:
            if manual:
                self.upd_status.setText(T("You have the latest version ({v}).").format(v=VERSION))
            return
        self._update_info = info
        self.upd_status.setText(T("RetChat {v} is available.").format(v=info["version"]))
        self.upd_text.setText("🎉  " + T("A new version is available: <b>RetChat {v}</b> (you have {cur}).").format(
            v=info["version"], cur=VERSION) + f"  <a href='{info['page']}' style='color:white'>" + T("What's new") + "</a>")
        self.upd_btn.setEnabled(bool(info.get("url")))
        self.upd_btn.setText(T("Update now"))
        self.update_bar.show()

    def download_update(self, fresh: bool = False):
        import threading
        import updater
        info = self._update_info
        if not info or self._updating:
            return
        if not fresh:
            # The bar may have been found days ago (e.g. 4.4) while newer versions came out since: always ask
            # GitHub again for the newest release, so the update goes straight to it – never step by step.
            self._updating = True
            self.upd_btn.setEnabled(False)
            self.upd_btn.setText(T("Looking for the newest version…"))

            def recheck():
                try:
                    new = updater.check(VERSION)
                except Exception:
                    new = None                           # offline for a moment: use what we found before
                self.bridge.update_latest.emit(new)
            threading.Thread(target=recheck, daemon=True, name="UpdateRecheck").start()
            return
        # where to save it: the usual place (next to RetChat.exe, else Downloads …) unless the user picks another
        name = info.get("name") or f"RetChat_{info['version']}.exe"
        start = str(updater.download_dir() / name)
        while True:
            path_, _f = QFileDialog.getSaveFileName(self, T("Where to save RetChat {v}").format(v=info["version"]),
                                                    start, T("Programs (*.exe)"))
            if not path_:
                return                                   # cancelled: nothing downloaded
            target = Path(path_)
            if target.suffix.lower() != ".exe":
                target = target.with_name(target.name + ".exe")
            if updater.can_write(target.parent):
                break
            QMessageBox.warning(self, T("Update"), T("RetChat can't write to {folder} – please choose another folder "
                                                     "(e.g. Downloads).").format(folder=str(target.parent)))
            start = str(updater.download_dir() / target.name)
        self._updating = True
        self.upd_btn.setEnabled(False)
        self.upd_btn.setText(T("Downloading…"))

        def work():
            try:
                path = updater.download(info, folder=target.parent, name=target.name,
                                        progress=lambda d, t: self.bridge.update_progress.emit(d, t))
                self.bridge.update_ready.emit(str(path))
            except Exception as exc:
                self.bridge.update_failed.emit(str(exc), True)
        threading.Thread(target=work, daemon=True, name="UpdateDownload").start()

    def _on_update_latest(self, new):
        import updater
        self._updating = False
        if new and updater.is_newer(new.get("version", ""), (self._update_info or {}).get("version", "")):
            self._on_update_found(new, False)
        self.upd_btn.setEnabled(True)
        self.download_update(fresh=True)

    def _on_update_progress(self, done: int, total: int):
        pct = int(done * 100 / total) if total else 0
        mb = done / 1048576
        self.upd_btn.setText(T("Downloading… {p}%").format(p=pct) if total else f"{mb:.0f} MB")

    def _on_update_ready(self, path: str):
        import updater
        self.upd_text.setText("✓  " + T("RetChat {v} is downloaded – starting it now…").format(
            v=self._update_info["version"]))
        self.upd_btn.setText(T("Starting…"))
        self.save_settings()
        try:
            updater.launch(Path(path))
        except Exception as exc:
            self._on_update_failed(str(exc), True)
            return
        QTimer.singleShot(800, self.close)              # the new version takes over

    def _on_update_failed(self, err: str, during_download: bool):
        self._updating = False
        page = (self._update_info or {}).get("page") or "https://github.com/DrPlaguePutMask/RetChat/releases/latest"
        if during_download:
            self.upd_text.setText("⚠  " + T("The update could not be downloaded ({e}).").format(e=err[:80]) +
                                  f"  <a href='{page}' style='color:white'>" + T("Download it from GitHub") + "</a>")
            self.upd_btn.setText(T("Try again"))
            self.upd_btn.setEnabled(True)
            self.update_bar.show()
        else:
            self.upd_status.setText(T("Could not check for updates ({e}).").format(e=err[:80]))

    # ── welcome tutorial ────────────────────────────────────────────────────────
    def show_welcome(self):
        """Open the welcome tutorial again; its choices are added to the current settings."""
        from onboarding import Welcome
        old = i18n.LANG
        wz = Welcome(self.images, theme_grid, app_logo(), self, self.style_)
        wz.exec()
        res = wz.result
        new = res.get("lang", old)
        i18n.LANG = old                                    # the tutorial switched it live; the window keeps its own
        app_ = QApplication.instance()
        app_.setLayoutDirection(Qt.LayoutDirection.RightToLeft if old == "fa" else Qt.LayoutDirection.LeftToRight)
        app_.setStyleSheet(theme.STYLE + theme.checkbox_css())
        if res.get("finished"):
            self.apply_welcome(res)
        if new != old:
            self._change_language(new)

    def apply_welcome(self, res: dict):
        """Use what the user picked in the welcome tutorial."""
        if res.get("theme"):
            self.apply_theme(res["theme"])
        extra = dict(res.get("colors") or {})
        extra.update(res.get("look") or {})              # layout / new-message animation / fade picked there
        if res.get("font_size"):
            extra["font_size"] = int(res["font_size"])
        if extra:
            for k_, v_ in extra.items():
                setattr(self.style_, k_, v_)
            self._sync_look_widgets()
            self._apply_style()
        tr = res.get("trigger") or {}
        if res.get("finished") and tr.get("on") and tr.get("word") and tr.get("key"):
            try:
                isend.parse_key(tr["key"])
                ok_key = True
            except ValueError:
                ok_key = False
            if ok_key and not any(b.word.lower() == tr["word"].lower() for b in self.bm.bindings):
                self.bm.ensure_groups()
                self.bm.bindings.append(Binding(word=tr["word"], key=tr["key"], threshold=max(1, int(tr["times"])),
                                                match="word", weights={r: 1 for r in ROLES},
                                                group=self._default_group()))
                self.bm.ensure_groups()
                self.rebuild_bindings()
        links = res.get("links") or [] if res.get("finished") else []
        px = res.get("proxy") or {}
        if any(route == "custom" for _, route in links) and px:
            self.proxy_type.setCurrentIndex(max(0, self.proxy_type.findData(px.get("type", "socks5"))))
            self.proxy_host.setText(px.get("host") or "127.0.0.1")
            self.proxy_port.setValue(int(px.get("port") or 10808))
        for url, route in links:
            self.add_target(url, connect=True, route=route)
        self.save_settings()

    def _change_language(self, code: str):
        if code == i18n.LANG:
            self.lang_btns[code].setChecked(True)
            return
        if QMessageBox.question(self, "RetChat", FA_EN_RESTART[code]) != QMessageBox.StandardButton.Yes:
            self.lang_btns[i18n.LANG].setChecked(True)       # stay on the current language
            return
        self._lang_next = code
        self.save_settings()
        self._restart()

    def restart_admin(self):
        if isend.is_admin():
            return
        self.save_settings()
        if isend.relaunch_as_admin():
            self.donations.stop_all()
            self.hub.shutdown()
            QApplication.quit()

    # ── overlay ───────────────────────────────────────────────────────────────
    def toggle_overlay(self):
        if self.overlay:
            self.overlay.close()
            return
        self.overlay = OverlayWindow(self.images, self.style_)
        self.overlay.closed.connect(self._overlay_closed)
        self.overlay.view.set_messages(list(self.messages))
        self.pins.overlay()
        self.overlay.viewer_bar.set_theme(self.style_)
        self._refresh_viewers()
        self.overlay.progress.set_look(*self._bar_look())
        self.overlay.progress.rebuild(self.visible_bars("overlay"))
        self.games.attach_overlay(self.overlay)
        geo = getattr(self, "_overlay_geo", None)
        if geo:
            self.overlay.setGeometry(*geo)
        self.overlay.show()
        self.overlay.glass.refresh()
        self.overlay_btn.setText(T("⧉  Close overlay"))
        if self.viewer_windows and all(w.cfg["locked"] for w in self.viewer_windows):
            self.overlay.set_locked(True)           # counters are locked → lock the overlay the same way
        self._sync_lock_btn()

    def _overlay_closed(self):
        self.overlay.glass.stop()
        g = self.overlay.geometry()
        self._overlay_geo = (g.x(), g.y(), g.width(), g.height())
        self.overlay = None
        self.overlay_btn.setText(T("⧉  Overlay"))
        self._sync_lock_btn()

    def _locked_now(self) -> bool:
        if self.overlay:
            return self.overlay.locked
        return bool(self.viewer_windows) and all(w.cfg["locked"] for w in self.viewer_windows)

    def _sync_lock_btn(self):
        if not hasattr(self, "lock_btn"):
            return
        lock = self._locked_now()
        self.lock_btn.setEnabled(bool(self.overlay or self.viewer_windows))
        self.lock_btn.setText("🔒" if lock else "🔓")
        self.lock_btn.setProperty("active", lock)
        self.lock_btn.style().unpolish(self.lock_btn)
        self.lock_btn.style().polish(self.lock_btn)

    def toggle_lock(self):
        """Lock / unlock the chat overlay and every viewer counter together (locked = click-through)."""
        if not (self.overlay or self.viewer_windows):
            return
        lock = not self._locked_now()
        if self.overlay:
            self.overlay.set_locked(lock)
        for w in self.viewer_windows:
            w.set_locked(lock)
        self._sync_lock_btn()

    def _keep_on_top(self):
        """Games sometimes push always-on-top windows behind them; put ours back on top (without focusing)."""
        if sys.platform != "win32":
            return
        import ctypes
        wins = [self.overlay, *self.viewer_windows, self.countdown]
        for w in wins:
            if w is not None and w.isVisible():
                try:
                    ctypes.windll.user32.SetWindowPos(int(w.winId()), -1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
                except Exception:
                    pass

    # ── misc ──────────────────────────────────────────────────────────────────
    def clear_chat(self):
        self.pins.unpin()
        self.messages.clear()
        self.view.clear_chat()
        if self.overlay:
            self.overlay.view.clear_chat()
        if self.obs_cb.isChecked():
            self.obs.publish("clear", {})

    def save_json(self):
        path, _ = QFileDialog.getSaveFileName(self, T("Save chat"), "chat.json", "JSON (*.json)")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(list(self.messages), f, ensure_ascii=False, indent=2)
            self.view.log(T("Saved {n} messages → {path}").format(n=len(self.messages), path=path))

    # ── settings ──────────────────────────────────────────────────────────────
    def save_settings(self):
        if self._settings_locked:
            return
        text = json.dumps(self._settings_data(), ensure_ascii=False, indent=2)
        try:
            settings_backup.safe_write(SETTINGS, text)
        except Exception as e:
            self.view.log(f"Could not save settings: {e}", "#ff8a8a")
        self._saved_text = text
        self._write_backup()

    def save_if_changed(self):
        """Some switches only change a value: looked at every few seconds, so nothing is lost when the PC goes off."""
        if not self._settings_locked and not self._quitting:
            text = json.dumps(self._settings_data(), ensure_ascii=False, indent=2)
            if text != getattr(self, "_saved_text", ""):
                self.save_settings()

    def _settings_data(self) -> dict:
        return {
            "version": VERSION,
            "geometry": bytes(self.saveGeometry().toBase64()).decode(),
            "split": bytes(self.split.saveState().toBase64()).decode() if hasattr(self, "split") else "",
            "targets": [r.target.to_str() for r in self.rows.values()],
            "connected": [r.target.to_str() for r in self.rows.values() if r.state != "stopped"],
            "routes": {r.target.to_str(): r.route_mode for r in self.rows.values()},
            "proxy": {"type": self.proxy_type.currentData(), "host": self.proxy_host.text().strip(),
                      "port": self.proxy_port.value()},
            "add_route": self.add_route.currentData(),
            "bindings": [b.to_dict() for b in self.bm.bindings],
            "gifts": [g.to_dict() for g in self.gifts],
            "gift_order": self.gift_order,
            "gift_groups": self.gift_groups.to_list(),
            "follow_video": self.follow_video.to_dict(),
            "event_videos": {ev: v.to_dict() for ev, v in self.event_videos.items() if v.media_path},
            "groups": [{"name": k, **v} for k, v in self.bm.groups.items()],
            "exclusive_groups": self.exclusive_groups,
            "check_updates": self.check_updates,
            "check_packs": self.check_packs_on,
            "seen_packs": dict(NEW_PACKS["seen"] or {}),
            "style": self.style_.to_dict(),
            "scancode": self.sender.use_scancode,
            "animate": self.images.animate,
            "bots": ", ".join(self.bot_list.names()),
            "not_bots": self.not_bot_list.names(),
            "bots_hidden_v43": True,
            "look_section": getattr(self, "_look_section", "style"),
            "count_bots": self.bm.count_bots,
            "donation_line": {"max_block": self.line.max_block, "rest": self.line.rest, "v": 2},
            "obs": {"enabled": self.obs_cb.isChecked(), "port": self.obs_port.value(),
                    "lan": self.obs_lan.isChecked(), "ip": self.obs_ip.currentText().strip()},
            "overlay_geo": getattr(self, "_overlay_geo", None),
            "viewer_windows": [w.to_cfg() for w in self.viewer_windows],
            "games": self.games.to_cfg(),
            "tab": self.tabs.currentIndex(),
            "lang": getattr(self, "_lang_next", i18n.LANG),
        }

    def _from_backup(self) -> dict:
        """The settings file can't be read: it is kept aside, and the newest copy that can be read is used."""
        try:
            shutil.copyfile(SETTINGS, SETTINGS.with_suffix(".broken.json"))
        except OSError:
            pass
        for f in backups():
            data = settings_backup.read(f)
            if data:
                self.view.log(T("Your settings file was damaged. RetChat uses the backup of {d}.").format(d=f.stem.replace("RetChat-settings-", "")))
                return data
        return {}

    def load_settings(self):
        data, migrated = {}, False
        try:
            if SETTINGS.exists():
                data = json.loads(SETTINGS.read_text(encoding="utf-8"))
            elif OLD_SETTINGS.exists():
                old = json.loads(OLD_SETTINGS.read_text(encoding="utf-8"))
                migrated = True
                data = {
                    "targets": old.get("targets", []),
                    "bindings": old.get("bindings", []),
                    "style": {"font_size": max(10, old.get("font_size", 13)),
                              "color_text": old.get("color_msg", "#e6e8ef"),
                              "color_user": old.get("color_user", "#7cc4ff"),
                              "bg_alpha": old.get("bg_alpha", 1.0)},
                }
        except Exception as e:
            self.view.log(f"Could not read settings: {e}", "#ff8a8a")
            data = self._from_backup()
        if data.get("geometry"):
            from PyQt6.QtCore import QByteArray
            self.restoreGeometry(QByteArray.fromBase64(data["geometry"].encode()))
        else:                                        # first start: a roomy window, settings fully visible
            self._first_start_size()
        if data.get("split"):
            try:
                from PyQt6.QtCore import QByteArray
                self.split.restoreState(QByteArray.fromBase64(data["split"].encode()))
            except Exception:
                pass
        saved_style = data.get("style", {}) or {}
        self.style_.__dict__.update(ChatStyle.from_dict(saved_style).__dict__)
        if saved_style and "name_bg" not in saved_style:    # before the name tab existed
            self.style_.name_scale = ChatStyle().name_scale
        if saved_style and "layout" not in saved_style:     # settings from before bubbles existed
            self.style_.bg_alpha = 0.0                          # → background only behind messages
        self.sender.use_scancode = data.get("scancode", True)
        self.key_mode.setCurrentIndex(0 if self.sender.use_scancode else 1)
        self.images.animate = data.get("animate", True)
        self.anim_cb.setChecked(self.images.animate)
        self.bot_list.set_names(data.get("bots", DEFAULT_BOTS))
        self.not_bot_list.set_names(data.get("not_bots") or [])
        self._bots_changed(save=False)
        if saved_style and not data.get("bots_hidden_v43"):  # 4.3: bot messages are hidden by default
            self.style_.show_bots = False
        self.show_look_section(data.get("look_section") or "style")
        self.bm.count_bots = bool(data.get("count_bots", False))
        dl = data.get("donation_line") if isinstance(data.get("donation_line"), dict) else {}
        if dl.get("v", 1) < 2 and dl.get("max_block") == 60:
            dl = {}                                     # the first test versions' default, nobody chose it: now no break
        self.line.max_block = max(0.0, min(3600.0, float(dl.get("max_block", 0))))
        self.line.rest = max(1.0, min(600.0, float(dl.get("rest", 10))))
        self.donation_panel.load_line(self.line.max_block, self.line.rest)
        self.count_bots_cb.setChecked(self.bm.count_bots)
        obs = data.get("obs") or {}
        self.obs_port.setValue(int(obs.get("port", 8787)))
        ip = obs.get("ip")
        if ip and ip in [self.obs_ip.itemText(i) for i in range(self.obs_ip.count())]:
            self.obs_ip.setCurrentText(ip)          # only if this PC still has that address
        self.obs_lan.blockSignals(True)
        self.obs_lan.setChecked(bool(obs.get("lan")))
        self.obs_lan.blockSignals(False)
        for w_ in self.obs_lan_row:
            w_.setEnabled(self.obs_lan.isChecked())
        self._refresh_obs_links()
        if obs.get("enabled", True):                 # on unless turned off: most streamers use OBS
            self.obs_cb.setChecked(True)
        self._overlay_geo = data.get("overlay_geo")
        for cfg in data.get("viewer_windows") or []:
            if isinstance(cfg, dict):
                self.new_viewer_window(cfg, save=False)
        self.bm.bindings = []
        for d in data.get("bindings", []):
            b_ = Binding.from_dict(d)
            if "color_theme" not in d and not self.style_.bars_follow_theme:
                b_.color_theme = False               # older settings: "bars follow the theme" off meant each trigger's own colour
            self.bm.bindings.append(b_)
        self.gifts = gifts.load(data.get("gifts"))
        self.gift_groups = gifts.Groups(data.get("gift_groups"))
        self.gift_order = data.get("gift_order") if data.get("gift_order") in gifts.ORDERS else "new"
        self.gift_list.set_order(self.gift_order)
        self.follow_video = follows.load(data.get("follow_video"))
        ev_ = data.get("event_videos") if isinstance(data.get("event_videos"), dict) else {}
        self.event_videos = {ev: follows.load(ev_.get(ev), ev) for ev in self.event_videos}
        self._events_changed()
        self.bm.groups = {}
        for g in data.get("groups") or []:
            if g.get("name"):
                self.bm.groups[g["name"]] = {"active": bool(g.get("active", True)),
                                             "collapsed": bool(g.get("collapsed", False))}
                if isinstance(g.get("bar"), dict):   # the group's bar settings (new triggers start with them)
                    self.bm.groups[g["name"]]["bar"] = dict(g["bar"])
        self.exclusive_groups = bool(data.get("exclusive_groups", False))
        self.check_updates = bool(data.get("check_updates", True))
        self.check_packs_on = bool(data.get("check_packs", True))
        seen = data.get("seen_packs")
        if not isinstance(seen, dict):               # first time with this version: nothing new yet except what 4.6 adds
            seen = {} if data else {p_["id"]: p_["version"] for p_ in packs.all_packs()}
            for p_ in packs.all_packs():
                if p_["id"] in EXAMPLE_PACKS:
                    seen[p_["id"]] = p_["version"]
        NEW_PACKS["seen"] = {str(k): str(v) for k, v in seen.items()}
        NEW_PACKS["on_seen"] = lambda: (self.rebuild_theme_grid(), self.save_settings())
        self.rebuild_theme_grid()
        self.packs_cb.blockSignals(True)
        self.packs_cb.setChecked(self.check_packs_on)
        self.packs_cb.blockSignals(False)
        self.upd_cb.blockSignals(True)
        self.upd_cb.setChecked(self.check_updates)
        self.upd_cb.blockSignals(False)
        self.exclusive_cb.setChecked(self.exclusive_groups)
        self.rebuild_bindings()
        self._sync_look_widgets()
        self._apply_style()
        px = data.get("proxy") or {}
        for w in (self.proxy_type, self.proxy_host, self.proxy_port):
            w.blockSignals(True)
        self.proxy_type.setCurrentIndex(max(0, self.proxy_type.findData(px.get("type", "socks5"))))
        self.proxy_host.setText(px.get("host") or "127.0.0.1")
        self.proxy_port.setValue(int(px.get("port") or 10808))
        for w in (self.proxy_type, self.proxy_host, self.proxy_port):
            w.blockSignals(False)
        self.add_route.setCurrentIndex(max(0, self.add_route.findData(data.get("add_route", "direct"))))
        self._refresh_system_proxy()
        routes = data.get("routes") or {}
        connected = set(data.get("connected", []))
        for t in data.get("targets", []):
            pt = parse_target(t)
            self.add_target(t, connect=pt is not None and pt.to_str() in connected,
                            route=routes.get(pt.to_str() if pt else t, "direct"))
        self.add_err.hide()
        self.tabs.setCurrentIndex(int(data.get("tab", 0)))
        self.games.load_cfg(data.get("games") or {})
        if migrated:
            self.view.log(T("Imported your channels and triggers from RetChat 1.x. Press Connect to start."))
        elif not self.rows:
            self.view.log(T("Welcome! Add a channel in the Channels tab, then set up triggers."))

    def closeEvent(self, e):
        self.donation_panel.save_keys()
        self.save_settings()
        self._quitting = True
        for w in list(self.viewer_windows):
            w.close()
        if self.overlay:
            self.overlay.close()
        self.donations.stop_all()
        self.hub.shutdown()
        self.book.close()
        self.followers.save()
        super().closeEvent(e)


def note_errors(show=None):
    """An error in one button or timer must not close RetChat (that is what Qt does otherwise): it goes to
    ~/.retchat2_errors.txt, and *show(text)* says so."""
    import traceback
    path, busy = SETTINGS.with_name(".retchat2_errors.txt"), []

    def hook(kind, exc, tb):
        if issubclass(kind, KeyboardInterrupt) or busy:
            return
        busy.append(1)
        try:
            if path.exists() and path.stat().st_size > 500_000:
                path.unlink()
            with open(path, "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  RetChat {VERSION}\n"
                        + "".join(traceback.format_exception(kind, exc, tb)) + "\n")
            if show:
                show(f"✗ {kind.__name__}: {exc}")
        except Exception:
            pass
        finally:
            busy.clear()
    sys.excepthook = hook


def main():
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("drplague.retchat.2")
        except Exception:
            pass
    note_errors()
    first_run = not SETTINGS.exists() and not OLD_SETTINGS.exists()
    try:
        i18n.LANG = json.loads(SETTINGS.read_text(encoding="utf-8")).get("lang", "en") if SETTINGS.exists() else "en"
    except Exception:
        i18n.LANG = "en"
    if first_run:                                   # suggest Persian when Windows is set to Persian
        from PyQt6.QtCore import QLocale
        if QLocale.system().language() == QLocale.Language.Persian:
            i18n.LANG = "fa"
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    if i18n.LANG == "fa":
        app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app.setStyle("Fusion")
    theme.make_dark(app)
    app.setStyleSheet(theme.STYLE + theme.checkbox_css())
    if app_logo():
        app.setWindowIcon(QIcon(app_logo()))
    def use_language():
        try:
            i18n.LANG = json.loads(SETTINGS.read_text(encoding="utf-8")).get("lang", i18n.LANG)
        except Exception:
            pass
        app.setLayoutDirection(Qt.LayoutDirection.RightToLeft if i18n.LANG == "fa" else Qt.LayoutDirection.LeftToRight)
        app.setStyleSheet(theme.STYLE + theme.checkbox_css())

    if first_run and backups():                     # the settings file is gone, but a backup copy exists
        newest = backups()[0]
        data = settings_backup.read(newest)
        if data:
            i18n.LANG = data.get("lang", i18n.LANG)
            use_language()
            day = newest.stem.replace("RetChat-settings-", "")
            ask = QMessageBox(QMessageBox.Icon.Question, "RetChat",
                              T("RetChat couldn't find its settings, but there is a backup of them from {d}.\n\n"
                                "Restore your channels, triggers and look from it?").format(d=day))
            yes = ask.addButton(T("Restore"), QMessageBox.ButtonRole.YesRole)
            ask.addButton(T("Start fresh"), QMessageBox.ButtonRole.NoRole)
            ask.exec()
            if ask.clickedButton() is yes:
                try:
                    shutil.copyfile(newest, SETTINGS)
                    settings_backup.put_extras(data, extra_files(), only_missing=True)
                    first_run = False
                    use_language()
                except Exception:
                    pass

    def import_first_run(parent) -> bool:
        path, _ = QFileDialog.getOpenFileName(parent, T("Import settings"), str(backup_dir()),
                                              T("RetChat settings") + f" (*.json *{settings_backup.EXT})")
        if not path:
            return False
        data = settings_backup.read(path)
        if data is None:
            QMessageBox.warning(parent, "RetChat", T("This file doesn't contain RetChat settings."))
            return False
        try:
            parts = settings_backup.parts_in(data)
            bring_files(path, data, parts)
            use = settings_backup.pick(data, parts)
            settings_backup.put_extras(use, extra_files())
            if use.get("x_donations"):
                book = donation_book.DonationBook(SETTINGS.with_name(".retchat2_donation_list.db"))
                book.merge(use["x_donations"])
                book.close()
            settings_backup.safe_write(SETTINGS, json.dumps({k: v for k, v in use.items() if not k.startswith("x_")}, ensure_ascii=False, indent=2))
        except Exception as e:
            QMessageBox.warning(parent, "RetChat", T("Could not save the file ({e}).").format(e=e))
            return False
        return True

    packs.refresh(VERSION)                          # downloaded themes / looks (the tutorial's theme grid shows them)
    welcome = None
    if first_run:                                   # first start: the welcome tutorial
        from onboarding import Welcome
        wz = Welcome(ImageCache(), theme_grid, app_logo(), import_settings=import_first_run)
        wz.exec()
        welcome = wz.result
        i18n.LANG = welcome.get("lang", i18n.LANG)
        if welcome.get("imported"):                 # settings came from a file: use them as they are
            welcome = None
        use_language()
    w = MainWindow()
    if welcome is not None:
        w.apply_welcome(welcome)
    note_errors(lambda text: w.log_activity(T("{e} – written to {f}").format(e=text, f=".retchat2_errors.txt"), error=True))
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
