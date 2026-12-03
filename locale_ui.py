"""Stable English identifiers and localized presentation."""
from pathlib import Path
import re

from arabic_reshaper import reshape
from bidi.algorithm import get_display

LANGUAGE_NAMES = {"en": "English", "ar-EG": "العربي المصري", "fr": "Français"}
VOICE_DEFAULT = {"en": "English", "ar-EG": "Egyptian Arabic", "fr": "French"}
language = "en"
ARABIC_FONT = str(Path(__file__).parent / "assets" / "NotoSansArabic.ttf")
ARABIC = re.compile(r"[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff]")
translations = {}
for line in (Path(__file__).parent / "assets" / "translations.txt").read_text(encoding="utf-8-sig").splitlines():
    key, french, arabic = line.split("|")
    translations[key] = {"fr": french, "ar-EG": arabic}


def set_language(value):
    global language
    language = value if value in LANGUAGE_NAMES else "en"


def rtl():
    return language == "ar-EG"


def translate(key, **values):
    return translations.get(key, {}).get(language, key).format(**values) if values else translations.get(key, {}).get(language, key)


def display(value):
    if ARABIC.search(value):
        return get_display(reshape(value), base_dir="R" if rtl() else None), ARABIC_FONT
    return value, None


def month_caption(day):
    return f"{translate(day.strftime('%B'))} {day.year}"


def normalized_amount(value):
    value = value.strip().replace("\u202f", "").replace("\u00a0", "").replace("٬", "")
    if "," in value and "." not in value and "٫" not in value:
        integer, fraction = value.rsplit(",", 1)
        if len(fraction) in (1, 2):
            return integer.replace(",", "") + "." + fraction
    return value.replace(",", "")
