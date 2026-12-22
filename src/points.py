"""Viewers' points, earned by playing chat games.  For fun only: nobody can buy them or turn them into anything.

Kept on this PC in one small file next to the settings; ``Points(None)`` keeps them in memory (tests)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict, List, Optional

START = 100                        # everybody begins with this, so a new viewer can predict right away


class Points:
    def __init__(self, path: Optional[Path]):
        self.path = Path(path) if path else None
        self.people: Dict[str, list] = {}           # person → [name, site, points]
        self.dirty = False
        self._read()

    def _read(self) -> None:
        if self.path is None or not self.path.is_file():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.people = {str(k): [str(v[0]), str(v[1]), max(0, int(v[2]))] for k, v in data["people"].items()}
        except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError):
            try:                                    # unreadable: keep it aside instead of writing over it
                self.path.replace(self.path.with_suffix(".broken.json"))
            except OSError:
                pass

    def save(self) -> None:
        if self.path is None or not self.dirty:
            return
        tmp = self.path.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps({"people": self.people}, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.path)
            self.dirty = False
        except OSError:
            pass                                    # tried again with the next change

    def get(self, person: str) -> int:
        return self.people[person][2] if person in self.people else START

    def add(self, person: str, name: str, platform: str, n: int) -> int:
        have = max(0, self.get(person) + int(n))
        self.people[person] = [name, platform, have]
        self.dirty = True
        return have

    def top(self, n: int = 5) -> List[dict]:
        best = sorted(self.people.values(), key=lambda v: (-v[2], v[0].casefold()))[:n]
        return [{"user": v[0], "platform": v[1], "pts": v[2]} for v in best]

    def reset(self) -> None:
        self.people, self.dirty = {}, True
