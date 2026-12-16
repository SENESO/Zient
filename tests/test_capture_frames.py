"""The click checks ask where the change is, not how much of it there was.

Run 192 is what made this a test rather than a judgement call: the launcher
click missed the app grid button, landed on the Files tile, closed the control
centre and focused a window, and a check that only asked "did the frame change"
called that the grid opening. The frames here are small and synthetic, so the
rule is tested on its own rather than through a guest that takes fourteen
minutes.
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRAME_DIFF = ROOT / "tools/frame-diff.py"

WIDTH, HEIGHT = 200, 120
BACKDROP = b"\x20\x30\x40"

# A menu opens in the top right; the dock is the row an overview must not be
# judged by.
PANEL = (150, 10, 195, 50)
DOCK = (30, 100, 170, 120)


def frame(changes):
    pixels = bytearray(BACKDROP * (WIDTH * HEIGHT))
    for (x0, y0, x1, y1), colour in changes:
        for y in range(y0, y1):
            for x in range(x0, x1):
                index = (y * WIDTH + x) * 3
                pixels[index:index + 3] = colour
    return bytes(pixels)


class TheClickChecks(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def write(self, name, pixels):
        path = self.dir / name
        path.write_bytes(b"P6\n%d %d\n255\n" % (WIDTH, HEIGHT) + pixels)
        return path

    def run_diff(self, before, after, region, *args):
        return subprocess.run(
            [sys.executable, str(FRAME_DIFF),
             "--before", str(before), "--after", str(after),
             "--region", "%d,%d,%d,%d" % region] + list(args),
            capture_output=True, text=True)

    def test_a_menu_opening_changes_its_panel_and_nothing_else(self):
        before = self.write("before.ppm", frame([]))
        after = self.write("after.ppm", frame([(PANEL, b"\xf0\xf0\xf0")]))
        result = self.run_diff(before, after, PANEL, "--inside-min", "4", "--outside-max", "2")
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("frame-diff: ok", result.stdout)

    def test_a_menu_closing_and_a_window_focusing_is_not_an_overview(self):
        # Tonight's miss, in the shape it arrived: the control centre closing and
        # a titlebar strip taking focus, with the desktop itself untouched.
        before = self.write("before.ppm", frame([]))
        after = self.write("after.ppm", frame([(PANEL, b"\x10\x10\x10"),
                                               ((40, 60, 120, 68), b"\x90\x90\x90")]))
        result = self.run_diff(before, after, DOCK, "--outside-min", "25", "--inside-min", "10")
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("FAILED", result.stdout)

    def test_an_overview_changes_the_whole_screen(self):
        # Run 194, when the grid finally opened: 60.8% of the desktop and 63.8%
        # of the dock row. The overview redraws the dock, so the dock row is not
        # the thing to hold still - it is part of what changed.
        before = self.write("before.ppm", frame([]))
        after = self.write("after.ppm", frame([((0, 0, WIDTH, HEIGHT), b"\x50\x50\x70")]))
        result = self.run_diff(before, after, DOCK, "--outside-min", "25", "--inside-min", "10")
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("frame-diff: ok", result.stdout)

    def test_a_dock_tile_lighting_up_is_not_an_overview(self):
        before = self.write("before.ppm", frame([]))
        after = self.write("after.ppm", frame([(DOCK, b"\xf0\xf0\xf0")]))
        result = self.run_diff(before, after, DOCK, "--outside-min", "25", "--inside-min", "10")
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)

    def test_a_panel_that_also_moves_the_screen_fails(self):
        before = self.write("before.ppm", frame([]))
        after = self.write("after.ppm", frame([(PANEL, b"\xf0\xf0\xf0"),
                                               ((0, 80, WIDTH, 95), b"\x00\x00\x00")]))
        result = self.run_diff(before, after, PANEL, "--inside-min", "4", "--outside-max", "2")
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("of the rest changed", result.stdout)

    def test_a_frame_that_cannot_be_read_fails_rather_than_passes(self):
        good = self.write("good.ppm", frame([]))
        missing = self.dir / "never-written.ppm"
        result = self.run_diff(missing, good, PANEL, "--inside-min", "4")
        self.assertEqual(2, result.returncode, result.stdout + result.stderr)
        self.assertIn("never-written.ppm", result.stderr)
        not_a_frame = self.dir / "not-a-frame.ppm"
        not_a_frame.write_text("this is not a picture\n", encoding="utf-8")
        result = self.run_diff(good, not_a_frame, PANEL, "--inside-min", "4")
        self.assertEqual(2, result.returncode, result.stdout + result.stderr)
        self.assertIn("not a binary PPM", result.stderr)
