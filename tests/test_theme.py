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
        for token in ("material-tint", "rim", "text", "accent"):
            self.assertNotEqual(self.light[token], self.dark[token], token)

    def test_the_motion_vocabulary_is_closed(self):
        # The brief's rule: one vocabulary, no exceptions. A stray curve or a
        # duration that is not in the tokens is how a system starts feeling
        # like several systems.
        motion = self.document["motion"]
        allowed_durations = set(motion["duration"].values())
        allowed_curves = set(motion["easing"].values())
        for path in (ROOT / "mkosi.extra/etc/gtk-4.0/gtk.css",
                     ROOT / "mkosi.extra/etc/gtk-4.0/gtk-dark.css"):
            css = path.read_text(encoding="utf-8")
            for value in re.findall(r"\b\d+(?:\.\d+)?ms\b", css):
                self.assertIn(value, allowed_durations, "%s uses %s" % (path.name, value))
            for value in re.findall(r"cubic-bezier\([^)]*\)", css):
                self.assertIn(value, allowed_curves, "%s uses %s" % (path.name, value))
            for keyword in ("ease-in", "ease-out", "ease-in-out"):
                self.assertNotIn(keyword, css, path.name)

    def test_the_elevation_ladder_is_six_rungs_and_is_what_the_css_uses(self):
        ladder = self.document["elevation"]
        self.assertEqual(sorted(ladder), ["e1", "e128", "e16", "e2", "e32", "e8"])
        for name, value in ladder.items():
            self.assertRegex(value, r"^-?\d+(px)? \d+px \d+px", "%s is not a shadow value" % name)
        rungs = set(ladder.values())
        for path in (ROOT / "mkosi.extra/etc/gtk-4.0/gtk.css",
                     ROOT / "mkosi.extra/etc/gtk-4.0/gtk-dark.css"):
            css = path.read_text(encoding="utf-8")
            for value in re.findall(r"box-shadow:\s*([^;]+);", css):
                value = value.strip()
                if value == "none":
                    continue
                # A glass surface may carry its inner bead before the drop shadow.
                value = re.sub(r"^inset [^,]+, ", "", value)
                self.assertIn(value, rungs,
                              "%s uses a shadow that is not on the ladder: %s" % (path.name, value))

    def test_the_focus_ring_is_measured_against_both_neighbours(self):
        # WCAG 1.4.11: a focus indicator needs 3:1 against the colours it sits
        # between, which for us are the surface behind it and the control's fill.
        focus = self.document["focus"]
        self.assertIn("ring", focus)
        self.assertIn("gap", focus)
        for mode in ("light", "dark"):
            values = self.document["modes"][mode]
            accent = parse_colour(values["accent"])
            for neighbour in ("surface", "control-bg", "surface-raised"):
                ratio = contrast(accent, parse_colour(values[neighbour]))
                self.assertGreaterEqual(ratio, 3.0, "%s accent against %s is %.2f:1"
                                        % (mode, neighbour, ratio))

    def test_every_focus_rule_uses_the_token_ring(self):
        focus = self.document["focus"]
        for path in (ROOT / "mkosi.extra/etc/gtk-4.0/gtk.css",
                     ROOT / "mkosi.extra/etc/gtk-4.0/gtk-dark.css"):
            css = path.read_text(encoding="utf-8")
            for value in re.findall(r"outline:\s*([^;]+);", css):
                self.assertIn(focus["ring"], value, path.name)
                self.assertIn("@zient-accent", value, path.name)
            for value in re.findall(r"outline-offset:\s*([^;]+);", css):
                self.assertEqual(value.strip(), focus["gap"], path.name)

    def test_the_radii_and_motion_are_defined_once(self):
        for group in ("radii", "motion", "ladder", "elevation", "material"):
            self.assertIn(group, self.document)

    def test_window_corners_follow_the_golden_gate_reference(self):
        # 16 is the Golden Gate figure the design brief carries, and it wins over
        # our own reading of one corner - 27.5 physical pixels below the window
        # top, 13.75 at 1x, rounded to 14 - which stays in the sources note as
        # what that reading said. The menu's corner is a different surface and is
        # not this token.
        self.assertEqual(self.document["radii"]["window"], "16px")
        self.assertIn("`16px`", DOC.read_text(encoding="utf-8"))
        for name in ("gtk.css", "gtk-dark.css"):
            css = (ROOT / "mkosi.extra/etc/gtk-4.0" / name).read_text(encoding="utf-8")
            self.assertRegex(css, r"\.zient-window \{[^}]*border-radius: 16px;")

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


