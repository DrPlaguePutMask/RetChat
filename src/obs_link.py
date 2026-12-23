"""The picture behind the chat, for the Liquid Glass themes on the OBS page.

A browser source cannot see the OBS sources below it, so RetChat asks OBS itself (obs-websocket 5, built into OBS 28+)
for small, frequent screenshots of the source that lies under the RetChat browser source, and works out where the
chat sits on it.  The page (obs_glass.py) fetches them from ``/backdrop`` and bends them inside the messages.

* Everything is read-only: no scene, source or setting of OBS is ever changed.
* Port and password come from OBS's own settings file on this PC, are used only for 127.0.0.1 and are never stored,
  logged or sent to the page.
* Screenshots are taken only while a page with a glass theme is open and asking for them (``touch``).
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import os
import time
import uuid
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import aiohttp

# the kinds that show a picture worth bending, best first; overlays (browser, text, colour …) are skipped
VIDEO = ("game_capture", "window_capture", "monitor_capture", "dshow_input", "decklink-input", "ndi_source",
         "ffmpeg_source", "vlc_source", "xcomposite_input", "screen_capture")
OVERLAY = ("browser_source", "text_", "color_source", "slideshow", "wasapi", "audio", "input-overlay")
IDLE = 4.0                                             # seconds without a request from the page → stop taking pictures


class LinkError(Exception):
    """Carries a status code the app turns into a sentence (app.GLASS_STATUS)."""


def obs_settings() -> dict:
    """OBS's own WebSocket settings on this PC ({} when OBS never ran here)."""
    base = os.environ.get("RETCHAT_OBS_DIR") or os.path.join(os.environ.get("APPDATA", ""), "obs-studio")
    try:
        with open(Path(base) / "plugin_config" / "obs-websocket" / "config.json", encoding="utf-8-sig") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _auth(password: str, salt: str, challenge: str) -> str:
    def b64(s):
        return base64.b64encode(hashlib.sha256(s.encode()).digest()).decode()
    return b64(b64(password + salt) + challenge)


# ── geometry (pure, tested without OBS) ───────────────────────────────────────
def _corner(x, y, w, h, align):
    """Top-left corner of a w×h box whose *align* point (OBS bits: 1 left, 2 right, 4 top, 8 bottom) is at x, y."""
    return (x if align & 1 else x - w if align & 2 else x - w / 2,
            y if align & 4 else y - h if align & 8 else y - h / 2)


def place(t: dict) -> Optional[dict]:
    """A scene item's transform → where its source's pixels land: canvas = (left, top) + (source px − crop) · scale."""
    sw, sh = float(t.get("sourceWidth") or 0), float(t.get("sourceHeight") or 0)
    sx, sy = abs(float(t.get("scaleX") or 0)), abs(float(t.get("scaleY") or 0))
    cl, ct = float(t.get("cropLeft") or 0), float(t.get("cropTop") or 0)
    cw, ch = sw - cl - float(t.get("cropRight") or 0), sh - ct - float(t.get("cropBottom") or 0)
    if cw <= 0 or ch <= 0:
        return None
    x, y, al = float(t.get("positionX") or 0), float(t.get("positionY") or 0), int(t.get("alignment", 5))
    kind = t.get("boundsType") or "OBS_BOUNDS_NONE"
    if kind == "OBS_BOUNDS_NONE":
        w, h = cw * sx, ch * sy
        left, top = _corner(x, y, w, h, al)
    else:
        bw, bh = float(t.get("boundsWidth") or 0), float(t.get("boundsHeight") or 0)
        kx, ky = bw / cw, bh / ch
        if kind == "OBS_BOUNDS_STRETCH":
            sx, sy = kx, ky
        else:
            k = {"OBS_BOUNDS_SCALE_INNER": min(kx, ky), "OBS_BOUNDS_SCALE_OUTER": max(kx, ky),
                 "OBS_BOUNDS_SCALE_TO_WIDTH": kx, "OBS_BOUNDS_SCALE_TO_HEIGHT": ky}.get(kind, min(sx, kx, ky))
            sx = sy = k
        w, h = cw * sx, ch * sy
        bl, bt = _corner(x, y, bw, bh, al)
        ba = int(t.get("boundsAlignment") or 0)
        left = bl if ba & 1 else bl + bw - w if ba & 2 else bl + (bw - w) / 2
        top = bt if ba & 4 else bt + bh - h if ba & 8 else bt + (bh - h) / 2
    if sx <= 0 or sy <= 0:
        return None
    return {"l": left, "t": top, "w": w, "h": h, "sx": sx, "sy": sy, "cl": cl, "ct": ct, "sw": sw, "sh": sh}


def inside(outer: dict, p: dict) -> dict:
    """*p* lies in a group / nested scene that itself is placed as *outer* → p in the outer coordinates."""
    return {**p, "l": outer["l"] + (p["l"] - outer["cl"]) * outer["sx"], "t": outer["t"] + (p["t"] - outer["ct"]) * outer["sy"],
            "w": p["w"] * outer["sx"], "h": p["h"] * outer["sy"], "sx": p["sx"] * outer["sx"], "sy": p["sy"] * outer["sy"]}


