"""Local web page for OBS (Browser Source): live chat + trigger progress bars.

Runs inside the ChatHub asyncio loop, listens on 127.0.0.1 only.

    http://127.0.0.1:8787/              chat + progress bars
    http://127.0.0.1:8787/?bars=0       chat only
    http://127.0.0.1:8787/?chat=0       progress bars only
    extra options: &fade=30 (hide messages after 30 s)  &max=50
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import time
from collections import OrderedDict, deque
from pathlib import Path
from typing import Dict, Optional, Set

import aiohttp
from aiohttp import web

import fonts
from connectors import UA, make_tcp_connector
from obs_link import ObsLink

CACHE_DIR = Path.home() / ".ret_chat_cache" / "img2"     # shared with the app's image cache


def _sniff(data: bytes) -> str:
    if data[:3] == b"GIF":
        return "image/gif"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[:2] == b"\xff\xd8":
        return "image/jpeg"
    if data.lstrip()[:4] in (b"<svg", b"<?xm"):
        return "image/svg+xml"
    return "application/octet-stream"


class ObsServer:
    def __init__(self, loop: asyncio.AbstractEventLoop, logo_dir: Path, icons: Dict[str, bytes]):
        self.loop = loop
        self.logo_dir = Path(logo_dir)
        self.icons = icons
        self.port: Optional[int] = None
        self.error = ""
        self._runner: Optional[web.AppRunner] = None
        self._clients: Set[asyncio.Queue] = set()
        self._recent: deque = deque(maxlen=150)
        self._config: dict = {}
        self._pin, self._pin_at = {}, 0.0              # the pinned message, and when it was sent
        self._progress: list = []
        self._viewers: dict = {}                 # last viewer counts (sent to pages that open later)
        self._chatgame: dict = {}                # the running chat game, see obs_games.py
        self._chatgame_at = 0.0
        self.game_art: Dict[str, bytes] = {}     # pictures a game shows (PNG), e.g. the boss
        self._sessions: Dict[str, aiohttp.ClientSession] = {}
        self.lan = False
        # image URLs that appeared in chat → proxy route. /img only fetches these, so the
        # page can't be abused as an open web proxy by other devices on the network.
        self._allowed: "OrderedDict[str, str]" = OrderedDict()
        self.link = ObsLink(loop, lambda: self.port)   # the picture behind the chat, for the glass themes
        self._media: Dict[str, str] = {}      # token → media file chosen in a trigger (only these are served)

    # ── lifecycle (call from any thread) ──────────────────────────────────────
    def start(self, port: int, on_done=None, lan: bool = False):
        """Listen on 127.0.0.1, or on every network interface when *lan* is True
        (so OBS on another computer in the same network can open the page)."""
        async def _go():
            await self._stop()
            ok, msg = True, ""
            try:
                app = web.Application()
                app.router.add_get("/", self._page)
                app.router.add_get("/events", self._events)
                app.router.add_get("/backdrop", self._backdrop)
                app.router.add_get("/img", self._img)
                app.router.add_get("/logo/{name}", self._logo)
                app.router.add_get("/icon/{name}", self._icon)
                app.router.add_get("/font/{key}", self._font)
                app.router.add_get("/media/{name}", self._media_file)
                app.router.add_get("/names.ttf", self._names_font)
                app.router.add_get("/names-{lettering}.ttf", self._names_font)
                app.router.add_get("/packs/{pid}/{name}", self._pack_file)
                app.router.add_get("/gameart/{name}", self._game_art)
                self._runner = web.AppRunner(app, access_log=None)
                await self._runner.setup()
                await web.TCPSite(self._runner, "0.0.0.0" if lan else "127.0.0.1", port).start()
                self.port = port
                self.lan = lan
                # find installed font files in the background, then resend the config with the font
                asyncio.get_running_loop().run_in_executor(None, self._fonts_then_config)
            except OSError as exc:
                ok, msg = False, f"Port {port} is in use or blocked ({exc.strerror or exc})"
                self.port = None
                if self._runner:
                    await self._runner.cleanup()
                    self._runner = None
            self.error = msg
            if on_done:
                on_done(ok, msg)
        asyncio.run_coroutine_threadsafe(_go(), self.loop)

    def stop(self):
        asyncio.run_coroutine_threadsafe(self._stop(), self.loop)

    async def _stop(self):
        for q in list(self._clients):
            q.put_nowait(None)
        if self._runner:
            await self._runner.cleanup()
            self._runner = None
        for s in self._sessions.values():
            await s.close()
        self._sessions.clear()
        self.port = None

    # ── publishing (call from any thread) ────────────────────────────────────
    def publish(self, event: str, data):
        if event == "config":                         # attach the chosen font's files (index lookup is quick)
            data = self._with_font(dict(data))

        def _go():
            if event == "config":
                self._config = data
            elif event == "progress":
                self._progress = data
            elif event == "viewers":
                self._viewers = data
            elif event == "chatgame":
                self._chatgame = data if data.get("kind") else {}
                self._chatgame_at = time.time()
            elif event == "msg":
                data["_t"] = time.time()             # so replays know how old the message is
                self._recent.append(data)
            elif event == "pin":
                self._pin, self._pin_at = data, time.time()
            if event == "msg" or event == "pin" and data:
                m = data if event == "msg" else data["msg"]
                route = m.get("proxy") or ""
                urls = [b.get("url") for b in m.get("badges") or []]
                urls += [p.get("url") for p in m.get("parts") or [] if p.get("type") == "emote"]
                urls.append(m.get("avatar"))
                for u in urls:
                    if u:
                        self._allowed[u] = route
                        self._allowed.move_to_end(u)
                while len(self._allowed) > 5000:
                    self._allowed.popitem(last=False)
            if event == "avatar":
                if data.get("avatar"):
                    self._allowed[data["avatar"]] = data.get("proxy") or ""
                for m in self._recent:                  # replays get the picture too
                    if m.get("user_key") == data.get("user_key") and not m.get("avatar"):
                        m["avatar"] = data.get("avatar")
            elif event == "cards":                      # what donation cards say was changed
                new = {c["id"]: c["event"] for c in data}
                for m in self._recent:
                    if m.get("id") in new:
                        m["event"] = new[m["id"]]
            elif event == "clear":
                self._recent.clear()
            elif event == "delete":                     # moderator deleted these messages
                gone = set(data.get("ids") or [])
                keep = [m for m in self._recent if m.get("id") not in gone]
                self._recent.clear()
                self._recent.extend(keep)
            line = f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"
            for q in list(self._clients):
                if q.qsize() < 500:
                    q.put_nowait(line)
        self.loop.call_soon_threadsafe(_go)

    # ── handlers ──────────────────────────────────────────────────────────────
    async def _page(self, request):
        return web.Response(text=PAGE, content_type="text/html", charset="utf-8",
                            headers={"Cache-Control": "no-store"})

    async def _events(self, request):
        resp = web.StreamResponse(headers={"Content-Type": "text/event-stream",
                                           "Cache-Control": "no-cache", "Connection": "keep-alive"})
        await resp.prepare(request)
        q: asyncio.Queue = asyncio.Queue()
        self._clients.add(q)
        try:
            def ev(name, data):
                return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n".encode()
            await resp.write(ev("config", self._config))
            await resp.write(ev("progress", self._progress))
            if self._viewers:
                await resp.write(ev("viewers", self._viewers))
            if self._chatgame:
                await resp.write(ev("chatgame", {**self._chatgame, "age": time.time() - self._chatgame_at}))
            if self._pin:
                left = self._pin.get("left")
                left = None if left is None else left - (time.time() - self._pin_at)
                if left is None or left > 0.5:
                    await resp.write(ev("pin", {**self._pin, "left": left}))
            for m in list(self._recent):
                await resp.write(ev("msg", {**m, "old": True, "age": time.time() - m.get("_t", time.time())}))
            while True:
                try:
                    line = await asyncio.wait_for(q.get(), 20)
                except asyncio.TimeoutError:
                    line = ": ping\n\n"
                if line is None:
                    break
                await resp.write(line.encode())
        except (ConnectionResetError, asyncio.CancelledError, RuntimeError):
            pass
        finally:
            self._clients.discard(q)
        return resp

    async def _img(self, request):
        url = request.query.get("u", "")
        if not url.startswith(("http://", "https://")):
            raise web.HTTPBadRequest()
        if url not in self._allowed:
            raise web.HTTPForbidden()           # only images that were shown in chat
        route = self._allowed[url] or None      # the channel's own route, not the client's
        path = CACHE_DIR / hashlib.sha1(url.encode("utf-8")).hexdigest()
        data = None
        if path.exists():
            data = path.read_bytes()
        else:
            sess = self._sessions.get(route or "")
            if sess is None or sess.closed:
                sess = aiohttp.ClientSession(connector=make_tcp_connector(route),
                                             headers={"User-Agent": UA},
                                             timeout=aiohttp.ClientTimeout(total=20))
                self._sessions[route or ""] = sess
            try:
                async with sess.get(url) as r:
                    if r.status != 200:
                        raise web.HTTPNotFound()
                    data = await r.read()
                CACHE_DIR.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            except web.HTTPException:
                raise
            except Exception:
                raise web.HTTPBadGateway()
        return web.Response(body=data, content_type=_sniff(data),
                            headers={"Cache-Control": "max-age=86400"})

    PACK_TYPES = {".svg": "image/svg+xml", ".png": "image/png", ".gif": "image/gif", ".webp": "image/webp"}

    async def _pack_file(self, request):
        """A picture of a loaded pack – only names the pack itself lists (no folders, no other files)."""
        import packs
        pack = packs.get(request.match_info["pid"])
        name = request.match_info["name"]
        if not pack or name not in pack.get("files", ()):
            raise web.HTTPNotFound()
        p = Path(pack["folder"]) / name
        if not p.is_file():
            raise web.HTTPNotFound()
        return web.Response(body=p.read_bytes(), content_type=self.PACK_TYPES.get(p.suffix.lower(), "application/octet-stream"),
                            headers={"Cache-Control": "max-age=600", "X-Content-Type-Options": "nosniff",
                                     "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; img-src data:"})

    async def _game_art(self, request):
        data = self.game_art.get(request.match_info["name"])
        if data is None:
            raise web.HTTPNotFound()
        return web.Response(body=data, content_type="image/png", headers={"Cache-Control": "max-age=600"})

    async def _logo(self, request):
        name = Path(request.match_info["name"]).name
        p = self.logo_dir / name
        if not p.exists():
            raise web.HTTPNotFound()
        return web.Response(body=p.read_bytes(), content_type="image/gif" if p.suffix.lower() == ".gif" else "image/png",
                            headers={"Cache-Control": "max-age=86400"})

    def _fonts_then_config(self):
        fonts.build_index()
        if self._config:
            self.publish("config", self._config)

    def _with_font(self, cfg: dict) -> dict:
        """Attach the chosen font's files so the page can load them with @font-face."""
        if not hasattr(self, "_font_files"):
            self._font_files = {}
        files = []
        for path, weight, style in fonts.resolve(cfg.get("font_family", "")):
            key = hashlib.sha1(path.encode("utf-8")).hexdigest()[:16]
            self._font_files[key] = path
            files.append({"url": f"/font/{key}", "weight": weight, "style": style})
        cfg["font_files"] = files
        return cfg

    async def _font(self, request):
        path = getattr(self, "_font_files", {}).get(request.match_info["key"])
        if not path or not Path(path).exists():
            raise web.HTTPNotFound()
        ext = Path(path).suffix.lower()
        return web.Response(body=Path(path).read_bytes(), content_type=fonts.MIME.get(ext, "font/ttf"),
                            headers={"Cache-Control": "max-age=86400", "Access-Control-Allow-Origin": "*"})

    def media_url(self, path: str) -> str:
        """Make a trigger's media file available to the OBS page; returns its URL."""
        import hashlib
        p = Path(path)
        token = hashlib.sha1(str(p.resolve()).lower().encode("utf-8")).hexdigest()[:16]
        self._media[token] = str(p)
        return f"/media/{token}{p.suffix.lower()}"

    async def _backdrop(self, request):
        """The newest picture of the OBS source under the chat (long poll) – only for pages on this PC."""
        if request.remote not in ("127.0.0.1", "::1") or request.host.split(":")[0] not in ("127.0.0.1", "localhost"):
            raise web.HTTPForbidden()
        try:
            seen = int(request.query.get("n", "0"))
        except ValueError:
            seen = 0
        seq, jpg, where = await self.link.next_frame(seen)
        head = {"X-Seq": str(seq), "Cache-Control": "no-store"}
        if jpg is None:
            return web.Response(status=204, headers={**head, "X-None": "1"})
        if seq == seen:
            return web.Response(status=204, headers=head)
        return web.Response(body=jpg, content_type="image/jpeg", headers={**head, "X-Map": json.dumps(where)})

    async def _names_font(self, request):
        """The bold font for the donor's name over a video, or another of RetChat's own letterings."""
        from media_names import LETTERINGS, font_file
        lettering = request.match_info.get("lettering", "")
        if lettering and lettering not in LETTERINGS:
            raise web.HTTPNotFound()
        return web.Response(body=font_file(lettering).read_bytes(), content_type="font/ttf", headers={"Cache-Control": "max-age=86400"})

    async def _media_file(self, request):
        path = self._media.get(Path(request.match_info["name"]).stem)
        if not path or not Path(path).is_file():
            raise web.HTTPNotFound()
        # FileResponse supports range requests, which browsers need to play videos
        return web.FileResponse(path, headers={"Cache-Control": "no-cache"})

    async def _icon(self, request):
        name = Path(request.match_info["name"]).stem
        data = self.icons.get(name)
        if not data:
            raise web.HTTPNotFound()
        return web.Response(body=data, content_type="image/png",
                            headers={"Cache-Control": "max-age=86400"})