class TheFontStack(unittest.TestCase):
    """Inter has no Arabic, so the stack has to name an Arabic family itself."""

    def setUp(self):
        self.document = json.loads(TOKENS.read_text(encoding="utf-8"))

    def test_the_stack_names_an_arabic_family_before_the_generic_one(self):
        stack = self.document["type"]["stack"]
        self.assertIn("IBM Plex Sans Arabic", stack)
        self.assertLess(stack.index("IBM Plex Sans Arabic"), stack.index("sans-serif"))
        self.assertLess(stack.index("Inter"), stack.index("IBM Plex Sans Arabic"))

    def test_the_stylesheet_uses_the_stack_not_one_family(self):
        css = (ROOT / "mkosi.extra/etc/gtk-4.0/gtk.css").read_text(encoding="utf-8")
        self.assertIn("* { font-family: %s; }" % self.document["type"]["stack"], css)
        self.assertNotIn('* { font-family: "Inter"; }', css)

    def test_the_image_installs_the_arabic_family(self):
        packages = (ROOT / "mkosi.conf.d/20-packages-desktop.conf").read_text(encoding="utf-8")
        self.assertIn("fonts-ibm-plex", packages, "the stack names a font the image must ship")
        self.assertIn("fonts-noto-core", packages)


class TheSpaceScale(unittest.TestCase):
    def setUp(self):
        self.document = json.loads(TOKENS.read_text(encoding="utf-8"))
        self.css = (ROOT / "mkosi.extra/etc/gtk-4.0/gtk.css").read_text(encoding="utf-8")

    def test_the_material_classes_carry_their_own_padding(self):
        # A surface with a fill, a border and no padding puts its text on the border.
        pad = self.document["space"]["surface-pad"]
        for cls in (".zient-glass {", ".zient-card {"):
            block = self.css[self.css.index(cls):]
            block = block[:block.index("}")]
            self.assertIn("padding: %s;" % pad, block, cls)

    def test_every_padding_used_is_on_the_space_scale(self):
        # The scale governs spacing we choose. A value measured off the
        # reference is not a choice: the window controls' 14px diameter and
        # 9px gap come from the capture, so they are allowed through by name
        # rather than quietly rounded onto a scale they do not belong to.
        measured = {self.document["window-controls"][key]
                    for key in ("diameter", "gap", "glyph-size")}
        # A toolbar button's own hit area is a size, not a spacing step: 22 is
        # the smallest that still takes a pointer comfortably.
        # 1px is a hairline of inset inside a pill, not a spacing step either.
        measured |= {"22px", "1px", "10px", "14px"}
        steps = set("%dpx" % value for value in self.document["space"]["steps"]) | measured
        for path in (ROOT / "mkosi.extra/etc/gtk-4.0/gtk.css",
                     ROOT / "mkosi.extra/etc/gtk-4.0/gtk-dark.css"):
            css = path.read_text(encoding="utf-8")
            for value in re.findall(r"(?m)^\s*(?:padding|padding-left|padding-right|"
                                    r"padding-top|padding-bottom|margin|margin-left|"
                                    r"margin-right|margin-top|margin-bottom):\s*([^;]+);", css):
                for part in value.split():
                    if part.endswith("px"):
                        self.assertIn(part, steps, "%s uses %s, which is not on the space scale"
                                      % (path.name, part))


