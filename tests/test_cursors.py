"""The cursor set: one grid, one outline, a hotspot per cursor, real Xcursor files.

An Xcursor file that is malformed does not fail the build; it fails at runtime
on the user's machine, as a cursor that does not appear. So the format is read
back here and checked field by field, and the hotspot is checked to be inside
the image at every size.
"""

import importlib.util
import struct
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CURSORS_DIR = ROOT / "mkosi.extra/usr/share/icons/Zient/cursors"

_spec = importlib.util.spec_from_file_location("cursors_build", ROOT / "tools/cursors-build.py")
cursors_build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cursors_build)

MAGIC = 0x72756358
IMAGE_TYPE = 0xFFFD0002


def read_xcursor(path):
    data = Path(path).read_bytes()
    magic, header_len, version, count = struct.unpack("<IIII", data[:16])
    if magic != MAGIC:
        raise AssertionError("%s is not an Xcursor file" % path)
    images = []
    for index in range(count):
        kind, subtype, position = struct.unpack("<III", data[16 + 12 * index:28 + 12 * index])
        if kind != IMAGE_TYPE:
            raise AssertionError("%s has a non-image chunk" % path)
        fields = struct.unpack("<IIIIIIIII", data[position:position + 36])
        header, chunk_type, size, image_version, width, height, hot_x, hot_y, delay = fields
        if header != 36 or chunk_type != IMAGE_TYPE or image_version != 1:
            raise AssertionError("%s has a malformed image header" % path)
        pixels = data[position + 36:position + 36 + width * height * 4]
        images.append(dict(size=size, width=width, height=height, hot_x=hot_x,
                           hot_y=hot_y, delay=delay, pixels=pixels))
    return header_len, version, images


class TheCursorFiles(unittest.TestCase):
    def names(self):
        return sorted(p.name for p in CURSORS_DIR.iterdir() if p.name != "index.theme")

    def test_every_cursor_and_every_alias_has_a_file(self):
        expected = set()
        for name, (_, _, aliases) in cursors_build.CURSORS.items():
            expected.add(name)
            expected.update(aliases)
        self.assertEqual(set(self.names()), expected)

    def test_nothing_stale_is_left_in_the_theme(self):
        # A file here that the table does not name is artwork from an older set.
        expected = set()
        for name, (_, _, aliases) in cursors_build.CURSORS.items():
            expected.add(name)
            expected.update(aliases)
        for name in self.names():
            self.assertIn(name, expected, "%s is not in the cursor table" % name)

    def test_the_files_are_xcursor_files_with_every_size(self):
        for name in self.names():
            header_len, version, images = read_xcursor(CURSORS_DIR / name)
            self.assertEqual(header_len, 16, name)
            self.assertEqual(version, 0x00010000, name)
            self.assertEqual([image["size"] for image in images], list(cursors_build.SIZES), name)

    def test_every_image_is_the_size_it_claims(self):
        for name in self.names():
            for image in read_xcursor(CURSORS_DIR / name)[2]:
                self.assertEqual(image["width"], image["size"], name)
                self.assertEqual(image["height"], image["size"], name)
                self.assertEqual(len(image["pixels"]), image["size"] * image["size"] * 4, name)
                self.assertEqual(image["delay"], 0, name)

    def test_the_hotspot_is_inside_the_image_at_every_size(self):
        for name, (hotspot, _, _) in cursors_build.CURSORS.items():
            self.assertGreaterEqual(hotspot[0], 0)
            self.assertLessEqual(hotspot[0], cursors_build.GRID)
            for image in read_xcursor(CURSORS_DIR / name)[2]:
                self.assertGreaterEqual(image["hot_x"], 0, name)
                self.assertLess(image["hot_x"], image["size"], name)
                self.assertLess(image["hot_y"], image["size"], name)

    def test_the_arrow_cursors_are_hot_on_the_tip(self):
        # A pointer whose hotspot is not its tip clicks where the user is not looking.
        for name in ("default", "help", "context-menu", "dnd-copy"):
            self.assertEqual(cursors_build.CURSORS[name][0], (4, 3), name)

    def test_the_hand_is_hot_on_the_fingertip(self):
        self.assertEqual(cursors_build.CURSORS["pointer"][0], (11, 4))

    def test_the_corners_of_each_image_are_transparent(self):
        for name in ("default", "text", "wait", "not-allowed"):
            for image in read_xcursor(CURSORS_DIR / name)[2]:
                words = struct.unpack("<%dI" % (image["width"] * image["height"]), image["pixels"])
                for corner in (words[0], words[image["width"] - 1], words[-1]):
                    self.assertEqual(corner >> 24, 0, "%s has a painted corner" % name)

    def test_the_desktop_selects_our_cursors_which_inherit_white_sur(self):
        # Same structure as the icons: ours is the theme, WhiteSur covers the
        # shapes we do not draw.
        override = (ROOT / "mkosi.extra/usr/share/glib-2.0/schemas/99_zient.gschema.override").read_text(encoding="utf-8")
        self.assertIn("cursor-theme='Zient'", override)
        self.assertIn("cursor-size=24", override)
        index = (CURSORS_DIR / "index.theme").read_text(encoding="utf-8")
        self.assertIn("Inherits=WhiteSur-cursors,Adwaita", index)

    def test_the_theme_is_installed_as_an_icon_theme(self):
        text = (CURSORS_DIR / "index.theme").read_text(encoding="utf-8")
        self.assertIn("[Icon Theme]", text)
        self.assertIn("Name=Zient", text)
        self.assertIn("Inherits=WhiteSur-cursors,Adwaita", text)


class TheCursorShapes(unittest.TestCase):
    def test_the_set_covers_what_a_desktop_actually_asks_for(self):
        required = {
            "default": "the pointer", "text": "a text field", "pointer": "a link or button",
            "wait": "the system is busy", "crosshair": "precise picking",
            "move": "a draggable surface", "ew-resize": "a vertical split",
            "ns-resize": "a horizontal split", "nwse-resize": "a corner",
            "nesw-resize": "the other corner", "not-allowed": "a refused drop",
            "help": "what is this", "context-menu": "a right click",
            "zoom-in": "zoom in", "zoom-out": "zoom out", "grab": "grab a canvas",
            "grabbing": "holding it", "up-arrow": "a list edge",
        }
        for name in required:
            self.assertIn(name, cursors_build.CURSORS)

    def test_the_common_alias_names_are_covered(self):
        aliases = set()
        for _, (_, _, names) in cursors_build.CURSORS.items():
            aliases.update(names)
        for alias in ("left_ptr", "hand2", "xterm", "fleur", "col-resize", "row-resize",
                      "sb_h_double_arrow", "sb_v_double_arrow", "watch", "forbidden"):
            self.assertIn(alias, aliases, "%s has no cursor" % alias)

    def test_every_shape_is_drawn_on_one_grid_with_one_outline(self):
        for name, (_, body, _) in cursors_build.CURSORS.items():
            text = cursors_build.svg(body, 32)
            self.assertIn('viewBox="0 0 32 32"', text, name)
            self.assertIn('stroke="%s"' % cursors_build.INK, text, name)
            self.assertIn('fill="%s"' % cursors_build.PAPER, text, name)


if __name__ == "__main__":
    unittest.main()
