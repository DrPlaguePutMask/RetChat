"""How the bigger chat games look in the game box of the app and the overlay (games_ui.GamePanel).

``draw(panel, p, st, x0, y, w, acc)`` lays one game out below the box's title line and returns where it ends; with
``p`` None it only measures.  The OBS page draws the same things in obs_play.py."""

from __future__ import annotations

import math
import time
from typing import List, Optional

from PyQt6.QtCore import QPointF, QRect, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap

import game_art
import games_play as GP
from game_text import EMOJI, lab, num, platform_name                                  # noqa: F401 (EMOJI: for the panel)

C = Qt.AlignmentFlag.AlignHCenter
MID = Qt.AlignmentFlag.AlignVCenter
THEME_ACCENT = {"wheel": "raffle", "race": "raffle", "predict": "raffle"}            # the others: the theme's "poll"


def wants_frames(panel, st: dict) -> bool:
    """Something moves right now: draw 30 times a second."""
    k, ph = st.get("kind"), st.get("phase")
    if k == "wheel":
        return ph == "spin"
    if k == "race":
        return ph == "race"
    if k == "boss":
        return time.time() - getattr(panel, "_hit_at", 0) < 1.2
    if k == "war":
        return abs(getattr(panel, "_rope", 0.0) - st.get("pos", 0.0)) > 0.004
    return False


def new_state(panel, old: Optional[dict], st: dict) -> None:
    """Called when the panel gets a new state: note what just happened, for the short animations."""
    if st["kind"] == "boss":
        seen = max((h["i"] for h in (old or {}).get("hits") or []), default=0) if (old or {}).get("kind") == "boss" else \
            max((h["i"] for h in st["hits"]), default=0)
        fresh = [h for h in st["hits"] if h["i"] > seen]
        now = time.time()
        fx = [f for f in getattr(panel, "_fx", []) if now - f[0] < 1.2]
        panel._fx = (fx + [(now, h) for h in fresh])[-8:]
        if fresh:
            panel._hit_at = now
        if (old or {}).get("kind") != "boss":
            panel._hp_shown = float(st["hp"])
    if st["kind"] == "war" and (old or {}).get("kind") != "war":
        panel._rope = 0.0


# ── small parts ──

def _fill(p, r: QRectF, rad: float, color):
    path = QPainterPath()
    path.addRoundedRect(r, rad, rad)
    p.fillPath(path, color)


def _on(color: QColor) -> QColor:
    """Black or white, whichever reads better on *color*."""
    return QColor("#14121c") if 0.3 * color.red() + 0.59 * color.green() + 0.11 * color.blue() > 150 else QColor("#ffffff")


def _center(panel, p, text, px, bold, x0, y, w, color) -> int:
    return panel._wrap(p, text, panel._font(px, bold), x0, y, w, C, color)


def bars(panel, p, rows: List[tuple], x0, y, w, cols: int = 1) -> int:
    """Rows with a bar behind them: (text, right text, part 0…1, colour, winner?)."""
    rtl = panel._rtl()
    f = panel._font(13 if cols == 1 else 12, True)
    fm = QFontMetrics(f)
    bh = max(24, fm.height() + (10 if cols == 1 else 7))
    gap = 6
    cw = (w - gap * (cols - 1)) / cols
    per = math.ceil(len(rows) / cols)
    start = (Qt.AlignmentFlag.AlignRight if rtl else Qt.AlignmentFlag.AlignLeft) | Qt.AlignmentFlag.AlignAbsolute | MID
    end = (Qt.AlignmentFlag.AlignLeft if rtl else Qt.AlignmentFlag.AlignRight) | Qt.AlignmentFlag.AlignAbsolute | MID
    for i, (text, right, part, col, win) in enumerate(rows):
        c, r = divmod(i, per)
        if rtl:
            c = cols - 1 - c
        box = QRectF(x0 + c * (cw + gap), y + r * (bh + 5), cw, bh)
        if p is None:
            continue
        _fill(p, box, 7, panel._soft(16))
        if part > 0:
            fw = max(10.0, cw * min(1.0, part))
            q = QColor(panel._c("win") if win else col)
            q.setAlpha(150)
            _fill(p, QRectF(box.right() - fw if rtl else box.x(), box.y(), fw, bh), 7, q)
        if win:
            path = QPainterPath()
            path.addRoundedRect(box, 7, 7)
            p.setPen(QPen(panel._c("win"), 1.6))
            p.drawPath(path)
        p.setFont(f)
        p.setPen(panel._c("text"))
        inner = box.adjusted(9, 0, -9, 0)
        rw = fm.horizontalAdvance(right) + 8 if right else 0
        room = inner.adjusted(rw if rtl else 0, 0, 0 if rtl else -rw, 0)
        p.drawText(room, start, fm.elidedText(text, Qt.TextElideMode.ElideRight, int(room.width())))
        if right:
            p.drawText(inner, end, right)
    return int(y + per * (bh + 5) - 5)