PAGE = r"""<!doctype html>
<html><head><meta charset="utf-8"><title>RetChat overlay</title>
<style>
:root{--font:'Segoe UI',sans-serif;--size:16px;--text:#e6e8ef;--user:#7cc4ff;--muted:#a0a4b8;
      --bg:rgba(0,0,0,0);--barh:22px;--barfont:12px;--gap:4px}
html,body{margin:0;padding:0;background:transparent;overflow:hidden;font-family:var(--font);
          font-size:var(--size);color:var(--text)}
#wrap{position:fixed;inset:0;display:flex;flex-direction:column;padding:8px;box-sizing:border-box}
#bars{display:flex;flex-direction:column;gap:var(--bargap,8px);margin-bottom:8px}
.bar{position:relative;height:calc(var(--barh) * var(--bs,1));border-radius:calc(var(--barh) * var(--bs,1) / 2);background:rgba(20,22,32,.78);
     border:1px solid color-mix(in srgb,var(--c) 45%,transparent);overflow:visible}
.fill{position:absolute;left:0;top:0;bottom:0;border-radius:inherit;width:0;
      background:linear-gradient(90deg,color-mix(in srgb,var(--c) 75%,#000),color-mix(in srgb,var(--c) 70%,#fff));
      transition:width .45s cubic-bezier(.2,.8,.2,1)}
.fill::after{content:"";position:absolute;left:3px;right:3px;top:1px;height:45%;border-radius:inherit;
             background:rgba(255,255,255,.14)}
.label{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font-weight:700;
       font-size:calc(var(--barfont) * min(var(--bs,1), 2));color:#fff;text-shadow:0 1px 2px rgba(0,0,0,.7);white-space:nowrap}
.bar.glow{animation:glow .7s ease-in-out 3}
.bar.glow .fill{width:100%!important;transition:width .25s}
@keyframes glow{0%,100%{box-shadow:0 0 4px var(--c)}50%{box-shadow:0 0 18px 6px var(--c),0 0 36px 10px var(--c)}}
.trk{position:absolute;inset:0;border-radius:inherit}
/* "Bars follow the chat theme" (bar_look.py): the theme's track, fill palette, texture, shape, segments and glow */
body.bth .bar{background:none;border:none;border-radius:0;--bh:calc(var(--barh) * var(--bs,1));
  filter:drop-shadow(0 0 calc(var(--bglow) * 7px) color-mix(in srgb,var(--bglowc) calc(var(--bglow) * 55%),transparent))}
body.bth .bar::before{content:"";position:absolute;inset:0;background:var(--bbd);clip-path:var(--bclip,none);border-radius:var(--brad)}
body.bth .trk{inset:var(--bbw);overflow:hidden;background:var(--bt);clip-path:var(--bclip,none);border-radius:var(--brad)}
body.bth .trk::before{content:"";position:absolute;inset:0;background:var(--btex);opacity:calc(var(--btexo) * .45)}
body.bth.bseg .trk{background:repeating-linear-gradient(90deg,transparent 0 calc(var(--segw) - .5px),rgba(0,0,0,.27) calc(var(--segw) - .5px) calc(var(--segw) + .5px))
  0 100%/100% 65% no-repeat,var(--bt)}       /* faint ticks (a health bar), not separate blocks */
body.bth .fill{border-radius:0;
  background:linear-gradient(180deg,rgba(255,255,255,var(--bgloss)) 0 45%,transparent 45%),
  linear-gradient(90deg,color-mix(in srgb,var(--f1) 85%,#000),var(--f2))}
body.bth .fill::after{inset:0;left:0;right:0;top:0;height:auto;border-radius:0;background:var(--ftex,var(--btex));opacity:var(--btexo)}
body.bth.bseg .fill{background:repeating-linear-gradient(90deg,transparent 0 calc(var(--segw) - .5px),rgba(0,0,0,.27) calc(var(--segw) - .5px) calc(var(--segw) + .5px))
  0 100%/100% 65% no-repeat,
  linear-gradient(180deg,rgba(255,255,255,var(--bgloss)) 0 45%,transparent 45%),linear-gradient(90deg,color-mix(in srgb,var(--f1) 85%,#000),var(--f2))}
.flab{display:none}
body.bth .fill{overflow:hidden}
body.bth .label,body.bth .flab{font-family:var(--bfont);text-shadow:0 1px 2px rgba(0,0,0,.55)}
body.bth .label{color:var(--btlab);clip-path:inset(0 0 0 var(--fp,0%))}     /* light text only over the empty track */
body.bth .bar.glow .label{clip-path:inset(0 0 0 100%)}
body.bth .flab{display:flex;position:absolute;z-index:1;top:calc(-1 * var(--bbw));bottom:calc(-1 * var(--bbw));left:calc(-1 * var(--bbw));
  width:var(--barw);align-items:center;justify-content:center;font-weight:700;white-space:nowrap;color:var(--flabc,var(--blab));text-shadow:none;
  font-size:calc(var(--barfont) * min(var(--bs,1), 2))}
body.bth.bcaps .label,body.bth.bcaps .flab{text-transform:uppercase}
body.bth .bar.glow{animation:bglow .7s ease-in-out 3}
@keyframes bglow{50%{filter:drop-shadow(0 0 10px var(--bglowc)) drop-shadow(0 0 22px var(--bglowc))}}
body.bsh-round .bar{--brad:calc(var(--bh) / 2)}body.bsh-soft .bar{--brad:min(6px,calc(var(--bh) / 3))}
body.bsh-square .bar{--brad:1.5px}body.bsh-cut .bar,body.bsh-slant .bar,body.bsh-pixel .bar{--brad:0}
body.bsh-cut .bar{--bk:min(calc(var(--bh) * .45),10px);
  --bclip:polygon(var(--bk) 0,100% 0,100% calc(100% - var(--bk)),calc(100% - var(--bk)) 100%,0 100%,0 var(--bk))}
body.bsh-slant .bar{--bk:min(calc(var(--bh) * .5),12px);--bclip:polygon(var(--bk) 0,100% 0,calc(100% - var(--bk)) 100%,0 100%)}
body.bsh-pixel .bar{--bk:max(2px,calc(var(--bh) / 6));
  --bclip:polygon(var(--bk) 0,calc(100% - var(--bk)) 0,calc(100% - var(--bk)) var(--bk),100% var(--bk),100% calc(100% - var(--bk)),
    calc(100% - var(--bk)) calc(100% - var(--bk)),calc(100% - var(--bk)) 100%,var(--bk) 100%,var(--bk) calc(100% - var(--bk)),
    0 calc(100% - var(--bk)),0 var(--bk),var(--bk) var(--bk))}
#chat{flex:1;display:flex;flex-direction:column;justify-content:flex-end;overflow:hidden;
      background:var(--bg);border-radius:10px;padding:6px 12px}
.row{display:flex;align-items:flex-start;gap:8px;margin-top:calc(var(--gap) + 6px);max-width:100%;
     align-self:flex-start;animation:var(--inanim,fadein) .38s cubic-bezier(.2,.8,.2,1) both}
.row[dir=rtl]{align-self:flex-end}   /* dir=rtl already lays the row out right-to-left: avatar on the right */
body:not(.bubbles) .row{align-self:stretch;margin-top:var(--gap)}
/* fade-out is an animation so it replaces the held slide-in animation (a plain opacity
   change would be overridden by it and the message would just vanish) */
.row.out{animation:fadeout .8s ease forwards}
@keyframes fadeout{from{opacity:1}to{opacity:0}}
@keyframes inL{from{opacity:0;transform:translateX(-80px)}to{opacity:1;transform:none}}
@keyframes inR{from{opacity:0;transform:translateX(80px)}to{opacity:1;transform:none}}
@keyframes fadein{from{opacity:0}to{opacity:1}}
@keyframes noanim{from{opacity:1}to{opacity:1}}
.avatar{--av:calc(var(--size) * 2.4);width:var(--av);height:var(--av);border-radius:50%;object-fit:cover;
        flex:none;border:1px solid var(--bcraw,var(--bc,#3a4158));box-sizing:border-box;background:#2a3046;
        display:flex;align-items:center;justify-content:center;color:#fff;font-weight:700;
        font-size:calc(var(--av) * .45);overflow:hidden}
body:not(.bubbles) .avatar{--av:calc(var(--size) * 1.6)}
body.noav .avatar{display:none}
.msg{line-height:1.45;overflow-wrap:anywhere;min-width:0;max-width:100%;box-sizing:border-box;
     text-shadow:0 1px 2px rgba(0,0,0,.85)}
.msg img{height:1.45em;vertical-align:middle;margin:0 2px}
.msg img.emote{height:1.9em}
.name{font-weight:700;color:var(--user)}
.head{font-size:calc(var(--ns,.8) * 1em)}
.sep{color:var(--muted)}
.time{font-size:.75em;color:var(--muted);margin:0 6px}
/* reply card: ┃ ↰ @name  quoted text… (same look as the app) */
/* event cards: redeems, follows, subs, gifts, donations, raids, announcements */
.row.evrow{align-self:flex-start}
.row.evrow[dir=rtl]{align-self:flex-end}
.evt{position:relative;display:block;max-width:100%;box-sizing:border-box;padding:.5em .9em .5em 1em;line-height:1.45;
  border-radius:var(--evrad,12px);border:var(--evbw,1.2px) solid var(--evbd,color-mix(in srgb,var(--ec) 75%,transparent));
  overflow:hidden;overflow-wrap:anywhere;isolation:isolate;color:var(--evtx,inherit);font-family:var(--evfont,var(--font));
  background:linear-gradient(90deg,color-mix(in srgb,var(--ec) 16%,transparent),transparent 60%),var(--evbg,var(--bubble,rgba(29,33,48,.9)));
  animation:evflare 1.6s ease-out}
/* the theme's event card (theme_look.py): colours, pattern, texture, shape – the glow sits on the row so cut corners keep it */
.row.evrow{filter:drop-shadow(0 0 calc(var(--evglow,10px)/2) var(--evglowc,var(--ec)))}
.evt[dir=rtl]{background:linear-gradient(270deg,color-mix(in srgb,var(--ec) 16%,transparent),transparent 60%),var(--evbg,var(--bubble,rgba(29,33,48,.9)));padding:.5em 1em .5em .9em}
.evt::after{content:"";position:absolute;inset:0;z-index:-1;pointer-events:none;background:var(--evtex,none);opacity:var(--evtexo,.5)}
.evt::before{content:"";position:absolute;inset-block:0;inset-inline-start:0;width:var(--evbarw,4px);background:var(--ec)}
body.evbar-top .evt::before{inset:0 0 auto 0;width:auto;height:var(--evbarw,4px)}
body.evbar-bottom .evt::before{inset:auto 0 0 0;width:auto;height:var(--evbarw,4px)}
body.evbar-none .evt::before{display:none}
/* the card's look (box, border, texture, bar) in its own layer, so "Message opacity" fades it but not the words */
.evt>.evbg{display:none}
body:not(.glass) .evt{background:none!important;border-color:transparent!important;overflow:visible}
body:not(.glass) .evt::before,body:not(.glass) .evt::after{display:none}
body:not(.glass) .evt>.evbg{display:block;position:absolute;inset:calc(-1*var(--evbw,1.2px));z-index:-1;pointer-events:none;
  border-radius:inherit;overflow:hidden;opacity:var(--ma,1);border:var(--evbw,1.2px) solid var(--evbd,color-mix(in srgb,var(--ec) 75%,transparent));
  background:linear-gradient(90deg,color-mix(in srgb,var(--ec) 16%,transparent),transparent 60%),var(--evbg,var(--bubble,rgba(29,33,48,.9)))}
body:not(.glass) .evt[dir=rtl]>.evbg{background:linear-gradient(270deg,color-mix(in srgb,var(--ec) 16%,transparent),transparent 60%),var(--evbg,var(--bubble,rgba(29,33,48,.9)))}
body:not(.glass).tfx-minecraft .evt>.evbg,body:not(.glass).evc-square .evt>.evbg,body:not(.glass).evc-cut .evt>.evbg{border-radius:0}
.evt>.evbg::after{content:"";position:absolute;inset:0;pointer-events:none;background:var(--evtex,none);opacity:var(--evtexo,.5)}
.evt>.evbg::before{content:"";position:absolute;inset-block:0;inset-inline-start:0;width:var(--evbarw,4px);background:var(--ec);z-index:1}
body.evbar-top .evt>.evbg::before{inset:0 0 auto 0;width:auto;height:var(--evbarw,4px)}
body.evbar-bottom .evt>.evbg::before{inset:auto 0 0 0;width:auto;height:var(--evbarw,4px)}
body.evbar-none .evt>.evbg::before{display:none}
body.evc-square .evt{border-radius:0}
body.evc-cut .evt{border-radius:0;--evk:min(var(--evrad,10px),1.1em);clip-path:polygon(var(--evk) 0,calc(100% - var(--evk)) 0,100% var(--evk),
  100% calc(100% - var(--evk)),calc(100% - var(--evk)) 100%,var(--evk) 100%,0 calc(100% - var(--evk)),0 var(--evk))}
body.evc-ticket .evt{-webkit-mask:radial-gradient(circle at 0 50%,transparent 7px,#000 7.5px) left/51% 100% no-repeat,
  radial-gradient(circle at 100% 50%,transparent 7px,#000 7.5px) right/51% 100% no-repeat;
  mask:radial-gradient(circle at 0 50%,transparent 7px,#000 7.5px) left/51% 100% no-repeat,
  radial-gradient(circle at 100% 50%,transparent 7px,#000 7.5px) right/51% 100% no-repeat}
body.evcaps .evt .eu{text-transform:uppercase;letter-spacing:.04em}
.evt img.plat{height:1.3em;vertical-align:middle;margin-inline-end:.35em}
.evt .ei{margin-inline-end:.3em}
.evt img.eimg{height:2.2em;vertical-align:middle;margin-inline-end:.35em}
.evt .eu{font-weight:800;color:var(--evname,color-mix(in srgb,var(--ec) 70%,white))}
.evt .en{display:block;margin-top:.2em;font-style:italic;font-size:.92em;opacity:.85}
body.tfx-minecraft .evt{border-radius:0}
/* the built-in theme's own texture in the message box + name tab (theme_tex.py, same tile as the app) */
body.ttex.bubbles .msg .box{background-image:var(--ttbox)!important;background-repeat:repeat!important;background-size:auto!important;background-position:0 0!important}
body.ttex.bubbles .msg .head{background-image:var(--tttab,var(--ttbox))!important;background-repeat:repeat!important;background-size:auto!important;background-position:0 0!important}
body.ttex:not(.bubbles) .msg{background-image:var(--ttbox)}
@keyframes evflare{0%{filter:brightness(1.4)}100%{filter:none}}
.reply{display:flex;align-items:center;gap:.45em;width:max-content;max-width:100%;box-sizing:border-box;
  font-size:.8em;line-height:1.4;white-space:nowrap;overflow:hidden;margin:0 0 .35em;padding:.2em .75em .2em .6em;
  border-radius:7px;border-inline-start:3px solid var(--user);text-shadow:none;
  background:color-mix(in srgb,var(--user) 13%,transparent)}
.reply svg{flex:none;width:1.05em;height:1.05em;fill:none;stroke:var(--user);stroke-width:2.2;
  stroke-linecap:round;stroke-linejoin:round;opacity:.85}
[dir=rtl] .reply svg{transform:scaleX(-1)}
.reply .rn{flex:none;max-width:55%;overflow:hidden;text-overflow:ellipsis;font-weight:700;color:var(--user)}
.reply .rt{min-width:0;overflow:hidden;text-overflow:ellipsis;color:var(--text);opacity:.68}
body:not(.bubbles) .reply{margin:.1em 0 .2em}
body.tfx-minecraft .reply{border-radius:0}
body.tfx-valorant .reply,body.tfx-cs .reply{border-radius:2px}
/* compact: one line, optional border */
body:not(.bubbles) .msg{flex:1;border:var(--bw,0px) solid var(--bc,#3a4158);border-radius:6px;padding:0 4px}
body:not(.bubbles) .msg.trig{background:color-mix(in srgb,var(--tc,#7c5cff) 24%,transparent)}
/* bubbles: name tab on top of the message box, one smooth outline */
body.bubbles .msg{display:flex;flex-direction:column;align-items:stretch;text-shadow:none}
/* the box stretches to the message width, which is at least name tab + corner radius, so the
   tab never sticks out past the box (same rule as the app) */
body.bubbles .msg .head{align-self:flex-start;margin-inline-end:var(--radius)}
/* dir=rtl already puts the start on the right, so the name tab sits on the right edge (like the app) */
body.bubbles .msg .sep{display:none}
body.bubbles .msg .head{background:var(--namebg);border:var(--bw,0px) solid var(--bc,#3a4158);border-bottom:none;
     border-radius:min(var(--radius),12px) min(var(--radius),12px) 0 0;padding:3px 10px 4px;
     position:relative;z-index:1;margin-bottom:calc(-1 * var(--bw,0px));white-space:nowrap;max-width:100%;
     overflow:hidden;text-overflow:ellipsis;box-sizing:border-box}
body.bubbles .msg .box{background:var(--bubble);border:var(--bw,0px) solid var(--bc,#3a4158);
     border-radius:var(--radius);border-top-left-radius:0;padding:6px 12px;box-sizing:border-box;max-width:100%}
body.bubbles .msg[dir=rtl] .box{border-top-left-radius:var(--radius);border-top-right-radius:0}
body.bubbles .msg.trig .head,body.bubbles .msg.trig .box{border-color:var(--tc)}
body.bubbles .msg.trig{filter:drop-shadow(0 0 4px var(--tc)) drop-shadow(0 0 8px var(--tc));
     animation:tglow .8s ease-in-out .38s 3}
@keyframes tglow{50%{filter:drop-shadow(0 0 8px var(--tc)) drop-shadow(0 0 18px var(--tc))}}
/* special effects for subscribers / VIP / OG */
.msg.fx-glow{filter:drop-shadow(0 0 4px var(--fxc)) drop-shadow(0 0 8px var(--fxc))}
/* glow-type effects also tint the outline, like the app */
body.bubbles .msg.fx-glow .head,body.bubbles .msg.fx-glow .box,body.bubbles .msg.fx-pulse .head,
body.bubbles .msg.fx-pulse .box,body:not(.bubbles) .msg.fx-glow,body:not(.bubbles) .msg.fx-pulse
  {border-color:color-mix(in srgb,var(--fxc) 85%,transparent)}
body.bubbles .msg.fx-rainbow .head,body.bubbles .msg.fx-rainbow .box,body:not(.bubbles) .msg.fx-rainbow
  {animation:fxborder 6s linear infinite}
.msg.fx-pulse{animation:fxpulse 2s ease-in-out infinite}
@keyframes fxpulse{0%,100%{filter:drop-shadow(0 0 1px var(--fxc))}50%{filter:drop-shadow(0 0 7px var(--fxc)) drop-shadow(0 0 12px var(--fxc))}}
.msg.fx-rainbow{animation:fxrain 6s linear infinite}
@keyframes fxrain{0%,100%{filter:drop-shadow(0 0 6px rgb(255 77 77/var(--ma,1)))}17%{filter:drop-shadow(0 0 6px rgb(255 184 77/var(--ma,1)))}
  33%{filter:drop-shadow(0 0 6px rgb(232 255 77/var(--ma,1)))}50%{filter:drop-shadow(0 0 6px rgb(77 255 136/var(--ma,1)))}
  67%{filter:drop-shadow(0 0 6px rgb(77 195 255/var(--ma,1)))}83%{filter:drop-shadow(0 0 6px rgb(184 77 255/var(--ma,1)))}}
body.bubbles .msg.fx-rborder .head,body.bubbles .msg.fx-rborder .box,body:not(.bubbles) .msg.fx-rborder
  {border-width:2px;animation:fxborder 3s linear infinite}
@keyframes fxborder{0%,100%{border-color:rgb(255 77 77/var(--ma,1))}17%{border-color:rgb(255 184 77/var(--ma,1))}33%{border-color:rgb(232 255 77/var(--ma,1))}
  50%{border-color:rgb(77 255 136/var(--ma,1))}67%{border-color:rgb(77 195 255/var(--ma,1))}83%{border-color:rgb(184 77 255/var(--ma,1))}}
/* the tint of a special look follows "Message opacity" too – its character (figure, crows, picture …) stays fully visible */
.msg .sptint,.msg .pkbox,.row .pkdec{filter:opacity(var(--ma,1))}
body.bubbles .msg.fx-shine .box,body:not(.bubbles) .msg.fx-shine{position:relative;overflow:hidden}
body.bubbles .msg.fx-shine .box::after,body:not(.bubbles) .msg.fx-shine::after{content:"";position:absolute;
  top:0;bottom:0;width:40%;left:-60%;pointer-events:none;opacity:var(--ma,1);
  background:linear-gradient(105deg,transparent,rgba(255,255,255,.3),transparent);animation:fxshine 3.2s ease-in-out infinite}
@keyframes fxshine{0%{left:-60%}28%,100%{left:120%}}
/* long names: one line with … */
body:not(.bubbles) .name{display:inline-block;max-width:60%;overflow:hidden;text-overflow:ellipsis;
  white-space:nowrap;vertical-align:bottom}
/* emoji / emote rain */
.drop{position:fixed;top:-60px;pointer-events:none;z-index:10;animation:fall linear forwards;
      font-family:'Segoe UI Emoji','Apple Color Emoji','Noto Color Emoji',sans-serif;line-height:1}
.drop img{height:100%;display:block}
body.rainonly{background:transparent!important} body.rainonly #wrap{display:none!important}
body.barsonly .drop,body.chatonly .drop,body.barsonly #cgame,body.chatonly #cgame,body.barsonly #pkbg,
body.barsonly #pkfront,body.barsonly #fxl,body.barsonly #fxbg,body.barsonly #media,body.chatonly #media{display:none!important}
/* effect themes (same idea as in the app): glow on every message that has no own effect */
body[class*="tfx-"] .msg:not(.trig):not([class*=" fx-"]){--tg:var(--bc)}
body.tfx-neon .msg:not(.trig):not([class*=" fx-"]){filter:drop-shadow(0 0 3px var(--bc)) drop-shadow(0 0 9px var(--bc))}
body.tfx-matrix .msg:not(.trig):not([class*=" fx-"]){animation:tmx 2.8s ease-in-out infinite}
body.tfx-matrix .body{text-shadow:0 0 6px color-mix(in srgb,var(--user) 65%,transparent)}
@keyframes tmx{0%,100%{filter:drop-shadow(0 0 4px var(--user)) drop-shadow(0 0 10px color-mix(in srgb,var(--user) 55%,transparent))}
  50%{filter:drop-shadow(0 0 2px var(--user)) drop-shadow(0 0 6px color-mix(in srgb,var(--user) 45%,transparent))}}
body.tfx-thunder .msg:not(.trig):not([class*=" fx-"]){animation:tth var(--tp,6s) linear infinite;animation-delay:var(--td,0s)}
@keyframes tth{0%,89%,100%{filter:drop-shadow(0 0 3px var(--user)) drop-shadow(0 0 8px var(--user))}
  90%,93.5%{filter:drop-shadow(0 0 6px #fff) drop-shadow(0 0 20px var(--user)) brightness(1.35)}
  91.8%{filter:drop-shadow(0 0 3px var(--user)) drop-shadow(0 0 9px var(--user))}}
body.tfx-fire .msg:not(.trig):not([class*=" fx-"]){animation:tfire 1.4s linear infinite;animation-delay:var(--td,0s)}
@keyframes tfire{0%,100%{filter:drop-shadow(0 0 3px var(--bc)) drop-shadow(0 0 9px var(--bc))}
  20%{filter:drop-shadow(0 0 5px var(--user)) drop-shadow(0 0 13px var(--bc))}
  45%{filter:drop-shadow(0 0 2px var(--bc)) drop-shadow(0 0 7px var(--bc))}
  70%{filter:drop-shadow(0 0 6px var(--user)) drop-shadow(0 0 15px var(--user))}}
body.tfx-aurora .msg:not(.trig):not([class*=" fx-"]){animation:taur 12s linear infinite;animation-delay:var(--td,0s)}
@keyframes taur{0%,100%{filter:drop-shadow(0 0 3px #4dffb0) drop-shadow(0 0 9px #4dffb0)}
  33%{filter:drop-shadow(0 0 3px #4dd8ff) drop-shadow(0 0 9px #4dd8ff)}
  66%{filter:drop-shadow(0 0 3px #a77bff) drop-shadow(0 0 9px #a77bff)}}
#fxbg{position:fixed;left:0;top:0;pointer-events:none;z-index:0;border-radius:10px;opacity:var(--fxa,.8);display:none}
/* big theme effects ("burst"): lightning, code storm, flames, colour wave, neon tear */
#fxl{position:fixed;inset:0;pointer-events:none;z-index:15;overflow:hidden}
.fxflash{position:absolute;inset:0;opacity:0;animation:fxflash .95s ease-out forwards}
@keyframes fxflash{0%{opacity:.42}10%{opacity:.06}18%{opacity:.34}34%{opacity:.04}46%{opacity:.2}100%{opacity:0}}
.fxsvg{position:absolute;inset:0;width:100%;height:100%;animation:fxbolt .95s linear forwards}
.fxsvg polyline{fill:none;stroke-linejoin:round;stroke-linecap:round}
@keyframes fxbolt{0%,10%{opacity:1}12%,18%{opacity:.15}20%,32%{opacity:.9}34%,40%{opacity:.2}44%,50%{opacity:.6}100%{opacity:0}}
.msg.burst{animation:mburst 1.6s ease-out!important}
@keyframes mburst{0%{filter:drop-shadow(0 0 10px #fff) drop-shadow(0 0 28px var(--user)) brightness(1.45);transform:scale(1.04)}
  100%{filter:drop-shadow(0 0 3px var(--bc)) drop-shadow(0 0 9px var(--bc));transform:none}}
.fxring{position:absolute;border-radius:50%;border:4px solid var(--c);box-shadow:0 0 16px var(--c),inset 0 0 16px var(--c);
  transform:translate(-50%,-50%);animation:fxring 1.1s ease-out forwards}
@keyframes fxring{from{width:20px;height:20px;opacity:1}to{width:150vmax;height:150vmax;opacity:0}}
.fxember{position:absolute;border-radius:50%;width:var(--s);height:calc(var(--s)*1.25);
  background:radial-gradient(circle,#fff3a0,var(--user) 45%,var(--bc) 80%,transparent);animation:fxember var(--d) ease-out forwards}
@keyframes fxember{to{transform:translate(var(--dx),var(--dy)) scale(.3);opacity:0}}
.fxcode{position:absolute;top:0;font:bold 16px Consolas,monospace;line-height:17px;white-space:pre;color:var(--user);
  text-shadow:0 0 6px var(--user);animation:fxcode var(--d) linear forwards;animation-delay:var(--dl)}
@keyframes fxcode{from{transform:translateY(-110%)}to{transform:translateY(110vh)}}
.fxwave{position:absolute;left:0;right:0;height:26vh;top:-30vh;opacity:.35;filter:blur(8px);
  background:linear-gradient(90deg,#4dffb0,#4dd8ff,#a77bff,#ff7edb);animation:fxwave 1.8s ease-in-out forwards}
@keyframes fxwave{to{transform:translateY(140vh)}}
/* viewer count page (?viewers=only) */
body.viewersonly{background:transparent!important} body.viewersonly #wrap{display:none!important}
#viewers{display:none;position:fixed;top:14px;left:14px;gap:calc(var(--vs)*10px);align-items:center;flex-wrap:wrap;
  --vs:1;font-family:var(--font,'Segoe UI'),'Segoe UI',sans-serif}
body.viewersonly #viewers{display:flex}
#viewers.col{flex-direction:column;align-items:flex-start}
#viewers.right{left:auto;right:14px} #viewers.right.col{align-items:flex-end}
.vchip{display:flex;align-items:center;gap:calc(var(--vs)*8px);padding:calc(var(--vs)*8px) calc(var(--vs)*16px);
  border-radius:var(--vrad,999px);background:var(--vbg,rgba(14,16,26,.80));border:1px solid var(--vbd,rgba(255,255,255,.14));
  box-shadow:0 8px 22px rgba(0,0,0,.35);color:var(--vtx,#fff);font-weight:800;font-size:calc(var(--vs)*22px);line-height:1;
  font-variant-numeric:tabular-nums;transition:transform .25s ease,opacity .3s ease}
.vchip img{width:1.15em;height:1.15em;object-fit:contain}
.vchip.total{background:linear-gradient(135deg,var(--vacc,#7cc4ff),var(--vacc2,#3a4158));border-color:var(--vtb,transparent);
  color:var(--von,#fff);box-shadow:0 8px 26px color-mix(in srgb,var(--vacc,#7cc4ff) 40%,transparent)}
.vchip .lbl{font-weight:600;font-size:.62em;opacity:.9;letter-spacing:.04em}
.vchip svg{width:1.15em;height:1.15em}
.vdot{width:.42em;height:.42em;border-radius:50%;background:currentColor;box-shadow:0 0 0 0 color-mix(in srgb,currentColor 70%,transparent);
  animation:vpulse 1.6s infinite}
@keyframes vpulse{70%{box-shadow:0 0 0 .45em transparent}100%{box-shadow:0 0 0 0 transparent}}
.vchip.bump{transform:scale(1.07)}
.vchip.in{animation:vin .45s ease both} @keyframes vin{from{opacity:0;transform:translateY(-8px) scale(.9)}}
/* trigger media (pictures / GIFs / videos) on the "Rain + media" page */
#media{position:fixed;inset:0;pointer-events:none;z-index:20;overflow:hidden}
#sndhint{position:fixed;left:50%;top:24px;transform:translateX(-50%);z-index:30;padding:10px 20px;border-radius:999px;cursor:pointer;
  background:#14182af0;color:#fff;border:1px solid #8b6cff;font:600 17px 'Segoe UI',Tahoma,sans-serif}
.mitem{position:absolute;opacity:0;transform:scale(.92);transition:opacity .3s ease,transform .3s ease;object-fit:contain}
.mitem.on{opacity:1;transform:none} .mitem.off{opacity:0;transform:none;transition:opacity .45s ease}
@keyframes fall{0%{transform:translate(0,0) rotate(0)}85%{opacity:1}
  100%{transform:translate(var(--dx),calc(100vh + 120px)) rotate(var(--rot));opacity:0}}
/*GAMECSS*/
/*PACKCSS*/
/*MOTIONCSS*/
/*SHAPECSS*/
/*CHARCSS*/
/*STREAMERCSS*/
/*CHATGAMECSS*/
/* ── special users (drplague / drxplague, ttvgirl, r3stive): own animated look, see special_users.py ── */
.msg.sp{position:relative;--spw:3.9em;--sph:5em;min-height:var(--sph)}
body:not(.bubbles) .msg.sp{--spw:2.8em;--sph:3.4em;padding-inline-end:calc(4px + var(--spw))!important}
body.bubbles .msg.sp .box{position:relative;flex:1;padding-inline-end:calc(12px + var(--spw))!important}
body.bubbles .msg.sp .head{margin-inline-end:calc(var(--spw) + 6px)}
.msg.sp .box>:not(.sptint):not(.spfeather):not(.spcrawl),
body:not(.bubbles) .msg.sp>:not(.sptint):not(.spx):not(.sporb):not(.spfeather):not(.spcrawl){position:relative}
.sptint{position:absolute;inset:0;border-radius:inherit;pointer-events:none;box-sizing:border-box}
.msg.sp .head .sptint{z-index:-1}
.spx{position:absolute;inset-inline-end:calc(var(--spw) * .02 + 4px);bottom:1px;width:var(--spw);height:calc(100% - 2px);
  pointer-events:none;z-index:3;display:flex;align-items:flex-end;justify-content:center}
.spc{position:relative;height:100%;max-width:100%;aspect-ratio:100/130;flex:none}
.spc>svg,.spc>.tvh,.tvh>*{position:absolute;inset:0;width:100%;height:100%;overflow:visible}
.tvh>*>svg{width:100%;height:100%;overflow:visible}
/* plague: dark box, smoke, crows circling, Dr Plague's own figure in front of a pale moon */
.sp-plague .sptint{background:radial-gradient(60% 90% at var(--sx1,20%) 110%,rgba(74,53,96,.45),transparent 70%),
  radial-gradient(50% 80% at var(--sx2,70%) 115%,rgba(47,59,42,.45),transparent 70%),
  linear-gradient(180deg,rgba(7,5,11,.62),rgba(30,15,40,.55));
  border:1.5px solid rgba(154,108,196,.95);box-shadow:inset 0 0 6px rgba(127,191,90,.25),0 0 5px rgba(127,191,90,.2);
  animation:spsmoke 9s ease-in-out infinite alternate}
@property --sx1{syntax:'<percentage>';inherits:false;initial-value:20%}
@property --sx2{syntax:'<percentage>';inherits:false;initial-value:70%}
@keyframes spsmoke{to{--sx1:85%;--sx2:10%}}
.sp-plague .spx{width:calc(var(--spw) * 1.1)}
.spmoon{position:absolute;left:50%;top:40%;width:72%;max-height:72%;aspect-ratio:1;transform:translate(-50%,-50%);border-radius:50%;
  background:radial-gradient(circle at 35% 35%,#f4f1dc,#b9c7a0);opacity:.9;
  box-shadow:0 0 12px 6px rgba(217,242,196,.25),0 0 26px 12px rgba(127,191,90,.12)}
.spfig{position:relative;height:100%;aspect-ratio:80/136;overflow:hidden;animation:spbob 4s ease-in-out infinite}
.spfig img{position:absolute;height:calc(100% * 144 / 136);left:calc(-100% * 78 / 80);top:calc(-100% * 4 / 136);max-width:none;margin:0}
[dir=ltr] .spfig{transform:scaleX(-1)}   /* the figure faces right; on the right side it turns to face the text */
@keyframes spbob{50%{translate:0 -1px}}
.sporb{position:absolute;inset:-6px -5px;pointer-events:none;z-index:4;animation:spox var(--od,3.5s) ease-in-out infinite alternate}
.sporb>i{position:absolute;inset:0;animation:spoy var(--od,3.5s) ease-in-out infinite alternate;animation-delay:calc(var(--od,3.5s) / -2)}
.sporb svg{position:absolute;left:50%;top:50%;width:1.25em;height:.85em;margin:-.42em 0 0 -.62em;overflow:visible;
  animation:spface calc(var(--od,3.5s) * 2) steps(1) infinite}
.sporb.r2{--od:4.7s;animation-direction:alternate-reverse;font-size:.8em}
.sporb.r2>i{animation-direction:alternate-reverse}.sporb.r2 svg{animation-direction:reverse}
@keyframes spox{from{transform:translateX(-50%)}to{transform:translateX(50%)}}
@keyframes spoy{from{transform:translateY(-50%)}to{transform:translateY(50%)}}
@keyframes spface{0%{transform:none}50%{transform:scaleX(-1)}}
.crow .w1,.crow .w2{transform-origin:13px 10px;animation:spflap .3s ease-in-out infinite alternate}
.crow .w2{animation-delay:-.15s}
@keyframes spflap{to{transform:scaleY(-.55)}}
.spfeather{position:absolute;top:0;width:.5em;height:.9em;pointer-events:none;z-index:2;opacity:0;animation:spfall 5.5s linear infinite}
@keyframes spfall{0%{transform:translateY(0) rotate(-25deg);opacity:0}15%{opacity:.75}50%{transform:translateY(1.2em) rotate(25deg)}
  85%{opacity:.6}100%{transform:translateY(2.6em) rotate(-20deg);opacity:0}}
/* TV girl: static, scanlines, rolling bar, glitches, a TV-headed girl with a creepy smile */
.sp-tvgirl .sptint{border:1.4px solid #ff7cc0;box-shadow:0 0 6px rgba(255,79,163,.35);overflow:hidden;
  background:repeating-linear-gradient(0deg,rgba(0,0,0,.28) 0 1px,transparent 1px 3px),rgba(6,8,18,.42);
  animation:sptvflick 2.3s steps(1) infinite}
.sp-tvgirl .sptint::before{content:"";position:absolute;inset:0;background:var(--spnoise);background-size:96px 64px;opacity:.1;
  animation:spnoise .4s steps(4) infinite}
.sp-tvgirl .sptint::after{content:"";position:absolute;left:0;right:0;height:20px;top:-20px;
  background:linear-gradient(transparent,rgba(216,244,255,.1),transparent);animation:sproll 3.2s linear infinite}
@keyframes spnoise{0%{background-position:0 0}25%{background-position:-37px 21px}50%{background-position:18px -43px}75%{background-position:-61px -9px}}
@keyframes sproll{to{top:100%}}
@keyframes sptvflick{0%,100%{border-color:#ff7cc0}31%{border-color:rgba(255,124,192,.55)}33%{border-color:#ff7cc0}
  71%{border-color:rgba(255,124,192,.7)}72%{border-color:#ff7cc0}}
.msg.sp-tvgirl .body{animation:spglitch 3.7s steps(1) infinite}
@keyframes spglitch{0%{transform:translateX(2px);text-shadow:-2px 0 #ff2a6d,2px 0 #05d9e8}2.4%{transform:none;text-shadow:none}
  4.4%{transform:translateX(-2px);text-shadow:2px 0 #ff2a6d,-2px 0 #05d9e8}7.3%{transform:none;text-shadow:none}}
.tvh{transform-origin:50% 69%;animation:sptilt 5s ease-in-out infinite,sptiltg 3.7s steps(1) infinite}
@keyframes sptilt{0%,100%{rotate:-11deg}50%{rotate:-6deg}}
@keyframes sptiltg{0%{transform:rotate(6deg)}2.4%{transform:none}4.4%{transform:rotate(-6deg)}7.3%{transform:none}}
.tvh>.tvs{left:26%;top:35.4%;right:auto;bottom:auto;width:38%;height:29.2%;border-radius:12%;overflow:hidden;
  background:var(--spnoise);background-size:60px 40px;opacity:.55;animation:spnoise .3s steps(4) infinite}
.tvh>.tvf{animation:spface2 4.6s steps(1) infinite}
@keyframes spface2{0%{opacity:1}11%{opacity:0}12%{opacity:1}24%{opacity:0}25%{opacity:1}39%{opacity:0}}
/* sausage: candy border, sprinkles, a dancing laughing sausage, "haha" bubbles */
.sp-sausage .sptint{background:linear-gradient(135deg,rgba(255,207,63,.16),rgba(255,90,60,.18));
  border:2px dashed #e8412c;outline:2px solid #ffd23f;outline-offset:-2px}
.sp-sausage .sptint::before{content:"";position:absolute;inset:0;opacity:.33;
  background:radial-gradient(circle,#ff6b6b 1.4px,transparent 2px) 10% 30%/37px 23px,radial-gradient(circle,#ffd93d 1.4px,transparent 2px) 60% 70%/29px 19px,
  radial-gradient(circle,#6bcbff 1.4px,transparent 2px) 30% 80%/41px 27px;animation:sphop .53s ease-in-out infinite alternate}
@keyframes sphop{to{transform:translateY(-1.5px)}}
/*SAUSAGECSS*/
.spha{position:absolute;bottom:62%;left:50%;font:700 .72em 'Segoe UI',sans-serif;line-height:1.25;padding:0 .4em;border-radius:1em;
  color:#2a0d06;background:#ff6b5a;border:1px solid #7a2c1b;white-space:nowrap;opacity:0;text-shadow:none;
  animation:sphaha 2.4s ease-out infinite}
.spha:nth-child(2){background:#ffd23f;animation-delay:-.8s;margin-left:-.9em}.spha:nth-child(3){animation-delay:-1.6s;margin-left:.6em}
@keyframes sphaha{0%{transform:translate(-50%,0) scale(.7) rotate(-8deg);opacity:0}12%{opacity:1}
  70%{opacity:.9}83%,100%{transform:translate(-50%,-2.6em) scale(1) rotate(8deg);opacity:0}}

/* detective (mamad1139): coffee-noir box, magnifying glass, a smug detective sipping coffee, English one-liners */
.sp-detective .sptint{overflow:hidden;border:1.4px solid #d8b54a;box-shadow:0 0 6px rgba(201,162,39,.25);
  background:radial-gradient(circle at 1.6em calc(100% - .6em),transparent .75em,rgba(138,90,43,.22) .8em,rgba(138,90,43,.22) .9em,transparent .95em),
  linear-gradient(180deg,rgba(42,29,18,.5),rgba(18,13,9,.55))}
.spmag{position:absolute;top:50%;left:0;width:2.2em;height:2.2em;margin:-1.1em 0 0 -1.1em;border-radius:50%;box-sizing:border-box;
  border:2px solid rgba(201,162,39,.85);background:radial-gradient(circle at 35% 35%,rgba(255,246,216,.2),rgba(255,246,216,.04));
  animation:spmag 6s ease-in-out infinite}
.spmag::after{content:"";position:absolute;left:85%;top:85%;width:.8em;height:3px;border-radius:2px;background:#5a3a1e;
  transform:rotate(45deg);transform-origin:0 50%}
@keyframes spmag{0%{left:-15%;opacity:1}36%{left:115%;opacity:1}37%,100%{left:115%;opacity:0}}
.spsay{position:absolute;inset-inline-end:calc(100% - .4em);top:.1em;height:1.5em;width:8em;pointer-events:none}
body:not(.bubbles) .spsay{top:-1.2em}
.spsay span{position:absolute;right:0;top:0;white-space:nowrap;font:italic 700 .78em 'Segoe UI',sans-serif;line-height:1.5;
  padding:0 .7em;border-radius:1em;background:#fbf6e9;color:#2a1d12;border:1px solid #c9a227;text-shadow:none;opacity:0;
  animation:spsay 22.5s linear infinite}
.spsay span::after{content:"";position:absolute;right:-8px;top:50%;margin-top:-3px;border:3px solid transparent;
  border-left:6px solid #fbf6e9;border-right:none}
[dir=rtl] .spsay span{right:auto;left:0}
[dir=rtl] .spsay span::after{right:auto;left:-6px;border-left:none;border-right:6px solid #fbf6e9}
@keyframes spsay{0%{opacity:0}1.6%,16.4%{opacity:1}18%,100%{opacity:0}}
body.bubbles .msg.sp-detective .head{margin-inline-end:calc(var(--spw) + 7.6em)}
[dir=ltr] .spc.dt>svg{transform:scaleX(-1)}   /* drawn facing right; on the right side he turns to the text */
.dst path{animation:spsteam 1.8s linear infinite}.dst path:nth-child(2){animation-delay:-.6s}.dst path:nth-child(3){animation-delay:-1.2s}
@keyframes spsteam{from{transform:translateY(0);opacity:0}30%{opacity:1}to{transform:translateY(-4px);opacity:0}}
</style></head><body><div id="wrap"><div id="bars"></div><div id="chat"></div></div><div id="media"></div><div id="viewers"></div><div id="fxl"></div>
<script>
const Q=new URLSearchParams(location.search);
const showChat=Q.get('chat')!=='0', showBars=Q.get('bars')!=='0';
const fade=+(Q.get('fade')||0); let maxMsgs=+(Q.get('max')||0)||60;
const RAINONLY=Q.get('rain')==='only', NORAIN=Q.get('rain')==='0';   // separate full-canvas rain source
if(RAINONLY)document.body.classList.add('rainonly');
const chat=document.getElementById('chat'), bars=document.getElementById('bars');
if(!showChat) chat.style.display='none'; if(!showBars) bars.style.display='none';
// 4.7.1: "Bars only" shows only the bars, "Chat only" only the chat – no rain, game box or theme scenery
const BARSONLY=!showChat&&showBars&&!RAINONLY, CHATONLY=showChat&&!showBars&&!RAINONLY;
if(BARSONLY)document.body.classList.add('barsonly'); if(CHATONLY)document.body.classList.add('chatonly');
let cfg={};
// "Message opacity" (cfg.msg_alpha): everything of a message but its text – box, texture, outline, glow, decorations,
// special looks, event cards – is that much see-through, like the app. Colours are faded here once (maC), pictures
// and layers get opacity:var(--ma).
let MA=1;
function maC(c){return (!c||MA>=0.999)?c:`color-mix(in srgb,${c} ${(MA*100).toFixed(1)}%,transparent)`}
function maRefresh(){const rs=getComputedStyle(document.documentElement),gc=rs.getPropertyValue('--evglowc').trim();
  for(const d of document.querySelectorAll('#chat .msg')){if(d.dataset.tc)d.style.setProperty('--tc',maC(d.dataset.tc));
    if(d.dataset.fxc)d.style.setProperty('--fxc',maC(d.dataset.fxc))}
  for(const row of document.querySelectorAll('#chat .row.evrow'))row.style.setProperty('--evglowc',maC(gc||row.dataset.ec||'#7c5cff'))}
const GAMEFX=['football','valorant','cs','fortnite','pubg','dota','gta','minecraft'];
function img(src,cls,title,fallback){const i=document.createElement('img');i.src=src;if(cls)i.className=cls;
  if(title)i.title=title;if(fallback)i.onerror=()=>{i.onerror=null;i.src=fallback};return i}
function via(u,p){return '/img?u='+encodeURIComponent(u)+'&p='+encodeURIComponent(p||'')}
function applyCfg(c){cfg=c||{};const r=document.documentElement.style;
  MA=Math.max(0,Math.min(1,+(c.msg_alpha??1)));r.setProperty('--ma',MA);
  for(const k of [...document.body.classList])if(/^ev(c|bar)-|^evcaps$/.test(k))document.body.classList.remove(k);
  document.body.classList.toggle('ttex',!!c.msgtex);if(c.msgtex)r.setProperty('--ttbox',c.msgtex);else r.removeProperty('--ttbox');
  if(c.msgtab)r.setProperty('--tttab',c.msgtab);else r.removeProperty('--tttab');
  if(c.evcard){for(const [k,v] of Object.entries(c.evcard.vars||{})){if(v)r.setProperty(k,v);else r.removeProperty(k)}   // theme event card
    document.body.classList.add('evc-'+(c.evcard.corners||'round'),'evbar-'+(c.evcard.bar||'start'));if(c.evcard.caps)document.body.classList.add('evcaps')}
  for(const k of [...document.body.classList])if(k.startsWith('tfx-'))document.body.classList.remove(k);
  if(c.theme_fx&&c.theme_fx!=='none')document.body.classList.add('tfx-'+c.theme_fx);
  document.body.classList.toggle('gbg',GAMEFX.includes(c.theme_fx));
  r.setProperty('--bga',Math.max(0,Math.min(1,+(c.bg_alpha??0))));
  r.setProperty('--fxa',Math.max(0,Math.min(1,+(c.fx_alpha??0.8))));     // theme animations: their own opacity
  fxbgApply(c);glSet(c.glass);
  for(const k of [...document.body.classList])if(/^(gth|gcaps|gc-.*|cglight)$/.test(k))document.body.classList.remove(k);
  if(c.game){for(const [k,v] of Object.entries(c.game.vars||{}))r.setProperty(k,v);    // the game box in the theme's look
    document.body.classList.add('gth','gc-'+(c.game.corners||'round'));if(c.game.caps)document.body.classList.add('gcaps')}
  if(typeof cgRestyle==='function')cgRestyle();
  for(const k of [...document.body.classList])if(/^(bth|bseg|bcaps|bsh-.*)$/.test(k))document.body.classList.remove(k);
  if(c.bars_follow_theme!==false&&c.bars){const B=c.bars;               // trigger bars in the theme's look
    for(const [k,v] of Object.entries(B.vars||{}))r.setProperty(k,v);
    document.body.classList.add('bth','bsh-'+(B.shape||'round'));if(B.segments)document.body.classList.add('bseg');
    if(B.caps)document.body.classList.add('bcaps')}
  if(LASTBARS)renderBars(LASTBARS);                                     // re-colour the bars right away
  if(c.font_files&&c.font_files.length){            // RetChat sends the font file itself
    let fs=document.getElementById('rcfont');
    if(!fs){fs=document.createElement('style');fs.id='rcfont';document.head.append(fs)}
    fs.textContent=c.font_files.map(f=>`@font-face{font-family:'RetChatFont';src:url('${f.url}');`+
      `font-weight:${f.weight};font-style:${f.style};font-display:block}`).join('');
    r.setProperty('--font',`'RetChatFont','${c.font_family}','Segoe UI',sans-serif`);
  } else if(c.font_family){
    const old=document.getElementById('rcfont'); if(old)old.remove();      // don't keep the previous font
    r.setProperty('--font',`'${c.font_family}','Segoe UI',sans-serif`);
  }
  if(c.font_size)r.setProperty('--size',(c.font_size*1.333).toFixed(1)+'px');
  if(c.color_text)r.setProperty('--text',c.color_text); if(c.color_user){r.setProperty('--user',c.color_user);r.setProperty('--userma',maC(c.color_user))}
  if(c.bar_gap!=null)r.setProperty('--bargap',c.bar_gap+'px');
  if(c.bar_height)r.setProperty('--barh',c.bar_height+'px'); if(c.bar_font)r.setProperty('--barfont',c.bar_font+'px');
  r.setProperty('--bg',c.bg_rgba||'rgba(0,0,0,0)'); if(c.max_messages&&!Q.get('max'))maxMsgs=c.max_messages;
  r.setProperty('--bubble',c.bubble_rgba||'rgba(29,33,48,.88)'); r.setProperty('--radius',(c.radius??14)+'px');
  document.body.classList.toggle('bubbles',(c.layout||'bubbles')!=='compact');
  r.setProperty('--bw',(c.border_width??0)+'px'); r.setProperty('--bc',maC(c.border_color||'#3a4158'));r.setProperty('--bcraw',c.border_color||'#3a4158');
  r.setProperty('--ns',c.name_scale??.8); r.setProperty('--namebg',c.name_rgba||'rgba(42,48,70,.88)');
  document.body.classList.toggle('noav',c.show_avatars===false);
  document.documentElement.lang=c.lang||'en';
  moSet(c.motion||null);
  packApply(c.pack||null);
  shSet(c.shape||null,c.pack&&c.pack.id,c.border_width);maRefresh();maImgs();msAll();dnTone(c)}
function fadeSecs(){return fade>0?fade:(+cfg.fade_after||0)}
function inAnim(m){const a=cfg.anim_in||'side';
  if(m.old||a==='none')return 'noanim'; if(a==='fade')return 'fadein';
  if(a==='right')return 'inR'; if(a==='left')return 'inL';
  return (m.rtl&&document.body.classList.contains('bubbles'))?'inR':'inL'}
const seen=new Set();
function avatarEl(m){
  let a;
  if(m.avatar){a=img(via(m.avatar,m.proxy),'avatar',m.username)}
  else{a=document.createElement('div');a.className='avatar';
    const ch=[...(m.username||'?')].find(c=>/[\p{L}\p{N}]/u.test(c))||'?';a.textContent=ch.toUpperCase();
    if(m.color)a.style.background=`color-mix(in srgb,${m.color} 45%,#111)`}
  return a}
function fixCards(list){                                    // a donation card that is already there says more or less now
  for(const {id,event:e} of list){const c=[...chat.children].find(r=>r.dataset.mid===id)?.querySelector('.evt');if(!c)continue;
    const r=c.querySelector('.er');if(!r)continue;
    let u=c.querySelector('.eu');if(!u&&e.user){u=document.createElement('bdi');u.className='eu';r.before(u)}
    if(u)u.textContent=e.user||'';
    r.textContent=e.rest||'';
    let n=c.querySelector('.en');if(!e.note){if(n)n.remove()}
    else{if(!n){n=document.createElement('bdi');n.className='en';c.append(n)}n.textContent='“'+e.note+'”'}
    if(!e.img)c.querySelector('.eimg')?.remove()}}
function tdir(m){return (m.trtl??m.rtl)?'rtl':'ltr'}       // the text's direction (m.rtl: the side it starts on)
function addMsg(m){
  if(m.id){if(seen.has(m.id))return; seen.add(m.id); if(seen.size>3000)seen.clear()}
  if(m.event){                                   // ✨ [platform] Name redeemed “Hydrate”  /  “their message”
    const e=m.event, row=document.createElement('div');row.className='row evrow';row.dir=m.rtl?'rtl':'ltr';
    if(m.id)row.dataset.mid=m.id;
    const c=document.createElement('div');c.className='evt';c.dir=m.rtl?'rtl':'ltr';c.style.setProperty('--ec',e.color||'#7c5cff');
    row.style.setProperty('--ec',e.color||'#7c5cff');                 // the row's glow follows the kind
    row.dataset.ec=e.color||'#7c5cff';row.style.setProperty('--evglowc',maC(getComputedStyle(document.documentElement).getPropertyValue('--evglowc').trim()||row.dataset.ec));
    const lay=document.createElement('span');lay.className='evbg';c.append(lay);          // its look (faded by Message opacity)
    const kt=cfg.evkind&&(cfg.evkind[e.kind]||cfg.evkind.notice);    // every kind has its own card texture
    if(kt){c.style.setProperty('--evtex',kt);c.style.setProperty('--evtexo','.95')}
    if(cfg.show_platform!==false&&m.platform)c.append(img('/logo/'+m.platform+'.png','plat',m.platform));
    const ic=document.createElement('span');ic.className='ei';ic.textContent=e.icon||'🔔';c.append(ic);
    if(e.img)c.append(img(via(e.img,m.proxy),'eimg',''));
    if(e.user){const u=document.createElement('bdi');u.className='eu';u.textContent=e.user;c.append(u)}
    const r=document.createElement('bdi');r.className='er';r.dir=tdir(m);r.textContent=e.rest||'';c.append(r);
    if(e.note){const n=document.createElement('bdi');n.className='en';n.textContent='“'+e.note+'”';c.append(n)}
    row.append(c);placeRow(row,m);glWatch(c);msWatch(row);return}
  const bubbles=document.body.classList.contains('bubbles');
  const row=document.createElement('div');row.className='row';row.dir=m.rtl?'rtl':'ltr';
  if(m.user_key)row.dataset.uk=m.user_key; if(m.id)row.dataset.mid=m.id;
  const d=document.createElement('div');d.className='msg'+(m.trig?' trig':'');d.dir=m.rtl?'rtl':'ltr';
  if(m.trig){d.dataset.tc=m.trig_color||'#7c5cff';d.style.setProperty('--tc',maC(d.dataset.tc))}
  d.style.setProperty('--td',(-Math.random()*8).toFixed(2)+'s');d.style.setProperty('--tp',(5+Math.random()*4).toFixed(2)+'s');
  if(m.fx){d.classList.add('fx-'+m.fx);d.dataset.fxc=m.fxc||'#a78bfa';d.style.setProperty('--fxc',maC(d.dataset.fxc))}
  const replyEl=()=>{const r=document.createElement('div');r.className='reply';
    r.innerHTML='<svg viewBox="0 0 24 24"><path d="M20 22v-7a6 6 0 0 0-6-6H4"/><path d="M9 3 3 9l6 6"/></svg>';
    if(m.reply.user){const n=document.createElement('bdi');n.className='rn';n.textContent='@'+m.reply.user;r.append(n)}
    const txt=(m.reply.text||'').replace(/\s+/g,' ').trim();
    if(txt){const b=document.createElement('bdi');b.className='rt';b.textContent=txt.slice(0,200);r.append(b)}
    return r};
  const hasReply=m.reply&&(m.reply.user||m.reply.text);
  const head=document.createElement('span');head.className='head';
  const BS=PK&&PK.theme&&PK.theme.badges,icons=[];          // a pack theme may restyle the badges (obs_packs bdEl)
  if(cfg.show_platform!==false&&m.platform&&(!BS||BS.platform)){const p=img('/logo/'+m.platform+'.png','plat',m.platform);
    icons.push(BS?bdEl(BS,m.platform,p):p)}
  if(cfg.show_badges!==false&&(!BS||BS.show))for(const b of m.badges||[]){
    const fb=b.icon?'/icon/'+b.icon+'.png':null;
    let el=b.url?img(via(b.url,m.proxy),'badge',b.title,fb):(fb?img(fb,'badge',b.title):null);
    if(BS)el=bdEl(BS,bdKind(b),el);if(el)icons.push(el)}
  const after=!!(BS&&BS.position==='after');
  if(!after)head.append(...icons);
  const n=document.createElement('bdi');n.className='name';n.textContent=m.username||'?';
  if(m.color)n.style.color=m.color; head.append(n);
  if(after)head.append(...icons);
  if(bubbles&&cfg.show_time){const tm=document.createElement('span');tm.className='time';
    tm.textContent=new Date().toTimeString().slice(0,5);head.append(tm)}
  const t=document.createElement('bdi');t.className='body';t.dir=tdir(m);   // its words run their own way
  for(const p of m.parts||[]){if(p.type==='text')t.append(p.text);
    else if(p.type==='emote'){const e=img(via(p.url,m.proxy),'emote',p.name);e.alt=p.name||'';t.append(e)}}
  if(bubbles){
    const box=document.createElement('div');box.className='box';
    if(hasReply)box.append(replyEl());
    box.append(t);d.append(head,box);
    if(tdir(m)!==(m.rtl?'rtl':'ltr'))box.style.textAlign=tdir(m)==='rtl'?'right':'left';   // lines line up the text's way
  }else{
    if(hasReply)d.append(replyEl());
    const s=document.createElement('span');s.className='sep';s.textContent=': ';
    d.append(head,s,t);
  }
  if(PK){packDecor(d,d.querySelector('.box'),d.querySelector('.head'),bubbles,m.rtl,!!m.special);
    const bx=d.querySelector('.box');if(bx&&PK.theme.textures.scatter)bx.style.setProperty('--pktexp',`${-Math.floor(Math.random()*400)}px ${-Math.floor(Math.random()*400)}px`)}
  if(m.special)addSpecial(m,d,d.querySelector('.box'),bubbles);
  row.append(avatarEl(m),d);
  placeRow(row,m);
  shWatch(d);glWatch(d);msWatch(d);
}
function placeRow(row,m){
  // remember where the others are, add the row, then let the motion formulas glide them (obs_motion.js)
  const others=[...chat.children].filter(k=>k._mo&&!k._mo.leave),
        before=new Map(others.map(k=>[k,k.getBoundingClientRect().top]));
  chat.append(row);
  let live=[...chat.children].filter(k=>!(k._mo&&k._mo.leave));
  while(live.length>maxMsgs){const old=live.shift();if(m.old)old.remove();else moLeave(old,1)}
  moPlace(row,m,before);
  const fs=fadeSecs();
  if(fs>0){const left=m.old?Math.max(0,fs-(m.age||0)):fs;row._mo.fadeAt=row._mo.born+left;
    setTimeout(()=>{if(row.isConnected&&!row._mo.leave){row._mo.leave={t0:row._mo.fadeAt,d:moExitD()};
      setTimeout(()=>{moUnslice(row);row.remove()},moExitD()*1000+60)}},left*1000)}
  row._kinds=moKinds(m);
  if(!m.old){moReact(row,row._kinds);chTrigger(row._kinds,row)}
}
function setAvatar(a){
  for(const row of chat.querySelectorAll('.row')){
    if(row.dataset.uk!==a.user_key)continue;
    const old=row.querySelector('.avatar');
    if(old&&old.tagName!=='IMG')old.replaceWith(img(via(a.avatar,a.proxy),'avatar',''))}}
var LASTBARS=null;
function renderBars(list){LASTBARS=list;
  const ids=new Set(list.map(b=>b.id));
  for(const el of [...bars.children]) if(!ids.has(el.dataset.id)) el.remove();
  list.forEach((b,i)=>{let el=bars.querySelector(`[data-id="${b.id}"]`);
    if(!el){el=document.createElement('div');el.className='bar';el.dataset.id=b.id;
      el.innerHTML='<div class="trk"><div class="fill"><div class="flab"></div></div></div><div class="label"></div>';bars.append(el)}
    el.style.setProperty('--c',b.color||'#7c5cff');el._pal=b.pal||null;el.style.setProperty('--bs',b.scale||1);
    const T=cfg.bars_follow_theme!==false&&cfg.bars;                    // the chat theme's bar look: palette per bar
    if(T){const pal=b.pal||(T.palette&&T.palette.length?T.palette[i%T.palette.length]:[b.color,b.color]);   // b.pal: own colour
      el.style.setProperty('--f1',pal[0]);el.style.setProperty('--f2',pal[1]);
      if(pal[2])el.style.setProperty('--flabc',pal[2]);el.style.setProperty('--ftex',pal[3]||'none');   // contrast label + tinted texture
      if(T.segments)el.style.setProperty('--segw',(Math.max(1,el.clientWidth)/T.segments).toFixed(2)+'px')}
    const pct=Math.min(100,100*b.acc/Math.max(1,b.threshold));el.querySelector('.fill').style.width=pct+'%';el.style.setProperty('--fp',pct+'%');
    if(el.dataset.pct!==undefined&&pct>+el.dataset.pct)barFx(el,'progress');el.dataset.pct=pct;   // the theme's step-forward animation
    el.querySelector('.label').textContent=b.label;el.querySelector('.flab').textContent=b.label;
    el.style.setProperty('--barw',el.clientWidth+'px');
    if(bars.children[i]!==el)bars.insertBefore(el,bars.children[i])})}
function celebrate(id){const el=bars.querySelector(`[data-id="${id}"]`);if(!el)return;barFx(el,'complete');
  el.classList.remove('glow');void el.offsetWidth;el.classList.add('glow');
  setTimeout(()=>el.classList.remove('glow'),2200)}
function rain(r){
  if(NORAIN||BARSONLY||CHATONLY||(!RAINONLY&&cfg.rain_in_chat===false))return;
  const big=RAINONLY?Math.max(1,Math.min(3,innerHeight/600)):1;      // bigger drops on a 1080p canvas
  const n=Math.min(220,Math.round((r.amount||28)*(RAINONLY?1.5:1)));
  for(let i=0;i<n;i++){const el=document.createElement('div');el.className='drop';
    const size=(22+Math.random()*24)*big;el.style.left=(Math.random()*96)+'vw';el.style.top=-(size+14)+'px';
    el.style.setProperty('--dx',(Math.random()*80-40)+'px');el.style.setProperty('--rot',(Math.random()*500-250)+'deg');
    el.style.animationDuration=(2.2+Math.random()*1.8)+'s';el.style.animationDelay=(Math.random()*1.4)+'s';
    const drawn=r.pack?pkSrc(r.pack,r.image):GDRAWN[r.draw];       // a pack theme's own rain picture, or a built-in one
    if(r.draw){if(!drawn)return;el.style.height=size+'px';el.append(img(drawn,'',''))}
    else if(r.url){el.style.height=size+'px';el.append(img(via(r.url,''),'',r.name||''))}
    else{el.style.fontSize=size+'px';el.textContent=r.emoji||''}
    el.addEventListener('animationend',()=>el.remove());document.body.append(el)}}
// ── viewer count page ──
const VIEWERS=Q.get('viewers')==='only';
if(VIEWERS){document.body.classList.add('viewersonly');const vb=document.getElementById('viewers');
  if(Q.get('layout')==='column')vb.classList.add('col'); if(Q.get('align')==='right')vb.classList.add('right');
  vb.style.setProperty('--vs',Math.max(.4,Math.min(4,+(Q.get('size')||1))))}
const vShown={};
function vNum(el,key,to){const from=vShown[key]??to;vShown[key]=to;const n=el.querySelector('.n');
  if(from!==to){el.classList.add('bump');setTimeout(()=>el.classList.remove('bump'),260)}
  const t0=performance.now(),d=700;
  (function f(t){const k=Math.min(1,(t-t0)/d),e=1-Math.pow(1-k,3);n.textContent=Math.round(from+(to-from)*e).toLocaleString('en-US');
    if(k<1)requestAnimationFrame(f)})(t0)}
const EYE='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M1.5 12S5.5 4.5 12 4.5 22.5 12 22.5 12 18.5 19.5 12 19.5 1.5 12 1.5 12Z"/><circle cx="12" cy="12" r="3.2" fill="currentColor"/></svg>';
// per-link options, so several Viewers sources can look different: &total=0|1  &sites=kick,twitch | none
const Q_TOTAL=Q.has('total')?Q.get('total')!=='0':null;
const Q_SITES=Q.has('sites')?(Q.get('sites')==='none'?[]:Q.get('sites').toLowerCase().split(',')):null;
function renderViewers(v){if(!VIEWERS)return;const box=document.getElementById('viewers');
  const th=v.theme||{};const st=box.style;
  for(const [k,c] of [['--vacc','accent'],['--vacc2','accent2'],['--von','on_accent'],['--vbg','chip_bg'],['--vbd','chip_border'],['--vtx','chip_text'],['--vtb','total_border'],['--vrad','radius']])
    if(th[c])st.setProperty(k,th[c]);
  const items=v.items||[];const sites=Q_SITES??(v.sites||items.map(i=>i.platform));
  const showTotal=Q_TOTAL??(v.show_total!==false);
  const want=[];if(showTotal||!items.some(i=>sites.includes(i.platform)))want.push('total');
  for(const it of items)if(sites.includes(it.platform))want.push(it.platform);
  for(const el of [...box.children])if(!want.includes(el.dataset.k))el.remove();
  want.forEach((k,i)=>{let el=box.querySelector(`[data-k="${k}"]`);
    if(!el){el=document.createElement('div');el.className='vchip in'+(k==='total'?' total':'');el.dataset.k=k;
      el.innerHTML=k==='total'?`<span class="vdot"></span>${EYE}<span class="n">0</span><span class="lbl"></span>`
                              :`<img src="/logo/${k}.png" alt=""><span class="n">0</span>`;}
    if(box.children[i]!==el)box.insertBefore(el,box.children[i]||null);
    if(k==='total'){el.querySelector('.lbl').textContent=v.label||'viewers';vNum(el,k,v.total||0)}
    else vNum(el,k,(items.find(x=>x.platform===k)||{}).count||0)})}
// ── trigger media: one at a time, a few more wait in a queue ──
const mediaQ=[];let mediaBusy=false;
function showMedia(m){if(!RAINONLY)return; if(mediaBusy){if(mediaQ.length<5)mediaQ.push(m);return} playMedia(m)}
function nextMedia(){mediaBusy=false;const n=mediaQ.shift();if(n)playMedia(n)}
function dropMedia(d){const t=d&&d.tags;for(let i=mediaQ.length-1;i>=0;i--)if(!t||t.includes(mediaQ[i].tag))mediaQ.splice(i,1)}
function placeMedia(el,w,h,m){const W=innerWidth,H=innerHeight,mg=H*.04,pos=m.pos||'center';let s;
  if(pos==='fill')s=Math.min(W/w,H/h);else{const b=Math.max(.05,Math.min(1,(m.size||60)/100));s=Math.min(W*b/w,H*b/h)}
  const dw=w*s,dh=h*s;let x=(W-dw)/2,y=(H-dh)/2;
  if(pos!=='fill'){if(pos.includes('left'))x=mg;if(pos.includes('right'))x=W-mg-dw;
    if(pos.startsWith('top'))y=mg;if(pos.startsWith('bottom'))y=H-mg-dh}
  Object.assign(el.style,{left:x+'px',top:y+'px',width:dw+'px',height:dh+'px'})}
// ordinary browsers block sound until the page is clicked (OBS doesn't): play it silently and say so, a click turns it on
function soundHint(el){if(window.obsstudio||!el.volume)return;const b=document.createElement('div');b.id='sndhint';b.dir='auto';
  b.textContent=cfg.lang==='fa'?'🔇 برای شنیدن صدا اینجا کلیک کنید':'🔇 Click here to hear the sound';
  document.getElementById('sndhint')?.remove();document.body.append(b);
  const end=()=>{b.remove();clearInterval(t);removeEventListener('click',on);removeEventListener('keydown',on)};
  const on=()=>{if(el.isConnected)el.muted=false;end()};
  const t=setInterval(()=>{if(!el.isConnected||el.classList.contains('off'))end()},300);
  addEventListener('click',on);addEventListener('keydown',on)}
function playMedia(m){mediaBusy=true;const box=document.getElementById('media');const secs=+m.secs||0;let el,done=false,unname=()=>{};
  const close=()=>{if(done)return;done=true;unname();el.classList.remove('on');el.classList.add('off');
    if(el.tagName==='VIDEO'){const v0=el.volume;let k=0;const f=setInterval(()=>{k++;el.volume=Math.max(0,v0*(1-k/9));if(k>=9)clearInterval(f)},50)}
    setTimeout(()=>{el.remove();nextMedia()},480)};
  const show=(w,h)=>{if(done)return;placeMedia(el,w,h,m);unname=nmShow(el,m);requestAnimationFrame(()=>requestAnimationFrame(()=>el.classList.add('on')))};
  if(m.kind==='video'){el=document.createElement('video');el.className='mitem';el.playsInline=true;
    el.volume=Math.max(0,Math.min(1,(m.vol??80)/100));el.loop=secs>0;
    el.addEventListener('loadedmetadata',()=>show(el.videoWidth,el.videoHeight));
    el.addEventListener('ended',()=>{if(!secs)close()});el.addEventListener('error',close);
    el.src=m.url;box.append(el);
    el.play().catch(e=>{el.muted=true;if(!done&&e&&e.name==='NotAllowedError')soundHint(el);el.play().catch(close)});
    setTimeout(close,secs>0?Math.max(500,secs*1000-450):600000)}
  else{el=new Image();el.className='mitem';el.alt='';
    el.onload=()=>{show(el.naturalWidth,el.naturalHeight);
      const ms=secs>0?secs*1000:(m.kind==='gif'&&m.gif_ms>0?m.gif_ms:5000);setTimeout(close,Math.max(500,ms-450))};
    el.onerror=close;el.src=m.url+(m.url.includes('?')?'&':'?')+'t='+Date.now();box.append(el)}}
/*NAMESJS*/
// ── big theme effects ──
const MCH='ｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾄﾅﾆﾇﾈﾉﾊﾋﾌﾍﾎ0123456789';
function burst(b){if(RAINONLY||VIEWERS||BARSONLY)return;const L=document.getElementById('fxl');
  const row=[...chat.children].find(r=>r.dataset.mid===b.id);let x=innerWidth/2,y=innerHeight-60;
  if(row){moReact(row,new Set(['burst']));const m=row.querySelector('.msg');const r=(m||row).getBoundingClientRect();x=r.left+r.width/2;y=r.top+r.height/2;
    if(m){m.classList.remove('burst');void m.offsetWidth;m.classList.add('burst');setTimeout(()=>m.classList.remove('burst'),1700)}}
  const css=getComputedStyle(document.documentElement),user=css.getPropertyValue('--user').trim()||'#7cc4ff',bc=css.getPropertyValue('--bcraw').trim()||user;
  const add=(el,ms)=>{L.append(el);setTimeout(()=>el.remove(),ms)};
  const flash=(c,ms)=>{const f=document.createElement('div');f.className='fxflash';f.style.background=c;add(f,ms||1000)};
  if(b.pack_effect){packBurst(b,x,y);return}                          // a big effect from a downloaded pack
  if(GAMEFX.includes(b.fx)){gameBurst(b,x,y,L,add,flash,user,bc)}
  else fxBurst(b,x,y,L,add,flash,user,bc)}
// effect themes: falling code / lightning / embers behind the chat, like the app (chat_view._paint_bgfx).
// They are animations, not background: they follow "Animation opacity" (--fxa), not "Background opacity".
var FXBG={fx:'',cv:null,cols:null,emb:null,bolt:null,last:0,raf:0,tick:0};
function fxbgApply(c){const fx=(c&&c.theme_fx)||'',on=['matrix','thunder','fire'].includes(fx)&&!RAINONLY&&!VIEWERS&&showChat;
  if(!on){if(FXBG.cv)FXBG.cv.style.display='none';FXBG.fx='';return}
  if(!FXBG.cv){const cv=document.createElement('canvas');cv.id='fxbg';document.body.prepend(cv);FXBG.cv=cv}
  if(FXBG.fx!==fx){FXBG.cols=null;FXBG.emb=null;FXBG.bolt=null}
  FXBG.fx=fx;FXBG.cv.style.display='block';if(!FXBG.raf)FXBG.raf=requestAnimationFrame(fxbgTick)}
function fxbgTick(ms){FXBG.raf=0;if(!FXBG.fx)return;FXBG.raf=requestAnimationFrame(fxbgTick);
  if(ms-FXBG.tick<60)return;FXBG.tick=ms;                                   // ~15 fps, like the app
  const cv=FXBG.cv,ch=document.getElementById('chat'),r=ch.getBoundingClientRect();
  if(cv.width!==Math.round(r.width)||cv.height!==Math.round(r.height)){cv.width=Math.round(r.width);cv.height=Math.round(r.height)}
  cv.style.left=r.left+'px';cv.style.top=r.top+'px';
  const now=ms/1000,dt=Math.min(.2,Math.max(0,now-(FXBG.last||now)));FXBG.last=now;
  const g=cv.getContext('2d'),w=cv.width,h=cv.height,U=cfg.color_user||'#00ff41',B=cfg.border_color||U,R=(a,b)=>a+Math.random()*(b-a);
  g.clearRect(0,0,w,h);g.globalAlpha=1;
  if(FXBG.fx==='matrix'){const step=16,n=Math.max(1,Math.floor(w/step));
    if(!FXBG.cols||FXBG.cols.length!==n)FXBG.cols=Array.from({length:n},()=>[R(-h,h),R(60,160),Math.floor(R(6,17))]);
    g.font='14px Consolas,monospace';
    FXBG.cols.forEach((c,i)=>{c[0]+=c[1]*dt;if(c[0]-c[2]*step>h){c[0]=R(-200,0);c[1]=R(60,160);c[2]=Math.floor(R(6,17))}
      const head=Math.floor(c[0]/step);
      for(let k=0;k<c[2];k++){const row=head-k,y=row*step;if(y<-step||y>h+step)continue;
        g.globalAlpha=k===0?.75:.42*(1-k/c[2]);g.fillStyle=k===0?'#d8ffd8':U;
        g.fillText(MCH[((i*31+row*17+(k===0?Math.floor(now*6):0))%MCH.length+MCH.length)%MCH.length],i*step+2,y)}})}
  else if(FXBG.fx==='thunder'){let ev=FXBG.bolt;
    if(!ev||now>ev.t+ev.len+ev.gap){const x0=R(w*.1,w*.9),pts=[[x0,0]];let y=0,x=x0;const end=R(h*.45,h*.95);
      while(y<end){y+=R(14,34);x+=R(-26,26);pts.push([x,y])}
      let br=[];if(pts.length>4){let [bx,by]=pts[1+Math.floor(Math.random()*(pts.length/2-1))];br=[[bx,by]];
        for(let i=0,m=3+Math.floor(Math.random()*4);i<m;i++){by+=R(12,26);bx+=R(8,30)*(Math.random()<.5?-1:1);br.push([bx,by])}}
      ev=FXBG.bolt={t:now,len:.42,gap:R(3.5,8),pts,br}}
    const t=now-ev.t;
    if(t>=0&&t<ev.len){const f=(t<.08||(t>.16&&t<.3)?1:.35)*(1-t/ev.len);
      g.globalAlpha=.16*f;g.fillStyle=U;g.fillRect(0,0,w,h);g.lineCap=g.lineJoin='round';
      for(const [wd,a] of [[10,.1],[5,.25],[2.2,.9]]){g.globalAlpha=a*f;g.strokeStyle=wd<3?`color-mix(in srgb,${U} 40%,#fff)`:U;g.lineWidth=wd;
        for(const ln of [ev.pts,ev.br])if(ln.length>1){g.beginPath();ln.forEach(([px,py],j)=>j?g.lineTo(px,py):g.moveTo(px,py));g.stroke()}}}}
  else if(FXBG.fx==='fire'){const want=Math.max(12,Math.floor(w/14));FXBG.emb=FXBG.emb||[];const E=FXBG.emb;
    while(E.length<want)E.push([R(0,w),h+R(0,60),R(-12,12),R(30,90),R(1.6,3.6),R(0,6.28)]);
    for(const e of E){e[0]+=(e[2]+14*Math.sin(now*2+e[5]))*dt;e[1]-=e[3]*dt;
      const life=1-Math.max(0,Math.min(1,(h-e[1])/Math.max(1,h*.9)));
      if(e[1]<-10||life<=0){e[0]=R(0,w);e[1]=h+R(0,40);continue}
      g.globalAlpha=.85*life*(.6+.4*Math.sin(now*12+e[5]));g.fillStyle=`color-mix(in srgb,${U} ${Math.round(life*100)}%,${B})`;
      g.beginPath();g.arc(e[0],e[1],e[4],0,6.283);g.fill()}
    const gr=g.createLinearGradient(0,h,0,h*.6);gr.addColorStop(0,B);gr.addColorStop(1,'transparent');
    g.globalAlpha=.22*(.8+.2*Math.sin(now*7));g.fillStyle=gr;g.fillRect(0,h*.6,w,h*.4)}}
// big effects of the effect themes: several variants, one picked at random each time
const FXVAR={thunder:['strike','storm','arc'],matrix:['storm','glitch','wall'],fire:['burst','fireball','rise'],
  aurora:['wave','curtain','edges'],neon:['tear','sweep','spokes']};
function fxBurst(b,x,y,L,add,flash,user,bc){
  const pick=a=>a[Math.floor(Math.random()*a.length)], R=(a,b)=>a+Math.random()*(b-a), W=innerWidth, H=innerHeight;
  const v=pick(FXVAR[b.fx]||['']);
  const box=(css,ms)=>{const d=document.createElement('div');d.style.cssText='position:absolute;'+css;add(d,ms);return d};
  const jag=(x0,y0,x1,y1,j,hor)=>{const n=Math.max(6,Math.round(Math.abs(hor?x1-x0:y1-y0)/26)),p=[[x0,y0]];
    for(let i=1;i<n;i++){const t=i/n;p.push(hor?[x0+(x1-x0)*t,y0+(y1-y0)*t+(Math.random()*2-1)*j]:[x0+(x1-x0)*t+(Math.random()*2-1)*j,y0+(y1-y0)*t])}
    p.push([x1,y1]);return p};
  const bolts=(lines,ms,cls)=>{const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('class',cls||'fxsvg');
    for(const [w,o,c] of [[18,.12,user],[9,.3,user],[4.5,.8,`color-mix(in srgb,${user} 70%,#fff)`],[1.8,1,'#fff']])
      for(const ln of lines){const pl=document.createElementNS('http://www.w3.org/2000/svg','polyline');
        pl.setAttribute('points',ln.map(q=>q.join(',')).join(' '));pl.setAttribute('stroke',c);pl.setAttribute('stroke-width',w);
        pl.setAttribute('stroke-opacity',o);svg.append(pl)}
    add(svg,ms||1000);return svg};
  const strike=(sx,sy)=>{const l=[jag(sx+R(-.3,.3)*W*.6,0,sx,sy,30)];
    for(let i=0;i<3;i++){const p0=l[0][1+Math.floor(Math.random()*(l[0].length-3))];l.push(jag(p0[0],p0[1],p0[0]+R(-140,140),p0[1]+R(50,160),18))}
    flash(`color-mix(in srgb,${user} 50%,#fff)`);bolts(l)};
  const embers=(pts,dyMin,dyMax,ms)=>{for(const [ex,ey,dl] of pts){const e=document.createElement('div');e.className='fxember';
    const s=6+Math.random()*14;e.style.setProperty('--s',s+'px');e.style.left=(ex-s/2)+'px';e.style.top=(ey-s/2)+'px';
    e.style.setProperty('--dx',(R(-1,1)*140)+'px');e.style.setProperty('--dy',(-R(dyMin,dyMax))+'px');
    e.style.setProperty('--d',R(.9,1.6)+'s');e.style.animationDelay=(dl||0)+'s';add(e,ms||2000)}};
  if(b.fx==='thunder'){
    if(v==='storm'){strike(x,y);setTimeout(()=>strike(R(.1,.9)*W,R(.4,.95)*H),R(300,450));setTimeout(()=>strike(R(.1,.9)*W,R(.4,.95)*H),R(650,900))}
    else if(v==='arc'){const m=jag(0,y+R(-30,30),W,y+R(-30,30),26,true);const l=[m];
      for(let i=0;i<4;i++){const q=m[1+Math.floor(Math.random()*(m.length-2))];l.push(jag(q[0],q[1],q[0]+R(30,120),q[1]+R(-90,90),14,true))}
      const svg=bolts(l,1050,'fxsvg');svg.animate([{opacity:1},{opacity:.3},{opacity:1},{opacity:.5},{opacity:1},{opacity:0}],{duration:1000});
      flash(`color-mix(in srgb,${user} 40%,#fff)`,700)}
    else strike(x,y)}
  else if(b.fx==='matrix'){
    if(v==='glitch'){flash(user,400);for(let i=0;i<22;i++){const t0=R(0,600),d=box(`left:0;right:0;top:${R(0,H)}px;height:${R(4,26)}px;`+
        `background:color-mix(in srgb,${user} 55%,transparent);opacity:0`,1200);
        d.animate([{opacity:.75,transform:`translateX(${R(-60,60)}px)`},{opacity:0,transform:`translateX(${R(-60,60)}px)`}],{duration:R(80,250),delay:t0,fill:'forwards'})}}
    else if(v==='wall'){let t='';for(let r=0;r<9;r++){let line='';for(let c=0;c<W/14;c++)line+=MCH[Math.floor(Math.random()*MCH.length)];t+=line+'\n'}
      const d=box(`left:0;right:0;top:0;font:bold 15px Consolas,monospace;line-height:17px;white-space:pre;overflow:hidden;color:${user};text-shadow:0 0 6px ${user}`,1600);
      d.textContent=t;d.animate([{transform:'translateY(-170px)'},{transform:`translateY(${H+20}px)`}],{duration:1500,fill:'forwards'})}
    else{flash(user,500);
      for(let i=0;i<Math.max(14,W/24);i++){const c=document.createElement('div');c.className='fxcode';
        let t='';const n=8+Math.floor(Math.random()*10);for(let j=0;j<n;j++)t+=MCH[Math.floor(Math.random()*MCH.length)]+'\n';
        c.textContent=t;c.style.left=(Math.random()*100)+'vw';c.style.setProperty('--d',R(.7,1.3)+'s');
        c.style.setProperty('--dl',R(0,.45)+'s');add(c,1700)}}}
  else if(b.fx==='fire'){
    const boom=()=>{embers(Array.from({length:70},()=>[x+R(-40,40),y,0]),140,460,1800);
      flash(`radial-gradient(circle at ${x}px ${y}px,color-mix(in srgb,${bc} 70%,transparent),transparent 40%)`,1000)};
    if(v==='rise'){embers(Array.from({length:110},()=>[R(0,W),H+10,R(0,.7)]),220,H*.8,2600);
      flash(`linear-gradient(to top,color-mix(in srgb,${bc} 55%,transparent),transparent 55%)`,1800)}
    else if(v==='fireball'){const left=Math.random()<.5,x0=left?-40:W+40,y0=R(0,H*.35);
      const d=box(`left:0;top:0;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;`+
        `background:radial-gradient(circle,#fffbe0,${user} 45%,${bc} 75%,transparent);box-shadow:0 0 30px ${bc}`,560);
      d.animate([{transform:`translate(${x0}px,${y0}px)`},{transform:`translate(${(x0+x)/2}px,${Math.min(y0,y)-60}px)`},{transform:`translate(${x}px,${y}px)`}],{duration:500,fill:'forwards'});
      setTimeout(boom,500)}
    else boom()}
  else if(b.fx==='aurora'){
    if(v==='curtain'){for(let i=0;i<7;i++){const hue=Math.round(R(100,300)),w=R(40,110);
        const d=box(`top:0;bottom:0;left:${R(0,W)}px;width:${w}px;filter:blur(6px);opacity:0;`+
          `background:linear-gradient(transparent,hsla(${hue},90%,65%,.45) 45%,hsla(${hue},90%,65%,.06))`,2200);
        d.animate([{opacity:0,transform:'translateX(0)'},{opacity:1,transform:`translateX(${R(-40,40)}px)`,offset:.5},{opacity:0,transform:`translateX(${R(-40,40)}px)`}],{duration:2100,fill:'forwards'})}}
    else if(v==='edges'){for(const side of [0,1])for(let j=0;j<6;j++){      // aurora ribbons flow down both sides
        const d=box(`top:0;bottom:0;${side?'right':'left'}:${4+j*5}px;width:${5-j*.6}px;border-radius:3px;opacity:0;`+
          `background:linear-gradient(hsla(${120+j*29},90%,65%,.1),hsla(${150+j*29},90%,65%,${.34*(1-j/7)}),hsla(${190+j*29},90%,65%,.1));background-size:100% 200%`,1850);
        d.animate([{opacity:0,transform:'translateX(0)',backgroundPosition:'0 0'},{opacity:1,transform:`translateX(${side?-6:6}px)`,offset:.5},
          {opacity:0,transform:'translateX(0)',backgroundPosition:'0 100%'}],{duration:1800,fill:'forwards'})}}
    else{const w=document.createElement('div');w.className='fxwave';add(w,1900)}}
  else{                                                     // neon themes
    if(v==='sweep'){flash(bc,350);const d=box(`left:0;right:0;top:0;height:4px;background:${user};box-shadow:0 0 12px ${bc},0 0 26px ${bc}`,1200);
      d.animate([{transform:'translateY(-10px)'},{transform:`translateY(${H+10}px)`}],{duration:1100,fill:'forwards'})}
    else if(v==='spokes'){for(let i=0;i<14;i++){const a=R(0,360),c=i%2?user:bc;
        const d=box(`left:${x}px;top:${y}px;width:${Math.max(W,H)*.9}px;height:3px;transform-origin:0 50%;background:linear-gradient(90deg,transparent 30%,${c});box-shadow:0 0 10px ${c};opacity:0`,1300);
        d.animate([{transform:`rotate(${a}deg) scaleX(.05)`,opacity:1},{transform:`rotate(${a}deg) scaleX(1)`,opacity:0}],{duration:1200,fill:'forwards'})}}
    else{flash(bc,200);for(let i=0;i<11;i++){const c=i%2?user:bc;                // the chat tears into glitchy colour bars
        const d=box(`left:${R(-20,W*.6)}px;top:${y+R(-70,70)}px;width:${R(40,W*.7)}px;height:${R(2,9)}px;background:${c};opacity:0`,950);
        d.animate([{opacity:.5,transform:`translateX(${R(-30,30)}px)`},{opacity:.5,transform:`translateX(${R(-30,30)}px)`,offset:.3},{opacity:0}],{duration:900,easing:'steps(6)',fill:'forwards'})}
      for(const [o,c] of [[-3,'#00ffff'],[3,'#ff00aa']]){const d=box(`left:0;right:0;top:${y+o}px;height:1.5px;background:${c};opacity:0`,950);
        d.animate([{opacity:.6},{opacity:.6,transform:'translateY(3px)',offset:.5},{opacity:0,transform:'translateY(-3px)'}],{duration:900,easing:'steps(5)',fill:'forwards'})}}}}
/*GAMEJS*/
/*MOTIONJS*/
/*SHAPEJS*/
/*CHARJS*/
/*PACKJS*/
/*STREAMERJS*/
/*CHATGAMEJS*/
/*GLASSJS*/
/*BARFXJS*/
// ── special users: their own animated look (drawn here; Dr Plague's figure is logo/drplague.gif) ──
const SP_CROW='<svg class="crow" viewBox="0 0 30 20"><path class="w2" fill="#1c1a22" d="M12 10Q15 2 20 2Q17 8 15 11Z"/>'+
  '<path fill="#0a090d" d="M8 10 0 13 1 8Z"/><ellipse fill="#0a090d" cx="13" cy="11" rx="7" ry="4"/><circle fill="#0a090d" cx="20" cy="8" r="3.4"/>'+
  '<path fill="#4a4652" d="M22.5 6.8 28 8.8 22.5 9.9Z"/><circle fill="#ffcc33" cx="21.2" cy="7.2" r=".9"/>'+
  '<path class="w1" fill="#141218" d="M10 11Q12 0 18 0Q15 8 14 12Z"/></svg>';
const SP_FEATHER='<svg viewBox="0 0 10 20"><path fill="#1a1622" d="M5 0Q9 10 5 20Q1 10 5 0Z"/><path stroke="#6a5c7a" stroke-width=".6" d="M5 0V22"/></svg>';
const SP_TV_BODY='<svg viewBox="0 0 100 130"><defs><linearGradient id="sphg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2b1236"/>'+
  '<stop offset="1" stop-color="#7a2a6a"/></linearGradient></defs>'+
  '<path fill="url(#sphg)" d="M26 48C10 70 16 100 22 122L36 112 40 70H60L64 112 78 122C84 100 90 70 74 48Z"/>'+
  '<path fill="#3a1846" d="M24 52C6 56 4 84 12 100C10 86 16 66 26 60Z"/><path fill="#3a1846" d="M76 52C94 56 96 84 88 100C90 86 84 66 74 60Z"/>'+
  '<g fill="#ff4fa3"><ellipse cx="20" cy="52" rx="3.4" ry="2.4"/><ellipse cx="26" cy="52" rx="3.4" ry="2.4"/>'+
  '<ellipse cx="74" cy="52" rx="3.4" ry="2.4"/><ellipse cx="80" cy="52" rx="3.4" ry="2.4"/></g>'+
  '<path fill="#f2f2f6" d="M36 97H64L76 131H24Z"/><path fill="#1d2a55" d="M34 97H66L70 108 50 118 30 108Z"/>'+
  '<path stroke="#fff" stroke-width="1.2" fill="none" d="M33 104 50 113 67 104"/>'+
  '<path fill="#e0263f" d="M50 115 42 111 43 121ZM50 115 58 111 57 121Z"/><circle fill="#e0263f" cx="50" cy="115" r="2.2"/>'+
  '<rect fill="#f1d3c0" x="46" y="88" width="8" height="10"/></svg>';
const SP_TV_HEAD='<svg viewBox="0 0 100 130"><defs><linearGradient id="spcg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e7dcc4"/>'+
  '<stop offset="1" stop-color="#a4977c"/></linearGradient></defs>'+
  '<path stroke="#d9d2c2" stroke-width="1.4" d="M44 42 30 16M56 42 72 14"/><circle fill="#ff4fa3" cx="30" cy="16" r="2.4"/><circle fill="#ff4fa3" cx="72" cy="14" r="2.4"/>'+
  '<rect fill="url(#spcg)" x="20" y="40" width="60" height="50" rx="9"/><rect fill="#6e6452" x="22" y="86" width="56" height="4" rx="2"/>'+
  '<circle fill="#6e6452" cx="72" cy="54" r="3"/><circle fill="#6e6452" cx="72" cy="64" r="2.4"/>'+
  '<g fill="#6e6452"><rect x="68.5" y="72" width="7" height="1.4"/><rect x="68.5" y="75.2" width="7" height="1.4"/><rect x="68.5" y="78.4" width="7" height="1.4"/></g>'+
  '<rect fill="#0b0e14" x="26" y="46" width="38" height="38" rx="7"/></svg>';
const SP_TV_FACE='<svg viewBox="0 0 100 130"><g stroke="#e9fbff" stroke-width="2.2" fill="none"><ellipse cx="37" cy="58" rx="4.2" ry="5"/>'+
  '<ellipse cx="53" cy="58" rx="4.2" ry="5"/></g><circle fill="#ff2a6d" cx="37" cy="59" r="1.3"/><circle fill="#ff2a6d" cx="53" cy="59" r="1.3"/>'+
  '<path fill="#e9fbff" fill-opacity=".9" stroke="#e9fbff" stroke-width="1.2" d="M30 68Q45 82 60 68Q45 76 30 68Z"/>'+
  '<path stroke="#0b0e14" stroke-width=".9" d="M33.8 69V71.5M37.5 69V73.5M41.3 69V75M45 69V75.5M48.8 69V75M52.5 69V73.5M56.3 69V71.5"/>'+
  '<rect x="26" y="46" width="38" height="38" rx="7" fill="none" stroke="#fff" stroke-opacity=".25"/></svg>';
const SP_SAUSAGE=__HOTDOG__;
const SP_CHAIR=__CHAIR__;   // the Sandali gaming chair (obs_streamer.py)   // R3sTivE's hot dog (obs_streamer.py)
const SP_NOISE=(()=>{const c=document.createElement('canvas');c.width=96;c.height=64;const x=c.getContext('2d'),d=x.createImageData(96,64);
  for(let i=0;i<d.data.length;i+=4){const v=Math.random()*255|0;d.data[i]=d.data[i+1]=d.data[i+2]=v;d.data[i+3]=255}
  x.putImageData(d,0,0);return 'url('+c.toDataURL()+')'})();
document.documentElement.style.setProperty('--spnoise',SP_NOISE);
const SP_LINES=["Interesting...","I already knew.","Obviously.","Case closed.","Hmm... clever."];   // English only
const SP_KT='keyTimes="0;.0692;.2231;.2923;1" dur="6.5s" repeatCount="indefinite" begin="BEGIN"';
const SP_DET='<svg viewBox="0 0 100 130"><ellipse cx="50" cy="127" rx="24" ry="3" fill="#000" fill-opacity=".22"/>'+
  '<path fill="#3a2a20" d="M33 122H46L47 128H29Z"/><path fill="#4a372a" d="M52 122H64L71 128H52Z"/>'+
  '<path fill="#80838a" d="M36 96H50L47 123H35Z"/><path fill="#6c6f76" d="M50 96H64V123H52Z"/><path fill="#5d6067" d="M50 96H52L55 123H52Z"/>'+
  '<path fill="#7d8087" d="M31 53 25 74 29 93H36V72Z"/>'+
  '<path fill="#a2a5ac" d="M30 54 38 48H50V100L48 106 28 104Z"/><path fill="#878a92" d="M50 48H62L70 54 72 104 52 106 50 100Z"/>'+
  '<path fill="#4b4e55" d="M43 50H57V92L50 97 43 92Z"/><path fill="#3e4147" d="M50 50H57V92L50 97Z"/>'+
  '<g fill="#2a2c30"><circle cx="50.5" cy="64" r="1.1"/><circle cx="50.5" cy="72" r="1.1"/><circle cx="50.5" cy="80" r="1.1"/></g>'+
  '<path fill="#f4f4f2" d="M44 48H56L50 63Z"/><path fill="#dcdcd8" d="M50 48H56L50 63Z"/>'+
  '<path fill="#b8bbc1" d="M38 48H44L50 66 41 60Z"/><path fill="#9c9fa6" d="M62 48H56L50 66 59 60Z"/>'+
  '<path stroke="#5d6067" stroke-width=".9" d="M30 90H37"/>'+
  '<path fill="#d9a77f" d="M46 40H54V49H46Z"/><path fill="#f2c9a3" d="M41 22 57 19 62 29 60 39 52 46 44 43 40 33Z"/>'+
  '<path fill="#dcae86" d="M57 19 62 29 60 39 52 46 55 31Z"/><path fill="#e2b28c" d="M39 29 42 28 43 36 40 35Z"/>'+
  '<path fill="#5b3a22" d="M38 27 36 16 43 9 53 7 61 10 64 17 61 23 57 18 49 20 43 19 41 27Z"/>'+
  '<path fill="#7a4f2e" d="M43 9 53 7 61 10 55 13 47 14Z"/><path fill="#4a2f1b" d="M61 10 64 17 61 23 59 15Z"/>'+
  '<g fill="#3a2416"><ellipse cx="52" cy="29.5" rx="1.2" ry="1.4"/><ellipse cx="58.4" cy="29" rx="1" ry="1.3"/>'+
  '<animate attributeName="opacity" values="1;0;0;1;1" calcMode="discrete" '+SP_KT+'/></g>'+
  '<g stroke="#3a2416" stroke-width="1.2" fill="none" opacity="0"><path d="M49.5 29Q51.5 31 53.5 29M56 29Q58 31 60 29"/>'+
  '<animate attributeName="opacity" values="0;1;1;0;0" calcMode="discrete" '+SP_KT+'/></g>'+
  '<path stroke="#3a2416" stroke-width="1.3" stroke-linecap="round" fill="none" d="M49.5 26.5 54 25.8M56.5 23.4 60.5 25M51 38.5Q55.5 40.5 59.5 36"/>'+
  '<path fill="#878a92" d="M66 51 71 53 77 77 71 80Z"/>'+
  '<line x1="74" y1="78" x2="64" y2="70" stroke="#80838a" stroke-width="7" stroke-linecap="round">'+
  '<animate attributeName="x2" values="64;57.5;57.5;64;64" '+SP_KT+'/><animate attributeName="y2" values="70;45;45;70;70" '+SP_KT+'/></line>'+
  '<g transform="translate(64 70)"><animateTransform attributeName="transform" type="translate" values="64 70;57.5 45;57.5 45;64 70;64 70" '+SP_KT+'/>'+
  '<g><animateTransform attributeName="transform" type="rotate" values="0;-28;-28;0;0" '+SP_KT+'/>'+
  '<path fill="#2f9f98" d="M-4-10H8L7 1H-3Z"/><path fill="#46c1b8" d="M-4-10H2V1H-3Z"/><ellipse cx="2" cy="-10" rx="6" ry="1.4" fill="#4a2b17"/>'+
  '<path d="M-5-8A3 3 0 0 0-5-2" stroke="#2f9f98" stroke-width="1.8" fill="none"/><circle cx="-4" cy="-3" r="3.1" fill="#f2c9a3"/>'+
  '<g class="dst" stroke="#f5efe6" stroke-width="1" fill="none" stroke-linecap="round"><path d="M-1-12q1.4-3 0-6t0-6"/><path d="M2.2-12q1.4-3 0-6t0-6"/>'+
  '<path d="M5.4-12q1.4-3 0-6t0-6"/><animate attributeName="opacity" values=".6;0;0;0;.6" '+SP_KT+'/></g></g></g></svg>';
function addSpecial(m,d,box,bubbles){
  const k=m.special; if(!k)return;
  if(k.startsWith('pack:')){packLook(m,d,box,bubbles);return}          // a look from a downloaded pack
  d.classList.add('sp','sp-'+k);
  const tint=()=>{const t=document.createElement('div');t.className='sptint';return t};
  const tn=tint();(bubbles?box:d).prepend(tn);
  if(bubbles&&k!=='sausage'){const h=d.querySelector('.head');if(h){const t=tint();t.style.border='none';t.style.boxShadow='none';h.prepend(t)}}
  const x=document.createElement('div');x.className='spx';
  const c=document.createElement('div');c.className='spc';
  const delay=-(Math.random()*6).toFixed(2)+'s';
  if(k==='plague'){
    c.style.aspectRatio='auto';c.style.width='100%';
    c.innerHTML='<div class="spmoon"></div>';
    const f=document.createElement('div');f.className='spfig';f.style.animationDelay=delay;
    f.append(img('/logo/drplague.gif','',''));
    c.style.display='flex';c.style.justifyContent='center';c.append(f);
    for(const r of ['','r2']){const o=document.createElement('div');o.className='sporb '+r;o.innerHTML='<i>'+SP_CROW+'</i>';d.append(o)}
    const host=bubbles?box:d;
    for(const [l,dl] of [['22%','-1s'],['58%','-3.6s']]){const fe=document.createElement('div');fe.className='spfeather';
      fe.style.left=l;fe.style.animationDelay=dl;fe.innerHTML=SP_FEATHER;host.append(fe)}
  }else if(k==='tvgirl'){
    c.innerHTML=SP_TV_BODY+'<div class="tvh">'+SP_TV_HEAD+'<div class="tvs"></div><div class="tvf">'+SP_TV_FACE+'</div></div>';
    c.querySelector('.tvf').style.animationDelay=delay;
  }else if(k==='detective'){
    c.classList.add('dt');c.innerHTML=SP_DET.replaceAll('BEGIN',delay);
    const mg=document.createElement('div');mg.className='spmag';mg.style.animationDelay=delay;tn.append(mg);
    const say=document.createElement('div');say.className='spsay';
    SP_LINES.forEach((t,i)=>{const s=document.createElement('span');s.textContent=t;s.dir='ltr';s.style.animationDelay=(i*4.5)+'s';say.append(s)});
    x.append(say);
  }else if(k==='scorpion'){
    spScorpion(c,x,tn,d,box,bubbles);
  }else if(k==='chair'){
    c.innerHTML=SP_CHAIR;
  }else if(k==='lolita'){
    spLolita(c,tn);
  }else if(k==='otokex'){
    spOtokex(c,x,tn,d,m);
  }else if(k==='dawn'){
    spDawn(c,tn);
  }else if(k==='sausage'){
    c.innerHTML=SP_SAUSAGE;c.classList.add('ss');c.style.setProperty('--ssd',-(Math.random()*18.9).toFixed(2)+'s');
    // the run goes along the top edge of the box (bubbles) / the line (compact), toward the text and back
    requestAnimationFrame(()=>{const host=bubbles?box:d;if(!host)return;const bw=host.offsetWidth,sw=x.offsetWidth;
      const dist=Math.max(0,Math.min(bw-sw*1.4,bw*.7));c.style.setProperty('--runx',(m.rtl?dist:-dist)+'px');
      if(bubbles)c.style.setProperty('--runy',(box.offsetTop+2-d.offsetHeight)+'px')});
    const word=m.sp_text||'haha';
    for(const w of [word,/^[\x00-\x7f]*$/.test(word)?word.slice(0,2).toUpperCase():word,word]){
      const b=document.createElement('span');b.className='spha';b.textContent=w;x.append(b)}
  }
  x.prepend(c);d.append(x);
}
function connect(){const es=new EventSource('/events');
  es.addEventListener('burst',e=>burst(JSON.parse(e.data)));
  es.addEventListener('media',e=>showMedia(JSON.parse(e.data)));
  es.addEventListener('media_drop',e=>dropMedia(JSON.parse(e.data)));
  es.addEventListener('viewers',e=>renderViewers(JSON.parse(e.data)));
  es.addEventListener('rain',e=>rain(JSON.parse(e.data)));
  es.addEventListener('avatar',e=>setAvatar(JSON.parse(e.data)));
  es.addEventListener('cards',e=>fixCards(JSON.parse(e.data)));
  es.addEventListener('config',e=>applyCfg(JSON.parse(e.data)));
  if(!RAINONLY)es.addEventListener('msg',e=>addMsg(JSON.parse(e.data)));
  es.addEventListener('progress',e=>renderBars(JSON.parse(e.data)));
  es.addEventListener('celebrate',e=>celebrate(JSON.parse(e.data).id));
  es.addEventListener('chatgame',e=>chatGame(JSON.parse(e.data)));
  es.addEventListener('clear',()=>{for(const r of chat.children)moUnslice(r);chat.innerHTML='';seen.clear()});
  es.addEventListener('delete',e=>{const ids=new Set(JSON.parse(e.data).ids||[]);
    for(const row of [...chat.children])if(ids.has(row.dataset.mid))moLeave(row,0.6)});
  es.onerror=()=>{es.close();setTimeout(connect,2000)}}   // keep messages; replays are de-duplicated
connect();
</script></body></html>
"""

