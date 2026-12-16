"""What is on the screen behind the overlay window, for the Liquid Glass themes (Windows only).

The Windows Magnification API can draw a piece of the screen with one window left out of it, so the glass does not
see itself and the overlay stays visible to every recorder.  Adapted from pyglass by neomosh8
(https://github.com/neomosh8/pyglass, ``_magnifier.py``), without numpy:

MIT License, Copyright (c) 2026 neomosh8.  Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal in the Software without restriction,
including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following
conditions: The above copyright notice and this permission notice shall be included in all copies or substantial
portions of the Software.  THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED,
INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN
ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
DEALINGS IN THE SOFTWARE.

The pictures stay in memory for one frame; nothing is saved or sent anywhere.
"""

from __future__ import annotations

import ctypes
import sys
from typing import Optional

from PyQt6.QtCore import QPoint, QTimer
from PyQt6.QtGui import QImage

import glass

FPS_MS = 66                                                     # about 15 pictures per second

if sys.platform == "win32":
    from ctypes import wintypes as wt
    _u, _k = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
    try:
        _m = ctypes.WinDLL("magnification")
    except OSError:
        _m = None
else:
    _m = None

if _m is not None:
    class _Guid(ctypes.Structure):
        _fields_ = [("a", wt.DWORD), ("b", wt.WORD), ("c", wt.WORD), ("d", ctypes.c_ubyte * 8)]

    class _Head(ctypes.Structure):
        _fields_ = [("width", wt.UINT), ("height", wt.UINT), ("format", _Guid), ("stride", wt.UINT), ("offset", wt.UINT),
                    ("size", ctypes.c_size_t)]

    _PROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
    _SCALE = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, ctypes.c_void_p, _Head, ctypes.c_void_p, _Head, wt.RECT, wt.RECT, wt.HRGN)

    class _Class(ctypes.Structure):
        _fields_ = [("style", wt.UINT), ("proc", _PROC), ("ce", ctypes.c_int), ("we", ctypes.c_int), ("inst", wt.HINSTANCE),
                    ("icon", wt.HANDLE), ("cursor", wt.HANDLE), ("brush", wt.HANDLE), ("menu", wt.LPCWSTR), ("name", wt.LPCWSTR)]

    _u.DefWindowProcW.restype, _u.DefWindowProcW.argtypes = ctypes.c_ssize_t, [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    _u.CreateWindowExW.restype = wt.HWND
    _u.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD] + [ctypes.c_int] * 4 + [wt.HWND, wt.HMENU, wt.HINSTANCE, ctypes.c_void_p]
    _u.SetLayeredWindowAttributes.argtypes = [wt.HWND, wt.COLORREF, wt.BYTE, wt.DWORD]
    _u.MoveWindow.argtypes = [wt.HWND] + [ctypes.c_int] * 4 + [wt.BOOL]
    _u.InvalidateRect.argtypes = [wt.HWND, ctypes.c_void_p, wt.BOOL]
    for _f in (_u.UpdateWindow, _u.DestroyWindow):
        _f.argtypes = [wt.HWND]
    _u.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
    _u.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
    _k.GetModuleHandleW.restype, _k.GetModuleHandleW.argtypes = wt.HMODULE, [wt.LPCWSTR]
    _m.MagSetWindowSource.argtypes = [wt.HWND, wt.RECT]
    _m.MagSetWindowFilterList.argtypes = [wt.HWND, wt.DWORD, ctypes.c_int, ctypes.POINTER(wt.HWND)]
    _m.MagSetImageScalingCallback.argtypes = [wt.HWND, _SCALE]
    _proc = _PROC(lambda h, m, w, l: _u.DefWindowProcW(h, m, w, l))
    _registered = False


