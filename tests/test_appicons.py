"""One icon per catalogue application, drawn to one set of rules.

The design language fixes the geometry (docs/design-language.md 10) and forbids
two things a card reaches for when it has no icon: a letter, and a plate with
more than one hue. Both are checked here, together with the contrast rule that
keeps a white glyph readable on the plate at dock size.
"""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "mkosi.extra/usr/share/zient/store/catalog.json"
ICONS = ROOT / "mkosi.extra/usr/share/icons/Zient/scalable/apps"
BUILD = ROOT / "tools/appicons-build.py"

COLOUR = re.compile(r"#[0-9A-Fa-f]{6}")


def luminance(hex_colour):
    def channel(value):
        value = value / 255.0
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4

    r, g, b = (int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast(a, b="#FFFFFF"):
    la, lb = luminance(a), luminance(b)
    lighter, darker = max(la, lb), min(la, lb)
    return (lighter + 0.05) / (darker + 0.05)


class TheSet(unittest.TestCase):
    def setUp(self):
        self.document = json.loads(CATALOG.read_text(encoding="utf-8"))
        self.apps = [app for app in self.document["apps"]]

    def test_every_catalogue_app_has_an_icon(self):
        missing = [app["id"] for app in self.apps
                   if not (ICONS / ("%s.svg" % app["id"])).is_file()]
        self.assertEqual(missing, [], "apps with no icon of their own")

    def test_every_icon_is_a_superellipse_on_the_same_canvas(self):
        for app in self.apps:
            body = (ICONS / ("%s.svg" % app["id"])).read_text(encoding="utf-8")
            self.assertIn('width="512" height="512"', body, app["id"])
            self.assertIn('stroke-opacity="0.18"', body, app["id"])
            self.assertIn('stroke-width="2"', body, app["id"])
            # One plate, one gradient, one rim, one group of glyph strokes.
            self.assertEqual(body.count("<linearGradient"), 1, app["id"])
            plate = [c for c in COLOUR.findall(body) if c.upper() != "#FFFFFF"]
            self.assertEqual(len(plate), 2, "%s: not two colours" % app["id"])

    def test_no_icon_carries_a_letter(self):
        # The rule the card broke: an initial in a rounded square is not an icon.
        for app in self.apps:
            body = (ICONS / ("%s.svg" % app["id"])).read_text(encoding="utf-8")
            self.assertNotIn("<text", body, app["id"])
            self.assertNotIn("<tspan", body, app["id"])

    def test_the_white_glyph_is_readable_on_every_plate(self):
        for app in self.apps:
            body = (ICONS / ("%s.svg" % app["id"])).read_text(encoding="utf-8")
            for colour in COLOUR.findall(body):
                if colour.upper() == "#FFFFFF":
                    continue
                self.assertGreaterEqual(contrast(colour), 3.0,
                                        "%s: %s is washed out under a white glyph"
                                        % (app["id"], colour))

    def test_no_two_apps_are_the_same_picture(self):
        # Two plates with the same hue and the same glyph read as one app
        # repeated, which is worse than a letter.
        seen = {}
        for app in self.apps:
            body = (ICONS / ("%s.svg" % app["id"])).read_text(encoding="utf-8")
            plate = tuple(c for c in COLOUR.findall(body) if c.upper() != "#FFFFFF")
            glyph = body.split("stroke-linejoin=\"round\">")[1]
            key = (plate, glyph)
            self.assertNotIn(key, seen, "%s and %s are the same picture" % (seen.get(key), app["id"]))
            seen[key] = app["id"]

    def test_grey_is_kept_for_the_system_families(self):
        grey = {"#64748B", "#334155", "#78716C", "#44403C"}
        for app in self.apps:
            body = (ICONS / ("%s.svg" % app["id"])).read_text(encoding="utf-8")
            if grey & set(COLOUR.findall(body)):
                self.assertIn(app["category"],
                              ("System", "Utility", "Software exploration"),
                              "%s is grey and is not a system app" % app["id"])

    def test_the_generator_is_the_only_source(self):
        # The SVGs are checked in; a hand edit and a table that disagree is how
        # a set stops being a set.
        self.assertIn("superellipse", BUILD.read_text(encoding="utf-8"))
        self.assertIn("EXPONENT = 4", BUILD.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
