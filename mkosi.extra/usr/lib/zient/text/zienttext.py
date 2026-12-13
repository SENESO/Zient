"""One place that knows how Arabic text is folded and which way it reads.

The launcher, the notes and anything else that searches or displays Arabic uses
this, so a word that matches in one place matches in the others.
"""

import re
import unicodedata

TASHKEEL = "\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u08d3-\u08ff"
TATWEEL = "\u0640"
LETTER_MAP = {
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
    "ى": "ي", "ئ": "ي",
    "ة": "ه",
    "ؤ": "و",
    "ک": "ك", "گ": "ك", "ژ": "ز", "چ": "ج", "پ": "ب", "ڤ": "ف",
}
DIGITS = {"٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4",
          "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9",
          "۰": "0", "۱": "1", "۲": "2", "۳": "3", "۴": "4",
          "۵": "5", "۶": "6", "۷": "7", "۸": "8", "۹": "9"}
ARABIC_RANGES = ((0x0600, 0x06FF), (0x0750, 0x077F), (0x08A0, 0x08FF),
                 (0xFB50, 0xFDFF), (0xFE70, 0xFEFF))


def fold(text):
    """A form two spellings of the same Arabic word share."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", text)
    text = re.sub("[%s]" % TASHKEEL, "", text)
    text = text.replace(TATWEEL, "")
    text = "".join(DIGITS.get(char, char) for char in text)
    text = "".join(LETTER_MAP.get(char, char) for char in text)
    return text.casefold().strip()


def is_arabic(text):
    return any(start <= ord(char) <= end for char in text for start, end in ARABIC_RANGES)


def base_direction(text):
    """Left or right, from the first strong character, as Unicode says."""
    for char in text:
        if is_arabic(char):
            return "rtl"
        if char.isalpha():
            return "ltr"
    return "ltr"


def direction_for_body(text):
    """The direction of a whole note: the first line that has letters decides."""
    for line in (text or "").splitlines():
        if any(char.isalpha() for char in line):
            return base_direction(line)
    return base_direction(text or "")
