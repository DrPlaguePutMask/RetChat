"""Block keyboard / mouse input for a few seconds (trigger actions).

Uses Windows low-level hooks (WH_KEYBOARD_LL / WH_MOUSE_LL) that swallow the
user's real input.  The hooks are only installed while something is blocked
and removed as soon as every block has run out, so normal play is never
slowed down.  Input that RetChat itself sends (trigger key presses) is let
through.

Safety:
* every block ends by itself (at most MAX_SECONDS);
* pressing Esc 5 times quickly ends all blocks at once;
* Ctrl+Alt+Del always works (Windows never passes it to hooks).

Like key presses, Windows doesn't let a normal program block input to a game
that runs as administrator – run RetChat as administrator then.

Two things Windows does that matter here:
* A hook must answer within about 0.3 s, or Windows lets the input through (and the whole PC waits that long).
  Python can be busy elsewhere in RetChat (drawing a theme …), so the hooks run in a small helper process of their
  own (``RemoteBlocker`` / ``helper_main``) that does nothing else.  If it can't start, they run in RetChat itself.
* Games read the mouse with "raw input", which a hook can't stop.  So "Block the mouse" switches the mouse devices
  off (like Device Manager ▸ Disable) when RetChat runs as administrator, and on again when the time is up – the
  keyboard keeps working, and a game can't read a mouse that is off.  Without administrator rights only the hook is
  used (enough outside games).  The mouse always comes back: when the time is up, on Esc 5×, when RetChat or the
  helper ends, and – if the PC itself went down – at the next start (``mice_off.json``); Windows also switches it on
  again after a restart, since the switch is not saved.
"""

from __future__ import annotations

import ctypes
import sys
import threading
import time
from ctypes import wintypes
from typing import Callable, Dict, Optional, Set

from input_sender import parse_key

IS_WINDOWS = sys.platform == "win32"
MAX_SECONDS = 600.0
ESC_TAPS, ESC_WINDOW = 5, 2.0

# generic modifier → the left/right codes a hook actually sees
_SIDES = {0x10: (0x10, 0xA0, 0xA1), 0x11: (0x11, 0xA2, 0xA3), 0x12: (0x12, 0xA4, 0xA5),
          0x5B: (0x5B, 0x5C)}

WM_KEYDOWN, WM_KEYUP, WM_SYSKEYDOWN, WM_SYSKEYUP = 0x0100, 0x0101, 0x0104, 0x0105
WM_MOUSEMOVE = 0x0200
WM_LBUTTONDOWN, WM_LBUTTONUP = 0x0201, 0x0202
WM_RBUTTONDOWN, WM_RBUTTONUP = 0x0204, 0x0205
WM_MBUTTONDOWN, WM_MBUTTONUP = 0x0207, 0x0208
WM_MOUSEWHEEL, WM_XBUTTONDOWN, WM_XBUTTONUP, WM_MOUSEHWHEEL = 0x020A, 0x020B, 0x020C, 0x020E
WM_TIMER, WM_QUIT = 0x0113, 0x0012
LLKHF_INJECTED, LLMHF_INJECTED = 0x10, 0x01

_BTN_DOWN = {WM_LBUTTONDOWN: "left", WM_RBUTTONDOWN: "right", WM_MBUTTONDOWN: "middle"}
_BTN_UP = {WM_LBUTTONUP: "left", WM_RBUTTONUP: "right", WM_MBUTTONUP: "middle"}

