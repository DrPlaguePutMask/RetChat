"""What an export and a daily backup hold (settings_backup.py), and how it comes back.

    python -m unittest src.tests.test_backup -v"""

import ast
import json
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

SRC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SRC))

import gift_file                                                   # noqa: E402
import packs                                                       # noqa: E402
import settings_backup as sb                                       # noqa: E402


def saved_settings() -> set:
    """The names of everything app.py saves."""
    tree = ast.parse((SRC / "app.py").read_text(encoding="utf-8"))
    f = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_settings_data")
    d = next(n.value for n in ast.walk(f) if isinstance(n, ast.Return) and isinstance(n.value, ast.Dict))
    return {k.value for k in d.keys}


class Parts(unittest.TestCase):
    def test_every_setting_is_in_one_part(self):
        listed = [k for _key, _text, keys in sb.PARTS for k in keys]
        self.assertEqual(len(listed), len(set(listed)), "a setting is in two parts")
        self.assertEqual(saved_settings() - set(listed) - set(sb.NOT_SETTINGS), set(), "not in any export or backup")
        self.assertEqual({k for k in listed if not k.startswith("x_")} - saved_settings(), set(), "nothing saves these")

    def test_pick(self):
        data = {"gifts": [1], "lang": "fa", "version": "5", "x_points": {"a": 1}}
        self.assertEqual(sb.parts_in(data), ["triggers", "games", "other"])
        self.assertEqual(sb.pick(data, ["triggers"]), {"gifts": [1]})
        self.assertEqual(sb.parts_in({"hello": 1}), [])


class Files(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = Path(t.name)
        for target, value in ((gift_file, {"folder": lambda: self.dir / "new" / "Gifts"}), (packs, {"packs_dir": lambda: self.dir / "packs"})):
            p = mock.patch.multiple(target, **value)
            p.start()
            self.addCleanup(p.stop)
        self.old = self.dir / "old"
        self.old.mkdir()
        self.video, self.picture = self.old / "my video.webm", self.old / "عکس.png"
        self.video.write_bytes(b"video" * 1000)
        self.picture.write_bytes(b"picture")
        (self.old / "my video.names.json").write_text('{"x": 1}', encoding="utf-8")
        self.data = {"gifts": [{"media_path": str(self.video)}, {"media_path": str(self.video)}],
                     "bindings": [{"media_path": str(self.picture)}, {"media_path": ""}],
                     "follow_video": {"media_path": ""}, "event_videos": {"raid": {"media_path": str(self.video)}}}
        self.file = self.dir / "all.retbackup"

    def test_new_pc(self):
        sb.write(self.file, self.data, True)
        for f in (self.video, self.picture):
            f.unlink()
        data = sb.read(self.file)
        self.assertEqual(sb.take_media(self.file, data), 0)
        paths = [data["gifts"][0]["media_path"], data["gifts"][1]["media_path"], data["event_videos"]["raid"]["media_path"]]
        self.assertEqual(len(set(paths)), 1)
        self.assertEqual(Path(paths[0]).read_bytes(), b"video" * 1000)
        self.assertTrue(Path(paths[0]).is_relative_to(self.dir / "new"))
        self.assertTrue(os.path.isfile(os.path.splitext(paths[0])[0] + ".names.json"))
        self.assertEqual(Path(data["bindings"][0]["media_path"]).read_bytes(), b"picture")
        self.assertEqual(data["bindings"][1]["media_path"], "")

    def test_same_pc_keeps_its_files(self):
        sb.write(self.file, self.data, True)
        data = sb.read(self.file)
        self.assertEqual(sb.take_media(self.file, data), 0)
        self.assertEqual(data["gifts"][0]["media_path"], str(self.video))
        self.assertFalse((self.dir / "new").exists())

    def test_settings_alone(self):
        f = self.dir / "s.json"
        sb.write(f, self.data, False)
        self.assertEqual(sb.read(f), self.data)
        self.assertEqual(json.loads(f.read_text(encoding="utf-8")), self.data)
        self.assertEqual([x.name for x in self.dir.glob("*.tmp")], [])

    def test_a_file_that_lies(self):
        """Names that lead elsewhere or aren't media are not written."""
        with zipfile.ZipFile(self.file, "w") as z:
            z.writestr("files/0/../../../evil.exe", b"x")
            z.writestr("files/1/../../up.png", b"y")
            z.writestr("packs/../../bad/pack.json", b"{}")
            z.writestr("settings.json", json.dumps({"gifts": [{"media_path": "C:/no/a.png"}, {"media_path": "C:/no/b.png"}, {"media_path": "C:/no/c.png"}],
                                                    "files": {"C:/no/a.png": "files/0/../../../evil.exe", "C:/no/b.png": "files/1/../../up.png"}}))
        data = sb.read(self.file)
        self.assertEqual(sb.take_media(self.file, data), 2)
        self.assertTrue(Path(data["gifts"][1]["media_path"]).is_relative_to(self.dir / "new" / "Gifts"))
        self.assertEqual(sb.take_packs(self.file, lambda p: self.fail("installed")), [])
        self.assertEqual([p.name for p in self.dir.rglob("*.exe")], [])

    def test_no_settings_file(self):
        for name, content in (("a.json", b"nothing"), ("b.json", b'["x"]'), ("c.retbackup", b"PK\x03\x04 broken")):
            f = self.dir / name
            f.write_bytes(content)
            self.assertIsNone(sb.read(f), name)
        self.assertIsNone(sb.read(self.dir / "missing.json"))

    def test_extras(self):
        a, b = self.dir / "a.json", self.dir / "b.json"
        a.write_text('{"ali": 5}', encoding="utf-8")
        got = sb.extras({"x_points": a, "x_followers": b})
        self.assertEqual(got, {"x_points": {"ali": 5}})
        a.write_text('{"ali": 9}', encoding="utf-8")
        sb.put_extras(got, {"x_points": a}, only_missing=True)
        self.assertEqual(json.loads(a.read_text(encoding="utf-8")), {"ali": 9})
        sb.put_extras(got, {"x_points": a})
        self.assertEqual(json.loads(a.read_text(encoding="utf-8")), {"ali": 5})


class Donations(unittest.TestCase):
    def test_list_comes_back_once(self):
        from donation_book import DonationBook
        with tempfile.TemporaryDirectory() as d:
            a, b = DonationBook(Path(d) / "a.db"), DonationBook(Path(d) / "b.db")
            msg = {"event": "donate", "platform": "reymit", "id": "1", "username": "رضا", "ts": 1000.0, "ev": {"provider": "reymit", "toman": 5000, "note": "سلام"}}
            a.add(msg)
            a.add({**msg, "id": "2", "test": True})
            rows = json.loads(json.dumps(a.dump()))
            self.assertEqual(len(rows), 1)                         # tests aren't kept
            self.assertEqual(b.merge(rows + [["broken"], 5]), 1)
            self.assertEqual(b.merge(rows), 0)
            self.assertEqual(b.list()[0].note, "سلام")
            self.assertEqual(b.merge("nothing"), 0)
            a.close()
            b.close()


if __name__ == "__main__":
    unittest.main()
