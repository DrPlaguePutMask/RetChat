"""Words for "Guess the word", each group with its hint.  Everyday words only."""

from __future__ import annotations

import random
from typing import Dict, List, Tuple

WORDS: Dict[str, Dict[str, str]] = {
    "en": {
        "An animal": "elephant giraffe penguin dolphin kangaroo squirrel hedgehog crocodile butterfly octopus camel "
                     "leopard tortoise flamingo rabbit donkey peacock",
        "Food": "sandwich pancake spaghetti chocolate popcorn omelette cheese burger noodles pizza cookie honey soup",
        "A fruit": "banana pineapple strawberry watermelon cherry peach orange coconut lemon mango blueberry",
        "In the house": "kitchen window blanket pillow mirror ladder carpet toaster fridge curtain bathtub candle",
        "Something you wear": "jacket sweater gloves helmet necklace trousers slippers scarf glasses raincoat",
        "Outside": "mountain waterfall desert volcano island rainbow thunder forest bridge river snowman campfire",
        "In a game": "treasure dragon potion castle dungeon shield checkpoint headshot respawn controller keyboard "
                     "inventory teammate",
        "A job": "doctor teacher firefighter painter farmer astronaut dentist journalist carpenter chef",
        "Something that moves": "bicycle helicopter submarine rocket tractor ambulance airplane skateboard sailboat",
    },
    "fa": {
        "یک حیوان": "فیل زرافه پنگوئن دلفین کانگورو سنجاب تمساح پروانه شتر پلنگ لاکپشت خرگوش طاووس گنجشک روباه عقاب",
        "خوراکی": "ساندویچ ماکارونی شکلات کباب پیتزا بستنی پنیر عسل سمبوسه زرشک خورشت آبگوشت کوکو",
        "یک میوه": "هندوانه آناناس گیلاس پرتقال انار زردآلو خربزه نارنگی انگور شلیل انجیر",
        "در خانه": "آشپزخانه پنجره بالش آینه نردبان یخچال پرده قابلمه جارو شمعدان کتابخانه",
        "پوشیدنی": "ژاکت دستکش گردنبند شلوار دمپایی عینک بارانی پیراهن جوراب انگشتر",
        "بیرون از خانه": "کوهستان آبشار بیابان آتشفشان جزیره جنگل رودخانه ستاره طوفان آسمان دریاچه",
        "در بازی‌ها": "گنج اژدها معجون قلعه شمشیر سپر نقشه دشمن کلاهخود تیرانداز قهرمان",
        "یک شغل": "پزشک معلم آتشنشان نقاش کشاورز فضانورد نجار خلبان آشپز نانوا خبرنگار",
        "وسیله‌ی حرکت": "دوچرخه بالگرد زیردریایی موشک تراکتور هواپیما قایق کامیون اتوبوس",
    },
}


def all_words(lang: str) -> List[Tuple[str, str]]:
    return [(w, hint) for hint, ws in WORDS.get(lang, WORDS["en"]).items() for w in ws.split()]


_last: List[str] = []


def pick(lang: str, rng: random.Random) -> Tuple[str, str]:
    """(word, hint) – not one of the last ones."""
    fresh = [x for x in all_words(lang) if x[0] not in _last]
    w = rng.choice(fresh)
    _last.append(w[0])
    del _last[:-40]
    return w
