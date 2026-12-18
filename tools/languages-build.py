#!/usr/bin/env python3
"""Write the wizard's language list from CLDR.

The list is the set of languages this installer supports, and each name is the
endonym CLDR gives for that code - العربية, not "Arabic", 日本語, not "Japanese".
Curating the names by hand goes stale and gets them wrong; the directory
listing of /usr/share/locale is not a choice of languages at all. This runs at
build time (babel is not shipped) and writes data/zient-languages.json, which
the wizard reads.

Usage: tools/languages-build.py [--check]
"""
import json
import pathlib
import sys

from babel import Locale

ROOT = pathlib.Path(__file__).resolve().parent.parent
TARGET = ROOT / "mkosi.extra/usr/share/zient/firstrun/languages.json"

# The languages the installer offers. Codes are BCP 47 as babel parses them.
SUPPORTED = [
    "en", "ar", "de", "es", "fr", "hi", "id", "it", "ja", "ko", "nl", "pl",
    "pt", "ru", "tr", "uk", "ur", "fa", "zh_Hans", "zh_Hant",
]


def entry(code):
    locale = Locale.parse(code)
    name = locale.get_display_name(code) or code
    return {"code": code.split("_")[0], "name": name}


def main(argv):
    data = [entry(code) for code in SUPPORTED]
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if "--check" in argv:
        return 0 if TARGET.exists() and TARGET.read_text(encoding="utf-8") == text else 1
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(text, encoding="utf-8")
    print("%s: %d languages" % (TARGET, len(data)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
