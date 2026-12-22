"""Chat games with made-up chat and a made-up clock.

    python tests/test_games.py -v
"""
import random
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import game_words                                        # noqa: E402
import games as G                                        # noqa: E402
import games_play as GP                                  # noqa: E402
from bindings import Binding                             # noqa: E402
from points import Points                                # noqa: E402


class Case(unittest.TestCase):
    def setUp(self):
        self.now = 1000.0
        self.gm = G.GameManager(clock=lambda: self.now, rng=random.Random(5))
        self.gm.platforms = ("kick", "twitch")
        self.n = 0

    def say(self, user, text, platform="twitch", **kw):
        self.n += 1
        return self.gm.on_message({"username": user, "platform": platform, "text": text, "id": self.n,
                                   "source": platform + ":x", "user_key": f"{platform}:{user}", **kw})

    def mod(self, text, user="Mod"):
        return self.say(user, text, role=["moderator"])

    def go(self, secs, step=0.2):
        out, end = [], self.now + secs
        while self.now < end - 1e-9:
            self.now = min(end, self.now + step)
            out += self.gm.tick()
        return out

    def items(self, n=4, act=True):
        b = Binding("", "", action="block_mouse", duration=10).to_dict()
        return [{"text": f"thing {i}", "act": b if act and i % 2 else None} for i in range(n)]

    def kinds(self, evs):
        return [e[0] for e in evs]


class PollRaffle(Case):
    def test_poll_late_votes_and_points(self):
        self.gm.start_poll("Q", ["Red", "Blue"], 30, ["", "f2"])
        self.say("ali", "1"), self.say("ALI", "blue", "kick"), self.say("sara", "۲"), self.say("bot", "1", bot=True)
        self.say("old", "1", history=True)
        self.go(30.5)
        self.say("late_kick", "2", "kick")               # Kick has 10 s
        self.now += 4
        self.say("late_twitch", "1")                     # Twitch only 3 s
        out = self.go(10)
        self.assertEqual(self.gm.game.counts(), [0, 3])
        self.assertIn(("press", "f2"), out)
        self.assertEqual(self.kinds(out).count("result"), 1)
        self.assertEqual(self.gm.points.get("n:ali"), 105)

    def test_raffle_reroll_and_claim(self):
        self.mod("!raffle !join 2m")
        self.assertEqual((self.gm.game.word, self.gm.game.duration), ("!join", 120))
        for i in range(5):
            self.say(f"u{i}", "!join"), self.say(f"u{i}", "!join")
        self.assertEqual(len(self.gm.game.entries), 5)
        self.mod("!end")
        self.go(11)
        w = self.gm.game.winner
        self.go(5)
        self.assertIn(("claimed", w[2:]), self.say(w[2:], "hi"))
        self.mod("!reroll")
        self.assertNotEqual(self.gm.game.winner, w)

    def test_ban_removes_vote(self):
        self.gm.start_poll("Q", ["a", "b"], 30)
        self.say("x", "a")
        self.assertTrue(self.gm.on_delete({"source": "twitch:x", "user_key": "twitch:x"}))
        self.assertEqual(self.gm.game.counts(), [0, 0])


class Wheel(Case):
    def start(self, **kw):
        self.gm.settings.update(wheel_items=self.items(), **kw)
        return self.gm.start_wheel()

    def test_every_donation_spins_once_in_order(self):
        g = self.start(wheel_min=50000)
        self.assertFalse(self.gm.on_donation("poor", ("toman", 10000)))
        self.gm.on_donation("A", ("toman", 50000)), self.gm.on_donation("B", ("toman", 90000))
        out = self.go(2 * (GP.WHEEL_SECS + GP.LAND_SECS) + 1)
        self.assertEqual([e[2] for e in out if e[0] == "landed"], ["A", "B"])
        self.assertEqual(g.phase, "ready")
        for e in out:
            if e[0] == "do":
                self.assertEqual(e[1]["act"]["action"], "block_mouse")

    def test_stops_on_what_it_says(self):
        g = self.start()
        for _ in range(40):
            self.gm.spin()
            self.go(1)
            n, at = len(g.items), (-g.r1) % 1.0
            self.assertEqual(int(at * n), g.pick)
            self.assertTrue(5 < g.r1 - g.r0 < 8)
            self.go(GP.WHEEL_SECS + GP.LAND_SECS)

    def test_chat_spins_together(self):
        g = self.start(wheel_chat=True, wheel_need=3)
        for _ in range(9):
            self.say("spammer", "!spin")
        self.assertEqual((len(g.callers), g.queue), (1, []))
        self.say("b", "!بچرخان"), self.say("c", "!spin")
        self.assertEqual(len(g.queue), 1)
        self.say("d", "!spin")
        self.assertEqual(len(g.callers), 0)              # chat rests for a minute

    def test_vote_decides_what_is_on_it(self):
        g = self.start(wheel_vote=True, wheel_vote_secs=30, wheel_keep=2)
        self.gm.on_donation("early", ("toman", 60000))
        self.say("a", "2"), self.say("b", "thing 3"), self.say("c", "4"), self.say("c", "2")
        self.go(29)
        self.assertEqual(g.phase, "open")
        out = self.go(30)
        self.assertEqual([i["text"] for i in g.items], ["thing 1", "thing 3"])
        self.assertIn("landed", self.kinds(out))         # the donation from before the vote ended still spins

    def test_waits_aside_for_another_game(self):
        g = self.start()
        self.assertTrue(self.gm.can_start("poll"))
        self.gm.start_poll("Q", ["a", "b"], 10)
        self.assertIs(self.gm.parked, g)
        self.gm.on_donation("A", ("toman", 50000))
        self.assertEqual(self.gm.game.kind, "poll")
        out = self.go(10 + 10 + 15 + 7)
        self.assertIs(self.gm.game, g)
        self.assertEqual([e[2] for e in out if e[0] == "landed"], ["A"])

    def test_nothing_starts_during_a_spin(self):
        self.start()
        self.gm.spin()
        self.go(1)
        self.assertFalse(self.gm.can_start("poll"))
        self.assertEqual(self.mod("!poll Q")[0][1][0], "mod_busy")

    def test_viewers_cannot_spin_like_mods(self):
        g = self.start()
        self.say("viewer", "!spin")
        self.assertEqual(g.queue, [])
        self.mod("!spin")
        self.assertEqual(len(g.queue), 1)