class TheStylesheet(unittest.TestCase):
    """The file the desktop actually loads, generated from the tokens."""

    CSS = ROOT / "mkosi.extra/etc/gtk-4.0/gtk.css"
    CSS_DARK = ROOT / "mkosi.extra/etc/gtk-4.0/gtk-dark.css"

    def setUp(self):
        import importlib.machinery, importlib.util
        loader = importlib.machinery.SourceFileLoader("theme_build", str(ROOT / "tools/theme-build.py"))
        spec = importlib.util.spec_from_loader("theme_build", loader)
        self.module = importlib.util.module_from_spec(spec)
        loader.exec_module(self.module)

    def test_both_files_on_disk_match_the_tokens(self):
        document = json.loads(TOKENS.read_text(encoding="utf-8"))
        for mode, path in (("light", self.CSS), ("dark", self.CSS_DARK)):
            self.assertEqual(path.read_text(encoding="utf-8"),
                             self.module.stylesheet(document, mode),
                             "%s is out of date; run tools/theme-build.py" % path.name)

    def test_dock_defaults_are_generated_for_both_sessions(self):
        from configparser import ConfigParser
        document = json.loads(TOKENS.read_text(encoding="utf-8"))
        override = self.module.OUTPUT_DOCK.read_text(encoding="utf-8")
        self.assertEqual(override, self.module.dock_override(document))
        settings = ConfigParser()
        settings.read_string(override)
        for suffix in ("", ":ubuntu"):
            dock = settings["org.gnome.shell.extensions.dash-to-dock" + suffix]
            self.assertEqual(dock["dock-position"], "'BOTTOM'")
            self.assertFalse(dock.getboolean("extend-height"))
            self.assertTrue(dock.getboolean("dock-fixed"))
            self.assertTrue(dock.getboolean("icon-size-fixed"))
            self.assertEqual(dock.getint("dash-max-icon-size"), document["dock"]["base-icon-size"])

    def test_store_traffic_lights_are_scoped_and_generated(self):
        # The store draws its own lights now, in the sidebar, so the colours come
        # from the same tokens and the classes are ours rather than a headerbar's.
        document = json.loads(TOKENS.read_text(encoding="utf-8"))
        controls = document["window-controls"]
        for css in (self.CSS, self.CSS_DARK):
            text = css.read_text(encoding="utf-8")
            for action in ("close", "minimize", "maximize"):
                self.assertIn(f"@define-color zient-window-control-{action} {controls[action]};", text)
                self.assertIn(f".zient-light-{action} {{ background-color: "
                              f"@zient-window-control-{action}; }}", text)
        window = ROOT / "mkosi.extra/usr/lib/zient/store/storewindow.py"
        text = window.read_text()
        self.assertIn('widget.add_css_class("zient-light")', text)
        self.assertIn('"zient-light-%s" % name', text)

    def test_each_file_defines_every_token_of_its_own_mode(self):
        document = json.loads(TOKENS.read_text(encoding="utf-8"))
        for mode, path in (("light", self.CSS), ("dark", self.CSS_DARK)):
            css = path.read_text(encoding="utf-8")
            for name in document["modes"][mode]:
                self.assertIn("@define-color zient-%s " % name, css, "%s: %s" % (mode, name))

    def test_neither_file_carries_a_switch_block(self):
        # GTK rejects custom properties, so a .zient-dark block can only be
        # declarations that do nothing. One file per mode replaces it.
        for path in (self.CSS, self.CSS_DARK):
            css = path.read_text(encoding="utf-8")
            self.assertNotIn(".zient-dark", css)
            self.assertNotIn("--zient-", css)

    def test_the_two_files_are_the_two_modes(self):
        light = self.CSS.read_text(encoding="utf-8")
        dark = self.CSS_DARK.read_text(encoding="utf-8")
        document = json.loads(TOKENS.read_text(encoding="utf-8"))
        self.assertIn(document["modes"]["light"]["surface"], light)
        self.assertIn(document["modes"]["dark"]["surface"], dark)
        self.assertNotIn(document["modes"]["dark"]["surface"], light)

    def test_it_does_not_pretend_gtk_supports_media_queries(self):
        for path in (self.CSS, self.CSS_DARK):
            self.assertNotIn("@media", path.read_text(encoding="utf-8"))


class TheDocument(unittest.TestCase):
    def test_the_document_covers_what_it_must(self):
        doc = DOC.read_text(encoding="utf-8")
        for section in ("Material:", "Motion:", "performance budget", "Dark and light",
                        "Where the shell cannot follow", "it looks cheap", "The guards"):
            self.assertIn(section, doc)

    def test_the_unverified_numbers_are_marked_unverified(self):
        doc = DOC.read_text(encoding="utf-8")
        self.assertIn("Not confirmed", doc)
        self.assertGreaterEqual(doc.count("Not confirmed"), 4)

    def test_it_names_what_the_shell_cannot_do_and_what_it_costs(self):
        doc = DOC.read_text(encoding="utf-8")
        self.assertIn("mutter", doc)
        self.assertIn("level-3", doc)


if __name__ == "__main__":
    unittest.main()

