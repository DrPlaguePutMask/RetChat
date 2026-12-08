"""RetChat pack tool – for people and AI models making theme / look packs.

    python pack_tool.py validate packs/my_pack        check a pack (errors stop it from loading, warnings don't)
    python pack_tool.py index packs                   write packs/index.json (what "Get new themes" downloads)
    python pack_tool.py new my_pack                   start a new pack folder from a small template

The format is described in packs/README.md (and packs/schema.json).
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import packs  # noqa: E402

APP_VERSION = "99"          # validate against the newest app (min_app is only checked inside RetChat)


def cmd_validate(folders) -> int:
    bad = 0
    for f in folders:
        pack, errors, warnings = packs.validate(Path(f), None, deep=True)
        name = Path(f).name
        if pack:
            what = (["theme"] if pack["theme"] else []) + [f"look for {', '.join(u['names'])}" for u in pack["users"]]
            print(f"OK    {name}  ({pack['id']} {pack['version']}: {'; '.join(what)}; {len(pack['files'])} pictures)")
        else:
            bad += 1
            print(f"ERROR {name}")
        for e in errors:
            print(f"      error:   {e}")
        for w in warnings:
            print(f"      warning: {w}")
    return 1 if bad else 0


def cmd_index(root) -> int:
    root = Path(root)
    out = []
    for folder in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith((".", "_"))):
        pack, errors, _w = packs.validate(folder, None)
        if not pack:
            print(f"skipped {folder.name}: {'; '.join(errors[:2])}")
            continue
        if pack["id"] != folder.name:
            print(f"skipped {folder.name}: the folder must be named like the pack id ('{pack['id']}')")
            continue
        raw = json.loads((folder / "pack.json").read_text(encoding="utf-8-sig"))
        files = []
        for n in ["pack.json"] + pack["files"]:
            data = (folder / n).read_bytes()
            files.append({"name": n, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()})
        out.append({"id": pack["id"], "version": pack["version"], "min_app": raw.get("min_app", ""),
                    "name": pack["name"], "author": pack["author"], "theme": bool(pack["theme"]),
                    "users": [n for u in pack["users"] for n in u["names"]], "files": files})
        print(f"added   {pack['id']} {pack['version']} ({len(files)} files, {sum(f['size'] for f in files):,} bytes)")
    (root / "index.json").write_text(json.dumps({"format": 1, "packs": out}, ensure_ascii=False, indent=1) + "\n",
                                     encoding="utf-8")
    print(f"wrote {root / 'index.json'} with {len(out)} packs")
    return 0


TEMPLATE_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 130">'
                '<circle cx="50" cy="60" r="38" fill="#ffcc4d" stroke="#3a2a00" stroke-width="4"/>'
                '<circle cx="37" cy="52" r="6" fill="#3a2a00"/><circle cx="63" cy="52" r="6" fill="#3a2a00"/>'
                '<path d="M32 74 Q 50 92 68 74" fill="none" stroke="#3a2a00" stroke-width="5" stroke-linecap="round"/>'
                '<rect x="30" y="98" width="10" height="26" rx="4" fill="#3a2a00"/>'
                '<rect x="60" y="98" width="10" height="26" rx="4" fill="#3a2a00"/></svg>')


def cmd_new(pid) -> int:
    if not packs.ID_RE.match(pid):
        print("the id must be 2–40 lower-case letters, digits, '_' or '-'")
        return 1
    folder = Path(pid)
    folder.mkdir(exist_ok=False)
    (folder / "buddy.svg").write_text(TEMPLATE_SVG, encoding="utf-8")
    pack = {
        "format": 1, "id": pid, "version": "1.0.0", "min_app": "4.6",
        "name": {"en": pid.replace("_", " ").title()}, "author": "",
        "theme": {
            "colors": {"text": "#ffffff", "name": "#ffcc4d", "box": "#1b1f2e", "tab": "#3a3f63",
                       "border": "#ffcc4d", "background": "#0d0f18", "box_opacity": 0.9},
            "shape": {"radius": 14, "border_width": 2, "glow": {"color": "#ffcc4d", "strength": 0.4},
                      "box": {"corners": {"top-end": {"cut": 8}, "bottom-end": {"round": 14}}},
                      "avatar": {"shape": "rounded"}},
            "motion": {"enter": {"duration": 0.45, "scale": "back(p)", "opacity": "clamp(p*3)"},
                       "idle": {"y": "sin(age*2+seed*6)*1.5"},
                       "stack": {"duration": 0.3, "ease": "back(p)"},
                       "exit": {"duration": 0.5, "y": "p*p*100", "opacity": "1-p"},
                       "react": [{"on": ["donate"], "target": "all", "duration": 0.6, "x": "sin(p*40)*6*(1-p)"}]},
            "badges": {"size": 1.1, "style": "pill"},
            "counters": {"outline": "#ffcc4d", "fill": "#1b1f2e", "text": "#ffffff", "accent": "#ffcc4d",
                         "accent2": "#b8860b", "accent_text": "#1b1f2e"},
            "icon": "buddy.svg",
            "background": {"gradient": ["#0d0f18", "#1b1f2e"],
                           "movers": [{"image": "buddy.svg", "size": 44, "path": "walk",
                                       "bounds": {"x": [0, 1], "y": [0.85, 1]}, "speed": 60, "every": 8},
                                      {"image": "buddy.svg", "size": 48, "path": "routine",
                                       "routine": {"when": ["special", "donate"], "steps": [
                                           {"go": "target", "speed": 260}, {"jump": "target"}, {"stay": 3},
                                           {"go": "offscreen"}]}}]},
            "big_effects": [{"name": {"en": "Party"}, "duration": 1.6,
                             "steps": [{"burst": {"emoji": "🎉", "count": 16}},
                                       {"text": {"text": "WOW!", "color": "#ffcc4d", "at": 0.3}}]}]},
        "users": [{"names": ["your_name_here"],
                   "look": {"glow": {"color": "#ffcc4d", "strength": 0.6},
                            "character": {"image": "buddy.svg", "path": "stand",
                                          "motion": {"type": "bob", "amount": 4, "speed": 6}},
                            "say": {"lines": {"en": ["Hi chat!"]}, "every": 8}}}],
    }
    (folder / "pack.json").write_text(json.dumps(pack, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"made {folder}/ – edit pack.json and the pictures, then: python pack_tool.py validate {folder}")
    return 0


def main(argv) -> int:
    if len(argv) >= 2 and argv[0] == "validate":
        return cmd_validate(argv[1:])
    if len(argv) == 2 and argv[0] == "index":
        return cmd_index(argv[1])
    if len(argv) == 2 and argv[0] == "new":
        return cmd_new(argv[1])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
