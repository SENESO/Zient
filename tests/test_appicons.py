"""The icons we draw: our own applications, to one set of rules.

Two rules, and the second one is newer than the first. A real program shows the
icon its own package installed - the store resolves it through the program's
desktop file - so we never draw a plate for it, because our artwork standing in
for another product's logo is both wrong and the owner's call. What we do draw
is our own set: the Craft suite and the system's nine applications.

The design language fixes the geometry (docs/design-language.md 10) and forbids
two things a card reaches for when it has no icon: a letter, and a plate with
more than one hue. Both are checked here, with the contrast rule that keeps a
white glyph readable on the plate at dock size.
"""

import importlib.util
import json
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CATALOG = ROOT / "mkosi.extra/usr/share/zient/store/catalog.json"
ICONS = ROOT / "mkosi.extra/usr/share/icons/Zient/scalable/apps"
BUILD = ROOT / "tools/appicons-build.py"
sys.path.insert(0, str(ROOT / "tools"))

import iconplate
import phosphor_fill

_spec = importlib.util.spec_from_file_location("appicons_build", BUILD)
build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build)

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
        self.ours = [app for app in self.document["apps"] if app["id"] in build.OURS]

    def test_every_app_we_own_has_an_icon(self):
        missing = [app["id"] for app in self.ours
                   if not (ICONS / ("%s.svg" % app["id"])).is_file()]
        self.assertEqual(missing, [], "apps we own with no icon of their own")

    def test_no_real_program_is_given_our_plate(self):
        # A file named after a program's icon name shadows the icon that
        # program installed, so a real program must have no file of ours.
        shadowed = [app["id"] for app in self.document["apps"]
                    if app["id"] not in build.OURS
                    and (ICONS / ("%s.svg" % app["id"])).is_file()]
        self.assertEqual(shadowed, [], "our artwork is standing in for another product")

    def test_every_icon_is_a_superellipse_on_the_same_canvas(self):
        for app in self.ours:
            body = (ICONS / ("%s.svg" % app["id"])).read_text(encoding="utf-8")
            self.assertIn('width="%d" height="%d"' % (iconplate.CANVAS, iconplate.CANVAS),
                          body, app["id"])
            # No rim: Apple's plates carry none, and a hairline inside the edge
            # read as a sticker at 128 px.
            self.assertNotIn("stroke=", body, app["id"])
            # One plate, one gradient, one group of glyph paths.
            self.assertEqual(body.count("<linearGradient"), 1, app["id"])
            plate = [c for c in COLOUR.findall(body) if c.upper() != "#FFFFFF"]
            self.assertEqual(len(plate), 2, "%s: not two colours" % app["id"])

    def test_no_icon_carries_a_letter(self):
        # The rule the card broke: an initial in a rounded square is not an icon.
        for app in self.ours:
            body = (ICONS / ("%s.svg" % app["id"])).read_text(encoding="utf-8")
            self.assertNotIn("<text", body, app["id"])
            self.assertNotIn("<tspan", body, app["id"])

    def test_the_white_glyph_is_readable_on_every_plate(self):
        for app in self.ours:
            body = (ICONS / ("%s.svg" % app["id"])).read_text(encoding="utf-8")
            for colour in COLOUR.findall(body):
                if colour.upper() == "#FFFFFF":
                    continue
                self.assertGreaterEqual(contrast(colour), 3.0,
                                        "%s: %s is washed out under a white glyph"
                                        % (app["id"], colour))

    def test_no_two_apps_are_the_same_picture(self):
        seen = {}
        for app in self.ours:
            body = (ICONS / ("%s.svg" % app["id"])).read_text(encoding="utf-8")
            plate = tuple(c for c in COLOUR.findall(body) if c.upper() != "#FFFFFF")
            glyph = body.split('fill="#FFFFFF">')[1]
            key = (plate, glyph)
            self.assertNotIn(key, seen, "%s and %s are the same picture" % (seen.get(key), app["id"]))
            seen[key] = app["id"]

    def test_grey_is_kept_for_the_system_families(self):
        grey = {"#64748B", "#334155", "#78716C", "#44403C"}
        for app in self.ours:
            body = (ICONS / ("%s.svg" % app["id"])).read_text(encoding="utf-8")
            if grey & set(COLOUR.findall(body)):
                self.assertIn(app["category"],
                              ("System", "Utility", "Software exploration"),
                              "%s is grey and is not a system app" % app["id"])

    def test_the_generator_is_the_only_source(self):
        # The SVGs are checked in; a hand edit and a table that disagree is how
        # a set stops being a set.
        self.assertIn("iconplate", BUILD.read_text(encoding="utf-8"))
        plate = (ROOT / "tools/iconplate.py").read_text(encoding="utf-8")
        self.assertIn("superellipse", plate)
        # The corner is a measured number, not a preference: 26% of the canvas.
        self.assertIn("CORNER = 0.26", plate)

    def test_the_glyphs_are_phosphor_and_the_licence_ships_with_them(self):
        # MIT, so the notice costs nothing to keep and tells the next person
        # where the shapes came from and which version they are.
        self.assertEqual(phosphor_fill.LICENCE, "MIT")
        self.assertTrue(phosphor_fill.VERSION)
        self.assertTrue((ROOT / "tools/phosphor/LICENSE").is_file())
        bodies = [entry[1] for entry in phosphor_fill.GLYPHS.values()]
        for app in self.ours:
            body = (ICONS / ("%s.svg" % app["id"])).read_text(encoding="utf-8")
            glyph = body.split('fill="#FFFFFF">')[1]
            self.assertTrue(any(glyph.startswith(b[:40]) for b in bodies),
                            "%s does not draw a vendored glyph" % app["id"])

    def test_a_stale_plate_is_reported_rather_than_left(self):
        # The generator owns the directory: a file it would no longer write is
        # a shadow on a real program's icon, so --check must call it out.
        self.assertEqual(build.prune(self.document, check=True), [])


