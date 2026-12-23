"""The streamer's own place and size for a donation's video: the geometry, saving it, and the mouse in the window.

    python tests/test_placing.py -v"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QEvent, QPointF, QRectF, Qt                    # noqa: E402
from PyQt6.QtGui import QImage, QMouseEvent                             # noqa: E402
from PyQt6.QtTest import QTest                                          # noqa: E402
from PyQt6.QtWidgets import QApplication                                # noqa: E402

import follows                                                          # noqa: E402
import placing as pl                                                    # noqa: E402
from gifts import Gift, new_gift                                        # noqa: E402
from media_view import CUSTOM, POSITIONS, place                         # noqa: E402

app = QApplication.instance() or QApplication([])
FULL = QRectF(0, 0, 1920, 1080)


class Geometry(unittest.TestCase):
    def near(self, a: QRectF, b: tuple, d=1.0):
        for x, y in zip((a.x(), a.y(), a.width(), a.height()), b):
            self.assertAlmostEqual(x, y, delta=d)

    def test_place(self):
        self.near(place(FULL, 1280, 720, 50, CUSTOM, 0.25, 0.25), (0, 0, 960, 540))
        self.near(place(FULL, 1280, 720, 100, CUSTOM), (0, 0, 1920, 1080))
        self.near(place(FULL, 1280, 720, 200, CUSTOM), (-960, -540, 3840, 2160))
        self.near(place(FULL, 1080, 1920, 100, CUSTOM), (656.25, 0, 607.5, 1080))
        self.near(place(FULL, 1280, 720, 200, "center"), (0, 0, 1920, 1080))         # the old positions as before
        self.near(place(FULL, 1280, 720, 50, "top_left"), (43.2, 43.2, 960, 540))

    def test_move(self):
        r = place(FULL, 1280, 720, 50, "center")
        xy, lines = pl.moved(FULL, r, QPointF(-470, -262))                           # nearly in the corner: sticks to it
        self.near(place(FULL, 1280, 720, 50, CUSTOM, *xy), (0, 0, 960, 540))
        self.assertEqual({a for a, _ in lines}, {"x", "y"})
        xy, lines = pl.moved(FULL, r, QPointF(-470, -262), stick=False)
        self.near(place(FULL, 1280, 720, 50, CUSTOM, *xy), (10, 8, 960, 540))
        self.assertEqual(pl.moved(FULL, r, QPointF(9999, -9999))[0], (1.0, 0.0))     # it can't get lost

    def test_corners(self):
        r = QRectF(480, 270, 960, 540)
        for corner, to, want in (("br", (1200, 675), (480, 270, 720, 405)), ("tl", (768, 432), (768, 432, 672, 378)),
                                 ("tr", (1920, 100), (480, 0, 1440, 810)), ("bl", (5, 1075), (0, 270, 1440, 810))):
            size, xy = pl.resized(FULL, r, corner, QPointF(*to), 1280, 720)
            got = place(FULL, 1280, 720, size, CUSTOM, *xy)
            self.assertAlmostEqual(got.width() / got.height(), 16 / 9, places=3)
            anchor = {"br": got.topLeft(), "tl": got.bottomRight(), "tr": got.bottomLeft(), "bl": got.topRight()}[corner]
            stays = {"br": r.topLeft(), "tl": r.bottomRight(), "tr": r.bottomLeft(), "bl": r.topRight()}[corner]
            self.assertLess((anchor - stays).manhattanLength(), 0.01, corner)
            self.assertAlmostEqual(got.width(), want[2], delta=20)
        self.assertEqual(pl.resized(FULL, r, "br", QPointF(-500, -500), 1280, 720)[0], pl.LEAST)
        self.assertEqual(pl.resized(FULL, r, "br", QPointF(9e5, 9e5), 1280, 720)[0], pl.MOST)


class Saved(unittest.TestCase):
    def test_round(self):
        for g, load in ((new_gift(media_path="a.webm", media_pos=CUSTOM, media_size=130, media_x=0.2, media_y=0.9), Gift.from_dict),
                        (follows.new_video(media_path="a.webm", media_pos=CUSTOM, media_size=130, media_x=0.2, media_y=0.9), follows.load)):
            h = load(g.to_dict())
            self.assertEqual((h.media_pos, h.media_size, h.media_x, h.media_y), (CUSTOM, 130, 0.2, 0.9))

    def test_old_and_broken(self):
        g = Gift.from_dict({"media_path": "a.webm", "media_pos": "top_left", "media_size": 500})
        self.assertEqual((g.media_pos, g.media_size, g.media_x, g.media_y), ("top_left", 100, 0.5, 0.5))
        g = Gift.from_dict({"media_pos": CUSTOM, "media_x": "x", "media_y": float("nan"), "media_size": 9000})
        self.assertEqual((g.media_size, g.media_x, g.media_y), (200, 0.5, 0.5))
        self.assertEqual(Gift.from_dict({"media_pos": CUSTOM, "media_x": -4, "media_y": 7}).media_y, 1.0)


class Mouse(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from gift_panel import GiftDialog
        cls.pic = os.path.join(tempfile.mkdtemp(prefix="retchat-test-"), "a.png")
        im = QImage(1280, 720, QImage.Format.Format_RGB32)
        im.fill(Qt.GlobalColor.red)
        im.save(cls.pic)
        cls.Dialog = GiftDialog

    def setUp(self):
        self.live, self.played = [], []
        self.d = self.Dialog(new_gift(media_path=self.pic), play=self.played.append,
                             live=lambda g: self.live.append((g, g.media_pos, g.media_size)))
        self.d.show()
        for _ in range(100):
            if self.d.preview._wh()[0]:
                break
            QTest.qWait(20)
        self.p = self.d.preview

    def tearDown(self):
        self.d.done(0)
        self.d.deleteLater()

    def drag(self, a, b, mod=Qt.KeyboardModifier.NoModifier):
        st = self.p._stage()
        k = st.width() / 1920
        at = [QPointF(st.x() + x * k, st.y() + y * k) for x, y in (a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), b)]
        L = Qt.MouseButton.LeftButton
        self.p.mousePressEvent(QMouseEvent(QEvent.Type.MouseButtonPress, at[0], at[0], L, L, mod))
        for q in at[1:]:
            self.p.mouseMoveEvent(QMouseEvent(QEvent.Type.MouseMove, q, q, Qt.MouseButton.NoButton, L, mod))
        self.p.mouseReleaseEvent(QMouseEvent(QEvent.Type.MouseButtonRelease, at[2], at[2], L, Qt.MouseButton.NoButton, mod))

    def now(self):
        g = self.d.gift()
        r = place(FULL, 1280, 720, g.media_size, g.media_pos, g.media_x, g.media_y)
        return g, r

    def test_small_in_the_corner(self):
        self.assertEqual(self.d.gift().media_pos, "fill")
        self.drag((1900, 1060), (640, 360))                                  # the lower right corner to a third
        g, r = self.now()
        self.assertEqual(g.media_pos, CUSTOM)
        self.assertAlmostEqual(g.media_size, 34, delta=2)
        self.assertLess(r.topLeft().manhattanLength(), 1)                     # it stays top left
        self.drag((300, 200), (1000, 600), Qt.KeyboardModifier.AltModifier)
        g, r = self.now()
        self.assertLess((r.topLeft() - QPointF(700, 400)).manhattanLength(), 8)
        QTest.qWait(120)
        self.assertEqual(self.now()[1], r)                                    # and the window doesn't take it back
        self.assertEqual(self.d.pos.currentData(), CUSTOM)
        self.assertEqual(self.d.size_.value(), g.media_size)

    def test_click_changes_nothing(self):
        self.drag((900, 500), (902, 501))
        self.assertEqual(self.d.gift().media_pos, "fill")

    def test_whole_screen_and_back(self):
        self.drag((1900, 1060), (960, 540))
        a = self.now()[0]
        st = self.p._stage()
        q = QPointF(st.x() + 40, st.y() + 40)
        e = QMouseEvent(QEvent.Type.MouseButtonDblClick, q, q, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        self.p.mouseDoubleClickEvent(e)
        self.assertEqual(self.d.gift().media_pos, "fill")
        self.p.mouseDoubleClickEvent(e)
        b = self.now()[0]
        self.assertEqual((a.media_pos, a.media_size, a.media_x, a.media_y), (b.media_pos, b.media_size, b.media_x, b.media_y))

    def test_list(self):
        for key in POSITIONS:
            self.d.pos.setCurrentIndex(self.d.pos.findData(key))
            self.d._pos_chosen(0)
            self.assertEqual(self.d.gift().media_pos, key)
        self.d.pos.setCurrentIndex(self.d.pos.findData("bottom_right"))
        self.d._pos_chosen(0)
        QTest.qWait(100)
        before = self.now()[1]
        self.d.pos.setCurrentIndex(self.d.pos.findData(CUSTOM))
        self.d._pos_chosen(0)
        self.assertLess((self.now()[1].topLeft() - before.topLeft()).manhattanLength(), 0.1)      # starts where it was

    def test_moves_while_it_plays(self):
        self.drag((1900, 1060), (960, 540))
        QTest.qWait(80)
        self.assertEqual(self.live, [])                                       # nothing plays
        self.d._try()
        self.drag((300, 200), (900, 500))
        QTest.qWait(80)
        self.assertTrue(self.live)
        self.assertIs(self.live[-1][0], self.played[0])
        self.assertAlmostEqual(self.played[0].media_x, self.d.gift().media_x)


if __name__ == "__main__":
    unittest.main()
