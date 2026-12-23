"""Donation triggers and donation sites, with made-up payloads only.

    python tests/test_donations.py -v

A fake server on this PC plays Donofa, Reymit and Sibmo: every address in donations.py is pointed at it, so the real
sites are never contacted.  Donofa's and Reymit's payloads have the shape of real answers (December 2026) with made-up
people; Sibmo's follow its public docs."""
import asyncio
import json
import os
import socket
import sys
import tempfile
import time
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
TMP = tempfile.mkdtemp(prefix="retchat-test-")
os.environ["USERPROFILE"] = os.environ["LOCALAPPDATA"] = TMP
os.environ["RETCHAT_BACKUP_DIR"] = str(Path(TMP) / "Backups")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import aiohttp                                           # noqa: E402
from aiohttp import web                                  # noqa: E402

import donations as dn                                   # noqa: E402
from bindings import Binding, BindingManager             # noqa: E402

dn.HOSTS = {p: ["http://127.0.0.1:1"] for p in dn.PROVIDERS}       # nothing real, even if a test forgets to set it
dn.DONOFA_WS = "ws://127.0.0.1:1/"
dn.resolve_proxy = lambda spec: None                      # never through this PC's proxy
KEY = "0f3e2a10-1b2c-4d5e-8f90-a1b2c3d4e5f6"


def donofa(i=501, amount=500000, name="Ali", **kw):       # /api/v2/donates, and "donate.created"
    return {"id": i, "type": "IRT", "currency": "IRT", "amount": amount, "name": name, "message": "Keep going!",
            "phone": "+989121234567", "email": "ali@example.com", "ip": "203.0.113.10",
            "visible": {"list": True, "live": True, "name": True, "message": True}, "status": "pending",
            "meta": {"bank": "SAMAN", "amount": 1101200, "cardPan": "6219-****-1234", "referenceId": "225446589573"},
            "details": {"irt": amount, "usd": 0.3447657661384855, "credited": {"amount": amount, "currency": "IRT"}},
            "addons": {"tts": False, "voice": False, "tts_model": None}, "is_visible": 1,
            "created_at": "2026-08-30T10:20:00.000000Z", "withdrawable_at": "2026-09-03T20:30:00.000000Z", **kw}


def donofa_v1(i=501, amount=500000, name="Ali", **kw):    # /api/v1/donates/last
    return {"id": i, "name": name, "email": "ali@example.com", "phone": "+989121234567", "description": "Keep going!",
            "type": "IRT", "amount": amount, "currency": "IRT", "meta": {}, "status": 2, "is_visible": 1,
            "is_blocked": 0, "created_at": "2026-08-30T10:20:00.000000Z", **kw}


def reymit(i="1", amount=100000, name="Ali", toman=None, cur="Toman", t=1797306986.8392, **kw):    # last-donates
    return {"id": i, "user_id": "streamer", "authority": "A0000000", "ref_id": "7786869", "time": t, "amount": amount,
            "currency": cur, "currency_name": "تومان", "currency_symbol": "ت", "toman_amount": toman or amount,
            "name": name, "description": "سلام", "censored_name": "", "censored_description": "",
            "phone": "09121234567", "email": "", "for_goal": "", **kw}


def sibmo(name="علی", toman="50000", usd=None, t="1796284800", note="موفق باشی"):      # sibmo.ir/learn/api
    return {"name": name, "amount": toman, "amount_toman": toman, "amount_usd": usd, "display_amount": usd or toman,
            "currency": "USD" if usd else "TOMAN", "description": note, "year": "2026", "month": "12", "day": "03",
            "unixtime": t}


def sibmo_live(name="علی", amount="50000", cur="TOMAN", toman="50000", usd=None, ts=None, label="تومان"):
    ts = ts or int(time.time() * 1000)
    return {"type": "donation", "subType": label, "timestamp": ts, "data": {
        "name": name, "amount": amount, "currency": label, "currency_code": cur, "display_amount": amount,
        "amount_toman": toman, "amount_usd": usd, "message": "موفق باشی", "type": "manual_donation", "timestamp": ts}}


class Parsers(unittest.TestCase):
    def test_donofa(self):
        d = dn.parse_donofa(donofa())
        self.assertEqual((d.name, d.toman, d.note, d.id), ("Ali", 500000, "Keep going!", "501"))
        m = dn.to_msg(d)
        for private in ("+989121234567", "ali@example.com", "203.0.113.10"):
            self.assertNotIn(private, json.dumps(m))
        for good in (donofa(status="paid"), donofa_v1(), donofa_v1(status=1), donofa(visible=True)):     # pending = paid,
            self.assertEqual(dn.parse_donofa(good).toman, 500000)                 # but its money can't be withdrawn yet
        for bad in (donofa(status="refunded"), donofa_v1(status=3), donofa_v1(is_blocked=1), donofa(amount=None),
                    donofa(amount=0), donofa(amount="inf"), None, [], "x"):
            self.assertIsNone(dn.parse_donofa(bad))
        h = dn.parse_donofa(donofa(visible={"list": True, "live": True, "name": False, "message": False}))
        self.assertEqual((h.name, h.note, h.toman), ("", "", 500000))
        h = dn.parse_donofa(donofa(visible={"list": False, "live": True, "name": True, "message": True}, is_visible=0))
        self.assertEqual(h.name, "Ali")                    # only hidden from Donofa's own list
        usd = dn.parse_donofa(donofa(type="international", currency="USD", amount=5, details={"irt": 1478220, "usd": 5}))
        self.assertEqual((usd.toman, usd.other), (1478220, "5 USD"))
        c = dn.parse_donofa(donofa(type="crypto", currency="usdtbep20", amount=1, details={"irt": 290114}))
        self.assertEqual((c.toman, c.other), (290114, "1 USDT"))
        c = dn.parse_donofa(donofa_v1(type="crypto", currency="usdtbep20", amount=1))
        self.assertEqual((c.toman, c.other), (None, "1 USDT"))       # v1 doesn't say what it is worth

    def test_donofa_list_and_push_are_the_same_donation(self):
        a, b = dn.parse_donofa(donofa()), dn.parse_donofa_list({"status": True, "donates": [donofa_v1()]})[0]
        self.assertTrue(set(a.keys()) & set(b.keys()))
        c = dn.parse_donofa(donofa_v1(i=9001))             # even if the two used different ids
        self.assertTrue(set(a.keys()) & set(c.keys()))

    def test_sibmo(self):
        a, b = dn.parse_sibmo_list({"status": "success", "data": [
            sibmo(), sibmo("سارا", "6000000", "50.00", "1796284860", "استریم عالی بود")]})
        self.assertEqual((a.name, a.toman, a.other, a.ts), ("علی", 50000, "", 1796284800))
        self.assertEqual((b.toman, b.other), (6000000, "50.00 USD"))
        self.assertEqual(dn.parse_sibmo_list({"status": "success", "data": []}), [])
        with self.assertRaises(dn.FormatError):
            dn.parse_sibmo_list({"status": "success", "data": None})

    def test_sibmo_live(self):
        a = dn.parse_sibmo_live(sibmo_live(ts=1796284860000))
        self.assertEqual((a.toman, a.other, a.ts), (50000, "", 1796284860))
        b = dn.parse_sibmo_live(sibmo_live("سارا", "50.00", "USD", "6000000", "50.00", label="دلار"))
        self.assertEqual((b.toman, b.other), (6000000, "50.00 USD"))
        c = dn.parse_sibmo_live(sibmo_live("سارا", "50.00", "USD", None, "50.00", label="دلار"))
        self.assertEqual((c.toman, c.other), (None, "50.00 USD"))        # dollars never become Toman by mistake
        old = sibmo_live()
        del old["data"]["currency_code"]                                  # older overlays only send the Persian label
        self.assertEqual(dn.parse_sibmo_live(old).toman, 50000)
        for kind in ("Follow", "Subscription", "Ruby", "Raid"):
            self.assertIsNone(dn.parse_sibmo_live({"type": "donation", "subType": kind, "data": {
                "name": "x", "amount": "30", "currency": kind}}))
        self.assertIsNone(dn.parse_sibmo_live({"type": "connection", "message": "Donation page connected"}))

    def test_reymit(self):
        a, b = dn.parse_reymit_list({"ok": True, "data": {"donates": [
            reymit("2", 19, "Sara", 5456800, "USDT_BSC"), reymit("1", 89000, "Ali")]}})
        self.assertEqual((a.name, a.toman, a.other, a.id), ("Sara", 5456800, "19 USDT", "2"))     # never "19 Toman"
        self.assertEqual((b.toman, b.other, b.note, b.ts), (89000, "", "سلام", 1797306986.8392))
        m = dn.to_msg(a)
        self.assertNotIn("09121234567", json.dumps(m))
        from events import plain
        self.assertIn("19 USDT (5,456,800 Toman)", plain(m))
        c = dn.parse_reymit(reymit(censored_description="سلام ***", censored_name="A***"))
        self.assertEqual((c.name, c.note), ("A***", "سلام ***"))       # what Reymit's word filter left
        self.assertEqual(dn.parse_reymit_list({"ok": True, "data": {"donates": []}}), [])
        with self.assertRaises(dn.KeyRejected):
            dn.parse_reymit_list({"ok": False, "message": "no"})
        with self.assertRaises(dn.FormatError) as e:
            dn.parse_reymit_list({"ok": True, "data": {"list": [{"foo": 1}]}})
        self.assertIn("foo", e.exception.args[0])

    def test_key_cleaning(self):
        self.assertEqual(dn.clean_key("reymit", " https://api.reymit.ir/user/AbC-123/donates/last-donates "), "AbC-123")
        self.assertEqual(dn.clean_key("donofa", f"Authorization: Api {KEY}"), KEY)
        self.assertEqual(dn.clean_key("sibmo", "https://sibmo.ir/api/?endpoint=user_info&api_key=k1"), "k1")
        self.assertEqual(dn.clean_key("sibmo", "apiXYZ"), "apiXYZ")


def event(platform, name="Ali", **ev):
    return {"event": "donate", "platform": platform, "username": name, "ev": ev, "text": ev.get("note", "")}