def mapping(chat: dict, src: dict) -> List[float]:
    """Page pixel (x, y) → 0…1 position on the source picture: u = m[0] + x·m[1], v = m[2] + y·m[3]."""
    return [(src["cl"] + (chat["l"] - chat["cl"] * chat["sx"] - src["l"]) / src["sx"]) / src["sw"],
            chat["sx"] / src["sx"] / src["sw"],
            (src["ct"] + (chat["t"] - chat["ct"] * chat["sy"] - src["t"]) / src["sy"]) / src["sh"],
            chat["sy"] / src["sy"] / src["sh"]]


def covered(chat: dict, src: dict) -> float:
    """How much of the chat lies on top of *src* (0…1)."""
    w = min(chat["l"] + chat["w"], src["l"] + src["w"]) - max(chat["l"], src["l"])
    h = min(chat["t"] + chat["h"], src["t"] + src["h"]) - max(chat["t"], src["t"])
    return max(0.0, w) * max(0.0, h) / max(1.0, chat["w"] * chat["h"])


def choose(below: List[dict], chat: dict, wanted: str = "") -> Optional[dict]:
    """The source to show in the glass: the one the user picked, else the top-most real picture under the chat."""
    if wanted:
        return next((b for b in reversed(below) if b["name"] == wanted), None)
    ok = [b for b in below if covered(chat, b["p"]) >= 0.5]
    for test in (lambda k: k.startswith(VIDEO), lambda k: not k.startswith(OVERLAY)):
        hit = next((b for b in reversed(ok) if test(b["kind"])), None)
        if hit:
            return hit
    return None


