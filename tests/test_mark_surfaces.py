"""One mark, every surface it appears on.

The mark used to exist in four places: a hand-drawn master in branding/logo, a
copy in pixmaps, the generated icon in hicolor, and a set of PNGs made by hand
from a list of magick commands in branding/README.md. They drifted, and the mark
a person saw at boot was not the mark in the dock.

These tests hold the line: the generator is the only source, both masters are
its output, and every committed PNG is the size its surface declares and is
painted from the mark's own colours. The last part is what catches a stale file
left behind by the old artwork.
"""

import importlib.util
import struct
import sys
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXTRA = ROOT / "mkosi.extra"

sys.path.insert(0, str(ROOT / "tools"))
_spec = importlib.util.spec_from_file_location("icons_build", ROOT / "tools/icons-build.py")
icons_build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(icons_build)

# The colours of the artwork this set replaced. A file still painted with them
# was rendered from the old master, whatever its name says.
OLD_INK = (0x0B, 0x0E, 0x17)
OLD_ACCENT = (0x4C, 0x8D, 0xFF)
# The tile's top and bottom stops, from the app icon table.
TILE_TOP = (0x2B, 0x3A, 0x67)


def read_png(path):
    """Decode an 8-bit RGB or RGBA PNG. Standard library only."""
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise AssertionError("%s is not a PNG" % path)
    pos = 8
    header = None
    compressed = b""
    while pos < len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        kind = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            header = chunk
        elif kind == b"IDAT":
            compressed += chunk
        elif kind == b"IEND":
            break
    if header is None:
        raise AssertionError("%s has no IHDR" % path)
    width, height, depth, colour = struct.unpack(">IIBB", header[:10])
    if depth != 8 or colour not in (2, 6):
        raise AssertionError("%s is depth %d colour %d, expected 8-bit RGB or RGBA" % (path, depth, colour))
    channels = 4 if colour == 6 else 3
    raw = zlib.decompress(compressed)
    stride = width * channels
    rows = []
    previous = bytearray(stride)
    offset = 0
    for _ in range(height):
        filter_type = raw[offset]
        offset += 1
        line = bytearray(raw[offset:offset + stride])
        offset += stride
        if filter_type == 1:
            for i in range(channels, stride):
                line[i] = (line[i] + line[i - channels]) & 0xFF
        elif filter_type == 2:
            for i in range(stride):
                line[i] = (line[i] + previous[i]) & 0xFF
        elif filter_type == 3:
            for i in range(stride):
                left = line[i - channels] if i >= channels else 0
                line[i] = (line[i] + ((left + previous[i]) >> 1)) & 0xFF
        elif filter_type == 4:
            for i in range(stride):
                left = line[i - channels] if i >= channels else 0
                up = previous[i]
                corner = previous[i - channels] if i >= channels else 0
                estimate = left + up - corner
                dl, du, dc = abs(estimate - left), abs(estimate - up), abs(estimate - corner)
                if dl <= du and dl <= dc:
                    predictor = left
                elif du <= dc:
                    predictor = up
                else:
                    predictor = corner
                line[i] = (line[i] + predictor) & 0xFF
        elif filter_type != 0:
            raise AssertionError("%s uses PNG filter %d" % (path, filter_type))
        rows.append(bytes(line))
        previous = line
    return width, height, channels, rows


def pixels(path):
    width, height, channels, rows = read_png(path)
    for row in rows:
        for x in range(width):
            base = x * channels
            if channels == 4:
                yield row[base], row[base + 1], row[base + 2], row[base + 3]
            else:
                yield row[base], row[base + 1], row[base + 2], 255


def distance(a, b):
    return max(abs(a[i] - b[i]) for i in range(3))


class TheMasters(unittest.TestCase):
    def test_the_installed_logos_are_the_generated_master(self):
        master = (ROOT / "branding/logo/zient-logo.svg").read_text(encoding="utf-8")
        self.assertEqual(master, icons_build.tiled_mark())
        for path in ("usr/share/icons/hicolor/scalable/apps/zient-logo.svg",
                     "usr/share/pixmaps/zient-logo.svg"):
            self.assertEqual((EXTRA / path).read_text(encoding="utf-8"), master, path)

    def test_the_bare_mark_is_the_same_letter(self):
        bare = (ROOT / "branding/logo/zient-mark.svg").read_text(encoding="utf-8")
        self.assertEqual(bare, icons_build.MARK)
        self.assertIn(icons_build.LOGO, bare)

    def test_the_login_screen_points_at_the_bare_mark(self):
        override = (EXTRA / "usr/share/glib-2.0/schemas/99_zient.gschema.override").read_text(encoding="utf-8")
        self.assertIn("logo='/usr/share/pixmaps/zient-mark.svg'", override)
        self.assertTrue((EXTRA / "usr/share/pixmaps/zient-mark.svg").is_file())

    def test_the_bare_mark_has_no_tile(self):
        bare = (ROOT / "branding/logo/zient-mark.svg").read_text(encoding="utf-8")
        import iconplate
        self.assertNotIn(iconplate.squircle(iconplate.CANVAS), bare)
        self.assertNotIn("linearGradient", bare)
        self.assertIn('viewBox="0 0 16 16"', bare)

    def test_no_artwork_still_carries_the_old_palette(self):
        for path in ("branding/logo/zient-logo.svg", "branding/logo/zient-mark.svg"):
            text = (ROOT / path).read_text(encoding="utf-8").upper()
            self.assertNotIn("#4C8DFF", text, path)
            self.assertNotIn("#0B0E17", text, path)