from obs_game import GAME_CSS, GAME_JS                  # game themes (textures, backgrounds, big effects)  # noqa: E402
PAGE = PAGE.replace("/*GAMECSS*/", GAME_CSS).replace("/*GAMEJS*/", GAME_JS)
from obs_motion import MATH_JS, MOTION_CSS, MOTION_JS   # message motion from formulas (motion.py)  # noqa: E402
PAGE = PAGE.replace("/*MOTIONCSS*/", MOTION_CSS).replace("/*MOTIONJS*/", MATH_JS + MOTION_JS)
from obs_shape import SHAPE_CSS, SHAPE_JS              # message shapes (msg_shape.py)  # noqa: E402
PAGE = PAGE.replace("/*SHAPECSS*/", SHAPE_CSS).replace("/*SHAPEJS*/", SHAPE_JS)
from obs_chars import CHAR_CSS, CHAR_JS                # characters that act on messages (characters.py)  # noqa: E402
PAGE = PAGE.replace("/*CHARCSS*/", CHAR_CSS).replace("/*CHARJS*/", CHAR_JS)
from obs_packs import PACK_CSS, PACK_JS                 # downloaded packs (themes + user looks from files)  # noqa: E402
PAGE = PAGE.replace("/*PACKCSS*/", PACK_CSS).replace("/*PACKJS*/", PACK_JS)
from obs_names import NAMES_JS                         # the donor's name over a donation's video (media_names.py)  # noqa: E402
PAGE = PAGE.replace("/*NAMESJS*/", NAMES_JS)
from obs_glass import GLASS_CSS, GLASS_JS              # iOS-style glass themes (glass.py)  # noqa: E402
from obs_bars import BARFX_CSS, BARFX_JS              # trigger bar animations (bar_fx.py)  # noqa: E402
from obs_games import CHATGAME_CSS, CHATGAME_JS        # chat games: the game box (games.py)  # noqa: E402
PAGE = PAGE.replace("/*CHATGAMECSS*/", CHATGAME_CSS + BARFX_CSS + GLASS_CSS).replace("/*CHATGAMEJS*/", CHATGAME_JS)
PAGE = PAGE.replace("/*GLASSJS*/", GLASS_JS)
PAGE = PAGE.replace("/*BARFXJS*/", BARFX_JS)
from obs_streamer import (CHAIR_CSS, CHAIR_JS, CHAIR_SVG, HOTDOG_SVG, LOLITA_CSS, LOLITA_JS,  # noqa: E402
                          OTOKEX_CSS, OTOKEX_JS, DAWN_CSS, DAWN_JS, SAUSAGE_CSS,
                          STREAMER_CSS, STREAMER_JS)   # streamer themes + specials  # noqa: E402