def _person(panel, p, who: dict, px, x0, y, w, before="", after="") -> int:
    """A name with its site's logo, in the middle."""
    from images import platform_icon
    f = panel._font(px, True)
    fm = QFontMetrics(f)
    ic = max(12, int(px * 1.1))
    text = fm.elidedText(before + who["user"], Qt.TextElideMode.ElideRight, max(40, w - ic - 60)) + after
    tw = fm.horizontalAdvance(text)
    if p is not None:
        x = x0 + (w - tw - ic - 7) / 2
        rtl = panel._rtl()
        pm = platform_icon(who.get("platform", ""), ic)
        p.drawPixmap(int(x + tw + 7 if rtl else x), int(y + (fm.height() - ic) / 2), pm)
        p.setFont(f)
        p.setPen(panel._c("text"))
        p.drawText(QRectF(x if rtl else x + ic + 7, y, tw + 4, fm.height()), MID, text)
    return y + fm.height()


# ── punishment wheel ──

def slice_color(panel, i: int, n: int) -> QColor:
    k = len(panel.look["options"]) if panel.look else 6
    return panel._opt(i + 2 if n % k == 1 and i == n - 1 else i)               # the last one never looks like the first


def _fit(panel, text: str, w: int, n: int) -> tuple:
    """(font, lines): as big as fits into *w*; a long text gets two lines, unless the slices are too thin for that."""
    for px in (14, 13, 12, 11) if n <= 7 else (12, 11, 10):
        f = panel._font(px, True)
        if QFontMetrics(f).horizontalAdvance(text) <= w:
            return f, [text]
    fm = QFontMetrics(f)
    cut = lambda t: fm.elidedText(t, Qt.TextElideMode.ElideRight, w)
    words = text.split()
    if n > 9 or len(words) < 2:
        return f, [cut(text)]
    k = min(range(1, len(words)), key=lambda i: max(fm.horizontalAdvance(" ".join(words[:i])), fm.horizontalAdvance(" ".join(words[i:]))))
    return f, [cut(" ".join(words[:k])), cut(" ".join(words[k:]))]


