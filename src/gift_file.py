"""A special donate in one file (``*.retgift``): a video, GIF or picture together with its names file (media_names.py).

It is an ordinary zip with exactly one medium and one ``*.names.json`` in it – data only, nothing in it is ever run.
Videos play from the disk, so choosing one copies the two into RetChat's own folder under names RetChat makes; a file's
own names, folders and sizes are never trusted."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import zipfile
from pathlib import Path
from typing import Optional

import media_names
from media_view import media_kind

EXT = ".retgift"
MAX_MEDIA = 600_000_000            # bytes
MAX_PARTS = 20                     # a licence or a read-me may be in it too: they are left out


class BadGift(ValueError):
    """The words are for the streamer: translate them (i18n.T)."""


def is_package(path: str) -> bool:
    return path.lower().endswith((EXT, ".zip"))


def folder() -> Path:
    base = os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
    return Path(base) / "RetChat" / "Gifts"


def unpack(path: str) -> str:
    """Check the file and copy its video out.  → where the video is now.  Raises BadGift."""
    try:
        with zipfile.ZipFile(path) as z:
            parts = [i for i in z.infolist() if not i.is_dir()]
            if len(parts) > MAX_PARTS:
                raise BadGift("There are too many files in it")
            media = [i for i in parts if media_kind(i.filename)]
            names = [i for i in parts if i.filename.lower().endswith("names.json")]
            if len(media) != 1 or len(names) != 1:
                raise BadGift("It must hold one video, GIF or picture and one .names.json file")
            if media[0].file_size > MAX_MEDIA or names[0].file_size > media_names.MAX_FILE:
                raise BadGift("It is too big")
            words = z.read(names[0])
            media_names.check(json.loads(words.decode("utf-8-sig")))
            stem = re.sub(r"[^\w-]+", "-", Path(path).stem).strip("-_")[:40] or "gift"
            key = hashlib.sha256(words + f"{media[0].CRC}:{media[0].file_size}".encode()).hexdigest()[:12]
            home = folder() / f"{stem}-{key}"
            video = home / (stem + Path(media[0].filename).suffix.lower())
            if video.is_file() and video.stat().st_size == media[0].file_size:
                return str(video)                                    # chosen before
            tmp = folder() / f".tmp-{key}"
            shutil.rmtree(tmp, ignore_errors=True)
            tmp.mkdir(parents=True)
            try:
                with z.open(media[0]) as src, open(tmp / video.name, "wb") as out:
                    shutil.copyfileobj(src, out, 1 << 20)            # zipfile stops at the size checked above
                (tmp / (stem + media_names.SUFFIX)).write_bytes(words)
                shutil.rmtree(home, ignore_errors=True)
                tmp.rename(home)
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
            return str(video)
    except BadGift:
        raise
    except media_names.BadFile as exc:
        raise BadGift(f"names.json: {exc}") from exc
    except OSError as exc:
        raise BadGift(str(exc)) from exc
    except (zipfile.BadZipFile, ValueError, RuntimeError, NotImplementedError, RecursionError, EOFError) as exc:
        raise BadGift("It is not a special donate file") from exc


def forget(video: str, still_used):
    """A gift donation is gone: delete RetChat's copy of its video, unless another one in *still_used* (paths) plays it."""
    home = Path(video).parent
    if video and home.parent == folder() and all(Path(p).parent != home for p in still_used if p):
        shutil.rmtree(home, ignore_errors=True)


def pack(video: str, out: str, words: Optional[dict] = None):
    """Make one file from a video and *words* (a design) or the names file next to it."""
    if not words and not media_names.load(video):
        raise BadGift("There is no .names.json next to it")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:         # videos are packed already
        z.write(video, "gift" + os.path.splitext(video)[1].lower())
        if words:
            z.writestr("gift" + media_names.SUFFIX, json.dumps(words, ensure_ascii=False, indent=1))
        else:
            z.write(media_names.file_for(video), "gift" + media_names.SUFFIX)


def see_through(path: str) -> bool:
    """A WebM with an alpha channel (its AlphaMode is 1).  OBS shows it right; Qt's player paints it solid."""
    if not path.lower().endswith(".webm"):
        return False
    try:
        with open(path, "rb") as f:
            return b"\x53\xc0\x81\x01" in f.read(65536)
    except OSError:
        return False


if __name__ == "__main__":                                           # python gift_file.py my-video.webm my-donate.retgift
    import sys
    pack(sys.argv[1], sys.argv[2])