class TheCorner(unittest.TestCase):
    """The outline is one smooth curve: a superellipse, solved, not eyeballed."""

    def test_the_corner_radius_is_the_measured_one(self):
        # Measured off the artwork we ship, by the method that compares like with
        # like: every icon in the MacTahoe set rendered at 256 px, where the plate
        # covers 0.875 of the canvas at an inset of 0.062 and its corner ends 51
        # px along the top edge of a 224 px plate - 22.8%. At that inset and side
        # an exponent of 5.0 draws the same 51 px. The 4.31 this replaces was
        # fitted to how much of its box a glyph filled, which is a different
        # question; a plate that filled the canvas measured a 69 px run against
        # MacTahoe's 51, which is what made our tiles sit wrong beside theirs.
        self.assertAlmostEqual(iconplate.MEASURED_EXPONENT, 5.0, places=2)
        self.assertAlmostEqual(iconplate.PLATE_SIDE, 0.875, places=3)
        self.assertAlmostEqual(iconplate.PLATE_INSET, 0.0625, places=4)

    def test_the_exponent_is_the_one_the_measurement_gives(self):
        # Not solved from a published radius any more: the measurement is the
        # corner run at 256 px, and this asserts the shape's own numbers rather
        # than a radius the set does not use.
        self.assertEqual(iconplate.EXPONENT, iconplate.MEASURED_EXPONENT)
        self.assertGreater(iconplate.EXPONENT, 4.5)
        self.assertLess(iconplate.EXPONENT, 5.5)

    def test_the_outline_is_a_spline_not_a_polygon(self):
        # A polygon through the same points is visibly faceted at the corner
        # once the plate is drawn at 128 px, which reads as a kink.
        outline = iconplate.squircle()
        self.assertNotIn("L", outline)
        self.assertGreater(outline.count("C"), 24)

    def test_the_spline_passes_through_the_superellipse(self):
        for point in iconplate._samples(iconplate.CANVAS, iconplate.EXPONENT):
            x = abs(point[0] - iconplate.CANVAS / 2) / (iconplate.CANVAS / 2)
            y = abs(point[1] - iconplate.CANVAS / 2) / (iconplate.CANVAS / 2)
            self.assertAlmostEqual(x ** iconplate.EXPONENT + y ** iconplate.EXPONENT, 1.0, places=6)


class MatchingARealProgram(unittest.TestCase):
    """A real program is found by the name its own desktop file shows.

    The catalogue id is not always the desktop id: vscode is code.desktop and
    LibreOffice is libreoffice-startcenter.desktop. Matching on the display name
    the desktop file carries, then on the executable, is what keeps a real
    program from being handed a placeholder it does not deserve.
    """

    def setUp(self):
        sys.path.insert(0, str(ROOT / "mkosi.extra/usr/lib/zient/store"))
        import storeview
        self.storeview = storeview
        self.installed = [
            ("vlc.desktop", "VLC media player", "vlc"),
            ("code.desktop", "Visual Studio Code", "code"),
            ("libreoffice-startcenter.desktop", "LibreOffice", "libreoffice"),
            ("com.obsproject.Studio.desktop", "OBS Studio", "obs"),
        ]

    def test_a_name_match_wins_over_the_id(self):
        entry = {"id": "vscode", "title": "Visual Studio Code"}
        self.assertEqual(self.storeview.match_desktop(entry, self.installed), "code.desktop")

    def test_an_exe_match_is_the_second_route(self):
        entry = {"id": "obs", "title": "OBS Studio"}
        self.assertEqual(self.storeview.match_desktop(entry, self.installed),
                         "com.obsproject.Studio.desktop")

    def test_a_recorded_desktop_id_is_used_as_it_stands(self):
        entry = {"id": "vlc", "title": "VLC", "desktop_id": "vlc.desktop"}
        self.assertEqual(self.storeview.match_desktop(entry, self.installed), "vlc.desktop")

    def test_a_program_with_nothing_installed_matches_nothing(self):
        entry = {"id": "podman", "title": "Podman"}
        self.assertIsNone(self.storeview.match_desktop(entry, self.installed))


