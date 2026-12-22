"""The moderator guide: everything a moderator can type in chat, every piece of it explained (mod_guide_view.py shows it).

Each text stands here in both languages, because the streamer may copy the guide in the other one for their moderators."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Tuple

import pins
from games import MAX_OPTIONS, GameManager as M

# the pieces of a command → their colour
CMD, TIME, ASK, ANSWER, WORD, NAME = "cmd", "time", "ask", "answer", "word", "name"
COLORS = {CMD: "#ffd36a", TIME: "#6cc7ff", ASK: "#ff9ecb", ANSWER: "#9be38f", WORD: "#c9a8ff", NAME: "#ffb27a", "": "#8b90a5"}


Pair = Tuple[str, str]                # what is typed in chat: in English, in Persian – the guide always shows both


@dataclass
class Part:
    kind: str
    name: Pair                         # as it stands in the template
    text: str                          # **bold** is allowed
    optional: bool = False


@dataclass
class Card:
    key: str
    emoji: str
    title: str
    what: str
    template: List[Tuple[str, Pair]] = field(default_factory=list)      # (kind, text)
    parts: List[Part] = field(default_factory=list)
    examples: List[Tuple[Pair, str]] = field(default_factory=list)      # (what to type, what it does)
    also: List[str] = field(default_factory=list)                       # other words for the same command
    viewers: str = ""
    notes: List[str] = field(default_factory=list)


@dataclass
class Section:
    key: str                           # "" / "pin" / "games": the switch that belongs to it
    title: str
    intro: str
    cards: List[Card]


_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


_LATIN = re.compile(r"[!@][A-Za-z_]\w*|\b\d+[A-Za-z]\w*|\b\d( \d)+\b", re.A)
_PERSIAN = re.compile("[!@]?[\u0600-\u06ff\u200c]+(?: [\u0600-\u06ff\u200c]+)*")       # whole phrases, with their ۱ ۲ ۳


def _span(secs: float, fa: bool) -> str:
    """60 → "60 seconds", 120 → "2 minutes"."""
    n = int(secs)
    for size, en, per in ((3600, "hour", "ساعت"), (60, "minute", "دقیقه")):
        if n % size == 0 and (n >= 2 * size or size == 3600 and n == size):
            n //= size
            return f"{n} {per}".translate(_FA_DIGITS) if fa else f"{n} {en}{'s' if n != 1 else ''}"
    return f"{n} ثانیه".translate(_FA_DIGITS) if fa else f"{n} second{'s' if n != 1 else ''}"


def build(lang: str, games: dict, pin_secs: int = 300) -> List[Section]:
    """The guide in *lang*.  *games*: the settings of the Games tab, for the times and words that are used when a
    moderator leaves them out."""
    fa = lang == "fa"

    def L(en: str, per: str) -> str:
        return per if fa else en

    def others(cmds, used: Pair) -> List[str]:
        return [c for c in cmds if c not in used]

    def both(en: str, per: str) -> str:
        """A command inside an explanation: in both languages, the reader's own first."""
        return f"**{per}** / **{en}**" if fa else f"**{en}** / **{per}**"
    end_, cancel_ = both("!end", "!پایان"), both("!cancel", "!لغو")
    unpin_ = both("!unpin", "!آنپین")

    def usual(key: str) -> str:
        n = int(games.get(key) or 0)
        if not n:
            return L("If you leave it out: it runs until somebody writes " + end_ + ".", "اگر ننویسید: تا وقتی کسی " + end_ + " بنویسد ادامه دارد.")
        return L(f"If you leave it out: **{_span(n, fa)}** (set in the Games tab).", f"اگر ننویسید: **{_span(n, fa)}** (در تب بازی‌ها تنظیم شده).")

    def time_part(what_en: str, what_fa: str, key: str) -> Part:
        return Part(TIME, ("TIME", "زمان"), L(
            f"{what_en} A plain number means **seconds**: **60** (or **۶۰**) = 60 seconds. For minutes write **2m** or **۲ دقیقه** = 2 minutes. {usual(key)}",
            f"{what_fa} عدد تنها یعنی **ثانیه**: **۶۰** (یا **60**) = ۶۰ ثانیه. برای دقیقه بنویسید **۲ دقیقه** یا **2m** = ۲ دقیقه. {usual(key)}"), True)

    def word(key: str, default: str) -> str:
        return str(games.get(key) or default)

    T_, Q, A1, A2 = ("TIME", "زمان"), ("QUESTION", "سؤال"), ("ANSWER 1", "جواب ۱"), ("ANSWER 2", "جواب ۲")
    one = L("Just write this.", "فقط همین را بنویسید.")
    bar = ("", (" | ", " | "))
    sp = ("", (" ", " "))

    # ── how to read it ──
    basics = Card(
        "basics", "📖", L("How to read this guide", "این راهنما را چطور بخوانیم"),
        L("Moderators and the streamer can use these commands, on every site that is connected to RetChat. Write the command in the "
          "normal chat, as a message of its own. The word with **!** always comes first.",
          "مدیرها و خود استریمر می‌توانند از این دستورها استفاده کنند، در هر سایتی که به RetChat وصل است. دستور را در همان چت معمولی و "
          "در یک پیام جدا بنویسید. کلمه‌ی دارای **!** همیشه اول می‌آید."),
        parts=[
            Part(CMD, ("!command", "!دستور"), L("What RetChat should do. Type it exactly like this.", "کاری که RetChat باید انجام دهد. دقیقاً همین‌طور بنویسید.")),
            Part(TIME, T_, L("How long it takes. In games: **60** = 60 seconds, **90s** or **۹۰ ثانیه** = 90 seconds, **2m** or **۲ دقیقه** = 2 minutes, **1h** or **۱ ساعت** = 1 hour "
                             "(at least 10 seconds, at most 1 hour). **Careful: only for !pin / !پین a plain number means minutes** – "
                             "**!pin 10** = 10 minutes.",
                             "چقدر طول بکشد. در بازی‌ها: **۶۰** = ۶۰ ثانیه، **۹۰ ثانیه** یا **90s**، **۲ دقیقه** یا **2m**، **۱ ساعت** یا **1h** "
                             "(حداقل ۱۰ ثانیه، حداکثر ۱ ساعت). **دقت کنید: فقط در !پین / !pin عدد تنها یعنی دقیقه** – **!پین ۱۰** = ۱۰ دقیقه.")),
            Part("", ("|", "|"), L("The standing line splits the question and the answers. On a keyboard it is usually **Shift + \\**; on a phone it "
                            "is on the page with the signs.",
                            "خط ایستاده سؤال و جواب‌ها را از هم جدا می‌کند. روی کیبورد معمولاً **Shift + \\** است و در گوشی در صفحه‌ی علامت‌ها.")),
            Part("", (L("may be left out", "اختیاری"),) * 2, L("You don't have to write this piece. RetChat then uses the usual setting.",
                                                      "لازم نیست این بخش را بنویسید. RetChat در این حالت تنظیم معمول را به کار می‌برد."))],
        notes=[L("Write in English or Persian, with 1 2 3 or ۱ ۲ ۳, small or big letters: all of it works.",
                 "فارسی یا انگلیسی، با عدد ۱ ۲ ۳ یا 1 2 3، حروف کوچک یا بزرگ: همه کار می‌کند.")])

    # ── pin ──
    pin, unpin = ("!pin", "!پین"), ("!unpin", "!آنپین")
    left_pin = (L(f"If you leave it out: **{_span(pin_secs, fa)}** (set in Appearance ▸ Pin).", f"اگر ننویسید: **{_span(pin_secs, fa)}** (در تب ظاهر ▸ سنجاق تنظیم شده).")
                if pin_secs else L("If you leave it out: until somebody writes " + unpin_ + ".", "اگر ننویسید: تا وقتی کسی " + unpin_ + " بنویسد."))
    pin_time = Part(TIME, T_, L(
        f"How long the message stays. **Here a plain number means minutes**: **10** = 10 minutes. Also **5m** or **۵ دقیقه** = 5 minutes, "
        f"**90s** or **۹۰ ثانیه** = 90 seconds, **1h** or **۱ ساعت** = 1 hour, and **forever** or **همیشه** = until {unpin_}. At most 24 hours. {left_pin}",
        f"پیام چقدر بماند. **اینجا عدد تنها یعنی دقیقه**: **۱۰** = ۱۰ دقیقه. همچنین **۵ دقیقه** یا **5m**، **۹۰ ثانیه** یا **90s**، **۱ ساعت** یا **1h**، و "
        f"**همیشه** یا **forever** = تا وقتی {unpin_} بنویسید. حداکثر ۲۴ ساعت. {left_pin}"), True)
    pin_cards = [
        Card("pin", "📌", L("Pin a message", "سنجاق کردن یک پیام (پین)"),
             L("Keeps one message above the chat, so everybody sees it. **Answer (reply to) that message**, and write this as your answer:",
               "یک پیام را بالای چت نگه می‌دارد تا همه ببینند. **به همان پیام پاسخ دهید (Reply)** و در پاسخ این را بنویسید:"),
             [(CMD, pin), sp, (TIME, T_)], [pin_time],
             [(("!pin 5m", "!پین ۵ دقیقه"), L("Stays for 5 minutes.", "۵ دقیقه می‌ماند.")),
              (("!pin 10", "!پین ۱۰"), L("Stays for 10 minutes (here a plain number means minutes).", "۱۰ دقیقه می‌ماند (اینجا عدد تنها یعنی دقیقه).")),
              (pin, L("Stays for the usual time.", "به اندازه‌ی زمان معمول می‌ماند.")),
              (("!pin forever", "!پین همیشه"), L("Stays until somebody takes it away.", "تا وقتی کسی آن را بردارد می‌ماند."))],
             others(pins.PIN_CMDS, pin),
             notes=[L("There is one pin at a time: a new one takes the place of the old one.", "هر بار فقط یک پیام سنجاق می‌شود: پیام جدید جای قبلی را می‌گیرد."),
                    L("It is pinned in RetChat (window, overlay, OBS), not on the site itself.", "پیام در RetChat سنجاق می‌شود (پنجره، اورلی، OBS)، نه در خود سایت.")]),
        Card("pin_name", "📌", L("Pin without answering (YouTube)", "سنجاق بدون پاسخ دادن (یوتیوب)"),
             L("YouTube's live chat has no answers. Write the person's name instead: their **last message** is pinned. It works on every site.",
               "چت زنده‌ی یوتیوب پاسخ دادن ندارد. به جای آن نام شخص را بنویسید: **آخرین پیام** او سنجاق می‌شود. در همه‌ی سایت‌ها کار می‌کند."),
             [(CMD, pin), sp, (NAME, ("@NAME", "@نام")), sp, (TIME, T_)],
             [Part(NAME, ("@NAME", "@نام"), L("Who wrote the message, with **@** before the name. Write the name exactly as it stands in the chat.",
                                              "نویسنده‌ی پیام، با **@** پیش از نام. نام را دقیقاً همان‌طور که در چت است بنویسید.")), pin_time],
             [(("!pin @Sara 5m", "!پین @سارا ۵ دقیقه"), L("Sara's last message stays for 5 minutes.", "آخرین پیام سارا ۵ دقیقه می‌ماند."))]),
        Card("unpin", "📌", L("Take the pin away", "برداشتن پیام سنجاق‌شده"), L("The pinned message goes away at once.", "پیام سنجاق‌شده همان لحظه می‌رود."),
             [(CMD, unpin)], [], [(unpin, one)], others(pins.UNPIN_CMDS, unpin))]

    # ── start a game ──
    poll, raffle, predict = ("!poll", "!نظرسنجی"), ("!raffle", "!قرعه‌کشی"), ("!predict", "!پیش‌بینی")
    boss, war, race = ("!boss", "!غول"), ("!war", "!نبرد"), ("!race", "!مسابقه")
    first = L("If your question starts with a number, write the time first. Otherwise RetChat takes that number as the time.",
              "اگر سؤال شما با عدد شروع می‌شود، اول زمان را بنویسید. وگرنه RetChat آن عدد را زمان حساب می‌کند.")
    ask = Part(ASK, Q, L("What you ask the chat.", "چیزی که از چت می‌پرسید."))

    def answers(most: int) -> Part:
        return Part(ANSWER, ("ANSWER 1, 2 …", "جواب ۱، ۲ …"), L(f"What people can choose: **2 to {most}** answers, with **|** before each one. If you leave it out: **Yes** and **No**.",
                                              f"چیزهایی که می‌شود انتخاب کرد: **۲ تا {str(most).translate(_FA_DIGITS)}** جواب، پیش از هر کدام یک **|**. اگر ننویسید: **آره** و **نه**."), True)
    start = [
        Card("poll", "📊", L("Poll", "نظرسنجی"), L("Asks the chat a question and counts the votes.", "از چت سؤالی می‌پرسد و رأی‌ها را می‌شمارد."),
             [(CMD, poll), sp, (TIME, T_), sp, (ASK, Q), bar, (ANSWER, A1), bar, (ANSWER, A2)],
             [time_part("How long people can vote.", "مردم چقدر وقت رأی دادن دارند.", "poll_secs"), ask, answers(MAX_OPTIONS)],
             [(("!poll 60 Best map? | Dust | Mirage", "!نظرسنجی ۶۰ بهترین مپ؟ | داست | میراژ"),
               L("60 seconds to vote for Dust or Mirage.", "۶۰ ثانیه وقت برای رأی به داست یا میراژ.")),
              (("!poll 2m What next? | CS2 | Valorant | Minecraft", "!نظرسنجی ۲ دقیقه بعدی چی؟ | کانتر | ولورانت | ماینکرفت"),
               L("2 minutes and three answers.", "۲ دقیقه و سه جواب.")),
              (("!poll One more round?", "!نظرسنجی یک دور دیگه؟"), L("The usual time, with the answers Yes and No.", "زمان معمول، با جواب‌های آره و نه."))],
             others(M.POLL_CMDS, poll), L("the number (**1**, **2** …) or the answer itself. The last vote counts.",
                                          "عدد (**۱**، **۲** …) یا خود جواب. آخرین رأی حساب می‌شود."), [first]),
        Card("raffle", "🎁", L("Raffle", "قرعه‌کشی"), L("People take part with one word, and RetChat draws a winner.", "مردم با یک کلمه شرکت می‌کنند و RetChat یک برنده انتخاب می‌کند."),
             [(CMD, raffle), sp, (WORD, ("WORD", "کلمه")), sp, (TIME, T_)],
             [Part(WORD, ("WORD", "کلمه"), L(f"What people type to take part. **One word, without a space.** If you leave it out: **{word('raffle_word', '!join')}** (set in the Games tab).",
                                             f"چیزی که مردم برای شرکت می‌نویسند. **یک کلمه، بدون فاصله.** اگر ننویسید: **{word('raffle_word', '!join')}** (در تب بازی‌ها تنظیم شده)."), True),
              time_part("How long people can join.", "مردم چقدر وقت شرکت دارند.", "raffle_secs")],
             [(("!raffle !join 2m", "!قرعه‌کشی !شرکت ۲ دقیقه"), L("People type the word after it for 2 minutes, then a winner is drawn.", "مردم ۲ دقیقه کلمه‌ی بعد از دستور را می‌نویسند، بعد برنده انتخاب می‌شود.")),
              (("!raffle 90", "!قرعه‌کشی ۹۰"), L("90 seconds, with the usual word.", "۹۰ ثانیه، با کلمه‌ی معمول.")),
              (raffle, L("Everything as usual.", "همه چیز مثل معمول."))],
             others(M.RAFFLE_CMDS, raffle), L("the word, once.", "کلمه را، یک بار."),
             [L("The winner isn't there? Write " + both("!reroll", "!دوباره") + " to draw somebody else.", "برنده نیست؟ برای انتخاب یک نفر دیگر " + both("!reroll", "!دوباره") + " بنویسید.")]),
        Card("predict", "🔮", L("Prediction", "پیش‌بینی"), L("People guess with points what will happen. Points only, no money.", "مردم با امتیاز حدس می‌زنند چه می‌شود. فقط امتیاز، بدون پول."),
             [(CMD, predict), sp, (TIME, T_), sp, (ASK, Q), bar, (ANSWER, A1), bar, (ANSWER, A2)],
             [time_part("How long people can guess.", "مردم چقدر وقت حدس زدن دارند.", "pred_secs"), ask, answers(4)],
             [(("!predict 60 Will I win? | Yes | No", "!پیش‌بینی ۶۰ می‌برم؟ | آره | نه"), L("60 seconds to guess Yes or No.", "۶۰ ثانیه وقت برای حدس آره یا نه."))],
             others(M.PREDICT_CMDS, predict), L("the answer or its number. With points: **1 50** = 50 points on answer 1, **1 all** = all their points.",
                                                "جواب یا عدد آن. با امتیاز: **۱ ۵۰** = ۵۰ امتیاز روی جواب ۱، **۱ همه** = همه‌ی امتیازها."),
             [first, L("When you know how it ended, write " + both("!result", "!نتیجه") + " (below).", "وقتی معلوم شد چه شد، " + both("!result", "!نتیجه") + " بنویسید (پایین‌تر).")]),
        Card("boss", "👹", L("Boss fight", "مبارزه با غول"), L("The chat has to beat a boss before the time is over. The boss is set in the Games tab.",
                                                           "چت باید پیش از پایان زمان غول را شکست دهد. غول در تب بازی‌ها تنظیم می‌شود."),
             [(CMD, boss), sp, (TIME, T_)], [time_part("How long the fight takes.", "مبارزه چقدر طول بکشد.", "boss_secs")],
             [(("!boss 2m", "!غول ۲ دقیقه"), L("The chat has 2 minutes.", "چت ۲ دقیقه وقت دارد.")), (boss, L("The usual time.", "زمان معمول."))],
             others(M.BOSS_CMDS, boss), L(f"**{word('boss_word', '!hit')}** to hit the boss.", f"**{word('boss_word', '!hit')}** برای ضربه زدن به غول.")),
        Card("war", "🚩", L("Site against site", "سایت علیه سایت"), L("A tug of war in chat: between the sites, or between two words.", "طناب‌کشی در چت: بین سایت‌ها، یا بین دو کلمه."),
             [(CMD, war), sp, (TIME, T_), sp, (WORD, ("WORD A", "کلمه‌ی اول")), bar, (WORD, ("WORD B", "کلمه‌ی دوم"))],
             [time_part("How long they pull.", "چقدر بکشند.", "war_secs"),
              Part(WORD, ("WORD A | WORD B", "کلمه‌ی اول | کلمه‌ی دوم"), L("The two sides, with **|** between them. If you leave it out: as set in the Games tab (usually site against site).",
                                                                    "دو طرف، با **|** در میان. اگر ننویسید: همان‌طور که در تب بازی‌ها تنظیم شده (معمولاً سایت علیه سایت)."), True)],
             [(war, L("As set in the Games tab.", "همان‌طور که در تب بازی‌ها تنظیم شده.") if games.get("war_mode") == "words" else
               L("Site against site. At least two sites must be connected.", "سایت علیه سایت. باید حداقل دو سایت وصل باشد.")),
              (("!war 60 Cats | Dogs", "!نبرد ۶۰ گربه | سگ"), L("60 seconds, Cats against Dogs.", "۶۰ ثانیه، گربه علیه سگ."))],
             others(M.WAR_CMDS, war), L(f"**{word('war_word', '!pull')}** for their site. With two words: the word of their side.",
                                        f"**{word('war_word', '!pull')}** برای سایت خودشان. با دو کلمه: کلمه‌ی طرف خودشان.")),
        Card("race", "🏁", L("Viewer race", "مسابقه‌ی بیننده‌ها"), L("People join, then run across the stream. Who wins is pure luck.", "مردم شرکت می‌کنند و بعد روی استریم می‌دوند. برنده کاملاً شانسی است."),
             [(CMD, race), sp, (TIME, T_)], [time_part("How long people can join. After that the race starts.", "مردم چقدر وقت شرکت دارند. بعد از آن مسابقه شروع می‌شود.", "race_secs")],
             [(("!race 60", "!مسابقه ۶۰"), L("60 seconds to join, then they run.", "۶۰ ثانیه وقت شرکت، بعد می‌دوند.")), (race, L("The usual time.", "زمان معمول."))],
             others(M.RACE_CMDS, race), L(f"**{word('race_word', '!join')}**, once.", f"**{word('race_word', '!join')}**، یک بار.")),
        Card("word", "🔤", L("Guess the word", "حدس کلمه"), L("The chat finds a hidden word together. RetChat picks the word in secret.", "چت با هم یک کلمه‌ی پنهان را پیدا می‌کند. RetChat کلمه را مخفیانه انتخاب می‌کند."),
             [(CMD, ("!word", "!کلمه"))], [], [(("!word", "!کلمه"), one)],
             others(M.WORD_CMDS, ("!word", "!کلمه")), L("one letter, or the whole word if they know it.", "یک حرف، یا کل کلمه اگر آن را می‌دانند.")),
        Card("wheel", "🎡", L("Punishment wheel", "گردونه‌ی مجازات"), L("Turns the wheel on. It stays until you write " + cancel_ + ". **What it lands on really happens** to the streamer.",
                                                                    "گردونه را روشن می‌کند. تا وقتی " + cancel_ + " بنویسید می‌ماند. **چیزی که رویش بایستد واقعاً** برای استریمر اتفاق می‌افتد."),
             [(CMD, ("!wheel", "!گردونه"))], [], [(("!wheel", "!گردونه"), L("Just write this. What is on it is set in the Games tab.", "فقط همین را بنویسید. چیزهای روی آن در تب بازی‌ها تنظیم می‌شود."))],
             others(M.WHEEL_CMDS, ("!wheel", "!گردونه")), notes=[L("To turn it: ", "برای چرخاندن: ") + both("!spin", "!بچرخان") + L(" (below).", " (پایین‌تر).")]),
        Card("board", "🏆", L("Best players", "برترین‌ها"), L("Shows the five players with the most points for a moment.", "پنج بازیکن با بیشترین امتیاز را چند لحظه نشان می‌دهد."),
             [(CMD, ("!top", "!برترین‌ها"))], [], [(("!top", "!برترین‌ها"), one)],
             [])]

    # ── a running game ──
    end, cancel, reroll = ("!end", "!پایان"), ("!cancel", "!لغو"), ("!reroll", "!دوباره")
    spin, result = ("!spin", "!بچرخان"), ("!result", "!نتیجه")
    run = [
        Card("end", "⏹", L("End it now", "همین حالا تمامش کن"), L("Ends the round before its time is over, **with a result**: the votes are counted, the winner is drawn.",
                                                              "دور را پیش از پایان زمان تمام می‌کند، **با نتیجه**: رأی‌ها شمرده و برنده انتخاب می‌شود."),
             [(CMD, end)], [], [(end, one)], others(M.END_CMDS, end),
             notes=[L("The result comes a few seconds later, because some sites' messages arrive late.", "نتیجه چند ثانیه بعد می‌آید، چون پیام بعضی سایت‌ها دیر می‌رسد.")]),
        Card("cancel", "✖", L("Stop it", "متوقفش کن"), L("Stops the game **without a result**: no winner, no points. It also takes the wheel away.", "بازی را **بدون نتیجه** متوقف می‌کند: بدون برنده و امتیاز. گردونه را هم برمی‌دارد."),
             [(CMD, cancel)], [], [(cancel, one)], others(M.CANCEL_CMDS, cancel)),
        Card("reroll", "🎁", L("Raffle: another winner", "قرعه‌کشی: برنده‌ی دیگر"), L("Draws somebody else, after a winner was drawn. Earlier winners are left out.", "بعد از انتخاب برنده، یک نفر دیگر را انتخاب می‌کند. برنده‌های قبلی کنار گذاشته می‌شوند."),
             [(CMD, reroll)], [], [(reroll, one)], others(M.REROLL_CMDS, reroll)),
        Card("result", "🔮", L("Prediction: what happened", "پیش‌بینی: چه شد"), L("Says which answer was right. Then the points are shared out. It works when the time to guess is over.",
                                                                           "می‌گوید کدام جواب درست بود. بعد امتیازها پخش می‌شود. وقتی زمان حدس تمام شده باشد کار می‌کند."),
             [(CMD, result), sp, (ANSWER, ("ANSWER", "جواب"))],
             [Part(ANSWER, ("ANSWER", "جواب"), L("The right answer: its **number** (1 = the first one) or the answer itself.", "جواب درست: **عدد** آن (۱ = اولی) یا خود جواب."))],
             [(("!result 1", "!نتیجه ۱"), L("The first answer was right.", "جواب اول درست بود.")), (("!result No", "!نتیجه نه"), L("The answer “No” was right.", "جواب «نه» درست بود."))],
             others(M.RESULT_CMDS, result)),
        Card("spin", "🎡", L("Spin the wheel", "چرخاندن گردونه"), L("Turns the punishment wheel once. It must be on: " + both("!wheel", "!گردونه"), "گردونه‌ی مجازات را یک بار می‌چرخاند. باید روشن باشد: " + both("!wheel", "!گردونه")),
             [(CMD, spin)], [], [(spin, one)], others(M.SPIN_CMDS, spin))]

    # ── the rest ──
    rest = [
        Card("delete", "🛡", L("Deleting messages and bans", "حذف پیام و مسدود کردن"),
             L("There is no command for this: do it on the site, as always. The messages then also disappear from RetChat, the overlay and OBS, and "
               "a banned person's vote in a running game is removed too.",
               "این کار دستور ندارد: مثل همیشه در خود سایت انجام دهید. پیام‌ها از RetChat، اورلی و OBS هم پاک می‌شوند و رأی فرد مسدودشده در بازی هم حذف می‌شود.")),
        Card("trouble", "❓", L("Nothing happens?", "اتفاقی نمی‌افتد؟"), L("Check these one by one:", "این‌ها را یکی‌یکی بررسی کنید:"),
             notes=[L("The message must **begin** with the ! word.", "پیام باید با کلمه‌ی دارای ! **شروع** شود."),
                    L("There is one game at a time. End the other one first: " + end_ + " or " + cancel_ + ".", "هر بار فقط یک بازی اجرا می‌شود. اول قبلی را تمام کنید: " + end_ + " یا " + cancel_ + "."),
                    L("The site must show you as a moderator, and that channel must be connected in RetChat.", "سایت باید شما را مدیر نشان دهد و آن کانال در RetChat وصل باشد."),
                    L("The streamer can turn these commands off in RetChat.", "استریمر می‌تواند این دستورها را در RetChat خاموش کند.")])]

    foreign = _LATIN if fa else _PERSIAN

    def iso(t: str) -> str:
        return foreign.sub("\u2068\\g<0>\u2069", re.sub("[\u2068\u2069]", "", t))        # (a piece may be used by two cards)
    for c in (basics, *pin_cards, *start, *run, *rest):            # "!join" inside Persian keeps its ! on the left side
        c.what, c.viewers = iso(c.what), iso(c.viewers)
        c.notes = [iso(n) for n in c.notes]
        c.also = [f"\u2068{a}\u2069" if foreign.search(a) else a for a in c.also]
        c.examples = [(cmd, iso(what)) for cmd, what in c.examples]            # the commands themselves stay as they are
        for p in c.parts:
            p.text = iso(p.text)
    return [Section("", L("Start here", "از اینجا شروع کنید"), "", [basics]),
            Section("pin", L("Pin a message", "سنجاق کردن پیام"), "", pin_cards),
            Section("games", L("Start a game", "شروع بازی"), L("One game runs at a time.", "هر بار فقط یک بازی اجرا می‌شود."), start),
            Section("games", L("While a game is running", "وقتی بازی در جریان است"), "", run),
            Section("", L("Good to know", "خوب است بدانید"), "", rest)]


