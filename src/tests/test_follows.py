"""A new follower's video: who gets one, and that it always waits behind the donations.  Made-up people only.

    python tests/test_follows.py -v"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import follows as fo                                     # noqa: E402
from bindings import Binding                             # noqa: E402
from donation_line import DonationLine                   # noqa: E402

DAY = 86400


def event(name="Sara", platform="aparat", **k):
    return {"event": "follow", "username": name, "platform": platform, "channel": "mychan", "text": "", **k}


def bot(text, **k):
    return {"bot": True, "username": "KickBot", "platform": "kick", "channel": "mychan", "text": text, **k}


class Clock:
    t = 1_800_000_000.0

    def __call__(self):
        return self.t


class Who(unittest.TestCase):
    def test_event_and_bot(self):
        self.assertEqual(fo.follower_of(event("سارا")), "سارا")
        self.assertEqual(fo.follower_of(bot("Thanks for the follow @Some_Name!")), "Some_Name")
        self.assertEqual(fo.follower_of(bot("Thank you for following, @Nima.")), "Nima")

    def test_nobody(self):
        for m in (event(history=True), event(late=True), event(""), event("MyChan"), bot("Thanks for the follow!"),
                  bot("Thanks for following @mychan"), bot("Remember to follow the channel"),
                  {**bot("Thanks for the follow @Sara"), "bot": False}, {"text": "hi", "username": "Sara"},
                  {**event(), "event": "sub"}):
            self.assertEqual(fo.follower_of(m), "", m)


class Once(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.f = fo.Followers(None, self.clock)

    def test_site_and_bot_together(self):
        self.assertEqual(self.f.welcome(event("Some_Name", "kick")), ("Some_Name", ""))
        self.assertEqual(self.f.welcome(bot("Thanks for the follow @some-name")), ("some-name", "again"))

    def test_unfollow_and_follow_again(self):
        self.assertEqual(self.f.welcome(event())[1], "")
        self.clock.t += 5 * DAY
        self.assertEqual(self.f.welcome(event())[1], "again")
        self.clock.t += 31 * DAY
        self.assertEqual(self.f.welcome(event())[1], "")

    def test_other_site_is_someone_else(self):
        self.f.welcome(event("Sara", "aparat"))
        self.assertEqual(self.f.welcome(event("Sara", "kick"))[1], "")

    def test_flood(self):
        got = [self.f.welcome(event(f"fake{i}"))[1] for i in range(40)]
        self.assertEqual(got.count(""), fo.MOST)
        self.assertEqual(set(got[fo.MOST:]), {"flood"})
        self.clock.t += fo.SPAN + 1
        self.assertEqual(self.f.welcome(event("real"))[1], "")

    def test_too_many_wait(self):
        self.assertEqual(self.f.welcome(event(), fo.WAITING)[1], "flood")

    def test_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "f.json"
            a = fo.Followers(p, self.clock)
            a.welcome(event("Sara"))
            a.save()
            self.assertNotIn("Sara", p.read_text(encoding="utf-8"))          # no names on the disk
            self.assertEqual(fo.Followers(p, self.clock).welcome(event("sara"))[1], "again")
            p.write_text("broken", encoding="utf-8")
            self.assertEqual(fo.Followers(p, self.clock).welcome(event("Sara"))[1], "")


class Saved(unittest.TestCase):
    def test_off_until_chosen(self):
        for d in (None, {}, [], "x", {"enabled": True}, {"media_path": "a.webm", "media_size": "big"}):
            self.assertFalse(fo.load(d).works(), d)

    def test_round(self):
        g = fo.new_video(enabled=True, media_path="C:/x/a.webm", media_volume=40)
        h = fo.load(g.to_dict())
        self.assertTrue(h.works())
        self.assertEqual((h.media_path, h.media_volume, h.show_amount, h.show_text), ("C:/x/a.webm", 40, False, False))
        self.assertIsInstance(h, fo.FollowVideo)


class Line(unittest.TestCase):
    def setUp(self):
        self.clock, self.started = Clock(), []
        self.line = DonationLine(lambda t: self.started.append(t.who), clock=self.clock)
        self.video = fo.new_video(enabled=True, media_path="a.webm", duration=5.0)
        self.gift = Binding(word="", key="", source="donate", action="media", media_path="b.webm", duration=5.0)
        self.gift.cooldown = 0.0

    def run_for(self, s):
        end = self.clock.t + s
        while self.clock.t < end:
            self.clock.t += 0.1
            self.line.tick()

    def test_donations_first(self):
        self.line.add([self.gift], "donor1")
        self.line.add_later(self.video, "follower1")
        self.line.add_later(self.video, "follower2")
        self.line.add([self.gift], "donor2")
        self.run_for(7)
        self.line.add([self.gift], "donor3")
        self.run_for(30)
        self.assertEqual(self.started, ["donor1", "donor2", "donor3", "follower1", "follower2"])

    def test_nobody_cuts_a_running_one(self):
        self.line.add_later(self.video, "follower")
        self.line.add([self.gift], "donor")
        self.assertEqual(self.started, ["follower"])
        self.run_for(6)
        self.assertEqual(self.started, ["follower", "donor"])

    def test_forgotten_after_a_while(self):
        self.gift.duration = 200.0
        self.line.add([self.gift], "donor")
        self.line.add_later(self.video, "follower")
        self.run_for(210)
        self.assertEqual(self.started, ["donor"])
        self.assertFalse(self.line.active())

    def test_switched_off(self):
        self.line.add([self.gift], "donor")
        self.line.add_later(self.video, "follower")
        self.assertEqual(self.line.drop([self.video]), 1)
        self.run_for(10)
        self.assertEqual(self.started, ["donor"])

    def test_clear_keeps_what_is_no_donation(self):
        self.line.add([self.gift], "a")
        self.line.add([self.gift], "b")
        self.line.add_later(self.video, "follower")
        self.assertEqual(self.line.clear(), 1)
        self.assertEqual(self.line.drop(None), 1)


if __name__ == "__main__":
    unittest.main()
