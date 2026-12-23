"""Chat display.

Every message is laid out in QTextDocuments and drawn on one canvas:

* **Bubbles** layout – a *name tab* (icons + name, own background) sits on top
  of the *message box*; both share one continuous outline, so there is no line
  where they meet.  Optional round profile picture beside the message.
* **Compact** layout – the classic one line per message.

Messages that count toward a trigger glow in that trigger's colour, new
messages slide in while older ones glide up, messages can fade out after N
seconds, and an optional rain layer drops the message's emoji / emote.
"""

from __future__ import annotations

import math
import random
import re
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from PyQt6.QtCore import QEasingCurve, QPoint, QPointF, QRectF, Qt, QTimer, QUrl, QVariantAnimation
from PyQt6.QtGui import (QRadialGradient, QAbstractTextDocumentLayout, QColor, QConicalGradient, QFont, QFontMetricsF,
                         QDesktopServices, QImage, QLinearGradient, QMovie, QPainter, QPainterPath,
                         QPalette, QPen, QPixmap, QTextBlockFormat, QTextCharFormat, QTextCursor,
                         QTextDocument, QTextImageFormat, QTextOption, QPolygonF, QBrush)
from PyQt6.QtWidgets import QApplication, QFrame, QMenu, QScrollArea, QVBoxLayout, QWidget

import i18n
from events import event_look
import game_themes as gt
import motion as mo
import motion_math as mm
import msg_shape
import special_users as spu
import pack_render as pr
import packs
import pins
import glass
import theme_look
import theme_tex
from images import ImageCache, badge_icon, platform_icon
from i18n import T

# web links in chat (trailing punctuation like "," "." ")" "،" is not part of the link)
URL_RE = re.compile(r"(?:https?://|www\.)[^\s<>\"]*[^\s<>\".,!?;:)\]}'»،؟]", re.I)
RTL_RE = re.compile("[֑-ࣿיִ-﷽ﹰ-ﻼ]")
LTR_RE = re.compile(r"[A-Za-z]")
# one emoji "character" incl. flags, skin tones, variation selectors and ZWJ sequences
EMOJI_RE = re.compile(
    "(?:[\U0001F1E6-\U0001F1FF]{2})"
    "|(?:[\U0001F300-\U0001FAFF☀-➿⬀-⯿⌀-⏿]"
    "[\U0001F3FB-\U0001F3FF️]?"
    "(?:‍[\U0001F300-\U0001FAFF☀-➿][\U0001F3FB-\U0001F3FF️]?)*)")


@dataclass
class ChatStyle:
    font_family: str = "Segoe UI"
    font_size: int = 13
    color_text: str = "#e6e8ef"
    color_user: str = "#7cc4ff"
    color_reply: str = "#8b90a5"
    use_user_colors: bool = True       # platform colour per user (Twitch/Kick/OneFa)
    bg: str = "#12131a"                # chat AREA background (behind all bubbles)
    bg_alpha: float = 0.0
    fx_alpha: float = 0.8              # theme animations (falling code, lightning, embers, movers …) – their own opacity,
                                       # independent of the background (they stay when the background is 0)
    direction: str = "auto"            # the TEXT's direction: auto (by its letters) | rtl | ltr
    side: str = "auto"                 # the LAYOUT: where messages start – left | right | auto (follows the text)
    show_platform: bool = True
    show_badges: bool = True
    show_time: bool = False
    show_history: bool = True
    highlight_triggers: bool = True    # glow on messages that count toward a trigger
    max_messages: int = 150
    line_gap: int = 4
    show_bots: bool = False            # bot messages (Nightbot, StreamElements…) are hidden
    bar_height: int = 22               # trigger progress bars
    bar_font: int = 12
    bar_gap: int = 8                   # space between the trigger bars (px)
    glass_bend: bool = True            # Liquid Glass on the OBS page: bend the game's picture (asks OBS for screenshots)
    glass_source: str = ""             # … of this OBS source ("" = find the one under the chat)
    bars_follow_theme: bool = True     # trigger bars take the chat theme's look (off: each trigger's own colour)
    layout: str = "bubbles"            # bubbles | compact
    bubble_bg: str = "#1d2130"         # message box background
    bubble_alpha: float = 0.88
    name_bg: str = "#2a3046"           # name tab background (bubbles layout)
    radius: int = 14
    rain_enabled: bool = False         # emoji / emote rain
    rain_triggers_only: bool = False
    rain_cooldown: float = 4.0
    rain_amount: int = 28
    rain_count: int = 1                # messages with the same emoji needed before it rains (1 = every emoji)
    rain_window: int = 60              # … within this many seconds
    rain_screen: bool = False          # also rain over the whole screen (click-through window)
    rain_screen_monitor: int = 0       # which monitor (index in the screen list)
    rain_obs_chat: bool = True         # rain on the OBS chat page (the rain-only page always rains)
    anim_in: str = "side"              # side | right | left | fade | none  (new-message animation)
    motion_source: str = "auto"        # auto (theme's motion, else anim_in) | preset:<name> | custom
    motion: dict = field(default_factory=dict)   # the user's own motion (formulas), used when motion_source="custom"
    shape_source: str = "theme"        # theme (the theme's own shape) | custom (the settings below)
    shape_corner: str = "round"        # round | cut | notch | square | scoop  (size = radius)
    shape_slant: int = 0               # px the top leans over (parallelogram look)
    shape_pad: float = 1.0             # message padding ×
    shape_tab: float = 1.0             # name tab height ×
    avatar_shape: str = "circle"       # circle | square | rounded | hexagon | diamond | octagon | none
    avatar_scale: float = 1.0          # profile picture size ×
    fade_after: float = 0.0            # seconds before a message fades out (0 = never)
    fade_overlay_only: bool = False    # fade only in the overlay + OBS, keep messages in the app
    border_width: int = 1              # border around each message (0 = none)
    border_color: str = "#3a4158"
    name_scale: float = 0.8            # name size relative to the message text
    show_avatars: bool = True          # profile pictures
    # special effects per site and role, e.g. {"kick": {"og": "rainbow", "vip": "glow"}}
    effects: dict = field(default_factory=dict)
    viewers_show: bool = True          # viewer count above the chat (app + overlay)
    viewers_total: bool = True         # show the total of all platforms
    viewers_sites: bool = True         # show one number per site (the total always counts every site)
    viewers_overlay: bool = True       # viewer count in the chat overlay (viewers_show = in the app)
    viewers_platforms: list = field(default_factory=lambda: ["twitch", "kick", "youtube", "aparat", "onefa"])
    viewers_follow_theme: bool = True  # counter colours come from the chat theme (off = the colours below)
    viewers_outline: str = "#3a4158"   # site chips: outline / inside / text
    viewers_fill: str = "#1d2130"
    viewers_text: str = "#e6e8ef"
    viewers_accent: str = "#7cc4ff"    # total chip: gradient from / to, its text
    viewers_accent2: str = "#3f6fa8"
    viewers_accent_text: str = "#ffffff"
    show_events: bool = True           # redeems, follows, subs, gifts, donations, raids, announcements
    event_kinds: list = field(default_factory=lambda: ["redeem", "follow", "sub", "gift", "donate", "raid", "notice"])
    don_name: bool = True              # what a donation's card says: the donor's name …
    don_amount: bool = True            # … how much …
    don_text: bool = False             # … and the donor's message (off: viewers can't put words on the stream by paying)
    events_from_bots: bool = True      # a bot's "Thanks for the follow @x" shows as an event card

    theme_fx: str = "none"             # effect theme: none / neon / matrix / thunder / fire / aurora
    theme_font: str = ""               # font an effect theme uses instead of font_family (Matrix: Consolas)
    theme_bursts: str = "both"         # who gets big theme effects: both / special (VIP, mod, sub) / random
    theme_bursts_on: bool = True       # big theme effects on messages (effect themes only)
    theme_rain: bool = True            # game themes: drawn drops now and then (Football: footballs)
    pin_style: str = "theme"           # the pinned message (pins.py): theme | banner | note
    pin_own_color: bool = False        # its colour: off = the theme's, on = pin_color
    pin_color: str = "#ffc83d"
    pin_scale: int = 115               # its text, % of the chat's
    pin_glow: int = 100                # %, 0 = none
    pin_place: str = "top"             # top | bottom of the chat
    pin_anim: str = "drop"             # how it comes in: drop | slide | pop | fade | none
    pin_who: bool = True               # who pinned it
    pin_time: bool = True              # how long it still stands there
    pin_avatar: bool = True
    pin_secs: int = 300                # the usual time, 0 = until it is unpinned
    pin_mods: bool = True              # moderators may pin with "!pin"
    pin_overlay: bool = True           # also in the overlay …
    pin_obs: bool = True               # … and on the OBS page
    timer_show: bool = True            # on-screen countdown while a trigger blocks keys / shuts the PC down (countdown.py)
    timer_look: str = "ring"           # ring | bar
    timer_pos: str = "top"             # countdown.PLACES
    timer_scale: int = 100             # %
    timer_label: bool = True           # what is blocked, next to the number
    timer_anim: bool = True            # … with a little character that is locked up (block_art.py)
    timer_who: bool = True             # … and who set it off
    timer_monitor: int = 0             # which monitor (index in the screen list)
    theme_key: str = ""                # the colour theme picked (its name) – its own motion / shape / event card

    def family(self) -> str:
        return self.theme_font or self.font_family

    def to_dict(self):
        return dict(self.__dict__)

    @staticmethod
    def from_dict(d: dict) -> "ChatStyle":
        s = ChatStyle()
        for k, v in (d or {}).items():
            if hasattr(s, k):
                try:
                    setattr(s, k, type(getattr(s, k))(v))
                except (TypeError, ValueError):
                    pass
        packs.upgrade_style(s)             # a built-in theme that is a pack now (R3sTivE)
        return s


def _readable(color: Optional[str], fallback: str) -> str:
    """Brighten user colours that would be unreadable on a dark background."""
    if not color:
        return fallback
    c = QColor(color)
    if not c.isValid():
        return fallback
    lum = 0.2126 * c.redF() + 0.7152 * c.greenF() + 0.0722 * c.blueF()
    if lum < 0.42:
        h, s, l, _ = c.getHslF()
        c.setHslF(h if h >= 0 else 0, min(s, 0.9), max(l, 0.68), 1.0)
    return c.name()


FX_CODES = ("none", "glow", "pulse", "rainbow", "rborder", "shine")
FX_COLORS = {"og": "#fbbf24", "vip": "#f472b6", "sub": "#a78bfa"}
FX_ROLES = ("sub", "vip", "og")
FX_ANIMATED = {"pulse", "rainbow", "rborder", "shine"}
# effect themes that move (+ pack themes with a pulsing glow)
THEME_FX_ANIMATED = gt.plus_packs({"matrix", "thunder", "fire", "aurora"}, lambda fx: pr.glow_live(fx, 0) is not None or pr.decor_live(fx)
                                  or pr.texture_drift(fx) is not None)
THEME_FX_BG = gt.plus_packs({"matrix", "thunder", "fire"} | set(gt.GAME_FX))  # …and draw behind the chat
THEME_FX_BG_ANIM = gt.plus_packs({"matrix", "thunder", "fire"} | set(gt.GAME_BG_ANIMATED), pr.has_motion)  # …moving
MATRIX_CHARS = "ｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾄﾅﾆﾇﾈﾉﾊﾋﾌﾍﾎﾏﾐﾑﾒﾓﾔﾕﾖﾗﾘﾙﾚﾛﾜﾝ0123456789Z:=*+-<>"


def _mixc(a: QColor, b: QColor, t: float) -> QColor:
    t = max(0.0, min(1.0, t))
    return QColor(int(a.red() + (b.red() - a.red()) * t), int(a.green() + (b.green() - a.green()) * t),
                  int(a.blue() + (b.blue() - a.blue()) * t))


def effect_for(msg: dict, effects: dict):
    """(effect, colour) for a message from its site + role, or (None, None).

    OG beats VIP beats Subscriber when someone has several."""
    eff = (effects or {}).get(msg.get("platform", ""), {}) or {}
    if not eff:
        return None, None
    icons = {b.get("icon") for b in msg.get("badges") or []}
    roles = set(msg.get("role") or [])
    for key, has in (("og", bool(icons & {"og", "kick_og"})),
                     ("vip", "vip" in roles or bool(icons & {"vip", "kick_vip"})),
                     ("sub", "subscription" in roles)):
        code = eff.get(key, "none")
        if has and code and code != "none":
            return code, FX_COLORS[key]
    return None, None


def rain_symbol(msg: dict) -> Optional[dict]:
    """First emote (``{"url": …}``) or emoji (``{"emoji": …}``) in a message, if any."""
    for p in msg.get("parts") or []:
        if p.get("type") == "emote" and p.get("url"):
            return {"url": p["url"], "name": p.get("name", "")}
        if p.get("type") == "text":
            m = EMOJI_RE.search(p.get("text", ""))
            if m:
                return {"emoji": m.group(0)}
    return None


def rain_symbols(msg: dict) -> Dict[str, dict]:
    """Every different emote / emoji in a message: what makes it "the same one" → its symbol (see rain_symbol).
    ❤ and ❤️, or 👍 and 👍🏽, are the same one."""
    out: Dict[str, dict] = {}
    for p in msg.get("parts") or []:
        if p.get("type") == "emote" and p.get("url"):
            out.setdefault(p["url"], {"url": p["url"], "name": p.get("name", "")})
        elif p.get("type") == "text":
            for m in EMOJI_RE.finditer(p.get("text", "")):
                key = re.sub("[\ufe0e\ufe0f\U0001F3FB-\U0001F3FF]", "", m.group(0))
                if key:
                    out.setdefault(key, {"emoji": m.group(0)})
    return out


class RainCount:
    """Emoji rain only when chat really joins in: the same emoji in *need* messages within *window* seconds.
    A message counts once for each different emoji in it, however often it repeats it."""

    def __init__(self):
        self._seen: Dict[str, List[float]] = {}

    def add(self, symbols: Dict[str, dict], need: int, window: float, now: float) -> Optional[str]:
        """Count one message.  → the emoji that has enough now (the one with the most), or None."""
        for key in symbols:
            self._seen.setdefault(key, []).append(now)
        self._seen = {k: t for k, ts in self._seen.items() if (t := [x for x in ts if now - x < window])}
        full = [k for k in symbols if len(self._seen.get(k, ())) >= need]
        return max(full, key=lambda k: len(self._seen[k]), default=None)

    def rained(self, key: str):
        """It rained: this emoji starts from zero again."""
        self._seen.pop(key, None)


class _Item:
    __slots__ = ("msg", "doc", "head", "urls", "rtl", "trtl", "system", "x", "y", "w", "h", "tw", "hw", "th",
                 "ax", "av", "born", "glow", "yd", "anim", "cache", "shp", "avpm", "fx", "fxc", "nm", "fhw", "burst", "gdeco", "event",
                 "rep", "rw", "rh", "sp", "seed", "flags", "mkind", "mv", "leave", "pox", "poy")

    def __init__(self, msg: dict):
        self.msg = msg
        self.doc: Optional[QTextDocument] = None      # message text (or whole line in compact)
        self.head: Optional[QTextDocument] = None     # name tab (bubbles layout)
        self.urls: Dict[str, str] = {}                # resource name → image url
        self.rtl = False                     # the layout starts on the right
        self.trtl = False                    # the text runs right-to-left
        self.event: Optional[str] = msg.get("event") or None   # redeem / follow / sub / gift / donate / raid / notice
        self.system = bool(msg.get("system")) or bool(self.event)   # no avatar, name tab or bubble
        self.burst = 0.0                              # time of a big theme effect on this message
        self.x = self.y = self.w = self.h = 0.0       # message box (bubbles) / line (compact)
        self.tw = self.th = 0.0                       # name tab size
        self.hw = 0.0                                 # width its name needs (= tw unless the tab is as wide as the box)
        self.ax: Optional[float] = None               # avatar x (None = no avatar)
        self.av: Optional[str] = msg.get("avatar") or None
        now = time.time()
        self.born = msg.setdefault("_shown_at", now)  # shared by all views → same fade timing
        self.anim = (now - self.born) < 5.0 and not msg.get("history")   # may still play its entry
        self.yd: Optional[float] = None               # drawn y (eases toward y → smooth slide)
        self.glow: Optional[str] = None               # glow colour for trigger messages
        self.cache: Optional[QPixmap] = None          # text drawn once; repaints just copy it
        self.shp = None                               # cached outline paths (relative to the item)
        self.avpm: Optional[tuple] = None             # cached round avatar (state, pixmap)
        self.fx: Optional[str] = None                 # special effect (sub / VIP / OG)
        self.fxc: Optional[str] = None
        self.nm: Optional[str] = None                 # shortened name in use (None = full name)
        self.fhw = 0.0                                # name-tab width with the full name
        self.gdeco: Optional[QPixmap] = None          # game theme: message box + tab drawn once
        self.rep: Optional[dict] = None               # reply card (what this message answers), fitted text
        self.rw = self.rh = 0.0                       # reply card size (0 = no reply)
        self.sp: Optional[str] = spu.special_for(msg)  # built-in special style of a few streamers
        self.seed = mo.seed_of(msg.get("id") or msg.get("_shown_at") or id(msg))   # motion: random 0–1 per message
        self.flags: Optional[Dict[str, float]] = None  # motion: sub / mod / trigger … as 1 / 0 (made on first use)
        self.mkind: Optional[str] = None              # motion: which "for" variant applies
        self.mv: Optional[tuple] = None               # motion: running stack move (from_y, t0, to_y)
        self.leave: Optional[tuple] = None            # motion: leaving (t0, duration) – trimmed / deleted
        self.pox = self.poy = 0.0                     # motion: last drawn offset (for clicks)