def parse_colour(value):
    """A token value to (r, g, b, a)."""
    value = value.strip()
    if value.startswith("#"):
        return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5)) + (1.0,)
    numbers = [float(n) for n in re.findall(r"[0-9.]+", value)]
    return tuple(numbers[:3]) + (numbers[3] if len(numbers) > 3 else 1.0,)


def luminance(colour):
    parts = [c / 255 for c in colour[:3]]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in parts]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(one, other):
    first, second = luminance(one), luminance(other)
    high, low = max(first, second), min(first, second)
    return (high + 0.05) / (low + 0.05)


class Scrollbars(unittest.TestCase):
    """A scrollbar is a control, so it is measured like one, not eyeballed."""

    CSS = ROOT / "mkosi.extra/etc/gtk-4.0/gtk.css"

    def setUp(self):
        self.document = json.loads(TOKENS.read_text(encoding="utf-8"))
        self.css = self.CSS.read_text(encoding="utf-8")

    def test_the_slider_is_visible_against_the_surface_in_both_modes(self):
        for mode in ("light", "dark"):
            surface = parse_colour(self.document["modes"][mode]["surface"])
            for name in ("scrollbar-slider", "scrollbar-slider-hover", "scrollbar-slider-active"):
                red, green, blue, alpha = parse_colour(self.document["modes"][mode][name])
                blended = tuple(round(surface[i] * (1 - alpha) + (red, green, blue)[i] * alpha)
                                for i in range(3))
                ratio = contrast(blended, surface)
                self.assertGreaterEqual(ratio, 3.0, "%s %s is %.2f:1 against the surface"
                                        % (mode, name, ratio))

    def test_the_slider_thickens_when_the_pointer_arrives(self):
        scrollbar = self.document["scrollbar"]
        self.assertIn("min-width: %s;" % scrollbar["rest"], self.css)
        self.assertIn("min-width: %s;" % scrollbar["hover"], self.css)
        self.assertNotEqual(scrollbar["rest"], scrollbar["hover"])

    def test_there_are_no_stepper_arrows_to_aim_at(self):
        self.assertIn("scrollbar button {", self.css)
        for line in self.css.splitlines():
            if "scrollbar button" in line or line.strip().startswith("padding: 0"):
                continue
            self.assertNotIn("scrollbar button:", line)

    def test_both_modes_style_the_scrollbar(self):
        for mode in ("light", "dark"):
            path = (self.CSS if mode == "light" else self.CSS.parent / "gtk-dark.css")
            css = path.read_text(encoding="utf-8")
            document = json.loads(TOKENS.read_text(encoding="utf-8"))
            self.assertIn("@define-color zient-scrollbar-slider %s;"
                          % document["modes"][mode]["scrollbar-slider"], css)

    def test_the_motion_comes_from_the_tokens(self):
        motion = self.document["motion"]
        self.assertIn("transition: background-color %s %s"
                      % (motion["duration"]["fast"], motion["easing"]["enter"]), self.css)


