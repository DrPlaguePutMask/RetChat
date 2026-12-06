"""Getting packs: the GitHub pack index, downloads, installing from a file, removing.

The index is ``packs/index.json`` in the RetChat repository (made with ``python pack_tool.py index packs``):

    {"format": 1, "packs": [{"id": "ocean_jelly", "version": "1.0.0", "min_app": "4.5",
                             "name": {"en": "Ocean Jelly"}, "theme": true, "users": [],
                             "files": [{"name": "pack.json", "size": 1234, "sha256": "…"}, …]}]}

Every downloaded file must match its size and SHA-256 from the index, and the whole pack must pass
packs.validate() before it replaces the installed copy – a broken or tampered pack is never installed.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import zipfile
from pathlib import Path
from typing import Callable, Dict, List, Optional
from urllib.parse import quote

import packs

REPO_RAW = "https://raw.githubusercontent.com/DrPlaguePutMask/RetChat/main/packs"   # one place to change the hosting


def index_url() -> str:
    return os.environ.get("RETCHAT_PACKS_INDEX") or f"{REPO_RAW}/index.json"


def _base_url() -> str:
    return index_url().rsplit("/", 1)[0]


def _get(url: str, timeout: float = 20.0, limit: int = packs.MAX_FILE + 1) -> bytes:
    import updater
    with updater._opener().open(url, timeout=timeout) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError("file too big")
    return data


def fetch_index(timeout: float = 15.0) -> List[dict]:
    """The packs listed on GitHub (entries that don't make sense are left out)."""
    raw = json.loads(_get(index_url(), timeout, 512 * 1024).decode("utf-8"))
    out = []
    for e in (raw.get("packs") or []) if isinstance(raw, dict) else []:
        if not isinstance(e, dict) or not isinstance(e.get("id"), str) or not packs.ID_RE.match(e["id"]):
            continue
        files = []
        for f in e.get("files") or []:
            if (isinstance(f, dict) and isinstance(f.get("name"), str)
                    and (f["name"] == "pack.json" or (packs.NAME_RE.match(f["name"]) and ".." not in f["name"]
                                                       and Path(f["name"]).suffix.lower() in packs.ALLOWED_EXT))
                    and isinstance(f.get("size"), int) and 0 <= f["size"] <= packs.MAX_FILE
                    and isinstance(f.get("sha256"), str) and len(f["sha256"]) == 64):
                files.append(f)
        if not any(f["name"] == "pack.json" for f in files) or sum(f["size"] for f in files) > packs.MAX_PACK:
            continue
        out.append({**e, "files": files})
    return out


def status(entry: dict, app_version: str) -> str:
    """"new" · "update" · "installed" · "newer_app" (needs a newer RetChat) for an index entry."""
    if entry.get("min_app") and packs.parse_version(entry["min_app"]) > packs.parse_version(app_version):
        return "newer_app"
    mine = packs.get(entry["id"])
    if not mine:
        return "new"
    if packs.parse_version(entry.get("version")) > packs.parse_version(mine.get("version")):
        return "update"
    return "installed"


def updates(index: List[dict], app_version: str) -> List[dict]:
    return [e for e in index if status(e, app_version) in ("new", "update")]


def _swap_in(tmp: Path, pid: str):
    """Put a checked pack folder in place of the installed one (old copy kept until the new one is there)."""
    root = packs.packs_dir()
    root.mkdir(parents=True, exist_ok=True)
    final = root / pid
    old = root / f".old-{pid}"
    if old.exists():
        shutil.rmtree(old, ignore_errors=True)
    if final.exists():
        final.rename(old)
    tmp.rename(final)
    shutil.rmtree(old, ignore_errors=True)


def install(entry: dict, app_version: str, progress: Optional[Callable[[int, int], None]] = None) -> dict:
    """Download one pack from the index, check it, install it.  Returns the loaded pack (raises on failure)."""
    root = packs.packs_dir()
    root.mkdir(parents=True, exist_ok=True)
    tmp = root / f".tmp-{entry['id']}"
    if tmp.exists():
        shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    try:
        total = sum(f["size"] for f in entry["files"])
        done = 0
        for f in entry["files"]:
            data = _get(f"{_base_url()}/{quote(entry['id'])}/{quote(f['name'])}")
            if len(data) != f["size"] or hashlib.sha256(data).hexdigest() != f["sha256"].lower():
                raise ValueError(f"{f['name']} does not match the pack index (size or checksum)")
            (tmp / f["name"]).write_bytes(data)
            done += f["size"]
            if progress:
                progress(done, total)
        pack, errors, _w = packs.validate(tmp, app_version)
        if pack is None:
            raise ValueError("; ".join(errors[:3]))
        if pack["id"] != entry["id"]:
            raise ValueError("the pack's id does not match the index")
        _swap_in(tmp, pack["id"])
    finally:
        if tmp.exists():
            shutil.rmtree(tmp, ignore_errors=True)
    packs.refresh(app_version)
    return packs.get(entry["id"])


def install_from(path, app_version: str) -> dict:
    """Install a pack from a folder or a .zip (e.g. one an AI made) – checked exactly like a download."""
    src = Path(path)
    root = packs.packs_dir()
    root.mkdir(parents=True, exist_ok=True)
    tmp = root / ".tmp-local"
    if tmp.exists():
        shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    try:
        allowed = packs.ALLOWED_EXT | {".json"}
        if src.is_dir():
            if not (src / "pack.json").is_file():
                kids = [d for d in src.iterdir() if d.is_dir() and (d / "pack.json").is_file()]
                if len(kids) != 1:
                    raise ValueError("pick the pack's folder (the one with pack.json in it)")
                src = kids[0]
            for f in src.iterdir():
                if f.is_file() and f.suffix.lower() in allowed and f.stat().st_size <= packs.MAX_FILE:
                    shutil.copy2(f, tmp / f.name)
        elif zipfile.is_zipfile(src):
            with zipfile.ZipFile(src) as z:
                names = [n for n in z.namelist() if not n.endswith("/")]
                tops = {n.split("/")[0] for n in names}
                strip = (tops.pop() + "/") if len(tops) == 1 and all("/" in n for n in names) else ""   # one top folder
                for n in names:
                    rel = n[len(strip):] if strip and n.startswith(strip) else n
                    if "/" in rel or "\\" in rel or ".." in rel or Path(rel).suffix.lower() not in allowed:
                        continue
                    info = z.getinfo(n)
                    if info.file_size > packs.MAX_FILE:
                        continue
                    (tmp / rel).write_bytes(z.read(n))
        else:
            raise ValueError("choose a pack folder or a .zip file")
        pack, errors, _w = packs.validate(tmp, app_version)
        if pack is None:
            raise ValueError("; ".join(errors[:4]))
        _swap_in(tmp, pack["id"])
    finally:
        if tmp.exists():
            shutil.rmtree(tmp, ignore_errors=True)
    packs.refresh(app_version)
    return packs.get(pack["id"])


def remove(pid: str, app_version: str) -> bool:
    """Delete an installed pack (packs shipped with the app can't be removed)."""
    if not packs.ID_RE.match(pid or ""):
        return False
    target = packs.packs_dir() / pid
    if not target.is_dir() or target.resolve().parent != packs.packs_dir().resolve():
        return False
    shutil.rmtree(target, ignore_errors=True)
    packs.refresh(app_version)
    return True
