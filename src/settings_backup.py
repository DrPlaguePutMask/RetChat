"""Settings in a file: what an export or a daily backup holds, and how they come back.

* PARTS lists every setting RetChat saves (test_backup.py fails when a new one is forgotten here).
* EXTRAS are kept in files of their own next to the settings (points of the chat games, who followed already …); they go
  into exports and backups as "x_…".
* A ``.retbackup`` is a zip: settings.json, the videos and pictures of the alerts and triggers, and the installed themes.
  A plain ``.json`` is the settings alone.

Keys of donation sites are never in any of them.  Nothing from a file is run; names and folders in it aren't trusted."""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import zipfile
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import gift_file
import media_names
import packs
from media_view import media_kind

EXT = ".retbackup"
MAX_SETTINGS = 60_000_000          # bytes of settings.json
MAX_FILES = 2000
# what is in it: key, text, the settings' names
PARTS = (
    ("style", "Appearance (theme, colours, layout, effects, viewer counters)",
     ("style", "animate", "viewer_windows", "overlay_geo", "look_section", "seen_packs")),
    ("triggers", "Alerts, triggers and groups",
     ("bindings", "groups", "exclusive_groups", "scancode", "count_bots", "donation_line", "gifts", "gift_order", "gift_groups",
      "follow_video", "event_videos", "x_followers", "x_sites")),
    ("channels", "Channels and proxy", ("targets", "connected", "routes", "proxy", "add_route")),
    ("bots", "Bot names", ("bots", "not_bots", "bots_hidden_v43")),
    ("games", "Games and the viewers' points", ("games", "x_points")),
    ("other", "OBS, language, updates and window size", ("obs", "lang", "check_updates", "check_packs", "geometry", "split", "tab")),
    ("donations", "The list of all donations (names and messages)", ("x_donations",)),
    ("files", "The files: videos, pictures and downloaded themes", ()),
)
QUIET = ("donations",)             # not ticked at first: other people's words
NOT_SETTINGS = ("version",)        # says who wrote the file


def parts_in(data: dict) -> List[str]:
    return [key for key, _t, keys in PARTS if any(k in data for k in keys) or (key == "files" and data.get("files"))]


def pick(data: dict, parts: List[str]) -> dict:
    """Only what belongs to *parts*."""
    return {k: data[k] for key, _t, keys in PARTS if key in parts for k in keys if k in data}


# ── files of alerts and triggers ──────────────────────────────────────────────
def _holders(data: dict) -> List[dict]:
    """Everything in the settings that plays a file."""
    out = [d for k in ("bindings", "gifts") for d in data.get(k) or []] + [data.get("follow_video")]
    out += list((data.get("event_videos") or {}).values()) if isinstance(data.get("event_videos"), dict) else []
    return [d for d in out if isinstance(d, dict) and d.get("media_path")]


def media_of(data: dict) -> List[str]:
    """The files that are used and there, each once."""
    seen: Dict[str, str] = {}
    for d in _holders(data):
        p = str(d["media_path"])
        if os.path.isfile(p):
            seen.setdefault(os.path.normcase(os.path.abspath(p)), p)
    return list(seen.values())


def own_packs() -> List[Path]:
    root = packs.packs_dir()
    try:
        return [d for d in sorted(root.iterdir()) if d.is_dir() and not d.name.startswith(".") and (d / "pack.json").is_file()]
    except OSError:
        return []


def _pack_files(d: Path) -> List[Path]:
    return [f for f in sorted(d.iterdir()) if f.is_file() and f.suffix.lower() in packs.ALLOWED_EXT | {".json"}]


def files_size(data: dict) -> int:
    return sum(os.path.getsize(p) for p in media_of(data)) + sum(f.stat().st_size for d in own_packs() for f in _pack_files(d))


# ── writing ───────────────────────────────────────────────────────────────────
def write(path, out: dict, with_files: bool):
    """*out*: the picked settings.  Written beside and moved into place, so a full disk never leaves half a backup."""
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    try:
        if not with_files:
            tmp.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        else:
            with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:        # videos are packed already
                names = {}
                for i, p in enumerate(media_of(out)):
                    names[p] = f"files/{i}/{os.path.basename(p)}"
                    z.write(p, names[p])
                    words = media_names.file_for(p)
                    if os.path.isfile(words):
                        z.write(words, f"files/{i}/{os.path.basename(words)}")
                for d in own_packs():
                    for f in _pack_files(d):
                        z.write(f, f"packs/{d.name}/{f.name}")
                z.writestr("settings.json", json.dumps({**out, "files": names}, ensure_ascii=False, indent=2),
                           zipfile.ZIP_DEFLATED)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


