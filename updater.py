"""Check GitHub for a newer RetChat and download it.

Only the public "latest release" information of the RetChat repository is read
(no personal data is sent).  Windows' proxy settings and certificate store are
used, like the rest of RetChat.  Everything here blocks, so call it from a
background thread.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Callable, Optional, Tuple

REPO = "DrPlaguePutMask/RetChat"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
UA = "RetChat-update-check"


def parse_version(text: str) -> Tuple[int, ...]:
    """'v4.1' / 'RetChat 4.0.2' → (4, 1) / (4, 0, 2); () when there is no number."""
    m = re.search(r"\d+(?:\.\d+)*", text or "")
    return tuple(int(x) for x in m.group(0).split(".")) if m else ()


def is_newer(latest: str, current: str) -> bool:
    a, b = parse_version(latest), parse_version(current)
    n = max(len(a), len(b))
    return bool(a) and (a + (0,) * (n - len(a))) > (b + (0,) * (n - len(b)))


def _opener():
    try:
        from connectors import ssl_context              # Windows certificates (antivirus / company networks)
        ctx = ssl_context()
    except Exception:
        ctx = None
    handlers = [urllib.request.ProxyHandler()]          # Windows proxy settings, if any
    if ctx is not None:
        handlers.append(urllib.request.HTTPSHandler(context=ctx))
    return urllib.request.build_opener(*handlers)


def check(current: str, timeout: float = 15.0) -> Optional[dict]:
    """The latest release if it is newer than *current*, else None.  Raises on network errors."""
    req = urllib.request.Request(API, headers={"User-Agent": UA, "Accept": "application/vnd.github+json"})
    with _opener().open(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    tag = data.get("tag_name") or data.get("name") or ""
    if data.get("draft") or data.get("prerelease") or not is_newer(tag, current):
        return None
    exe = next((a for a in data.get("assets") or [] if str(a.get("name", "")).lower().endswith(".exe")), None)
    return {"version": ".".join(map(str, parse_version(tag))), "tag": tag,
            "page": data.get("html_url") or f"https://github.com/{REPO}/releases/latest",
            "url": exe.get("browser_download_url") if exe else None,
            "name": exe.get("name") if exe else None, "size": int(exe.get("size") or 0) if exe else 0}


def download_dir() -> Path:
    """Next to the running RetChat.exe when that folder is writable, else the Downloads folder."""
    if getattr(sys, "frozen", False):
        here = Path(sys.executable).resolve().parent
        if os.access(here, os.W_OK):
            return here
    down = Path.home() / "Downloads"
    return down if down.is_dir() else Path.home()


def download(info: dict, folder: Optional[Path] = None,
             progress: Optional[Callable[[int, int], None]] = None,
             cancelled: Optional[Callable[[], bool]] = None) -> Path:
    """Download the release's exe (resumes nothing; writes <name>.part then renames). Returns its path."""
    if not info.get("url"):
        raise RuntimeError("this release has no Windows exe")
    folder = Path(folder or download_dir())
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / (info.get("name") or f"RetChat_{info['version']}.exe")
    total = int(info.get("size") or 0)
    if target.exists() and total and target.stat().st_size == total:
        if progress:
            progress(total, total)
        return target                                    # already downloaded earlier
    part = target.with_suffix(target.suffix + ".part")
    req = urllib.request.Request(info["url"], headers={"User-Agent": UA})
    done = 0
    with _opener().open(req, timeout=30) as r, open(part, "wb") as f:
        total = int(r.headers.get("Content-Length") or total or 0)
        while True:
            if cancelled and cancelled():
                raise RuntimeError("cancelled")
            chunk = r.read(256 * 1024)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if progress:
                progress(done, total)
    if total and done != total:
        part.unlink(missing_ok=True)
        raise RuntimeError(f"download incomplete ({done} of {total} bytes)")
    if target.exists():
        target.unlink()
    part.rename(target)
    return target


def launch(path: Path) -> None:
    """Start the downloaded RetChat (as its own fresh copy) – the caller then closes the old one."""
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    subprocess.Popen([str(path)], cwd=str(Path(path).parent), env=env, close_fds=True)
