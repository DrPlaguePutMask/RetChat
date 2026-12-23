"""Special chat events – channel point redeems, follows, subs, gifted subs, donations / tips, raids and
announcements – and how they read and look (shared by the app, the overlay and the OBS page).

Connectors send them as messages with ``"event": kind`` and the details in ``"ev"``
(reward, amount, gift, months, count, target, viewers, note, color) or a ready ``text``.
"""
from __future__ import annotations

import re
from typing import Optional

from i18n import T

# kind, icon, label (for the options), accent colour
EVENT_KINDS = (
    ("redeem", "✨", "Redeems", "#53fc18"),
    ("follow", "⭐", "Follows", "#facc15"),
    ("sub", "🎉", "Subscriptions", "#a855f7"),
    ("gift", "🎁", "Gifted subs", "#ec4899"),
    ("donate", "💰", "Donations, tips and gifts", "#22c55e"),
    ("raid", "🚀", "Raids", "#f97316"),
    ("notice", "📢", "Announcements", "#38bdf8"),
)
KINDS = {k: (ico, label, col) for k, ico, label, col in EVENT_KINDS}
ALL_KINDS = [k for k, *_ in EVENT_KINDS]

# A bot's message that announces something (KickBot / BotRix "Thanks for the follow @x", "@x has subbed…")
_ANNOUNCE = (
    ("follow", r"thanks?(?: you)? for (?:the )?follow|for following|just followed|new follower|"
               r"فالو(?:ت)? کرد|دنبال کرد|ممنون (?:از|بابت) فالو|gracias por (?:el )?follow|obrigad[oa] pelo follow"),
    ("gift", r"\bgifted\b|gift(?:ed)? (?:a )?sub|هدیه داد"),
    ("sub", r"\bsubbed\b|\bsubscribed\b|\bresubscribed\b|new sub(?:scriber)?\b|اشتراک (?:خرید|گرفت)"),
    ("donate", r"\btipped\b|\bdonated\b|\bcheered\b|دونیت کرد|حمایت کرد"),
    ("raid", r"\braid(?:ed|ing)?\b|is now hosting|\bhosted\b|ریدی?د"),
)


def from_bot(msg: dict, kind: str):
    """Turn a bot's announcement into an event: "Thanks for the follow @x" → x followed the channel."""
    text = msg.get("text", "")
    mention = re.search(r"@([\w.\-]{2,40})", text)
    msg["event"], msg["by_bot"] = kind, True
    if kind == "follow" and mention:
        msg["username"] = mention.group(1)
        msg["ev"] = {"via": msg.get("username")}
    else:                                          # keep the bot's own words, without the bot's name
        msg["ev"] = {"text": text}
        msg["username"] = mention.group(1) if mention and text.lstrip().startswith("@") else ""
        if msg["username"]:
            msg["ev"]["text"] = text.lstrip()[1:]   # "@bigmamaa15 has subbed…" → "bigmamaa15 has subbed…"
    msg["bot"] = False


# A chat line copied from another platform by a relay / bridge bot ("[Kick: DrXPlague] I donated",
# "(YouTube) name: …", "Kick | name: …") is what a viewer wrote, not the bot announcing an event.
_SITES = r"kick|twitch|youtube|yt|aparat|onefa|tiktok|trovo|facebook|fb|discord|instagram|ig|rumble"
_RELAY = re.compile(
    r"^\s*(?:"
    rf"[\[(【<]\s*(?:{_SITES})\b[^\])】>]{{0,40}}[\])】>]"         # [Kick: name] … / (Twitch) … / 【YouTube】…
    rf"|(?:{_SITES})\s*[|:»>\-]\s*[^\s:]{{1,40}}\s*[:：]"          # Kick | name: … / Kick > name: …
    r"|[\[(【<][^\])】>]{1,40}[\])】>]\s*[^\s:]{1,40}\s*[:：]"     # [anything] name: …
    r")", re.I)


def is_relayed(text: str) -> bool:
    """True for a chat line a bridge bot copied from another platform."""
    return bool(_RELAY.match(text or ""))


def announce_kind(text: str) -> Optional[str]:
    """The event a bot's message announces (follow, sub, gift, donate, raid), or None."""
    if is_relayed(text):
        return None
    low = (text or "").lower()
    for kind, rx in _ANNOUNCE:
        if re.search(rx, low):
            return kind
    return None


def event_look(msg: dict, st=None) -> dict:
    """{kind, icon, color, user, rest, note}: the user (shown bold) is followed by *rest*.
    With the chat's style *st* a donation says only what the streamer lets it (Appearance ▸ Donation card)."""
    lk = _look(msg)
    if st is None or lk["kind"] != "donate":
        return lk
    return _donation_card(lk, msg, getattr(st, "don_name", True), getattr(st, "don_amount", True),
                          getattr(st, "don_text", False))