class BossFight(Case):
    def test_beaten_gives_the_punishment_once(self):
        self.gm.settings.update(boss_item=self.items(2)[1], boss_don=50)
        g = self.gm.start_boss()
        out = []
        for _ in range(3):
            out += self.gm.on_donation("A", ("superchat", None))
        out += self.go(3)
        self.assertTrue(g.beaten)
        self.assertEqual(self.kinds(out).count("do"), 1)

    def test_typing_fast_does_not_help(self):
        g = self.gm.start_boss()
        for _ in range(30):
            self.say("a", "!hit")
        self.assertEqual(g.max - g.hp, 1)
        self.now += 3.1
        self.say("a", "!بزن")
        self.assertEqual(g.max - g.hp, 2)

    def test_survives_and_late_hits_count(self):
        g = self.gm.start_boss(30)
        self.go(31)
        self.say("k", "!hit", "kick")
        self.assertEqual(g.max - g.hp, 1)
        out = self.go(12)
        self.assertEqual((g.phase, g.beaten), ("done", False))
        self.assertNotIn("do", self.kinds(out))

    def test_health_fits_the_chat(self):
        self.assertLess(GP.boss_health(5, 120, "normal"), GP.boss_health(200, 120, "normal"))


class SiteWar(Case):
    def test_small_site_can_win(self):
        self.gm.sizes = {"twitch": 1000, "kick": 20}
        g = self.gm.start_war()
        for i in range(50):
            self.say(f"t{i}", "!pull")
        for i in range(8):
            self.say(f"k{i}", "!بکش", "kick")
        self.go(110)
        self.assertEqual(g.sides[g.winner], "kick")
        self.assertEqual(self.gm.points.get("n:k1"), 130)

    def test_words(self):
        g = self.gm.start_war(["Cats", "Dogs"])
        self.say("a", "cats"), self.say("b", "2"), self.say("c", "!pull dogs"), self.say("a", "dogs!")
        self.say("d", "dogs are nice")
        self.assertEqual(g.counts(), [0, 3])
        self.assertGreater(g.state(self.now)["pos"], 0)

    def test_one_site_is_not_enough(self):
        self.gm.platforms = ("kick",)
        self.assertRaises(ValueError, self.gm.start_war)
        self.assertEqual(self.mod("!war")[0][1][0], "mod_failed")


class ViewerRace(Case):
    def run_race(self, n):
        g = self.gm.start_race()
        for i in range(n):
            self.say(f"v{i}", "!join")
        self.go(60 + 11)
        return g

    def test_five_and_five_hundred(self):
        for n in (1, 5, 500):
            g = self.run_race(n)
            self.assertEqual((g.phase, len(g.runners)), ("race", n))
            by_time = [r[0] for r in sorted(g.runners, key=lambda r: r[1])]
            self.assertEqual(by_time[0], g.places[0])    # who you see first is who wins
            for _, f, w, a in g.runners:
                ps = [GP.race_pos(t / 20 * 1.0, f, w, a) for t in range(0, 420)]
                self.assertEqual((ps[0], ps[-1]), (0.0, 1.0))
                self.assertTrue(all(-0.001 <= p <= 1 for p in ps))
            out = self.go(25)
            self.assertIn("result", self.kinds(out))
            self.assertEqual(g.winner, g.places[0])
            self.gm.cancel()

    def test_luck_is_even(self):
        wins = {}
        for _ in range(600):
            g = GP.Race("!join", 5, {}, 0, rng=self.gm.rng)
            for u in "abc":
                g.add({"username": u, "platform": "kick", "text": "!join"}, u, 1)
            g.finish(6)
            wins[g.places[0]] = wins.get(g.places[0], 0) + 1
        self.assertTrue(all(150 < w < 250 for w in wins.values()), wins)

    def test_nobody(self):
        g = self.run_race(0)
        self.assertEqual(g.phase, "done")
        self.assertTrue(g.state(self.now)["no_one"])


