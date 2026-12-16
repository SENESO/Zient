"""The wallpapers, and the two keys that make one real.

The defect this closes: the wallpaper could not be changed without an app,
because nothing offered the files that were already on disk. So these tests
check the offering (the properties file Settings reads) and the one-step route
(the command), and that a change sets both the light and the dark key.
"""

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXTRA = ROOT / "mkosi.extra"
DIR = EXTRA / "usr/share/backgrounds/zient"
PROPS = EXTRA / "usr/share/gnome-background-properties/zient.xml"
CLI = EXTRA / "usr/lib/zient/wallpaper/zient-wallpaper"

sys.path.insert(0, str(EXTRA / "usr/lib/zient/wallpaper"))
import zientwallpaper as wallpaper  # noqa: E402


class Shipped(unittest.TestCase):
    def test_every_wallpaper_in_the_properties_file_exists(self):
        listed = re.findall(r"<filename>([^<]+)</filename>", PROPS.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(listed), 3)
        for path in listed:
            self.assertTrue((EXTRA / path.lstrip("/")).is_file(), path)

    def test_every_wallpaper_on_disk_is_offered(self):
        offered = set(re.findall(r"<filename>([^<]+)</filename>", PROPS.read_text(encoding="utf-8")))
        for path in list(DIR.glob("*.png")):
            # default.png is the fallback the session draws before a wallpaper
            # is chosen; it is deliberately not in the offered list.
            if path.stem.endswith("-1440p") or path.name == "default.png":
                continue
            self.assertIn("/usr/share/backgrounds/zient/%s" % path.name, offered,
                          "%s is on disk and nothing offers it" % path.name)

    def test_both_resolutions_are_shipped(self):
        for name in ("midnight", "dawn", "dune"):
            self.assertTrue((DIR / ("%s.png" % name)).is_file())
            self.assertTrue((DIR / ("%s-2x.png" % name)).is_file())

    def test_the_vendored_wallpaper_is_the_size_it_claims(self):
        # MacTahoe's own wallpaper, vendored byte for byte (vendor/mactahoe,
        # GPL-3.0). It is a photograph, so it stays a JPEG rather than the PNG
        # the generated ramps are: re-encoding it would only make it larger.
        from PIL import Image
        for name in ("mactahoe-day.jpeg", "mactahoe-night.jpeg"):
            with Image.open(DIR / name) as image:
                self.assertEqual(image.size, (3840, 2160), name)

    def test_the_desktop_starts_on_a_wallpaper_the_picker_offers(self):
        override = (EXTRA / "usr/share/glib-2.0/schemas/99_zient.gschema.override").read_text()
        offered = set(re.findall(r"<filename>([^<]+)</filename>", PROPS.read_text(encoding="utf-8")))
        for key in ("picture-uri", "picture-uri-dark"):
            uri = re.search(r"%s='file://([^']+)'" % key, override).group(1)
            self.assertIn(uri, offered, "%s points at a wallpaper nothing offers" % key)

    def test_the_wallpapers_are_a_usable_size(self):
        # Rendered at the screen's own size and at 2x for a HiDPI screen, and
        # PNG rather than JPEG: a lossless file at the size it is drawn at is
        # what keeps a smooth ramp smooth once the compositor scales it.
        from PIL import Image
        for path in DIR.glob("*.png"):
            if path.name == "default.png":
                continue
            with Image.open(path) as image:
                if path.stem.endswith("-2x"):
                    self.assertGreaterEqual(image.size[0], 2560, path.name)
                    self.assertGreaterEqual(image.size[1], 1600, path.name)
                else:
                    self.assertGreaterEqual(image.size[0], 1280, path.name)
                    self.assertGreaterEqual(image.size[1], 800, path.name)


class Catalogue(unittest.TestCase):
    def test_the_names_are_the_friendly_ones(self):
        names = {entry["name"]: entry["title"] for entry in wallpaper.catalogue(DIR)}
        self.assertEqual(names["midnight"], "Midnight")
        self.assertNotIn("default", names)

    def test_an_unknown_name_says_so(self):
        with self.assertRaises(KeyError):
            wallpaper.find("nothing", DIR)

    def test_next_wraps_around(self):
        order = [entry["name"] for entry in wallpaper.catalogue(DIR)]
        self.assertEqual(wallpaper.next_name(order[-1], DIR), order[0])
        self.assertEqual(wallpaper.next_name(order[0], DIR), order[1])


class Changing(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.bin = Path(self.tmp.name)
        self.calls = self.bin / "calls"
        gsettings = self.bin / "gsettings"
        gsettings.write_text('#!/bin/sh\necho "$@" >> "%s"\n'
                             'if [ "$1" = get ]; then echo "\'file://%s/midnight.png\'"; fi\n'
                             % (self.calls, DIR))
        gsettings.chmod(0o755)
        self.env = dict(os.environ, PATH="%s:%s" % (self.bin, os.environ.get("PATH", "")))

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(CLI)] + list(args), env=self.env,
                              capture_output=True, text=True)

    def test_setting_a_wallpaper_sets_the_light_and_the_dark_key(self):
        result = self.run_cli("set", "dawn")
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.calls.read_text()
        self.assertIn("picture-uri file://", calls)
        self.assertIn("picture-uri-dark file://", calls)
        self.assertIn("dawn.png", calls.split("picture-uri ")[1])

    def test_next_moves_to_the_following_one(self):
        result = self.run_cli("next")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("dawn.png", self.calls.read_text())

    def test_an_unknown_wallpaper_is_refused(self):
        result = self.run_cli("set", "nothing")
        self.assertEqual(result.returncode, 1)
        self.assertIn("no wallpaper", result.stderr)

    def test_list_shows_the_three(self):
        result = self.run_cli("list")
        for name in ("midnight", "dawn", "dune"):
            self.assertIn(name, result.stdout)


if __name__ == "__main__":
    unittest.main()
