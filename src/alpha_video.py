"""See-through WebM videos on this PC's screen.

A see-through WebM holds two videos: the colours, and – next to every picture, as a "block addition" – how solid each
point is.  OBS and browsers put them together, Qt's player shows only the colours.  So RetChat copies the second video
out into an ordinary WebM once (no re-encoding, a fraction of a second), plays it silently beside the first and puts
the two together picture by picture."""

from __future__ import annotations

import hashlib
import mmap
import os
import time
from pathlib import Path
from typing import Callable, Iterator, Optional, Tuple

from PyQt6.QtCore import QObject, Qt, QUrl
from PyQt6.QtGui import QImage

KEEP = 12                          # copies kept on the disk; the ones not used for longest go first
WAIT, ROOM = 24, 100_000_000       # pictures that may wait for their other half, and the memory they may take
NEAR = 8_000                       # µs: the two halves of one picture may differ by this much (60 fps = 16 667 apart)

SEGMENT, CLUSTER, INFO, TRACKS, TRACK = 0x18538067, 0x1F43B675, 0x1549A966, 0x1654AE6B, 0xAE


# ── the file ──────────────────────────────────────────────────────────────────
def see_through(path: str) -> bool:
    """A WebM with an alpha channel (its AlphaMode is 1)."""
    if not path.lower().endswith(".webm"):
        return False
    try:
        with open(path, "rb") as f:
            return b"\x53\xc0\x81\x01" in f.read(65536)
    except OSError:
        return False


def _vint(b, p: int, keep: bool = False) -> Tuple[int, int]:
    first = b[p]
    if not first:
        raise ValueError("not a WebM")
    n = 9 - first.bit_length()
    v = int.from_bytes(b[p:p + n], "big")
    if not keep:
        v &= (1 << 7 * n) - 1
        if v == (1 << 7 * n) - 1:
            v = -1                                                   # "size unknown" (live recordings)
    return v, p + n


def _walk(b, p: int, end: int, into=()) -> Iterator[Tuple[int, int, int]]:
    """(id, start, end) of the elements in b[p:end]; those in *into* are entered, not skipped."""
    while p < end:
        i, q = _vint(b, p, True)
        size, q = _vint(b, q)
        if size < 0 and i not in into:
            raise ValueError("not a WebM")
        e = min(end, q + size) if size >= 0 else end
        yield i, q, e
        p = q if i in into else e