# ── the connection ────────────────────────────────────────────────────────────
class ObsLink:
    """Runs on the server's event loop.  ``want(mode)`` turns it on (a glass theme is active) or off."""

    RECIPE = {"clear": (960, 24, 70), "frost": (480, 24, 60)}         # picture width, pictures per second, JPEG quality

    def __init__(self, loop: asyncio.AbstractEventLoop, port: Callable[[], Optional[int]]):
        self.loop, self._port = loop, port
        self.mode: Optional[str] = None
        self.source = ""                                             # "" = find it automatically
        self.on_status: Optional[Callable[[str, str, list], None]] = None     # (code, source name, names to choose from)
        self._last: Tuple = ()
        self.frame: Optional[bytes] = None
        self.map: List[float] = []
        self.seq = 0
        self._asked = 0.0
        self._task: Optional[asyncio.Task] = None
        self._new = asyncio.Event()
        self._ws = None
        self._wait: Dict[str, asyncio.Future] = {}

    # from any thread
    def want(self, mode: Optional[str], source: str = ""):
        def go():
            changed = source != self.source
            self.mode, self.source = mode, source
            if mode and (self._task is None or self._task.done()):
                self._task = self.loop.create_task(self._run())
            elif not mode and self._task:
                self._task.cancel()
                self._task = None
                self._drop()
                self._status("off")
            elif changed:
                self._layout_at = 0.0
        self.loop.call_soon_threadsafe(go)

    def _status(self, code: str, name: str = "", names=()):
        now = (code, name, tuple(names))
        if now != self._last:
            self._last = now
            if self.on_status:
                self.on_status(code, name, list(names))

    def _drop(self):
        if self.frame is not None:
            self.frame, self.map = None, []
            self.seq += 1
            self._wake()

    def _wake(self):
        self._new.set()
        self._new = asyncio.Event()

    async def next_frame(self, seen: int, timeout: float = 8.0):
        """The page's long poll: → (number, JPEG or None, mapping) as soon as there is something newer than *seen*."""
        self._asked = time.monotonic()
        if self.seq == seen:
            try:
                await asyncio.wait_for(self._new.wait(), timeout)
            except asyncio.TimeoutError:
                pass
            self._asked = time.monotonic()
        return self.seq, self.frame, self.map

    async def _run(self):
        while self.mode:
            code = "noobs"
            try:
                await self._session()
            except asyncio.CancelledError:
                raise
            except LinkError as exc:
                code = str(exc)
            except (aiohttp.ClientError, OSError, asyncio.TimeoutError):
                pass
            except Exception as exc:                               # never let the theme take the server down
                print("obs link:", type(exc).__name__)
            self._drop()
            self._status(code)
            await asyncio.sleep(3.0)

    async def _session(self):
        cfg = obs_settings()
        if not cfg:
            raise LinkError("noobs")
        if not cfg.get("server_enabled"):
            raise LinkError("disabled")
        url = f"ws://127.0.0.1:{int(cfg.get('server_port') or 4455)}"
        async with aiohttp.ClientSession() as s:
            async with s.ws_connect(url, max_msg_size=16 * 2 ** 20, timeout=aiohttp.ClientWSTimeout(ws_close=3)) as ws:
                hello = (await asyncio.wait_for(ws.receive_json(), 5)).get("d") or {}
                ident = {"rpcVersion": 1, "eventSubscriptions": 0}
                a = hello.get("authentication")
                if a:
                    ident["authentication"] = _auth(str(cfg.get("server_password") or ""), a["salt"], a["challenge"])
                await ws.send_json({"op": 1, "d": ident})
                m = await asyncio.wait_for(ws.receive(), 5)
                if m.type != aiohttp.WSMsgType.TEXT or json.loads(m.data).get("op") != 2:
                    raise LinkError("auth")
                self._ws, self._wait = ws, {}
                reader = self.loop.create_task(self._read(ws))
                try:
                    await self._pictures(reader)
                finally:
                    reader.cancel()
                    self._ws = None

    async def _read(self, ws):
        async for m in ws:
            if m.type != aiohttp.WSMsgType.TEXT:
                break
            d = json.loads(m.data)
            if d.get("op") == 7:
                f = self._wait.pop(d["d"].get("requestId"), None)
                if f and not f.done():
                    f.set_result(d["d"])
        for f in self._wait.values():
            if not f.done():
                f.set_exception(LinkError("noobs"))

    async def _ask(self, kind: str, **data) -> Optional[dict]:
        """One (read-only) request; None when OBS says no."""
        rid = uuid.uuid4().hex
        f = self._wait[rid] = self.loop.create_future()
        await self._ws.send_json({"op": 6, "d": {"requestType": kind, "requestId": rid, "requestData": data}})
        d = await asyncio.wait_for(f, 5)
        return (d.get("responseData") or {}) if (d.get("requestStatus") or {}).get("result") else None

    async def _flatten(self, scene: str, group: bool = False, depth: int = 0) -> List[dict]:
        """Every visible picture of a scene, bottom first, groups and nested scenes unfolded."""
        r = await self._ask("GetGroupSceneItemList" if group else "GetSceneItemList", sceneName=scene)
        out = []
        for it in sorted((r or {}).get("sceneItems") or [], key=lambda i: i.get("sceneItemIndex", 0)):
            p = place(it.get("sceneItemTransform") or {})
            if not it.get("sceneItemEnabled") or p is None:
                continue
            name = it.get("sourceName") or ""
            if it.get("sourceType") == "OBS_SOURCE_TYPE_SCENE" and depth < 3:
                kids = await self._flatten(name, bool(it.get("isGroup")), depth + 1)
                out += [{**k, "p": inside(p, k["p"])} for k in kids]
            else:
                out.append({"name": name, "kind": it.get("inputKind") or "", "p": p})
        return out

    async def _layout(self):
        """Find the RetChat page in the live scene and the source under it → (source name, mapping)."""
        cur = await self._ask("GetCurrentProgramScene") or {}
        items = await self._flatten(cur.get("currentProgramSceneName") or cur.get("sceneName") or "")
        mine = None
        for n, it in enumerate(items):
            if not it["kind"].startswith("browser_source"):
                continue
            st = ((await self._ask("GetInputSettings", inputName=it["name"])) or {}).get("inputSettings") or {}
            url = str(st.get("url") or "")
            if f":{self._port()}/" in url + "/" and not any(x in url for x in ("rain=only", "donate=only", "viewers=only", "game=only")):
                mine = n
        if mine is None:
            self._status("nochat")
            return None
        chat, below = items[mine]["p"], items[:mine]
        names = [b["name"] for b in reversed(below) if not b["kind"].startswith(("wasapi", "text_"))]
        hit = choose(below, chat, self.source)
        if hit is None:
            self._status("nosource", "", names)
            return None
        self._status("ok", hit["name"], names)
        return hit["name"], mapping(chat, hit["p"])

    _layout_at = 0.0

    async def _pictures(self, reader: asyncio.Task):
        spot, self._layout_at = None, 0.0
        while self.mode and not reader.done():
            t0 = time.monotonic()
            if t0 - self._layout_at > (1.0 if spot else 2.0):         # follow scene switches and moved sources
                spot, self._layout_at = await self._layout(), t0
                if spot is None:
                    self._drop()
            width, fps, quality = self.RECIPE.get(self.mode or "frost", self.RECIPE["frost"])
            if spot is None or t0 - self._asked > IDLE:                # nobody is looking → leave OBS alone
                await asyncio.sleep(0.3)
                continue
            r = await self._ask("GetSourceScreenshot", sourceName=spot[0], imageFormat="jpg", imageWidth=width,
                                imageCompressionQuality=quality)
            if r and r.get("imageData"):
                self.frame, self.map = base64.b64decode(r["imageData"].split(",", 1)[-1]), spot[1]
                self.seq += 1
                self._wake()
            else:
                self._drop()
                await asyncio.sleep(0.5)
            await asyncio.sleep(max(0.005, 1.0 / fps - (time.monotonic() - t0)))
        if reader.done():
            raise LinkError("noobs")