# ── as text, to send to the moderators ────────────────────────────────────────
def plain(text: str) -> str:
    return text.replace("**", "")


def order(fa: bool) -> Tuple[int, int]:
    """Which of a :data:`Pair` stands first: the reader's own language."""
    return (1, 0) if fa else (0, 1)


def template(card: Card, i: int) -> str:
    return "".join(t[i] for _k, t in card.template)


def names(p: Part, fa: bool) -> List[str]:
    a, b = (p.name[i] for i in order(fa))
    return [a] if a == b else [a, b]


def card_text(c: Card, fa: bool) -> str:
    out = [f"{c.emoji} {c.title}", plain(c.what)]
    if c.template and c.parts:
        out += [template(c, i) for i in order(fa)]
    for p in c.parts:
        out.append(f"• {' = '.join(names(p, fa))}{(' (اختیاری)' if fa else ' (may be left out)') if p.optional else ''}: {plain(p.text)}")
    if c.examples:
        out.append("مثال:" if fa else ("Examples:" if len(c.examples) > 1 else "Example:"))
        for cmd, what in c.examples:
            out += [f"▸ {plain(what)}", *(cmd[i] for i in order(fa))]
    if c.viewers:
        out.append(("بیننده‌ها می‌نویسند: " if fa else "Viewers type: ") + plain(c.viewers))
    if c.also:
        out.append(("همین دستور به شکل دیگر: " if fa else "The same command, other words: ") + "  ".join(c.also))
    return "\n".join(out + ["– " + plain(n) for n in c.notes])


def text(sections: List[Section], fa: bool) -> str:
    out = ["🛡 " + ("دستورهای مدیرها در RetChat" if fa else "RetChat: what moderators can type in chat")]
    for s in sections:
        out.append(f"━━━ {s.title} ━━━" + (f"\n{s.intro}" if s.intro else ""))
        out += [card_text(c, fa) for c in s.cards]
    return "\n\n".join(out) + "\n"


def html(text_: str) -> str:
    t = text_.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(r"\*\*(.+?)\*\*", r"<b style='color:#ffffff'>\1</b>", t)