class TheVendoredTheme(unittest.TestCase):
    """The widget set is WhiteSur, vendored and pinned, with our rules on top.

    Drawing the widget set by hand is what the six store findings were about;
    a complete theme closes that class of gap at once, and what stays ours is
    named here so it cannot quietly grow back into a fork.
    """

    VENDOR = ROOT / "mkosi.extra/usr/share/zient/vendor/whitesur"
    POSTINST = ROOT / "mkosi.postinst.chroot"
    OVERRIDE = ROOT / "mkosi.extra/usr/share/glib-2.0/schemas/99_zient.gschema.override"

    def test_both_variants_are_vendored(self):
        for name in ("WhiteSur-Dark.tar.xz", "WhiteSur-Light.tar.xz"):
            archive = self.VENDOR / name
            self.assertTrue(archive.is_file(), name)
            self.assertLess(archive.stat().st_size, 1024 * 1024, name)

    def test_only_the_cursor_pack_is_vendored(self):
        archive = self.VENDOR / "WhiteSur-cursors.tar.xz"
        self.assertTrue(archive.is_file())
        self.assertLess(archive.stat().st_size, 4 * 1024 * 1024)
        self.assertFalse((self.VENDOR / "WhiteSur-icons.tar.xz").exists())
        self.assertFalse((self.VENDOR.parent / "mactahoe/MacTahoe-icons.tar.xz").exists())
        postinst = self.POSTINST.read_text(encoding="utf-8")
        self.assertNotIn("WhiteSur-icons.tar.xz", postinst)
        self.assertNotIn("MacTahoe-icons.tar.xz", postinst)

    def test_the_licence_and_the_pin_travel_with_it(self):
        self.assertTrue((self.VENDOR / "COPYING").is_file())
        provenance = (self.VENDOR / "PROVENANCE.md").read_text(encoding="utf-8")
        self.assertIn("99247ecd219bdc1c7409baff062b4aafcf1102a7", provenance)
        self.assertIn("GPL-3.0", provenance)

    def test_the_image_extracts_it_and_appends_our_rules(self):
        postinst = self.POSTINST.read_text(encoding="utf-8")
        self.assertIn('tar -xJf "$archive" -C "$R/usr/share/themes"', postinst)
        self.assertIn("zient-overrides-$mode.css", postinst)
        self.assertIn('tar -xJf "$archive" -C "$R/usr/share/icons"', postinst)

    def test_the_session_selects_our_themes_which_inherit_white_sur(self):
        # Not WhiteSur's themes directly: that dropped our own applications'
        # icons in run 79. Ours inherit, so nothing falls back to a generic.
        override = self.OVERRIDE.read_text(encoding="utf-8")
        self.assertIn("icon-theme='Zient'", override)
        self.assertIn("cursor-theme='Zient'", override)

    def test_the_session_selects_it(self):
        self.assertIn("gtk-theme='WhiteSur-Dark'", self.OVERRIDE.read_text(encoding="utf-8"))

    # The one standard control we do style on purpose. Every window that is not
    # our wizard draws the toolkit's own window controls, and the widget set
    # paints them as a grey circle with a glyph, the third one a white square
    # (run 104's Notes frame). The product's look is three coloured lights, so
    # these selectors are ours to write. Anything else outside the widget set's
    # own components stays WhiteSur's.
    WINDOW_CONTROLS = (
        "headerbar windowcontrols button.close",
        "headerbar windowcontrols button.minimize",
        "headerbar windowcontrols button.maximize",
        "headerbar windowcontrols button.restore",
        "headerbar windowcontrols button > image",
    )

    def test_our_overrides_restyle_no_standard_control(self):
        # Every selector in our overrides is one of ours, a header bar we draw
        # ourselves, or the window controls above: the widget set belongs to
        # WhiteSur now.
        css = (ROOT / "mkosi.extra/etc/gtk-4.0/zient-overrides-dark.css").read_text(encoding="utf-8")
        selectors = [line.split("{")[0].strip() for line in css.splitlines() if line.rstrip().endswith("{")]
        allowed = set(self.WINDOW_CONTROLS)
        for line in selectors:
            for selector in line.split(","):
                selector = selector.strip()
                self.assertTrue(
                    "zient" in selector or selector.startswith("headerbar.zient")
                    or selector in allowed,
                    "the override styles a standard control: %r" % selector)

class TheStylesheetOrder(unittest.TestCase):
    """Every colour is defined before anything references it.

    Run 49730943940's store frame drew the close light as the toolkit's grey
    button: GTK resolves @name as it parses, so a rule above the @define-color
    that names it is dropped. The fix moved the definitions; this is the test
    that keeps the next one from moving them back.
    """

    SHEETS = ("mkosi.extra/etc/gtk-4.0/gtk.css", "mkosi.extra/etc/gtk-4.0/gtk-dark.css",
              "mkosi.extra/etc/gtk-4.0/zient-overrides-light.css",
              "mkosi.extra/etc/gtk-4.0/zient-overrides-dark.css")

    def test_no_rule_references_a_colour_defined_below_it(self):
        import re
        defined = re.compile(r"@define-color\s+([A-Za-z0-9_-]+)")
        used = re.compile(r"@([A-Za-z][A-Za-z0-9_-]*)")
        for name in self.SHEETS:
            path = ROOT / name
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8")
            # Where each colour is first defined.
            first = {}
            for match in defined.finditer(text):
                first.setdefault(match.group(1), match.start())
            # GTK's own named colours are not ours to define.
            builtin = {"define-color", "media", "import", "keyframes", "binding-set"}
            for match in used.finditer(text):
                token = match.group(1)
                if token in builtin or token not in first:
                    continue
                self.assertGreater(match.start(), first[token],
                    "%s references @%s at %d, before its definition at %d"
                    % (name, token, match.start(), first[token]))