# where the donor's own words begin in a sentence a bot wrote: "Ali tipped $5: hello", "… – hello", "… “hello”"
_THEIR_WORDS = re.compile(r"\s*(?:[:：–—](?=\s)|[\"“”«])")


def _donation_card(lk: dict, msg: dict, name: bool, amount: bool, text: bool) -> dict:
    lk, ev = dict(lk), msg.get("ev") or {}
    who, user, rest = msg.get("username") or "", lk["user"], lk["rest"]
    if not text:
        lk["note"] = ""
    if ev.get("text"):                              # a ready sentence, written by the site or a bot
        if not text:
            m = _THEIR_WORDS.search(rest, 1)
            rest = rest[:m.start()] if m else rest
        if not amount or (not name and (not user or (who and who.lower() in rest.lower()))):
            rest, user, lk["made"] = T(" donated"), user or who, True     # it can't be taken out of the sentence
    elif not amount:
        rest = T(" sent {gift}").format(gift=f"⁨{ev['gift']}⁩") if ev.get("gift") else T(" donated")
        lk["img"] = ""                              # a ruby's picture tells what it is worth
    if not name or not user and lk.get("made"):
        user = T("Someone")
    lk.update(user=user, rest=rest)
    return lk


def _look(msg: dict) -> dict:
    kind = msg.get("event") or "notice"
    ev = msg.get("ev") or {}
    icon, _label, color = KINDS.get(kind, KINDS["notice"])
    user = msg.get("username") or (T("Someone") if ev.get("provider") else "")
    note = ev.get("note") or ""
    if ev.get("color") and (kind == "redeem" or ev.get("rubies")):
        color = ev["color"]
    text = ev.get("text")
    if text:                                       # a ready sentence (Twitch, YouTube, bots, notices)
        if user and text.lower().startswith(user.lower()):
            return {"kind": kind, "icon": icon, "color": color, "user": text[:len(user)],
                    "rest": text[len(user):], "note": note}
        if user and user.lower() not in text.lower():   # "Welcome to …!" → "Name · Welcome to …!"
            return {"kind": kind, "icon": icon, "color": color, "user": user, "rest": " · " + text, "note": note}
        return {"kind": kind, "icon": icon, "color": color, "user": "", "rest": text, "note": note}
    def n(k):                                      # names inside the sentence keep their own direction
        v = ev.get(k)
        return f"⁨{v}⁩" if isinstance(v, str) and v else v
    if ev.get("toman") and not ev.get("amount"):
        ev = {**ev, "amount": T("{n} Toman").format(n=f"{int(ev['toman']):,}")}
    elif ev.get("toman") and ev.get("provider"):   # given in another currency: "19 USDT (5,456,800 Toman)"
        ev = {**ev, "amount": f"{ev['amount']} (" + T("{n} Toman").format(n=f"{int(ev['toman']):,}") + ")"}
    if kind == "redeem":
        rest = (T(" redeemed “{reward}”").format(reward="⁨" + T(ev["reward"]) + "⁩") if n("reward")
                else T(" redeemed a reward"))
    elif kind == "follow":
        rest = T(" followed the channel")
    elif kind == "sub":
        rest = (T(" subscribed for {n} months").format(n=n("months")) if (ev.get("months") or 0) > 1
                else T(" subscribed"))
    elif kind == "gift":
        if n("target"):
            rest = T(" gifted a subscription to {target}").format(target=n("target"))
        elif (ev.get("count") or 0) > 1:
            rest = T(" gifted {n} subscriptions").format(n=n("count"))
        else:
            rest = T(" gifted a subscription")
    elif kind == "donate" and ev.get("rubies"):     # Aparat ruby: "sent 30 rubies"
        rest = T(" sent {n} rubies").format(n=ev["rubies"])
    elif kind == "donate":
        if n("gift") and n("amount"):
            rest = T(" sent {gift} ({amount})").format(gift=n("gift"), amount=n("amount"))
        elif n("gift"):
            rest = T(" sent {gift}").format(gift=n("gift"))
        elif n("amount"):
            rest = T(" donated {amount}").format(amount=n("amount"))
        else:
            rest = T(" donated")
    elif kind == "raid":
        rest = (T(" is raiding with {n} viewers").format(n=n("viewers")) if n("viewers")
                else T(" is raiding the channel"))
    else:
        rest = ""
    if ev.get("rubies"):
        icon = "💎"
    return {"kind": kind, "icon": icon, "color": color, "user": user, "rest": rest, "note": note, "made": True,
            "img": ev.get("img") or ""}


def plain(msg: dict) -> str:
    """The event as one line of text (copying, logs)."""
    lk = event_look(msg)
    s = f"{lk['icon']} {lk['user']}{lk['rest']}"
    return s + (f" – “{lk['note']}”" if lk["note"] else "")
