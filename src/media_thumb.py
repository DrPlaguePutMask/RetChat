"""Still pictures of a medium: one moment of a video, GIF or picture – big in the gift window, small in the list.

Videos are opened by Qt's player without a sound output, so nothing is heard.  Small ones are made one at a time and kept
on the disk, so the list is there at once the next time."""

from __future__ import annotations

import hashlib
import os
from collections import deque
from pathlib import Path
from typing import Callable, Dict, Optional

from PyQt6.QtCore import QObject, QRectF, QSize, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QImage, QImageReader, QMovie, QPainter, QPainterPath
from PyQt6.QtWidgets import QWidget

import alpha_video
from media_view import media_kind

SMALL = QSize(288, 162)            # shown at a third to a half of it: sharp on every screen
KEEP = 300                         # small pictures kept on the disk
PATIENCE = 12_000                  # ms for one video
TRIES = 3                          # a PC that is busy just now: it is tried again later


def fingerprint(path: str) -> str:
    """Another one as soon as the file changes; "" when it isn't there."""
    try:
        s = os.stat(path)
    except OSError:
        return ""
    return hashlib.sha256(f"{os.path.abspath(path)}|{s.st_size}|{s.st_mtime_ns}".encode()).hexdigest()[:20]


def tells(img: QImage) -> float:
    """How much there is to see (0 = black or empty … 1)."""
    s = img.scaled(24, 14, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    px = [s.pixelColor(x, y) for x in range(24) for y in range(14)]
    return sum(max(c.redF(), c.greenF(), c.blueF()) * c.alphaF() for c in px) / len(px)


class Grab(QObject):
    """Gets the picture at *at* seconds (or, *at* None: one on which something shows) and calls done(image or None, ms)."""

    def __init__(self, path: str, at: Optional[float], done: Callable[[Optional[QImage], int], None], parent=None,
                 first: Optional[Callable[[QImage], None]] = None):
        """*first(image)*: a picture that came before the right one."""
        super().__init__(parent)
        self._done, self._first, self._best, self._score = done, first, None, -1.0
        self._player = self._sink = self._clear = None
        self._at, self._goals, self._ms = at, [], 0
        kind = media_kind(path) if os.path.isfile(path) else ""
        if kind != "video":
            QTimer.singleShot(0, lambda: self._finish(self._still(path, kind)))
            return
        try:
            from PyQt6.QtMultimedia import QMediaPlayer, QVideoSink
        except ImportError:
            QTimer.singleShot(0, lambda: self._finish(None))
            return
        self._player, self._sink = QMediaPlayer(self), QVideoSink(self)              # no sound output: it is silent
        self._player.setVideoSink(self._sink)
        self._sink.videoFrameChanged.connect(self._frame)
        self._player.errorOccurred.connect(lambda *_: QTimer.singleShot(0, lambda: self._finish(self._best)))
        self._player.setSource(QUrl.fromLocalFile(os.path.abspath(path)))
        if alpha_video.see_through(path):
            try:
                self._clear = alpha_video.SeeThrough(path, self._player, self._shown, self)
            except (ValueError, OSError):                       # a kind RetChat can't take apart: its colours alone
                pass
        self._player.play()
        if self._clear is not None:
            self._clear.play()
        late = QTimer(self)                                     # goes with this object
        late.setSingleShot(True)
        late.timeout.connect(lambda: self._finish(self._best))
        late.start(PATIENCE)

    @staticmethod
    def _still(path: str, kind: str) -> Optional[QImage]:
        if kind == "image":
            r = QImageReader(path)
            r.setAutoTransform(True)
            img = r.read()
        elif kind == "gif":
            mv = QMovie(path)
            mv.jumpToFrame(0)
            img = mv.currentImage()
            for _ in range(min(40, mv.frameCount() // 3)):       # Qt reads a GIF only one picture after the other
                if not mv.jumpToNextFrame():
                    break
                img = mv.currentImage()
        else:
            return None
        return None if img.isNull() else img

    def _frame(self, f):
        if self._player is None or not f.isValid():
            return
        if self._clear is not None:
            self._clear.on_colour(f)
        else:
            self._shown(f.toImage().convertToFormat(QImage.Format.Format_RGB32), f.startTime())

    def _shown(self, img: QImage, us: int):
        if self._player is None or img.isNull():
            return
        if self._best is None:                                  # it is open now: go to the moment
            self._ms = self._player.duration()
            long = self._ms / 1000
            self._goals = [long * x for x in (0.3, 0.5, 0.15, 0.75)] if self._at is None else [self._at]
            if self._first:
                self._first(img)
            self._best = img
            if self._at is None:
                self._score = tells(img) if long < 1 else 0.0
            if long and long < (1 if self._at is None else self._at):                # too short: its first picture will do
                self._goals = []
            return self._go()
        if not self._goals or us / 1e6 < self._goals[0] - 0.05 or us / 1e6 > self._goals[0] + 1.5:
            return
        score = tells(img) if self._at is None else 1.0
        if score > self._score:
            self._best, self._score = img, score
        self._goals = [] if score > 0.12 else self._goals[1:]
        self._go()

    def _go(self):
        if not self._goals:
            QTimer.singleShot(0, lambda: self._finish(self._best))
        else:
            QTimer.singleShot(0, lambda ms=int(self._goals[0] * 1000): self._seek(ms))

    def _seek(self, ms: int):
        if self._clear is not None:
            self._clear.seek(ms)
        elif self._player is not None:
            self._player.setPosition(ms)

    def _finish(self, img: Optional[QImage]):
        done = self._done
        if done is None:
            return
        self.stop()
        done(img, self._ms)

    def stop(self):
        """Stop without an answer (or after it)."""
        self._done = None
        clear, player, self._clear, self._player = self._clear, self._player, None, None
        if clear is not None:
            clear.stop()
        if player is not None:
            player.stop()
        self.deleteLater()


# ── the small ones ────────────────────────────────────────────────────────────
def folder() -> Path:
    base = os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
    return Path(base) / "RetChat" / "Thumbs"


class Thumbs(QObject):
    """Makes and remembers the small pictures.  The length of a video is in the picture's text "ms"."""
    ready = pyqtSignal(str)                                     # the medium's path

    def __init__(self, parent=None):
        super().__init__(parent)
        self._have: Dict[str, Optional[QImage]] = {}            # fingerprint → picture (None: there is none)
        self._queue: deque = deque()
        self._grab: Optional[Grab] = None
        self._now = ""
        self._tries: Dict[str, int] = {}

    def get(self, path: str) -> Optional[QImage]:
        """The picture if there is one yet; else it is made and ready(path) follows."""
        key = fingerprint(path)
        if not key:
            return None
        if key not in self._have:
            img = QImage(str(folder() / f"{key}.png"))
            if not img.isNull():
                self._have[key] = img
            elif key != self._now and all(k != key for k, _ in self._queue):
                self._queue.append((key, path))
                QTimer.singleShot(0, self._next)
        return self._have.get(key)

    def _next(self):
        if self._grab is None and self._queue:
            self._now, path = self._queue.popleft()
            self._grab = Grab(path, None, lambda img, ms, k=self._now, p=path: self._got(k, p, img, ms), self)

    def _got(self, key: str, path: str, img: Optional[QImage], ms: int):
        self._grab, self._now = None, ""
        if img is not None:
            img = img.scaled(SMALL, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            img.setText("ms", str(ms))
            try:
                folder().mkdir(parents=True, exist_ok=True)
                img.save(str(folder() / f"{key}.png"))
                for old in sorted(folder().glob("*.png"), key=lambda f: f.stat().st_mtime, reverse=True)[KEEP:]:
                    old.unlink(missing_ok=True)
            except OSError:
                pass                                            # it is made again next time
        elif media_kind(path) == "video" and self._tries.get(key, 1) < TRIES:
            self._tries[key] = self._tries.get(key, 1) + 1
            self._queue.append((key, path))
            QTimer.singleShot(1500, self._next)
            return
        self._have[key] = img
        self.ready.emit(path)
        QTimer.singleShot(0, self._next)


def checks(p: QPainter, r: QRectF, size: float):
    """The pattern that stands for "see-through"."""
    p.fillRect(r, QColor("#1b2030"))
    y, row = r.top(), 0
    while y < r.bottom():
        x = r.left() + (size if row % 2 else 0)
        while x < r.right():
            p.fillRect(QRectF(x, y, size, size).intersected(r), QColor("#262d42"))
            x += size * 2
        y, row = y + size, row + 1


class Thumb(QWidget):
    """One small picture; it is asked for when it comes into view."""

    def __init__(self, path: str, thumbs: Thumbs, on: bool = True):
        super().__init__()
        self._path, self._thumbs, self._on, self._asked = path, thumbs, on, False
        self._img: Optional[QImage] = None
        self.setFixedSize(100, 57)
        thumbs.ready.connect(self._ready)

    def set_on(self, on: bool):
        self._on = on
        self.update()

    def _ready(self, path: str):
        if path == self._path:
            self._asked = False
            self.update()

    def paintEvent(self, _):
        if self._img is None and not self._asked:
            self._asked = True
            self._img = self._thumbs.get(self._path)
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        clip = QPainterPath()
        clip.addRoundedRect(r, 7, 7)
        p.fillPath(clip, QColor("#0a0d15"))
        p.setClipPath(clip)
        if self._img is not None:
            if not self._on:
                p.setOpacity(0.4)
            s = min(r.width() / self._img.width(), r.height() / self._img.height())
            w, h = self._img.width() * s, self._img.height() * s
            to = QRectF(r.center().x() - w / 2, r.center().y() - h / 2, w, h)
            if self._img.hasAlphaChannel():
                checks(p, to, 7)
            p.drawImage(to, self._img)
            ms = int(self._img.text("ms") or 0)
            if ms >= 1000:
                self._length(p, r, ms // 1000)
        else:
            p.setPen(QColor("#59617a"))
            f = QFont(self.font())
            f.setPixelSize(20)
            p.setFont(f)
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, "🎬" if os.path.isfile(self._path) else "⚠")
        p.setOpacity(1)
        p.setClipping(False)
        p.setPen(QColor("#2a3042"))
        p.drawPath(clip)
        p.end()

    def _length(self, p: QPainter, r: QRectF, secs: int):
        f = QFont(self.font())
        f.setPixelSize(10)
        f.setBold(True)
        p.setFont(f)
        t = f"{secs // 60}:{secs % 60:02d}"
        w = p.fontMetrics().horizontalAdvance(t) + 8
        box = QRectF(r.right() - w - 4, r.bottom() - 18, w, 14)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(10, 13, 21, 215))
        p.drawRoundedRect(box, 4, 4)
        p.setPen(QColor("#ffffff"))
        p.drawText(box, Qt.AlignmentFlag.AlignCenter, t)
        p.setBrush(Qt.BrushStyle.NoBrush)