# ── reading ───────────────────────────────────────────────────────────────────
def read(path) -> Optional[dict]:
    """An export, a backup or a settings file → its settings (None if it isn't one)."""
    try:
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as z:
                if z.getinfo("settings.json").file_size > MAX_SETTINGS:
                    return None
                raw = z.read("settings.json").decode("utf-8")
        else:
            if os.path.getsize(path) > MAX_SETTINGS:
                return None
            raw = Path(path).read_text(encoding="utf-8")
        data = json.loads(raw)
    except Exception:
        return None
    return data if isinstance(data, dict) and parts_in(data) else None


def _safe(name: str) -> str:
    stem, ext = os.path.splitext(os.path.basename(name.replace("\\", "/")))
    return (re.sub(r"[^\w-]+", "-", stem).strip("-_")[:40] or "file") + ext.lower()


def take_media(path, data: dict) -> int:
    """Bring the videos and pictures of a .retbackup here; *data*'s paths then lead to them.  A file that is still where it
    was stays in use.  → how many are missing."""
    names = data.get("files") if isinstance(data.get("files"), dict) else {}
    lost = 0
    with zipfile.ZipFile(path) as z:
        if len(z.infolist()) > MAX_FILES:
            raise ValueError("too many files")
        for d in _holders(data):
            old = str(d["media_path"])
            try:
                info = z.getinfo(str(names[old]))
            except KeyError:
                lost += not os.path.isfile(old)
                continue
            if os.path.isfile(old) and os.path.getsize(old) == info.file_size:
                continue
            name = _safe(info.filename)
            if not media_kind(name) or info.file_size > gift_file.MAX_MEDIA:
                lost += 1
                continue
            home = gift_file.folder() / f"{os.path.splitext(name)[0]}-{info.CRC:08x}{info.file_size:x}"
            to = home / name
            if not (to.is_file() and to.stat().st_size == info.file_size):
                home.mkdir(parents=True, exist_ok=True)
                half = home / (name + ".tmp")
                with z.open(info) as src, open(half, "wb") as out:
                    shutil.copyfileobj(src, out, 1 << 20)
                os.replace(half, to)
                words = media_names.file_for(info.filename)
                if words in z.namelist() and z.getinfo(words).file_size <= media_names.MAX_FILE:
                    Path(media_names.file_for(str(to))).write_bytes(z.read(words))
            d["media_path"] = str(to)
    return lost


def take_packs(path, install: Callable[[Path], object]) -> List[str]:
    """Install the themes in a .retbackup that aren't here (or are older); each is checked like a download."""
    done = []
    with zipfile.ZipFile(path) as z:
        ids: Dict[str, List[zipfile.ZipInfo]] = {}
        for i in z.infolist():
            m = re.fullmatch(r"packs/([\w-]{1,60})/([^/\\]+)", i.filename)
            if m and ".." not in m[2] and i.file_size <= packs.MAX_FILE and Path(m[2]).suffix.lower() in packs.ALLOWED_EXT | {".json"}:
                ids.setdefault(m[1], []).append(i)
        for pid, files in ids.items():
            try:
                new = json.loads(z.read(f"packs/{pid}/pack.json").decode("utf-8-sig")).get("version")
                have = packs.get(pid)
                if have and packs.parse_version(have["version"]) >= packs.parse_version(new):
                    continue
                with tempfile.TemporaryDirectory() as t:
                    for i in files:
                        (Path(t) / i.filename.rsplit("/", 1)[1]).write_bytes(z.read(i))
                    install(Path(t))
                done.append(pid)
            except Exception:
                continue                                              # one broken theme doesn't stop the others
    return done


def room_for(path) -> bool:
    """Is there space for the files in it?"""
    with zipfile.ZipFile(path) as z:
        need = sum(i.file_size for i in z.infolist())
    base = gift_file.folder()
    while not base.exists() and base != base.parent:
        base = base.parent
    return shutil.disk_usage(base).free > need + 300_000_000


# ── files of their own next to the settings ───────────────────────────────────
def _json_file(p: Path) -> Optional[dict]:
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) and d else None
    except (OSError, ValueError):
        return None


def extras(files: Dict[str, Path]) -> dict:
    """*files*: {"x_points": path, …} → what is in them."""
    got = {k: _json_file(p) for k, p in files.items()}
    return {k: v for k, v in got.items() if v}


def put_extras(data: dict, files: Dict[str, Path], only_missing: bool = False):
    for k, p in files.items():
        if isinstance(data.get(k), dict) and not (only_missing and p.exists()):
            safe_write(p, json.dumps(data[k], ensure_ascii=False))


def safe_write(p: Path, text: str):
    """All or nothing: a crash or a full disk leaves the old file."""
    tmp = p.with_name(p.name + ".tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, p)
    finally:
        tmp.unlink(missing_ok=True)