class TheRasterSurfaces(unittest.TestCase):
    def test_every_surface_is_the_size_it_declares(self):
        for path, (form, size) in icons_build.SURFACES.items():
            self.assertIn(form, ("tile", "mark"), path)
            width, height, _, _ = read_png(ROOT / path)
            self.assertEqual((width, height), (size, size), path)

    def test_every_surface_is_painted_from_the_mark(self):
        for path, (form, size) in icons_build.SURFACES.items():
            painted = [p for p in pixels(ROOT / path) if p[3] > 200]
            self.assertTrue(painted, "%s is empty" % path)
            for pixel in painted:
                self.assertGreater(distance(pixel, OLD_ACCENT), 40,
                                   "%s still carries the old blue" % path)
            if form == "tile":
                self.assertTrue(any(distance(p, TILE_TOP) < 24 for p in painted),
                                "%s is not on the navy tile" % path)
            else:
                # The bare letter is white and grey on transparent: no hue at all.
                for pixel in painted:
                    self.assertLess(max(pixel[:3]) - min(pixel[:3]), 7,
                                    "%s is not the neutral bare letter" % path)

    def test_the_mark_surfaces_are_a_shape_on_transparent(self):
        for path in icons_build.SURFACES:
            width, height, channels, _ = read_png(ROOT / path)
            self.assertEqual(channels, 4, path)
            all_pixels = list(pixels(ROOT / path))
            for corner in (all_pixels[0], all_pixels[width - 1],
                           all_pixels[-width], all_pixels[-1]):
                self.assertEqual(corner[3], 0, "%s does not have a transparent corner" % path)
            middle = all_pixels[(height // 2) * width + width // 2]
            self.assertGreater(middle[3], 0, "%s has nothing in the middle" % path)
            # The letter's front plane is solid white somewhere, not all one value.
            self.assertTrue(any(p[3] == 255 for p in all_pixels),
                            "%s has no solid front plane" % path)


class TheDarkSurfaces(unittest.TestCase):
    def test_the_three_backgrounds_are_one_composite(self):
        first = None
        for path in icons_build.BACKGROUNDS:
            data = (ROOT / path).read_bytes()
            if first is None:
                first = data
            self.assertEqual(data, first, "%s has drifted from the other backgrounds" % path)

    def test_the_background_is_1080p_without_alpha(self):
        # GRUB's png module reads 24-bit PNGs; transparency is where it breaks.
        for path in icons_build.BACKGROUNDS:
            width, height, channels, _ = read_png(ROOT / path)
            self.assertEqual((width, height), icons_build.BACKGROUND_SIZE, path)
            self.assertEqual(channels, 3, path)

    def test_the_background_carries_a_watermark(self):
        # A bare gradient compresses far smaller than one with the letter in it.
        for path in icons_build.BACKGROUNDS:
            self.assertGreater((ROOT / path).stat().st_size, 6000, path)


class ThePlacesTheMarkAppears(unittest.TestCase):
    def test_the_five_small_size_places_are_covered(self):
        expected = {
            "mkosi.extra/usr/share/plymouth/themes/zient/logo.png": ("mark", 256),
            "installer/calamares/usr/share/calamares/branding/zient/productLogo.png": ("mark", 256),
            "installer/calamares/usr/share/calamares/branding/zient/productIcon.png": ("tile", 128),
            "mkosi.extra/usr/share/pixmaps/distributor-logo.png": ("tile", 128),
            "mkosi.extra/usr/share/pixmaps/zient-logo.png": ("mark", 128),
        }
        self.assertEqual(icons_build.SURFACES, expected)

    def test_the_light_surfaces_get_the_tile_and_the_dark_ones_the_bare_letter(self):
        # The About pane sits on a light sheet, the installer header and the
        # login screen on ink. One form per surface, not one form everywhere.
        self.assertEqual(icons_build.SURFACES["mkosi.extra/usr/share/pixmaps/distributor-logo.png"][0], "tile")
        for path in ("mkosi.extra/usr/share/plymouth/themes/zient/logo.png",
                     "installer/calamares/usr/share/calamares/branding/zient/productLogo.png",
                     "mkosi.extra/usr/share/pixmaps/zient-logo.png"):
            self.assertEqual(icons_build.SURFACES[path][0], "mark", path)


if __name__ == "__main__":
    unittest.main()
