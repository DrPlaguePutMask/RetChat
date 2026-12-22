"""Pinned messages: the moderators' command, finding the message, times, and drawing in every theme.

    python -m unittest discover -s src/tests"""
import copy
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pins  # noqa: E402


def msg(user, text, mid="", **k):
    m = {"source": "kick:x", "platform": "kick", "channel": "x", "id": mid or f"{user}-{text}", "username": user, "text": text,
         "parts": [{"type": "text", "text": text}], "badges": [], "role": ["regular"], "user_key": "kick:" + user.lower(),
         "color": "#53fc18", "avatar": None, "proxy": "", "reply": None, "history": False, "ts": time.time()}
    m.update(k)
    return m


def mod(text, **k):
    return msg("Mod", text, role=["moderator"], **k)


class Times(unittest.TestCase):
    def test_read(self):
        for text, secs in (("5m", 300), ("5", 300), ("90s", 90), ("1h", 3600), ("1h30m", 5400), ("2 min", 120), ("۵ دقیقه", 300),
                           ("۹۰ ثانیه", 90), ("1 ساعت", 3600), ("forever", 0), ("همیشه", 0), ("999h", pins.MAX_SECS), ("1s", 5)):
            self.assertEqual(pins.parse_time(text), secs, text)
        for text in ("", "0", "abc", "5x", "5m please", "-3", "m5"):
            self.assertIsNone(pins.parse_time(text), text)

    def test_clock_and_end(self):
        self.assertEqual([pins.clock(s) for s in (0, 5, 65, 3600, 3725)], ["0:00", "0:05", "1:05", "1:00:00", "1:02:05"])
        p = pins.Pin(msg("A", "x"), secs=60, start=100)
        self.assertEqual((p.left(130), p.over(130), p.left(200), p.over(200)), (30, False, 0.0, True))
        self.assertEqual((pins.Pin({}, start=1).left(), pins.Pin({}, start=1).over()), (None, False))


class Command(unittest.TestCase):
    def test_forms(self):
        for text, want in (("!pin", ("pin", "", None)), ("!PIN 10m", ("pin", "", 600)), ("!unpin", ("unpin", "", None)),
                           ("!سنجاق ۵ دقیقه", ("pin", "", 300)), ("!pin @Ali 5m", ("pin", "Ali", 300)), ("!pin @Ali", ("pin", "Ali", None)),
                           ("!pin @Two Words 5m", ("pin", "Two Words", 300)), ("!pin hello", ("pin", "?", None))):
            self.assertEqual(pins.command(mod(text)), want, text)
        self.assertEqual(pins.command(mod("@Ali !pin 5m", reply={"user": "Ali", "text": "x"})), ("pin", "", 300))

    def test_not_a_command(self):
        for m in (msg("Viewer", "!pin"), mod("!pinata"), mod("pin this"), mod("!pin", history=True), mod("!pin", bot=True), mod("@Ali !pin")):
            self.assertIsNone(pins.command(m), m["text"])
        self.assertEqual(pins.command(msg("Boss", "!pin", role=["broadcaster"]) | {"badges": [{"icon": "broadcaster"}]}) is None,
                         not pins.is_mod(msg("Boss", "!pin", role=["broadcaster"]) | {"badges": [{"icon": "broadcaster"}]}))


class Target(unittest.TestCase):
    def setUp(self):
        self.chat = [msg("Ali", "hello", "1"), msg("Sara", "a long line that goes on", "2"), msg("Ali", "hello", "3"),
                     msg("Ali", "other channel", "4", source="kick:y"), msg("Ali", "", "5", event="follow"), msg("ali", "last", "6")]

    def test_reply(self):
        def find(**r):
            t = pins.target(mod("!pin", reply=r), "", self.chat)
            return t and t["id"]
        self.assertEqual(find(user="Ali", text="hello"), "3")
        self.assertEqual(find(user="Ali", text="hello", id="1"), "1")
        self.assertEqual(find(user="@sara", text="a long line"), "2")          # some sites cut the text
        old = pins.target(mod("!pin", reply={"user": "Old", "text": "before"}), "", self.chat)
        self.assertEqual((old["username"], old["text"], old["source"]), ("Old", "before", "kick:x"))
        self.assertTrue(pins.can_pin(old))
        self.assertIsNone(pins.target(mod("!pin"), "", self.chat))

    def test_name(self):
        self.assertEqual(pins.target(mod("!pin"), "ALI", self.chat)["id"], "6")
        self.assertIsNone(pins.target(mod("!pin"), "?", self.chat))

    def test_long_text_is_cut(self):
        s = pins.shown(msg("A", "x" * 900, _trigger="hey"))
        self.assertLessEqual(len(s["parts"][0]["text"]), pins.MAX_TEXT + 1)
        self.assertNotIn("_trigger", s)