class Triggers(unittest.TestCase):
    def bm(self, **kw):
        bm = BindingManager()
        bm.bindings = [Binding(word="", key="a", source="donate", **kw)]
        bm.ensure_groups()
        return bm, bm.bindings[0]

    def test_amounts(self):
        bm, b = self.bm(min_amount=50000)
        self.assertEqual(bm.process(event("donofa", provider="donofa", toman=49999)), [])
        self.assertEqual(bm.process(event("donofa", provider="donofa", toman=50000)), [b])
        self.assertEqual(bm.process(event("aparat", toman=70000)), [b])
        self.assertEqual(bm.process(event("sibmo", provider="sibmo", amount="50.00 USD")), [])
        self.assertEqual(bm.process(event("aparat", rubies=60000)), [])
        bm, b = self.bm()
        self.assertEqual(bm.process(event("sibmo", provider="sibmo", amount="50.00 USD")), [b])

    def test_exact_amount(self):
        bm, b = self.bm(min_amount=50000, exact_amount=True)
        self.assertEqual(bm.process(event("donofa", provider="donofa", toman=49999)), [])
        self.assertEqual(bm.process(event("donofa", provider="donofa", toman=50001)), [])
        self.assertEqual(bm.process(event("donofa", provider="donofa", toman=50000)), [b])
        self.assertEqual(Binding.from_dict(b.to_dict()).exact_amount, True)
        self.assertIn("exactly", b.auto_title())
        # an exact trigger wins over "from 10,000" at its own amount; the other one still gets bigger donations
        exact = Binding(word="", key="a", source="donate", min_amount=50000, exact_amount=True)
        from_ = Binding(word="", key="b", source="donate", min_amount=10000)
        bm.bindings = [from_, exact]
        bm.ensure_groups()
        self.assertEqual(bm.process(event("donofa", provider="donofa", toman=50000)), [exact])
        self.assertEqual(bm.process(event("donofa", provider="donofa", toman=60000)), [from_])
        self.assertEqual(bm.process(event("donofa", provider="donofa", toman=20000)), [from_])
        # "any amount" (0) can't be exact; "Any of these" has no unit
        self.assertFalse(Binding(word="", key="a", source="donate", exact_amount=True).exact())

    def test_other_kinds(self):
        for kind, msg in (("ruby", event("aparat", rubies=30)), ("kicks", event("kick", kicks=30, amount="30 Kicks")),
                          ("bits", event("twitch", bits=30, amount="30 bits"))):
            bm, b = self.bm(donate_from=kind, min_amount=30)
            self.assertEqual(bm.process(msg), [b], kind)
            self.assertEqual(bm.process(event("donofa", provider="donofa", toman=10 ** 6)), [], kind)
            bm, b = self.bm(donate_from=kind, min_amount=31)
            self.assertEqual(bm.process(msg), [], kind)
        bm, b = self.bm(donate_from="superchat", min_amount=5)
        self.assertEqual(bm.process(event("youtube", amount="$5.00")), [b])
        bm, b = self.bm(donate_from="any", min_amount=10 ** 9)
        self.assertEqual(bm.process(event("youtube", amount="$5.00")), [b])

    def test_never(self):
        bm, b = self.bm(donate_from="any")
        self.assertEqual(bm.process({**event("donofa", provider="donofa", toman=5), "history": True}), [])
        self.assertEqual(bm.process(event("kick", text="@ali tipped 5$")), [])          # a bot's words
        self.assertEqual(bm.process(event("twitch", text="Ali earned a new bits badge")), [])
        self.assertEqual(bm.process({**event("kick"), "event": "follow"}), [])
        self.assertEqual(bm.process({"platform": "kick", "username": "x", "text": "donation"}), [])
        bm.groups["General"]["active"] = False
        self.assertEqual(bm.process(event("aparat", rubies=30)), [])

    def test_threshold_cooldown_unique(self):
        bm, b = self.bm(threshold=3, unique_users=True)
        d = lambda n: bm.process(event("donofa", n, provider="donofa", toman=5))
        self.assertEqual([d("a"), d("a"), d("A"), d("b")], [[], [], [], []])
        self.assertEqual(b.acc, 2)
        self.assertEqual(d("c"), [b])
        self.assertEqual((b.acc, b.fired_count), (0, 1))
        self.assertEqual([d(""), d("")], [[], []])         # no name: can't be told apart, both count
        self.assertEqual(b.acc, 2)
        bm, b = self.bm(cooldown=60)                         # a donation is never lost to a cooldown: it waits in the line
        self.assertEqual([bm.process(event("aparat", toman=5)) for _ in range(2)], [[b], [b]])

    def test_word_in_the_message(self):
        say = lambda bm, note, **k: bool(bm.process(event("donofa", provider="donofa", toman=60000, note=note, **k)))
        bm, b = self.bm(min_amount=50000, donate_word="Jump", match="word")
        self.assertEqual([say(bm, t) for t in ("please JUMP now!", "jumping", "hello", "")], [True, False, False, False])
        self.assertFalse(bm.process(event("donofa", provider="donofa", toman=100, note="jump")))     # too small
        self.assertFalse(bm.process({"platform": "kick", "username": "u", "text": "jump", "role": ["regular"]}))   # chat
        self.assertEqual(b.title(), "💰 Donation from 50,000 Toman: \u2068Jump\u2069")
        self.assertEqual(Binding.from_dict(b.to_dict()).to_dict(), b.to_dict())
        bm, b = self.bm(donate_word="بپر", match="exact")
        self.assertEqual([say(bm, t) for t in ("بپر", " بپر ", "بپر لطفا")], [True, True, False])
        bm, b = self.bm(donate_word="كيك ١", match="contains")              # Arabic letters and digits
        self.assertTrue(say(bm, "سلام کیک ۱ بده"))
        # two triggers, two words: only the right one
        bm, b = self.bm(donate_word="jump", match="word")
        c = Binding(word="", key="b", source="donate", donate_word="shoot", match="word")
        bm.bindings.append(c)
        self.assertEqual(bm.process(event("sibmo", provider="sibmo", toman=5, note="shoot him")), [c])
        bm, b = self.bm(donate_from="kicks", donate_word="jump", match="word")
        self.assertTrue(bm.process(event("kick", kicks=5, amount="5 Kicks", note="jump")))

    def test_own_title_and_same_start(self):
        d = lambda **k: Binding(**{"word": "", "key": "a", "source": "donate", "min_amount": 5, **k})
        self.assertEqual(d(name="Jump!").bar_label(), "Jump!")
        self.assertEqual(Binding.from_dict(d(name="Jump!").to_dict()).title(), "Jump!")
        self.assertEqual(d(name="J", threshold=3).bar_label(), "J    0 / 3")
        self.assertEqual(d(name="J", threshold=3, show_count=False).bar_label(), "J")
        c = d(name="J", cooldown=60)
        c.last_fire = time.time()
        self.assertIn("60", c.bar_label())                   # the cooldown still shows
        self.assertTrue(d().same_start(d(key="b", name="x", action="block_mouse")))       # another action: same start
        self.assertFalse(d().same_start(d(min_amount=6)))
        self.assertFalse(d().same_start(d(donate_word="jump")))
        self.assertFalse(d().same_start(d(donate_from="ruby")))
        self.assertTrue(d(donate_from="any").same_start(d(donate_from="any", min_amount=9)))   # no amount there
        w = lambda t, **k: Binding(word=t, key="a", **k)
        self.assertTrue(w("Shot").same_start(w("shot ")))
        self.assertFalse(w("shot").same_start(w("shot", match="word")))
        self.assertFalse(w("").same_start(d()))
        bm = BindingManager()                                # several triggers for one amount: all of them start
        bm.bindings = [d(), d(action="block_mouse"), d(action="block_keyboard"), d(min_amount=1), d(min_amount=6)]
        bm.ensure_groups()
        self.assertEqual(bm.process(event("donofa", provider="donofa", toman=5)), bm.bindings[:3])

    def test_the_best_one_starts(self):
        d = lambda n, word="", **k: Binding(word="", key="a", source="donate", min_amount=n, donate_word=word, match="word",
                                            name=f"{n}{word}" + k.pop("tag", ""), **k)
        def start(bindings, toman, note="", **ev):
            bm = BindingManager()
            bm.bindings = bindings
            bm.ensure_groups()
            return [b.name for b in bm.process(event("donofa", provider="donofa", toman=toman, note=note, **ev))]
        tiers = lambda: [d(1), d(2), d(5)]
        self.assertEqual([start(tiers(), n) for n in (1, 2, 3, 5, 100)], [["1"], ["2"], ["2"], ["5"], ["5"]])
        self.assertEqual(start([d(1), d(2), d(2, tag="b")], 4), ["2", "2b"])                # same amount: together
        self.assertEqual(start([d(0, with_bigger=True, tag="gif"), *tiers()], 2), ["0gif", "2"])
        self.assertEqual(start([d(0, donate_from="any"), d(2)], 4), ["2"])                  # its own kind before "any"
        self.assertEqual(start([d(0, donate_from="any"), d(2)], 1), ["0"])
        w = lambda: [d(1), d(2), d(1, "jump"), d(3, "jump"), d(1, "shoot")]
        self.assertEqual(start(w(), 2, "hello"), ["2"])
        self.assertEqual(start(w(), 2, "jump please"), ["1jump"])                           # the word goes first
        self.assertEqual(start(w(), 9, "jump please"), ["3jump"])
        self.assertEqual(start(w(), 9, "jump and shoot"), ["3jump", "1shoot"])              # both words are there
        off = [d(1), d(2, enabled=False)]
        self.assertEqual(start(off, 9), ["1"])                                              # a switched off one takes nothing
        slow = d(2, threshold=3)                                                            # counts only for the one that fits
        self.assertEqual([start([d(1), slow], 2) for _ in range(3)], [[], [], ["2"]])

    def test_order(self):
        bm = BindingManager()
        a, b, c, x = (Binding(word=t, key="k", group=g) for t, g in (("a", "1"), ("b", "2"), ("c", "1"), ("c", "1")))
        bm.bindings = [a, b, c, x]
        bm.ensure_groups()
        order = lambda: "".join(i.word for i in bm.ordered())
        self.assertEqual(order(), "accb")
        self.assertTrue(bm.move(c, -1))
        self.assertIs(bm.ordered()[0], c)
        self.assertFalse(bm.move(c, -1))                     # already on top of its group
        self.assertFalse(bm.move(x, 1))
        self.assertTrue(bm.move_group("2", -1))
        self.assertEqual((order(), list(bm.groups)), ("bcac", ["2", "1"]))
        self.assertFalse(bm.move_group("2", -1))
        self.assertEqual(len(bm.bindings), 4)

    def test_word_triggers_as_before(self):
        old = {"word": "shot", "key": "MouseLeft", "threshold": 100, "match": "exact",
               "weights": {"moderator": 100, "subscription": 75, "vip": 50, "regular": 25}}
        b = Binding.from_dict(old)
        self.assertEqual((b.source, b.title(), b.bar_label()), ("word", "shot", "shot    0 / 100"))
        bm = BindingManager()
        bm.bindings = [b]
        bm.ensure_groups()
        say = lambda t, **k: bm.process({"platform": "kick", "username": "u", "text": t, "role": ["regular"], **k})
        self.assertEqual([say("shot"), say("nope"), say("SHOT"), say("shot"), say("shot")], [[], [], [], [], [b]])
        self.assertEqual(bm.process({**event("donofa", provider="donofa", toman=5, note="shot"), "text": "shot"}), [])
        self.assertEqual(b.acc, 0)
        again = Binding.from_dict(json.loads(json.dumps(b.to_dict())))
        self.assertEqual(again.to_dict(), b.to_dict())
        for k, v in old.items():
            self.assertEqual(b.to_dict()[k], v)
        d = Binding(word="", key="a", source="donate", donate_from="kicks", min_amount=7)
        self.assertEqual(Binding.from_dict(d.to_dict()).to_dict(), d.to_dict())
        self.assertEqual(Binding.from_dict({"source": "??", "donate_from": 3}).source, "word")


