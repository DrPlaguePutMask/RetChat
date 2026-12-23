"""Videos for subs, gifted subs and raids (follows.py), and that nothing is lost when the donation tab became the Alerts tab.

    python -m unittest src.tests.test_alerts -v"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import connectors as co                                            # noqa: E402
import follows as fo                                               # noqa: E402
import gifts                                                       # noqa: E402
from bindings import Binding                       # noqa: E402
from donation_line import DonationLine                             # noqa: E402


class Clock:
    t = 1000.0

    def __call__(self):
        return self.t


def ev(kind, who="Sara", site="twitch:x", **e):
    top = {k: e.pop(k) for k in ("history", "late", "by_bot") if k in e}
    return {"event": kind, "username": who, "source": site, "platform": site.split(":")[0], "ev": e, **top}


class Who(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.s = fo.Supporters(self.clock)

    def test_each_kind(self):
        self.assertEqual(self.s.news(ev("sub", months=6, note="hi")), ("sub", "Sara", "6 months", "hi"))
        self.assertEqual(self.s.news(ev("sub", "Ali")), ("sub", "Ali", "", ""))
        self.assertEqual(self.s.news(ev("raid", viewers=1200)), ("raid", "Sara", "1,200 viewers", ""))
        self.assertEqual(self.s.news(ev("gift", "Bob", count=5)), ("gift", "Bob", "5 subs", ""))
        self.assertEqual(self.s.news(ev("gift", "")), ("gift", "Someone", "", ""))

    def test_not_these(self):
        for m in (ev("sub", history=True), ev("sub", late=True), ev("raid", by_bot=True), ev("gift", received=True), ev("follow"), ev("donate"),
                  {"username": "x", "text": "hello"}):
            self.assertIsNone(self.s.news(m))

    def test_told_twice(self):
        self.assertTrue(self.s.news(ev("sub")))
        self.assertIsNone(self.s.news(ev("sub", "sara ")))
        self.clock.t += 601
        self.assertTrue(self.s.news(ev("sub")))
        self.assertTrue(self.s.news(ev("gift", "Bob")))
        self.assertTrue(self.s.news(ev("gift", "Bob")))            # really gave two

    def test_many_gifted_subs_are_one_video(self):
        self.assertTrue(self.s.news(ev("gift", "Bob", count=20)))
        self.assertEqual([self.s.news(ev("sub", f"got{i}")) for i in range(20)], [None] * 20)
        self.assertTrue(self.s.news(ev("sub", "loyal", months=9)))        # somebody else's own sub
        self.assertTrue(self.s.news(ev("sub", "new", site="kick:y")))     # on another site
        self.clock.t += 21
        self.assertTrue(self.s.news(ev("sub", "later")))


class Turns(unittest.TestCase):
    def test_order(self):
        clock, started = Clock(), []
        line = DonationLine(lambda t: started.append(t.who), clock=clock)
        v = {k: fo.new_video(k, enabled=True, media_path="a.webm", duration=2.0) for k in fo.EVENTS}
        line.add([v["sub"]], "running")
        for k in ("follow", "raid", "sub", "gift"):
            line.add_later(v[k], k, rank=fo.EVENTS[k][4])
        line.add([v["sub"]], "donor")
        for _ in range(200):
            clock.t += 0.1
            line.tick()
        self.assertEqual(started, ["running", "donor", "sub", "gift", "raid", "follow"])


class Saved(unittest.TestCase):
    def test_videos(self):
        v = fo.new_video("sub", enabled=True, media_path="a.webm", show_text=True)
        back = fo.load(v.to_dict(), "sub")
        self.assertEqual((back.event, back.enabled, back.show_amount, back.show_text), ("sub", True, True, True))
        self.assertFalse(fo.new_video("raid", show_text=True).show_text)
        self.assertFalse(fo.new_video("follow").show_amount)
        self.assertEqual(fo.load("broken", "raid").event, "raid")

    def test_everything_of_5_11_stays(self):
        """Settings as 5.11 wrote them: videos, their words, groups, donation triggers."""
        gift = {"donate_from": "toman", "min_amount": 50000, "exact_amount": True, "enabled": False, "media_path": "C:/v/a.webm", "media_pos": "custom",
                "media_size": 55, "media_x": 0.3, "media_y": 0.7, "media_volume": 40, "media_screen": True, "media_obs": False, "duration": 3.0,
                "show_name": True, "show_amount": False, "show_text": True, "name": "Big one", "group": "Friday"}
        got = gifts.load([gift])[0].to_dict()
        self.assertEqual({k: got[k] for k in gift}, gift)
        self.assertEqual(gifts.Groups([{"name": "Friday", "active": False, "collapsed": True}]).get("Friday"), {"active": False, "collapsed": True})
        follow = {"enabled": True, "media_path": "C:/v/f.webm", "media_size": 55, "media_pos": "center", "media_volume": 60, "duration": 0.0, "show_name": True}
        got = fo.load(follow).to_dict()
        self.assertEqual({k: got[k] for k in follow}, follow)
        trigger = Binding(word="", key="", source="donate", donate_from="toman", min_amount=20000, action="block_mouse", duration=10.0, group="CS GO",
                          name="Sleep", with_bigger=True, donate_word="stop")
        self.assertEqual(Binding.from_dict(trigger.to_dict()).to_dict(), trigger.to_dict())


class Youtube(unittest.TestCase):
    def test_numbers(self):
        self.assertEqual(co._first_number("Member for 6 months"), 6)
        self.assertIsNone(co._first_number(""))


if __name__ == "__main__":
    unittest.main()