# ══════════════════════════════════════════════════════════════════════════════
# Canvas
# ══════════════════════════════════════════════════════════════════════════════

class _Opaque:
    """The style as if "Message opacity" were 100 %: the message's whole decoration is drawn like that and then
    faded at once (_Canvas: ``deco``), so its box, texture, outline, glow, decorations and the tint of a special
    look all follow the setting – the text and a special user's own character stay fully visible."""
    __slots__ = ("_st",)

    def __init__(self, st):
        self._st = st

    def __getattr__(self, k):
        return 1.0 if k == "bubble_alpha" else getattr(self._st, k)


def msg_alpha(st) -> float:
    """How visible everything but the text of a message is ("Message opacity"; the glass themes use it for
    how milky the glass is instead)."""
    return 1.0 if glass.is_glass(st) else max(0.0, min(1.0, float(st.bubble_alpha)))


class _Canvas(QWidget):
    def __init__(self, view: "ChatView"):
        super().__init__()
        self.view = view
        self.setAutoFillBackground(False)
        self.setMouseTracking(view.main)

    # links + copy are only for the main app window (not the overlay)
    def mouseMoveEvent(self, e):
        v = self.view
        if not v.main:
            return
        pos = e.position()
        it = v.item_at(pos)
        href = v.link_at(it, pos) if it else None
        self.setCursor(Qt.CursorShape.PointingHandCursor if href else Qt.CursorShape.ArrowCursor)
        self.setToolTip(href or "")

    def mousePressEvent(self, e):
        v = self.view
        if v.main and e.button() == Qt.MouseButton.LeftButton:
            it = v.item_at(e.position())
            href = v.link_at(it, e.position()) if it else None
            if href:
                v.open_link(href)
                return
        super().mousePressEvent(e)

    def contextMenuEvent(self, e):
        v = self.view
        if not v.main:
            return
        pos = QPointF(e.pos())
        it = v.item_at(pos)
        if it is None:
            return
        href = v.link_at(it, pos)
        m = it.msg
        menu = QMenu(self)
        if v.on_pin and pins.can_pin(m):
            if v.on_unpin and v.pin is not None and v.pin.is_msg(m):
                menu.addAction(T("📌  Unpin"), v.on_unpin)
            else:
                menu.addAction(T("📌  Pin this message"), lambda: v.on_pin(m, None))
                sub = menu.addMenu(T("⏱  Pin for…"))
                for n in pins.CHOICES:
                    sub.addAction(T(pins.CHOICE_NAMES[n]), lambda _=False, n=n: v.on_pin(m, n))
            menu.addSeparator()
        menu.addAction(T("Copy message"), lambda: v.copy(f"{m.get('username', '?')}: {m.get('text', '')}"))
        menu.addAction(T("Copy text"), lambda: v.copy(m.get("text", "")))
        links = URL_RE.findall(m.get("text", ""))
        if href or links:
            target = href or links[0]
            menu.addSeparator()
            menu.addAction(T("Copy link"), lambda: v.copy(target))
            menu.addAction(T("Open link"), lambda: v.open_link(target))
        name = (m.get("username") or "").strip()
        if v.on_mark_bot and name:
            menu.addSeparator()
            if m.get("bot"):
                menu.addAction(T("👤 {name} is not a bot").format(name=name), lambda: v.on_mark_bot(m, False))
            elif v.style_.show_bots:
                menu.addAction(T("🤖 Mark {name} as a bot").format(name=name), lambda: v.on_mark_bot(m, True))
            else:
                menu.addAction(T("🤖 Mark {name} as a bot (hide their messages)").format(name=name),
                               lambda: v.on_mark_bot(m, True))
        menu.exec(e.globalPos())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if e.oldSize().width() != e.size().width():
            self.view._relayout_soon()

    def paintEvent(self, e):
        v = self.view
        st = v.style_
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        clip = e.rect()
        bubbles = st.layout == "bubbles"
        alpha_bg = max(0.0, min(1.0, st.bubble_alpha))
        bub = QColor(st.bubble_bg)
        bub.setAlphaF(alpha_bg)
        tabc = QColor(st.name_bg)
        tabc.setAlphaF(alpha_bg)
        border = QColor(st.border_color)
        now = time.time()
        ctx = QAbstractTextDocumentLayout.PaintContext()
        ctx.palette.setColor(QPalette.ColorRole.Text, QColor(st.color_text))
        look = (bubbles, bub, tabc, border, ctx)
        n = len(v._items)
        drawn = [(it, n) for it in v._leaving] + [(it, n - 1 - i) for i, it in enumerate(v._items)]
        reach = 40 + v._motion_reach
        for it, idx in drawn:
            y = it.yd if it.yd is not None else it.y
            if y + it.h < clip.top() - reach or y > clip.bottom() + reach:
                continue
            pose = v._pose(it, now, idx, n)
            it.pox, it.poy = pose.x, pose.y
            if pose.opacity <= 0.01:
                continue
            p.save()
            p.setOpacity(pose.opacity)
            bx, by, bw, bh = v._block_rect(it, y)
            if pose.moved():
                cx, cy = bx + bw / 2, by + bh / 2
                p.translate(cx + pose.x, cy + pose.y)
                if pose.rotate:
                    p.rotate(pose.rotate)
                if pose.skew_x or pose.skew_y:
                    p.shear(math.tan(math.radians(max(-80.0, min(80.0, pose.skew_x)))),
                            math.tan(math.radians(max(-80.0, min(80.0, pose.skew_y)))))
                p.scale(pose.scale * pose.sx, pose.scale * pose.sy)
                p.translate(-cx, -cy)
            if pose.clipped():
                cl, cr, ct, cb = pose.clip
                g = 18.0                                   # keep the glow when nothing is cut on that side
                p.setClipRect(QRectF(bx - (g if cl <= 0 else 0) + cl * bw, by - (g if ct <= 0 else 0) + ct * bh,
                                     bw * max(0.0, 1 - cl - cr) + (g if cl <= 0 else 0) + (g if cr <= 0 else 0),
                                     bh * max(0.0, 1 - ct - cb) + (g if ct <= 0 else 0) + (g if cb <= 0 else 0)),
                              Qt.ClipOperation.IntersectClip)
            if pose.slices:
                self._paint_slices(p, it, y, now, look, pose, (bx, by, bw, bh))
            else:
                self._paint_item(p, it, y, now, look)
            p.restore()
        p.end()

    def _paint_slices(self, p: QPainter, it, y: float, now: float, look, pose, box):
        """A cut-in / cut-out: draw the message once into a picture, then each strip with its own formulas."""
        bx, by, bw, bh = box
        m = 22.0
        dpr = max(1.0, self.devicePixelRatioF())
        img = QImage(int((bw + 2 * m) * dpr) + 1, int((bh + 2 * m) * dpr) + 1, QImage.Format.Format_ARGB32_Premultiplied)
        img.setDevicePixelRatio(dpr)
        img.fill(Qt.GlobalColor.transparent)
        q = QPainter(img)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        q.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        q.translate(m - bx, m - by)
        self._paint_item(q, it, y, now, look)
        q.end()
        spec, env = pose.slices, pose.slice_env
        nn = spec["count"]
        W, H = bw + 2 * m, bh + 2 * m
        base = p.opacity()
        for j in range(nn):
            dx, dy, op, sc, rot = mo.slice_pose(spec, env, j)
            if op <= 0.01:
                continue
            if spec["dir"] == "h":
                src = QRectF(0, j * H / nn, W, H / nn)
            else:
                src = QRectF(j * W / nn, 0, W / nn, H)
            dst = src.translated(bx - m + dx, by - m + dy)
            p.save()
            p.setOpacity(base * op)
            if sc != 1 or rot:
                c = dst.center()
                p.translate(c)
                p.rotate(rot)
                p.scale(sc, sc)
                p.translate(-c)
            p.drawImage(dst, img, QRectF(src.x() * dpr, src.y() * dpr, src.width() * dpr, src.height() * dpr))
            p.restore()

    def _paint_item(self, p: QPainter, it, y: float, now: float, look):
        """One message (avatar, box, tab, text, effects) at its own place."""
        v = self.view
        st = v.style_
        bubbles, bub, tabc, border, ctx = look
        dx = 0.0
        p.save()
        try:
            self._paint_item_body(p, it, y, now, v, st, bubbles, bub, tabc, border, ctx, dx)
        finally:
            p.restore()

    def _paint_item_body(self, p, it, y, now, v, st, bubbles, bub, tabc, border, ctx, dx):
        if True:
            glow = bool(it.glow and st.highlight_triggers)
            base, ma = p.opacity(), msg_alpha(st)
            full = ma < 1.0                            # draw the decoration at 100 % and fade it as a whole
            if full:
                bub, tabc = QColor(bub), QColor(tabc)
                bub.setAlphaF(1.0)
                tabc.setAlphaF(1.0)

            def deco():                                # everything but the text: × "Message opacity"
                p.setOpacity(base * ma)

            def text():
                p.setOpacity(base)
            if it.system:
                if it.event:
                    deco()
                    v._paint_event_card(p, it, it.x + dx, y, now)
                    text()
                p.drawPixmap(QPointF(it.x + dx, y), v._text_pixmap(it, ctx))
                return
            if it.ax is not None:
                v._draw_avatar(p, it, it.ax + dx, y + (v._tab_pad()[1] if bubbles else v._pads(it)[1]))
            if bubbles:
                if it.shp is None or v._shape_live:
                    it.shp = v._shapes(it, 0.0, 0.0)
                    if v._shape_live:
                        it.gdeco = None
                _tab, _body, shape, tab_path, body_path = it.shp
                p.translate(it.x + dx, y)
                fx = it.fx
                tcol = None
                deco()
                if glow:
                    self._glow(p, shape, QColor(it.glow), v._glow_strength(it, now))
                elif fx in ("glow", "pulse", "rainbow"):
                    self._glow(p, shape, v._fx_color(it, now), v._fx_strength(it, now))
                elif st.theme_fx != "none" and fx != "rborder":
                    tcol, ts = v._theme_glow(it, now)
                    # game themes keep their steady glow in the cached decoration; live only while flaring
                    if st.theme_fx not in gt.GAME_FX or (it.burst and now - it.burst < v.BURST_GLOW):
                        self._glow(p, shape, tcol, ts)
                game = st.theme_fx in gt.GAME_FX
                glassy = glass.is_glass(st)
                if glassy:                             # iOS-style glass: name and text in one pane
                    glass.paint(p, it.w, it.h, bub, v.backdrop, v.in_view(it.x + dx, y), v.devicePixelRatioF() or 1.0)
                    glass.glint(p, shape, now - it.born, float(getattr(st, "fx_alpha", 0.8)))
                elif game:                             # texture + outline of the game theme (cached)
                    dm = v._deco_m()
                    p.drawPixmap(QPointF(-dm, -dm), v._game_deco(it))
                    tex_ = 1.0 if full else min(1.0, max(0.0, st.bubble_alpha) / 0.85)
                    if st.theme_fx.startswith("pack:") and pr.texture_drift(st.theme_fx):  # its moving texture
                        pr.paint_texture_live(p, st.theme_fx, body_path, _body, tex_, it.seed)
                    if st.theme_fx.startswith("pack:") and pr.decor_live(st.theme_fx):     # its moving decorations
                        pr.paint_decor(p, st.theme_fx, tab_path, body_path, _tab, _body, it.rtl, tex_,
                                       moving=True, seed=it.seed, special=bool(it.sp))
                else:
                    p.fillPath(body_path, bub)
                    p.fillPath(tab_path, tabc)
                    if v._tex is not None:             # the theme's own texture in the box and the name tab
                        tb = QBrush(v._tex)
                        p.fillPath(body_path, tb)
                        p.fillPath(tab_path, tb)
                if v._shape and (v._shape.get("accent") or v._shape.get("frame")):
                    v._paint_accent_frame(p, it, _body, body_path)
                if glow:
                    c = QColor(it.glow)
                    c.setAlphaF(min(1.0, 0.55 + 0.45 * v._glow_strength(it, now)))
                    p.setPen(QPen(c, 1.6))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawPath(shape)
                elif fx == "rborder":
                    v._rainbow_border(p, shape, now)
                elif fx in ("glow", "pulse", "rainbow"):
                    c = v._fx_color(it, now)
                    c.setAlphaF(0.85)
                    p.setPen(QPen(c, 1.4))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawPath(shape)
                elif game or glassy:
                    pass                               # the game decoration / the glass has its own outline
                elif tcol is not None:                 # effect theme: glowing outline
                    c = QColor(tcol)
                    c.setAlphaF(0.92)
                    p.setPen(QPen(c, max(1.3, float(st.border_width))))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawPath(shape)
                elif st.border_width > 0:
                    p.setPen(QPen(border, st.border_width))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawPath(shape)                  # one outline – no line where tab meets box
                if fx == "shine":
                    v._shine(p, shape, it, now)
                if it.sp:
                    v._paint_sp_under(p, it, shape, body_path, _body, now)
                    text()
                    p.drawPixmap(QPointF(spu.text_offset(it.sp, now, v._seed(it)), 0), v._text_pixmap(it, ctx))
                    v._paint_sp_over(p, it, _body, now, _tab.width())    # the special character itself: always fully visible
                else:
                    text()
                    p.drawPixmap(QPointF(0, 0), v._text_pixmap(it, ctx))
            else:
                r = QRectF(it.x + dx, y, it.w, it.h)
                line = QPainterPath()
                cr = v._compact_r()
                line.addRoundedRect(r, cr, cr)
                fx = it.fx
                glassy = glass.is_glass(st)
                deco()
                if glassy:
                    line = glass.outline(it.w, it.h, x=r.x(), y=r.y(), rad=glass.LINE_R)
                    p.save()
                    p.translate(r.topLeft())
                    glass.paint(p, it.w, it.h, bub, v.backdrop, v.in_view(r.x(), r.y()), v.devicePixelRatioF() or 1.0,
                                rad=glass.LINE_R)
                    p.restore()
                    glass.glint(p, line, now - it.born, float(getattr(st, "fx_alpha", 0.8)))
                if st.theme_fx in gt.GAME_FX:
                    gt.paint_compact(p, st.theme_fx, _Opaque(st) if full else st, r, line, it.rtl)
                if glow:
                    c = QColor(it.glow)
                    c.setAlphaF(0.22)
                    p.fillPath(line, c)
                elif fx in ("glow", "pulse", "rainbow"):
                    self._glow(p, line, v._fx_color(it, now), v._fx_strength(it, now) * 0.7)
                elif st.theme_fx != "none" and fx != "rborder":
                    tc, ts = v._theme_glow(it, now)
                    self._glow(p, line, tc, ts * 0.6)
                if fx == "rborder" and not glow:
                    v._rainbow_border(p, line, now)
                elif fx == "shine":
                    v._shine(p, line, it, now)
                if st.border_width > 0 and not glassy and not (fx == "rborder" and not glow):
                    p.setPen(QPen(border, st.border_width))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    hw = st.border_width / 2
                    p.drawRoundedRect(r.adjusted(hw, hw, -hw, -hw), cr, cr)
                if it.sp:
                    p.translate(r.x(), r.y())
                    local = QRectF(0, 0, it.w, it.h)
                    lp = line.translated(-r.x(), -r.y())
                    v._paint_sp_under(p, it, lp, lp, local, now)
                    text()
                    p.drawPixmap(QPointF(spu.text_offset(it.sp, now, v._seed(it)), 0), v._text_pixmap(it, ctx))
                    v._paint_sp_over(p, it, local, now)    # the special character itself: always fully visible
                else:
                    text()
                    p.drawPixmap(QPointF(r.x(), r.y()), v._text_pixmap(it, ctx))

    @staticmethod
    def _glow(p: QPainter, shape: QPainterPath, c: QColor, s: float):
        p.setBrush(Qt.BrushStyle.NoBrush)
        for i in range(9, 0, -1):
            cc = QColor(c)
            cc.setAlphaF(max(0.0, min(1.0, s * 0.22 * (1 - i / 10))))
            p.setPen(QPen(cc, i * 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawPath(shape)


# ══════════════════════════════════════════════════════════════════════════════
# Emoji / emote rain
# ══════════════════════════════════════════════════════════════════════════════

class RainLayer(QWidget):
    """Transparent layer on top of the chat that drops emoji / emote images."""

    MAX_PARTICLES = 320

    def __init__(self, parent: QWidget, images: ImageCache, scale: float = 1.0):
        super().__init__(parent)
        self.images = images
        self.scale = scale                 # bigger drops for the full-screen rain
        self.on_idle = None                # called when the last drop has fallen
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.parts: List[dict] = []
        self._emoji_pm: Dict[str, QPixmap] = {}
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    def _emoji_pixmap(self, emoji: str) -> QPixmap:
        """Colour emoji are very slow to draw as text – render once at 64 px."""
        pm = self._emoji_pm.get(emoji)
        if pm is None:
            dpr = self.devicePixelRatioF() or 1.0
            size = int(64 * max(1.0, self.scale))
            pm = QPixmap(int(size * dpr), int(size * dpr))
            pm.setDevicePixelRatio(dpr)
            pm.fill(Qt.GlobalColor.transparent)
            p = QPainter(pm)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
            f = QFont("Segoe UI Emoji")
            f.setPixelSize(int(size * 0.82))
            p.setFont(f)
            p.drawText(QRectF(0, 0, size, size), Qt.AlignmentFlag.AlignCenter, emoji)
            p.end()
            if len(self._emoji_pm) > 200:
                self._emoji_pm.clear()
            self._emoji_pm[emoji] = pm
        return pm

    def start(self, sym: dict, amount: int = 28, proxy: Optional[str] = None):
        if self.width() < 20 or self.height() < 20:
            return
        if sym.get("url"):
            self.images.get(sym["url"], proxy)          # make sure it's loading
        elif sym.get("emoji"):
            self._emoji_pixmap(sym["emoji"])
        t0 = time.time()
        draw = sym.get("draw") if sym.get("draw") in gt.GAME_RAIN.values() else None
        room = self.MAX_PARTICLES - len(self.parts)
        for _ in range(max(0, min(amount, room))):
            size = random.uniform(22, 46) * self.scale
            self.parts.append({
                "url": sym.get("url"), "emoji": sym.get("emoji"), "draw": draw,
                "x": random.uniform(size / 2, max(size, self.width() - size / 2)),
                "size": size, "t0": t0 + random.uniform(0, 1.4),
                "speed": random.uniform(150, 330) * (1 + (self.scale - 1) * 0.6),
                "sway": random.uniform(6, 34) * self.scale,
                "phase": random.uniform(0, 6.28), "spin": random.uniform(-110, 110),
            })
        self.raise_()
        if not self._timer.isActive():
            self._timer.start(16)

    def _tick(self):
        now, h = time.time(), self.height()
        self.parts = [q for q in self.parts
                      if now < q["t0"] or -q["size"] + q["speed"] * (now - q["t0"]) < h + q["size"]]
        if not self.parts:
            self._timer.stop()
            if self.on_idle:
                self.on_idle()
        self.update()

    def paintEvent(self, _):
        if not self.parts:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        now, h = time.time(), self.height()
        font = QFont("Segoe UI Emoji")
        for q in self.parts:
            age = now - q["t0"]
            if age < 0:
                continue
            y = -q["size"] + q["speed"] * age
            x = q["x"] + q["sway"] * math.sin(q["phase"] + age * 2.2)
            p.save()
            p.setOpacity(max(0.0, min(1.0, (h - y) / 90.0)))
            p.translate(x, y)
            p.rotate(q["spin"] * age)
            s = q["size"]
            if q["url"]:
                img = self.images._imgs.get(q["url"])
                pm = img.currentPixmap() if isinstance(img, QMovie) else img
                if isinstance(pm, QPixmap) and not pm.isNull():
                    ratio = pm.width() / max(1, pm.height())
                    w = s * ratio
                    p.drawPixmap(QRectF(-w / 2, -s / 2, w, s), pm, QRectF(pm.rect()))
            elif q.get("draw"):
                pm = gt.rain_pixmap(q["draw"], int(64 * max(1.0, self.scale)), self.devicePixelRatioF() or 1.0)
                p.drawPixmap(QRectF(-s / 2, -s / 2, s, s), pm, QRectF(pm.rect()))
            elif q["emoji"]:
                pm = self._emoji_pixmap(q["emoji"])
                p.drawPixmap(QRectF(-s / 2, -s / 2, s, s), pm, QRectF(pm.rect()))
            p.restore()
        p.end()


class CharLayer(QWidget):
    """Front layer of a pack theme: movers in front of the chat and characters that act on messages."""

    def __init__(self, view: "ChatView"):
        super().__init__(view)
        self.view = view
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.state: dict = {}
        self._last = time.time()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    def reset(self):
        self.state = {}
        on = pr.has_front(self.view.style_.theme_fx)
        if on and not self._timer.isActive():
            self._last = time.time()
            self._timer.start(33)
        elif not on and self._timer.isActive():
            self._timer.stop()
            self.update()

    def trigger(self, kinds: set, it):
        if self._timer.isActive():
            vp = self.view.scroll.viewport()
            pr.trigger_front(self.view.style_.theme_fx, self.state, kinds, id(it), self.view.message_boxes(),
                             time.time(), vp.width(), vp.height())

    def _tick(self):
        if self.isVisible():
            self.update()

    def paintEvent(self, e):
        fx = self.view.style_.theme_fx
        if not self._timer.isActive():
            return
        now = time.time()
        dt = min(0.1, now - self._last)
        self._last = now
        vp = self.view.scroll.viewport()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.translate(self.view.scroll.geometry().topLeft() + vp.geometry().topLeft())
        p.setClipRect(QRectF(0, 0, vp.width(), vp.height()))
        pr.paint_front(p, fx, now, self.view.style_, dt, vp.width(), vp.height(), self.state, self.view.message_boxes())
        p.end()
        for msg_id in self.state.pop("hits", ()):
            self.view.hit(msg_id)


class BurstLayer(QWidget):
    """Big one-off effects of the effect themes, drawn on top of the chat (click-through)."""

    DUR = {"thunder": 0.95, "matrix": 1.5, "fire": 1.6, "aurora": 1.8, "neon": 1.1}
    # several big effects per theme, one picked at random each time
    VARIANTS = {"thunder": ("strike", "storm", "arc"), "matrix": ("storm", "glitch", "wall"),
                "fire": ("burst", "fireball", "rise"), "aurora": ("wave", "curtain", "edges"),
                "neon": ("tear", "sweep", "spokes")}
    VAR_DUR = {"storm_thunder": 1.6, "arc": 1.0, "glitch": 0.95, "wall": 1.5, "fireball": 1.7, "rise": 1.9,
               "curtain": 2.1, "edges": 1.8, "tear": 0.9, "sweep": 1.1, "spokes": 1.2}

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.bursts: List[dict] = []
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    def start(self, fx: str, x: float, y: float, style):
        w, h = max(1, self.width()), max(1, self.height())
        b = {"fx": fx, "t0": time.time(), "x": x, "y": y, "dur": self.DUR.get(fx, gt.BURST_DUR.get(fx, 1.2)),
             "c1": QColor(style.color_user), "c2": QColor(style.border_color)}
        rnd = random.uniform
        if fx in gt.GAME_FX:
            gt.burst_init(b, w, h)
        else:
            b["var"] = random.choice(self.VARIANTS.get(fx, ("",)))
            key = "storm_thunder" if (fx, b["var"]) == ("thunder", "storm") else b["var"]
            if key in self.VAR_DUR and (fx, b["var"]) != ("matrix", "storm"):
                b["dur"] = self.VAR_DUR[key]

        def bolt(x0, y0, x1, y1, jag, horizontal=False):
            n = max(6, int((abs(x1 - x0) if horizontal else abs(y1 - y0)) / 26))
            pts = [QPointF(x0, y0)]
            for i in range(1, n):
                t = i / n
                if horizontal:
                    pts.append(QPointF(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t + rnd(-jag, jag)))
                else:
                    pts.append(QPointF(x0 + (x1 - x0) * t + rnd(-jag, jag), y0 + (y1 - y0) * t))
            pts.append(QPointF(x1, y1))
            return pts

        def branched(main, n, dy=(50, 160), dx=140):
            out = [main]
            for _ in range(n):
                p0 = main[random.randint(1, max(1, len(main) - 3))]
                out.append(bolt(p0.x(), p0.y(), p0.x() + rnd(-dx, dx), p0.y() + rnd(*dy), 18))
            return out

        var = b.get("var", "")
        if fx in gt.GAME_FX:
            pass
        elif fx == "thunder" and var == "storm":              # several strikes around the chat
            b["strikes"] = []
            for k_, t_ in enumerate((0.0, rnd(0.3, 0.45), rnd(0.65, 0.9))):
                sx = rnd(w * 0.1, w * 0.9) if k_ else x
                sy = rnd(h * 0.4, h * 0.95) if k_ else y
                b["strikes"].append((t_, sx, sy, branched(bolt(sx + rnd(-80, 80), 0, sx, sy, 28), 2)))
        elif fx == "thunder" and var == "arc":                # lightning arcs across the chat through the message
            main = bolt(0, y + rnd(-30, 30), w, y + rnd(-30, 30), 26, horizontal=True)
            b["lines"] = [main] + [bolt(main[i].x(), main[i].y(), main[i].x() + rnd(30, 120),
                                        main[i].y() + rnd(-90, 90), 14, horizontal=True)
                                   for i in random.sample(range(1, len(main) - 1), min(4, len(main) - 2))]
        elif fx == "thunder":
            b["lines"] = branched(bolt(x + rnd(-w * 0.3, w * 0.3), 0, x, y, 30), random.randint(2, 4))
        elif fx == "matrix" and var == "glitch":              # the screen tears into shifted green slices
            b["slices"] = [(rnd(0, h), rnd(4, 26), rnd(-60, 60), rnd(0, 0.6), rnd(0.08, 0.25)) for _ in range(22)]
        elif fx == "matrix" and var == "wall":                # a wall of bright code sweeps down
            b["seed"] = random.randint(0, 999)
        elif fx == "matrix":
            b["cols"] = [(random.uniform(0, w), random.uniform(500, 1100), random.uniform(0, 0.45),
                          random.randint(8, 18), random.randint(0, 999)) for _ in range(max(14, int(w / 22)))]
        elif fx == "fire" and var == "rise":                  # flames rise along the whole bottom
            b["rise"] = [(rnd(0, w), rnd(0, 0.7), rnd(-520, -220), rnd(-30, 30), rnd(6, 18), rnd(0.5, 1.0))
                         for _ in range(130)]
        elif fx == "fire":                                    # burst (and the explosion of a fireball)
            b["parts"] = [(rnd(-40, 40), rnd(-20, 10), rnd(-120, 120), rnd(-420, -140), rnd(5, 16), rnd(0.6, 1.0))
                          for _ in range(90)]
            if var == "fireball":
                left = random.random() < 0.5
                b["from"] = (-40.0 if left else w + 40.0, rnd(0, h * 0.35))
        elif fx == "aurora" and var == "curtain":             # swaying curtains of light
            b["curtains"] = [(rnd(0, w), rnd(40, 110), rnd(0.3, 0.85), rnd(0, 6.28)) for _ in range(7)]
        elif fx == "neon" and var == "spokes":
            b["spokes"] = [rnd(0, 6.283) for _ in range(14)]
        self.bursts.append(b)
        self.raise_()
        if not self._timer.isActive():
            self._timer.start(16)

    def _tick(self):
        now = time.time()
        self.bursts = [b for b in self.bursts if now - b["t0"] < b["dur"]]
        if not self.bursts:
            self._timer.stop()
        self.update()

    @staticmethod
    def _strokes(p: QPainter, lines, c: QColor, f: float):
        for wdt, a, white in ((18, 0.10, 0.0), (9, 0.28, 0.0), (4.5, 0.75, 0.3), (1.8, 1.0, 0.9)):
            cc = _mixc(c, QColor("#ffffff"), white)
            cc.setAlphaF(max(0.0, min(1.0, a * f)))
            p.setPen(QPen(cc, wdt, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            for ln in lines:
                p.drawPolyline(ln)

    def paintEvent(self, _):
        if not self.bursts:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        now = time.time()
        w, h = self.width(), self.height()
        for b in self.bursts:
            t = now - b["t0"]
            k = t / b["dur"]
            c1, c2, fx = b["c1"], b["c2"], b["fx"]
            if fx in gt.GAME_FX:
                p.save()
                gt.burst_paint(p, b, t, k, w, h)
                p.restore()
            elif fx == "thunder" and b.get("var") == "storm":
                for t_, sx, sy, lines in b["strikes"]:
                    tt = t - t_
                    if tt < 0 or tt > 0.55:
                        continue
                    f = 1.0 if tt < 0.08 else 0.25 if tt < 0.15 else 0.8 if tt < 0.28 else 0.0
                    f *= 1 - tt / 0.55
                    fl = _mixc(c1, QColor("#ffffff"), 0.5)
                    fl.setAlphaF(0.22 * f)
                    p.fillRect(self.rect(), fl)
                    self._strokes(p, lines, c1, f)
            elif fx == "thunder" and b.get("var") == "arc":
                f = (0.55 + 0.45 * math.sin(t * 55)) * max(0.0, 1 - k) ** 0.6
                fl = _mixc(c1, QColor("#ffffff"), 0.4)
                fl.setAlphaF(0.12 * f)
                p.fillRect(self.rect(), fl)
                self._strokes(p, b["lines"], c1, f)
            elif fx == "thunder":
                f = 1.0 if t < 0.10 else 0.2 if t < 0.18 else 0.85 if t < 0.32 else 0.25 if t < 0.40 else 0.6 if t < 0.5 else 0.0
                f = max(f, 0.0) * (1 - k * 0.5)
                fl = _mixc(c1, QColor("#ffffff"), 0.5)
                fl.setAlphaF(0.32 * f)
                p.fillRect(self.rect(), fl)
                self._strokes(p, b["lines"], c1, f)
                g = QRadialGradient(QPointF(b["x"], b["y"]), 110)
                gc = QColor(c1)
                gc.setAlphaF(0.55 * max(f, 1 - k))
                g.setColorAt(0, gc)
                gc2 = QColor(c1)
                gc2.setAlphaF(0.0)
                g.setColorAt(1, gc2)
                p.fillRect(QRectF(b["x"] - 110, b["y"] - 110, 220, 220), g)
            elif fx == "matrix" and b.get("var") == "glitch":
                for sy, sh, dx, t_on, dur_ in b["slices"]:
                    if not (t_on <= t <= t_on + dur_):
                        continue
                    a = 0.55 * (1 - (t - t_on) / dur_)
                    c = QColor(c1)
                    c.setAlphaF(a * 0.6)
                    p.fillRect(QRectF(max(0.0, dx), sy, w, sh), c)
                    c2_ = QColor("#eaffea")
                    c2_.setAlphaF(a)
                    p.fillRect(QRectF(max(0.0, -dx), sy + sh * 0.4, w * 0.6, 1.5), c2_)
                if t < 0.12 or 0.3 < t < 0.36:
                    fl = QColor(c1)
                    fl.setAlphaF(0.18)
                    p.fillRect(self.rect(), fl)
            elif fx == "matrix" and b.get("var") == "wall":
                fnt = QFont("Consolas")
                fnt.setPixelSize(15)
                fnt.setBold(True)
                p.setFont(fnt)
                head = -40 + (h + 160) * min(1.0, k * 1.15)
                for row in range(9):
                    yy = head - row * 17
                    if yy < -17 or yy > h + 17:
                        continue
                    c = QColor("#eaffea") if row == 0 else QColor(c1)
                    c.setAlphaF((1.0 if row == 0 else 0.8 * (1 - row / 9)) * (1 - max(0.0, k - 0.8) / 0.2))
                    p.setPen(c)
                    for col in range(0, w, 14):
                        ch = MATRIX_CHARS[(b["seed"] + col * 3 + row * 11 + int(t * 18)) % len(MATRIX_CHARS)]
                        p.drawText(QPointF(col, yy), ch)
            elif fx == "matrix":
                fl = QColor(c1)
                fl.setAlphaF(max(0.0, 0.22 * (1 - t / 0.3)))
                p.fillRect(self.rect(), fl)
                fnt = QFont("Consolas")
                fnt.setPixelSize(16)
                fnt.setBold(True)
                p.setFont(fnt)
                fade = 1.0 if k < 0.6 else max(0.0, 1 - (k - 0.6) / 0.4)
                for x, speed, delay, ln, seed in b["cols"]:
                    head = (t - delay) * speed
                    if head < 0:
                        continue
                    for j in range(ln):
                        y = head - j * 17
                        if y < -17 or y > h + 17:
                            continue
                        ch = MATRIX_CHARS[(seed + j * 7 + int(t * 20)) % len(MATRIX_CHARS)]
                        c = QColor("#eaffea") if j == 0 else QColor(c1)
                        c.setAlphaF(fade * (1.0 if j == 0 else 0.85 * (1 - j / ln)))
                        p.setPen(c)
                        p.drawText(QPointF(x, y), ch)
            elif fx == "fire" and b.get("var") == "rise":
                g = QLinearGradient(0, h, 0, h * 0.4)
                gc = QColor(c2)
                gc.setAlphaF(0.45 * math.sin(math.pi * min(1.0, k)))
                g.setColorAt(0, gc)
                gc2 = QColor(c2)
                gc2.setAlphaF(0.0)
                g.setColorAt(1, gc2)
                p.fillRect(QRectF(0, h * 0.4, w, h * 0.6), g)
                p.setPen(Qt.PenStyle.NoPen)
                for px, delay, vy, vx, size, life in b["rise"]:
                    tt = t - delay
                    if tt < 0:
                        continue
                    lk = min(1.0, tt / (b["dur"] * life))
                    if lk >= 1.0:
                        continue
                    c = _mixc(QColor("#fff3a0"), c1, min(1.0, lk * 1.5))
                    if lk > 0.5:
                        c = _mixc(c, c2, (lk - 0.5) / 0.5)
                    c.setAlphaF(0.85 * (1 - lk))
                    p.setBrush(c)
                    r_ = size * (1 - 0.6 * lk)
                    p.drawEllipse(QPointF(px + vx * tt + 10 * math.sin(tt * 9 + px), h + 10 + vy * tt), r_, r_ * 1.3)
            elif fx == "fire" and b.get("var") == "fireball" and t < 0.5:
                u = t / 0.5
                fx0, fy0 = b["from"]
                bx, by = fx0 + (b["x"] - fx0) * u, fy0 + (b["y"] - fy0) * u - 60 * math.sin(math.pi * u)
                for i in range(10):                            # glowing trail
                    uu = max(0.0, u - i * 0.035)
                    tx = fx0 + (b["x"] - fx0) * uu
                    ty = fy0 + (b["y"] - fy0) * uu - 60 * math.sin(math.pi * uu)
                    c = _mixc(QColor("#fff3a0"), c2, i / 10)
                    c.setAlphaF(0.75 * (1 - i / 10))
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(c)
                    p.drawEllipse(QPointF(tx, ty), 16 - i, 16 - i)
                g = QRadialGradient(QPointF(bx, by), 34)
                g.setColorAt(0, QColor("#fffbe0"))
                g.setColorAt(0.4, c1)
                cc = QColor(c2)
                cc.setAlphaF(0.0)
                g.setColorAt(1, cc)
                p.fillRect(QRectF(bx - 34, by - 34, 68, 68), g)
            elif fx == "fire":
                if b.get("var") == "fireball":                 # the fireball hit: explode from here on
                    t = t - 0.5
                    k = t / (b["dur"] - 0.5)
                g = QRadialGradient(QPointF(b["x"], b["y"]), 160)
                gc = QColor(c2)
                gc.setAlphaF(0.5 * (1 - k))
                g.setColorAt(0, gc)
                gc2 = QColor(c2)
                gc2.setAlphaF(0.0)
                g.setColorAt(1, gc2)
                p.fillRect(QRectF(b["x"] - 160, b["y"] - 160, 320, 320), g)
                p.setPen(Qt.PenStyle.NoPen)
                for dx, dy, vx, vy, size, life in b["parts"]:
                    lk = min(1.0, k / life)
                    if lk >= 1.0:
                        continue
                    px = b["x"] + dx + vx * t
                    py = b["y"] + dy + vy * t + 120 * t * t
                    c = _mixc(QColor("#fff3a0"), c1, min(1.0, lk * 1.6))
                    if lk > 0.55:
                        c = _mixc(c, c2, (lk - 0.55) / 0.45)
                    c.setAlphaF(0.9 * (1 - lk))
                    p.setBrush(c)
                    r_ = size * (1 - 0.6 * lk)
                    p.drawEllipse(QPointF(px, py), r_, r_ * 1.25)
            elif fx == "aurora" and b.get("var") == "curtain":
                env = math.sin(math.pi * min(1.0, k))
                for cx_, cw, hue, ph in b["curtains"]:
                    sway = 30 * math.sin(t * 2.2 + ph)
                    g = QLinearGradient(0, 0, 0, h)
                    cc = QColor.fromHsvF((hue + t * 0.08) % 1.0, 0.65, 1.0)
                    cc.setAlphaF(0.0)
                    g.setColorAt(0, cc)
                    cc2 = QColor(cc)
                    cc2.setAlphaF(0.32 * env)
                    g.setColorAt(0.45, cc2)
                    cc3 = QColor(cc)
                    cc3.setAlphaF(0.05 * env)
                    g.setColorAt(1, cc3)
                    p.fillRect(QRectF(cx_ + sway - cw / 2, 0, cw, h), g)
            elif fx == "aurora" and b.get("var") == "edges":    # aurora ribbons flow down both sides of the chat
                env_ = math.sin(math.pi * min(1.0, k * 1.05))
                for side in (0, 1):
                    for j in range(6):
                        cc = QColor.fromHsvF((0.33 + j * 0.08 + t * 0.15) % 1.0, 0.65, 1.0)
                        cc.setAlphaF(max(0.0, 0.32 * env_ * (1 - j / 7)))
                        x0 = 6 + j * 5 if side == 0 else w - 6 - j * 5
                        path = QPainterPath(QPointF(x0, 0))
                        for yy in range(0, int(h) + 12, 12):
                            path.lineTo(x0 + math.sin(yy / 40 + t * 4 + j) * 6 * (1 if side == 0 else -1), yy)
                        p.setPen(QPen(cc, 5 - j * 0.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                        p.setBrush(Qt.BrushStyle.NoBrush)
                        p.drawPath(path)
            elif fx == "aurora":
                yc = -120 + (h + 240) * k
                for i in range(-9, 10):
                    a = math.exp(-(i / 5.0) ** 2) * 0.32 * math.sin(math.pi * min(1.0, k * 1.05))
                    g = QLinearGradient(0, 0, w, 0)
                    for st_, hue in ((0, 0.33), (0.35, 0.5), (0.7, 0.72), (1, 0.85)):
                        cc = QColor.fromHsvF((hue + t * 0.1) % 1.0, 0.7, 1.0)
                        cc.setAlphaF(max(0.0, a))
                        g.setColorAt(st_, cc)
                    p.fillRect(QRectF(0, yc + i * 9, w, 9), g)
            elif b.get("var") == "sweep":                  # neon: a bright line sweeps down the chat
                yy = -20 + (h + 40) * k
                for wdt, a in ((26, 0.10), (12, 0.25), (4, 0.95)):
                    cc = QColor(c2 if wdt > 5 else c1)
                    cc.setAlphaF(a * (1 - max(0.0, k - 0.85) / 0.15))
                    p.setPen(QPen(cc, wdt))
                    p.drawLine(QPointF(0, yy), QPointF(w, yy))
                fl = QColor(c2)
                fl.setAlphaF(max(0.0, 0.14 * (1 - t / 0.25)))
                p.fillRect(self.rect(), fl)
            elif b.get("var") == "spokes":                 # neon: glowing spokes burst out of the message
                L = max(w, h) * 0.9 * (1 - (1 - min(1.0, k * 1.4)) ** 2)
                for i, ang in enumerate(b["spokes"]):
                    col = c1 if i % 2 else c2
                    x2, y2 = b["x"] + math.cos(ang) * L, b["y"] + math.sin(ang) * L
                    x1, y1 = b["x"] + math.cos(ang) * L * 0.12, b["y"] + math.sin(ang) * L * 0.12
                    for wdt, a in ((12, 0.12), (5, 0.35), (2, 0.95)):
                        cc = QColor(col)
                        cc.setAlphaF(a * (1 - k))
                        p.setPen(QPen(cc, wdt, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
            else:                                          # neon: the chat tears into glitchy colour bars
                fl = QColor(c2)
                fl.setAlphaF(max(0.0, 0.16 * (1 - t / 0.2)))
                p.fillRect(self.rect(), fl)
                rnd = random.Random(int(t * 24))
                fade = max(0.0, 1 - k)
                for _ in range(11):
                    yy = b["y"] + rnd.uniform(-70, 70)
                    cc = QColor(c1 if rnd.random() < 0.5 else c2)
                    cc.setAlphaF(0.5 * fade)
                    p.fillRect(QRectF(rnd.uniform(-20, w * 0.6), yy, rnd.uniform(40, w * 0.7), rnd.uniform(2, 9)), cc)
                for off, col in ((-3, QColor(0, 255, 255)), (3, QColor(255, 0, 170))):    # colour split line
                    col.setAlphaF(0.6 * fade)
                    p.fillRect(QRectF(0, b["y"] + off + rnd.uniform(-4, 4), w, 1.5), col)
        p.end()


class ScreenRain(QWidget):
    """Emoji rain over a whole monitor: a transparent, click-through, always-on-top
    window that is only shown while drops are falling.  Shows over games in
    borderless / windowed mode (exclusive full-screen games draw over everything)."""

    def __init__(self, images: ImageCache):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput
                         | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("RetChat rain")
        self.layer = RainLayer(self, images, scale=1.7)
        self.layer.on_idle = self.hide

    def rain(self, sym: dict, amount: int, proxy: Optional[str] = None, screen: int = 0):
        from PyQt6.QtGui import QGuiApplication
        screens = QGuiApplication.screens()
        scr = screens[screen] if 0 <= screen < len(screens) else QGuiApplication.primaryScreen()
        geo = scr.geometry()
        if self.geometry() != geo:
            self.setGeometry(geo)
        self.layer.setGeometry(0, 0, geo.width(), geo.height())
        if not self.isVisible():
            self.show()
        self.layer.start(sym, int(amount * 1.5), proxy)


# ══════════════════════════════════════════════════════════════════════════════
# Chat view
# ══════════════════════════════════════════════════════════════════════════════

class ChatView(QWidget):
    SIDE = 12          # left/right margin (room for the glow)
    ENTRY = 0.38       # seconds for the slide/fade-in
    FADE = 0.8         # seconds for the fade-out

    def __init__(self, images: ImageCache, style: ChatStyle, parent=None, main: bool = False):
        super().__init__(parent)
        self.on_pin = self.on_unpin = None      # app window: callback(msg, seconds or None) / callback()
        self.pin = None                         # the pinned message (pins.Pin) that stands here
        self._pin_card = None
        self.on_mark_bot = None                 # app window: callback(msg, is_bot) for the right-click menu
        self.main = main          # main app window: links + copy, and may skip fading
        self.setObjectName("chatView")
        self.images = images
        self.style_ = style
        self._items: List[_Item] = []
        self._msgs: List[dict] = []
        self._leaving: List[_Item] = []             # trimmed / deleted messages playing their exit
        self._reacts: List[tuple] = []              # running reactions (phase, t0, item id, target)
        self._mo: mo.Motion = mo.preset("side")     # the motion in use (see apply_style)
        self._motion_reach = 0.0                    # how far motion may move a message (repaint margin)
        self._shape: Optional[dict] = None          # message shape spec (msg_shape.py) or None = the usual one
        self._ev: dict = dict(theme_look.DEFAULT_EVENT)   # event card look (theme_look.event_spec)
        self._tex = None                            # message texture tile (theme_tex)
        self._shape_live = False                    # the outline moves (formula uses t)
        self._stick = True                          # follow new messages
        self.force_bottom = False                   # locked overlay: always stay at the newest message

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.scroll = QScrollArea()
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("QScrollArea{background:transparent;border:none}")
        self.scroll.viewport().setAutoFillBackground(False)
        self.scroll.viewport().setStyleSheet("background:transparent")   # only messages get a background
        self.canvas = _Canvas(self)
        self.canvas.setStyleSheet("background:transparent")
        self.scroll.setWidget(self.canvas)
        lay.addWidget(self.scroll)
        sb = self.scroll.verticalScrollBar()
        sb.valueChanged.connect(self._on_scroll)
        sb.rangeChanged.connect(self._on_range)

        self.rain_layer = RainLayer(self, images)
        self.char_layer = CharLayer(self)
        self.burst_layer = BurstLayer(self)
        images.ready.connect(self._on_image_ready)

        self._anim = QTimer(self)                   # GIF frames + glow pulse + fade check
        self._anim.timeout.connect(self._tick)
        self._anim.start(50)
        self._relayout_timer = QTimer(self)
        self._relayout_timer.setSingleShot(True)
        self._relayout_timer.timeout.connect(self._relayout)
        self._frame = QTimer(self)                  # entry / slide / fade animation (~60 fps)
        self._frame.timeout.connect(self._frame_tick)
        self._last_frame = time.time()
        self._scroll_anim = QVariantAnimation(self)  # smooth follow when new messages arrive (0→1, eased by
        self._scroll_anim.setDuration(260)           # the motion's "stack" formula)
        self._scroll_anim.setStartValue(0.0)
        self._scroll_anim.setEndValue(1.0)
        self._scroll_anim.valueChanged.connect(self._auto_scroll_to)
        self._scroll_from = self._scroll_to = 0.0
        self._auto_scrolling = False
        self._bgfx_timer = QTimer(self)             # effect-theme background (falling code, lightning, embers)
        self._bgfx_timer.timeout.connect(self._bgfx_tick)
        self.apply_style()

    # ── public API ────────────────────────────────────────────────────────────
    def apply_style(self):
        self._mo = mo.resolve(self.style_, pr.motion(self.style_.theme_fx) or theme_look.motion(self.style_))
        st = self.style_
        self._shape = (msg_shape.from_style(st) if st.shape_source == "custom"
                       else pr.shape(st.theme_fx) or theme_look.shape(st))
        self._ev = theme_look.event_spec(st)        # this theme's event card
        self.backdrop = None                        # made for the old kind of glass; the overlay's feed sends a new one
        self._glass_paper()
        self._tex = theme_tex.image(st)             # this theme's message texture (colour / effect themes)
        self._shape_live = msg_shape.live(self._shape)
        if hasattr(self, "char_layer"):
            self.char_layer.reset()
        self._motion_reach = 160.0 if (self._mo.idle or self._mo.react) else 0.0
        self._update_bgfx()
        self.update()
        self.rerender()
        if self._pin_card is not None:
            self._place_pin()
            self._pin_card.restyle()

    # ── the pinned message (pins.py, pin_view.py) ─────────────────────────────
    def set_pin(self, pin):
        self.pin = pin
        if self._pin_card is None:
            if pin is None:
                return
            from pin_view import PinCard
            self._pin_card = PinCard(self)
            self._place_pin()
        self._pin_card.on_unpin = self.on_unpin
        self._pin_card.set_pin(pin)

    def room_changed(self):
        """The pin takes or gives back room: the messages move at once and stay at the newest one."""
        keep = self._stick
        self.layout().activate()
        self._positions()
        for it in self._items:
            it.yd, it.mv = it.y, None                # no glide: on the screen they hardly move
        if keep:
            self._scroll_anim.stop()
            sb = self.scroll.verticalScrollBar()
            sb.setValue(sb.maximum())
            self._stick = True

    def repin(self):
        """The pinned message itself changed (its picture came)."""
        if self._pin_card is not None:
            self._pin_card.restyle()

    def _place_pin(self):
        lay, card = self.layout(), self._pin_card
        want = lay.count() - (1 if lay.indexOf(card) >= 0 else 0) if self.style_.pin_place == "bottom" else 0
        if lay.indexOf(card) != want:
            lay.removeWidget(card)
            lay.insertWidget(want, card)
        for layer in (self.char_layer, self.rain_layer, self.burst_layer):
            layer.raise_()

    def visible(self, msg: dict) -> bool:
        st = self.style_
        if msg.get("history") and not st.show_history:
            return False
        if msg.get("event"):
            return st.show_events and msg["event"] in (st.event_kinds or [])
        if msg.get("bot") and not st.show_bots:
            return False
        return True

    def is_rtl(self, msg: dict, by_language: bool = False) -> bool:
        """Does the message's TEXT run right-to-left?  *by_language*: judge by its letters, whatever "Text direction"
        says (what an automatic side uses)."""
        if msg.get("event"):
            return self._event_rtl(msg, by_language)
        return self._direction(msg.get("text", ""), msg.get("platform", ""), by_language)

    def side_rtl(self, msg: dict) -> bool:
        """Does the message's LAYOUT start on the right (avatar, name tab and box on the right side)?
        Automatic: each message by its own language – on its own, separate from "Text direction"."""
        side = self.style_.side
        if side in ("left", "right"):
            return side == "right"
        return self.is_rtl(msg, by_language=True)

    def _event_rtl(self, msg: dict, by_language: bool = False) -> bool:
        """A sentence RetChat made (\"… redeemed …\") follows the app language; a site's own text its letters."""
        if self.style_.direction in ("rtl", "ltr") and not by_language:
            return self.style_.direction == "rtl"
        lk = event_look(msg, self.style_)
        if lk.get("made"):
            return i18n.LANG == "fa"
        return self._direction(lk["rest"] or lk["note"] or lk["user"], msg.get("platform", ""), by_language)

    def set_messages(self, msgs: List[dict]):
        self._msgs = list(msgs)
        self.rerender()

    def add_message(self, msg: dict):
        if not msg.get("system") and not self.visible(msg):
            return
        self._msgs.append(msg)
        it = self._build(msg)
        self._items.append(it)
        over = len(self._items) - self.style_.max_messages
        if over > 0:
            self._leave(self._items[:over], 1.0)
            del self._items[:over]
            del self._msgs[:max(0, len(self._msgs) - self.style_.max_messages)]
        self._layout_item(it, self._avail())
        self._positions()
        if not msg.get("history") and (not it.system or it.event):
            kinds = mo.react_kinds(msg, self._flags(it))
            if not it.system:
                self._react(it, kinds)
            self.char_layer.trigger(kinds, it)
        self._kick()

    def update_avatar(self, user_key: str, url: str, proxy: Optional[str] = None):
        """A profile picture arrived (Twitch/Kick are looked up after the message)."""
        hit = False
        for it in self._items:
            if it.msg.get("user_key") == user_key and not it.av:
                it.msg["avatar"] = url
                it.av = url
                hit = True
        for m in self._msgs:
            if m.get("user_key") == user_key and not m.get("avatar"):
                m["avatar"] = url
        if hit:
            self.images.get(url, proxy)
            self.canvas.update()

    def log(self, text: str, color: str = "#8b90a5"):
        self.add_message({"system": True, "text": text, "color": color, "id": str(time.time())})

    def clear_chat(self):
        self._msgs.clear()
        self.rerender()

    def remove_messages(self, pred) -> None:
        """Drop messages a moderator deleted (pred(msg) → True means remove)."""
        n = len(self._msgs)
        self._msgs = [m for m in self._msgs if m.get("system") or not pred(m)]
        if len(self._msgs) != n:
            self._leave([it for it in self._items if not it.system and pred(it.msg)], 0.6)
            self._items = [it for it in self._items if it.system or not pred(it.msg)]
            self._relayout()
            self.canvas.update()
            self._kick()

    def rerender(self):
        msgs = [m for m in self._msgs if (m.get("system") or self.visible(m)) and not self._expired(m)]
        self._msgs = msgs[-self.style_.max_messages:]
        self._items = [self._build(m) for m in self._msgs]
        self._leaving = []
        self._relayout()

    def scroll_to_bottom(self):
        sb = self.scroll.verticalScrollBar()
        sb.setValue(sb.maximum())

    def rain(self, sym: dict, proxy: Optional[str] = None, amount: Optional[int] = None):
        self.rain_layer.start(sym, self.style_.rain_amount if amount is None else amount, proxy)

    # ── geometry ──────────────────────────────────────────────────────────────
    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.rain_layer.setGeometry(self.rect())
        self.char_layer.setGeometry(self.rect())
        self.burst_layer.setGeometry(self.rect())
        self._glass_paper()
        self._relayout_soon()                       # keep messages anchored to the bottom

    # ── the picture behind the glass themes (glass.py) ─────────────────────────
    backdrop = None

    def set_backdrop(self, img):
        """The picture behind this view (a QImage of any size that covers all of it), or None for plain glass."""
        kind = glass.mode(self.style_)
        if img is None or kind is None:
            if self.backdrop is None:
                return
            self.backdrop = None
        else:
            self.backdrop = glass.Backdrop(img, kind, self.size())
        self.canvas.update()

    def in_view(self, x: float, y: float) -> QPointF:
        """A point of the message canvas → the same point inside this view."""
        o = self.canvas.mapTo(self, QPoint(0, 0))
        return QPointF(o.x() + x, o.y() + y)

    def _glass_paper(self):
        """Main window: a drawn wallpaper, because only the app's own dark panel is behind the chat there."""
        if self.main:
            self.set_backdrop(glass.wallpaper(self.size()) if glass.is_glass(self.style_) else None)

    def paintEvent(self, e):
        st = self.style_
        if self.main and glass.is_glass(st):
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            path = QPainterPath()
            path.addRoundedRect(QRectF(self.rect()), 10, 10)
            p.fillPath(path, QBrush(glass.wallpaper(self.size())))
            p.end()
            return
        fxa = max(0.0, min(1.0, getattr(st, "fx_alpha", 0.8)))
        if st.bg_alpha <= 0 and (fxa <= 0 or st.theme_fx not in THEME_FX_BG):
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), 10, 10)
        if st.bg_alpha > 0:                         # the background colour follows "Background opacity" …
            c = QColor(st.bg)
            c.setAlphaF(max(0.0, min(1.0, st.bg_alpha)))
            p.fillPath(path, c)
        if st.theme_fx in THEME_FX_BG:              # … the theme's moving parts follow "Animation opacity"

            p.setClipPath(path)
            self._paint_bgfx(p, time.time())
        p.end()

    # ── effect themes ─────────────────────────────────────────────────────────
    def _update_bgfx(self):
        on = self.style_.theme_fx in THEME_FX_BG_ANIM and getattr(self.style_, "fx_alpha", 0.8) > 0.01
        if on and not self._bgfx_timer.isActive():
            self._bg_last = time.time()
            self._bgfx_timer.start(66)
        elif not on and self._bgfx_timer.isActive():
            self._bgfx_timer.stop()
            self.update()

    def _bgfx_tick(self):
        if self.isVisible():
            self.update()

    BURST_GLOW = 1.6

    def _theme_glow(self, it: "_Item", now: float):
        """Theme glow, flaring up for a moment after a big theme effect hit this message."""
        c, s_ = self._theme_glow_base(it, now)
        age = now - (it.burst or 0.0)
        if it.burst and age < self.BURST_GLOW:
            k = 1 - age / self.BURST_GLOW
            return _mixc(c, QColor("#ffffff"), 0.55 * k), s_ + 1.4 * k
        return c, s_

    def burst(self, msg: dict) -> bool:
        """Play the effect theme's big effect on *msg* (lightning strike, code storm, flames…)."""
        fx = self.style_.theme_fx
        if fx == "none" or not self.isVisible():
            return False
        it = next((i for i in reversed(self._items) if i.msg is msg), None)
        vp = self.scroll.geometry()
        sb = self.scroll.verticalScrollBar().value()
        if it is not None:
            it.burst = time.time()
            self._react(it, {"burst"})
            x = vp.x() + it.x + it.w / 2
            y = vp.y() + it.y + it.h / 2 - sb
        else:
            x, y = self.width() / 2, self.height() - 40
        y = max(30.0, min(float(self.height() - 20), y))
        self.burst_layer.setGeometry(self.rect())
        self.burst_layer.start(fx, x, y, self.style_)
        self.canvas.update()
        return True

    def _theme_glow_base(self, it: "_Item", now: float):
        """Glow colour + strength of a message for the current effect theme."""
        st = self.style_
        fx = st.theme_fx
        if fx in gt.GAME_FX:
            live = pr.glow_live(fx, now) if fx.startswith("pack:") else None   # a pack's pulsing glow
            return live or gt.glow(fx, st)
        ph = (id(it) // 16 % 997) / 997.0 * 6.283
        if fx == "matrix":
            return QColor(st.color_user), 0.55 + 0.12 * math.sin(now * 2.2 + ph)
        if fx == "thunder":
            base = QColor(st.color_user)
            s_ = 0.5 + 0.15 * math.sin(now * 3.0 + ph)
            period = 5.0 + (id(it) // 16 % 5)
            t = (now + ph) % period                       # every few seconds: a double lightning flicker
            if t < 0.26:
                f = (1.0 if t < 0.07 or 0.13 < t < 0.21 else 0.25) * (1 - t / 0.26)
                return _mixc(base, QColor("#ffffff"), 0.75 * f), s_ + 1.1 * f
            return base, s_
        if fx == "fire":
            n = (math.sin(now * 9.0 + ph) + math.sin(now * 14.3 + ph * 1.7) + math.sin(now * 5.1 + ph * 2.3)) / 3
            return _mixc(QColor(st.border_color), QColor(st.color_user), 0.5 + 0.5 * n), 0.62 + 0.28 * n
        if fx == "aurora":
            h = 0.30 + 0.45 * (0.5 + 0.5 * math.sin(now * 0.3 + ph * 0.25))   # green → cyan → purple
            return QColor.fromHsvF(h, 0.65, 1.0), 0.72
        return QColor(st.border_color), 0.8                                # neon: steady glow

    def _paint_bgfx(self, p: QPainter, now: float):
        st = self.style_
        dt = max(0.0, min(0.2, now - getattr(self, "_bg_last", now)))
        self._bg_last = now
        w, h = self.width(), self.height()
        bg_op = max(0.2, min(1.0, st.bg_alpha)) if st.bg_alpha > 0 else 0.0   # static pictures: the background
        op = max(0.0, min(1.0, getattr(st, "fx_alpha", 0.8)))                 # moving parts: the animation opacity
        if st.theme_fx in gt.GAME_FX:
            gt.paint_bg(self, p, st.theme_fx, now, st, bg_op, dt, op)
        elif st.theme_fx == "matrix":
            step = 16
            cols = max(1, w // step)
            mc = getattr(self, "_mx_cols", None)
            if mc is None or len(mc) != cols:
                mc = self._mx_cols = [[random.uniform(-h, h), random.uniform(60, 160), random.randint(6, 16)]
                                      for _ in range(cols)]
            f = QFont("Consolas")
            f.setPixelSize(14)
            p.setFont(f)
            green = QColor(st.color_user)
            for i, col in enumerate(mc):
                col[0] += col[1] * dt
                if col[0] - col[2] * step > h:
                    col[0], col[1], col[2] = random.uniform(-200, 0), random.uniform(60, 160), random.randint(6, 16)
                x = i * step + 2
                head_row = int(col[0] // step)
                for k in range(col[2]):
                    row = head_row - k
                    y = row * step
                    if y < -step or y > h + step:
                        continue
                    ch = MATRIX_CHARS[(i * 31 + row * 17 + int(now * 6) * (k == 0)) % len(MATRIX_CHARS)]
                    c = QColor("#d8ffd8") if k == 0 else QColor(green)
                    c.setAlphaF(op * (0.75 if k == 0 else 0.42 * (1 - k / col[2])))
                    p.setPen(c)
                    p.drawText(QPointF(x, y), ch)
        elif st.theme_fx == "thunder":
            ev = getattr(self, "_bolt", None)
            if ev is None or now > ev["t"] + ev["len"] + ev["gap"]:
                x0 = random.uniform(w * 0.1, w * 0.9)
                pts = [QPointF(x0, 0)]
                y, x = 0.0, x0
                end = random.uniform(h * 0.45, h * 0.95)
                while y < end:
                    y += random.uniform(14, 34)
                    x += random.uniform(-26, 26)
                    pts.append(QPointF(x, y))
                branch = []
                if len(pts) > 4:
                    b0 = pts[random.randint(1, len(pts) // 2)]
                    bx, by = b0.x(), b0.y()
                    branch = [QPointF(bx, by)]
                    for _ in range(random.randint(3, 6)):
                        by += random.uniform(12, 26)
                        bx += random.uniform(8, 30) * random.choice((-1, 1))
                        branch.append(QPointF(bx, by))
                self._bolt = ev = {"t": now + (0 if ev is None else 0), "len": 0.42, "gap": random.uniform(3.5, 8.0),
                                   "pts": pts, "br": branch}
            t = now - ev["t"]
            if 0 <= t < ev["len"]:
                f = (1.0 if t < 0.08 or 0.16 < t < 0.3 else 0.35) * (1 - t / ev["len"])
                flash = QColor(st.color_user)
                flash.setAlphaF(0.16 * f * op)
                p.fillRect(self.rect(), flash)
                for wdt, a in ((10, 0.10), (5, 0.25), (2.2, 0.9)):
                    c = _mixc(QColor(st.color_user), QColor("#ffffff"), 0.6 if wdt < 3 else 0.0)
                    c.setAlphaF(a * f * op)
                    p.setPen(QPen(c, wdt, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                    for line in (ev["pts"], ev["br"]):
                        if len(line) > 1:
                            p.drawPolyline(line)
        elif st.theme_fx == "fire":
            em = getattr(self, "_embers", None)
            if em is None:
                em = self._embers = []
            want = max(12, w // 14)
            while len(em) < want:
                em.append([random.uniform(0, w), h + random.uniform(0, 60), random.uniform(-12, 12),
                           random.uniform(30, 90), random.uniform(1.6, 3.6), random.uniform(0, 6.28)])
            hot, cool = QColor(st.color_user), QColor(st.border_color)
            p.setPen(Qt.PenStyle.NoPen)
            for e_ in em:
                e_[0] += (e_[2] + 14 * math.sin(now * 2 + e_[5])) * dt
                e_[1] -= e_[3] * dt
                life = 1 - max(0.0, min(1.0, (h - e_[1]) / max(1.0, h * 0.9)))
                if e_[1] < -10 or life <= 0:
                    e_[0], e_[1] = random.uniform(0, w), h + random.uniform(0, 40)
                    continue
                c = _mixc(cool, hot, life)
                tw = 0.6 + 0.4 * math.sin(now * 12 + e_[5])
                c.setAlphaF(op * 0.85 * life * tw)
                p.setBrush(c)
                p.drawEllipse(QPointF(e_[0], e_[1]), e_[4], e_[4])
            g = QLinearGradient(0, h, 0, h * 0.6)                         # warm glow from the bottom
            c0 = QColor(st.border_color)
            c0.setAlphaF(0.22 * op * (0.8 + 0.2 * math.sin(now * 7)))
            c1 = QColor(st.border_color)
            c1.setAlphaF(0.0)
            g.setColorAt(0, c0)
            g.setColorAt(1, c1)
            p.fillRect(QRectF(0, h * 0.6, w, h * 0.4), g)

    def _avail(self) -> float:
        return float(max(120, self.scroll.viewport().width()))

    def _pads(self, it: _Item):
        if it.event:
            return (18.0, 8.0) if glass.is_glass(self.style_) else (14.0, 8.0)
        if it.system:
            return 4.0, 2.0
        if glass.is_glass(self.style_):
            return glass.BOX_PAD if self.style_.layout == "bubbles" else (9.0, 2.0)
        if self.style_.layout == "bubbles":
            sp = self._shape
            return tuple(sp["box"]["pad"]) if sp and sp["box"].get("pad") else (12.0, 7.0)
        return 6.0, 2.0

    def _tab_pad(self):
        sp = self._shape
        if glass.is_glass(self.style_):
            return glass.TAB_PAD
        return tuple(sp["tab"]["pad"]) if sp and sp["tab"].get("pad") else (10.0, 4.0)

    def _av_size(self) -> int:
        st = self.style_
        if not st.show_avatars:
            return 0
        sp = self._shape
        if sp and sp["avatar"]["shape"] == "none":
            return 0
        k = sp["avatar"]["size"] if sp else 1.0
        return int(st.font_size * (2.6 if st.layout == "bubbles" else 1.7) * k)

    def _gap(self) -> float:
        sp = self._shape
        if sp and sp.get("gap") is not None:
            return float(sp["gap"])
        return self.style_.line_gap + (6 if self.style_.layout == "bubbles" else 0)

    def _compact_r(self) -> float:
        sp = self._shape
        return float(sp["compact_radius"]) if sp and sp.get("compact_radius") is not None else 6.0

    def _deco_m(self) -> float:
        sp = self._shape
        return gt.DECO_M + (math.ceil(abs(sp["box"].get("slant", 0.0))) if sp else 0)

    def _layout_item(self, it: _Item, avail: float):
        st = self.style_
        px, py = self._pads(it)
        av = 0 if it.system else self._av_size()
        avgap = 8 if av else 0
        inner = max(40.0, avail - 2 * self.SIDE - av - avgap - 2 * px)
        spw = self._sp_w(it)                       # special users: room for their character at the end side
        text_w = max(30.0, inner - spw)
        if not it.system:                          # shorten names that don't fit with …
            full = it.msg.get("username", "?")
            fm = QFontMetricsF(self._name_font())
            if st.layout == "bubbles":
                room = text_w - (it.fhw - fm.horizontalAdvance(full)) - 4 - self._tab_extra()
            else:
                room = inner * 0.6
            self._apply_name(it, self._fit_name(full, room, fm))
        it.doc.setTextWidth(text_w)
        if it.event:                               # card as wide as its text, on the text's side
            bw = min(inner, math.ceil(it.doc.idealWidth()) + 2)
            it.doc.setTextWidth(bw)
            it.w = bw + 2 * px
            it.h = it.doc.size().height() + 2 * py
            it.rep, it.rw, it.rh = None, 0.0, 0.0
            it.cache = it.shp = it.gdeco = None
            it.ax = None
            it.x = (avail - self.SIDE - it.w) if it.rtl else self.SIDE
            return
        self._fit_reply(it, text_w)
        rgap = (it.rh + self.REPLY_GAP) if it.rh else 0.0
        if st.layout == "bubbles" and not it.system:
            hx, hy = self._tab_pad()
            it.head.setTextWidth(-1)
            hw = min(text_w, math.ceil(it.head.idealWidth()) + 2)
            it.head.setTextWidth(hw)
            it.tw = hw + 2 * hx + self._tab_extra()
            it.th = it.head.size().height() + 2 * hy
            bw = min(text_w, max(math.ceil(it.doc.idealWidth()) + 2, it.rw))
            box_w = min(inner + 2 * px, max(bw + 2 * px + spw,
                                                 it.tw + (6 + spw + spu.tab_room(it.sp, st.font_size) if spw else st.radius)))
            it.hw = it.tw
            if self._shape and self._shape["tab"].get("full"):
                it.tw = box_w                            # one card: the name is its header
                it.th = math.ceil(it.th)                 # whole pixels: no seam between header and text
            it.doc.setTextWidth(box_w - 2 * px - spw)    # full width so RTL text sits flush right
            it.w = box_w
            it.h = it.th - 1 + rgap + it.doc.size().height() + 2 * py
        else:
            it.w = inner + 2 * px
            it.h = max(rgap + it.doc.size().height() + 2 * py, av + 2 * py if av else 0)
        if spw:
            it.h = max(it.h, spu.min_height(it.sp, st.font_size, st.layout == "bubbles"))
        it.cache = None
        it.shp = None
        it.gdeco = None
        right = it.rtl and st.layout == "bubbles"
        if av:
            if right or (it.rtl and st.layout != "bubbles"):
                it.ax = avail - self.SIDE - av
                it.x = (it.ax - avgap - it.w) if right else self.SIDE
            else:
                it.ax = self.SIDE
                it.x = self.SIDE + av + avgap
        else:
            it.ax = None
            it.x = avail - self.SIDE - it.w if right else self.SIDE

    # ── event card ────────────────────────────────────────────────────────────
    def _event_path(self, r: QRectF, spec: dict) -> QPainterPath:
        """The card outline: round, cut (angled corners), square or ticket (round notches in both sides)."""
        kind, rad = spec.get("corners", "round"), float(spec.get("radius", 12))
        path = QPainterPath()
        if kind == "cut":
            c = max(3.0, min(rad, r.height() / 3))
            path.addPolygon(QPolygonF([QPointF(r.left() + c, r.top()), QPointF(r.right() - c, r.top()),
                                       QPointF(r.right(), r.top() + c), QPointF(r.right(), r.bottom() - c),
                                       QPointF(r.right() - c, r.bottom()), QPointF(r.left() + c, r.bottom()),
                                       QPointF(r.left(), r.bottom() - c), QPointF(r.left(), r.top() + c)]))
            path.closeSubpath()
        elif kind == "square":
            path.addRect(r)
        else:
            rr = min(rad, r.height() / 2)
            path.addRoundedRect(r, rr, rr)
            if kind == "ticket":
                n = min(7.0, r.height() / 4)
                for cx in (r.left(), r.right()):
                    hole = QPainterPath()
                    hole.addEllipse(QPointF(cx, r.center().y()), n, n)
                    path = path.subtracted(hole)
        return path

    def _paint_glass_card(self, p: QPainter, it: _Item, x: float, y: float, now: float, acc: QColor, r: QRectF):
        """Event card of the glass themes: the same slab as the messages, stained in the event kind's colour."""
        st = self.style_
        tint = QColor(st.bubble_bg)
        tint.setAlphaF(max(0.0, min(1.0, float(st.bubble_alpha))))
        path = glass.outline(it.w, it.h)
        p.save()
        p.translate(x, y)
        flare = max(0.0, 1 - (now - it.born) / 1.5)
        if flare > 0:
            _Canvas._glow(p, path, acc, 0.6 * flare)
        g = QLinearGradient(r.topRight() if it.rtl else r.topLeft(), r.topLeft() if it.rtl else r.topRight())
        c0, c1 = QColor(acc), QColor(acc)
        c0.setAlphaF(0.42)
        c1.setAlphaF(0.0)
        g.setColorAt(0, c0)
        g.setColorAt(0.66, c1)
        glass.paint(p, it.w, it.h, tint, self.backdrop, self.in_view(x, y), self.devicePixelRatioF() or 1.0, QBrush(g))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(acc)
        p.drawRoundedRect(QRectF(it.w - 11 if it.rtl else 8, it.h * 0.26, 3, it.h * 0.48), 1.5, 1.5)
        glass.glint(p, path, now - it.born, float(getattr(st, "fx_alpha", 0.8)))
        p.restore()

    def _paint_event_card(self, p: QPainter, it: _Item, x: float, y: float, now: float):
        """The theme's event card (theme_look.event_spec): its colours, pattern / texture, shape and border,
        with an accent bar + glow in the event's own colour so the kind stays easy to read."""
        spec = self._ev
        kind = event_look(it.msg)["kind"]
        acc = QColor(theme_look.kind_color(spec, kind, event_look(it.msg)["color"]))
        if not acc.isValid():
            acc = QColor("#7c5cff")
        r = QRectF(0, 0, it.w, it.h)
        if glass.is_glass(self.style_):
            self._paint_glass_card(p, it, x, y, now, acc, r)
            return
        path = self._event_path(r, spec)
        p.save()
        p.translate(x, y)
        age = now - it.born
        gc = acc if spec.get("glow_color", "kind") == "kind" else pr._c(spec["glow_color"])
        _Canvas._glow(p, path, gc, float(spec.get("glow", 0.55)) + 0.6 * max(0.0, 1 - age / 1.5))   # flares up on arrival
        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        g.setColorAt(0, pr._c(spec["box"]))
        g.setColorAt(1, pr._c(spec.get("box2") or spec["box"]))
        p.fillPath(path, QBrush(g))
        p.setClipPath(path)
        if spec.get("texture") and spec.get("pack"):
            pk = packs.get(spec["pack"])
            nw, nh = pr.natural_size(pk, spec["texture"]) if pk else (0, 0)
            tex = pr.pixmap(pk, spec["texture"], 0.0, nw, nh, 1.0) if pk and nw else None
            if tex is not None and not tex.isNull():
                p.save()
                p.setOpacity(p.opacity() * float(spec.get("texture_opacity", 0.5)))
                p.fillRect(r, QBrush(tex))
                p.restore()
        # every kind has its own card texture (donate = banknote paper, gift = wrapping paper, raid = map …),
        # tinted by the theme – a pack's own events.texture wins
        own = None if spec.get("texture") else theme_tex.kind_image(kind, spec.get("text") or "#ffffff", acc.name())
        if own is not None:
            p.save()
            p.setOpacity(p.opacity() * 0.95)
            p.fillRect(r, QBrush(own))
            p.restore()
        else:
            theme_look.paint_pattern(p, r, spec.get("pattern", "none"), pr._c(spec.get("pattern_color", "#ffffff14")))
        tint = QLinearGradient(r.topLeft() if not it.rtl else r.topRight(), r.topRight() if not it.rtl else r.topLeft())
        c0 = QColor(acc); c0.setAlphaF(0.16)
        c1 = QColor(acc); c1.setAlphaF(0.0)
        tint.setColorAt(0, c0)
        tint.setColorAt(0.6, c1)
        p.fillPath(path, QBrush(tint))
        bw, bar = float(spec.get("bar_width", 4)), spec.get("bar", "start")
        if bar == "start":
            p.fillRect(QRectF(it.w - bw if it.rtl else 0, 0, bw, it.h), acc)
        elif bar == "top":
            p.fillRect(QRectF(0, 0, it.w, bw), acc)
        elif bar == "bottom":
            p.fillRect(QRectF(0, it.h - bw, it.w, bw), acc)
        p.setClipping(False)
        if float(spec.get("border_width", 1.2)) > 0:
            p.setPen(QPen(pr._c(spec["border"]), float(spec.get("border_width", 1.2)), Qt.PenStyle.SolidLine,
                          Qt.PenCapStyle.FlatCap, Qt.PenJoinStyle.MiterJoin))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
        p.restore()

    # ── reply card: ┃ ↰ @name  first line of the message it answers… ─────────────
    REPLY_GAP = 5.0

    def _reply_fonts(self):
        st = self.style_
        size = max(7.5, st.font_size - 2.0)
        text_f = QFont(st.family())
        text_f.setPointSizeF(size)
        name_f = QFont(text_f)
        name_f.setBold(True)
        return name_f, text_f

    def _fit_reply(self, it: _Item, room: float):
        """Measure the reply card and cut the quoted text with … so it stays on one line."""
        it.rep, it.rw, it.rh = None, 0.0, 0.0
        rp = None if it.system else it.msg.get("reply")
        if not rp or not (rp.get("user") or rp.get("text")):
            return
        name_f, text_f = self._reply_fonts()
        fn, ft = QFontMetricsF(name_f), QFontMetricsF(text_f)
        line = max(fn.height(), ft.height())
        ico = round(line * 0.82)
        lead = 3 + 8 + ico + 6                      # accent bar, gap, arrow, gap
        trail = 10
        avail = max(30.0, room - lead - trail)
        user = (rp.get("user") or "").strip()
        name = ("@" + user) if user else ""
        text = " ".join((rp.get("text") or "").split())
        nw = fn.horizontalAdvance(name)
        if nw > avail * (0.55 if text else 1.0):
            name = fn.elidedText(name, Qt.TextElideMode.ElideRight, avail * (0.55 if text else 1.0))
            nw = fn.horizontalAdvance(name)
        gap = ft.horizontalAdvance("  ") if (name and text) else 0.0
        if text:
            text = ft.elidedText(text, Qt.TextElideMode.ElideRight, max(0.0, avail - nw - gap))
            if text in ("", "…"):
                text = ""
        tw = ft.horizontalAdvance(text)
        it.rep = {"name": name, "text": text, "nw": nw, "tw": tw, "gap": gap, "ico": ico, "lead": lead,
                  "line": line, "asc_n": fn.ascent(), "asc_t": ft.ascent()}
        it.rw = math.ceil(lead + nw + gap + tw + trail)
        it.rh = math.ceil(line + 2 * 4)

    def _reply_accent(self) -> QColor:
        st = self.style_
        c = QColor(st.color_user)
        if not c.isValid():
            c = QColor("#7cc4ff")
        return c

    def _paint_reply(self, p: QPainter, it: _Item, width: float):
        """Draw the card at the painter's origin; *width* is the text column (card sits at its start side)."""
        r = it.rep
        st = self.style_
        acc = QColor(spu.name_color(it.sp, self._sp_low())) if spu.text_color(it.sp) else self._reply_accent()
        w = min(it.rw, width)
        x0 = (width - w) if it.rtl else 0.0
        card = QRectF(x0, 0, w, it.rh)
        rad = min(gt.radius(st.theme_fx, 7.0), it.rh / 2)       # square for Minecraft, sharp for Valorant / CS
        if st.theme_fx in ("valorant", "cs"):
            rad = min(rad, 2.0)
        path = QPainterPath()
        path.addRoundedRect(card, rad, rad)
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        bg = QColor(acc)
        bg.setAlphaF(0.13)
        p.fillPath(path, bg)
        p.setClipPath(path)
        bar = QColor(acc)
        bar.setAlphaF(0.95)
        p.fillRect(QRectF(card.right() - 3 if it.rtl else card.left(), 0, 3, it.rh), bar)
        p.setClipping(False)

        # curved reply arrow ↰ (mirrored for right-to-left)
        ico = r["ico"]
        iy = (it.rh - ico) / 2
        ix = (card.right() - 3 - 8 - ico) if it.rtl else (card.left() + 3 + 8)

        def X(f):
            return ix + (1 - f) * ico if it.rtl else ix + f * ico

        arrow = QPainterPath()
        arrow.moveTo(X(0.86), iy + ico * 0.92)
        arrow.lineTo(X(0.86), iy + ico * 0.62)
        arrow.quadTo(X(0.86), iy + ico * 0.34, X(0.56), iy + ico * 0.34)
        arrow.lineTo(X(0.14), iy + ico * 0.34)
        head = QPainterPath()
        head.moveTo(X(0.40), iy + ico * 0.08)
        head.lineTo(X(0.14), iy + ico * 0.34)
        head.lineTo(X(0.40), iy + ico * 0.60)
        ac = QColor(acc)
        ac.setAlphaF(0.85)
        pen = QPen(ac, max(1.4, ico / 9), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(arrow)
        p.drawPath(head)

        # @name, then the quoted text
        name_f, text_f = self._reply_fonts()
        base = (it.rh - r["line"]) / 2
        room = max(0.0, w - r["lead"] - 10)
        nw = min(r["nw"], room)
        tw = max(0.0, min(r["tw"], room - nw - r["gap"]))
        p.setClipRect(card)
        if it.rtl:
            nx = card.right() - r["lead"] - nw
            tx = nx - r["gap"] - tw
        else:
            nx = card.left() + r["lead"]
            tx = nx + nw + r["gap"]
        if r["name"]:
            p.setFont(name_f)
            p.setPen(acc)
            p.drawText(QRectF(nx, base, nw + 1, r["line"]),
                       int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), r["name"])
        if r["text"]:
            p.setFont(text_f)
            tc = QColor(spu.text_color(it.sp, self._sp_low()) or st.color_text)
            tc.setAlphaF(0.68)
            p.setPen(tc)
            p.drawText(QRectF(tx, base, tw + 1, r["line"]),
                       int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), r["text"])
        p.restore()

    # ── special users (special_users.py): character strip + animated look ─────────
    def _sp_w(self, it: _Item) -> float:
        if not it.sp or it.system:
            return 0.0
        return spu.strip_width(it.sp, self.style_.font_size, self.style_.layout == "bubbles")

    def _sp_low(self) -> bool:
        return spu.faded_light(self.style_.color_text, msg_alpha(self.style_))

    def _sp_strip(self, it: _Item) -> QRectF:
        """Where the character stands, relative to the item (end side: right, or left for RTL)."""
        spw = self._sp_w(it)
        px = self._pads(it)[0]
        x = px * 0.5 if it.rtl else it.w - spw - px * 0.5
        return QRectF(x, 1.0, spw, it.h - 2.0)

    def _paint_sp_under(self, p: QPainter, it: _Item, shape: QPainterPath, body_path: QPainterPath,
                        body: QRectF, now: float):
        spu.paint_under(p, it.sp, shape, body_path, body, now, self._seed(it), self.style_.font_size, it.rtl)

    def _paint_sp_over(self, p: QPainter, it: _Item, body: QRectF, now: float, tab: float = 0.0):
        spu.paint_over(p, it.sp, self._sp_strip(it), body, now, self._seed(it), it.rtl, self.style_.font_size, tab)

    def _text_pixmap(self, it: _Item, ctx) -> QPixmap:
        """Message text (name tab + body) rendered once into an image."""
        if it.cache is not None:
            return it.cache
        dpr = self.devicePixelRatioF() or 1.0
        w, h = max(1, math.ceil(it.w)), max(1, math.ceil(it.h))
        pm = QPixmap(int(w * dpr), int(h * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        px, py = self._pads(it)
        if it.head is not None and self.style_.layout == "bubbles" and not it.system:
            hx, hy = self._tab_pad()
            lift = glass.LIFT if glass.is_glass(self.style_) else 0.0     # one pane: name and text move together
            hy += lift
            p.save()
            p.translate((it.w - it.hw + self._tab_extra() if it.rtl else 0) + hx, hy)
            it.head.documentLayout().draw(p, ctx)
            p.restore()
            p.translate(px, it.th - 1 + py - lift)
        else:
            p.translate(px, py)
        spw = self._sp_w(it)
        if spw and it.rtl:
            p.translate(spw, 0)
        if it.rh:
            self._paint_reply(p, it, (it.w - 2 * px - spw) if self.style_.layout == "bubbles" else it.doc.textWidth())
            p.translate(0, it.rh + self.REPLY_GAP)
        it.doc.documentLayout().draw(p, ctx)
        p.end()
        if glass.is_glass(self.style_):              # clear glass over a bright game: give the letters a soft halo
            pm = glass.legible(pm)
        it.cache = pm
        return pm

    def _name_font(self) -> QFont:
        st = self.style_
        f = QFont(st.family())
        f.setPointSizeF(max(6.0, round(st.font_size * st.name_scale, 1)))
        f.setBold(True)
        return gt.style_name_font(st.theme_fx, f)

    def _tab_extra(self) -> float:
        if self._shape:
            return float(self._shape["tab"].get("extra", 0.0))
        return gt.tab_extra(self.style_.theme_fx)

    def _game_deco(self, it: _Item) -> QPixmap:
        """Message box + name tab of a game theme (texture, outline, details), drawn once per size."""
        if it.gdeco is not None:
            return it.gdeco
        if it.shp is None:
            it.shp = self._shapes(it, 0.0, 0.0)
        tab, body, shape, tab_path, body_path = it.shp
        m = self._deco_m()
        dpr = self.devicePixelRatioF() or 1.0
        pm = QPixmap(int((math.ceil(it.w) + 2 * m) * dpr), int((math.ceil(it.h) + 2 * m) * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.GlobalColor.transparent)
        q = QPainter(pm)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        q.translate(m, m)
        st = self.style_
        if not (it.glow and st.highlight_triggers) and it.fx not in ("glow", "pulse", "rainbow", "rborder"):
            c, s_ = gt.glow(st.theme_fx, st)
            _Canvas._glow(q, shape, c, s_)
        sty = _Opaque(st) if msg_alpha(st) < 1.0 else st          # faded as a whole when it is drawn
        gt.paint_bubble(q, self.style_.theme_fx, sty, shape, tab_path, body_path, tab, body, it.rtl, it.seed, bool(it.sp))
        q.end()
        it.gdeco = pm
        return pm

    @staticmethod
    def _fit_name(full: str, room: float, fm: QFontMetricsF) -> Optional[str]:
        """None if the full name fits, otherwise the name cut with … to fit *room*."""
        if fm.horizontalAdvance(full) <= room:
            return None
        return fm.elidedText(full, Qt.TextElideMode.ElideRight, max(room, fm.horizontalAdvance("…") * 3))

    def _apply_name(self, it: _Item, name: Optional[str]):
        if name == it.nm:
            return
        fresh = self._build(it.msg, name=name)
        it.doc, it.head, it.urls, it.nm = fresh.doc, fresh.head, fresh.urls, name

    @staticmethod
    def _seed(it: _Item) -> float:
        return (it.born * 7.31) % 1.0

    def _fx_color(self, it: _Item, now: float) -> QColor:
        if it.fx == "rainbow":
            return QColor.fromHsvF((now * 0.12 + self._seed(it)) % 1.0, 0.75, 1.0)
        return QColor(it.fxc or "#a78bfa")

    def _fx_strength(self, it: _Item, now: float) -> float:
        if it.fx == "pulse":
            return 0.25 + 0.5 * (0.5 + 0.5 * math.sin(now * 3.2 + self._seed(it) * 6.28))
        return 0.6 if it.fx == "rainbow" else 0.5

    @staticmethod
    def _rainbow_border(p: QPainter, shape: QPainterPath, now: float):
        r = shape.boundingRect()
        g = QConicalGradient(r.center(), (now * 120) % 360)
        for i, h in enumerate((0.0, 0.16, 0.33, 0.5, 0.66, 0.83, 1.0)):
            g.setColorAt(i / 6, QColor.fromHsvF(h % 1.0, 0.85, 1.0))
        p.setPen(QPen(g, 2.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(shape)

    def _shine(self, p: QPainter, shape: QPainterPath, it: _Item, now: float):
        period = 3.2
        phase = ((now + self._seed(it) * period) % period) / 0.9   # sweep takes 0.9 s, then rests
        if phase >= 1:
            return
        r = shape.boundingRect()
        x = r.left() - r.width() * 0.4 + phase * r.width() * 1.8
        g = QLinearGradient(x, r.top(), x + r.width() * 0.35, r.bottom())
        g.setColorAt(0.0, QColor(255, 255, 255, 0))
        g.setColorAt(0.5, QColor(255, 255, 255, 80))
        g.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.save()
        p.setClipPath(shape)
        p.fillRect(r, g)
        p.restore()

    def _shapes(self, it: _Item, x: float, y: float):
        """Name tab + message box as one outline (no seam where they meet)."""
        fx = self.style_.theme_fx
        if self._shape:                              # a pack's / the user's own shape
            return msg_shape.paths(self._shape, x, y, it.w, it.h, it.tw, it.th, it.rtl,
                                   time.time() % 3600 if self._shape_live else 0.0, seed=it.seed)
        if fx in gt.GAME_FX:
            g = gt.shapes(fx, x, y, it.w, it.h, it.tw, it.th, it.rtl)
            if g is not None:
                return g
        if glass.is_glass(self.style_):
            return glass.shapes(x, y, it.w, it.h, it.tw, it.th, it.rtl)
        rad = gt.radius(fx, float(self.style_.radius))
        body = QRectF(x, y + it.th - 1, it.w, it.h - it.th + 1)
        tx = x + it.w - it.tw if it.rtl else x
        tab = QRectF(tx, y, it.tw, it.th)
        trad = min(rad, it.th / 2)
        tab_path = QPainterPath()
        tab_path.addRoundedRect(tab, trad, trad)
        sq = QPainterPath()                          # square off the tab's bottom corners
        sq.addRect(QRectF(tab.x(), tab.y() + tab.height() / 2, tab.width(), tab.height() / 2 + 1))
        tab_path = tab_path.united(sq)
        body_path = QPainterPath()
        body_path.addRoundedRect(body, rad, rad)
        corner = QPainterPath()                      # square the box corner under the tab
        cw = min(rad + 1, it.tw)
        corner.addRect(QRectF(body.right() - cw if it.rtl else body.x(), body.y(), cw, min(rad + 1, body.height())))
        body_path = body_path.united(corner)
        return tab, body, tab_path.united(body_path), tab_path, body_path

    def _paint_accent_frame(self, p: QPainter, it: _Item, body: QRectF, body_path: QPainterPath):
        """A shape's accent bar (start / end / top / bottom) and its 9-slice frame picture."""
        sp = self._shape
        acc = sp.get("accent")
        p.save()
        p.setClipPath(body_path)
        if acc:
            wd, side = acc["width"], acc["side"]
            if side in ("start", "end"):
                left = (side == "start") != it.rtl
                r = (QRectF(body.left() - 20, body.top(), wd + 20, body.height()) if left
                     else QRectF(body.right() - wd, body.top(), wd + 20, body.height()))
            elif side == "top":
                r = QRectF(body.left() - 20, body.top(), body.width() + 40, wd)
            else:
                r = QRectF(body.left() - 20, body.bottom() - wd, body.width() + 40, wd)
            p.fillRect(r, QColor(acc["color"]))
        p.restore()
        fr = sp.get("frame")
        if fr:
            pr.paint_frame(p, self.style_.theme_fx, fr, body)

    def _draw_avatar(self, p: QPainter, it: _Item, x: float, y: float):
        img = self.images._imgs.get(it.av) if it.av else None
        if isinstance(img, QMovie):                  # animated avatar: draw live
            self._paint_avatar(p, it, x, y)
            return
        state = (it.av if img is not None else None, self._av_size(), self.style_.border_color,
                 repr(self._shape["avatar"]) if self._shape else "")
        if it.avpm is None or it.avpm[0] != state:
            size = self._av_size()
            dpr = self.devicePixelRatioF() or 1.0
            pm = QPixmap(int((size + 2) * dpr), int((size + 2) * dpr))
            pm.setDevicePixelRatio(dpr)
            pm.fill(Qt.GlobalColor.transparent)
            q = QPainter(pm)
            q.setRenderHint(QPainter.RenderHint.Antialiasing)
            q.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            self._paint_avatar(q, it, 1.0, 1.0)
            q.end()
            it.avpm = (state, pm)
        p.drawPixmap(QPointF(x - 1, y - 1), it.avpm[1])

    def _paint_avatar(self, p: QPainter, it: _Item, x: float, y: float):
        size = float(self._av_size())
        r = QRectF(x, y, size, size)
        sp = self._shape
        circle = msg_shape.avatar_path(sp["avatar"]["shape"] if sp else "circle", r)
        img = self.images._imgs.get(it.av) if it.av else None
        pm = img.currentPixmap() if isinstance(img, QMovie) else img
        if isinstance(pm, QPixmap) and not pm.isNull():
            p.save()
            p.setClipPath(circle)
            src = QRectF(pm.rect())
            side = min(src.width(), src.height())    # centre-crop to a square
            src = QRectF(src.x() + (src.width() - side) / 2, src.y() + (src.height() - side) / 2, side, side)
            p.drawPixmap(r, pm, src)
            p.restore()
        else:                                        # placeholder: coloured circle with initial
            st = self.style_
            col = QColor(_readable(it.msg.get("color"), st.color_user))
            col = col.darker(170)
            p.fillPath(circle, col)
            name = (it.msg.get("username") or "?").strip()
            ch = next((c for c in name if c.isalnum()), "?").upper()
            f = QFont(st.family())
            f.setBold(True)
            f.setPixelSize(int(size * 0.45))
            p.setFont(f)
            p.setPen(QColor("white"))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, ch)
        ring = QColor(self.style_.border_color)
        rw = sp["avatar"]["ring"] if sp else 1.0
        if rw > 0:
            p.setPen(QPen(ring, rw))
            p.setBrush(Qt.BrushStyle.NoBrush)
            if sp and sp["avatar"]["shape"] != "circle":
                p.drawPath(msg_shape.avatar_path(sp["avatar"]["shape"], r.adjusted(rw / 2, rw / 2, -rw / 2, -rw / 2)))
            else:
                p.drawEllipse(r.adjusted(rw / 2, rw / 2, -rw / 2, -rw / 2))

    def _positions(self):
        gap = self._gap()
        total = 10.0 + sum(it.h + gap for it in self._items) + 8
        vh = float(self.scroll.viewport().height())
        sb = self.scroll.verticalScrollBar()
        s_old = sb.value()
        fresh = {id(it) for it in self._items if it.yd is None}
        y = 10.0 + max(0.0, vh - total)              # few messages → sit at the bottom
        for it in self._items:
            it.y = y
            if it.yd is None or self._stack_d() <= 0:
                it.yd = y                            # new messages appear in place (slide in sideways)
            y += it.h + gap
        self.canvas.setFixedHeight(int(max(total, vh)))
        # Old messages removed above the visible part (faded out / over the limit / deleted) make the
        # chat shorter, and Qt pulls the scroll position up by the same amount at once.  Without this
        # the remaining messages were drawn at their old place – one message lower – and glided back
        # up, which looked exactly like a new message coming in.  Keep them where they are on screen.
        if sb.value() < s_old:
            if self._scroll_anim.state() == QVariantAnimation.State.Running:
                self._scroll_anim.stop()
                if self._stick:
                    sb.setValue(sb.maximum())
            d = sb.value() - s_old
            for it in self._items:
                if id(it) not in fresh and it.yd is not None:
                    it.yd += d
                    it.mv = None                     # restart its glide from where it is now
            for it in self._leaving:
                if it.yd is not None:
                    it.yd += d
        # A new message rises together with the older ones that glide up to make room for it,
        # instead of sitting at its final place while they still overlap it.
        if fresh and self._stack_d() > 0:
            rise = max((it.yd - it.y for it in self._items if id(it) not in fresh and it.yd is not None),
                       default=0.0)
            if rise > 0.5:
                for it in self._items:
                    if id(it) in fresh:
                        it.yd = it.y + rise
        self.canvas.update()

    def _relayout_soon(self):
        self._relayout_timer.start(40)

    def _relayout(self):
        avail = self._avail()
        for it in self._items:
            self._layout_item(it, avail)
        self._positions()

    def _auto_scroll_to(self, v):
        # our own follow-glide: its in-between positions must not count as "the user scrolled up",
        # or a busy chat stops following new messages (the chat got stuck above the bottom)
        st = self._mo.stack
        e = st.ease(mm.Env(p=float(v), t=float(v) * st.duration, d=st.duration)) if st and st.ease else float(v)
        self._auto_scrolling = True
        try:
            self.scroll.verticalScrollBar().setValue(int(round(self._scroll_from + (self._scroll_to - self._scroll_from) * e)))
        finally:
            self._auto_scrolling = False

    def _on_scroll(self, value: int):
        if self._auto_scrolling:
            return
        sb = self.scroll.verticalScrollBar()
        self._stick = self.force_bottom or value >= sb.maximum() - 40

    def set_force_bottom(self, on: bool):
        """Locked overlay: no scroll bar, and the chat always stays at the newest message."""
        self.force_bottom = on
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff if on
                                               else Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        if on:
            self._stick = True
            self._scroll_anim.stop()
            sb = self.scroll.verticalScrollBar()
            sb.setValue(sb.maximum())

    def _on_range(self, _lo: int, hi: int):
        if not self._stick:
            return
        sb = self.scroll.verticalScrollBar()
        if self._stack_d() <= 0 or hi - sb.value() > 600:
            sb.setValue(hi)
        else:                                        # glide up instead of jumping
            self._scroll_anim.stop()
            self._scroll_from, self._scroll_to = float(sb.value()), float(hi)
            self._scroll_anim.setDuration(max(1, int(self._stack_d() * 1000)))
            self._scroll_anim.start()

    # ── building one message ──────────────────────────────────────────────────
    def _direction(self, text: str, platform: str = "", by_language: bool = False) -> bool:
        if self.style_.direction == "rtl" and not by_language:
            return True
        if self.style_.direction == "ltr" and not by_language:
            return False
        rtl, ltr = len(RTL_RE.findall(text)), len(LTR_RE.findall(text))
        if rtl == ltr:                       # emote-only / numbers: follow the platform
            return platform in ("aparat", "onefa")
        return rtl > ltr

    def _new_doc(self, rtl: bool, wrap: bool = True) -> QTextDocument:
        st = self.style_
        doc = QTextDocument()
        doc.setDocumentMargin(0)
        doc.setUndoRedoEnabled(False)
        base = QFont(st.family())
        base.setPointSizeF(st.font_size)
        doc.setDefaultFont(base)
        opt = QTextOption()
        opt.setTextDirection(Qt.LayoutDirection.RightToLeft if rtl else Qt.LayoutDirection.LeftToRight)
        opt.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere if wrap
                        else QTextOption.WrapMode.NoWrap)
        doc.setDefaultTextOption(opt)
        return doc

    def _build(self, m: dict, name: Optional[str] = None) -> _Item:
        """*name* replaces the user name (used to shorten long names with …)."""
        st = self.style_
        it = _Item(m)
        it.nm = name
        if it.event:
            it.trtl = self._event_rtl(m)
        else:
            it.trtl = False if it.system else self.is_rtl(m)
        it.rtl = it.trtl if it.system else self.side_rtl(m)       # rtl: the layout, trtl: the text
        it.glow = (m.get("_trigger_color") or "#7c5cff") if m.get("_trigger") else None
        if not it.system:
            it.fx, it.fxc = effect_for(m, st.effects)
        # bubbles: the box holds only the text, so it runs the text's way; compact / cards: the line starts at the side
        it.doc = self._new_doc(it.trtl if st.layout == "bubbles" and not it.event else it.rtl)
        proxy = m.get("proxy") or None
        text_iso = "⁧" if it.trtl else "⁦"      # the message's own words run their own way, whatever side it is on
        if it.av and st.show_avatars:
            self.images.get(it.av, proxy)

        def blk(top=0.0, rtl=None):
            rtl = it.rtl if rtl is None else rtl
            b = QTextBlockFormat()
            b.setLayoutDirection(Qt.LayoutDirection.RightToLeft if rtl else Qt.LayoutDirection.LeftToRight)
            b.setAlignment((Qt.AlignmentFlag.AlignRight if rtl else Qt.AlignmentFlag.AlignLeft)
                           | Qt.AlignmentFlag.AlignAbsolute)
            b.setTopMargin(top)
            return b

        def fmt(color, size=st.font_size, bold=False, italic=False):
            f = QTextCharFormat()
            f.setForeground(QColor(color))
            font = QFont(st.family())
            font.setPointSizeF(size)
            font.setBold(bold)
            font.setItalic(italic)
            f.setFont(font)
            return f

        cur = QTextCursor(it.doc)
        cur.setBlockFormat(blk())
        if it.event:                               # ✨ [platform] Name redeemed “Hydrate”  /  “their message”
            lk = event_look(m, st)
            fs = st.font_size
            ico = int(fs * 1.45)
            ev = self._ev
            etext = ev.get("text") or st.color_text
            ename = (_readable(theme_look.kind_color(ev, lk["kind"], lk["color"]), st.color_user)
                     if ev.get("name", "kind") == "kind" else ev["name"])
            if ev.get("font"):                     # the card's own font (Consolas terminal, Georgia …)
                _fmt0 = fmt

                def fmt(color, size=st.font_size, bold=False, italic=False):
                    f = _fmt0(color, size, bold, italic)
                    font = f.font()
                    font.setFamilies([ev["font"], st.family()])
                    f.setFont(font)
                    return f
            if st.show_platform and m.get("platform"):
                self._img(it.doc, cur, f"plat:{m['platform']}", platform_icon(m["platform"], ico), ico)
                cur.insertText(" ", fmt(etext))
            cur.insertText(lk["icon"] + " ", fmt(etext, fs + 1))
            if lk.get("img"):                      # Aparat ruby: the emoji that was sent
                self._url_img(it, it.doc, cur, lk["img"], int(fs * 2.2), "", m.get("proxy") or None)
                cur.insertText(" ", fmt(etext))
            if lk["user"]:
                uf = fmt(ename, bold=True)
                if ev.get("caps"):
                    font = uf.font()
                    font.setCapitalization(QFont.Capitalization.AllUppercase)
                    uf.setFont(font)
                cur.insertText("⁨" + lk["user"] + "⁩", uf)
            cur.insertText(text_iso + lk["rest"] + "⁩", fmt(etext))     # the sentence runs the text's way
            if lk["note"]:
                cur.insertBlock(blk(3))
                cur.insertText("⁨“" + lk["note"] + "”⁩", fmt(etext, max(8, fs - 1), italic=True))
            return it
        if it.system:
            cur.insertText(m.get("text", ""), fmt(m.get("color") or st.color_reply,
                                                  max(8, st.font_size - 1), italic=True))
            return it

        fs = st.font_size
        name_fs = max(6.0, round(fs * st.name_scale, 1))
        bubbles = st.layout == "bubbles"
        ico = int((name_fs if bubbles else fs) * 1.45)
        emo = int(fs * 1.9)
        mark = "‏" if it.rtl else "‎"
        ucol = _readable(m.get("color"), st.color_user) if st.use_user_colors else st.color_user
        if it.sp and spu.name_color(it.sp):                  # a pack user look can colour the name
            ucol = spu.name_color(it.sp, self._sp_low())
        if bubbles:
            ucol = gt.tab_name_color(st.theme_fx, ucol, st.name_bg)

        bs = pr.badges(st.theme_fx)                     # a pack theme may restyle the badges
        bico = int(ico * bs["size"]) if bs else ico

        def icons(c: QTextCursor, doc_for_images: QTextDocument):
            if st.show_platform and m.get("platform") and (bs is None or bs["platform"]):
                if bs:
                    self._theme_badge(it, doc_for_images, c, bs, m["platform"], platform_icon(m["platform"], bico), bico)
                else:
                    self._img(doc_for_images, c, f"plat:{m['platform']}", platform_icon(m["platform"], ico), ico)
                c.insertText(" ", fmt(st.color_text, name_fs))
            if st.show_badges and (bs is None or bs["show"]):
                for b in m.get("badges") or []:
                    kind = packs.badge_kind(b) if bs else ""
                    if bs and (kind in bs["images"] or "*" in bs["images"] or (not b.get("url") and bs["style"] != "plain")):
                        ok = self._theme_badge(it, doc_for_images, c, bs, kind, badge_icon(b.get("icon") or "", bico), bico)
                    else:
                        ok = self._badge(it, doc_for_images, c, b, bico, proxy)
                    if ok:
                        c.insertText(" ", fmt(st.color_text, name_fs))

        def header(c: QTextCursor, doc_for_images: QTextDocument):
            after = bool(bs and bs["position"] == "after")
            if not after:
                icons(c, doc_for_images)
            shown = name if name is not None else m.get("username", "?")
            nf = fmt(ucol, name_fs, bold=True)
            if st.theme_fx in gt.GAME_FX:
                nf.setFont(gt.style_name_font(st.theme_fx, nf.font()))
            c.insertText(mark + "⁨" + shown + "⁩" + mark, nf)
            if after:
                c.insertText(" ", fmt(st.color_text, name_fs))
                icons(c, doc_for_images)

        if bubbles:
            # name tab: [platform] [badges] name [time]  – one line, never wraps
            it.head = self._new_doc(it.rtl, wrap=False)
            hc = QTextCursor(it.head)
            hc.setBlockFormat(blk())
            header(hc, it.head)
            if st.show_time:
                hc.insertText("  " + time.strftime("%H:%M", time.localtime(m.get("ts", time.time()))),
                              fmt(st.color_reply, max(7, name_fs - 2)))
            if name is None:
                it.fhw = it.head.idealWidth()          # width the tab needs with the full name
            # message box: text (the reply card is painted above it, see _reply_card)
        else:
            if st.show_time:
                cur.insertText(time.strftime("%H:%M ", time.localtime(m.get("ts", time.time()))),
                               fmt(st.color_reply, max(8, fs - 2)))
            header(cur, it.doc)
            cur.insertText(":" + mark + " ", fmt(st.color_reply))

        tf = fmt(spu.text_color(it.sp, self._sp_low()) or st.color_text)
        if bubbles:                                # the box holds only the text: its lines run and align the text's way
            cur.setBlockFormat(blk(rtl=it.trtl))
        cur.insertText(text_iso, tf)
        for part in m.get("parts") or [{"type": "text", "text": m.get("text", "")}]:
            if part["type"] == "text":
                if self.main:
                    self._insert_with_links(cur, part["text"], tf)
                else:
                    cur.insertText(part["text"], tf)
            elif part["type"] == "emote":
                self._url_img(it, it.doc, cur, part["url"], emo, part.get("name", ""), proxy)
        cur.insertText("⁩", tf)
        return it

    @staticmethod
    def _insert_with_links(cur: QTextCursor, text: str, tf: QTextCharFormat):
        pos = 0
        for m in URL_RE.finditer(text):
            if m.start() > pos:
                cur.insertText(text[pos:m.start()], tf)
            lf = QTextCharFormat(tf)
            lf.setAnchor(True)
            lf.setAnchorHref(m.group(0))
            lf.setForeground(QColor("#60a5fa"))
            lf.setFontUnderline(True)
            cur.insertText(m.group(0), lf)
            pos = m.end()
        if pos < len(text):
            cur.insertText(text[pos:], tf)

    def _badge(self, it, doc, cur, b: dict, size: int, proxy) -> bool:
        if b.get("url"):
            self._url_img(it, doc, cur, b["url"], size, b.get("title", ""), proxy, square=True,
                          fallback_icon=b.get("icon"))
            return True
        pm = badge_icon(b.get("icon") or "", size)
        if pm is not None:
            self._img(doc, cur, f"icon:{b['icon']}:{size}", pm, size, b.get("title", ""))
            return True
        return False

    def _theme_badge(self, it, doc, cur, spec: dict, key: str, base: Optional[QPixmap], size: int) -> bool:
        """A badge drawn the pack theme's way; animated ones are refreshed by _tick ("pb:" urls)."""
        fx = self.style_.theme_fx
        pm = pr.badge_pixmap(fx, spec, key, base, size, time.time(), self.style_.border_color)
        if pm is None:
            return False
        name = f"pb:{key}:{size}:{len(it.urls)}"
        self._img(doc, cur, name, pm, size)
        if pr.badge_animated(spec, key):
            it.urls[name] = f"pb:{key}:{size}"
        return True

    @staticmethod
    def _img(doc, cur, name: str, pm: QPixmap, size: int, tooltip: str = ""):
        doc.addResource(QTextDocument.ResourceType.ImageResource, QUrl(name), pm)
        f = QTextImageFormat()
        f.setName(name)
        f.setWidth(size)
        f.setHeight(size)
        f.setVerticalAlignment(QTextCharFormat.VerticalAlignment.AlignMiddle)
        if tooltip:
            f.setToolTip(tooltip)
        cur.insertImage(f)

    def _url_img(self, it, doc, cur, url: str, height: int, tooltip: str = "", proxy=None,
                 square=False, fallback_icon: Optional[str] = None):
        img = self.images.get(url, proxy)
        name = "url:" + url
        width = height
        if img is not None:
            sz = self.images.size_of(url)
            if sz and sz[1] and not square:
                width = max(1, round(height * sz[0] / sz[1]))
            pm = img.currentPixmap() if isinstance(img, QMovie) else img
        else:
            pm = badge_icon(fallback_icon, height) if fallback_icon else None
            if pm is None:
                pm = QPixmap(height, height)
                pm.fill(Qt.GlobalColor.transparent)
        if pm is not None and not pm.isNull():
            doc.addResource(QTextDocument.ResourceType.ImageResource, QUrl(name), pm)
        it.urls[name] = url
        f = QTextImageFormat()
        f.setName(name)
        f.setWidth(width)
        f.setHeight(height)
        f.setVerticalAlignment(QTextCharFormat.VerticalAlignment.AlignMiddle)
        if tooltip:
            f.setToolTip(tooltip)
        cur.insertImage(f)

    # ── async images, animation, glow ─────────────────────────────────────────
    @staticmethod
    def _docs(it: _Item):
        return [d for d in (it.doc, it.head) if d is not None]

    def _on_image_ready(self, url: str):
        name = "url:" + url
        img = self.images._imgs.get(url)
        if img is None:
            return
        pm = img.currentPixmap() if isinstance(img, QMovie) else img
        sz = self.images.size_of(url)
        wide = bool(sz and sz[1] and abs(sz[0] / sz[1] - 1.0) > 0.25)
        changed = False
        for i, it in enumerate(self._items):
            if it.av == url:
                changed = True
            if name not in it.urls:
                continue
            if wide:                                  # rebuild so the emote keeps its shape
                fresh = self._build(it.msg)
                fresh.yd = it.yd
                self._items[i] = fresh
                self._layout_item(fresh, self._avail())
            elif pm is not None and not pm.isNull():
                for d in self._docs(it):
                    d.addResource(QTextDocument.ResourceType.ImageResource, QUrl(name), pm)
                    d.markContentsDirty(0, d.characterCount())
                it.cache = None
            changed = True
        if changed:
            self._positions()

    def _fade(self) -> float:
        """Fade time for this view (0 in the app window when fading is overlay/OBS only)."""
        st = self.style_
        return 0.0 if (self.main and st.fade_overlay_only) else st.fade_after

    def item_at(self, pos: QPointF) -> Optional[_Item]:
        for it in reversed(self._items):
            if it.system:
                continue
            y = it.yd if it.yd is not None else it.y
            if QRectF(it.x + it.pox, y + it.poy, it.w, it.h).contains(pos):
                return it
        return None

    def link_at(self, it: Optional[_Item], pos: QPointF) -> Optional[str]:
        if it is None:
            return None
        y = (it.yd if it.yd is not None else it.y) + it.poy
        pos = QPointF(pos.x() - it.pox, pos.y())
        px, py = self._pads(it)
        if self.style_.layout == "bubbles" and it.head is not None:
            origin = QPointF(it.x + px, y + it.th - 1 + py)
        else:
            origin = QPointF(it.x + px, y + py)
        if it.rh:
            origin += QPointF(0, it.rh + self.REPLY_GAP)
        if it.rtl:
            origin += QPointF(self._sp_w(it), 0)
        return it.doc.documentLayout().anchorAt(pos - origin) or None

    @staticmethod
    def open_link(href: str):
        url = href if href.lower().startswith(("http://", "https://")) else "https://" + href
        QDesktopServices.openUrl(QUrl(url))

    @staticmethod
    def copy(text: str):
        QApplication.clipboard().setText(text)

    def _expired(self, m: dict) -> bool:
        fa = self._fade()
        return fa > 0 and time.time() - m.get("_shown_at", time.time()) > fa + self._exit_d()

    # ── motion (formulas from motion.py) ─────────────────────────────────────
    def _stack_d(self) -> float:
        return self._mo.stack.duration if self._mo.stack else 0.0

    def _exit_d(self) -> float:
        return self._mo.exit.duration if (self._mo.exit and not self._mo.exit.empty()) else 0.0

    def _flags(self, it: _Item) -> Dict[str, float]:
        if it.flags is None:
            it.flags = mo.flags_of(it.msg, bool(it.glow), bool(it.sp))
            it.mkind = mo.kind_of(it.flags)
        return it.flags

    def message_boxes(self) -> list:
        """Messages on screen as characters.Box (viewport coordinates, newest first) – for routine characters."""
        import characters as ch
        sb = self.scroll.verticalScrollBar().value()
        vh = self.scroll.viewport().height()
        out = []
        for it in reversed(self._items):
            if it.system and not it.event:
                continue
            y = (it.yd if it.yd is not None else it.y) + it.poy - sb
            if y + it.h < -40 or y > vh + 40:
                continue
            top = it.th - 1 if (self.style_.layout == "bubbles" and not it.system and it.th) else 0.0   # stand on the box
            out.append(ch.Box(id(it), it.x + it.pox, y + top, it.w, it.h - top, mo.react_kinds(it.msg, self._flags(it))))
        return out

    def _block_rect(self, it: _Item, y: float):
        """(x, y, w, h) of the whole message incl. its profile picture – what motion moves and cuts."""
        x0 = it.x
        if it.ax is not None:
            x0 = min(x0, it.ax)
        x1 = it.x + it.w
        if it.ax is not None:
            x1 = max(x1, it.ax + self._av_size())
        return x0, y, x1 - x0, it.h

    def _leave(self, items, speed: float):
        """Trimmed (speed 1) or deleted (quicker) messages play the exit instead of vanishing."""
        d = self._exit_d() * speed
        if d <= 0.02 or not self.isVisible():
            return
        now = time.time()
        vr = self.scroll.viewport().rect().translated(0, self.scroll.verticalScrollBar().value())
        for it in items:
            y = it.yd if it.yd is not None else it.y
            if it.system or y + it.h < vr.top() - 40 or y > vr.bottom() + 40:
                continue
            it.leave = (now, d)
            it.yd = y
            it.y = y
            self._leaving.append(it)

    def _react(self, it: _Item, kinds: set):
        now = time.time()
        for ph in self._mo.react:
            if kinds & set(ph.on):
                self._reacts.append((ph, now, id(it), ph.target))
        if len(self._reacts) > 40:
            self._reacts = self._reacts[-40:]

    def hit(self, item_id: int):
        """A character stomped on / swiped at this message (a routine step's "hit"): play the "hit" reactions."""
        it = next((i for i in self._items if id(i) == item_id), None)
        if it is not None and any("hit" in ph.on for ph in self._mo.react):
            self._react(it, {"hit"})
            self._kick()

    def _env(self, it: _Item, now: float, idx: int, n: int) -> mm.Env:
        _x, _y, bw, bh = self._block_rect(it, 0.0)
        vp = self.scroll.viewport()
        env = mm.Env(self._flags(it))
        env.update(age=now - it.born, i=float(idx), n=float(n), w=bw, h=bh, W=float(vp.width()),
                   H=float(vp.height()), dir=-1.0 if it.rtl else 1.0, seed=it.seed, ev=999.0)
        return env

    def _pose(self, it: _Item, now: float, idx: int, n: int) -> mo.Pose:
        """Where / how a message is drawn right now: enter + idle + reactions + exit, all from formulas."""
        pose = mo.Pose()
        m = self._mo.for_kind(self._flags(it) and it.mkind)
        env = None
        age = now - it.born
        ent = m.enter
        if it.anim and ent is not None and ent.duration > 0 and age < ent.duration and not ent.empty():
            env = self._env(it, now, idx, n)
            env.update(t=age, p=max(0.0, age / ent.duration), d=ent.duration)
            mo.apply_phase(pose, ent, env, it.rtl)
            if ent.slices:
                pose.slices, pose.slice_env = ent.slices, mm.Env(env)   # own copy: idle / reactions change env
        if m.idle is not None and not m.idle.empty():
            if env is None:
                env = self._env(it, now, idx, n)
            env.update(t=age, p=0.0, d=0.0)
            mo.apply_phase(pose, m.idle, env, it.rtl)
        if self._reacts:
            me = id(it)
            for ph, t0, who, target in self._reacts:
                lt = now - t0
                if lt < 0 or lt >= ph.duration:
                    continue
                if (target == "self" and who != me) or (target == "others" and who == me):
                    continue
                if env is None:
                    env = self._env(it, now, idx, n)
                env.update(t=lt, p=lt / ph.duration, d=ph.duration, ev=min(env["ev"], lt))
                mo.apply_phase(pose, ph, env, it.rtl)
        ex = m.exit
        lt = None
        if it.leave is not None:
            lt, d = now - it.leave[0], it.leave[1]
        else:
            fa = self._fade()
            d = ex.duration if ex else 0.0
            if fa > 0 and age > fa:
                lt = age - fa
        if lt is not None:
            if ex is None or ex.empty() or d <= 0:
                pose.opacity = 0.0
            else:
                if env is None:
                    env = self._env(it, now, idx, n)
                env.update(t=lt, p=min(1.0, lt / d), d=d)
                mo.apply_phase(pose, ex, env, it.rtl)
                if ex.slices:
                    pose.slices, pose.slice_env = ex.slices, mm.Env(env)
                if lt >= d:
                    pose.opacity = 0.0
        return pose

    def _kick(self):
        if not self._frame.isActive():
            self._last_frame = time.time()
            self._frame.start(16)

    def _frame_tick(self):
        now = time.time()
        self._last_frame = now
        active = fast = False
        st_ph = self._mo.stack
        sd = self._stack_d()
        for it in self._items:
            if it.yd is None:
                continue
            if abs(it.y - it.yd) > 0.5 or it.mv is not None:
                if sd <= 0:
                    it.yd, it.mv = it.y, None
                    continue
                if it.mv is None or abs(it.mv[2] - it.y) > 0.5:
                    it.mv = (it.yd, now, it.y)            # start (or restart) a glide toward the new place
                y0, t0, y1 = it.mv
                pp = (now - t0) / sd
                if pp >= 1:
                    it.yd, it.mv = it.y, None
                else:
                    it.yd = y0 + (y1 - y0) * st_ph.ease(mm.Env(p=pp, t=now - t0, d=sd))
                    active = fast = True
            if it.anim and self._mo.enter and now - it.born < self._mo.enter.duration:
                active = fast = True
        fa = self._fade()
        if fa > 0:
            if any(now - it.born > fa for it in self._items):
                active = fast = True
            gone = [it for it in self._items if now - it.born > fa + self._exit_d()]
            if gone:                                     # drop messages that finished leaving
                ids = {id(it.msg) for it in gone}
                self._items = [it for it in self._items if id(it.msg) not in ids]
                self._msgs = [m for m in self._msgs if id(m) not in ids]
                self._positions()
        if self._leaving:
            self._leaving = [it for it in self._leaving if now - it.leave[0] < it.leave[1]]
            active = fast = active or bool(self._leaving)
        if self._reacts:
            self._reacts = [r for r in self._reacts if now - r[1] < r[0].duration]
            if self._reacts:
                active = fast = True
        if (self._mo.idle_live() or self._shape_live) and self._items and self.isVisible():
            active = True                                # idle motion: keep drawing (30 fps is enough)
        self.canvas.update()
        if not active:
            self._frame.stop()
        else:
            want = 16 if fast else 33
            if self._frame.interval() != want:
                self._frame.setInterval(want)

    def _glow_strength(self, it: _Item, now: float) -> float:
        age = now - it.born
        if age < 2.4:
            return 0.62 + 0.38 * abs(math.sin(age * math.pi / 0.8))
        return 0.62

    def _tick(self):
        if not self.isVisible() or not self._items:
            return
        fa = self._fade()
        if (fa > 0 and any(time.time() - it.born > fa for it in self._items)) or self._mo.idle_live() or self._shape_live:
            self._kick()
        vr = self.scroll.viewport().rect().translated(0, self.scroll.verticalScrollBar().value())
        now = time.time()
        glassy = glass.is_glass(self.style_) and getattr(self.style_, "fx_alpha", 0.8) > 0.01
        for it in self._items:
            if it.y + it.h < vr.top() or it.y > vr.bottom():
                continue
            dirty = (bool(it.glow and now - it.born < 2.5 and self.style_.highlight_triggers) or it.fx in FX_ANIMATED
                     or self.style_.theme_fx in THEME_FX_ANIMATED or (it.burst and now - it.burst < 1.7)
                     or bool(it.sp and not it.system)
                     or (glassy and glass.glint_live(now - it.born)))
            for name, url in it.urls.items():
                if url.startswith("pb:"):                      # an animated theme badge: next frame
                    bs = pr.badges(self.style_.theme_fx)
                    if bs:
                        _p, key, size = url.split(":", 2)
                        pm = pr.badge_pixmap(self.style_.theme_fx, bs, key, None, int(size), now, self.style_.border_color)
                        if pm is not None:
                            for d in self._docs(it):
                                d.addResource(QTextDocument.ResourceType.ImageResource, QUrl(name), pm)
                            it.cache = None
                            dirty = True
                    continue
                img = self.images._imgs.get(url)
                if isinstance(img, QMovie):
                    pm = img.currentPixmap()
                    if not pm.isNull():
                        for d in self._docs(it):
                            d.addResource(QTextDocument.ResourceType.ImageResource, QUrl(name), pm)
                        it.cache = None
                        dirty = True
            if it.av and isinstance(self.images._imgs.get(it.av), QMovie):
                dirty = True
            if dirty:
                if it.sp:                                # special users: crows / bubbles reach a bit further
                    yd = it.yd if it.yd is not None else it.y
                    self.canvas.update(int(it.x) - 60, int(min(it.y, yd)) - 60, int(it.w) + 120,
                                       int(it.h + abs(yd - it.y)) + 90)
                else:
                    self.canvas.update(int(it.x) - 60, int(it.y) - 12, int(it.w) + 120, int(it.h) + 24)
