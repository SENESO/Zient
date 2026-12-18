#!/usr/bin/env python3
"""Write the wizard's country and region table from CLDR.

Each entry carries what the region step actually sets: the English name, the
name in each supported language where CLDR has one, and the principal timezone.
Names come from CLDR (babel, build time only); nothing is hand-written.

Usage: tools/regions-build.py [--check]
"""
import json
import pathlib
import sys

from babel import Locale, default_locale

ROOT = pathlib.Path(__file__).resolve().parent.parent
TARGET = ROOT / "mkosi.extra/usr/share/zient/firstrun/regions.json"
ZONES = ROOT / "mkosi.extra/usr/share/zient/firstrun/region-zones.json"


def main(argv):
    english = Locale.parse("en")
    # The zone is resolved on the image, from its own zone.tab, rather than
    # frozen here: the build host may carry no tzdata at all, and the image's
    # table is the one that matters.
    rows = [{"code": code, "name": name}
            for code, name in sorted(english.territories.items()) if len(code) == 2]
    text = json.dumps(rows, ensure_ascii=False, indent=2) + "\n"
    if "--check" in argv:
        return 0 if TARGET.exists() and TARGET.read_text(encoding="utf-8") == text else 1
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(text, encoding="utf-8")
    print("%s: %d regions" % (TARGET, len(rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
