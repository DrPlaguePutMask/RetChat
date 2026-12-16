"""Check GitHub for a newer RetChat and download it.

Only the public "latest release" information of the RetChat repository is read
(no personal data is sent).  Windows' proxy settings and certificate store are
used, like the rest of RetChat.  Everything here blocks, so call it from a
background thread.
"""

from __future__ import annotations

import hashlib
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
    assets = data.get("assets") or []
    exe = next((a for a in assets if str(a.get("name", "")).lower().endswith(".exe")), None)
    # the file's SHA-256: GitHub's own digest of the uploaded file, else the release's "<name>.sha256" file
    digest = str((exe or {}).get("digest") or "")
    sha_file = next((a for a in assets if exe and str(a.get("name", "")).lower() == str(exe.get("name", "")).lower() + ".sha256"), None)
    return {"version": ".".join(map(str, parse_version(tag))), "tag": tag,
            "page": data.get("html_url") or f"https://github.com/{REPO}/releases/latest",
            "url": exe.get("browser_download_url") if exe else None,
            "name": exe.get("name") if exe else None, "size": int(exe.get("size") or 0) if exe else 0,
            "sha256": digest.split(":", 1)[1].lower() if digest.lower().startswith("sha256:") else "",
            "sha256_url": sha_file.get("browser_download_url") if sha_file else ""}


def expected_sha256(info: dict, timeout: float = 15.0) -> str:
    """The SHA-256 the release says its exe has ("" when the release doesn't say)."""
    if info.get("sha256"):
        return str(info["sha256"]).lower()
    if info.get("sha256_url"):
        req = urllib.request.Request(info["sha256_url"], headers={"User-Agent": UA})
        with _opener().open(req, timeout=timeout) as r:
            text = r.read(4096).decode("utf-8", "replace").strip()
        word = text.split()[0] if text.split() else ""
        if len(word) == 64 and all(ch in "0123456789abcdefABCDEF" for ch in word):
            return word.lower()
    return ""


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def can_write(folder: Path) -> bool:
    """True if a file can really be created in *folder*. os.access is not enough: Windows Defender's
    "Controlled folder access" (Desktop, Documents…) blocks the write itself, not the permission check."""
    try:
        folder.mkdir(parents=True, exist_ok=True)
        probe = folder / f".retchat_write_test_{os.getpid()}"
        probe.write_bytes(b"ok")
        probe.unlink()
        return True
    except Exception:
        return False


def download_dirs() -> list:
    """Where an update may go, best first: next to RetChat.exe, Downloads, then RetChat's own folder."""
    out = []
    if getattr(sys, "frozen", False):
        out.append(Path(sys.executable).resolve().parent)
    out.append(Path.home() / "Downloads")
    out.append(Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "RetChat" / "Updates")
    return out


def download_dir() -> Path:
    """The first of download_dirs() that can really be written."""
    for d in download_dirs():
        if can_write(d):
            return d
    return Path.home()


def download(info: dict, folder: Optional[Path] = None,
             progress: Optional[Callable[[int, int], None]] = None,
             cancelled: Optional[Callable[[], bool]] = None, name: Optional[str] = None) -> Path:
    """Download the release's exe (resumes nothing; writes <name>.part then renames). Returns its path."""
    if not info.get("url"):
        raise RuntimeError("this release has no Windows exe")
    folder = Path(folder or download_dir())
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / (name or info.get("name") or f"RetChat_{info['version']}.exe")
    total = int(info.get("size") or 0)
    want = expected_sha256(info)                         # checked before the new version may start
    if target.exists() and total and target.stat().st_size == total and (not want or file_sha256(target) == want):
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
    if want and file_sha256(part) != want:              # not the file GitHub built – never start it
        part.unlink(missing_ok=True)
        raise RuntimeError("the downloaded file's checksum does not match the release – it was not started")
    if target.exists():
        target.unlink()
    part.rename(target)
    return target


def launch(path: Path) -> None:
    """Start the downloaded RetChat (as its own fresh copy) – the caller then closes the old one."""
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    subprocess.Popen([str(path)], cwd=str(Path(path).parent), env=env, close_fds=True)