class ScreenBehind:
    """Grabs screen rectangles with one window left out.  Create and use it on the GUI thread."""

    def __init__(self):
        global _registered
        self._host = self._mag = None
        self._raw = None
        if _m is None or not _m.MagInitialize():
            raise RuntimeError("magnification API not available")
        inst = _k.GetModuleHandleW(None)
        if not _registered:
            c = _Class()
            c.proc, c.inst, c.name = _proc, inst, "RetChatGlassHost"
            _u.RegisterClassW(ctypes.byref(c))
            _registered = True
        # layered + click-through + tool window + no activation: an unseen helper window the magnifier draws into
        self._host = _u.CreateWindowExW(0x80000 | 0x20 | 0x80 | 0x08000000, "RetChatGlassHost", "RetChat glass", 0x80000000,
                                        0, 0, 8, 8, None, None, inst, None)
        if self._host:
            _u.SetLayeredWindowAttributes(self._host, 0, 1, 2)
            self._mag = _u.CreateWindowExW(0, "Magnifier", "RetChat glass", 0x40000000 | 0x10000000, 0, 0, 8, 8, self._host,
                                           None, inst, None)
        self._cb = _SCALE(self._scaled)
        if not self._mag or not _m.MagSetImageScalingCallback(self._mag, self._cb):
            self.close()
            raise RuntimeError("magnifier window failed")
        _u.ShowWindow(self._host, 8)

    def _scaled(self, _hw, src, head, _d, _dh, _un, _cl, _di):
        try:
            if src and head.height and head.stride:
                self._raw = (ctypes.string_at(src, head.stride * head.height), head.width, head.height, head.stride)
        except Exception:
            self._raw = None
        return 1

    def grab(self, x: int, y: int, w: int, h: int, without: int):
        """→ (bytes, width, height, stride) in BGRX, or None.  *without* = the window handle to leave out."""
        if not self._mag or w < 2 or h < 2:
            return None
        self._raw = None
        one = (wt.HWND * 1)(without)
        if not _m.MagSetWindowFilterList(self._mag, 0, 1, one):
            return None
        _u.MoveWindow(self._host, 0, 0, w, h, False)
        _u.MoveWindow(self._mag, 0, 0, w, h, False)
        _m.MagSetWindowSource(self._mag, wt.RECT(x, y, x + w, y + h))
        _u.InvalidateRect(self._mag, None, True)
        _u.UpdateWindow(self._mag)
        return self._raw

    def close(self):
        if self._host:
            _u.DestroyWindow(self._host)
            _m.MagUninitialize()
        self._host = self._mag = None


class OverlayGlass:
    """Feeds the overlay's chat view with the picture behind it while a glass theme is on and the overlay is visible."""

    def __init__(self, window, view):
        self.window, self.view = window, view
        self._cap: Optional[ScreenBehind] = None
        self._broken = False
        self._last = None
        self._timer = QTimer(window)
        self._timer.setInterval(FPS_MS)
        self._timer.timeout.connect(self._tick)

    def refresh(self):
        """Call after every style change."""
        self._last = None
        if glass.is_glass(self.view.style_) and not self._broken:
            self._timer.start()
        else:
            self.stop()

    def stop(self):
        self._timer.stop()
        self.view.set_backdrop(None)
        if self._cap:
            self._cap.close()
            self._cap = None

    def _tick(self):
        v = self.view
        if not self.window.isVisible() or self.window.isMinimized():
            return
        try:
            if self._cap is None:
                self._cap = ScreenBehind()
            hwnd, r = int(self.window.winId()), wt.RECT()
            _u.GetWindowRect(hwnd, ctypes.byref(r))
            k = self.window.devicePixelRatioF() or 1.0
            at = v.mapTo(self.window, QPoint(0, 0))
            raw = self._cap.grab(r.left + round(at.x() * k), r.top + round(at.y() * k), round(v.width() * k),
                                 round(v.height() * k), hwnd)
        except Exception:                                        # no magnifier on this PC → plain glass
            self._broken = True
            self.stop()
            return
        if raw is None:
            v.set_backdrop(None)
            self._last = None
            return
        if self._last is not None and raw[0] == self._last and v.size() == self._size:
            return                                               # nothing moved behind the glass
        self._last, self._size = raw[0], v.size()
        img = QImage(raw[0], raw[1], raw[2], raw[3], QImage.Format.Format_RGB32)
        v.set_backdrop(img)