def _el(i: int, data: bytes) -> bytes:
    return i.to_bytes((i.bit_length() + 7) // 8, "big") + (len(data) | 1 << 56).to_bytes(8, "big") + data


def _is_key(codec: bytes, frame: bytes) -> bool:
    if codec == b"V_VP8":
        return not frame[0] & 1
    return not frame[0] & 0x0C                                       # VP9: a new picture, and a key frame


def copy_alpha(src: str, dst: str) -> int:
    """Write the see-through half of *src* as an ordinary WebM.  → how many pictures it has.  Raises ValueError."""
    try:
        with open(src, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as b, open(dst, "wb") as out:
            return _copy(b, out)
    except (IndexError, KeyError, OverflowError) as exc:
        raise ValueError("not a WebM") from exc


def _copy(b, out) -> int:
    def num(at):
        return int.from_bytes(b[at[0]:at[1]], "big")

    def parts(at):
        return {i: (p, e) for i, p, e in _walk(b, *at)}

    info, track, codec, count, begun = b"", 0, b"", 0, False
    stamp, blocks = 0, []

    def flush():
        nonlocal blocks, begun
        if not blocks:
            return
        if not begun:
            size = parts(video)
            pic = b"".join(_el(i, b[slice(*size[i])]) for i in (0xB0, 0xBA))
            head = b"".join((_el(0x4286, b"\1"), _el(0x42F7, b"\1"), _el(0x42F2, b"\4"), _el(0x42F3, b"\x08"),
                             _el(0x4282, b"webm"), _el(0x4287, b"\2"), _el(0x4285, b"\2")))
            out.write(_el(0x1A45DFA3, head) + SEGMENT.to_bytes(4, "big") + b"\x01" + b"\xff" * 7)
            out.write(_el(INFO, info) + _el(TRACKS, _el(TRACK, _el(0xD7, b"\1") + _el(0x73C5, b"\1") + _el(0x83, b"\1")
                                                       + _el(0x86, codec) + _el(0xE0, pic))))
            begun = True
        out.write(_el(CLUSTER, _el(0xE7, stamp.to_bytes(8, "big")) + b"".join(blocks)))
        blocks = []

    video = (0, 0)
    for i, p, e in _walk(b, 0, len(b), (SEGMENT, CLUSTER)):
        if i == INFO:
            info = b[p:e]
        elif i == TRACKS:
            for j, q, r in _walk(b, p, e):
                t = parts((q, r)) if j == TRACK else {}
                if 0xE0 in t and num(t[0x83]) == 1 and not track:
                    track, codec, video = num(t[0xD7]), b[slice(*t[0x86])], t[0xE0]
                    if codec not in (b"V_VP8", b"V_VP9"):
                        raise ValueError("a kind of see-through video RetChat doesn't know")
        elif i == CLUSTER:
            flush()
        elif i == 0xE7:                                              # the cluster's time
            stamp = num((p, e))
        elif i == 0xA0:                                              # one picture, with what belongs to it
            g = parts((p, e))
            n, at = _vint(b, g[0xA1][0])
            if n != track or 0x75A1 not in g:
                continue
            for j, q, r in _walk(b, *g[0x75A1]):
                more = parts((q, r)) if j == 0xA6 else {}
                if 0xA5 in more and (0xEE not in more or num(more[0xEE]) == 1):
                    frame = b[slice(*more[0xA5])]
                    if frame:
                        blocks.append(_el(0xA3, b"\x81" + b[at:at + 2] + (b"\x80" if _is_key(codec, frame) else b"\0") + frame))
                        count += 1
    flush()
    if not count:
        raise ValueError("it has no see-through pictures")
    return count


def folder() -> Path:
    base = os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
    return Path(base) / "RetChat" / "SeeThrough"


def alpha_file(path: str) -> str:
    """The see-through half of this video as a file of its own, made the first time.  Raises ValueError / OSError."""
    s = os.stat(path)
    key = hashlib.sha256(f"{os.path.abspath(path)}|{s.st_size}|{s.st_mtime_ns}".encode()).hexdigest()[:20]
    home = folder()
    f = home / f"{key}.webm"
    if f.is_file():
        try:
            os.utime(f)
        except OSError:
            pass
        return str(f)
    home.mkdir(parents=True, exist_ok=True)
    tmp = home / f"{key}.{os.getpid()}.tmp"
    try:
        copy_alpha(path, str(tmp))
        os.replace(tmp, f)
    finally:
        tmp.unlink(missing_ok=True)
    old = sorted(home.glob("*.webm"), key=lambda x: x.stat().st_mtime, reverse=True)[KEEP:]
    for x in old:
        try:
            x.unlink()
        except OSError:                                              # it plays right now
            pass
    return str(f)


# ── playing ───────────────────────────────────────────────────────────────────
def _solid(frame) -> QImage:
    """How solid each point is, as a grey picture: the brightness exactly as it is in the file."""
    from PyQt6.QtMultimedia import QVideoFrame, QVideoFrameFormat
    F = QVideoFrameFormat.PixelFormat
    f = QVideoFrame(frame)
    if f.pixelFormat() in (F.Format_NV12, F.Format_NV21, F.Format_YUV420P, F.Format_YV12, F.Format_Y8) \
            and f.map(QVideoFrame.MapMode.ReadOnly):
        try:
            bits, line = f.bits(0), f.bytesPerLine(0)
            bits.setsize(line * f.height())
            return QImage(bytes(bits), f.width(), f.height(), line, QImage.Format.Format_Grayscale8).copy()
        finally:
            f.unmap()
    return f.toImage().convertToFormat(QImage.Format.Format_Grayscale8)


class SeeThrough(QObject):
    """Plays the see-through half beside *player* and gives the finished pictures to *show(image, µs)*."""

    def __init__(self, path: str, player, show: Callable[[QImage, int], None], parent=None):
        half = alpha_file(path)                                      # may raise: nothing is made then
        super().__init__(parent)
        from PyQt6.QtMultimedia import QMediaPlayer, QVideoSink
        self._main, self._show = player, show
        self._colours, self._solids = {}, {}
        self._joined = time.monotonic()
        self._player, self._sink = QMediaPlayer(self), QVideoSink(self)
        self._sink.videoFrameChanged.connect(self._on_solid)
        self._player.setVideoSink(self._sink)
        self._player.setSource(QUrl.fromLocalFile(half))

    def play(self):
        self._joined = time.monotonic()
        self._player.play()

    def again(self):
        """Both from the beginning (a short video repeats until its time is up)."""
        self.seek(0)

    def seek(self, ms: int):
        self._colours.clear()
        self._solids.clear()
        for p in (self._main, self._player):
            p.setPosition(ms)
            p.play()
        self._joined = time.monotonic()

    def stop(self):
        self._show = None
        self._player.stop()
        self._colours.clear()
        self._solids.clear()
        self.deleteLater()

    def on_colour(self, frame):
        img = frame.toImage()
        if not img.isNull():
            self._colours[frame.startTime()] = img
            self._join()

    def _on_solid(self, frame):
        if self._show is not None and frame.isValid():
            self._solids[frame.startTime()] = _solid(frame)
            self._join()

    def _join(self):
        ready: Optional[Tuple[int, QImage]] = None
        for t in sorted(self._colours):
            near = min(self._solids, key=lambda s: abs(s - t), default=None)
            if near is None or abs(near - t) > NEAR:
                continue
            ready = (t, near)
        now = time.monotonic()
        if ready:
            t, near = ready
            img, solid = self._colours[t].convertToFormat(QImage.Format.Format_ARGB32), self._solids[near]
            if solid.size() != img.size():
                solid = solid.scaled(img.size(), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
            img.setAlphaChannel(solid)
            self._colours = {k: v for k, v in self._colours.items() if k > t}
            self._solids = {k: v for k, v in self._solids.items() if k > near}
            self._joined = now
            self._show(img, t)
        elif self._colours and self._solids and now - self._joined > 0.5:      # one of them fell behind (a busy PC)
            self._joined = now
            self._player.setPosition(self._main.position())
        most = WAIT
        if self._colours:
            most = max(6, min(WAIT, ROOM // max(1, next(iter(self._colours.values())).sizeInBytes())))
        for d in (self._colours, self._solids):
            while len(d) > most:
                del d[min(d)]
