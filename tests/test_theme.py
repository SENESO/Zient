"""The design tokens, and the rule that keeps them honest.

Two failures this catches. A colour that exists in one mode and not the other,
which is how a light theme ends up with one invisible label. And a surface of
ours that hard-codes a colour instead of using a token, which is how a theme
stops being a theme and becomes a pile of exceptions.
"""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOKENS = ROOT / "mkosi.extra/usr/share/zient/theme/tokens.json"
DOC = ROOT / "docs/design-language.md"
THEME_DIR = ROOT / "mkosi.extra/usr/share/zient/theme"

# Colours are allowed in the token file and nowhere else.
HEX = re.compile(r"#[0-9A-Fa-f]{3,8}\b")
RGBA = re.compile(r"rgba?\(")


class Tokens(unittest.TestCase):
    def setUp(self):
        self.document = json.loads(TOKENS.read_text(encoding="utf-8"))
        self.light = self.document["modes"]["light"]
        self.dark = self.document["modes"]["dark"]

    def test_both_modes_define_the_same_names(self):
        self.assertEqual(sorted(self.light), sorted(self.dark),
                         "a token that exists in one mode only")

    def test_every_token_has_a_value_in_both_modes(self):
        for mode, values in self.document["modes"].items():
            for name, value in values.items():
                self.assertTrue(str(value).strip(), "%s: %s is empty" % (mode, name))

    def test_the_material_differs_between_the_modes(self):
        # Light is not dark with the numbers flipped: the tint, the rim and the
        # shadow all have to differ, or one of them is wrong.
        for token in ("material-tint", "rim", "shadow", "accent"):
            self.assertNotEqual(self.light[token], self.dark[token], token)

    def test_the_radii_and_motion_are_defined_once(self):
        for group in ("radii", "motion", "ladder"):
            self.assertIn(group, self.document)

    def test_the_ladder_goes_from_glass_to_opaque(self):
        ladder = self.document["ladder"]
        self.assertEqual([rung["rung"] for rung in ladder], [1, 2, 3, 4])
        self.assertEqual(ladder[0]["blur"], "24px")
        self.assertEqual(ladder[-1]["blur"], "0px")


class NoHardCodedColours(unittest.TestCase):
    """Every surface we own draws from the tokens."""

    def test_only_the_token_file_carries_colours(self):
        offenders = []
        for path in THEME_DIR.rglob("*"):
            if path.is_file() and path.name != "tokens.json":
                text = path.read_text(encoding="utf-8", errors="replace")
                if HEX.search(text) or RGBA.search(text):
                    offenders.append(str(path.relative_to(ROOT)))
        self.assertEqual(offenders, [])


class TypeScale(unittest.TestCase):
    """One family, one scale, in the same unit as the desktop's own setting."""

    def setUp(self):
        self.document = json.loads(TOKENS.read_text(encoding="utf-8"))
        self.scale = self.document["type"]["scale"]

    def test_the_scale_is_in_points_like_the_gnome_setting(self):
        for name, spec in self.scale.items():
            self.assertTrue(spec["size"].endswith("pt"), name)

    def test_the_desktop_font_setting_matches_the_body_style(self):
        override = (ROOT / "mkosi.extra/usr/share/glib-2.0/schemas/99_zient.gschema.override").read_text()
        expected = "%s %s" % (self.document["type"]["family"],
                              self.scale["body"]["size"].replace("pt", ""))
        self.assertIn("font-name='%s'" % expected, override)

    def test_every_style_is_emitted_in_the_stylesheet(self):
        css = (ROOT / "mkosi.extra/etc/gtk-4.0/gtk.css").read_text(encoding="utf-8")
        for name in self.scale:
            self.assertIn(".zient-%s {" % name, css, name)

    def test_no_size_outside_the_scale_is_used_for_text(self):
        css = (ROOT / "mkosi.extra/etc/gtk-4.0/gtk.css").read_text(encoding="utf-8")
        sizes = set(re.findall(r"font-size: ([0-9.]+)pt", css))
        allowed = {spec["size"].replace("pt", "") for spec in self.scale.values()}
        self.assertTrue(sizes <= allowed, "text sizes not in the scale: %s" % (sizes - allowed))


class TheStylesheet(unittest.TestCase):
    """The file the desktop actually loads, generated from the tokens."""

    CSS = ROOT / "mkosi.extra/etc/gtk-4.0/gtk.css"

    def setUp(self):
        import importlib.machinery, importlib.util
        loader = importlib.machinery.SourceFileLoader("theme_build", str(ROOT / "tools/theme-build.py"))
        spec = importlib.util.spec_from_loader("theme_build", loader)
        self.module = importlib.util.module_from_spec(spec)
        loader.exec_module(self.module)

    def test_the_file_on_disk_matches_the_tokens(self):
        document = json.loads(TOKENS.read_text(encoding="utf-8"))
        self.assertEqual(self.CSS.read_text(encoding="utf-8"), self.module.stylesheet(document),
                         "run tools/theme-build.py")

    def test_every_token_is_defined_for_both_modes(self):
        css = self.CSS.read_text(encoding="utf-8")
        document = json.loads(TOKENS.read_text(encoding="utf-8"))
        for mode in ("light", "dark"):
            for name in document["modes"][mode]:
                self.assertIn("@define-color zient-%s-%s" % (mode, name), css, name)

    def test_it_does_not_pretend_gtk_supports_media_queries(self):
        self.assertNotIn("@media", self.CSS.read_text(encoding="utf-8"))

    def test_the_dark_switch_exists(self):
        css = self.CSS.read_text(encoding="utf-8")
        self.assertIn(".zient-dark", css)
        self.assertIn("zient-dark-surface-raised", css)


class TheDocument(unittest.TestCase):
    def test_the_document_covers_what_it_must(self):
        doc = DOC.read_text(encoding="utf-8")
        for section in ("المادة", "الحركة", "ميزانية الأداء", "الوضع الليلي",
                        "فين الشل مش قادر", "شكله رخيص", "الحراس"):
            self.assertIn(section, doc)

    def test_the_unverified_numbers_are_marked_unverified(self):
        doc = DOC.read_text(encoding="utf-8")
        self.assertIn("مش متأكد", doc)
        self.assertGreaterEqual(doc.count("مش متأكد"), 4)

    def test_it_names_what_the_shell_cannot_do_and_what_it_costs(self):
        doc = DOC.read_text(encoding="utf-8")
        self.assertIn("mutter", doc)
        self.assertIn("المستوى التالت", doc)


if __name__ == "__main__":
    unittest.main()
