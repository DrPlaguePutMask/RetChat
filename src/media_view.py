"""Show an image / GIF / video on top of the whole screen (trigger action "Show media").

A transparent, click-through, always-on-top window covers one monitor while
something is showing and hides again afterwards.  Videos are decoded with
Qt Multimedia and painted frame by frame, so the window can stay transparent
around them (a see-through WebM: alpha_video.py).  Shows over games in borderless / windowed mode (exclusive
full-screen games draw over every window).
"""

from __future__ import annotations

import os
import time
from collections import deque
from typing import Optional

from PyQt6.QtCore import QRectF, Qt, QTimer, QUrl
from PyQt6.QtGui import QGuiApplication, QImage, QMovie, QPainter, QPixmap
from PyQt6.QtWidgets import QWidget

import alpha_video
from media_names import NamePainter

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}
ANIM_EXT = {".gif"}
VIDEO_EXT = {".mp4", ".webm", ".mov", ".mkv", ".avi", ".m4v", ".wmv"}
MEDIA_FILTER = "Media (*.png *.jpg *.jpeg *.bmp *.webp *.gif *.mp4 *.webm *.mov *.mkv *.avi *.m4v *.wmv)"

POSITIONS = {
    "center": "Center", "top": "Top", "bottom": "Bottom",
    "top_left": "Top left", "top_right": "Top right",
    "bottom_left": "Bottom left", "bottom_right": "Bottom right",
    "fill": "Whole screen",
}

CUSTOM = "custom"            # … or the streamer's own place: its middle at (x, y), as parts of the screen (placing.py)

FADE_IN, FADE_OUT = 0.30, 0.45
DEFAULT_STILL = 5.0          # seconds an image / GIF stays when "until it ends" is chosen
MAX_QUEUE = 5


def media_kind(path: str) -> str:
    ext = os.path.splitext(path or "")[1].lower()
    if ext in VIDEO_EXT:
        return "video"
    if ext in ANIM_EXT:
        return "gif"
    if ext in IMAGE_EXT:
        return "image"
    return ""


def gif_length_ms(path: str) -> int:
    """Length of one loop of a GIF in ms (0 if not a GIF / unknown) – the OBS page uses it for "until it ends"."""
    if media_kind(path) != "gif":
        return 0
    try:
        from PIL import Image
        total = 0
        with Image.open(path) as im:
            for i in range(getattr(im, "n_frames", 1)):
                im.seek(i)
                total += max(20, int(im.info.get("duration") or 100))   # browsers treat <20 ms as 100 ms-ish
        return total
    except Exception:
        return 0


def place(rect: QRectF, w: float, h: float, size_pct: int, pos: str, cx: float = 0.5, cy: float = 0.5) -> QRectF:
    """Where a w×h picture goes on *rect*: scaled to size_pct % of the screen, kept in proportion.  *cx*, *cy*: only for CUSTOM."""
    if w <= 0 or h <= 0:
        return QRectF()
    margin = rect.height() * 0.04
    if pos == "fill":
        s = min(rect.width() / w, rect.height() / h)
    else:
        box = max(0.05, min(2.0 if pos == CUSTOM else 1.0, size_pct / 100.0))
        s = min(rect.width() * box / w, rect.height() * box / h)
    dw, dh = w * s, h * s
    x = rect.x() + (rect.width() - dw) / 2
    y = rect.y() + (rect.height() - dh) / 2
    if pos == CUSTOM:
        x, y = rect.x() + rect.width() * cx - dw / 2, rect.y() + rect.height() * cy - dh / 2
    elif pos != "fill":
        if "left" in pos:
            x = rect.x() + margin
        if "right" in pos:
            x = rect.right() - margin - dw
        if pos.startswith("top"):
            y = rect.y() + margin
        if pos.startswith("bottom"):
            y = rect.bottom() - margin - dh
    return QRectF(x, y, dw, dh)