PAGE = (PAGE.replace("/*STREAMERCSS*/", STREAMER_CSS).replace("/*STREAMERJS*/", STREAMER_JS + CHAIR_JS + LOLITA_JS + OTOKEX_JS + DAWN_JS)
        .replace("/*SAUSAGECSS*/", SAUSAGE_CSS + CHAIR_CSS + LOLITA_CSS + OTOKEX_CSS + DAWN_CSS).replace("__HOTDOG__", repr(HOTDOG_SVG))
        .replace("__CHAIR__", repr(CHAIR_SVG)))

# "Message opacity" for the colours and pictures written straight into the themes' message rules (obs_fade.py)
from obs_fade import MA_IMG_JS, OUTLINE_CSS, OUTLINE_JS, fade as _fade  # noqa: E402
_a, _b = PAGE.index("<style>") + 7, PAGE.index("</style>")
_css, _imgs = _fade(PAGE[_a:_b])
PAGE = PAGE[:_a] + _css + OUTLINE_CSS + PAGE[_b:]
PAGE = PAGE.replace("let cfg={};\n", "let cfg={};\nconst MA_IMGVARS=" + json.dumps(_imgs) + ";\n" + MA_IMG_JS + OUTLINE_JS, 1)
from obs_pin import install as _pin                    # the pinned message (pin_view.py)  # noqa: E402
PAGE = _pin(PAGE)
