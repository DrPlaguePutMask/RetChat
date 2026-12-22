"""The moderator guide: every command of the app is in it, and every example in it really does what it says.

    python -m unittest discover -s src/tests"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import games as G                                        # noqa: E402
import mod_guide as MG                                   # noqa: E402
import pins                                              # noqa: E402

KIND = {"poll": "poll", "raffle": "raffle", "predict": "predict", "boss": "boss", "war": "war", "race": "race", "word": "word",
        "wheel": "wheel", "board": "board"}


def msg(text, role="moderator"):
    return {"source": "kick:x", "platform": "kick", "channel": "x", "id": text, "username": "Mod", "user_key": "kick:mod",
            "text": text, "badges": [], "role": [role]}


class Guide(unittest.TestCase):
    def setUp(self):
        self.now = 1000.0

    def manager(self):
        gm = G.GameManager(clock=lambda: self.now)
        gm.platforms = ("kick", "twitch")
        gm.settings["wheel_items"] = [{"text": "a", "act": None}, {"text": "b", "act": None}]
        return gm

    def cards(self, lang):
        return {c.key: c for s in MG.build(lang, dict(G.DEFAULT_SETTINGS), 300) for c in s.cards}

    def test_every_command_is_in_it(self):
        want = {c for k, v in vars(G.GameManager).items() if k.endswith("_CMDS") for c in v} | set(pins.PIN_CMDS) | set(pins.UNPIN_CMDS)
        want -= {"!برترینها"}                                  # the same word, only written without the half space
        for lang in ("en", "fa"):
            text = MG.text(MG.build(lang, G.DEFAULT_SETTINGS), lang == "fa")
            text = re.sub("[\u2066-\u2069]", "", text)
            self.assertEqual([c for c in want if c not in text], [], lang)

    def test_examples_start_what_they_say(self):
        for lang in ("en", "fa"):
            for key, kind in KIND.items():
                for both, _what in self.cards(lang)[key].examples:
                    games = []
                    for cmd in both:
                        gm = self.manager()
                        gm.on_message(msg(cmd))
                        self.assertIsNotNone(gm.game, cmd)
                        self.assertEqual(gm.game.kind, kind, cmd)
                        games.append(gm.game)
                    # the English and the Persian one are the same command: time and number of answers
                    self.assertEqual(*[(g.duration, len(getattr(g, "options", ()))) for g in games], both)
                    self.assertTrue(both[0].isascii() and not re.search("[A-Za-z0-9]", both[1]), both)

    def test_times_words_and_answers(self):
        for cmd, secs in (("!poll 60 Best map? | Dust | Mirage", 60), ("!poll 2m What next? | CS2 | Valorant | Minecraft", 120),
                          ("!poll 2 minutes A? | b | c", 120), ("!نظرسنجی ۲ دقیقه بعدی چی؟ | کانتر | ولورانت | ماینکرفت", 120),
                          ("!نظرسنجی ۶۰ بهترین مپ؟ | داست | میراژ", 60), ("!poll 90s A? | b | c", 90), ("!poll 1h A? | b | c", 3600),
                          ("!نظرسنجی ۹۰ ثانیه چی؟ | ب | پ", 90), ("!نظرسنجی ۱ ساعت چی؟ | ب | پ", 3600), ("!poll 3 A? | b | c", 10),
                          ("!raffle !join 2m", 120), ("!قرعه‌کشی !شرکت ۲ دقیقه", 120), ("!raffle 90", 90), ("!raffle", 120),
                          ("!boss 2m", 120), ("!غول ۲ دقیقه", 120), ("!war 60 Cats | Dogs", 60), ("!race 60", 60),
                          ("!predict 60 Will I win? | Yes | No", 60)):
            gm = self.manager()
            gm.on_message(msg(cmd))
            self.assertEqual(gm.game.duration, secs, cmd)
        gm = self.manager()
        gm.on_message(msg("!poll 2 minutes Best map? | Dust | Mirage"))
        self.assertEqual((gm.game.question, gm.game.options), ("Best map?", ["Dust", "Mirage"]))
        gm.on_message(msg("!poll minutes or hours?"))           # a unit without a number is just a word
        self.assertEqual((gm.game.question, gm.game.options), ("minutes or hours?", ["Yes", "No"]))
        gm = self.manager()
        gm.on_message(msg("!قرعه‌کشی !شرکت ۲ دقیقه"))
        self.assertEqual(gm.game.word, "!شرکت")
        gm = self.manager()
        gm.on_message(msg("!نبرد ۶۰ گربه | سگ"))
        self.assertEqual(gm.game.sides, ["گربه", "سگ"])

    def test_running_game(self):
        for i, lang in enumerate(("en", "fa")):
            c = {k: v.examples[0][0][i] for k, v in self.cards(lang).items() if v.examples}
            gm = self.manager()
            gm.on_message(msg("!raffle"))
            gm.on_message(msg(c["end"]))
            self.assertEqual(gm.game.phase, "closing")
            gm.on_message(msg(c["cancel"]))
            self.assertIsNone(gm.game)
            gm.on_message(msg("!predict 60 Win? | Yes | No" if lang == "en" else "!پیش‌بینی ۶۰ می‌برم؟ | آره | نه"))
            gm.game.phase = "wait"
            gm.on_message(msg(self.cards(lang)["result"].examples[1][0][i]))
            self.assertEqual((gm.game.phase, gm.game.winner), ("done", 1))
            gm = self.manager()
            gm.on_message(msg(c["wheel"]))
            gm.on_message(msg(c["spin"]))
            self.assertEqual(len(gm.game.queue), 1)

    def test_pin_examples(self):
        want = {"pin": [300, 600, None, 0], "pin_name": [300]}
        for lang in ("en", "fa"):
            cards = self.cards(lang)
            for key, secs in want.items():
                for i in (0, 1):
                    got = [pins.command(msg(both[i])) for both, _w in cards[key].examples]
                    self.assertEqual([g[0] for g in got], ["pin"] * len(secs))
                    self.assertEqual([g[2] for g in got], secs)
            self.assertEqual([pins.command(msg(c))[0] for c in cards["unpin"].examples[0][0]], ["unpin", "unpin"])

    def test_both_languages_stand_in_every_guide(self):
        for lang in ("en", "fa"):
            t = MG.text(MG.build(lang, G.DEFAULT_SETTINGS), lang == "fa").splitlines()
            for c in self.cards(lang).values():
                for both, _w in c.examples:
                    for cmd in both:
                        self.assertIn(cmd, t)              # a line of its own, without invisible signs

    def test_copied_with_direction_marks(self):
        for mark in "\u200e\u200f\u2066\u2067\u2068":
            gm = self.manager()
            gm.on_message(msg(f"{mark}!poll 60 A? | b | c\u2069"))
            self.assertEqual((gm.game.duration, gm.game.options), (60, ["b", "c"]))
            self.assertEqual(pins.command(msg(f"{mark}!pin\u2069 5m")), ("pin", "", 300))

    def test_viewers_are_still_no_mods(self):
        gm = self.manager()
        gm.on_message(msg("\u2068!poll 60 A? | b | c", role="regular"))
        self.assertIsNone(gm.game)

    def test_settings_stand_in_it(self):
        s = {**G.DEFAULT_SETTINGS, "poll_secs": 0, "raffle_secs": 45, "raffle_word": "!luck", "boss_word": "smash"}
        t = MG.text(MG.build("en", s, 0), False)
        for x in ("it runs until somebody writes !end / ", "45 seconds (set in", "!luck (set in", "smash to hit the boss", "until somebody writes !unpin / "):
            self.assertIn(x, t)
        self.assertNotIn("**", t)
        self.assertEqual([MG._span(n, False) for n in (60, 90, 120, 3600, 300)], ["60 seconds", "90 seconds", "2 minutes", "1 hour", "5 minutes"])


if __name__ == "__main__":
    unittest.main()