def wheel_pixmap(panel, slices: List[str], d: int) -> QPixmap:
    key = (tuple(slices), d, tuple(slice_color(panel, i, len(slices)).name() for i in range(len(slices))),
           (panel.look or {}).get("font"), panel.devicePixelRatioF())
    if getattr(panel, "_wheel_key", None) == key:
        return panel._wheel_pm
    dpr = max(1.0, panel.devicePixelRatioF()) * 1.5             # it is turned: a bit more detail keeps the text sharp
    pm = QPixmap(int(d * dpr), int(d * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    n, r = len(slices), d / 2 - 3
    disc = QRectF(-r, -r, 2 * r, 2 * r)
    p.translate(d / 2, d / 2)
    for i, text in enumerate(slices):
        col = slice_color(panel, i, n)
        a = 360 / n
        p.setPen(QPen(QColor(0, 0, 0, 90), 1.2))
        p.setBrush(col)
        p.drawPie(disc, int((90 - (i + 1) * a) * 16), int(a * 16))
        p.save()                                                # the text runs from the middle to the edge
        p.rotate(-90 + (i + 0.5) * a)
        p.setPen(_on(col))
        f, lines = _fit(panel, text, int(r * 0.71), n)
        fm = QFontMetrics(f)
        p.setFont(f)
        for k, t in enumerate(lines):
            p.drawText(QRectF(r * 0.23, (k - len(lines) / 2) * fm.height(), r * 0.71, fm.height()),
                       Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | MID, t)
        p.restore()
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(panel._c("win"), 4))
    p.drawEllipse(QPointF(0, 0), r - 1, r - 1)
    p.end()
    panel._wheel_key, panel._wheel_pm = key, pm
    return pm


def wheel_turn(st: dict, elapsed: float) -> float:
    """Where the wheel is, in turns."""
    if st.get("phase") != "spin":
        return st.get("r1", 0.0)
    k = max(0.0, min(1.0, 1 - (st["spin_left"] - elapsed) / GP.WHEEL_SECS))
    return st["r0"] + (st["r1"] - st["r0"]) * (1 - (1 - k) ** 3.2)


def _wheel(panel, p, st, x0, y, w, acc) -> int:
    ph = st["phase"]
    if ph in ("open", "closing"):
        y = _center(panel, p, lab("wheel_vote"), 15, True, x0, y, w, panel._c("text")) + 6
        n = len(st["slices"])
        rows = [(f"{num(i + 1)}   {t}", num(v) if v else "", v / st["top"] if st["top"] else 0, slice_color(panel, i, n), False)
                for i, (t, v) in enumerate(zip(st["slices"], st["votes"]))]
        y = bars(panel, p, rows, x0, y, w, 2 if n > 6 else 1) + 6
        return _center(panel, p, lab("wheel_vote_how", n=num(st["keep"])), 12, False, x0, y, w, panel._c("muted"))
    d = int(min(w, 230))
    if p is not None:
        pm = wheel_pixmap(panel, st["slices"], d)
        cx, cy = x0 + w / 2, y + 8 + d / 2
        p.save()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.translate(cx, cy)
        p.rotate(360 * wheel_turn(st, panel._elapsed()))
        p.drawPixmap(QPointF(-d / 2, -d / 2), pm)
        p.restore()
        p.setPen(QPen(QColor(0, 0, 0, 120), 1.5))
        p.setBrush(panel._c("win"))
        p.drawEllipse(QPointF(cx, cy), d * 0.075, d * 0.075)
        tip = QPainterPath(QPointF(cx - 11, y))
        tip.lineTo(cx + 11, y)
        tip.lineTo(cx, y + 23)
        tip.closeSubpath()
        p.setBrush(QColor("#ffffff"))
        p.setPen(QPen(QColor(0, 0, 0, 170), 1.8))
        p.drawPath(tip)
    y += d + 16
    who = st.get("who") or lab("chat")
    if ph == "spin":
        y = _center(panel, p, lab("wheel_spins", who=who), 14, True, x0, y, w, panel._c("text"))
    elif ph == "land":
        y = _center(panel, p, st["slices"][st["pick"]], 20, True, x0, y, w, panel._c("win")) + 2
        y = _center(panel, p, lab("wheel_by", who=who), 12, False, x0, y, w, panel._c("muted"))
    else:
        lines = [st["don"]] if st.get("don") else []                # already a sentence, see GamesController
        if st.get("need"):
            rest = st.get("rest", 0) - panel._elapsed()
            lines.append(lab("wheel_rest", s=num(math.ceil(rest))) if rest > 0 else
                         lab("wheel_chat", n=num(st["have"]), need=num(st["need"])))
        for t in lines or [lab("wheel_ready")]:
            y = _center(panel, p, t, 13, True, x0, y, w, panel._c("text")) + 2
    if st.get("waiting"):
        y = _center(panel, p, lab("wheel_waiting", n=num(st["waiting"])), 12, False, x0, y + 2, w, panel._c("muted"))
    return y


# ── boss ──

def hp_color(part: float) -> QColor:
    return QColor("#22c55e" if part > 0.5 else "#f59e0b" if part > 0.22 else "#ef4444")


def _boss(panel, p, st, x0, y, w, acc) -> int:
    done, now = st["phase"] == "done", time.time()
    size = 118 if w >= 240 else 96
    if done:
        y = _center(panel, p, lab("boss_won") if st["beaten"] else lab("boss_lost"), 19, True, x0, y, w,
                    panel._c("win")) + 2
        if st["beaten"] and st["item"]:
            y = _center(panel, p, "→ " + st["item"] if not panel._rtl() else "← " + st["item"], 15, True, x0, y, w,
                        panel._c("text")) + 2
        y += 4
    else:
        y = _center(panel, p, st["name"] or lab("boss"), 16, True, x0, y, w, panel._c("text")) + 4
    img = getattr(panel, "boss_pm", None)
    if p is not None and img is not None and not img.isNull():
        k = max(0.0, 1 - (now - getattr(panel, "_hit_at", 0)) / 0.35)
        p.save()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.translate(x0 + w / 2 + 6 * k * math.sin(now * 70), y + size)
        if done and st["beaten"]:
            p.setOpacity(0.55)
            p.rotate(-14)
        p.scale(1 + 0.05 * k, 1 - 0.07 * k)
        s = min(size / img.width(), size / img.height())
        iw, ih = img.width() * s, img.height() * s
        p.drawPixmap(QRectF(-iw / 2, -ih, iw, ih), img, QRectF(img.rect()))
        p.restore()
        for born, h in getattr(panel, "_fx", []):               # the hits fly off
            a = (now - born) / 1.1
            if a >= 1:
                continue
            f = panel._font(18 if h["gold"] else 14, True)
            p.setFont(f)
            col = QColor(panel._c("win") if h["gold"] else panel._c("text"))
            col.setAlphaF(max(0.0, 1 - a))
            p.setPen(col)
            side = -1 if h["i"] % 2 else 1
            cx = x0 + w / 2 + side * (size * 0.5 + 46)            # every hit has its own line, so names never overlap
            p.drawText(QRectF(cx - 75, y + 10 + 20 * (h["i"] // 2 % 4) - 22 * a, 150, 24), C | MID,
                       f"−{num(h['dmg'])} " + QFontMetrics(f).elidedText(h["user"], Qt.TextElideMode.ElideRight, 80))
    y += size + 8
    part = st["hp"] / st["max"]
    shown = getattr(panel, "_hp_shown", st["hp"])
    if p is not None:
        shown += (st["hp"] - shown) * 0.25                      # the white part follows a little later
        panel._hp_shown = shown
        bar = QRectF(x0, y, w, 20)
        _fill(p, bar, 10, panel._soft(26))
        for v, col in ((shown / st["max"], QColor(255, 255, 255, 170)), (part, hp_color(part))):
            if v > 0:
                fw = max(20.0, w * v)
                _fill(p, QRectF(x0 + w - fw if panel._rtl() else x0, y, fw, 20), 10, col)
        p.setFont(panel._font(12, True))
        text = f"♥ {num(st['hp'])} / {num(st['max'])}"
        p.setPen(QColor(0, 0, 0, 170))
        p.drawText(bar.translated(0, 1), C | MID, text)
        p.setPen(QColor("#ffffff"))
        p.drawText(bar, C | MID, text)
    y += 26
    if done:
        for i, t in enumerate(st["top"]):
            y = _person(panel, p, t, 13, x0, y, w, f"{num(i + 1)}. ", f"  ·  {num(t['n'])}") + 1
        return y
    y = _center(panel, p, lab("boss_how", word=_w(st["word"])), 14, True, x0, y, w, acc) + 2
    foot = [lab("fighters", n=num(st["fighters"]))] + ([lab("boss_don")] if st["pays"] else [])
    return _center(panel, p, "  ·  ".join(foot), 12, False, x0, y, w, panel._c("muted"))


def _w(word: str) -> str:
    return "\u200e" + word + "\u200e"                           # keeps "!hit" whole inside Persian text


# ── site against site ──

def side_name(st: dict, s: dict) -> str:
    return platform_name(s["name"]) if st["by_site"] else s["name"]


WORD_SIDES = ("#38a3ff", "#ff7a2f")               # two words: colours nobody mixes up, in every theme (also in obs_play.py)


def side_color(panel, st: dict, i: int) -> QColor:
    if st["by_site"]:
        return QColor({"twitch": "#9146ff", "kick": "#53fc18", "youtube": "#ff3b3b", "aparat": "#ed145b",
                       "onefa": "#1fa2ff"}.get(st["sides"][i]["name"], "#7c5cff"))
    return QColor(WORD_SIDES[i % 2])


def _war(panel, p, st, x0, y, w, acc) -> int:
    from images import platform_icon
    done, sides = st["phase"] == "done", st["sides"]
    if done:
        text = lab("war_tie") if st["tie"] or st["winner"] is None else lab("war_won", who=side_name(st, sides[st["winner"]]))
        y = _center(panel, p, "🏆 " + text if st["winner"] is not None else text, 18, True, x0, y, w, panel._c("win")) + 6
    pct = [num(f"{s['pct']}%") for s in sides]
    if len(sides) > 2:
        rows = [(side_name(st, s), f"{pct[i]}  ·  {num(s['n'])}", s["part"], side_color(panel, st, i), s["win"])
                for i, s in enumerate(sides)]
        y = bars(panel, p, rows, x0, y, w) + 6
    else:                                                       # a rope: the first side always pulls to the left
        f = panel._font(15, True)
        fm = QFontMetrics(f)
        small = panel._font(12)
        h = fm.height() + 6
        if p is not None:
            half = w / 2 - 6
            for i, s in enumerate(sides):
                box = QRectF(x0 + (w - half if i else 0), y, half, h)
                al = (Qt.AlignmentFlag.AlignRight if i else Qt.AlignmentFlag.AlignLeft) | Qt.AlignmentFlag.AlignAbsolute | MID
                if st["by_site"]:
                    pm = platform_icon(s["name"], 20)
                    p.drawPixmap(int(box.right() - 20 if i else box.x()), int(y + (h - 20) / 2), pm)
                    box = box.adjusted(0 if i else 26, 0, -26 if i else 0, 0)
                p.setFont(f)
                p.setPen(panel._c("text"))
                p.drawText(box, al, fm.elidedText(side_name(st, s), Qt.TextElideMode.ElideRight, int(box.width())))
        y += h
        if p is not None:
            rope = getattr(panel, "_rope", 0.0)
            rope += (st["pos"] - rope) * 0.18
            panel._rope = rope
            cy, cx = y + 24, x0 + w / 2 + rope * (w / 2 - 40)
            p.setPen(QPen(panel._soft(60), 2, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(x0 + w / 2, y + 4), QPointF(x0 + w / 2, y + 44))
            for i in (0, 1):
                col = side_color(panel, st, i)
                p.setPen(QPen(col, 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(cx, cy), QPointF(x0 + 6 if i == 0 else x0 + w - 6, cy))
                k = min(4, 1 + sides[i]["n"] // 3) if sides[i]["n"] else 0
                for j in range(k):                              # the more people, the longer the row
                    bx = x0 + 14 + j * 17 if i == 0 else x0 + w - 14 - j * 17
                    p.save()
                    p.translate(bx, cy + 17)
                    p.scale(-1 if i == 0 else 1, 1)
                    p.rotate(9)
                    game_art.draw_runner(p, 0, 0, 26, col, 0.9 + j)
                    p.restore()
            flag = QPainterPath(QPointF(cx, cy - 20))
            flag.lineTo(cx + 15, cy - 13)
            flag.lineTo(cx, cy - 6)
            flag.closeSubpath()
            p.setPen(QPen(panel._c("text"), 2.4))
            p.drawLine(QPointF(cx, cy - 20), QPointF(cx, cy + 9))
            p.fillPath(flag, panel._c("win"))
        y += 48
        if p is not None:
            p.setFont(small)
            p.setPen(panel._c("muted"))
            for i, s in enumerate(sides):
                t = lab("war_share", p=pct[i], n=num(s["n"])) if st["by_site"] else lab("people", n=num(s["n"]))
                al = (Qt.AlignmentFlag.AlignRight if i else Qt.AlignmentFlag.AlignLeft) | Qt.AlignmentFlag.AlignAbsolute
                p.drawText(QRectF(x0, y, w, 18), al, t)
        y += 20
    if done:
        return y
    y = _center(panel, p, lab("war_how", word=_w(st["word"])) if st["by_site"] else
                lab("war_how_words", a=sides[0]["name"], b=sides[1]["name"]), 14, True, x0, y + 2, w, acc)
    if st["by_site"]:
        y = _center(panel, p, lab("war_fair"), 12, False, x0, y + 2, w, panel._c("muted"))
    return y


# ── race ──

def runner_color(i: int) -> QColor:
    return QColor.fromHsv((i * 137) % 360, 190, 245)


def _race(panel, p, st, x0, y, w, acc) -> int:
    ph = st["phase"]
    if ph in ("open", "closing"):
        y = _center(panel, p, lab("race_how", word=_w(st["word"])), 19, True, x0, y, w, acc) + 4
        y = _center(panel, p, lab("runners", n=num(st["entries"])), 13, True, x0, y, w, panel._c("text")) + 4
        if st.get("prize"):
            y = _center(panel, p, lab("prize", x=st["prize"]), 13, True, x0, y, w, panel._c("win")) + 4
        names = "   ".join(r["user"] for r in st.get("recent") or [])
        if names:
            fm = QFontMetrics(panel._font(12))
            y = _center(panel, p, fm.elidedText(names, Qt.TextElideMode.ElideRight, w), 12, False, x0, y, w, panel._c("muted"))
        return y
    if ph == "done":
        if not st.get("winner"):
            return _center(panel, p, lab("no_one"), 18, True, x0, y, w, panel._c("muted"))
        places = st.get("places") or [st["winner"]]
        y = _center(panel, p, lab("race_won"), 13, True, x0, y, w, panel._c("win")) + 2
        y = _person(panel, p, places[0], 20, x0, y, w, "🥇 ") + 2
        for i, q in enumerate(places[1:]):
            y = _person(panel, p, q, 13, x0, y, w, ("🥈 ", "🥉 ")[i]) + 1
        if st.get("prize"):
            y = _center(panel, p, lab("prize", x=st["prize"]), 13, True, x0, y + 2, w, panel._c("win"))
        return panel._claim(p, st, x0, y + 4, w)
    R = st["runners"]
    n = len(R)
    t = st["t"] + panel._elapsed()
    lanes = n <= 8
    lane = 25 if n <= 5 else 21
    H = n * lane + 6 if lanes else 150
    left, right = x0 + 10, x0 + w - 26
    if p is not None:
        _fill(p, QRectF(x0, y, w, H), 8, panel._soft(16))
        for k in range(int(H // 6) + 1):                        # finish line
            for c in range(2):
                r = QRectF(right + 6 + c * 6, y + k * 6, 6, min(6.0, H - k * 6))
                if r.height() > 0:
                    p.fillRect(r, QColor(255, 255, 255, 230) if (k + c) % 2 else QColor(20, 20, 28, 230))
        pos = [GP.race_pos(t, f, wv, a) for _, _, f, wv, a in R]
        order = sorted(range(n), key=lambda i: (-pos[i], R[i][2]))
        if lanes:
            f = panel._font(12, True)
            p.setFont(f)
            fm = QFontMetrics(f)
            for i in range(n):
                base = y + 3 + (i + 1) * lane - 3
                if i:
                    p.setPen(QPen(panel._soft(26), 1))
                    p.drawLine(QPointF(x0 + 4, base - lane + 3), QPointF(right, base - lane + 3))
                x = left + pos[i] * (right - left)
                game_art.draw_runner(p, x, base, lane - 4, runner_color(i), t * 11 + i if 0 < t and pos[i] < 1 else 0.6)
                name = fm.elidedText(R[i][0], Qt.TextElideMode.ElideRight, int(w * 0.36))
                nw = fm.horizontalAdvance(name)
                p.setPen(panel._c("text"))
                p.drawText(QRectF(x + 11 if x + 15 + nw < right else x - 12 - nw, base - lane + 2, nw + 4, lane), MID, name)
        else:
            top = order[:5]
            size = 13 if n <= 60 else 10 if n <= 200 else 8
            for i in reversed(order):
                x = left + pos[i] * (right - left)
                base = y + 16 + ((i * 0.6180339) % 1.0) * (H - 20)
                if i in top:
                    continue
                game_art.draw_runner(p, x, base, size, runner_color(i), t * 11 + i) if n <= 120 else \
                    p.fillRect(QRectF(x - 2, base - 5, 4, 5), runner_color(i))
            f = panel._font(11, True)
            p.setFont(f)
            fm = QFontMetrics(f)
            for i in reversed(top):
                x = left + pos[i] * (right - left)
                base = y + 22 + ((i * 0.6180339) % 1.0) * (H - 28)
                game_art.draw_runner(p, x, base, 19, runner_color(i), t * 11 + i if 0 < t and pos[i] < 1 else 0.6)
            tags = []                                           # the best runner's name first; a tag never covers another
            for i in top:
                x = left + pos[i] * (right - left)
                base = y + 22 + ((i * 0.6180339) % 1.0) * (H - 28)
                name = fm.elidedText(R[i][0], Qt.TextElideMode.ElideRight, 90)
                nw = fm.horizontalAdvance(name)
                if t < 0.4 or any(abs(b - base) < 15 for b in tags):    # still standing on one line / no room
                    continue
                tags.append(base)
                tag = QRectF(x - 14 - nw if x - 18 - nw > x0 else x + 10, base - 16, nw + 6, 14)
                _fill(p, tag, 4, QColor(0, 0, 0, 150))
                p.setPen(QColor("#ffffff"))
                p.drawText(tag, C | MID, name)
        if t < 0.8:
            p.setFont(panel._font(44, True))
            text = num(math.ceil(-t)) if t < 0 else lab("race_go")
            for d, col in ((2, QColor(0, 0, 0, 190)), (0, panel._c("win"))):
                p.setPen(col)
                p.drawText(QRectF(x0 + d, y + d, w, H), C | MID, text)
    y += H + 6
    if lanes and n <= 3:
        return y - 6
    if p is not None:
        f = panel._font(12, True)
        fm = QFontMetrics(f)
        p.setFont(f)
        p.setPen(panel._c("text"))
        text = "   ".join(f"{num(k + 1)}. \u2068{R[i][0]}\u2069" for k, i in enumerate(order[:3])) if t > 1 else lab("runners", n=num(n))
        p.drawText(QRect(int(x0), int(y), int(w), 18), C | MID, fm.elidedText(text, Qt.TextElideMode.ElideRight, int(w)))
    return y + 18


# ── guess the word ──

def heart(p, x, y, s, color):
    path = QPainterPath(QPointF(x + s / 2, y + s))
    path.cubicTo(x - s * 0.35, y + s * 0.45, x + s * 0.1, y - s * 0.2, x + s / 2, y + s * 0.28)
    path.cubicTo(x + s * 0.9, y - s * 0.2, x + s * 1.35, y + s * 0.45, x + s / 2, y + s)
    p.fillPath(path, color)


def _word(panel, p, st, x0, y, w, acc) -> int:
    done = st["phase"] == "done"
    if st.get("hint"):
        y = _center(panel, p, lab("word_hint", x=st["hint"]), 14, True, x0, y, w, panel._c("text")) + 6
    cells, found = st["cells"], st["found"]
    size = max(17, min(36, int((w + 4) / max(4, len(cells))) - 4)) if len(cells) <= 14 else 24
    per = max(1, int((w + 4) // (size + 4)))
    lines = [list(range(i, min(len(cells), i + per))) for i in range(0, len(cells), per)]
    f = panel._font(int(size * 0.62), True)
    for ln in lines:
        lw = len(ln) * (size + 4) - 4
        for k, i in enumerate(ln):
            if p is None or cells[i] == " ":
                continue
            c = len(ln) - 1 - k if st["rtl"] else k
            box = QRectF(x0 + (w - lw) / 2 + c * (size + 4), y, size, size * 1.15)
            _fill(p, box, 6, panel._soft(30))
            p.setPen(QPen(acc if cells[i] is None else panel._c("win"), 1.6))
            path = QPainterPath()
            path.addRoundedRect(box, 6, 6)
            p.drawPath(path)
            if cells[i] is not None:
                p.setFont(f)
                p.setPen(panel._c("text") if found[i] or st["won"] else QColor("#ff6b6b"))
                p.drawText(box, C | MID, cells[i].upper())
        y += int(size * 1.15) + 5
    y += 3
    n = st["max_lives"]                                         # hearts = wrong letters chat may still make
    if p is not None:
        for i in range(n):
            heart(p, x0 + w / 2 - n * 9 + i * 18 + 2, y, 14, QColor("#ff4d6d") if i < st["lives"] else panel._soft(40))
    y += 20
    if st["wrong"]:
        y = _center(panel, p, lab("word_wrong", x="  ".join(c.upper() for c in st["wrong"])), 12, False, x0, y, w,
                    panel._c("muted")) + 3
    if done:
        text = lab("word_solver", who=st["solver"]) if st.get("solver") else lab("word_won") if st["won"] else lab("word_lost")
        return _center(panel, p, ("🏆 " if st["won"] else "") + text, 17, True, x0, y, w,
                       panel._c("win") if st["won"] else panel._c("text"))
    last = st.get("last")
    if last:
        y = _center(panel, p, lab("word_hit" if last["hit"] else "word_miss", ch=last["ch"].upper()), 13, True, x0, y, w,
                    QColor("#37c871") if last["hit"] else QColor("#ff6b6b")) + 3
    if st["votes"]:
        y = _center(panel, p, "    ".join(f"{ch.upper()} {num(k)}" for ch, k in st["votes"]), 15, True, x0, y, w,
                    panel._c("text")) + 2
    return _center(panel, p, lab("word_how"), 12, False, x0, y, w, panel._c("muted"))


# ── predictions, best players ──

def _predict(panel, p, st, x0, y, w, acc) -> int:
    if st["question"]:
        y = _center(panel, p, st["question"], 16, True, x0, y, w, panel._c("text")) + 6
    rows = [(f"{num(i + 1)}   {o['text']}", lab("pts", n=num(o["pts"])) + f"  ·  {num(o['n'])}", o["pct"] / 100, panel._opt(i),
             o["win"]) for i, o in enumerate(st["options"])]
    y = bars(panel, p, rows, x0, y, w) + 6
    ph = st["phase"]
    if ph == "done":
        if not st["best"]:
            return _center(panel, p, lab("predict_none"), 13, False, x0, y, w, panel._c("muted"))
        for b in st["best"]:
            y = _person(panel, p, b, 14, x0, y, w, "", f"  +{num(b['n'])}") + 1
        return y
    if ph != "open":
        return _center(panel, p, lab("predict_wait"), 14, True, x0, y, w, acc)
    y = _center(panel, p, lab("predict_how", x=f"\u2068{st['options'][0]['text']} 50\u2069"), 13, True, x0, y, w, acc) + 2
    return _center(panel, p, lab("predict_free"), 12, False, x0, y, w, panel._c("muted"))


def _board(panel, p, st, x0, y, w, acc) -> int:
    if not st["rows"]:
        return _center(panel, p, lab("board_empty"), 14, True, x0, y, w, panel._c("muted"))
    best = max(1, st["rows"][0]["pts"])
    rows = [(f"{('🥇', '🥈', '🥉')[i] if i < 3 else num(i + 1) + '.'}  {r['user']}", num(r["pts"]), r["pts"] / best, panel._opt(i), False)
            for i, r in enumerate(st["rows"])]
    return bars(panel, p, rows, x0, y, w)


DRAW = {"wheel": _wheel, "boss": _boss, "war": _war, "race": _race, "word": _word, "predict": _predict, "board": _board}


def status(panel, st: dict) -> Optional[str]:
    """The text of the pill at the top, where it differs from polls and raffles ("" = no pill, None = as usual)."""
    k, ph = st["kind"], st["phase"]
    if k == "board":
        return ""
    if k == "wheel" and ph in ("ready", "spin", "land"):
        return ""
    if k == "race" and ph == "race":
        t = st["secs"] - (st["t"] + panel._elapsed())
        return lab("race_on") if t > 0 else lab("race_end")
    if k == "predict" and ph == "wait":
        return lab("closed")
    return None


def draw(panel, p, st, x0, y, w, acc) -> int:
    return int(DRAW[st["kind"]](panel, p, st, x0, y, w, acc))