class Drawing(unittest.TestCase):
    """The card draws in every built-in theme, style, language and width, and goes away again."""

    def test_all(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PyQt6.QtCore import Qt
        from PyQt6.QtGui import QImage
        from PyQt6.QtWidgets import QApplication
        qa = QApplication.instance() or QApplication([])
        import app as A
        import i18n
        from chat_view import ChatStyle, ChatView
        from images import ImageCache
        themes = {}
        for n in ("THEMES", "FX_THEMES", "GAME_THEMES", "STREAMER_THEMES"):
            themes.update(dict(getattr(A, n, {})))
        self.assertGreater(len(themes), 20)
        cache, bad = ImageCache(), []
        for i, (name, th) in enumerate(themes.items()):
            for style in pins.STYLES if i % 6 == 0 else ("theme",):
                st = ChatStyle()
                for k, v in copy.deepcopy(th).items():
                    setattr(st, k, v)
                st.pin_style, st.bg_alpha = style, 0.0
                i18n.LANG = "fa" if i % 2 else "en"
                v = ChatView(cache, st, None, False)
                v.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
                v.resize(300 if i % 3 else 520, 400)
                v.show()
                v.set_pin(pins.Pin(msg("A_rather_long_viewer_name" if i % 4 == 0 else "Nima", "hello there, write !join", str(i)), "Sara", 60))
                v._pin_card._born -= 5
                qa.processEvents()
                im = QImage(v.size(), QImage.Format.Format_ARGB32)
                im.fill(0)
                v._pin_card.render(im)
                h = v._pin_card.height()
                seen = sum(im.pixelColor(x, y).alpha() > 60 for x in range(20, v.width() - 20, 12) for y in range(14, h - 10, 6))
                if not 60 < h < 330 or seen < 60:
                    bad.append((name, style, h, seen))
                v.set_pin(None)
                v._pin_card._gone -= 1
                v._pin_card._tick()
                self.assertEqual(v._pin_card.height(), 0)
                v.close()
                v.deleteLater()
        i18n.LANG = "en"
        self.assertEqual(bad, [])


    def test_chat_stays_at_the_newest_message(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PyQt6.QtCore import Qt
        from PyQt6.QtWidgets import QApplication
        qa = QApplication.instance() or QApplication([])
        from chat_view import ChatStyle, ChatView
        from images import ImageCache
        for n in (3, 40):
            for place in ("top", "bottom"):
                st = ChatStyle()
                st.pin_place = place
                v = ChatView(ImageCache(), st, None, True)
                v.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
                v.resize(500, 400)
                v.show()
                v.set_messages([msg("Ali", f"line {i}", str(i)) for i in range(n)])
                qa.processEvents()
                sb, it = v.scroll.verticalScrollBar(), v._items[-1]
                for pin in (pins.Pin(msg("Nima", "pin me", "p"), "Sara", 60), None):
                    v.set_pin(pin)
                    if pin is None:
                        v._pin_card._gone -= 1
                        v._pin_card._tick()
                    self.assertEqual((sb.value(), it.yd), (sb.maximum(), it.y), (n, place))
                    self.assertLess(abs(it.y + it.h - sb.value() - v.scroll.viewport().height() + 18), 3, (n, place))
                v.close()
                v.deleteLater()


class Page(unittest.TestCase):
    def test_obs_page_has_the_pin_once(self):
        import obs_server
        for part in ("function setPin(p)", "addEventListener('pin'", "function addMsg(m,to)", "dnTone(c);pinDraw()", "@keyframes pindrop"):
            self.assertEqual(obs_server.PAGE.count(part), 1, part)


if __name__ == "__main__":
    unittest.main()