if IS_WINDOWS:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    LRESULT = ctypes.c_ssize_t
    HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)

    class KBDLLHOOKSTRUCT(ctypes.Structure):
        _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD), ("flags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

    class MSLLHOOKSTRUCT(ctypes.Structure):
        _fields_ = [("pt", wintypes.POINT), ("mouseData", wintypes.DWORD), ("flags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

    user32.SetWindowsHookExW.argtypes = (ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD)
    user32.SetWindowsHookExW.restype = wintypes.HHOOK
    user32.CallNextHookEx.argtypes = (wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
    user32.CallNextHookEx.restype = LRESULT
    user32.UnhookWindowsHookEx.argtypes = (wintypes.HHOOK,)
    user32.GetMessageW.argtypes = (ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT)
    user32.SetTimer.argtypes = (wintypes.HWND, ctypes.c_size_t, wintypes.UINT, ctypes.c_void_p)
    user32.SetTimer.restype = ctypes.c_size_t
    user32.PostThreadMessageW.argtypes = (wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
    kernel32.GetModuleHandleW.restype = wintypes.HMODULE
    cfgmgr = ctypes.WinDLL("cfgmgr32", use_last_error=True)
    DEVINST = wintypes.DWORD
    cfgmgr.CM_Get_Device_ID_List_SizeW.argtypes = (ctypes.POINTER(wintypes.ULONG), wintypes.LPCWSTR, wintypes.ULONG)
    cfgmgr.CM_Get_Device_ID_ListW.argtypes = (wintypes.LPCWSTR, ctypes.c_wchar_p, wintypes.ULONG, wintypes.ULONG)
    cfgmgr.CM_Locate_DevNodeW.argtypes = (ctypes.POINTER(DEVINST), wintypes.LPCWSTR, wintypes.ULONG)
    cfgmgr.CM_Get_DevNode_Status.argtypes = (ctypes.POINTER(wintypes.ULONG), ctypes.POINTER(wintypes.ULONG), DEVINST,
                                             wintypes.ULONG)
    cfgmgr.CM_Disable_DevNode.argtypes = (DEVINST, wintypes.ULONG)
    cfgmgr.CM_Enable_DevNode.argtypes = (DEVINST, wintypes.ULONG)
    for _f in ("CM_Get_Device_ID_List_SizeW", "CM_Get_Device_ID_ListW", "CM_Locate_DevNodeW", "CM_Get_DevNode_Status",
               "CM_Disable_DevNode", "CM_Enable_DevNode"):
        getattr(cfgmgr, _f).restype = wintypes.ULONG

MOUSE_CLASS = "{4d36e96f-e325-11ce-bfc1-08002be10318}"     # "Mice and other pointing devices"
DN_STARTED, CM_PROB_DISABLED = 0x8, 0x16


def _devnode(dev_id: str):
    d = DEVINST()
    return d if cfgmgr.CM_Locate_DevNodeW(ctypes.byref(d), dev_id, 0) == 0 else None


def mouse_devices() -> list:
    """The mice that work right now (their device ids).  A mouse the user switched off stays alone."""
    if not IS_WINDOWS:
        return []
    n = wintypes.ULONG()
    flags = 0x200 | 0x100                                  # only this class, only devices that are there
    if cfgmgr.CM_Get_Device_ID_List_SizeW(ctypes.byref(n), MOUSE_CLASS, flags) or not n.value:
        return []
    buf = ctypes.create_unicode_buffer(n.value)
    if cfgmgr.CM_Get_Device_ID_ListW(MOUSE_CLASS, buf, n.value, flags):
        return []
    out = []
    for dev_id in buf[:n.value].split("\0"):
        d = _devnode(dev_id) if dev_id else None
        st, prob = wintypes.ULONG(), wintypes.ULONG()
        if d is not None and cfgmgr.CM_Get_DevNode_Status(ctypes.byref(st), ctypes.byref(prob), d, 0) == 0 \
                and st.value & DN_STARTED:
            out.append(dev_id)
    return out


def _mice_file():
    from pathlib import Path
    import os
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "RetChat" / "mice_off.json"


def mice_off() -> list:
    """Switch every working mouse off (administrator only).  → the ones that are off now ([] = not allowed / none)."""
    import json
    ids = mouse_devices()
    f = _mice_file()
    try:                                                   # written first: if the PC goes down, the next start fixes it
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(ids), encoding="utf-8")
    except OSError:
        pass
    done = []
    for dev_id in ids:
        d = _devnode(dev_id)
        if d is not None and cfgmgr.CM_Disable_DevNode(d, 0x4) == 0:      # CM_DISABLE_UI_NOT_OK, not saved over a restart
            done.append(dev_id)
    if not done:
        mice_on(ids)
    return done


def mice_on(ids=None) -> None:
    """Switch the mice RetChat switched off on again (*ids* None: the ones in the file, after a crash)."""
    import json
    f = _mice_file()
    if ids is None:
        try:
            ids = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
    for dev_id in ids or []:
        for _try in range(3):
            d = _devnode(dev_id)
            if d is not None and cfgmgr.CM_Enable_DevNode(d, 0) == 0:
                break
            time.sleep(0.2)
    try:
        f.unlink(missing_ok=True)
    except OSError:
        pass


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def split_keys(text: str):
    """"W, A, S, D" → ["W", "A", "S", "D"] (a lone "," key is not supported here)."""
    return [k.strip() for k in (text or "").split(",") if k.strip()]


class InputBlocker:
    """``block_keys("W", 5)``, ``block_keyboard(10)``, ``block_mouse(3)``, ``unblock_all()``.

    ``on_change(text)`` is called (from the hook thread) when blocking starts or ends.
    """

    def __init__(self, on_change: Optional[Callable[[str], None]] = None, full_mouse: Optional[bool] = None):
        self.on_change = on_change
        # "Block the mouse" by switching the mouse off (games too, the keyboard stays free) – administrator only
        self.full_mouse = (IS_WINDOWS and is_admin()) if full_mouse is None else full_mouse
        self._full = False                         # the mice are switched off now
        self._mice: list = []                      # … these ones
        self._switching = False
        self._on_thread: Optional[threading.Thread] = None   # switching the mice on again
        self._lock = threading.Lock()
        self._keys: Dict[int, float] = {}          # vk → until
        self._buttons: Dict[str, float] = {}       # "left"/"right"/"middle"/"x1"/"x2"/"wheel…" → until
        self._kb_until = 0.0
        self._mouse_until = 0.0
        self._swallowed: Set[int] = set()          # keys whose key-down we ate (eat their key-up too)
        self._swallowed_btn: Set[str] = set()
        self._esc: list = []
        self._thread: Optional[threading.Thread] = None
        self._tid = 0
        self._procs = None                         # keep ctypes callbacks alive

    # ── public ────────────────────────────────────────────────────────────────
    def block_keys(self, keys: str, seconds: float) -> None:
        """Block keys / mouse buttons, comma separated: "W", "W, A, S, D", "Space", "MouseLeft".
        In a combo like "Ctrl+A" only the main key (A) is blocked."""
        specs = [parse_key(k) for k in split_keys(keys)]
        until = time.time() + self._clamp(seconds)
        with self._lock:
            for spec in specs:
                if spec.key_vk:
                    for v in _SIDES.get(spec.key_vk, (spec.key_vk,)):
                        self._keys[v] = max(self._keys.get(v, 0), until)
                if spec.mouse:
                    name = spec.mouse if not spec.mouse.startswith("wheel") else "wheel"
                    self._buttons[name] = max(self._buttons.get(name, 0), until)
        self._ensure()

    def block_keyboard(self, seconds: float) -> None:
        with self._lock:
            self._kb_until = max(self._kb_until, time.time() + self._clamp(seconds))
        self._ensure()

    def block_mouse(self, seconds: float) -> None:
        with self._lock:
            self._mouse_until = max(self._mouse_until, time.time() + self._clamp(seconds))
        if not self.full_mouse:
            self._notify("mouse_hook_only")         # games that read the mouse directly still get it
        self._ensure()

    def unblock_all(self) -> None:
        with self._lock:
            self._keys.clear()
            self._buttons.clear()
            self._kb_until = self._mouse_until = 0.0

    def active(self) -> bool:
        now = time.time()
        with self._lock:
            return (self._kb_until > now or self._mouse_until > now
                    or any(t > now for t in self._keys.values()) or any(t > now for t in self._buttons.values()))

    def describe(self) -> str:
        now = time.time()
        out = []
        with self._lock:
            if self._kb_until > now:
                out.append(f"keyboard {self._kb_until - now:.0f}s")
            if self._mouse_until > now:
                out.append(f"mouse {self._mouse_until - now:.0f}s")
            n = sum(1 for t in list(self._keys.values()) + list(self._buttons.values()) if t > now)
            if n:
                out.append(f"{n} key(s)")
        return ", ".join(out)

    # ── internals ─────────────────────────────────────────────────────────────
    @staticmethod
    def _clamp(seconds: float) -> float:
        return max(0.2, min(MAX_SECONDS, float(seconds or 0)))

    def _ensure(self):
        if not IS_WINDOWS:
            return
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._thread = threading.Thread(target=self._run, daemon=True, name="InputBlocker")
            self._thread.start()

    def _notify(self, text: str):
        if self.on_change:
            try:
                self.on_change(text)
            except Exception:
                pass

    def _esc_tap(self) -> bool:
        """Esc pressed 5 times within 2 s → emergency unblock."""
        now = time.time()
        self._esc = [t for t in self._esc if now - t < ESC_WINDOW] + [now]
        if len(self._esc) >= ESC_TAPS:
            self._esc.clear()
            self.unblock_all()
            return True
        return False

    def _kb_proc(self, code, wparam, lparam):
        if code == 0:
            k = ctypes.cast(lparam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
            if not (k.flags & LLKHF_INJECTED):
                vk = k.vkCode
                down = wparam in (WM_KEYDOWN, WM_SYSKEYDOWN)
                if down and vk == 0x1B and self._esc_tap():
                    self._notify("unblocked")
                elif down:
                    now = time.time()
                    if self._kb_until > now or self._keys.get(vk, 0) > now:
                        self._swallowed.add(vk)
                        return 1
                elif vk in self._swallowed:          # key-up of a key-down we ate
                    self._swallowed.discard(vk)
                    return 1
        return user32.CallNextHookEx(None, code, wparam, lparam)

    def _ms_proc(self, code, wparam, lparam):
        if code == 0:
            m = ctypes.cast(lparam, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
            if not (m.flags & LLMHF_INJECTED):
                now = time.time()
                all_ = self._mouse_until > now
                if wparam == WM_MOUSEMOVE:
                    if all_:
                        return 1
                elif wparam in (WM_MOUSEWHEEL, WM_MOUSEHWHEEL):
                    if all_ or self._buttons.get("wheel", 0) > now:
                        return 1
                else:
                    if wparam in (WM_XBUTTONDOWN, WM_XBUTTONUP):
                        btn = "x1" if (m.mouseData >> 16) & 0xFFFF == 1 else "x2"
                        down = wparam == WM_XBUTTONDOWN
                    elif wparam in _BTN_DOWN:
                        btn, down = _BTN_DOWN[wparam], True
                    elif wparam in _BTN_UP:
                        btn, down = _BTN_UP[wparam], False
                    else:
                        btn, down = "", False
                    if btn:
                        if down and (all_ or self._buttons.get(btn, 0) > now):
                            self._swallowed_btn.add(btn)
                            return 1
                        if not down and btn in self._swallowed_btn:
                            self._swallowed_btn.discard(btn)
                            return 1
        return user32.CallNextHookEx(None, code, wparam, lparam)

    def _run(self):
        self._tid = kernel32.GetCurrentThreadId()
        kb, ms = HOOKPROC(self._kb_proc), HOOKPROC(self._ms_proc)
        self._procs = (kb, ms)
        hmod = kernel32.GetModuleHandleW(None)
        h_kb = user32.SetWindowsHookExW(13, kb, hmod, 0)     # WH_KEYBOARD_LL
        h_ms = user32.SetWindowsHookExW(14, ms, hmod, 0)     # WH_MOUSE_LL
        if not h_kb and not h_ms:
            self._notify("error")
            return
        self._notify("blocking")
        self._full_check()
        user32.SetTimer(None, 0, 100, None)                  # wake up to check for expiry
        msg = wintypes.MSG()
        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_TIMER:
                    self._full_check()
                    if not self.active():
                        break
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            if self._full or self._switching:
                self._mice_back(wait=True)
            if h_kb:
                user32.UnhookWindowsHookEx(h_kb)
            if h_ms:
                user32.UnhookWindowsHookEx(h_ms)
            self._swallowed.clear()
            self._swallowed_btn.clear()
            with self._lock:
                self._thread = None
            self._notify("ended")
            if self.active():                                # a new block arrived while closing
                self._ensure()


    def _full_check(self):
        """Switch the mice off / on with the mouse block.  It takes a moment, so it runs beside the hooks."""
        if self._switching:
            return
        want = self.full_mouse and self._mouse_until > time.time()
        if want and not self._full:
            self._switching = True
            threading.Thread(target=self._mice_away, daemon=True, name="MiceOff").start()
        elif not want and self._full:
            self._mice_back()

    def _mice_away(self):
        try:
            ids = mice_off()
        except Exception:
            ids = []
        self._mice, self._full = ids, bool(ids)
        self._switching = False
        if ids:
            self._notify("blocking_full")
            if not self._mouse_until > time.time():          # it ended (or Esc 5×) while they were switched off
                self._mice_back()
        else:                                                # not allowed (no administrator rights after all)
            self.full_mouse = False
            self._notify("mouse_hook_only")

    def _mice_back(self, wait: bool = False):
        while wait and self._switching:
            time.sleep(0.05)
        ids, self._mice, self._full = self._mice, [], False
        if not ids:
            return
        t = threading.Thread(target=mice_on, args=(ids,), daemon=False, name="MiceOn")
        self._on_thread = t
        t.start()
        if wait:
            t.join(10)
        if self.active():
            self._notify("blocking")


# ══════════════════════════════════════════════════════════════════════════════
# The helper process: the hooks run in a process that does nothing else
# ══════════════════════════════════════════════════════════════════════════════
HELPER_ARG = "--input-blocker"


class RemoteBlocker(InputBlocker):
    """Same as :class:`InputBlocker`, but the hooks run in a helper process (RetChat itself started again with
    ``--input-blocker``).  This object only keeps track of what is blocked until when (for ``describe``)."""

    def __init__(self, on_change: Optional[Callable[[str], None]] = None, command=None):
        super().__init__(on_change)
        self._command = command or helper_command()
        self._conn = None
        self._send_lock = threading.Lock()
        self._local: Optional[InputBlocker] = None       # used when the helper can't run
        self._proc = None
        self._ready = threading.Event()
        threading.Thread(target=self._start, daemon=True, name="InputBlockerLink").start()

    # the same public calls: remember locally, then tell the helper
    def block_keys(self, keys: str, seconds: float) -> None:
        InputBlocker.block_keys(self, keys, seconds)
        self._send(("keys", keys, seconds))

    def block_keyboard(self, seconds: float) -> None:
        InputBlocker.block_keyboard(self, seconds)
        self._send(("keyboard", seconds))

    def block_mouse(self, seconds: float) -> None:
        with self._lock:
            self._mouse_until = max(self._mouse_until, time.time() + self._clamp(seconds))
        self._send(("mouse", seconds))

    def unblock_all(self) -> None:
        InputBlocker.unblock_all(self)
        self._send(("clear",))

    def close(self):
        try:
            if self._conn is not None:
                self._conn.close()
        except OSError:
            pass

    def _ensure(self):                                   # the helper has the hooks
        pass

    def _send(self, cmd: tuple):
        self._ready.wait(15)
        if self._local is None and self._conn is not None:
            try:
                with self._send_lock:
                    self._conn.send(cmd)
                return
            except (OSError, EOFError, ValueError):
                self._fall_back()
        local = self._local or self._fall_back()
        getattr(local, {"keys": "block_keys", "keyboard": "block_keyboard", "mouse": "block_mouse",
                        "clear": "unblock_all"}[cmd[0]])(*cmd[1:])

    def _fall_back(self) -> InputBlocker:
        if self._local is None:
            self._local = InputBlocker(self._from_helper, self.full_mouse)
        return self._local

    def _from_helper(self, state: str):
        if state == "unblocked":                         # Esc 5× in the helper
            InputBlocker.unblock_all(self)
        if state == "mouse_hook_only":
            self.full_mouse = False
        self._notify(state)

    def _start(self):
        try:
            import secrets
            import subprocess
            from multiprocessing.connection import Listener
            key = secrets.token_bytes(24)
            with Listener(("127.0.0.1", 0), authkey=key) as lis:
                host, port = lis.address
                env = dict(__import__("os").environ, RETCHAT_BLOCKER_KEY=key.hex())
                env.pop("PYINSTALLER_RESET_ENVIRONMENT", None)       # the helper uses RetChat's unpacked files
                self._proc = subprocess.Popen(self._command + [str(port)], env=env, stdin=subprocess.DEVNULL,
                                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                              creationflags=0x08000000 if IS_WINDOWS else 0)   # no console window
                lis._listener._socket.settimeout(20)
                self._conn = lis.accept()
            self.full_mouse = bool(self._conn.recv())        # the helper says whether it may use the full block
        except Exception:
            self._conn = None
            self._fall_back()
            self._ready.set()
            return
        self._ready.set()
        try:
            while True:
                self._from_helper(self._conn.recv())
        except (OSError, EOFError):                     # the helper ended: block in RetChat itself from now on
            self._conn = None
            self._fall_back()


def helper_command() -> list:
    """How to start the helper: the exe itself, or this file with Python."""
    import os
    if getattr(sys, "frozen", False):
        return [sys.executable, HELPER_ARG]
    return [sys.executable, os.path.abspath(__file__), HELPER_ARG]


def helper_main(port: int) -> None:
    """The helper process: block what RetChat asks for; end when RetChat ends (its link closes)."""
    import os
    from multiprocessing.connection import Client
    conn = Client(("127.0.0.1", port), authkey=bytes.fromhex(os.environ.pop("RETCHAT_BLOCKER_KEY", "")))
    lock = threading.Lock()

    def tell(state: str):
        try:
            with lock:
                conn.send(state)
        except (OSError, EOFError, ValueError):
            pass
    b = InputBlocker(tell)
    if b.full_mouse:
        mice_on()                                        # mice a crash left switched off (normally there are none)
    conn.send(b.full_mouse)
    calls = {"keys": b.block_keys, "keyboard": b.block_keyboard, "mouse": b.block_mouse, "clear": b.unblock_all}
    try:
        while True:
            cmd = conn.recv()
            if isinstance(cmd, tuple) and cmd and cmd[0] in calls:
                try:
                    calls[cmd[0]](*cmd[1:])
                except Exception:
                    pass
    except (OSError, EOFError):
        pass
    finally:                                             # RetChat is gone: never leave anything blocked
        b.unblock_all()
        t = b._thread
        if t is not None:
            t.join(10)                                   # its last step switches the mice on again
        if b._on_thread is not None:
            b._on_thread.join(10)                        # …and wait until they are on
        if b._full or b._mice:
            mice_on(b._mice)


def make_blocker(on_change: Optional[Callable[[str], None]] = None) -> InputBlocker:
    """The blocker RetChat uses: in the helper process on Windows, else (or if it can't start) in RetChat itself."""
    if IS_WINDOWS and not __import__("os").environ.get("RETCHAT_BLOCKER_INLINE"):
        return RemoteBlocker(on_change)
    return InputBlocker(on_change)


if __name__ == "__main__" and HELPER_ARG in sys.argv:
    helper_main(int(sys.argv[sys.argv.index(HELPER_ARG) + 1]))