class MediaWindow(QWidget):
    """``show_media(path, seconds, size_pct, pos, volume, screen)``; extra requests wait in a short queue."""

    def __init__(self, on_error=None):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput
                         | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("RetChat media")
        self.on_error = on_error
        self._queue: deque = deque()
        self._cur: Optional[dict] = None
        self._pix: Optional[QPixmap] = None
        self._img: Optional[QImage] = None
        self._movie: Optional[QMovie] = None
        self._player = None
        self._audio = None
        self._sink = None
        self._clear: Optional[alpha_video.SeeThrough] = None       # the other half of a see-through video
        self._names: Optional[NamePainter] = None
        self._frame_at = (0.0, 0.0)          # the video's time of the newest frame, and when it came
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    # ── public ────────────────────────────────────────────────────────────────
    def show_media(self, path: str, seconds: float = 5.0, size_pct: int = 60, pos: str = "center",
                   volume: int = 80, screen: int = 0, tag: str = "", first: bool = False,
                   names: Optional[dict] = None, x: float = 0.5, y: float = 0.5) -> bool:
        """*first*: next after what is showing now, even when the queue is full (a donation's turn).
        *names*: the donor's name and amount to write over it (media_names.build)."""
        kind = media_kind(path)
        if not kind or not os.path.isfile(path):
            self._error(f"Media file not found or not supported: {path}")
            return False
        req = {"path": path, "kind": kind, "secs": float(seconds or 0), "size": int(size_pct),
               "pos": pos if pos in POSITIONS or pos == CUSTOM else "center", "x": x, "y": y, "vol": max(0, min(100, int(volume))),
               "screen": int(screen), "tag": tag, "names": names}
        if self._cur is None:
            self._start(req)
        elif first:
            self._queue.appendleft(req)
        elif len(self._queue) < MAX_QUEUE:
            self._queue.append(req)
        return True

    def move(self, tag: str, size_pct: int, pos: str, x: float, y: float):
        """What plays now was moved or sized in its window: show it there at once."""
        for req in ([self._cur] if self._cur else []) + list(self._queue):
            if req["tag"] == tag:
                req.update(size=int(size_pct), pos=pos, x=x, y=y)
        self.update()

    def drop(self, tags=None) -> int:
        """Forget media still waiting in the queue (all, or only those of the triggers in *tags*)."""
        n = len(self._queue)
        self._queue = deque(r for r in self._queue if tags is not None and r.get("tag") not in tags)
        return n - len(self._queue)

    def stop_all(self):
        self._queue.clear()
        self._finish()

    def busy(self) -> bool:
        return self._cur is not None

    def has(self, tag: str) -> bool:
        """Is this trigger's media showing or waiting?"""
        return bool(self._cur and self._cur.get("tag") == tag) or any(r.get("tag") == tag for r in self._queue)

    # ── playback ──────────────────────────────────────────────────────────────
    def _error(self, text: str):
        if self.on_error:
            self.on_error(text)

    def _start(self, req: dict):
        screens = QGuiApplication.screens()
        scr = screens[req["screen"]] if 0 <= req["screen"] < len(screens) else QGuiApplication.primaryScreen()
        geo = scr.geometry()
        if self.geometry() != geo:
            self.setGeometry(geo)
        self._cur = dict(req, t0=time.time(), end=None, closing=None)
        self._names = NamePainter(req["names"]) if req.get("names") else None
        self._frame_at = (0.0, time.time())
        kind = req["kind"]
        if kind == "image":
            pm = QPixmap(req["path"])
            if pm.isNull():
                self._error(f"Could not open the picture: {req['path']}")
                self._cur = None
                return self._next()
            self._pix = pm
            self._cur["end"] = self._cur["t0"] + (req["secs"] or DEFAULT_STILL)
        elif kind == "gif":
            mv = QMovie(req["path"])
            if not mv.isValid():
                self._error(f"Could not open the GIF: {req['path']}")
                self._cur = None
                return self._next()
            mv.frameChanged.connect(lambda _: self.update())
            if not req["secs"] and mv.frameCount() > 1:   # "until it ends": play it once
                self._gif_frames_left = mv.frameCount()
                mv.frameChanged.connect(self._gif_count)
                mv.finished.connect(self._begin_close)    # GIFs that don't loop end by themselves
            elif not req["secs"]:
                self._cur["end"] = self._cur["t0"] + DEFAULT_STILL
            else:
                self._cur["end"] = self._cur["t0"] + req["secs"]
            self._movie = mv
            mv.start()
        else:
            if not self._start_video(req):
                self._cur = None
                return self._next()
            if req["secs"]:
                self._cur["end"] = self._cur["t0"] + req["secs"]
        if not self.isVisible():
            self.show()
        self.raise_()
        self._timer.start(16)
        self.update()

    def _gif_count(self, _frame: int):
        self._gif_frames_left -= 1
        if self._gif_frames_left <= 0 and self._cur and not self._cur["closing"]:
            self._begin_close()

    def _start_video(self, req: dict) -> bool:
        try:
            from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer, QVideoSink
        except Exception as exc:                        # pragma: no cover – multimedia missing
            self._error(f"Video playback is not available: {exc}")
            return False
        self._img = None
        self._player = QMediaPlayer(self)
        self._audio = QAudioOutput(self)
        self._audio.setVolume(req["vol"] / 100.0)
        self._player.setAudioOutput(self._audio)
        self._sink = QVideoSink(self)
        self._sink.videoFrameChanged.connect(self._on_frame)
        self._player.setVideoSink(self._sink)
        self._player.mediaStatusChanged.connect(self._on_status)
        self._player.errorOccurred.connect(lambda _e, s: (self._error(f"Video error: {s}"), self._begin_close()))
        if alpha_video.see_through(req["path"]):
            try:
                self._clear = alpha_video.SeeThrough(req["path"], self._player, self._show, self)
            except (ValueError, OSError) as exc:             # never as a solid box over the game
                self._error(f"Could not play the see-through video: {exc}")
                self._drop_player()
                return False
        elif req["secs"]:
            self._player.setLoops(QMediaPlayer.Loops.Infinite)   # shorter clips repeat until the time is up
        self._player.setSource(QUrl.fromLocalFile(os.path.abspath(req["path"])))
        self._player.play()
        if self._clear is not None:
            self._clear.play()
        return True

    def _on_frame(self, frame):
        if self._clear is not None:
            return self._clear.on_colour(frame)
        img = frame.toImage()
        if not img.isNull():
            self._show(img, frame.startTime())

    def _show(self, img: QImage, us: int):
        self._img = img
        self._frame_at = (us / 1e6 if us >= 0 else self._player.position() / 1000 if self._player else 0.0, time.time())
        self.update()

    def _on_status(self, status):
        from PyQt6.QtMultimedia import QMediaPlayer
        if status == QMediaPlayer.MediaStatus.EndOfMedia and self._cur:
            if not self._cur["secs"]:
                self._begin_close()
            elif self._clear is not None:
                QTimer.singleShot(0, lambda c=self._clear: c is self._clear and c.again())
        elif status == QMediaPlayer.MediaStatus.InvalidMedia:
            self._error(f"Could not play the video: {self._cur['path'] if self._cur else ''}")
            self._begin_close()

    def _begin_close(self):
        if self._cur and not self._cur["closing"]:
            self._cur["closing"] = time.time()

    def _alpha(self) -> float:
        c = self._cur
        if not c:
            return 0.0
        now = time.time()
        a = min(1.0, (now - c["t0"]) / FADE_IN)
        if c["closing"]:
            a = min(a, max(0.0, 1.0 - (now - c["closing"]) / FADE_OUT))
        return a

    def _tick(self):
        c = self._cur
        if not c:
            self._timer.stop()
            return
        now = time.time()
        if c["end"] and now >= c["end"] - FADE_OUT and not c["closing"]:
            c["closing"] = now
        if c["closing"] and now - c["closing"] >= FADE_OUT:
            self._finish()
            return self._next()
        if self._audio is not None and c["closing"]:              # fade the sound out too
            self._audio.setVolume(c["vol"] / 100.0 * self._alpha())
        img = self._frame()
        if self._names is not None and img is not None and not img.isNull():
            self._names.prepare(self._rect(img), QRectF(self.rect()))
        self.update()

    def _finish(self):
        if self._movie is not None:
            self._movie.stop()
            self._movie.deleteLater()
        self._drop_player()
        self._movie = self._pix = self._img = None
        self._cur = self._names = None

    def _drop_player(self):
        if self._clear is not None:
            self._clear.stop()
        if self._player is not None:
            self._player.stop()
            self._player.deleteLater()
        for o in (self._audio, self._sink):
            if o is not None:
                o.deleteLater()
        self._player = self._audio = self._sink = self._clear = None

    def _next(self):
        if self._queue:
            self._start(self._queue.popleft())
        else:
            self._timer.stop()
            self.hide()

    # ── drawing ───────────────────────────────────────────────────────────────
    def _frame(self):
        if self._pix is not None:
            return self._pix
        if self._movie is not None:
            return self._movie.currentPixmap()
        return self._img

    def _rect(self, img) -> QRectF:
        return place(QRectF(self.rect()), img.width(), img.height(), self._cur["size"], self._cur["pos"],
                     self._cur["x"], self._cur["y"])

    def _time(self) -> float:
        """The moment of the video that shows now (a picture: since it came), for the words over it."""
        now = time.time()
        if self._cur["kind"] == "video" and not self._cur["names"]["auto"]:
            return self._frame_at[0] + min(0.1, now - self._frame_at[1])
        return now - self._cur["t0"]

    def paintEvent(self, _):
        c = self._cur
        img = self._frame()
        if not c or img is None or img.isNull():
            return
        a = self._alpha()
        if a <= 0:
            return
        r = whole = self._rect(img)
        # small "pop": grows from 92 % to 100 % while fading in
        grow = 0.92 + 0.08 * min(1.0, (time.time() - c["t0"]) / FADE_IN)
        if grow < 1.0:
            cx, cy = r.center().x(), r.center().y()
            r = QRectF(cx - r.width() * grow / 2, cy - r.height() * grow / 2, r.width() * grow, r.height() * grow)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.setOpacity(a)
        if isinstance(img, QImage):
            p.drawImage(r, img)
        else:
            p.drawPixmap(r, img, QRectF(img.rect()))
        if self._names is not None:
            self._names.paint(p, whole, QRectF(self.rect()), self._time(), a)
        p.end()