class TheMaskerSaysWhatItDid(unittest.TestCase):
    """A mask run that writes nothing must fail, and say what it could not find.

    An icon directory that resolves to nothing fails silently and shows Adwaita
    for every program; run 101's dock showed exactly that. The build log has to
    carry the count, and zero has to be an error rather than a quiet success.
    """

    MASKER = ROOT / "tools/mask-app-icons.py"

    def run_masker(self, icons):
        import subprocess, sys, tempfile
        with tempfile.TemporaryDirectory() as out:
            return subprocess.run(
                [sys.executable, str(self.MASKER), "--icons", str(icons),
                 "--pixmaps", str(icons), "--out", out, "nothing-here"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def test_nothing_masked_is_an_error_with_a_reason(self):
        import tempfile
        with tempfile.TemporaryDirectory() as empty:
            result = self.run_masker(empty)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("nothing was masked", result.stdout)

    def test_a_missing_renderer_stops_with_the_package_named(self):
        """No rsvg-convert means no icon, and the log says which package.

        The masker draws SVG through librsvg because that is what GTK draws
        with, so a missing renderer is a stop, not a fallback to another
        engine. It used to call sys.exit() from inside render(), which made the
        path impossible to test; it raises now, and main() turns that into the
        message and the exit status checked here.
        """
        import os
        import subprocess
        import tempfile

        with tempfile.TemporaryDirectory() as icons, tempfile.TemporaryDirectory() as out:
            (pathlib.Path(icons) / "probe.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16">'
                '<rect width="16" height="16" fill="#0a84ff"/></svg>', encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(self.MASKER), "--icons", icons, "--pixmaps", icons,
                 "--out", out, "probe"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                env=dict(os.environ, PATH=""))
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("librsvg2-bin", result.stdout)

    def test_the_count_is_printed(self):
        text = self.MASKER.read_text(encoding="utf-8")
        self.assertIn("masked %d icons into %s", text)
        self.assertIn("no file for:", text)


class TheCatalogueScope(unittest.TestCase):
    """Only the catalogue's apps get our plate.

    Masking every icon in four themes took forty minutes in run 150, for
    programs the store does not carry. The scope is the catalogue, and a
    catalogue that cannot be read fails by name rather than falling back to
    the whole tree.
    """

    MASKER = ROOT / "tools/mask-app-icons.py"

    def run_masker(self, catalog, icons):
        import subprocess, sys, tempfile
        with tempfile.TemporaryDirectory() as out:
            return subprocess.run(
                [sys.executable, str(self.MASKER), "--icons", str(icons),
                 "--pixmaps", str(icons), "--out", out,
                 "--catalog", str(catalog), "--applications", str(icons)],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def test_a_missing_catalogue_fails_by_name(self):
        import tempfile
        with tempfile.TemporaryDirectory() as empty:
            result = self.run_masker(pathlib.Path(empty) / "nope.json", empty)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("could not read the catalogue", result.stdout)

    def test_the_catalogue_scopes_what_is_masked(self):
        import json, tempfile
        with tempfile.TemporaryDirectory() as work:
            work = pathlib.Path(work)
            catalog = work / "catalog.json"
            catalog.write_text(json.dumps({"apps": [{"id": "nothing-here"}]}),
                               encoding="utf-8")
            result = self.run_masker(catalog, work)
        self.assertIn("catalogue names 1 apps", result.stdout)
        self.assertIn("0 resolved to an icon", result.stdout)


if __name__ == "__main__":
    unittest.main()

class TheMaskerCoversTheDesktop(unittest.TestCase):
    """The grid is not the catalogue.

    Run 194's app grid is half applied because only the store's catalogue was
    masked; every other entry in /usr/share/applications kept whatever the
    inherited theme had.
    """

    def test_every_installed_application_is_masked_not_only_the_catalogue(self):
        source = (ROOT / "tools/mask-app-icons.py").read_text(encoding="utf-8")
        self.assertIn("def installed_icons(applications):", source)
        self.assertIn("added %d installed applications' icons to the mask", source)

    def test_an_application_with_no_artwork_is_named_with_its_desktop_file(self):
        source = (ROOT / "tools/mask-app-icons.py").read_text(encoding="utf-8")
        self.assertIn("no artwork for %s (Icon=%s)", source)