class GuessWord(Case):
    def test_letters_lives_and_votes(self):
        g = self.gm.start_word("Banana", "A fruit")
        self.say("a", "A"), self.say("b", "a"), self.say("c", "x")
        self.go(20)
        self.assertEqual([c for c in g.state(self.now)["cells"]], [None, "a", None, "a", None, "a"])
        self.go(20)                                      # c's vote was still there
        self.assertEqual((g.wrong, g.lives), (["x"], 5))
        self.go(20)                                      # nobody voted: nothing is played
        self.assertEqual(len(g.played), 2)
        self.assertNotIn("Banana", str(g.state(self.now)))
        out = self.say("d", "banana!")
        self.assertIn("result", self.kinds(out))
        self.assertTrue(g.won)
        self.assertEqual(g.state(self.now)["solver"], "d")

    def test_persian(self):
        g = self.gm.start_word("آبگوشت", "خوراکی")
        self.say("a", "ا")
        self.go(20)
        self.assertEqual(g.state(self.now)["cells"][0], "آ")
        self.say("b", "ابگوشت")
        self.assertTrue(g.won)

    def test_lost_shows_the_word(self):
        self.gm.settings["word_lives"] = 2
        g = self.gm.start_word("cat", "")
        for ch in "xz":
            self.say("a", ch)
            self.go(20)
        self.assertEqual((g.phase, g.won, "".join(g.state(self.now)["cells"])), ("done", False, "cat"))

    def test_word_lists(self):
        for lang in ("en", "fa"):
            ws = game_words.all_words(lang)
            self.assertGreater(len(ws), 80)
            self.assertEqual(len(ws), len({w for w, _ in ws}))
            for w, hint in ws:
                self.assertTrue(w.isalpha() and 2 <= len(w) <= 12, w)


class Prediction(Case):
    def test_shares_and_never_below_zero(self):
        g = self.gm.start_predict("Win?", ["Yes", "No"], 30)
        self.say("a", "yes 50"), self.say("b", "no 100"), self.say("c", "1"), self.say("d", "2 99999")
        self.go(41)
        self.assertEqual(g.phase, "wait")
        self.say("e", "yes 10")                          # too late
        self.assertEqual(len(g.people), 4)
        self.gm.settle(0)
        self.gm.tick()
        P = self.gm.points
        self.assertEqual((P.get("n:b"), P.get("n:d")), (0, 0))
        self.assertEqual((P.get("n:a"), P.get("n:c")), (100 + 166, 100 + 33))
        self.assertFalse(self.gm.settle(1))              # only once

    def test_broke_people_can_still_play(self):
        self.gm.points.add("n:a", "a", "kick", -500)
        self.gm.start_predict("Win?", ["Yes", "No"], 30)
        self.say("a", "yes 50")
        self.go(41)
        self.mod("!result yes")
        self.assertEqual(self.gm.points.get("n:a"), 10)

    def test_file(self):
        f = Path(tempfile.mkdtemp()) / "p.json"
        p = Points(f)
        p.add("n:a", "a", "kick", 7)
        p.save()
        self.assertEqual(Points(f).get("n:a"), 107)
        f.write_text("{broken", encoding="utf-8")
        self.assertEqual(Points(f).get("n:a"), 100)
        self.assertTrue(f.with_suffix(".broken.json").exists())


class Commands(Case):
    def test_all_start_in_both_languages(self):
        M = G.GameManager
        self.gm.settings["wheel_items"] = self.items()
        for kind, cmds in (("wheel", M.WHEEL_CMDS), ("boss", M.BOSS_CMDS), ("war", M.WAR_CMDS), ("race", M.RACE_CMDS),
                           ("word", M.WORD_CMDS), ("predict", M.PREDICT_CMDS), ("poll", M.POLL_CMDS),
                           ("raffle", M.RAFFLE_CMDS), ("board", M.TOP_CMDS)):
            for c in cmds:
                self.gm.game = self.gm.parked = None
                self.say("viewer", c + (" سؤال؟" if kind in ("poll", "predict") else ""))
                self.assertIsNone(self.gm.game, c)       # viewers can't
                self.mod(c + (" سؤال؟" if kind in ("poll", "predict") else ""))
                self.assertEqual(self.gm.game.kind, kind, c)

    def test_saved_settings_stay(self):
        old = {"poll_question": "Q", "poll_options": ["a", "b", "c"], "raffle_word": "!in", "grace": {"kick": 14}, "junk": 1}
        self.gm.load({**old, "wheel_items": [{"text": "x", "act": None}, {"nope": 1}, "z"], "boss_item": "bad"})
        s = self.gm.to_cfg()
        self.assertEqual((s["poll_options"], s["raffle_word"], s["grace"]["kick"]), (["a", "b", "c"], "!in", 14))
        self.assertEqual((s["wheel_items"], s["boss_item"], "junk" in s), ([{"text": "x", "act": None}], {}, False))


if __name__ == "__main__":
    unittest.main()