class Card(unittest.TestCase):
    """What a donation's card says (Appearance ▸ Donation card)."""
    def look(self, msg, name=True, amount=True, text=False):
        from types import SimpleNamespace
        from events import event_look
        lk = event_look(msg, SimpleNamespace(don_name=name, don_amount=amount, don_text=text))
        return (lk["user"] + lk["rest"]).replace("\u2068", "").replace("\u2069", ""), lk["note"]

    def test_message_is_hidden_unless_wanted(self):
        from chat_view import ChatStyle
        from events import event_look
        self.assertEqual((ChatStyle().don_name, ChatStyle().don_amount, ChatStyle().don_text), (True, True, False))
        self.assertFalse(ChatStyle.from_dict({"font_size": 14}).don_text)              # settings from before: hidden too
        m = event("donofa", provider="donofa", toman=50000, note="bad words")
        self.assertEqual(event_look(m, ChatStyle())["note"], "")
        self.assertEqual(self.look(m), ("Ali donated 50,000 Toman", ""))
        self.assertEqual(self.look(m, text=True), ("Ali donated 50,000 Toman", "bad words"))
        bm = BindingManager()                                # a trigger still sees the word
        bm.bindings = [Binding(word="", key="a", source="donate", donate_word="bad", match="word")]
        bm.ensure_groups()
        self.assertEqual(len(bm.process(m)), 1)

    def test_name_and_amount(self):
        m = event("donofa", provider="donofa", toman=50000, note="hi")
        self.assertEqual(self.look(m, name=False), ("Someone donated 50,000 Toman", ""))
        self.assertEqual(self.look(m, amount=False), ("Ali donated", ""))
        self.assertEqual(self.look(m, False, False, True), ("Someone donated", "hi"))
        self.assertEqual(self.look(event("aparat", rubies=30, img="x.png"), amount=False), ("Ali donated", ""))
        self.assertEqual(self.look(event("kick", gift="Hype", amount="500 Kicks"), amount=False), ("Ali sent Hype", ""))
        self.assertEqual(self.look(event("youtube", amount="$5.00", note="yo")), ("Ali donated $5.00", ""))

    def test_a_bots_sentence(self):
        for text, shown in (("Ali tipped $5!", "Ali tipped $5!"), ("Ali tipped $5: bad words", "Ali tipped $5"),
                            ("Ali donated $5 – bad words", "Ali donated $5"), ("Ali donated $5 “bad words”", "Ali donated $5")):
            self.assertEqual(self.look(event("kick", text=text)), (shown, ""))
        m = event("kick", text="Ali tipped $5: hello")
        self.assertEqual(self.look(m, text=True), ("Ali tipped $5: hello", ""))
        self.assertEqual(self.look(m, name=False), ("Someone tipped $5", ""))
        self.assertEqual(self.look(m, amount=False), ("Ali donated", ""))
        n = event("kick", name="", text="Thanks Ali for the $5 tip")       # who it is about can't be told
        self.assertEqual(self.look(n, name=False), ("Someone donated", ""))
        self.assertEqual(self.look(event("kick", text="Big thanks to Ali and Ali"), name=False), ("Someone donated", ""))

    def test_several_fake_donations_are_several_cards(self):
        ids = {dn.to_msg(dn.sample(p, 5, "a", "b"), test=True)["id"] for p in dn.PROVIDERS for _ in range(4)}
        self.assertEqual(len(ids), 4 * len(dn.PROVIDERS))
        self.assertEqual(dn.to_msg(dn.parse_donofa(donofa(501)))["id"], "501")

    def test_other_events_are_left_alone(self):
        m = {"event": "redeem", "platform": "kick", "username": "Ali", "ev": {"reward": "Hydrate", "note": "now"}}
        self.assertEqual(self.look(m, False, False, False), ("Ali redeemed “Hydrate”", "now"))


class Line(unittest.TestCase):
    """donation_line.py with its own clock."""
    def setUp(self):
        from donation_line import DonationLine
        self.t, self.log, self.busy = 1000.0, [], False
        self.line = DonationLine(lambda turn: self.log.append((round(self.t - 1000), turn.who)), lambda turn: self.busy,
                                 lambda: self.t)
        self.line.max_block, self.line.rest = 60, 10

    def trig(self, action="block_mouse", duration=10.0, cooldown=0.0, **k):
        case = self

        class B(Binding):
            def cooling(self):
                left = self.cooldown - (case.t - self.last_fire)
                return left if self.cooldown and self.last_fire and left > 0 else 0.0
        return B(word="", key="a", source="donate", action=action, duration=duration, cooldown=cooldown, **k)

    def run_for(self, secs):
        end = self.t + secs
        while self.t < end:
            self.t += 0.1
            self.line.tick()

    def test_blocks_follow_each_other(self):
        b = self.trig()
        for who in "abc":
            self.line.add([b], who)
        self.assertEqual((self.line.now.who, len(self.line.waiting)), ("a", 2))
        self.run_for(40)
        self.assertEqual(self.log, [(0, "a"), (10, "b"), (21, "c")])
        self.assertFalse(self.line.active())

    def test_one_donation_with_several_triggers_is_one_turn(self):
        self.line.add([self.trig(duration=5), self.trig("block_keyboard", 8), self.trig("press", 0)], "a")
        self.line.add([self.trig("press", 0)], "b")
        self.run_for(20)
        self.assertEqual(self.log, [(0, "a"), (8, "b")])

    def test_cooldown_waits_and_lets_others_by(self):
        slow, quick = self.trig("press", cooldown=30), self.trig("press")
        for b, who in ((slow, "a"), (slow, "b"), (quick, "c"), (slow, "d")):
            self.line.add([b], who)
        self.run_for(2)
        self.assertEqual([w for _, w in self.log], ["a", "c"])
        self.assertEqual(self.line.why_waiting()[0], "cooldown")
        self.run_for(90)
        self.assertEqual([w for _, w in self.log], ["a", "c", "b", "d"])
        self.assertEqual([at for at, _ in self.log][2:], [30, 60])

    def test_limit_and_break(self):
        for i in range(8):
            self.line.add([self.trig(duration=20)], str(i))
        self.line.add([self.trig("press")], "key")
        self.run_for(75)
        self.assertEqual([w for _, w in self.log], ["0", "1", "2", "key", "3"])      # 60 s, then a break – a key press may go
        self.assertGreaterEqual(self.log[4][0] - (self.log[2][0] + 20), 10)
        self.run_for(300)
        self.assertEqual(len(self.log), 9)                                           # nobody was lost
        self.log.clear()
        self.line.max_block = 0                                                      # no limit
        for i in range(5):
            self.line.add([self.trig(duration=20)], str(i))
        self.run_for(102)
        self.assertEqual(len(self.log), 5)

    def test_longer_than_the_limit_is_still_done(self):
        self.line.add([self.trig(duration=200)], "long")
        self.line.add([self.trig(duration=5)], "next")
        self.run_for(195)
        self.assertEqual(self.log, [(0, "long")])
        self.run_for(30)
        self.assertEqual([w for _, w in self.log], ["long", "next"])
        self.assertGreaterEqual(self.log[1][0], 210)

    def test_media_until_it_ends(self):
        self.line.add([self.trig("media", 0)], "film")
        self.busy = True
        self.line.add([self.trig("press")], "next")
        self.run_for(50)
        self.assertEqual(len(self.log), 1)
        self.busy = False
        self.run_for(1)
        self.assertEqual(len(self.log), 2)
        self.run_for(1)
        self.line.add([self.trig("media", 0)], "hangs")
        self.busy = True
        self.line.add([self.trig("press")], "after")
        self.run_for(100)
        self.assertNotIn("after", [w for _, w in self.log])
        self.run_for(1000)                                   # a video that never ends doesn't block the line for ever
        self.assertIn("after", [w for _, w in self.log])

    def test_clear_drop_replace(self):
        a, b = self.trig(), self.trig()
        for x in ([a], [a, b], [b], [a]):
            self.line.add(x, "w")
        new = self.trig()
        self.line.replace(a, new)
        self.assertIs(self.line.waiting[-1].triggers[0], new)
        self.assertEqual(self.line.drop([b]), 2)
        self.assertEqual([len(t.triggers) for t in self.line.waiting], [1, 1])
        self.assertEqual(self.line.clear(), 2)
        self.assertIsNotNone(self.line.now)                  # the one that is on goes on
        self.line.add([], "nothing")
        self.assertEqual(self.line.waiting, [])


QT = {}                                          # keeps it alive


def qt_app():
    """Measuring words needs a Qt application (no window is shown)."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class NamesOnMedia(unittest.TestCase):
    """media_names.py: the donor's name, the amount and their text over a gift donation's video."""
    def setUp(self):
        import media_names
        self.qt = QT.setdefault("app", qt_app())
        self.n = media_names
        self.dir = Path(tempfile.mkdtemp(dir=TMP))
        self.video = str(self.dir / "clip.webm")

    def write(self, **over):
        d = {"names_version": 1, "size": [1920, 1080], "beat": {"first": 0.2, "every": 0.4, "decay": 0.1}, "font": "../../x.ttf",
             "styles": {"name": {"fill": [[0, "#ffffff"], [1, "red;}"]], "outline": "#7d0b08", "glow": "rgba(255,30,10,.75)"}},
             "lines": [{"text": "{name}", "x": 960, "y": 640, "size": 190, "start": 1, "end": 5, "enter": {"type": "slam", "from": 3, "secs": .1}},
                       {"text": {"en": "DONATED!", "fa": "حمایت کرد!"}, "x": 960, "y": 775, "size": 78, "start": 2, "end": 5},
                       {"text": "{amount}", "x": 960, "y": 960, "size": 170, "style": "amount", "start": 3, "end": 5}], **over}
        (self.dir / "clip.names.json").write_text(json.dumps(d), encoding="utf-8")

    def words(self, name="Ali", amount="$5"):
        data, wrong = self.n.build(self.video, name, amount)
        self.assertEqual(wrong, "")
        return [x["text"] for x in data["lines"]] if data else None

    def test_amounts(self):
        a = lambda **ev: self.n.amount_of({"ev": ev})
        self.assertEqual(a(toman=50000), "50,000 Toman")
        self.assertEqual(a(toman=5456800, amount="19 USDT"), "19 USDT")
        self.assertEqual(a(rubies=30), "30 rubies")
        self.assertEqual(a(), "")
        self.assertEqual(self.n.example("toman", 200000), ("Ali", "200,000 Toman"))

    def test_names_are_plain_short_text(self):
        c = self.n.clean
        self.assertEqual(c("  a\n b\u202e\u0000c "), "a bc")
        self.assertEqual(c("می\u200cخواهم"), "می\u200cخواهم")
        self.assertEqual(len(c("x" * 5000)), self.n.MAX_NAME)
        self.assertLess(len(c("Z" + "\u0301" * 200)), 5)

    def test_without_a_file(self):
        self.assertEqual(self.words(), ["Ali", "$5"])
        self.assertEqual(self.words(amount=""), ["Ali"])

    def test_with_a_file(self):
        self.write()
        self.assertEqual(self.words(), ["Ali", "DONATED!", "$5"])
        self.assertEqual(self.words(amount=""), ["Ali", "DONATED!"])
        self.assertEqual(self.words(name="{amount}"), ["{amount}", "DONATED!", "$5"])
        data = self.n.build(self.video, "Ali", "$5")[0]
        self.assertNotIn("font", data)
        self.assertEqual(data["styles"]["name"]["fill"][1][1], "#ffffff")      # not a colour: replaced

    def test_bad_files_fall_back(self):
        for over in ({"names_version": 2}, {"size": "big"}, {"lines": []}, {"lines": [{"text": 5}]},
                     {"lines": [{"text": "x", "x": float("nan"), "y": 1, "size": 9}]}, {"lines": "no"}):
            self.write(**over)
            data, wrong = self.n.build(self.video, "Ali", "$5")
            self.assertTrue(wrong, over)
            self.assertTrue(data["auto"])
        (self.dir / "clip.names.json").write_text("[" * 50000, encoding="utf-8")
        self.assertTrue(self.n.build(self.video, "Ali", "")[1])
        self.write(junk="x" * 200000)
        self.assertIn("too big", self.n.build(self.video, "Ali", "")[1])

    def test_limits(self):
        line = {"text": "{name}", "x": 1e99, "y": 0, "size": 1e99, "start": -5, "pulse": 99}
        self.write(lines=[line] * 500)
        data = self.n.load(self.video)
        self.assertEqual(len(data["lines"]), self.n.MAX_LINES)
        self.assertEqual((data["lines"][0]["size"], data["lines"][0]["pulse"], data["lines"][0]["start"]), (1080, 0.5, 0))

    def test_every_donation_keeps_its_own(self):
        from donation_line import DonationLine
        t, seen = [0.0], []
        line = DonationLine(lambda turn: seen.append((turn.who, turn.amount)), clock=lambda: t[0])
        b = Binding(word="", key="", source="donate", action="media", duration=5)
        for who, amount in (("Ali", "1"), ("Sara", "2"), ("Reza", "3")):
            line.add([b], who, False, amount)
        for _ in range(40):
            t[0] += 0.5
            line.tick()
        self.assertEqual(seen, [("Ali", "1"), ("Sara", "2"), ("Reza", "3")])

    def test_the_donors_text(self):
        long = "one two three four five six seven eight nine ten eleven twelve " * 9
        for text, rows in (("Hi!", 1), (long, 3), ("x" * 900, 3)):
            r = self.n.rows_of(self.n.clean(text, self.n.MAX_MESSAGE))
            self.assertLessEqual(len(r), rows)
            self.assertLessEqual(max(map(len, r)), self.n.ROW * 1.5)
        d = self.n.build(self.video, "", "", "<b>Hi</b>\n{name}")[0]
        self.assertEqual([x["text"] for x in d["lines"]], ["<b>Hi</b> {name}"])
        self.assertIsNone(self.n.build(self.video, "", "", "  ")[0])
        self.write()                                                  # no {message} in the file: it gets a place
        lines = self.n.build(self.video, "Ali", "", "Hi {amount}")[0]["lines"]
        self.assertEqual([x["text"] for x in lines], ["Ali", "DONATED!", "Hi {amount}"])
        self.write(lines=[{"text": "{message}", "x": 900, "y": 500, "size": 90, "max_width": 800, "start": 2, "end": 4}])
        lines = self.n.build(self.video, "Ali", "$5", long)[0]["lines"]
        self.assertEqual(len(lines), 3)
        self.assertEqual(len({x["size"] for x in lines}), 1)
        self.assertAlmostEqual(lines[1]["y"], 500)
        self.assertIsNone(self.n.build(self.video, "Ali", "$5", "")[0])

    def ink(self, path, rule=None):
        """Which pixels the letters cover (0-255 each)."""
        from PyQt6.QtCore import Qt
        from PyQt6.QtGui import QColor, QImage, QPainter
        if rule is not None:
            path.setFillRule(rule)
        img = QImage(900, 260, QImage.Format.Format_Grayscale8)
        img.fill(Qt.GlobalColor.black)
        p = QPainter(img)
        p.translate(450, 170)
        p.fillPath(path, QColor("white"))
        p.end()
        bits = img.constBits()
        bits.setsize(img.sizeInBytes())
        return bytes(bits)

    def test_letters_have_no_holes(self):
        from PyQt6.QtCore import Qt
        for lettering in ("", *self.n.LETTERINGS):
            for text in ("Miss_Dawn", "500,000 Toman", "سهیل محمدی"):
                path = lambda: self.n.text_path(text, 100, self.n.is_rtl(text), lettering)
                full = self.ink(path(), Qt.FillRule.WindingFill)
                self.assertEqual(self.ink(path()), full, (lettering, text))
                if not lettering:                                     # its letters are made of parts that overlap
                    self.assertLess(sum(self.ink(path(), Qt.FillRule.OddEvenFill)), sum(full), text)

    def calligraphy(self, **line):
        self.write(styles={"name": {"lettering": "calligraphy"}},
                   lines=[{"text": "{name}", "x": 900, "y": 500, "size": 100, "max_width": 800, **line}])

    def test_lettering_is_one_of_ours(self):
        for v in ("Arial", "../../x.ttf", "calligraphy.ttf", "Calligraphy", "", None, 5, True, ["calligraphy"], {"calligraphy": 1}):
            self.write(styles={"name": {"lettering": v}})
            data, wrong = self.n.build(self.video, "Ali", "$5")
            self.assertEqual((wrong, data["styles"]["name"].get("lettering")), ("", None), v)
            self.assertEqual({x["fit"] for x in data["lines"]}, {1.0})
        self.calligraphy()
        data = self.n.load(self.video)
        self.assertEqual(data["styles"]["name"]["lettering"], "calligraphy")
        self.assertNotIn("lettering", data["styles"]["amount"])
        self.assertEqual(self.n.check(self.n.raw_of(data)), data)      # kept in the settings and in saved files

    def test_letterings_are_in_the_box(self):
        from PyQt6.QtGui import QRawFont
        for k in self.n.LETTERINGS:
            self.assertTrue(self.n.font_file(k).is_file())
            self.assertNotEqual(self.n.family(k), self.n.family())
            raw = QRawFont(str(self.n.font_file(k)), 20)
            for ch in "ABCxyz019$_-.,!آبپتجچحخدذرزژسشصضطظعغفقکگلمنوهیئأ۰۱۲۳۴۵۶۷۸۹٬،؟\u200c ":
                self.assertTrue(raw.supportsCharacter(ord(ch)), (k, ch))
        with unittest.mock.patch.dict(self.n._families, {"calligraphy": self.n.family()}):       # its file is gone: bold
            self.assertEqual(self.n.text_path("Ali", 50, False, "calligraphy"), self.n.text_path("Ali", 50, False))

    def test_calligraphy_stays_in_its_place(self):
        self.calligraphy()
        face = self.n.LETTERINGS["calligraphy"]
        for name in ("Miss_Dawn", "سهیل", "گچ‌کار پژمان", "Ali علی 123", "۵۰۰٬۰۰۰", "محمدرضا حسینی‌نژاد تهرانی پور", "W" * 32, "گ" * 32, "i"):
            data = self.n.build(self.video, name)[0]
            L = data["lines"][0]
            img, dx, dy, half = self.n._draw_line(L, data["styles"]["name"])
            self.assertFalse(img.isNull())
            self.assertLessEqual(half * 2, 801, name)
            b, f = self.n.text_path(L["text"], 100, L["rtl"], "calligraphy").boundingRect(), L["fit"]
            self.assertLessEqual((-b.top() - 33) * f + 33, face["up"] * 100 + 0.5, name)
            self.assertLessEqual((b.bottom() + 33) * f - 33, face["down"] * 100 + 0.5, name)
        self.assertEqual(self.n.build(self.video, "Ali")[0]["lines"][0]["fit"], 1)
        self.assertLess(self.n.build(self.video, "گچ‌کار")[0]["lines"][0]["fit"], 1)

    def test_calligraphy_rows_dont_touch(self):
        self.calligraphy(text="{message}")
        lines = self.n.build(self.video, "", "", "گل من گچ‌کار همیشه همین‌قدر باحال بمون " * 3)[0]["lines"]
        self.assertEqual(len(lines), 3)
        self.assertEqual(len({(x["size"], x["fit"]) for x in lines}), 1)
        self.assertAlmostEqual(lines[1]["y"], 500)
        box = [self.n.text_path(x["text"], x["size"] * x["fit"], True, "calligraphy").boundingRect() for x in lines]
        for i in (0, 1):
            self.assertLessEqual(lines[i]["y"] + box[i].bottom(), lines[i + 1]["y"] + box[i + 1].top() + 0.5)

    def sausages(self, name, style=None, **line):
        self.write(styles={"name": {"lettering": "sausage", **(style or {})}},
                   lines=[{"text": "{name}", "x": 900, "y": 500, "size": 100, "max_width": 800, **line}])
        data = self.n.build(self.video, name)[0]
        return data["lines"][0], data["styles"]["name"]

    def test_sausages(self):
        import sausage
        from PyQt6.QtGui import QRawFont
        raw, table = QRawFont(str(self.n.font_file("sausage")), 20), sausage._strokes(self.n.font_file("sausage").parent)
        for ch in "ABCXYZabcxyz0123456789$_-.,!?آبپتثجچحخدذرزژسشصضطظعغفقکگلمنوهیئأ۰۱۲۳۴۵۶۷۸۹٬،؟":        # the two files belong together
            self.assertIn(str(raw.glyphIndexesForString(ch)[0]), table, ch)
        self.assertLessEqual({len(s[0]) for g in table.values() for s in g}, {1, 2})
        pieces = lambda text: self.sausages(text)[0]["sausage"]["p"]
        count = lambda text: [sum(len(x["b"]) for q in pieces(text) for x in q["layers"]), sum(len(q["d"]) for q in pieces(text))]
        self.assertEqual([len(pieces(t)) for t in ("Ali", "علی", "سهراب", "e\u0301e", "بَب")], [3, 1, 3, 2, 1])      # joined letters and accents: one piece
        self.assertGreater(pieces("سهراب")[0]["box"][0], pieces("سهراب")[-1]["box"][0])       # in reading order
        self.assertLess(pieces("Ali")[0]["box"][0], pieces("Ali")[-1]["box"][0])
        self.assertEqual(count("l"), [1, 0])
        self.assertEqual(count("i"), [1, 1])
        self.assertEqual(count("پ")[1], 3)
        self.assertLess(count("ببب")[0], count("ب ب ب")[0] + 3)       # joined letters share their sausages
        for name in ("Ali", "علی", "محمدرضا پهلوان", "xX_DragonSlayer_Xx", "50,000 Toman", "۵۰٬۰۰۰ تومان", "W" * 32, "گ" * 32, "i", ".", "王 😀", "\u200c"):
            L, st = self.sausages(name)
            w = L["sausage"]
            self.assertEqual(json.loads(json.dumps(w)), w)             # as it goes to the OBS page
            img, dx, dy, half = self.n._draw_line(L, st)
            self.assertFalse(img.isNull(), name)
            self.assertLessEqual(half * 2, 801, name)
        a, b = (self.n._draw_line(L, {**st, "outline2": c})[0] for L, st in [self.sausages("Ali")] for c in ("#ffffff", "#000000"))
        self.assertNotEqual(a, b)                                      # the edges keep the style's colours

    def test_sausages_are_soft(self):
        import sausage
        from PyQt6.QtCore import QRectF, Qt
        from PyQt6.QtGui import QImage, QPainter
        self.assertEqual(sausage.move(3, 0), (0, 0, 0, 0, 0))          # still while it flies in
        for i in range(sausage.MOST):
            for u in range(1, 600):
                bend, flat, hop, turn, _wave = sausage.move(i, u / 50)
                self.assertTrue(abs(bend) < 0.9 and abs(flat) < 0.36 and 0 <= hop < 0.03 and abs(turn) < 5.2, (i, u))
        full = QRectF(0, 0, 1920, 1080)

        def shot(name, t, **style):
            self.sausages(name, style, start=1, enter={"type": "slam", "from": 2, "secs": 0.1})
            painter = self.n.NamePainter(self.n.build(self.video, name)[0])
            while painter.prepare(full, full):
                painter._made = 0
            img = QImage(1920, 1080, QImage.Format.Format_ARGB32_Premultiplied)
            img.fill(Qt.GlobalColor.transparent)
            p = QPainter(img)
            painter.paint(p, full, full, t)
            p.end()
            return img
        for name in ("Ali", "سهراب", "é"):
            self.assertNotEqual(shot(name, 1.2, move="jelly"), shot(name, 1.3, move="jelly"), name)
            self.assertNotEqual(shot(name, 5.0, move="jelly"), shot(name, 5.3, move="jelly"), name)
            self.assertEqual(shot(name, 5.0, move="jelly"), shot(name, 5.0, move="jelly"), name)      # only the video's time counts
            self.assertEqual(shot(name, 5.0), shot(name, 5.3), name)   # nobody asked for it: it stands still
        self.assertEqual(shot("W" * 32, 5.0, move="jelly"), shot("W" * 32, 5.3, move="jelly"))        # too many to bend

    def test_moving_is_a_choice(self):
        for style, want in (({"lettering": "sausage", "move": "jelly"}, "jelly"), ({"lettering": "sausage"}, None), ({"lettering": "sausage", "move": True}, None),
                            ({"lettering": "sausage", "move": "../x"}, None), ({"lettering": "calligraphy", "move": "jelly"}, None), ({"move": "jelly"}, None)):
            self.write(styles={"name": style})
            data = self.n.load(self.video)
            self.assertEqual(data["styles"]["name"].get("move"), want, style)
            self.assertEqual(self.n.check(self.n.raw_of(data)), data)

    def test_sausages_come_from_retchat_only(self):
        L, st = self.sausages("Ali", sausage={"box": [0, 0, 9e9, 9e9], "p": []})
        self.assertLess(L["sausage"]["box"][2], 1500)
        self.assertNotIn("sausage", self.n.load(self.video)["lines"][0])
        self.write()
        self.assertNotIn("sausage", self.n.build(self.video, "Ali")[0]["lines"][0])
        import sausage
        with unittest.mock.patch.object(sausage, "_table", {}):       # its strokes are gone: the font's own round letters
            L, st = self.sausages("Ali")
            self.assertIsNone(L["sausage"])
            self.assertFalse(self.n._draw_line(L, st)[0].isNull())

    def test_letterings_on_the_obs_page(self):
        from types import SimpleNamespace

        import obs_names
        import obs_server
        self.assertEqual(set(obs_names.FACES), {"", *self.n.LETTERINGS})
        self.assertNotIn("__FACES__", obs_names.NAMES_JS)
        self.assertNotIn("__SAUSAGE__", obs_names.NAMES_JS)
        get = lambda **m: asyncio.run(obs_server.ObsServer._names_font(None, SimpleNamespace(match_info=m)))
        self.assertEqual(get().body, self.n.font_file().read_bytes())
        for k, (_name, url, _edge) in obs_names.FACES.items():
            self.assertIn(url, obs_names.NAMES_JS)
            if k:
                self.assertEqual(get(lettering=k).body, self.n.font_file(k).read_bytes())
        for bad in ("../names", "nope"):
            with self.assertRaises(web.HTTPNotFound):
                get(lettering=bad)


class Gifts(unittest.TestCase):
    """gifts.py: one amount → its own video."""
    def setUp(self):
        import gifts
        self.qt = QT.setdefault("app", qt_app())
        self.g = gifts
        self.don = lambda n, kind="toman", **k: {"event": "donate", "platform": "donofa", "ev": {"provider": "donofa", kind: n}, **k}

    def test_a_new_one_is_for_this_amount_or_more(self):
        g = self.g.new_gift(min_amount=50_000, media_path="x.webm")
        self.assertFalse(g.exact_amount)
        saved = self.g.new_gift(min_amount=50_000, exact_amount=True, media_path="x.webm").to_dict()
        self.assertTrue(self.g.load([saved])[0].exact_amount)              # the ones people have stay as they set them

    def test_which_one_plays(self):
        new = lambda n, exact=True, **k: self.g.new_gift(min_amount=n, exact_amount=exact, media_path="x.webm", **k)
        a, b, c, r = new(500_000), new(200_000, False), new(400_000, False), new(30, donate_from="ruby")
        off, empty = new(700_000, enabled=False), self.g.new_gift(min_amount=900_000)
        both = [b, off, a, empty, c, r]
        for n, want in ((500_000, a), (499_999, c), (250_000, b), (199_999, None), (700_000, c), (900_000, c)):
            self.assertIs(self.g.gift_for(both, self.don(n)), want, n)
        self.assertIs(self.g.gift_for(both, self.don(30, "rubies")), r)
        self.assertIsNone(self.g.gift_for(both, self.don(500_000, history=True)))
        self.assertIsNone(self.g.gift_for(both, {"text": "500000", "platform": "kick"}))

    def test_saved(self):
        g = self.g.new_gift(min_amount=12, exact_amount=False, media_path="a b.mp4", show_name=False, show_text=True, enabled=False)
        h = self.g.load(json.loads(json.dumps([g.to_dict()])))[0]
        self.assertEqual(h.to_dict(), g.to_dict())
        self.assertEqual((h.action, h.source, h.duration), ("media", "donate", 0))
        self.assertEqual(self.g.load("no"), [])
        self.assertEqual(len(self.g.load([5, None, {}, {"min_amount": "x"}, {"min_amount": 5}] * 100)[0:]) <= self.g.MAX_GIFTS, True)
        self.assertFalse(self.g.load([{}])[0].show_text)              # never on by itself

    def test_one_file(self):
        import zipfile

        import gift_file as gf
        names = json.dumps({"names_version": 1, "size": [1920, 1080], "lines": [{"text": "{name}", "x": 9, "y": 9, "size": 90}]})
        box = Path(tempfile.mkdtemp(dir=TMP))

        def zipped(**files):
            with zipfile.ZipFile(box / "My donate!.retgift", "w") as z:
                for n, data in files.items():
                    z.writestr(n, data)
            return str(box / "My donate!.retgift")
        self.assertTrue(gf.folder().is_relative_to(TMP))
        good = zipped(**{"../../evil/clip.webm": b"film", "C:/x/a.names.json": names, "readme.txt": "hi"})
        v = Path(gf.unpack(good))
        self.assertEqual((v.name, v.read_bytes(), v.parent.parent), ("My-donate.webm", b"film", gf.folder()))
        self.assertEqual(sorted(p.name for p in v.parent.iterdir()), ["My-donate.names.json", "My-donate.webm"])
        import media_names
        self.assertTrue(media_names.load(str(v)))
        self.assertEqual(gf.unpack(good), str(v))
        gf.pack(str(v), str(box / "again.retgift"))
        again = gf.unpack(str(box / "again.retgift"))
        self.assertEqual(Path(again).read_bytes(), b"film")
        for bad in ({"a.webm": b"x"}, {"a.names.json": names}, {"a.webm": b"x", "b.mp4": b"y", "names.json": names},
                    {"a.webm": b"x", "names.json": "{}"}, {"a.webm": b"x", "names.json": "nonsense"}, {"a.exe": b"x", "names.json": names},
                    {"a.webm": b"x", "names.json": names, **{f"{i}.txt": "" for i in range(30)}}):
            with self.assertRaises(gf.BadGift):
                gf.unpack(zipped(**bad))
        (box / "no.zip").write_bytes(b"not a zip")
        for p in (box / "no.zip", box / "missing.zip"):
            with self.assertRaises(gf.BadGift):
                gf.unpack(str(p))
        gf.forget(str(v), [str(v)])                                    # another gift still plays it
        self.assertTrue(v.is_file())
        gf.forget(str(v), [again])
        self.assertFalse(v.parent.exists())
        import alpha_video
        own = box / "own" / "clip.webm"
        own.parent.mkdir()
        own.write_bytes(b"\x1a\x45\xdf\xa3 \x53\xc0\x81\x01")
        gf.forget(str(own), [])                                        # the streamer's own files are never touched
        self.assertTrue(own.is_file())
        self.assertTrue(alpha_video.see_through(str(own)))
        self.assertFalse(alpha_video.see_through(again))

    def test_see_through_half(self):
        import alpha_video as av
        el = av._el
        solid, later, key = b"\x86rest", b"\x86more", b"\x82first"          # VP9: 0x82 = a key frame, 0x86 = not

        def pic(ms, extra, track=1):
            add = el(0x75A1, el(0xA6, el(0xEE, b"\1") + el(0xA5, extra))) if extra else b""
            return el(0xA0, el(0xA1, bytes([0x80 | track]) + ms.to_bytes(2, "big") + b"\0colour") + add)

        def film(codec=b"V_VP9", live=False):
            video = el(0xAE, el(0xD7, b"\1") + el(0x83, b"\1") + el(0x86, codec) + el(0xE0, el(0xB0, b"\x05\0") + el(0xBA, b"\x02\xd0")
                                                                                       + b"\x53\xc0\x81\x01"))
            sound = el(0xAE, el(0xD7, b"\2") + el(0x83, b"\2") + el(0x86, b"A_OPUS"))
            clusters = [el(0xE7, b"\0") + pic(0, key) + pic(5, b"noise", track=2) + pic(16, solid) + pic(33, b""),
                        el(0xE7, b"\x03\xe8") + pic(0, later)]
            unknown = b"\x01" + b"\xff" * 7
            body = el(av.INFO, el(0x2AD7B1, b"\x0f\x42\x40")) + el(av.TRACKS, sound + video) + b"".join(
                av.CLUSTER.to_bytes(4, "big") + unknown + c if live else el(av.CLUSTER, c) for c in clusters)
            return el(0x1A45DFA3, el(0x4282, b"webm")) + (av.SEGMENT.to_bytes(4, "big") + unknown + body if live else el(av.SEGMENT, body))

        box = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(box, ignore_errors=True))
        src, dst = box / "a.webm", box / "b.webm"
        for live in (False, True):
            src.write_bytes(film(live=live))
            self.assertTrue(av.see_through(str(src)))
            self.assertEqual(av.copy_alpha(str(src), str(dst)), 3)
            out = dst.read_bytes()
            parts = list(av._walk(out, 0, len(out), (av.SEGMENT, av.CLUSTER)))
            self.assertEqual([out[p:e] for i, p, e in parts if i == 0xA3],
                             [b"\x81\0\0\x80" + key, b"\x81\0\x10\0" + solid, b"\x81\0\0\0" + later])
            self.assertEqual([int.from_bytes(out[p:e], "big") for i, p, e in parts if i == 0xE7], [0, 1000])
            self.assertFalse(av.see_through(str(dst)))
        good = film()
        for bad in (b"", b"\0" * 50, good[:60], good[:-9][:120], film(codec=b"V_AV1"), film().replace(b"\x75\xa1", b"\x75\xa2"), b"nonsense" * 40):
            src.write_bytes(bad)
            with self.assertRaises(ValueError):
                av.copy_alpha(str(src), str(dst))
        with unittest.mock.patch.dict(os.environ, {"LOCALAPPDATA": str(box)}):
            src.write_bytes(good)
            a = av.alpha_file(str(src))
            self.assertEqual(a, av.alpha_file(str(src)))                   # made once
            src.write_bytes(film(live=True))
            self.assertNotEqual(a, av.alpha_file(str(src)))                # another video under the same name
            for i in range(20):
                (av.folder() / f"old{i}.webm").write_bytes(b"x")
            src.write_bytes(good + b"\xec\x81\0")
            now = av.alpha_file(str(src))
            self.assertTrue(os.path.isfile(now))
            self.assertLessEqual(len(list(av.folder().iterdir())), av.KEEP)
            src.write_bytes(b"broken")
            with self.assertRaises(ValueError):
                av.alpha_file(str(src))
            self.assertFalse(list(av.folder().glob("*.tmp")))

    def test_order_and_pictures(self):
        import gifts
        from PyQt6.QtGui import QColor, QImage
        from PyQt6.QtWidgets import QApplication
        import media_thumb as mt
        g = [gifts.new_gift(donate_from=k, min_amount=n, media_path=p) for k, n, p in
             (("toman", 50, "C:/b.gif"), ("bits", 900, "C:/a.gif"), ("toman", 500, "C:/D.gif"), ("toman", 5, "C:/c.gif"))]
        seen = {k: [x.min_amount for x in gifts.ordered(g, k)] for k in gifts.ORDERS}
        self.assertEqual(seen["old"], [50, 900, 500, 5])
        self.assertEqual(seen["new"], [5, 500, 900, 50])
        self.assertEqual(seen["file"], [900, 50, 5, 500])
        kinds = [[x.donate_from for x in gifts.ordered(g, k)] for k in ("high", "low")]
        self.assertEqual(kinds[0], kinds[1])                           # toman and bits never mixed
        self.assertEqual([n for n in seen["high"] if n != 900], [500, 50, 5])
        self.assertEqual([n for n in seen["low"] if n != 900], [5, 50, 500])
        self.assertEqual([x.min_amount for x in g], [50, 900, 500, 5])  # the list itself stays as it was

        app = QApplication.instance() or QApplication([])
        box = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(box, ignore_errors=True))
        pic, bad = str(box / "p.png"), str(box / "bad.png")
        img = QImage(640, 360, QImage.Format.Format_ARGB32)
        img.fill(QColor(255, 0, 0, 128))
        img.save(pic)
        Path(bad).write_bytes(b"no picture")

        def wait(t, *paths):
            got = []
            t.ready.connect(got.append)
            for p in paths:
                self.assertIsNone(t.get(p))
            end = time.time() + 5
            while len(got) < len(paths) and time.time() < end:
                app.processEvents()
            return got
        with unittest.mock.patch.dict(os.environ, {"LOCALAPPDATA": str(box)}):
            t = mt.Thumbs()
            self.assertEqual(wait(t, pic, bad), [pic, bad])
            self.assertEqual((t.get(pic).width(), t.get(pic).height()), (288, 162))
            self.assertTrue(t.get(pic).hasAlphaChannel())
            self.assertIsNone(t.get(bad))
            self.assertIsNone(t.get(str(box / "missing.mp4")))
            self.assertFalse(t._queue)                                 # neither of them is tried again and again
            self.assertIsNotNone(mt.Thumbs().get(pic))                 # kept on the disk
            img.fill(QColor("blue"))
            img.save(pic)
            os.utime(pic, (1, 1))
            self.assertEqual(wait(t, pic), [pic])                      # a changed file gets a new one

    def test_groups(self):
        import gifts as G
        mk = lambda kind, n, **k: G.new_gift(donate_from=kind, min_amount=n, media_path="C:/x.gif", **k)
        a, b, c, d = mk("toman", 5), mk("bits", 6), mk("toman", 7, group="Event"), mk("bits", 8, enabled=False)
        every, gr = [a, b, c, d], G.Groups([{"name": "Event"}, {"name": "Empty", "active": False}, {"name": "@bits", "collapsed": True},
                                            {"name": "@nonsense"}, {"name": 5}, "x", {"name": " @x "}])
        on = lambda: [g.min_amount for g in every if gr.works(g)]
        self.assertEqual(gr.keys(every), ["Event", "Empty", "@toman", "@bits"])
        self.assertEqual(gr.own(), ["Event", "Empty"])
        self.assertEqual(on(), [5, 6, 7])
        gr.get("@toman")["active"] = False                             # one platform off; the streamer's group isn't in it
        self.assertEqual(on(), [6, 7])
        again = G.Groups(gr.to_list())
        self.assertEqual(again.info, gr.info)
        self.assertEqual([x.group for x in G.load([x.to_dict() for x in every])], ["", "", "Event", ""])
        self.assertEqual(G.Gift.from_dict({"donate_from": "bits", "group": " @bits "}).group, "bits")
        old = {k: v for k, v in a.to_dict().items() if k != "group"}   # saved by 5.5
        self.assertEqual(gr.key(G.Gift.from_dict(old)), "@toman")

        gr.get("@bits")["active"] = False                              # turning one on in a group that is off
        b.enabled = True
        gr.turn([d], True, every)
        self.assertEqual(on(), [7, 8])                                 # it plays – and b, silent before, stays silent
        gr.turn(every, False, every)
        self.assertEqual(on(), [])
        gr.turn(every, True, every)
        self.assertEqual(on(), [5, 6, 7, 8])

        gr.rename("Event", "Friday", every)
        self.assertEqual((c.group, gr.own()), ("Friday", ["Friday", "Empty"]))
        gr.get("Friday")["active"] = False
        gr.remove("Friday", every)                                     # its gift stays, and doesn't begin to play
        self.assertEqual((c.group, gr.own(), on()), ("", ["Empty"], [5, 6, 8]))

        don = {"event": "donate", "platform": "donofa", "ev": {"toman": 5}}
        self.assertIs(G.gift_for([g for g in every if gr.works(g)], don), a)
        gr.get("@toman")["active"] = False
        self.assertIsNone(G.gift_for([g for g in every if gr.works(g)], don))

    def test_own_design(self):
        import donate_maker as dm
        import media_names
        d = dm.new_design((1280, 720), {"name": True, "amount": True, "message": False})
        self.assertEqual([dm.kind_of(x) for x in d["lines"]], ["name", "amount"])
        d["lines"].append(dm.new_line("words", (1280, 720), 2, 4, "words"))
        for look in dm.LOOKS:
            dm.use_look(d, look)
            self.assertEqual(dm.letters_of(d["styles"]["name"]), dm.LOOKS[look][0][0])
            self.assertEqual(dm.letters_of(d["styles"]["amount"]), dm.LOOKS[look][1][0])
        self.assertEqual({k for k, _name in dm.LETTERINGS}, {"", *media_names.LETTERINGS})
        d["styles"]["name"]["lettering"] = "calligraphy"
        dm.use_look(d, "Ice")                                         # other colours: the lettering stays
        self.assertEqual([d["styles"][k].get("lettering") for k in ("name", "amount")], ["calligraphy", None])
        d["styles"]["name"].update(lettering="sausage", move="jelly")
        dm.use_look(d, "Ice")
        self.assertEqual([d["styles"]["name"].get(k) for k in ("lettering", "move")], ["sausage", "jelly"])
        self.assertEqual(dm.tidy(d)["styles"]["name"], d["styles"]["name"])
        g = self.g.new_gift(media_path="x.webm", words=self.g.design(d))
        again = self.g.load(json.loads(json.dumps([g.to_dict()])))[0]
        self.assertEqual(again.words, g.words)
        self.assertEqual(dm.tidy(g.words), dm.tidy(dm.tidy(g.words)))
        from gift_panel import names_for
        built = names_for(again, "Ali", "$5", "Hi")[0]
        self.assertFalse(built["auto"])
        self.assertEqual([x["text"] for x in built["lines"]], ["Ali", "$5", "Thank you!"])
        self.assertEqual([x["n"] for x in built["lines"]], [0, 1, 2])
        for bad in ("no", {"lines": 5}, {**g.words, "size": None}, []):
            self.assertIsNone(self.g.load([{**g.to_dict(), "words": bad}])[0].words)
        L = {**built["lines"][0], "enter": "fade", "start": 1.0, "secs": 0.5, "fade_out": 0, "end": 9}
        self.assertEqual([media_names.alpha_at(L, t) for t in (1.0, 1.25, 2.0)], [0.0, 0.5, 1.0])

    def test_shared_colours_are_split(self):
        import donate_maker as dm
        raw = {"names_version": 1, "size": [1920, 1080], "styles": {"name": {"outline": "#112233"}},
               "lines": [{"text": t, "x": 9, "y": 9, "size": 90, "style": "name"} for t in ("{name}", "HEY", "{amount}", "{name}")]}
        d = dm.tidy(raw)
        self.assertEqual([x["style"] for x in d["lines"]], ["name", "words", "amount", "name"])
        self.assertEqual({d["styles"][x["style"]]["outline"] for x in d["lines"]}, {"#112233"})

    def test_only_what_it_shows(self):
        from gift_panel import names_for
        words = lambda **k: [x["text"] for x in (names_for(self.g.new_gift(media_path="x.webm", **k), "Ali", "$5", "Hi")[0] or {"lines": []})["lines"]]
        self.assertEqual(words(), ["Ali", "$5"])
        self.assertEqual(words(show_name=False, show_text=True), ["$5", "Hi"])
        self.assertEqual(words(show_name=False, show_amount=False), [])


class Book(unittest.TestCase):
    """The list of all donations (donation_book.py)."""

    def msg(self, name="Ali", toman=5000, note="hi", **k):
        return {**dn.to_msg(dn.Donation("donofa", name, toman, "", note, "", None)), **k}

    def test_everything_is_kept(self):
        import donation_book as B
        f = Path(TMP) / "list.db"
        b = B.DonationBook(f)
        one, two = b.add(self.msg(ts=100.0)), b.add(self.msg("Sara", 7000, "سلام", ts=200.0), B.NO_VIDEO)
        same = self.msg("Again", id="x1")
        self.assertTrue(b.add(same) and not b.add(same))               # the same one twice
        self.assertEqual(b.add({"event": "follow", "username": "x"}), 0)
        self.assertEqual(b.add({"event": "donate", "platform": "kick", "username": "Bot", "ev": {"text": "thanks x"}}), 0)
        self.assertTrue(b.add(self.msg("Fake", test=True)))
        self.assertEqual(b.count(), 4)
        b.set(one, B.PLAYED, "5,000 Toman")
        b.close()
        b = B.DonationBook(f)                                           # a new start: the fake one is gone, the rest is there
        self.assertEqual([e.who for e in b.list()], ["Again", "Sara", "Ali"])
        self.assertEqual([e.who for e in b.list(states=B.MISSED)], ["Again"])                 # Sara's had no video
        self.assertEqual([e.who for e in b.list(find="سلا")], ["Sara"])
        self.assertEqual((b.count(find="SARA"), b.count(find="%")), (1, 0))
        e = b.get(one)
        self.assertEqual((e.state, e.played, e.times), (B.PLAYED, "5,000 Toman", 1))
        m = b.get(two).msg()
        self.assertEqual((m["username"], m["ev"]["toman"], m["ev"]["note"], m["event"]), ("Sara", 7000, "سلام", "donate"))
        b.remove(two)
        self.assertEqual(b.count(), 2)
        b.clear(True)                                                   # only the played one goes
        self.assertEqual([e.who for e in b.list()], ["Again"])
        b.clear()
        self.assertEqual(b.count(), 0)
        b.close()
        b.set(one, B.PLAYED)                                            # after closing: no error
        self.assertEqual((b.list(), b.count(), b.add(self.msg())), ([], 0, 0))

    def test_older_messages_come_once(self):
        import donation_book as B
        b = B.DonationBook(None)
        ruby = {"event": "donate", "platform": "aparat", "username": "Mina", "ev": {"gift": "Ruby", "note": "go"}, "ts": time.time()}
        self.assertTrue(b.add({**ruby, "id": "live", "ev": {"rubies": 30, "note": "go"}}))
        self.assertFalse(b.add({**ruby, "id": "guid", "history": True}, B.LATE))      # the chat's own line of the same one
        self.assertTrue(b.add({**ruby, "id": "other", "username": "Reza", "history": True}, B.LATE))
        self.assertTrue(b.add({**ruby, "id": "live2", "ev": {"rubies": 30, "note": "go"}}))    # a second real one counts

    def test_broken_or_busy_file(self):
        import donation_book as B
        f = Path(TMP) / "broken.db"
        f.write_bytes(b"this is no database at all, really not" * 40)
        b = B.DonationBook(f)
        self.assertTrue(b.safe and b.add(self.msg()))
        self.assertTrue(f.with_suffix(".broken.db").is_file())
        b.close()
        d = Path(TMP) / "folder.db"
        d.mkdir()
        b = B.DonationBook(d)
        self.assertFalse(b.safe)
        self.assertTrue(b.add(self.msg()))

    def test_places_in_the_line(self):
        from donation_line import DonationLine
        now, began = [1000.0], []
        line = DonationLine(lambda t: began.append(t.number), clock=lambda: now[0])
        mk = lambda: Binding(word="", key="", source="donate", action="media", duration=5.0)
        for n in (1, 2, 3):
            line.add([mk()], "x", number=n)
        line.add([mk()], "x", number=1)                                 # the first one again: it waits behind the others
        self.assertEqual(line.places(), {1: 0, 2: 1, 3: 2})
        self.assertEqual(line.cancel(2), 1)
        self.assertEqual(line.places(), {1: 0, 3: 1})
        for _ in range(6):
            now[0] += 6
            line.tick()
        self.assertEqual(began, [1, 3, 1])
        self.assertEqual(line.places(), {})


class SiteEvents(unittest.TestCase):
    """emit_event: a repeat of one donation is dropped, two real ones are not."""
    def con(self, platform):
        from connectors import AparatConnector, KickConnector, Target, TwitchConnector
        got = []
        cls = {"aparat": AparatConnector, "kick": KickConnector, "twitch": TwitchConnector}[platform]
        return cls(Target(platform, "x"), got.append, lambda *a: None), got

    def test_aparat(self):
        c, got = self.con("aparat")
        c.emit_event("donate", "ali", toman=5000)
        c.emit_event("donate", "ali", eid="g", toman=5000)     # the same one, from the chat
        c.emit_event("donate", "ali", eid="g")                 # … without its amount
        self.assertEqual(len(got), 1)
        c.emit_event("donate", "ali", toman=9000)
        self.assertEqual(len(got), 2)
        c.emit_event("donate", "sara", eid="1", rubies=30)
        c.emit_event("donate", "sara", toman=3000, gift="Ruby")    # the chat line of that ruby
        self.assertEqual(len(got), 3)
        c.emit_event("donate", "sara", eid="2", rubies=30)
        self.assertEqual(len(got), 4)

    def test_kick_twitch(self):
        c, got = self.con("kick")
        for i in ("a", "a", "b"):
            c._kick_event("KicksGifted", {"sender": {"username": "ali"}, "gift_transaction_id": i, "gift": {"name": "Hype", "amount": 500}})
        self.assertEqual([m["ev"]["kicks"] for m in got], [500, 500])
        c, got = self.con("twitch")
        for i in ("a", "a", "b"):
            c._on_privmsg(f"@bits=100;id={i};display-name=Ali :ali!ali@x PRIVMSG #x :Cheer100 hi")
        self.assertEqual([m["ev"]["bits"] for m in got], [100, 100])


class Storage(unittest.TestCase):
    def test_keys_are_encrypted_and_survive(self):
        f = Path(TMP) / "store.json"
        s = dn.Store(f)
        s.sites["reymit"].update(on=True, key=KEY)
        self.assertTrue(s.save())
        self.assertNotIn(KEY, f.read_text(encoding="utf-8"))
        self.assertTrue(s.is_new("sibmo", ["k"]))
        s.save()
        t = dn.Store(f)
        self.assertEqual((t.sites["reymit"]["key"], t.sites["reymit"]["on"], t.lost_key), (KEY, True, False))
        self.assertFalse(t.is_new("sibmo", ["k"]))
        d = json.loads(f.read_text(encoding="utf-8"))
        d["sites"]["reymit"]["key"] = "AAAA"               # copied from another PC
        f.write_text(json.dumps(d), encoding="utf-8")
        u = dn.Store(f)
        self.assertEqual((u.sites["reymit"]["key"], u.lost_key), ("", True))
        f.write_text("not json", encoding="utf-8")
        self.assertFalse(dn.Store(f).sites["reymit"]["on"])

    def test_log_is_safe_to_send(self):
        before = set(Path(TMP).rglob("*"))
        log = dn.DonationLog(True)
        log.hide(KEY)
        log.add("donofa", "← donate.created:", donofa(message=f"my number is 09121234567 and {KEY}", name="Alireza"))
        log.add("reymit", "← 200:", {"user": {"token": "abcdef", "mobile": 9121234567, "nick": "x@y.com"},
                                     "list": [{"a": 1}] * 9, "url": f"https://x.ir/{KEY}?t=1"})
        log.add("reymit", f"→ GET https://api.reymit.ir/user/{KEY}/donates/last-donates")
        s = "\n".join(log.lines)
        for secret in (KEY, "9121234567", "ali@example.com", "203.0.113.10", "abcdef", "x@y.com", "Alireza"):
            self.assertNotIn(secret, s)
        for useful in ("500000", "Al… (7 letters)", "2026-08-30T10:20:00", "… 6 more", "(KEY)", '"status": "pending"', "0.3447657661384855"):
            self.assertIn(useful, s)
        log.full("donofa", "← x", "{}")
        self.assertEqual(set(Path(TMP).rglob("*")), before)                   # never written to a file
        off = dn.DonationLog(False)
        off.full("donofa", "x", "y")
        off.add("donofa", "x")
        self.assertFalse(off.lines or off.full_text())


class FullLog(unittest.TestCase):
    def test_has_everything_but_secrets(self):
        log = dn.DonationLog(True)
        log.hide(KEY)
        rows = [{"nickname": f"حامی {i}", "weird_field": {"deep": [i, None, "x" * 500]}, "mobile": "09121234567",
                 "user_email": "a@b.com", "txt": "call 09121234567"} for i in range(50)]
        body = json.dumps({"ok": 1, "token": "abcdef", "rows": rows}, ensure_ascii=False).encode("utf-8")
        for _ in range(6):
            log.full("reymit", f"← GET https://api.reymit.ir/user/{KEY}/x → HTTP 200", body,
                     {"Content-Type": "application/json", "Set-Cookie": "sid=12345"}, always=False)
        log.full("reymit", "← html", f"<html>{KEY} Not found</html>")
        s = log.full_text()
        for secret in (KEY, "9121234567", "a@b.com", "abcdef", "12345;", "sid="):
            self.assertNotIn(secret, s)
        for i in range(50):
            self.assertEqual(s.count(f'"حامی {i}"'), 1)          # every row, and the repeats only once
        self.assertEqual(s.count("x" * 500), 50)
        for useful in ("Content-Type: application/json", "(hidden private: text, 11 characters)", "<html>(KEY) Not found"):
            self.assertIn(useful, s)
        log.clear()
        self.assertEqual(log.full_text(), "")


class FakeSites:
    """One local server that answers like the three sites."""
    def __init__(self):
        self.rows, self.code, self.hits, self.ws, self.push_on, self.raw = [], 200, [], set(), True, None

    async def start(self):
        app = web.Application()
        app.router.add_get("/ws", self._ws)
        app.router.add_get("/{p:.*}", self._list)
        self.runner = web.AppRunner(app, shutdown_timeout=0.1)
        await self.runner.setup()
        site = web.TCPSite(self.runner, "127.0.0.1", 0)
        await site.start()
        self.port = site._server.sockets[0].getsockname()[1]
        self.url = f"http://127.0.0.1:{self.port}"

    async def _list(self, r):
        self.hits.append((r.path_qs, dict(r.headers)))
        if self.raw is not None:
            return web.Response(status=self.code, text=self.raw, content_type="text/html")
        return web.json_response({"status": self.code == 200, "data": self.rows} if self.code == 200 else
                                 {"error": "Invalid API key"}, status=self.code)

    async def _ws(self, r):
        if not self.push_on:
            return web.Response(status=503)
        ws = web.WebSocketResponse()
        await ws.prepare(r)
        await ws.send_str(json.dumps({"event": "pusher:connection_established", "data": '{"socket_id":"1.1"}'}))
        async for m in ws:
            d = json.loads(m.data)
            if d["event"] == "pusher:subscribe":
                self.channel = d["data"]["channel"]
                await ws.send_str(json.dumps({"event": "pusher_internal:subscription_succeeded", "data": "{}",
                                              "channel": self.channel}))
                self.ws.add(ws)
        self.ws.discard(ws)
        return ws

    async def push(self, d):
        for ws in self.ws:
            await ws.send_str(json.dumps({"event": "donate.created", "channel": self.channel, "data": json.dumps(d)}))

    async def drop(self):
        for ws in list(self.ws):
            await ws.close()


async def until(cond, secs=6.0):
    end = time.time() + secs
    while not cond():
        if time.time() > end:
            raise AssertionError("timed out waiting")
        await asyncio.sleep(0.02)


class Clients(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.a, self.b = FakeSites(), FakeSites()
        await self.a.start()
        await self.b.start()
        self.old = (dn.HOSTS, dn.DONOFA_WS, dn.POLL, dn.POLL_WHEN_LIVE, dn.SIBMO_PORT)
        dn.HOSTS = {"donofa": [self.a.url, self.b.url], "reymit": [self.a.url], "sibmo": [self.a.url]}
        dn.DONOFA_WS = f"ws://127.0.0.1:{self.a.port}/ws"
        dn.POLL, dn.POLL_WHEN_LIVE = {p: 0.1 for p in dn.PROVIDERS}, 0.4
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            dn.SIBMO_PORT = s.getsockname()[1]
        self.got, self.states, self.lasts = [], [], []
        self.tasks = []
        self.file = Path(TMP) / f"{self.id()}.json"
        self.log = dn.DonationLog(True)

    async def asyncTearDown(self):
        for t in self.tasks:
            t.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)
        await self.a.runner.cleanup()
        await self.b.runner.cleanup()
        dn.HOSTS, dn.DONOFA_WS, dn.POLL, dn.POLL_WHEN_LIVE, dn.SIBMO_PORT = self.old
        self.assertNotIn(KEY, "\n".join(self.log.lines) + repr(self.states) + self.log.full_text())

    def go(self, p, **cfg):
        self.log.hide(KEY)
        c = dn.SiteClient(p, {"on": True, "key": KEY, "mode": "key", **cfg}, dn.Store(self.file),
                          self.got.append, lambda p_, s, t, a: (self.lasts if s == "last" else self.states).append(
                (s, t.format(**a)) if s != "last" else a), self.log)
        t = asyncio.create_task(c.run())
        self.tasks.append(t)
        return c, t

    def names(self):
        return [m["username"] for m in self.got if not m.get("late")]      # late: only for the list

    async def test_donofa_instant_and_list_count_once(self):
        self.a.rows = [donofa(1, name="old")]
        c, _ = self.go("donofa")
        await until(lambda: c._based and c._ws_up)
        self.assertEqual(self.a.hits[0][1]["Authorization"], f"Api {KEY}")
        await self.a.push(donofa(2, name="new", created_at="2026-08-30T10:30:00.000000Z"))
        await until(lambda: self.got)
        self.a.rows.insert(0, donofa(2, name="new", created_at="2026-08-30T10:30:00.000000Z"))
        await self.a.push(donofa(2, name="new", created_at="2026-08-30T10:30:00.000000Z"))
        n = len(self.a.hits)
        await until(lambda: len(self.a.hits) >= n + 2)
        self.assertEqual(self.names(), ["new"])
        self.assertIn(("live", "Connected – donations arrive instantly"), self.states)
        self.assertIn("already counted", "\n".join(self.log.lines))

    async def test_donofa_silent_instant_connection(self):
        """Seen with a real key: connected, subscribed – and not a word about new donations."""
        dn.POLL_WHEN_LIVE = 30
        self.a.rows = [donofa(1, name="old")]
        c, _ = self.go("donofa")
        await until(lambda: c._based and c._ws_up)
        for i in (2, 3):
            self.a.rows.insert(0, donofa(i, name=f"n{i}", created_at=f"2026-08-30T10:3{i}:00.000000Z"))
            await until(lambda: len(self.got) == i - 1, 2)         # not only every 30 s
        self.assertIn(("live", "Connected – checked every 0.1 s"), self.states)
        self.assertNotIn(("live", "Connected – donations arrive instantly"), self.states)

    async def test_donofa_missed_while_the_instant_connection_was_down(self):
        self.a.rows = [donofa(1, name="old")]
        c, _ = self.go("donofa")
        await until(lambda: c._based and c._ws_up)
        self.a.push_on = False
        await self.a.drop()
        self.a.rows.insert(0, donofa(2, name="missed", created_at="2026-08-30T10:30:00.000000Z"))
        await until(lambda: self.got)
        self.assertEqual(self.names(), ["missed"])
        self.assertEqual(self.states[-1], ("live", "Connected – checked every 0.1 s"))

    async def test_second_address_when_the_first_fails(self):
        self.a.push_on = False
        self.a.code, self.a.raw = 502, "<html>bad gateway</html>"
        self.b.rows = [donofa(1, name="old")]
        c, _ = self.go("donofa")
        await until(lambda: c._based)
        self.assertEqual(self.states[-1][0], "live")
        before = len(self.a.hits)
        self.b.rows = [donofa(2, name="n2", created_at="2026-08-30T10:30:00.000000Z")] + self.b.rows
        await until(lambda: self.got)
        self.assertEqual(len(self.a.hits), before)         # the address that works is asked first from now on
        self.b.code = 500                                   # now both fail
        await until(lambda: self.states[-1][0] == "error")
        self.assertIn("Can't reach Donofa", self.states[-1][1])
        self.assertIn(str(self.a.port), self.states[-1][1])
        self.assertIn(str(self.b.port), self.states[-1][1])
        self.a.code, self.a.raw = 200, None                # the first one is back
        self.a.rows = self.b.rows
        await until(lambda: self.states[-1][0] == "live", 10)
        self.assertEqual(self.names(), ["n2"])

    async def test_wrong_key(self):
        self.a.code = self.b.code = 401
        self.a.push_on = False
        self.go("donofa")
        await until(lambda: self.states and self.states[-1][0] == "error")
        self.assertEqual(self.states[-1][1], "Donofa refused this key: Invalid API key")       # the site's own words
        self.assertTrue(self.b.hits)                       # the other address was asked too

    async def test_sibmo_key(self):
        self.a.rows = [sibmo("old")]
        c, _ = self.go("sibmo")
        await until(lambda: c._based)
        self.assertEqual(self.a.hits[0][0], "/api/?endpoint=recent_donations")
        self.assertEqual(self.a.hits[0][1]["X-API-Key"], KEY)
        self.a.rows = [sibmo("n1", t="1796284900"), sibmo("n2", t="1796284910")] + self.a.rows
        await until(lambda: len(self.got) == 2)
        # a deleted newer one brings an older, never seen donation back into the list: it must not fire
        self.a.rows = self.a.rows[1:] + [sibmo("ancient", t="1796200000")]
        n = len(self.a.hits)
        await until(lambda: len(self.a.hits) > n + 2)
        self.assertEqual(self.names(), ["n1", "n2"])
        self.assertEqual(self.got[0]["ev"], {"provider": "sibmo", "toman": 50000, "note": "موفق باشی"})

    async def test_restart_never_replays(self):
        self.a.rows = [sibmo("old")]
        c, t = self.go("sibmo")
        await until(lambda: c._based)
        t.cancel()
        self.a.rows = [sibmo("while closed", t="1796284900")] + self.a.rows
        c, _ = self.go("sibmo")
        await until(lambda: c._based)
        n = len(self.a.hits)
        await until(lambda: len(self.a.hits) > n + 2)
        self.assertEqual([(m["username"], m.get("late"), m["ts"]) for m in self.got], [("while closed", True, 1796284900.0)])

    async def test_busy_and_unreadable(self):
        self.a.code = 429
        c, _ = self.go("sibmo")
        await until(lambda: self.states and "asks to wait" in self.states[-1][1])
        self.assertEqual(len(self.a.hits), 1)
        self.a.code, self.a.rows = 200, [{"foo": 1}]
        self.go("reymit")
        await until(lambda: "can't read its donations" in self.states[-1][1])
        self.assertIn("foo", self.states[-1][1])

    async def test_reymit(self):
        self.a.rows = [reymit("1", name="old")]
        c, _ = self.go("reymit")
        await until(lambda: c._based)
        self.assertEqual(self.a.hits[0][0], f"/user/{KEY}/donates/last-donates")
        self.a.rows = [reymit("3", 19, "coin", 5456800, "USDT_BSC", 1797307100.5), reymit("2", 100000, "new", t=1797307000.1),
                       *self.a.rows]
        await until(lambda: len(self.got) == 2)
        self.assertEqual(self.names(), ["new", "coin"])
        self.assertEqual(self.got[1]["ev"], {"provider": "reymit", "toman": 5456800, "amount": "19 USDT", "note": "سلام"})

    async def test_sibmo_alert_tool(self):
        c, _ = self.go("sibmo", mode="tool", key="")
        await until(lambda: self.states and "Waiting" in self.states[-1][1])
        url = f"http://127.0.0.1:{dn.SIBMO_PORT}/"
        async with aiohttp.ClientSession() as s:
            for bad in ("https://evil.example", "null", "https://notsibmo.ir", "https://sibmo.ir.evil.com"):
                with self.assertRaises(aiohttp.WSServerHandshakeError):
                    await s.ws_connect(url, headers={"Origin": bad})
            async with s.ws_connect(url, headers={"Origin": "https://sibmo.ir"}) as ws:
                await ws.send_str(json.dumps({"type": "connection", "message": "Donation page connected"}))
                live = sibmo_live("علی")
                await ws.send_str("garbage")
                await ws.send_str(json.dumps(live))
                self.assertEqual(json.loads((await ws.receive(3)).data)["type"], "ack")
                await ws.send_str(json.dumps(live))        # shown again
                await ws.send_str(json.dumps(sibmo_live("قدیمی", ts=1600000000000)))
                await ws.send_str(json.dumps({"type": "donation", "subType": "Follow", "data": {"name": "f"}}))
                await ws.send_str(json.dumps(sibmo_live("سارا")))
                await until(lambda: len(self.got) == 2)
                self.assertEqual(self.states[-1][0], "live")
            await until(lambda: "Waiting" in self.states[-1][1])
        self.assertEqual(self.names(), ["علی", "سارا"])


if __name__ == "__main__":
    unittest.main()
